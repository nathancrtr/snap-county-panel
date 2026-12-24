import argparse
import copy
import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

import httpx
import pdfplumber
import pytest

from snap_panel.crosswalk.la import PARISHES, check_against_census
from snap_panel.fetch.archive import USER_AGENT, archive
from snap_panel.fetch.la import CLOSURES_2026, discover_reports, fetch_la, fetch_la_wayback, index_url, keep_closures_capture
from snap_panel.fetch.wayback import CDX_FIELDS, Capture
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.la import (
    EFFECTIVE_MONTH_DISPUTED,
    EditionDifference,
    ReportFile,
    Row,
    SLIPPED_ROWS,
    ZERO_ROWS,
    _check_row,
    check_age_against_part_reg,
    compare_closure_editions,
    parse_closures,
    parse_sfy,
    repeated_closure_months,
    parse_table,
    table_rows,
    report_kind,
)

FIX = Path(__file__).parent / "fixtures"
LA = FIX / "la"
PART_REG = LA / "fy2026_FS_Part_Reg.pdf"
AGE = LA / "fy2026_FS_Age.pdf"
APPS = LA / "fy2026_FS_Apps.pdf"
APPS_2025 = LA / "fy2025_fs_Apps.pdf"
CLOSURES = LA / "fy2026_FS_Closures.pdf"
CLOSURES_2027 = LA / "fy2027_FS_Closures.pdf"
CLOSURES_DEC_2025 = LA / "20260116004051_fy2026_FS_Closures.pdf"  # LDH's file of December 2025, a Wayback capture
INDEX = LA / "program-statistics-2025-2026.html"
COUNTIES = FIX / "census" / "national_county2020_la.txt"

# The quoted lines below are pdfplumber extract_text() output from the fixture,
# read with the page number given, not output of the parser.


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _words(pdf: Path) -> list[list[dict]]:
    with pdfplumber.open(pdf) as doc:
        return [p.extract_words() for p in doc.pages]


def _file(pdf: Path, pages=None) -> ReportFile:
    m = _meta(pdf)
    return ReportFile(pages if pages is not None else _words(pdf), m["fetch_date"], m["raw_sha256"])


def _find(pages, page_no: int, text: str, nth: int = 0) -> dict:
    """The nth word on a 1-based page with this text."""
    return [w for w in pages[page_no - 1] if w["text"] == text][nth]


def _cell(pages, page_no: int, label: str, text: str) -> dict:
    """The word with this text on the first line of a 1-based page that starts with label's first word."""
    page = pages[page_no - 1]
    for lw in (w for w in page if w["text"] == label):
        hits = [w for w in page if w["text"] == text and abs(w["top"] - lw["top"]) < 3 and w["x0"] > lw["x0"]]
        if hits:
            return hits[0]
    raise AssertionError(f"no {text!r} on a {label!r} line of page {page_no}")


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure and r.month == month]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def words():
    return {"part_reg": _words(PART_REG), "age": _words(AGE), "apps": _words(APPS), "closures": _words(CLOSURES)}


@pytest.fixture(scope="module")
def rows(words):
    files = {
        "part_reg": _file(PART_REG, words["part_reg"]),
        "age": _file(AGE, words["age"]),
        "apps": _file(APPS, words["apps"]),
        "closures": _file(CLOSURES, words["closures"]),
    }
    return parse_sfy(files, sfy=2026)


def test_known_cells_july_2025(rows):
    # Part_Reg page 23: "Jefferson 29,971 390 30,361 59,686 $11,367,047.00 $0.00 $11,367,047.00"
    assert _one(rows, "la:jefferson", "households_snap", "2025-07").value == 29971
    assert _one(rows, "la:jefferson", "households_lacap", "2025-07").value == 390
    assert _one(rows, "la:jefferson", "households", "2025-07").value == 30361
    assert _one(rows, "la:jefferson", "persons", "2025-07").value == 59686
    assert _one(rows, "la:jefferson", "benefits_usd", "2025-07").value == 11367047
    # Part_Reg page 23: "St. John 4,251 45 4,296 8,982 ..." is St. John the Baptist.
    st_john = _one(rows, "la:st_john_the_baptist", "persons", "2025-07")
    assert st_john.value == 8982 and st_john.county_fips == "22095" and st_john.source_unit_name == "St. John"
    # Part_Reg page 24: "STATE TOTALS 391,329 5,528 396,857 805,633 $148,695,358.80 ..."
    assert _one(rows, "la:state", "households", "2025-07").value == 396857
    assert _one(rows, "la:state", "persons", "2025-07").value == 805633
    # Age page 23: "Jefferson 27,341 32,345 59,686"
    assert _one(rows, "la:jefferson", "persons_children", "2025-07").value == 27341
    assert _one(rows, "la:jefferson", "persons_adults", "2025-07").value == 32345
    # Age page 24: "STATE TOTALS 363,165 442,468 805,633"
    assert _one(rows, "la:state", "persons_children", "2025-07").value == 363165
    assert _one(rows, "la:state", "persons_adults", "2025-07").value == 442468
    # Apps page 23: "Jefferson 2,920 21 2,941 1,617 10 1,627 1,387 9 1,396 53.82% 46.18%"
    assert _one(rows, "la:jefferson", "applications", "2025-07").value == 2941
    assert _one(rows, "la:jefferson", "applications_lacap", "2025-07").value == 21
    assert _one(rows, "la:jefferson", "applications_certified", "2025-07").value == 1627
    assert _one(rows, "la:jefferson", "applications_rejected_snap", "2025-07").value == 1387
    # Apps page 24: "STATE TOTALS 36,868 242 37,110 20,915 178 21,093 16,826 63 16,889 55.53% 44.47%"
    assert _one(rows, "la:state", "applications", "2025-07").value == 37110
    assert _one(rows, "la:state", "applications_rejected", "2025-07").value == 16889


def test_other_and_virtual_rows_are_one_non_county_unit(rows):
    # Part_Reg page 24: "Other/Virtual Totals 229 1 230 417 $292.00 $0.00 $292.00"
    r = _one(rows, "la:other_virtual", "persons", "2025-07")
    assert r.value == 417 and r.county_fips is None and r.source_unit_name == "Other/Virtual Totals"
    # Age page 24 prints the same subtotal as "Others Totals 176 241 417".
    assert _one(rows, "la:other_virtual", "persons_children", "2025-07").value == 176


def test_benefit_cents_rounded_and_flagged(rows):
    # Part_Reg page 24: "Caddo 23,943 406 24,349 48,957 $8,944,944.80 $0.00 $8,944,944.80"
    caddo = _one(rows, "la:caddo", "benefits_usd", "2025-07")
    assert caddo.value == 8944945 and "cents_rounded" in caddo.flags
    assert "cents_rounded" not in _one(rows, "la:jefferson", "benefits_usd", "2025-07").flags
    # Page 24 STATE TOTALS "$148,695,358.80"
    assert _one(rows, "la:state", "benefits_usd", "2025-07").value == 148695359


def test_months_units_and_fips(rows):
    check_unique(rows)
    parish_months = sorted({r.month for r in rows if r.measure == "persons"})
    assert parish_months == [f"2025-{m:02d}" for m in range(7, 13)] + [f"2026-{m:02d}" for m in range(1, 7)]
    closure_months = sorted({r.month for r in rows if r.measure.startswith("closures_")})
    assert closure_months == [f"2025-{m:02d}" for m in range(8, 13)] + [f"2026-{m:02d}" for m in range(1, 8)]
    assert len({r.source_unit_id for r in rows}) == 64 + 2
    assert len({r.county_fips for r in rows if r.county_fips}) == 64
    assert {r.state_fips for r in rows} == {"22"}
    state = [r for r in rows if r.source_unit_id == "la:state"]
    assert all(r.county_fips is None and "state_total" in r.flags for r in state)
    assert not [r for r in rows if "state_total" in r.flags and r.source_unit_id != "la:state"]
    # 66 units x 16 measures x 12 months, plus closure rows
    assert len([r for r in rows if not r.measure.startswith("closures_")]) == 66 * 16 * 12


def test_month_detection(rows):
    # Part_Reg page 18 is headed "OCTOBER 2025" and ends "STATE TOTALS 382,344 5,359 387,703 785,992 ...";
    # page 20 "SEPTEMBER 2025" ends "STATE TOTALS 386,039 5,430 391,469 792,769 ...".
    assert _one(rows, "la:state", "households", "2025-10").value == 387703
    assert _one(rows, "la:state", "households", "2025-09").value == 391469
    # Age prints its month in title case ("July 2025", page 23).
    assert _one(rows, "la:state", "persons_children", "2025-07").month == "2025-07"
    assert report_kind("fy2026_FS_Part_Reg.pdf") == (2026, "part_reg")
    assert report_kind("fy2025_fs_Age.pdf") == (2025, "age")


def test_months_must_belong_to_the_sfy(words):
    files = {k: ReportFile(words[k], "x", "x") for k in words}
    with pytest.raises(ParseError, match="July 2026 onward"):
        parse_sfy(files, sfy=2027)


def test_pages_of_one_month_must_agree(words):
    pages = copy.deepcopy(words["part_reg"])
    _find(pages, 24, "JULY")["text"] = "JUNE"  # page 23 still says JULY 2025
    with pytest.raises(ParseError, match="month ends on page 23 before STATE TOTALS"):
        parse_table("part_reg", pages)


def test_missing_report_rejected(words):
    files = {k: ReportFile(words[k], "x", "x") for k in ("part_reg", "age", "closures")}
    with pytest.raises(ParseError, match=r"no \['apps'\] report"):
        parse_sfy(files, sfy=2026)


def test_the_move_to_the_department_of_health_is_not_a_series_break(rows):
    # SNAP moved from DCFS to LDH on October 1, 2025, and the published series did not change
    # (docs/sources/la.md, section 11), so October 2025 carries no series_break.
    assert _one(rows, "la:jefferson", "persons", "2025-09").flags == _one(rows, "la:jefferson", "persons", "2025-10").flags == ()
    assert not [r for r in rows if "series_break" in r.flags]
    # The November 2025 shutdown flag belongs to the panel builder.
    assert not [r for r in rows if "shutdown_nov2025" in r.flags or "after_series_break" in r.flags]


def test_split_number_in_region_total_is_joined(words):
    # Part_Reg page 24: "Shreveport Region Totals 45,770 771 4 6,541 94,381 $17,065,424.80 ..."
    # The "4" and "6,541" touch: a space glyph is drawn over the 4. 45,770 + 771 = 46,541.
    t = parse_table("part_reg", copy.deepcopy(words["part_reg"]))["2025-07"]
    shreveport = t.regions[8]
    assert shreveport.values[2] == 46541 and shreveport.joined == {2}


def test_split_number_on_emitted_row_is_flagged(words):
    pages = copy.deepcopy(words["part_reg"])
    w = _cell(pages, 23, "Jefferson", "59,686")  # Jefferson recipients, July 2025
    head = dict(w, text="5", x1=w["x0"] + 4.02)
    tail = dict(w, text="9,686", x0=w["x0"] + 3.96)
    pages[22][pages[22].index(w)] = head
    pages[22].append(tail)
    files = {k: ReportFile(words[k], "x", "x") for k in words} | {"part_reg": ReportFile(pages, "x", "x")}
    rows = parse_sfy(files, sfy=2026)
    r = _one(rows, "la:jefferson", "persons", "2025-07")
    assert r.value == 59686 and "split_number_joined" in r.flags
    assert "split_number_joined" not in _one(rows, "la:jefferson", "households", "2025-07").flags


def test_split_number_with_visible_gap_rejected(words):
    pages = copy.deepcopy(words["part_reg"])
    w = _cell(pages, 24, "Shreveport", "6,541")
    w["x0"] += 2.0
    w["x1"] += 2.0
    with pytest.raises(ParseError, match="expected 7 values, got 8"):
        parse_table("part_reg", pages)


def test_bare_dollar_cell_read_as_whole_dollars(words):
    # Part_Reg page 10: "Shreveport Region Totals 39,902 731 40,633 81,191 19,064,931 $0.00 $19,064,931.00"
    t = parse_table("part_reg", copy.deepcopy(words["part_reg"]))["2026-02"]
    assert t.regions[8].values[4] == 19064931 * 100  # cents


def test_a_bare_benefits_cell_takes_its_cents_from_the_identity():
    # SFY 2025's January 2025 page, read by eye: "Shreveport Region Totals 48,032 806 48,838 98,998
    # 17,739,340 $0.00 $17,739,340.49". The bare BENEFITS cell cannot show the 49 cents, so it
    # takes them from reinstated plus the net; a bare cell a dollar out, or a printed cell (with
    # "$" and cents) a cent out, raises.
    row = Row("Shreveport Region Totals", [48032, 806, 48838, 98998, 1773934000, 0, 1773934049], set(), 12, bare={4})
    _check_row("part_reg", row, "test")
    assert row.values[4] == 1773934049
    out = Row("Shreveport Region Totals", [48032, 806, 48838, 98998, 1773934000, 0, 1773934100], set(), 12, bare={4})
    with pytest.raises(ParseError, match="benefits minus reinstated"):
        _check_row("part_reg", out, "test")
    printed = Row("Shreveport Region Totals", [48032, 806, 48838, 98998, 1773934048, 0, 1773934049], set(), 12)
    with pytest.raises(ParseError, match="benefits minus reinstated"):
        _check_row("part_reg", printed, "test")


def test_an_application_percentage_printed_as_a_dash_is_not_checked():
    # SFY 2025's July 2024 Apps page 23, read by eye: "Pointe Coupee 162 1 163 83 0 83 92 0 92 - -".
    # The dashes pass; a printed percentage that disagrees still raises.
    dashes = Row("Pointe Coupee", [162, 1, 163, 83, 0, 83, 92, 0, 92, None, None], set(), 23)
    _check_row("apps", dashes, "test")
    wrong = Row("Pointe Coupee", [162, 1, 163, 83, 0, 83, 92, 0, 92, Decimal("50.00"), None], set(), 23)
    with pytest.raises(ParseError, match="percentage 50.00 disagrees"):
        _check_row("apps", wrong, "test")


def test_unknown_parish_rejected(words):
    pages = copy.deepcopy(words["part_reg"])
    _find(pages, 23, "Jefferson")["text"] = "Jeferson"
    with pytest.raises(ParseError, match="unknown row 'Jeferson"):
        parse_table("part_reg", pages)


def test_parish_under_wrong_region_rejected(words):
    pages = copy.deepcopy(words["part_reg"])
    _find(pages, 23, "Orleans", nth=1)["text"] = "Lafayette"  # the second "Orleans" is the parish row
    with pytest.raises(ParseError, match="listed under region 1, expected 5"):
        parse_table("part_reg", pages)


def test_region_total_must_equal_its_parishes(words):
    pages = copy.deepcopy(words["part_reg"])
    _cell(pages, 23, "Plaquemines", "2,377")["text"] = "2,378"  # Plaquemines recipients
    with pytest.raises(ParseError, match="Orleans Region Totals column 4 is 145525, its parts sum to 145526"):
        parse_table("part_reg", pages)


def test_state_totals_must_equal_regions_plus_others(words):
    pages = copy.deepcopy(words["part_reg"])
    _cell(pages, 24, "STATE", "805,633")["text"] = "805,634"
    with pytest.raises(ParseError, match="STATE TOTALS column 4"):
        parse_table("part_reg", pages)


def test_others_total_must_equal_its_rows(words):
    pages = copy.deepcopy(words["age"])
    # Age page 24: "Other 176 241 417" and "Others Totals 176 241 417"; raise Other's children and total.
    _cell(pages, 24, "Other", "176")["text"] = "177"
    _cell(pages, 24, "Other", "417")["text"] = "418"
    with pytest.raises(ParseError, match="Others Totals column 1"):
        parse_table("age", pages)


def test_age_total_must_equal_participation_recipients(words):
    part = parse_table("part_reg", copy.deepcopy(words["part_reg"]))
    age = parse_table("age", copy.deepcopy(words["age"]))
    check_age_against_part_reg(age, part)
    part["2025-07"].parishes["Jefferson"].values[3] += 1
    with pytest.raises(ParseError, match="2025-07 Jefferson: age report total recipients 59686 != participation recipients 59687"):
        check_age_against_part_reg(age, part)


def test_children_plus_adults_must_equal_total(words):
    pages = copy.deepcopy(words["age"])
    _cell(pages, 23, "Jefferson", "27,341")["text"] = "27,342"  # Jefferson children
    with pytest.raises(ParseError, match="children 27342 \\+ adults 32345 != total recipients 59686"):
        parse_table("age", pages)


def test_application_percentages_checked(words):
    pages = copy.deepcopy(words["apps"])
    _cell(pages, 23, "Jefferson", "53.82%")["text"] = "54.82%"
    with pytest.raises(ParseError, match="percentage 54.82 disagrees"):
        parse_table("apps", pages)


def test_snap_lacap_split_missing_its_total_is_flagged(rows):
    # Apps page 12 (JANUARY 2026): "Other 69 1 70 34 1 36 47 0 47 43.37% 56.63%" and
    # "STATE TOTALS 29,307 321 29,628 11,605 462 12,068 ..."; 34 + 1 and 11,605 + 462 miss by one.
    # Other's row is one of the slipped rows, so it is null and only the state's carries the flag.
    r = _one(rows, "la:state", "applications_certified", "2026-01")
    assert r.value == 12068 and "component_mismatch" in r.flags
    assert "component_mismatch" not in _one(rows, "la:other_virtual", "applications_certified", "2026-01").flags
    assert "component_mismatch" not in _one(rows, "la:state", "applications", "2026-01").flags
    assert not [r for r in rows if "component_mismatch" in r.flags and (r.month, r.measure) != ("2026-01", "applications_certified")]


# --- cells printed on the wrong row, and rows printed zero (2026-12-22) -------------------------

def test_february_2026_benefits_printed_one_row_down_are_null(rows):
    # Part_Reg pages 9 and 10 (FEBRUARY 2026): "Plaquemines 968 18 986 2,038 $255.00 ...",
    # "Tensas 511 34 545 959 $4,617,381.00 ...", "Other 112 0 112 215 $397,032.00 ...".
    null = {r.source_unit_id for r in rows if (r.month, r.measure) == ("2026-02", "benefits_usd") and r.value is None}
    # Plaquemines to Winn in the alphabet, and Other: 28 rows.
    assert len(null) == 28 and {"la:plaquemines", "la:pointe_coupee", "la:st_john_the_baptist", "la:tensas", "la:winn", "la:other_virtual"} <= null
    for unit in null:
        assert _one(rows, unit, "benefits_usd", "2026-02").flags == ("source_defect", "partial_month")
    # The parish before the slip, the state's total and the rows' other figures are kept.
    # "Ouachita 14,347 179 14,526 29,371 $5,528,948.94"; "STATE TOTALS 338,042 5,222 343,264 686,237 $127,691,339.45".
    ouachita = _one(rows, "la:ouachita", "benefits_usd", "2026-02")
    assert ouachita.value == 5528949 and ouachita.flags == ("cents_rounded",)
    state = _one(rows, "la:state", "benefits_usd", "2026-02")
    assert state.value == 127691339 and "source_defect" not in state.flags and "partial_month" not in state.flags
    assert (_one(rows, "la:tensas", "persons", "2026-02").value, _one(rows, "la:tensas", "households", "2026-02").value) == (959, 545)


def test_january_2026_snap_applications_printed_one_row_down_are_null(rows):
    # Apps page 12 (JANUARY 2026): "Ouachita 10 8 18 6 12 18 17 5 22", "Tensas 1,068 1 1,069 447 1 448 556 0 556".
    slipped = {f"applications{a}{b}" for a in ("", "_certified", "_rejected") for b in ("", "_snap")}
    null = {(r.source_unit_id, r.measure) for r in rows if r.month == "2026-01" and r.value is None and r.measure.startswith("applications")}
    assert {m for _, m in null} == slipped and len(null) == 29 * 6  # 28 parishes from Ouachita, and Other
    assert _one(rows, "la:tensas", "applications", "2026-01").flags == ("source_defect",)
    # The LaCAP columns are on their own rows, and the parish before the slip and the state keep theirs:
    # page 11 "Orleans 3,066 28 3,094", page 12 "STATE TOTALS 29,307 321 29,628".
    assert _one(rows, "la:ouachita", "applications_lacap", "2026-01").value == 8
    assert _one(rows, "la:ouachita", "applications_certified_lacap", "2026-01").value == 12
    assert _one(rows, "la:orleans", "applications", "2026-01").value == 3094
    assert _one(rows, "la:state", "applications", "2026-01").value == 29628


def test_no_other_month_of_the_year_has_a_defect(rows):
    months = {(r.month, r.measure.split("_")[0]) for r in rows if "source_defect" in r.flags}
    assert months == {("2026-02", "benefits"), ("2026-01", "applications"), ("2025-12", "closures"), ("2026-02", "closures")}


def test_three_parishes_with_too_few_people_for_their_dollars_are_in_doubt(rows):
    # Part_Reg pages 23 and 24 (JULY 2025): "Cameron 115 2 117 246 $104,235.00", "East Feliciana 737 17 754 1,420
    # $438,835.00", "St. Helena 887 16 903 1,905 $598,226.00". Age: "Cameron 103 143 246".
    counts = ("households_snap", "households_lacap", "households", "persons", "persons_children", "persons_adults")
    assert [_one(rows, "la:cameron", m, "2025-07").value for m in counts] == [115, 2, 117, 246, 103, 143]
    assert [_one(rows, "la:east_feliciana", m, "2025-07").value for m in counts[:4]] == [737, 17, 754, 1420]
    assert [_one(rows, "la:st_helena", m, "2025-07").value for m in counts[:4]] == [887, 16, 903, 1905]
    doubted = {(r.source_unit_id, r.measure, r.month) for r in rows if "doubtful_value" in r.flags}
    months = {r.month for r in rows if r.measure == "persons"}
    assert doubted == {(u, m, t) for u in ("la:cameron", "la:east_feliciana", "la:st_helena") for m in counts for t in months}
    # The dollars, which FNA's file has too, are not in doubt.
    assert _one(rows, "la:cameron", "benefits_usd", "2025-07").value == 104235 and _one(rows, "la:cameron", "benefits_usd", "2025-07").flags == ()


def test_a_parish_that_crosses_the_line_in_dollars_a_person_stops_the_parse(words):
    tables = parse_table("part_reg", words["part_reg"])
    # 1,500 people on St. Helena's own dollars is in doubt still; FNA's 3,175 would not be.
    tables["2025-07"].parishes["St. Helena"].values[3] = 1500
    table_rows("part_reg", tables, _file(PART_REG, []))
    tables["2025-07"].parishes["St. Helena"].values[3] = 3175
    with pytest.raises(ParseError, match=r"2025-07 St. Helena: \$598,226 for 3,175 recipients is not over \$258 each, 1.4 times"):
        table_rows("part_reg", tables, _file(PART_REG, []))
    tables = parse_table("part_reg", words["part_reg"])
    # A third off everyone's benefits, as a funding lapse could take, moves the line with it.
    for row in (*tables["2025-07"].parishes.values(), tables["2025-07"].state):
        row.values[4] = row.values[4] * 2 // 3
    table_rows("part_reg", tables, _file(PART_REG, []))
    tables = parse_table("part_reg", words["part_reg"])
    tables["2025-07"].parishes["Jefferson"].values[3] = 40000
    with pytest.raises(ParseError, match=r"2025-07 Jefferson: \$11,367,047 for 40,000 recipients is over \$258 each"):
        table_rows("part_reg", tables, _file(PART_REG, []))


def test_a_slipped_row_ldh_corrects_stops_the_parse(words):
    for kind, pdf, month, column in (("apps", APPS, "2026-01", 0), ("part_reg", PART_REG, "2026-02", 4)):
        assert (kind, month) in SLIPPED_ROWS
        tables = parse_table(kind, words[kind])
        tables[month].parishes["Tensas"].values[column] = 2000
        with pytest.raises(ParseError, match=f"{kind} {month} Tensas: prints .* SLIPPED_ROWS"):
            table_rows(kind, tables, _file(pdf, []))


@pytest.fixture(scope="module")
def apps_2025():
    return parse_table("apps", _words(APPS_2025))


def test_parishes_printed_zero_in_every_applications_column_are_null(apps_2025):
    rows = table_rows("apps", apps_2025, _file(APPS_2025, []))
    null = {}
    for r in rows:
        if r.value is None:
            assert "source_defect" in r.flags
            null.setdefault(r.month, {}).setdefault(r.source_unit_id, set()).add(r.measure)
    # Apps page 15 (NOVEMBER 2024): "Jefferson 0 0 0 0 0 0 0 0 0 - -", and so Pointe Coupee, Tangipahoa,
    # Ascension, St. Landry and Vermilion; page 16: Allen and East Carroll. Page 1 (JUNE 2025): East Feliciana.
    assert set(null) == {"2024-11", "2025-06"}
    assert set(null["2024-11"]) == {"la:jefferson", "la:pointe_coupee", "la:tangipahoa", "la:ascension", "la:st_landry",
                                    "la:vermilion", "la:allen", "la:east_carroll", "la:state"}
    assert set(null["2025-06"]) == {"la:east_feliciana"}
    assert all(len(measures) == 9 for units in null.values() for measures in units.values())
    # Page 15: "Orleans 2,878 18 2,896", "East Feliciana 40 0 40". Page 2: "STATE TOTALS 36,613 204 36,817".
    assert _one(rows, "la:orleans", "applications", "2024-11").value == 2896
    assert _one(rows, "la:east_feliciana", "applications", "2024-11").value == 40
    assert _one(rows, "la:state", "applications", "2025-06").value == 36817


def test_a_zero_row_not_named_or_a_named_row_with_figures_stops_the_parse(apps_2025, monkeypatch):
    src = _file(APPS_2025, [])
    monkeypatch.setitem(ZERO_ROWS, "2025-06", ())
    with pytest.raises(ParseError, match=r"apps 2025-06: parishes printing zero in every column are \['East Feliciana'\]"):
        table_rows("apps", apps_2025, src)
    monkeypatch.setitem(ZERO_ROWS, "2025-06", ("East Feliciana", "Orleans"))
    with pytest.raises(ParseError, match="ZERO_ROWS names"):
        table_rows("apps", apps_2025, src)

def test_benefits_minus_reinstated_checked(words):
    pages = copy.deepcopy(words["part_reg"])
    _cell(pages, 23, "Jefferson", "$11,367,047.00")["text"] = "$11,367,048.00"  # the BENEFITS column, left of the last
    with pytest.raises(ParseError, match="benefits minus reinstated"):
        parse_table("part_reg", pages)


def test_months_must_run_newest_first(words):
    pages = copy.deepcopy(words["part_reg"])
    pages = pages[2:4] + pages[0:2] + pages[4:]  # May 2026 before June 2026
    with pytest.raises(ParseError, match="not newest first"):
        parse_table("part_reg", pages)


def test_parish_listed_twice_rejected(words):
    pages = copy.deepcopy(words["age"])
    # Age page 23 Region 1: Jefferson, Orleans, Plaquemines, St. Bernard; print Orleans twice.
    _find(pages, 23, "Plaquemines")["text"] = "Orleans"
    with pytest.raises(ParseError, match="Orleans listed twice"):
        parse_table("age", pages)


def test_a_month_printed_again_after_another_rejected(words):
    pages = copy.deepcopy(words["part_reg"])
    with pytest.raises(ParseError, match=f"part_reg page {len(pages) + 1}: 2026-06 appears again after another month"):
        parse_table("part_reg", pages + copy.deepcopy(pages[:1]))  # page 1 is June 2026's
    closures = copy.deepcopy(words["closures"])
    with pytest.raises(ParseError, match=f"closures page {len(closures) + 1}: effective month 2026-07 appears twice"):
        parse_closures(closures + copy.deepcopy(closures[:1]))


def test_unknown_region_heading_rejected(words):
    pages = copy.deepcopy(words["age"])
    _find(pages, 23, "Covington")["text"] = "Hammond"  # "Region 3 - Covington"
    with pytest.raises(ParseError, match="unknown region heading 'Region 3 - Hammond'"):
        parse_table("age", pages)


def test_non_integer_count_rejected(words):
    pages = copy.deepcopy(words["part_reg"])
    _cell(pages, 23, "Jefferson", "30,361")["text"] = "30,36l"
    with pytest.raises(ParseError, match="not a count"):
        parse_table("part_reg", pages)


def test_moved_header_rejected(words):
    pages = copy.deepcopy(words["apps"])
    _find(pages, 23, "Certified")["text"] = "Approved"
    with pytest.raises(ParseError, match="header changed"):
        parse_table("apps", pages)


def test_closures_known_cells(rows):
    # Closures page 1, "June Report - Closures Effective July 2026":
    # "State Total 28,802 100.00%", "Procedural Reasons Total 18,466 64.11%",
    # "Failure to complete redet 5,594 19.42%", "Failed to complete interview 958 3.33%"
    assert _one(rows, "la:state", "closures_total", "2026-07").value == 28802
    assert _one(rows, "la:state", "closures_procedural_total", "2026-07").value == 18466
    assert _one(rows, "la:state", "closures_failed_redetermination", "2026-07").value == 5594
    r = _one(rows, "la:state", "closures_failed_interview", "2026-07")
    assert r.value == 958
    assert r.flags == ("state_total", "closure_effective_month")


def test_closure_reason_printed_without_figures_is_null(rows):
    # Closures page 2, "May Report - Closures Effective JUNE 2026": "Failure to comply with SIEVS" alone.
    r = _one(rows, "la:state", "closures_sievs_noncompliance", "2026-06")
    assert r.value is None and "not_reported" in r.flags
    assert not [x for x in rows if x.measure == "closures_sievs_noncompliance" and x.month != "2026-06"]


def test_a_closures_page_printed_twice_is_a_source_defect_in_both_months(rows):
    # Closures page 8, "November Report - Closures Effective DECEMBER 2025", and page 6,
    # "January Report - Closures Effective FEBRUARY 2026": both "State Total 27,643 100.00%",
    # "Procedural Reasons Total 22,448 81.21%", "Other Eligibility Total 3,589 12.98%"; page 8
    # "Individual does not meet Program Requirement 2 0.01%" and "Other 2,397 8.67%", page 6
    # "2,336 8.45%" and "63 0.23%". Neither page says which is the misprint.
    for month in ("2025-12", "2026-02"):
        closure_rows = [r for r in rows if r.month == month and r.measure.startswith("closures_")]
        assert len(closure_rows) == 36
        assert all(r.value is None and "source_defect" in r.flags and "not_reported" not in r.flags for r in closure_rows)
    # The months either side keep their figures: page 7, "December Report - Closures Effective
    # JANUARY 2026", "State Total 29,466 100.00%"; page 9, effective November 2025.
    r = _one(rows, "la:state", "closures_total", "2026-01")
    assert r.value == 29466 and "source_defect" not in r.flags
    assert _one(rows, "la:state", "closures_total", "2025-11").value is not None
    assert not [r for r in rows if "source_defect" in r.flags and r.measure.startswith("closures_") and r.month not in ("2025-12", "2026-02")]
    # Participation in those months is untouched.
    assert _one(rows, "la:state", "persons", "2025-12").value is not None


def test_closures_whose_effective_month_is_disputed_keep_their_figures_and_are_flagged(rows):
    # Closures page 11, "August Report - Closures Effective SEPTEMBER 2025": "State Total 26,468 100.00%";
    # page 10, "September Report - Closures Effective OCTOBER 2025": "State Total 23,539 100.00%",
    # "Procedural Reasons Total 16,795 71.35%"; page 9, "October Report - Closures Effective NOVEMBER
    # 2025": "State Total 23,254 100.00%". LDH's file of December 2025, like DCFS's copies, heads the
    # 23,539 and 23,254 pages a month earlier, and prints other figures for all three months
    # (docs/sources/la.md, section 11).
    assert [_one(rows, "la:state", "closures_total", m).value for m in ("2025-09", "2025-10", "2025-11")] == [26468, 23539, 23254]
    assert _one(rows, "la:state", "closures_procedural_total", "2025-10").value == 16795
    assert EFFECTIVE_MONTH_DISPUTED == {"2025-09": 26468, "2025-10": 23539, "2025-11": 23254}
    for month in ("2025-09", "2025-10", "2025-11"):
        closure_rows = [r for r in rows if r.month == month and r.measure.startswith("closures_")]
        assert len(closure_rows) == 36
        assert all("effective_month_disputed" in r.flags for r in closure_rows)
        assert all(r.value is not None for r in closure_rows if "not_reported" not in r.flags)
    assert {r.month for r in rows if "effective_month_disputed" in r.flags} == {"2025-09", "2025-10", "2025-11"}
    assert not [r for r in rows if "effective_month_disputed" in r.flags and not r.measure.startswith("closures_")]
    # The months either side carry no such flag: page 12, effective August 2025, "State Total 25,941".
    r = _one(rows, "la:state", "closures_total", "2025-08")
    assert r.value == 25941 and r.flags == ("state_total", "closure_effective_month")


def test_a_disputed_months_changed_total_stops_the_parse(words):
    # Page 10 (effective October 2025) changed so its own totals still agree: State Total 23,539 -> 23,540,
    # "Other Reasons Total 908 3.86%" and "Client Request 908 3.86%" -> 909. The page alone parses;
    # the State Total no longer equals the one EFFECTIVE_MONTH_DISPUTED names, so parse_sfy stops.
    pages = copy.deepcopy(words["closures"])
    _cell(pages, 10, "State", "23,539")["text"] = "23,540"
    _cell(pages, 10, "Other", "908")["text"] = "909"
    _cell(pages, 10, "Client", "908")["text"] = "909"
    assert parse_closures(pages)["2025-10"].values["closures_total"] == 23540
    files = {k: ReportFile(words[k], "x", "x") for k in ("part_reg", "age", "apps")} | {"closures": ReportFile(pages, "x", "x")}
    with pytest.raises(ParseError, match="closures 2025-10 page 10: State Total prints 23540, not the 23539 EFFECTIVE_MONTH_DISPUTED names"):
        parse_sfy(files, sfy=2026)


def test_ldh_file_of_december_2025_read_by_eye():
    # The capture of 2026-01-16 (PDF CreationDate 2025-12-15), four pages, newest first: page 1
    # "October Report - Closures Effective NOVEMBER 2025", "State Total 22,012 100.00%", "Failure to
    # complete SR 9,220 41.89%"; page 2 "... OCTOBER 2025", "State Total 23,254 100.00%"; page 3 "...
    # SEPTEMBER 2025", "State Total 23,539 100.00%", "Procedural Reasons Total 16,795 71.35%"; page 4
    # "July Report - Closures Effective AUGUST 2025", "State Total 25,941 100.00%".
    closures = parse_closures(_words(CLOSURES_DEC_2025))
    assert {m: (c.page, c.values["closures_total"]) for m, c in closures.items()} == {
        "2025-11": (1, 22012), "2025-10": (2, 23254), "2025-09": (3, 23539), "2025-08": (4, 25941)}
    assert closures["2025-11"].values["closures_failed_simplified_report"] == 9220
    assert closures["2025-09"].values["closures_procedural_total"] == 16795


def test_the_july_2026_file_heads_two_of_the_december_files_pages_a_month_later(words):
    # LDH's file of July 2026 (the fixture of 2026-10-04) heads the December file's September page
    # October and its October page November, reason by reason; its September figures (26,468) and the
    # December file's November figures (22,012) are in only one of the two. August is the same page.
    diffs = compare_closure_editions(parse_closures(_words(CLOSURES_DEC_2025)), parse_closures(words["closures"]))
    assert diffs == [
        EditionDifference("2025-09", 23539, 26468, "2025-10"),
        EditionDifference("2025-10", 23254, 23539, "2025-11"),
        EditionDifference("2025-11", 22012, 23254, None),
    ]
    assert {d.month for d in diffs} == set(EFFECTIVE_MONTH_DISPUTED)


def test_an_edition_difference_in_a_month_without_the_flag_stops_the_parse(words, monkeypatch):
    monkeypatch.delitem(EFFECTIVE_MONTH_DISPUTED, "2025-11")
    with pytest.raises(ParseError, match=r"closures 2025-11: the capture x prints State Total 22,012 where the file y prints 23,254, and the "
                                         r"month is not in EFFECTIVE_MONTH_DISPUTED; add the month to EFFECTIVE_MONTH_DISPUTED after opening both pages"):
        compare_closure_editions(parse_closures(_words(CLOSURES_DEC_2025)), parse_closures(words["closures"]),
                                 earlier_name="the capture x", current_name="the file y")


def test_equal_totals_with_different_reasons_are_said_as_such(words):
    # August 2025 (page 12, "State Total 25,941") with one case moved from "Client Request" to "Case Name
    # Deceased": the totals agree and the reasons do not, and August carries no flag.
    earlier = parse_closures(words["closures"])
    current = parse_closures(words["closures"])
    earlier["2025-08"] = copy.deepcopy(earlier["2025-08"])
    earlier["2025-08"].values["closures_client_request"] -= 1
    earlier["2025-08"].values["closures_case_name_deceased"] += 1
    with pytest.raises(ParseError, match=r"closures 2025-08: the earlier edition prints the same State Total as the file read, 25,941, "
                                         r"with different reasons"):
        compare_closure_editions(earlier, current)


def test_a_month_the_panel_nulls_is_not_compared(words):
    # December 2025 and February 2026 print one page twice, so the panel nulls both (source_defect). An
    # earlier edition that printed December otherwise does not stop the parse, and is not reported.
    earlier = parse_closures(words["closures"])
    current = parse_closures(words["closures"])
    earlier["2025-12"] = copy.deepcopy(earlier["2025-12"])
    earlier["2025-12"].values["closures_total"] += 1
    assert compare_closure_editions(earlier, current) == []


def test_repeated_closure_months_compares_the_totals(words):
    closures = parse_closures(words["closures"])
    assert repeated_closure_months(closures) == {"2025-12", "2026-02"}
    # One category total that differs makes them two months again.
    closures["2026-02"].values["closures_sanction_total"] += 1
    assert repeated_closure_months(closures) == set()


def test_unknown_closure_reason_rejected(words):
    pages = copy.deepcopy(words["closures"])
    _find(pages, 1, "Request")["text"] = "Requested"  # "Client Request 540 1.87%"
    with pytest.raises(ParseError, match="unknown closure reason 'Client Requested'"):
        parse_closures(pages)


def test_closure_reason_under_wrong_category_rejected(words):
    pages = copy.deepcopy(words["closures"])
    # Page 1 prints "Client Request 540 1.87%" under "Other Reasons Total"; Application
    # Withdrawal belongs under "Sanction Reasons Total".
    _find(pages, 1, "Client")["text"] = "Application"
    _find(pages, 1, "Request")["text"] = "Withdrawal"
    with pytest.raises(ParseError, match="printed under 'Other Reasons Total', expected 'Sanction Reasons Total'"):
        parse_closures(pages)


def test_closure_reason_printed_twice_rejected(words):
    pages = copy.deepcopy(words["closures"])
    # Page 1, two sanction reasons that no household had: "Application Withdrawal 0 0.00%" becomes "Failure due to E&T Sanction 0 0.00%".
    _find(pages, 1, "Application")["text"] = "Failure"
    _find(pages, 1, "Withdrawal", nth=1)["text"] = "due to E&T Sanction"
    with pytest.raises(ParseError, match="'Failure due to E&T Sanction' printed twice"):
        parse_closures(pages)


def test_closure_category_left_out_rejected(words):
    pages = copy.deepcopy(words["closures"])
    # The last category of page 1 and its one reason, "Other Reasons Total 540" and "Client Request 540".
    top = _cell(pages, 1, "Client", "540")["top"]
    gone = [w for w in pages[0] if w["top"] > top - 20 and w["text"] in {"Other", "Reasons", "Total", "540", "1.87%", "Client", "Request"}]
    assert " ".join(w["text"] for w in gone) == "Other Reasons Total 540 1.87% Client Request 540 1.87%"
    pages[0] = [w for w in pages[0] if w not in gone]
    with pytest.raises(ParseError, match=r"categories \['Other Reasons Total'\] missing"):
        parse_closures(pages)


def test_closure_category_total_checked(words):
    pages = copy.deepcopy(words["closures"])
    _cell(pages, 1, "Procedural", "18,466")["text"] = "18,467"
    with pytest.raises(ParseError, match="Procedural Reasons Total is 18467, its reasons sum to 18466"):
        parse_closures(pages)


def test_closure_state_total_must_equal_categories(words):
    pages = copy.deepcopy(words["closures"])
    _cell(pages, 1, "State", "28,802")["text"] = "28,803"  # page 1 "State Total 28,802 100.00%"
    with pytest.raises(ParseError, match="State Total is 28803, categories sum to 28802"):
        parse_closures(pages)


def test_closure_percentages_checked(words):
    pages = copy.deepcopy(words["closures"])
    _cell(pages, 1, "Procedural", "64.11%")["text"] = "65.11%"
    with pytest.raises(ParseError, match="closures_procedural_total printed 65.11%"):
        parse_closures(pages)


def test_closure_report_month_must_precede_effective_month(words):
    pages = copy.deepcopy(words["closures"])
    _find(pages, 1, "June")["text"] = "May"
    with pytest.raises(ParseError, match="month before"):
        parse_closures(pages)


def test_storm_note_flags_its_month_only():
    closures = parse_closures(_words(CLOSURES_2027))
    # Page 1, "August Report - Closures Effective SEPTEMBER 2026": "Failure to complete redet 56 0.52%"
    # and "*August REDETS & SRs were extended one month due to Tropical Storm Arthur*"
    assert closures["2026-09"].values["closures_failed_redetermination"] == 56
    assert closures["2026-09"].flags == ("redets_extended_storm",)
    # Page 2, "July Report - Closures Effective AUGUST 2026": "Failure to complete redet 6,248 24.55%"
    assert closures["2026-08"].values["closures_failed_redetermination"] == 6248
    assert closures["2026-08"].flags == ()


def test_unrecognised_closure_note_rejected():
    pages = _words(CLOSURES_2027)
    _find(pages, 1, "Arthur*")["text"] = "Barry*"
    with pytest.raises(ParseError, match="unrecognised note"):
        parse_closures(pages)


def test_parish_list_matches_census():
    check_against_census(COUNTIES)
    assert len(PARISHES) == 64


def test_parish_list_disagreeing_with_census_rejected(tmp_path):
    lines = COUNTIES.read_text(encoding="utf-8").splitlines(keepends=True)
    short = tmp_path / "counties.txt"
    short.write_text("".join(line for line in lines if "|De Soto Parish|" not in line), encoding="utf-8")
    with pytest.raises(ValueError, match="22031"):
        check_against_census(short)


def test_discover_snap_links_not_fitap():
    reports = discover_reports(INDEX.read_text(encoding="utf-8"), index_url(2026))
    base = "https://ldh.la.gov/assets/docs/searchable/OFS/Statistics/Stats25-26/SNAP/"
    assert reports == {
        "part_reg": base + "fy2026_FS_Part_Reg.pdf",
        "age": base + "fy2026_FS_Age.pdf",
        "apps": base + "fy2026_FS_Apps.pdf",  # the FITAP section links its own "Applications Processed"
        "closures": base + "fy2026_FS_Closures.pdf",
    }
    assert reports["part_reg"] == _meta(PART_REG)["url"]


def test_discover_requires_every_link_once():
    html = INDEX.read_text(encoding="utf-8")
    with pytest.raises(RuntimeError, match="no link"):
        discover_reports(html.replace(">SNAP Recipients by Age<", ">SNAP Recipients<"), index_url(2026))
    dup = html.replace("fy2026_FS_SFY_Totals.pdf\" target=\"_blank\" rel=\"noopener noreferrer\">State Fiscal Year Totals<", "fy2026_FS_X.pdf\" target=\"_blank\" rel=\"noopener noreferrer\">Applications Processed<")
    with pytest.raises(RuntimeError, match="linked twice"):
        discover_reports(dup, index_url(2026))


def test_fetch_walks_sfy_pages_until_404(tmp_path):
    raw = tmp_path / "data" / "raw"
    html = INDEX.read_bytes()
    pdf = b"%PDF-1.7 fixture "

    def handler(req):
        url = str(req.url)
        if req.headers["user-agent"] == USER_AGENT and "/page/" in url:
            return httpx.Response(403, content=b"blocked")  # LDH refuses the project agent its pages
        if url == index_url(2025):
            return httpx.Response(200, content=html.replace(b"Stats25-26", b"Stats24-25").replace(b"fy2026_", b"fy2025_"))
        if url == index_url(2026):
            return httpx.Response(200, content=html)
        if url == index_url(2027):
            return httpx.Response(200, content=html.replace(b"Stats25-26", b"Stats26-27").replace(b"fy2026_", b"fy2027_"))
        if url.endswith(".pdf"):
            return httpx.Response(200, content=pdf + url.encode())
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    recs = fetch_la(raw_dir=raw, fetch_date=dt.date(2026, 10, 4), client=client)
    names = [Path(r.path).name for r in recs]
    assert names[0] == "program-statistics-2024-2025.html" and names[5] == "program-statistics-2025-2026.html"
    assert names[10] == "program-statistics-2026-2027.html"
    assert len(recs) == 3 * 5
    assert recs[0].user_agent != USER_AGENT and recs[1].user_agent == USER_AGENT
    assert "fy2027_FS_Closures.pdf" in names


def test_fetch_stops_after_the_next_sfy(tmp_path):
    # A host that answers every page would otherwise be walked forever.
    def handler(req):
        if "/page/" in str(req.url):
            return httpx.Response(200, content=INDEX.read_bytes() + str(req.url).encode())
        return httpx.Response(200, content=b"%PDF-1.7 " + str(req.url).encode())

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    recs = fetch_la(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 10, 4), client=client)
    pages = [r.url for r in recs if "/page/" in r.url]
    assert pages == [index_url(2025), index_url(2026), index_url(2027), index_url(2028)]  # from SFY 2025; SFY 2027 is current


def test_fetch_refuses_a_non_pdf(tmp_path):
    def handler(req):
        if "/page/" in str(req.url):
            return httpx.Response(200, content=INDEX.read_bytes())
        return httpx.Response(200, content=b"<html>Access denied</html>")

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    with pytest.raises(RuntimeError, match="expected a PDF"):
        fetch_la(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 10, 4), client=client)


def _cdx(*rows) -> str:
    return json.dumps([CDX_FIELDS, *[list(r) for r in rows]])


LDH_CLOSURES = "https://" + CLOSURES_2026


def test_wayback_keeps_the_closures_report_from_before_the_july_2026_file():
    assert keep_closures_capture(Capture("20260116004051", LDH_CLOSURES, "WNTRWRLO3C7X45RE7XG2LAULLJAKDA5A"))
    # LDH's file of July 2026, captured from 2026-08-06 on, is archived from LDH itself.
    assert not keep_closures_capture(Capture("20260806003237", LDH_CLOSURES, "563VEOTZW4DHHI4GMPU2A6REKNH3SAAS"))
    assert not keep_closures_capture(Capture("20260713000000", LDH_CLOSURES, "x"))
    assert not keep_closures_capture(Capture("20260116000000", LDH_CLOSURES.replace("Closures", "Apps"), "x"))


@pytest.fixture
def listed_at_110412(monkeypatch):
    """The Wayback listing's name carries the time it was asked for."""
    monkeypatch.setattr("snap_panel.fetch.wayback._now", lambda: dt.datetime(2026, 12, 4, 11, 4, 12, tzinfo=dt.timezone.utc))


def test_fetch_wayback_archives_the_earlier_edition_under_its_capture_date(listed_at_110412, tmp_path):
    raw = tmp_path / "data" / "raw"
    listing = _cdx(
        ("20260116004051", LDH_CLOSURES, "WNTRWRLO3C7X45RE7XG2LAULLJAKDA5A"),
        ("20260806003237", LDH_CLOSURES, "563VEOTZW4DHHI4GMPU2A6REKNH3SAAS"),
        ("20260807010718", LDH_CLOSURES, "563VEOTZW4DHHI4GMPU2A6REKNH3SAAS"),
    )
    requested = []

    def handler(req):
        url = str(req.url)
        requested.append(url)
        if "cdx/search" in url:
            return httpx.Response(200, text=listing)
        return httpx.Response(200, content=CLOSURES_DEC_2025.read_bytes())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = fetch_la_wayback(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=client, pause=0)
    assert [r.path for r in recs] == ["data/raw/la/2026-12-08/wayback-cdx-la-110412Z.json",
                                      "data/raw/la/2026-01-16/20260116004051_fy2026_FS_Closures.pdf"]
    assert recs[1].url == f"http://web.archive.org/web/20260116004051id_/{LDH_CLOSURES}"
    assert recs[1].sha256 == _meta(CLOSURES_DEC_2025)["raw_sha256"]
    assert [u for u in requested if "/web/" in u] == [recs[1].url]
    # A rerun lists again and fetches no capture it already holds.
    requested.clear()
    assert [r.path for r in fetch_la_wayback(raw_dir=raw, fetch_date=dt.date(2026, 12, 9), client=client, pause=0)] == [
        "data/raw/la/2026-12-08/wayback-cdx-la-110412Z.json"]
    assert not [u for u in requested if "/web/" in u]


def test_fetch_wayback_refuses_a_capture_that_is_not_a_pdf(listed_at_110412, tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        if "cdx/search" in str(req.url):
            return httpx.Response(200, text=_cdx(("20260116004051", LDH_CLOSURES, "WNTRWRLO3C7X45RE7XG2LAULLJAKDA5A")))
        return httpx.Response(200, content=b"<html>Wayback Machine</html>")

    recs = fetch_la_wayback(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=httpx.Client(transport=httpx.MockTransport(handler)), pause=0)
    assert [Path(r.path).name for r in recs] == ["wayback-cdx-la-110412Z.json"]
    assert not (raw / "la" / "2026-01-16").exists()


class _Archive:
    """A scratch archive that `parse la` is pointed at, filled through the archiver as fetches fill it."""

    def __init__(self, tmp_path, monkeypatch):
        from snap_panel.commands import _util
        from snap_panel.commands import la as cmd

        self.cmd, self.root, self.raw = cmd, tmp_path, tmp_path / "data" / "raw"
        monkeypatch.setattr(cmd, "RAW_DIR", self.raw)
        monkeypatch.setattr(_util, "RAW_DIR", self.raw)
        monkeypatch.setattr(cmd, "REPO_ROOT", tmp_path)
        self.written = []
        monkeypatch.setattr(cmd, "report", lambda source_id, rows: self.written.append(rows) or 0)

    def fetch(self, day: dt.date, closures: Path = CLOSURES):
        """An LDH fetch of the four SFY 2026 files, with `closures` served as the closures report."""
        served = {p.name: p.read_bytes() for p in (PART_REG, AGE, APPS)} | {CLOSURES.name: closures.read_bytes()}
        client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=served[req.url.path.rsplit("/", 1)[-1]])))
        for p in (PART_REG, AGE, APPS, CLOSURES):
            archive("la", _meta(p)["url"], raw_dir=self.raw, fetch_date=day, filename=p.name, client=client)

    def capture(self, day: dt.date = dt.date(2026, 1, 16)):
        """The capture, logged as `fetch la --wayback` logs it: after the LDH fetches, under `day`."""
        client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=CLOSURES_DEC_2025.read_bytes())))
        archive("la", _meta(CLOSURES_DEC_2025)["url"], raw_dir=self.raw, fetch_date=day, filename=CLOSURES_DEC_2025.name, client=client)

    def parse(self, vintage=None):
        return self.cmd.parse(argparse.Namespace(vintage=vintage, allow_fewer=False))


SAID = ("prints these months differently from data/raw/la/2026-10-04/fy2026_FS_Closures.pdf: effective 2025-09 is 23,539 there and "
        "26,468 here, and its page there is dated 2025-10 here; effective 2025-10 is 23,254 there and 23,539 here, and its page there "
        "is dated 2025-11 here; effective 2025-11 is 22,012 there and 23,254 here, and its page there is in no month here")


def _closures_totals(rows):
    return [_one(rows, "la:state", "closures_total", m).value for m in ("2025-09", "2025-10", "2025-11")]


def test_parse_command_reads_the_newest_ldh_fetch_and_only_compares_the_capture(tmp_path, monkeypatch, capsys):
    a = _Archive(tmp_path, monkeypatch)
    # Two LDH fetches. The older one served the December 2025 closures file, whose September total
    # (23,539) is not the one EFFECTIVE_MONTH_DISPUTED names, so a parse of it stops.
    a.fetch(dt.date(2026, 7, 1), closures=CLOSURES_DEC_2025)
    a.fetch(dt.date(2026, 10, 4))
    assert a.parse() == 0
    rows = a.written.pop()
    closures_sha = {r.raw_sha256 for r in rows if r.measure.startswith("closures_")}
    assert closures_sha == {_meta(CLOSURES)["raw_sha256"]}
    assert _closures_totals(rows) == [26468, 23539, 23254]
    assert "captured" not in capsys.readouterr().err
    a.capture()
    assert a.parse() == 0
    rows = a.written.pop()
    assert {(r.vintage, r.raw_sha256) for r in rows if r.measure.startswith("closures_")} == {("2026-10-04", _meta(CLOSURES)["raw_sha256"])}
    assert _closures_totals(rows) == [26468, 23539, 23254]
    err = capsys.readouterr().err
    assert ("la: LDH's file captured 2026-01-16 (data/raw/la/2026-01-16/20260116004051_fy2026_FS_Closures.pdf) " + SAID) in err


def test_parse_command_takes_the_vintage_asked_for(tmp_path, monkeypatch):
    a = _Archive(tmp_path, monkeypatch)
    a.fetch(dt.date(2026, 7, 1), closures=CLOSURES_DEC_2025)
    a.fetch(dt.date(2026, 10, 4))
    assert a.parse(vintage="2026-10-04") == 0 and _closures_totals(a.written.pop()) == [26468, 23539, 23254]
    with pytest.raises(ParseError, match="closures 2025-09 page 3: State Total prints 23539, not the 26468"):
        a.parse(vintage="2026-07-01")
    assert a.written == []
    assert a.parse(vintage="2026-01-16") == 1  # the capture's date is no LDH vintage


def test_parse_command_keeps_a_capture_out_of_an_ldh_fetch_of_the_same_date(tmp_path, monkeypatch):
    a = _Archive(tmp_path, monkeypatch)
    a.fetch(dt.date(2026, 10, 4))
    a.capture(dt.date(2026, 10, 4))
    assert a.parse() == 0
    assert _closures_totals(a.written.pop()) == [26468, 23539, 23254]


def test_parse_command_stops_on_an_unflagged_month_the_two_files_print_differently(tmp_path, monkeypatch):
    a = _Archive(tmp_path, monkeypatch)
    a.fetch(dt.date(2026, 10, 4))
    a.capture()
    monkeypatch.delitem(EFFECTIVE_MONTH_DISPUTED, "2025-11")
    with pytest.raises(ParseError, match=r"closures 2025-11: the capture data/raw/la/2026-01-16/20260116004051_fy2026_FS_Closures.pdf prints "
                                         r"State Total 22,012 where data/raw/la/2026-10-04/fy2026_FS_Closures.pdf prints 23,254"):
        a.parse()
    assert a.written == []
