"""Illinois: IDHS "SNAP Data by Servicing Office" monthly HTML pages.

Discovery is index -> year -> month, all by link text, because IDHS item
numbers follow no pattern. The SNAP Data index (item 56952) links one page per
year ("SNAP Data 2025"); each year page links one page per month ("July 2025 -
SNAP Data by Servicing Office"). Every page is archived: the index as
`index.html`, year pages as `snap-data-<YYYY>.html`, month pages as
`<YYYY-MM>_item-<n>.html`, where YYYY-MM is the year page's label and the
parser checks it against the month printed on the page.

`fetch_il(offices=True)` also archives the IDHS office locator's Family
Community Resource Center listing for every county in its county drop-down
(`office-locator_<County>.html`). Those pages are the evidence behind the
office-to-county map in `crosswalk/il.py`; they are not needed to parse.

Pages are served without Last-Modified, and old months stay up as separate
items, so a revision would show up only as changed bytes; archive() stores a
new copy whenever that happens.
"""

from __future__ import annotations

import datetime as dt
import re
import time
from html import unescape
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_with_retries
from snap_panel.paths import RAW_DIR

SOURCE_ID = "il"
PAGE_URL = "https://www.dhs.state.il.us/page.aspx"
INDEX_URL = PAGE_URL + "?item=56952"
LOCATOR_URL = PAGE_URL + "?module=12"
# officetype 5 is "Family Community Resource Center" in the locator's office-type drop-down.
LOCATOR_COUNTY_URL = PAGE_URL + "?module=12&officetype=5&county={county}"
FIRST_YEAR = 2023
N_COUNTIES = 102
PAUSE = 1.5  # seconds between requests

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

_LINK = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_YEAR_TEXT = re.compile(r"SNAP Data (\d{4})")
# "February 2023- Snap Data by Servicing Office": spacing and case vary.
_MONTH_TEXT = re.compile(r"(" + "|".join(MONTHS) + r") (\d{4}) ?- SNAP Data by Servicing Office", re.IGNORECASE)
_ITEM = re.compile(r"(?:^|&)item=(\d+)(?:&|$)")
_COUNTY_SELECT = re.compile(r'<select name="SearchOffice\$CountyDropDownList"[^>]*>(.*?)</select>', re.S)
_OPTION = re.compile(r'<option[^>]*value="([^"]*)"[^>]*>')

MONTH_PAGE_MARK = b"Data by Servicing Office</h1>"
LOCATOR_PAGE_MARK = b"IDHS Offices and Service Providers for"


def _links(page_html: str, base: str) -> list[tuple[str, str]]:
    """(absolute url, link text with tags stripped and whitespace collapsed)."""
    out = []
    for href, inner in _LINK.findall(page_html):
        text = " ".join(unescape(re.sub(r"<[^>]+>", "", inner)).split())
        out.append((urljoin(base, unescape(href)), text))
    return out


def _item_url(url: str, where: str) -> str:
    """Canonical page.aspx?item=<n> URL; refuses links off the IDHS host."""
    parts = urlparse(url)
    m = _ITEM.search(parts.query)
    if parts.hostname != "www.dhs.state.il.us" or parts.path.lower() != "/page.aspx" or not m:
        raise RuntimeError(f"{where}: link {url} is not an IDHS page.aspx?item= page")
    return f"{PAGE_URL}?item={m.group(1)}"


def discover_years(index_html: str, first_year: int = FIRST_YEAR) -> dict[int, str]:
    """Year -> year-page URL from the SNAP Data index, for years >= first_year."""
    found: dict[int, str] = {}
    for url, text in _links(index_html, INDEX_URL):
        m = _YEAR_TEXT.fullmatch(text)
        if not m or int(m.group(1)) < first_year:
            continue
        year, url = int(m.group(1)), _item_url(url, "IL SNAP Data index")
        if found.setdefault(year, url) != url:
            raise RuntimeError(f"IL SNAP Data index links {year} to two pages: {found[year]} and {url}")
    return dict(sorted(found.items()))


def discover_months(year_html: str, year: int, base: str) -> dict[str, str]:
    """YYYY-MM -> month-page URL from one year page; a month labeled with another year raises."""
    found: dict[str, str] = {}
    for url, text in _links(year_html, base):
        m = _MONTH_TEXT.fullmatch(text)
        if not m:
            continue
        if int(m.group(2)) != year:
            raise RuntimeError(f"IL SNAP Data {year} page links {text!r}")
        month, url = f"{year:04d}-{MONTHS.index(m.group(1).capitalize()) + 1:02d}", _item_url(url, f"IL SNAP Data {year}")
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"IL SNAP Data {year} links {month} to two pages: {found[month]} and {url}")
    return dict(sorted(found.items()))


def discover_locator_counties(locator_html: str) -> list[str]:
    """County values from the office locator's county drop-down ('All' excluded)."""
    m = _COUNTY_SELECT.search(locator_html)
    if not m:
        raise RuntimeError("IL office locator has no county drop-down; the page layout changed")
    counties = [unescape(v) for v in _OPTION.findall(m.group(1)) if v]
    if len(counties) != N_COUNTIES or len(set(counties)) != N_COUNTIES:
        raise RuntimeError(f"IL office locator lists {len(counties)} counties, expected {N_COUNTIES}")
    return counties


def month_filename(month: str, url: str) -> str:
    return f"{month}_item-{_ITEM.search(urlparse(url).query).group(1)}.html"


def locator_filename(county: str) -> str:
    return "office-locator_" + re.sub(r"[^A-Za-z]+", "-", county).strip("-") + ".html"


def _require(mark: bytes, what: str):
    def check(data: bytes) -> None:
        if mark not in data:
            raise RuntimeError(f"{what}: response lacks {mark.decode()!r}; not the expected page")

    return check


def fetch_il(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    offices: bool = False,
    client: httpx.Client | None = None,
    pause: float = PAUSE,
) -> list[FetchRecord]:
    """Archive the index, the year pages from FIRST_YEAR, every month page they link,
    and with offices=True the office locator page for every county."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    records: list[FetchRecord] = []
    repo_root = raw_dir.parents[1]

    def get(url: str, filename: str, check=None) -> FetchRecord:
        if records:
            time.sleep(pause)
        rec = archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename, client=client, check=check)
        records.append(rec)
        return rec

    def text(rec: FetchRecord) -> str:
        return (repo_root / rec.path).read_text(encoding="utf-8", errors="replace")

    try:
        years = discover_years(text(get(INDEX_URL, "index.html")))
        if not years:
            raise RuntimeError(f"IL SNAP Data index links no year pages from {FIRST_YEAR}; the page layout changed")
        for year, url in years.items():
            months = discover_months(text(get(url, f"snap-data-{year}.html")), year, url)
            if not months:
                raise RuntimeError(f"IL SNAP Data {year} links no monthly 'SNAP Data by Servicing Office' pages")
            for month, murl in months.items():
                get(murl, month_filename(month, murl), _require(MONTH_PAGE_MARK, f"IL {month}"))
        if offices:
            for county in discover_locator_counties(text(get(LOCATOR_URL, "office-locator.html"))):
                get(LOCATOR_COUNTY_URL.format(county=quote(county)), locator_filename(county), _require(LOCATOR_PAGE_MARK, f"IL locator {county}"))
        return records
    finally:
        if own:
            client.close()
