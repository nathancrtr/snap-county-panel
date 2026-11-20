import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch.archive import archive, read_log
from snap_panel.fetch.in_ import INDEX_URL, FetchIncomplete, discover, fetch_in
from snap_panel.fetch.tx import DASHBOARD_CSV_URL, fetch_tx
from snap_panel.fetch.wayback import CDX_FIELDS, PDF, RefusedBytes, archive_captures, parse_cdx

FIX = Path(__file__).parent / "fixtures"
IN_INDEX = FIX / "in" / "index.html"
PDF_BYTES = b"%PDF-1.7\n"
HTML_BYTES = b"<!DOCTYPE html><html>Access Denied</html>"


def _cdx(*rows) -> str:
    return json.dumps([CDX_FIELDS, *[list(r) for r in rows]])


def test_discover_from_archived_index():
    county, statewide = discover(IN_INDEX.read_text(encoding="utf-8"))
    assert len(county) == 92 and len(statewide) == 30
    # Read by eye on the page: the county link for St. Joseph, and the newest statewide report.
    assert "https://www.in.gov/fssa/dfr/files/MMR-Saint%20Joseph-en-us.pdf" in county
    assert "https://www.in.gov/fssa/dfr/files/June2026MMR-Statewide.pdf" in statewide
    assert "https://www.in.gov/fssa/dfr/files/statewide-mmr/JAN2026-MMR-STATEWIDE-en-us.pdf" in statewide


def test_discover_refuses_a_missing_county():
    html = IN_INDEX.read_text(encoding="utf-8").replace('href="/fssa/dfr/files/MMR-Shelby-en-us.pdf"', 'href="#"')
    with pytest.raises(RuntimeError, match="91 county reports"):
        discover(html)


def test_discover_refuses_an_unrecognised_pdf():
    html = IN_INDEX.read_text(encoding="utf-8") + '<a href="/fssa/dfr/files/MMR-Shelby-2026.pdf">x</a>'
    with pytest.raises(RuntimeError, match="neither county nor statewide"):
        discover(html)


def test_parse_cdx_one_capture_per_file_and_bytes():
    shelby = "https://www.in.gov/fssa/dfr/files/MMR-Shelby-en-us.pdf"
    text = _cdx(
        ("20250831033037", shelby, "AAA"),
        ("20250831040000", shelby.replace("www.", "secure."), "AAA"),  # same bytes, other host
        ("20251015000000", shelby, "BBB"),
        ("20241201000000", shelby, "CCC"),  # before `since`
        ("20250901213146", "https://www.hhs.texas.gov/sites/default/files/documents/snap-cases-eligible-ind-by%3Dcounty-june-2025.xls", "DDD"),
    )
    caps = parse_cdx(text, since="2025")
    assert [c.timestamp for c in caps] == ["20250831033037", "20250901213146", "20251015000000"]
    first = caps[0]
    assert first.url == f"http://web.archive.org/web/20250831033037id_/{shelby}"
    assert first.filename == "20250831033037_MMR-Shelby-en-us.pdf" and first.date == dt.date(2025, 8, 31)
    assert caps[1].filename == "20250901213146_snap-cases-eligible-ind-by=county-june-2025.xls"


def test_parse_cdx_refuses_unexpected_columns():
    with pytest.raises(RuntimeError, match="CDX header"):
        parse_cdx(json.dumps([["urlkey", "timestamp"], ["x", "1"]]))


def test_check_refuses_before_writing(tmp_path):
    raw = tmp_path / "data" / "raw"
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=HTML_BYTES)))
    with pytest.raises(RefusedBytes, match="expected a PDF"):
        archive("in", "https://example.gov/a.pdf", raw_dir=raw, fetch_date=dt.date(2026, 10, 3), client=client, check=PDF)
    assert not (raw / "in").exists() and not read_log(raw / "fetch_log.jsonl")


def test_archive_captures_dates_by_capture_skips_refused_and_resumes(tmp_path):
    raw = tmp_path / "data" / "raw"
    good = "https://www.in.gov/fssa/dfr/files/MMR-Adams-en-us.pdf"
    blocked = "https://www.in.gov/fssa/dfr/files/MMR-Allen-en-us.pdf"
    listing = _cdx(("20250831033037", good, "AAA"), ("20251015000000", blocked, "BBB"))
    requested = []

    def handler(req):
        url = str(req.url)
        requested.append(url)
        if "cdx/search" in url:
            return httpx.Response(200, text=listing)
        return httpx.Response(200, content=HTML_BYTES if blocked in url else PDF_BYTES + url.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = archive_captures("in", "in.gov/fssa/dfr/files/MMR-", since="2025", check=PDF, raw_dir=raw,
                            fetch_date=dt.date(2026, 10, 3), client=client, pause=0)
    assert [r.path for r in recs] == [
        "data/raw/in/2026-10-03/wayback-cdx-in.json",
        "data/raw/in/2025-08-31/20250831033037_MMR-Adams-en-us.pdf",
    ]
    assert not (raw / "in" / "2025-10-15").exists()

    requested.clear()
    again = archive_captures("in", "in.gov/fssa/dfr/files/MMR-", since="2025", check=PDF, raw_dir=raw,
                             fetch_date=dt.date(2026, 10, 3), client=client, pause=0)
    # The archived capture is not fetched again; the refused one is retried.
    assert not [u for u in requested if "20250831033037" in u]
    assert [u for u in requested if "20251015000000" in u] and len(again) == 1


def test_fetch_in_archives_page_counties_and_statewide(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        url = str(req.url)
        if url == INDEX_URL:
            return httpx.Response(200, content=IN_INDEX.read_bytes())
        return httpx.Response(200, content=PDF_BYTES + url.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = fetch_in(raw_dir=raw, fetch_date=dt.date(2026, 10, 3), client=client, pause=0)
    assert len(recs) == 1 + 92 + 30
    assert (raw / "in" / "2026-10-03" / "MMR-Saint Joseph-en-us.pdf").exists()


def test_fetch_tx_refuses_a_block_page(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        assert str(req.url) == DASHBOARD_CSV_URL
        return httpx.Response(200, content=HTML_BYTES)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(RefusedBytes, match="County_SNAP CSV header"):
        fetch_tx(raw_dir=raw, fetch_date=dt.date(2026, 10, 3), client=client)


def test_capture_wayback_will_not_serve_is_skipped(tmp_path):
    raw = tmp_path / "data" / "raw"
    bad = "https://www.in.gov/fssa/dfr/files/MMR-Crawford-en-us.pdf"
    good = "https://www.in.gov/fssa/dfr/files/MMR-Adams-en-us.pdf"
    listing = _cdx(("20251030231201", bad, "AAA"), ("20251030231211", good, "BBB"))
    tries = []

    def handler(req):
        url = str(req.url)
        if "cdx/search" in url:
            return httpx.Response(200, text=listing)
        if bad in url:
            tries.append(url)
            return httpx.Response(500)
        return httpx.Response(200, content=PDF_BYTES)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = archive_captures("in", "in.gov/fssa/dfr/files/MMR-", check=PDF, raw_dir=tmp_path / "data" / "raw",
                            fetch_date=dt.date(2026, 10, 3), client=client, pause=0)
    assert len(tries) == 1  # a 500 is not retried
    assert [r.path for r in recs][1:] == ["data/raw/in/2025-10-30/20251030231211_MMR-Adams-en-us.pdf"]


def test_fetch_in_wayback_takes_county_captures_only(tmp_path):
    raw = tmp_path / "data" / "raw"
    listing = _cdx(
        ("20250831033037", "https://www.in.gov/fssa/dfr/files/MMR-Shelby-en-us.pdf", "AAA"),
        ("20250218000000", "https://www.in.gov/fssa/dfr/files/MMR-STATEWIDE-en-us-Apr-2019.pdf", "BBB"),
    )

    def handler(req):
        url = str(req.url)
        if url == INDEX_URL:
            return httpx.Response(200, content=IN_INDEX.read_bytes())
        if "cdx/search" in url:
            return httpx.Response(200, text=listing)
        return httpx.Response(200, content=PDF_BYTES + url.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = fetch_in(raw_dir=raw, fetch_date=dt.date(2026, 10, 3), client=client, wayback=True, pause=0)
    wayback = [Path(r.path).name for r in recs if "web.archive.org/web/" in r.url]
    assert wayback == ["20250831033037_MMR-Shelby-en-us.pdf"]


def test_fetch_in_carries_on_when_the_wayback_index_is_down(tmp_path):
    # 2026-10-26: the CDX index answered 503 and the whole weekly fetch failed.
    raw = tmp_path / "data" / "raw"
    logged = []

    def handler(req):
        url = str(req.url)
        if url == INDEX_URL:
            return httpx.Response(200, content=IN_INDEX.read_bytes())
        if "cdx/search" in url:
            return httpx.Response(503)
        return httpx.Response(200, content=PDF_BYTES + url.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    recs = fetch_in(raw_dir=raw, fetch_date=dt.date(2026, 10, 26), client=client, wayback=True, pause=0, log=logged.append)
    assert not any("web.archive.org" in r.url for r in recs)
    assert (raw / "in" / "2026-10-26" / "MMR-Adams-en-us.pdf").exists()
    assert any("Wayback captures skipped this run" in m and "503" in m for m in logged)


def test_fetch_in_retries_a_dropped_connection_and_passes_over_a_dead_one(tmp_path):
    # 2026-10-05: in.gov disconnected mid-run and the whole fetch died at Jasper.
    raw = tmp_path / "data" / "raw"
    flaky = "https://www.in.gov/fssa/dfr/files/MMR-Jasper-en-us.pdf"
    dead = "https://www.in.gov/fssa/dfr/files/MMR-Jay-en-us.pdf"
    tries = {flaky: 0, dead: 0}

    def handler(req):
        url = str(req.url)
        if url == INDEX_URL:
            return httpx.Response(200, content=IN_INDEX.read_bytes())
        if url in tries:
            tries[url] += 1
            if url == dead or tries[url] == 1:
                raise httpx.RemoteProtocolError("Server disconnected without sending a response.", request=req)
        return httpx.Response(200, content=PDF_BYTES + url.encode())

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(FetchIncomplete, match="1 reports not archived.*MMR-Jay-en-us"):
        fetch_in(raw_dir=raw, fetch_date=dt.date(2026, 10, 3), client=client, pause=0)
    assert tries == {flaky: 2, dead: 4}
    day = raw / "in" / "2026-10-03"
    assert (day / "MMR-Jasper-en-us.pdf").exists() and not (day / "MMR-Jay-en-us.pdf").exists()
    # Every report after the dead one was still archived.
    assert (day / "MMR-Whitley-en-us.pdf").exists() and (day / "June2026MMR-Statewide.pdf").exists()
