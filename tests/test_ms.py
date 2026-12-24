import json
from pathlib import Path

import pytest

from snap_panel.crosswalk.ms import CrosswalkError, county_for, county_lookup, county_name
from snap_panel.fetch.ms import archive_filename, discover_reports, title_month
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ms import STATE_UNIT_ID, extract_pages, parse_pages, parse_pdf

FIX = Path(__file__).parent / "fixtures"
JUL25 = FIX / "ms" / "2025-07_Jul25_D20250802_SNAP_CASE_LOAD_FS300A.pdf"
AUG26 = FIX / "ms" / "2026-08_Aug26_SNAP_CASE_LOAD_FS300A.pdf"
API = FIX / "ms" / "documents.json"
COUNTIES = FIX / "census" / "national_county2020_ms.txt"


def _parse(data: bytes, **kw):
    return parse_pdf(data, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


def _parse_pages(pages, **kw):
    return parse_pages(pages, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, **kw)


def _edited(path: Path, old: str, new: str) -> list[list[str]]:
    """The fixture's text with the first line containing `old` changed to `new` in that line."""
    pages = extract_pages(path.read_bytes())
    for page in pages:
        for i, line in enumerate(page):
            if old in line:
                page[i] = line.replace(old, new, 1)
                return pages
    raise AssertionError(f"{old!r} not on any page")


@pytest.fixture(scope="module")
def rows():
    meta = json.loads(JUL25.with_suffix(".json").read_text())
    return parse_pdf(JUL25.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES, expected_month="2025-07")


@pytest.fixture(scope="module")
def rows_aug26():
    return _parse(AUG26.read_bytes(), expected_month="2026-08")


def _one(rows, unit, measure, month="2025-07"):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_known_cells(rows):
    # Read by eye from the rendered fixture PDF (JULY 2025). Page 1: Adams (code 10) CASES 2,228,
    # INDIVIDUALS 4,104, ISSUANCES 693,975.00.
    assert _one(rows, "ms:10", "households").value == 2228
    assert _one(rows, "ms:10", "persons").value == 4104
    assert _one(rows, "ms:10", "benefits_usd").value == 693975
    # Page 1: Hinds (250) INDIVIDUALS 34,189, ISSUANCES 6,639,650.00.
    assert _one(rows, "ms:250", "persons").value == 34189
    assert _one(rows, "ms:250", "benefits_usd").value == 6639650
    # Page 1: Marion (460), the last row on the page, CASES 1,277.
    assert _one(rows, "ms:460", "households").value == 1277
    # Page 2: Marshall (470), the first row, INDIVIDUALS 3,709.
    assert _one(rows, "ms:470", "persons").value == 3709
    # Page 2: Yazoo (820), the last county, ISSUANCES 967,779.00.
    assert _one(rows, "ms:820", "benefits_usd").value == 967779
    # Page 2: SO STATE OFFICE 176,952  356,054  64,115,604.00.
    assert _one(rows, STATE_UNIT_ID, "households").value == 176952
    assert _one(rows, STATE_UNIT_ID, "persons").value == 356054
    assert _one(rows, STATE_UNIT_ID, "benefits_usd").value == 64115604


def test_month_and_units(rows):
    assert {r.month for r in rows} == {"2025-07"}
    assert len({r.source_unit_id for r in rows}) == 83
    counties = {r.county_fips for r in rows if r.source_unit_id != STATE_UNIT_ID}
    assert len(counties) == 82 and all(c.startswith("28") and len(c) == 5 for c in counties)
    assert len(rows) == 83 * 3
    check_unique(rows)


def test_combined_offices_are_one_county(rows):
    # Page 1: "60 EAST AND WEST BOLIVAR DHS 60+830" CASES 3,578; "90 EAST AND WEST CHICKASAW DHS 90+840" CASES 1,020.
    bolivar = _one(rows, "ms:60", "households")
    assert bolivar.value == 3578 and bolivar.county_fips == "28011"
    chickasaw = _one(rows, "ms:90", "households")
    assert chickasaw.value == 1020 and chickasaw.county_fips == "28017"
    # Sub-office codes after the name do not change the county: Hinds 250+251+252, Sunflower 670+671.
    assert _one(rows, "ms:250", "persons").county_fips == "28049"
    assert _one(rows, "ms:670", "persons").county_fips == "28133"
    # The report's own spelling is kept as the unit name, including the misspelt Itawamba (page 1, code 290).
    assert _one(rows, "ms:290", "persons").county_fips == "28057"
    assert _one(rows, "ms:290", "persons").source_unit_name == "ITAWAMBA COUNTY DHS"
    # DeSoto and Jefferson Davis, whose Census names differ in case or run to two words.
    assert _one(rows, "ms:170", "households").county_fips == "28033"
    assert _one(rows, "ms:330", "households").county_fips == "28065"


def test_state_office_is_the_total(rows):
    st = [r for r in rows if r.source_unit_id == STATE_UNIT_ID]
    assert len(st) == 3
    assert all(r.county_fips is None and r.source_unit_name == "SO STATE OFFICE" and r.state_fips == "28" for r in st)
    # The 82 county rows sum to the printed total, so no component_mismatch.
    assert all(r.flags == ("state_total",) for r in st)
    assert sum(r.value for r in rows if r.measure == "persons" and r.source_unit_id != STATE_UNIT_ID) == 356054
    assert all(r.flags == () for r in rows if r.source_unit_id != STATE_UNIT_ID)


def test_latest_month_from_the_other_producer(rows_aug26):
    # AUGUST 2026, page 1: Adams CASES 1,968, ISSUANCES 605,400.00; page 2: SO STATE OFFICE 156,389 310,776 56,141,413.00.
    assert _one(rows_aug26, "ms:10", "households", "2026-08").value == 1968
    assert _one(rows_aug26, "ms:10", "benefits_usd", "2026-08").value == 605400
    assert _one(rows_aug26, STATE_UNIT_ID, "persons", "2026-08").value == 310776
    assert _one(rows_aug26, STATE_UNIT_ID, "benefits_usd", "2026-08").value == 56141413
    assert len({r.source_unit_id for r in rows_aug26}) == 83


def test_month_must_agree_with_label():
    with pytest.raises(ParseError, match="labeled 2025-06"):
        _parse(JUL25.read_bytes(), expected_month="2025-06")


def test_title_must_agree_across_pages():
    pages = extract_pages(JUL25.read_bytes())
    pages[1][pages[1].index("JULY 2025")] = "JUNE 2025"
    with pytest.raises(ParseError, match="page 2: title says 2025-06 but page 1 said 2025-07"):
        _parse_pages(pages)


def test_a_report_of_another_length_rejected():
    # The report is two pages in every month on file; a page that prints again would count its offices twice.
    pages = extract_pages(JUL25.read_bytes())
    for wrong in (pages[:1], [pages[0], *pages]):
        with pytest.raises(ParseError, match=f"expected 2 pages, found {len(wrong)}"):
            _parse_pages(wrong)


def test_moved_column_header_rejected():
    pages = _edited(JUL25, "COUNTY CASES INDIVIDUALS ISSUANCES", "COUNTY INDIVIDUALS CASES ISSUANCES")
    with pytest.raises(ParseError, match="page 1: column header changed"):
        _parse_pages(pages)


def test_non_integer_count_rejected():
    pages = _edited(JUL25, "693,975.00", "693,97S.00")  # Adams ISSUANCES
    with pytest.raises(ParseError, match="page 1: unreadable row"):
        _parse_pages(pages)


def test_unknown_office_rejected():
    pages = _edited(JUL25, "ADAMS COUNTY DHS", "ADAMX COUNTY DHS")
    with pytest.raises(ParseError, match="not a Mississippi county"):
        _parse_pages(pages)


def test_missing_county_row_rejected():
    pages = extract_pages(JUL25.read_bytes())
    pages[0] = [l for l in pages[0] if "ALCORN" not in l]
    with pytest.raises(ParseError, match="81 county offices, expected 82"):
        _parse_pages(pages)


def test_duplicate_county_rejected():
    # Swap Alcorn's label for a second Adams: 82 rows, one county twice.
    pages = _edited(JUL25, "ALCORN COUNTY DHS", "ADAMS COUNTY DHS")
    with pytest.raises(ParseError, match="appears twice"):
        _parse_pages(pages)


def test_state_total_that_disagrees_is_flagged():
    pages = _edited(JUL25, "356,054", "356,055")
    st = {r.measure: r for r in _parse_pages(pages) if r.source_unit_id == STATE_UNIT_ID}
    assert st["persons"].flags == ("state_total", "component_mismatch")
    assert st["households"].flags == ("state_total",)


def test_rows_after_the_state_office_rejected():
    pages = extract_pages(JUL25.read_bytes())
    pages[1].append("830 EXTRA COUNTY DHS 1 1 1.00")
    with pytest.raises(ParseError, match="line after the state office row"):
        _parse_pages(pages)


def test_county_label_parsing():
    assert county_name("EAST AND WEST BOLIVAR DHS 60+830") == "BOLIVAR"
    assert county_name("HINDS COUNTY DHS 250+251+252") == "HINDS"
    assert county_name("JEFFERSON DAVIS COUNTY DHS") == "JEFFERSON DAVIS"
    with pytest.raises(CrosswalkError):
        county_name("STATE OFFICE")
    assert county_for("PEARL RIVER COUNTY DHS", county_lookup(COUNTIES)).county_fips == "28109"


def test_title_month_as_typed_on_the_site():
    assert title_month("Jul 25") == "2025-07"
    assert title_month("Sept 25") == "2025-09"
    assert title_month("MAR 26 – SNAP Caseload") == "2026-03"
    assert title_month("Aug 26 SNAP Caseload Report") == "2026-08"
    with pytest.raises(RuntimeError):
        title_month("SNAP Caseload Report")


def test_discover_reports_from_archived_api_listing():
    reports = discover_reports(API.read_text(encoding="utf-8"))
    assert list(reports)[0] == "2024-12" and list(reports)[-1] == "2026-08"
    assert len(reports) == 21
    # "Sept 25" (slug sept-25-snap-caseload) is September; its file is Sep25_...
    assert reports["2025-09"] == "https://www.mdhs.ms.gov/wp-content/uploads/2026/07/Sep25_D20251002_SNAP_CASE_LOAD_FS300A.pdf"
    # The July 2026 file has no month prefix, and Aug 26's title has no dash.
    assert reports["2026-07"].endswith("/D20260802_SNAP_CASE_LOAD_FS300A.pdf")
    assert reports["2026-08"] == "https://www.mdhs.ms.gov/wp-content/uploads/2026/10/Aug26_SNAP_CASE_LOAD_FS300A.pdf"
    assert archive_filename("2025-07", reports["2025-07"]) == "2025-07_Jul25_D20250802_SNAP_CASE_LOAD_FS300A.pdf"
    assert discover_reports(API.read_text(encoding="utf-8"), first_month="2026-08") == {"2026-08": reports["2026-08"]}


def test_a_listed_document_with_no_pdf_is_refused():
    docs = json.loads(API.read_text(encoding="utf-8"))
    (march,) = [d for d in docs if d["slug"] == "mar-26-snap-caseload"]
    march["acf"]["revisions"] = [{**r, "document": False} for r in march["acf"]["revisions"]]  # what the API holds where no file is set
    with pytest.raises(RuntimeError, match="'mar-26-snap-caseload' has no PDF"):
        discover_reports(json.dumps(docs))
