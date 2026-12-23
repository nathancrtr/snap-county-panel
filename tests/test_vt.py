"""Vermont's fetcher against a mocked DCF SharePoint and Wayback: the feed, the month read from the page, the refusals, the rerun."""

import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch.archive import USER_AGENT, read_log, sha256_of
from snap_panel.fetch.vt import (
    LIVE_URL, SITE, VERSIONS_URL, RefusedBytes, VermontFetchError, fetch_vt, month_note, month_of_page, parse_versions, report_month,
)

FIXTURES = Path(__file__).parent / "fixtures" / "vt"
FEED = (FIXTURES / "versions.xml").read_bytes()
DEC_2025 = (FIXTURES / "version-43.0_3SqVT-County.pdf").read_bytes()
NOT_THE_REPORT = (Path(__file__).parent / "fixtures" / "al" / "2026-05_STAT0526.pdf").read_bytes()
FILE = "Shared Documents/ESD/Reports/3SqVT-County.pdf"
DAY = dt.date(2026, 12, 4)


def _vurl(vid: int) -> str:
    return f"{SITE}_vti_history/{vid}/Shared%20Documents/ESD/Reports/3SqVT-County.pdf"


def _feed(versions, *, updated="2026-12-04T04:34:47Z", url=None) -> bytes:
    """An Atom feed in the shape SharePoint serves, one entry per (id, label, length)."""
    entries = "".join(
        f'<entry><updated>{updated}</updated><content type="application/xml"><m:properties>'
        f'<d:Created m:type="Edm.DateTime">2026-0{i + 1}-01T12:00:00Z</d:Created><d:ID m:type="Edm.Int32">{vid}</d:ID>'
        f'<d:Length m:type="Edm.Int64">{length}</d:Length><d:Url>{url or f"_vti_history/{vid}/{FILE}"}</d:Url>'
        f"<d:VersionLabel>{label}</d:VersionLabel></m:properties></content></entry>"
        for i, (vid, label, length) in enumerate(versions)
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom" '
        'xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices" '
        'xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">'
        f"<updated>{updated}</updated>{entries}</feed>"
    ).encode()


CDX = json.dumps([
    ["timestamp", "original", "digest"],
    ["20250902005414", "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf", "A"],
    ["20251031190501", "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf", "B"],
    ["20251101000000", "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf.bak", "C"],
]).encode()


def _client(*, live=DEC_2025, feed=None, bodies=None, status=200, requested=None, cdx_failures=0, redirect=None):
    """DCF and Wayback: the live file, the feed, a body per version or capture URL (default the fixture PDF),
    and two captures. The CDX listing answers 503 `cdx_failures` times first; `redirect` is a URL
    answered with a 302 to the live file."""
    feed = feed if feed is not None else _feed([(22016, "43.0", len(DEC_2025)), (22528, "44.0", len(DEC_2025))])
    bodies = bodies or {}
    cdx_left = [cdx_failures]

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if requested is not None:
            requested.append((url, req.headers["user-agent"]))
        if status != 200:
            return httpx.Response(status)
        if url == redirect:
            return httpx.Response(302, headers={"location": LIVE_URL})
        if url == LIVE_URL:
            return httpx.Response(200, content=live, headers={"content-type": "application/pdf"})
        if url == VERSIONS_URL:
            return httpx.Response(200, content=feed, headers={"content-type": "application/atom+xml"})
        if "/_vti_history/" in url:
            return httpx.Response(200, content=bodies.get(url, DEC_2025), headers={"content-type": "application/pdf"})
        if url.startswith("http://web.archive.org/cdx/"):
            if cdx_left[0]:
                cdx_left[0] -= 1
                return httpx.Response(503)
            return httpx.Response(200, content=CDX)
        if url.startswith("http://web.archive.org/web/"):
            return httpx.Response(200, content=bodies.get(url, DEC_2025))
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)  # as fetch_vt makes its own


def _paths(raw: Path) -> list[str]:
    return sorted(str(p.relative_to(raw)) for p in raw.rglob("*") if p.is_file() and p.name != "fetch_log.jsonl")


# --- the feed and the page, from real files ---------------------------------------------------


def test_saved_feed_lists_ten_versions_with_stable_addresses():
    vs = parse_versions(FEED)
    assert [v.label for v in vs] == [f"{n}.0" for n in range(43, 53)]
    first = vs[0]
    assert (first.id, first.created, first.length) == (22016, "2026-01-20T15:58:44Z", 192650)
    assert first.url == _vurl(22016)
    assert first.filename == "version-43.0_3SqVT-County.pdf"
    assert (vs[-1].id, vs[-1].created, vs[-1].length) == (26624, "2026-11-03T13:13:09Z", 188988)


def test_month_is_read_from_the_page():
    # The page reads "By Vermont County for December 2025" (State Total 37783 households, 61409
    # recipients); the metadata title is "Microsoft Word - 2025-12.docx".
    assert report_month(DEC_2025, "u") == ("2025-12", "2025-12")


# --- refusals ------------------------------------------------------------------------------------


def test_bytes_that_are_not_a_pdf_are_refused_with_the_address():
    with pytest.raises(RefusedBytes, match="https://x/v.pdf: expected a PDF"):
        report_month(b"<html>Sorry, something went wrong</html>", "https://x/v.pdf")


def test_a_pdf_that_is_not_the_report_is_refused():
    with pytest.raises(RefusedBytes, match="https://x/al.pdf: the first page lacks the title"):
        report_month(NOT_THE_REPORT, "https://x/al.pdf")


def test_a_page_without_its_month_line_is_refused():
    text = "3SquaresVT\nHouseholds, Recipients and Benefits\nBy Vermont County for {}\nState Total 1 2 3 $4 100%"
    assert month_of_page(text.format("July 2025"), "", "u") == ("2025-07", None)
    for bad in ("Jul 2025", "July", "2025-07", "Julember 2025"):
        with pytest.raises(RefusedBytes, match="u: the first page has no 'By Vermont County"):
            month_of_page(text.format(bad), "", "u")


def test_a_broken_pdf_is_refused_with_the_address_not_the_pdf_librarys_error():
    with pytest.raises(RefusedBytes, match="https://x/v.pdf: not a readable PDF"):
        report_month(DEC_2025[:-3000], "https://x/v.pdf")


def test_the_note_says_when_the_metadata_title_names_another_month():
    text = "3SquaresVT\nHouseholds, Recipients and Benefits\nBy Vermont County for July 2025"
    month, meta = month_of_page(text, "Microsoft Word - 2025-06.docx", "u")
    assert (month, meta) == ("2025-07", "2025-06")
    assert month_note(month, meta) == "reports 2025-07 (the metadata title names 2025-06)"
    assert month_note("2025-07", "2025-07") == "reports 2025-07"


@pytest.mark.parametrize("feed, message", [
    (b"<html><body>Sign in</body></html>", "expected an Atom feed"),
    (b"not xml", "not XML"),
    (_feed([]), "lists no versions"),
    (_feed([(22016, "43.0", 1)]).replace(b"<d:Length", b"<d:Size").replace(b"</d:Length>", b"</d:Size>"), r"lacks \['Length'\]"),
    (_feed([(22017, "43.0", 1)]), "not 512 x major"),
    (_feed([(22016, "43", 1)]), "label '43'"),
    (_feed([(22016, "43.0", 1)], url="_vti_history/22016/Shared Documents/ESD/Reports/3SqVT-District.pdf"), "is at"),
    (_feed([(22016, "43.0", 1), (22016, "43.0", 1)]), "lists a version twice"),
    (_feed([(22016, "43.0", 1)]).replace(b"2026-01-01T12:00:00Z", b"January"), "was created 'January'"),
])
def test_a_feed_of_another_shape_is_refused(feed, message):
    with pytest.raises(RefusedBytes, match=message):
        parse_versions(feed, "https://feed")


def test_a_bad_feed_stops_the_run_after_the_live_file_is_kept(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="expected an Atom feed"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(feed=b"<html/>"), pause=0)
    assert _paths(raw) == ["vt/2026-12-04/3SqVT-County.pdf"]


def test_a_version_that_is_not_the_report_is_not_stored_and_the_run_raises_after_the_rest(tmp_path):
    raw = tmp_path / "data" / "raw"
    junk = b"<html>error</html>"
    feed = _feed([(22016, "43.0", len(junk)), (22528, "44.0", len(DEC_2025))])  # the feed's length agrees, the body is not a PDF
    with pytest.raises(VermontFetchError, match=r"_vti_history/22016/Shared%20Documents/ESD/Reports/3SqVT-County\.pdf: expected a PDF"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(feed=feed, bodies={_vurl(22016): junk}), pause=0)
    assert _paths(raw) == ["vt/2026-12-04/3SqVT-County.pdf", "vt/2026-12-04/version-44.0_3SqVT-County.pdf", "vt/2026-12-04/versions.xml"]


def test_a_refusal_of_the_project_agent_stops_the_run_without_trying_another(tmp_path):
    raw = tmp_path / "data" / "raw"
    requested = []
    with pytest.raises(httpx.HTTPStatusError) as e:
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(status=403, requested=requested), pause=0)
    assert e.value.response.status_code == 403
    assert requested == [(LIVE_URL, USER_AGENT)]
    assert not raw.exists() or _paths(raw) == []


# --- a whole fetch, and the rerun ----------------------------------------------------------------


@pytest.fixture
def listed_at_110412(monkeypatch):
    """The Wayback listing's name carries the time it was asked for."""
    monkeypatch.setattr("snap_panel.fetch.wayback._now", lambda: dt.datetime(2026, 12, 4, 11, 4, 12, tzinfo=dt.timezone.utc))


def test_fetch_archives_live_feed_versions_and_captures_with_the_month_in_each_note(listed_at_110412, tmp_path):
    raw = tmp_path / "data" / "raw"
    requested = []
    fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(requested=requested), wayback=True, pause=0)
    assert {ua for _, ua in requested} == {USER_AGENT}
    assert _paths(raw) == [
        "vt/2025-09-02/20250902005414_3SqVT-County.pdf",
        "vt/2025-10-31/20251031190501_3SqVT-County.pdf",
        "vt/2026-12-04/3SqVT-County.pdf",
        "vt/2026-12-04/version-43.0_3SqVT-County.pdf",
        "vt/2026-12-04/version-44.0_3SqVT-County.pdf",
        "vt/2026-12-04/versions.xml",
        "vt/2026-12-04/wayback-cdx-vt-110412Z.json",
    ]
    log = {r.url: r for r in read_log(raw / "fetch_log.jsonl")}
    assert log[LIVE_URL].note == "reports 2025-12"
    assert log[_vurl(22016)].note == "reports 2025-12; version 43.0, created 2026-01-01T12:00:00Z"
    # The parser ranks a version by the created time this note keeps.
    assert vt.created_in_note("version-43.0_3SqVT-County.pdf", log[_vurl(22016)].note) == "2026-01-01T12:00:00Z"
    assert log[VERSIONS_URL].note == "lists versions 43.0, 44.0"
    assert log["http://web.archive.org/web/20250902005414id_/https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf"].note == "reports 2025-12"
    assert not any(".bak" in u for u, _ in requested)


def test_a_rerun_stores_nothing_and_asks_only_for_the_live_file_feed_and_listing(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(), wayback=True, pause=0)
    before = _paths(raw)
    requested = []
    # The feed's bytes differ on every request (its <updated> is the time asked); its versions do not.
    feed = _feed([(22016, "43.0", len(DEC_2025)), (22528, "44.0", len(DEC_2025))], updated="2026-12-11T07:00:00Z")
    recs = fetch_vt(raw_dir=raw, fetch_date=dt.date(2026, 12, 11), client=_client(feed=feed, requested=requested), wayback=True, pause=0)
    assert _paths(raw) == before
    assert [u for u, _ in requested] == [LIVE_URL, VERSIONS_URL, requested[2][0]]
    assert requested[2][0].startswith("http://web.archive.org/cdx/")
    assert [r.stored for r in recs] == [False, False]


def test_a_new_version_stores_the_feed_and_asks_only_for_that_version(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(), pause=0)
    requested = []
    feed = _feed([(22016, "43.0", len(DEC_2025)), (22528, "44.0", len(DEC_2025)), (23040, "45.0", len(DEC_2025))])
    fetch_vt(raw_dir=raw, fetch_date=dt.date(2026, 12, 11), client=_client(feed=feed, requested=requested), pause=0)
    assert [u for u, _ in requested] == [LIVE_URL, VERSIONS_URL, _vurl(23040)]
    assert sorted(p.name for p in (raw / "vt" / "2026-12-11").iterdir()) == ["version-45.0_3SqVT-County.pdf", "versions.xml"]


def test_fixture_sidecars_match_the_files():
    for sidecar in FIXTURES.glob("*.json"):
        meta = json.loads(sidecar.read_text())
        data = (FIXTURES / Path(meta["from_archive"]).name).read_bytes()
        assert sha256_of(data) == meta["raw_sha256"], sidecar.name


# --- refusals that do not stop the run, the listing's retries, size and redirects ----------------


def test_a_junk_live_file_does_not_stop_the_versions(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(VermontFetchError, match=r"Reports/3SqVT-County\.pdf: expected a PDF"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(live=b"<html>Down for maintenance</html>"), pause=0)
    assert _paths(raw) == ["vt/2026-12-04/version-43.0_3SqVT-County.pdf", "vt/2026-12-04/version-44.0_3SqVT-County.pdf", "vt/2026-12-04/versions.xml"]


CAPTURE_1 = "http://web.archive.org/web/20250902005414id_/https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Reports/3SqVT-County.pdf"


def test_a_refused_capture_is_reported_and_the_other_kept(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(VermontFetchError, match=r"web/20250902005414id_/.*: expected a PDF"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(bodies={CAPTURE_1: b"<html>Wayback error</html>"}), wayback=True, pause=0)
    assert "vt/2025-10-31/20251031190501_3SqVT-County.pdf" in _paths(raw)
    assert not (raw / "vt" / "2025-09-02").exists()


def test_the_wayback_listing_is_tried_three_times(listed_at_110412, tmp_path):
    raw = tmp_path / "data" / "raw"
    requested = []
    fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(cdx_failures=2, requested=requested), wayback=True, pause=0)
    assert sum(u.startswith("http://web.archive.org/cdx/") for u, _ in requested) == 3
    assert "vt/2026-12-04/wayback-cdx-vt-110412Z.json" in _paths(raw)
    with pytest.raises(httpx.HTTPStatusError):
        fetch_vt(raw_dir=tmp_path / "other" / "data" / "raw", fetch_date=DAY, client=_client(cdx_failures=3), wayback=True, pause=0)


def test_a_version_of_another_size_than_the_feed_lists_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    # The fixture with its last 10 bytes cut still reads as December 2025; only the size gives it away.
    assert report_month(DEC_2025[:-10], "u") == ("2025-12", "2025-12")
    with pytest.raises(VermontFetchError, match=rf"_vti_history/22016/.*: {len(DEC_2025) - 10} bytes where the feed lists {len(DEC_2025)}"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(bodies={_vurl(22016): DEC_2025[:-10]}), pause=0)
    assert "vt/2026-12-04/version-43.0_3SqVT-County.pdf" not in _paths(raw)
    assert "vt/2026-12-04/version-44.0_3SqVT-County.pdf" in _paths(raw)


def test_a_version_answered_by_a_redirect_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(VermontFetchError, match=r"_vti_history/22016/.*: redirected to https://outside"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(redirect=_vurl(22016)), pause=0)
    assert "vt/2026-12-04/version-43.0_3SqVT-County.pdf" not in _paths(raw)
    assert "vt/2026-12-04/version-44.0_3SqVT-County.pdf" in _paths(raw)


def test_a_feed_answered_by_a_redirect_stops_the_run(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="Versions: redirected to"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(redirect=VERSIONS_URL), pause=0)
    assert _paths(raw) == ["vt/2026-12-04/3SqVT-County.pdf"]


# --- the parser ------------------------------------------------------------------------------------

from snap_panel.commands import vt as vt_commands  # noqa: E402
from snap_panel.parse import vt  # noqa: E402
from snap_panel.parse.common import ParseError, check_unique  # noqa: E402

JUL_2025 = (FIXTURES / "20250902005414_3SqVT-County.pdf").read_bytes()
CENSUS = Path(__file__).parent / "fixtures" / "census" / "national_county2020_vt.txt"
ROWS = vt.expected_rows(vt.county_names(CENSUS))


def _text(data: bytes) -> tuple[str, str]:
    import io

    import pdfplumber

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return pdf.pages[0].extract_text(), pdf.metadata["Title"]


JUL_TEXT, JUL_TITLE = _text(JUL_2025)
JUL_TABLE = vt.read_pdf(JUL_2025, "jul", ROWS)[1]


def _read(text: str = JUL_TEXT, title: str = JUL_TITLE):
    return vt.read_page(text, title, "label", ROWS)


def test_the_july_2025_capture_reads_as_printed():
    # Read by eye from the rendered page: "By Vermont County for July 2025"; ADDISON COUNTY 1554 2505
    # 695 $472,455; ESSEX COUNTY 591 980 280 $175,777; WINDSOR COUNTY 3284 5442 1578 $1,030,535;
    # UNKNOWN COUNTY 113 220 84 $41,563; State Total 38759 63852 18689 $12,379,870.
    month, table = vt.read_pdf(JUL_2025, "jul", ROWS)
    assert month == "2025-07"
    assert table["ADDISON COUNTY"] == (1554, 2505, 695, 472455)
    assert table["ESSEX COUNTY"] == (591, 980, 280, 175777)
    assert table["WINDSOR COUNTY"] == (3284, 5442, 1578, 1030535)
    assert table["UNKNOWN COUNTY"] == (113, 220, 84, 41563)
    assert table["State Total"] == (38759, 63852, 18689, 12379870)
    assert list(table) == list(ROWS) and len(ROWS) == 16


def test_the_december_2025_version_reads_as_printed():
    # Read by eye: "By Vermont County for December 2025"; ADDISON COUNTY 1498 2384 657 $447,068;
    # GRAND ISLE COUNTY 435 795 268 $149,039; UNKNOWN COUNTY 69 109 26 $25,172; State Total 37783
    # 61409 17698 $12,093,382.
    month, table = vt.read_pdf(DEC_2025, "dec", ROWS)
    assert month == "2025-12"
    assert table["ADDISON COUNTY"] == (1498, 2384, 657, 447068)
    assert table["GRAND ISLE COUNTY"] == (435, 795, 268, 149039)
    assert table["UNKNOWN COUNTY"] == (69, 109, 26, 25172)
    assert table["State Total"] == (37783, 61409, 17698, 12093382)


def _copy(data: bytes, name: str, date: str, at: str | None = None) -> vt.Copy:
    """at: a version's created time or the live file's fetch time, noon of `date` where not given;
    a capture's time is in its name."""
    at = at or f"{date}T12:00:00Z"
    return vt.Copy(name=name, data=data, fetch_date=date, sha256=sha256_of(data),
                   created=at if name.startswith("version-") else None, fetched_at=at if name == vt.LIVE_NAME else None)


TWO = [_copy(JUL_2025, "20250902005414_3SqVT-County.pdf", "2025-09-02"),
       _copy(DEC_2025, "version-43.0_3SqVT-County.pdf", "2026-12-04", "2026-01-20T15:58:44Z")]
BETWEEN = ("2025-08", "2025-09", "2025-10", "2025-11")


def test_rows_units_flags_and_the_absent_months():
    rows, revised = vt.parse_copies(TWO, county_codes_path=CENSUS, first_month="2025-07", absent_months=BETWEEN)
    check_unique(rows)
    assert revised == []
    assert len(rows) == 6 * 16 * 4  # July to December 2025, 16 rows, four measures
    by = {(r.source_unit_id, r.month, r.measure): r for r in rows}
    addison = by[("vt:50001", "2025-07", "households")]
    assert (addison.county_fips, addison.source_unit_name, addison.value, addison.flags) == ("50001", "ADDISON COUNTY", 1554, ())
    assert (addison.vintage, addison.raw_sha256) == ("2025-09-02", sha256_of(JUL_2025))
    assert by[("vt:50027", "2025-12", "persons_children")].value == 1460  # WINDSOR COUNTY's Children Under 18, read by eye
    unknown = by[("vt:unknown", "2025-07", "persons")]
    assert (unknown.county_fips, unknown.value, unknown.flags) == (None, 220, ())
    state = by[("vt:state", "2025-12", "benefits_usd")]
    assert (state.county_fips, state.value, state.flags) == (None, 12093382, ("state_total",))
    # A month no copy reports: null, not_reported on every row, no file cited.
    gap = [r for r in rows if r.month == "2025-10"]
    assert len(gap) == 64 and all(r.value is None and "not_reported" in r.flags and r.raw_sha256 is None for r in gap)
    assert by[("vt:state", "2025-10", "persons")].flags == ("state_total", "not_reported")
    assert {r.vintage for r in gap} == {"2026-12-04"}


def test_the_census_file_must_list_fourteen_counties(tmp_path):
    short = tmp_path / "codes.txt"
    short.write_text("\n".join(CENSUS.read_text().splitlines()[:-1]) + "\n")
    with pytest.raises(ParseError, match="13 Vermont counties, expected 14"):
        vt.county_names(short)


# The page's refusals, each on the July 2025 page's own text with one thing changed.


def test_a_changed_title_is_refused():
    with pytest.raises(ParseError, match="the page begins"):
        _read(JUL_TEXT.replace("3SquaresVT", "3SquaresVT Report", 1))


def test_a_page_without_its_month_line_is_refused_by_the_parser():
    for bad in ("By Vermont County for Jul 2025", "By Vermont County for July", "By Vermont County for Julember 2025", "By Vermont District for July 2025"):
        with pytest.raises(ParseError, match="line 3 is"):
            _read(JUL_TEXT.replace("By Vermont County for July 2025", bad))


def test_the_metadata_title_must_name_the_pages_month():
    assert _read()[0] == "2025-07" and JUL_TITLE == "Microsoft Word - 2025-07.docx"
    for title in ("Microsoft Word - 2025-06.docx", "", "3SVT County.xlsx"):
        with pytest.raises(ParseError, match="the page reports 2025-07 and the PDF's metadata title is"):
            _read(title=title)


def test_a_changed_header_is_refused():
    with pytest.raises(ParseError, match="header changed"):
        _read(JUL_TEXT.replace("Households Recipients Under 18", "Households Persons Under 18"))


def test_a_moved_or_unknown_row_is_refused():
    swapped = JUL_TEXT.replace("ADDISON COUNTY", "@@").replace("BENNINGTON COUNTY", "ADDISON COUNTY").replace("@@", "BENNINGTON COUNTY")
    with pytest.raises(ParseError, match="expected row 'ADDISON COUNTY', found 'BENNINGTON COUNTY 1554"):
        _read(swapped)
    with pytest.raises(ParseError, match="expected row 'ESSEX COUNTY', found 'ESSEX TOWN"):
        _read(JUL_TEXT.replace("ESSEX COUNTY", "ESSEX TOWN"))


def test_a_missing_or_extra_row_is_refused():
    lines = JUL_TEXT.splitlines()
    unknown = next(i for i, line in enumerate(lines) if line.startswith("UNKNOWN COUNTY"))
    with pytest.raises(ParseError, match="expected 16 rows and then"):
        _read("\n".join(lines[:unknown] + lines[unknown + 1:]))
    with pytest.raises(ParseError, match="expected 16 rows and then"):
        _read("\n".join(lines[:unknown + 2] + ["OUT OF STATE 1 1 0 $100 0%"] + lines[unknown + 2:]))


def test_a_figure_that_is_not_a_count_is_refused():
    for bad in ("ADDISON COUNTY 1,55 2505", "ADDISON COUNTY 15S4 2505", "ADDISON COUNTY -1554 2505"):
        with pytest.raises(ParseError, match="ADDISON COUNTY"):
            _read(JUL_TEXT.replace("ADDISON COUNTY 1554 2505", bad))
    with pytest.raises(ParseError, match="not counts and dollars"):
        _read(JUL_TEXT.replace("$472,455", "472,455"))
    with pytest.raises(ParseError, match="not counts and dollars"):
        _read(JUL_TEXT.replace("$472,455", "$472,45"))


def test_rows_that_miss_the_state_total_are_refused():
    with pytest.raises(ParseError, match="the 15 rows' persons sum to 63853, State Total prints 63852"):
        _read(JUL_TEXT.replace("ESSEX COUNTY 591 980", "ESSEX COUNTY 591 981"))
    with pytest.raises(ParseError, match="the 15 rows' benefits_usd sum to 12379871"):
        _read(JUL_TEXT.replace("$175,777", "$175,778"))


def test_a_file_that_is_no_one_page_pdf_is_refused():
    with pytest.raises(ParseError, match="not a PDF"):
        vt.read_pdf(b"<html>gone</html>", "x", ROWS)
    with pytest.raises(ParseError, match="pages; the report is one"):
        vt.read_pdf(NOT_THE_REPORT, "x", ROWS)


# Which copy of a month is read. The tables below stand in for what read_pdf returns.


def _fake_reads(monkeypatch, reads: dict[bytes, tuple[str, int]]):
    """Each copy's bytes -> (month, households of Addison); every other cell is July 2025's."""
    base = JUL_TABLE

    def fake(data, label, rows_expected):
        month, households = reads[data]
        table = dict(base)
        table["ADDISON COUNTY"] = (households, *base["ADDISON COUNTY"][1:])
        return month, table

    monkeypatch.setattr(vt, "read_pdf", fake)


def _parse(copies, **kw):
    kw.setdefault("first_month", "2025-07")
    kw.setdefault("absent_months", ())
    return vt.parse_copies(copies, county_codes_path=CENSUS, **kw)


def _addison(rows, month):
    return next(r.value for r in rows if r.source_unit_id == "vt:50001" and r.month == month and r.measure == "households")


def test_the_version_created_later_is_read(monkeypatch):
    _fake_reads(monkeypatch, {b"a": ("2025-07", 1), b"b": ("2025-07", 2)})
    copies = [_copy(b"b", "version-45.0_3SqVT-County.pdf", "2026-12-04", "2026-04-13T02:49:12Z"),
              _copy(b"a", "version-44.1_3SqVT-County.pdf", "2026-12-11", "2026-03-20T09:00:00Z")]
    rows, revised = _parse(copies)
    assert _addison(rows, "2025-07") == 2 and revised == ["2025-07"]


def test_the_live_file_ranks_above_the_versions_created_before_it_was_fetched(monkeypatch):
    # The live file fetched on 2026-12-04 was the current file then, newer than every version created
    # before; version 53.0, created on 2026-12-08 and archived a week later, is newer than it.
    _fake_reads(monkeypatch, {b"live": ("2025-07", 3), b"v52": ("2025-07", 2), b"v53": ("2025-07", 4)})
    live = _copy(b"live", "3SqVT-County.pdf", "2026-12-04", "2026-12-04T04:50:10+00:00")
    v52 = _copy(b"v52", "version-52.0_3SqVT-County.pdf", "2026-12-04", "2026-11-03T13:13:09Z")
    assert _addison(_parse([live, v52])[0], "2025-07") == 3
    assert _addison(_parse([v52, live])[0], "2025-07") == 3
    v53 = _copy(b"v53", "version-53.0_3SqVT-County.pdf", "2026-12-11", "2026-12-08T15:00:00Z")
    assert _addison(_parse([v53, live, v52])[0], "2025-07") == 4


def test_a_capture_ranks_as_the_file_current_when_it_was_taken(monkeypatch):
    # Of two captures, the later; a version created after both outranks them, one created before
    # them does not.
    _fake_reads(monkeypatch, {b"c1": ("2025-07", 1), b"c2": ("2025-07", 2), b"v": ("2025-07", 5), b"old": ("2025-07", 0)})
    c1 = _copy(b"c1", "20250902005414_3SqVT-County.pdf", "2025-09-02")
    c2 = _copy(b"c2", "20250910000000_3SqVT-County.pdf", "2025-09-10")
    assert _addison(_parse([c2, c1])[0], "2025-07") == 2
    v = _copy(b"v", "version-40.0_3SqVT-County.pdf", "2026-12-04", "2025-09-15T10:00:00Z")
    assert _addison(_parse([c2, v, c1])[0], "2025-07") == 5
    old = _copy(b"old", "version-39.0_3SqVT-County.pdf", "2026-12-04", "2025-08-20T10:00:00Z")
    assert _addison(_parse([old, c2, c1])[0], "2025-07") == 2


def test_a_capture_taken_earlier_on_the_day_a_revision_is_archived_does_not_outrank_it(monkeypatch):
    # The review's case: DCF revises October 2026 on 2027-01-05 at 10:00, uploads November later,
    # and the fetch that day archives the revision as version 53.0; a Wayback capture taken at
    # midnight that day holds the first October. Ranked by the day each was archived, the capture
    # won; ranked by when each was the current file, the revision does.
    _fake_reads(monkeypatch, {b"first": ("2025-07", 36606), b"revised": ("2025-07", 36613)})
    capture = _copy(b"first", "20270105000000_3SqVT-County.pdf", "2027-01-05")
    v53 = _copy(b"revised", "version-53.0_3SqVT-County.pdf", "2027-01-05", "2027-01-05T10:00:00Z")
    rows, revised = _parse([capture, v53])
    assert _addison(rows, "2025-07") == 36613 and revised == ["2025-07"]
    # A capture taken after the revision was created holds it or a later one, and ranks above it.
    _fake_reads(monkeypatch, {b"later": ("2025-07", 36620), b"revised": ("2025-07", 36613)})
    assert _addison(_parse([_copy(b"later", "20270105120000_3SqVT-County.pdf", "2027-01-05"), v53])[0], "2025-07") == 36620


def test_two_copies_that_rank_alike_and_differ_are_refused(monkeypatch):
    # Two versions SharePoint lists as created at the same instant.
    _fake_reads(monkeypatch, {b"a": ("2025-07", 1), b"b": ("2025-07", 2), b"c": ("2025-07", 1)})
    a = _copy(b"a", "version-44.0_3SqVT-County.pdf", "2026-12-04", "2026-03-10T18:49:31Z")
    with pytest.raises(ParseError, match="2025-07: .* rank alike and print it differently"):
        _parse([a, _copy(b"b", "version-44.1_3SqVT-County.pdf", "2026-12-04", "2026-03-10T18:49:31Z")])
    # Alike and the same: no refusal and nothing revised.
    assert _parse([a, _copy(b"c", "version-44.1_3SqVT-County.pdf", "2026-12-04", "2026-03-10T18:49:31Z")])[1] == []


def test_a_version_and_a_capture_of_the_same_second_rank_the_version_higher(monkeypatch):
    # The site's own record of the file over a copy taken of it, whichever is listed first.
    _fake_reads(monkeypatch, {b"cap": ("2025-07", 36606), b"ver": ("2025-07", 36613)})
    capture = _copy(b"cap", "20270105100000_3SqVT-County.pdf", "2027-01-05")
    version = _copy(b"ver", "version-53.0_3SqVT-County.pdf", "2027-01-05", "2027-01-05T10:00:00Z")
    for copies in ([capture, version], [version, capture]):
        rows, revised = _parse(copies)
        assert _addison(rows, "2025-07") == 36613 and revised == ["2025-07"]


def test_a_live_file_and_a_capture_of_the_same_second_that_differ_are_refused(monkeypatch):
    _fake_reads(monkeypatch, {b"cap": ("2025-07", 36606), b"live": ("2025-07", 36613), b"same": ("2025-07", 36606)})
    capture = _copy(b"cap", "20261204045010_3SqVT-County.pdf", "2026-12-04")
    with pytest.raises(ParseError, match="2025-07: .* rank alike and print it differently"):
        _parse([capture, _copy(b"live", "3SqVT-County.pdf", "2026-12-04", "2026-12-04T04:50:10+00:00")])
    assert _parse([capture, _copy(b"same", "3SqVT-County.pdf", "2026-12-04", "2026-12-04T04:50:10+00:00")])[1] == []


def test_a_copy_with_no_time_to_rank_it_by_is_refused(monkeypatch):
    _fake_reads(monkeypatch, {b"a": ("2025-07", 1)})
    for copy, message in [
        (vt.Copy("version-44.0_3SqVT-County.pdf", b"a", "2026-12-04", "x"), "a version with no created time"),
        (vt.Copy("3SqVT-County.pdf", b"a", "2026-12-04", "x"), "the live file with no fetch time"),
        (vt.Copy("version-44.0_3SqVT-County.pdf", b"a", "2026-12-04", "x", created="2026-03-10"), "is not a time in UTC"),
    ]:
        with pytest.raises(ParseError, match=message):
            _parse([copy])


def test_a_versions_created_time_is_read_from_its_log_note():
    note = "reports 2025-12; version 43.0, created 2026-01-20T15:58:44Z"
    assert vt.created_in_note("version-43.0_3SqVT-County.pdf", note) == "2026-01-20T15:58:44Z"
    assert vt.created_in_note("3SqVT-County.pdf", "reports 2026-10") is None
    assert vt.created_in_note("20250902005414_3SqVT-County.pdf", "reports 2025-07") is None
    for name, bad in [("version-44.0_3SqVT-County.pdf", note), ("version-43.0_3SqVT-County.pdf", "reports 2025-12"),
                      ("version-43.0_3SqVT-County.pdf", None)]:
        with pytest.raises(ParseError, match="does not give the version's created time"):
            vt.created_in_note(name, bad)


def test_a_file_of_another_name_is_refused():
    with pytest.raises(ParseError, match="3SqVT-District.pdf: neither the live file, a version nor a Wayback capture"):
        _parse([_copy(DEC_2025, "3SqVT-District.pdf", "2026-12-04")])


def test_an_absent_month_must_be_named_and_a_named_month_absent(monkeypatch):
    _fake_reads(monkeypatch, {b"a": ("2025-07", 1), b"b": ("2025-09", 1)})
    copies = [_copy(b"a", "version-1.0_3SqVT-County.pdf", "2026-12-04"), _copy(b"b", "version-2.0_3SqVT-County.pdf", "2026-12-04")]
    # A month skipped: the message names it and says what to edit once the copy is confirmed lost.
    with pytest.raises(ParseError) as e:
        _parse(copies)
    assert str(e.value) == (
        "no archived copy reports 2025-08, between the first and the latest month the copies report (2025-07 to 2025-09), and "
        "ABSENT_MONTHS does not name it. Look for a copy (the SharePoint version history keeps ten versions; the Wayback Machine "
        "may have one). Once someone has confirmed the copy is lost, add 2025-08 to ABSENT_MONTHS in src/snap_panel/parse/vt.py, "
        "and to docs/sources/vt.md (section 5 and In brief).")
    assert len(_parse(copies, absent_months=("2025-08",))[0]) == 3 * 16 * 4
    # A named month a copy now reports.
    _fake_reads(monkeypatch, {b"a": ("2025-07", 1), b"b": ("2025-09", 1), b"c": ("2025-08", 1)})
    with pytest.raises(ParseError, match=r"ABSENT_MONTHS in src/snap_panel/parse/vt.py names 2025-08, which an archived copy now reports; "
                                         r"take it out of the list"):
        _parse(copies + [_copy(b"c", "version-3.0_3SqVT-County.pdf", "2026-12-04")], absent_months=("2025-08",))


def test_a_named_month_outside_the_window_is_refused(monkeypatch):
    # The list names only months between the first and the latest month the copies report: a month
    # is known lost only once a later one is archived, and the archive only grows.
    _fake_reads(monkeypatch, {b"a": ("2025-07", 1), b"b": ("2025-09", 1)})
    copies = [_copy(b"a", "version-1.0_3SqVT-County.pdf", "2026-12-04"), _copy(b"b", "version-2.0_3SqVT-County.pdf", "2026-12-04")]
    for named in (("2025-08", "2025-10"), ("2025-06", "2025-08")):
        with pytest.raises(ParseError, match=r"names 2025-(10|06), which is not a month the copies leave out between 2025-07 and 2025-09"):
            _parse(copies, absent_months=named)


def test_the_window_starts_at_the_first_month_reported(monkeypatch):
    _fake_reads(monkeypatch, {b"a": ("2025-07", 1)})
    copies = [_copy(b"a", "version-1.0_3SqVT-County.pdf", "2026-12-04")]
    with pytest.raises(ParseError, match="the archived copies start at 2025-07, not FIRST_MONTH 2025-06"):
        _parse(copies, first_month="2025-06")
    with pytest.raises(ParseError, match="the archived copies start at 2025-07, not FIRST_MONTH 2025-08"):
        _parse(copies, first_month="2025-08")
    with pytest.raises(ParseError, match="no Vermont report to read"):
        _parse([])


def test_absent_months_are_the_gaps_in_the_window():
    # The twenty-five months from April 2023 to October 2026 that no archived copy reports, and the
    # count the page's sentence about the series gives.
    import yaml

    from snap_panel.site.commands import NOTES_PATH

    window = vt._months_through(vt.FIRST_MONTH, "2026-10")
    assert (len(window), len(vt.ABSENT_MONTHS)) == (43, 25) and set(vt.ABSENT_MONTHS) < set(window)
    assert f"{len(vt.ABSENT_MONTHS)} of the {len(window)} months from April 2023 to October 2026" in yaml.safe_load(NOTES_PATH.read_text())["vt"]["series"]


def test_parse_reads_every_archived_copy_once(tmp_path, monkeypatch):
    # The fetch log of 2026-12-04 in small: a capture, a version, the live file and a rerun's line for
    # the unchanged live file (stored: false, the same path). Each archived file is read once.
    raw = tmp_path / "data" / "raw"
    log = []
    for data, rel, date, stored, note in [
        (JUL_2025, "vt/2025-09-02/20250902005414_3SqVT-County.pdf", "2025-09-02", True, "reports 2025-07"),
        (DEC_2025, "vt/2026-12-04/version-43.0_3SqVT-County.pdf", "2026-12-04", True, "reports 2025-12; version 43.0, created 2026-01-20T15:58:44Z"),
        (DEC_2025, "vt/2026-12-04/3SqVT-County.pdf", "2026-12-04", True, "reports 2025-12"),
        (DEC_2025, "vt/2026-12-04/3SqVT-County.pdf", "2026-12-11", False, "reports 2025-12"),
    ]:
        path = raw / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        log.append({"source_id": "vt", "url": "https://x/" + rel, "path": f"data/raw/{rel}", "sha256": sha256_of(data),
                    "fetch_date": date, "fetched_at": f"{date}T00:00:00Z", "status": 200, "bytes": len(data), "stored": stored,
                    "content_type": "application/pdf", "etag": None, "last_modified": None, "same_as": None if stored else f"data/raw/{rel}",
                    "user_agent": USER_AGENT, "note": note})
    (raw / "fetch_log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in log))
    monkeypatch.setattr(vt_commands, "RAW_DIR", raw)
    monkeypatch.setattr(vt_commands, "REPO_ROOT", tmp_path)
    seen = {}

    def fake_parse(copies):
        seen["copies"] = copies
        return [], []

    monkeypatch.setattr(vt, "parse_copies", fake_parse)
    monkeypatch.setattr(vt_commands, "report", lambda source_id, rows: 0)
    assert vt_commands.parse(None) == 0
    assert [(c.name, c.fetch_date, c.created, c.fetched_at) for c in seen["copies"]] == [
        ("20250902005414_3SqVT-County.pdf", "2025-09-02", None, "2025-09-02T00:00:00Z"),
        ("3SqVT-County.pdf", "2026-12-04", None, "2026-12-04T00:00:00Z"),  # the line that stored it, not the rerun's
        ("version-43.0_3SqVT-County.pdf", "2026-12-04", "2026-01-20T15:58:44Z", "2026-12-04T00:00:00Z")]
