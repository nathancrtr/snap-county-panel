"""Wisconsin: DHS "FoodShare Wisconsin: Reports and Data" page and its yearly workbooks.

The page links three workbooks per calendar year under stable names,
`fs-recipients-cy<YY>` (persons), `fs-assistance-cy<YY>` (assistance groups) and
`fs-benefits-cy<YY>` (USD); 2011 to 2024 are .xls and 2025 on are .xlsx. A few
older years slip the names (`fs-recipient-cy14`, `fs-benefit-cy14`); those are
before FIRST_YEAR and are not matched. The yearly unduplicated files share the
prefix and are not fetched. Hrefs are taken from the page. The current year's
files are rewritten as months are added, so the vintage is the fetch date. The
page's bytes differ on every visit, so it is stored only when a document it
links or a date it prints changes (`archive_page`).

Each workbook is archived under its own file name; the parser reads the series
and year from it.
"""

from __future__ import annotations

import datetime as dt
import io
import re
import time
import zipfile
from pathlib import Path
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_page, archive_with_retries, filename_from_url
from snap_panel.paths import RAW_DIR

SOURCE_ID = "wi"
INDEX_URL = "https://www.dhs.wisconsin.gov/foodshare/rsdata.htm"
FIRST_YEAR = 2023
PAUSE_SECONDS = 1.0
SERIES = ("recipients", "assistance", "benefits")

_HREF = re.compile(r'href="([^"]*/fs-(recipients|assistance|benefits)-cy(\d{2})\.(xlsx?))"')
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def discover_workbooks(page_html: str, first_year: int = FIRST_YEAR, base_url: str = INDEX_URL) -> dict[tuple[int, str], str]:
    """Map (year, series) -> absolute URL for years >= first_year.

    Every year from first_year to the latest listed must have all three series."""
    found: dict[tuple[int, str], str] = {}
    for href, series, yy, _ext in _HREF.findall(page_html):
        year = 2000 + int(yy)
        if year < first_year:
            continue
        url = urljoin(base_url, href)
        if found.setdefault((year, series), url) != url:
            raise RuntimeError(f"WI index links {series} {year} to two files: {found[(year, series)]} and {url}")
    if not found:
        raise RuntimeError(f"WI index lists no workbooks from {first_year}; the page layout changed")
    last = max(y for y, _ in found)
    for year in range(first_year, last + 1):
        for series in SERIES:
            if (year, series) not in found:
                raise RuntimeError(f"WI index has no {series} workbook for {year}")
    return dict(sorted(found.items()))


def check_workbook(data: bytes) -> None:
    """Refuse anything that is neither an .xlsx package nor an OLE2 .xls file."""
    if data.startswith(_OLE2_MAGIC):
        return
    if not data.startswith(b"PK\x03\x04"):
        raise RuntimeError(f"not an Excel workbook (starts {data[:40]!r})")
    try:
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    except zipfile.BadZipFile as e:
        raise RuntimeError(f"not an xlsx workbook: {e}") from e
    if "xl/workbook.xml" not in names:
        raise RuntimeError("zip has no xl/workbook.xml; not an xlsx workbook")


def fetch_wi(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = PAUSE_SECONDS,
) -> list[FetchRecord]:
    """Archive every yearly workbook from FIRST_YEAR on, and the DHS reports page when it changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        workbooks, records = archive_page(SOURCE_ID, index_url, lambda t: discover_workbooks(t, base_url=index_url), raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)
        for url in workbooks.values():
            time.sleep(pause)
            records.append(
                archive_with_retries(
                    SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date,
                    filename=filename_from_url(url), client=client, check=check_workbook,
                )
            )
        return records
    finally:
        if own:
            client.close()
