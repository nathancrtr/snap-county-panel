import copy
import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.crosswalk.mi import CrosswalkError, build_mi_crosswalk
from snap_panel.fetch.archive import read_log
from snap_panel.fetch.mi import (
    archive_filename,
    check_search_json,
    discover_reports,
    fetch_mi,
    search_properties,
    search_url,
)
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.mi import STATE_UNIT_ID, find_table_pages, parse_pdf, parse_table, read_table_pages, to_dollars

FIX = Path(__file__).parent / "fixtures"
JUL25 = FIX / "mi" / "2025-07_2025_07_GreenBook.pdf"
AUG26 = FIX / "mi" / "2026-08_2026_08_GreenBook.pdf"
INDEX = FIX / "mi" / "index.html"
SEARCH = FIX / "mi" / "search.json"
COUNTIES = FIX / "census" / "national_county2020_mi.txt"
SC_PDF = FIX / "sc" / "2025-11_november-2025-snap-tab13.pdf"

GREEN_BOOK = "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/Green-Book/"


def _rows(path: Path, month: str):
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_pdf(path, vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES, expected_month=month)


@pytest.fixture(scope="module")
def jul25():
    return _rows(JUL25, "2025-07")


@pytest.fixture(scope="module")
def aug26():
    return _rows(AUG26, "2026-08")


@pytest.fixture(scope="module")
def pages():
    """July 2025's Table 24 pages as line text, for the guard tests to edit."""
    return read_table_pages(JUL25)


def _parse(pages, **kw):
    return parse_table(pages, vintage="x", raw_sha256="x", file="fixture.pdf", county_codes_path=COUNTIES, **kw)


def _edit(pages, page: int, old: str, new: str):
    """A copy of `pages` with `old` replaced by `new` in the one line of page index `page` that contains it."""
    out = copy.deepcopy(pages)
    lines = out[page][1]
    hits = [i for i, line in enumerate(lines) if old in line]
    assert len(hits) == 1, (old, hits)
    lines[hits[0]] = lines[hits[0]].replace(old, new)
    return out


def _one(rows, unit, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_known_cells_july_2025(jul25):
    # Read by eye from the fixture's Table 24 (pages 77 to 79), not from the parser.
    st = {m: _one(jul25, STATE_UNIT_ID, m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")}
    # Entire State 750,767 1,401,257 858,515 542,742 $256,457,428.28
    assert st == {"households": 750767, "persons": 1401257, "persons_adults": 858515, "persons_children": 542742, "benefits_usd": 256457428}
    # Alcona 806 1,422 1,011 411 $227,143.00, the first county row.
    assert [_one(jul25, "mi:26001", m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [806, 1422, 1011, 411, 227143]
    # Oakland's payment carries real cents: $17,449,547.28.
    assert _one(jul25, "mi:26125", "benefits_usd").value == 17449547
    assert _one(jul25, "mi:26125", "persons").value == 92046
    # Wayne 222,613 425,213, Detroit included.
    assert _one(jul25, "mi:26163", "households").value == 222613
    assert _one(jul25, "mi:26163", "persons").value == 425213
    # Keweenaw, the smallest county: 125 204 148 56 $31,034.00.
    assert _one(jul25, "mi:26083", "persons_children").value == 56
    assert _one(jul25, "mi:26083", "benefits_usd").value == 31034
    # The last row of page 1 (Gratiot 2,893 cases) and the first of page 2 (Hillsdale 5,604 recipients).
    assert _one(jul25, "mi:26057", "households").value == 2893
    assert _one(jul25, "mi:26059", "persons").value == 5604
    # St. Clair 12,315 cases; St. Joseph 7,588 recipients (names keep the period).
    assert _one(jul25, "mi:26147", "households").value == 12315
    assert _one(jul25, "mi:26149", "persons").value == 7588
    # x-Unassigned 478 903 515 388 $213,734.00.
    assert [_one(jul25, "mi:unassigned", m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [478, 903, 515, 388, 213734]


def test_known_cells_august_2026(aug26):
    # Entire State 665,251 1,241,344 749,638 491,706 $214,499,844.28
    assert _one(aug26, STATE_UNIT_ID, "households").value == 665251
    assert _one(aug26, STATE_UNIT_ID, "persons").value == 1241344
    assert _one(aug26, STATE_UNIT_ID, "persons_adults").value == 749638
    assert _one(aug26, STATE_UNIT_ID, "benefits_usd").value == 214499844
    # Kalamazoo $5,211,188.40 rounds down; Macomb $17,090,677.88 rounds up.
    assert _one(aug26, "mi:26077", "benefits_usd").value == 5211188
    assert _one(aug26, "mi:26099", "benefits_usd").value == 17090678
    # Wayne 203,660 388,151; Keweenaw 101 166 120 46 $21,919.00; x-Unassigned 400 694 421 273 $161,930.00.
    assert _one(aug26, "mi:26163", "households").value == 203660
    assert _one(aug26, "mi:26163", "persons").value == 388151
    assert [_one(aug26, "mi:26083", m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [101, 166, 120, 46, 21919]
    assert [_one(aug26, "mi:unassigned", m).value for m in ("households", "persons", "persons_adults", "persons_children", "benefits_usd")] == [400, 694, 421, 273, 161930]
    assert {r.month for r in aug26} == {"2026-08"}


def test_month_and_units(jul25):
    assert {r.month for r in jul25} == {"2025-07"}
    units = {r.source_unit_id for r in jul25}
    assert len(units) == 85  # 83 counties, x-Unassigned, Entire State
    counties = {r.county_fips for r in jul25 if r.county_fips is not None}
    assert len(counties) == 83 and all(c.startswith("26") and len(c) == 5 for c in counties)
    assert len(jul25) == 85 * 5
    check_unique(jul25)


def test_unassigned_and_state_have_no_county(jul25):
    un = [r for r in jul25 if r.source_unit_id == "mi:unassigned"]
    assert len(un) == 5 and all(r.county_fips is None and r.source_unit_name == "x-Unassigned" and r.flags == () for r in un)
    st = [r for r in jul25 if r.source_unit_id == STATE_UNIT_ID]
    assert len(st) == 5 and all(r.county_fips is None and r.source_unit_name == "Entire State" and r.flags == ("state_total",) for r in st)
    # Every county and Unassigned carry no flags; the units sum to Entire State.
    assert all(r.flags == () for r in jul25 if r.source_unit_id != STATE_UNIT_ID)
    assert sum(r.value for r in jul25 if r.measure == "persons" and r.source_unit_id != STATE_UNIT_ID) == 1401257


def test_county_names_and_fips(jul25):
    assert _one(jul25, "mi:26147", "persons").source_unit_name == "St. Clair"
    assert _one(jul25, "mi:26119", "persons").source_unit_name == "Montmorency"
    assert _one(jul25, "mi:26165", "persons").county_fips == "26165"


def test_to_dollars_rounds_half_up():
    assert [to_dollars(c) for c in (1744954728, 521118840, 1709067788, 50, 149, 150, 250)] == [17449547, 5211188, 17090678, 1, 1, 2, 3]


def test_table_found_by_heading():
    assert find_table_pages(JUL25) == [76, 77, 78]
    with pytest.raises(ParseError, match="no page starts with"):
        find_table_pages(SC_PDF.read_bytes(), name="sc.pdf")


def test_table_on_two_pages_rejected(pages):
    with pytest.raises(ParseError, match="on 2 pages"):
        _parse(pages[:2])


def test_heading_changed_rejected(pages):
    with pytest.raises(ParseError, match="first line"):
        _parse(_edit(pages, 1, "Recipients and Payments*", "Recipients and Payment*"))


def test_month_must_agree_with_label(pages):
    with pytest.raises(ParseError, match="labeled 2025-08"):
        _parse(pages, expected_month="2025-08")


def test_month_must_agree_across_pages(pages):
    with pytest.raises(ParseError, match="page 79: month 2025-06"):
        _parse(_edit(pages, 2, "July 2025", "June 2025"))


def test_header_changed_rejected(pages):
    with pytest.raises(ParseError, match="header line 4"):
        _parse(_edit(pages, 0, "Adult Recipients Child", "Adults Child"))


def test_page_label_must_count(pages):
    with pytest.raises(ParseError, match="page label"):
        _parse(_edit(pages, 1, "Page 2 of 3", "Page 2 of 4"))


def test_footnote_changed_rejected(pages):
    with pytest.raises(ParseError, match="footnotes changed"):
        _parse(_edit(pages, 0, "eligible to receive benefits", "eligible to receive SNAP benefits"))


def test_unreadable_row_rejected(pages):
    # A count that is not comma-grouped, so the line is not a row at all.
    with pytest.raises(ParseError, match="page 77: not a Table 24 row: 'Alcona 806 1422"):
        _parse(_edit(pages, 0, "Alcona 806 1,422", "Alcona 806 1422"))


def test_adults_plus_children_must_equal_recipients(pages):
    with pytest.raises(ParseError, match="Alcona: adults 1012 plus children 411 is not recipients 1422"):
        _parse(_edit(pages, 0, "Alcona 806 1,422 1,011 411", "Alcona 806 1,422 1,012 411"))


def test_unknown_county_rejected(pages):
    with pytest.raises(ParseError, match="'Alconna' is not a Michigan county"):
        _parse(_edit(pages, 0, "Alcona 806", "Alconna 806"))


def test_duplicate_county_rejected(pages):
    with pytest.raises(ParseError, match="'Alger' appears twice"):
        _parse(_edit(pages, 0, "Alcona 806", "Alger 806"))


def test_missing_county_rejected(pages):
    out = copy.deepcopy(pages)
    out[0] = (out[0][0], [line for line in out[0][1] if not line.startswith("Alcona ")])
    with pytest.raises(ParseError, match=r"no row for \['Alcona'\]"):
        _parse(out)


def test_state_rows_must_agree(pages):
    with pytest.raises(ParseError, match="two 'Entire State' rows differ"):
        _parse(_edit(pages, 2, "Entire State 750,767", "Entire State 750,768"))


def test_state_total_that_disagrees_is_flagged(pages):
    # Raise x-Unassigned's cases by one (and its recipients with them, adults plus children kept equal):
    # the units no longer sum to Entire State on cases, recipients or adults.
    rows = _parse(_edit(pages, 2, "x-Unassigned 478 903 515 388", "x-Unassigned 479 904 516 388"))
    flagged = {r.measure for r in rows if "component_mismatch" in r.flags}
    assert flagged == {"households", "persons", "persons_adults"}
    assert all(r.source_unit_id == STATE_UNIT_ID for r in rows if "component_mismatch" in r.flags)


def test_dollar_mismatch_has_a_dollar_per_unit(pages):
    # 84 units: a unit payment off by $84 is within tolerance, by $85 is not.
    within = _parse(_edit(pages, 2, "x-Unassigned 478 903 515 388 $213,734.00", "x-Unassigned 478 903 515 388 $213,818.00"))
    assert _one(within, STATE_UNIT_ID, "benefits_usd").flags == ("state_total",)
    beyond = _parse(_edit(pages, 2, "x-Unassigned 478 903 515 388 $213,734.00", "x-Unassigned 478 903 515 388 $213,819.00"))
    assert _one(beyond, STATE_UNIT_ID, "benefits_usd").flags == ("state_total", "component_mismatch")


def test_crosswalk_needs_83_counties(tmp_path):
    units = build_mi_crosswalk(COUNTIES)
    assert len(units) == 84 and units["x-Unassigned"].county_fips is None and units["St. Joseph"].county_fips == "26149"
    short = tmp_path / "short.txt"
    short.write_text("".join(COUNTIES.read_text().splitlines(keepends=True)[:-1]))
    with pytest.raises(CrosswalkError, match="82 Michigan counties"):
        build_mi_crosswalk(short)


def test_search_query_from_archived_index():
    props = search_properties(INDEX.read_text(encoding="utf-8"))
    # The search box also has an itemid, but empty s and v; the results component is the one read.
    assert props["s"] == "{F2CA37AF-1ADC-44D0-B55E-1A8243310212}"
    assert props["v"] == "{D8BDC133-B860-4833-A113-B369AE72ACA0}"
    assert props["itemid"] == "{69AC9A07-0C39-4689-A6D7-A612480B552B}"
    assert search_url(props) == json.loads((FIX / "mi" / "search.sidecar.json").read_text())["url"]
    with pytest.raises(RuntimeError, match="0 search-results components"):
        search_properties(INDEX.read_text(encoding="utf-8").replace("autoFireSearch", "autoFire"))


def test_discover_reports_from_archived_search():
    reports = discover_reports(SEARCH.read_text(encoding="utf-8"))
    assert list(reports)[0] == "2023-01" and list(reports)[-1] == "2026-08" and len(reports) == 44
    assert reports["2025-07"] == GREEN_BOOK + "2025_07_GreenBook.pdf?rev=a46b65f2e5c2472daf1d5ef7e5b38e7f"
    # November and December 2025 were posted together, December listed first.
    assert reports["2025-11"].startswith(GREEN_BOOK + "2025_11_GreenBook.pdf")
    assert archive_filename("2025-07", reports["2025-07"]) == "2025-07_2025_07_GreenBook.pdf"
    # Results before the window keep their odd titles (slugs, "Tables for ..."), and are ignored.
    assert list(discover_reports(SEARCH.read_text(encoding="utf-8"), first_month="2022-08"))[0] == "2022-08"


def test_discover_refuses_a_missing_month():
    doc = json.loads(SEARCH.read_text(encoding="utf-8"))
    doc["Results"] = [r for r in doc["Results"] if not r["Path"].endswith("March 2024")]
    with pytest.raises(RuntimeError, match=r"no Green Book for \['2024-03'\]"):
        discover_reports(json.dumps(doc))


def test_discover_refuses_an_odd_title_in_the_window():
    text = SEARCH.read_text(encoding="utf-8").replace("Green Book - DHS-Pub-67 June 2024\\r\\n", "Green Book DHS-Pub-67 June 2024\\r\\n", 1)
    with pytest.raises(RuntimeError, match="title is not"):
        discover_reports(text)


def test_search_json_must_hold_every_result():
    doc = json.loads(SEARCH.read_text(encoding="utf-8"))
    check_search_json(json.dumps(doc).encode())
    doc["Results"] = doc["Results"][:200]
    with pytest.raises(RefusedBytes, match="reports 260 results but returns 200"):
        check_search_json(json.dumps(doc).encode())
    with pytest.raises(RefusedBytes, match="SXA search JSON"):
        check_search_json(b"<html>Access Denied</html>")


def test_fetch_reads_the_query_from_the_archived_page(tmp_path):
    """fetch_mi end to end on a mock site: the index, the search JSON its GUIDs name, then each PDF."""
    doc = json.loads(SEARCH.read_text(encoding="utf-8"))
    doc["Results"] = [r for r in doc["Results"] if r["Path"].endswith(("July 2026", "August 2026"))]
    doc["Count"] = len(doc["Results"])
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        seen.append(url)
        if "github" in request.headers["user-agent"]:
            return httpx.Response(403, text="Access Denied")  # Akamai's agent filter
        if url.endswith("/green-book"):
            return httpx.Response(200, content=INDEX.read_bytes())
        if "/sxa/search/results/" in url:
            assert "s=%7BF2CA37AF" in url or "s={F2CA37AF" in url
            return httpx.Response(200, json=doc)
        if url.startswith(GREEN_BOOK):
            return httpx.Response(200, content=b"%PDF-1.7\n" + url.encode())
        return httpx.Response(404)

    raw = tmp_path / "data" / "raw"
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        recs = fetch_mi(raw_dir=raw, client=client, pause=0, first_month="2026-07", log=lambda msg: None, fetch_date=dt.date(2026, 10, 13))
    assert [Path(r.path).name for r in recs] == ["index.html", "search.json", "2026-07_2026_07_GreenBook.pdf", "2026-08_2026_08_GreenBook.pdf"]
    assert all(r.status == 200 and r.user_agent.startswith("Mozilla/") for r in recs)
    assert len(read_log(raw / "fetch_log.jsonl")) == 4


def test_fetch_refuses_a_block_page_served_as_a_green_book(tmp_path):
    doc = json.loads(SEARCH.read_text(encoding="utf-8"))
    doc["Results"] = [r for r in doc["Results"] if r["Path"].endswith("August 2026")]
    doc["Count"] = 1

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/green-book"):
            return httpx.Response(200, content=INDEX.read_bytes())
        if "/sxa/search/results/" in url:
            return httpx.Response(200, json=doc)
        return httpx.Response(200, text="<html>Access Denied</html>")  # a block page with status 200

    raw = tmp_path / "data" / "raw"
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RefusedBytes, match="expected a PDF"):
            fetch_mi(raw_dir=raw, client=client, pause=0, first_month="2026-08", log=lambda msg: None)
    assert not list((raw / "mi").glob("*/*.pdf"))
