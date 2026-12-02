import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.commands.md import editions
from snap_panel.fetch.md import discover_reports, fetch_md, sfy_of
from snap_panel.parse import md
from snap_panel.parse.common import ParseError, StateRow, check_unique
from snap_panel.parse.md import STATE_UNIT_ID, fiscal_months, parse_editions, parse_pages, parse_report, snap_pages

FIX = Path(__file__).parent / "fixtures" / "md"
SFY2024 = FIX / "SFY-2024-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2024.pdf"
SFY2027 = FIX / "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf"
LISTING = FIX / "listing.html"
FOLDER = "https://dhs.maryland.gov/documents/Data%20and%20Reports/FIA/Statistical%20Reports/"


def _report(path: Path, sfy: int) -> list[StateRow]:
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_report(path.read_bytes(), sfy=sfy, vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"])


@pytest.fixture(scope="module")
def rows24():
    return _report(SFY2024, 2024)


@pytest.fixture(scope="module")
def rows27():
    return _report(SFY2027, 2027)


@pytest.fixture(scope="module")
def pages24():
    return snap_pages(SFY2024.read_bytes())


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


def _pages(pages, sfy=2024):
    return parse_pages(pages, sfy=sfy, vintage="x", raw_sha256="x")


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
    # Howard September 2023 is $3,391,979.00, the one cell on the page with no cents.
    up = _one(rows24, "md:24005", "benefits_usd", "2023-07")
    assert up.value == 17042243 and up.flags == ("cents_rounded",)
    half = _one(rows24, "md:24035", "benefits_usd", "2024-04")
    assert half.value == 565008 and half.flags == ("cents_rounded",)
    whole = _one(rows24, "md:24027", "benefits_usd", "2023-09")
    assert whole.value == 3391979 and whole.flags == ()
    # Counts carry no flag.
    assert all(r.flags == () for r in rows24 if r.measure != "benefits_usd" and r.source_unit_id != STATE_UNIT_ID)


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
        parse_report(SFY2024.read_bytes(), sfy=2025, vintage="x", raw_sha256="x")


def test_page_text_edits_parse_when_nothing_changes(pages24):
    assert len(pages24) == 3 and [n for n, _ in pages24] == [18, 19, 20]
    assert len(_pages(_edit(pages24, 0, "Allegany 8,231", "Allegany 8,231"))) == 900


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


def test_dollars_without_cents_rejected(pages24):
    with pytest.raises(ParseError, match="not an amount in dollars and cents"):
        _pages(_edit(pages24, 2, "$2,283,413.13", "$2,283,413"))


def test_blank_cell_rejected(pages24):
    # Kent's October 2023 cases (1,383) blanked: the row is a cell short and every later cell would shift.
    with pytest.raises(ParseError, match=r"rows differ in length \(shorter: \['Kent'\]\)"):
        _pages(_edit(pages24, 0, "1,382 1,376 1,377 1,383 ", "1,382 1,376 1,377 "))


def test_rows_must_sum_to_state_totals(pages24):
    # Allegany's July 2023 cases 8,231 -> 8,232.
    with pytest.raises(ParseError, match="households 2023-07: the 24 rows sum to 371539, State Totals prints 371538"):
        _pages(_edit(pages24, 0, "Allegany 8,231", "Allegany 8,232"))
    # To the cent for dollars: Allegany's July 2023 $2,283,413.13 -> .14.
    with pytest.raises(ParseError, match="benefits_usd 2023-07"):
        _pages(_edit(pages24, 2, "$2,283,413.13", "$2,283,413.14"))


def test_known_mismatch_is_pinned_to_its_printed_figures(pages24):
    # September 2023's printed total corrected to the sum of its rows: the named cell no longer prints what was recorded.
    with pytest.raises(ParseError, match="the known mismatch is"):
        _pages(_edit(pages24, 1, "684,242 690,476 681,825", "684,242 690,476 681,830"))


def test_missing_and_repeated_tables_rejected(pages24):
    with pytest.raises(ParseError, match=r"no table for \['benefits_usd'\]"):
        _pages(pages24[:2])
    with pytest.raises(ParseError, match="a second households table"):
        _pages([*pages24, pages24[0]])


def test_months_before_2023_are_not_emitted(pages24, monkeypatch):
    # FIRST_MONTH is January 2023; the SFY 2023 report also prints July to December 2022.
    assert md.FIRST_MONTH == "2023-01"
    monkeypatch.setattr(md, "FIRST_MONTH", "2024-01")
    rows = _pages(pages24)
    assert sorted({r.month for r in rows}) == ["2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06"]


def test_editions_do_not_overlap_across_fiscal_years():
    files = [(sfy_of(p.name), p.read_bytes(), "2026-12-02", "x") for p in (SFY2027, SFY2024)]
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
    monkeypatch.setattr(md, "parse_report", lambda data, *, sfy, vintage, raw_sha256: printed[data])
    files = [(2027, b"august", "2026-10-01", "b"), (2027, b"september", "2026-11-01", "c"), (2027, b"july", "2026-09-01", "a")]
    rows, revised = parse_editions(files)
    assert [(r.month, r.value, r.vintage) for r in rows] == [("2026-07", 105, "2026-11-01"), ("2026-08", 200, "2026-11-01"), ("2026-09", 300, "2026-11-01")]
    assert revised == ["2026-07"]
    # Two copies of a month from one fetch date cannot be ordered.
    with pytest.raises(ParseError, match="two editions archived on one date"):
        parse_editions([(2027, b"july", "2026-09-01", "a"), (2027, b"august", "2026-09-01", "b")])
    with pytest.raises(ParseError, match="no Maryland report"):
        parse_editions([])


def test_discover_reports_from_archived_listing():
    reports = discover_reports(LISTING.read_text(encoding="utf-8"))
    assert list(reports) == [2023, 2024, 2025, 2026, 2027]
    # The finished years say "data-through-June"; the 2026 and 2027 files name only a month.
    assert reports[2024] == FOLDER + "SFY-2024-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2024.pdf"
    assert reports[2026] == FOLDER + "SFY-2026-All-Prg-MoStat-Public-Web-w-Charts-June-2026.pdf"
    assert reports[2027] == FOLDER + "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf"
    # The calendar-year files (2022-All-Prg-MoStat-...) are in the listing and are not taken.
    assert "2022-All-Prg-MoStat-Public-Web-w-Charts-Final.pdf" in LISTING.read_text(encoding="utf-8")
    assert not [u for u in reports.values() if "/2022-All" in u]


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


def test_first_fiscal_year_bounds_the_listing():
    assert list(discover_reports(LISTING.read_text(encoding="utf-8"), first_sfy=2025)) == [2025, 2026, 2027]


def _client(listing_html: str) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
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
    # A second fetch the same day finds the same bytes at the same URLs and stores nothing.
    again = fetch_md(raw_dir=raw, fetch_date=dt.date(2026, 12, 2), client=_client(LISTING.read_text(encoding="utf-8")))
    assert [r.stored for r in again] == [False] * 6


def test_fetch_refuses_a_listing_that_skips_a_fiscal_year(tmp_path):
    html = LISTING.read_text(encoding="utf-8")
    name = "SFY-2025-All-Prg-MoStat-Public-Web-w-Charts-data-through-June-2025.pdf"
    assert name in html
    with pytest.raises(RuntimeError, match=r"skips SFY \[2025\]"):
        fetch_md(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 2), client=_client(html.replace(name, "gone.pdf")))
    with pytest.raises(RuntimeError, match="no SFY 2023 report"):
        fetch_md(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 3), client=_client(html.replace("SFY-2023-All", "FY-2023-All")))
    assert not list((tmp_path / "data" / "raw" / "md").glob("*/*.pdf"))
