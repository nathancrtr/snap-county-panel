"""Mississippi: MDHS monthly SNAP caseload reports (FS300A).

The landing page is JavaScript-assembled and its document slugs are hand-typed
and irregular (`june-26-snap-caseload` but `jun-25-snap-caseload`,
`aug-26-snap-caseload-report`), so files are discovered through the WordPress
REST API instead. Each document's title carries the month as typed ("Jul 25",
"MAR 26 &#8211; SNAP Caseload", "Sept 25", "Aug 26 SNAP Caseload Report") and
`acf.revisions` lists the uploaded PDFs, newest first, with a `false` document
in revisions that have none. Each PDF is archived as `<YYYY-MM>_<original
name>`, where YYYY-MM is the title's month; the parser checks it against the
title line printed in the PDF. The listing holds more than the reports, so it is
stored only when a document it lists or a date it prints changes
(`archive_page`).

Nothing before December 2024 is online (the archive was posted from July 2026).
"""

from __future__ import annotations

import datetime as dt
import json
import re
import time
from pathlib import Path

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_page, archive_with_retries, filename_from_url
from snap_panel.fetch.wayback import PDF
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ms"
API_URL = "https://www.mdhs.ms.gov/wp-json/wp/v2/document?search=caseload&per_page=100"
FIRST_MONTH = "2024-12"

MONTH_PREFIXES = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_TITLE = re.compile(r"^([A-Za-z]+) (\d{2})\b")


def title_month(title: str) -> str:
    """YYYY-MM from a document title as typed on the site."""
    m = _TITLE.match(title.strip())
    if not m or m.group(1)[:3].upper() not in MONTH_PREFIXES:
        raise RuntimeError(f"MS document title does not start '<Month> <YY>': {title!r}")
    return f"20{m.group(2)}-{MONTH_PREFIXES.index(m.group(1)[:3].upper()) + 1:02d}"


def discover_reports(api_json: str, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Map YYYY-MM (from the title) -> absolute PDF URL, for months >= first_month."""
    found: dict[str, str] = {}
    for doc in json.loads(api_json):
        title = re.sub(r"<[^>]+>", "", doc["title"]["rendered"])
        month = title_month(title)
        docs = [r["document"] for r in doc["acf"]["revisions"] if r.get("document")]
        if not docs:
            raise RuntimeError(f"MS document {doc['slug']!r} has no PDF in acf.revisions")
        url = docs[0]["url"]
        if month < first_month:
            continue
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"MS API lists {month} twice: {found[month]} and {url}")
    return dict(sorted(found.items()))


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{filename_from_url(url)}"


def fetch_ms(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    api_url: str = API_URL,
    client: httpx.Client | None = None,
    pause: float = 1.0,
) -> list[FetchRecord]:
    """Archive every monthly report from FIRST_MONTH on, and the REST API listing when it changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        reports, records = archive_page(SOURCE_ID, api_url, discover_reports, raw_dir=raw_dir, fetch_date=fetch_date, filename="documents.json", client=client)
        if not reports:
            raise RuntimeError(f"MS API lists no reports from {FIRST_MONTH}; the API changed")
        for month, url in reports.items():
            time.sleep(pause)
            records.append(archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=archive_filename(month, url), client=client, check=PDF))
        return records
    finally:
        if own:
            client.close()
