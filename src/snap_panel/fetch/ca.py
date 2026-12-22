"""California: the CDSS CF 256, CF 296 and CF 18 workbooks and the CalFresh
dashboard workbook.

Four index pages (docs/sources/ca.md):

- The CF 256 page (formerly DFA 256) lists one workbook per state fiscal year
  through April 2024 and one rolling file, "CF256 May 2024 and Ongoing.xlsx",
  re-released whole each month. Only the rolling file is fetched: it holds
  July 2025 and every later month. The fiscal-year DFA 256 files predate the
  May 2024 series break.
- The CalFresh Data Dashboard page links one "Raw Data (Excel)" workbook,
  also re-released whole, carrying the application, denial, timeliness and
  churn measures.
- The CF 296 page (caseload movement) links one workbook per state fiscal
  year, `CF296FY<YY>-<YY>.xlsx` from FY 2016-17, and the rolling
  "CF 296 July 2025 and Ongoing.xlsx". Every one is fetched (decided
  2026-10-15): the repo is the archive, and each file is re-released whole.
- The CF 18 page (churn) links one workbook per state fiscal year,
  `CF18FY<YY>-<YY>.xlsx` from FY 2020-21. Every one is fetched.

The workbook links are read from the pages, so a renamed file is followed and
a page whose links are not what the discover function expects stops the fetch.
Each page carries a token that differs on every visit, so it is archived, under
its own name (all would otherwise be index.html), only when a
document it links or a date it prints changes (`archive_page`). `report_of` says which report a
workbook's file name belongs to; the parse command sorts the archive by it.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_page
from snap_panel.fetch.wayback import require_magic
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ca"
CF256_INDEX_URL = "https://www.cdss.ca.gov/inforesources/research-and-data/calfresh-data-tables/dfa256"
DASHBOARD_INDEX_URL = "https://www.cdss.ca.gov/inforesources/data-portal/research-and-data/calfresh-data-dashboard"
CF296_INDEX_URL = "https://www.cdss.ca.gov/inforesources/research-and-data/calfresh-data-tables/cf296"
CF18_INDEX_URL = "https://www.cdss.ca.gov/inforesources/data-portal/research-and-data/calfresh-data-tables/cf-18"
CF256_PAGE_NAME = "cf256_index.html"
DASHBOARD_PAGE_NAME = "dashboard_index.html"
CF296_PAGE_NAME = "cf296_index.html"
CF18_PAGE_NAME = "cf18_index.html"
REPORTS = ("cf256", "cf296", "cf18", "dashboard")

XLSX = require_magic(b"PK\x03\x04", what="an xlsx workbook")

_XLSX_HREF = re.compile(r'href="([^"]+\.xlsx)"', re.IGNORECASE)


def _xlsx_links(page_html: str, base_url: str) -> list[str]:
    out = []
    for href in _XLSX_HREF.findall(page_html):
        url = quote(urljoin(base_url, html.unescape(href)), safe=":/%?&=")
        if not (urlparse(url).hostname or "").endswith("cdss.ca.gov"):
            raise RuntimeError(f"CA page links a workbook on {urlparse(url).hostname!r}, not cdss.ca.gov: {url}")
        if url not in out:
            out.append(url)
    return out


def report_of(filename: str) -> str:
    """Which report an archived workbook's file name belongs to: cf256 for the
    rolling "CF256 May 2024 and Ongoing.xlsx", cf296 for "CF 296 July 2025 and
    Ongoing.xlsx" and CF296FY*, cf18 for CF18FY*, dashboard for "Master data
    PUBLIC ACCESSIBLE.xlsx"."""
    key = "".join(filename.upper().split())
    for report in ("cf256", "cf296", "cf18"):
        if key.startswith(report.upper()):
            return report
    if key.startswith("MASTERDATA"):
        return "dashboard"
    raise ValueError(f"not a California workbook this fetcher knows: {filename!r}")


def is_cf256(filename: str) -> bool:
    """True for the rolling CF 256 workbook's name; the fiscal-year files are DFA256FY*."""
    return filename.upper().startswith("CF256")


def _named(urls: list[str], report: str) -> list[str]:
    out = []
    for u in urls:
        try:
            if report_of(unquote(Path(urlparse(u).path).name)) == report:
                out.append(u)
        except ValueError:
            pass
    return out


def discover_cf256(page_html: str, base_url: str = CF256_INDEX_URL) -> str:
    """The rolling CF 256 workbook: the one linked file named CF256*, not DFA256FY*."""
    hits = _named(_xlsx_links(page_html, base_url), "cf256")
    if len(hits) != 1:
        raise RuntimeError(f"CF 256 page should link one CF256 workbook, found {hits}; the page changed")
    return hits[0]


def discover_dashboard(page_html: str, base_url: str = DASHBOARD_INDEX_URL) -> str:
    """The dashboard's raw-data workbook: the page's only xlsx link."""
    hits = _xlsx_links(page_html, base_url)
    if len(hits) != 1:
        raise RuntimeError(f"CalFresh dashboard page should link one xlsx, found {hits}; the page changed")
    return hits[0]


def is_cf296_rolling(filename: str) -> bool:
    """True for "CF 296 July 2025 and Ongoing.xlsx", the file that holds the window."""
    return report_of(filename) == "cf296" and "ONGOING" in filename.upper()


def discover_cf296(page_html: str, base_url: str = CF296_INDEX_URL) -> list[str]:
    """Every CF 296 workbook the page links, the rolling file among them exactly once."""
    hits = _named(_xlsx_links(page_html, base_url), "cf296")
    rolling = [u for u in hits if is_cf296_rolling(unquote(Path(urlparse(u).path).name))]
    if len(rolling) != 1:
        raise RuntimeError(f"CF 296 page should link one rolling 'and Ongoing' workbook, found {rolling} among {hits}; the page changed")
    return hits


def discover_cf18(page_html: str, base_url: str = CF18_INDEX_URL) -> list[str]:
    """Every CF 18 workbook the page links; there must be at least one."""
    hits = _named(_xlsx_links(page_html, base_url), "cf18")
    if not hits:
        raise RuntimeError(f"CF 18 page links no CF18 workbook among {_xlsx_links(page_html, base_url)}; the page changed")
    return hits


def fetch_ca(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive every workbook the four index pages link, and each page that changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=300.0)
    records: list[FetchRecord] = []
    try:
        for index_url, page_name, discover in (
            (CF256_INDEX_URL, CF256_PAGE_NAME, discover_cf256),
            (DASHBOARD_INDEX_URL, DASHBOARD_PAGE_NAME, discover_dashboard),
            (CF296_INDEX_URL, CF296_PAGE_NAME, discover_cf296),
            (CF18_INDEX_URL, CF18_PAGE_NAME, discover_cf18),
        ):
            found, page = archive_page(SOURCE_ID, index_url, lambda t: discover(t, index_url), raw_dir=raw_dir, fetch_date=fetch_date, filename=page_name, client=client)
            records += page
            for url in [found] if isinstance(found, str) else found:
                records.append(archive(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, client=client, check=XLSX))
        return records
    finally:
        if own:
            client.close()
