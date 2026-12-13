"""snap-panel freshness: each source's newest month in the panel beside the date its next
month is due. The due dates and day counts below are worked by hand, not read from the code."""

import datetime as dt
import json
import os
from pathlib import Path

import polars as pl
import pytest

from snap_panel import cli, freshness
from snap_panel.commands import parse_commands
from snap_panel.registry import COLUMNS, load_registry


def _registry(tmp_path: Path, rows: list[str]):
    p = tmp_path / "inv.csv"
    p.write_text(",".join(COLUMNS) + "\n" + "\n".join(rows) + "\n")
    return load_registry(p)


ROWS = [
    # source_id,jurisdiction,state_fips,level,status,unit,geography,format,latest_seen,extra_measures,url,notes,verified,lag_days
    "aa,Alpha,01,state,confirmed,persons,county,pdf,,,,,true,45",
    "bb,Beta,02,state,confirmed,persons,county,pdf,,,,,true,30",
    "kk,Kappa,21,state,confirmed,persons,county,pdf,,,,,true,",
    "fed,United States,,federal,confirmed,persons,state,zip,,,,,true,80",
]
PARSED = {"aa", "bb", "fed"}  # kk has no parser


def _panel(rows: list[tuple]) -> pl.DataFrame:
    """Rows of (source_id, month, value), or (source_id, month, value, measure, flags)."""
    full = [r if len(r) == 5 else (*r, "persons", []) for r in rows]
    return pl.DataFrame(
        full, schema={"source_id": pl.String, "month": pl.String, "value": pl.Int64, "measure": pl.String, "flags": pl.List(pl.String)}, orient="row"
    )


def test_due_date_is_lag_days_after_the_following_month_ends():
    assert freshness.due_date("2026-08", 45) == dt.date(2026, 11, 14)  # Sep 30 + 45
    assert freshness.due_date("2026-11", 30) == dt.date(2027, 1, 30)  # Dec 31 + 30, across the year
    assert freshness.due_date("2028-01", 0) == dt.date(2028, 2, 29)  # a leap February
    assert freshness.due_date("2026-12", 1) == dt.date(2027, 2, 1)  # Jan 31 + 1


def test_overdue_sources_come_first_and_count_days_past_due(tmp_path):
    reg = _registry(tmp_path, ROWS)
    panel = _panel([
        ("aa", "2026-07", 10), ("aa", "2026-08", 11),
        ("aa", "2026-09", None),  # a null month is not a published month
        ("bb", "2026-10", 5),
        ("fed", "2026-08", 7),
    ])
    statuses, _ = freshness.check(dt.date(2026, 12, 12), reg, panel, {}, PARSED)
    assert [s.source_id for s in statuses] == ["aa", "fed", "bb"]
    aa, fed, bb = statuses
    # aa: newest 2026-08, September due 2026-09-30 + 45 = 2026-11-14, 28 days before 2026-12-12.
    assert (aa.newest, aa.due, aa.days_overdue, aa.overdue) == ("2026-08", dt.date(2026, 11, 14), 28, True)
    # fed: September due 2026-09-30 + 80 = 2026-12-19, seven days after the check.
    assert (fed.due, fed.days_overdue, fed.overdue) == (dt.date(2026, 12, 19), -7, False)
    # bb: November due 2026-11-30 + 30 = 2026-12-30.
    assert (bb.due, bb.overdue) == (dt.date(2026, 12, 30), False)


def test_the_most_overdue_come_first(tmp_path):
    rows = [f"s{i},S{i},{10 + i:02d},state,confirmed,persons,county,pdf,,,,,true,30" for i in range(5)]
    reg = _registry(tmp_path, rows)
    # s0..s4 newest 2026-01..2026-05; month after due at its end + 30 days.
    panel = _panel([(f"s{i}", f"2026-{i + 1:02d}", 1) for i in range(5)])
    statuses, _ = freshness.check(dt.date(2026, 12, 12), reg, panel, {}, {f"s{i}" for i in range(5)})
    # s0: Feb 28 + 30 = Mar 30, 257 days; s4: Jun 30 + 30 = Jul 30, 135 days.
    assert [(s.source_id, s.days_overdue) for s in statuses] == [("s0", 257), ("s1", 226), ("s2", 196), ("s3", 165), ("s4", 135)]


def test_a_statewide_row_or_a_side_series_does_not_move_the_newest_month(tmp_path):
    # Indiana's statewide reports ran to October 2026 while its county reports stopped at
    # August; Louisiana's closures run a month ahead of its caseload.
    reg = _registry(tmp_path, ROWS)
    panel = _panel([
        ("aa", "2026-08", 10, "persons", []),
        ("aa", "2026-08", 4, "households", []),
        ("aa", "2026-10", 999, "persons", ["state_total"]),
        ("aa", "2026-11", 3, "closures", []),
        ("bb", "2026-09", 5, "households", []),  # households alone count
    ])
    statuses, _ = freshness.check(dt.date(2026, 12, 12), reg, panel, {}, PARSED - {"fed"})
    assert {s.source_id: s.newest for s in statuses} == {"aa": "2026-08", "bb": "2026-09"}


def test_the_due_date_itself_is_not_overdue(tmp_path):
    reg = _registry(tmp_path, ROWS)
    statuses, _ = freshness.check(dt.date(2026, 11, 14), reg, _panel([("aa", "2026-08", 1)]), {}, {"aa"})
    assert not statuses[0].overdue
    statuses, _ = freshness.check(dt.date(2026, 11, 15), reg, _panel([("aa", "2026-08", 1)]), {}, {"aa"})
    assert statuses[0].days_overdue == 1


def test_a_panel_source_with_no_lag_stops_the_check(tmp_path):
    reg = _registry(tmp_path, ROWS)
    with pytest.raises(freshness.FreshnessError, match="no lag_days.*kk"):
        freshness.check(dt.date(2026, 12, 12), reg, _panel([("aa", "2026-08", 1), ("kk", "2026-08", 1)]), {}, {"aa"})


def test_a_panel_source_missing_from_the_inventory_stops_the_check(tmp_path):
    reg = _registry(tmp_path, ROWS)
    with pytest.raises(freshness.FreshnessError, match="not in the inventory: zz"):
        freshness.check(dt.date(2026, 12, 12), reg, _panel([("zz", "2026-08", 1)]), {}, set())


def test_a_parsed_state_missing_from_the_panel_stops_the_check(tmp_path):
    # A build that skipped bb (its interim file missing) must not make bb look current,
    # or list it as a source with no parser.
    reg = _registry(tmp_path, ROWS)
    with pytest.raises(freshness.FreshnessError, match="no persons or households in the panel: bb"):
        freshness.check(dt.date(2026, 12, 12), reg, _panel([("aa", "2026-08", 1)]), {"bb": dt.date(2026, 12, 3)}, PARSED)
    with pytest.raises(freshness.FreshnessError, match="in the panel: bb"):  # only a statewide row
        freshness.check(dt.date(2026, 12, 12), reg, _panel([("aa", "2026-08", 1), ("bb", "2026-08", 1, "persons", ["state_total"])]), {}, PARSED)


def test_archive_only_lists_state_sources_with_no_parser(tmp_path):
    reg = _registry(tmp_path, ROWS)
    stored = {"kk": dt.date(2026, 10, 24), "aa": dt.date(2026, 12, 3), "fed": dt.date(2026, 12, 3), "gone": dt.date(2026, 1, 1)}
    _, archive_only = freshness.check(dt.date(2026, 12, 12), reg, _panel([("aa", "2026-08", 1), ("bb", "2026-10", 1)]), stored, {"aa", "bb"})
    # aa has a parser, fed is federal, gone is in no inventory row.
    assert [(a.source_id, a.last_stored) for a in archive_only] == [("kk", dt.date(2026, 10, 24))]


def test_last_stored_takes_the_latest_stored_fetch(tmp_path):
    log = tmp_path / "fetch_log.jsonl"
    lines = [
        {"source_id": "kk", "fetch_date": "2026-10-24", "stored": True},
        {"source_id": "kk", "fetch_date": "2026-12-07", "stored": False, "same_as": "x"},  # a refetch of the same bytes
        {"source_id": "kk", "fetch_date": "2026-10-02", "stored": True},
    ]
    log.write_text("\n".join(json.dumps(r) for r in lines) + "\n")
    assert freshness.last_stored(log) == {"kk": dt.date(2026, 10, 24)}


def test_markdown_lists_only_the_overdue(tmp_path):
    reg = _registry(tmp_path, ROWS)
    panel = _panel([("aa", "2026-08", 1), ("bb", "2026-10", 1)])
    d = dt.date(2026, 12, 12)
    body = freshness.render_markdown(d, *freshness.check(d, reg, panel, {"kk": dt.date(2026, 10, 24)}, {"aa", "bb"}), "built X")
    assert "| Alpha (`aa`) | 2026-08 | 2026-11-14 | 28 days |" in body
    assert "`bb`" not in body
    assert "Kappa (`kk`), last new file 2026-10-24" in body
    assert "built X" in body
    body = freshness.render_markdown(dt.date(2026, 11, 1), *freshness.check(dt.date(2026, 11, 1), reg, panel, {}, {"aa", "bb"}), "built X")
    assert "No source is overdue." in body


def test_built_from_names_the_file_time_and_the_last_refresh(tmp_path):
    panel = tmp_path / "panel.parquet"
    panel.write_bytes(b"x")
    os.utime(panel, (1_796_000_000, 1_796_000_000))  # 2026-11-30T00:53:20Z
    record = tmp_path / "built-from.json"
    assert freshness.built_from(panel, record) == "panel written 2026-11-30T00:53:20Z"
    record.write_text(json.dumps({"commit": "9d07171b6c66ef8f", "built_at": "2026-12-12T05:00:28Z"}))
    assert freshness.built_from(panel, record) == "panel written 2026-11-30T00:53:20Z; last refresh from main: commit 9d07171 at 2026-12-12T05:00:28Z"


def test_the_command_exits_3_when_a_source_is_overdue(tmp_path, monkeypatch, capsys):
    (tmp_path / "panel").mkdir()
    (tmp_path / "raw").mkdir()
    _panel([("aa", "2026-08", 1)]).write_parquet(tmp_path / "panel" / "panel.parquet")
    (tmp_path / "raw" / "fetch_log.jsonl").write_text("")
    reg = _registry(tmp_path, ROWS)
    monkeypatch.setattr(cli, "PANEL_DIR", tmp_path / "panel")
    monkeypatch.setattr("snap_panel.paths.RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr("snap_panel.paths.REPO_ROOT", tmp_path)
    monkeypatch.setattr("snap_panel.registry.load_registry", lambda: reg)
    monkeypatch.setattr("snap_panel.commands.parse_commands", lambda: {"aa"})
    assert cli.main(["freshness", "--as-of", "2026-12-12"]) == 3
    assert "overdue 28 days" in capsys.readouterr().out
    assert cli.main(["freshness", "--as-of", "2026-11-14"]) == 0


def test_every_parsed_source_in_the_inventory_has_a_lag():
    # A state with a parser reaches the panel, and the check stops on a panel source with no lag.
    reg = load_registry()
    parsed = {sid for sid, s in reg.items() if s.level == "state"} & parse_commands()
    assert {sid for sid in parsed | {"fns_state_monthly"} if reg[sid].lag_days is None} == set()
