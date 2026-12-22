"""Louisiana: LDH "Program Statistics" PDFs, one index page per state fiscal year.

Each SFY (July to June) has a page `/page/program-statistics-<Y>-<Y+1>` whose
SNAP section links a dozen PDFs. Four are archived, chosen by link text:

    Participation Report by Parish and Region   ..._Part_Reg.pdf
    SNAP Recipients by Age                      ..._Age.pdf
    Applications Processed                      ..._Apps.pdf
    Cases Closed by Reason                      ..._Closures.pdf

The FITAP section further down the same page reuses link texts such as
"Applications Processed", so links are taken only from the SNAP section: from
the heading anchored `id="SNAP"` to the next <h2>. File-name case differs
between years (`fy2025_fs_` against `fy2026_FS_`), which is why hrefs come from
the page and are never built.

The SFY files are cumulative and overwritten in place as months are added, so
every fetch is a vintage; archive() stores a new copy only when the bytes
change. Pages start at SFY 2025-26, which holds the July 2025 baseline, and
continue a year at a time until a page answers 404, or through the year after
the current SFY at most; the current year's page exists before the year is over
and holds a partial file. A page prints the time it was generated, so it is
stored only when a document it links or a date it prints changes
(`archive_page`).

ldh.la.gov answers the project agent with 403 and serves browsers; archive()
retries with the browser agent and logs which one succeeded.

`fetch la --wayback` also archives the Wayback Machine's captures of the SFY
2026 closures report made before LDH's file of July 2026 (Last-Modified
2026-07-13, the copy every fetch since 2026-10-04 has found). There is one:
LDH's file of December 2025 (Last-Modified 2025-12-15), captured 2026-01-16.
The two files head two of the same pages a month apart, the July file's
September 2025 figures are in no earlier copy, and the December file's
November 2025 figures are in no month of the July file (docs/sources/la.md,
section 11). LDH no longer serves the December file, and this is the only
Wayback capture from before the July file. It is archived because `parse la`
compares it with the file it reads (AGENTS.md, on data/raw; decided
2026-12-08): the parse takes no row from it, prints the months the two print
differently, and stops on one the panel publishes that carries no
`effective_month_disputed`. Each capture is stored under its capture date
and named `<timestamp>_<original name>` (fetch/wayback.py), with the CDX
listing of the file's address.
"""

from __future__ import annotations

import datetime as dt
import re
from html import unescape
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_page, filename_from_url
from snap_panel.fetch.wayback import PDF, Capture, archive_captures
from snap_panel.paths import RAW_DIR

SOURCE_ID = "la"
INDEX_URL = "https://ldh.la.gov/page/program-statistics-{y}-{y1}"
FIRST_SFY = 2025  # SFY 2024-25, July 2024 to June 2025; named by the year it ends, as LDH names files. From 2025 (decided 2026-10-24) so the year before the window is in every vintage `parse la` reads
CLOSURES_2026 = "ldh.la.gov/assets/docs/searchable/OFS/Statistics/Stats25-26/SNAP/fy2026_FS_Closures.pdf"
CLOSURES_JULY_2026 = "20260713"  # LDH's file of July 2026; every capture Wayback serves from then on holds the bytes archived 2026-10-04 (checked 2026-12-08)

# link text in the SNAP section -> report key used by the parser
REPORTS = {
    "Participation Report by Parish and Region": "part_reg",
    "SNAP Recipients by Age": "age",
    "Applications Processed": "apps",
    "Cases Closed by Reason": "closures",
}

_SNAP_SECTION = re.compile(r'<h2[^>]*>\s*<a id="SNAP"></a>(.*?)(?=<h2)', re.S)
_LINK = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)


def index_url(sfy: int) -> str:
    return INDEX_URL.format(y=sfy - 1, y1=sfy)


def index_filename(sfy: int) -> str:
    return f"program-statistics-{sfy - 1}-{sfy}.html"


def discover_reports(page_html: str, base_url: str) -> dict[str, str]:
    """Map report key -> absolute PDF URL from the page's SNAP section."""
    sections = _SNAP_SECTION.findall(page_html)
    if len(sections) != 1:
        raise RuntimeError(f"{base_url}: expected one SNAP section, found {len(sections)}; the page layout changed")
    found: dict[str, str] = {}
    for href, inner in _LINK.findall(sections[0]):
        text = " ".join(unescape(re.sub(r"<[^>]+>", "", inner)).split())
        key = REPORTS.get(text)
        if key is None:
            continue
        url = urljoin(base_url, unescape(href))
        if urlparse(url).hostname != "ldh.la.gov" or not url.lower().endswith(".pdf"):
            raise RuntimeError(f"{base_url}: {text!r} links {url}, not a PDF on ldh.la.gov")
        if key in found:
            raise RuntimeError(f"{base_url}: {text!r} is linked twice in the SNAP section")
        found[key] = url
    missing = [t for t, k in REPORTS.items() if k not in found]
    if missing:
        raise RuntimeError(f"{base_url}: SNAP section has no link {missing}")
    return found


def _is_pdf(data: bytes) -> None:
    if not data.startswith(b"%PDF-"):
        raise RuntimeError(f"expected a PDF, got {data[:40]!r}")


def fetch_la(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    first_sfy: int = FIRST_SFY,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive the four SNAP PDFs of every SFY page from first_sfy until one answers 404, and each page that changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    last_sfy = fetch_date.year + (1 if fetch_date.month >= 7 else 0) + 1
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    records: list[FetchRecord] = []
    try:
        for sfy in range(first_sfy, last_sfy + 1):
            url = index_url(sfy)
            try:
                reports, page = archive_page(SOURCE_ID, url, lambda t: discover_reports(t, url), raw_dir=raw_dir, fetch_date=fetch_date, filename=index_filename(sfy), client=client)
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404 and sfy > first_sfy:
                    break
                raise
            records += page
            for pdf_url in reports.values():
                records.append(archive(SOURCE_ID, pdf_url, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename_from_url(pdf_url), client=client, check=_is_pdf))
        return records
    finally:
        if own:
            client.close()


def keep_closures_capture(c: Capture) -> bool:
    """A capture of the SFY 2026 closures report made before LDH's file of July 2026 (module docstring)."""
    return c.name.lower() == Path(CLOSURES_2026).name.lower() and c.timestamp < CLOSURES_JULY_2026


def fetch_la_wayback(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the CDX listing of the SFY 2026 closures report and its captures from before LDH's file of July 2026."""
    return archive_captures(
        SOURCE_ID, CLOSURES_2026, keep=keep_closures_capture, check=PDF,
        raw_dir=raw_dir, fetch_date=fetch_date, client=client, pause=pause, log=log,
    )
