"""The mechanism panels' data (site/mechanism.py; docs/site/design.md, *Applications
and closures*): the rules on small made-up cells, then the real panel's
Louisiana, California and North Carolina blocks against figures read off the
sources."""

from datetime import date, timedelta
from pathlib import Path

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


def test_a_row_carries_the_files_its_figures_were_read_from():
    cells = {"2025-07": {"a": _Cell(30, [], ("h1", "2026-10-01")), "b": _Cell(70, [], ("h2", "2026-10-02"))},
             "2025-08": {"a": _Cell(30, [], ("h1", "2026-10-01")), "b": _Cell(None, [], ("h1", "2026-10-01")), "unread": _Cell(1, [], ("h9", "2026-10-09"))}}
    rows = _by_period(build_panel(SPEC, "xx", cells, AXIS))
    assert rows["2025-07"]["raw"] == [("h1", "2026-10-01"), ("h2", "2026-10-02")]
    assert rows["2025-08"]["raw"] == [("h1", "2026-10-01")]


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


def test_a_month_with_no_value_for_any_line_is_not_drawn():
    # September has a row for each line and no figure in either, and no flag says why. August has one of the two.
    panel = build_panel(SPEC, "xx", _cells({"2025-07": {"a": (30,), "b": (70,)}, "2025-08": {"a": (None,), "b": (65,)}, "2025-09": {"a": (None,), "b": (None,)}}), AXIS)
    rows = _by_period(panel)
    assert {p: r["drawn"] for p, r in rows.items()} == {"2025-07": True, "2025-08": True, "2025-09": False}
    # The chart starts at the first month drawn, so a series that opens with such a month starts after it.
    late = build_panel(SPEC, "xx", _cells({"2025-09": {"a": (None,), "b": (None,)}, "2025-10": {"a": (30,), "b": (70,)}}), AXIS)
    assert late["axis_start"] == "2025-10"


def test_a_defect_in_one_line_leaves_the_others_drawn():
    # b is wrong, so it and the share computed from it are null and a is drawn, whether the panel
    # nulled b or kept its printed value.
    for b in (None, 70):
        rows = _by_period(build_panel(SPEC, "xx", _cells({"2025-07": {"a": (30,), "b": (b, "source_defect")}}), AXIS))
        assert rows["2025-07"]["drawn"] and rows["2025-07"]["flags"] == ["source_defect"]
        assert rows["2025-07"]["values"] == {"a": 30, "b": None, "a_share_pct": None}


def test_a_defect_in_one_line_does_not_bring_back_a_month_held_back_for_another_reason():
    for other in ("partial_month", "suppressed", "before_series_break"):
        rows = _by_period(build_panel(SPEC, "xx", _cells({"2025-07": {"a": (30, other), "b": (None, "source_defect")}}), AXIS))
        assert not rows["2025-07"]["drawn"] and set(rows["2025-07"]["values"].values()) == {None}, other


def test_a_defect_in_one_part_of_a_stack_drops_the_month():
    spec = PanelSpec(id="xx_s", source="panel", kind="stacked", unit="count", period="month", month_meaning="report", series=("a", "b"), table=())
    rows = _by_period(build_panel(spec, "xx", _cells({"2025-07": {"a": (30,), "b": (None, "source_defect")}}), AXIS))
    assert not rows["2025-07"]["drawn"] and rows["2025-07"]["values"] == {"a": None, "b": None}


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


def test_the_axis_start_is_the_panels_own_and_no_cohort_is_marked_incomplete():
    spec = PanelSpec(id="xx_c", source="panel", kind="lines", unit="percent", period="month", month_meaning="cohort",
                     series=("a",), table=(), axis_start="2024-07")
    cells = _cells({"2024-06": {"a": (1,)}, "2024-07": {"a": (2,)}, "2025-05": {"a": (3,)}, "2025-06": {"a": (4, "partial_month")},
                    "2025-07": {"a": (5,)}})
    panel = build_panel(spec, "xx", cells, AXIS)
    rows = _by_period(panel)
    assert panel["axis_start"] == "2024-07" and "2024-06" not in rows
    # A CF 18 cohort is printed once its outcomes are all counted, so the latest is drawn like any other.
    assert rows["2025-07"]["drawn"] and not rows["2025-06"]["drawn"]
    assert all("incomplete" not in r for r in panel["rows"])


def test_the_page_draws_no_mechanism_point_hollow():
    # site/app.js draws a point hollow when it is marked `first`; the mechanism panels mark none.
    script = (Path(__file__).parents[1] / "site" / "app.js").read_text()
    points = script[script.index("lines: m.series.map("):]
    points = points[:points.index("})) })).reverse()")]
    assert "first:" not in points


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
    table = table.with_columns(pl.lit("h1").alias("raw_sha256"), pl.lit("2026-10-01").alias("vintage"))
    cells, ends = mechanism._cells_from_table(table, "xx", spec, ["t", "u"])
    panel = build_panel(spec, "xx", cells, AXIS, ends=ends)
    # The week ending 5 January 2025 is on the axis; the one ending 29 December 2024 is not.
    assert [(r["period"], r["period_end"]) for r in panel["rows"]] == [("2024-12-30", "2025-01-05")]
    assert panel["rows"][0]["values"] == {"t_pct": 90.0, "t": 90, "u": 10}
    bad = table.with_columns(pl.lit(90.5).alias("value"))
    with pytest.raises(MechanismError, match="not a whole count"):
        mechanism._cells_from_table(bad, "xx", spec, ["t", "u"])


@pytest.mark.parametrize("end, last_day", [("2025-12", date(2025, 12, 31)), ("2025-02", date(2025, 2, 28)), ("2024-02", date(2024, 2, 29))])
def test_a_week_belongs_to_the_axis_when_it_starts_by_the_last_day_of_its_last_month(end, last_day):
    spec = PanelSpec(id="xx_w", source="xx_table", kind="lines", unit="count", period="week", month_meaning="report", series=("t",), table=())
    starts = [last_day - timedelta(days=1), last_day, last_day + timedelta(days=1)]
    ends = {d.isoformat(): (d + timedelta(days=6)).isoformat() for d in starts}
    panel = build_panel(spec, "xx", _cells({p: {"t": (5,)} for p in ends}), {"start": end, "end": end}, ends=ends)
    assert [r["period"] for r in panel["rows"]] == [d.isoformat() for d in starts[:2]]


def test_a_panel_with_no_statewide_rows_is_refused(monkeypatch):
    # Every row of a panel's measures belongs to a county: the state's own row, which the panel draws, is gone.
    monkeypatch.setitem(mechanism.PANELS, "xx", (SPEC,))
    row = {"source_id": "xx", "month": "2025-07", "value": 1.0, "flags": [], "raw_sha256": "h1", "vintage": "2026-10-01"}
    panel = pl.DataFrame([{**row, "source_unit_id": u, "measure": m} for u in ("xx:01", "xx:state") for m in ("a", "b")], schema_overrides={"flags": pl.List(pl.Utf8)})
    assert [b["id"] for b in mechanism.build_mechanism("xx", panel, {}, AXIS)] == ["xx_test"]
    with pytest.raises(MechanismError, match=r"\[xx\] xx_test: no statewide rows for \['a', 'b'\]"):
        mechanism.build_mechanism("xx", panel.filter(pl.col("source_unit_id") != "xx:state"), {}, AXIS)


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
    # The three months LDH has published two ways: drawn as the July 2026 file prints them, and
    # flagged. Its pages 11, 10 and 9, effective September, October and November 2025, print "State
    # Total 26,468", "23,539" and "23,254".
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
def test_california_july_2026_draws_applications_and_approvals_without_denials(blocks):
    # The CF 296's Statewide row for July 2026: 183,020 received (H66), 104,019 approved. Imperial's
    # denials are on the wrong lines, and the state's hold them.
    row = _by_period(blocks["ca"]["ca_applications"])["2026-07"]
    assert row["drawn"] and row["flags"] == ["source_defect"]
    assert row["values"] == {"applications": 183020, "applications_approved": 104019, "denials": None,
                             "denials_procedural": None, "approval_rate_pct": None, "procedural_denial_share_pct": None}


@real
def test_california_july_2026_says_which_figure_is_wrong(real_site):
    panel = next(p for p in real_site["states/ca.json"]["flows"]["panels"] if p["id"] == "ca_applications")
    assert panel["row_notes"]["2026-07"] == ["The source's own figure is wrong (Denied)"]
    # A month with no line drawn names none, and the chart's own note says why July 2026 has a gap.
    assert panel["row_notes"]["2025-02"] == ["Not every county has a count this month", "The source's own figure is wrong"]
    assert panel["note"].endswith("Its denials for July 2026 are wrong and are not drawn.") and "Denied" not in panel["not_drawn"]


@real
def test_california_renewal_cohorts(blocks):
    p = blocks["ca"]["ca_renewals"]
    rows = _by_period(p)
    # Dated by the month the reports fell due (decided 2026-12-04): the FY 2024-25 file's first Report
    # Month, July 2024, is the March 2024 cohort, and the FY 2026-27 file's last, September 2026, May 2026's.
    assert p["axis_start"] == "2024-03" and p["rows"][0]["period"] == "2024-03" and p["rows"][-1]["period"] == "2026-05"
    assert p["month_meaning"] == "cohort"
    # Every chart starts at its first drawn month; the rows before it stay for the table.
    starts = {pid: q["axis_start"] for st in ("la", "ca", "nc") for pid, q in blocks[st].items()}
    # Louisiana from the page's axis start since its SFY 2025 files were parsed (2026-10-24).
    assert starts == {"la_closures": "2025-01", "la_applications": "2025-01", "ca_applications": "2025-07", "ca_flows": "2025-07",
                      "ca_renewals": "2024-03", "ca_timeliness": "2025-07", "nc_timeliness": "2025-07"}
    assert blocks["ca"]["ca_flows"]["rows"][0]["period"] == "2025-01"
    # San Joaquin did not report in Report Month January 2026, the September 2025 cohort.
    assert not rows["2025-09"]["drawn"] and rows["2025-09"]["missing_units"] == ["ca:39"]
    # The twelve faulty county rows, by Report Month: Fresno's January 2025, Madera's and Mariposa's January 2026, Sacramento's March 2025 and March 2026, Merced's May
    # and December 2025, Alpine's October 2025, Contra Costa's June, July and September 2026, Glenn's September 2026. Each is its cohort four months earlier.
    defects = ("2024-09", "2024-11", "2025-01", "2025-06", "2025-08", "2025-09", "2025-11", "2026-02", "2026-03", "2026-05")
    assert [r["period"] for r in p["rows"] if not r["drawn"]] == sorted((*defects, "2026-04"))
    for period in defects:
        assert "source_defect" in rows[period]["flags"], period
    # San Joaquin, Santa Barbara, Siskiyou and Ventura did not report in Report Month August 2026.
    assert rows["2026-04"]["missing_units"] == ["ca:39", "ca:42", "ca:47", "ca:56"]
    # The shutdown band falls on the cohort due in November 2025, and the July 2025 rule on July's.
    assert [r["period"] for r in p["rows"] if "shutdown_nov2025" in r["flags"]] == ["2025-11"]
    assert all("incomplete" not in r for r in p["rows"])
    # CF18FY25-26.xlsx, Data_Internal, Statewide rows read from the workbook, Cells 1 to 12, 19 and 20.
    # Row 7, Report Month July 2025 (the March 2025 cohort): due 222,338 + 184,038; submitted
    # 63,618 + 70,159 + 4,902 + 5,394 + 53,339 + 26,437 + 4,189 + 2,788 + 32,249 + 20,297 + 2,535 + 1,696.
    # Row 243, Report Month November 2025 (the July 2025 cohort): due 209,063 + 174,868; submitted
    # 57,449 + 64,321 + 5,628 + 5,774 + 50,190 + 28,914 + 4,329 + 3,475 + 30,622 + 18,057 + 2,968 + 2,022.
    assert rows["2025-03"]["values"]["renewals_due"] == 406376
    assert rows["2025-03"]["values"]["not_submitted_share_pct"] == pytest.approx(100 * (406376 - 287603) / 406376)
    assert rows["2025-07"]["values"]["renewals_due"] == 383931
    assert rows["2025-07"]["values"]["not_submitted_share_pct"] == pytest.approx(100 * (383931 - 273749) / 383931)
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
    for q in doc["mechanism"]:  # as site/data.py leaves them; a panel with no file says nothing of one
        for r in q["rows"]:
            r["archive_paths"] = []
    p = next(q for q in build_flows(doc, inputs.notes["ca"], {}, [])["panels"] if q["id"] == "ca_timeliness")
    assert p["files"] == [] and p["files_text"] is None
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
