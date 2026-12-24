import json
from pathlib import Path
from types import SimpleNamespace

import pdfplumber
import pytest

from snap_panel.commands.mo import choose_files
from snap_panel.crosswalk.mo import CrosswalkError, county_for, county_lookup
from snap_panel.fetch.mo import (
    MISLABELLED_SLUGS,
    archive_filename,
    check_months,
    download_url,
    dss_report,
    file_from_page,
    month_from_file_name,
    month_from_title,
    record_from_page,
    slugs_from_sitemap,
)
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.mo import NOT_AVAILABLE_UNIT_ID, STATE_UNIT_ID, parse_pages, parse_pdf, table_pages

FIX = Path(__file__).parent / "fixtures"
JUL = FIX / "mo" / "2025-07_0725-family-support-mohealthnet-report.pdf"
MAY = FIX / "mo" / "2026-05_FSD_MMR_May_2026.pdf"
COUNTIES = FIX / "census" / "national_county2020_mo.txt"
MEASURES = 13  # 3 from Table 9, 5 from Table 8, 4 from Table 10, persons_adults
UNITS = 117  # STATEWIDE, 114 counties, St. Louis city, NOT AVAILABLE


def _rows(path: Path, month: str):
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_pdf(path.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES, expected_month=month, where=path.name)


@pytest.fixture(scope="module")
def jul():
    return _rows(JUL, "2025-07")


@pytest.fixture(scope="module")
def may():
    return _rows(MAY, "2026-05")


@pytest.fixture(scope="module")
def jul_pages():
    with pdfplumber.open(JUL) as pdf:
        return table_pages(pdf, JUL.name)


def _one(rows, unit, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _edit(pages, table, old, new, page_index=None):
    """A copy of the table pages with the first line equal to `old` (or starting with it, for a
    row) replaced by `new` in the given table, on one page or the first page that has it."""
    out = {n: [(p, list(lines)) for p, lines in v] for n, v in pages.items()}
    for i, (_, lines) in enumerate(out[table]):
        if page_index is not None and i != page_index:
            continue
        for j, line in enumerate(lines):
            if line == old or line.startswith(old + " "):
                if new is None:
                    del lines[j]
                else:
                    lines[j] = new if line == old else new + line[len(old):]
                return out
    raise AssertionError(f"{old!r} not in Table {table}")


def _parse(pages, month="2025-07"):
    return parse_pages(pages, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, expected_month=month, where="fixture")


def test_july_2025_known_cells(jul):
    # Read by eye from the fixture PDF's text, PDF pages 21 to 27 (printed 17 to 23), not from the parser.
    # Table 9, STATEWIDE 326,153 662,806 $130,476,675
    assert _one(jul, STATE_UNIT_ID, "households").value == 326153
    assert _one(jul, STATE_UNIT_ID, "persons").value == 662806
    assert _one(jul, STATE_UNIT_ID, "benefits_usd").value == 130476675
    # ADAIR 1,251 2,438 $444,515
    assert _one(jul, "mo:29001", "households").value == 1251
    assert _one(jul, "mo:29001", "persons").value == 2438
    assert _one(jul, "mo:29001", "benefits_usd").value == 444515
    # ST LOUIS CITY 31,559 56,241 $12,072,864; ST LOUIS COUNTY 47,872 98,513 $20,620,212
    assert _one(jul, "mo:29510", "persons").value == 56241
    assert _one(jul, "mo:29510", "benefits_usd").value == 12072864
    assert _one(jul, "mo:29189", "households").value == 47872
    assert _one(jul, "mo:29189", "benefits_usd").value == 20620212
    # WRIGHT, the last county on page 25: 1,485 3,254 $589,933
    assert _one(jul, "mo:29229", "persons").value == 3254
    # NOT AVAILABLE 178 479 $93,468
    na = _one(jul, NOT_AVAILABLE_UNIT_ID, "persons")
    assert na.value == 479 and na.county_fips is None and na.source_unit_name == "NOT AVAILABLE"
    assert _one(jul, NOT_AVAILABLE_UNIT_ID, "benefits_usd").value == 93468
    # Table 8: STATEWIDE 53,492 34,946 17,448 52,394 11,024; ADAIR 190 120 65 185 34
    assert _one(jul, STATE_UNIT_ID, "applications_received").value == 53492
    assert _one(jul, STATE_UNIT_ID, "applications_expedited").value == 11024
    assert _one(jul, "mo:29001", "applications_processed").value == 185
    # Table 10: ADAIR 914 384 801 339 2,438; STATEWIDE children 273,106
    assert [_one(jul, "mo:29001", m).value for m in ("persons_children", "persons_disabled", "persons_age_18_59", "persons_age_60plus")] == [914, 384, 801, 339]
    assert _one(jul, STATE_UNIT_ID, "persons_children").value == 273106


def test_may_2026_records_center_file(may):
    # Read by eye from the fixture PDF's text (Records Center FSD_MMR_May_2026.pdf), Table 9.
    # STATEWIDE 300,721 614,331 $120,900,852; ADAIR 1,092 2,145 $391,739; NOT AVAILABLE 184 464 $97,069
    assert {r.month for r in may} == {"2026-05"}
    assert _one(may, STATE_UNIT_ID, "households").value == 300721
    assert _one(may, STATE_UNIT_ID, "persons").value == 614331
    assert _one(may, STATE_UNIT_ID, "benefits_usd").value == 120900852
    assert _one(may, "mo:29001", "households").value == 1092
    assert _one(may, "mo:29001", "benefits_usd").value == 391739
    assert _one(may, NOT_AVAILABLE_UNIT_ID, "households").value == 184
    assert _one(may, NOT_AVAILABLE_UNIT_ID, "benefits_usd").value == 97069
    # WRIGHT 1,379 3,017 $535,746, the last county row on page 25
    assert _one(may, "mo:29229", "persons").value == 3017


def test_adults_are_persons_less_children(jul, may):
    # Read by eye from the fixture PDFs' Table 10, which prints no adults column.
    # July 2025, ADAIR 914 384 801 339 2,438: 2,438 - 914 = 1,524 = 384 + 801 + 339.
    adair = _one(jul, "mo:29001", "persons_adults")
    assert adair.value == 1524 and adair.flags == ("derived",)
    assert _one(jul, "mo:29001", "persons_children").flags == ()
    # STATEWIDE 273,106 84,364 215,326 90,010 662,806: 662,806 - 273,106 = 389,700.
    state = _one(jul, STATE_UNIT_ID, "persons_adults")
    assert state.value == 389700 and state.flags == ("state_total", "derived")
    # May 2026 (PDF page 26), BOONE 5,457 1,996 3,832 1,697 12,982: 12,982 - 5,457 = 7,525.
    assert _one(may, "mo:29019", "persons_adults").value == 7525
    # STATEWIDE 255,838 80,211 189,618 88,664 614,331: 614,331 - 255,838 = 358,493.
    assert _one(may, STATE_UNIT_ID, "persons_adults").value == 358493


def test_units_and_shape(jul, may):
    for rows in (jul, may):
        check_unique(rows)
        assert len({r.source_unit_id for r in rows}) == UNITS
        assert len(rows) == UNITS * MEASURES
        fips = {r.county_fips for r in rows if r.county_fips}
        assert len(fips) == 115 and all(f.startswith("29") for f in fips)
        assert {r.source_unit_id for r in rows if r.county_fips is None} == {STATE_UNIT_ID, NOT_AVAILABLE_UNIT_ID}
    assert _one(jul, "mo:29063", "persons").source_unit_name == "DE KALB"
    assert _one(jul, "mo:29186", "persons").source_unit_name == "STE GENEVIEVE"


def test_state_row_and_rounding(jul, may):
    # Units sum exactly to STATEWIDE for counts; benefits miss by rounding ($130,476,676 against
    # $130,476,675 in July 2025, $120,900,849 against $120,900,852 in May 2026), within a dollar a unit.
    for rows in (jul, may):
        st = [r for r in rows if r.source_unit_id == STATE_UNIT_ID]
        assert len(st) == MEASURES and all(r.flags == ("state_total",) for r in st if r.measure != "persons_adults")
        assert all(r.flags == () for r in rows if r.source_unit_id != STATE_UNIT_ID and r.measure != "persons_adults")
    units = sum(r.value for r in jul if r.measure == "benefits_usd" and r.source_unit_id != STATE_UNIT_ID)
    assert units == 130476676


def test_month_must_agree_with_archive_name():
    with pytest.raises(ParseError, match="archived as 2025-06"):
        _rows(JUL, "2025-06")


def test_pages_must_print_one_month(jul_pages):
    with pytest.raises(ParseError, match="different months"):
        _parse(_edit(jul_pages, 9, "JULY 2025", "JUNE 2025", page_index=1))


def test_moved_column_header_rejected(jul_pages):
    bad = _edit(jul_pages, 9, "HOUSEHOLDS PERSONS ISSUED PER HOUSEHOLD PER PERSON", "PERSONS HOUSEHOLDS ISSUED PER HOUSEHOLD PER PERSON")
    with pytest.raises(ParseError, match="column header changed"):
        _parse(bad)


def test_table_must_be_found_by_heading(jul_pages):
    pages = {n: v for n, v in jul_pages.items() if n != 10}
    with pytest.raises(ParseError, match="no page headed TABLE 10"):
        _parse(pages)
    three = dict(jul_pages)
    three[9] = jul_pages[9] + jul_pages[9][:1]
    with pytest.raises(ParseError, match="on 3 pages"):
        _parse(three)


def test_unknown_county_rejected(jul_pages):
    pages = jul_pages
    for t in (8, 9, 10):
        pages = _edit(pages, t, "ADAIR", "ADAIRX")
    with pytest.raises(ParseError, match="'ADAIRX' is not a Missouri county"):
        _parse(pages)


def test_missing_county_rejected(jul_pages):
    pages = jul_pages
    for t in (8, 9, 10):
        pages = _edit(pages, t, "WORTH", None)
    with pytest.raises(ParseError, match="counties missing \\['29227'\\]"):
        _parse(pages)


def test_tables_must_list_the_same_units(jul_pages):
    with pytest.raises(ParseError, match="units differ"):
        _parse(_edit(jul_pages, 10, "WORTH", None))


def test_malformed_value_rejected(jul_pages):
    with pytest.raises(ParseError, match="page 24 Table 9 row 'ADAIR': not a count value: '1,25l'"):
        _parse(_edit(jul_pages, 9, "ADAIR 1,251", "ADAIR 1,25l"))
    with pytest.raises(ParseError, match="not a dollars value"):
        _parse(_edit(jul_pages, 9, "ADAIR 1,251 2,438 $444,515", "ADAIR 1,251 2,438 444,515"))


def test_a_row_printed_twice_and_a_short_table_7_are_refused(jul_pages):
    with pytest.raises(ParseError, match="Table 9 row 'ADAIR' appears twice"):
        _parse(_edit(jul_pages, 9, "ANDREW", "ADAIR"))
    with pytest.raises(ParseError, match=r"Table 7 rows missing: \['persons'\]"):
        _parse(_edit(jul_pages, 7, "PERSONS RECEIVING", None))


def test_table10_row_must_add_up(jul_pages):
    # ADAIR 914 384 801 339 2,438: a total that is not the sum of its categories is a misread.
    with pytest.raises(ParseError, match="'ADAIR' Table 10 categories do not sum to its TOTAL PERSONS 2439"):
        _parse(_edit(jul_pages, 10, "ADAIR 914 384 801 339 2,438", "ADAIR 914 384 801 339 2,439"))


def test_table10_total_unlike_table9_persons_is_flagged(jul_pages):
    # As Phelps in April 2025 (Table 10 4,755, Table 9 4,754): one more child in Table 10.
    rows = _parse(_edit(jul_pages, 10, "ADAIR 914 384 801 339 2,438", "ADAIR 915 384 801 339 2,439"))
    for m in ("persons_children", "persons_disabled", "persons_age_18_59", "persons_age_60plus"):
        assert _one(rows, "mo:29001", m).flags == ("component_mismatch",)
    assert _one(rows, "mo:29001", "persons_children").value == 915
    assert _one(rows, "mo:29001", "persons").value == 2438 and _one(rows, "mo:29001", "persons").flags == ()
    # The counties' children now sum to one more than STATEWIDE's 273,106.
    assert _one(rows, STATE_UNIT_ID, "persons_children").flags == ("state_total", "component_mismatch")
    # Adults are Table 9's 2,438 less 915 children, one fewer than 384 + 801 + 339: flagged with the categories.
    adults = _one(rows, "mo:29001", "persons_adults")
    assert adults.value == 1523 and adults.flags == ("component_mismatch", "derived")


def test_statewide_issuance_print_forms(jul_pages):
    # STATEWIDE's issuance is printed without `$` (August to October 2023) or with `.00`
    # (January and February 2024); both are whole dollars. Real cents are refused.
    for printed in ("130,476,675", "$130,476,675.00"):
        rows = _parse(_edit(jul_pages, 9, "STATEWIDE 326,153 662,806 $130,476,675", f"STATEWIDE 326,153 662,806 {printed}"))
        assert _one(rows, STATE_UNIT_ID, "benefits_usd").value == 130476675
    with pytest.raises(ParseError, match="not a whole dollars value"):
        _parse(_edit(jul_pages, 9, "STATEWIDE 326,153 662,806 $130,476,675", "STATEWIDE 326,153 662,806 $130,476,675.37"))
    # A county row keeps the strict form.
    with pytest.raises(ParseError, match="not a dollars value"):
        _parse(_edit(jul_pages, 9, "ADAIR 1,251 2,438 $444,515", "ADAIR 1,251 2,438 $444,515.00"))


def test_statewide_must_agree_with_table7(jul_pages):
    with pytest.raises(ParseError, match="disagrees with Table 7"):
        _parse(_edit(jul_pages, 7, "HOUSEHOLDS RECEIVING 326,153", "HOUSEHOLDS RECEIVING 326,154"))
    # Issuance may differ by a dollar a unit (116 units; September 2023 differs by $2), not more.
    _parse(_edit(jul_pages, 7, "TOTAL BENEFITS ISSUED $130,476,675.00", "TOTAL BENEFITS ISSUED $130,476,791.00"))
    with pytest.raises(ParseError, match="benefits_usd 130476675 disagrees with Table 7"):
        _parse(_edit(jul_pages, 7, "TOTAL BENEFITS ISSUED $130,476,675.00", "TOTAL BENEFITS ISSUED $130,476,792.00"))
    with pytest.raises(ParseError, match="first column is not JUL-2025"):
        _parse(_edit(jul_pages, 7, "Jul-2025 Jun-2025", "Jun-2025 Jun-2025"))


def test_component_mismatch(jul_pages):
    # STATEWIDE households one higher in both Table 9 and Table 7: the counties no longer sum to it.
    pages = _edit(jul_pages, 9, "STATEWIDE 326,153", "STATEWIDE 326,154")
    pages = _edit(pages, 7, "HOUSEHOLDS RECEIVING 326,153", "HOUSEHOLDS RECEIVING 326,154")
    rows = _parse(pages)
    assert _one(rows, STATE_UNIT_ID, "households").flags == ("state_total", "component_mismatch")
    assert _one(rows, STATE_UNIT_ID, "persons").flags == ("state_total",)
    # Benefits: the units sum to $130,476,676; 116 units allow $116 of rounding either way.
    def benefits(statewide):
        p = _edit(jul_pages, 9, "STATEWIDE 326,153 662,806 $130,476,675", f"STATEWIDE 326,153 662,806 ${statewide:,}")
        p = _edit(p, 7, "TOTAL BENEFITS ISSUED $130,476,675.00", f"TOTAL BENEFITS ISSUED ${statewide:,}.00")
        return _one(_parse(p), STATE_UNIT_ID, "benefits_usd").flags
    assert benefits(130476676 + 116) == ("state_total",)
    assert benefits(130476676 + 117) == ("state_total", "component_mismatch")


def test_crosswalk():
    lookup = county_lookup(COUNTIES)
    assert len(lookup) == 115
    assert county_for("ST LOUIS CITY", lookup).county_fips == "29510"
    assert county_for("ST LOUIS COUNTY", lookup).county_fips == "29189"
    assert county_for("STE GENEVIEVE", lookup).county_fips == "29186"
    assert county_for("ST CHARLES", lookup).county_fips == "29183"
    assert county_for("MCDONALD", lookup).county_fips == "29119"
    assert county_for("DE KALB", lookup).county_fips == "29063"
    with pytest.raises(CrosswalkError):
        county_for("ST LOUIS", lookup)  # city or county: refused


def test_file_names_and_slugs():
    assert month_from_file_name("https://dss.mo.gov/sites/mydss/files/media/pdf/2026/01/0725-family-support-mohealthnet-report.pdf") == "2025-07"
    assert month_from_file_name("https://dss.mo.gov/sites/mydss/files/media/pdf/2026/02/fsd-mohealthnet-report-0923.pdf") == "2023-09"
    with pytest.raises(RuntimeError, match="neither known form"):
        month_from_file_name("https://dss.mo.gov/sites/mydss/files/media/pdf/2026/02/fsd-report-0923.pdf")
    xml = (
        "<loc>https://dss.mo.gov/family-support-division-mo-healthnet-management-report-december-2022</loc>"
        "<loc>https://dss.mo.gov/family-support-division-mo-healthnet-management-report-january-2024-0</loc>"
        "<loc>https://dss.mo.gov/family-support-division-mo-healthnet-management-report-july-2025</loc>"
    )
    slugs = slugs_from_sitemap(xml)
    assert slugs == {
        "family-support-division-mo-healthnet-management-report-january-2024-0": "2024-01",
        "family-support-division-mo-healthnet-management-report-july-2025": "2025-07",
    }
    # March 2024's file is served from the january-2024-0 page: allowed because it is listed.
    slug = "family-support-division-mo-healthnet-management-report-january-2024-0"
    assert slug in MISLABELLED_SLUGS
    assert dss_report(slug, "2024-01", "https://dss.mo.gov/sites/mydss/files/media/pdf/2026/02/0324-family-support-mohealthnet-report.pdf").month == "2024-03"
    # Any other page whose file is for another month stops the fetch.
    with pytest.raises(RuntimeError, match="serves the 2025-06 file"):
        dss_report("family-support-division-mo-healthnet-management-report-july-2025", "2025-07",
                   "https://dss.mo.gov/sites/mydss/files/media/pdf/2026/01/0625-family-support-mohealthnet-report.pdf")
    page = '<iframe data-src="https://dss.mo.gov/sites/mydss/files/media/pdf/2026/01/0725-family-support-mohealthnet-report.pdf" title="x">'
    assert file_from_page(page, "s").endswith("/0725-family-support-mohealthnet-report.pdf")
    with pytest.raises(RuntimeError, match="names 0 report files"):
        file_from_page("<html></html>", "s")
    assert archive_filename("2025-07", "0725-family-support-mohealthnet-report.pdf") == "2025-07_0725-family-support-mohealthnet-report.pdf"


def test_a_file_name_with_no_such_month_is_refused():
    for name in ("1325-family-support-mohealthnet-report.pdf", "fsd-mohealthnet-report-0023.pdf"):
        with pytest.raises(RuntimeError, match="has no month"):
            month_from_file_name(f"https://dss.mo.gov/sites/mydss/files/media/pdf/2026/02/{name}")


def test_records_center_pages():
    page = ('<div class="business_name STEEL"> <h2>FSD MMR May 2026</h2> <div class="social_icons">'
            '<a href="DownloadFile.aspx?sSessionID=&amp;aid=25208&amp;fid=220225">FSD_MMR_May_2026.pdf</a>')
    title, files = record_from_page(page)
    assert title == "FSD MMR May 2026" and files == [("25208", "220225")]
    assert download_url(*files[0]) == "https://dssmo.govqa.us/WEBAPP/_rs/DownloadFile.aspx?sSessionID=&aid=25208&fid=220225"
    assert record_from_page("<html>no record</html>") == (None, [])
    assert month_from_title("FSD MMR May 2026") == "2026-05"
    assert month_from_title("FSD MMR 2025") is None
    assert month_from_title("CD MMR May 2026") is None


def test_every_month_needs_a_report():
    assert check_months({"2023-01", "2023-02", "2023-03"}) == []
    assert check_months({"2023-01", "2023-03"}) == ["2023-02"]
    assert check_months({"2023-02", "2024-01"})[0] == "2023-01" and "2023-12" in check_months({"2023-02", "2024-01"})


def test_parse_prefers_the_dss_copy():
    dss = SimpleNamespace(url="https://dss.mo.gov/sites/mydss/files/media/pdf/2026/03/0226-family-support-mohealthnet-report.pdf",
                          path="data/raw/mo/d/2026-02_0226-family-support-mohealthnet-report.pdf")
    rec = SimpleNamespace(url="https://dssmo.govqa.us/WEBAPP/_rs/DownloadFile.aspx?sSessionID=&aid=23345&fid=201625",
                          path="data/raw/mo/d/2026-02_February_2026__1_.pdf")
    may = SimpleNamespace(url="https://dssmo.govqa.us/WEBAPP/_rs/DownloadFile.aspx?sSessionID=&aid=25208&fid=220225",
                          path="data/raw/mo/d/2026-05_FSD_MMR_May_2026.pdf")
    assert choose_files([rec, dss, may]) == {"2026-02": dss, "2026-05": may}
    assert choose_files([dss, rec]) == {"2026-02": dss}
    with pytest.raises(ValueError, match="two files for 2026-02 from one route"):
        choose_files([rec, SimpleNamespace(url=rec.url + "0", path=rec.path)])
