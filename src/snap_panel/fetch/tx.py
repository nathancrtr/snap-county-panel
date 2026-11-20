"""Texas: HHSC SNAP cases and eligible individuals by county.

Two series with a break at September 2025 (docs/sources/tx.md):

- Monthly workbooks, January 2022 to August 2025, on hhs.texas.gov. Akamai
  refuses every non-browser client there, and the retention policy deletes
  files older than the current year and two before it. The fetcher takes them
  from Wayback captures instead (`fetch_tx(wayback=True)`), which hold August
  2022 to August 2025, July 2025 included.
- A Tableau dashboard from September 2025. Its County_SNAP sheet exports as CSV
  by URL, but only for the dashboard's default (latest) month, so each fetch
  keeps one month. Earlier dashboard months are exported through the UI by a
  person or a browser session (Month filter, then Download > Crosstab > CSV
  of the County_Table sheet, which Tableau names County_Table.csv), dropped
  into data/import/tx/ and archived by `snap-panel import tx`, which names
  each copy by its shape and the month it holds (County_Table_<YYYY-MM>.csv
  for a crosstab, County_SNAP_<YYYY-MM>.csv for the URL's shape) and logs it
  with agent "import" against the dashboard view URL or the CSV URL. A file
  whose name says one shape and whose content is the other is refused.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_with_retries
from snap_panel.fetch.wayback import EXCEL, RefusedBytes, archive_captures, require_magic
from snap_panel.paths import RAW_DIR

SOURCE_ID = "tx"
DASHBOARD_CSV_URL = "https://pmas-tableau-iamo.hhs.state.tx.us/t/PMD/views/SNAP_Web_Report/County_SNAP.csv"
DASHBOARD_VIEW_URL = "https://pmas-tableau-iamo.hhs.state.tx.us/t/PMD/views/SNAP_Web_Report/County_SNAP"  # the crosstab is downloaded from the view's UI
CROSSTAB_NAME = "county_table"  # Tableau names the download after the sheet
WAYBACK_PREFIX = "hhs.texas.gov/sites/default/files/documents/snap-cases"

DASHBOARD_CSV = require_magic(b"County,Measure Names,", b"\xef\xbb\xbfCounty,Measure Names,", what="the County_SNAP CSV header")
_CROSSTAB_START = "Month, Year of Fiscal Month".encode("utf-16-le")
CROSSTAB_CSV = require_magic(b"\xff\xfe" + _CROSSTAB_START, b"Month, Year of Fiscal Month", b"\xef\xbb\xbfMonth, Year of Fiscal Month", what="the County_Table crosstab header")


def fetch_tx(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    wayback: bool = False,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the dashboard's latest-month county CSV; with `wayback`, also every
    Wayback capture of the monthly county and statewide workbooks."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records = [archive_with_retries(SOURCE_ID, DASHBOARD_CSV_URL, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, client=client, check=DASHBOARD_CSV)]
        if wayback:
            records += archive_captures(
                SOURCE_ID, WAYBACK_PREFIX, check=EXCEL,
                raw_dir=raw_dir, fetch_date=fetch_date, client=client, pause=pause, log=log,
            )
        return records
    finally:
        if own:
            client.close()


def url_for_import(path: Path) -> str:
    """A dashboard export, any .csv: a name with County_Table in it is a crosstab from the view's UI,
    any other a County_SNAP CSV; the content is checked against the name before the copy is named."""
    if path.suffix.lower() != ".csv":
        raise ValueError(f"{path.name}: only dashboard CSV exports are imported (County_SNAP.csv from the URL, or the County_Table crosstab)")
    return DASHBOARD_VIEW_URL if CROSSTAB_NAME in path.name.lower() else DASHBOARD_CSV_URL


def check_import(data: bytes) -> None:
    try:
        DASHBOARD_CSV(data)
    except RefusedBytes:
        try:
            CROSSTAB_CSV(data)
        except RefusedBytes:
            raise RefusedBytes(f"expected the County_SNAP CSV header or the County_Table crosstab header, got {data[:40]!r}") from None


def filename_for_import(path: Path, data: bytes) -> str:
    from snap_panel.parse.tx import csv_month, decode_dashboard_text, is_crosstab

    text = decode_dashboard_text(data)
    crosstab = is_crosstab(text)
    if crosstab != (CROSSTAB_NAME in path.name.lower()):
        raise ValueError(f"{path.name}: the content is {'a County_Table crosstab' if crosstab else 'a County_SNAP CSV'}; name the file for what it holds")
    return f"{'County_Table' if crosstab else 'County_SNAP'}_{csv_month(text)}.csv"
