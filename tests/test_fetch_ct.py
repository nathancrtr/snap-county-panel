"""Connecticut's fetcher against a mocked portal: what is stored, what a rerun stores, and what it refuses."""

import datetime as dt
import gzip
import json
import time

import httpx
import pytest

from snap_panel.fetch.archive import read_log
from snap_panel.fetch.ct import (
    CSV_FILENAME, DATASET_ID, DOMAIN, GZIP_NOTE, META_FILENAME, STATEWIDE_FILENAME, STATEWIDE_ID, STATEWIDE_META_FILENAME, fetch_ct,
)
from snap_panel.fetch.socrata import csv_export_url, metadata_url
from snap_panel.fetch.wayback import RefusedBytes

META_URL, ROWS_URL = metadata_url(DOMAIN, DATASET_ID), csv_export_url(DOMAIN, DATASET_ID)
ST_META_URL, ST_ROWS_URL = metadata_url(DOMAIN, STATEWIDE_ID), csv_export_url(DOMAIN, STATEWIDE_ID)
# The statewide figure equals the town file's one printed count, so the pair passes the parser's check.
ST_CSV = b'"year_month","program","active_recipients"\n"2025-07","SNAP","37,825"\n'
CSV = b'"year","month","toa","township","description","count"\n"2025","7","TP09","Hartford","SNAP - Supplemental Nutritional Assistance Program - Federal","37,825"\n'


def _meta(views: int) -> bytes:
    # The real metadata carries counters that move with no change to the data.
    return json.dumps({"id": DATASET_ID, "rowsUpdatedAt": 1794320953, "viewCount": views}).encode()


def _st_meta(views: int) -> bytes:
    cols = [{"name": n, "fieldName": n} for n in ("year_month", "program", "active_recipients")]
    return json.dumps({"id": STATEWIDE_ID, "columns": cols, "viewCount": views}).encode()


def _client(csv=CSV, views=1, rows_status=200, st_csv=ST_CSV, st_views=1, st_status=200):
    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == META_URL:
            return httpx.Response(200, content=_meta(views), headers={"content-type": "application/json"})
        if str(req.url) == ROWS_URL:
            return httpx.Response(rows_status, content=csv, headers={"content-type": "text/csv; charset=utf-8"})
        if str(req.url) == ST_META_URL:
            return httpx.Response(200, content=_st_meta(st_views), headers={"content-type": "application/json"})
        if str(req.url) == ST_ROWS_URL:
            return httpx.Response(st_status, content=st_csv, headers={"content-type": "text/csv; charset=utf-8"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_first_fetch_stores_the_csv_gzipped_and_the_metadata(tmp_path):
    raw = tmp_path / "data" / "raw"
    recs = fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client())
    assert [(r.url, r.stored) for r in recs] == [(META_URL, True), (ROWS_URL, True), (ST_META_URL, True), (ST_ROWS_URL, True)]
    # The statewide file is small and stored as served.
    assert (raw / "ct" / "2026-12-04" / STATEWIDE_FILENAME).read_bytes() == ST_CSV and recs[3].note is None
    assert (raw / "ct" / "2026-12-04" / STATEWIDE_META_FILENAME).read_bytes() == _st_meta(1)
    stored = raw / "ct" / "2026-12-04" / CSV_FILENAME
    assert gzip.decompress(stored.read_bytes()) == CSV
    rows = recs[1]
    assert rows.bytes == stored.stat().st_size and rows.note == GZIP_NOTE and rows.content_type == "text/csv; charset=utf-8"
    assert (raw / "ct" / "2026-12-04" / META_FILENAME).read_bytes() == _meta(1)


def test_a_refetch_of_the_same_csv_stores_nothing_though_the_metadata_moved(tmp_path, monkeypatch):
    raw = tmp_path / "data" / "raw"
    fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(views=1))
    stored = (raw / "ct" / "2026-12-04" / CSV_FILENAME).read_bytes()
    assert stored[4:8] == b"\x00\x00\x00\x00"  # the gzip header's time field: none is written
    # The second run is three days later by the clock too. A gzip that wrote the time into its
    # header would make new bytes from the same CSV, and the dedupe would store a second copy.
    later = time.time() + 3 * 86400
    monkeypatch.setattr(time, "time", lambda: later)
    recs = fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 7), client=_client(views=2, st_views=2))
    assert [(r.url, r.stored, r.same_as) for r in recs] == [(ROWS_URL, False, f"data/raw/ct/2026-12-04/{CSV_FILENAME}"),
                                                            (ST_ROWS_URL, False, f"data/raw/ct/2026-12-04/{STATEWIDE_FILENAME}")]
    assert not (raw / "ct" / "2026-12-07").exists()
    assert len(read_log(raw / "fetch_log.jsonl")) == 6


def test_a_changed_csv_is_a_new_vintage_with_its_metadata(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client())
    # Hartford revised down by 2 and a TBA cell printed 0 beside it: still 1 to 4 short of the statewide figure.
    changed = CSV.replace(b"37,825", b"37,823") + b'"2025","7","TBA","Hartford","SNAP TBA - Transitional Benefits Alternative","0"\n'
    recs = fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 14), client=_client(csv=changed, views=9, st_views=9))
    # The town file changed and the statewide one did not: each dataset's metadata follows its own CSV.
    assert [(r.url, r.stored) for r in recs] == [(META_URL, True), (ROWS_URL, True), (ST_ROWS_URL, False)]
    assert (raw / "ct" / "2026-12-04" / CSV_FILENAME).exists() and (raw / "ct" / "2026-12-14" / CSV_FILENAME).exists()
    assert (raw / "ct" / "2026-12-14" / META_FILENAME).read_bytes() == _meta(9)


def test_a_page_that_is_not_the_export_is_refused_and_nothing_is_written(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="not the dataset's CSV export"):
        fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(csv=b"<!DOCTYPE html><html><body>Sign in</body></html>"))
    assert not raw.exists()


def test_a_failed_export_leaves_nothing_behind(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(rows_status=410))
    assert not raw.exists()


def test_a_statewide_page_that_is_not_the_export_is_refused_and_nothing_is_written(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="not the sx77-vjbh CSV export"):
        fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(st_csv=b"<!DOCTYPE html><html><body>Sign in</body></html>"))
    # A header the metadata does not name is refused too, though it is a CSV.
    with pytest.raises(RefusedBytes, match="not the sx77-vjbh CSV export"):
        fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(st_csv=b'"year","month","toa","township","description","count"\n'))
    assert not raw.exists()


def test_a_failed_statewide_export_leaves_nothing_behind(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(st_status=410))
    assert not raw.exists()


def test_a_pair_that_fails_the_statewide_check_is_refused_and_nothing_is_written(tmp_path):
    # A town file one refresh newer than the statewide file: Hartford revised up by 5, the statewide
    # figure not. Neither file is stored, the log gains no line, and the pair archived before stays the newest.
    raw = tmp_path / "data" / "raw"
    fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client())
    lines = (raw / "fetch_log.jsonl").read_text()
    with pytest.raises(RefusedBytes, match=r"the town and statewide exports disagree, so neither is stored; refetch later: "
                                           r"2025-07: sx77-vjbh's SNAP figure 37,825 less the printed TP09 and TBA counts \(37,830\) is -5, outside 0 to 0"):
        fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 14), client=_client(csv=CSV.replace(b"37,825", b"37,830"), views=9, st_views=9))
    assert not (raw / "ct" / "2026-12-14").exists()
    assert (raw / "fetch_log.jsonl").read_text() == lines
    # A statewide file with no row for a month the town file has is refused the same way.
    with pytest.raises(RefusedBytes, match="2025-07: sx77-vjbh has no SNAP figure for the month"):
        fetch_ct(raw_dir=raw, fetch_date=dt.date(2026, 12, 14), client=_client(st_csv=ST_CSV.replace(b"2025-07", b"2025-06")))
    assert not (raw / "ct" / "2026-12-14").exists()
