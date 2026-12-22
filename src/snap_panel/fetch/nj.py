"""New Jersey: DFD Current Program Statistics (CPS), one PDF per month.

The CPS page groups its links under one collapsible heading per calendar year
(`<div>2026</div>`), each a list of links whose text is the month name. File
names are irregular (`CPS_June2026.pdf`, `CPS_Dec2024.pdf`, `cps_sept23.pdf`,
`cps_aprr21.pdf`, `cps_apr22_rev.pdf`), so the month comes from the heading and
the link text, never from the file name, and the href is taken as linked. The
year directory in the href (`/pdf/cps/<YYYY>/`) must agree with the heading.

Each PDF is archived as `<YYYY-MM>_<original name>`; the parser checks that
label against the month printed in Table 7. The page carries a number that
differs on every visit, so it is stored only when a document it links or a date
it prints changes (`archive_page`).
"""

from __future__ import annotations

import datetime as dt
import re
import time
from html import unescape
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_page, archive_with_retries, filename_from_url
from snap_panel.fetch.wayback import PDF, RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "nj"
INDEX_URL = "https://nj.gov/humanservices/dfd/news/reports/cps.shtml"
FIRST_MONTH = "2023-01"

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

# A year heading, then everything up to the next heading or the "Archived Reports" heading.
_YEAR_SECTION = re.compile(r"<div>\s*(\d{4})\s*</div>(.*?)(?=<div>\s*(?:\d{4}|Archived Reports)\s*</div>|\Z)", re.S)
_LINK = re.compile(r'<a\s[^>]*href="([^"]+\.pdf)"[^>]*>(.*?)</a>', re.S | re.I)
_YEAR_DIR = re.compile(r"/pdf/cps/(\d{4})/[^/]+$")


class FetchIncomplete(RuntimeError):
    """Some reports were archived and some were not."""


def discover_reports(page_html: str, base_url: str = INDEX_URL, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Map YYYY-MM (year heading + month link text) -> absolute PDF URL, for months >= first_month."""
    found: dict[str, str] = {}
    sections = _YEAR_SECTION.findall(page_html)
    if not sections:
        raise RuntimeError(f"{base_url}: no year headings; the page layout changed")
    for year, body in sections:
        for href, inner in _LINK.findall(body):
            text = " ".join(unescape(re.sub(r"<[^>]+>", "", inner)).split())
            if text not in MONTHS:
                raise RuntimeError(f"{base_url}: link {href!r} under {year} has text {text!r}, not a month name")
            d = _YEAR_DIR.search(href)
            if not d or d.group(1) != year:
                raise RuntimeError(f"{base_url}: link {href!r} sits under the {year} heading")
            month = f"{year}-{MONTHS.index(text) + 1:02d}"
            if month < first_month:
                continue
            url = urljoin(base_url, href)
            if found.setdefault(month, url) != url:
                raise RuntimeError(f"{base_url}: {month} is linked to two files: {found[month]} and {url}")
    return dict(sorted(found.items()))


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{filename_from_url(url)}"


def fetch_nj(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive every monthly report from FIRST_MONTH on, and the CPS index page when it changed.

    A report that still fails after retries is passed over so the rest are
    archived; the run then raises FetchIncomplete naming it."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        reports, records = archive_page(SOURCE_ID, index_url, lambda t: discover_reports(t, index_url), wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename="cps.shtml", client=client)
        if not reports:
            raise RuntimeError(f"{index_url}: no reports from {FIRST_MONTH}")
        failed = []
        for month, url in reports.items():
            if pause:
                time.sleep(pause)
            try:
                records.append(archive_with_retries(
                    SOURCE_ID, url, wait=pause * 10,
                    raw_dir=raw_dir, fetch_date=fetch_date, filename=archive_filename(month, url), client=client, check=PDF,
                ))
            except (RefusedBytes, httpx.HTTPStatusError, httpx.TransportError) as e:
                failed.append(url)
                log(f"{SOURCE_ID}: {url} failed: {e}")
        log(f"{SOURCE_ID}: {len(reports)} reports {min(reports)}..{max(reports)}, {len(failed)} failed")
        if failed:
            raise FetchIncomplete(f"{SOURCE_ID}: {len(failed)} reports not archived: {failed}")
        return records
    finally:
        if own:
            client.close()
