import argparse
import datetime as dt
import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import httpx
import pytest

from snap_panel.commands.md import editions
from snap_panel.fetch.md import discover_reports, fetch_md, sfy_of, through_month
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse import md
from snap_panel.parse.common import ParseError, StateRow, check_unique
from snap_panel.parse.md import STATE_UNIT_ID, fiscal_months, parse_editions, parse_pages, parse_report, snap_pages

FIX = Path(__file__).parent / "fixtures" / "md"
SFY2024 = FIX / "SFY-2024-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2024.pdf"
SFY2027 = FIX / "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf"
# The three SNAP pages of the SFY 2026 report, cut from the archived file (the sidecar says how).
SFY2026 = FIX / "pages-18-20" / "SFY-2026-All-Prg-MoStat-Public-Web-w-Charts-June-2026.pdf"
LISTING = FIX / "listing.html"
CENSUS = Path(__file__).parent / "fixtures" / "census" / "national_county2020_md.txt"
FOLDER = "https://dhs.maryland.gov/documents/Data%20and%20Reports/FIA/Statistical%20Reports/"


def _report(path: Path, sfy: int) -> list[StateRow]:
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_report(path.read_bytes(), sfy=sfy, through=through_month(path.name), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"])


@pytest.fixture(scope="module")
def rows24():
    return _report(SFY2024, 2024)


@pytest.fixture(scope="module")
def rows27():
    return _report(SFY2027, 2027)


@pytest.fixture(scope="module")
def pages24():
    return snap_pages(SFY2024.read_bytes())


@pytest.fixture(scope="module")
def pages27():
    return snap_pages(SFY2027.read_bytes())


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _edit(pages, page_index: int, old: str, new: str):
    """The pages with the first `old` on one page's lines replaced; `old` must be there."""
    number, lines = pages[page_index]
    joined = "\n".join(lines)
    assert old in joined, old
    return [*pages[:page_index], (number, joined.replace(old, new, 1).split("\n")), *pages[page_index + 1 :]]


def _restate(pages, page_index: int, keep, *, average: bool = True):
    """The pages with every row of one table, State Totals included, cut to the month cells at the
    positions in `keep`, and after them the average of those cells rounded half up as the report
    rounds it (no last cell when `average` is False). One `_edit` a row."""
    _, lines = pages[page_index]
    dollars = lines[1].startswith("Net ")
    for name, line in zip(md.ROW_NAMES, lines[3:]):
        printed = [int(c.lstrip("$").replace(",", "").replace(".", "")) for c in line[len(name) + 1 :].split(" ")[:-1]]
        kept = [printed[i] for i in keep]
        if average:
            kept.append(int((Decimal(sum(kept)) / len(kept)).quantize(Decimal(1), rounding=ROUND_HALF_UP)))
        cells = [f"${v // 100:,}.{v % 100:02d}" if dollars else f"{v:,}" for v in kept]
        pages = _edit(pages, page_index, f"\n{line}\n", "\n" + " ".join([name, *cells]) + "\n")
    return pages


def _pages(pages, sfy=2024, through="2024-06"):
    return parse_pages(pages, sfy=sfy, through=through, vintage="x", raw_sha256="x")


def test_known_cells_finished_year(rows24):
    # Read by eye from the rendered SFY 2024 report, not from the parser.
    # Page 18, "SNAP Cases": Allegany July 2023; Baltimore Co January 2024; Prince George's
    # December 2023; Saint Mary's March 2024; Kent October 2023; Baltimore City, the last row,
    # June 2024, the last month; State Totals July 2023 and June 2024.
    assert _one(rows24, "md:24001", "households", "2023-07").value == 8231
    assert _one(rows24, "md:24005", "households", "2024-01").value == 53136
    assert _one(rows24, "md:24033", "households", "2023-12").value == 58150
    assert _one(rows24, "md:24037", "households", "2024-03").value == 6431
    assert _one(rows24, "md:24029", "households", "2023-10").value == 1383
    assert _one(rows24, "md:24510", "households", "2024-06").value == 93505
    assert _one(rows24, STATE_UNIT_ID, "households", "2023-07").value == 371538
    assert _one(rows24, STATE_UNIT_ID, "households", "2024-06").value == 380745
    # Page 19, "SNAP Participants": Anne Arundel August 2023; Queen Anne's June 2024;
    # Baltimore City September 2023; State Totals June 2024.
    assert _one(rows24, "md:24003", "persons", "2023-08").value == 43538
    assert _one(rows24, "md:24035", "persons", "2024-06").value == 3314
    assert _one(rows24, "md:24510", "persons", "2023-09").value == 137265
    assert _one(rows24, STATE_UNIT_ID, "persons", "2024-06").value == 689592
    # Page 20, "Net Expenditures": Allegany July 2023 is $2,283,413.13; State Totals July 2023
    # is $115,341,966.33 and June 2024 is $125,736,506.77.
    assert _one(rows24, "md:24001", "benefits_usd", "2023-07").value == 2283413
    assert _one(rows24, STATE_UNIT_ID, "benefits_usd", "2023-07").value == 115341966
    assert _one(rows24, STATE_UNIT_ID, "benefits_usd", "2024-06").value == 125736507


def test_cents_round_half_up_and_are_flagged(rows24):
    # Page 20: Baltimore Co July 2023 is $17,042,242.65; Queen Anne's April 2024 is $565,007.50;
    # Howard September 2023 is $3,391,979.00, the one cell on the page with no cents; Allegany
    # July 2023 is $2,283,413.13, whose cents round down and are flagged all the same.
    up = _one(rows24, "md:24005", "benefits_usd", "2023-07")
    assert up.value == 17042243 and up.flags == ("cents_rounded",)
    half = _one(rows24, "md:24035", "benefits_usd", "2024-04")
    assert half.value == 565008 and half.flags == ("cents_rounded",)
    whole = _one(rows24, "md:24027", "benefits_usd", "2023-09")
    assert whole.value == 3391979 and whole.flags == ()
    down = _one(rows24, "md:24001", "benefits_usd", "2023-07")
    assert down.value == 2283413 and down.flags == ("cents_rounded",)
    # Counts carry no flag but the two months' persons that are in doubt.
    assert all(r.flags == (("doubtful_value",) if (r.measure, r.month) in {("persons", "2023-08"), ("persons", "2023-09")} else ()) for r in rows24 if r.measure != "benefits_usd" and r.source_unit_id != STATE_UNIT_ID)


def test_a_half_cent_rounds_up_from_an_even_dollar(rows27):
    # SFY 2027 report (the October 2026 edition), page 20, "Net Issuances", read from the
    # rendered page: Caroline October 2026 is $835,430.50. Half up gives $835,431; rounding half
    # to even would give $835,430. Allegany July 2026, on the same page, is $2,165,295.41, which
    # rounds down and is flagged all the same.
    half = _one(rows27, "md:24011", "benefits_usd", "2026-10")
    assert half.value == 835431 and half.flags == ("cents_rounded",)
    down = _one(rows27, "md:24001", "benefits_usd", "2026-07")
    assert down.value == 2165295 and down.flags == ("cents_rounded",)


def test_months_and_units_finished_year(rows24):
    assert sorted({r.month for r in rows24}) == fiscal_months(2024)
    assert fiscal_months(2024)[0] == "2023-07" and fiscal_months(2024)[5:7] == ["2023-12", "2024-01"] and fiscal_months(2024)[-1] == "2024-06"
    assert len({r.source_unit_id for r in rows24}) == 25
    assert len(rows24) == 12 * 25 * 3
    check_unique(rows24)
    counties = {r.county_fips for r in rows24 if r.source_unit_id != STATE_UNIT_ID}
    assert len(counties) == 24 and all(c.startswith("24") and len(c) == 5 for c in counties)
    # The two Baltimores, and the spelled-out saint.
    assert _one(rows24, "md:24005", "persons", "2023-07").source_unit_name == "Baltimore Co"
    assert _one(rows24, "md:24510", "persons", "2023-07").source_unit_name == "Baltimore City"
    assert _one(rows24, "md:24037", "persons", "2023-07").source_unit_name == "Saint Mary's"
    assert all(r.state_fips == "24" and r.source_id == "md" for r in rows24)


def test_jurisdictions_are_census_county_codes():
    # Census's own list (tests/fixtures/census/national_county2020_md.txt, the Maryland rows of
    # national_county2020.txt). The report prints three names its own way; the rest are Census's
    # name without " County".
    census = {}
    for line in CENSUS.read_text().splitlines()[1:]:
        state, state_fp, county_fp, _ns, name, *_ = line.split("|")
        assert state == "MD"
        census[name] = state_fp + county_fp
    assert len(census) == 24
    printed_as = {"Baltimore Co": "Baltimore County", "Saint Mary's": "St. Mary's County", "Baltimore City": "Baltimore city"}
    assert {name: census[printed_as.get(name, name + " County")] for name in md.JURISDICTIONS} == md.JURISDICTIONS
    assert sorted(md.JURISDICTIONS.values()) == sorted(census.values())


def test_state_totals_row_and_the_one_known_mismatch(rows24):
    st = [r for r in rows24 if r.source_unit_id == STATE_UNIT_ID]
    assert len(st) == 12 * 3
    assert all(r.county_fips is None and r.source_unit_name == "State Totals" and "state_total" in r.flags for r in st)
    # Page 19, September 2023: State Totals prints 681,825; the 24 rows above it sum to 681,830.
    sept = _one(rows24, STATE_UNIT_ID, "persons", "2023-09")
    assert sept.value == 681825 and sept.flags == ("state_total", "component_mismatch")
    assert sum(r.value for r in rows24 if r.measure == "persons" and r.month == "2023-09" and r.source_unit_id != STATE_UNIT_ID) == 681830
    assert [(r.measure, r.month) for r in rows24 if "component_mismatch" in r.flags] == [("persons", "2023-09")]
    # Page 18, August 2023: State Totals 374,317, the sum of the rows.
    assert sum(r.value for r in rows24 if r.measure == "households" and r.month == "2023-08" and r.source_unit_id != STATE_UNIT_ID) == 374317


def test_known_cells_year_in_progress(rows27):
    # Read by eye from the rendered SFY 2027 report (the October 2026 edition).
    # Page 18, "SNAP Cases": Allegany October 2026 is 7,489 and its FY '27 Average is 7,509;
    # Baltimore City August 2026; Kent October 2026; State Totals October 2026.
    assert _one(rows27, "md:24001", "households", "2026-10").value == 7489
    assert _one(rows27, "md:24510", "households", "2026-08").value == 86618
    assert _one(rows27, "md:24029", "households", "2026-10").value == 1187
    assert _one(rows27, STATE_UNIT_ID, "households", "2026-10").value == 355616
    # Page 19, "SNAP Recipients", the label that replaced Participants: Prince George's
    # September 2026; Kent October 2026; State Totals July 2026.
    assert _one(rows27, "md:24033", "persons", "2026-09").value == 96346
    assert _one(rows27, "md:24029", "persons", "2026-10").value == 1997
    assert _one(rows27, STATE_UNIT_ID, "persons", "2026-07").value == 629934
    # Page 20, "Net Issuances", the label that replaced Net Expenditures: Garrett July 2026 is
    # $492,389.00; Baltimore Co October 2026 is $18,463,050.00; Allegany July 2026 is
    # $2,165,295.41; State Totals October 2026 is $121,283,660.85.
    assert _one(rows27, "md:24023", "benefits_usd", "2026-07").value == 492389
    assert _one(rows27, "md:24023", "benefits_usd", "2026-07").flags == ()
    assert _one(rows27, "md:24005", "benefits_usd", "2026-10").value == 18463050
    assert _one(rows27, "md:24001", "benefits_usd", "2026-07").value == 2165295
    assert _one(rows27, STATE_UNIT_ID, "benefits_usd", "2026-10").value == 121283661


def test_year_in_progress_has_only_its_published_months(rows27):
    # Four months are filled; November 2026 to June 2027 are blank, and the average is not a month.
    assert sorted({r.month for r in rows27}) == ["2026-07", "2026-08", "2026-09", "2026-10"]
    assert len(rows27) == 4 * 25 * 3
    check_unique(rows27)
    assert not [r for r in rows27 if "component_mismatch" in r.flags]
    # Allegany's cases average, 7,509, is no month's value.
    assert 7509 not in {r.value for r in rows27 if r.source_unit_id == "md:24001" and r.measure == "households"}


def test_file_must_be_the_fiscal_year_its_name_says():
    with pytest.raises(ParseError, match="not SFY 2025"):
        parse_report(SFY2024.read_bytes(), sfy=2025, through="2025-06", vintage="x", raw_sha256="x")


def test_through_month_from_file_name():
    assert through_month(SFY2027.name) == "2026-10"
    assert through_month(SFY2024.name) == "2024-06"
    assert through_month("SFY-2026-All-Prg-MoStat-Public-Web-w-Charts-June-2026.pdf") == "2026-06"
    assert through_month("SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-January-2027.pdf") == "2027-01"
    for bad in (
        "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-June-2026.pdf",  # June 2026 is SFY 2026
        "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-July-2027.pdf",  # July 2027 is SFY 2028
        "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf",
        "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-october-2026.pdf",
        "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-Oct-2026.pdf",
        "2022-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf",
    ):
        with pytest.raises(ValueError):
            through_month(bad)


def test_last_month_outside_the_fiscal_year_rejected(pages24):
    with pytest.raises(ParseError, match="2024-07, is not in the fiscal year"):
        _pages(pages24, through="2024-07")


def test_page_text_edits_parse_when_nothing_changes(pages24):
    assert len(pages24) == 3 and [n for n, _ in pages24] == [18, 19, 20]
    assert len(_pages(_edit(pages24, 0, "Allegany 8,231", "Allegany 8,231"))) == 900
    # Restating every table with all twelve months and its average leaves it as it was read.
    restated = pages24
    for i in range(3):
        restated = _restate(restated, i, range(12))
    assert _pages(restated) == _pages(pages24)


def test_unknown_label_rejected(pages24):
    with pytest.raises(ParseError, match="unknown table label 'SNAP' / 'Households'"):
        _pages(_edit(pages24, 0, "\nCases July", "\nHouseholds July"))


def test_moved_month_header_rejected(pages24):
    with pytest.raises(ParseError, match="months line changed"):
        _pages(_edit(pages24, 1, "July August September", "July September August"))


def test_unknown_row_name_rejected(pages24):
    with pytest.raises(ParseError, match="expected row 'Baltimore Co'"):
        _pages(_edit(pages24, 0, "Baltimore Co 51,821", "Baltimore County 51,821"))


def test_non_integer_count_rejected(pages24):
    with pytest.raises(ParseError, match="not a count: '8,23l'"):
        _pages(_edit(pages24, 0, "Allegany 8,231", "Allegany 8,23l"))
    with pytest.raises(ParseError, match="not a count: '43,538.5'"):
        _pages(_edit(pages24, 1, "42,589 43,538 ", "42,589 43,538.5 "))


def test_count_needs_its_thousands_comma_in_place(pages24):
    # Allegany's July 2023 cases, printed 8,231, without the comma and with a digit too many.
    for bad in ("8231", "8,2311"):
        with pytest.raises(ParseError, match=f"not a count: '{bad}'"):
            _pages(_edit(pages24, 0, "Allegany 8,231", f"Allegany {bad}"))
    assert md._COUNT.match("8,231") and md._COUNT.match("999") and md._COUNT.match("1,234,567")
    assert not md._COUNT.match("8231") and not md._COUNT.match("8,2311") and not md._COUNT.match("8,23")


def test_dollars_without_cents_rejected(pages24):
    with pytest.raises(ParseError, match="not an amount in dollars and cents"):
        _pages(_edit(pages24, 2, "$2,283,413.13", "$2,283,413"))


def test_blank_cell_rejected(pages24):
    # Kent's October 2023 cases (1,383) blanked: the row is a cell short and every later cell would shift.
    with pytest.raises(ParseError, match=r"rows differ in length \(shorter: \['Kent'\]\)"):
        _pages(_edit(pages24, 0, "1,382 1,376 1,377 1,383 ", "1,382 1,376 1,377 "))


def test_a_month_blank_in_every_row_of_a_finished_year_rejected(pages24):
    # October 2023 blank in every row of all three tables, each average taken over the eleven
    # months left as a spreadsheet's average skips a blank. Every table agrees with itself; only
    # the file name, which says the edition runs through June 2024, shows that November to June
    # would each be read as the month before.
    without_october = [0, 1, 2, *range(4, 12)]
    pages = pages24
    for i in range(3):
        pages = _restate(pages, i, without_october)
    with pytest.raises(ParseError, match="print 11 months, 2023-07 to 2024-05, and the file name says the edition runs through 2024-06"):
        _pages(pages)


def test_a_blank_average_rejected(pages24):
    # The average blank in every row of all three tables: June 2024 would be read as the average.
    # Page 18: Allegany's June 2024 cases are 7,977, not the average of July to May.
    pages = pages24
    for i in range(3):
        pages = _restate(pages, i, range(12), average=False)
    with pytest.raises(ParseError, match="row 'Allegany': the last cell, 7977, is not the average of the 11 before it"):
        _pages(pages)
    # The average refuses it on its own, with a file name that agrees with eleven months.
    with pytest.raises(ParseError, match="row 'Allegany': the last cell, 7977, is not the average"):
        _pages(pages, through="2024-05")


def test_a_month_blank_in_the_year_in_progress_rejected(pages27):
    # September 2026 blank in every row of the October 2026 edition, each average over the three
    # months left: October would be read as September.
    pages = pages27
    for i in range(3):
        pages = _restate(pages, i, [0, 1, 3])
    with pytest.raises(ParseError, match="print 3 months, 2026-07 to 2026-09, and the file name says the edition runs through 2026-10"):
        _pages(pages, sfy=2027, through="2026-10")


def test_last_cell_must_be_the_rounded_average(pages24):
    # Page 18: Allegany's twelve months of cases sum to 99,394 and the FY '24 Average prints 8,283
    # (8,282.83). One count either side is refused.
    for wrong in ("8,282", "8,284"):
        with pytest.raises(ParseError, match=f"row 'Allegany': the last cell, {wrong.replace(',', '')}, is not the average"):
            _pages(_edit(pages24, 0, "7,977 8,283", f"7,977 {wrong}"))
    # Page 19 rounds a tie both ways. Anne Arundel's twelve months of participants sum to 519,198
    # (43,266.5) and its average prints 43,266; Caroline's sum to 70,866 (5,905.5) and its average
    # prints 5,906. Both are averages.
    assert "Anne Arundel 42,589 43,538 43,506 43,490 43,672 43,275 42,837 43,001 43,404 43,414 43,756 42,716 43,266" in pages24[1][1]
    assert "Caroline 6,111 6,223 6,210 6,043 6,049 5,904 5,815 5,811 5,782 5,700 5,624 5,594 5,906" in pages24[1][1]
    assert len(_pages(pages24)) == 900


def test_tables_must_print_the_same_months(pages24):
    # The dollars table alone cut to July to May, its averages taken over those eleven months.
    with pytest.raises(ParseError, match=r"the three tables print different numbers of months: \[11, 12\]"):
        _pages(_restate(pages24, 2, range(11)))


def test_cells_a_row_must_be_two_to_thirteen(pages24):
    with pytest.raises(ParseError, match="1 cells a row; expected 2 to 13"):
        _pages(_restate(pages24, 0, [0], average=False))
    with pytest.raises(ParseError, match="14 cells a row; expected 2 to 13"):
        _pages(_restate(pages24, 0, [*range(12), 0]))


def test_a_table_cut_short_rejected(pages24):
    # Page 18 without its State Totals line and what follows it: 24 lines under the header.
    _, lines = pages24[0]
    assert lines[27].startswith("State Totals ")
    with pytest.raises(ParseError, match="24 lines under the header, expected 25 rows"):
        _pages(_edit(pages24, 0, "\n" + "\n".join(lines[27:]), ""))


def test_a_row_of_figures_below_state_totals_rejected(pages24):
    for index, row in ((0, "Unassigned 1,234 5,678"), (0, "Other 12 15"), (2, "Unassigned $1,234.00 $5,678.90")):
        with pytest.raises(ParseError, match="a row of figures after 'State Totals'"):
            _pages(_edit(pages24, index, "\n* Data for July 2023", f"\n{row}\n* Data for July 2023"))


def test_a_footnote_line_ending_in_a_date_is_not_a_row(pages24):
    # The SFY 2026 report's footnote on page 20 says "As of February 27, 2026, ..." mid-line; here
    # page 18's footnote is wrapped so that a line ends on that date.
    wrapped = _edit(pages24, 0, "statistical report.\nFSP2-18", "statistical report. Figures are\nas of February 27, 2026\nFSP2-18")
    assert len(_pages(wrapped)) == 900


def test_rows_must_sum_to_state_totals(pages24):
    # Allegany's July 2023 cases 8,231 -> 8,232.
    with pytest.raises(ParseError, match="households 2023-07: the 24 rows sum to 371539, State Totals prints 371538"):
        _pages(_edit(pages24, 0, "Allegany 8,231", "Allegany 8,232"))
    # To the cent for dollars: Allegany's July 2023 $2,283,413.13 -> .14.
    with pytest.raises(ParseError, match="benefits_usd 2023-07"):
        _pages(_edit(pages24, 2, "$2,283,413.13", "$2,283,413.14"))


def test_known_mismatch_is_pinned_to_its_printed_figures(pages24):
    # September 2023's printed total corrected to the sum of its rows, and the row's average
    # 692,966 to 692,967 to match: the named cell no longer prints what was recorded.
    corrected = _edit(pages24, 1, "684,242 690,476 681,825", "684,242 690,476 681,830")
    corrected = _edit(corrected, 1, "689,592 692,966", "689,592 692,967")
    with pytest.raises(ParseError, match="the known mismatch is"):
        _pages(corrected)


def test_missing_and_repeated_tables_rejected(pages24):
    with pytest.raises(ParseError, match=r"no table for \['benefits_usd'\]"):
        _pages(pages24[:2])
    with pytest.raises(ParseError, match="a second households table"):
        _pages([*pages24, pages24[0]])


def test_months_before_january_2023_are_checked_and_not_emitted(pages24, monkeypatch):
    # The SFY 2024 tables relabeled as SFY 2023 (July 2022 to June 2023), the fiscal year that
    # straddles January 2023. The participants total that is five under its rows moves with them.
    monkeypatch.setattr(md, "KNOWN_MISMATCHES", {("persons", "2022-09"): (681830, 681825)})
    pages = pages24
    for i in range(3):
        pages = _edit(pages, i, "2023 2023 2023 2023 2023 2023 2024 2024 2024 2024 2024 2024 FY '24",
                      "2022 2022 2022 2022 2022 2022 2023 2023 2023 2023 2023 2023 FY '23")
    rows = _pages(pages, sfy=2023, through="2023-06")
    assert sorted({r.month for r in rows}) == ["2023-01", "2023-02", "2023-03", "2023-04", "2023-05", "2023-06"]
    assert len(rows) == 6 * 25 * 3
    # July 2022 is not emitted, and its rows must still sum to State Totals.
    with pytest.raises(ParseError, match="households 2022-07: the 24 rows sum to 371539"):
        _pages(_edit(pages, 0, "Allegany 8,231", "Allegany 8,232"), sfy=2023, through="2023-06")


def test_no_month_from_first_month_rejected(pages24, monkeypatch):
    monkeypatch.setattr(md, "snap_pages", lambda data: pages24)
    monkeypatch.setattr(md, "FIRST_MONTH", "2024-07")
    with pytest.raises(ParseError, match="no month from 2024-07 in any report"):
        parse_editions([(2024, "2024-06", b"sfy 2024", "2026-12-02", "x")])


def test_editions_do_not_overlap_across_fiscal_years():
    files = [(sfy_of(p.name), through_month(p.name), p.read_bytes(), "2026-12-02", "x") for p in (SFY2027, SFY2024)]
    rows, revised = parse_editions(files)
    assert revised == []
    assert len(rows) == (12 + 4) * 25 * 3
    assert rows[0].month == "2023-07" and rows[-1].month == "2026-10"


def _row(month: str, value: int, vintage: str) -> StateRow:
    return StateRow("24", "24001", "md:24001", "Allegany", month, "persons", value, (), "md", vintage, "sha-" + vintage)


def test_newest_edition_of_a_month_wins_and_revisions_are_named(monkeypatch):
    # Three editions of one year in progress, each restating the months before it. The second
    # revises July; the third agrees with the second.
    printed = {
        b"july": [_row("2026-07", 100, "2026-09-01")],
        b"august": [_row("2026-07", 105, "2026-10-01"), _row("2026-08", 200, "2026-10-01")],
        b"september": [_row("2026-07", 105, "2026-11-01"), _row("2026-08", 200, "2026-11-01"), _row("2026-09", 300, "2026-11-01")],
    }
    monkeypatch.setattr(md, "parse_report", lambda data, *, sfy, through, vintage, raw_sha256: printed[data])
    files = [(2027, "2026-08", b"august", "2026-10-01", "b"), (2027, "2026-09", b"september", "2026-11-01", "c"),
             (2027, "2026-07", b"july", "2026-09-01", "a")]
    rows, revised = parse_editions(files)
    assert [(r.month, r.value, r.vintage) for r in rows] == [("2026-07", 105, "2026-11-01"), ("2026-08", 200, "2026-11-01"), ("2026-09", 300, "2026-11-01")]
    assert revised == ["2026-07"]
    # Two copies of a month from editions that print the same months, archived on one date,
    # cannot be ordered.
    with pytest.raises(ParseError, match="print the same months and were archived on one date"):
        parse_editions([(2027, "2026-08", b"august", "2026-10-01", "a"), (2027, "2026-08", b"august", "2026-10-01", "b")])
    with pytest.raises(ParseError, match="no Maryland report"):
        parse_editions([])


def test_an_edition_printing_more_months_is_newer_than_one_archived_later(monkeypatch):
    # The final SFY 2026 edition, archived on December 2, and a March 2026 edition of the same
    # year archived a week later (a Wayback capture, say). The final edition's March is read.
    printed = {
        b"final": [_row("2026-03", 300, "2026-12-02"), _row("2026-06", 600, "2026-12-02")],
        b"march": [_row("2026-03", 290, "2026-12-09")],
        b"final again": [_row("2026-03", 301, "2026-12-16"), _row("2026-06", 601, "2026-12-16")],
    }
    monkeypatch.setattr(md, "parse_report", lambda data, *, sfy, through, vintage, raw_sha256: printed[data])
    final, march = (2026, "2026-06", b"final", "2026-12-02", "a"), (2026, "2026-03", b"march", "2026-12-09", "b")
    rows, revised = parse_editions([march, final])
    assert [(r.month, r.value, r.vintage) for r in rows] == [("2026-03", 300, "2026-12-02"), ("2026-06", 600, "2026-12-02")]
    assert revised == ["2026-03"]
    # Between two editions that print the same months, the later archive date is newer.
    rows, revised = parse_editions([(2026, "2026-06", b"final again", "2026-12-16", "c"), march, final])
    assert [(r.month, r.value) for r in rows] == [("2026-03", 301), ("2026-06", 601)]
    assert revised == ["2026-03", "2026-06"]


def test_discover_reports_from_archived_listing():
    html = LISTING.read_text(encoding="utf-8")
    reports = discover_reports(html)
    assert list(reports) == [2023, 2024, 2025, 2026, 2027]
    # The finished years say "data-through-June"; the 2026 and 2027 files name only a month.
    assert reports[2024] == FOLDER + "SFY-2024-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2024.pdf"
    assert reports[2026] == FOLDER + "SFY-2026-All-Prg-MoStat-Public-Web-w-Charts-June-2026.pdf"
    assert reports[2027] == FOLDER + "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf"
    # The year-named files of 2014 to 2022 are in the listing under names of every shape, and
    # are passed over without stopping the discovery.
    for older in ("Statistical-Reports-2014.pdf", "2015-All-Program-Monthly-Statistical-Report.pdf",
                  "2017%20-%20All%20Prg%20MoStat%20Public%20Web%20w%20Charts%20final.pdf",
                  "2018-All-Prg-MoStat-Public-Web-w-Charts-PRELIMINARY-6.pdf", "2022-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf"):
        assert f"/{older}\"" in html, older
    assert not [u for u in reports.values() if "/SFY-" not in u]


@pytest.mark.parametrize("name", [
    "2023-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf",
    "sfy-2027-all-prg-mostat-public-web-w-charts-november-2026.pdf",
    "SFY2027-All-Prg-MoStat-Public-Web-w-Charts-November-2026.pdf",
    "SFY%202027%20-%20All%20Prg%20MoStat%20Public%20Web%20w%20Charts%20November%202026.pdf",
    "2027%20-%20All%20Prg%20MoStat%20Public%20Web%20w%20Charts%20final.PDF",
    "FY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf",
])
def test_a_renamed_report_stops_the_discovery(name):
    link = f'<a href="Data%20and%20Reports/FIA/Statistical%20Reports/{name}">x</a>'
    with pytest.raises(RuntimeError, match="whose name does not fit"):
        discover_reports(LISTING.read_text(encoding="utf-8") + link)
    # A year before first_sfy in the same position is an older year-named file and is passed over.
    assert list(discover_reports(LISTING.read_text(encoding="utf-8") + link, first_sfy=2028)) == []


def test_two_files_for_one_fiscal_year_rejected():
    html = LISTING.read_text(encoding="utf-8")
    name = "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf"
    assert name in html
    twice = html + f'<a href="Data%20and%20Reports/FIA/Statistical%20Reports/{name.replace("October", "November")}">x</a>'
    with pytest.raises(RuntimeError, match="two files for SFY 2027"):
        discover_reports(twice)


def test_sfy_of_file_name():
    assert sfy_of(SFY2027.name) == 2027 and sfy_of(SFY2024.name) == 2024
    with pytest.raises(ValueError):
        sfy_of("2022-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf")


class _Rec:
    def __init__(self, fetch_date: str, path: str):
        self.fetch_date, self.path = fetch_date, path


def test_editions_are_distinct_archived_files():
    # A refetch that found the same bytes logs the earlier copy's path again; it is one edition.
    recs = [_Rec("2026-12-09", "data/raw/md/2026-12-02/a.pdf"), _Rec("2026-12-02", "data/raw/md/2026-12-02/a.pdf"),
            _Rec("2026-12-09", "data/raw/md/2026-12-09/b.pdf")]
    got = editions(recs)
    assert [(r.fetch_date, r.path) for r in got] == [("2026-12-02", "data/raw/md/2026-12-02/a.pdf"), ("2026-12-09", "data/raw/md/2026-12-09/b.pdf")]


def test_parse_command_rows_carry_the_vintage_and_hash_of_their_file(tmp_path, monkeypatch):
    from snap_panel.commands import md as cmd
    from snap_panel.fetch.archive import archive

    served = {SFY2024.name: SFY2024.read_bytes(), SFY2027.name: SFY2027.read_bytes(),
              SFY2027.name.replace("October", "September"): SFY2027.read_bytes()}
    client = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, content=served[request.url.path.rsplit("/", 1)[-1]], headers={"content-type": "application/pdf"})))
    raw = tmp_path / "data" / "raw"

    def fetch(name: str, day: int):
        return archive("md", FOLDER + name, raw_dir=raw, fetch_date=dt.date(2026, 12, day), filename=name, client=client)

    fetch(SFY2024.name, 2)
    fetch(SFY2027.name, 9)
    # The SFY 2024 file refetched on December 9 finds the same bytes; its rows keep December 2.
    assert not fetch(SFY2024.name, 9).stored
    monkeypatch.setattr(cmd, "RAW_DIR", raw)
    monkeypatch.setattr(cmd, "REPO_ROOT", tmp_path)
    written = {}
    monkeypatch.setattr(cmd, "report", lambda source_id, rows: written.setdefault(source_id, rows) and 0)
    assert cmd.parse(argparse.Namespace()) == 0
    rows = written["md"]
    assert len(rows) == (12 + 4) * 25 * 3
    provenance = {(r.month in fiscal_months(2024), r.vintage, r.raw_sha256) for r in rows}
    assert provenance == {(True, "2026-12-02", hashlib.sha256(SFY2024.read_bytes()).hexdigest()),
                          (False, "2026-12-09", hashlib.sha256(SFY2027.read_bytes()).hexdigest())}
    # The October 2026 edition archived again under a name that says September: the month the
    # name carries reaches the parser, which counts four months where the name implies three.
    fetch(SFY2027.name.replace("October", "September"), 16)
    with pytest.raises(ParseError, match="print 4 months, 2026-07 to 2026-10, and the file name says the edition runs through 2026-09"):
        cmd.parse(argparse.Namespace())


def test_first_fiscal_year_bounds_the_listing():
    assert list(discover_reports(LISTING.read_text(encoding="utf-8"), first_sfy=2025)) == [2025, 2026, 2027]


def _client(listing_html: str, not_a_pdf: str | None = None) -> httpx.Client:
    """Serves the listing, and a PDF at every .pdf path except `not_a_pdf` (a file name), which gets a web page."""

    def handler(request: httpx.Request) -> httpx.Response:
        if not_a_pdf and request.url.path.endswith("/" + not_a_pdf):
            return httpx.Response(200, text="<html><body>Request blocked</body></html>", headers={"content-type": "text/html"})
        if request.url.path.endswith(".pdf"):
            return httpx.Response(200, content=b"%PDF-1.7 " + request.url.path.encode(), headers={"content-type": "application/pdf"})
        return httpx.Response(200, text=listing_html, headers={"content-type": "text/html"})

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def test_fetch_archives_the_listing_and_each_fiscal_year(tmp_path):
    raw = tmp_path / "data" / "raw"
    recs = fetch_md(raw_dir=raw, fetch_date=dt.date(2026, 12, 2), client=_client(LISTING.read_text(encoding="utf-8")))
    assert [Path(r.path).name for r in recs] == ["listing.html", *(Path(u).name.replace("%20", " ") for u in discover_reports(LISTING.read_text(encoding="utf-8")).values())]
    assert len(recs) == 6 and all(r.stored and r.source_id == "md" for r in recs)
    assert (raw / "md" / "2026-12-02" / SFY2027.name).read_bytes().startswith(b"%PDF")
    # A second fetch the same day finds the same reports listed, and the same bytes at their URLs, and stores nothing.
    again = fetch_md(raw_dir=raw, fetch_date=dt.date(2026, 12, 2), client=_client(LISTING.read_text(encoding="utf-8")))
    assert [r.stored for r in again] == [False] * 5


def test_fetch_refuses_a_report_that_is_not_a_pdf(tmp_path):
    raw = tmp_path / "data" / "raw"
    name = "SFY-2025-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2025.pdf"
    with pytest.raises(RefusedBytes, match="expected a PDF"):
        fetch_md(raw_dir=raw, fetch_date=dt.date(2026, 12, 2), client=_client(LISTING.read_text(encoding="utf-8"), not_a_pdf=name))
    assert not list((raw / "md").glob(f"*/{name}"))


def test_fetch_refuses_a_listing_that_skips_a_fiscal_year(tmp_path):
    html = LISTING.read_text(encoding="utf-8")
    name = "SFY-2025-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2025.pdf"
    assert name in html
    with pytest.raises(RuntimeError, match=r"skips SFY \[2025\]"):
        fetch_md(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 2), client=_client(html.replace(name, "gone.pdf")))
    with pytest.raises(RuntimeError, match="no SFY 2023 report"):
        fetch_md(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 3), client=_client(html.replace("SFY-2023-All", "Old-SFY-2023-All")))
    assert not list((tmp_path / "data" / "raw" / "md").glob("*/*.pdf"))


def test_november_2025_dollars_carry_the_state_funds_flag():
    # SFY 2026, page 20: the footnote under the net expenditures table says "November 2025
    # includes $2,685,524 in state funds". Allegany's cells read from the page.
    rows = _report(SFY2026, 2026)
    flagged = [r for r in rows if "state_funds_in_benefits" in r.flags]
    assert {(r.month, r.measure) for r in flagged} == {("2025-11", "benefits_usd")} and len(flagged) == 25
    november = _one(rows, "md:24001", "benefits_usd", "2025-11")  # $2,282,832.34
    assert november.value == 2_282_832 and november.flags == ("state_funds_in_benefits", "cents_rounded")
    october = _one(rows, "md:24001", "benefits_usd", "2025-10")  # $2,329,756.54
    assert october.value == 2_329_757 and october.flags == ("cents_rounded",)
    assert "state_funds_in_benefits" not in _one(rows, "md:24001", "persons", "2025-11").flags


def test_state_funds_footnote_must_say_what_the_flag_says():
    pages = snap_pages(SFY2026.read_bytes())
    dollars = next(i for i, (_n, lines) in enumerate(pages) if lines[2].startswith("Expenditures"))
    footnote = next(line for line in pages[dollars][1] if "in state funds" in line)
    # The footnote gone, or giving another amount, while the edition still prints November 2025.
    for new in (footnote.replace("$2,685,524", "$2,700,000"), "*A note about something else."):
        with pytest.raises(ParseError, match="the footnote no longer says 'November 2025 includes"):
            _pages(_edit(pages, dollars, footnote, new), sfy=2026, through="2026-06")


def test_state_funds_footnote_for_an_unnamed_month_rejected(pages27):
    # The SFY 2027 dollars page has no footnote; one that speaks of state funds must be named first.
    dollars = next(i for i, (_n, lines) in enumerate(pages27) if lines[2].startswith("Issuances"))
    code = pages27[dollars][1][-1]
    assert code == "FSP2-20"
    with pytest.raises(ParseError, match="speaks of state funds for a month STATE_FUNDS does not name"):
        _pages(_edit(pages27, dollars, code, "*September 2026 includes $1,000,000 in state funds. FSP2-20"), sfy=2027, through="2026-10")


def test_two_months_persons_are_in_doubt_in_every_jurisdiction(rows24):
    # Page 19: Baltimore City prints 147,824, 144,718, 137,265 and 152,293 from July to October 2023,
    # beside 89,698, 90,775, 90,464 and 92,363 cases on page 18.
    months = ["2023-07", "2023-08", "2023-09", "2023-10"]
    assert [_one(rows24, "md:24510", "persons", m).value for m in months] == [147824, 144718, 137265, 152293]
    assert [_one(rows24, "md:24510", "households", m).value for m in months] == [89698, 90775, 90464, 92363]
    flagged = [r for r in rows24 if "doubtful_value" in r.flags]
    assert len(flagged) == 48 and {(r.measure, r.month) for r in flagged} == {("persons", "2023-08"), ("persons", "2023-09")}
    assert STATE_UNIT_ID not in {r.source_unit_id for r in flagged}


def test_a_revised_month_in_doubt_stops_the_parse(pages24, monkeypatch):
    monkeypatch.setitem(md.DOUBTFUL_PERSONS, "2023-09", 137266)
    with pytest.raises(ParseError, match="Baltimore City prints 137265"):
        _pages(pages24)
