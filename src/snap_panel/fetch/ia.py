"""Iowa: HHS's Food Assistance table on the state data hub (data.iowa.gov, dataset 956).

"Iowa Food Assistance Program Statistics by Month and County": one row per
county per month from January 2011, replaced whole each month, with no
per-month files and no version history, so each fetch that finds new data is
a vintage of the whole series (docs/sources/ia.md). Two requests to the
hub's back end:

- the dataset's metadata JSON, which carries the publisher's `lastUpdated`,
  `numRows` and coverage dates;
- `rows.csv`, which answers with a zip holding the one CSV.

Nothing is stored unless the export agrees with the metadata fetched just
before it (row count, first and last month). The hub's CDN keeps an export
for four hours (`cache-control: public, max-age=14400`), so a fetch soon after
a monthly update can be handed the table from before it; that is refused, not
skipped (decided 2026-12-04), and a rerun later in the day gets the new one.

The zip is packed anew for each export with the time in its entry header, so
its bytes differ from one export to the next while the CSV inside is the same
(checked 2026-12-04: two exports four minutes apart, the zips differing in
four bytes, the CSVs identical). The archiver's dedupe, which compares bytes,
cannot recognize an unchanged table. So the zip is stored as served only when
the CSV inside differs from the CSV in the last zip archived, and an
unchanged table stores nothing and logs nothing: Kentucky's rule for its
dashboard. The metadata goes through the archiver only with a zip,
logged just before it, because `parse ia` reads the metadata logged with the
zip it parses and no other: a copy stored on its own, after an edit to the
dataset's description, say, would be a file the pipeline never reads.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_bytes, download, read_log
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.common import ParseError
from snap_panel.parse.ia import DATASET_ID, check_metadata, csv_member, read_export
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ia"
API = f"https://idh-be.iowa.gov/api/v1/datasets/{DATASET_ID}/"
METADATA_URL = API  # without the trailing slash it redirects here
ROWS_URL = f"{API}rows.csv"
METADATA_FILENAME = f"{DATASET_ID}.meta.json"
ZIP_FILENAME = "iowa_food_assistance_program_statistics_by_month_and_county_956_rows.zip"  # the name the server gives in Content-Disposition


def last_csv_sha256(raw_dir: Path) -> str | None:
    """sha256 of the CSV inside the most recently archived zip, or None when there is none on disk."""
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.url == ROWS_URL and r.path]
    if not recs:
        return None
    path = raw_dir.parents[1] / recs[-1].path
    return hashlib.sha256(csv_member(path.read_bytes())[1]).hexdigest() if path.exists() else None


def fetch_ia(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the metadata and the zip when the table differs from the last one archived; otherwise nothing."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=300.0)
    try:
        meta, meta_agent = download(METADATA_URL, client=client)
        meta.raise_for_status()
        rows, rows_agent = download(ROWS_URL, client=client)
        rows.raise_for_status()
    finally:
        if own:
            client.close()
    try:
        export = read_export(rows.content)
        check_metadata(export, meta.content)
    except ParseError as e:
        raise RefusedBytes(f"{SOURCE_ID}: {ROWS_URL}: {e}; nothing stored") from e

    span = f"{len(export.rows)} rows, {export.first_month} to {export.last_month}"
    if export.csv_sha256 == last_csv_sha256(raw_dir):
        log(f"{SOURCE_ID}: the table is unchanged since the last zip archived ({span}); nothing stored")
        return []
    records = [archive_bytes(
        SOURCE_ID, METADATA_URL, meta.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=METADATA_FILENAME,
        status=meta.status_code, content_type=meta.headers.get("content-type"), etag=meta.headers.get("etag"),
        last_modified=meta.headers.get("last-modified"), user_agent=meta_agent,
    )]
    records.append(archive_bytes(
        SOURCE_ID, ROWS_URL, rows.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=ZIP_FILENAME,
        status=rows.status_code, content_type=rows.headers.get("content-type"), etag=rows.headers.get("etag"),
        last_modified=rows.headers.get("last-modified"), user_agent=rows_agent,
    ))
    log(f"{SOURCE_ID}: new table archived ({span})")
    return records
