"""Massachusetts: DTA's monthly caseload-by-ZIP-code workbooks, one .xlsx per month.

The Department of Transitional Assistance lists every report on one mass.gov
page, by year, back to November 2017 (docs/sources/ma.md). Each link goes to
`/doc/<slug>/download`, which serves the workbook itself. The month comes
from the link's text ("Caseload by zip code report - July 2025"), not from
the slug, which the site suffixes when it is reused
(`caseload-by-zip-code-report-april-2019-3`), nor from the served file name,
which is irregular (`DTA_ZIPCODE_Report_SEPT_2023.v1.xlsx`,
`DTA_ZIPCODE_Report_MAY_2023.v1 1.xlsx`). The parser checks the label against
the month the workbook itself carries.

Months before FIRST_MONTH are left on the page: the pipeline does not read
them. So are the yearly summaries ("DTA Annual Caseload Summary ZIP Code
Report 2025") and the two "SNAP caseload by zipcode report" special releases
of 2020.

Each workbook is archived as `<YYYY-MM>_<served name>`, the name in the
response's Content-Disposition, because that name is the only place DTA marks
a reissue (`.v2` on January and February 2023). DTA replaces a report in place
under the same address, so every run downloads every month again; the archive
stores a copy only when its bytes differ from the last one stored for the
address.

The list page is HTML the site builds around the list (its style sheets and
scripts are named by hashed addresses that each end in a token, `&tpdwg8` on
2026-12-04), so a change in its bytes need not be a change in the reports.
The page is stored only when the documents it lists, their addresses and
their link texts, differ from those of the last archived copy (Kentucky's
rule, fetch/ky.py). A run that finds no new report, no replaced report and no
change to the list stores nothing.

A link this module cannot read is not guessed at. A report link from
FIRST_MONTH on whose text is not the monthly form, and a link of a kind not
listed above, are named in `UnreadLinks`; a month the page skips while linking
later ones is named in `MissingMonths`. Either is raised after every workbook
the run could name has been archived.
"""

from __future__ import annotations

import datetime as dt
import html
import re
import time
from email.message import Message
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, FetchRecord, archive_bytes, download, latest_archived, read_log
from snap_panel.fetch.wayback import EXCEL
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ma"
INDEX_URL = "https://www.mass.gov/lists/department-of-transitional-assistance-caseload-by-zip-code-reports"
FIRST_MONTH = "2023-01"

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_MONTH_NAMES = "|".join(_MONTHS)
# <a class="ma__download-link__file-link" href=".../doc/<slug>/download"><span>text</span><span class="ma__visually-hidden">, Open XLSX file, 937.18 KB</span></a>
_ANCHOR = re.compile(r'<a\b[^>]*\bhref="([^"]*/doc/[^"/]+/download)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
_HIDDEN = re.compile(r'<span class="ma__visually-hidden">.*?</span>', re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
# The monthly report's text: "report - July 2025" from November 2022 on, "report-July 2022" before.
# The only form read from FIRST_MONTH.
_MONTHLY = re.compile(rf"Caseload by zip code report ?- ?({_MONTH_NAMES}) (\d{{4}})", re.IGNORECASE)
# Any month and year in a link's text: enough to tell that an older or odd link is before FIRST_MONTH.
_ANY_MONTH = re.compile(rf"\b({_MONTH_NAMES})[\s-]+(\d{{4}})\b", re.IGNORECASE)
_ANNUAL = re.compile(r"DTA Annual Caseload Summary ZIP Code Report \d{4}", re.IGNORECASE)
_SERVED_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()-]*\.xlsx")


class UnreadLinks(RuntimeError):
    """The page links documents this module does not know how to read."""


class MissingMonths(RuntimeError):
    """The page links no report for a month though it links later ones."""


def links(page_html: str, base_url: str = INDEX_URL) -> list[tuple[str, str]]:
    """Every `/doc/<slug>/download` link on the page as (absolute URL, visible text), in page order."""
    out = []
    for href, inner in _ANCHOR.findall(page_html):
        text = html.unescape(_TAG.sub("", _HIDDEN.sub("", inner)))
        out.append((urljoin(base_url, html.unescape(href)), " ".join(text.split())))
    return out


def discover_reports(page_html: str, base_url: str = INDEX_URL, first_month: str = FIRST_MONTH) -> tuple[dict[str, str], list[str], int]:
    """Map YYYY-MM -> workbook URL for the months from first_month on; list the links that
    could not be read, as "text <url>"; and count the links to reports dated before first_month."""
    found: dict[str, str] = {}
    unread: list[str] = []
    earlier = 0
    for url, text in links(page_html, base_url):
        m = _MONTHLY.fullmatch(text)
        any_month = _ANY_MONTH.search(text)
        if m:
            month = f"{m.group(2)}-{_MONTHS[m.group(1).lower()]:02d}"
        elif _ANNUAL.fullmatch(text):
            continue
        elif any_month and f"{any_month.group(2)}-{_MONTHS[any_month.group(1).lower()]:02d}" < first_month:
            earlier += 1  # "report July-2018", "November 2021 with the current month data", the 2020 special releases
            continue
        else:
            unread.append(f"{text!r} <{url}>")
            continue
        if month < first_month:
            earlier += 1
            continue
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"MA page links {month} to two files: {found[month]} and {url}")
    return dict(sorted(found.items())), unread, earlier


def months_through(first: str, last: str) -> list[str]:
    """Every YYYY-MM from first to last."""
    y, m = int(first[:4]), int(first[5:])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def served_name(content_disposition: str | None, url: str) -> str:
    """The file name a response's Content-Disposition gives. Refused when there is none or it is
    not a plain .xlsx name, since the name becomes part of an archive path."""
    msg = Message()
    msg["content-disposition"] = content_disposition or ""
    name = msg.get_filename()
    if not name or not _SERVED_NAME.fullmatch(name):
        raise RuntimeError(f"{url} names no .xlsx file in Content-Disposition: {content_disposition!r}")
    return name


def _get(url: str, *, client: httpx.Client, tries: int = 4, wait: float = 10.0) -> tuple[httpx.Response, str]:
    """A 2xx response and the agent that got it, retried as `archive_with_retries` retries: on a
    dropped connection or a RETRY_STATUSES response, waiting longer each time."""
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


def _store(url: str, resp: httpx.Response, agent: str, filename: str, **kw) -> FetchRecord:
    return archive_bytes(
        SOURCE_ID, url, resp.content, filename=filename, status=resp.status_code,
        content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
        last_modified=resp.headers.get("last-modified"), user_agent=agent, **kw,
    )


def last_listed(raw_dir: Path, index_url: str) -> list[tuple[str, str]] | None:
    """The documents the last archived copy of the list page links, or None when no copy is on disk."""
    prior = latest_archived(read_log(raw_dir / "fetch_log.jsonl"), SOURCE_ID, index_url)
    path = raw_dir.parents[1] / prior.path if prior else None
    if path is None or not path.exists():
        return None
    return links(path.read_text(encoding="utf-8", errors="replace"), index_url)


def fetch_ma(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    index_url: str = INDEX_URL,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive every monthly workbook the list page links from FIRST_MONTH on, and the page when its list changed."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        resp, agent = _get(index_url, client=client, wait=pause * 10)
        page_html = resp.content.decode("utf-8", errors="replace")
        reports, unread, earlier = discover_reports(page_html, index_url)
        if not reports:
            raise RuntimeError(f"MA page links no monthly report from {FIRST_MONTH} on that this module can name; the layout changed: {index_url}")
        log(f"{SOURCE_ID}: the page links {len(reports)} months from {min(reports)} to {max(reports)}, and {earlier} reports dated before {FIRST_MONTH}, which are not fetched")
        records = []
        if links(page_html, index_url) != last_listed(raw_dir, index_url):
            records.append(_store(index_url, resp, agent, "index.html", raw_dir=raw_dir, fetch_date=fetch_date))
        else:
            log(f"{SOURCE_ID}: the page lists the same documents as its last archived copy; the page is not stored again")
        for month, url in reports.items():
            time.sleep(pause)
            resp, agent = _get(url, client=client, wait=pause * 10)
            name = f"{month}_{served_name(resp.headers.get('content-disposition'), url)}"
            rec = _store(url, resp, agent, name, raw_dir=raw_dir, fetch_date=fetch_date, check=EXCEL)
            log(f"{SOURCE_ID}: {month} {rec.bytes} bytes, {'new' if rec.stored else 'unchanged since ' + str(rec.same_as)}")
            records.append(rec)
        if unread:
            raise UnreadLinks(f"MA page links {len(unread)} document(s) this module cannot read; the rest were archived: " + ", ".join(unread))
        skipped = sorted(set(months_through(min(reports), max(reports))) - set(reports))
        if skipped:
            raise MissingMonths(f"MA page links no report for {skipped} though it links later months; the rest were archived")
        return records
    finally:
        if own:
            client.close()
