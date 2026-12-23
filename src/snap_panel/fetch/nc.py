"""North Carolina: NCDHHS Division of Social Services FNS statistics.

Three publications, all linked from the DSS "FNS Caseload Statistics Reports"
page (docs/sources/nc.md):

- "FNS Cases and Participants" and "FNS Monthly ABAWD Counts", two xlsx
  workbooks rewritten every month with a sheet per month. Their URL slugs
  carry the latest month (`fns-cases-and-participants-website-data-thru-08-2026`,
  `fns-abawds-month-county-thru-08-2026`), so each href is discovered by link
  text on the archived page.
- The weekly application timeliness reports, one file per week on their own
  index page, in one accordion panel per year (`<div id="Tab-2025-8028" ...>`).
  Slugs follow no single pattern (`timeliness-jul07-jul13`,
  `fns-weekly-timeliness-sept01-sept07-2025`), so the week comes from the link
  text plus its panel's year, and only weeks ending on or after FIRST_WEEK_END
  are fetched. The week that spans New Year is linked from both years' panels;
  repeats must agree.

Every file URL ends `/download?attachment`, which names nothing, so a HEAD
request reads the served name from Content-Disposition first. Weekly files
are archived as `<week end>_<served name>`; the parser checks that date
against the week printed in the report. One week is an xlsx rather than a
PDF, and the "December 1 - December 7" 2025 link serves a different report
entirely; both are dealt with in `parse.nc`.

The xlsx week (July 7 to 13, 2025) is published with a `Detailed Data` sheet
of 16,736 application-level records (application id, county, dates,
disposition). The archive holds pipeline inputs only, so that sheet is
dropped before the bytes are stored (REDACT, `redact_workbook`), the log
line says so in `note`, and the file as served is kept off git in the
evidence store (decided 2026-10-28; docs/sources/nc.md). The redaction is
deterministic, so a refetch of unchanged bytes stores nothing new.

A fetch makes two requests a file, about 160 in December 2026 and two more each
week. Each is retried, and there is a pause between files, because one that
fails for good ends the fetch with a short vintage, which `parse nc` refuses.
"""

from __future__ import annotations

import datetime as dt
import html
import io
import re
import time
import zipfile
from email.message import Message
from pathlib import Path
from urllib.parse import urljoin

import httpx
import openpyxl

from snap_panel.fetch.archive import USER_AGENT, FetchRecord, archive_bytes, archive_with_retries, download, with_retries
from snap_panel.fetch.wayback import EXCEL
from snap_panel.paths import RAW_DIR

SOURCE_ID = "nc"
BASE_URL = "https://www.ncdhhs.gov"
CASELOAD_PAGE_URL = BASE_URL + "/divisions/social-services/reports-and-statistics/fns-caseload-statistics-reports"
TIMELINESS_INDEX_URL = CASELOAD_PAGE_URL + "/fns-application-timeliness-weekly-reports"
CASELOAD_LINK_TEXT = "FNS Cases and Participants"
ABAWD_LINK_TEXT = "FNS Monthly ABAWD Counts"
FIRST_WEEK_END = dt.date(2025, 7, 1)
# URL -> the sheets dropped from the served workbook before it is archived.
REDACT: dict[str, tuple[str, ...]] = {
    "https://www.ncdhhs.gov/timeliness-jul07-jul13/download?attachment": ("Detailed Data",),
}

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

_LINK = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_PANEL = re.compile(r'<div id="Tab-(\d{4})-\d+"')
# "July 28 - August 3", "December 29 - January 04 2026"; the year, when printed, is the end's.
# The labels are typed by hand: "November 30 December 6" (2026) has no hyphen. The two dates are
# still both there, and discover_weeks holds every week to Monday through Sunday.
_WEEK = re.compile(r"^(" + "|".join(MONTHS) + r") (\d{1,2}) (?:- )?(" + "|".join(MONTHS) + r") (\d{1,2})(?: (\d{4}))?$")


def _text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def discover_workbook(page_html: str, link_text: str, base_url: str = BASE_URL) -> str:
    """The absolute URL of the one workbook the caseload page links as `link_text`."""
    hrefs = {urljoin(base_url, h) for h, t in _LINK.findall(page_html) if _text(t) == link_text}
    if len(hrefs) != 1:
        raise RuntimeError(f"NC caseload page should link {link_text!r} once, found {sorted(hrefs)}")
    return hrefs.pop()


def discover_caseload(page_html: str, base_url: str = BASE_URL) -> str:
    """The absolute URL of the "FNS Cases and Participants" workbook."""
    return discover_workbook(page_html, CASELOAD_LINK_TEXT, base_url)


def week_from_label(label: str, panel_year: int) -> tuple[dt.date, dt.date]:
    """(start, end) for an index label such as "December 29 - January 04 2026"."""
    m = _WEEK.match(label)
    if not m:
        raise RuntimeError(f"NC timeliness label {label!r} is not 'Month D - Month D [YYYY]', with or without the hyphen")
    end_year = int(m[5]) if m[5] else panel_year
    start_month, end_month = MONTHS.index(m[1]) + 1, MONTHS.index(m[3]) + 1
    start_year = end_year - 1 if start_month > end_month else end_year
    return dt.date(start_year, start_month, int(m[2])), dt.date(end_year, end_month, int(m[4]))


def discover_weeks(index_html: str, base_url: str = BASE_URL, first_end: dt.date = FIRST_WEEK_END) -> dict[dt.date, str]:
    """Map week-ending date -> absolute file URL, for weeks ending on or after first_end.

    Only year panels that can hold such a week are read; their labels must
    all parse, and every kept week must run Monday to Sunday."""
    parts = _PANEL.split(index_html)
    found: dict[dt.date, str] = {}
    for i in range(1, len(parts), 2):
        year = int(parts[i])
        if year < first_end.year:
            continue
        for href, label in _LINK.findall(parts[i + 1]):
            if "/download" not in href:
                continue
            start, end = week_from_label(_text(label), year)
            if end < first_end:
                continue
            if (end - start).days != 6 or end.weekday() != 6:
                raise RuntimeError(f"NC timeliness link {href} is labeled {start} to {end}, not a Monday-to-Sunday week")
            url = urljoin(base_url, href)
            if found.setdefault(end, url) != url:
                raise RuntimeError(f"NC timeliness index links the week ending {end} to two files: {found[end]} and {url}")
    return dict(sorted(found.items()))


def redact_workbook(data: bytes, drop: tuple[str, ...]) -> bytes:
    """The xlsx `data` without the sheets named in `drop`, byte-for-byte the same
    on every run: openpyxl rewrites the package (so no dropped cell survives in
    the shared strings), then the package's modified stamp is put back to the
    workbook's own and every zip entry is dated 1980-01-01 in name order."""
    wb = openpyxl.load_workbook(io.BytesIO(data))
    missing = [name for name in drop if name not in wb.sheetnames]
    if missing:
        raise RuntimeError(f"workbook has no sheet {missing}; sheets are {wb.sheetnames}")
    for name in drop:
        del wb[name]
    stamp = wb.properties.modified
    buf = io.BytesIO()
    wb.save(buf)
    src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in sorted(src.namelist()):
            content = src.read(name)
            if name == "docProps/core.xml" and stamp is not None:
                content = re.sub(
                    rb"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)",
                    lambda m: m.group(1) + stamp.strftime("%Y-%m-%dT%H:%M:%SZ").encode() + m.group(2),
                    content,
                )
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(info, content)
    return out.getvalue()


def archive_week(url: str, *, filename: str, client: httpx.Client, wait: float = 30.0, **kw) -> FetchRecord:
    """Archive one weekly report, redacting the sheets REDACT names for its URL."""
    drop = REDACT.get(url)
    if not drop:
        return archive_with_retries(SOURCE_ID, url, wait=wait, filename=filename, client=client, **kw)

    def get() -> tuple[httpx.Response, str]:
        resp, agent = download(url, client=client)
        return resp.raise_for_status(), agent

    resp, agent = with_retries(get, wait=wait)
    return archive_bytes(
        SOURCE_ID, url, redact_workbook(resp.content, drop), filename=filename,
        status=resp.status_code, content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
        last_modified=resp.headers.get("last-modified"), user_agent=agent,
        note=f"sheets dropped before archiving: {', '.join(drop)} (record-level data); the file as served is in the evidence store",
        **kw,
    )


def served_name(url: str, client: httpx.Client, wait: float = 30.0) -> str:
    """The file name in the Content-Disposition header of a HEAD response."""
    resp = with_retries(lambda: client.head(url, headers={"User-Agent": USER_AGENT}).raise_for_status(), wait=wait)
    msg = Message()
    msg["content-disposition"] = resp.headers.get("content-disposition", "")
    name = msg.get_filename()
    if not name or "/" in name:
        raise RuntimeError(f"{url} names no file in Content-Disposition: {resp.headers.get('content-disposition')!r}")
    return name


def fetch_nc(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 1.0,
) -> list[FetchRecord]:
    """Archive the caseload page, its caseload and ABAWD workbooks, the timeliness index and every week from FIRST_WEEK_END on."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    repo_root = raw_dir.parents[1]
    wait = pause * 30
    kw = dict(raw_dir=raw_dir, fetch_date=fetch_date, client=client, wait=wait)
    try:
        page = archive_with_retries(SOURCE_ID, CASELOAD_PAGE_URL, filename="fns-caseload-statistics-reports.html", **kw)
        page_html = (repo_root / page.path).read_text(encoding="utf-8")
        records = [page]
        for link_text in (CASELOAD_LINK_TEXT, ABAWD_LINK_TEXT):
            url = discover_workbook(page_html, link_text)
            time.sleep(pause)
            records.append(archive_with_retries(SOURCE_ID, url, filename=served_name(url, client, wait), check=EXCEL, **kw))
        index = archive_with_retries(SOURCE_ID, TIMELINESS_INDEX_URL, filename="fns-application-timeliness-weekly-reports.html", **kw)
        records.append(index)
        weeks = discover_weeks((repo_root / index.path).read_text(encoding="utf-8"))
        if not weeks:
            raise RuntimeError(f"NC timeliness index has no week ending on or after {FIRST_WEEK_END}")
        for end, url in weeks.items():
            time.sleep(pause)
            records.append(archive_week(url, filename=f"{end.isoformat()}_{served_name(url, client, wait)}", **kw))
        return records
    finally:
        if own:
            client.close()
