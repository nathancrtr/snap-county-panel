"""Hawaii: DHS BESSD's "SNAP Monthly Participation" summaries, one cumulative file per state fiscal year.

The summary for a state fiscal year (July to June) is uploaded again as months
are added, usually under a new path (`wp-content/uploads/2025/11/SFY-2026-SUMMARY.xls`,
then `.../2025/12/...`), sometimes over an old one (`bessd/files/2026/08/SFY-2027-SUMMARY.xls`
was replaced on 2026-10-09), and for SFY 2020 to 2024 also as one-month
files (`SFY-2023-SUMMARY-may.pdf`). The landing page links only the newest
file of each year. Every upload is listed, with the date it was last
replaced, by the WordPress media API of the two sites the files live on, the
main DHS site and the BESSD sub-site. So each fetch archives both listings
and every summary they list for SFY 2020 (July 2019 to June 2020, which holds
October 2019, the panel's first month) and later that it has not fetched since
the upload was last modified (ruling of 2026-12-04: every vintage the listing
offers is archived; the parser keeps the newest copy of each month).

A summary is an upload whose file name says SUMMARY or Partic and names one
year from 20xx, the state fiscal year; the year is the only one in the name in
every upload so far (`SFY-may-2020-SUMMARY.pdf` is SFY 2020). A summary name
with no year or two years stops the fetch.

The landing page is read and not stored: its bytes change on every request
(Cloudflare's per-request tokens and the obfuscated email links), so it would
be stored again every week while saying nothing the listings do not. It is
read to check that every summary it links from SFY_FIRST on is one the
listings name, so a file uploaded under a name the filter misses stops the
fetch instead of being passed over.

Archived names carry the site and the upload folder (`main-2025-11_SFY-2026-SUMMARY.xls`,
`bessd-2026-08_SFY-2027-SUMMARY.xls`), since one fiscal year's file sits under one name in
several folders.

A summary is downloaded only when its address is new to the fetch log, or the listing's
`modified_gmt` for it is not before the last fetch of that address (`fetched_at`, UTC), or
the archived copy is not on disk. An upload replaced in place gets a new modified date (the
SFY 2027 file of `bessd/files/2026/08/` did on 2026-10-09), so an unchanged file is not
downloaded again; the fetch names each one it passes over. The archive's own dedupe still
stores nothing when the bytes downloaded are the same.

NOT_SUMMARIES names a listed upload that is not a summary though its name says so. It is
named in the fetch's output and not downloaded: data/raw holds pipeline inputs only.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

import httpx

from snap_panel.fetch.archive import FetchRecord, archive, download, filename_from_url, latest_archived, read_log
from snap_panel.fetch.wayback import RefusedBytes, require_magic
from snap_panel.paths import RAW_DIR, REPO_ROOT

SOURCE_ID = "hi"
LANDING_URL = "https://humanservices.hawaii.gov/bessd/snap/"
# site -> the media listing; search=SFY matches every summary's title so far, and per_page=100 is WordPress's maximum.
LISTINGS = {
    "main": "https://humanservices.hawaii.gov/wp-json/wp/v2/media?search=SFY&per_page=100",
    "bessd": "https://humanservices.hawaii.gov/bessd/wp-json/wp/v2/media?search=SFY&per_page=100",
}
# site -> the path prefix its uploads are served under
UPLOADS = {"main": "/wp-content/uploads/", "bessd": "/bessd/files/"}
SFY_FIRST = 2020
# url -> what the upload is. Listed under a summary's name and not one, so not downloaded. The copy
# archived on 2026-12-04, before this was known, stays in the archive (parse.hi NOT_A_SUMMARY).
NOT_SUMMARIES = {
    "https://humanservices.hawaii.gov/wp-content/uploads/2023/03/SFY-2023-SUMMARY-dec.pdf":
        "DHS's financial and compliance audit for the year to June 30, 2022, 126 pages, posted 2023-03-30 under "
        "a summary's name; December 2022's summary is the BESSD site's file of that name",
}

SUMMARY_FILE = require_magic(b"%PDF", b"\xd0\xcf\x11\xe0", b"PK\x03\x04", what="a PDF, xls or xlsx summary")

_SUMMARY_NAME = re.compile(r"SUMMARY|Partic", re.IGNORECASE)
_YEAR = re.compile(r"20\d\d")
# Any link to a PDF or workbook, absolute or relative: a relative address is resolved against the
# landing page, so a summary linked that way is checked like any other.
_LINK = re.compile(r'href=["\']([^"\']+\.(?:pdf|xlsx?))["\']', re.IGNORECASE)


@dataclass(frozen=True)
class Upload:
    site: str
    url: str
    sfy: int
    modified: str  # the listing's `modified`, Hawaii time, YYYY-MM-DDTHH:MM:SS
    modified_gmt: str  # the same in UTC

    @property
    def filename(self) -> str:
        return archive_filename(self.site, self.url)


def sfy_of(name: str) -> int | None:
    """The state fiscal year a summary's file name carries, or None when the name is not a summary's.

    Raises on a summary name with no year or two different years."""
    if not _SUMMARY_NAME.search(name) or re.search("Timeliness", name, re.IGNORECASE):
        return None
    years = set(_YEAR.findall(name))
    if len(years) != 1:
        raise RuntimeError(f"Hawaii summary {name!r} names {sorted(years) or 'no'} year(s); expected one state fiscal year")
    return int(years.pop())


def archive_filename(site: str, url: str) -> str:
    """`<site>-<YYYY>-<MM>_<name>` from the upload folder the URL names."""
    path = urlparse(url).path
    prefix = UPLOADS[site]
    if not path.startswith(prefix):
        raise RuntimeError(f"{url} is not under the {site} site's uploads ({prefix})")
    parts = path[len(prefix):].split("/")
    if len(parts) != 3 or not re.fullmatch(r"\d{4}", parts[0]) or not re.fullmatch(r"\d{2}", parts[1]):
        raise RuntimeError(f"{url}: expected {prefix}YYYY/MM/<name>")
    return f"{site}-{parts[0]}-{parts[1]}_{filename_from_url(url)}"


def _require_listing(data: bytes) -> None:
    try:
        items = json.loads(data)
    except ValueError as e:
        raise RefusedBytes(f"not a media listing: {data[:80]!r}") from e
    if not isinstance(items, list) or not all(isinstance(i, dict) and "source_url" in i and "modified" in i and "modified_gmt" in i for i in items):
        raise RefusedBytes(f"not a media listing: {data[:80]!r}")


def summaries(listing: bytes, site: str, sfy_first: int = SFY_FIRST) -> list[Upload]:
    """The summaries one media listing names, from sfy_first on, oldest upload first."""
    items = json.loads(listing)
    if len(items) >= 100:
        raise RuntimeError(f"Hawaii {site} media listing returned {len(items)} items, the page's maximum; a second page may hold more")
    out = []
    for item in items:
        url = item["source_url"]
        sfy = sfy_of(filename_from_url(url))
        if sfy is not None and sfy >= sfy_first:
            out.append(Upload(site, url, sfy, item["modified"], item["modified_gmt"]))
    return sorted(out, key=lambda u: (u.modified, u.url))


def modified_dates(listings: list[tuple[str, bytes]]) -> dict[str, str]:
    """url -> the listing's `modified` for every summary in the archived listings, in archive order:
    a later listing's date for a URL wins, and a URL a later listing no longer names keeps the last
    date it was listed with."""
    out: dict[str, str] = {}
    for site, data in listings:
        for u in summaries(data, site, sfy_first=0):
            out[u.url] = u.modified
    return out


def landing_summaries(html: str, sfy_first: int = SFY_FIRST) -> set[str]:
    """The summary URLs the landing page links, from sfy_first on."""
    out = set()
    for href in _LINK.findall(html):
        url = urljoin(LANDING_URL, unescape(href)).replace("http://", "https://", 1)
        sfy = sfy_of(filename_from_url(url))
        if sfy is not None and sfy >= sfy_first:
            out.add(url)
    return out


def _utc(stamp: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(stamp)
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t


def fetch_hi(
    *,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    client: httpx.Client | None = None,
    log: Callable[[str], None] = print,
) -> list[FetchRecord]:
    """Archive both media listings and every summary they list from SFY_FIRST on that is new or
    modified since its last fetch; `log` hears of each upload passed over."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=120.0)
    try:
        records: list[FetchRecord] = []
        uploads: list[Upload] = []
        for site, url in LISTINGS.items():
            rec = archive(SOURCE_ID, url, raw_dir=raw_dir, fetch_date=fetch_date, filename=f"media-{site}.json", client=client, check=_require_listing)
            records.append(rec)
            uploads += summaries((raw_dir.parents[1] / rec.path).read_bytes(), site)
        resp, _ = download(LANDING_URL, client=client)
        resp.raise_for_status()
        unlisted = landing_summaries(resp.text) - {u.url for u in uploads}
        if unlisted:
            raise RuntimeError(f"Hawaii's SNAP page links summaries the media listings do not name: {sorted(unlisted)}")
        if not any(u.sfy == SFY_FIRST for u in uploads):
            raise RuntimeError(f"Hawaii media listings name no SFY {SFY_FIRST} summary; the listings changed")
        history = read_log(raw_dir / "fetch_log.jsonl")
        repo_root = raw_dir.parents[1] if raw_dir.name == "raw" and raw_dir.parent.name == "data" else REPO_ROOT
        for u in uploads:
            if u.url in NOT_SUMMARIES:
                log(f"{SOURCE_ID}: not a summary, not downloaded: {u.url} ({NOT_SUMMARIES[u.url]})")
                continue
            last = latest_archived(history, SOURCE_ID, u.url)
            if last is not None and (repo_root / last.path).exists() and _utc(u.modified_gmt) < _utc(last.fetched_at):
                log(f"{SOURCE_ID}: unchanged, not downloaded: {u.filename} (listed as modified {u.modified_gmt} UTC, "
                    f"fetched {last.fetched_at})")
                continue
            records.append(archive(SOURCE_ID, u.url, raw_dir=raw_dir, fetch_date=fetch_date, filename=u.filename, client=client, check=SUMMARY_FILE))
        return records
    finally:
        if own:
            client.close()
