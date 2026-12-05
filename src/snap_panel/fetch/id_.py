"""Idaho: DHW's "SNAP by County" PDF (named id_ to keep clear of the builtin).

DHW posts one month of SNAP participants by county in a single Laserfiche
document, docid 8491, overwritten in place; nothing earlier is kept on the
site or in Wayback (docs/sources/id.md). Each fetch archives the reports page
that links it and the PDF; the archiver stores the PDF again only when its
bytes change. The page is stored again on nearly every run, because the
addresses of its scripts and stylesheets carry tokens that change (issue #35),
and a month posted and replaced between two weekly runs is missed.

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
import json
import time
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, USER_AGENT, FetchRecord, archive_bytes, archive_with_retries, read_log
from snap_panel.fetch.wayback import PDF, RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "id"
DOC_ID = 8491
INDEX_URL = "https://healthandwelfare.idaho.gov/about-dhw/reports-and-statistics"
WEBLINK = "https://publicdocuments.dhw.idaho.gov/WebLink/"
PDF_URL = f"{WEBLINK}ElectronicFile.aspx?docid={DOC_ID}&dbid=0&repo=PUBLIC-DOCUMENTS"
PDF_FILENAME = "SNAP By County.pdf"  # the name the server gives in Content-Disposition
VIEWER_LINK = f"DocView.aspx?id={DOC_ID}&amp;dbid=0&amp;repo=PUBLIC-DOCUMENTS"  # as the page's HTML writes the href
INFO_ENDPOINT = f"{WEBLINK}DocumentService.aspx/GetBasicDocumentInfo"
INFO_URL = f"{INFO_ENDPOINT}#entryId={DOC_ID}"  # the fragment is never sent; the entry id is in the POST body
INFO_FILENAME = "GetBasicDocumentInfo.json"


class LinkMoved(RuntimeError):
    """The reports page no longer links docid 8491; what it does link needs a person."""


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
    """Archive the reports page and the county PDF, and the document's metadata when the PDF is new.

    The PDF is archived even when the page has stopped linking it, and the run
    then raises LinkMoved, so a re-filed document is noticed without losing the
    month the old one holds."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    repo_root = raw_dir.parents[1]
    try:
        page = archive_with_retries(SOURCE_ID, INDEX_URL, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename="reports-and-statistics.html", client=client)
        linked = VIEWER_LINK in (repo_root / page.path).read_text(encoding="utf-8", errors="replace")
        time.sleep(pause)
        pdf = archive_with_retries(SOURCE_ID, PDF_URL, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename=PDF_FILENAME, client=client, check=PDF)
        records = [page, pdf]
        log(f"{SOURCE_ID}: {PDF_FILENAME} {pdf.bytes} bytes, {'new' if pdf.stored else 'unchanged since ' + str(pdf.same_as)}")
        if info_missing(raw_dir, pdf):
            time.sleep(pause)
            records.append(archive_info(client=client, raw_dir=raw_dir, fetch_date=fetch_date, wait=pause * 5))
        if not linked:
            raise LinkMoved(f"{SOURCE_ID}: {INDEX_URL} no longer links docid {DOC_ID}; the PDF was archived, find what the page links now")
        return records
    finally:
        if own:
            client.close()
