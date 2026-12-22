"""Idaho: DHW's "SNAP by County" PDF (named id_ to keep clear of the builtin).

DHW posts one month of SNAP participants by county in a single Laserfiche
document, docid 8491, overwritten in place; nothing earlier is kept on the
site or in Wayback (docs/sources/id.md). Each fetch archives the PDF, which
the archiver stores again only when its bytes change, and then reads the
reports page that links it. A month posted and replaced between two weekly
runs is missed.

The page's bytes differ on nearly every weekly run, because the site generates
it again with a new element id and new tokens on the addresses of its scripts
and stylesheets (issue #35). It is stored only when its link to the PDF, the
address or the text, differs from the last archived copy's (Kansas's rule,
fetch/ks.py). The PDF comes first, so nothing about the page can cost a month,
and the page is read even when the PDF fails, since it is what would show where
a re-filed document went.

When a new PDF is stored, the repository's metadata for the document is
archived beside it (or on the next run, if that request failed): its modified
date dates the upload. Its "Revision Date/#" dates nothing: it read "July 2026
Report" for the June 2026 file and was left so for the August 2026 file posted
in November. The metadata is
not fetched otherwise, because every response carries a fresh `__breach`
token and would be stored on every run.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import time
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, USER_AGENT, FetchRecord, archive_bytes, archive_with_retries, download, latest_archived, read_log
from snap_panel.fetch.wayback import PDF, RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "id"
DOC_ID = 8491
INDEX_URL = "https://healthandwelfare.idaho.gov/about-dhw/reports-and-statistics"
WEBLINK = "https://publicdocuments.dhw.idaho.gov/WebLink/"
PDF_URL = f"{WEBLINK}ElectronicFile.aspx?docid={DOC_ID}&dbid=0&repo=PUBLIC-DOCUMENTS"
PDF_FILENAME = "SNAP By County.pdf"  # the name the server gives in Content-Disposition
VIEWER_LINK = f"DocView.aspx?id={DOC_ID}&amp;dbid=0&amp;repo=PUBLIC-DOCUMENTS"  # as the page's HTML writes the href
LINK_TEXT = "SNAP by County"
INFO_ENDPOINT = f"{WEBLINK}DocumentService.aspx/GetBasicDocumentInfo"
INFO_URL = f"{INFO_ENDPOINT}#entryId={DOC_ID}"  # the fragment is never sent; the entry id is in the POST body
INFO_FILENAME = "GetBasicDocumentInfo.json"

_ANCHOR = re.compile(r'<a\b[^>]*\bhref="([^"]*)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")


class LinkMoved(RuntimeError):
    """The reports page no longer links docid 8491; what it does link needs a person."""


def links(page_html: str) -> list[tuple[str, str]]:
    """The page's links to the county PDF, as (href, text) in page order: those to docid 8491, and any
    other whose text holds LINK_TEXT, which is where a re-filed document would show."""
    out = []
    for href, inner in _ANCHOR.findall(page_html):
        text = " ".join(html.unescape(_TAG.sub(" ", inner)).split())
        if VIEWER_LINK in href or LINK_TEXT.lower() in text.lower():
            out.append((html.unescape(href), text))
    return out


def last_linked(raw_dir: Path) -> list[tuple[str, str]] | None:
    """links() of the last archived copy of the page, or None when no copy is on disk."""
    prior = latest_archived(read_log(raw_dir / "fetch_log.jsonl"), SOURCE_ID, INDEX_URL)
    path = raw_dir.parents[1] / prior.path if prior else None
    if path is None or not path.exists():
        return None
    return links(path.read_text(encoding="utf-8", errors="replace"))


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


def _require_info(data: bytes) -> None:
    try:
        doc_id = json.loads(data)["data"]["id"]
    except (ValueError, KeyError, TypeError) as e:
        raise RefusedBytes(f"not a GetBasicDocumentInfo result: {data[:120]!r}") from e
    if doc_id != DOC_ID:
        raise RefusedBytes(f"GetBasicDocumentInfo answered for entry {doc_id}, asked for {DOC_ID}")


def info_missing(raw_dir: Path, pdf: FetchRecord) -> bool:
    """True when no metadata was archived on or after the vintage of the PDF copy `pdf` points at."""
    vintage = Path(pdf.path).parent.name
    return not any(
        r.source_id == SOURCE_ID and r.url == INFO_URL and r.path and r.fetch_date >= vintage
        for r in read_log(raw_dir / "fetch_log.jsonl")
    )


def archive_info(*, client: httpx.Client, raw_dir: Path, fetch_date: dt.date, tries: int = 4, wait: float = 10.0) -> FetchRecord:
    """POST GetBasicDocumentInfo for the document and archive the answer, retrying a dropped connection or gateway error."""
    body = {"repoName": "PUBLIC-DOCUMENTS", "entryId": DOC_ID}
    for attempt in range(tries):
        try:
            resp = client.post(INFO_ENDPOINT, json=body, headers={"User-Agent": USER_AGENT})
            if resp.status_code not in RETRY_STATUSES or attempt == tries - 1:
                resp.raise_for_status()
                return archive_bytes(
                    SOURCE_ID, INFO_URL, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=INFO_FILENAME,
                    status=resp.status_code, content_type=resp.headers.get("content-type"), user_agent=USER_AGENT, check=_require_info,
                )
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))
    raise AssertionError("unreachable")


def fetch_id(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 2.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the county PDF, the document's metadata when the PDF is new, and the reports page when its link changed.

    The PDF and the page are each tried whatever became of the other, and the run raises after both. A
    page that no longer links the PDF raises LinkMoved, which says whether the PDF
    was archived, so a re-filed document is noticed without losing the month the
    old one holds."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records: list[FetchRecord] = []
        failure: Exception | None = None
        try:
            pdf = archive_with_retries(SOURCE_ID, PDF_URL, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename=PDF_FILENAME, client=client, check=PDF)
            records.append(pdf)
            log(f"{SOURCE_ID}: {PDF_FILENAME} {pdf.bytes} bytes, {'new' if pdf.stored else 'unchanged since ' + str(pdf.same_as)}")
            if info_missing(raw_dir, pdf):
                time.sleep(pause)
                records.append(archive_info(client=client, raw_dir=raw_dir, fetch_date=fetch_date, wait=pause * 5))
        except (httpx.HTTPError, RefusedBytes, FileExistsError) as e:
            failure = e
        pdf_kept = bool(records)
        time.sleep(pause)
        try:
            resp, agent = _get(INDEX_URL, client=client, wait=pause * 10)
        except httpx.HTTPError as e:
            if failure:
                raise failure from e
            raise
        page_html = resp.content.decode("utf-8", errors="replace")
        if links(page_html) != last_linked(raw_dir):
            records.append(archive_bytes(
                SOURCE_ID, INDEX_URL, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename="reports-and-statistics.html",
                status=resp.status_code, content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
                last_modified=resp.headers.get("last-modified"), user_agent=agent,
            ))
        if VIEWER_LINK not in page_html:
            kept = "the PDF was archived" if pdf_kept else f"the PDF was not archived ({failure})"
            raise LinkMoved(f"{SOURCE_ID}: {INDEX_URL} no longer links docid {DOC_ID}; {kept}, find what the page links now") from failure
        if failure:
            raise failure
        return records
    finally:
        if own:
            client.close()
