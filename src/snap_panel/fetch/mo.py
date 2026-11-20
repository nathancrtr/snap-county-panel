"""Missouri: the FSD / MO HealthNet Monthly Management Report, one PDF a month.

The report reaches the archive by two routes (docs/sources/mo.md):

- dss.mo.gov media pages, January 2023 to February 2026. The Drupal sitemap
  lists one page per month, slugged
  `family-support-division-mo-healthnet-management-report-<month>-<yyyy>`;
  the page's PDF viewer names the real file in `data-src` (and in the iframe's
  `file=`). The file sits under its upload month, not the report month, and
  has one of two names, `fsd-mohealthnet-report-MMYY.pdf` or
  `MMYY-family-support-mohealthnet-report.pdf`; the report month is read
  from the MMYY. Two months are irregular and named here rather than
  generated: September 2023 has no page, so its file is listed in
  EXTRA_FILES; March 2024's file is served from the page slugged
  `...-january-2024-0`, listed in MISLABELLED_SLUGS. Any other page whose
  slug month disagrees with its file's MMYY stops the fetch.
- The DSS Records Request Center (GovQA), where new months land since March
  2026. Records are `BusinessDisplay.aspx?did=<n>`, titled
  `FSD MMR <Month> <YYYY>` (single months) or `FSD MMR <YYYY>` (whole
  years, not fetched: the monthly files cover the window). The directory
  is a postback grid, so the records are walked by did from 1 until
  RECORDS_GAP consecutive dids have no title. A record's file is
  `DownloadFile.aspx?sSessionID=&aid=<a>&fid=<f>`, which redirects to a
  signed blob URL that expires in three days; the stable DownloadFile URL is
  what the log carries, never the blob. A record with no file (a second
  "FSD MMR March 2026", did 35) is passed over and reported.

Neither route's HTML is archived: the dss.mo.gov pages differ on every
request (an Imperva script token), and the Records Center pages carry a
session. What is archived is each PDF, as `<YYYY-MM>_<original name>`, the
original name being the file name on dss.mo.gov and the Content-Disposition
name on the Records Center. Where a month is on both routes (January and
February 2026), both copies are archived; the parser reads the dss.mo.gov one
(`commands/mo.py`).
"""

from __future__ import annotations

import datetime as dt
import html
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlparse

import httpx

from snap_panel.fetch.archive import USER_AGENT, FetchRecord, archive_with_retries, download
from snap_panel.fetch.wayback import PDF, RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "mo"
FIRST_MONTH = "2023-01"
SITEMAP_URL = "https://dss.mo.gov/sitemap.xml"
PAGE_PREFIX = "https://dss.mo.gov/family-support-division-mo-healthnet-management-report-"
RECORDS_BASE = "https://dssmo.govqa.us/WEBAPP/_rs/"
RECORDS_GAP = 15  # dids 51, 55, 60, 70 and 100 were empty on 2026-10-13; the records ran to 41

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]

# Report month -> file, for a month whose file has no page in the sitemap.
EXTRA_FILES = {
    "2023-09": "https://dss.mo.gov/sites/mydss/files/media/pdf/2026/02/fsd-mohealthnet-report-0923.pdf",
}
# Page slug -> the report month its file holds, where the slug names another month.
MISLABELLED_SLUGS = {
    "family-support-division-mo-healthnet-management-report-january-2024-0": "2024-03",
}

_SLUG = re.compile(r"<loc>https://dss\.mo\.gov/(family-support-division-mo-healthnet-management-report-([a-z]+)-(\d{4})(?:-\d+)?)</loc>")
_SITEMAP_PAGE = re.compile(r"<loc>(https://dss\.mo\.gov/sitemap\.xml\?page=\d+)</loc>")
_DATA_SRC = re.compile(r'data-src="(https://dss\.mo\.gov/sites/mydss/files/media/pdf/[^"]+\.pdf)"')
_FILE_NAME = re.compile(r"^(?:fsd-mohealthnet-report-(\d{2})(\d{2})|(\d{2})(\d{2})-family-support-mohealthnet-report)\.pdf$")
_RECORD_TITLE = re.compile(r'<div class="business_name[^"]*">\s*<h2>([^<]*)</h2>')
_DOWNLOAD = re.compile(r"DownloadFile\.aspx\?sSessionID=&(?:amp;)?aid=(\d+)&(?:amp;)?fid=(\d+)")
_MONTH_TITLE = re.compile(r"^FSD MMR ([A-Za-z]+) (\d{4})$")
_YEAR_TITLE = re.compile(r"^FSD MMR \d{4}$")
_DISPOSITION = re.compile(r'filename="?([^";]+)"?')


class FetchIncomplete(RuntimeError):
    """Some months were archived and some were not."""


@dataclass(frozen=True)
class Report:
    month: str  # YYYY-MM, the report month
    url: str  # the address logged: the dss.mo.gov file, or the Records Center DownloadFile URL
    route: str  # "dss" or "records"
    label: str  # where the month came from: a page slug, EXTRA_FILES, or a record title


def month_from_file_name(url: str) -> str:
    """The report month a dss.mo.gov file name carries (MMYY in either naming form)."""
    name = unquote(Path(urlparse(url).path).name)
    m = _FILE_NAME.match(name)
    if not m:
        raise RuntimeError(f"MO file name is in neither known form: {name!r} ({url})")
    mm, yy = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    if not 1 <= int(mm) <= 12:
        raise RuntimeError(f"MO file name has no month: {name!r}")
    return f"20{yy}-{mm}"


def slugs_from_sitemap(xml: str, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Page slug -> the month the slug names, for months >= first_month."""
    out = {}
    for slug, month_name, year in _SLUG.findall(xml):
        if month_name not in MONTHS:
            raise RuntimeError(f"MO sitemap slug names no month: {slug}")
        month = f"{year}-{MONTHS.index(month_name) + 1:02d}"
        if month >= first_month:
            out[slug] = month
    return out


def file_from_page(page_html: str, slug: str) -> str:
    urls = set(_DATA_SRC.findall(page_html))
    if len(urls) != 1:
        raise RuntimeError(f"MO page {slug} names {len(urls)} report files: {sorted(urls)}")
    return urls.pop()


def dss_report(slug: str, slug_month: str, file_url: str) -> Report:
    """Check a page's file against the month its slug names; the explicit exceptions are MISLABELLED_SLUGS."""
    month = month_from_file_name(file_url)
    want = MISLABELLED_SLUGS.get(slug, slug_month)
    if month != want:
        raise RuntimeError(f"MO page {slug} names {slug_month} but serves the {month} file {file_url}")
    return Report(month, file_url, "dss", slug)


def record_from_page(page_html: str) -> tuple[str | None, list[tuple[str, str]]]:
    """A Records Center record page -> (title, [(aid, fid), ...]); title None for an empty did."""
    t = _RECORD_TITLE.search(page_html)
    if not t:
        return None, []
    return html.unescape(t.group(1)).strip(), sorted(set(_DOWNLOAD.findall(page_html)))


def month_from_title(title: str) -> str | None:
    """'FSD MMR May 2026' -> '2026-05'; None for a title that is not the FSD monthly report."""
    m = _MONTH_TITLE.match(title)
    if not m or m.group(1).lower() not in MONTHS:
        return None
    return f"{m.group(2)}-{MONTHS.index(m.group(1).lower()) + 1:02d}"


def download_url(aid: str, fid: str) -> str:
    return f"{RECORDS_BASE}DownloadFile.aspx?sSessionID=&aid={aid}&fid={fid}"


def archive_filename(month: str, original: str) -> str:
    return f"{month}_{original}"


def _get(url: str, client: httpx.Client) -> str:
    resp, _ = download(url, client=client)
    resp.raise_for_status()
    return resp.text


def discover_dss(client: httpx.Client, *, pause: float, first_month: str = FIRST_MONTH) -> list[Report]:
    index = _get(SITEMAP_URL, client)
    pages = _SITEMAP_PAGE.findall(index)
    if not pages:
        raise RuntimeError("MO sitemap index lists no pages; the sitemap changed")
    slugs: dict[str, str] = {}
    for page in pages:
        slugs.update(slugs_from_sitemap(_get(page, client), first_month))
    if not slugs:
        raise RuntimeError(f"MO sitemap has no report pages from {first_month}")
    reports = []
    for slug, slug_month in sorted(slugs.items()):
        time.sleep(pause)
        reports.append(dss_report(slug, slug_month, file_from_page(_get(f"https://dss.mo.gov/{slug}", client), slug)))
    have = {r.month for r in reports}
    for month, url in EXTRA_FILES.items():
        if month >= first_month and month not in have:
            reports.append(Report(month, url, "dss", "EXTRA_FILES"))
    by_month: dict[str, Report] = {}
    for r in reports:
        if r.month in by_month and by_month[r.month].url != r.url:
            raise RuntimeError(f"MO dss.mo.gov has two files for {r.month}: {by_month[r.month].url} and {r.url}")
        by_month[r.month] = r
    return sorted(by_month.values(), key=lambda r: r.month)


def discover_records(client: httpx.Client, *, pause: float, first_month: str = FIRST_MONTH, log: Callable[[str], None] = lambda m: None) -> list[Report]:
    reports: dict[str, Report] = {}
    did, empty = 0, 0
    while empty < RECORDS_GAP:
        did += 1
        time.sleep(pause)
        title, files = record_from_page(_get(f"{RECORDS_BASE}BusinessDisplay.aspx?sSessionID=&did={did}&cat=0", client))
        if title is None:
            empty += 1
            continue
        empty = 0
        if not title.startswith("FSD MMR"):
            continue
        if _YEAR_TITLE.match(title):
            continue
        month = month_from_title(title)
        if month is None:
            raise RuntimeError(f"MO Records Center did {did}: unrecognised FSD title {title!r}")
        if not files:
            log(f"{SOURCE_ID}: Records Center did {did} {title!r} has no file")
            continue
        if len(files) > 1:
            raise RuntimeError(f"MO Records Center did {did} {title!r} has {len(files)} files")
        if month < first_month:
            continue
        r = Report(month, download_url(*files[0]), "records", f"did {did} {title}")
        if month in reports:
            raise RuntimeError(f"MO Records Center has two files for {month}: {reports[month].label} and {r.label}")
        reports[month] = r
    return sorted(reports.values(), key=lambda r: r.month)


def original_name(url: str, client: httpx.Client) -> str:
    """The Content-Disposition file name a Records Center download ends at, by HEAD."""
    resp = client.head(url, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    m = _DISPOSITION.search(resp.headers.get("content-disposition", ""))
    if not m:
        raise RuntimeError(f"MO Records Center {url} has no Content-Disposition file name")
    return Path(unquote(m.group(1).strip())).name


def check_months(months: set[str], first_month: str = FIRST_MONTH) -> list[str]:
    """Months from first_month to the latest found that neither route has."""
    if not months:
        return [first_month]
    out, (y, m) = [], map(int, first_month.split("-"))
    last = max(months)
    while f"{y:04d}-{m:02d}" <= last:
        if f"{y:04d}-{m:02d}" not in months:
            out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def fetch_mo(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive every monthly report from FIRST_MONTH on, from both routes."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=180.0)
    try:
        dss = discover_dss(client, pause=pause)
        log(f"{SOURCE_ID}: dss.mo.gov {len(dss)} months {dss[0].month}..{dss[-1].month}")
        records = discover_records(client, pause=pause, log=log)
        log(f"{SOURCE_ID}: Records Center {len(records)} months {', '.join(r.month for r in records)}")
        gaps = check_months({r.month for r in dss + records})
        if gaps:
            raise RuntimeError(f"MO: no report on either route for {gaps}")
        out, failed = [], []
        for r in dss + records:
            time.sleep(pause)
            try:
                name = original_name(r.url, client) if r.route == "records" else unquote(Path(urlparse(r.url).path).name)
                out.append(archive_with_retries(
                    SOURCE_ID, r.url, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date,
                    filename=archive_filename(r.month, name), client=client, check=PDF,
                ))
            except (RefusedBytes, httpx.HTTPStatusError, httpx.TransportError, RuntimeError) as e:
                failed.append(r.month)
                log(f"{SOURCE_ID}: {r.month} {r.url} failed: {e}")
        if failed:
            raise FetchIncomplete(f"{SOURCE_ID}: {len(failed)} reports not archived: {failed}")
        return out
    finally:
        if own:
            client.close()
