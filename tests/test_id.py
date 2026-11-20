"""Idaho's fetcher against a mocked DHW: what it asks for, where the bytes land, and what it refuses."""

import datetime as dt
import json

import httpx
import pytest

from snap_panel.fetch.archive import read_log
from snap_panel.fetch.id_ import INFO_ENDPOINT, INDEX_URL, PDF_URL, LinkMoved, fetch_id

PAGE = b'<a href="https://publicdocuments.dhw.idaho.gov/WebLink/DocView.aspx?id=8491&amp;dbid=0&amp;repo=PUBLIC-DOCUMENTS">SNAP by County (PDF)</a>'
PDF_BYTES = b"%PDF-1.4\nJune 2026\n"


def _info(breach: str) -> bytes:
    # Every real answer carries a different __breach token.
    return json.dumps({"data": {"name": "SNAP By County", "id": 8491}, "__breach": breach}).encode()


def _client(page=PAGE, pdf=PDF_BYTES, pdf_status=200, requested=None):
    def handler(req: httpx.Request) -> httpx.Response:
        if requested is not None:
            requested.append((req.method, str(req.url), req.content))
        if str(req.url) == INDEX_URL:
            return httpx.Response(200, content=page)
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
    assert [(m, u) for m, u, _ in requested] == [("GET", INDEX_URL), ("GET", PDF_URL), ("POST", INFO_ENDPOINT)]
    assert json.loads(requested[2][2]) == {"repoName": "PUBLIC-DOCUMENTS", "entryId": 8491}
    day = raw / "id" / "2026-10-24"
    assert sorted(p.name for p in day.iterdir()) == ["GetBasicDocumentInfo.json", "SNAP By County.pdf", "reports-and-statistics.html"]
    assert (day / "SNAP By County.pdf").read_bytes() == PDF_BYTES
    assert [r.path for r in recs] == [f"data/raw/id/2026-10-24/{n}" for n in ("reports-and-statistics.html", "SNAP By County.pdf", "GetBasicDocumentInfo.json")]
    assert len(read_log(raw / "fetch_log.jsonl")) == 3


def test_unchanged_pdf_is_not_stored_and_metadata_not_asked_again(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(), pause=0)
    requested = []
    recs = fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 31), client=_client(requested=requested), pause=0)
    assert [m for m, _, _ in requested] == ["GET", "GET"]
    assert not (raw / "id" / "2026-10-31").exists()
    assert [r.stored for r in recs] == [False, False]
    # A new month is stored under its own date, with its metadata.
    recs = fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 11, 7), client=_client(pdf=b"%PDF-1.4\nSeptember 2026\n", requested=[]), pause=0)
    assert sorted(p.name for p in (raw / "id" / "2026-11-07").iterdir()) == ["GetBasicDocumentInfo.json", "SNAP By County.pdf"]


def test_non_200_pdf_raises_and_stores_no_pdf(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(pdf_status=500), pause=0)
    assert [p.name for p in (raw / "id" / "2026-10-24").iterdir()] == ["reports-and-statistics.html"]


def test_page_that_stops_linking_the_document_raises_after_the_pdf_is_kept(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(LinkMoved):
        fetch_id(raw_dir=raw, fetch_date=dt.date(2026, 10, 24), client=_client(page=b"<p>moved</p>"), pause=0)
    assert (raw / "id" / "2026-10-24" / "SNAP By County.pdf").read_bytes() == PDF_BYTES
