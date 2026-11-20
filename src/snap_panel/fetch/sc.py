"""South Carolina: DSS monthly SNAP participation reports ("Tab 13").

The DSS SNAP data page lists one PDF per month, newest first, each linked with
the text MM/YYYY. The PDFs live under per-file media ids (/media/<id>/<name>.pdf)
and their file names are not consistent (febtab13.pdf, july-2026-snap-tab13.pdf,
maytab13-june-2024.pdf for May 2024), so links are discovered by their link
text on the archived page. The title attributes are unreliable too (December
2025 is titled 12/2026). Each PDF is archived as `<YYYY-MM>_<original name>`,
where YYYY-MM is the page's label; the parser checks that label against the
month printed in the PDF.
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

SOURCE_ID = "sc"
INDEX_URL = "https://dss.sc.gov/about/data-and-resources/family-assistance-data/supplemental-nutrition-assistance-program-snap/"
FIRST_MONTH = "2025-01"

# <a ... href="/media/<id>/<name>.pdf" ...>MM/YYYY</a>; title attributes can span lines but are HTML-escaped, so [^>] is safe.
_REPORT_LINK = re.compile(r'<a\s[^>]*href="(/media/[^"]+\.pdf)"[^>]*>\s*(\d{2})/(\d{4})\s*</a>')


def discover_reports(page_html: str, base_url: str = INDEX_URL, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Map YYYY-MM (from the link text) -> absolute PDF URL, for months >= first_month."""
    found: dict[str, str] = {}
    for href, mm, yyyy in _REPORT_LINK.findall(page_html):
        month = f"{yyyy}-{mm}"
        if month < first_month:
            continue
        url = urljoin(base_url, href)
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"SC index links {month} to two files: {found[month]} and {url}")
    return dict(sorted(found.items()))


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{filename_from_url(url)}"


def fetch_sc(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive the SC SNAP data page and every monthly report from FIRST_MONTH on."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records = [archive(SOURCE_ID, index_url, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)]
        page_html = (raw_dir.parents[1] / records[0].path).read_text(encoding="utf-8", errors="replace") if records[0].path else ""
        reports = discover_reports(page_html, index_url)
        if not reports:
            raise RuntimeError(f"SC index has no MM/YYYY report links from {FIRST_MONTH}; the page layout changed")
        for month, url in reports.items():
            records.append(archive(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=archive_filename(month, url), client=client, check=PDF))
        return records
    finally:
        if own:
            client.close()
