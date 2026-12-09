"""Oklahoma: OKDHS's SFY 2026 SNAP county table, archived ahead of a parser.

Table 3 of OKDHS's annual statistical tables gives SNAP cases and persons by
county for one state fiscal year (July to June), as unduplicated totals and
monthly averages (docs/sources/ok.md). The SFY 2026 workbook,
`T3_Table_SNAP_SFY26.xlsx`, also keeps the monthly county counts behind its
averages, July 2025 to June 2026, as the cached values of links to an internal
OKDHS workbook. OKDHS re-saves its files in place and no other archive holds
this one, so it is archived before anything reads it (decided 2026-12-08).
Every run downloads it, and the archiver stores a copy only when its bytes
differ from the last one stored, so a re-saved file is a new vintage.

Only the SFY 2026 table is fetched. Its page, "2026 Statistical Tables",
links one Table 3. The earlier years' tables are linked from other pages,
and SFY 2024's and 2025's store their annual figures as plain numbers, with
no months behind them (docs/sources/ok.md, section 2).

The page is read on every run to check that its "SNAP (food benefits)" link
still points at XLSX_URL, and is not stored. The address is fixed here, so
the fetch does not need the page to find the file, and `data/raw/` holds
pipeline inputs only. When the page links something else, or nothing, the
workbook at XLSX_URL is archived first and LinkMoved is raised after (or in
place of the download's error, when the old address no longer answers), so a
renamed file is noticed without losing the copy at the old address. Bytes
that do not start with the ZIP signature an xlsx has are refused before
anything is written.
"""

from __future__ import annotations

import datetime as dt
import html
import re
import time
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, FetchRecord, archive_with_retries, download
from snap_panel.fetch.wayback import require_magic
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ok"
INDEX_URL = "https://oklahoma.gov/okdhs/about-us/ar2026/stats.html"
XLSX_URL = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-document-library/excel/T3_Table_SNAP_SFY26.xlsx"
LINK_TEXT = "SNAP (food benefits)"

XLSX = require_magic(b"PK\x03\x04", what="an xlsx workbook")

_ANCHOR = re.compile(r'<a\b[^>]*\bhref="([^"]*)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")


class LinkMoved(RuntimeError):
    """The page's SNAP link no longer points at XLSX_URL; what it links now needs a person."""


def snap_links(page_html: str, base_url: str = INDEX_URL) -> list[str]:
    """The absolute address of every link whose text is LINK_TEXT, in page order, each once."""
    out: list[str] = []
    for href, inner in _ANCHOR.findall(page_html):
        if " ".join(html.unescape(_TAG.sub("", inner)).split()) == LINK_TEXT:
            url = urljoin(base_url, html.unescape(href))
            if url not in out:
                out.append(url)
    return out


def _get(url: str, *, client: httpx.Client, tries: int = 4, wait: float = 10.0) -> httpx.Response:
    """A 2xx response, retried on a dropped connection or a RETRY_STATUSES response."""
    for attempt in range(tries):
        try:
            resp, _ = download(url, client=client)
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError as e:
            if e.response.status_code not in RETRY_STATUSES or attempt == tries - 1:
                raise
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))
    raise AssertionError("unreachable")


def fetch_ok(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 2.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Check the page's SNAP link and archive the SFY 2026 workbook; raise LinkMoved after archiving if the link moved."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        page = _get(INDEX_URL, client=client, wait=pause * 10)
        linked = snap_links(page.content.decode("utf-8", errors="replace"))
        time.sleep(pause)
        moved = None
        if linked != [XLSX_URL]:
            moved = f"{SOURCE_ID}: {INDEX_URL} links {LINK_TEXT!r} to {', '.join(linked) or 'nothing'}, not {XLSX_URL}"
        try:
            rec = archive_with_retries(SOURCE_ID, XLSX_URL, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, client=client, check=XLSX)
        except httpx.HTTPStatusError as e:
            if moved:
                raise LinkMoved(f"{moved}, which answers {e.response.status_code}; find what the page links now") from e
            raise
        log(f"{SOURCE_ID}: {Path(XLSX_URL).name} {rec.bytes} bytes, {'new' if rec.stored else 'unchanged since ' + str(rec.same_as)}")
        if moved:
            raise LinkMoved(f"{moved}; the workbook there was archived, find what the page links now")
        return [rec]
    finally:
        if own:
            client.close()
