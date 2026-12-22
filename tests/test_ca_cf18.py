import hashlib
import json
from pathlib import Path

import openpyxl
import pytest

from snap_panel.parse import ca_cf18
from snap_panel.parse.ca_cf18 import (
    CELLS,
    COUNT_MEASURES,
    DAYS_MEASURES,
    RENEWAL_MEASURES,
    check_spikes,
    due_month,
    parse_cf18,
    parse_cf18_sheets,
    report_month,
)
from snap_panel.parse.common import ParseError, StateRow, check_unique, mechanism_dataframe

FIX = Path(__file__).parent / "fixtures"
CF18 = FIX / "ca" / "CF18FY25-26_2025-07_2026-01_2026-05.xlsx"
COUNTIES = FIX / "census" / "national_county2020_ca.txt"
CELL1 = 7  # 0-based column of Cell 1 (column H)

# Fixture rows, Data_Internal (1-based): rows 1-6 labels and header; July 2025 rows 7-65
# (Statewide 7, a county 7 + code: Los Angeles 26); January 2026 rows 66-124 (Statewide 66,
# San Joaquin (39) 105, Tehama (52) 118); May 2026 rows 125-183 (Monterey (27) 152). The
# archive's rows are 7, 26, 361, 400, 413 and 624. Cell n is column 7 + n: 1 H, 17 X, 41 AV,
# 59 BN, 61 BP, 63 BR, 68 BW. The months are the rows' Report Month as printed; the renewal
# cells (1 to 36) are dated four months earlier, by the month the SAR 7s and RRRs fell due:
# July 2025's are March 2025's cohort, January 2026's September 2025's, May 2026's January 2026's.


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _sheets():
    wb = openpyxl.load_workbook(CF18, read_only=True, data_only=True)
    try:
        return [list(r) for r in wb["Data_Internal"].iter_rows(values_only=True)], [list(r) for r in wb["Release Summary"].iter_rows(values_only=True)]
    finally:
        wb.close()


def _parse(data, release):
    return parse_cf18_sheets(data, release, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure and r.month == month]
    assert len(hits) == 1, hits
    return hits[0]


def _mech(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure and r.period_start.strftime("%Y-%m") == month]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def parsed():
    m = _meta(CF18)
    return parse_cf18(CF18.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


@pytest.fixture
def sheets():
    return _sheets()


def test_fixture_is_the_archived_bytes_trimmed():
    m = _meta(CF18)
    assert hashlib.sha256(CF18.read_bytes()).hexdigest() == m["fixture_sha256"]
    assert m["from_archive"].startswith("data/raw/ca/")


RENEWAL = {c.measure for c in CELLS if c.n <= 36}  # Items 1 to 16


def _flags(measure: str, *before: str, after: tuple[str, ...] = ()) -> tuple[str, ...]:
    """A row's flags, which are `cohort_month` on the renewal rows only (decided 2026-12-09), then
    the flag every CF 18 row carries."""
    return (*before, *(("cohort_month",) if measure in RENEWAL else ()), "includes_state_funded", *after)


def _dated(cell, printed: str) -> str:
    """The month a cell of a row printed in `printed` is dated by: Cells 1 to 36 four months earlier."""
    return {"2025-07": "2025-03", "2026-01": "2025-09", "2026-05": "2026-01", "2025-10": "2025-06",
            "2025-12": "2025-08", "2026-06": "2026-02", "2026-03": "2025-11", "2025-03": "2024-11"}[printed] if cell.n <= 36 else printed


def test_due_month_is_four_months_before_the_report_month():
    # A calendar-year boundary (Report Month February 2026, due October 2025) and a fiscal-year
    # one (the first row of the FY 2025-26 file, July 2025, is the March 2025 cohort, in FY 2024-25).
    assert due_month("2026-02") == "2025-10" and report_month("2025-10") == "2026-02"
    assert due_month("2025-07") == "2025-03" and report_month("2025-03") == "2025-07"
    assert due_month("2025-01") == "2024-09" and due_month("2024-07") == "2024-03"
    assert RENEWAL_MEASURES == {c.measure for c in CELLS if c.n <= 36}


def test_statewide_july_2025_every_cell(parsed):
    counts, mech = parsed
    # Row 7 (Report Month July 2025), H7 to BW7, in cell order:
    printed = [
        222338, 184038, 63618, 70159, 4902, 5394, 53339, 26437, 4189, 2788, 32249, 20297, 14424, 10404, 17825, 9893,
        10.10844827586207, 10.128103448275864, 2535, 1696, 1601, 2702, 437, 529, 4442, 3374, 1084, 626, 2290, 1636,
        752, 405, 1252, 757, 170, 94, 186165, 54169, 14290, 13638, 10, 7, 349, 452, 1832, 3261, 748, 755, 3805, 3701,
        1174, 743, 3036, 2447, 967, 621, 2369, 1651, 2.2425862068965516, 4951, 352, 230, 9.445129310344827, 7987,
        3277, 1229, 519, 299,
    ]
    assert len(printed) == len(CELLS) == 68
    for cell, value in zip(CELLS, printed):
        if cell.kind == "days":
            r = _mech(mech, "ca:state", cell.measure, _dated(cell, "2025-07"))
            assert r.value == pytest.approx(value) and r.unit == "days" and r.period_type == "month", cell  # openpyxl rewrote the fixture's floats to 15 digits
            assert r.flags == _flags(cell.measure, "state_total")
        else:
            r = _one(counts, "ca:state", cell.measure, _dated(cell, "2025-07"))
            assert r.value == value, cell
            assert r.flags == _flags(cell.measure, "state_total")
    # The application and days-to-approve rows carry no cohort_month.
    assert _one(counts, "ca:state", "churn_applications_disposed", "2025-07").flags == ("state_total", "includes_state_funded")
    assert _mech(mech, "ca:state", "adp_expedited_days_avg", "2025-07").flags == ("state_total", "includes_state_funded")
    assert {r.measure for r in counts + mech if "cohort_month" in r.flags} == RENEWAL
    assert _one(counts, "ca:state", "renewals_due_sar7", "2025-03").county_fips is None
    # Cells 1 to 36 are the March 2025 cohort, Cells 37 to 68 July 2025 itself.
    assert {r.measure for r in counts if r.source_unit_id == "ca:state" and r.month == "2025-03"} == RENEWAL_MEASURES & set(COUNT_MEASURES)
    assert _mech(mech, "ca:state", "renewals_late_days_lost_avg_sar7", "2025-03").period_end.isoformat() == "2025-03-31"
    assert set(COUNT_MEASURES) == {c.measure for c in CELLS if c.kind == "count"} and len(DAYS_MEASURES) == 4


def test_los_angeles_july_2025(parsed):
    counts, mech = parsed
    # Row 26, Report Month July 2025: H26 62,661; I26 59,979; J26 17,619; K26 16,024; X26 11; Y26 10
    # (the March 2025 cohort); AR26 46,799; BN26 2; BR26 7; BW26 13 (July 2025).
    la = _one(counts, "ca:19", "renewals_due_sar7", "2025-03")
    assert la.value == 62661 and la.county_fips == "06037" and la.source_unit_name == "Los Angeles"
    assert la.flags == ("cohort_month", "includes_state_funded")
    assert not [r for r in counts if r.measure == "renewals_due_sar7" and r.month == "2025-07"]
    assert _one(counts, "ca:19", "renewals_due_rrr", "2025-03").value == 59979
    assert _one(counts, "ca:19", "renewals_timely_eligible_sar7", "2025-03").value == 17619
    assert _one(counts, "ca:19", "renewals_timely_eligible_rrr", "2025-03").value == 16024
    assert _mech(mech, "ca:19", "renewals_late_days_lost_avg_sar7", "2025-03").value == 11.0
    assert _mech(mech, "ca:19", "renewals_late_days_lost_avg_rrr", "2025-03").value == 10.0
    assert _one(counts, "ca:19", "churn_applications_disposed", "2025-07").value == 46799
    assert _mech(mech, "ca:19", "adp_expedited_days_avg", "2025-07").value == 2.0
    assert _mech(mech, "ca:19", "adp_nonexpedited_days_avg", "2025-07").value == 7.0
    assert _one(counts, "ca:19", "adp_nonexpedited_approved_over_30d", "2025-07").value == 13


def test_not_reporting_county_and_partial_month(parsed):
    counts, mech = parsed
    # Release Summary: January 2026 "Not reporting: San Joaquin"; its row (105) is blank. Its
    # renewal cells are the September 2025 cohort's, the rest January 2026's.
    r = _one(counts, "ca:39", "renewals_due_sar7", "2025-09")
    assert r.value is None and r.flags == ("not_reported", "cohort_month", "includes_state_funded", "partial_month")
    m = _mech(mech, "ca:39", "renewals_late_days_lost_avg_rrr", "2025-09")
    assert m.value is None and m.flags == ("not_reported", "cohort_month", "includes_state_funded", "partial_month")
    m = _mech(mech, "ca:39", "adp_expedited_days_avg", "2026-01")
    assert m.value is None and m.flags == ("not_reported", "includes_state_funded", "partial_month")
    assert _one(counts, "ca:39", "churn_applications_disposed", "2026-01").flags[0] == "not_reported"
    # partial_month is on the September 2025 cohort's renewal rows and January 2026's other rows, every one of them.
    partial = {(r.month, r.measure in RENEWAL_MEASURES) for r in counts if "partial_month" in r.flags}
    assert partial == {("2025-09", True), ("2026-01", False)}
    assert all("partial_month" in r.flags for r in counts if (r.month, r.measure in RENEWAL_MEASURES) in partial)
    # Statewide January 2026, row 66 (H66 194,764), holds Madera's and Mariposa's copies and is null in every cell.
    s = _one(counts, "ca:state", "renewals_due_sar7", "2025-09")
    assert s.value is None and s.flags == ("state_total", "source_defect", "cohort_month", "includes_state_funded", "partial_month")
    assert not [r for r in counts if "component_mismatch" in r.flags]


def test_source_defects_and_blank_word(parsed):
    counts, _ = parsed
    # Tehama (52) January 2026, row 118: AV118 -1, AW118 0.
    r = _one(counts, "ca:52", "churn_denials_after_restoration_sar7", "2026-01")
    assert r.value is None and r.flags == ("source_defect", "includes_state_funded", "partial_month")
    assert _one(counts, "ca:52", "churn_denials_after_restoration_rrr", "2026-01").value == 0
    # Monterey (27) May 2026, row 152: BV152 3, BW152 "BLANK".
    r = _one(counts, "ca:27", "adp_nonexpedited_approved_over_30d", "2026-05")
    assert r.value is None and r.flags == ("not_reported", "includes_state_funded")
    assert _one(counts, "ca:27", "adp_nonexpedited_approved_23_30d", "2026-05").value == 3
    # Tehama's one cell, beside the 64 counts of each of Madera, Mariposa and Statewide in January 2026.
    assert [(r.source_unit_id, r.measure) for r in counts if "source_defect" in r.flags and r.source_unit_id not in ("ca:20", "ca:22", "ca:state")] == [
        ("ca:52", "churn_denials_after_restoration_sar7")]


def test_madera_and_mariposa_january_2026_are_null_in_every_cell(parsed):
    # Rows 86 and 88 (the archive's 381 and 383): Madera's H 935, I 959, AR 962 are its February 2023 row's, Mariposa's
    # H 121, I 108, AR 93 its January 2025 row's. The renewal cells are the September 2025 cohort's.
    for unit in ("ca:20", "ca:22"):
        rows = [r for part in parsed for r in part if r.source_unit_id == unit and "partial_month" in r.flags]
        assert len(rows) == 68 and all(r.value is None and r.flags == _flags(r.measure, "source_defect", after=("partial_month",)) for r in rows)
        assert {r.month for r in rows if isinstance(r, StateRow)} == {"2025-09", "2026-01"}
    assert _one(parsed[0], "ca:20", "renewals_due_sar7", "2025-03").value is not None  # July 2025's report is whole


def test_fresno_january_2025_is_null_in_every_cell():
    path = FIX / "ca" / "CF18FY24-25_2025-01.xlsx"
    m = _meta(path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == m["fixture_sha256"]
    counts, mech = parse_cf18(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    # Row 17: H 8,486, I 5,954, AR 7,328, its July 2024 row's. Statewide (row 7, H 195,746) holds it.
    for unit, state in (("ca:10", ()), ("ca:state", ("state_total",))):
        rows = [r for r in counts + mech if r.source_unit_id == unit]
        assert len(rows) == 68 and all(r.value is None and r.flags == _flags(r.measure, *state, "source_defect") for r in rows)
    assert {r.month for r in counts} == {"2024-09", "2025-01"}
    assert {r.source_unit_id for r in counts if r.flags[:1] == ("source_defect",) and r.measure == "renewals_due_sar7"} == {"ca:10"}


def test_shape(parsed):
    counts, mech = parsed
    check_unique(counts)
    mechanism_dataframe(mech)
    assert {r.month for r in counts if r.measure in RENEWAL_MEASURES} == {"2025-03", "2025-09", "2026-01"}
    assert {r.month for r in counts if r.measure not in RENEWAL_MEASURES} == {"2025-07", "2026-01", "2026-05"}
    assert len(counts) == 3 * 59 * 64 and len(mech) == 3 * 59 * 4
    assert {r.source_id for r in counts} == {"ca"} and {r.vintage for r in counts} == {_meta(CF18)["fetch_date"]}
    assert {r.raw_sha256 for r in mech} == {_meta(CF18)["raw_sha256"]}


def test_fractional_count_is_a_source_defect(sheets):
    data, release = sheets
    data[7][CELL1 + 60] = 446.63  # Alameda July 2025, Cell 61 (the archive prints this on Statewide November 2025)
    counts, _ = _parse(data, release)
    r = _one(counts, "ca:01", "adp_expedited_approved_4_7d", "2025-07")
    assert r.value is None and r.flags == ("source_defect", "includes_state_funded")
    assert _one(counts, "ca:state", "adp_expedited_approved_4_7d", "2025-07").flags == ("state_total", "includes_state_funded")


@pytest.mark.parametrize("cell, flag", [("*", "suppressed"), (None, "suppressed"), ("#DIV/0!", "source_error"), ("n/a", "not_reported"), (-2, "source_defect")])
def test_null_cells_are_flagged(sheets, cell, flag):
    data, release = sheets
    data[7][CELL1] = cell  # Alameda July 2025, Cell 1
    counts, _ = _parse(data, release)
    r = _one(counts, "ca:01", "renewals_due_sar7", "2025-03")
    assert r.value is None and r.flags[0] == flag


def test_negative_days_or_text_count_refuses(sheets):
    data, release = sheets
    data[7][CELL1 + 16] = -3  # Cell 17, average days
    with pytest.raises(ParseError, match="Cell 17: not a number of days"):
        _parse(data, release)
    data[7][CELL1 + 16] = 1
    data[7][CELL1] = "ten"
    with pytest.raises(ParseError, match="Cell 1: not a count"):
        _parse(data, release)


def test_changed_label_refuses(sheets):
    data, release = sheets
    data[3][CELL1 + 36] = "17. CalFresh applications disposed of during the Data Cohort Month"
    with pytest.raises(ParseError, match="Cell 37: expected item"):
        _parse(data, release)
    data, release = _sheets()
    data[4][CELL1 + 1] = "SAR 7"
    with pytest.raises(ParseError, match="Cell 2: expected column 'RRR'"):
        _parse(data, release)


def test_title_or_header_changed_refuses(sheets):
    data, release = sheets
    data[1][0] = "CalFresh Churn Monthly Caseload Report (CF 18) v2"
    with pytest.raises(ParseError, match="A2: expected"):
        _parse(data, release)
    data, release = _sheets()
    data[5].append("Cell 69")
    with pytest.raises(ParseError, match="header changed"):
        _parse(data, release)


def test_blank_county_must_be_in_release_summary(sheets):
    data, release = sheets
    data[7] = data[7][:CELL1] + [None] * (len(data[7]) - CELL1)  # Alameda July 2025
    with pytest.raises(ParseError, match="2025-07: counties with every cell blank are \\['01'\\]"):
        _parse(data, release)


def test_release_summary_with_two_counties(sheets):
    data, release = sheets
    release[5][2] = "Not reporting: Alameda and San Joaquin"  # January 2026
    data[66] = data[66][:CELL1] + [None] * (len(data[66]) - CELL1)  # Alameda January 2026
    counts, _ = _parse(data, release)
    assert _one(counts, "ca:01", "renewals_due_sar7", "2025-09").flags[0] == "not_reported"
    assert _one(counts, "ca:39", "renewals_due_sar7", "2025-09").flags[0] == "not_reported"
    assert _one(counts, "ca:01", "churn_applications_disposed", "2026-01").flags[0] == "not_reported"


# The named source defects, from a second trim of the same archived file: October 2025 rows
# 7-65 (Statewide 7, Alpine (02) 9, Amador (03) 10), December 2025 rows 66-124 (Statewide 66,
# Merced (24) 90), June 2026 rows 125-183 (Statewide 125, Contra Costa (07) 132). The archive's
# rows are 184, 186, 187, 302, 326, 656 and 663.
DEFECTS = FIX / "ca" / "CF18FY25-26_2025-10_2025-12_2026-06.xlsx"


def _defect_sheets():
    wb = openpyxl.load_workbook(DEFECTS, read_only=True, data_only=True)
    try:
        return [list(r) for r in wb["Data_Internal"].iter_rows(values_only=True)], [list(r) for r in wb["Release Summary"].iter_rows(values_only=True)]
    finally:
        wb.close()


@pytest.fixture(scope="module")
def defects():
    m = _meta(DEFECTS)
    return parse_cf18(DEFECTS.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_defect_fixture_is_the_archived_bytes_trimmed():
    m = _meta(DEFECTS)
    assert hashlib.sha256(DEFECTS.read_bytes()).hexdigest() == m["fixture_sha256"]
    assert m["from_archive"] == "data/raw/ca/2026-10-16/CF18FY25-26.xlsx"


def test_inflated_rows_null_items_1_to_28(defects):
    counts, mech = defects
    # Merced December 2025, row 90: H90 140,872; I90 125,722; AR90 122,444; BM90 1,260; X90 10.
    # Contra Costa June 2026, row 132: H132 148,968; I132 110,057; AR132 127,134; X132 10.
    # Cells 1 to 36 land on the cohorts of August 2025 and February 2026, Cells 37 to 58 stay.
    for unit, printed, due in (("ca:24", "2025-12", "2025-08"), ("ca:07", "2026-06", "2026-02")):
        for measure, month in (("renewals_due_sar7", due), ("renewals_due_rrr", due), ("churn_applications_disposed", printed),
                               ("churn_approvals_closed_m4_rrr", printed)):
            r = _one(counts, unit, measure, month)
            assert r.value is None and r.flags == _flags(measure, "source_defect"), (unit, measure)
        r = _mech(mech, unit, "renewals_late_days_lost_avg_sar7", due)
        assert r.value is None and r.flags == _flags(r.measure, "source_defect")
        assert len([r for r in counts if r.source_unit_id == unit and r.month == due and "source_defect" in r.flags]) == 34
        assert len([r for r in counts if r.source_unit_id == unit and r.month == printed and "source_defect" in r.flags]) == 22
    # Items 29 to 38 are the county's: Merced BS90 122, BW90 11, BR90 9; Contra Costa BS132 300.
    assert _one(counts, "ca:24", "adp_nonexpedited_approved_1_7d", "2025-12").value == 122
    assert _one(counts, "ca:24", "adp_nonexpedited_approved_over_30d", "2025-12").value == 11
    assert _mech(mech, "ca:24", "adp_nonexpedited_days_avg", "2025-12").value == 9.0
    assert _one(counts, "ca:07", "adp_nonexpedited_approved_1_7d", "2026-06").value == 300
    assert _one(counts, "ca:24", "renewals_due_sar7", "2025-08").flags == ("source_defect", "cohort_month", "includes_state_funded")


def test_alpine_october_2025_is_null_in_every_cell(defects):
    counts, mech = defects
    # Alpine row 9 equals Amador row 10 in every cell (H 163, I 117, BN 1, BR 17); Amador is kept.
    # Report Month October 2025: Cells 1 to 36 are the June 2025 cohort.
    alpine = [r for r in counts if r.source_unit_id == "ca:02" and r.month in ("2025-06", "2025-10")]
    alpine += [r for r in mech if r.source_unit_id == "ca:02" and r.period_start.strftime("%Y-%m") in ("2025-06", "2025-10")]
    assert len(alpine) == 68
    assert all(r.value is None and r.flags == _flags(r.measure, "source_defect") for r in alpine)
    assert {r.month for r in alpine if isinstance(r, StateRow) and r.measure in RENEWAL_MEASURES} == {"2025-06"}
    assert _one(counts, "ca:03", "renewals_due_sar7", "2025-06").value == 163
    assert _one(counts, "ca:03", "renewals_due_rrr", "2025-06").value == 117
    assert _mech(mech, "ca:03", "adp_nonexpedited_days_avg", "2025-10").value == 17.0
    assert _one(counts, "ca:02", "renewals_due_sar7", "2025-08").value is not None


def test_statewide_nulled_on_the_defective_cells(defects):
    counts, mech = defects
    flags = ("state_total", "source_defect", "cohort_month", "includes_state_funded")
    flags_rest = ("state_total", "source_defect", "includes_state_funded")
    # Statewide December 2025, row 66: H66 331,826 (Merced's 140,872 in it), the August 2025
    # cohort; BS66 6,591 kept, December 2025.
    assert _one(counts, "ca:state", "renewals_due_sar7", "2025-08").value is None
    assert _one(counts, "ca:state", "renewals_due_sar7", "2025-08").flags == flags
    assert _mech(mech, "ca:state", "renewals_late_days_lost_avg_rrr", "2025-08").flags == flags
    assert _one(counts, "ca:state", "churn_applications_disposed", "2025-12").flags == flags_rest
    assert _one(counts, "ca:state", "adp_nonexpedited_approved_1_7d", "2025-12").value == 6591
    # Statewide June 2026, row 125: H125 348,945 nulled, the February 2026 cohort; BP125 11,358 (Cell 60) kept.
    assert _one(counts, "ca:state", "renewals_due_sar7", "2026-02").value is None
    assert _one(counts, "ca:state", "adp_expedited_approved_1_3d", "2026-06").value == 11358
    # Statewide October 2025, row 7: every cell, H7 214,171 (the June 2025 cohort) and BS7 10,384 among them.
    assert all(r.value is None for r in counts if r.source_unit_id == "ca:state" and r.month == "2025-06")
    assert all(r.value is None for r in counts if r.source_unit_id == "ca:state" and r.month == "2025-10")
    assert _mech(mech, "ca:state", "adp_expedited_days_avg", "2025-10").flags == flags_rest
    assert _mech(mech, "ca:state", "renewals_late_days_lost_avg_sar7", "2025-06").flags == flags
    # No other statewide month carries the flag.
    assert {(r.month, r.measure in RENEWAL_MEASURES) for r in counts if r.source_unit_id == "ca:state" and "source_defect" in r.flags} == {
        ("2025-06", True), ("2025-08", True), ("2026-02", True), ("2025-10", False), ("2025-12", False), ("2026-06", False)}
    assert not [r for r in counts if "component_mismatch" in r.flags]


def test_named_row_printing_other_values_refuses():
    data, release = _defect_sheets()
    data[89][CELL1] = 2050  # Merced December 2025, Cell 1, as a corrected re-release might print it; named by its Report Month
    with pytest.raises(ParseError, match=r"row 90: Merced 2025-12 is named in DEFECT_ROWS with Cells 1 and 2 \(140872, 125722\), but prints \(2050, 125722\)"):
        _parse(data, release)


def test_spike_guard_passes_the_named_defects(defects):
    counts, _ = defects
    check_spikes(counts)


def test_spike_guard_refuses_an_unnamed_spike(monkeypatch):
    m = _meta(DEFECTS)
    monkeypatch.delitem(ca_cf18.DEFECT_ROWS, ("07", "2026-06"))
    counts, _ = parse_cf18(DEFECTS.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="3 county values") as e:
        check_spikes(counts)
    # Contra Costa's other two months, H14 (October 2025) 4,379 and H73 (December 2025) 3,736. The
    # message names the row by its Report Month, as printed, not the February 2026 cohort.
    assert "Contra Costa (ca:07) 2026-06 renewals_due_sar7: 148,968, against a median month of 4,379" in str(e.value)
    assert "2026-02" not in str(e.value)
    assert "Contra Costa (ca:07) 2026-06 renewals_due_rrr: 110,057" in str(e.value)


def test_spike_guard_threshold(sheets):
    data, release = sheets
    # Alameda Cell 1, row 8 (July 2025) and row 67 (January 2026): with May 2026 (row 126) the
    # largest of the three, the median month is the larger of these two.
    median = max(data[7][CELL1], data[66][CELL1])
    data[125][CELL1] = 5 * median  # at the ratio: passes
    check_spikes(_parse(data, release)[0])
    data[125][CELL1] = 5 * median + 1
    with pytest.raises(ParseError, match=r"Alameda \(ca:01\) 2026-05 renewals_due_sar7"):  # Report Month May 2026
        check_spikes(_parse(data, release)[0])


# The first file of FY 2026-27, archived 2026-12-22, whole but for its dictionary: July rows 7-65
# (Statewide 7, Contra Costa (07) 14), August 66-124 (66, 73), September 125-183 (125, 132).
FY27 = FIX / "ca" / "CF18FY26-27_2026-07_2026-09.xlsx"


def _parse_fy27():
    m = _meta(FY27)
    return parse_cf18(FY27.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_contra_costa_july_and_september_2026():
    assert hashlib.sha256(FY27.read_bytes()).hexdigest() == _meta(FY27)["fixture_sha256"]
    counts, mech = _parse_fy27()
    check_spikes(counts)
    # July, row 14: H 144,054, I 111,348, AR 134,546 null; BO 349, BS 214, BR 15 are the county's own.
    # Report Month July is the March 2026 cohort, September's the May 2026 one.
    for unit in ("ca:07", "ca:state"):
        for measure, month in (("renewals_due_sar7", "2026-03"), ("churn_applications_disposed", "2026-07"),
                               ("renewals_due_rrr", "2026-05"), ("churn_applications_disposed", "2026-09"),
                               ("adp_expedited_approved_1_3d", "2026-09"), ("adp_nonexpedited_approved_over_30d", "2026-09")):
            r = _one(counts, unit, measure, month)
            assert r.value is None and "source_defect" in r.flags, (unit, measure, month)
        assert _mech(mech, unit, "adp_nonexpedited_days_avg", "2026-09").value is None
    assert _one(counts, "ca:07", "adp_expedited_approved_1_3d", "2026-07").value == 349
    assert _one(counts, "ca:07", "adp_nonexpedited_approved_1_7d", "2026-07").value == 214
    assert _mech(mech, "ca:07", "adp_nonexpedited_days_avg", "2026-07").value == 15.0
    assert _one(counts, "ca:state", "adp_expedited_approved_1_3d", "2026-07").value == 14538
    # August, rows 73 and 66, between them: nothing null.
    assert _one(counts, "ca:07", "renewals_due_sar7", "2026-04").value == 3178
    assert _one(counts, "ca:07", "churn_applications_disposed", "2026-08").value == 3584
    assert _one(counts, "ca:state", "renewals_due_sar7", "2026-04").value == 179739


def test_glenn_september_2026_zeros_are_null(monkeypatch):
    counts, mech = _parse_fy27()
    # Row 136: 0 in all 68 cells. Glenn's August, row 77: H 126, I 92, AR 131.
    glenn = [r for r in counts if r.source_unit_id == "ca:11" and r.month in ("2026-05", "2026-09")]
    glenn += [r for r in mech if r.source_unit_id == "ca:11" and r.period_start.strftime("%Y-%m") in ("2026-05", "2026-09")]
    assert len(glenn) == 68
    assert all(r.value is None and "source_defect" in r.flags for r in glenn)
    assert _one(counts, "ca:11", "renewals_due_sar7", "2026-04").value == 126
    assert _one(counts, "ca:11", "churn_applications_disposed", "2026-08").value == 131
    monkeypatch.delitem(ca_cf18.DEFECT_ROWS, ("11", "2026-09"))
    with pytest.raises(ParseError, match="row 136: Glenn 2026-09 prints 0 in every cell"):
        _parse_fy27()


def test_not_reported_row_cut_short_is_not_read_as_zeros(sheets):
    data, release = sheets
    data[104] = data[104][:CELL1]  # San Joaquin January 2026, named in the Release Summary: no data cells at all
    counts, _ = _parse(data, release)
    assert _one(counts, "ca:39", "churn_applications_disposed", "2026-01").flags[0] == "not_reported"


@pytest.mark.parametrize("month", ["2026-07", "2026-09"])
def test_contra_costa_unnamed_is_refused(monkeypatch, month):
    monkeypatch.delitem(ca_cf18.DEFECT_ROWS, ("07", month))
    older = parse_cf18(DEFECTS.read_bytes(), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)[0]
    with pytest.raises(ParseError, match=rf"Contra Costa \(ca:07\) {month} renewals_due_sar7"):
        check_spikes(older + _parse_fy27()[0])


# Sacramento in March 2026, a third trim of the same archived file: rows 7-65 (Statewide 7,
# Sacramento (34) 41, Ventura (56) 63). The archive's rows are 479, 513 and 535.
MARCH = FIX / "ca" / "CF18FY25-26_2026-03.xlsx"


def _march_sheets():
    wb = openpyxl.load_workbook(MARCH, read_only=True, data_only=True)
    try:
        return [list(r) for r in wb["Data_Internal"].iter_rows(values_only=True)], [list(r) for r in wb["Release Summary"].iter_rows(values_only=True)]
    finally:
        wb.close()


@pytest.fixture(scope="module")
def march():
    m = _meta(MARCH)
    return parse_cf18(MARCH.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_march_fixture_is_the_archived_bytes_trimmed():
    m = _meta(MARCH)
    assert hashlib.sha256(MARCH.read_bytes()).hexdigest() == m["fixture_sha256"]
    assert m["from_archive"] == "data/raw/ca/2026-10-16/CF18FY25-26.xlsx"


def test_sacramento_march_2026_is_null_in_every_cell(march):
    counts, mech = march
    # Sacramento row 41 equals Ventura row 63 in every cell: H 2,519, I 2,261, X 10.73, AR 3,316,
    # BR 28.1, BW 102. Ventura is kept.
    sac = [r for r in counts if r.source_unit_id == "ca:34"] + [r for r in mech if r.source_unit_id == "ca:34"]
    assert len(sac) == 68
    assert all(r.value is None and r.flags == _flags(r.measure, "source_defect") for r in sac)
    # Report Month March 2026: the renewal cells are the November 2025 cohort.
    assert {r.month for r in sac if isinstance(r, StateRow)} == {"2025-11", "2026-03"}
    assert _one(counts, "ca:56", "renewals_due_sar7", "2025-11").value == 2519
    assert _one(counts, "ca:56", "renewals_due_rrr", "2025-11").value == 2261
    assert _one(counts, "ca:56", "churn_applications_disposed", "2026-03").value == 3316
    assert _one(counts, "ca:56", "adp_nonexpedited_approved_over_30d", "2026-03").value == 102
    assert _mech(mech, "ca:56", "adp_nonexpedited_days_avg", "2026-03").value == pytest.approx(28.1)
    assert _one(counts, "ca:56", "renewals_due_sar7", "2025-11").flags == ("cohort_month", "includes_state_funded")


def test_march_2026_statewide_is_null_in_every_cell(march):
    counts, mech = march
    # Statewide row 7 is the sum of the county rows, Sacramento's copy in it: H7 170,163, AR7 172,379.
    state = [r for r in counts if r.source_unit_id == "ca:state"] + [r for r in mech if r.source_unit_id == "ca:state"]
    assert len(state) == 68
    assert all(r.value is None and r.flags == _flags(r.measure, "state_total", "source_defect") for r in state)
    assert not [r for r in counts + mech if "partial_month" in r.flags]


def test_sacramento_named_row_printing_other_values_refuses():
    data, release = _march_sheets()
    data[40][CELL1] = 8467  # Sacramento March 2026, Cell 1, as a corrected re-release might print it
    with pytest.raises(ParseError, match=r"row 41: Sacramento 2026-03 is named in DEFECT_ROWS with Cells 1 and 2 \(2519, 2261\), but prints \(8467, 2261\)"):
        _parse(data, release)


def test_copy_guard_refuses_an_unnamed_copy(monkeypatch):
    data, release = _march_sheets()
    monkeypatch.delitem(ca_cf18.DEFECT_ROWS, ("34", "2026-03"))
    with pytest.raises(ParseError, match=r"Data_Internal: county rows equal to another county's in every cell; name the copy once read:\n  Sacramento \(34\) 2026-03 = Ventura \(56\) 2026-03 \(65 cells neither blank nor zero\)$"):
        _parse(data, release)


def test_copy_guard_passes_alpine_named_in_october_2025(defects):
    counts, _ = defects  # Alpine row 9 equals Amador row 10; parsing at all is the test
    assert _one(counts, "ca:03", "renewals_due_sar7", "2025-06").value == 163


# Sacramento in March 2025, from FY 2024-25: rows 7-65 (Statewide 7, Sacramento 41, Ventura 63).
# The archive's rows are 479, 513 and 535.
MARCH_2025 = FIX / "ca" / "CF18FY24-25_2025-03.xlsx"


def test_march_2025_fixture_is_the_archived_bytes_trimmed():
    m = _meta(MARCH_2025)
    assert hashlib.sha256(MARCH_2025.read_bytes()).hexdigest() == m["fixture_sha256"]
    assert m["from_archive"] == "data/raw/ca/2026-10-16/CF18FY24-25.xlsx"


def test_sacramento_march_2025_is_null_in_every_cell():
    m = _meta(MARCH_2025)
    counts, mech = parse_cf18(MARCH_2025.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    # Sacramento row 41 equals Ventura row 63 in every cell: H 2,597, I 2,460, X 9.51, AR 3,779, BW 12.
    # Report Month March 2025: the renewal cells are the November 2024 cohort.
    sac = [r for r in counts + mech if r.source_unit_id == "ca:34"]
    assert len(sac) == 68 and all(r.value is None and r.flags == _flags(r.measure, "source_defect") for r in sac)
    assert {r.month for r in sac if isinstance(r, StateRow)} == {"2024-11", "2025-03"}
    assert _one(counts, "ca:56", "renewals_due_sar7", "2024-11").value == 2597
    assert _one(counts, "ca:56", "renewals_due_rrr", "2024-11").value == 2460
    assert _one(counts, "ca:56", "churn_applications_disposed", "2025-03").value == 3779
    # Statewide row 7 (H 176,656) holds the copy and is null in every cell.
    assert all(r.value is None and "source_defect" in r.flags for r in counts + mech if r.source_unit_id == "ca:state")
