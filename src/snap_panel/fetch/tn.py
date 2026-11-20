"""Tennessee: DHS "SNAP Statistical Information" page and its monthly participation reports.

The page lists one report per month as a PDF and as an Excel workbook, under a
year heading. File names are irregular ("2025-07 SNAP Participation Report
July 2025.xlsx", "2023 -02 SNAP Participation Report.pdf", "SNAP Participation
Report 2023 January.xlsx"), so the page supplies the hrefs and the report month
is read from the name by one of two patterns; a name that matches neither
raises. The parser confirms the month against the labels inside the file.

The source note said workbooks begin in October 2023. The page links them for
every month from January 2022, so every month from FIRST_MONTH has both formats.
Both are archived; the parser reads the workbooks.

Each file is archived as `<YYYY-MM>.<pdf|xlsx>`, YYYY-MM being the report
month (the newest of the three months the file holds).
"""

from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path
from urllib.parse import unquote, urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_with_retries
from snap_panel.fetch.wayback import EXCEL, PDF
from snap_panel.paths import RAW_DIR

SOURCE_ID = "tn"
INDEX_URL = "https://www.tn.gov/humanservices/for-families/supplemental-nutrition-assistance-program-snap/snap-statistical-information.html"
FIRST_MONTH = "2023-01"
PAUSE_SECONDS = 1.0

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

_HREF = re.compile(r'href="([^"]*Participation(?:%20| )Report[^"]*\.(?:pdf|xlsx))"', re.I)
# "2025-07 SNAP ...", "2023 10 SNAP ...", "2023 -02 SNAP ..."
_NUMERIC_NAME = re.compile(r"^(\d{4})[ -]{1,2}(\d{2}) SNAP Participation Report")
# "SNAP Participation Report 2023 January.xlsx"
_NAMED_NAME = re.compile(r"^SNAP Participation Report (\d{4}) (" + "|".join(MONTH_NAMES) + r")\.")


def report_month(url: str) -> str:
    """YYYY-MM from the file name in a report URL."""
    name = unquote(url.rsplit("/", 1)[-1])
    if m := _NUMERIC_NAME.match(name):
        year, month = int(m[1]), int(m[2])
    elif m := _NAMED_NAME.match(name):
        year, month = int(m[1]), MONTH_NAMES.index(m[2]) + 1
    else:
        raise RuntimeError(f"TN report name not understood: {name!r}")
    if not 1 <= month <= 12:
        raise RuntimeError(f"TN report name has month {month}: {name!r}")
    return f"{year:04d}-{month:02d}"


def discover_reports(page_html: str, base_url: str = INDEX_URL, first_month: str = FIRST_MONTH) -> dict[tuple[str, str], str]:
    """Map (YYYY-MM, 'pdf' | 'xlsx') -> absolute URL, for months >= first_month.

    The page links January 2023's workbook twice (in the PDF and the Excel
    line); a repeat of the same URL is one report, two URLs for one report raise."""
    found: dict[tuple[str, str], str] = {}
    for href in _HREF.findall(page_html):
        url = urljoin(base_url, href)
        try:
            month = report_month(url)
        except RuntimeError:
            # Pre-2022 names are irregular ("2019_06 Snap ...", "SNAP_Participation_<Month>_<YYYY>"); only those may go unread.
            years = re.findall(r"(?<!\d)(20\d{2})(?!\d)", unquote(url.rsplit("/", 1)[-1]))
            if years and max(years) < first_month[:4]:
                continue
            raise
        if month < first_month:
            continue
        key = (month, url.rsplit(".", 1)[-1].lower())
        if found.setdefault(key, url) != url:
            raise RuntimeError(f"TN index links {key} to two files: {found[key]} and {url}")
    return dict(sorted(found.items()))


def archive_filename(month: str, kind: str) -> str:
    return f"{month}.{kind}"


def fetch_tn(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = PAUSE_SECONDS,
) -> list[FetchRecord]:
    """Archive the TN page and every monthly report, PDF and workbook, from FIRST_MONTH on."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records = [archive(SOURCE_ID, index_url, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)]
        page_html = (raw_dir.parents[1] / records[0].path).read_text(encoding="utf-8", errors="replace")
        reports = discover_reports(page_html, index_url)
        months = {m for m, _ in reports}
        if not months or any((m, "xlsx") not in reports for m in months):
            raise RuntimeError("TN index lacks a workbook for some month from FIRST_MONTH; the page layout changed")
        for (month, kind), url in reports.items():
            time.sleep(pause)
            records.append(
                archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=archive_filename(month, kind), client=client,
                                     check=EXCEL if kind == "xlsx" else PDF)
            )
        return records
    finally:
        if own:
            client.close()
