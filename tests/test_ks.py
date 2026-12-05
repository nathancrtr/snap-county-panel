import dataclasses
import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.commands.ks import editions
from snap_panel.fetch import ks as fetch_ks_module
from snap_panel.fetch.archive import FetchRecord
from snap_panel.fetch.ks import discover_reports, fetch_ks, links, sfy_of
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse import ks
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ks import STATE_UNIT_ID, county_names, months_from_lines, page_lines, parse_editions, parse_report

FIX = Path(__file__).parent / "fixtures" / "ks"
SFY2021 = FIX / "SFY2021_CntyCaseload_Rpt.pdf"  # title-month
SFY2022 = FIX / "SFY2022_CntyCaseload_Rpt.pdf"  # title-label
SFY2026 = FIX / "SFY2026_Cnty_Caseload_Rpt.pdf"  # label
PAGE = FIX / "EESpolicies.html"
CENSUS = Path(__file__).parent / "fixtures" / "census" / "national_county2020_ks.txt"
BASE = "https://www.dcf.ks.gov/services/ees/Documents/"


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _rows(path: Path, sfy: int):
    meta = _meta(path)
    return parse_report(path.read_bytes(), sfy=sfy, vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=CENSUS)


@pytest.fixture(scope="module")
def counties():
    return county_names(CENSUS)


@pytest.fixture(scope="module")
def lines21():
    return page_lines(SFY2021.read_bytes())


@pytest.fixture(scope="module")
def lines22():
    return page_lines(SFY2022.read_bytes())


@pytest.fixture(scope="module")
def lines26():
    return page_lines(SFY2026.read_bytes())


@pytest.fixture(scope="module")
def rows21():
    return _rows(SFY2021, 2021)


@pytest.fixture(scope="module")
def rows22():
    return _rows(SFY2022, 2022)


@pytest.fixture(scope="module")
def rows26():
    return _rows(SFY2026, 2026)


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _snap(rows, unit, month):
    return tuple(_one(rows, unit, m, month).value for m in ("households", "persons_adults", "persons_children", "persons"))


def _edit(lines, old: str, new: str, nth: int = 0):
    """The lines with the nth line equal to `old` (or starting with it, when it ends in '...') replaced by `new`;
    `new` None drops the line."""
    prefix = old.endswith("...")
    hits = [i for i, (_, text) in enumerate(lines) if (text.startswith(old[:-3]) if prefix else text == old)]
    assert len(hits) > nth, old
    i = hits[nth]
    if new is None:
        return lines[:i] + lines[i + 1 :]
    return lines[:i] + [(lines[i][0], new)] + lines[i + 1 :]


def _months(lines, sfy, counties):
    return months_from_lines(lines, sfy=sfy, counties=counties)


# --- values read by eye ------------------------------------------------------------------


def test_known_cells_label_layout(rows26):
    # Read by eye from the rendered SFY2026 file, not from the parser. Page 6, "July 2025", the
    # four Food Assistance (SNAP) columns Households, Adults, Children, Total Persons:
    assert _snap(rows26, "ks:20001", "2025-07") == (607, 681, 450, 1131)  # Allen, the first row
    assert _snap(rows26, "ks:20015", "2025-07") == (1694, 1909, 1467, 3376)  # Butler
    assert _snap(rows26, "ks:20019", "2025-07") == (166, 209, 157, 366)  # Chautauqua, TANF all 0
    # Page 7: Mcpherson, printed so, and Wyandotte, the last row; State Totals and the region
    # table's STATE TOTALS both print 90,218 99,025 81,662 180,687.
    assert _snap(rows26, "ks:20113", "2025-07") == (601, 671, 445, 1116)
    # The unit takes the Census spelling; the report's is only for matching its row.
    assert {r.source_unit_name for r in rows26 if r.source_unit_id == "ks:20113"} == {"McPherson"}
    assert _snap(rows26, "ks:20209", "2025-07") == (8531, 8844, 9260, 18104)
    assert _snap(rows26, STATE_UNIT_ID, "2025-07") == (90218, 99025, 81662, 180687)
    # Page 29, June 2026, the last month: Sedgwick 21119 22721 20499 43220; Wyandotte 7436
    # 7521 8066 15587; STATE TOTALS 82,406 89,219 74,162 163,381.
    assert _snap(rows26, "ks:20173", "2026-06") == (21119, 22721, 20499, 43220)
    assert _snap(rows26, "ks:20209", "2026-06") == (7436, 7521, 8066, 15587)
    assert _snap(rows26, STATE_UNIT_ID, "2026-06") == (82406, 89219, 74162, 163381)


def test_known_cells_title_label_layout(rows22):
    # SFY2022, page 3, July 2021: Wyandotte 9323 10058 10098 20156, and the totals whose cells
    # the text layer runs together at the default spacing: 97,661 111,997 90,394 202,391.
    assert _snap(rows22, "ks:20209", "2021-07") == (9323, 10058, 10098, 20156)
    assert _snap(rows22, STATE_UNIT_ID, "2021-07") == (97661, 111997, 90394, 202391)
    # Page 12, December 2021, under "Column1" ... "Column8": Allen 739 900 562 1,462 and
    # Butler 1,990 2,392 1,767 4,159.
    assert _snap(rows22, "ks:20001", "2021-12") == (739, 900, 562, 1462)
    assert _snap(rows22, "ks:20015", "2021-12") == (1990, 2392, 1767, 4159)
    # Page 19, March 2022: the county table's State Totals prints only 7,054 11,992; the region
    # table's STATE TOTALS prints 96,951 110,239 87,092 197,331.
    assert _snap(rows22, STATE_UNIT_ID, "2022-03") == (96951, 110239, 87092, 197331)


def test_known_cells_title_month_layout(rows21):
    # SFY2021, page 4, "JULY 2020": Allen 753 931 592 1,523 and Butler 1,965 2,329 1,771 4,100.
    assert _snap(rows21, "ks:20001", "2020-07") == (753, 931, 592, 1523)
    assert _snap(rows21, "ks:20015", "2020-07") == (1965, 2329, 1771, 4100)
    # Page 21, March 2021, the file's last month: Wyandotte 9,559 10,423 10,297 20,720 and
    # STATE TOTALS 98,361 113,368 91,724 205,092.
    assert _snap(rows21, "ks:20209", "2021-03") == (9559, 10423, 10297, 20720)
    assert _snap(rows21, STATE_UNIT_ID, "2021-03") == (98361, 113368, 91724, 205092)


# --- shape -------------------------------------------------------------------------------


@pytest.mark.parametrize("fixture,sfy,layout,first,last", [
    ("lines21", 2021, "title-month", "2020-07", "2021-03"),
    ("lines22", 2022, "title-label", "2021-07", "2022-06"),
    ("lines26", 2026, "label", "2025-07", "2026-06"),
])
def test_each_file_names_its_layout_and_months(request, counties, fixture, sfy, layout, first, last):
    found, months = _months(request.getfixturevalue(fixture), sfy, counties)
    assert found == layout
    assert [m.month for m in months] == ks.fiscal_months(sfy)[: len(months)]
    assert (months[0].month, months[-1].month) == (first, last)


def test_units_measures_and_flags(rows26):
    check_unique(rows26)
    units = {r.source_unit_id for r in rows26}
    assert len(units) == 106 and STATE_UNIT_ID in units
    assert {r.county_fips for r in rows26 if r.source_unit_id != STATE_UNIT_ID} == {f"20{n:03d}" for n in range(1, 210, 2)}
    assert {r.measure for r in rows26} == set(ks.MEASURES)
    assert len(rows26) == 12 * 106 * 4
    state = [r for r in rows26 if r.source_unit_id == STATE_UNIT_ID]
    assert all(r.county_fips is None and "state_total" in r.flags for r in state)
    # July 2025 (decided 2026-12-04): every row of every unit carries unexplained_spike; no other month does.
    july = [r for r in rows26 if r.month == "2025-07"]
    assert len(july) == 106 * 4 and all("unexplained_spike" in r.flags for r in july)
    assert _one(rows26, STATE_UNIT_ID, "persons", "2025-07").flags == ("state_total", "unexplained_spike")
    assert _one(rows26, "ks:20001", "persons", "2025-07").flags == ("unexplained_spike",)
    assert not any("unexplained_spike" in r.flags for r in rows26 if r.month != "2025-07")
    assert all(r.vintage == "2026-12-04" and r.raw_sha256 == _meta(SFY2026)["raw_sha256"] for r in rows26)


def test_the_three_one_month_dips_and_no_other_month_carry_the_event_flag(counties, lines26):
    # June 2023, May 2025 and July 2025 (decided 2026-12-04) are single months 2 to 7 percent
    # below FNA, back near it the next month. The four months from December 2024 to March 2025
    # and August 2026 are below FNA too and carry no event flag. The fixture's July 2025 table,
    # put in each month of the window in turn, says which months the parser marks.
    _, months = _months(lines26, 2026, counties)
    july = months[0]
    window = [f"{y}-{m:02d}" for y in range(2019, 2027) for m in range(1, 13) if "2019-10" <= f"{y}-{m:02d}" <= "2026-11"]
    marked = set()
    for month in window:
        rows = ks.month_rows(dataclasses.replace(july, month=month), counties, vintage="v", raw_sha256="h")
        flagged = {r.source_unit_id for r in rows if "unexplained_spike" in r.flags}
        assert flagged in (set(), {r.source_unit_id for r in rows}), month  # every row of the month, or none
        if flagged:
            marked.add(month)
    assert marked == {"2023-06", "2025-05", "2025-07"}


def test_months_before_the_window_are_checked_and_not_emitted(counties, lines21, monkeypatch):
    monkeypatch.setattr(ks, "FIRST_MONTH", "2020-10")
    rows = parse_report(SFY2021.read_bytes(), sfy=2021, vintage="x", raw_sha256="x", county_codes_path=CENSUS)
    assert min(r.month for r in rows) == "2020-10"
    # A check still runs on a month before the window.
    bad = _edit(lines21, "Allen EAST 23 12 35 47 753 931 592 1,523 20 39", "Allen EAST 23 12 35 47 753 931 592 1,524 20 39")
    with pytest.raises(ParseError, match="Allen"):
        _months(bad, 2021, counties)


# --- refusals ----------------------------------------------------------------------------


def test_text_run_together_is_refused(lines22, counties):
    glued = "State Totals 2,949 1,666 4,963 6,629 97,661111,997 90,394 202,391 6,665 11,841"
    bad = _edit(lines22, "STATE TOTALS 2,949 1,666 4,963 6,629 97,661 111,997 90,394 202,391 6,665 11,841", "STATE TOTALS" + glued[len("State Totals"):])
    with pytest.raises(ParseError, match="ten whole numbers"):
        _months(bad, 2022, counties)


@pytest.mark.parametrize("old,new,match", [
    # A count that is not a whole number, or a misplaced comma.
    ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allen EAST 13 7 19 26 607 681 450 11.31 53 94", "ten whole numbers"),
    ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allen EAST 13 7 19 26 607 681 450 1,13 53 94", "ten whole numbers"),
    # A row short a cell.
    ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allen EAST 13 7 19 26 607 681 450 1131 53", "ten whole numbers"),
    # Adults and children that do not sum to persons.
    ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allen EAST 13 7 19 26 607 681 451 1131 53 94", "do not sum to persons"),
    # A county that is not a Kansas county, and one in another region than the rest of its month's sum.
    ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allan EAST 13 7 19 26 607 681 450 1131 53 94", "not Kansas counties"),
    ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allen WEST 13 7 19 26 607 681 450 1131 53 94", "counties sum to"),
    # A row that is not a county row inside the county table: no region.
    ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allen 13 7 19 26 607 681 450 1131 53 94", "not a county row"),
    # A region row that is not the sum of its counties.
    ("KANSAS CITY 557 419 946 1,365 19,937 21,182 18,842 40,024 2,051 3,361", "KANSAS CITY 557 419 946 1,365 19,938 21,182 18,842 40,024 2,051 3,361", "KANSAS CITY counties sum to"),
    # The county table's State Totals and the region table's STATE TOTALS disagreeing.
    ("State Totals 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128", "State Totals 2,616 1,824 4,369 6,193 90,219 99,025 81,662 180,687 8,758 15,128", "differ"),
    # A State Totals row short its SNAP cells in a month SHORT_STATE_TOTALS does not name.
    ("State Totals 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128", "State Totals 8,758 15,128", "ten whole numbers"),
    # A changed program line, column header or table label.
    ("July 2025 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)",
     "July 2025 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care (CC)", "program line changed"),
    ("County of Residence DCF Mgmt Region Households Adults Children Total Persons Households Adults Children Total Persons Households Children",
     "County of Residence DCF Mgmt Region Households Adults Children Total Persons Cases Adults Children Total Persons Households Children", "columns changed"),
    ("July 2025 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)",
     "Quarter 1 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)", "label is not a month"),
    # A county table and the region table after it labeled with different months.
    ("August 2025 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)",
     "September 2025 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)", "region table for August with no county table"),
    # The fiscal year: a chart title or the charts' dates naming another year.
    ("Monthly SNAP (Food Assistance) Households in SFY2026 by Management Region", "Monthly SNAP (Food Assistance) Households in SFY2025 by Management Region", "chart title names SFY2025"),
    ("7/1/2025 8/1/2025 9/1/2025 10/1/2025 11/1/2025 12/1/2025 1/1/2026 2/1/2026 3/1/2026 4/1/2026 5/1/2026 6/1/2026",
     "7/1/2024 8/1/2024 9/1/2024 10/1/2024 11/1/2024 12/1/2024 1/1/2025 2/1/2025 3/1/2025 4/1/2025 5/1/2025 6/1/2025", "chart dates"),
])
def test_label_layout_refusals(lines26, counties, old, new, match):
    with pytest.raises(ParseError, match=match):
        _months(_edit(lines26, old, new), 2026, counties)


def test_month_out_of_place_refused(lines26, counties):
    # The second month's two tables both labeled September.
    aug = "August 2025 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)"
    sep = aug.replace("August", "September")
    with pytest.raises(ParseError, match="month 2 of SFY2026 should be August, the table prints September"):
        _months(_edit(_edit(lines26, aug, sep), aug, sep), 2026, counties)


def test_county_missing_or_repeated_refused(lines26, counties):
    with pytest.raises(ParseError, match="counties without a row: \\['Allen'\\]"):
        _months(_edit(lines26, "Allen EAST 13 7 19 26 607 681 450 1131 53 94", None), 2026, counties)
    with pytest.raises(ParseError, match="'Anderson' twice"):
        _months(_edit(lines26, "Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Anderson EAST 8 3 14 17 228 270 196 466 17 33"), 2026, counties)


def test_county_row_outside_a_table_refused(lines26, counties):
    with pytest.raises(ParseError, match="outside any table"):
        _months(_edit(lines26, "Monthly SNAP (Food Assistance) Households in SFY2026 by Management Region", "Allen EAST 13 7 19 26 607 681 450 1131 53 94"), 2026, counties)


def test_table_without_its_totals_or_region_table_refused(lines26, counties):
    # The last month's region table gone: the county table has no region table after it.
    last = [i for i, (_, t) in enumerate(lines26) if t.startswith("June 2026 Temporary")][-1]
    with pytest.raises(ParseError, match="no region table after it"):
        _months(lines26[:last], 2026, counties)
    with pytest.raises(ParseError, match="ends without"):
        _months(lines26[:-1], 2026, counties)
    # A month in the middle with its region table gone: July's county table is followed by August's.
    july = next(i for i, (_, t) in enumerate(lines26) if t.startswith("July 2025 Temporary"))
    region = next(i for i in range(july + 1, len(lines26)) if lines26[i][1].startswith("July 2025 Temporary"))
    august = next(i for i, (_, t) in enumerate(lines26) if t.startswith("August 2025 Temporary"))
    with pytest.raises(ParseError, match="page 6: July's county table has no region table after it"):
        _months(lines26[:region] + lines26[august:], 2026, counties)


def test_thirteenth_month_refused(lines26, counties):
    first = next(i for i, (_, t) in enumerate(lines26) if t.startswith("July 2025 Temporary"))
    second = next(i for i, (_, t) in enumerate(lines26) if t.startswith("August 2025 Temporary"))
    with pytest.raises(ParseError, match="thirteenth"):
        _months(lines26 + lines26[first:second], 2026, counties)


def test_short_state_totals_named_and_held_to_what_they_print(lines22, counties):
    # March 2022's county-table row prints only its child care cells and is named; anything else there is refused.
    assert ks.SHORT_STATE_TOTALS["2022-03"] == "State Totals 7,054 11,992"
    with pytest.raises(ParseError, match="named as"):
        _months(_edit(lines22, "State Totals 7,054 11,992", "State Totals 7,054 11,993"), 2022, counties)
    with pytest.raises(ParseError, match="named as"):
        _months(_edit(lines22, "State Totals 7,054 11,992",
                      "State Totals 3,181 2,061 5,569 7,630 96,951 110,239 87,092 197,331 7,054 11,992"), 2022, counties)


def test_title_month_layout_refusals(lines21, counties):
    # A title naming another fiscal year.
    title = "SFY 2021 CASELOAD DETAIL REPORT FOR SELECTED ASSISTANCE PROGRAMS"
    with pytest.raises(ParseError, match="title names SFY2020"):
        _months(_edit(lines21, title, title.replace("2021", "2020")), 2021, counties)
    # The month line gone from above an unlabeled table: the label is then the title.
    with pytest.raises(ParseError, match="label is not a month"):
        _months(_edit(lines21, "AUGUST 2020", None), 2021, counties)
    # A month printed out of order.
    with pytest.raises(ParseError, match="should be August, the table prints October"):
        _months(_edit(lines21, "AUGUST 2020", "OCTOBER 2020"), 2021, counties)


def test_layout_mixes_refused(lines21, lines26, counties):
    # One month table carrying its month on the program line in a title-month file.
    bare = "Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)"
    with pytest.raises(ParseError, match="some do not"):
        _months(_edit(lines21, bare, "JULY 2020 " + bare), 2021, counties)
    # A month table with no title line above it in a file that prints them.
    title = "SFY 2021 CASELOAD DETAIL REPORT FOR SELECTED ASSISTANCE PROGRAMS"
    with pytest.raises(ParseError, match="none above the month table of \\['August'\\]"):
        _months(_edit(lines21, title, "CASELOAD DETAIL REPORT", nth=1), 2021, counties)
    # Month tables with no label and no title lines: no known layout. Each program line loses its
    # month, with the month left on a line of its own above it.
    edited = []
    for page, text in lines26:
        m = ks._PROGRAM_LINE.match(text)
        if m and ks._month_label(m.group(1).strip()):
            edited += [(page, m.group(1).strip()), (page, text[len(m.group(1)) :].strip())]
        else:
            edited.append((page, text))
    with pytest.raises(ParseError, match="no label and no title lines"):
        _months(edited, 2026, counties)


def test_region_table_refusals(lines26, counties):
    kc = "KANSAS CITY 557 419 946 1,365 19,937 21,182 18,842 40,024 2,051 3,361"
    east = "EAST 570 345 908 1,253 22,105 24,640 18,072 42,712 1,832 3,213"
    with pytest.raises(ParseError, match="not a region row"):
        _months(_edit(lines26, kc, "NORTHEAST" + kc[len("KANSAS CITY"):]), 2026, counties)
    with pytest.raises(ParseError, match="region rows are \\['EAST', 'KANSAS CITY'"):
        _months(_edit(_edit(lines26, kc, east), east, kc, nth=1), 2026, counties)
    # Both totals rows a household above the four regions.
    for old in ("State Totals 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128",
                "STATE TOTALS 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128"):
        lines26 = _edit(lines26, old, old.replace("90,218", "90,219"))
    with pytest.raises(ParseError, match="regions do not sum"):
        _months(lines26, 2026, counties)


def test_header_refusals(lines26, counties):
    header = "County of Residence DCF Mgmt Region Households Adults Children Total Persons Households Adults Children Total Persons Households Children"
    with pytest.raises(ParseError, match="header changed"):
        _months(_edit(lines26, header, "County Households Adults Children Total Persons Households Adults Children Total Persons Households Children", nth=1), 2026, counties)
    program = "June 2026 Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)"
    last = [i for i, (_, t) in enumerate(lines26) if t == program][-1]
    with pytest.raises(ParseError, match="no header under the program line"):
        _months(lines26[: last + 1], 2026, counties)


def test_file_of_averages_only_refused(lines26, counties):
    july = next(i for i, (_, t) in enumerate(lines26) if t.startswith("July 2025 Temporary"))
    with pytest.raises(ParseError, match="no month table"):
        _months(lines26[:july], 2026, counties)


def test_census_file_without_105_kansas_counties_refused(tmp_path):
    short = tmp_path / "county.txt"
    short.write_text("".join(CENSUS.read_text().splitlines(keepends=True)[:-1]))
    with pytest.raises(ParseError, match="104 Kansas counties"):
        county_names(short)


def test_short_month_label_of_sfy2027_read():
    assert ks._month_label("Jul-26") == "July"
    assert ks._month_label("MAY 2020") == "May"
    assert ks._month_label("March2023") == "March"
    assert ks._month_label("Juli 2026") is None


def test_file_naming_no_fiscal_year_refused(counties):
    lines = [(1, "Kansas Department for Children and Families")]
    with pytest.raises(ParseError, match="no title or chart title"):
        months_from_lines(lines, sfy=2026, counties=counties)


# --- editions ----------------------------------------------------------------------------


def _edition(path: Path, sfy: int, vintage: str | None = None, data: bytes | None = None):
    meta = _meta(path)
    return (sfy, data if data is not None else path.read_bytes(), vintage or meta["fetch_date"], meta["raw_sha256"])


def test_editions_fill_absent_months_with_not_reported_rows(monkeypatch):
    monkeypatch.setattr(ks, "FIRST_MONTH", "2020-10")
    monkeypatch.setattr(ks, "ABSENT_MONTHS", ("2021-04", "2021-05", "2021-06"))
    rows, revised, layouts = parse_editions([_edition(SFY2021, 2021), _edition(SFY2022, 2022)], county_codes_path=CENSUS)
    check_unique(rows)
    assert revised == []
    assert sorted(layouts.values()) == ["title-label", "title-month"]
    months = sorted({r.month for r in rows})
    assert months[0] == "2020-10" and months[-1] == "2022-06" and len(months) == 21
    absent = [r for r in rows if r.month in ("2021-04", "2021-05", "2021-06")]
    assert len(absent) == 3 * 105 * 4
    assert all(r.value is None and r.flags == ("not_reported",) and r.county_fips for r in absent)
    # Stamped with the file of the year that stops short of them.
    assert {r.raw_sha256 for r in absent} == {_meta(SFY2021)["raw_sha256"]}
    assert not any(r.source_unit_id == STATE_UNIT_ID for r in absent)
    # Printed months and absent ones name a unit alike: McPherson by its Census name, never the
    # report's "Mcpherson", and no unit under two names.
    assert {r.source_unit_name for r in rows if r.source_unit_id == "ks:20113"} == {"McPherson"}
    names: dict[str, set[str]] = {}
    for r in rows:
        names.setdefault(r.source_unit_id, set()).add(r.source_unit_name)
    assert {u: n for u, n in names.items() if len(n) > 1} == {}
    # With two editions of SFY2021, the absent months carry the one that prints more months,
    # listed first or last.
    short = _edition(SFY2021, 2021, vintage="2021-01-01", data=b"short")
    real_read = ks.read_months

    def read(data, *, sfy, counties):
        layout, months = real_read(SFY2021.read_bytes() if data == b"short" else data, sfy=sfy, counties=counties)
        return layout, (months[:-1] if data == b"short" else months)

    monkeypatch.setattr(ks, "read_months", read)
    short = (short[0], short[1], short[2], "short")
    for order in ([short, _edition(SFY2021, 2021), _edition(SFY2022, 2022)], [_edition(SFY2021, 2021), short, _edition(SFY2022, 2022)]):
        rows, revised, _ = parse_editions(order, county_codes_path=CENSUS)
        assert revised == []
        assert {r.raw_sha256 for r in rows if r.month in ("2021-04", "2021-05", "2021-06")} == {_meta(SFY2021)["raw_sha256"]}


def test_editions_refuse_an_absent_month_not_named_and_a_named_month_printed(monkeypatch):
    monkeypatch.setattr(ks, "FIRST_MONTH", "2020-10")
    monkeypatch.setattr(ks, "ABSENT_MONTHS", ())
    with pytest.raises(ParseError, match="no file prints are \\['2021-04', '2021-05', '2021-06'\\]"):
        parse_editions([_edition(SFY2021, 2021), _edition(SFY2022, 2022)], county_codes_path=CENSUS)
    monkeypatch.setattr(ks, "ABSENT_MONTHS", ("2021-04", "2021-05", "2021-06", "2021-07"))
    with pytest.raises(ParseError, match="expected \\['2021-04', '2021-05', '2021-06', '2021-07'\\]"):
        parse_editions([_edition(SFY2021, 2021), _edition(SFY2022, 2022)], county_codes_path=CENSUS)


def test_editions_keep_the_newest_copy_and_name_revised_months(monkeypatch, lines26):
    # Earlier editions of SFY2026 holding July to September 2025: one as the full file prints
    # them, one with July's Allen households (and the sums above it) restated.
    cut = next(i for i, (_, t) in enumerate(lines26) if t.startswith("October 2025 Temporary"))
    same = lines26[:cut]
    restated = same
    for old, new in [
        ("Allen EAST 13 7 19 26 607 681 450 1131 53 94", "Allen EAST 13 7 19 26 606 681 450 1131 53 94"),
        ("EAST 570 345 908 1,253 22,105 24,640 18,072 42,712 1,832 3,213", "EAST 570 345 908 1,253 22,104 24,640 18,072 42,712 1,832 3,213"),
        ("State Totals 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128", "State Totals 2,616 1,824 4,369 6,193 90,217 99,025 81,662 180,687 8,758 15,128"),
        ("STATE TOTALS 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128", "STATE TOTALS 2,616 1,824 4,369 6,193 90,217 99,025 81,662 180,687 8,758 15,128"),
    ]:
        restated = _edit(restated, old, new)
    by_bytes = {b"full": lines26, b"same": same, b"restated": restated}
    monkeypatch.setattr(ks, "read_months", lambda data, *, sfy, counties: months_from_lines(by_bytes[data], sfy=sfy, counties=counties))
    monkeypatch.setattr(ks, "FIRST_MONTH", "2025-07")
    monkeypatch.setattr(ks, "ABSENT_MONTHS", ())
    # The edition printing the most months is the newest, whatever its archive date.
    rows, revised, _ = parse_editions([(2026, b"full", "2026-12-04", "full"), (2026, b"same", "2026-12-11", "same")], county_codes_path=CENSUS)
    assert revised == []
    assert {r.raw_sha256 for r in rows} == {"full"}
    # An older edition that printed a month differently is named, and the newest copy is kept.
    rows, revised, _ = parse_editions([(2026, b"restated", "2026-11-01", "old"), (2026, b"full", "2026-12-04", "full")], county_codes_path=CENSUS)
    assert revised == ["2025-07"]
    assert _one(rows, "ks:20001", "households", "2025-07").value == 607
    # Between two editions printing as many months, the later archive date wins.
    rows, revised, _ = parse_editions([(2026, b"same", "2026-11-01", "a"), (2026, b"restated", "2026-11-08", "b")], county_codes_path=CENSUS)
    assert revised == ["2025-07"] and _one(rows, "ks:20001", "households", "2025-07").value == 606
    # The same months, the same date, different figures: which is newer is unknown.
    with pytest.raises(ParseError, match="archived on one date"):
        parse_editions([(2026, b"same", "2026-11-01", "a"), (2026, b"restated", "2026-11-01", "b")], county_codes_path=CENSUS)
    # The same months, the same date, the same figures: either copy will do.
    rows, revised, _ = parse_editions([(2026, b"same", "2026-11-01", "a"), (2026, b"same", "2026-11-01", "b")], county_codes_path=CENSUS)
    assert revised == [] and _one(rows, "ks:20001", "households", "2025-07").value == 607


def test_editions_refuse_nothing_to_read_and_nothing_in_the_window(monkeypatch):
    with pytest.raises(ParseError, match="no Kansas report"):
        parse_editions([], county_codes_path=CENSUS)
    monkeypatch.setattr(ks, "FIRST_MONTH", "2030-01")
    with pytest.raises(ParseError, match="no month from 2030-01"):
        parse_editions([_edition(SFY2021, 2021)], county_codes_path=CENSUS)


def test_editions_command_takes_one_record_per_archived_file():
    def rec(date, path):
        return FetchRecord("ks", "u", "t", date, path, "s", 1, 200, None, None, None, True, None, "a")

    out = editions([rec("2026-12-11", "data/raw/ks/2026-12-04/a.pdf"), rec("2026-12-04", "data/raw/ks/2026-12-04/a.pdf"), rec("2026-12-11", "data/raw/ks/2026-12-11/a.pdf")])
    assert [(r.fetch_date, r.path) for r in out] == [("2026-12-04", "data/raw/ks/2026-12-04/a.pdf"), ("2026-12-11", "data/raw/ks/2026-12-11/a.pdf")]


# --- fetch -------------------------------------------------------------------------------


def test_discover_reports_from_the_archived_page():
    found = discover_reports(PAGE.read_text(encoding="utf-8"))
    assert list(found) == list(range(2020, 2028))
    assert found[2020] == BASE + "SFY2020_CntyCaseload_Rpt.pdf"
    assert found[2026] == BASE + "Reports/SFY2026_Cnty_Caseload_Rpt.pdf"
    assert found[2027] == BASE + "Reports/SFY2027%20Cnty%20Caseload%20Rpt.pdf"
    assert len(links(PAGE.read_text(encoding="utf-8"))) == 16  # SFY2012 to SFY2027
    assert sfy_of("SFY2027 Cnty Caseload Rpt.pdf") == 2027 and sfy_of("SFY2023_CntyCaseload_Rpt.pdf") == 2023


def _page(*anchors: tuple[str, str]) -> str:
    return "<html>" + "".join(f'<li><a href="{h}" target="_blank">{t}</a></li>' for h, t in anchors) + "</html>"


GOOD = [(f"/services/ees/Documents/SFY{y}_CntyCaseload_Rpt.pdf", f"Caseload Detail Report SFY{y}") for y in range(2019, 2024)]


@pytest.mark.parametrize("anchors,match", [
    (GOOD + [("/x/SFY2024 Caseload.pdf", "Caseload Detail Report SFY 2024")], "not 'Caseload Detail Report SFY<YYYY>'"),
    (GOOD + [("/x/SFY2023_Other.pdf", "Caseload Detail Report SFY2023")], "two files"),
    (GOOD + [("/x/SFY2025_Rpt.pdf", "Caseload Detail Report SFY2025")], "SFY \\[2024\\]"),
    (GOOD + [("/x/County_2024.pdf", "Caseload Detail Report SFY2024")], "does not start with SFY2024"),
    (GOOD + [("/x/SFY2023_Rpt.pdf", "Caseload Detail Report SFY2024")], "does not start with SFY2024"),
    (GOOD[2:], "no Caseload Detail Report for SFY2020"),
])
def test_discover_reports_refusals(anchors, match):
    with pytest.raises(RuntimeError, match=match):
        discover_reports(_page(*anchors), "https://www.dcf.ks.gov/services/ees/Pages/EESpolicies.aspx")


def _transport(pages: list[bytes], pdfs: dict[str, bytes]):
    seen = {"page": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("EESpolicies.aspx"):
            body = pages[min(seen["page"], len(pages) - 1)]
            seen["page"] += 1
            return httpx.Response(200, content=body, headers={"content-type": "text/html"})
        return httpx.Response(200, content=pdfs[req.url.path.rsplit("/", 1)[-1]], headers={"content-type": "application/pdf"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_stores_nothing_on_a_rerun_that_finds_nothing_new(tmp_path):
    raw = tmp_path / "data" / "raw"
    anchors = [(f"/services/ees/Documents/SFY{y}_CntyCaseload_Rpt.pdf", f"Caseload Detail Report SFY{y}") for y in range(2020, 2023)]
    # The page's bytes differ on every request (SharePoint's style sheet ids); its links do not.
    pages = [_page(*anchors).replace("<html>", f'<html><link id="CssLink-{n}">').encode() for n in range(3)]
    pdfs = {f"SFY{y}_CntyCaseload_Rpt.pdf": b"%PDF-1.7 " + str(y).encode() for y in range(2020, 2023)}
    client = _transport(pages, pdfs)
    first = fetch_ks(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=client, wait=0)
    assert [r.stored for r in first] == [True] * 4
    second = fetch_ks(raw_dir=raw, fetch_date=dt.date(2026, 12, 11), client=client, wait=0)
    assert [Path(r.path).name for r in second] == [f"SFY{y}_CntyCaseload_Rpt.pdf" for y in range(2020, 2023)]
    assert not any(r.stored for r in second)
    # A new edition of the year in progress and a new link: both stored.
    pdfs["SFY2022_CntyCaseload_Rpt.pdf"] = b"%PDF-1.7 2022 with another month"
    pdfs["SFY2023_CntyCaseload_Rpt.pdf"] = b"%PDF-1.7 2023"
    client = _transport([_page(*anchors, ("/services/ees/Documents/SFY2023_CntyCaseload_Rpt.pdf", "Caseload Detail Report SFY2023")).encode()], pdfs)
    third = fetch_ks(raw_dir=raw, fetch_date=dt.date(2026, 12, 18), client=client, wait=0)
    assert [(Path(r.path).name, r.stored) for r in third] == [
        ("EESpolicies.html", True), ("SFY2020_CntyCaseload_Rpt.pdf", False), ("SFY2021_CntyCaseload_Rpt.pdf", False),
        ("SFY2022_CntyCaseload_Rpt.pdf", True), ("SFY2023_CntyCaseload_Rpt.pdf", True)]


def test_fetch_refuses_a_report_that_is_not_a_pdf(tmp_path):
    anchors = [(f"/services/ees/Documents/SFY{y}_CntyCaseload_Rpt.pdf", f"Caseload Detail Report SFY{y}") for y in range(2020, 2022)]
    pdfs = {"SFY2020_CntyCaseload_Rpt.pdf": b"%PDF-1.7", "SFY2021_CntyCaseload_Rpt.pdf": b"<html>Request blocked</html>"}
    with pytest.raises(RefusedBytes):
        fetch_ks(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 4), client=_transport([_page(*anchors).encode()], pdfs), wait=0)


def test_fetch_module_constants():
    assert fetch_ks_module.FIRST_SFY == 2020
    assert ks.fiscal_months(2020)[3] == ks.FIRST_MONTH
