"""The ABAWD waiver fetcher against a mocked FNA and Wayback Machine: where the
termination letter and the status update land, what is refused, and that the
facts and the README cite each where the fetch stores it.

The mock serves bytes of its own, so each test pins the captures to the hashes
of those bytes; `test_the_archived_captures_hold_the_pinned_bytes` checks the
real pins against the archive."""

import datetime as dt
import re
from pathlib import Path

import httpx
import pytest
import yaml

from snap_panel.fetch import abawd
from snap_panel.fetch.abawd import CAPTURES, fetch_abawd
from snap_panel.fetch.archive import read_log, sha256_of
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.abawd import FACTS_PATH
from snap_panel.paths import REPO_ROOT

README = FACTS_PATH.with_name("README.md")
TERMINATION = (
    "http://web.archive.org/web/20261006202728id_/"
    "https://www.usda.gov/sites/default/files/guidance-documents/fna.obbb-time-limit-waiver-termination.pdf"
)
STATUS_UPDATE = (
    "http://web.archive.org/web/20261115011209id_/"
    "https://www.usda.gov/sites/default/files/guidance-documents/fna.obbb-time-limit-waivers-reinstatement.pdf"
)
# Another capture of the status update, with other bytes: where Wayback's redirect lands
# when it has no capture at the timestamp asked for.
LATER = STATUS_UPDATE.replace("20261115011209", "20261124014549")
NAMES = {TERMINATION: "waiver-termination-letter-2025-10-03.pdf", STATUS_UPDATE: "waiver-status-update-2026-02-26.pdf"}


def _pdf(url: str) -> bytes:
    return b"%PDF-1.6\n" + url.encode()


@pytest.fixture
def pins(monkeypatch):
    """Pin each capture to the bytes the mock serves for it."""
    for url, (date, _) in list(CAPTURES.items()):
        monkeypatch.setitem(CAPTURES, url, (date, sha256_of(_pdf(url))))


def _client(requested=None, serve=None):
    """A mock FNA and Wayback. `serve` may answer a URL first (return None to pass)."""

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if requested is not None:
            requested.append(url)
        if serve is not None and (resp := serve(url)) is not None:
            return resp
        if url.endswith(".pdf"):
            return httpx.Response(200, content=_pdf(url), headers={"content-type": "application/pdf"})
        return httpx.Response(200, content=b"<html>" + url.encode() + b"</html>", headers={"content-type": "text/html"})

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def _fetch(raw: Path, client: httpx.Client, day: int = 8):
    return fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, day), client=client, only=set(NAMES.values()))


def test_each_capture_is_stored_under_the_date_it_was_captured(tmp_path, pins):
    raw = tmp_path / "data" / "raw"
    requested = []
    recs = fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(requested))
    assert TERMINATION in requested and STATUS_UPDATE in requested
    assert not [u for u in requested if u.endswith(".zip")]
    by_url = {r.url: r for r in recs}
    assert by_url[TERMINATION].path == "data/raw/fns_abawd_waivers/2026-10-06/waiver-termination-letter-2025-10-03.pdf"
    assert by_url[STATUS_UPDATE].path == "data/raw/fns_abawd_waivers/2026-11-15/waiver-status-update-2026-02-26.pdf"
    assert {TERMINATION, STATUS_UPDATE} <= {r.url for r in read_log(raw / "fetch_log.jsonl")}


def test_a_capture_already_archived_is_not_asked_for_again(tmp_path, pins):
    raw = tmp_path / "data" / "raw"
    _fetch(raw, _client())
    requested = []
    assert _fetch(raw, _client(requested), day=15) == []
    assert requested == []
    assert [r.url for r in read_log(raw / "fetch_log.jsonl")] == [TERMINATION, STATUS_UPDATE]


def test_a_redirect_to_another_capture_stores_nothing(tmp_path, pins):
    # Wayback answers a timestamp it holds no capture for with a 302 to the nearest one.
    def serve(url):
        if url == STATUS_UPDATE:
            return httpx.Response(302, headers={"location": LATER})
        return None

    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="sha256"):
        fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(serve=serve),
                    only={"waiver-status-update-2026-02-26.pdf"})
    assert not (raw / "fns_abawd_waivers").exists()
    assert read_log(raw / "fetch_log.jsonl") == []


def test_a_block_page_served_for_a_capture_is_refused(tmp_path, pins):
    def serve(url):
        if url == TERMINATION:
            return httpx.Response(200, content=b"<!DOCTYPE html><html><title>Just a moment...</title></html>",
                                  headers={"content-type": "text/html"})
        return None

    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="a PDF"):
        fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(serve=serve),
                    only={"waiver-termination-letter-2025-10-03.pdf"})
    assert not (raw / "fns_abawd_waivers").exists()
    assert read_log(raw / "fetch_log.jsonl") == []


def test_a_capture_is_retried_after_a_gateway_error(tmp_path, pins, monkeypatch):
    monkeypatch.setattr("snap_panel.fetch.archive.time.sleep", lambda s: None)
    failed = []

    def serve(url):
        if url == TERMINATION and not failed:
            failed.append(url)
            return httpx.Response(503)
        return None

    raw = tmp_path / "data" / "raw"
    requested = []
    (rec,) = fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(requested, serve),
                         only={"waiver-termination-letter-2025-10-03.pdf"})
    assert requested == [TERMINATION, TERMINATION]
    assert rec.stored and rec.path == "data/raw/fns_abawd_waivers/2026-10-06/waiver-termination-letter-2025-10-03.pdf"


def test_the_events_cite_the_status_update_where_the_fetch_stores_it(tmp_path, pins):
    facts = yaml.safe_load(FACTS_PATH.read_text(encoding="utf-8"))
    event = next(e for e in facts["events"] if str(e["date"]) == "2026-02-26")
    cited = f"{event.get('raw_dir', facts['raw_dir']).rstrip('/')}/{event['source_file']}"
    (rec,) = fetch_abawd(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 8), client=_client(),
                         only={"waiver-status-update-2026-02-26.pdf"})
    assert cited == rec.path


# A sentence each document alone holds, as the README quotes it.
QUOTES = {
    TERMINATION: "will terminate all remaining such waivers",
    STATUS_UPDATE: "will remain in effect through their original expiration date",
}


def _passages(text: str) -> list[str]:
    """The README's paragraphs and list items, each on one line."""
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n|\n(?=- )", text)]


def test_the_readme_cites_each_capture_where_it_quotes_it_and_where_it_is_stored(tmp_path, pins):
    text = README.read_text(encoding="utf-8")
    recs = _fetch(tmp_path / "data" / "raw", _client())
    for rec in recs:
        name = Path(rec.path).name
        quoting = [p for p in _passages(text) if QUOTES[rec.url] in p]
        assert quoting, rec.url
        for p in quoting:
            assert f"`{name}`" in p, p
        # the table's row names the directory the fetch stores it under
        assert f"`{Path(rec.path).parent.name}/{name}`" in text


@pytest.mark.parametrize("url", [TERMINATION, STATUS_UPDATE])
def test_the_archived_captures_hold_the_pinned_bytes(url):
    # The README cites both, the facts file only the status update, so this is
    # what fails when the termination letter is not archived.
    source = REPO_ROOT / "data" / "raw" / abawd.SOURCE_ID
    if not source.exists():
        pytest.skip("the ABAWD waiver archive is not present")
    date, sha256 = CAPTURES[url]
    path = source / date.isoformat() / NAMES[url]
    assert path.exists(), f"{path.relative_to(REPO_ROOT)} not archived"
    assert sha256_of(path.read_bytes()) == sha256
