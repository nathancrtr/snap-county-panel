"""Minnesota: DHS "SNAP statewide and county level statistics" yearly workbooks.

One xlsx per calendar year, re-issued whole every month under a new
`tcm1053-NNNNNN` id; the old id goes 404. The ids are linked only from the
DHS financial-reports landing page, and the site's bot wall (Radware)
refuses most requests for it, while the workbooks themselves download with
plain HTTP once a URL is known (docs/sources/mn.md).

So discovery is split. A person saves the landing page from their browser
into data/import/mn/ and `snap-panel import mn` archives it against
LANDING_URL; `snap-panel fetch mn` then reads the newest archived landing
page, finds every `snap-cy<YYYY>...xlsx` link on it and archives the
workbooks by HTTP, each under its own DHS file name. `fetch mn --url` takes
workbook URLs straight from the command line for the case where a landing
page is not on hand (how the archive was seeded on 2026-10-13). A workbook
dropped into the import folder is accepted too, against the DHS asset URL
its name implies.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive_with_retries, read_log
from snap_panel.fetch.wayback import EXCEL
from snap_panel.paths import RAW_DIR, REPO_ROOT

SOURCE_ID = "mn"
LANDING_URL = "https://mn.gov/dhs/about-us/forms-resources/reports/financial-reports-and-forecasts/"
LANDING_FILENAME = "financial-reports-and-forecasts.html"
ASSET_BASE = "https://mn.gov/dhs/assets/"
# snap-cy2026-0326_tcm1053-742429.xlsx, snap-cy2024v2_tcm1053-718684.xlsx, snap-cy2023-1223v3_tcm1053-606518.xlsx
WORKBOOK_NAME = re.compile(r"^snap-cy(\d{4})[A-Za-z0-9-]*_tcm1053-\d+\.xlsx$")
_WORKBOOK_LINK = re.compile(r'''href=["']([^"']*?/dhs/assets/(snap-cy\d{4}[A-Za-z0-9-]*_tcm1053-\d+\.xlsx))["']''')


def workbook_year(name: str) -> int:
    m = WORKBOOK_NAME.match(name)
    if not m:
        raise ValueError(f"{name}: not a DHS SNAP workbook name (snap-cy<YYYY>..._tcm1053-<id>.xlsx)")
    return int(m.group(1))


def discover_workbooks(landing_html: str, base_url: str = LANDING_URL) -> dict[int, str]:
    """Year -> absolute xlsx URL from the landing page's links; a year linked twice to different files raises."""
    found: dict[int, str] = {}
    for href, name in _WORKBOOK_LINK.findall(landing_html):
        year = workbook_year(name)
        url = urljoin(base_url, href)
        if found.setdefault(year, url) != url:
            raise RuntimeError(f"MN landing page links {year} to two workbooks: {found[year]} and {url}")
    if not found:
        raise RuntimeError("MN landing page has no snap-cy<YYYY> workbook links; the page changed or the saved copy is the bot wall")
    return dict(sorted(found.items()))


def url_for_import(path: Path) -> str:
    """The URL an imported file was downloaded from: the landing page for an HTML save, the asset URL for a workbook."""
    if path.suffix.lower() in (".html", ".htm"):
        return LANDING_URL
    workbook_year(path.name)
    return ASSET_BASE + path.name


def check_import(data: bytes) -> None:
    """A workbook, or an HTML save that links at least one snap-cy workbook.

    The whole file is read: the landing page is over a megabyte and the
    links sit well past its first part. The bot wall has no such link, which
    is the test; the real page may itself carry the bot manager's script."""
    if data.startswith(b"PK\x03\x04"):
        return
    if not _WORKBOOK_LINK.search(data.decode("utf-8", errors="replace")):
        raise ValueError("an HTML import must be the DHS landing page with its snap-cy workbook links; a bot-wall page or a web archive has none")


def latest_landing_page(raw_dir: Path = RAW_DIR) -> Path | None:
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.url == LANDING_URL and r.path]
    return (REPO_ROOT / recs[-1].path) if recs else None


def fetch_mn(
    *,
    urls: list[str] | None = None,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 1.0,
) -> list[FetchRecord]:
    """Archive every workbook the newest archived landing page links, or the given URLs."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    if urls is None:
        landing = latest_landing_page(raw_dir)
        if landing is None:
            raise RuntimeError("no archived MN landing page; save it from a browser into data/import/mn/ and run `snap-panel import mn`, or pass --url")
        urls = list(discover_workbooks(landing.read_text(encoding="utf-8", errors="replace")).values())
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records = []
        for i, url in enumerate(urls):
            name = url.rsplit("/", 1)[-1]
            workbook_year(name)
            if i and pause:
                import time

                time.sleep(pause)
            records.append(archive_with_retries(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=name, client=client, check=EXCEL))
        return records
    finally:
        if own:
            client.close()
