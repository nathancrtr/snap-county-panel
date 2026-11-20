"""Michigan: MDHHS Green Book (DHS-Pub-67), one PDF a month.

The Green Book index page holds no file links. Its list is a Sitecore SXA
search component that loads results by script, so the file list comes from
the search JSON behind it. The query's `s`, `v` and `itemid` GUIDs are read
from the archived index page's `search-results` component (its
`data-properties` attribute), not hard-coded, because a site rebuild would
change them. The JSON is fetched with a page size large enough for every
result and refused if it reports more results than it returns.

Each result's link text names the month ("Green Book - DHS-Pub-67 July 2025")
and its `Html` carries one PDF link, which is archived as given (with its
`?rev=` hash, which changes when a file is re-uploaded) under the name
`<YYYY-MM>_<original name>`; the parser checks that month against the one
printed on Table 24. Results before FIRST_MONTH are ignored, whatever their
titles (the oldest are "Tables for <Month> <YYYY>" and footnote files).

Akamai refuses any user agent containing "github", which the project agent
does, so every fetch goes through archive.download's browser fallback and is
logged with the browser agent.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import time
from pathlib import Path
from urllib.parse import quote, urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_with_retries, filename_from_url
from snap_panel.fetch.wayback import PDF, RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "mi"
INDEX_URL = "https://www.michigan.gov/mdhhs/inside-mdhhs/reports-stats/green-book"
FIRST_MONTH = "2023-01"
PAGE_SIZE = 500  # 260 results on 2026-10-13

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

_PROPERTIES = re.compile(r"""data-properties=(?:"([^"]*)"|'([^']*)')""")
_LINK = re.compile(r'<a\s[^>]*class="content-title-link"[^>]*href="([^"]+)"[^>]*>\s*(.*?)\s*</a>', re.S)
_ANY_MONTH = re.compile(r"(" + "|".join(MONTHS) + r")[ -](\d{4})\s*$", re.I)
_TITLE = re.compile(r"^Green Book - DHS-Pub-67 (" + "|".join(MONTHS) + r") (\d{4})$")


def search_properties(page_html: str) -> dict:
    """The search-results component's properties: endpoint, s, v, itemid, defaultSortOrder.

    Several components carry data-properties (the search box has an itemid but
    empty s and v); the results list is the one with all three GUIDs and
    autoFireSearch."""
    found = []
    for dq, sq in _PROPERTIES.findall(page_html):
        try:
            props = json.loads(html.unescape(dq or sq))
        except json.JSONDecodeError:
            continue
        if isinstance(props, dict) and props.get("autoFireSearch") and all(props.get(k) for k in ("endpoint", "s", "v", "itemid")):
            found.append(props)
    if len(found) != 1:
        raise RuntimeError(f"MI index has {len(found)} search-results components with s, v and itemid; expected one")
    return found[0]


def search_url(props: dict, base_url: str = INDEX_URL, page_size: int = PAGE_SIZE) -> str:
    order = props.get("defaultSortOrder") or "Created Date sort,Descending"
    return (
        f"{urljoin(base_url, props['endpoint'])}?s={props['s']}&itemid={props['itemid']}&v={props['v']}"
        f"&p={page_size}&o={quote(order, safe=',')}"
    )


def check_search_json(data: bytes) -> None:
    """A `check` for archive(): the bytes are the search JSON and hold every result."""
    try:
        doc = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise RefusedBytes(f"expected the SXA search JSON, got {data[:40]!r}") from e
    if not isinstance(doc, dict) or "Results" not in doc or "Count" not in doc:
        raise RefusedBytes(f"search JSON has no Results/Count: keys {sorted(doc) if isinstance(doc, dict) else type(doc)}")
    if doc["Count"] != len(doc["Results"]):
        raise RefusedBytes(f"search JSON reports {doc['Count']} results but returns {len(doc['Results'])}; raise PAGE_SIZE")


def discover_reports(search_json: str, base_url: str = INDEX_URL, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Map YYYY-MM -> absolute PDF URL for every Green Book from first_month on.

    A result is in the window when its link text, or failing that its Path,
    ends in a month and year >= first_month. Inside the window a result must
    have exactly one PDF link titled "Green Book - DHS-Pub-67 <Month> <YYYY>",
    no month may appear twice, and no month may be missing between
    first_month and the latest listed."""
    found: dict[str, str] = {}
    for r in json.loads(search_json)["Results"]:
        links = _LINK.findall(r.get("Html") or "")
        label = links[0][1] if len(links) == 1 else (r.get("Path") or "").rsplit("/", 1)[-1]
        m = _ANY_MONTH.search(label)
        if not m:
            continue
        month = f"{m.group(2)}-{MONTHS.index(m.group(1).capitalize()) + 1:02d}"
        if month < first_month:
            continue
        if len(links) != 1:
            raise RuntimeError(f"MI search result {r.get('Path')!r} has {len(links)} links; expected one PDF")
        href, title = links[0][0], html.unescape(links[0][1])
        t = _TITLE.match(title)
        if not t:
            raise RuntimeError(f"MI search result title is not 'Green Book - DHS-Pub-67 <Month> <YYYY>': {title!r}")
        url = urljoin(base_url, html.unescape(href))
        if not filename_from_url(url).lower().endswith(".pdf"):
            raise RuntimeError(f"MI {month} links to {url}, not a PDF")
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"MI search lists {month} twice: {found[month]} and {url}")
    if found:
        y, mo = map(int, first_month.split("-"))
        expected = []
        while f"{y:04d}-{mo:02d}" <= max(found):
            expected.append(f"{y:04d}-{mo:02d}")
            y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
        missing = [m for m in expected if m not in found]
        if missing:
            raise RuntimeError(f"MI search lists no Green Book for {missing}")
    return dict(sorted(found.items()))


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{filename_from_url(url)}"


def fetch_mi(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    first_month: str = FIRST_MONTH,
    log=print,
) -> list[FetchRecord]:
    """Archive the index page, the search JSON and every Green Book from first_month on."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    repo_root = raw_dir.parents[1]
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        index = archive_with_retries(SOURCE_ID, index_url, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)
        props = search_properties((repo_root / index.path).read_text(encoding="utf-8", errors="replace"))
        time.sleep(pause)
        search = archive_with_retries(
            SOURCE_ID, search_url(props, index_url), wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date,
            filename="search.json", client=client, check=check_search_json,
        )
        reports = discover_reports((repo_root / search.path).read_text(encoding="utf-8"), index_url, first_month)
        if not reports:
            raise RuntimeError(f"MI search lists no Green Book from {first_month}; the listing changed")
        records = [index, search]
        for i, (month, url) in enumerate(reports.items(), 1):
            time.sleep(pause)
            rec = archive_with_retries(
                SOURCE_ID, url, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date,
                filename=archive_filename(month, url), client=client, check=PDF,
            )
            records.append(rec)
            log(f"mi: {i}/{len(reports)} {month} {rec.bytes} bytes {'stored' if rec.stored else 'unchanged'}")
        return records
    finally:
        if own:
            client.close()
