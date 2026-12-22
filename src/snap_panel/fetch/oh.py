"""Ohio: ODJFS Public Assistance Monthly Statistics (PAMS) Caseload Summary Reports.

The PAMS page lists no links in its HTML. It embeds a table widget whose rows
come from a CSV on dam.assets.ohio.gov (`csvUrl` in the page's serialized
props), one row per month: Date (YYYY/MM), Month, URL. The CSV's own name
changes when the table is edited (PAMS_6.18.26_7.csv on 2026-10-02), so it is
discovered from the page, and archived itself as the listing of record. The
page is stored only when it names another CSV (`archive_page`). Report URLs do not follow one pattern: the folder alternates between
jfs.ohio.gov/pams and jfs.ohio.gov/PRC and later rows carry a version segment.

The page answers the project agent with a 404 and serves browsers; archive()
retries with the browser agent and logs which one succeeded. Each PDF is
archived as `<YYYY-MM>_<original name>`, YYYY-MM from the listing's Date column;
the parser checks that against the month printed in the PDF.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
from pathlib import Path
from urllib.parse import quote, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_page, filename_from_url
from snap_panel.fetch.wayback import PDF
from snap_panel.paths import RAW_DIR

SOURCE_ID = "oh"
INDEX_URL = "https://jfs.ohio.gov/public-assistance/public-assistance-monthly-statistics-pams"
FIRST_MONTH = "2025-01"

# The page's props are a JSON string inside a script, so quotes may be backslash-escaped.
_CSV_URL = re.compile(r'csvUrl\\?":\\?"(https://[^"\\]+\.csv)')
_DATE = re.compile(r"^(\d{4})/(\d{2})$")


def discover_listing(page_html: str) -> str:
    urls = set(_CSV_URL.findall(page_html))
    if len(urls) != 1:
        raise RuntimeError(f"OH PAMS page should embed one report-list CSV, found {sorted(urls)}; the page layout changed")
    return urls.pop()


def discover_reports(listing_csv: str, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Map YYYY-MM -> PDF URL, for monthly rows >= first_month.

    Rows that are not a single month (the 2018 state fiscal year summary) are skipped."""
    lines = listing_csv.lstrip("\ufeff").splitlines()
    # The widget's CSV starts with a column-type row ("s,s,h") and a blank row before the header.
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == "Date,Month,URL")
    except StopIteration:
        raise RuntimeError("OH report list has no Date,Month,URL header") from None
    found: dict[str, str] = {}
    for row in csv.DictReader(io.StringIO("\n".join(lines[start:]))):
        m = _DATE.match((row["Date"] or "").strip())
        if not m:
            continue
        month = f"{m[1]}-{m[2]}"
        if month < first_month:
            continue
        url = quote(row["URL"].strip(), safe=":/%?&=")
        host = urlparse(url).hostname or ""
        if not host.endswith("ohio.gov"):
            raise RuntimeError(f"OH report list links {month} to {host!r}, not an ohio.gov host")
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"OH report list links {month} to two files: {found[month]} and {url}")
    return dict(sorted(found.items()))


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{filename_from_url(url)}"


def fetch_oh(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive the PAMS page's report-list CSV, every monthly report from FIRST_MONTH on, and the page when it names another list."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    repo_root = raw_dir.parents[1]
    try:
        listing_url, page = archive_page(SOURCE_ID, index_url, discover_listing, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)
        listing = archive(SOURCE_ID, listing_url, raw_dir=raw_dir, fetch_date=fetch_date, client=client)
        reports = discover_reports((repo_root / listing.path).read_text(encoding="utf-8-sig"))
        if not reports:
            raise RuntimeError(f"OH report list has no months from {FIRST_MONTH}")
        records = [*page, listing]
        for month, url in reports.items():
            records.append(archive(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=archive_filename(month, url), client=client, check=PDF))
        return records
    finally:
        if own:
            client.close()
