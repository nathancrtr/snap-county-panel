"""Archive raw downloads untouched, with a fetch log.

Layout: data/raw/<source_id>/<fetch-date>/<filename>, plus one
append-only data/raw/fetch_log.jsonl.

Vintages are never overwritten. If a URL's bytes are identical to the most
recent copy already archived for that source and URL, the file is not written
again; the log still records the fetch, with `stored: false` and `same_as`
pointing at the earlier path. So the archive holds one copy per URL and
distinct content: the same bytes served at two URLs are stored under each, since
which address served them is a fact worth keeping (decided 2026-11-03).

Something whose bytes change with nothing new in it (an index page, a dashboard,
a dataset's metadata) is compared by its content instead, in `archive_page` or in
its own fetcher, and leaves no line in the log when that has not changed.

`archive()` fetches and stores; `archive_bytes()` stores bytes already in
hand, which is how a file downloaded by hand (fetch/importer.py) or by a
browser enters the archive: same layout, same log, with `user_agent` saying
how the bytes were obtained and `status` 0 when no HTTP response was seen.
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import html
import io
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, TypeVar
from urllib.parse import unquote, urlparse

import httpx

from snap_panel.paths import RAW_DIR, REPO_ROOT

T = TypeVar("T")

USER_AGENT = "snap-county-panel/0.1 (research archive; github.com/nathancrtr/snap-county-panel)"
# Some government hosts refuse unfamiliar user agents. Tried second, logged when used.
# Refusal is usually 403, but jfs.ohio.gov (CloudFront in front of S3) answers 404.
REFUSAL_STATUSES = (403, 404)
# Rate limits and gateway errors pass, so they are retried; other statuses are answers.
RETRY_STATUSES = (429, 502, 503, 504)
BROWSER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
IMPORT_AGENT = "import"  # the bytes came from data/import/, downloaded by hand; status 0


@dataclass(frozen=True)
class FetchRecord:
    source_id: str
    url: str
    fetched_at: str  # ISO 8601, UTC
    fetch_date: str  # YYYY-MM-DD, the vintage
    path: str | None  # repo-relative path of the stored file, or of same_as
    sha256: str
    bytes: int
    status: int
    content_type: str | None
    etag: str | None
    last_modified: str | None
    stored: bool
    same_as: str | None
    user_agent: str
    note: str | None = None  # how the stored bytes differ from what the source served, if they do


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def gzip_bytes(data: bytes) -> bytes:
    """Gzip with level 9 and mtime 0, so the same input always stores the same bytes.
    GzipFile writes the header itself (OS byte 255); gzip.compress leaves it to zlib on
    Python 3.12, which varies by platform."""
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as gz:
        gz.write(data)
    return buf.getvalue()


def filename_from_url(url: str) -> str:
    name = unquote(Path(urlparse(url).path).name)
    return name or "index.html"


def read_log(log_path: Path) -> list[FetchRecord]:
    if not log_path.exists():
        return []
    out = []
    with log_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(FetchRecord(**json.loads(line)))
    return out


def latest_archived(log: list[FetchRecord], source_id: str, url: str) -> FetchRecord | None:
    """Most recent log entry for this source+url that has a stored path."""
    for rec in reversed(log):
        if rec.source_id == source_id and rec.url == url and rec.path:
            return rec
    return None


def download(url: str, client: httpx.Client | None = None, timeout: float = 120.0, headers: dict[str, str] | None = None) -> tuple[httpx.Response, str]:
    """GET with the project agent, falling back to a browser agent on 403 or 404.

    `headers` are sent on every attempt (BLS, for one, wants a contact email).
    A User-Agent in `headers` is the only agent tried: a caller that names
    itself is not retried in browser disguise.
    Returns the response and the agent that succeeded."""
    extra = {k: v for k, v in (headers or {}).items() if k.lower() != "user-agent"}
    own_agent = next((v for k, v in (headers or {}).items() if k.lower() == "user-agent"), None)
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=timeout)
    try:
        for agent in (own_agent,) if own_agent else (USER_AGENT, BROWSER_AGENT):
            resp = client.get(url, headers={**extra, "User-Agent": agent})
            if resp.status_code not in REFUSAL_STATUSES:
                return resp, agent
        return resp, agent
    finally:
        if own:
            client.close()


def archive(
    source_id: str,
    url: str,
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    filename: str | None = None,
    client: httpx.Client | None = None,
    headers: dict[str, str] | None = None,
    check: Callable[[bytes], None] | None = None,
) -> FetchRecord:
    """Fetch url and archive it under raw_dir/source_id/fetch_date/.

    Raises httpx.HTTPStatusError on a non-2xx response; nothing is written then.
    `check` sees the bytes before anything is written and raises to refuse them
    (a block page served with status 200, say)."""
    resp, agent = download(url, client=client, headers=headers)
    resp.raise_for_status()
    return archive_bytes(
        source_id, url, resp.content, raw_dir=raw_dir, fetch_date=fetch_date,
        filename=filename or filename_from_url(str(resp.url)), status=resp.status_code,
        content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
        last_modified=resp.headers.get("last-modified"), user_agent=agent, check=check,
    )


def archive_bytes(
    source_id: str,
    url: str,
    data: bytes,
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    filename: str | None = None,
    status: int = 0,
    content_type: str | None = None,
    etag: str | None = None,
    last_modified: str | None = None,
    user_agent: str = IMPORT_AGENT,
    check: Callable[[bytes], None] | None = None,
    note: str | None = None,
) -> FetchRecord:
    """Store bytes already in hand under raw_dir/source_id/fetch_date/ and log them as a fetch of url.

    `status` is the HTTP status the bytes came with, or 0 when there was no
    HTTP response (a file imported from a browser download). `check` sees the
    bytes before anything is written and raises to refuse them."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    if check is not None:
        check(data)
    digest = sha256_of(data)
    log_path = raw_dir / "fetch_log.jsonl"
    log = read_log(log_path)
    prior = latest_archived(log, source_id, url)

    repo_root = raw_dir.parents[1] if raw_dir.name == "raw" and raw_dir.parent.name == "data" else REPO_ROOT
    # Identical bytes are not stored twice, but only while the earlier copy is
    # on disk. The log is committed and the LAUS files are not, so a clean
    # clone's log names a file it does not have; then the bytes are stored again.
    if prior is not None and prior.sha256 == digest and (repo_root / prior.path).exists():
        stored, same_as, rel_path = False, prior.path, prior.path
    else:
        dest_dir = raw_dir / source_id / fetch_date.isoformat()
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / (filename or filename_from_url(url))
        if dest.exists() and sha256_of(dest.read_bytes()) != digest:
            raise FileExistsError(f"{dest} exists with different content; vintages are never overwritten")
        dest.write_bytes(data)
        stored, same_as = True, None
        rel_path = str(dest.relative_to(repo_root)) if dest.is_relative_to(repo_root) else str(dest)

    rec = FetchRecord(
        source_id=source_id,
        url=url,
        fetched_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        fetch_date=fetch_date.isoformat(),
        path=rel_path,
        sha256=digest,
        bytes=len(data),
        status=status,
        content_type=content_type,
        etag=etag,
        last_modified=last_modified,
        stored=stored,
        same_as=same_as,
        user_agent=user_agent,
        note=note,
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(rec)) + "\n")
    return rec


def archive_with_retries(source_id: str, url: str, *, tries: int = 4, wait: float = 30.0, **kwargs) -> FetchRecord:
    """archive(), retried as with_retries retries. Nothing is written by a failed try."""
    return with_retries(lambda: archive(source_id, url, **kwargs), tries=tries, wait=wait)


def with_retries(call: Callable[[], T], *, tries: int = 4, wait: float = 30.0) -> T:
    """What `call` returns, retried on a dropped connection or a RETRY_STATUSES response.

    Waits `wait` seconds after the first failure, twice that after the second,
    and so on; the last failure is raised."""
    for attempt in range(tries):
        try:
            return call()
        except httpx.HTTPStatusError as e:
            if e.response.status_code not in RETRY_STATUSES or attempt == tries - 1:
                raise
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))
    raise AssertionError("unreachable")


_UNSEEN = re.compile(r"<(script|style|noscript|head)\b.*?</\1>|<!--.*?-->", re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_DOCUMENT = re.compile(r"""["']([^"'<>]+\.(?:pdf|docx?|xlsx?|xlsm|csv|zip))(?:[?#][^"'<>]*)?["']""", re.IGNORECASE)
_GOOGLE_FILE = re.compile(r"https://(?:docs|drive)\.google\.com/[a-z]+/d/[A-Za-z0-9_-]+")
_DATE = re.compile(r"\b\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})\b")


def page_words(page: str) -> str:
    """The words a page shows, without its scripts, comments and tags."""
    return " ".join(html.unescape(_TAG.sub(" ", _UNSEEN.sub(" ", page))).split())


def documents_and_dates(page: str) -> tuple[list[str], list[str]]:
    """The documents a page links, whatever their names, and the dates it prints as 7/29/2026.

    A document is a PDF, Word, Excel, CSV or zip file, by its address without the query, or a
    file on Google Docs or Drive, by its id."""
    files = {html.unescape(d).replace("\\/", "/") for d in _DOCUMENT.findall(page)}
    return sorted(files | set(_GOOGLE_FILE.findall(page))), sorted(_DATE.findall(page_words(page)))


def archive_page(
    source_id: str,
    url: str,
    read: Callable[[str], T],
    *,
    filename: str,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    tries: int = 4,
    wait: float = 30.0,
) -> tuple[T, list[FetchRecord]]:
    """What `read` finds on a page, and the page's record when it was stored (an empty list when not).

    For an index page or listing that a fetcher reads for its links. Such a page changes without
    its links changing (a token or a counter on every visit, a stylesheet's address when the site
    is rebuilt), so it is stored only when `read` finds something else on it than on the last
    archived copy, or when there is no copy on disk that `read` accepts. The documents the page
    links and the dates it prints are compared too: a file under a name the fetcher passes over,
    and the date a file was replaced in place, show nowhere else. A page `read` refuses is
    stored before its error is raised, since it is the evidence of what changed. Retried as
    archive_with_retries is."""
    for attempt in range(tries):
        try:
            resp, agent = download(url, client=client)
            resp.raise_for_status()
            break
        except httpx.HTTPStatusError as e:
            if e.response.status_code not in RETRY_STATUSES or attempt == tries - 1:
                raise
        except httpx.TransportError:
            if attempt == tries - 1:
                raise
        time.sleep(wait * (attempt + 1))

    def store() -> FetchRecord:
        return archive_bytes(
            source_id, url, resp.content, raw_dir=raw_dir, fetch_date=fetch_date, filename=filename, status=resp.status_code,
            content_type=resp.headers.get("content-type"), etag=resp.headers.get("etag"),
            last_modified=resp.headers.get("last-modified"), user_agent=agent,
        )

    page = resp.content.decode("utf-8", errors="replace")
    try:
        found = read(page)
    except Exception:
        try:
            store()
        except FileExistsError:
            pass  # a page was stored earlier the same day; what `read` refused matters more
        raise
    prior = latest_archived(read_log(raw_dir / "fetch_log.jsonl"), source_id, url)
    path = raw_dir.parents[1] / prior.path if prior else None
    if path is not None and path.exists():
        try:
            last = path.read_text(encoding="utf-8", errors="replace")
            if read(last) == found and documents_and_dates(last) == documents_and_dates(page):
                return found, []
        except Exception:  # noqa: BLE001 - a copy today's `read` refuses is no copy to compare with
            pass
    return found, [store()]
