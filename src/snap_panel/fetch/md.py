"""Maryland: the DHS Family Investment Administration's All Program Monthly Statistical Report.

One PDF per state fiscal year (July to June), from SFY 2023. The year in
progress is reissued each month with one more column filled, under a file name
that carries its latest month (`SFY-2027-...-October-2026.pdf`), and the name
it had the month before stops resolving. So there is nothing to build a URL
from: every fetch reads the folder listing and takes whatever file each fiscal
year has that day. An edition of a year in progress therefore arrives as a new
URL and is stored as its own copy; a finished year's file keeps its name and
dedupes. The parser reads every archived edition and keeps the newest copy of
each month.

The listing is a static directory page whose links are relative to
/documents/. The calendar-year files before SFY 2023 and the two archive
subfolders are left alone (docs/sources/md.md). A PDF whose name starts with
2023 or a later year in any other form than the fiscal-year files' stops the
fetch, so a renamed file is not passed over.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, filename_from_url
from snap_panel.fetch.wayback import PDF
from snap_panel.paths import RAW_DIR

SOURCE_ID = "md"
LISTING_URL = "https://dhs.maryland.gov/documents/?dir=Data+and+Reports/FIA/Statistical+Reports"
FIRST_SFY = 2023  # July 2022 to June 2023, the first fiscal-year file and the one holding January 2023

# href="Data%20and%20Reports/FIA/Statistical%20Reports/SFY-2026-All-Prg-MoStat-Public-Web-w-Charts-June-2026.pdf"
_PDF_LINK = re.compile(r'href="([^"]*\.pdf)"', re.IGNORECASE)
_FILE_NAME = re.compile(r"^SFY-(\d{4})-All-Prg-MoStat-Public-Web-w-Charts-.*\.pdf$")
# A year at the start of a file name, after "SFY" or "FY" or neither and followed by a hyphen or a space,
# which is where both the fiscal-year files (SFY-2024-All-...) and the calendar-year files
# before them (2022-All-..., 2017%20-%20All%20Prg...) carry it.
_YEAR_FIRST = re.compile(r"^(?:S?FY(?:-|_|%20| )?)?(\d{4})(?:-|%20| )", re.IGNORECASE)
_MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
# ...-data-through-June-2024.pdf, ...-October-2026.pdf
_THROUGH = re.compile(r"-(" + "|".join(_MONTH_NAMES) + r")-(\d{4})\.pdf$")


def sfy_of(name: str) -> int:
    """The state fiscal year an archived report's file name carries."""
    m = _FILE_NAME.match(name)
    if not m:
        raise ValueError(f"{name!r} is not a Maryland fiscal-year statistical report")
    return int(m.group(1))


def through_month(name: str) -> str:
    """The last month ("YYYY-MM") an archived report prints, from the month and year that end its
    file name. Raises on a name that does not end in one, or on a month outside the fiscal year
    the name carries."""
    sfy = sfy_of(name)
    m = _THROUGH.search(name)
    if not m:
        raise ValueError(f"{name!r} does not end in the month the report runs through (-<Month>-<YYYY>.pdf)")
    month, year = _MONTH_NAMES.index(m.group(1)) + 1, int(m.group(2))
    if (year + 1 if month >= 7 else year) != sfy:
        raise ValueError(f"{name!r}: {m.group(1)} {year} is not in state fiscal year {sfy}")
    return f"{year:04d}-{month:02d}"


def discover_reports(listing_html: str, base_url: str = LISTING_URL, first_sfy: int = FIRST_SFY) -> dict[int, str]:
    """Map state fiscal year -> absolute PDF URL, for every fiscal-year file the listing holds from first_sfy on.

    A PDF whose name starts with a year from first_sfy on (`_YEAR_FIRST`) and does not fit the
    fiscal-year files' name raises, because a renamed file would otherwise be passed over while
    the fetch succeeds. Two files for one fiscal year raise too. The folder has put two files of
    one year side by side before (the calendar-year files of 2018, 2019 and 2020 each have a
    FINAL and a PRELIMINARY edition), and nothing here says which of two is the edition to read."""
    found: dict[int, str] = {}
    for href in _PDF_LINK.findall(listing_html):
        name = href.rsplit("/", 1)[-1]
        m = _FILE_NAME.match(name)
        if m is None:
            year_first = _YEAR_FIRST.match(name)
            if year_first and int(year_first.group(1)) >= first_sfy:
                raise RuntimeError(f"Maryland listing has a PDF for {year_first.group(1)} whose name does not fit "
                                   f"SFY-<YYYY>-All-Prg-MoStat-Public-Web-w-Charts-...pdf: {name}; the naming changed")
            continue
        year = int(m.group(1))
        if year < first_sfy:
            continue
        url = urljoin(base_url, href)
        if found.setdefault(year, url) != url:
            raise RuntimeError(f"Maryland listing has two files for SFY {year}: {found[year]} and {url}")
    return dict(sorted(found.items()))


def fetch_md(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    listing_url: str = LISTING_URL,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive the folder listing and the report of every state fiscal year from FIRST_SFY on."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records = [archive(SOURCE_ID, listing_url, raw_dir=raw_dir, fetch_date=fetch_date, filename="listing.html", client=client)]
        listing_html = (raw_dir.parents[1] / records[0].path).read_text(encoding="utf-8", errors="replace") if records[0].path else ""
        reports = discover_reports(listing_html, listing_url)
        if FIRST_SFY not in reports:
            raise RuntimeError(f"Maryland listing has no SFY {FIRST_SFY} report (found {sorted(reports)}); the folder changed")
        gaps = sorted(set(range(FIRST_SFY, max(reports) + 1)) - set(reports))
        if gaps:
            raise RuntimeError(f"Maryland listing skips SFY {gaps} (found {sorted(reports)}); the folder changed")
        for url in reports.values():
            records.append(archive(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename_from_url(url), client=client, check=PDF))
        return records
    finally:
        if own:
            client.close()
