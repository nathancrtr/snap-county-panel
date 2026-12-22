"""Fetch and archive the FNA SNAP program-data page and its files.

The page (fna.usda.gov, formerly fns.usda.gov) links files whose names carry a
rolling numeric suffix (snap-persons-9.xlsx today), so files are discovered by
pattern on the page rather than hard-coded. The page is stored when those links
or its "Page updated" date change (`archive_page`).
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_page, download
from snap_panel.fetch.wayback import EXCEL, require_magic

ZIP = require_magic(b"PK\x03\x04", what="a zip")


def _check_for(url: str):
    """The byte check for a linked file, by its name: a block page served with status 200 must not
    enter the archive under a workbook's or zip's name."""
    name = url.lower().rsplit("?", 1)[0]
    if name.endswith(".zip"):
        return ZIP
    if name.endswith((".xlsx", ".xls")):
        return EXCEL
    return None
from snap_panel.paths import RAW_DIR

FNS_PAGE_URL = "https://www.fna.usda.gov/pd/supplemental-nutrition-assistance-program-snap"
FNS_PAGE_SOURCE_ID = "fns_data_page"

# source_id -> regex over href values on the page
FNS_FILE_PATTERNS: dict[str, re.Pattern[str]] = {
    "fns_state_monthly": re.compile(r"snap-zip-fy69tocurrent-\d+\.zip$"),
    "fns_state_latest_month": re.compile(r"snap-(persons|households|benefits)-\d+\.xlsx$"),
    "fns_county_biannual": re.compile(r"snap-zip-fns388a-\d+\.zip$"),
}

_HREF = re.compile(r'href="([^"]+)"')
_UPDATED = re.compile(r"Page updated:\s*([A-Za-z]+ \d{1,2}, \d{4})")


def discover_links(page_html: str, base_url: str = FNS_PAGE_URL) -> dict[str, list[str]]:
    """Map source_id -> absolute URLs found on the page, in page order, deduplicated."""
    found: dict[str, list[str]] = {k: [] for k in FNS_FILE_PATTERNS}
    for href in _HREF.findall(page_html):
        for source_id, pat in FNS_FILE_PATTERNS.items():
            if pat.search(href):
                url = urljoin(base_url, href)
                if url not in found[source_id]:
                    found[source_id].append(url)
    return found


def page_updated(page_html: str) -> str | None:
    m = _UPDATED.search(page_html)
    return m.group(1) if m else None


def fetch_fns(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    page_url: str = FNS_PAGE_URL,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive every file the FNA data page links that we track, and the page when those links or its "Page updated" date changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=300.0)
    try:
        (links, _), records = archive_page(
            FNS_PAGE_SOURCE_ID, page_url, lambda t: (discover_links(t, page_url), page_updated(t)),
            raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client,
        )
        missing = [k for k, v in links.items() if not v]
        if missing:
            raise RuntimeError(f"FNA page has no links matching {missing}; the page layout changed")
        for source_id, urls in links.items():
            for url in urls:
                records.append(archive(source_id, url, raw_dir=raw_dir, fetch_date=fetch_date, client=client, check=_check_for(url)))
        return records
    finally:
        if own:
            client.close()


__all__ = ["FNS_PAGE_URL", "FNS_FILE_PATTERNS", "discover_links", "page_updated", "fetch_fns", "download"]
