"""snap-panel freshness: each source's newest month in the panel beside the date its next
month is due. The due dates and day counts below are worked by hand, not read from the code."""

import datetime as dt
import json
from pathlib import Path

import polars as pl
import pytest

from snap_panel import cli, freshness
from snap_panel.registry import COLUMNS, load_registry
from test_build_doc import parse_commands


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


def _panel(rows: list[tuple[str, str, int | None]]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=["source_id", "month", "value"], orient="row")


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
    statuses, _ = freshness.check(dt.date(2026, 12, 12), reg, panel, {})
    assert [s.source_id for s in statuses] == ["aa", "fed", "bb"]
    aa, fed, bb = statuses
    # aa: newest 2026-08, September due 2026-09-30 + 45 = 2026-11-14, 28 days before 2026-12-12.
    assert (aa.newest, aa.due, aa.days_overdue, aa.overdue) == ("2026-08", dt.date(2026, 11, 14), 28, True)
    # fed: September due 2026-09-30 + 80 = 2026-12-19, seven days after the check.
    assert (fed.due, fed.days_overdue, fed.overdue) == (dt.date(2026, 12, 19), -7, False)
    # bb: November due 2026-11-30 + 30 = 2026-12-30.
    assert (bb.due, bb.overdue) == (dt.date(2026, 12, 30), False)


def test_the_due_date_itself_is_not_overdue(tmp_path):
    reg = _registry(tmp_path, ROWS)
    statuses, _ = freshness.check(dt.date(2026, 11, 14), reg, _panel([("aa", "2026-08", 1)]), {})
    assert not statuses[0].overdue
    statuses, _ = freshness.check(dt.date(2026, 11, 15), reg, _panel([("aa", "2026-08", 1)]), {})
    assert statuses[0].days_overdue == 1


def test_a_panel_source_with_no_lag_stops_the_check(tmp_path):
    reg = _registry(tmp_path, ROWS)
    with pytest.raises(freshness.FreshnessError, match="no lag_days.*kk"):
        freshness.check(dt.date(2026, 12, 12), reg, _panel([("aa", "2026-08", 1), ("kk", "2026-08", 1)]), {})


def test_a_panel_source_missing_from_the_inventory_stops_the_check(tmp_path):
    reg = _registry(tmp_path, ROWS)
    with pytest.raises(freshness.FreshnessError, match="not in the inventory: zz"):
        freshness.check(dt.date(2026, 12, 12), reg, _panel([("zz", "2026-08", 1)]), {})


def test_archive_only_lists_state_sources_with_no_panel_rows(tmp_path):
    reg = _registry(tmp_path, ROWS)
    stored = {"kk": dt.date(2026, 10, 24), "aa": dt.date(2026, 12, 3), "fed": dt.date(2026, 12, 3), "gone": dt.date(2026, 1, 1)}
    _, archive_only = freshness.check(dt.date(2026, 12, 12), reg, _panel([("aa", "2026-08", 1)]), stored)
    # aa is in the panel, fed is federal, gone is in no inventory row.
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
    body = freshness.render_markdown(d, *freshness.check(d, reg, panel, {"kk": dt.date(2026, 10, 24)}))
    assert "| Alpha (`aa`) | 2026-08 | 2026-11-14 | 28 days |" in body
    assert "`bb`" not in body
    assert "Kappa (`kk`), last new file 2026-10-24" in body
    body = freshness.render_markdown(dt.date(2026, 11, 1), *freshness.check(dt.date(2026, 11, 1), reg, panel, {}))
    assert "No source is overdue." in body


def test_the_command_exits_3_when_a_source_is_overdue(tmp_path, monkeypatch, capsys):
    (tmp_path / "panel").mkdir()
    (tmp_path / "raw").mkdir()
    _panel([("aa", "2026-08", 1)]).write_parquet(tmp_path / "panel" / "panel.parquet")
    (tmp_path / "raw" / "fetch_log.jsonl").write_text("")
    reg = _registry(tmp_path, ROWS)
    monkeypatch.setattr(cli, "PANEL_DIR", tmp_path / "panel")
    monkeypatch.setattr("snap_panel.paths.RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr("snap_panel.registry.load_registry", lambda: reg)
    assert cli.main(["freshness", "--as-of", "2026-12-12"]) == 3
    assert "overdue 28 days" in capsys.readouterr().out
    assert cli.main(["freshness", "--as-of", "2026-11-14"]) == 0


def test_every_parsed_source_in_the_inventory_has_a_lag():
    # A state with a parser reaches the panel, and the check stops on a panel source with no lag.
    reg = load_registry()
    parsed = {sid for sid, s in reg.items() if s.level == "state"} & parse_commands()
    assert {sid for sid in parsed | {"fns_state_monthly"} if reg[sid].lag_days is None} == set()
