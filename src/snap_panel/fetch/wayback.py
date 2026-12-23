"""Backfill from the Wayback Machine: list captures with the CDX API, archive their bytes.

For files a state overwrites in place or deletes under a retention policy,
Wayback captures are the only history. A capture URL with the `id_` flag
(web.archive.org/web/<timestamp>id_/<original>) returns the bytes as captured,
without the archive's banner.

Each capture is archived with its capture date as the vintage (`fetch_date`)
and named `<timestamp>_<original name>`, so captures of a file overwritten in
place never share a path. The CDX response is archived too, as the listing of
record, under a name that carries the time it was asked for (`listing_name`).
Captures already in the fetch log are skipped, so an interrupted run resumes
where it stopped.
"""

from __future__ import annotations

import datetime as dt
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlencode, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, archive_with_retries, read_log
from snap_panel.paths import RAW_DIR

CDX_URL = "http://web.archive.org/cdx/search/cdx"
CDX_FIELDS = ["timestamp", "original", "digest"]
# archive_with_retries passes rate limits and gateway errors but not a 500.
# Wayback answers 500 for captures it cannot replay (all 86 Indiana captures
# from 2025-10-30, retried hours apart), so those are skipped at once rather
# than backed off for minutes each.


@dataclass(frozen=True)
class Capture:
    timestamp: str  # YYYYMMDDhhmmss
    original: str
    digest: str  # Wayback's SHA-1 (base32) of the captured bytes

    @property
    def url(self) -> str:
        return f"http://web.archive.org/web/{self.timestamp}id_/{self.original}"

    @property
    def name(self) -> str:
        return unquote(Path(urlparse(self.original).path).name)

    @property
    def filename(self) -> str:
        return f"{self.timestamp}_{self.name}"

    @property
    def date(self) -> dt.date:
        return dt.datetime.strptime(self.timestamp[:8], "%Y%m%d").date()


def cdx_url(prefix: str, since: str | None = None) -> str:
    """CDX query for every 200 capture under a URL prefix, from `since` (YYYY or YYYYMM...) on."""
    params = {"url": prefix, "matchType": "prefix", "output": "json", "filter": "statuscode:200", "fl": ",".join(CDX_FIELDS)}
    if since:
        params["from"] = since
    return f"{CDX_URL}?{urlencode(params)}"


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def listing_name(source_id: str) -> str:
    """`wayback-cdx-<source_id>-<HHMMSS>Z.json`, the time in UTC.

    The listing grows whenever Wayback captures something, so two runs on one day can hold
    different ones. Under one name the second run stops, and where the two ran on different
    machines the hosted job's whole bundle is refused (scripts/hosted_fetch.py, apply_bundle).
    Listings archived before 2026-12-23 have no time in their names."""
    return f"wayback-cdx-{source_id}-{_now():%H%M%S}Z.json"


def parse_cdx(text: str, since: str | None = None) -> list[Capture]:
    """Captures from a CDX JSON response, one per distinct (file name, bytes), oldest first.

    The same file is often captured under two hosts (www. and secure.) or
    re-captured unchanged; only its first capture with given bytes is kept."""
    rows = json.loads(text) if text.strip() else []
    if not rows:
        return []
    if rows[0] != CDX_FIELDS:
        raise RuntimeError(f"CDX header is {rows[0]}, expected {CDX_FIELDS}")
    captures = sorted((Capture(*r) for r in rows[1:]), key=lambda c: (c.timestamp, c.original))
    seen: set[tuple[str, str]] = set()
    out = []
    for c in captures:
        if since and c.timestamp < since:
            continue
        key = (c.name.lower(), c.digest)
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def archive_captures(
    source_id: str,
    prefix: str,
    *,
    since: str | None = None,
    keep: Callable[[Capture], bool] | None = None,
    check: Callable[[bytes], None] | None = None,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    pause: float = 1.0,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the CDX listing for `prefix`, then every capture it lists that `keep` accepts.

    `fetch_date` dates the listing; each capture is dated by its own timestamp."""
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    repo_root = raw_dir.parents[1]
    try:
        listing = archive(
            source_id, cdx_url(prefix, since), raw_dir=raw_dir, fetch_date=fetch_date,
            filename=listing_name(source_id), client=client,
        )
        captures = [c for c in parse_cdx((repo_root / listing.path).read_text(encoding="utf-8"), since) if keep is None or keep(c)]
        done = {r.url for r in read_log(raw_dir / "fetch_log.jsonl") if r.path}
        records = [listing]
        todo = [c for c in captures if c.url not in done]
        log(f"{source_id}: {len(captures)} captures listed, {len(captures) - len(todo)} already archived")
        skipped = []
        for i, c in enumerate(todo, 1):
            try:
                records.append(_archive_one(source_id, c, check=check, raw_dir=raw_dir, client=client, pause=pause))
                log(f"{source_id}: {i}/{len(todo)} {c.filename}")
            except (RefusedBytes, httpx.HTTPStatusError, httpx.TransportError) as e:
                # A capture of an error page, or one Wayback will not serve after retries.
                # Nothing is written and the rest carry on; a rerun tries it again.
                skipped.append(c)
                log(f"{source_id}: {i}/{len(todo)} {c.filename} skipped: {e}")
            if pause and i < len(todo):
                time.sleep(pause)
        if skipped:
            log(f"{source_id}: {len(skipped)} captures skipped: {[c.url for c in skipped]}")
        return records
    finally:
        if own:
            client.close()


def _archive_one(source_id: str, c: Capture, *, check, raw_dir: Path, client: httpx.Client, pause: float, tries: int = 4) -> FetchRecord:
    # Wayback rate limits come back after a minute or so
    return archive_with_retries(
        source_id, c.url, tries=tries, wait=pause * 30,
        raw_dir=raw_dir, fetch_date=c.date, filename=c.filename, client=client, check=check,
    )


class RefusedBytes(RuntimeError):
    pass


def require_magic(*prefixes: bytes, what: str) -> Callable[[bytes], None]:
    """A `check` for archive() that refuses bytes not starting with one of `prefixes`."""

    def check(data: bytes) -> None:
        if not data.startswith(prefixes):
            raise RefusedBytes(f"expected {what}, got {data[:40]!r}")

    return check


PDF = require_magic(b"%PDF", what="a PDF")
EXCEL = require_magic(b"\xd0\xcf\x11\xe0", b"PK\x03\x04", what="an Excel workbook (.xls or .xlsx)")
