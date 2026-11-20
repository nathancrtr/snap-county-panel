"""Oregon: ODHS SNAP data dashboard (named or_ because `or` is a keyword).

The landing page carries no download link. It embeds an iframe onto a GitHub
Pages file, `snap_2071_dashboard.html`, whose `<script type="application/json"
id="snap-data">` block holds every month in one JSON object. The same URL serves
each month's version (the file is replaced), so every fetch is a vintage. The
build number in the file name may change, so the iframe `src` is read from the
archived landing page and never hard-coded. The repository's git history is the
only older-vintage trail and is deliberately not fetched (Nathan, 2026-10-07).
"""

from __future__ import annotations

import datetime as dt
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_with_retries, filename_from_url
from snap_panel.paths import RAW_DIR

SOURCE_ID = "or"
INDEX_URL = "https://www.oregon.gov/odhs/data/Pages/snap-data.aspx"
PAUSE_SECONDS = 1.0

_IFRAME_SRC = re.compile(r'<iframe\s[^>]*src="([^"]+)"', re.IGNORECASE)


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
    """Archive the ODHS landing page and the dashboard HTML it embeds, as served."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        index = archive_with_retries(SOURCE_ID, index_url, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)
        page_html = (raw_dir.parents[1] / index.path).read_text(encoding="utf-8", errors="replace")
        url = discover_dashboard(page_html, index_url)
        time.sleep(pause)
        dashboard = archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename_from_url(url), client=client)
        return [index, dashboard]
    finally:
        if own:
            client.close()
