"""Massachusetts: the fetcher (the archived DTA list page, a mocked mass.gov) and the parser
(two archived workbooks with values read by eye, and small workbooks built here for each refusal)."""

import datetime as dt
import io
import json
from pathlib import Path

import httpx
import openpyxl
import pytest

from snap_panel.commands.ma import month_of_archived, newest_per_month
from snap_panel.fetch.archive import FetchRecord, read_log
from snap_panel.fetch.ma import INDEX_URL, MissingMonths, UnreadLinks, discover_reports, fetch_ma, links, months_through, served_name
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ma import BASE_HEADER, blank_below, county_lookup, parse_files, parse_workbook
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


def test_july_2025_counties_read_by_eye(july):
    for name, fips, cases, clients in JULY_2025_COUNTY_SUMMARY:
        hh, p = _one(july, f"ma:{fips}", "households"), _one(july, f"ma:{fips}", "persons")
        assert (hh.value, p.value) == (cases, clients), name
        # Named as the Census file names the county, less " County", not in the report's capitals.
        assert hh.source_unit_name == p.source_unit_name == name.title() and hh.county_fips == fips and hh.state_fips == "25"
    assert sum(r.value for r in july if r.measure == "households") == JULY_2025_GRAND_TOTAL[0]
    assert sum(r.value for r in july if r.measure == "persons") == JULY_2025_GRAND_TOTAL[1]
    assert len(july) == 28 and {r.measure for r in july} == {"households", "persons"}
    assert {r.month for r in july} == {"2025-07"} and {r.source_id for r in july} == {"ma"}
    check_unique(july)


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
    assert all(r.flags == ("omits_withheld",) and r.value is not None for r in [*july, *january])
    assert "suppressed" not in {f for r in [*july, *january] for f in r.flags}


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
    assert sum(r.value for r in january if r.measure == "households") == 646656
    assert sum(r.value for r in january if r.measure == "persons") == 1068558
    assert len(january) == 28 and {r.source_unit_id for r in january} == {f"ma:{fips}" for _, fips, _, _ in JULY_2025_COUNTY_SUMMARY}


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
    return rows


def _book(rows: list[list], header=BASE_HEADER + ("LOCAL_OFFICE",), sheets=("Reported Month Caseload Data ",), beside=None) -> bytes:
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
    return buf.getvalue()


def _parse(rows: list[list], month: str = "2025-07", **kw):
    return parse_workbook(_book(rows, **kw), month=month, vintage="2026-12-04", raw_sha256="x", county_codes_path=COUNTIES)


def _with(index: int, column: int, value) -> list[list]:
    rows = _base_rows()
    rows[index][column] = value
    return rows


def test_the_built_workbook_parses_and_other_programs_are_not_counted():
    rows = _parse(_base_rows())
    assert len(rows) == 28
    barnstable = [r for r in rows if r.source_unit_name == "Barnstable"]
    assert [(r.measure, r.value, r.flags) for r in barnstable] == [("households", 100, ()), ("persons", 150, ())]  # not 140 and 240
    # The layout before August 2023, without LOCAL_OFFICE, reads the same.
    assert [(r.value, r.flags) for r in _parse([r[:8] for r in _base_rows()], header=BASE_HEADER)] == [(r.value, r.flags) for r in rows]


def test_a_blank_count_is_left_out_and_flagged_on_its_own_measure():
    rows = _base_rows()
    rows.append([JULY_1, "SNAP", "TOWN 0", "CLOSED", "01000", NAMES[0], None, 12, "Some TAO - DTA"])  # cases withheld, clients printed
    rows.append([JULY_1, "SNAP", "TOWN 1", "CLOSED", "01001", NAMES[1], None, None, "Some TAO - DTA"])
    out = {(r.source_unit_name.upper(), r.measure): r for r in _parse(rows)}
    assert (out[NAMES[0], "households"].value, out[NAMES[0], "households"].flags) == (100, ("omits_withheld",))
    assert (out[NAMES[0], "persons"].value, out[NAMES[0], "persons"].flags) == (162, ())  # ACTIVE plus CLOSED, nothing withheld
    assert (out[NAMES[1], "households"].value, out[NAMES[1], "persons"].value) == (101, 151)
    assert out[NAMES[1], "households"].flags == out[NAMES[1], "persons"].flags == ("omits_withheld",)
    assert out[NAMES[2], "persons"].flags == ()
    assert FLAGS["omits_withheld"][0] == "series" and "suppressed" not in out[NAMES[1], "persons"].flags


def test_a_county_with_every_cell_blank_is_null_not_zero():
    out = {(r.source_unit_name.upper(), r.measure): r for r in _parse(_with(13, 6, None))}  # WORCESTER's only CASES cell
    assert (out["WORCESTER", "households"].value, out["WORCESTER", "households"].flags) == (None, ("suppressed",))
    assert (out["WORCESTER", "persons"].value, out["WORCESTER", "persons"].flags) == (163, ())


def test_a_stray_blank_cell_beside_the_table_is_read_past_and_a_filled_one_is_refused():
    assert len(_parse(_base_rows(), beside=" ")) == 28  # every workbook from January 2024 has a single space in P11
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
    with pytest.raises(ParseError, match=r"row 17: SNAP TOWN 3 ACTIVE 01003 repeats"):
        _parse(rows)


def test_a_county_with_no_snap_row_is_refused():
    with pytest.raises(ParseError, match=r"no SNAP row for \['NANTUCKET'\]"):
        _parse([r for r in _base_rows() if r[5] != "NANTUCKET"])
    with pytest.raises(ParseError, match=r"no SNAP row for \['BARNSTABLE'\]"):
        _parse(_with(0, 1, "EAEDC"))  # the county is in the table, under another program only


def test_a_data_row_after_a_blank_row_is_refused():
    rows = _base_rows()
    assert len(_parse([*rows, [None] * 9, [None] * 9])) == 28  # the sheets end in hundreds of blank rows
    with pytest.raises(ParseError, match=r"row 18: a data row after the blank row 17"):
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
    assert len(_parse(_base_rows(), sheets=("Reported Month Caseload Data",))) == 28  # with or without the trailing space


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
