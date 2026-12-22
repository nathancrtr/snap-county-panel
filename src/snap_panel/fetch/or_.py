"""Oregon: ODHS SNAP data dashboard (named or_ because `or` is a keyword).

The landing page carries no download link. It embeds an iframe onto a GitHub
Pages file, `snap_2071_dashboard.html`, whose `<script type="application/json"
id="snap-data">` block holds every month in one JSON object. The same URL serves
each month's version (the file is replaced), so every fetch is a vintage. The
build number in the file name may change, so the iframe `src` is read from the
landing page and never hard-coded. The page's bytes differ on every visit, so it
is stored only when that address or the page's words change (`archive_page`):
its own sentence on the latest month has disagreed with the file
(docs/sources/or.md, section 6). The repository's git history is the
only older-vintage trail and is deliberately not fetched (Nathan, 2026-10-07).
"""

from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_page, archive_with_retries, filename_from_url, page_words
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "or"
INDEX_URL = "https://www.oregon.gov/odhs/data/Pages/snap-data.aspx"
PAUSE_SECONDS = 1.0

_IFRAME_SRC = re.compile(r'<iframe\s[^>]*src="([^"]+)"', re.IGNORECASE)
_DATA_BLOCK = re.compile(rb'<script\s[^>]*id="snap-data"')


def require_data_block(data: bytes) -> None:
    """The `check` for the dashboard: it holds the `snap-data` block the parser reads. The month's
    figures are in that block, so a page without it, served with status 200, is not a vintage."""
    if not _DATA_BLOCK.search(data):
        raise RefusedBytes(f"no snap-data block in the dashboard page: {data[:80]!r}")


def discover_dashboard(index_html: str, base: str = INDEX_URL) -> str:
    """Absolute URL of the dashboard file the landing page embeds."""
    srcs = [urljoin(base, s) for s in _IFRAME_SRC.findall(index_html)]
    dashboards = [s for s in srcs if urlparse(s).path.endswith(".html")]
    if len(dashboards) != 1:
        raise RuntimeError(f"OR landing page embeds {len(dashboards)} dashboard iframes ({srcs}), expected 1")
    return dashboards[0]


def fetch_or(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = PAUSE_SECONDS,
) -> list[FetchRecord]:
    """Archive the dashboard HTML the ODHS landing page embeds, as served, and the page when it changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        (url, _), index = archive_page(
            SOURCE_ID, index_url, lambda t: (discover_dashboard(t, index_url), page_words(t)),
            raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client,
        )
        time.sleep(pause)
        dashboard = archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename_from_url(url), client=client,
                                         check=require_data_block)
        return [*index, dashboard]
    finally:
        if own:
            client.close()
