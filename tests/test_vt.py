"""Vermont's fetcher against a mocked DCF SharePoint and Wayback: the feed, the month read from the page, the refusals, the rerun."""

import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch.archive import USER_AGENT, read_log, sha256_of
from snap_panel.fetch.vt import (
    LIVE_URL, SITE, VERSIONS_URL, RefusedBytes, VermontFetchError, fetch_vt, month_of_page, parse_versions, report_month,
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


def _client(*, live=DEC_2025, feed=None, bodies=None, status=200, requested=None):
    """DCF and Wayback: the live file, the feed, a body per version URL (default the fixture PDF), and two captures."""
    feed = feed if feed is not None else _feed([(22016, "43.0", len(DEC_2025)), (22528, "44.0", len(DEC_2025))])
    bodies = bodies or {}

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if requested is not None:
            requested.append((url, req.headers["user-agent"]))
        if status != 200:
            return httpx.Response(status)
        if url == LIVE_URL:
            return httpx.Response(200, content=live, headers={"content-type": "application/pdf"})
        if url == VERSIONS_URL:
            return httpx.Response(200, content=feed, headers={"content-type": "application/atom+xml"})
        if "/_vti_history/" in url:
            return httpx.Response(200, content=bodies.get(url, DEC_2025), headers={"content-type": "application/pdf"})
        if url.startswith("http://web.archive.org/cdx/"):
            return httpx.Response(200, content=CDX)
        if url.startswith("http://web.archive.org/web/"):
            return httpx.Response(200, content=DEC_2025)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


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
    bodies = {_vurl(22016): b"<html>error</html>"}
    with pytest.raises(VermontFetchError, match=r"_vti_history/22016/Shared%20Documents/ESD/Reports/3SqVT-County\.pdf: expected a PDF"):
        fetch_vt(raw_dir=raw, fetch_date=DAY, client=_client(bodies=bodies), pause=0)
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


def test_fetch_archives_live_feed_versions_and_captures_with_the_month_in_each_note(tmp_path):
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
        "vt/2026-12-04/wayback-cdx-vt.json",
    ]
    log = {r.url: r for r in read_log(raw / "fetch_log.jsonl")}
    assert log[LIVE_URL].note == "reports 2025-12"
    assert log[_vurl(22016)].note == "reports 2025-12; version 43.0, created 2026-01-01T12:00:00Z"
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
