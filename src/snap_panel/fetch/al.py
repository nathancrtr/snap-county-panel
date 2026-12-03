"""Alabama: the Department of Human Resources' monthly statistical report.

The Facts and Figures page lists one PDF per month under "Detailed Monthly
Statistical Reporting for DHR Services", each linked with the month's
abbreviation. The files are named STAT<MM><YY>.pdf and sit under the folder of
the month they were uploaded in, which is not the report's month (July 2025 is
2025/09/STAT0725.pdf), and a re-upload carries a suffix (STAT1124-2.pdf), so
links are taken from the archived page and never built. The month comes from
the file name; the parser checks it against the month printed in the report.
Each PDF is archived as `<YYYY-MM>_<original name>`.

Names from before 2023 that do not fit the pattern (STAT0712_2.pdf,
STAT03132.pdf) fall outside FIRST_MONTH and are not read. From FIRST_MONTH on
a link that starts like a report and does not fit the pattern stops the
fetch, and so does a run of months with one missing, because a month the
page links under a new kind of name would otherwise be a hole nothing
reports.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, filename_from_url
from snap_panel.fetch.wayback import PDF
from snap_panel.paths import RAW_DIR

SOURCE_ID = "al"
INDEX_URL = "https://dhr.alabama.gov/facts-and-figures/"
FIRST_MONTH = "2023-01"

# href="https://dhr.alabama.gov/wp-content/uploads/2025/09/STAT0725.pdf"; a re-upload ends -2.pdf.
_REPORT_LINK = re.compile(r'[^"]*/STAT(\d{2})(\d{2})(?:-\d+)?\.pdf')
# Anything that starts like a report, whatever follows the four digits (STAT0712_2.pdf, a query string).
_REPORT_LIKE = re.compile(r'href="([^"]*/stat(\d{2})(\d{2})[^"/]*)"', re.IGNORECASE)


def discover_reports(page_html: str, base_url: str = INDEX_URL, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Map YYYY-MM (from the file name) -> absolute PDF URL, for months >= first_month."""
    found: dict[str, str] = {}
    for href, mm, yy in _REPORT_LIKE.findall(page_html):
        month = f"20{yy}-{mm}"
        if month < first_month:
            continue
        if not _REPORT_LINK.fullmatch(href):
            raise RuntimeError(f"Alabama index links a report under a name that is not STAT<MM><YY>.pdf: {href}")
        if not 1 <= int(mm) <= 12:
            raise RuntimeError(f"Alabama index links a report with month {mm}: {href}")
        url = urljoin(base_url, href)
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"Alabama index links {month} to two files: {found[month]} and {url}")
    return dict(sorted(found.items()))


def months_through(first: str, last: str) -> list[str]:
    """Every YYYY-MM from first to last."""
    y, m = int(first[:4]), int(first[5:])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{filename_from_url(url)}"


def fetch_al(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive the Facts and Figures page and every monthly report it links from FIRST_MONTH on."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records = [archive(SOURCE_ID, index_url, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)]
        page_html = (raw_dir.parents[1] / records[0].path).read_text(encoding="utf-8", errors="replace") if records[0].path else ""
        reports = discover_reports(page_html, index_url)
        if FIRST_MONTH not in reports:
            raise RuntimeError(f"Alabama index has no STAT<MM><YY>.pdf link for {FIRST_MONTH}; the page layout changed")
        skipped = sorted(set(months_through(FIRST_MONTH, max(reports))) - set(reports))
        if skipped:
            raise RuntimeError(f"Alabama index links no report for {skipped} though it links later months")
        for month, url in reports.items():
            records.append(archive(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=archive_filename(month, url), client=client, check=PDF))
        return records
    finally:
        if own:
            client.close()
