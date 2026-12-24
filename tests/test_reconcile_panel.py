from pathlib import Path

import polars as pl
import pytest

from snap_panel import cli
from snap_panel.panel import MEASURE_BREAKS, SCHEMA, SERIES_BREAKS, build_panel
from snap_panel.parse import al, ca_cf296, il, me_workbook, mo, or_, tn
from snap_panel.paths import PANEL_DIR
from snap_panel.validate.reconcile import reconcile, statewide_measures


def _fns(values: dict[tuple[str, str], int], state="36", level="state", name="New York"):
    return pl.DataFrame(
        [{"state_fips": state, "name": name, "level": level, "region": "NERO", "fiscal_year": 2026, "month": m, "measure": k, "value": v, "flags": [], "data_as_of": "2026-09-11", "source_id": "fns_state_monthly", "vintage": "2026-10-02", "raw_sha256": "f"} for (m, k), v in values.items()],
        schema={"state_fips": pl.Utf8, "name": pl.Utf8, "level": pl.Utf8, "region": pl.Utf8, "fiscal_year": pl.Int32, "month": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64, "flags": pl.List(pl.Utf8), "data_as_of": pl.Utf8, "source_id": pl.Utf8, "vintage": pl.Utf8, "raw_sha256": pl.Utf8},
    )


def _state(units: dict[str, dict[tuple[str, str], int | None]], flags: dict[str, list[str]] | None = None):
    recs = []
    for unit, vals in units.items():
        for (m, k), v in vals.items():
            recs.append({"state_fips": "36", "county_fips": "36001", "source_unit_id": unit, "source_unit_name": unit, "month": m, "measure": k, "value": v, "flags": (flags or {}).get(unit, []), "source_id": "ny", "vintage": "2026-10-02", "raw_sha256": "s"})
    return pl.DataFrame(recs, schema={"state_fips": pl.Utf8, "county_fips": pl.Utf8, "source_unit_id": pl.Utf8, "source_unit_name": pl.Utf8, "month": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64, "flags": pl.List(pl.Utf8), "source_id": pl.Utf8, "vintage": pl.Utf8, "raw_sha256": pl.Utf8})


def test_reconcile_flags_gap_and_missing():
    fns = _fns({("2025-07", "persons"): 1000, ("2025-08", "persons"): 1000})
    state = _state({"a": {("2025-07", "persons"): 600, ("2025-08", "persons"): 600, ("2025-09", "persons"): 600}, "b": {("2025-07", "persons"): 400, ("2025-08", "persons"): 430, ("2025-09", "persons"): 400}})
    rec = reconcile(state, fns, "36", tolerance=0.02)
    t = {(r["month"], r["measure"]): r for r in rec.table.iter_rows(named=True)}
    assert t[("2025-07", "persons")]["gap_flag"] is None and t[("2025-07", "persons")]["ratio"] == 1.0
    assert t[("2025-08", "persons")]["gap_flag"] == "fns_gap" and abs(t[("2025-08", "persons")]["ratio"] - 1.03) < 1e-9
    assert t[("2025-09", "persons")]["gap_flag"] == "fns_missing"
    assert rec.flags_for("2025-08", "persons") == ("fns_gap",)
    assert rec.flags_for("2025-07", "persons") == ()


def test_reconcile_ignores_component_measures_and_counts_nulls():
    fns = _fns({("2025-07", "persons"): 1000})
    state = _state({"a": {("2025-07", "persons"): 1000, ("2025-07", "persons_ta"): 5}, "b": {("2025-07", "persons"): None}})
    rec = reconcile(state, fns, "36")
    assert rec.table.height == 1
    row = rec.table.row(0, named=True)
    assert row["null_units"] == 1 and row["units"] == 2 and row["gap_flag"] is None


def test_reconcile_excludes_state_total_rows():
    fns = _fns({("2025-07", "persons"): 1000})
    state = _state({"a": {("2025-07", "persons"): 600}, "b": {("2025-07", "persons"): 400}, "sc:state": {("2025-07", "persons"): 1000}}, flags={"sc:state": ["state_total"]})
    rec = reconcile(state, fns, "36")
    row = rec.table.row(0, named=True)
    assert row["state_sum"] == 1000 and row["units"] == 2 and row["gap_flag"] is None


def test_reconcile_compares_the_statewide_row_for_a_measure_no_unit_carries():
    # Ohio prints benefit dollars on its Statewide row only. Its October and November 2025
    # dollars, read from the reports' summary pages, against FNA's FY26 workbook (Ohio, MWRO);
    # December is within the guard. Persons still come from the units: the statewide row's
    # persons (1,000 off) are not compared.
    fns = _fns({("2025-10", "persons"): 1000, ("2025-10", "benefits_usd"): 260_543_892,
                ("2025-11", "persons"): 1000, ("2025-11", "benefits_usd"): 264_027_711,
                ("2025-12", "persons"): 1000, ("2025-12", "benefits_usd"): 254_744_189}, state="39")
    units = {"a": {(m, "persons"): 600 for m in ("2025-10", "2025-11", "2025-12", "2026-01")},
             "b": {(m, "persons"): 400 for m in ("2025-10", "2025-11", "2025-12", "2026-01")},
             "oh:state": {("2025-10", "persons"): 2000, ("2025-10", "benefits_usd"): 22_831_540,
                          ("2025-11", "persons"): 2000, ("2025-11", "benefits_usd"): 490_187_655,
                          ("2025-12", "persons"): 2000, ("2025-12", "benefits_usd"): 245_131_352,
                          ("2026-01", "persons"): 2000, ("2026-01", "benefits_usd"): 249_241_004}}
    rec = reconcile(_state(units, flags={"oh:state": ["state_total"]}), fns, "39")
    t = {(r["month"], r["measure"]): r for r in rec.table.iter_rows(named=True)}
    assert t[("2025-10", "persons")]["state_sum"] == 1000 and t[("2025-10", "persons")]["units"] == 2
    assert t[("2025-10", "benefits_usd")]["state_sum"] == 22_831_540 and t[("2025-10", "benefits_usd")]["units"] == 1
    assert [t[(m, "benefits_usd")]["gap_flag"] for m in ("2025-10", "2025-11", "2025-12", "2026-01")] == [
        "fns_benefits_diverge", "fns_benefits_diverge", None, "fns_missing"]
    assert round(t[("2025-10", "benefits_usd")]["ratio"], 3) == 0.088 and round(t[("2025-11", "benefits_usd")]["ratio"], 3) == 1.857
    # Unit rows with no value are still unit rows: the measure is summed from the units, and a
    # month whose units are all null is fns_partial, never compared from the statewide row.
    units["a"][("2025-12", "benefits_usd")] = None
    rec = reconcile(_state(units, flags={"oh:state": ["state_total"]}), fns, "39")
    b = rec.table.filter(pl.col("measure") == "benefits_usd")
    assert b["month"].to_list() == ["2025-12"] and b["gap_flag"].to_list() == ["fns_partial"] and b["state_sum"].to_list() == [None]
    # A measure a unit carries in any month is summed from the units, never from the statewide row.
    units["a"][("2025-12", "benefits_usd")] = 1
    rec = reconcile(_state(units, flags={"oh:state": ["state_total"]}), fns, "39")
    assert rec.table.filter(pl.col("measure") == "benefits_usd")["month"].to_list() == ["2025-12"]
    # Two statewide rows for a month of such a measure are refused, not added together.
    del units["a"][("2025-12", "benefits_usd")]
    units["oh:state2"] = {("2025-12", "benefits_usd"): 1}
    with pytest.raises(ValueError, match="2 statewide rows for 2025-12 benefits_usd"):
        reconcile(_state(units, flags={"oh:state": ["state_total"], "oh:state2": ["state_total"]}), fns, "39")


def test_build_panel_puts_the_statewide_comparison_on_the_statewide_row(tmp_path: Path):
    interim, panel_dir = tmp_path / "interim", tmp_path / "panel"
    interim.mkdir()
    _fns({("2025-10", "persons"): 1000, ("2025-10", "benefits_usd"): 1000}).write_parquet(interim / "fns_state_monthly.parquet")
    _state({"a": {("2025-10", "persons"): 1000}, "ny:state": {("2025-10", "persons"): 1000, ("2025-10", "benefits_usd"): 88}},
           flags={"ny:state": ["state_total"]}).write_parquet(interim / "ny.parquet")
    panel, recs = build_panel({"ny": "36"}, interim_dir=interim, panel_dir=panel_dir)
    f = {(r["source_unit_id"], r["measure"]): r["flags"] for r in panel.iter_rows(named=True)}
    assert f[("ny:state", "benefits_usd")] == ["state_total", "fns_benefits_diverge"]
    assert f[("ny:state", "persons")] == ["state_total"] and f[("a", "persons")] == []
    assert f[("fns:36", "benefits_usd")] == []
    rec = pl.read_parquet(panel_dir / "reconciliation_ny.parquet").filter(pl.col("measure") == "benefits_usd")
    assert rec["gap_flag"].to_list() == ["fns_benefits_diverge"] and rec["state_sum"].to_list() == [88]


def test_the_build_command_takes_the_state_tables_on_file_and_says_how_each_compares(tmp_path: Path, monkeypatch, capsys):
    # A table by a name that is no state source (FNA's county file) stays out of the panel, and so does a state not parsed.
    interim, panel_dir = tmp_path / "interim", tmp_path / "panel"
    interim.mkdir()
    monkeypatch.setattr(cli, "INTERIM_DIR", interim)
    monkeypatch.setattr(cli, "PANEL_DIR", panel_dir)
    fns, ny = _fns({("2025-08", "persons"): 1000}), _state({"a": {("2025-08", "persons"): 1030}})
    fns.write_parquet(interim / "fns_state_monthly.parquet")
    ny.write_parquet(interim / "ny.parquet")
    ny.write_parquet(interim / "fns_county_biannual.parquet")
    assert cli.main(["build"]) == 0
    assert sorted(p.name for p in panel_dir.iterdir()) == ["panel.parquet", "reconciliation_ny.parquet"]
    panel = pl.read_parquet(panel_dir / "panel.parquet")
    assert {r["source_unit_id"]: (r["source_id"], r["value"], r["flags"]) for r in panel.iter_rows(named=True)} == {
        "fns:36": ("fns_state_monthly", 1000, []), "a": ("ny", 1030, ["fns_gap"])}
    out = capsys.readouterr().out
    assert "panel: 2 rows, sources ['fns_state_monthly', 'ny'] -> " in out
    assert "worst 2025-08 persons: state 1030 vs FNA 1000 (ratio 1.0300)" in out


def test_build_panel_schema_and_flags(tmp_path: Path):
    interim, panel_dir = tmp_path / "interim", tmp_path / "panel"
    interim.mkdir()
    _fns({("2025-11", "persons"): 1000, ("2025-12", "persons"): 1000, ("2025-11", "households"): 1000, ("2025-12", "households"): 1000}).write_parquet(interim / "fns_state_monthly.parquet")
    _state({"a": {("2025-11", "persons"): 1000, ("2025-12", "persons"): 900, ("2026-01", "persons"): 900,
                  ("2025-11", "households"): 1000, ("2025-12", "households"): 1000, ("2026-01", "households"): 1000}}).write_parquet(interim / "ny.parquet")
    panel, recs = build_panel({"ny": "36"}, interim_dir=interim, panel_dir=panel_dir)
    assert dict(panel.schema) == SCHEMA
    assert (panel_dir / "panel.parquet").exists() and (panel_dir / "reconciliation_ny.parquet").exists()
    f = {(r["source_id"], r["month"], r["measure"]): r["flags"] for r in panel.iter_rows(named=True)}
    assert f[("ny", "2025-11", "persons")] == ["shutdown_nov2025"]
    assert f[("fns_state_monthly", "2025-11", "persons")] == ["shutdown_nov2025"]
    # The gap flag lands on the measure that gapped, not on every measure of the month.
    assert f[("ny", "2025-12", "persons")] == ["fns_gap"]
    assert f[("ny", "2025-12", "households")] == []
    assert f[("ny", "2026-01", "persons")] == ["fns_missing"]
    assert f[("ny", "2026-01", "households")] == ["fns_missing"]
    assert panel.filter(pl.col("source_id") == "fns_state_monthly")["source_unit_id"].unique().to_list() == ["fns:36"]


def test_reconcile_gate_is_persons_and_households_and_benefits_have_a_guard():
    # The guard's bounds are written here as the decision of 2026-10-12 has them, 0.95 and 1.60,
    # not read from the module: a test that reads its subject cannot fail.
    fns = _fns({("2025-07", "persons"): 1000, ("2025-07", "households"): 1000, ("2025-07", "benefits_usd"): 1000,
                ("2025-08", "benefits_usd"): 1000, ("2025-09", "benefits_usd"): 1000, ("2025-10", "benefits_usd"): 1000,
                ("2025-11", "benefits_usd"): 1000})
    state = _state({"a": {
        ("2025-07", "persons"): 1030, ("2025-07", "households"): 1021, ("2025-07", "benefits_usd"): 1500,
        ("2025-08", "benefits_usd"): 1601, ("2025-09", "benefits_usd"): 949, ("2025-10", "benefits_usd"): 1600,
        ("2025-11", "benefits_usd"): 950,
    }})
    rec = reconcile(state, fns, "36")
    t = {(r["month"], r["measure"]): r["gap_flag"] for r in rec.table.iter_rows(named=True)}
    assert t[("2025-07", "persons")] == "fns_gap" and t[("2025-07", "households")] == "fns_gap"
    # 1.5x FNA is a known definitional gap (New York, February 2024), not a flag.
    assert t[("2025-07", "benefits_usd")] is None
    assert t[("2025-08", "benefits_usd")] == "fns_benefits_diverge"
    assert t[("2025-09", "benefits_usd")] == "fns_benefits_diverge"
    assert t[("2025-10", "benefits_usd")] is None
    assert t[("2025-11", "benefits_usd")] is None
    assert "2 fns_gap" in rec.summary() and "2 fns_benefits_diverge" in rec.summary()


def test_the_default_tolerance_is_two_percent_and_exactly_two_percent_is_inside_it():
    # Decided 2026-10-02: a gap *over* 2 percent. Written as counts, not as the float 0.02, so the
    # boundary is exact: 1020 against 1000 is inside, 1021 and 979 are out, 980 is inside.
    fns = _fns({(m, "persons"): 1000 for m in ("2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06")})
    state = _state({"a": {("2025-01", "persons"): 1020, ("2025-02", "persons"): 1021, ("2025-03", "persons"): 980,
                          ("2025-04", "persons"): 979, ("2025-05", "persons"): 1049, ("2025-06", "persons"): 1051}})
    t = {r["month"]: r["gap_flag"] for r in reconcile(state, fns, "36").table.iter_rows(named=True)}
    assert t["2025-01"] is None and t["2025-03"] is None
    assert t["2025-02"] == "fns_gap" and t["2025-04"] == "fns_gap"
    assert t["2025-05"] == "fns_gap" and t["2025-06"] == "fns_gap"
    # The argument is honoured: at 5 percent, 1049 is inside and 1051 is out.
    t = {r["month"]: r["gap_flag"] for r in reconcile(state, fns, "36", tolerance=0.05).table.iter_rows(named=True)}
    assert t["2025-05"] is None and t["2025-06"] == "fns_gap" and t["2025-02"] is None


def test_reconcile_partial_month_is_not_compared():
    fns = _fns({("2025-07", "persons"): 1000})
    state = _state(
        {"a": {("2025-07", "persons"): 600, ("2025-08", "persons"): 600}, "b": {("2025-07", "persons"): None, ("2025-08", "persons"): None}},
        flags={"b": ["not_reported", "partial_month"]},
    )
    rec = reconcile(state, fns, "36")
    t = {r["month"]: r for r in rec.table.iter_rows(named=True)}
    # The sum is 40% short of FNA, and that is not a disagreement; a missing FNA month is partial first.
    assert t["2025-07"]["gap_flag"] == "fns_partial" and t["2025-07"]["state_sum"] == 600
    assert t["2025-08"]["gap_flag"] == "fns_partial"
    assert "2 fns_partial" in rec.summary() and "worst" not in rec.summary()


def test_series_breaks_table_agrees_with_the_parsers():
    assert SERIES_BREAKS == {"al": al.AESAP_SHIFT_FROM, "il": il.SPECIALTY_FROM}
    assert MEASURE_BREAKS == {"ca": {m: ca_cf296.BREAK_MONTH for m in ca_cf296.BREAK_MEASURES},
                              "me": {m: me_workbook.FIRST_MONTH for m in me_workbook.BREAK_MEASURES},
                              "tn": {m: tn.BREAK_MONTH for m in tn.BREAK_MEASURES},
                              "mo": {mo.BREAK_MEASURE: mo.BREAK_MONTH}}
    assert not SERIES_BREAKS.keys() & MEASURE_BREAKS.keys()
    # Oregon starts after the baseline, which is no break. Louisiana's change of agency and Texas's
    # change of source are none either; test_la.py and test_tx.py check that no row of their
    # fixtures carries series_break.
    assert "series_break" not in or_.FLAGS


def test_build_panel_series_break_period_flags(tmp_path: Path, monkeypatch):
    # A made-up source ("xx") with a break after the baseline keeps that path tested whichever
    # sources have one.
    import snap_panel.panel as panel_module
    monkeypatch.setattr(panel_module, "SERIES_BREAKS", {**SERIES_BREAKS, "xx": "2025-10"})
    interim, panel_dir = tmp_path / "interim", tmp_path / "panel"
    interim.mkdir()
    months = ["2025-06", "2025-07", "2025-09", "2025-10", "2025-12"]
    _fns({(m, "persons"): 1000 for m in months}).write_parquet(interim / "fns_state_monthly.parquet")
    for sid in ("il", "xx", "la", "ny"):
        _state({"a": {(m, "persons"): 1000 for m in months}}).with_columns(pl.lit(sid).alias("source_id")).write_parquet(interim / f"{sid}.parquet")
    panel, _ = build_panel({"il": "36", "xx": "36", "la": "36", "ny": "36"}, interim_dir=interim, panel_dir=panel_dir)
    f = {(r["source_id"], r["month"]): r["flags"] for r in panel.iter_rows(named=True)}
    # Illinois breaks in the baseline month: the months before are the far side.
    assert f[("il", "2025-06")] == ["before_series_break"]
    assert f[("il", "2025-07")] == [] and f[("il", "2025-12")] == []
    # A break after the baseline: October 2025 on is the far side.
    assert f[("xx", "2025-09")] == [] and f[("xx", "2025-10")] == ["after_series_break"] and f[("xx", "2025-12")] == ["after_series_break"]
    # Louisiana has no break: the move to the Department of Health changed nothing in the count.
    assert f[("la", "2025-09")] == [] and f[("la", "2025-10")] == [] and f[("la", "2025-12")] == []
    assert f[("ny", "2025-06")] == [] and f[("ny", "2025-12")] == []
    assert f[("fns_state_monthly", "2025-06")] == []


def test_a_break_in_some_measures_puts_the_period_flag_on_those_and_no_others(tmp_path: Path, monkeypatch):
    # California's form of July 2025 broke four measures; its persons and other counts run through.
    import snap_panel.panel as panel_module
    monkeypatch.setattr(panel_module, "MEASURE_BREAKS", {**MEASURE_BREAKS, "xx": {"persons": "2025-10"}})
    interim, panel_dir = tmp_path / "interim", tmp_path / "panel"
    interim.mkdir()
    months = ["2020-07", "2025-06", "2025-07", "2025-10"]
    four = ["applications_expedited", "applications_expedited_not_entitled", "recertifications_ineligible", "recertifications_overdue"]
    through = ["persons", "applications", "recertifications_disposed"]
    _fns({(m, "persons"): 1000 for m in months}).write_parquet(interim / "fns_state_monthly.parquet")
    for sid in ("ca", "xx", "ny"):
        _state({"a": {(m, x): 1000 for m in months for x in four + through}}).with_columns(pl.lit(sid).alias("source_id")).write_parquet(interim / f"{sid}.parquet")
    panel, _ = build_panel({"ca": "36", "xx": "36", "ny": "36"}, interim_dir=interim, panel_dir=panel_dir)
    got = {(r["source_id"], r["measure"], r["month"]) for r in panel.iter_rows(named=True) if "before_series_break" in r["flags"]}
    assert got == {("ca", x, m) for x in four for m in ("2020-07", "2025-06")}
    assert {(r["source_id"], r["measure"], r["month"]) for r in panel.iter_rows(named=True) if "after_series_break" in r["flags"]} == {("xx", "persons", "2025-10")}


def test_reconcile_a_month_with_every_unit_null_has_no_sum_and_is_partial():
    # Pennsylvania's January 2024 dollars are nulled with source_defect; polars would sum them to 0.
    fns = _fns({("2024-01", "benefits_usd"): 1000, ("2024-02", "benefits_usd"): 1000})
    state = _state({"a": {("2024-01", "benefits_usd"): None, ("2024-02", "benefits_usd"): 600}, "b": {("2024-01", "benefits_usd"): None, ("2024-02", "benefits_usd"): 400}}, flags={"a": ["source_defect"], "b": ["source_defect"]})
    rec = reconcile(state, fns, "36")
    t = {r["month"]: r for r in rec.table.iter_rows(named=True)}
    assert t["2024-01"]["state_sum"] is None and t["2024-01"]["ratio"] is None and t["2024-01"]["gap_flag"] == "fns_partial"
    assert t["2024-02"]["state_sum"] == 1000 and t["2024-02"]["gap_flag"] is None



def test_build_panel_keeps_fna_state_rows_only_and_every_state_measure(tmp_path: Path):
    # FNA's file also holds territory, region and national rows. The territory and
    # region rows stay out; a state measure the reconciliation never joins (persons_adults) stays in.
    interim, panel_dir = tmp_path / "interim", tmp_path / "panel"
    interim.mkdir()
    pl.concat([
        _fns({("2025-12", "persons"): 1000}),
        _fns({("2025-12", "persons"): 50}, state="72", level="territory", name="Puerto Rico"),
        _fns({("2025-12", "persons"): 9000}, state=None, level="region", name="NERO"),
        _fns({("2025-12", "persons"): 40000}, state=None, level="national", name="US"),
    ]).write_parquet(interim / "fns_state_monthly.parquet")
    _state({"a": {("2025-12", "persons"): 1000, ("2025-12", "persons_adults"): 600, ("2025-12", "persons_children"): 400}}).write_parquet(interim / "ny.parquet")
    panel, _ = build_panel({"ny": "36"}, interim_dir=interim, panel_dir=panel_dir)
    fns_rows = panel.filter(pl.col("source_id") == "fns_state_monthly")
    assert fns_rows.height == 1 and fns_rows["source_unit_id"].to_list() == ["fns:36"]
    ny = panel.filter(pl.col("source_id") == "ny").sort("measure")
    assert ny["measure"].to_list() == ["persons", "persons_adults", "persons_children"]
    assert ny["flags"].to_list() == [[], [], []]


def test_reconcile_refuses_a_null_flags_list_and_a_duplicate_fna_row():
    # A null flags list is not an empty one: `list.contains` is null on it and the state_total filter
    # would drop the row from the sum silently (unit b below would vanish and the ratio read 0.6).
    fns = _fns({("2025-07", "persons"): 1000})
    state = _state({"a": {("2025-07", "persons"): 600}, "b": {("2025-07", "persons"): 400}})
    state = state.with_columns(flags=pl.when(pl.col("source_unit_id") == "b").then(None).otherwise(pl.col("flags")))
    with pytest.raises(ValueError, match="unit b 2025-07 persons has a null flags list"):
        reconcile(state, fns, "36")
    # Two FNA rows for one month and measure would double every panel row of the month.
    fns2 = pl.concat([fns, _fns({("2025-07", "persons"): 1001})])
    state = _state({"a": {("2025-07", "persons"): 600}, "b": {("2025-07", "persons"): 400}})
    with pytest.raises(ValueError, match="FNA has 2 rows for 2025-07 persons"):
        reconcile(state, fns2, "36")


# --- the real panel -------------------------------------------------------------------

REAL = PANEL_DIR / "panel.parquet"
real = pytest.mark.skipif(not REAL.exists(), reason="data/panel/panel.parquet not built")

# Compared from the statewide row (decided 2026-12-04): Ohio prints benefit dollars on its Statewide
# row only. Written here, not read from the build, so a change in the set fails by name.
STATEWIDE_COMPARED = {("oh", "benefits_usd")}


def check_statewide_compared(panel: pl.DataFrame) -> None:
    states = panel.filter(~pl.col("source_id").str.starts_with("fns"))
    found = {(sid, m) for (sid,), rows in states.partition_by("source_id", as_dict=True).items() for m in statewide_measures(rows)}
    assert found == STATEWIDE_COMPARED, (f"compared from a statewide row, newly: {sorted(found - STATEWIDE_COMPARED)}; "
                                         f"no longer: {sorted(STATEWIDE_COMPARED - found)}")


@real
def test_ohio_dollars_alone_are_compared_from_the_statewide_row():
    panel = pl.read_parquet(REAL)
    check_statewide_compared(panel)
    oh = panel.filter((pl.col("source_unit_id") == "oh:state") & (pl.col("measure") == "benefits_usd"))
    flags = dict(zip(oh["month"], oh["flags"].to_list()))
    # October 2025 is 0.088 of FNA's dollars and November 1.857, read from Ohio's reports and FNA's FY26 workbook.
    assert "fns_benefits_diverge" in flags["2025-10"] and "fns_benefits_diverge" in flags["2025-11"]
    assert not any("fns_benefits_diverge" in f for m, f in flags.items() if m not in ("2025-10", "2025-11"))
    rec = pl.read_parquet(PANEL_DIR / "reconciliation_oh.parquet").filter(pl.col("measure") == "benefits_usd")
    assert rec["units"].unique().to_list() == [1]
    assert dict(zip(rec["month"], rec["state_sum"])) == dict(zip(oh["month"], oh["value"]))
    assert dict(zip(rec["month"], rec["state_sum"]))["2025-10"] == 22_831_540

