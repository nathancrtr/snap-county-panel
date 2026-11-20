"""Archive a Socrata open-data dataset: the full CSV export plus the dataset
metadata JSON, which carries the publisher's own last-updated timestamp.

Socrata's CSV export (`/api/views/<id>/rows.csv?accessType=DOWNLOAD`) returns
every row with the human column names as headers. The metadata endpoint
(`/api/views/<id>.json`) is archived beside it as `<id>.meta.json`.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import httpx

from snap_panel.fetch.archive import FetchRecord, archive
from snap_panel.paths import RAW_DIR


def csv_export_url(domain: str, dataset_id: str) -> str:
    return f"https://{domain}/api/views/{dataset_id}/rows.csv?accessType=DOWNLOAD"


def metadata_url(domain: str, dataset_id: str) -> str:
    return f"https://{domain}/api/views/{dataset_id}.json"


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
        meta = archive(source_id, metadata_url(domain, dataset_id), raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{dataset_id}.meta.json", client=client)
        rows = archive(source_id, csv_export_url(domain, dataset_id), raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{dataset_id}.csv", client=client)
        return [meta, rows]
    finally:
        if own:
            client.close()
