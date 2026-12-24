import hashlib
import json
from pathlib import Path

import openpyxl
import pytest

from snap_panel.parse.ca_cf296 import FEDERAL_FUNDED, ITEMS, MEASURES, NEW, OLD, compare_with_dashboard, detect_layout, parse_cf296, parse_cf296_sheets, resolve_cells
from snap_panel.parse.common import ParseError, StateRow, check_unique

FIX = Path(__file__).parent / "fixtures"
ROLLING = FIX / "ca" / "CF296_2025-07_2026-07.xlsx"
FY2425 = FIX / "ca" / "CF296FY24-25_2024-09_2025-06.xlsx"
COUNTIES = FIX / "census" / "national_county2020_ca.txt"
CELL1 = 7  # 0-based column of Cell 1 (column H) in both layouts

# Fixture rows are the archive's for the first month kept (1-based, as Excel numbers them).
# Rolling file, Data_External: row 7 Statewide July 2025, row 7 + code for a county, row 66
# Statewide July 2026. Cell n is column 7 + n: Cell 1 H, 12 S, 18 Y, 100 DC, 109 DL, 132 EI.
# FY 2024-25, Data_External: row 6 Statewide September 2024, row 6 + code; row 65 Statewide
# June 2025. Cell n is column 7 + n: 1 H, 10 Q, 93 CV, 102 DE.


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _sheets(path: Path) -> tuple[list[list], list[list]]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return [list(r) for r in wb["Data_External"].iter_rows(values_only=True)], [list(r) for r in wb["Release Summary"].iter_rows(values_only=True)]
    finally:
        wb.close()


def _parse(data, release):
    return parse_cf296_sheets(data, release, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure and r.month == month]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def rolling():
    m = _meta(ROLLING)
    return parse_cf296(ROLLING.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def fy2425():
    m = _meta(FY2425)
    return parse_cf296(FY2425.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


@pytest.fixture
def rolling_sheets():
    return _sheets(ROLLING)


@pytest.fixture
def fy2425_sheets():
    return _sheets(FY2425)


def test_fixtures_are_the_archived_bytes_trimmed():
    for path in (ROLLING, FY2425):
        m = _meta(path)
        import hashlib

        assert hashlib.sha256(path.read_bytes()).hexdigest() == m["fixture_sha256"]
        assert m["from_archive"].startswith("data/raw/ca/")


# ---- the 2025-07 layout


def test_rolling_statewide_july_2025(rolling):
    # Row 7: H7 177,783; I7 100,938; J7 194,534; M7 110,809; P7 1,694; S7 73,700; V7 21,130;
    # Y7 52,570; AB7 918; AE7 10,025; AH7 67,913; AK7 59,634; AN7 57,230; AQ7 1,380; AT7 1,024;
    # AW7 8,279; AZ7 3,107,248; BI7 195,872; BR7 110,809; BS7 4,846; BT7 3,968; BU7 667; BV7 95;
    # BW7 116; CF7 34,491; CI7 43,387; CL7 3,303,120; CO7 3,256,261; CP7 5,502,496; CU7 28,581;
    # CZ7 18,278; DC7 196,527; DF7 911; DI7 3,106,593; DL7 146,406; DU7 142,297; DV7 30,444;
    # DW7 27,888; DX7 1,926; DY7 310; DZ7 320; EI7 4,109; EL7 2,053.
    expected = {
        "applications": 177783, "applications_online": 100938, "applications_disposed": 194534,
        "applications_approved": 110809, "applications_approved_over_30d": 1694,
        "denials": 73700, "denials_ineligible": 21130, "denials_procedural": 52570, "denials_over_30d": 918,
        "applications_withdrawn": 10025,
        "applications_expedited": 67913, "applications_expedited_entitled": 59634,
        "applications_expedited_issued_1_3d": 57230, "applications_expedited_issued_4_7d": 1380,
        "applications_expedited_issued_over_7d": 1024, "applications_expedited_not_entitled": 8279,
        "cases_brought_forward": 3107248, "cases_added": 195872, "cases_added_approved": 110809,
        "cases_added_approved_overdue_federal": 4846, "cases_added_approved_overdue_1_30d": 3968,
        "cases_added_approved_overdue_31_60d": 667, "cases_added_approved_overdue_61_90d": 95,
        "cases_added_approved_overdue_91d_plus": 116,
        "cases_added_reinstated": 34491, "cases_added_other": 43387,
        "cases_open": 3303120, "cases_open_federal": 3256261, "persons_federal_cases": 5502496,
        "cases_open_federal_state": 28581, "cases_open_state": 18278,
        "closures": 196527, "closures_es_incomplete_application": 911, "cases_end_of_month": 3106593,
        "recertifications": 146406, "recertifications_continued": 142297,
        "recertifications_continued_overdue_federal": 30444, "recertifications_continued_overdue_1_30d": 27888,
        "recertifications_continued_overdue_31_60d": 1926, "recertifications_continued_overdue_61_90d": 310,
        "recertifications_continued_overdue_91d_plus": 320,
        "recertifications_ineligible": 4109, "recertifications_overdue": 2053,
    }
    assert set(expected) == set(MEASURES)
    for measure, value in expected.items():
        r = _one(rolling, "ca:state", measure, "2025-07")
        assert r.value == value, measure
        assert r.county_fips is None and r.source_unit_name == "Statewide"
    # The identities close, so no total is flagged.
    assert not [r for r in rolling if "component_mismatch" in r.flags]


def test_rolling_counties_and_zero_is_a_value(rolling):
    # Los Angeles (code 19), row 26: H26 47,248; S26 17,451; Y26 11,922; DC26 61,343; DL26 43,753; EI26 951.
    la = _one(rolling, "ca:19", "applications", "2025-07")
    assert la.value == 47248 and la.county_fips == "06037" and la.source_unit_name == "Los Angeles"
    assert _one(rolling, "ca:19", "denials", "2025-07").value == 17451
    assert _one(rolling, "ca:19", "denials_procedural", "2025-07").value == 11922
    assert _one(rolling, "ca:19", "closures", "2025-07").value == 61343
    assert _one(rolling, "ca:19", "recertifications", "2025-07").value == 43753
    assert _one(rolling, "ca:19", "recertifications_ineligible", "2025-07").value == 951
    # Alpine (code 02), row 9: H9 3, M9 3, S9 0, AE9 0, DC9 3. A printed 0 is a value.
    assert _one(rolling, "ca:02", "applications", "2025-07").value == 3
    assert _one(rolling, "ca:02", "applications_approved", "2025-07").value == 3
    assert _one(rolling, "ca:02", "denials", "2025-07").value == 0
    assert _one(rolling, "ca:02", "denials", "2025-07").flags == ()
    assert _one(rolling, "ca:02", "closures", "2025-07").value == 3
    # Statewide July 2026, row 66: H66 183,020; DC66 179,112. Its denials (S66 67,477; Y66 48,025)
    # hold Imperial's, printed one item down, and are null (test_denials_printed_one_item_down...).
    assert _one(rolling, "ca:state", "applications", "2026-07").value == 183020
    assert _one(rolling, "ca:state", "denials", "2026-07").value is None
    # Los Angeles July 2026, row 85, whose own denials are kept.
    assert _one(rolling, "ca:19", "denials", "2026-07").value == 16073  # S85
    assert _one(rolling, "ca:state", "closures", "2026-07").value == 179112


# What a row whose denials are printed one item down has wrong.
MOVED = ("applications_disposed", "denials", "denials_ineligible", "denials_procedural", "denials_over_30d")

# The four measures whose count steps at the July 2025 form and stays there (decided
# 2026-12-08). Recertifications disposed of and continued rise as they do every July, the
# caseload carries through, and the measures that begin in July 2025 have no earlier level.
BROKEN_IN_JULY_2025 = {
    "applications_expedited", "applications_expedited_not_entitled",
    "recertifications_ineligible", "recertifications_overdue",
}


def test_rolling_shape_and_flags(rolling):
    check_unique(rolling)
    assert {r.month for r in rolling} == {"2025-07", "2026-07"}
    assert len({r.source_unit_id for r in rolling}) == 59
    assert len(rolling) == 2 * 59 * len(MEASURES)
    assert {r.source_id for r in rolling} == {"ca"} and {r.state_fips for r in rolling} == {"06"}
    assert {r.vintage for r in rolling} == {_meta(ROLLING)["fetch_date"]} and {r.raw_sha256 for r in rolling} == {_meta(ROLLING)["raw_sha256"]}
    parts = {i.measure: i.part for i in ITEMS}
    for r in rolling:
        own = tuple(f for f in r.flags if f != "state_total")
        funded = ("includes_state_funded",) if parts[r.measure] in ("C", "D") and r.measure not in FEDERAL_FUNDED else ()
        if r.month == "2026-07" and r.source_unit_id in ("ca:13", "ca:state") and r.measure in MOVED + ("applications_withdrawn",):
            assert own == ("source_defect",) and r.value is None, r  # Imperial's denials, one item down
        elif r.month == "2025-07" and r.measure in BROKEN_IN_JULY_2025:
            assert own == (*funded, "series_break"), r
        else:
            assert own == funded, r
        assert ("state_total" in r.flags) == (r.source_unit_id == "ca:state")
    assert not any("partial_month" in r.flags or "not_reported" in r.flags for r in rolling)


def test_caseload_counts_carry_state_funded(rolling, fy2425):
    # Parts C and D count pure state (CFAP) cases. Statewide July 2025, row 7: Item 6 CL7 3,303,120
    # is CO7 3,256,261 pure federal + CU7 28,581 Federal/State + CZ7 18,278 pure state, and both
    # AZ7 3,107,248 + BI7 195,872 (Items 4 + 5) and DC7 196,527 + DI7 3,106,593 (Items 7 + 8) add
    # up to it. Item 5.a BR7 110,809 holds BL7 49 + BO7 706 State approvals, Item 9.a DU7 142,297
    # holds DO7 76 + DR7 444 and Item 9.b EI7 4,109 holds EF7 19; Item 9 DL7 146,406 is their sum.
    state = {m: _one(rolling, "ca:state", m, "2025-07").value for m in MEASURES}
    assert state["cases_open"] == 3303120 == 3256261 + 28581 + 18278
    assert (state["cases_open_federal"], state["cases_open_federal_state"], state["cases_open_state"]) == (3256261, 28581, 18278)
    assert state["cases_brought_forward"] + state["cases_added"] == 3107248 + 195872 == 3303120
    assert state["closures"] + state["cases_end_of_month"] == 196527 + 3106593 == 3303120
    assert (state["cases_added_approved"], state["recertifications_continued"], state["recertifications_ineligible"]) == (110809, 142297, 4109)
    assert state["recertifications"] == 146406 == 142297 + 4109
    including = {
        "cases_brought_forward", "cases_added", "cases_added_approved", "cases_added_reinstated", "cases_added_other",
        "cases_open", "cases_open_state", "closures", "closures_es_incomplete_application", "cases_end_of_month",
        "recertifications", "recertifications_continued", "recertifications_ineligible", "recertifications_overdue",
    }
    # Left without the flag: 6.a, 6.a.1 and 6.b, whose cases all have federally funded members, and
    # Items 5.a.1 and 9.a.1 with their aging rows, "with federal funding (derived from Cells 55,
    # 56, 58, 59)" and "(derived from Cells 110, 111, 113, 114)", the Federal and Fed/State columns.
    federal = {
        "cases_open_federal", "persons_federal_cases", "cases_open_federal_state",
        "cases_added_approved_overdue_federal", "cases_added_approved_overdue_1_30d", "cases_added_approved_overdue_31_60d",
        "cases_added_approved_overdue_61_90d", "cases_added_approved_overdue_91d_plus",
        "recertifications_continued_overdue_federal", "recertifications_continued_overdue_1_30d",
        "recertifications_continued_overdue_31_60d", "recertifications_continued_overdue_61_90d",
        "recertifications_continued_overdue_91d_plus",
    }
    assert including | federal == {i.measure for i in ITEMS if i.part in ("C", "D")} and not including & federal
    for rows in (rolling, fy2425):
        for r in rows:
            assert ("includes_state_funded" in r.flags) == (r.measure in including), r
    assert _one(rolling, "ca:state", "cases_open", "2025-07").flags == ("state_total", "includes_state_funded")
    assert _one(rolling, "ca:state", "recertifications", "2025-07").flags == ("state_total", "includes_state_funded")
    assert _one(rolling, "ca:state", "recertifications_ineligible", "2025-07").flags == ("state_total", "includes_state_funded", "series_break")
    assert _one(rolling, "ca:state", "closures", "2026-07").flags == ("state_total", "includes_state_funded")
    assert _one(rolling, "ca:19", "cases_added", "2026-07").flags == ("includes_state_funded",)
    assert _one(rolling, "ca:state", "cases_open_federal", "2025-07").flags == ("state_total",)
    assert _one(rolling, "ca:state", "recertifications_continued_overdue_federal", "2025-07").flags == ("state_total",)
    assert _one(rolling, "ca:19", "applications", "2026-07").flags == ()
    # The 2016-07 form counts the same way. Statewide September 2024, row 6: CE6 3,164,095 is
    # CH6 3,117,201 + CN6 27,557 + CS6 19,337.
    assert _one(fy2425, "ca:state", "cases_open", "2024-09").value == 3164095 == 3117201 + 27557 + 19337
    assert _one(fy2425, "ca:state", "cases_open", "2024-09").flags == ("state_total", "includes_state_funded", "partial_month")
    # A county that did not report keeps the flag on its empty rows (Alameda, row 7).
    assert _one(fy2425, "ca:01", "closures", "2024-09").flags == ("not_reported", "includes_state_funded", "partial_month")


# ---- the 2016-07 layout


def test_fy2425_statewide_september_2024(fy2425):
    # Row 6: H6 237,976; I6 157,039; J6 234,547; K6 116,851; N6 4,369; Q6 105,331; T6 34,056; W6 71,275;
    # Z6 2,652; AC6 12,365; AF6 234,547; AI6 61,980; AL6 57,032; AO6 1,728; AR6 3,220; AU6 172,567;
    # AX6 2,967,433; BG6 196,662; BP6 116,851; BY6 28,076; CB6 45,523; CE6 3,164,095; CH6 3,117,201;
    # CI6 5,368,220; CN6 27,557; CS6 19,337; CV6 214,613; CY6 1,458; DB6 2,949,482; DE6 107,121;
    # DN6 106,193; DW6 928; DZ6 4,986.
    expected = {
        "applications": 237976, "applications_online": 157039, "applications_disposed": 234547,
        "applications_approved": 116851, "applications_approved_over_30d": 4369,
        "denials": 105331, "denials_ineligible": 34056, "denials_procedural": 71275, "denials_over_30d": 2652,
        "applications_withdrawn": 12365,
        "applications_expedited": 234547, "applications_expedited_entitled": 61980,
        "applications_expedited_issued_1_3d": 57032, "applications_expedited_issued_4_7d": 1728,
        "applications_expedited_issued_over_7d": 3220, "applications_expedited_not_entitled": 172567,
        "cases_brought_forward": 2967433, "cases_added": 196662, "cases_added_approved": 116851,
        "cases_added_reinstated": 28076, "cases_added_other": 45523,
        "cases_open": 3164095, "cases_open_federal": 3117201, "persons_federal_cases": 5368220,
        "cases_open_federal_state": 27557, "cases_open_state": 19337,
        "closures": 214613, "closures_es_incomplete_application": 1458, "cases_end_of_month": 2949482,
        "recertifications": 107121, "recertifications_continued": 106193,
        "recertifications_ineligible": 928, "recertifications_overdue": 4986,
    }
    assert set(expected) == {i.measure for i in ITEMS if i.old is not None}
    for measure, value in expected.items():
        assert _one(fy2425, "ca:state", measure, "2024-09").value == value, measure
    # The overdue aging items exist only in the 2025-07 form.
    assert not any(r.measure.endswith(("_overdue_federal", "_1_30d", "_31_60d", "_61_90d", "_91d_plus")) for r in fy2425)
    assert len(fy2425) == 2 * 59 * 33


def test_fy2425_not_reporting_county_and_partial_months(fy2425):
    # Release Summary says "Not reporting: Alameda" for both months; Alameda's rows (7 and 66) are blank.
    for month in ("2024-09", "2025-06"):
        r = _one(fy2425, "ca:01", "applications", month)
        assert r.value is None and r.flags == ("not_reported", "partial_month")
        assert all("partial_month" in r.flags for r in fy2425 if r.month == month)
    # Statewide is the sum of the 57 reporting counties, so it is checked and not flagged.
    assert _one(fy2425, "ca:state", "applications", "2024-09").flags == ("state_total", "partial_month")
    assert not [r for r in fy2425 if "component_mismatch" in r.flags]
    # Statewide June 2025, row 65: H65 180,818; W65 48,665; CV65 198,687; DE65 110,164. Its denials
    # (Q65 72,826) hold Siskiyou's, counted twice, and are null.
    assert _one(fy2425, "ca:state", "applications", "2025-06").value == 180818
    assert _one(fy2425, "ca:state", "denials", "2025-06").value is None
    assert _one(fy2425, "ca:state", "denials_procedural", "2025-06").value == 48665
    assert _one(fy2425, "ca:state", "closures", "2025-06").value == 198687
    assert _one(fy2425, "ca:state", "recertifications", "2025-06").value == 110164
    # Los Angeles June 2025, row 84: H84 48,923; Q84 18,129; CV84 61,326; DE84 31,447.
    assert _one(fy2425, "ca:19", "applications", "2025-06").value == 48923
    assert _one(fy2425, "ca:19", "denials", "2025-06").value == 18129
    assert _one(fy2425, "ca:19", "closures", "2025-06").value == 61326
    assert _one(fy2425, "ca:19", "recertifications", "2025-06").value == 31447
    # Marin (code 21) September 2024, row 27: AY27 to BA27 hold "#REF!", in Item 4A which is
    # not carried; H27 678 and CV27 626 are read as usual.
    assert _one(fy2425, "ca:21", "applications", "2024-09").value == 678
    assert _one(fy2425, "ca:21", "closures", "2024-09").value == 626
    assert not any("series_break" in r.flags for r in fy2425)


def _december_2020():
    return _sheets(FIX / "ca" / "CF296FY20-21_2020-12.xlsx")


def test_plumas_december_2020_is_null_and_the_state_with_it():
    path = FIX / "ca" / "CF296FY20-21_2020-12.xlsx"
    m = _meta(path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == m["fixture_sha256"]
    rows = parse_cf296(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    # Plumas row 38: H 100, I 58, J 173, its December 2021 row's. Statewide row 6 is built from it.
    null = [r for r in rows if "source_defect" in r.flags]
    assert {r.source_unit_id for r in null} == {"ca:32", "ca:state"} and all(r.value is None for r in null)
    assert len(null) == 2 * len({r.measure for r in rows})  # every measure of both rows
    assert _one(rows, "ca:32", "cases_open", "2020-12").flags == ("source_defect", "includes_state_funded")
    assert _one(rows, "ca:state", "cases_open", "2020-12").flags == ("state_total", "source_defect", "includes_state_funded")
    # Placer row 37: H 1,032, J 711.
    assert _one(rows, "ca:31", "applications", "2020-12").value == 1032
    assert _one(rows, "ca:31", "applications_disposed", "2020-12").value == 711


def test_plumas_named_row_printing_other_values_refuses():
    data, release = _december_2020()
    data[37][7] = 126  # Cell 1, as a corrected re-release might print it
    with pytest.raises(ParseError, match=r"row 38: Plumas 2020-12 is named in DEFECT_ROWS with Cells 1 and 2 \(100, 58\), but prints \(126, 58\)"):
        _parse(data, release)


def _fixture(name):
    path = FIX / "ca" / name
    m = _meta(path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == m["fixture_sha256"]
    return parse_cf296(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


CF296_WRONG = "CF296_2025-08_2026-02_2026-05_2026-07.xlsx"


@pytest.fixture(scope="module")
def wrong_items():
    return _fixture(CF296_WRONG)


def _defects(rows, month):
    """unit -> the measures null with source_defect in the month."""
    out = {}
    for r in rows:
        if r.month == month and "source_defect" in r.flags:
            assert r.value is None, r
            out.setdefault(r.source_unit_id, set()).add(r.measure)
    return out


def test_wrong_federal_persons_are_null_and_the_state_with_them(wrong_items):
    # Santa Barbara August 2025, row 49: CP49 34,340 persons, its CO49 34,197 + CU49 143 cases.
    # Yolo February 2026, row 123: CP123 21,668, with CL123 19,083 cases open.
    persons = {"persons_federal_cases"}
    assert _defects(wrong_items, "2025-08") == {"ca:42": persons, "ca:state": persons}
    assert _defects(wrong_items, "2026-02") == {"ca:57": persons, "ca:state": persons}
    assert _one(wrong_items, "ca:42", "cases_open", "2025-08").value == 34436
    assert _one(wrong_items, "ca:57", "cases_open", "2026-02").value == 19083
    assert _one(wrong_items, "ca:state", "cases_open", "2025-08").value == 3284025  # CL7
    # Siskiyou December 2022, row 53: CI53 88,576 persons in CE53 5,176 cases.
    siskiyou = _fixture("CF296FY22-23_2022-12.xlsx")
    assert _defects(siskiyou, "2022-12") == {"ca:47": persons, "ca:state": persons}
    assert _one(siskiyou, "ca:47", "cases_open", "2022-12").value == 5176
    assert _one(siskiyou, "ca:state", "cases_open", "2022-12").value == 2959306  # CE6


def test_san_diegos_repeated_recertifications_are_null(wrong_items):
    # San Diego May 2026, row 162: DU162 188 continuing = EI162 188 ineligible, DL162 376 their
    # sum, DV162 1,286 continued late. The ineligible and the late ones are kept.
    recerts = {"recertifications", "recertifications_continued"}
    assert _defects(wrong_items, "2026-05") == {"ca:37": recerts, "ca:state": recerts}
    assert _one(wrong_items, "ca:37", "recertifications_ineligible", "2026-05").value == 188
    assert _one(wrong_items, "ca:37", "recertifications_continued_overdue_federal", "2026-05").value == 1286
    assert _one(wrong_items, "ca:state", "recertifications_ineligible", "2026-05").value == 2467  # EI125
    assert _one(wrong_items, "ca:37", "recertifications", "2026-05").flags == ("source_defect", "includes_state_funded")


def test_denials_printed_one_item_down_are_null(wrong_items):
    # Imperial July 2026, row 197: V197 371 = Y197 104 + AB197 267, S197 475, J197 1,302, AE197 6.
    # Applications (H197 1,263) and approvals (M197 821) are kept, and the state's (M184 104,019).
    imperial = set(MOVED) | {"applications_withdrawn"}
    assert _defects(wrong_items, "2026-07") == {"ca:13": imperial, "ca:state": imperial}
    assert _one(wrong_items, "ca:13", "applications", "2026-07").value == 1263
    assert _one(wrong_items, "ca:13", "applications_approved", "2026-07").value == 821
    assert _one(wrong_items, "ca:state", "applications_approved", "2026-07").value == 104019
    # Siskiyou May 2025, row 53: T53 72 = W53 22 + Z53 50. AC53 19 withdrawn is kept, and AC6 10,008.
    siskiyou = _fixture("CF296FY24-25_2025-05.xlsx")
    assert _defects(siskiyou, "2025-05") == {"ca:47": set(MOVED), "ca:state": set(MOVED)}
    assert _one(siskiyou, "ca:47", "applications_withdrawn", "2025-05").value == 19
    assert _one(siskiyou, "ca:state", "applications_withdrawn", "2025-05").value == 10008
    # Tehama October 2021, row 58: T58 218 = W58 29 + Z58 189. The Statewide J6 is "*", which stays suppressed.
    tehama = _fixture("CF296FY21-22_2021-10.xlsx")
    assert _defects(tehama, "2021-10") == {"ca:52": set(MOVED), "ca:state": set(MOVED) - {"applications_disposed"}}
    assert _one(tehama, "ca:state", "applications_disposed", "2021-10").flags == ("state_total", "suppressed")
    assert _one(tehama, "ca:52", "applications_approved", "2021-10").value == 280
    assert _one(tehama, "ca:52", "applications_withdrawn", "2021-10").value == 12  # AC58
    # Del Norte September 2023, row 73: T73 45 = W73 17 + Z73 28. Q73 is "*", which stays suppressed.
    del_norte = _fixture("CF296FY23-24_2023-07_2023-09.xlsx")
    assert _defects(del_norte, "2023-09") == {"ca:08": set(MOVED) - {"denials"}, "ca:state": set(MOVED)}
    assert _one(del_norte, "ca:08", "denials", "2023-09").flags == ("suppressed",)
    assert _one(del_norte, "ca:state", "applications_approved", "2023-09").value == 115759  # K65


def test_denials_counted_twice_are_null_and_sound_procedural_ones_kept(fy2425):
    # In each row Item 3 (AF) = approved (K) + 2.b.1 (T) + withdrawn (AC), and Item 2 (J) is higher by 2.b.2 (W).
    # W is the procedural denials and is kept, but for Tuolumne's and Stanislaus's of 2022, where it is the ineligible ones.
    doubled = {"applications_disposed", "denials", "denials_ineligible"}
    all_wrong = doubled | {"denials_procedural"}
    # Siskiyou April 2022, row 53: AF 323 = 203 + 112 + 8 withdrawn (AC is "*"), J 399, W 76. Q is "*", which stays suppressed.
    april = _fixture("CF296FY21-22_2022-04.xlsx")
    assert _defects(april, "2022-04") == {"ca:47": doubled - {"denials"}, "ca:state": doubled}
    assert _one(april, "ca:47", "denials", "2022-04").flags == ("suppressed",)
    assert _one(april, "ca:47", "denials_procedural", "2022-04").value == 76
    fy2223 = _fixture("CF296FY22-23_2022-08_2022-09_2022-11_2023-01.xlsx")
    # August 2022: Colusa row 12, AF 134 = 87 + 41 + 6, J 166, W 32; Shasta row 51, AF 1,757 = 907 + 808 + 42, J 2,401, W 644.
    assert _defects(fy2223, "2022-08") == {"ca:06": doubled, "ca:45": doubled, "ca:state": doubled}
    # September 2022: Tuolumne row 120, AF 373 = 203 + 146 + 24, J 421, W 48. Shasta's row 110 (T 786) is kept.
    assert _defects(fy2223, "2022-09") == {"ca:55": all_wrong, "ca:state": all_wrong}
    assert _one(fy2223, "ca:45", "denials_ineligible", "2022-09").value == 786
    # November 2022: Madera row 144, AF 1,057 = 634 + 330 + 93, J 1,244, W 187; Stanislaus row 174,
    # AF 3,734 = 1,952 + 1,607 + 175, J 4,302, W 568.
    assert _defects(fy2223, "2022-11") == {"ca:20": doubled, "ca:50": all_wrong, "ca:state": all_wrong}
    kept = [_one(fy2223, u, "denials_procedural", m).value for u, m in (("ca:06", "2022-08"), ("ca:45", "2022-08"), ("ca:20", "2022-11"))]
    assert kept == [32, 644, 187]
    assert _one(fy2223, "ca:state", "applications", "2022-08").value == 280086  # H6
    # Stanislaus December 2023, row 56: AF 3,080 = 1,720 + 1,213 + 147, J 3,795, W 715. The Statewide J6 is "*".
    fy2324 = _fixture("CF296FY23-24_2023-12.xlsx")
    assert _defects(fy2324, "2023-12") == {"ca:50": doubled, "ca:state": doubled - {"applications_disposed"}}
    assert _one(fy2324, "ca:state", "applications_disposed", "2023-12").flags == ("state_total", "suppressed")
    # Siskiyou February 2025, row 53: AF 312 = 175 + 112 + 25, J 407, W 95. June, row 112: AF 257 = 159 + 85 + 13, J 308, W 51.
    february = _fixture("CF296FY24-25_2025-02.xlsx")
    for rows, month, procedural in ((february, "2025-02", 95), (fy2425, "2025-06", 51)):
        assert _defects(rows, month) == {"ca:47": doubled, "ca:state": doubled}
        assert _one(rows, "ca:47", "denials_procedural", month).value == procedural


def test_maderas_january_2023_applications_are_null():
    # Madera, row 203: H203 11,090 received, J203 1,002 disposed of, I203 506 online. The other two are kept.
    rows = _fixture("CF296FY22-23_2022-08_2022-09_2022-11_2023-01.xlsx")
    assert _defects(rows, "2023-01") == {"ca:20": {"applications"}, "ca:state": {"applications"}}
    assert _one(rows, "ca:20", "applications_disposed", "2023-01").value == 1002
    assert _one(rows, "ca:20", "applications_online", "2023-01").value == 506
    assert _one(rows, "ca:state", "applications_disposed", "2023-01").value == 231839  # J183


def test_san_diegos_misplaced_caseload_is_null_where_it_is_misplaced():
    # San Diego July 2023, row 43: AX43 105 brought forward, CB43 210,748 other approvals, BG43
    # 219,789 added. CE43 219,894 open, CV43 15,493 discontinued and DB43 204,401 at the end are kept.
    rows = _fixture("CF296FY23-24_2023-07_2023-09.xlsx")
    wrong = {"cases_brought_forward", "cases_added", "cases_added_other"}
    # The Statewide BG6 is "*", which stays suppressed.
    assert _defects(rows, "2023-07") == {"ca:37": wrong, "ca:state": wrong - {"cases_added"}}
    assert _one(rows, "ca:state", "cases_added", "2023-07").flags == ("state_total", "suppressed", "includes_state_funded")
    assert [_one(rows, "ca:37", m, "2023-07").value for m in ("cases_open", "closures", "cases_end_of_month")] == [219894, 15493, 204401]
    assert _one(rows, "ca:state", "cases_open", "2023-07").value == 3081073  # CE6


@pytest.mark.parametrize("cell,value,said", [
    (18, 267, "'denials_procedural': 267"),  # Imperial's Y197, as a corrected re-release might print it
    (24, 110, "'applications_withdrawn': 110"),  # AE197
])
def test_named_items_printing_other_values_refuse(cell, value, said):
    data, release = _sheets(FIX / "ca" / CF296_WRONG)
    assert data[196][1] == "Imperial"
    data[196][CELL1 + cell - 1] = value
    with pytest.raises(ParseError, match=rf"row 197: Imperial 2026-07 is named in DEFECT_CELLS with .* but prints .*{said}"):
        _parse(data, release)


def test_july_2025_break_is_where_the_counts_change(rolling, fy2425):
    # The caseload carries through the new form. Los Angeles: June 2025 Item 8, DB84 in FY 2024-25,
    # 941,148; July 2025 Item 4, AZ26 in the rolling file, 940,633. Statewide June 2025 DB65
    # 3,004,915 leaves out Alameda, which did not report; July's AZ7 3,107,248 includes Alameda's
    # AZ8 106,138, and without it is 3,001,110.
    assert _one(fy2425, "ca:19", "cases_end_of_month", "2025-06").value == 941148
    assert _one(rolling, "ca:19", "cases_brought_forward", "2025-07").value == 940633
    assert _one(fy2425, "ca:state", "cases_end_of_month", "2025-06").value == 3004915
    assert _one(rolling, "ca:state", "cases_brought_forward", "2025-07").value - _one(rolling, "ca:01", "cases_brought_forward", "2025-07").value == 3001110
    # Expedited service does not. Statewide June 2025: Item 2 J65 176,831 disposed of, Item 3 AF65
    # 176,780 processed under ES, 3.a AI65 51,507 entitled, 3.b AU65 125,273 not entitled. July 2025:
    # Item 3 AH7 67,913, 3.b AW7 8,279.
    assert _one(fy2425, "ca:state", "applications_expedited", "2025-06").value == 176780
    assert _one(fy2425, "ca:state", "applications_expedited_not_entitled", "2025-06").value == 125273
    assert _one(rolling, "ca:state", "applications_expedited", "2025-07").value == 67913
    assert _one(rolling, "ca:state", "applications_expedited_not_entitled", "2025-07").value == 8279
    for unit in ("ca:state", "ca:19", "ca:02"):
        assert "series_break" in _one(rolling, unit, "applications_expedited", "2025-07").flags
        assert "series_break" in _one(rolling, unit, "applications_expedited_not_entitled", "2025-07").flags
        assert "series_break" in _one(rolling, unit, "recertifications_ineligible", "2025-07").flags
        assert "series_break" in _one(rolling, unit, "recertifications_overdue", "2025-07").flags
        for measure in ("cases_brought_forward", "cases_added", "closures", "cases_open", "cases_end_of_month",
                        "applications", "applications_expedited_entitled", "denials_ineligible",
                        "recertifications", "recertifications_continued"):
            assert "series_break" not in _one(rolling, unit, measure, "2025-07").flags, (unit, measure)
    assert not any("series_break" in r.flags for r in rolling if r.month == "2026-07")
    # Recertifications found ineligible and overdue step. Statewide June 2025, FY 2024-25: DW65
    # 885 (Item 9.b), DZ65 4,999 (Item 10). July 2025, rolling file: EI7 4,109, EL7 2,053.
    assert _one(fy2425, "ca:state", "recertifications_ineligible", "2025-06").value == 885
    assert _one(fy2425, "ca:state", "recertifications_overdue", "2025-06").value == 4999
    assert _one(rolling, "ca:state", "recertifications_ineligible", "2025-07").value == 4109
    assert _one(rolling, "ca:state", "recertifications_overdue", "2025-07").value == 2053


def test_measures_that_begin_in_july_2025_carry_no_break(rolling):
    # Items 5.a.1 and 9.a.1 and their age bands (Cells 64-68 and 119-123) exist only in the July
    # 2025 form, so they have no earlier level to break from (decided 2026-10-12).
    late = {
        "cases_added_approved_overdue_federal", "cases_added_approved_overdue_1_30d", "cases_added_approved_overdue_31_60d",
        "cases_added_approved_overdue_61_90d", "cases_added_approved_overdue_91d_plus",
        "recertifications_continued_overdue_federal", "recertifications_continued_overdue_1_30d",
        "recertifications_continued_overdue_31_60d", "recertifications_continued_overdue_61_90d",
        "recertifications_continued_overdue_91d_plus",
    }
    rows = [r for r in rolling if r.measure in late and r.month == "2025-07"]
    assert len(rows) == 10 * 59
    assert not any("series_break" in r.flags for r in rows)


# ---- refusals and null handling, by mutating the fixture rows


def test_layouts_resolve_to_the_documented_cells(rolling_sheets, fy2425_sheets):
    assert detect_layout(rolling_sheets[0]) is NEW and detect_layout(fy2425_sheets[0]) is OLD
    for sheets, layout, which in ((rolling_sheets, NEW, "new"), (fy2425_sheets, OLD, "old")):
        cols = resolve_cells(sheets[0], layout)
        for item in ITEMS:
            spec = getattr(item, which)
            if spec is not None:
                assert cols[item.measure] == CELL1 + spec[1] - 1, item.measure


def test_moved_item_label_refuses(rolling_sheets):
    data, release = rolling_sheets
    data[2][CELL1 + 9] = "2.b. Applications denied (revised)"  # the label sits above Cell 10, the item's first cell
    with pytest.raises(ParseError, match="no column is labeled '2.b. Applications denied'"):
        _parse(data, release)


def test_documented_cell_disagreeing_with_labels_refuses(rolling_sheets):
    data, release = rolling_sheets
    # Swap the TOTAL (C) label of Item 7 onto its NACF column: the label now resolves to Cell 99.
    data[4][CELL1 + 98] = "TOTAL (C)"
    data[4][CELL1 + 99] = "NACF (B)"
    with pytest.raises(ParseError, match="documents cell 100"):
        _parse(data, release)


def test_item_label_in_two_places_refuses(rolling_sheets):
    data, release = rolling_sheets
    data[2][CELL1 + 60] = "2.b. Applications denied"  # over another item's cells, fifty columns from its own
    with pytest.raises(ParseError, match="'2.b. Applications denied' appears at columns .*, not contiguously"):
        _parse(data, release)


def test_two_total_columns_refuse(rolling_sheets):
    data, release = rolling_sheets
    data[4][CELL1 + 98] = "TOTAL (C)"  # Item 7 now has two
    with pytest.raises(ParseError, match="2 'TOTAL \\(C\\)' columns"):
        _parse(data, release)


def test_header_moved_refuses(rolling_sheets):
    data, release = rolling_sheets
    data.insert(0, [None] * len(data[5]))
    with pytest.raises(ParseError, match="neither layout"):
        _parse(data, release)


def test_blank_county_not_in_release_summary_refuses(rolling_sheets):
    data, release = rolling_sheets
    data[7] = data[7][:CELL1] + [None] * (len(data[7]) - CELL1)  # Alameda July 2025, every cell blank
    with pytest.raises(ParseError, match="every cell blank are \\['01'\\], but Release Summary says not reporting \\[\\]"):
        _parse(data, release)


def test_release_summary_naming_a_reporting_county_refuses(rolling_sheets):
    data, release = rolling_sheets
    release[4][2] = "Not reporting: Alameda"  # July 2025, but Alameda's row is filled
    with pytest.raises(ParseError, match="blank are \\[\\], but Release Summary says not reporting \\['01'\\]"):
        _parse(data, release)


def test_release_summary_unknown_comment_or_county_refuses(rolling_sheets):
    data, release = rolling_sheets
    release[4][2] = "Not reporting: Alameda and Eldorado"
    with pytest.raises(ParseError, match="'Eldorado' is not a California county name"):
        _parse(data, release)
    release[4][2] = "Partial"
    with pytest.raises(ParseError, match="neither 'All reporting' nor"):
        _parse(data, release)


def test_release_summary_listing_a_month_twice_refuses(rolling_sheets):
    data, release = rolling_sheets
    release.append(list(release[4]))  # July 2025 again
    with pytest.raises(ParseError, match="2025-07 listed twice"):
        _parse(data, release)


def test_release_summary_months_must_match(rolling_sheets):
    data, release = rolling_sheets
    del release[5]  # drop July 2026
    with pytest.raises(ParseError, match="holds months .* but Release Summary lists"):
        _parse(data, release)


@pytest.mark.parametrize("cell, flag", [("*", "suppressed"), ("", "suppressed"), ("#REF!", "source_error"), ("#VALUE!", "source_error"), ("BLANK", "not_reported"), (-5, "source_defect"), (12.5, "source_defect")])
def test_null_cells_are_flagged(rolling_sheets, cell, flag):
    data, release = rolling_sheets
    data[7][CELL1 + 17] = cell  # Alameda July 2025, Cell 18, procedural denials (Y8)
    rows = _parse(data, release)
    r = _one(rows, "ca:01", "denials_procedural", "2025-07")
    assert r.value is None and r.flags == (flag,)
    # Alameda's other cells still read (S8 3,084 = V8 811 + Y8 2,273), and the statewide total
    # cannot be checked for that measure.
    assert _one(rows, "ca:01", "denials", "2025-07").value == 3084
    assert _one(rows, "ca:01", "denials_ineligible", "2025-07").value == 811
    assert _one(rows, "ca:state", "denials_procedural", "2025-07").flags == ("state_total",)


def test_text_in_a_count_cell_refuses(rolling_sheets):
    data, release = rolling_sheets
    data[7][CELL1 + 17] = "n.a."
    with pytest.raises(ParseError, match="Cell 18: not a count"):
        _parse(data, release)


def test_sum_identity_failure_flags_the_total(rolling_sheets):
    data, release = rolling_sheets
    data[7][CELL1 + 17] = 1  # Alameda July 2025 procedural denials: 3,084 denied no longer = 811 + 1 (V8 + Y8)
    rows = _parse(data, release)
    assert _one(rows, "ca:01", "denials", "2025-07").flags == ("component_mismatch",)
    assert _one(rows, "ca:01", "denials_ineligible", "2025-07").flags == ()
    # and the statewide row no longer equals the county sum for that measure
    assert _one(rows, "ca:state", "denials_procedural", "2025-07").flags == ("state_total", "component_mismatch")


def test_open_balance_identity(rolling_sheets):
    data, release = rolling_sheets
    data[7][CELL1 + 105] = data[7][CELL1 + 105] + 1  # Alameda July 2025 cases at end of month (DI8)
    rows = _parse(data, release)
    assert "component_mismatch" in _one(rows, "ca:01", "cases_open", "2025-07").flags


def test_wrong_county_name_or_missing_county_refuses(rolling_sheets):
    data, release = rolling_sheets
    data[7][1] = "Alameda County"
    with pytest.raises(ParseError, match="code 01 is 'Alameda County'"):
        _parse(data, release)
    data[7][1] = "Alameda"
    del data[7]
    with pytest.raises(ParseError, match="2025-07: expected the statewide row and 58 counties"):
        _parse(data, release)


def test_compare_with_dashboard():
    def row(unit, month, measure, value):
        return StateRow("06", None, unit, "x", month, measure, value, (), "ca", "x", "x")

    cf = [row("ca:state", "2025-07", "applications", 100), row("ca:01", "2025-07", "denials", 5), row("ca:01", "2025-08", "denials", None)]
    dash = [row("ca:state", "2025-07", "applications", 100), row("ca:01", "2025-07", "denials", 6), row("ca:01", "2025-08", "denials", 7), row("ca:02", "2025-07", "denials", 1)]
    compared, bad = compare_with_dashboard(cf, dash)
    assert compared == 2 and bad == ["ca:01 2025-07 denials: CF 296 5, dashboard 6"]


def test_county_row_copying_another_county_refuses(rolling_sheets):
    data, release = rolling_sheets
    data[8][CELL1:] = data[7][CELL1:]  # Alpine July 2025 (row 9) printing Alameda's (row 8)
    with pytest.raises(ParseError, match=r"Data_External: county rows equal to another county's in every cell; name the copy once read:\n  Alameda \(01\) 2025-07 = Alpine \(02\) 2025-07"):
        _parse(data, release)
