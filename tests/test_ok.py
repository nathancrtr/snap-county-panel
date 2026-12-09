"""Oklahoma's fetcher against a mocked OKDHS: what it asks for, where the bytes land, and what it refuses."""

import datetime as dt

import httpx
import pytest

from snap_panel.fetch.archive import read_log
from snap_panel.fetch.ok import INDEX_URL, XLSX_URL, LinkMoved, PageUnreadable, fetch_ok, snap_links
from snap_panel.fetch.wayback import RefusedBytes

HREF = "/content/dam/ok/en/okdhs/documents/okdhs-document-library/excel/T3_Table_SNAP_SFY26.xlsx"
# The page carries each table twice: once escaped inside a data attribute, once as the anchor a reader clicks.
PAGE = (
    f'<div data-json="&lt;a href=\\&#34;{HREF}\\&#34;>&lt;span>SNAP (food benefits)&lt;/span>&lt;/a>"></div>'
    '<tr><td><span>02</span></td><td><a href="/content/dam/ok/en/okdhs/documents/okdhs-document-library/excel/T2_SFY_2026_Child_Care_Annual_Report___.xlsx"> <span>Child Care Subsidy</span></a></td></tr>'
    f'<tr><td><span>03</span></td><td><a href="{HREF}"><span>SNAP (food benefits)</span></a></td></tr>'
).encode()
XLSX_BYTES = b"PK\x03\x04 SFY 2026 as posted 2026-10-28"
XLSX_NAME = "T3_Table_SNAP_SFY26.xlsx"


def _client(page=PAGE, page_status=200, xlsx=XLSX_BYTES, xlsx_status=200, requested=None):
    """page_status and xlsx_status are a status, an exception to raise, or a list of either taken one per request."""
    queues = {INDEX_URL: page_status, XLSX_URL: xlsx_status}

    def answer(url):
        q = queues[url]
        a = q.pop(0) if isinstance(q, list) and len(q) > 1 else (q[0] if isinstance(q, list) else q)
        if isinstance(a, Exception):
            raise a
        return a

    def handler(req: httpx.Request) -> httpx.Response:
        if requested is not None:
            requested.append((req.method, str(req.url)))
        if str(req.url) == INDEX_URL:
            return httpx.Response(answer(INDEX_URL), content=page, headers={"content-type": "text/html;charset=utf-8"})
        if str(req.url) == XLSX_URL:
            return httpx.Response(answer(XLSX_URL), content=xlsx, headers={
                "content-type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "last-modified": "Wed, 28 Oct 2026 18:00:38 GMT"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_the_addresses_are_the_ones_okdhs_links():
    assert INDEX_URL == "https://oklahoma.gov/okdhs/about-us/ar2026/stats.html"
    assert XLSX_URL == "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-document-library/excel/T3_Table_SNAP_SFY26.xlsx"


def test_snap_links_reads_the_anchor_and_not_the_escaped_copy():
    assert snap_links(PAGE.decode()) == [XLSX_URL]
    assert snap_links('<a href="/x/T3_other.xlsx"> <span>SNAP  (food benefits)</span> </a>') == ["https://oklahoma.gov/x/T3_other.xlsx"]
    assert snap_links("<p>no tables</p>") == []


def test_snap_links_reads_the_href_attribute_unescaped_and_the_label_as_printed():
    assert snap_links('<a href="/x/a.xlsx" data-href="/x/b.xlsx">SNAP (food benefits)</a>') == ["https://oklahoma.gov/x/a.xlsx"]
    assert snap_links('<a data-href="/x/b.xlsx" class="c" href="/x/a.xlsx">SNAP (food benefits)</a>') == ["https://oklahoma.gov/x/a.xlsx"]
    assert snap_links('<a href="/x/T3%20a.xlsx?v=1&amp;w=2">SNAP (food benefits)</a>') == ["https://oklahoma.gov/x/T3%20a.xlsx?v=1&w=2"]
    # A relabeled link is not read as the SNAP table; the run then says the page links nothing.
    assert snap_links('<a href="/x/a.xlsx">SNAP (Food Benefits)</a>') == []


def test_fetch_archives_the_workbook_and_not_the_page(tmp_path):
    raw = tmp_path / "data" / "raw"
    requested = []
    recs = fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(requested=requested), pause=0)
    assert requested == [("GET", INDEX_URL), ("GET", XLSX_URL)]
    day = raw / "ok" / "2026-12-08"
    assert [p.name for p in day.iterdir()] == [XLSX_NAME]
    assert (day / XLSX_NAME).read_bytes() == XLSX_BYTES
    assert [(r.url, r.path, r.stored, r.last_modified) for r in recs] == [
        (XLSX_URL, f"data/raw/ok/2026-12-08/{XLSX_NAME}", True, "Wed, 28 Oct 2026 18:00:38 GMT")]
    assert [r.url for r in read_log(raw / "fetch_log.jsonl")] == [XLSX_URL]


def test_unchanged_workbook_is_not_stored_and_a_resaved_one_is_a_new_vintage(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(), pause=0)
    recs = fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 15), client=_client(), pause=0)
    assert not (raw / "ok" / "2026-12-15").exists()
    assert [(r.stored, r.same_as) for r in recs] == [(False, f"data/raw/ok/2026-12-08/{XLSX_NAME}")]
    resaved = b"PK\x03\x04 SFY 2026 as re-saved"
    recs = fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 22), client=_client(xlsx=resaved), pause=0)
    assert [r.stored for r in recs] == [True]
    assert (raw / "ok" / "2026-12-22" / XLSX_NAME).read_bytes() == resaved
    assert (raw / "ok" / "2026-12-08" / XLSX_NAME).read_bytes() == XLSX_BYTES
    assert len(read_log(raw / "fetch_log.jsonl")) == 3


def test_bytes_that_are_not_an_xlsx_are_refused_and_nothing_is_written(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="xlsx"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(xlsx=b"<html>Access denied</html>"), pause=0)
    assert not (raw / "ok").exists()
    assert read_log(raw / "fetch_log.jsonl") == []


def test_page_without_the_link_raises_after_the_workbook_is_kept(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(LinkMoved, match="to nothing"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page=b"<p>moved</p>"), pause=0)
    assert (raw / "ok" / "2026-12-08" / XLSX_NAME).read_bytes() == XLSX_BYTES


def test_page_linking_another_file_names_it(tmp_path):
    raw = tmp_path / "data" / "raw"
    page = PAGE.replace(b"T3_Table_SNAP_SFY26.xlsx", b"T3_Table_SNAP_SFY26%20updated.xlsx")
    with pytest.raises(LinkMoved, match="T3_Table_SNAP_SFY26%20updated.xlsx"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page=page), pause=0)
    assert (raw / "ok" / "2026-12-08" / XLSX_NAME).exists()


def test_old_address_gone_with_the_link_moved_raises_link_moved(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(LinkMoved, match="to nothing.*answered 404, so nothing was archived"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page=b"<p>moved</p>", xlsx_status=404), pause=0)
    assert not (raw / "ok").exists()


def test_failed_download_with_the_link_in_place_raises_the_http_error(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(xlsx_status=404), pause=0)
    assert not (raw / "ok").exists()


def test_page_that_answers_an_error_does_not_stop_the_workbook(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(PageUnreadable, match="answered 404.*was archived"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page_status=404), pause=0)
    assert (raw / "ok" / "2026-12-08" / XLSX_NAME).read_bytes() == XLSX_BYTES


def test_page_that_cannot_be_reached_does_not_stop_the_workbook(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(PageUnreadable, match="could not be reached.*ConnectError"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page_status=httpx.ConnectError("refused")), pause=0)
    assert (raw / "ok" / "2026-12-08" / XLSX_NAME).exists()


def test_page_and_workbook_both_failing_names_both(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(PageUnreadable, match=r"stats.html answered 500.*T3_Table_SNAP_SFY26.xlsx answered 404, so nothing was archived"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page_status=500, xlsx_status=404), pause=0)
    assert not (raw / "ok").exists()


def test_page_gateway_error_is_retried(tmp_path):
    raw = tmp_path / "data" / "raw"
    requested = []
    recs = fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page_status=[503, 200], requested=requested), pause=0)
    assert requested == [("GET", INDEX_URL), ("GET", INDEX_URL), ("GET", XLSX_URL)]
    assert [r.stored for r in recs] == [True]


def test_page_adding_a_second_snap_link_raises(tmp_path):
    raw = tmp_path / "data" / "raw"
    page = PAGE + b'<a href="/content/dam/T3_Table_SNAP_SFY26_v2.xlsx"><span>SNAP (food benefits)</span></a>'
    with pytest.raises(LinkMoved, match=r"T3_Table_SNAP_SFY26.xlsx, https://oklahoma.gov/content/dam/T3_Table_SNAP_SFY26_v2.xlsx, not"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page=page), pause=0)
    assert (raw / "ok" / "2026-12-08" / XLSX_NAME).exists()


def test_link_moved_and_old_address_unreachable_names_both(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(LinkMoved, match=r"to nothing.*could not be reached.*ConnectError"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page=b"<p>moved</p>", xlsx_status=httpx.ConnectError("refused")), pause=0)
    assert not (raw / "ok").exists()


def test_link_moved_and_old_address_serving_a_page_names_both(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(LinkMoved, match=r"to nothing.*served something refused.*xlsx"):
        fetch_ok(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(page=b"<p>moved</p>", xlsx=b"<html>Not found</html>"), pause=0)
    assert not (raw / "ok").exists()
