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

A portal can answer 200 with a page that is not the dataset, so each file is
checked before it is stored: the export must open with the dataset's first
columns, and the metadata must be the dataset's own JSON. A column added or
renamed further along is archived as served, and the parser refuses it.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, read_log
from snap_panel.fetch.wayback import RefusedBytes, require_magic
from snap_panel.paths import RAW_DIR


def csv_export_url(domain: str, dataset_id: str) -> str:
    return f"https://{domain}/api/v3/views/{dataset_id}/export.csv"


def metadata_url(domain: str, dataset_id: str) -> str:
    return f"https://{domain}/api/views/{dataset_id}.json"


def require_export(first_columns: tuple[str, ...]) -> Callable[[bytes], None]:
    """The `check` for an export: it opens with these column names, quoted (as served since 2026-12-03) or bare."""
    starts = (",".join(first_columns) + ",", ",".join(f'"{c}"' for c in first_columns) + ",")
    return require_magic(*(bom + s.encode() for s in starts for bom in (b"", b"\xef\xbb\xbf")), what=f"a CSV export opening with {first_columns}")


def require_metadata(dataset_id: str) -> Callable[[bytes], None]:
    """The `check` for a dataset's metadata: JSON whose `id` is the dataset's."""

    def check(data: bytes) -> None:
        try:
            served = json.loads(data)["id"]
        except (ValueError, KeyError, TypeError) as e:
            raise RefusedBytes(f"not the metadata of {dataset_id}: {data[:80]!r}") from e
        if served != dataset_id:
            raise RefusedBytes(f"metadata of {served!r}, expected {dataset_id}")

    return check


def metadata_missing(raw_dir: Path, source_id: str, meta_url: str, rows: FetchRecord) -> bool:
    """True when no metadata was archived on or after the vintage of the export copy `rows` points at."""
    vintage = Path(rows.path).parent.name
    return not any(r.source_id == source_id and r.url == meta_url and r.path and r.fetch_date >= vintage
                   for r in read_log(raw_dir / "fetch_log.jsonl"))


def fetch_socrata(
    source_id: str,
    domain: str,
    dataset_id: str,
    first_columns: tuple[str, ...],
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=300.0)
    try:
        rows = archive(source_id, csv_export_url(domain, dataset_id), raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{dataset_id}.csv", client=client,
                       check=require_export(first_columns))
        meta_url = metadata_url(domain, dataset_id)
        if not metadata_missing(raw_dir, source_id, meta_url, rows):
            return [rows]
        return [rows, archive(source_id, meta_url, raw_dir=raw_dir, fetch_date=fetch_date, filename=f"{dataset_id}.meta.json", client=client,
                              check=require_metadata(dataset_id))]
    finally:
        if own:
            client.close()
