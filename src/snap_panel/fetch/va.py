"""Virginia: VDSS monthly SNAP participation reports, one .xls per month.

The SNAP Participation Reports page links one workbook per month under
/media/vdss/benefit-programs/documents/snap/participation-reports/: the
current and previous years in folders by year, and the year before those under
archived-participation-reports-3yr-only/. The folder name suggests a
three-year limit, and the page holds three calendar years, so a month would
stay two to three years; none has been seen to leave it. VDSS's archive page
linked 36 workbooks, every month of 2021 to 2023, on 2026-12-04
(docs/sources/va.md, sections 1 and 6). The month comes from the file name,
which spells it inconsistently (Jan, June, July, Sept) and once joins the
year with a hyphen (Dec_2024-Participation_Report.xls). Each
workbook is archived as `<YYYY-MM>_<original name>`; a parser should check
that label against the "For the Month of" line the sheet prints.

A participation-reports link whose name this module cannot read is not guessed
at: the run archives every workbook it can name and then raises, naming the rest
for a person. The page is stored only when a document it links or a date it
prints changes (`archive_page`), because its banner changes with the season.

Months older than the page are in the Wayback Machine, under the old site's
/files/about/reports/financial_assistance/food_stamps/participation/<year>/
(captured 2019 to March 2026; the 2023 names drop "Participation_" in
January to March, January_2023_Report.xls). `fetch va --wayback` archives
every capture there from FIRST_MONTH on, each under its capture date and named
`<timestamp>_<original name>` (fetch/wayback.py), with the CDX listing as the
record of what was there.
"""

from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_page, archive_with_retries, filename_from_url
from snap_panel.fetch.wayback import EXCEL, Capture, archive_captures
from snap_panel.paths import RAW_DIR

SOURCE_ID = "va"
INDEX_URL = "https://www.dss.virginia.gov/relief/food-assistance/snap/snap-policy--procedures/snap-participation-reports/"
REPORTS_PATH = "/media/vdss/benefit-programs/documents/snap/participation-reports/"
OLD_FILES_PREFIX = "dss.virginia.gov/files/about/reports/financial_assistance/food_stamps/participation/"
FIRST_MONTH = "2023-01"

_LINK = re.compile(r'href="([^"]*' + re.escape(REPORTS_PATH) + r'[^"]+)"', re.IGNORECASE)
_NAME = re.compile(r"^([A-Za-z]+)_(\d{4})[_-](?:Participation_)?Report\.xlsx?$", re.IGNORECASE)
_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


class UnreadLinks(RuntimeError):
    """The page links participation reports whose names do not say their month."""


def month_of(filename: str) -> str | None:
    """YYYY-MM from a report's file name, or None when the name is not one this module reads."""
    m = _NAME.match(filename)
    if not m or m.group(1).lower() not in _MONTHS:
        return None
    return f"{m.group(2)}-{_MONTHS[m.group(1).lower()]:02d}"


def discover_reports(page_html: str, base_url: str = INDEX_URL) -> tuple[dict[str, str], list[str]]:
    """Map YYYY-MM -> absolute workbook URL, and list the report links whose month could not be read."""
    found: dict[str, str] = {}
    unread: list[str] = []
    for href in _LINK.findall(page_html):
        url = urljoin(base_url, href.replace("&amp;", "&"))
        month = month_of(unquote(filename_from_url(url)))
        if month is None:
            if url not in unread:
                unread.append(url)
            continue
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"VA page links {month} to two files: {found[month]} and {url}")
    return dict(sorted(found.items())), unread


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{unquote(filename_from_url(url))}"


def fetch_va(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive every monthly workbook the participation-reports page links, and the page when it changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        (reports, unread), records = archive_page(
            SOURCE_ID, index_url, lambda t: discover_reports(t, index_url), wait=pause * 10,
            raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client,
        )
        if not reports:
            raise RuntimeError(f"VA page links no participation report it can name; the layout changed: {index_url}")
        for month, url in reports.items():
            time.sleep(pause)
            rec = archive_with_retries(SOURCE_ID, url, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename=archive_filename(month, url), client=client, check=EXCEL)
            log(f"{SOURCE_ID}: {month} {rec.bytes} bytes, {'new' if rec.stored else 'unchanged since ' + str(rec.same_as)}")
            records.append(rec)
        if unread:
            raise UnreadLinks(f"VA page links {len(unread)} report(s) whose month is not in the name; the rest were archived: " + ", ".join(unread))
        return records
    finally:
        if own:
            client.close()


def keep_capture(c: Capture) -> bool:
    """A Wayback capture worth archiving: a workbook whose name gives a month from FIRST_MONTH on."""
    month = month_of(c.name)
    return month is not None and month >= FIRST_MONTH


def fetch_va_wayback(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the old site's captured workbooks from FIRST_MONTH on, and the CDX listing."""
    return archive_captures(
        SOURCE_ID, OLD_FILES_PREFIX, since=FIRST_MONTH[:4], keep=keep_capture, check=EXCEL,
        raw_dir=raw_dir, fetch_date=fetch_date, client=client, pause=pause, log=log,
    )
