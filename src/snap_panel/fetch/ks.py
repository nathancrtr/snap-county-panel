"""Kansas: DCF's Caseload Detail Report, one cumulative PDF per state fiscal year.

The Economic and Employment Services "Reports & Policies" page links one file
per state fiscal year (July to June), link text "Caseload Detail Report
SFY<YYYY>", SFY2012 to the year in progress. The addresses follow no one
pattern (`Documents/SFY2023_CntyCaseload_Rpt.pdf`,
`Documents/Reports/SFY2026_Cnty_Caseload_Rpt.pdf`,
`Documents/Reports/SFY2027%20Cnty%20Caseload%20Rpt.pdf`), so they are taken
from the page and never built (docs/sources/ks.md).

Each year's file is overwritten in place as DCF adds months, so every run
downloads every file from FIRST_SFY on and the archiver stores a copy only
when its bytes differ from the last one stored for the address; a finished
year's file dedupes. The parser reads every archived edition and keeps the
newest copy of each month.

The page is a SharePoint page whose style sheet links carry ids drawn anew on
every request, so its bytes differ each time. It is stored only when the
reports it links, their addresses and link texts, differ from those of the
last archived copy (Massachusetts's rule, fetch/ma.py). A run that finds no
new edition and no change to the links stores nothing.

A link whose text starts "Caseload Detail Report" and is not "Caseload Detail
Report SFY<YYYY>", two links for one year, a year from FIRST_SFY on that the
page skips, and a file whose name does not start with the year its link text
names (the parser takes the year from the archived name) stop the fetch.
"""

from __future__ import annotations

import datetime as dt
import html
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, FetchRecord, archive_bytes, archive_with_retries, download, filename_from_url, latest_archived, read_log
from snap_panel.fetch.wayback import PDF
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ks"
INDEX_URL = "https://www.dcf.ks.gov/services/ees/Pages/EESpolicies.aspx"
FIRST_SFY = 2020  # July 2019 to June 2020, the year holding October 2019, FNA's first month here
LINK_PREFIX = "Caseload Detail Report"

_ANCHOR = re.compile(r'<a\b[^>]*\bhref="([^"]*)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_LINK_TEXT = re.compile(r"Caseload Detail Report SFY(\d{4})")
_FILE_NAME = re.compile(r"^SFY(\d{4})[ _]")


def links(page_html: str, base_url: str = INDEX_URL) -> list[tuple[str, str]]:
    """Every link whose text starts LINK_PREFIX, as (absolute URL, text), in page order."""
    out = []
    for href, inner in _ANCHOR.findall(page_html):
        text = " ".join(html.unescape(_TAG.sub("", inner)).replace("​", "").split())
        if text.startswith(LINK_PREFIX):
            out.append((urljoin(base_url, html.unescape(href)), text))
    return out


def sfy_of(name: str) -> int:
    """The state fiscal year an archived report's file name starts with ("SFY2027 Cnty Caseload Rpt.pdf")."""
    m = _FILE_NAME.match(name)
    if not m:
        raise ValueError(f"{name!r} does not start with SFY<YYYY>")
    return int(m.group(1))


def discover_reports(page_html: str, base_url: str = INDEX_URL, first_sfy: int = FIRST_SFY) -> dict[int, str]:
    """Map state fiscal year -> PDF URL for every year from first_sfy on."""
    found: dict[int, str] = {}
    for url, text in links(page_html, base_url):
        m = _LINK_TEXT.fullmatch(text)
        if not m:
            raise RuntimeError(f"Kansas page links {text!r} ({url}), which is not 'Caseload Detail Report SFY<YYYY>'; the page changed")
        sfy = int(m.group(1))
        if sfy < first_sfy:
            continue
        name = filename_from_url(url)
        if not name.lower().endswith(".pdf") or _FILE_NAME.match(name) is None or sfy_of(name) != sfy:
            raise RuntimeError(f"Kansas page links SFY{sfy} to {name!r}, a name that does not start with SFY{sfy}; the naming changed")
        if found.setdefault(sfy, url) != url:
            raise RuntimeError(f"Kansas page links SFY{sfy} to two files: {found[sfy]} and {url}")
    if first_sfy not in found:
        raise RuntimeError(f"Kansas page links no Caseload Detail Report for SFY{first_sfy}; the page changed")
    gaps = sorted(set(range(first_sfy, max(found) + 1)) - set(found))
    if gaps:
        raise RuntimeError(f"Kansas page links no Caseload Detail Report for SFY {gaps} though it links later years")
    return dict(sorted(found.items()))


def last_listed(raw_dir: Path, index_url: str) -> list[tuple[str, str]] | None:
    """The report links of the last archived copy of the page, or None when no copy is on disk."""
    prior = latest_archived(read_log(raw_dir / "fetch_log.jsonl"), SOURCE_ID, index_url)
    path = raw_dir.parents[1] / prior.path if prior else None
    if path is None or not path.exists():
        return None
    return links(path.read_text(encoding="utf-8", errors="replace"), index_url)


def _get(url: str, *, client: httpx.Client, tries: int = 4, wait: float = 10.0) -> tuple[httpx.Response, str]:
    """A 2xx response and the agent that got it, retried on a dropped connection or a RETRY_STATUSES response."""
    for attempt in range(tries):
        try:
            resp, agent = download(url, client=client)
            resp.raise_for_status()
            return resp, agent
        except httpx.HTTPStatusError as e:
            if e.response.status_code not in RETRY_STATUSES or attempt == tries - 1:
                raise
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))
    raise AssertionError("unreachable")


def fetch_ks(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    wait: float = 30.0,
) -> list[FetchRecord]:
    """Archive every fiscal year's report from FIRST_SFY on, and the page when its links changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        resp, agent = _get(index_url, client=client, wait=wait)
        page_html = resp.content.decode("utf-8", errors="replace")
        reports = discover_reports(page_html, index_url)
        records = []
        if links(page_html, index_url) != last_listed(raw_dir, index_url):
            records.append(archive_bytes(
                SOURCE_ID, index_url, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename="EESpolicies.html",
                status=resp.status_code, content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
                last_modified=resp.headers.get("last-modified"), user_agent=agent,
            ))
        for url in reports.values():
            records.append(archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename_from_url(url),
                                                client=client, check=PDF, wait=wait))
        return records
    finally:
        if own:
            client.close()
