import copy
import datetime as dt
import io
import json
from pathlib import Path

import httpx
import openpyxl
import pytest

from snap_panel.crosswalk.nc import CrosswalkError, build_nc_crosswalk
from snap_panel.fetch.nc import (
    REDACT,
    CASELOAD_PAGE_URL,
    TIMELINESS_INDEX_URL,
    ABAWD_LINK_TEXT,
    discover_caseload,
    discover_weeks,
    discover_workbook,
    fetch_nc,
    served_name,
    week_from_label,
)
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.nc import TITLE_PREFIX, _pdf_report, _week_end, parse_abawd, parse_caseload, parse_timeliness, parse_timeliness_lines, pdf_lines

FIX = Path(__file__).parent / "fixtures"
NC = FIX / "nc"
CASELOAD = NC / "FNS-Cases-and-Participants-Website-Data-thru-08-2026.xlsx"
ABAWD = NC / "FNS-ABAWDS-By-Month-By-County-thru-09-2026.xlsx"
JUL12 = NC / "2026-07-12_Timeliness_Jul06_Jul12_2026.pdf"
JUL06_2025 = NC / "2025-07-06_Jun30_Jul06_2025.pdf"
JUL13_XLSX = NC / "2025-07-13_Timeliness_Jul07_Jul13_2025_no_detail.xlsx"
CASELOAD_PAGE = NC / "fns-caseload-statistics-reports.html"
TIMELINESS_INDEX = NC / "fns-application-timeliness-weekly-reports.html"
COUNTIES = FIX / "census" / "national_county2020_nc.txt"


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _one(rows, unit, measure, month=None):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure and (month is None or r.month == month)]
    assert len(hits) == 1, hits
    return hits[0]


# --- caseload -----------------------------------------------------------------


def _caseload(data: bytes, **kw):
    m = _meta(CASELOAD)
    return parse_caseload(data, vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES, **kw)


@pytest.fixture(scope="module")
def caseload():
    return _caseload(CASELOAD.read_bytes())


@pytest.fixture(scope="module")
def small_book() -> bytes:
    """The fixture workbook cut to Summary and four month sheets, for fast mutation."""
    wb = openpyxl.load_workbook(CASELOAD)
    for name in wb.sheetnames:
        if name not in ("Summary", "202509", "202508", "202507", "202503"):
            del wb[name]
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _mutate(book: bytes, edit) -> bytes:
    wb = openpyxl.load_workbook(io.BytesIO(book))
    edit(wb)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_caseload_known_cells(caseload):
    # Read from the sheet XML (unzip), not through the parser.
    # Sheet 202507 row 2: "202507 | Alamance | 11626 | 24188".
    assert _one(caseload, "nc:alamance", "households", "2025-07").value == 11626
    assert _one(caseload, "nc:alamance", "persons", "2025-07").value == 24188
    # Sheet 202507 row 61: "202507 | Mecklenburg | 60642 | 124846".
    assert _one(caseload, "nc:mecklenburg", "persons", "2025-07").value == 124846
    assert _one(caseload, "nc:mecklenburg", "households", "2025-07").county_fips == "37119"
    # Summary row 15: July 2025, Cases 674009, Participants 1357112.
    assert _one(caseload, "nc:state", "households", "2025-07").value == 674009
    assert _one(caseload, "nc:state", "persons", "2025-07").value == 1357112
    # Sheet 202509 row 2: "202509 | Alamance | 11616 | 24109".
    assert _one(caseload, "nc:alamance", "persons", "2025-09").value == 24109


def test_caseload_months_and_units(caseload):
    check_unique(caseload)
    months = sorted({r.month for r in caseload})
    assert months[0] == "2023-01" and months[-1] == "2026-08" and len(months) == 44
    assert len({r.source_unit_id for r in caseload}) == 101
    assert len({r.county_fips for r in caseload if r.county_fips}) == 100
    assert len(caseload) == 44 * 101 * 2
    assert {r.state_fips for r in caseload} == {"37"}
    assert _one(caseload, "nc:alamance", "persons", "2025-07").county_fips == "37001"
    assert _one(caseload, "nc:new_hanover", "persons", "2025-07").source_unit_name == "New Hanover"


def test_state_row_is_its_own_unit(caseload):
    state = [r for r in caseload if r.source_unit_id == "nc:state"]
    assert all(r.county_fips is None and r.flags[0] == "state_total" for r in state)
    assert not [r for r in caseload if "state_total" in r.flags and r.source_unit_id != "nc:state"]


def test_summary_differing_from_county_sum_is_flagged(caseload):
    # Summary row 19, March 2025: Cases 735466; sheet 202503's total row caches SUM = 735446.
    march = _one(caseload, "nc:state", "households", "2025-03")
    assert march.value == 735466 and march.flags == ("state_total", "component_mismatch")
    assert _one(caseload, "nc:state", "persons", "2025-03").flags == ("state_total",)
    flagged = sorted((r.month, r.measure) for r in caseload if "component_mismatch" in r.flags)
    assert flagged == [("2023-04", "households"), ("2025-03", "households")]


def test_reportmonth_slip_is_flagged(caseload):
    # Sheet 202509 row 57: "202508 | Macon | 1816 | 3477" (the month before the sheet's).
    macon = _one(caseload, "nc:macon", "households", "2025-09")
    assert macon.value == 1816 and macon.flags == ("reportmonth_mismatch",)
    # Row 58: "202509 | Madison | 1489 | 2826".
    assert _one(caseload, "nc:madison", "households", "2025-09").flags == ()
    assert len([r for r in caseload if "reportmonth_mismatch" in r.flags]) == 20  # ten rows, two measures


def test_unmutated_small_book_parses(small_book):
    rows = _caseload(_mutate(small_book, lambda wb: None))
    assert sorted({r.month for r in rows}) == ["2025-03", "2025-07", "2025-08", "2025-09"]


def test_reportmonth_two_months_off_rejected(small_book):
    def edit(wb):
        wb["202509"]["A57"] = "202507"  # Macon
    with pytest.raises(ParseError, match="REPORTMONTH"):
        _caseload(_mutate(small_book, edit))


def test_caseload_header_change_rejected(small_book):
    def edit(wb):
        wb["202507"]["D1"] = "RECIPIENTS"
    with pytest.raises(ParseError, match="header changed"):
        _caseload(_mutate(small_book, edit))


def test_unknown_county_rejected(small_book):
    def edit(wb):
        wb["202507"]["B2"] = "Alamanze"
    with pytest.raises(ParseError, match="not a North Carolina county"):
        _caseload(_mutate(small_book, edit))


def test_non_integer_count_rejected(small_book):
    def edit(wb):
        wb["202507"]["C2"] = "11,626"
    with pytest.raises(ParseError, match="not a count"):
        _caseload(_mutate(small_book, edit))


def test_blank_count_is_null_and_flagged(small_book):
    def edit(wb):
        wb["202507"]["C2"] = None  # Alamance cases
    rows = _caseload(_mutate(small_book, edit))
    r = _one(rows, "nc:alamance", "households", "2025-07")
    assert r.value is None and r.flags == ("not_reported",)
    # A county sum with a hole in it cannot be compared with the Summary.
    assert _one(rows, "nc:state", "households", "2025-07").flags == ("state_total",)


def test_month_missing_from_summary_rejected(small_book):
    def edit(wb):
        ws = wb["Summary"]
        for row in ws.iter_rows(min_row=2):
            if isinstance(row[0].value, dt.datetime) and (row[0].value.year, row[0].value.month) == (2025, 7):
                row[0].value = dt.datetime(2019, 7, 1)
    with pytest.raises(ParseError, match="no Summary row"):
        _caseload(_mutate(small_book, edit))


def test_rows_after_total_rejected(small_book):
    def edit(wb):
        wb["202507"]["A104"] = "Note"
    with pytest.raises(ParseError, match="after the total"):
        _caseload(_mutate(small_book, edit))


def test_crosswalk_requires_all_100_counties():
    names = [line.split("|")[4].removesuffix(" County") for line in COUNTIES.read_text().splitlines()[1:]]
    assert len(build_nc_crosswalk(names, COUNTIES)) == 100
    with pytest.raises(CrosswalkError, match="missing"):
        build_nc_crosswalk(names[1:], COUNTIES)
    with pytest.raises(CrosswalkError, match="twice"):
        build_nc_crosswalk(names + names[:1], COUNTIES)


# --- ABAWD counts -------------------------------------------------------------


def _abawd(data: bytes, **kw):
    m = _meta(ABAWD)
    return parse_abawd(data, vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES, **kw)


@pytest.fixture(scope="module")
def abawd():
    return _abawd(ABAWD.read_bytes())


def _abawd_mutated(edit) -> list:
    return _abawd(_mutate(ABAWD.read_bytes(), edit))


def test_abawd_known_cells(abawd):
    # Read from the sheet XML (unzip), not through the parser.
    # Sheet 202507 row 2: "Alamance | 275 | 59"; row 61: "Mecklenburg | 1754 | 507".
    assert _one(abawd, "nc:alamance", "abawd_active", "2025-07").value == 275
    assert _one(abawd, "nc:alamance", "abawd_closed", "2025-07").value == 59
    assert _one(abawd, "nc:mecklenburg", "abawd_active", "2025-07").value == 1754
    assert _one(abawd, "nc:mecklenburg", "abawd_closed", "2025-07").county_fips == "37119"
    # Summary row 16 (Report Month 2025-07-25): 20797 active, 5209 closed.
    assert _one(abawd, "nc:state", "abawd_active", "2025-07").value == 20797
    assert _one(abawd, "nc:state", "abawd_closed", "2025-07").value == 5209
    # Sheet 202101 row 2: "Alamance | 32 | 0". A printed zero stays zero.
    jan21 = _one(abawd, "nc:alamance", "abawd_closed", "2021-01")
    assert jan21.value == 0 and jan21.flags == ()
    assert _one(abawd, "nc:alamance", "abawd_active", "2021-01").value == 32
    # Summary row 70 (2021-01-21): 2509, 20. Row 12 (2025-11-25): 1245, 112.
    assert _one(abawd, "nc:state", "abawd_active", "2021-01").value == 2509
    assert _one(abawd, "nc:state", "abawd_closed", "2025-11").value == 112
    # Sheet 202511 row 96: "Watauga | 4 | 0".
    assert _one(abawd, "nc:watauga", "abawd_active", "2025-11").value == 4


def test_abawd_months_and_units(abawd):
    check_unique(abawd)
    months = sorted({r.month for r in abawd})
    assert months[0] == "2021-01" and months[-1] == "2026-09" and len(months) == 69
    assert {r.measure for r in abawd} == {"abawd_active", "abawd_closed"}
    assert len({r.source_unit_id for r in abawd}) == 101
    assert len({r.county_fips for r in abawd if r.county_fips}) == 100
    assert len(abawd) == 69 * 101 * 2
    state = [r for r in abawd if r.source_unit_id == "nc:state"]
    assert len(state) == 69 * 2 and all(r.county_fips is None and r.flags[0] == "state_total" for r in state)


def test_abawd_summary_equals_county_sums(abawd):
    # In this vintage the Summary equals the county sums (and each sheet's
    # Grand Total) in every month, checked outside the parser.
    assert not [r for r in abawd if "component_mismatch" in r.flags]


def test_abawd_known_stray_cells_ignored(abawd):
    # Sheet 202310 row 78: "Richmond | 927 | 77 |  | 2"; sheet 202503 row 92:
    # "Vance | 274 | 84" with 34 in column L. Neither is a count.
    assert _one(abawd, "nc:richmond", "abawd_active", "2023-10").value == 927
    assert _one(abawd, "nc:richmond", "abawd_closed", "2023-10").value == 77
    assert _one(abawd, "nc:vance", "abawd_closed", "2025-03").value == 84


def test_abawd_unknown_stray_cell_rejected():
    def edit(wb):
        wb["202507"]["E2"] = 5  # Alamance
    with pytest.raises(ParseError, match="unheaded column E"):
        _abawd_mutated(edit)


def test_abawd_header_change_rejected():
    def edit(wb):
        wb["202507"]["C1"] = "SANCTIONED COUNT"
    with pytest.raises(ParseError, match="header changed"):
        _abawd_mutated(edit)


def test_abawd_summary_header_change_rejected():
    def edit(wb):
        wb["Summary"]["B1"] = "ACTIVE"
    with pytest.raises(ParseError, match="Summary: header changed"):
        _abawd_mutated(edit)


def test_abawd_county_count_rejected():
    def edit(wb):
        wb["202507"].delete_rows(2)  # Alamance
    with pytest.raises(ParseError, match="99 county rows, expected 100"):
        _abawd_mutated(edit)


def test_abawd_unknown_county_rejected():
    def edit(wb):
        wb["202507"]["A2"] = "Alamanze"
    with pytest.raises(ParseError, match="not a North Carolina county"):
        _abawd_mutated(edit)


def test_abawd_non_integer_count_rejected():
    def edit(wb):
        wb["202507"]["B2"] = "275 "
    with pytest.raises(ParseError, match="not a count"):
        _abawd_mutated(edit)


def test_abawd_summary_differing_from_county_sum_is_flagged():
    def edit(wb):
        wb["Summary"]["B16"] = 20798  # July 2025 active; the county sum is 20797
    rows = _abawd_mutated(edit)
    assert _one(rows, "nc:state", "abawd_active", "2025-07").flags == ("state_total", "component_mismatch")
    assert _one(rows, "nc:state", "abawd_closed", "2025-07").flags == ("state_total",)


def test_abawd_blank_count_is_null_and_flagged():
    def edit(wb):
        wb["202507"]["C2"] = None  # Alamance closed
    rows = _abawd_mutated(edit)
    r = _one(rows, "nc:alamance", "abawd_closed", "2025-07")
    assert r.value is None and r.flags == ("not_reported",)
    assert _one(rows, "nc:state", "abawd_closed", "2025-07").flags == ("state_total",)


def test_abawd_missing_month_sheet_rejected():
    def edit(wb):
        del wb["202507"]
    with pytest.raises(ParseError, match=r"months with no sheet: \['2025-07'\]"):
        _abawd_mutated(edit)


# --- weekly timeliness --------------------------------------------------------


def _timeliness(path: Path, **kw):
    m = _meta(path)
    return parse_timeliness(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES, **kw)


def _from_lines(pages, **kw):
    return parse_timeliness_lines(pages, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


@pytest.fixture(scope="module")
def jul12():
    return _timeliness(JUL12, expected_end=dt.date(2026, 7, 12))


@pytest.fixture(scope="module")
def jul12_lines():
    return pdf_lines(JUL12.read_bytes())


def _replace(pages, old: str, new: str) -> list[list[str]]:
    """Copy of pages with the one line that starts with `old` changed to start with `new`."""
    pages = copy.deepcopy(pages)
    hits = [(i, j) for i, p in enumerate(pages) for j, line in enumerate(p) if line.startswith(old)]
    assert len(hits) == 1, hits
    i, j = hits[0]
    pages[i][j] = new + pages[i][j][len(old):]
    return pages


def test_timeliness_known_cells(jul12):
    # Read with pdftotext -layout, not pdfplumber:
    # "Alamance  87 91.58  8 8.42  34 100.00  0 0.00  121 93.80  8 6.20"
    assert _one(jul12, "nc:alamance", "apps_timely_not_expedited").value == 87
    assert _one(jul12, "nc:alamance", "apps_timely_not_expedited_pct").value == 91.58
    assert _one(jul12, "nc:alamance", "apps_untimely_not_expedited").value == 8
    assert _one(jul12, "nc:alamance", "apps_untimely_not_expedited_pct").value == 8.42
    assert _one(jul12, "nc:alamance", "apps_timely_expedited_pct").value == 100.0
    assert _one(jul12, "nc:alamance", "apps_untimely_expedited").value == 0
    assert _one(jul12, "nc:alamance", "apps_timely_all").value == 121
    assert _one(jul12, "nc:alamance", "apps_untimely_all_pct").value == 6.20
    # "Mecklenburg  679 93.27  49 6.73  382 94.09  24 5.91  1061 93.56  73 6.44"
    assert _one(jul12, "nc:mecklenburg", "apps_timely_all").value == 1061
    assert _one(jul12, "nc:mecklenburg", "apps_untimely_expedited").value == 24
    # "New Hanover  94 96.91  3 3.09  60 98.36  1 1.64  154 97.47  4 2.53"
    assert _one(jul12, "nc:new_hanover", "apps_timely_all_pct").value == 97.47
    # "All Counties  5693 95.50  268 4.50  3512 97.75  81 2.25  9205 96.35  349 3.65"
    assert _one(jul12, "nc:state", "apps_timely_all").value == 9205
    assert _one(jul12, "nc:state", "apps_untimely_all").value == 349
    assert _one(jul12, "nc:state", "apps_timely_not_expedited_pct").value == 95.50


def test_timeliness_period_and_units(jul12):
    assert {(r.period_type, r.period_start, r.period_end) for r in jul12} == {("week", dt.date(2026, 7, 6), dt.date(2026, 7, 12))}
    assert len({r.source_unit_id for r in jul12}) == 101 and len(jul12) == 101 * 12
    assert {r.measure for r in jul12 if r.unit == "percent"} == {f"apps_{k}_{g}_pct" for k in ("timely", "untimely") for g in ("not_expedited", "expedited", "all")}
    assert {r.unit for r in jul12 if not r.measure.endswith("_pct")} == {"count"}
    assert _one(jul12, "nc:alamance", "apps_timely_all").county_fips == "37001"
    state = [r for r in jul12 if r.source_unit_id == "nc:state"]
    assert all(r.county_fips is None and r.flags == ("state_total",) for r in state)
    assert not [r for r in jul12 if "component_mismatch" in r.flags]


def test_group_with_no_approvals_is_null_and_flagged(jul12):
    # "Gates  4 100.00  0 0.00  0 0  0 0  4 100.00  0 0.00": no expedited approvals.
    pct = _one(jul12, "nc:gates", "apps_timely_expedited_pct")
    assert pct.value is None and pct.flags == ("no_approvals",)
    assert _one(jul12, "nc:gates", "apps_untimely_expedited_pct").value is None
    # The counts are real zeros, not missing.
    assert _one(jul12, "nc:gates", "apps_timely_expedited").value == 0
    assert _one(jul12, "nc:gates", "apps_timely_expedited").flags == ()
    # "Tyrrell  0 0  0 0  1 100.00  0 0.00  1 100.00  0 0.00": no non-expedited approvals.
    assert _one(jul12, "nc:tyrrell", "apps_timely_not_expedited_pct").flags == ("no_approvals",)
    assert {r.source_unit_name for r in jul12 if "no_approvals" in r.flags} == {"Gates", "Graham", "Watauga", "Tyrrell"}


def test_2025_layout_without_summary_page():
    rows = _timeliness(JUL06_2025, expected_end=dt.date(2025, 7, 6))
    # pdftotext -layout: "Alamance  75 96.15  3 3.85  48 100.00  0 0.00  123 97.62  3 2.38"
    assert _one(rows, "nc:alamance", "apps_timely_not_expedited").value == 75
    assert _one(rows, "nc:alamance", "apps_timely_all_pct").value == 97.62
    # "Yancey  5 83.33  1 16.67  3 100.00  0 0.00  8 88.89  1 11.11"
    assert _one(rows, "nc:yancey", "apps_untimely_all_pct").value == 11.11
    # "All Counties  4679 92.86  360 7.14  2668 93.84  175 6.16  7347 93.21  535 6.79"
    assert _one(rows, "nc:state", "apps_timely_all").value == 7347
    assert {r.period_start for r in rows} == {dt.date(2025, 6, 30)}


def test_xlsx_week():
    rows = _timeliness(JUL13_XLSX, expected_end=dt.date(2025, 7, 13))
    # From the sheet XML, County row 7: "Alamance 82 96.47 3 3.53 52 91.23 5 8.77 134 94.37 8 5.63".
    assert _one(rows, "nc:alamance", "apps_timely_not_expedited").value == 82
    assert _one(rows, "nc:alamance", "apps_timely_expedited_pct").value == 91.23
    assert _one(rows, "nc:alamance", "apps_untimely_all").value == 8
    # Row 52: "Hertford 35 100 0 0 13 100 0 0 48 100 0 0" (whole numbers stored as integers).
    assert _one(rows, "nc:hertford", "apps_untimely_all_pct").value == 0.0
    assert _one(rows, "nc:hertford", "apps_untimely_all_pct").flags == ()
    # Row 54: "Hyde 0 0 0 0 5 100 0 0 5 100 0 0": no non-expedited approvals.
    assert _one(rows, "nc:hyde", "apps_timely_not_expedited_pct").flags == ("no_approvals",)
    # Row 107: "All Counties 5860 92.59 469 7.41 3814 93.05 285 6.95 9674 92.77 754 7.23".
    assert _one(rows, "nc:state", "apps_timely_all").value == 9674
    assert _one(rows, "nc:state", "apps_timely_all_pct").value == 92.77
    assert {(r.period_start, r.period_end) for r in rows} == {(dt.date(2025, 7, 7), dt.date(2025, 7, 13))}
    assert len(rows) == 101 * 12


def test_xlsx_extra_cell_rejected():
    def edit(wb):
        wb["County"]["N7"] = 1  # a thirteenth value on the Alamance row
    m = _meta(JUL13_XLSX)
    with pytest.raises(ParseError, match="expected 12 values"):
        parse_timeliness(_mutate(JUL13_XLSX.read_bytes(), edit), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_xlsx_weekly_sheet_must_agree():
    def edit(wb):
        wb["Weekly"]["B8"] = 9675  # ALL timely; the County sheet's All Counties says 9674
    m = _meta(JUL13_XLSX)
    with pytest.raises(ParseError, match="summary ALL"):
        parse_timeliness(_mutate(JUL13_XLSX.read_bytes(), edit), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_xlsx_rows_after_weekly_summary_rejected():
    def edit(wb):
        wb["Weekly"]["A10"] = "Note"
    m = _meta(JUL13_XLSX)
    with pytest.raises(ParseError, match="rows after the summary"):
        parse_timeliness(_mutate(JUL13_XLSX.read_bytes(), edit), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_week_must_agree_with_label():
    with pytest.raises(ParseError, match="labeled 2026-07-19"):
        _timeliness(JUL12, expected_end=dt.date(2026, 7, 19))


def test_unmutated_lines_parse(jul12_lines):
    assert len(_from_lines(copy.deepcopy(jul12_lines))) == 101 * 12


def test_other_report_rejected(jul12_lines):
    # The "December 1 - December 7" 2025 link serves a recertification report with this title.
    pages = copy.deepcopy(jul12_lines)
    pages[0][0] = "FNS Recertifications Statewide with End Date 11/01/2025 - 11/30/2025"
    with pytest.raises(ParseError, match="not a weekly FNS application timeliness report"):
        _from_lines(pages)


def test_title_must_match_on_every_page(jul12_lines):
    pages = copy.deepcopy(jul12_lines)
    pages[2][0] = pages[2][0].replace("JULY 12", "JULY 19")
    with pytest.raises(ParseError, match="page 3: title"):
        _from_lines(pages)


def test_column_header_change_rejected(jul12_lines):
    pages = copy.deepcopy(jul12_lines)
    pages[1][1] = "Not Expedited Expedited All Applications"
    with pytest.raises(ParseError, match="column header"):
        _from_lines(pages)


def test_percent_disagreeing_with_counts_rejected(jul12_lines):
    pages = _replace(jul12_lines, "Alamance 87 91.58", "Alamance 87 91.68")
    with pytest.raises(ParseError, match="does not match 87 of 95"):
        _from_lines(pages)


def test_zero_mark_with_approvals_rejected(jul12_lines):
    # Gates prints "0 0 0 0" for its empty expedited group; give it one approval.
    pages = _replace(jul12_lines, "Gates 4 100.00 0 0.00 0 0", "Gates 4 100.00 0 0.00 1 0")
    with pytest.raises(ParseError, match="printed 0 for 1 of 1"):
        _from_lines(pages)


def test_percent_printed_for_empty_group_rejected(jul12_lines):
    pages = _replace(jul12_lines, "Gates 4 100.00 0 0.00 0 0", "Gates 4 100.00 0 0.00 0 0.00")
    with pytest.raises(ParseError, match="printed for a group with no approvals"):
        _from_lines(pages)


def test_non_integer_count_in_report_rejected(jul12_lines):
    pages = _replace(jul12_lines, "Alamance 87", "Alamance 8O")
    with pytest.raises(ParseError, match="not a count"):
        _from_lines(pages)


def test_short_row_rejected(jul12_lines):
    pages = _replace(jul12_lines, "Alamance 87 91.58 ", "Alamance ")
    with pytest.raises(ParseError, match="Alamance"):
        _from_lines(pages)


def test_long_row_rejected(jul12_lines):
    pages = _replace(jul12_lines, "Alamance 87", "Alamance 87 87")
    with pytest.raises(ParseError, match="'Alamance 87' is not a North Carolina county"):
        _from_lines(pages)


def test_unknown_county_in_report_rejected(jul12_lines):
    pages = _replace(jul12_lines, "Alamance", "Alamanze")
    with pytest.raises(ParseError, match="not a North Carolina county"):
        _from_lines(pages)


def test_row_after_all_counties_rejected(jul12_lines):
    pages = copy.deepcopy(jul12_lines)
    pages[3].append("Note 1 1.00 1 1.00 1 1.00 1 1.00 1 1.00 1 1.00")
    with pytest.raises(ParseError, match="row after"):
        _from_lines(pages)


def test_summary_page_must_agree(jul12_lines):
    # Page 5: "ALL 9205 96.35 349 3.65 9554".
    pages = _replace(jul12_lines, "ALL 9205", "ALL 9206")
    with pytest.raises(ParseError, match="summary ALL"):
        _from_lines(pages)


def test_component_mismatch_flagged(jul12_lines):
    # Alamance All Approved timely 121 -> 122, with a percentage that agrees (122 of 130).
    pages = _replace(jul12_lines, "Alamance 87 91.58 8 8.42 34 100.00 0 0.00 121 93.80 8 6.20", "Alamance 87 91.58 8 8.42 34 100.00 0 0.00 122 93.85 8 6.15")
    rows = _from_lines(pages)
    assert "component_mismatch" in _one(rows, "nc:alamance", "apps_timely_all").flags
    assert "component_mismatch" not in _one(rows, "nc:alamance", "apps_untimely_all").flags
    # All Counties 9205 no longer equals the county sum.
    assert _one(rows, "nc:state", "apps_timely_all").flags == ("state_total", "component_mismatch")


# --- fetch ----------------------------------------------------------------------


def test_discover_caseload_from_archived_page():
    assert discover_caseload(CASELOAD_PAGE.read_text(encoding="utf-8")) == _meta(CASELOAD)["url"]


def test_discover_abawd_from_archived_page():
    # The 2026-10-04 page links "FNS Monthly ABAWD Counts" to the August 2026 workbook.
    page = CASELOAD_PAGE.read_text(encoding="utf-8")
    assert discover_workbook(page, ABAWD_LINK_TEXT) == "https://www.ncdhhs.gov/fns-abawds-month-county-thru-08-2026/download?attachment"


def test_two_caseload_links_rejected():
    page = CASELOAD_PAGE.read_text(encoding="utf-8")
    page += '<a href="/fns-cases-and-participants-website-data-thru-09-2026/download?attachment">FNS Cases and Participants</a>'
    with pytest.raises(RuntimeError, match="once"):
        discover_caseload(page)


def test_discover_weeks_from_archived_index():
    weeks = discover_weeks(TIMELINESS_INDEX.read_text(encoding="utf-8"))
    ends = list(weeks)
    assert ends[0] == dt.date(2025, 7, 6) and ends[-1] == dt.date(2026, 9, 27) and len(ends) == 64
    # December 15 to 21, 2025 has no link.
    assert dt.date(2025, 12, 21) not in weeks
    assert weeks[dt.date(2025, 7, 13)] == "https://www.ncdhhs.gov/timeliness-jul07-jul13/download?attachment"
    assert weeks[dt.date(2026, 7, 12)] == _meta(JUL12)["url"]
    # Linked from both the 2025 and 2026 panels.
    assert weeks[dt.date(2026, 1, 4)] == "https://www.ncdhhs.gov/fns-weekly-timeliness-dec29-jan04-2026/download?attachment"


def test_week_labels():
    assert week_from_label("December 29 - January 04 2026", 2025) == (dt.date(2025, 12, 29), dt.date(2026, 1, 4))
    assert week_from_label("July 28 - August 3", 2025) == (dt.date(2025, 7, 28), dt.date(2025, 8, 3))
    assert week_from_label("September 7 - September 13", 2026) == (dt.date(2026, 9, 7), dt.date(2026, 9, 13))
    # As the index printed it on 2026-12-21.
    assert week_from_label("November 30 December 6", 2026) == (dt.date(2026, 11, 30), dt.date(2026, 12, 6))
    for label in ("Dec 21 - 27", "November 30December 6", "November 30 - 6", "November 30"):
        with pytest.raises(RuntimeError, match="not 'Month D"):
            week_from_label(label, 2026)


def test_a_label_without_its_hyphen_is_still_held_to_a_week():
    html = TIMELINESS_INDEX.read_text(encoding="utf-8")
    assert discover_weeks(html.replace(">July 28 - August 3<", ">July 28 August 3<")) == discover_weeks(html)
    with pytest.raises(RuntimeError, match="not a Monday-to-Sunday week"):
        discover_weeks(html.replace(">July 28 - August 3<", ">July 28 August 4<"))


def test_week_that_is_not_seven_days_rejected():
    page = TIMELINESS_INDEX.read_text(encoding="utf-8").replace(">July 28 - August 3<", ">July 28 - August 4<")
    with pytest.raises(RuntimeError, match="not a Monday-to-Sunday week"):
        discover_weeks(page)


def test_two_files_for_one_week_rejected():
    page = TIMELINESS_INDEX.read_text(encoding="utf-8").replace(">July 21 - July 27<", ">July 28 - August 3<")
    with pytest.raises(RuntimeError, match="two files"):
        discover_weeks(page)


def test_report_title_with_a_three_letter_month():
    # The report for December 7 to 13, 2026 is titled "... FOR THE WEEK ENDING DEC 13, 2026".
    assert _week_end(TITLE_PREFIX + "DEC 13, 2026", TITLE_PREFIX, "page 1") == dt.date(2026, 12, 13)
    for date in ("DECE 13, 2026", "DEC. 13, 2026", "DEC 13", "XYZ 13, 2026"):
        with pytest.raises(ParseError, match="no week-ending date"):
            _week_end(TITLE_PREFIX + date, TITLE_PREFIX, "page 1")
    # The county pages and the summary page both carry the date.
    pages = pdf_lines(JUL12.read_bytes())
    short = [[line.replace("ENDING JULY 12", "ENDING JUL 12") for line in page] for page in pages]
    assert short != pages and _pdf_report(short) == _pdf_report(pages)


def test_served_name_requires_content_disposition():
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200)))
    with pytest.raises(RuntimeError, match="names no file"):
        served_name("https://www.ncdhhs.gov/x/download?attachment", client)


def _workbook_with_detail() -> bytes:
    wb = openpyxl.Workbook()
    wb.active.title = "County"
    wb.create_sheet("Weekly")
    wb.create_sheet("Detailed Data").append(["Applicationid", "County Name"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.parametrize("fails", [False, True], ids=["every request answers", "every request fails once"])
def test_fetch_archives_pages_workbook_and_weeks(tmp_path, fails):
    from snap_panel.fetch.nc import CASELOAD_LINK_TEXT, discover_workbook

    raw = tmp_path / "data" / "raw"
    pdf = JUL12.read_bytes()
    page_html = CASELOAD_PAGE.read_text(encoding="utf-8")
    workbooks = {discover_workbook(page_html, CASELOAD_LINK_TEXT), discover_workbook(page_html, ABAWD_LINK_TEXT)}

    asked = set()

    def handler(req):
        url = str(req.url)
        if fails and (req.method, url) not in asked:
            asked.add((req.method, url))
            if len(asked) % 2:
                raise httpx.RemoteProtocolError("Server disconnected", request=req)
            return httpx.Response(503)
        if url == CASELOAD_PAGE_URL:
            return httpx.Response(200, content=CASELOAD_PAGE.read_bytes())
        if url == TIMELINESS_INDEX_URL:
            return httpx.Response(200, content=TIMELINESS_INDEX.read_bytes())
        slug = url.split("/")[3]
        if url in REDACT:  # the one week served as a workbook, with its record-level sheet
            headers = {"content-disposition": 'attachment; filename="Timeliness_Jul07_Jul13_2025.xlsx"'}
            return httpx.Response(200, headers=headers, content=b"" if req.method == "HEAD" else _workbook_with_detail())
        if url in workbooks:  # the caseload and ABAWD workbooks: the archiver checks the bytes are a workbook
            headers = {"content-disposition": f'attachment; filename="{slug}.xlsx"'}
            return httpx.Response(200, headers=headers, content=b"" if req.method == "HEAD" else b"PK\x03\x04" + url.encode())
        headers = {"content-disposition": f'attachment; filename="{slug}.pdf"'}
        return httpx.Response(200, headers=headers, content=b"" if req.method == "HEAD" else pdf + url.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    recs = fetch_nc(raw_dir=raw, fetch_date=dt.date(2026, 10, 4), client=client, pause=0)
    names = [Path(r.path).name for r in recs]
    (week,) = [r for r in recs if r.url in REDACT]
    assert Path(week.path).name == "2025-07-13_Timeliness_Jul07_Jul13_2025.xlsx"
    assert week.note.startswith("sheets dropped before archiving: Detailed Data")
    assert openpyxl.load_workbook((tmp_path / week.path)).sheetnames == ["County", "Weekly"]
    assert names[:5] == [
        "fns-caseload-statistics-reports.html",
        "fns-cases-and-participants-website-data-thru-08-2026.xlsx",
        "fns-abawds-month-county-thru-08-2026.xlsx",
        "fns-application-timeliness-weekly-reports.html",
        "2025-07-06_fns-weekly-timeliness-jun30-jul06-2025.pdf",
    ]
    assert "2025-07-13_Timeliness_Jul07_Jul13_2025.xlsx" in names
    assert len(recs) == 4 + 64
    assert len(list((raw / "nc" / "2026-10-04").iterdir())) == 68
    assert len(asked) == (2 + 2 * 66 if fails else 0)  # the two pages, then a HEAD and a GET a file


def test_negative_count_rejected(small_book):
    def edit(wb):
        wb["202507"]["C2"] = -11626  # Alamance cases
    with pytest.raises(ParseError, match="negative count -11626"):
        _caseload(_mutate(small_book, edit))


def test_a_month_twice_in_the_summary_rejected(small_book):
    def edit(wb):
        wb["Summary"].append([dt.datetime(2025, 7, 25), 1, 1])  # the days printed are noise, so this is July again
    with pytest.raises(ParseError, match="sheet Summary: 2025-07 listed twice"):
        _caseload(_mutate(small_book, edit))
