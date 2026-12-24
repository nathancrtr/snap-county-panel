"""Massachusetts: the fetcher (the archived DTA list page, a mocked mass.gov) and the parser
(two archived workbooks with values read by eye, and small workbooks built here for each refusal)."""

import datetime as dt
import io
import json
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import httpx
import openpyxl
import pytest

from snap_panel.commands.ma import month_of_archived, newest_per_month
from snap_panel.fetch.archive import FetchRecord, read_log
from snap_panel.fetch.ma import INDEX_URL, MissingMonths, UnreadLinks, discover_reports, fetch_ma, links, months_through, served_name
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse import ma
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ma import BASE_HEADER, blank_below, county_lookup, parse_files, parse_workbook, read_withheld
from snap_panel.site.dictionary import FLAGS

FIX = Path(__file__).parent / "fixtures" / "ma"
DOC = "https://www.mass.gov/doc/"
XLSX = b"PK\x03\x04" + b"\0" * 60


# --- the fetcher --------------------------------------------------------------


def test_fixture_page_names_every_month_from_january_2023_to_september_2026():
    meta = json.loads((FIX / "index.json").read_text())
    assert meta["url"] == INDEX_URL
    reports, unread, earlier = discover_reports((FIX / "index.html").read_text(encoding="utf-8"))
    assert unread == []
    assert list(reports) == months_through("2023-01", "2026-09") and len(reports) == 45
    # Read by eye from the page: the newest and the oldest link in the window.
    assert reports["2026-09"] == DOC + "caseload-by-zip-code-report-september-2026/download"
    assert reports["2023-01"] == DOC + "caseload-by-zip-code-report-january-2023/download"
    # Before the window the page links November 2017 to December 2022, 62 months, November 2021
    # twice, and the two special releases of 2020; none is fetched.
    assert earlier == 65


def test_links_carry_the_visible_text_without_the_file_size():
    found = dict(links((FIX / "index.html").read_text(encoding="utf-8")))
    assert len(found) == 119  # 45 in the window, 65 before it, 9 yearly summaries
    assert found[DOC + "caseload-by-zip-code-report-july-2025/download"] == "Caseload by zip code report - July 2025"
    # Three texts read by eye from the page that are not the monthly form: a suffixed slug under the
    # older spelling, the doubled November 2021 and a yearly summary.
    assert found[DOC + "caseload-by-zip-code-report-april-2019-3/download"] == "Caseload by zip code report-April 2019"
    assert found[DOC + "caseload-by-zip-code-report-november-2021-with-the-current-month-data/download"] == "Caseload by zip code report-November 2021 with the current month data"
    assert found[DOC + "dta-annual-caseload-summary-zip-code-report-2025/download"] == "DTA Annual Caseload Summary ZIP Code Report 2025"


def _link(slug: str, text: str, size: str = "937.18 KB") -> str:
    return (f'<a class="ma__download-link__file-link" href="{DOC}{slug}/download">\n <span >{text}</span>'
            f'<span class="ma__visually-hidden">, Open XLSX file, {size}</span>\n</a>')


def _page(*links_: tuple[str, str], token: str = "tpdwg8") -> bytes:
    return (f'<link rel="stylesheet" href="/files/css/css_x.css?delta=0&amp;{token}">' + "".join(_link(s, t) for s, t in links_)).encode()


JULY = ("caseload-by-zip-code-report-july-2026", "Caseload by zip code report - July 2026")
AUGUST = ("caseload-by-zip-code-report-august-2026", "Caseload by zip code report - August 2026")
SEPTEMBER = ("caseload-by-zip-code-report-september-2026", "Caseload by zip code report - September 2026")
OLD = ("caseload-by-zip-code-report-december-2022", "Caseload by zip code report - December 2022")
ANNUAL = ("dta-annual-caseload-summary-zip-code-report-2025", "DTA Annual Caseload Summary ZIP Code Report 2025")


def test_the_month_is_read_from_the_text_not_the_slug():
    reports, unread, earlier = discover_reports(_page(("caseload-by-zip-code-report-july-2026-0", JULY[1]), OLD, ANNUAL).decode())
    assert reports == {"2026-07": DOC + "caseload-by-zip-code-report-july-2026-0/download"} and unread == [] and earlier == 1
    # The spelling used before November 2022 is read too.
    assert list(discover_reports(_page(("x", "Caseload by zip code report-March 2023")).decode())[0]) == ["2023-03"]


@pytest.mark.parametrize("text", [
    "Caseload by zip code report - July 2026 with the current month data",  # a second copy of a month, as November 2021 has
    "Caseload by zip code report - Summer 2026",
    "Caseload by zip code report July-2026",
    "DTA caseload dashboard",
])
def test_a_link_that_is_not_a_known_kind_is_unread(text):
    reports, unread, _ = discover_reports(_page(JULY, ("something-else", text)).decode())
    assert list(reports) == ["2026-07"] and len(unread) == 1 and text in unread[0]


def test_one_month_linked_to_two_files_raises():
    with pytest.raises(RuntimeError, match="2026-07 to two files"):
        discover_reports(_page(JULY, ("caseload-by-zip-code-report-july-2026-0", JULY[1])).decode())


@pytest.mark.parametrize("header, name", [
    ("attachment; filename=DTA_ZIPCODE_Report_JAN_2023.v2.xlsx", "DTA_ZIPCODE_Report_JAN_2023.v2.xlsx"),
    ('attachment; filename="DTA_ZIPCODE_Report_MAY_2023.v1 1.xlsx"', "DTA_ZIPCODE_Report_MAY_2023.v1 1.xlsx"),  # both as served on 2026-12-04
])
def test_served_name(header, name):
    assert served_name(header, "u") == name


@pytest.mark.parametrize("header", [None, "attachment", 'attachment; filename="../x.xlsx"', "attachment; filename=report.pdf", 'attachment; filename=".xlsx"'])
def test_a_response_without_a_plain_xlsx_name_is_refused(header):
    with pytest.raises(RuntimeError, match="names no .xlsx file"):
        served_name(header, "u")


def _client(page: bytes, files: dict[str, bytes], requested=None, names: dict[str, str] | None = None):
    def handler(req: httpx.Request) -> httpx.Response:
        if requested is not None:
            requested.append(str(req.url))
        if str(req.url) == INDEX_URL:
            return httpx.Response(200, content=page, headers={"content-type": "text/html; charset=UTF-8"})
        for slug, data in files.items():
            if str(req.url) == f"{DOC}{slug}/download":
                name = (names or {}).get(slug, f"DTA_ZIPCODE_Report_{slug.split('-')[-2][:3].upper()}_{slug[-4:]}.xlsx")
                return httpx.Response(200, content=data, headers={"content-disposition": f'attachment; filename="{name}"', "last-modified": "Mon, 19 Oct 2026 14:47:52 GMT"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def _names(raw: Path, day: str) -> list[str]:
    return sorted(p.name for p in (raw / "ma" / day).iterdir())


def test_fetch_archives_the_page_and_each_workbook_under_its_month_and_served_name(tmp_path):
    raw = tmp_path / "data" / "raw"
    files = {AUGUST[0]: XLSX + b"aug", SEPTEMBER[0]: XLSX + b"sep"}
    requested = []
    recs = fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(_page(SEPTEMBER, AUGUST, OLD, ANNUAL), files, requested, {SEPTEMBER[0]: "DTA_ZIPCODE_Report_SEP_2026.v1 1.xlsx"}), pause=0)
    assert _names(raw, "2026-12-04") == ["2026-08_DTA_ZIPCODE_Report_AUG_2026.xlsx", "2026-09_DTA_ZIPCODE_Report_SEP_2026.v1 1.xlsx", "index.html"]
    assert (raw / "ma" / "2026-12-04" / "2026-09_DTA_ZIPCODE_Report_SEP_2026.v1 1.xlsx").read_bytes() == files[SEPTEMBER[0]]
    assert [Path(r.path).name[:7] for r in recs] == ["index.h", "2026-08", "2026-09"]
    assert recs[2].last_modified == "Mon, 19 Oct 2026 14:47:52 GMT" and recs[2].url == f"{DOC}{SEPTEMBER[0]}/download"
    # The month before the window and the yearly summary are never requested.
    assert requested == [INDEX_URL, f"{DOC}{AUGUST[0]}/download", f"{DOC}{SEPTEMBER[0]}/download"]


def test_a_second_run_that_finds_nothing_new_stores_nothing(tmp_path):
    raw = tmp_path / "data" / "raw"
    files = {AUGUST[0]: XLSX + b"aug", SEPTEMBER[0]: XLSX + b"sep"}
    fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(_page(SEPTEMBER, AUGUST), files), pause=0)
    # The same list in a page whose other bytes changed: the page is neither stored nor logged again.
    said = []
    again = fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 11), client=_client(_page(SEPTEMBER, AUGUST, token="u1abc2"), files), pause=0, log=said.append)
    assert [(r.stored, Path(r.path).parent.name) for r in again] == [(False, "2026-12-04"), (False, "2026-12-04")]
    assert not (raw / "ma" / "2026-12-11").exists()
    assert any("not stored again" in s for s in said)
    assert len(read_log(raw / "fetch_log.jsonl")) == 5


def test_a_changed_list_and_a_replaced_workbook_are_stored(tmp_path):
    raw = tmp_path / "data" / "raw"
    files = {AUGUST[0]: XLSX + b"aug"}
    fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(_page(AUGUST), files), pause=0)
    # A new month on the page, and August replaced in place under the same address.
    files = {AUGUST[0]: XLSX + b"aug, corrected", SEPTEMBER[0]: XLSX + b"sep"}
    recs = fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 11), client=_client(_page(SEPTEMBER, AUGUST), files), pause=0)
    assert [r.stored for r in recs] == [True, True, True]
    assert _names(raw, "2026-12-11") == ["2026-08_DTA_ZIPCODE_Report_AUG_2026.xlsx", "2026-09_DTA_ZIPCODE_Report_SEP_2026.xlsx", "index.html"]
    assert (raw / "ma" / "2026-12-04" / "2026-08_DTA_ZIPCODE_Report_AUG_2026.xlsx").read_bytes() == XLSX + b"aug"  # the first copy stays
    # A link whose text alone changed is a changed list too.
    renamed = (AUGUST[0], "Caseload by zip code report-August 2026")
    recs = fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 18), client=_client(_page(SEPTEMBER, renamed), files), pause=0)
    assert [r.stored for r in recs] == [True, False, False]


def test_a_page_served_in_place_of_a_workbook_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes):
        fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(_page(AUGUST), {AUGUST[0]: b"<!DOCTYPE html><html>Page not found</html>"}), pause=0)
    assert _names(raw, "2026-12-04") == ["index.html"]


def test_a_missing_document_stops_the_fetch(tmp_path):
    with pytest.raises(httpx.HTTPStatusError):
        fetch_ma(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 4), client=_client(_page(AUGUST), {}), pause=0)


def test_a_gateway_error_is_tried_again_and_a_refusal_is_not(tmp_path):
    raw = tmp_path / "data" / "raw"
    answers = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == INDEX_URL:
            return httpx.Response(200, content=_page(AUGUST))
        answers["n"] += 1
        if answers["n"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, content=XLSX, headers={"content-disposition": "attachment; filename=DTA_ZIPCODE_Report_AUG_2026.xlsx"})

    recs = fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=httpx.Client(transport=httpx.MockTransport(handler)), pause=0)
    assert answers["n"] == 2 and [r.stored for r in recs] == [True, True]
    # mass.gov answers 404 for a document it does not have (and 403 to the browser agent tried second): one request each, no retry.
    requested = []
    with pytest.raises(httpx.HTTPStatusError):
        fetch_ma(raw_dir=tmp_path / "other" / "data" / "raw", fetch_date=dt.date(2026, 12, 4), client=_client(_page(AUGUST), {}, requested), pause=0)
    assert requested.count(f"{DOC}{AUGUST[0]}/download") == 2  # the project agent, then the browser agent


def test_an_unread_link_is_reported_after_the_rest_are_archived(tmp_path):
    raw = tmp_path / "data" / "raw"
    odd = ("caseload-by-zip-code-report-fall-2026", "Caseload by zip code report - Fall 2026")
    requested = []
    with pytest.raises(UnreadLinks, match="Fall 2026"):
        fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(_page(odd, AUGUST), {AUGUST[0]: XLSX, odd[0]: XLSX}, requested), pause=0)
    assert f"{DOC}{odd[0]}/download" not in requested
    assert "2026-08_DTA_ZIPCODE_Report_AUG_2026.xlsx" in _names(raw, "2026-12-04")


def test_a_skipped_month_is_reported_after_the_rest_are_archived(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(MissingMonths, match=r"\['2026-08'\]"):
        fetch_ma(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(_page(SEPTEMBER, JULY), {JULY[0]: XLSX + b"jul", SEPTEMBER[0]: XLSX + b"sep"}), pause=0)
    assert len(_names(raw, "2026-12-04")) == 3


def test_a_page_with_no_reports_raises(tmp_path):
    with pytest.raises(RuntimeError, match="layout changed"):
        fetch_ma(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 4), client=_client(_page(OLD, ANNUAL), {}), pause=0)
    assert not (tmp_path / "data" / "raw" / "ma").exists()


# --- the parser: the archived workbooks ----------------------------------------

COUNTIES = Path(__file__).parent / "fixtures" / "census" / "national_county2020_ma.txt"
JUL25 = FIX / "2025-07_DTA_ZIPCODE_Report_JUL_2025.xlsx"
JAN23 = FIX / "2023-01_DTA_ZIPCODE_Report_JAN_2023.v2.xlsx"


def _rows(path: Path, month: str):
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_workbook(path.read_bytes(), month=month, vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def july():
    return _rows(JUL25, "2025-07")


@pytest.fixture(scope="module")
def january():
    return _rows(JAN23, "2023-01")


def _one(rows, unit, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


# The `County Summary` sheet of the July 2025 workbook, read by eye. That month the pivot is
# filtered to SNAP, so its rows are the county sums the raw table should give: county, FIPS,
# CASES, CLIENTS, in the sheet's order, then its Grand Total.
JULY_2025_COUNTY_SUMMARY = [
    ("SUFFOLK", "25025", 105585, 166168),
    ("MIDDLESEX", "25017", 94284, 150369),
    ("ESSEX", "25009", 83256, 138359),
    ("WORCESTER", "25027", 82288, 140213),
    ("HAMPDEN", "25013", 81056, 139604),
    ("BRISTOL", "25005", 71793, 118786),
    ("PLYMOUTH", "25023", 45933, 74044),
    ("NORFOLK", "25021", 44296, 69190),
    ("BARNSTABLE", "25001", 15271, 22864),
    ("BERKSHIRE", "25003", 14141, 22270),
    ("HAMPSHIRE", "25015", 11696, 17658),
    ("FRANKLIN", "25011", 7646, 11914),
    ("DUKES", "25007", 747, 1035),
    ("NANTUCKET", "25019", 273, 510),
]
JULY_2025_GRAND_TOTAL = (658265, 1072984)
# The raw sheet's SNAP rows of the two towns the parser moves from Bristol to Norfolk, read by eye
# (rows 1045, 1629, 1454, 1455 and 1973; CASES, CLIENTS; "-" a blank cell). Each prints COUNTY BRISTOL.
#   FOXBOROUGH 02035  ACTIVE 958 1,595 | CLOSED 24 48
#   WRENTHAM   02093  ACTIVE 480 744   | CLOSED 17 28
#   WRENTHAM   02070  ACTIVE -   -
JULY_2025_MOVED = (958 + 24 + 480 + 17, 1595 + 48 + 744 + 28)
MOVED_SIGN = {"BRISTOL": -1, "NORFOLK": 1}


def test_july_2025_counties_read_by_eye(july):
    assert JULY_2025_MOVED == (1479, 2415)
    for name, fips, cases, clients in JULY_2025_COUNTY_SUMMARY:
        hh, p = _one(july, f"ma:{fips}", "households"), _one(july, f"ma:{fips}", "persons")
        # Twelve counties are the pivot's figures. Bristol and Norfolk are the pivot's less and plus the two towns' rows.
        sign = MOVED_SIGN.get(name, 0)
        assert (hh.value, p.value) == (cases + sign * JULY_2025_MOVED[0], clients + sign * JULY_2025_MOVED[1]), name
        # Named as the Census file names the county, less " County", not in the report's capitals.
        assert hh.source_unit_name == p.source_unit_name == name.title() and hh.county_fips == fips and hh.state_fips == "25"
    counties = [r for r in july if r.county_fips]
    assert sum(r.value for r in counties if r.measure == "households") == JULY_2025_GRAND_TOTAL[0]
    assert sum(r.value for r in counties if r.measure == "persons") == JULY_2025_GRAND_TOTAL[1]
    assert len(july) == 30 and {r.measure for r in july} == {"households", "persons"}
    assert {r.month for r in july} == {"2025-07"} and {r.source_id for r in july} == {"ma"}
    check_unique(july)


def test_foxborough_and_wrentham_are_counted_in_norfolk_not_bristol(july, january, monkeypatch):
    # July 2025: the County Summary prints BRISTOL 71,793 and 118,786 and NORFOLK 44,296 and 69,190.
    assert [_one(july, "ma:25005", m).value for m in ("households", "persons")] == [70314, 116371]
    assert [_one(july, "ma:25021", m).value for m in ("households", "persons")] == [45775, 71605]
    # The two counties' sums are the parser's and say so; the other twelve are the sums of the rows that name them.
    assert {r.source_unit_name for r in july if "derived" in r.flags} == {"Bristol", "Norfolk"}
    assert all(r.flags == ("omits_withheld", "derived") for r in july if r.source_unit_name in ("Bristol", "Norfolk"))
    # January 2023's raw sheet, read by eye (rows 1037, 1615, 1453 and 1946; no row for 02070 yet):
    #   FOXBOROUGH 02035  ACTIVE 854 1,447 | CLOSED 13 21
    #   WRENTHAM   02093  ACTIVE 431 717   | CLOSED -  12
    monkeypatch.setattr(ma, "MOVED_TOWNS", {})
    monkeypatch.setattr(ma, "MOVED_EVERY_MONTH", ())
    printed = _rows(JAN23, "2023-01")
    assert not [r for r in printed if "derived" in r.flags]
    for fips, sign in (("25005", -1), ("25021", 1)):
        assert _one(january, f"ma:{fips}", "households").value == _one(printed, f"ma:{fips}", "households").value + sign * (854 + 13 + 431)
        assert _one(january, f"ma:{fips}", "persons").value == _one(printed, f"ma:{fips}", "persons").value + sign * (1447 + 21 + 717 + 12)
    assert [(r.source_unit_id, r.measure, r.value) for r in january if r.source_unit_name not in ("Bristol", "Norfolk")] == [
        (r.source_unit_id, r.measure, r.value) for r in printed if r.source_unit_name not in ("Bristol", "Norfolk")]
    assert sum(r.value for r in january) == sum(r.value for r in printed)


def test_july_2025_nantucket_and_dukes_from_the_raw_rows(july):
    # The raw sheet's SNAP rows for the two island counties, read by eye (CASES, CLIENTS; "-" a blank cell):
    #   NANTUCKET  ACTIVE 02554 273 490 | ACTIVE 02564 - - | ACTIVE 02584 - - | CLOSED 02554 - 20
    #   DUKES      ACTIVE Chilmark 38 59, Edgartown 175 250, Oak Bluffs 169 233, Tisbury 301 382, West Tisbury 52 80
    #              CLOSED Chilmark - -, Edgartown - 11, Oak Bluffs - -, Tisbury 12 20, West Tisbury - -
    assert _one(july, "ma:25019", "households").value == 273
    assert _one(july, "ma:25019", "persons").value == 490 + 20
    assert _one(july, "ma:25007", "households").value == 38 + 175 + 169 + 301 + 52 + 12
    assert _one(july, "ma:25007", "persons").value == 59 + 250 + 233 + 382 + 80 + 11 + 20
    # A blank cell is left out and marked, never counted as zero and never a null county.
    for unit in ("ma:25019", "ma:25007"):
        for measure in ("households", "persons"):
            assert _one(july, unit, measure).flags == ("omits_withheld",)


def test_every_county_omits_withheld_rows_in_both_fixtures(july, january):
    counties = [r for r in [*july, *january] if r.county_fips]
    assert len(counties) == 56
    assert all(r.flags[0] == "omits_withheld" and r.value is not None for r in counties)
    assert {r.flags for r in counties if r.source_unit_name not in ("Bristol", "Norfolk")} == {("omits_withheld",)}
    assert "suppressed" not in {f for r in [*july, *january] for f in r.flags}


# The "Suppressed Counts" text box, read by eye from each fixture (Excel's view of the sheet
# `Reported Month Caseload Data `): its "SNAP Cases:" and "SNAP Clients:" lines.
#   July 2025:     "SNAP Cases:     1,406"  "SNAP Clients:   1,105"
#   January 2023:  "SNAP Cases:     1,595"  "SNAP Clients:   1,242"
WITHHELD = {"2025-07": (1406, 1105), "2023-01": (1595, 1242)}


@pytest.mark.parametrize("month", ["2025-07", "2023-01"])
def test_the_withheld_counts_are_a_row_with_no_county(july, january, month):
    rows = {"2025-07": july, "2023-01": january}[month]
    hh, p = _one(rows, "ma:suppressed", "households"), _one(rows, "ma:suppressed", "persons")
    assert (hh.value, p.value) == WITHHELD[month]
    assert hh.county_fips is None and hh.state_fips == "25" and hh.source_unit_name == p.source_unit_name == "Suppressed Counts"
    # Printed, not built, and leaving nothing out: no flag.
    assert hh.flags == p.flags == ()
    assert len([r for r in rows if r.county_fips is None]) == 2


def test_july_2025_state_sum_is_the_counties_and_the_withheld_counts(july):
    # The workbook's Grand Total (County Summary, filtered to SNAP that month) is 658,265 cases and
    # 1,072,984 clients, the printed cells alone; the Metadata sheet says the box's counts "should be
    # added to the total cases and clients count per program".
    assert sum(r.value for r in july if r.measure == "households") == 658265 + 1406 == 659671
    assert sum(r.value for r in july if r.measure == "persons") == 1072984 + 1105 == 1074089


def _redrawn(path: Path, edit) -> bytes:
    """The fixture's bytes with edit(name, text) applied to each drawing part and sheet relationship part."""
    out = io.BytesIO()
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item)
            if item.filename.startswith(("xl/drawings/drawing", "xl/worksheets/_rels/")):
                data = edit(item.filename, data.decode("utf-8")).encode("utf-8")
            dst.writestr(item, data)
    return out.getvalue()


def test_july_2025_box_moved_off_the_raw_sheet_is_refused():
    # In the fixture the raw-data sheet is sheet9.xml and its drawing drawing8.xml (read by eye from
    # the package). Taking the drawing's relationship away leaves the box on five other sheets only.
    rels = "xl/worksheets/_rels/sheet9.xml.rels"
    with zipfile.ZipFile(JUL25) as z:
        assert "../drawings/drawing8.xml" in z.read(rels).decode()
    moved = _redrawn(JUL25, lambda name, text: re.sub(r'<Relationship [^>]*drawing8\.xml"/>', "", text) if name == rels else text)
    with pytest.raises(ParseError, match=r"2025-07: Reported Month Caseload Data: 0 text boxes headed 'Suppressed Counts' on the sheet; sheets with one: \['City-Town Summary'"):
        parse_workbook(moved, month="2025-07", vintage="v", raw_sha256="x", county_codes_path=COUNTIES)


def test_july_2025_a_figure_changed_on_the_raw_sheet_alone_is_refused():
    changed = _redrawn(JUL25, lambda name, text: text.replace("1,406", "1,416") if name == "xl/drawings/drawing8.xml" else text)
    with pytest.raises(ParseError, match=r"SNAP \{'CASES': 1416, 'CLIENTS': 1105\} is in 1 of the workbook's 6 copies"):
        read_withheld(changed)
    # Changed in every copy, it is read.
    assert read_withheld(_redrawn(JUL25, lambda name, text: text.replace("1,406", "1,416"))) == {"CASES": 1416, "CLIENTS": 1105}


def test_january_2023_is_summed_from_the_snap_rows_alone(january):
    # January 2023's `County Caseload Summary` pivot totals all three programs: it prints DUKES
    # 738 cases and 1,065 clients, NANTUCKET 249 and 451, Grand Total 710,798 and 1,195,740. The
    # raw sheet's SNAP rows, read by eye, give fewer clients:
    #   DUKES      ACTIVE Chilmark 30 49, Edgartown 182 287, Oak Bluffs 166 228, Tisbury 293 374, West Tisbury 67 107;
    #              a blank row for ZIP 02552 (city NANTUCKET, county DUKES) and four blank CLOSED rows
    #   NANTUCKET  ACTIVE 02554 249 419 | ACTIVE 02564 - - | ACTIVE 02584 - 12 | CLOSED 02554 - -
    assert _one(january, "ma:25007", "households").value == 30 + 182 + 166 + 293 + 67 == 738
    assert _one(january, "ma:25007", "persons").value == 49 + 287 + 228 + 374 + 107 == 1045
    assert _one(january, "ma:25019", "households").value == 249
    assert _one(january, "ma:25019", "persons").value == 419 + 12
    # The workbook's `Program-Breakdown` sheet prints SNAP 646,656 cases and 1,068,558 clients.
    counties = [r for r in january if r.county_fips]
    assert sum(r.value for r in counties if r.measure == "households") == 646656
    assert sum(r.value for r in counties if r.measure == "persons") == 1068558
    assert len(january) == 30
    assert {r.source_unit_id for r in counties} == {f"ma:{fips}" for _, fips, _, _ in JULY_2025_COUNTY_SUMMARY}


def test_a_workbook_under_the_wrong_month_is_refused():
    with pytest.raises(ParseError, match=r"2025-08: Reported Month Caseload Data row 2: CYCLE_MONTH .* is not 2025-08-01"):
        parse_workbook(JUL25.read_bytes(), month="2025-08", vintage="2026-12-04", raw_sha256="x", county_codes_path=COUNTIES)


def test_bytes_that_are_not_a_workbook_are_refused():
    with pytest.raises(ParseError, match="2025-07: not a readable .xlsx"):
        parse_workbook(b"<!DOCTYPE html><html>Page not found</html>", month="2025-07", vintage="v", raw_sha256="x", county_codes_path=COUNTIES)


# --- the parser: each refusal, on a small workbook built here --------------------

NAMES = sorted(n for n, _, _, _ in JULY_2025_COUNTY_SUMMARY)
JULY_1 = dt.datetime(2025, 7, 1)


def _base_rows() -> list[list]:
    """One ACTIVE SNAP row per county (cases 100, clients 150 and up), and a TAFDC row that must not be counted."""
    rows = [[JULY_1, "SNAP", f"TOWN {i}", "ACTIVE", f"0{1000 + i}", name, 100 + i, 150 + i, "Some TAO - DTA"] for i, name in enumerate(NAMES)]
    rows.append([JULY_1, "TAFDC", "TOWN 0", "ACTIVE", "01000", NAMES[0], 40, 90, "Some TAO - DTA"])
    # The two towns every workbook prints under BRISTOL, which the parser counts in NORFOLK.
    rows.append([JULY_1, "SNAP", "FOXBOROUGH", "ACTIVE", "02035", "BRISTOL", 20, 30, "Taunton TAO - DTA"])
    rows.append([JULY_1, "SNAP", "WRENTHAM", "ACTIVE", "02093", "BRISTOL", 12, 17, "Taunton TAO - DTA"])
    return rows


def _box(cases: str = "0", clients: str = "0") -> list[str]:
    """A "Suppressed Counts" box's paragraphs, in the order and spacing the archived ones print."""
    return ["Special Information: JULY25.CASELOAD", "", "Please note that aggregated cases and clients counts fewer than 11 appear as "
            '"Blank" to protect privacy.', "", "Suppressed Counts", "", f"SNAP Cases:     {cases}", f"SNAP Clients:   {clients}", "",
            "TAFDC Cases:   1,513", "TAFDC Clients: 1,342   ", "", "EAEDC Cases:   1,603", "EAEDC Clients: 1,618"]


_XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _drawn(book: bytes, boxes: dict[int, list[list[str]]]) -> bytes:
    """An openpyxl workbook with text boxes drawn on its sheets: sheet number (1 for the first) ->
    each box's paragraphs. Each sheet gets a drawing part and a relationship to it, as Excel writes them."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(book)) as src, zipfile.ZipFile(out, "w") as dst:
        for item in src.infolist():
            dst.writestr(item, src.read(item))
        for n, shapes in boxes.items():
            assert f"xl/worksheets/_rels/sheet{n}.xml.rels" not in src.namelist()
            dst.writestr(f"xl/worksheets/_rels/sheet{n}.xml.rels",
                         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" '
                         f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing{n}.xml"/></Relationships>')
            sps = "".join("<xdr:twoCellAnchor><xdr:sp><xdr:txBody>"
                          + "".join(f"<a:p><a:r><a:t>{escape(p)}</a:t></a:r></a:p>" if p else "<a:p/>" for p in paras)
                          + "</xdr:txBody></xdr:sp></xdr:twoCellAnchor>" for paras in shapes)
            dst.writestr(f"xl/drawings/drawing{n}.xml", f'<xdr:wsDr xmlns:xdr="{_XDR}" xmlns:a="{_A}">{sps}</xdr:wsDr>')
    return out.getvalue()


def _book(rows: list[list], header=BASE_HEADER + ("LOCAL_OFFICE",), sheets=("Reported Month Caseload Data ",), beside=None,
          boxes: dict[int, list[list[str]]] | None = None) -> bytes:
    """A workbook of a cover sheet (sheet 1) and the given sheets (2 on). boxes: the text boxes drawn
    on each sheet by number; by default one box on each of the given sheets, with no count withheld."""
    wb = openpyxl.Workbook()
    wb.active.title = "Report Cover"
    for title in sheets:
        ws = wb.create_sheet(title)
        ws.append(list(header))
        for r in rows:
            ws.append(r)
        if beside is not None:
            ws.cell(row=11, column=16, value=beside)
    buf = io.BytesIO()
    wb.save(buf)
    return _drawn(buf.getvalue(), boxes if boxes is not None else {n: [_box()] for n in range(2, len(sheets) + 2)})


def _parse(rows: list[list], month: str = "2025-07", **kw):
    return parse_workbook(_book(rows, **kw), month=month, vintage="2026-12-04", raw_sha256="x", county_codes_path=COUNTIES)


def _with(index: int, column: int, value) -> list[list]:
    rows = _base_rows()
    rows[index][column] = value
    return rows


def test_the_built_workbook_parses_and_other_programs_are_not_counted():
    rows = _parse(_base_rows())
    assert len(rows) == 30
    assert [(r.measure, r.value, r.county_fips) for r in rows if r.source_unit_id == "ma:suppressed"] == [("households", 0, None), ("persons", 0, None)]
    barnstable = [r for r in rows if r.source_unit_name == "Barnstable"]
    assert [(r.measure, r.value, r.flags) for r in barnstable] == [("households", 100, ()), ("persons", 150, ())]  # not 140 and 240
    # The layout before August 2023, without LOCAL_OFFICE, reads the same.
    assert [(r.value, r.flags) for r in _parse([r[:8] for r in _base_rows()], header=BASE_HEADER)] == [(r.value, r.flags) for r in rows]


def test_a_blank_count_is_left_out_and_flagged_on_its_own_measure():
    rows = _base_rows()
    rows.append([JULY_1, "SNAP", "TOWN 0", "CLOSED", "01000", NAMES[0], None, 12, "Some TAO - DTA"])  # cases withheld, clients printed
    rows.append([JULY_1, "SNAP", "TOWN 1", "CLOSED", "01001", NAMES[1], None, None, "Some TAO - DTA"])
    out = {(r.source_unit_name.upper(), r.measure): r for r in _parse(rows, boxes={2: [_box("15", "4")]})}
    assert (out[NAMES[0], "households"].value, out[NAMES[0], "households"].flags) == (100, ("omits_withheld",))
    assert (out[NAMES[0], "persons"].value, out[NAMES[0], "persons"].flags) == (162, ())  # ACTIVE plus CLOSED, nothing withheld
    assert (out[NAMES[1], "households"].value, out[NAMES[1], "persons"].value) == (101, 151)
    assert out[NAMES[1], "households"].flags == out[NAMES[1], "persons"].flags == ("omits_withheld",)
    assert out[NAMES[2], "persons"].flags == ("derived",) and out[NAMES[3], "persons"].flags == ()  # Bristol; Dukes
    assert FLAGS["omits_withheld"][0] == "series" and "suppressed" not in out[NAMES[1], "persons"].flags
    assert (out["SUPPRESSED COUNTS", "households"].value, out["SUPPRESSED COUNTS", "persons"].value) == (15, 4)
    assert out["SUPPRESSED COUNTS", "households"].flags == ()


def test_a_county_with_every_cell_blank_is_null_not_zero():
    out = {(r.source_unit_name.upper(), r.measure): r for r in _parse(_with(13, 6, None), boxes={2: [_box("7")]})}  # WORCESTER's only CASES cell
    assert (out["WORCESTER", "households"].value, out["WORCESTER", "households"].flags) == (None, ("suppressed",))
    assert (out["WORCESTER", "persons"].value, out["WORCESTER", "persons"].flags) == (163, ())


def test_a_stray_blank_cell_beside_the_table_is_read_past_and_a_filled_one_is_refused():
    assert len(_parse(_base_rows(), beside=" ")) == 30  # every workbook from January 2024 has a single space in P11
    with pytest.raises(ParseError, match=r"row 11: filled cells beside the table: \['note'\]"):
        _parse(_base_rows(), beside="note")


@pytest.mark.parametrize("rows, message", [
    (_with(3, 0, dt.datetime(2025, 6, 1)), r"row 5: CYCLE_MONTH .* is not 2025-07-01"),
    (_with(3, 0, dt.datetime(2025, 7, 2)), r"row 5: CYCLE_MONTH"),
    (_with(3, 0, "July 2025"), r"row 5: CYCLE_MONTH"),
    (_with(14, 1, "SSI"), r"row 16: unknown program 'SSI'"),
    (_with(3, 1, None), r"row 5 AU_PGM_CD: not text"),
    (_with(3, 3, "PENDING"), r"row 5: unknown member status 'PENDING'"),
    (_with(3, 5, "OUT OF STATE"), r"row 5: 'OUT OF STATE' is not a Massachusetts county"),
    (_with(3, 5, None), r"row 5 COUNTY: not text"),
    (_with(3, 4, "1003"), r"row 5: ZIP_CODE '1003' is not five digits"),
    (_with(3, 4, 1003), r"row 5 ZIP_CODE: not text"),
    (_with(3, 6, 10), r"row 5 CASES: 10 is under 11"),
    (_with(3, 7, 0), r"row 5 CLIENTS: 0 is under 11"),
    (_with(3, 6, 103.5), r"row 5 CASES: not a whole number: 103.5"),
    (_with(3, 7, "153"), r"row 5 CLIENTS: not a whole number: '153'"),
    (_with(3, 7, "Blank"), r"row 5 CLIENTS: not a whole number: 'Blank'"),
    (_with(14, 7, -5), r"row 16 CLIENTS: -5 is under 11"),  # a TAFDC row: every program's cells are checked
])
def test_a_cell_the_parser_does_not_know_is_refused(rows, message):
    with pytest.raises(ParseError, match=message):
        _parse(rows)


@pytest.mark.parametrize("month, floor", [("2023-01", 12), ("2023-05", 12), ("2023-06", 11), ("2025-07", 11), ("2026-09", 11)])
def test_the_blanking_threshold_is_the_one_each_months_workbook_states(month, floor):
    # The text boxes of all 45 archived workbooks: "counts fewer than 12 appear as "Blank"" in
    # January to May 2023, "fewer than 11" from June 2023. The smallest printed count agrees.
    assert blank_below(month) == floor


def test_a_printed_11_is_refused_through_may_2023_and_read_from_june_2023():
    def rows_for(month: dt.date, cases: int) -> list[list]:
        rows = [[dt.datetime(month.year, month.month, 1), *r[1:8]] for r in _base_rows()]  # layout A: no LOCAL_OFFICE
        rows[3][6] = cases
        return rows

    with pytest.raises(ParseError, match=r"2023-05: Reported Month Caseload Data row 5 CASES: 11 is under 12"):
        _parse(rows_for(dt.date(2023, 5, 1), 11), month="2023-05", header=BASE_HEADER)
    assert _parse(rows_for(dt.date(2023, 5, 1), 12), month="2023-05", header=BASE_HEADER)[0].value == 100
    june = {(r.source_unit_name.upper(), r.measure): r.value for r in _parse(rows_for(dt.date(2023, 6, 1), 11), month="2023-06", header=BASE_HEADER)}
    assert june[NAMES[3], "households"] == 11
    with pytest.raises(ParseError, match=r"before 2023-01"):
        blank_below("2022-12")


def test_a_repeated_row_is_refused():
    rows = _base_rows()
    rows.append(list(rows[3]))
    with pytest.raises(ParseError, match=r"row 19: SNAP TOWN 3 ACTIVE 01003 repeats"):
        _parse(rows)


def test_a_county_with_no_snap_row_is_refused():
    with pytest.raises(ParseError, match=r"no SNAP row for \['NANTUCKET'\]"):
        _parse([r for r in _base_rows() if r[5] != "NANTUCKET"])
    with pytest.raises(ParseError, match=r"no SNAP row for \['BARNSTABLE'\]"):
        _parse(_with(0, 1, "EAEDC"))  # the county is in the table, under another program only


def test_a_data_row_after_a_blank_row_is_refused():
    rows = _base_rows()
    assert len(_parse([*rows, [None] * 9, [None] * 9])) == 30  # the sheets end in hundreds of blank rows
    with pytest.raises(ParseError, match=r"row 20: a data row after the blank row 19"):
        _parse([*rows, [None] * 9, [JULY_1, "SNAP", "TOWN 99", "ACTIVE", "01099", NAMES[0], 50, 60, "Some TAO - DTA"]])


@pytest.mark.parametrize("header", [
    ("CYCLE_MONTH", "AU_PGM_CD", "CITY", "MEMB_STAT_CD", "ZIP_CODE", "COUNTY", "CLIENTS", "CASES", "LOCAL_OFFICE"),  # the two counts swapped
    BASE_HEADER + ("LOCAL_OFFICE", "REGION"),
    BASE_HEADER[:7],
])
def test_a_changed_header_is_refused(header):
    with pytest.raises(ParseError, match="header changed"):
        _parse([r[: len(header)] for r in _base_rows()], header=header)


def test_a_missing_or_doubled_raw_sheet_is_refused():
    with pytest.raises(ParseError, match="0 sheets named 'Reported Month Caseload Data'"):
        _parse(_base_rows(), sheets=("County Summary",))
    with pytest.raises(ParseError, match="2 sheets named"):
        _parse(_base_rows(), sheets=("Reported Month Caseload Data ", "Reported Month Caseload Data"))
    assert len(_parse(_base_rows(), sheets=("Reported Month Caseload Data",))) == 30  # with or without the trailing space


TOWN_ROWS = (15, 16)  # Foxborough's and Wrentham's rows in `_base_rows`


def test_the_moved_towns_rows_are_summed_into_norfolk_and_their_blank_rows_follow_them():
    assert (NAMES[2], NAMES[10]) == ("BRISTOL", "NORFOLK")
    out = {(r.source_unit_name.upper(), r.measure): r for r in _parse(_base_rows())}
    # Bristol's own row is 102 and 152, Norfolk's 110 and 160; the towns' rows are 20 and 30, 12 and 17.
    assert (out["BRISTOL", "households"].value, out["BRISTOL", "persons"].value) == (102, 152)
    assert (out["NORFOLK", "households"].value, out["NORFOLK", "persons"].value) == (110 + 20 + 12, 160 + 30 + 17)
    assert {name for (name, _), r in out.items() if "derived" in r.flags} == {"BRISTOL", "NORFOLK"}
    # A blank row of a moved town is left out of Norfolk's sum, not Bristol's.
    rows = _base_rows()
    rows.append([JULY_1, "SNAP", "WRENTHAM", "ACTIVE", "02070", "BRISTOL", None, None, "Taunton TAO - DTA"])
    rows.append([JULY_1, "SNAP", "WRENTHAM", "CLOSED", "02093", "BRISTOL", None, 12, "Taunton TAO - DTA"])
    out = {(r.source_unit_name.upper(), r.measure): r for r in _parse(rows, boxes={2: [_box("9", "4")]})}
    assert (out["NORFOLK", "households"].value, out["NORFOLK", "households"].flags) == (142, ("omits_withheld", "derived"))
    assert (out["NORFOLK", "persons"].value, out["NORFOLK", "persons"].flags) == (207 + 12, ("omits_withheld", "derived"))
    assert out["BRISTOL", "households"].flags == out["BRISTOL", "persons"].flags == ("derived",)
    # The towns' rows of another program are checked and not counted.
    rows = _base_rows()
    rows.append([JULY_1, "TAFDC", "FOXBOROUGH", "ACTIVE", "02035", "BRISTOL", 64, 171, "Taunton TAO - DTA"])
    assert [(r.value, r.flags) for r in _parse(rows)] == [(r.value, r.flags) for r in _parse(_base_rows())]


@pytest.mark.parametrize("rows, message", [
    # The state corrects its coding, in the SNAP rows or in another program's.
    (_with(TOWN_ROWS[0], 5, "NORFOLK"), r"row 17: FOXBOROUGH 02035 is under NORFOLK, and MOVED_TOWNS says the workbook prints BRISTOL"),
    (_with(TOWN_ROWS[1], 5, "PLYMOUTH"), r"row 18: WRENTHAM 02093 is under PLYMOUTH, and MOVED_TOWNS says the workbook prints BRISTOL"),
    ([*_base_rows(), [JULY_1, "EAEDC", "WRENTHAM", "ACTIVE", "02093", "NORFOLK", 25, 25, "Taunton TAO - DTA"]],
     r"row 19: WRENTHAM 02093 is under NORFOLK"),
    # A ZIP code of a moved town that the table does not name, and a named ZIP code under another town's name.
    # The message gives the county printed on the row and what to do next.
    (_with(TOWN_ROWS[0], 4, "02034"), r"row 17: FOXBOROUGH 02034 is under BRISTOL, and MOVED_TOWNS names the town or the ZIP code but not "
                                      r"the two together; check which county the place is in, then add the pairing"),
    (_with(TOWN_ROWS[1], 2, "PLAINVILLE"), r"row 18: PLAINVILLE 02093 is under BRISTOL, and MOVED_TOWNS names the town or the ZIP code but not"),
    ([*_base_rows(), [JULY_1, "SNAP", "FOXBOROUGH", "ACTIVE", "02070", "NORFOLK", 11, 11, "Taunton TAO - DTA"]],
     r"row 19: FOXBOROUGH 02070 is under NORFOLK, and MOVED_TOWNS names the town or the ZIP code but not"),
    # A month without the ACTIVE SNAP row of one of the two ZIP codes every workbook has: dropped, in
    # the table under another program only, or with its CLOSED row alone.
    ([r for r in _base_rows() if r[2] != "WRENTHAM"], r"2025-07: no ACTIVE SNAP row for \['WRENTHAM 02093'\], which every workbook from January 2023 has"),
    (_with(TOWN_ROWS[0], 1, "TAFDC"), r"2025-07: no ACTIVE SNAP row for \['FOXBOROUGH 02035'\]"),
    (_with(TOWN_ROWS[1], 3, "CLOSED"), r"2025-07: no ACTIVE SNAP row for \['WRENTHAM 02093'\]"),
    ([r for r in _base_rows() if r[2] not in ("FOXBOROUGH", "WRENTHAM")], r"no ACTIVE SNAP row for \['FOXBOROUGH 02035', 'WRENTHAM 02093'\]"),
    # Wrentham keeps a row, of its other ZIP code, and the month is still refused for 02093's.
    ([*(r for r in _base_rows() if r[4] != "02093"), [JULY_1, "SNAP", "WRENTHAM", "ACTIVE", "02070", "BRISTOL", None, None, "Taunton TAO - DTA"]],
     r"2025-07: no ACTIVE SNAP row for \['WRENTHAM 02093'\]"),
])
def test_a_moved_town_the_workbook_prints_otherwise_is_refused(rows, message):
    with pytest.raises(ParseError, match=message):
        _parse(rows)


def test_wrenthams_second_zip_code_is_not_required_and_the_tables_must_agree(monkeypatch):
    # 02070 has no row in the workbooks of January to November 2023 (the January 2023 fixture among them), so a month without it parses.
    assert not [r for r in _base_rows() if r[4] == "02070"] and _parse(_base_rows())
    assert ma.MOVED_EVERY_MONTH == (("FOXBOROUGH", "02035"), ("WRENTHAM", "02093")) and set(ma.MOVED_EVERY_MONTH) < set(ma.MOVED_TOWNS)
    # A county the table names that is not one of the 14.
    monkeypatch.setattr(ma, "MOVED_TOWNS", {**ma.MOVED_TOWNS, ("FOXBOROUGH", "02035"): ("BRISTOL", "NORFOLKK")})
    with pytest.raises(ParseError, match=r"MOVED_TOWNS names \['NORFOLKK'\], not among the counties"):
        _parse(_base_rows())
    monkeypatch.undo()
    # A pair required in every month that the table does not move.
    monkeypatch.setattr(ma, "MOVED_EVERY_MONTH", (*ma.MOVED_EVERY_MONTH, ("WRENTHAM", "02039")))
    with pytest.raises(ParseError, match=r"MOVED_EVERY_MONTH names \[\('WRENTHAM', '02039'\)\], which MOVED_TOWNS does not"):
        _parse(_base_rows())


def test_the_two_counties_pages_have_a_sentence_naming_each_moved_town():
    # state-notes.yaml `row_notes` is written by hand: its rows are the counties MOVED_TOWNS moves a town out of
    # or into, and each sentence names every town of the table.
    import yaml

    notes = yaml.safe_load((Path(__file__).parent.parent / "docs" / "site" / "state-notes.yaml").read_text())["ma"]["row_notes"]
    fips = {name: code for code, name in (("25005", "BRISTOL"), ("25021", "NORFOLK"))}  # the Census codes, read in the county file
    assert set(notes) == {f"ma:{fips[name]}" for pair in ma.MOVED_TOWNS.values() for name in pair}
    for text in notes.values():
        assert all(town.title() in text for town, _ in ma.MOVED_TOWNS), text
    assert "leave out" in notes["ma:25005"] and "below" in notes["ma:25005"]
    assert "include" in notes["ma:25021"] and "above" in notes["ma:25021"]


def _blank_rows() -> list[list]:
    """The base rows and two CLOSED rows: three blank CASES cells and two blank CLIENTS cells."""
    rows = _base_rows()
    rows.append([JULY_1, "SNAP", "TOWN 0", "CLOSED", "01000", NAMES[0], None, None, "Some TAO - DTA"])
    rows.append([JULY_1, "SNAP", "TOWN 1", "CLOSED", "01001", NAMES[1], None, None, "Some TAO - DTA"])
    rows.append([JULY_1, "SNAP", "TOWN 2", "CLOSED", "01002", NAMES[2], None, 14, "Some TAO - DTA"])
    return rows


@pytest.mark.parametrize("cases, clients, month", [("3", "2", "2025-07"), ("30", "20", "2025-07"), ("33", "22", "2023-05")])
def test_the_withheld_figures_lie_within_what_the_blank_cells_hold(cases, clients, month):
    # At least 1 a blank cell, and at most 10, or 11 through May 2023.
    rows = _blank_rows() if month == "2025-07" else [[dt.datetime(2023, 5, 1), *r[1:8]] for r in _blank_rows()]
    kw = {} if month == "2025-07" else {"header": BASE_HEADER}
    out = _parse(rows, month=month, boxes={2: [_box(cases, clients)]}, **kw)
    assert [r.value for r in out if r.source_unit_id == "ma:suppressed"] == [int(cases), int(clients)]


@pytest.mark.parametrize("cases, clients, message", [
    ("2", "2", r"box's SNAP Cases: 2 is not what its 3 blank SNAP CASES cells can hold, 1 to 10 each"),
    ("31", "2", r"box's SNAP Cases: 31 is not what its 3 blank SNAP CASES cells can hold"),
    ("3", "21", r"box's SNAP Clients: 21 is not what its 2 blank SNAP CLIENTS cells can hold"),
    ("3", "1", r"box's SNAP Clients: 1 is not"),
])
def test_withheld_figures_the_blank_cells_cannot_hold_are_refused(cases, clients, message):
    with pytest.raises(ParseError, match=r"2025-07: Reported Month Caseload Data: the 'Suppressed Counts' " + message):
        _parse(_blank_rows(), boxes={2: [_box(cases, clients)]})


@pytest.mark.parametrize("figure", ["1,4O6", "1.406", "1 406", "", "-3", "about 10", "14,06"])
def test_a_withheld_figure_that_is_not_a_whole_number_is_refused(figure):
    with pytest.raises(ParseError, match=r"2025-07: Reported Month Caseload Data: the 'Suppressed Counts' box: SNAP Cases: .* is not a whole number"):
        _parse(_base_rows(), boxes={2: [_box(cases=figure)]})


def test_a_withheld_figure_with_or_without_thousands_commas_is_read():
    assert read_withheld(_book(_base_rows(), boxes={2: [_box("1,406", "989")]})) == {"CASES": 1406, "CLIENTS": 989}
    assert read_withheld(_book(_base_rows(), boxes={2: [_box("1406", "989")]})) == {"CASES": 1406, "CLIENTS": 989}


def test_a_box_missing_or_doubled_on_the_raw_sheet_is_refused():
    with pytest.raises(ParseError, match=r"2025-07: Reported Month Caseload Data: 0 text boxes headed 'Suppressed Counts' on the sheet; sheets with one: \['Report Cover'\]"):
        _parse(_base_rows(), boxes={1: [_box()]})  # on the cover alone
    with pytest.raises(ParseError, match=r"0 text boxes headed 'Suppressed Counts' on the sheet; sheets with one: \[\]"):
        _parse(_base_rows(), boxes={2: [[p for p in _box() if p != "Suppressed Counts"]]})  # the heading gone
    with pytest.raises(ParseError, match=r"2 text boxes headed 'Suppressed Counts' on the sheet"):
        _parse(_base_rows(), boxes={2: [_box(), _box()]})
    # Another text box on the sheet, without the heading, is not read; nor is one whose paragraph
    # only contains the words (the cover's "The suppressed total counts ... are included").
    assert len(_parse(_base_rows(), boxes={2: [["Special Information:", "SNAP Cases: 5"], _box()]})) == 30
    mention = ["Suppressed Counts are listed in the box below.", "SNAP Cases:     5", "SNAP Clients:   5"]
    assert [r.value for r in _parse(_base_rows(), boxes={2: [mention, _box()]}) if r.source_unit_id == "ma:suppressed"] == [0, 0]


@pytest.mark.parametrize("paras, message", [
    ([p for p in _box() if not p.startswith("SNAP Clients:")], r"0 lines start 'SNAP Clients:'"),
    ([*_box(), "SNAP Cases:     0"], r"2 lines start 'SNAP Cases:'"),
])
def test_a_box_without_one_line_for_each_figure_is_refused(paras, message):
    with pytest.raises(ParseError, match=r"Reported Month Caseload Data: the 'Suppressed Counts' box: " + message):
        _parse(_base_rows(), boxes={2: [paras]})


def test_the_raw_sheets_box_must_print_what_most_copies_print():
    # April 2024: one of six copies (City-Town Summary's) still printed March's 1,433 and 1,119.
    stale, current = _box("1,433", "1,119"), _box("1,354", "1,132")
    rows = _base_rows()
    sheets = ("Report Dashboard", "City-Town Summary", "County Summary", "Reported Month Caseload Data ")

    def withheld(*boxes):
        return read_withheld(_book(rows, sheets=sheets, boxes={n: [b] for n, b in zip(range(2, 6), boxes)}))

    assert withheld(current, stale, current, current) == {"CASES": 1354, "CLIENTS": 1132}
    with pytest.raises(ParseError, match=r"Reported Month Caseload Data: the 'Suppressed Counts' box: SNAP \{'CASES': 1433, 'CLIENTS': 1119\} is in 1 of the workbook's 4 copies of the box, not most"):
        withheld(current, current, current, stale)
    with pytest.raises(ParseError, match=r"is in 2 of the workbook's 4 copies"):
        withheld(current, current, stale, stale)  # half is not most
    # A copy whose figures cannot be read counts against the raw sheet's.
    with pytest.raises(ParseError, match=r"is in 2 of the workbook's 4 copies"):
        withheld(current, _box("n/a", "n/a"), stale, stale)


def test_the_census_list_must_hold_the_fourteen_counties(tmp_path):
    assert len(county_lookup(COUNTIES)) == 14 and county_lookup(COUNTIES)["DUKES"] == ("25007", "Dukes")
    short = tmp_path / "counties.txt"
    short.write_text("\n".join(COUNTIES.read_text().splitlines()[:-1]) + "\n")
    with pytest.raises(ParseError, match="13 Massachusetts counties"):
        county_lookup(short)


def test_parse_files_reads_one_file_a_month_from_january_2023():
    book = _book(_base_rows())
    dec = _book([[dt.datetime(2022, 12, 1), *r[1:]] for r in _base_rows()])
    rows = parse_files([("2025-07", book, "2026-12-04", "a"), ("2022-12", dec, "2026-12-04", "b")], COUNTIES)
    assert {r.month for r in rows} == {"2025-07"} and {r.vintage for r in rows} == {"2026-12-04"} and {r.raw_sha256 for r in rows} == {"a"}
    with pytest.raises(ParseError, match="two files for one month"):
        parse_files([("2025-07", book, "2026-12-04", "a"), ("2025-07", book, "2026-12-11", "b")], COUNTIES)
    with pytest.raises(ParseError, match="no workbook from 2023-01"):
        parse_files([("2022-12", dec, "2026-12-04", "b")], COUNTIES)


# --- the commands ----------------------------------------------------------------


def _rec(path: str, date: str, sha: str, at: str = "T00:00:00+00:00") -> FetchRecord:
    return FetchRecord(source_id="ma", url="u", fetched_at=date + at, fetch_date=date, path=path, sha256=sha, bytes=1, status=200,
                       content_type=None, etag=None, last_modified=None, stored=True, same_as=None, user_agent="t")


def test_archived_names_and_the_newest_copy():
    assert month_of_archived("2023-05_DTA_ZIPCODE_Report_MAY_2023.v1 1.xlsx") == "2023-05"
    for name in ("index.html", "DTA_ZIPCODE_Report_JUL_2025.xlsx", "2025-13_x.xlsx"):
        with pytest.raises(ValueError):
            month_of_archived(name)
    first = _rec("data/raw/ma/2026-12-04/2025-07_DTA_ZIPCODE_Report_JUL_2025.xlsx", "2026-12-04", "a")
    same = _rec(first.path, "2026-12-11", "a")  # a refetch that found the same bytes
    other = _rec("data/raw/ma/2026-12-04/2023-01_DTA_ZIPCODE_Report_JAN_2023.v2.xlsx", "2026-12-04", "b")
    newest, revised = newest_per_month([first, same, other])
    assert newest == {"2025-07": same, "2023-01": other} and revised == []
    reissue = _rec("data/raw/ma/2026-12-18/2025-07_DTA_ZIPCODE_Report_JUL_2025.v2.xlsx", "2026-12-18", "c")
    newest, revised = newest_per_month([first, same, reissue, other])
    assert newest["2025-07"] == reissue and revised == ["2025-07"]
