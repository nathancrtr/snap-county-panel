"""The ABAWD waiver fetcher against a mocked FNA and Wayback Machine: what it asks
for, where the termination letter, the status update and the request zips land,
and what it refuses. The facts file's citation of the status update is checked
against where the fetch stores it, without the archive."""

import datetime as dt
from pathlib import Path

import httpx
import pytest
import yaml

from snap_panel.fetch.abawd import fetch_abawd
from snap_panel.fetch.archive import read_log
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.abawd import FACTS_PATH

FILES = "https://www.fna.usda.gov/sites/default/files/resource-files/"
TERMINATION = (
    "http://web.archive.org/web/20261006202728id_/"
    "https://www.usda.gov/sites/default/files/guidance-documents/fna.obbb-time-limit-waiver-termination.pdf"
)
STATUS_UPDATE = (
    "http://web.archive.org/web/20261115011209id_/"
    "https://www.usda.gov/sites/default/files/guidance-documents/fna.obbb-time-limit-waivers-reinstatement.pdf"
)
# The three of FNA's eight FY2025-2029 request zips that hold Hawaii's,
# Massachusetts's and Virginia's requests for July 2025 to June 2026.
TAKEN_ZIPS = {
    FILES + "FY2025-ABAWD-State-Requests-and-Data-AK-HI-7-2026.zip",
    FILES + "FY2025-ABAWD-State-Requests-and-Data-IL-MN-7-2026.zip",
    FILES + "FY2025-ABAWD-State-Requests-and-Data-OR-WI-7-2026.zip",
}
NEW = ["waiver-termination-letter-2025-10-03.pdf", "waiver-status-update-2026-02-26.pdf",
       "FY2025-ABAWD-State-Requests-and-Data-AK-HI-7-2026.zip", "FY2025-ABAWD-State-Requests-and-Data-IL-MN-7-2026.zip",
       "FY2025-ABAWD-State-Requests-and-Data-OR-WI-7-2026.zip"]


def _client(requested=None, zip_bytes=b"PK\x03\x04 zip"):
    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if requested is not None:
            requested.append(url)
        if url.endswith(".pdf"):
            return httpx.Response(200, content=b"%PDF-1.6\n" + url.encode(), headers={"content-type": "application/pdf"})
        if url.endswith(".zip"):
            return httpx.Response(200, content=zip_bytes + url.encode(), headers={"content-type": "application/zip"})
        return httpx.Response(200, content=b"<html>" + url.encode() + b"</html>", headers={"content-type": "text/html"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_takes_the_two_letters_from_wayback_and_three_request_zips(tmp_path):
    raw = tmp_path / "data" / "raw"
    requested = []
    recs = fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(requested))
    assert TERMINATION in requested and STATUS_UPDATE in requested
    assert {u for u in requested if u.endswith(".zip")} == TAKEN_ZIPS
    by_url = {r.url: r for r in recs}
    # each capture under the date it was captured, whatever day the fetch runs
    assert by_url[TERMINATION].path == "data/raw/fns_abawd_waivers/2026-10-06/waiver-termination-letter-2025-10-03.pdf"
    assert by_url[STATUS_UPDATE].path == "data/raw/fns_abawd_waivers/2026-11-15/waiver-status-update-2026-02-26.pdf"
    for url in TAKEN_ZIPS:
        assert by_url[url].path == f"data/raw/fns_abawd_waivers/2026-12-08/{url.rsplit('/', 1)[1]}"
    logged = {r.url for r in read_log(raw / "fetch_log.jsonl")}
    assert {TERMINATION, STATUS_UPDATE} | TAKEN_ZIPS <= logged


def test_a_later_run_stores_the_captures_once(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(), only=set(NEW))
    recs = fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 15), client=_client(), only=set(NEW))
    assert [r.stored for r in recs] == [False] * 5
    assert not (raw / "fns_abawd_waivers" / "2026-12-15").exists()


def test_a_page_served_for_a_zip_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes):
        fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(zip_bytes=b"<!DOCTYPE html>"),
                    only={"FY2025-ABAWD-State-Requests-and-Data-AK-HI-7-2026.zip"})
    assert not (raw / "fns_abawd_waivers").exists()


def test_facts_cite_the_status_update_where_the_fetch_stores_it(tmp_path):
    facts = yaml.safe_load(FACTS_PATH.read_text(encoding="utf-8"))
    event = next(e for e in facts["events"] if str(e["date"]) == "2026-02-26")
    cited = f"{event.get('raw_dir', facts['raw_dir']).rstrip('/')}/{event['source_file']}"
    raw = tmp_path / "data" / "raw"
    (rec,) = fetch_abawd(raw_dir=raw, fetch_date=dt.date(2026, 12, 8), client=_client(),
                         only={"waiver-status-update-2026-02-26.pdf"})
    assert cited == rec.path == "data/raw/fns_abawd_waivers/2026-11-15/waiver-status-update-2026-02-26.pdf"
    assert Path(rec.path).name in FACTS_PATH.with_name("README.md").read_text(encoding="utf-8")
