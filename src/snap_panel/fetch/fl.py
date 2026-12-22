"""Florida: DCF ESS Standard Data Reports, the "Caseload" workbook.

The index page is a table of reports, one link each. The row whose link text is
"Caseload" points at one rolling workbook (`documents/57226.xlsx` in October
2026) holding every month since January 1993 for every county, so a fetch
archives that one file, and the page when a document it links or a
date it prints changes (`archive_page`; the site restyles the page between
fetches). DCF overwrites the workbook in place and revises earlier months
silently; the archiver stores a new vintage whenever the bytes change. The numeric document id may change, so the link is found by
its text, never written into the code.
"""

from __future__ import annotations

import datetime as dt
import html
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_page, archive_with_retries
from snap_panel.fetch.wayback import EXCEL
from snap_panel.paths import RAW_DIR

SOURCE_ID = "fl"
INDEX_URL = "https://myflfamilies.com/services/public-assistance/additional-resources-and-services/ess-standard"
LINK_TEXT = "Caseload"

_LINK = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
# The link text carries a hidden "(Excel opens in a new window)" for screen readers.
_HIDDEN = re.compile(r'<span[^>]*class="[^"]*visually-hidden[^"]*"[^>]*>.*?</span>', re.S | re.I)
_TAG = re.compile(r"<[^>]+>")


def _text(fragment: str) -> str:
    return " ".join(html.unescape(_TAG.sub(" ", _HIDDEN.sub(" ", fragment))).split())


def discover_caseload(page_html: str, base_url: str = INDEX_URL) -> str:
    """The absolute URL of the one link whose text is exactly "Caseload"."""
    hits = sorted({urljoin(base_url, href) for href, inner in _LINK.findall(page_html) if _text(inner) == LINK_TEXT})
    if len(hits) != 1:
        raise RuntimeError(f"FL ESS page should link one {LINK_TEXT!r} workbook, found {hits}; the page layout changed")
    if not hits[0].lower().endswith(".xlsx"):
        raise RuntimeError(f"FL {LINK_TEXT!r} link is not an .xlsx: {hits[0]}")
    return hits[0]


def fetch_fl(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = 1.0,
) -> list[FetchRecord]:
    """Archive the Caseload workbook the ESS Standard Reports page links, and the page when it changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        url, page = archive_page(SOURCE_ID, index_url, lambda t: discover_caseload(t, index_url), wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)
        if pause:
            time.sleep(pause)
        book = archive_with_retries(SOURCE_ID, url, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, client=client, check=EXCEL)
        return [*page, book]
    finally:
        if own:
            client.close()
