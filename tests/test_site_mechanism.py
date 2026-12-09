"""The mechanism panels' data (site/mechanism.py; docs/site/design.md, *Mechanism
panels (v1.1)*): the rules on small made-up cells, then the real panel's
Louisiana, California and North Carolina blocks against figures read off the
sources."""

from datetime import date

import polars as pl
import pytest

from snap_panel.paths import INTERIM_DIR, PANEL_DIR
from snap_panel.site import mechanism
from snap_panel.site.data import SiteDataError, build_dictionary, build_national, build_state
from snap_panel.site.mechanism import Computed, MechanismError, PanelSpec, _Cell, _share, build_panel

AXIS = {"start": "2025-01", "end": "2025-12"}
SPEC = PanelSpec(
    id="xx_test", source="panel", kind="lines", unit="count", period="month", month_meaning="report",
    series=("a", "b"), table=("a_share_pct",),
    computed=(Computed("a_share_pct", ("a", "b"), _share("a", ("a", "b"))),),
)


def _cells(rows: dict[str, dict[str, tuple]]) -> dict:
    return {p: {m: _Cell(v, ["state_total", *f]) for m, (v, *f) in ms.items()} for p, ms in rows.items()}


def _by_period(panel):
    return {r["period"]: r for r in panel["rows"]}


def test_a_share_is_computed_and_the_every_row_flag_said_once():
    panel = build_panel(SPEC, "xx", _cells({"2025-07": {"a": (30,), "b": (70,)}, "2025-08": {"a": (0,), "b": (0,)}}), AXIS)
    rows = _by_period(panel)
    assert rows["2025-07"]["values"] == {"a": 30, "b": 70, "a_share_pct": 30.0}
    assert rows["2025-08"]["values"]["a_share_pct"] is None  # a zero denominator is no share, never zero
    assert panel["flags"] == ["state_total"] and rows["2025-07"]["flags"] == []
    assert rows["2025-07"]["drawn"] and rows["2025-07"]["segment"] == "series"


def test_a_partial_month_is_not_drawn_has_no_values_and_names_the_missing_unit():
    units = pl.DataFrame({"source_unit_id": ["xx:01", "xx:02"], "month": ["2025-06", "2025-06"], "measure": ["a", "a"],
                          "flags": [["not_reported"], []]})
    cells = _cells({"2025-06": {"a": (50, "partial_month"), "b": (60, "partial_month")}, "2025-07": {"a": (55,), "b": (65,)}})
    rows = _by_period(build_panel(SPEC, "xx", cells, AXIS, units))
    assert not rows["2025-06"]["drawn"] and rows["2025-06"]["values"] == {"a": None, "b": None, "a_share_pct": None}
    assert rows["2025-06"]["flags"] == ["partial_month"] and rows["2025-06"]["missing_units"] == ["xx:01"]
    assert rows["2025-07"]["drawn"] and rows["2025-07"]["missing_units"] == []


def test_a_source_defect_is_a_gap_and_an_event_month_is_drawn():
    cells = _cells({"2025-07": {"a": (None, "source_defect"), "b": (None, "source_defect")},
                    "2025-08": {"a": (5, "redets_extended_storm"), "b": (6, "redets_extended_storm")}})
    rows = _by_period(build_panel(SPEC, "xx", cells, AXIS))
    assert not rows["2025-07"]["drawn"] and rows["2025-07"]["flags"] == ["source_defect"]
    assert rows["2025-08"]["drawn"] and rows["2025-08"]["flags"] == ["redets_extended_storm"]


def test_a_flag_on_a_table_input_does_not_stop_the_row_being_drawn():
    spec = PanelSpec(id="xx_t", source="panel", kind="lines", unit="count", period="month", month_meaning="report",
                     series=("a",), table=("c",))
    rows = _by_period(build_panel(spec, "xx", _cells({"2025-07": {"a": (5,), "c": (None, "not_reported")}}), AXIS))
    assert rows["2025-07"]["drawn"] and rows["2025-07"]["values"] == {"a": 5, "c": None}


def test_a_break_at_the_baseline_sets_the_months_before_it_aside():
    # California's July 2025 form: the months before are `before_series_break` and not drawn.
    cells = _cells({"2025-06": {"a": (1,), "b": (1,)}, "2025-07": {"a": (2, "series_break"), "b": (2, "series_break")},
                    "2025-08": {"a": (3,), "b": (3,)}})
    panel = build_panel(SPEC, "xx", cells, AXIS)
    rows = _by_period(panel)
    assert panel["breaks"] == ["2025-07"]
    assert rows["2025-06"]["segment"] == "before_series_break" and not rows["2025-06"]["drawn"]
    assert rows["2025-07"]["segment"] == "series" and rows["2025-08"]["segment"] == "series" and rows["2025-07"]["drawn"]


def test_a_break_after_the_baseline_starts_a_segment_of_its_own():
    # A break in October 2025, after the baseline: the months from it are `after_series_break`, drawn.
    cells = _cells({"2025-09": {"a": (1,), "b": (1,)}, "2025-10": {"a": (2, "series_break"), "b": (2,)}, "2025-11": {"a": (3,), "b": (3,)}})
    rows = _by_period(build_panel(SPEC, "xx", cells, AXIS))
    assert [rows[p]["segment"] for p in ("2025-09", "2025-10", "2025-11")] == ["series", "after_series_break", "after_series_break"]
    assert all(rows[p]["drawn"] for p in rows)
    two = _cells({"2025-08": {"a": (1, "series_break"), "b": (1,)}, "2025-10": {"a": (2, "series_break"), "b": (2,)}})
    with pytest.raises(MechanismError, match="more than one series break"):
        build_panel(SPEC, "xx", two, AXIS)


CA_TIMELINESS = next(s for s in mechanism.PANELS["ca"] if s.id == "ca_timeliness")
_T = ("applications_approved", "applications_approved_over_30d", "applications_expedited_entitled",
      "applications_expedited_issued_1_3d")


def _timeliness_cells(rows: dict[str, tuple]) -> dict:
    """period -> (approved, approved over 30 days, entitled to ES, issued in 1-3 days, *flags on entitled)."""
    out = {}
    for p, r in rows.items():
        counts, flags = r[:4], r[4:]
        out[p] = {m: (v, *flags) if m == "applications_expedited_entitled" else (v,) for m, v in zip(_T, counts)}
    return _cells(out)


def test_californias_timeliness_rates_are_computed_from_the_cf296_counts():
    # The 30-day rate is approved less approved over 30 days (county caused), over approved;
    # the expedited rate is benefits issued in 1-3 days over found entitled.
    rows = _by_period(build_panel(CA_TIMELINESS, "ca", _timeliness_cells({
        "2025-07": (200, 5, 80, 76), "2025-08": (0, 0, 10, 9), "2025-09": (100, None, 50, 48)}), AXIS))
    assert rows["2025-07"]["values"] == {"approved_timely_30d_pct": 97.5, "expedited_issued_1_3d_pct": 95.0}
    assert rows["2025-08"]["values"] == {"approved_timely_30d_pct": None, "expedited_issued_1_3d_pct": 90.0}
    # A missing count of late approvals is no rate, never 100 percent.
    assert rows["2025-09"]["values"] == {"approved_timely_30d_pct": None, "expedited_issued_1_3d_pct": 96.0}
    assert CA_TIMELINESS.source == "panel" and sorted(CA_TIMELINESS.inputs()) == sorted(_T)


def test_a_break_on_a_count_a_timeliness_rate_reads_sets_the_months_before_it_aside():
    # Built from the flag the panel carries: were a measure a rate is computed from to start a
    # new series in July 2025, the months before it would not be drawn.
    cells = _timeliness_cells({"2025-06": (100, 1, 50, 48), "2025-07": (100, 2, 50, 47, "series_break"),
                               "2025-08": (100, 3, 50, 46)})
    panel = build_panel(CA_TIMELINESS, "ca", cells, AXIS)
    rows = _by_period(panel)
    assert panel["breaks"] == ["2025-07"]
    assert not rows["2025-06"]["drawn"] and rows["2025-06"]["segment"] == "before_series_break"
    assert rows["2025-07"]["drawn"] and rows["2025-08"]["drawn"]


def test_the_latest_months_cohorts_are_incomplete_and_the_axis_start_is_the_panels_own():
    spec = PanelSpec(id="xx_c", source="panel", kind="lines", unit="percent", period="month", month_meaning="cohort",
                     series=("a",), table=(), axis_start="2024-07", incomplete_last=2)
    cells = _cells({"2024-06": {"a": (1,)}, "2024-07": {"a": (2,)}, "2025-05": {"a": (3,)}, "2025-06": {"a": (4, "partial_month")},
                    "2025-07": {"a": (5,)}})
    panel = build_panel(spec, "xx", cells, AXIS)
    rows = _by_period(panel)
    assert panel["axis_start"] == "2024-07" and "2024-06" not in rows
    # The latest two months are June and July; the partial June is not drawn, and May is complete.
    assert [p for p, r in rows.items() if r["incomplete"]] == ["2025-07"]


def test_weeks_are_kept_by_their_last_day_and_counts_are_whole():
    spec = PanelSpec(id="xx_w", source="xx_table", kind="lines", unit="percent", period="week", month_meaning="report",
                     series=("t_pct",), table=("t", "u"), computed=(Computed("t_pct", ("t", "u"), _share("t", ("t", "u"))),),
                     counts=("t", "u"))
    table = pl.DataFrame({
        "source_unit_id": ["xx:state"] * 4, "period_type": ["week"] * 4,
        "period_start": [date(2024, 12, 30), date(2024, 12, 30), date(2024, 12, 23), date(2024, 12, 23)],
        "period_end": [date(2025, 1, 5), date(2025, 1, 5), date(2024, 12, 29), date(2024, 12, 29)],
        "measure": ["t", "u", "t", "u"], "value": [90.0, 10.0, 80.0, 20.0], "flags": [["state_total"]] * 4,
    })
    cells, ends = mechanism._cells_from_table(table, "xx", spec, ["t", "u"])
    panel = build_panel(spec, "xx", cells, AXIS, ends=ends)
    # The week ending 5 January 2025 is on the axis; the one ending 29 December 2024 is not.
    assert [(r["period"], r["period_end"]) for r in panel["rows"]] == [("2024-12-30", "2025-01-05")]
    assert panel["rows"][0]["values"] == {"t_pct": 90.0, "t": 90, "u": 10}
    bad = table.with_columns(pl.lit(90.5).alias("value"))
    with pytest.raises(MechanismError, match="not a whole count"):
        mechanism._cells_from_table(bad, "xx", spec, ["t", "u"])


def test_a_note_for_a_panel_the_state_lacks_is_refused():
    with pytest.raises(MechanismError, match="la_closurez"):
        mechanism.build_mechanism("la", pl.DataFrame(), {}, AXIS, {"la_closurez": ["typo"]})


def test_the_dictionary_refuses_a_panel_value_with_no_gloss(monkeypatch):
    from snap_panel.site import data

    spec = PanelSpec(id="xx_g", source="panel", kind="lines", unit="count", period="month", month_meaning="report",
                     series=("brand_new_value",), table=())
    monkeypatch.setitem(mechanism.PANELS, "xx", (spec,))
    panel = pl.DataFrame(schema={"flags": pl.List(pl.Utf8), "measure": pl.Utf8})
    with pytest.raises(SiteDataError, match="brand_new_value"):
        data.build_dictionary(panel)


# --- the real panel ---------------------------------------------------------------

REAL = PANEL_DIR / "panel.parquet"
real = pytest.mark.skipif(not REAL.exists() or not (INTERIM_DIR / "nc_mechanism.parquet").exists(),
                          reason="data/panel/panel.parquet or the mechanism tables not built")


@pytest.fixture(scope="module")
def inputs():
    from snap_panel.site import commands

    return commands.load_inputs()


@pytest.fixture(scope="module")
def blocks(inputs):
    inp = inputs
    national = build_national(inp)
    build_dictionary(inp.panel)
    return {st: {p["id"]: p for p in build_state(inp, st, national)[0]["mechanism"]} for st in ("la", "ca", "nc", "sc")}


@real
def test_only_the_three_states_have_panels(blocks):
    assert blocks["sc"] == {}
    assert list(blocks["la"]) == ["la_closures", "la_applications"]
    assert list(blocks["ca"]) == ["ca_applications", "ca_flows", "ca_renewals", "ca_timeliness"]
    assert list(blocks["nc"]) == ["nc_timeliness"]


@real
def test_louisiana_closures(blocks):
    p = blocks["la"]["la_closures"]
    rows = _by_period(p)
    # fy2026_FS_Closures.pdf page 5, "February Report - Closures Effective MARCH 2026", read by eye:
    # "State Total 33,335", "Earned Income Total 791", "Unearned Income Total 351", "Other Eligibility
    # Total 13,013", "Procedural Reasons Total 18,434 55.30%", "Sanction Reasons Total 4", "Other
    # Reasons Total 742", "Failure to complete SR 123", "ABAWD ... 20 Hrs/Week 0".
    v = rows["2026-03"]["values"]
    assert (v["closures_total"], v["closures_earned_income_total"], v["closures_unearned_income_total"]) == (33335, 791, 351)
    assert (v["closures_other_eligibility_total"], v["closures_procedural_total"], v["closures_sanction_total"]) == (13013, 18434, 4)
    assert v["closures_other_reasons_total"] == 742 and v["closures_failed_simplified_report"] == 123
    assert v["closures_abawd_work_requirement"] == 0
    assert v["procedural_share_pct"] == pytest.approx(55.30, abs=0.005)
    assert p["series"][0] == "closures_procedural_total"  # the stack's base
    assert p["month_meaning"] == "effective" and "closure_effective_month" in p["flags"]
    # The page printed twice; the storm footnote; the move to the Department of Health is no break.
    assert [r["period"] for r in p["rows"] if not r["drawn"]] == ["2025-12", "2026-02"]
    assert all("source_defect" in rows[m]["flags"] for m in ("2025-12", "2026-02"))
    assert "redets_extended_storm" in rows["2026-09"]["flags"] and rows["2026-09"]["drawn"]
    assert p["breaks"] == [] and rows["2025-09"]["segment"] == "series" and rows["2025-10"]["segment"] == "series"
    # The three pages the two departments date a month apart: drawn as printed, and flagged. Pages 11,
    # 10 and 9, effective September, October and November 2025, print "State Total 26,468", "23,539"
    # and "23,254".
    disputed = [r["period"] for r in p["rows"] if "effective_month_disputed" in r["flags"]]
    assert disputed == ["2025-09", "2025-10", "2025-11"] and all(rows[m]["drawn"] for m in disputed)
    assert [rows[m]["values"]["closures_total"] for m in disputed] == [26468, 23539, 23254]


@real
def test_louisiana_applications(blocks):
    rows = _by_period(blocks["la"]["la_applications"])
    # August 2025: certified 17,182, rejected 15,316, rate 53%.
    v = rows["2025-08"]["values"]
    assert (v["applications_certified"], v["applications_rejected"]) == (17182, 15316)
    assert v["certification_rate_pct"] == pytest.approx(100 * 17182 / (17182 + 15316))


@real
def test_california_cf296_panels_start_in_july_2025(blocks):
    for pid in ("ca_applications", "ca_flows", "ca_timeliness"):
        p = blocks["ca"][pid]
        first = next(r for r in p["rows"] if r["drawn"])
        assert first["period"] == "2025-07", pid
        before = [r for r in p["rows"] if r["period"] < "2025-07"]
        assert before and all(not r["drawn"] and r["missing_units"] == ["ca:01"] for r in before), pid  # Alameda
    # The caseload and applications run through the July 2025 form change (decided 2026-12-04); the
    # months before it are not drawn because Alameda did not report, not because of a break.
    assert blocks["ca"]["ca_flows"]["breaks"] == [] and blocks["ca"]["ca_applications"]["breaks"] == []
    assert all(r["segment"] == "series" for pid in ("ca_applications", "ca_flows") for r in blocks["ca"][pid]["rows"])
    v = _by_period(blocks["ca"]["ca_flows"])["2025-07"]["values"]
    assert v["net_flow"] == v["cases_added"] - v["closures"]


@real
def test_california_renewal_cohorts(blocks):
    p = blocks["ca"]["ca_renewals"]
    rows = _by_period(p)
    assert p["axis_start"] == "2024-07" and p["rows"][0]["period"] == "2024-07"
    # Every chart starts at its first drawn month; the rows before it stay for the table.
    starts = {pid: q["axis_start"] for st in ("la", "ca", "nc") for pid, q in blocks[st].items()}
    # Louisiana from the page's axis start since its SFY 2025 files were parsed (2026-10-24).
    assert starts == {"la_closures": "2025-01", "la_applications": "2025-01", "ca_applications": "2025-07", "ca_flows": "2025-07",
                      "ca_renewals": "2024-07", "ca_timeliness": "2025-07", "nc_timeliness": "2025-07"}
    assert blocks["ca"]["ca_flows"]["rows"][0]["period"] == "2025-01"
    assert not rows["2026-01"]["drawn"] and rows["2026-01"]["missing_units"] == ["ca:39"]  # San Joaquin
    # June 2026 is not drawn (Contra Costa's row is a source defect), nor March 2025 and March
    # 2026 (Sacramento's rows print Ventura's); February stays complete.
    for period in ("2025-03", "2026-03", "2026-06"):
        assert not rows[period]["drawn"] and rows[period]["flags"] == ["source_defect"], period
    assert [r["period"] for r in p["rows"] if r["incomplete"]] == ["2026-04", "2026-05"]
    # In the cohorts drawn, 25 to 32 percent did not submit and 7.4 to 10.0 percent of submitters were found ineligible.
    drawn = [r["values"] for r in p["rows"] if r["drawn"]]
    assert all(24.5 <= v["not_submitted_share_pct"] <= 32.5 for v in drawn)
    assert all(7.0 <= v["ineligible_share_pct"] <= 10.5 for v in drawn)


@real
def test_california_timeliness_is_computed_from_the_cf296_cells(blocks):
    p = blocks["ca"]["ca_timeliness"]
    rows = _by_period(p)
    assert p["source"] == "ca:state" and p["breaks"] == []
    # CF296 July 2025 and Ongoing.xlsx (archived 2026-12-03), sheet Data_External, the Statewide
    # rows' TOTAL (C) cells, read from the workbook: Cell 6 "2.a. Applications approved", Cell 9
    # "2.a.1) Applications approved in over 30 days (CWD caused)", Cell 30 "3.a. Found entitled to
    # ES", Cell 33 "3.a.1) Benefits issued in 1-3 days". July 2025: 110,809, 1,694, 59,634, 57,230.
    # June 2026: 96,644, 1,354, 47,602, 46,013 (the dashboard prints January's 30-day rate, 98.58).
    for month, (approved, late, entitled, issued) in {"2025-07": (110809, 1694, 59634, 57230),
                                                      "2026-06": (96644, 1354, 47602, 46013)}.items():
        v = rows[month]["values"]
        assert v["approved_timely_30d_pct"] == pytest.approx(100 * (approved - late) / approved), month
        assert v["expedited_issued_1_3d_pct"] == pytest.approx(100 * issued / entitled), month
    assert rows["2026-06"]["values"]["approved_timely_30d_pct"] == pytest.approx(98.599, abs=0.001)
    assert "shutdown_nov2025" in rows["2025-11"]["flags"] and rows["2025-11"]["drawn"]


@real
def test_california_timeliness_labels_and_note_say_what_each_rate_counts(blocks, inputs):
    from snap_panel.site.pages import build_flows

    doc = {"source_id": "ca", "name": "California", "mechanism": list(blocks["ca"].values()), "units": [], "waiver": {}}
    p = next(q for q in build_flows(doc, inputs.notes["ca"], {})["panels"] if q["id"] == "ca_timeliness")
    assert p["labels"] == {"approved_timely_30d_pct": "Approved without a county delay past 30 days",
                           "expedited_issued_1_3d_pct": "Expedited, benefits issued in 1 to 3 days"}
    assert "found entitled to expedited service" in p["note"]


@real
def test_north_carolina_share_equals_what_the_state_publishes(blocks):
    nc = pl.read_parquet(INTERIM_DIR / "nc_mechanism.parquet").filter(
        (pl.col("source_unit_id") == "nc:state") & (pl.col("measure") == "apps_timely_all_pct"))
    published = {r["period_start"].isoformat(): r["value"] for r in nc.iter_rows(named=True)}
    p = blocks["nc"]["nc_timeliness"]
    assert len(p["rows"]) > 50
    for r in p["rows"]:
        assert r["values"]["timely_share_pct"] == pytest.approx(published[r["period"]], abs=0.006), r["period"]
