"""Utah: the DWS "Public Assistance Recipients" workbook on Tableau Public.

The Department of Workforce Services publishes its county series only as a
Tableau Public workbook, `PublicAssist_extended`, embedded on
jobs.utah.gov/wi/data/misstats/pubassist/ and republished whole about the
first of each month (docs/sources/ut.md). One address serves the packaged
workbook, a zip: the workbook's XML and two Hyper extracts, of which
`Public Assistance (TableauLegislative).hyper` holds every month since July
2012 for four programs, SNAP among them. Nothing earlier is kept anywhere, so
each republication is the only copy of a vintage.

The zip is packaged anew on every request (the XML member carries the request
time), so its bytes differ between two downloads minutes apart and the
archiver's dedupe never matches. Kentucky's rule applies instead: the file is
stored as served, and only when its data changed. The data here is the bytes
of the extract the parser reads, which did not differ between two downloads
of one publication (checked 2026-12-04 UTC); a download whose extract has the
sha256 of the newest archived copy's stores nothing and logs nothing.

Each run also archives the DWS page, which the archiver stores again only
when its bytes change, and checks that it still embeds this workbook. If DWS
moved to another workbook the old one would go on answering, unchanged, with
nothing else to say so; the run then raises LinkMoved after keeping what it
fetched. When a workbook is stored, Tableau Public's record of it is archived
beside it (or on the next run, if that request failed): its `lastPublishDate`
is when DWS published the vintage. The record is not fetched otherwise,
because it carries a view count and would be stored on every run.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import re
import time
import zipfile
from pathlib import Path
from typing import Callable

import httpx

from snap_panel.fetch.archive import RETRY_STATUSES, FetchRecord, archive_bytes, archive_with_retries, download, read_log, sha256_of
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "ut"
WORKBOOK = "PublicAssist_extended"
LANDING_URL = "https://jobs.utah.gov/wi/data/misstats/pubassist/"
LANDING_FILENAME = "pubassist.html"
WORKBOOK_URL = f"https://public.tableau.com/workbooks/{WORKBOOK}.twb"
# The address ends .twb and the server names the download "workbook"; the body is a packaged
# workbook, which Tableau names .twbx.
WORKBOOK_FILENAME = f"{WORKBOOK}.twbx"
INFO_URL = f"https://public.tableau.com/profile/api/single_workbook/{WORKBOOK}"
INFO_FILENAME = "single_workbook.json"
EXTRACT_MEMBER = "Data/Public Assistance/Public Assistance (TableauLegislative).hyper"

# <param name="name" value="PublicAssist_extended/PublicAssistance" /> in the page's desktop embed.
_EMBED = re.compile(rf"""<param\s+name=["']name["']\s+value=["']{WORKBOOK}/""")


class LinkMoved(RuntimeError):
    """The DWS page no longer embeds the workbook; what it embeds now needs a person."""


def extract_bytes(data: bytes) -> bytes:
    """The Hyper extract inside a packaged workbook; RefusedBytes when the bytes are not one or lack it."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            if EXTRACT_MEMBER not in names:
                raise RefusedBytes(f"the workbook has no member {EXTRACT_MEMBER!r}; it has {names}")
            return z.read(EXTRACT_MEMBER)
    except zipfile.BadZipFile as e:
        raise RefusedBytes(f"expected a packaged workbook (a zip), got {data[:40]!r}") from e


def _require_info(data: bytes) -> None:
    try:
        name = json.loads(data)["workbookRepoUrl"]
    except (ValueError, KeyError, TypeError) as e:
        raise RefusedBytes(f"not a Tableau Public workbook record: {data[:120]!r}") from e
    if name != WORKBOOK:
        raise RefusedBytes(f"the workbook record is for {name!r}, asked for {WORKBOOK!r}")


def last_workbook(raw_dir: Path) -> FetchRecord | None:
    """The newest log line for an archived workbook, or None."""
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.url == WORKBOOK_URL and r.path]
    return recs[-1] if recs else None


def info_missing(raw_dir: Path, workbook: FetchRecord) -> bool:
    """True when no workbook record was archived on or after the vintage of the copy `workbook` points at."""
    vintage = Path(workbook.path).parent.name
    return not any(
        r.source_id == SOURCE_ID and r.url == INFO_URL and r.path and r.fetch_date >= vintage
        for r in read_log(raw_dir / "fetch_log.jsonl")
    )


def _get(client: httpx.Client, url: str, *, tries: int, wait: float) -> tuple[httpx.Response, str]:
    """download(), retried on a dropped connection or a RETRY_STATUSES response; any other non-2xx raises."""
    for attempt in range(tries):
        try:
            resp, agent = download(url, client=client)
            if resp.status_code not in RETRY_STATUSES or attempt == tries - 1:
                resp.raise_for_status()
                return resp, agent
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))
    raise AssertionError("unreachable")


def fetch_ut(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    tries: int = 4,
    pause: float = 2.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the DWS page, the workbook when its extract has changed, and then Tableau Public's record of it.

    A workbook that is not a zip holding the extract is refused and nothing of
    it is stored. The workbook is kept even when the page has stopped
    embedding it, and the run then raises LinkMoved."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    repo_root = raw_dir.parents[1]
    try:
        page = archive_with_retries(SOURCE_ID, LANDING_URL, tries=tries, wait=pause * 10, raw_dir=raw_dir, fetch_date=fetch_date, filename=LANDING_FILENAME, client=client)
        embedded = bool(_EMBED.search((repo_root / page.path).read_text(encoding="utf-8", errors="replace")))
        records = [page]
        time.sleep(pause)

        resp, agent = _get(client, WORKBOOK_URL, tries=tries, wait=pause * 10)
        served = sha256_of(extract_bytes(resp.content))
        prior = last_workbook(raw_dir)
        prior_path = repo_root / prior.path if prior else None
        if prior_path is not None and prior_path.exists() and sha256_of(extract_bytes(prior_path.read_bytes())) == served:
            log(f"{SOURCE_ID}: the extract is unchanged since {prior.path} (sha256 {served[:12]}); nothing stored")
            workbook = prior
        else:
            workbook = archive_bytes(
                SOURCE_ID, WORKBOOK_URL, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=WORKBOOK_FILENAME,
                status=resp.status_code, content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
                last_modified=resp.headers.get("last-modified"), user_agent=agent,
            )
            records.append(workbook)
            log(f"{SOURCE_ID}: {WORKBOOK_FILENAME} {workbook.bytes} bytes, a new extract (sha256 {served[:12]})")

        if info_missing(raw_dir, workbook):
            time.sleep(pause)
            info, info_agent = _get(client, INFO_URL, tries=tries, wait=pause * 5)
            records.append(archive_bytes(
                SOURCE_ID, INFO_URL, info.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=INFO_FILENAME,
                status=info.status_code, content_type=info.headers.get("content-type"), user_agent=info_agent, check=_require_info,
            ))
        if not embedded:
            raise LinkMoved(f"{SOURCE_ID}: {LANDING_URL} no longer embeds the workbook {WORKBOOK}; what was fetched is archived, find what the page embeds now")
        return records
    finally:
        if own:
            client.close()
