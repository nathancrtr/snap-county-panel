"""Colorado: CDHS "SNAP data and research" page and its per-year workbooks.

The page lists one Google Sheets link per calendar year under two headings,
"Application data" (link text "2025 SNAP application data by county") and
"Issuance data" ("2025 caseloads by county"; 2026 says "caseload"). The
issuance section also links multi-year averages, whose text does not start
with a year; they are not fetched. Each link is an uploaded .xlsx opened in
Sheets, and `/export?format=xlsx` returns the workbook. Google overwrites the
file behind one id as months are added, so the vintage is the fetch date.

The export URL redirects to a signed googleusercontent URL whose name is
meaningless, so each workbook is archived as `<year>_<series>.xlsx`, series
`caseload` or `applications`; the parser reads year and series from that name.
Google answers a sign-in or error page with status 200 when a file is not
public, so `check_xlsx` refuses bytes that are not an Excel workbook.

The page answers the project agent with a 403 and serves browsers; archive()
retries with the browser agent and logs which one succeeded. The page is stored
only when a document it links or a date it prints changes (`archive_page`; the
site restyles it between fetches).
"""

from __future__ import annotations

import datetime as dt
import html
import io
import re
import zipfile
from pathlib import Path

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_page
from snap_panel.paths import RAW_DIR

SOURCE_ID = "co"
INDEX_URL = "https://cdhs.colorado.gov/snap-data"
EXPORT_URL = "https://docs.google.com/spreadsheets/d/{id}/export?format=xlsx"
FIRST_YEAR = 2024  # 2025 holds the July 2025 baseline; 2024 is the pre-period

# page heading -> (series, link text a yearly workbook must have)
SECTIONS = {
    "Application data": ("applications", re.compile(r"^(\d{4}) SNAP application data by county$")),
    "Issuance data": ("caseload", re.compile(r"^(\d{4}) caseloads? by county$")),
}

_H3 = re.compile(r"<h3[^>]*>(.*?)</h3>", re.S)
_SHEET_LINK = re.compile(r'<a\s[^>]*href="https://docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]+)/[^"]*"[^>]*>(.*?)</a>', re.S)
_TAG = re.compile(r"<[^>]+>")


def _text(fragment: str) -> str:
    return " ".join(html.unescape(_TAG.sub(" ", fragment)).split())


def discover_workbooks(page_html: str, first_year: int = FIRST_YEAR) -> dict[tuple[int, str], str]:
    """Map (year, series) -> Google Sheets id, for years >= first_year.

    A section runs from its <h3> to the next one. Within it, a link whose text
    starts with a year must match the section's pattern; links without a
    leading year (the averages) are skipped."""
    heads = list(_H3.finditer(page_html))
    found: dict[tuple[int, str], str] = {}
    for title, (series, pattern) in SECTIONS.items():
        hits = [i for i, h in enumerate(heads) if _text(h.group(1)) == title]
        if len(hits) != 1:
            raise RuntimeError(f"CO page should have one {title!r} heading, found {len(hits)}; the page layout changed")
        i = hits[0]
        end = heads[i + 1].start() if i + 1 < len(heads) else len(page_html)
        for sheet_id, raw_text in _SHEET_LINK.findall(page_html[heads[i].end():end]):
            text = _text(raw_text)
            if not re.match(r"^\d{4}\b", text):
                continue
            m = pattern.match(text)
            if not m:
                raise RuntimeError(f"CO {title}: unrecognised yearly link {text!r}")
            year = int(m[1])
            if year < first_year:
                continue
            if found.setdefault((year, series), sheet_id) != sheet_id:
                raise RuntimeError(f"CO {title} links {year} to two workbooks: {found[(year, series)]} and {sheet_id}")
    for series, _ in SECTIONS.values():
        if not any(s == series for _, s in found):
            raise RuntimeError(f"CO page has no {series} workbooks from {first_year}")
    return dict(sorted(found.items()))


def archive_filename(year: int, series: str) -> str:
    return f"{year}_{series}.xlsx"


def check_xlsx(data: bytes) -> None:
    """Refuse anything that is not an .xlsx package (zip with xl/workbook.xml)."""
    if not data.startswith(b"PK\x03\x04"):
        raise RuntimeError(f"not an xlsx workbook (starts {data[:40]!r})")
    try:
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    except zipfile.BadZipFile as e:
        raise RuntimeError(f"not an xlsx workbook: {e}") from e
    if "xl/workbook.xml" not in names:
        raise RuntimeError("zip has no xl/workbook.xml; not an xlsx workbook")


def fetch_co(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
) -> list[FetchRecord]:
    """Archive every yearly caseload and application workbook from FIRST_YEAR, and the CDHS SNAP data page when it changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        workbooks, records = archive_page(SOURCE_ID, index_url, discover_workbooks, raw_dir=raw_dir, fetch_date=fetch_date, filename="index.html", client=client)
        for (year, series), sheet_id in workbooks.items():
            records.append(
                archive(
                    SOURCE_ID, EXPORT_URL.format(id=sheet_id), raw_dir=raw_dir, fetch_date=fetch_date,
                    filename=archive_filename(year, series), client=client, check=check_xlsx,
                )
            )
        return records
    finally:
        if own:
            client.close()
