"""Connecticut: the Department of Social Services' town-by-month dataset on data.ct.gov.

Dataset g7bd-zbqw, "DSS - People Served by Town and Type of Assistance (TOA)
by Month - CY 2023-2026": one row per year, month, type of assistance and
town, for every DSS program, from January 2023. It is replaced whole each
month with no version history, and the newest three months are refreshed as
it goes, so each changed copy is a vintage. docs/sources/ct.md has the
verified facts.

The CSV comes from the portal's export address (fetch/socrata.py), which
needs no credentials. It is the whole file, every program, about 23.5 MB,
and it is stored gzipped (`archive.gzip_bytes`, as Kentucky's captures and
the LAUS file are; decided 2026-12-03): the log line's sha256 and size
describe the .gz, and its note says so. Two requests a few seconds apart
returned the same bytes (2026-12-04), and the gzip writes no time into its
header, so the archiver's dedupe holds and a rerun that finds the same file
stores nothing. Adding `fetch ct` to the weekly scheduled fetch was decided
on 2026-12-03 and is not yet done; issue #7 tracks it.

The dataset's metadata JSON, which carries the publisher's last-updated time
and its account of the counts, is archived beside each new copy of the CSV
and not otherwise: it also carries view and download counters, so its bytes
change with no change to the data.

The same run archives a second dataset of the Department's, sx77-vjbh, "DSS
Program Participation by Month": one row per month and program, statewide,
from January 2012. Its "SNAP" figure is the state's own statewide count, which
`parse ct` emits as `ct:state` and checks the town file against
(parse/ct.py). It is small (about 3,400 rows) and stored as served, with its
metadata under the same rule. Both datasets are fetched in one run because
the parser compares them month by month, and the Department refreshes them
together. The fetch runs that comparison on the pair it has just downloaded and
stores both or neither (`require_agreement`): a pair from two different
refreshes is refused with the failing month named, so it never enters the
archive, and a scheduled run reports a failed fetch.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_bytes, download, gzip_bytes, read_log
from snap_panel.fetch.socrata import csv_export_url, metadata_url
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ct"
DOMAIN = "data.ct.gov"
DATASET_ID = "g7bd-zbqw"
CSV_FILENAME = f"{DATASET_ID}.csv.gz"
META_FILENAME = f"{DATASET_ID}.meta.json"
REQUIRED_COLUMNS = ("township", "count")
STATEWIDE_ID = "sx77-vjbh"  # DSS Program Participation by Month, statewide
STATEWIDE_FILENAME = f"{STATEWIDE_ID}.csv"
STATEWIDE_META_FILENAME = f"{STATEWIDE_ID}.meta.json"
GZIP_NOTE = "gzip of the CSV as served (archive.gzip_bytes); sha256 and bytes describe the .gz"


def require_export(data: bytes) -> None:
    """A `check` for the export: its first line is a CSV header naming the town and count
    columns. An error page served with status 200 is refused; a reshaped table that still
    has both columns is archived, and the parser refuses it."""
    first = data.split(b"\n", 1)[0].decode("utf-8-sig", errors="replace").strip()
    try:
        fields = next(csv.reader([first]))
    except (csv.Error, StopIteration):
        fields = []
    if not all(c in fields for c in REQUIRED_COLUMNS):
        raise RefusedBytes(f"not the dataset's CSV export; first line {first[:120]!r}")


def require_statewide_export(meta: bytes):
    """The `check` for the statewide export, built from its metadata: the export's first line is a
    CSV header of at least two of the columns the metadata names. An error page is refused; the
    parser refuses a header other than the one it reads."""
    try:
        names = {c["name"] for c in json.loads(meta)["columns"]}
    except (ValueError, KeyError, TypeError) as e:
        raise RefusedBytes(f"{STATEWIDE_ID} metadata lists no columns: {e}") from e

    def check(data: bytes) -> None:
        first = data.split(b"\n", 1)[0].decode("utf-8-sig", errors="replace").strip()
        try:
            fields = next(csv.reader([first]))
        except (csv.Error, StopIteration):
            fields = []
        if len(fields) < 2 or not set(fields) <= names:
            raise RefusedBytes(f"not the {STATEWIDE_ID} CSV export; first line {first[:120]!r}, metadata columns {sorted(names)}")

    return check


def require_agreement(town: bytes, statewide: bytes) -> None:
    """The pair just downloaded must pass the parser's statewide check in every month
    (parse/ct.py), or neither file is stored. Two copies from different refreshes of the
    Department's data would fail it in the months revised between them, and an archived
    pair that fails stops `parse ct` and with it the site refresh for every state; refused
    here, the fetch fails instead and the archive keeps the last pair that agreed."""
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.ct import statewide_checks

    try:
        statewide_checks(town, statewide)
    except ParseError as e:
        raise RefusedBytes(f"the town and statewide exports disagree, so neither is stored; refetch later: {e}") from e


def _get(client: httpx.Client, url: str) -> tuple[httpx.Response, str]:
    resp, agent = download(url, client=client)
    resp.raise_for_status()
    return resp, agent


def _store(url: str, data: bytes, resp: httpx.Response, agent: str, *, raw_dir: Path, fetch_date: dt.date, filename: str, note: str | None = None, check=None) -> FetchRecord:
    return archive_bytes(
        SOURCE_ID, url, data, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename, status=resp.status_code,
        content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"), last_modified=resp.headers.get("last-modified"),
        user_agent=agent, note=note, check=check,
    )


def _store_with_meta(rows: FetchRecord, meta_url: str, meta: httpx.Response, meta_agent: str, *, raw_dir: Path, fetch_date: dt.date, filename: str) -> list[FetchRecord]:
    """The metadata goes in only beside a new copy of its CSV, or when none of it is on file."""
    have_meta = any(r.source_id == SOURCE_ID and r.url == meta_url and r.path for r in read_log(raw_dir / "fetch_log.jsonl"))
    if rows.stored or not have_meta:
        return [_store(meta_url, meta.content, meta, meta_agent, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename), rows]
    return [rows]


def fetch_ct(*, raw_dir: Path = RAW_DIR, fetch_date: dt.date | None = None, client: httpx.Client | None = None) -> list[FetchRecord]:
    """Archive the town CSV export, gzipped, and the statewide CSV export as served, each with its
    metadata when the CSV is a new copy (or none is on file).

    All four are downloaded and both CSVs checked, each alone and against the other, before
    anything is stored, so a failed request, a refused page or a pair that disagrees leaves
    nothing behind."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=300.0)
    meta_url, rows_url = metadata_url(DOMAIN, DATASET_ID), csv_export_url(DOMAIN, DATASET_ID)
    st_meta_url, st_rows_url = metadata_url(DOMAIN, STATEWIDE_ID), csv_export_url(DOMAIN, STATEWIDE_ID)
    try:
        meta, meta_agent = _get(client, meta_url)
        rows, rows_agent = _get(client, rows_url)
        st_meta, st_meta_agent = _get(client, st_meta_url)
        st_rows, st_rows_agent = _get(client, st_rows_url)
    finally:
        if own:
            client.close()
    require_export(rows.content)
    statewide_check = require_statewide_export(st_meta.content)
    statewide_check(st_rows.content)
    require_agreement(rows.content, st_rows.content)
    town = _store(rows_url, gzip_bytes(rows.content), rows, rows_agent, raw_dir=raw_dir, fetch_date=fetch_date, filename=CSV_FILENAME, note=GZIP_NOTE)
    out = _store_with_meta(town, meta_url, meta, meta_agent, raw_dir=raw_dir, fetch_date=fetch_date, filename=META_FILENAME)
    state = _store(st_rows_url, st_rows.content, st_rows, st_rows_agent, raw_dir=raw_dir, fetch_date=fetch_date, filename=STATEWIDE_FILENAME)
    return out + _store_with_meta(state, st_meta_url, st_meta, st_meta_agent, raw_dir=raw_dir, fetch_date=fetch_date, filename=STATEWIDE_META_FILENAME)
