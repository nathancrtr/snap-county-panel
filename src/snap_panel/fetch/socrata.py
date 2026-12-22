"""Archive a Socrata open-data dataset: the full CSV export plus the dataset
metadata JSON, which carries the publisher's own last-updated timestamp.

The export (`/api/v3/views/<id>/export.csv`) returns every row with the human
column names as headers and needs no credentials for a public dataset. It
honors the dataset's display formatting, so counts arrive grouped in threes
("16,746") and Pennsylvania's dollars with a "$"; the parsers read exactly
those shapes (`parse.common.printed_int`). The metadata endpoint
(`/api/views/<id>.json`) is archived beside it as `<id>.meta.json`, when the
export is a new copy or the last copy has none: it carries view and download
counters, so on its own it would be stored on every run.

Until 2026-12-03 this fetched `/api/views/<id>/rows.csv?accessType=DOWNLOAD`,
which printed bare integers. The vendor deprecated that address on 2026-10-07,
and its notice ("Using the SODA3 API", read 2026-12-03) gives 2026-12-16 for
its removal and names the export above as its replacement. The date differs by
portal: data.ny.gov and data.pa.gov answered 410 at the old address on
2026-12-03, while data.ct.gov still served it on 2026-12-04 under a `Sunset`
header naming 2026-12-22 (seen that day and not kept; the fetch log records no
such header). The vendor's machine-format endpoint, `query.csv`, needs an app
token.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, read_log
from snap_panel.paths import RAW_DIR


def csv_export_url(domain: str, dataset_id: str) -> str:
    return f"https://{domain}/api/v3/views/{dataset_id}/export.csv"


def metadata_url(domain: str, dataset_id: str) -> str:
    return f"https://{domain}/api/views/{dataset_id}.json"


def metadata_missing(raw_dir: Path, source_id: str, meta_url: str, rows: FetchRecord) -> bool:
    """True when no metadata was archived on or after the vintage of the export copy `rows` points at."""
    vintage = Path(rows.path).parent.name
    return not any(r.source_id == source_id and r.url == meta_url and r.path and r.fetch_date >= vintage
                   for r in read_log(raw_dir / "fetch_log.jsonl"))


def fetch_socrata(
    source_id: str,
    domain: str,
    dataset_id: str,
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=300.0)
    try:
        rows = archive(source_id, csv_export_url(domain, dataset_id), raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{dataset_id}.csv", client=client)
        meta_url = metadata_url(domain, dataset_id)
        if not metadata_missing(raw_dir, source_id, meta_url, rows):
            return [rows]
        return [rows, archive(source_id, meta_url, raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{dataset_id}.meta.json", client=client)]
    finally:
        if own:
            client.close()
