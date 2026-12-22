"""Idaho's fetcher against a mocked DHW: what it asks for, where the bytes land, and what it refuses."""

import datetime as dt
import json

import httpx
import pytest

from snap_panel.fetch.archive import read_log
from snap_panel.fetch.id_ import INFO_ENDPOINT, INDEX_URL, PDF_URL, LinkMoved, fetch_id
from snap_panel.fetch.wayback import RefusedBytes

PAGE = b'<a href="https://publicdocuments.dhw.idaho.gov/WebLink/DocView.aspx?id=8491&amp;dbid=0&amp;repo=PUBLIC-DOCUMENTS">SNAP by County (PDF)</a>'
PDF_BYTES = b"%PDF-1.4\nJune 2026\n"


def _info(breach: str) -> bytes:
    # Every real answer carries a different __breach token.
    return json.dumps({"data": {"name": "SNAP By County", "id": 8491}, "__breach": breach}).encode()


def _page(token: str, link: bytes = PAGE) -> bytes:
    # The site generates the page again every so often, with a new id each time.
    return b'<div class="js-view-dom-id-' + token.encode() + b'">' + link + b"</div>"


def _client(page=PAGE, pdf=PDF_BYTES, pdf_status=200, page_status=200, requested=None):
    def handler(req: httpx.Request) -> httpx.Response:
        if requested is not None:
            requested.append((req.method, str(req.url), req.content))
        if str(req.url) == INDEX_URL:
            return httpx.Response(page_status, content=page)
        if str(req.url) == PDF_URL:
            return httpx.Response(pdf_status, content=pdf, headers={"content-type": "application/pdf"})
        if str(req.url) == INFO_ENDPOINT and req.method == "POST":
            return httpx.Response(200, content=_info(str(len(requested or ()))), headers={"content-type": "application/json"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_archives_page_pdf_and_metadata(tmp_path):
    raw = tmp_path / "data" / "raw"
    requested = []
    recs = fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(requested=requested), pause=0)
    assert [(m, u) for m, u, _ in requested] == [("GET", PDF_URL), ("POST", INFO_ENDPOINT), ("GET", INDEX_URL)]
    assert json.loads(requested[1][2]) == {"repoName": "PUBLIC-DOCUMENTS", "entryId": 8491}
    day = raw / "id" / "2026-10-24"
    assert sorted(p.name for p in day.iterdir()) == ["GetBasicDocumentInfo.json", "SNAP By County.pdf", "reports-and-statistics.html"]
    assert (day / "SNAP By County.pdf").read_bytes() == PDF_BYTES
    assert [r.path for r in recs] == [f"data/raw/id/2026-10-24/{n}" for n in ("SNAP By County.pdf", "GetBasicDocumentInfo.json", "reports-and-statistics.html")]
    assert len(read_log(raw / "fetch_log.jsonl")) == 3


def test_unchanged_pdf_is_not_stored_and_metadata_not_asked_again(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(), pause=0)
    requested = []
    recs = fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 31), client=_client(requested=requested), pause=0)
    assert [m for m, _, _ in requested] == ["GET", "GET"]
    assert not (raw / "id" / "2026-10-31").exists()
    assert [(r.url, r.stored) for r in recs] == [(PDF_URL, False)]
    # A new month is stored under its own date, with its metadata.
    recs = fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 11, 7), client=_client(pdf=b"%PDF-1.4\nSeptember 2026\n", requested=[]), pause=0)
    assert sorted(p.name for p in (raw / "id" / "2026-11-07").iterdir()) == ["GetBasicDocumentInfo.json", "SNAP By County.pdf"]


@pytest.mark.parametrize("answer, error", [({"pdf_status": 500}, httpx.HTTPStatusError), ({"pdf": b"<html>not found</html>"}, RefusedBytes)])
def test_pdf_that_fails_raises_after_the_page_is_kept(tmp_path, answer, error):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(error):
        fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(**answer), pause=0)
    assert [p.name for p in (raw / "id" / "2026-10-24").iterdir()] == ["reports-and-statistics.html"]


def test_pdf_and_page_both_failing_raises_the_pdf_error(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes):
        fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(pdf=b"<html>", page_status=503), pause=0)
    assert not (raw / "id").exists()


@pytest.mark.parametrize("old_pdf_status, kept", [(200, "the PDF was archived"), (404, "the PDF was not archived")])
def test_refiled_document_stores_the_page_that_names_its_new_address_once(tmp_path, old_pdf_status, kept):
    raw = tmp_path / "data" / "raw"
    fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(), pause=0)
    moved = PAGE.replace(b"id=8491", b"id=9000")  # the same link text at another address
    for day, token in ((31, "a"), (31, "b")):
        with pytest.raises(LinkMoved, match=kept):
            fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, day), client=_client(page=_page(token, moved), pdf_status=old_pdf_status), pause=0)
    assert [p.name for p in (raw / "id" / "2026-10-31").iterdir()] == ["reports-and-statistics.html"]
    assert (raw / "id" / "2026-10-31" / "reports-and-statistics.html").read_bytes() == _page("a", moved)


def test_page_is_not_stored_again_when_only_its_tokens_change(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(page=_page("30de4d")), pause=0)
    # The same day, when a second version under one date would be refused, and a later one.
    for day in (24, 31):
        recs = fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, day), client=_client(page=_page(f"964ad{day}")), pause=0)
        assert [(r.url, r.stored) for r in recs] == [(PDF_URL, False)]
    assert (raw / "id" / "2026-10-24" / "reports-and-statistics.html").read_bytes() == _page("30de4d")
    assert not (raw / "id" / "2026-10-31").exists()


@pytest.mark.parametrize("link", [
    PAGE.replace(b"(PDF)", b"(PDF, September 2026)"),
    PAGE + PAGE.replace(b"id=8491", b"id=9000"),
])
def test_page_is_stored_when_its_link_to_the_pdf_changes(tmp_path, link):
    raw = tmp_path / "data" / "raw"
    fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(), pause=0)
    recs = fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 31), client=_client(page=_page("a", link)), pause=0)
    assert [(r.url, r.stored) for r in recs] == [(PDF_URL, False), (INDEX_URL, True)]
    assert (raw / "id" / "2026-10-31" / "reports-and-statistics.html").read_bytes() == _page("a", link)


def test_page_that_cannot_be_read_raises_after_the_pdf_is_kept(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(page_status=503), pause=0)
    assert sorted(p.name for p in (raw / "id" / "2026-10-24").iterdir()) == ["GetBasicDocumentInfo.json", "SNAP By County.pdf"]


def test_page_that_stops_linking_the_document_raises_after_the_pdf_is_kept(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(LinkMoved):
        fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(page=b"<p>moved</p>"), pause=0)
    day = raw / "id" / "2026-10-24"
    assert (day / "SNAP By County.pdf").read_bytes() == PDF_BYTES
    assert (day / "reports-and-statistics.html").read_bytes() == b"<p>moved</p>"
