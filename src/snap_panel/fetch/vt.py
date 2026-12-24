"""Vermont: DCF's 3SquaresVT report by county, one PDF at a fixed address overwritten each month.

The live site shows only the latest month (docs/sources/vt.md). Three routes
reach the others, and a fetch takes all of them:

- The live file, `3SqVT-County.pdf`, stored under the fetch date. Its bytes
  change only when DCF uploads (two downloads of the October 2026 report,
  2026-12-04, were byte-identical), so the archiver's per-URL dedupe keeps one
  copy per upload and a weekly run stores nothing in between.
- The SharePoint version history of that file, which anonymous users can read
  and which keeps the last 10 major versions. The REST `Versions` feed lists
  them; it is archived as `versions.xml` because it is what dates each
  version. Its bytes differ on every request (the Atom `<updated>` elements
  carry the time of the request), so, following Kentucky's rule, it is stored
  only when the versions it lists differ from those of the last archived feed.
  Each version is archived as `version-<label>_3SqVT-County.pdf`, logged
  against the `_vti_history/<ID>/...` address that served it. The ID is
  SharePoint's 512 x major + minor version number, fixed for the version's
  life (43.0 was 22016 on 2026-10-15 and on 2026-12-04), so the address is
  stable and a version already archived at it, with the length the feed
  gives, is not requested again.
- With `wayback`, the Wayback Machine's captures of the fixed address, each
  stored under its capture date as `<timestamp>_3SqVT-County.pdf`, with the
  CDX listing (`fetch/wayback.py`). A capture already archived is not
  requested again.

The month a file reports is read from its first page ("By Vermont County for
<Month> <YYYY>", under the "3SquaresVT" and "Households, Recipients and
Benefits" lines) and put in the log line's `note`, never inferred from an
upload or capture date. When the PDF's metadata title (`Microsoft Word -
<YYYY-MM>.docx`) names another month, the note says so.

Every request carries the project's user agent and no other: a refusal is
raised, not retried in disguise. Requests run one at a time with a pause, and
DCF's are not retried (only Wayback's CDX listing is). A DCF request that
fails, or a feed that is not of the expected shape or came through a redirect,
stops the run. A file that is not this report (not a PDF, or a first page
without the title and a month), a version whose size is not the length the
feed lists, and a DCF file that came through a redirect are not stored; the
run carries on with the others, the live file's refusal included, and then
raises, naming every address refused, so one bad file does not cost the
months the rest hold.
"""

from __future__ import annotations

import calendar
import datetime as dt
import io
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import quote, unquote, urlparse

import httpx

from snap_panel.fetch.archive import USER_AGENT, FetchRecord, archive_bytes, archive_with_retries, download, read_log
from snap_panel.fetch.wayback import PDF, Capture, RefusedBytes, cdx_url, listing_name, parse_cdx
from snap_panel.paths import RAW_DIR

SOURCE_ID = "vt"
SITE = "https://outside.vermont.gov/dept/DCF/"
FILE_PATH = "Shared Documents/ESD/Reports/3SqVT-County.pdf"
FILENAME = "3SqVT-County.pdf"
LIVE_URL = SITE + quote(FILE_PATH)
VERSIONS_URL = f"{SITE}_api/web/GetFileByServerRelativeUrl('{urlparse(LIVE_URL).path}')/Versions"
VERSIONS_FILENAME = "versions.xml"
WAYBACK_PREFIX = LIVE_URL.removeprefix("https://")
VERSION_ID_STEP = 512  # SharePoint numbers a version 512 x major + minor

_NS = {
    "a": "http://www.w3.org/2005/Atom",
    "m": "http://schemas.microsoft.com/ado/2007/08/dataservices/metadata",
    "d": "http://schemas.microsoft.com/ado/2007/08/dataservices",
}
_MONTHS = {name: i for i, name in enumerate(calendar.month_name) if name}
_MONTH_LINE = re.compile(r"^By Vermont County for ([A-Za-z]+) (\d{4})$", re.M)
_META_MONTH = re.compile(r"^Microsoft Word - (\d{4}-\d{2})\.docx$")
TITLE_LINES = ("3SquaresVT", "Households, Recipients and Benefits")


class VermontFetchError(RuntimeError):
    """One or more files were refused; the others were archived."""


@dataclass(frozen=True)
class Version:
    id: int
    label: str
    created: str  # as the feed prints it, UTC
    length: int
    path: str  # the feed's d:Url, relative to SITE

    @property
    def url(self) -> str:
        return SITE + quote(self.path)

    @property
    def filename(self) -> str:
        return f"version-{self.label}_{FILENAME}"


def report_month(data: bytes, url: str) -> tuple[str, str | None]:
    """(YYYY-MM the first page reports, YYYY-MM the metadata title names or None).

    Raises RefusedBytes, naming `url`, for bytes that are not a PDF or a first
    page without the report's title lines and its month line."""
    try:
        PDF(data)
    except RefusedBytes as e:
        raise RefusedBytes(f"{url}: {e}") from None
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            text = pdf.pages[0].extract_text() or ""
            title = str((pdf.metadata or {}).get("Title") or "")
    except Exception as e:  # pdfminer raises many types for a broken file
        raise RefusedBytes(f"{url}: not a readable PDF ({type(e).__name__}: {e})") from e
    return month_of_page(text, title, url)


def month_of_page(text: str, title: str, url: str) -> tuple[str, str | None]:
    """report_month's reading of the first page's text and the metadata title."""
    text = "\n".join(line.strip() for line in text.splitlines())
    lines = text.splitlines()
    missing = [t for t in TITLE_LINES if t not in lines]
    if missing:
        raise RefusedBytes(f"{url}: the first page lacks the title line(s) {missing}; it begins {lines[:3]}")
    m = _MONTH_LINE.search(text)
    if not m or m.group(1) not in _MONTHS:
        raise RefusedBytes(f"{url}: the first page has no 'By Vermont County for <Month> <YYYY>' line; it begins {lines[:4]}")
    month = f"{m.group(2)}-{_MONTHS[m.group(1)]:02d}"
    meta = _META_MONTH.match(title.strip())
    return month, meta.group(1) if meta else None


def month_note(month: str, meta: str | None, extra: str = "") -> str:
    note = f"reports {month}"
    if meta is not None and meta != month:
        note += f" (the metadata title names {meta})"
    return note + extra


def parse_versions(data: bytes, url: str = VERSIONS_URL) -> list[Version]:
    """The versions the feed lists, in its order. Raises RefusedBytes on any other shape."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise RefusedBytes(f"{url}: not XML ({e}): {data[:80]!r}") from e
    if root.tag != f"{{{_NS['a']}}}feed":
        raise RefusedBytes(f"{url}: expected an Atom feed, got <{root.tag}>")
    out = []
    for entry in root.findall("a:entry", _NS):
        props = entry.find("a:content/m:properties", _NS)
        if props is None:
            raise RefusedBytes(f"{url}: an entry has no m:properties")
        cell = {k: props.findtext(f"d:{k}", namespaces=_NS) for k in ("ID", "VersionLabel", "Created", "Length", "Url")}
        if None in cell.values():
            raise RefusedBytes(f"{url}: an entry lacks {[k for k, v in cell.items() if v is None]}")
        lm = re.fullmatch(r"(\d+)\.(\d+)", cell["VersionLabel"])
        if not lm or not cell["ID"].isdigit() or not cell["Length"].isdigit():
            raise RefusedBytes(f"{url}: an entry has ID {cell['ID']!r}, label {cell['VersionLabel']!r}, length {cell['Length']!r}")
        vid = int(cell["ID"])
        if vid != VERSION_ID_STEP * int(lm.group(1)) + int(lm.group(2)):
            raise RefusedBytes(f"{url}: version {cell['VersionLabel']} has ID {vid}, not 512 x major + minor")
        if cell["Url"] != f"_vti_history/{vid}/{FILE_PATH}":
            raise RefusedBytes(f"{url}: version {cell['VersionLabel']} is at {cell['Url']!r}")
        try:
            dt.datetime.fromisoformat(cell["Created"].replace("Z", "+00:00"))
        except ValueError as e:
            raise RefusedBytes(f"{url}: version {cell['VersionLabel']} was created {cell['Created']!r}") from e
        out.append(Version(vid, cell["VersionLabel"], cell["Created"], int(cell["Length"]), cell["Url"]))
    if not out:
        raise RefusedBytes(f"{url}: the feed lists no versions")
    if len({v.id for v in out}) != len(out):
        raise RefusedBytes(f"{url}: the feed lists a version twice")
    return out


def _last_feed(raw_dir: Path) -> list[Version] | None:
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.url == VERSIONS_URL and r.path]
    if not recs:
        return None
    path = raw_dir.parents[1] / recs[-1].path
    return parse_versions(path.read_bytes()) if path.exists() else None


def _get(client: httpx.Client, url: str, *, redirects: bool = False) -> httpx.Response:
    """GET with the project agent. A DCF response that came through a redirect is refused:
    the log names the address asked for, and a dropped version's address answered with the
    current file would otherwise be archived as that version. Wayback's (http to https)
    are the shared convention and pass with `redirects`."""
    resp, _ = download(url, client=client, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    if resp.history and not redirects:
        raise RefusedBytes(f"{url}: redirected to {resp.url}; refused, since the log would name the address asked for")
    return resp


def _archive_pdf(client: httpx.Client, url: str, *, filename: str, raw_dir: Path, fetch_date: dt.date, extra: str = "",
                 length: int | None = None, redirects: bool = False) -> FetchRecord:
    """Download, read the month, store. `length` is the byte count the feed lists, refused when the body differs."""
    resp = _get(client, url, redirects=redirects)
    if length is not None and len(resp.content) != length:
        raise RefusedBytes(f"{url}: {len(resp.content)} bytes where the feed lists {length}")
    month, meta = report_month(resp.content, url)
    return archive_bytes(
        SOURCE_ID, url, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename,
        status=resp.status_code, content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
        last_modified=resp.headers.get("last-modified"), user_agent=USER_AGENT, check=PDF, note=month_note(month, meta, extra),
    )


def fetch_versions(client: httpx.Client, *, raw_dir: Path, fetch_date: dt.date, pause: float, log: Callable[[str], None],
                   refused: list[str]) -> list[FetchRecord]:
    """The feed when it has changed, then every version it lists not yet archived."""
    resp = _get(client, VERSIONS_URL)
    versions = parse_versions(resp.content)
    records = []
    if versions == _last_feed(raw_dir):
        log(f"{SOURCE_ID}: the version feed lists the same {len(versions)} versions as the last archived feed; not stored")
    else:
        records.append(archive_bytes(
            SOURCE_ID, VERSIONS_URL, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=VERSIONS_FILENAME,
            status=resp.status_code, content_type=resp.headers.get("content-type"), user_agent=USER_AGENT,
            note=f"lists versions {', '.join(v.label for v in versions)}",
        ))
    log(f"{SOURCE_ID}: the feed lists {len(versions)} versions, {versions[0].label} to {versions[-1].label}")
    stored = {(r.url, r.bytes) for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path}
    for v in versions:
        if (v.url, v.length) in stored:
            continue
        time.sleep(pause)
        try:
            rec = _archive_pdf(client, v.url, filename=v.filename, raw_dir=raw_dir, fetch_date=fetch_date,
                               extra=f"; version {v.label}, created {v.created}", length=v.length)
        except RefusedBytes as e:
            refused.append(str(e))
            log(f"{SOURCE_ID}: version {v.label} refused: {e}")
            continue
        records.append(rec)
        log(f"{SOURCE_ID}: version {v.label} {rec.note}, {rec.bytes} bytes, {'stored' if rec.stored else 'unchanged'}")
    return records


def keep_capture(c: Capture) -> bool:
    """A capture of the county report's own address (the CDX prefix also matches longer URLs)."""
    return unquote(urlparse(c.original).path).lower() == urlparse(SITE).path.lower() + FILE_PATH.lower()


def fetch_wayback(client: httpx.Client, *, raw_dir: Path, fetch_date: dt.date, pause: float, log: Callable[[str], None],
                  refused: list[str]) -> list[FetchRecord]:
    """The CDX listing of the fixed address, then each capture it lists not yet archived, under its capture date."""
    # Wayback's CDX server answers 503 now and then (2026-12-04); the listing is retried as
    # wayback.py retries captures. DCF's own requests are not.
    listing = archive_with_retries(SOURCE_ID, cdx_url(WAYBACK_PREFIX), tries=3, wait=pause * 15, raw_dir=raw_dir, fetch_date=fetch_date,
                                   filename=listing_name(SOURCE_ID), client=client, headers={"User-Agent": USER_AGENT})
    captures = [c for c in parse_cdx((raw_dir.parents[1] / listing.path).read_text(encoding="utf-8")) if keep_capture(c)]
    done = {r.url for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path}
    todo = [c for c in captures if c.url not in done]
    log(f"{SOURCE_ID}: Wayback lists {len(captures)} captures, {len(captures) - len(todo)} already archived")
    records = [listing]
    for c in todo:
        time.sleep(pause)
        try:
            rec = _archive_pdf(client, c.url, filename=c.filename, raw_dir=raw_dir, fetch_date=c.date, redirects=True)
        except (RefusedBytes, httpx.HTTPStatusError, httpx.TransportError) as e:
            refused.append(f"{c.url}: {e}" if not isinstance(e, RefusedBytes) else str(e))
            log(f"{SOURCE_ID}: capture {c.timestamp} refused: {e}")
            continue
        records.append(rec)
        log(f"{SOURCE_ID}: capture {c.timestamp} {rec.note}, {rec.bytes} bytes")
    return records


def fetch_vt(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    wayback: bool = False,
    pause: float = 2.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the live file, the version feed and the versions it lists; with `wayback`, the captures too.

    Raises VermontFetchError at the end when any file was refused, after the
    rest are archived."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    refused: list[str] = []
    records: list[FetchRecord] = []
    try:
        try:
            live = _archive_pdf(client, LIVE_URL, filename=FILENAME, raw_dir=raw_dir, fetch_date=fetch_date)
            records.append(live)
            log(f"{SOURCE_ID}: live file {live.note}, {live.bytes} bytes, {'stored' if live.stored else 'unchanged since ' + str(live.same_as)}")
        except RefusedBytes as e:
            refused.append(str(e))
            log(f"{SOURCE_ID}: live file refused: {e}")
        time.sleep(pause)
        records += fetch_versions(client, raw_dir=raw_dir, fetch_date=fetch_date, pause=pause, log=log, refused=refused)
        if wayback:
            records += fetch_wayback(client, raw_dir=raw_dir, fetch_date=fetch_date, pause=pause, log=log, refused=refused)
        if refused:
            raise VermontFetchError(f"{SOURCE_ID}: {len(refused)} file(s) refused, the rest archived:\n" + "\n".join(refused))
        return records
    finally:
        if own:
            client.close()
