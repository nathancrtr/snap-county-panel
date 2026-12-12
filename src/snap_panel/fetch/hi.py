"""Hawaii: DHS BESSD's "SNAP Monthly Participation" summaries, one cumulative file per state fiscal year, archived by hand import.

Hawaii's statewide terms of use (https://portal.ehawaii.gov/page/terms-of-use/)
forbid access "through any automated means (including ... scripts ...)"
without a written agreement, so since 2026-12-11 a person saves the files in
a browser into data/import/hi/ and `snap-panel import hi` archives them
(decided 2026-12-11). Nothing here touches the network.

The summary for a state fiscal year (July to June) is uploaded again as months
are added, usually under a new path (`wp-content/uploads/2025/11/SFY-2026-SUMMARY.xls`,
then `.../2025/12/...`), sometimes over an old one (`bessd/files/2026/08/SFY-2027-SUMMARY.xls`
was replaced on 2026-10-09), and for SFY 2020 to 2024 also as one-month
files (`SFY-2023-SUMMARY-may.pdf`). The landing page links only the newest
file of each year. Every upload is listed, with the date it was last
replaced, by the WordPress media API of the two sites the files live on, the
main DHS site and the BESSD sub-site (LISTINGS). The parser dates each
edition by the listing's `modified`, so the listings are pipeline inputs.
Every summary they list for SFY 2020 (July 2019 to June 2020, which holds
October 2019, the panel's first month) and later is archived (ruling of
2026-12-04: every vintage the listing offers is archived; the parser keeps
the newest copy of each month).

A summary is an upload whose file name says SUMMARY or Partic and names one
year from 20xx, the state fiscal year; the year is the only one in the name in
every upload so far (`SFY-may-2020-SUMMARY.pdf` is SFY 2020). A summary name
with no year or two years stops the import.

Every import holds three saves made in one sitting, with any summaries
beside them: the landing page and both media listings. Accepted, and nothing
else:

- A name ending `.html` or `.htm` is the landing page (LANDING_URL). It must
  link a summary, and every summary it links from SFY_FIRST on must be one
  the listings in the drop name, so a file uploaded under a name the filter
  misses stops the import instead of being passed over. Archived as
  LANDING_FILENAME; the parser does not read it.
- A name ending `.json` is a media listing. Its site is the one every
  upload it lists sits under (UPLOADS), and it must list fewer than 100,
  the page's maximum. Logged against that site's address in LISTINGS, the
  address the person opens, and archived as `media-<site>.json`.
- Any other name is a summary, a PDF, xls or xlsx. A name in the archived
  form `<site>-<YYYY>-<MM>_<name>` is the upload at that site, folder and
  name. A name as the browser saves it (the address's last segment) is the
  one upload of that name the listings in the drop name from SFY_FIRST on.
  A name several uploads share, as `SFY-2026-SUMMARY.xls` does in five
  folders, stops the import, which names the archived-form names to save it
  under: the bytes cannot say which upload a browser saved them from.
  Either way the upload must be listed, and it is logged against its
  address and archived in the archived form, since one fiscal year's file
  sits under one name in several folders. A summary whose bytes are an
  archived copy of another upload, and of no copy of its own, stops the
  import too, since it may have been saved from the wrong link, unless
  `--same-bytes <archived-form name>` says the upload was posted again
  unchanged; the log line's `note` then names the other address. Another
  save in the same drop counts as an archived copy here, so two saves with
  equal bytes for two uploads stop the import unless the option names one.

An upload is not yet archived in its listed form when its address has no
archived copy on disk, or the listing in hand dates its last change
(`modified_gmt`) other than the listing archived beside its newest copy did
(`archived_modified`). Comparing the two listings, not the listing with the
import's `fetched_at`, keeps the rule from depending on when the import ran.
It holds only when the listings are saved before the summaries: a summary
saved first and replaced before the listings were saved is filed beside the
replacement's date, and the replacement is not named again. Nothing in the
drop says which was saved first (see docs/sources/hi.md, *Hand import*).
The import names, when it is done, every listed summary still not archived
in its listed form.

NOT_SUMMARIES names a listed upload that is not a summary though its name says so. It is
refused by the import and is no candidate for a saved name: data/raw holds pipeline inputs
only.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import urljoin, urlparse

from snap_panel.fetch.archive import FetchRecord, filename_from_url, latest_archived, read_log, sha256_of
from snap_panel.fetch.importer import import_planned, pending_files, same_day_collisions
from snap_panel.fetch.wayback import RefusedBytes, require_magic
from snap_panel.paths import RAW_DIR

SOURCE_ID = "hi"
LANDING_URL = "https://humanservices.hawaii.gov/bessd/snap/"
LANDING_FILENAME = "snap.html"
# site -> the media listing; search=SFY matches every summary's title so far, and per_page=100 is WordPress's maximum.
LISTINGS = {
    "main": "https://humanservices.hawaii.gov/wp-json/wp/v2/media?search=SFY&per_page=100",
    "bessd": "https://humanservices.hawaii.gov/bessd/wp-json/wp/v2/media?search=SFY&per_page=100",
}
# site -> the path prefix its uploads are served under
UPLOADS = {"main": "/wp-content/uploads/", "bessd": "/bessd/files/"}
HOST = "https://humanservices.hawaii.gov"
SFY_FIRST = 2020
# url -> what the upload is. Listed under a summary's name and not one, so not imported. The copy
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


def listing_site(data: bytes) -> str:
    """The site a saved media listing is of: the one whose uploads folder holds every upload it lists."""
    _require_listing(data)
    items = json.loads(data)
    if not items:
        raise ValueError("a media listing that lists nothing")
    sites = set()
    for item in items:
        site = next((s for s, prefix in UPLOADS.items() if item["source_url"].startswith(HOST + prefix)), None)
        if site is None:
            raise ValueError(f"a media listing naming {item['source_url']}, under neither site's uploads")
        sites.add(site)
    if len(sites) != 1:
        raise ValueError(f"a media listing naming uploads of both sites ({', '.join(sorted(sites))})")
    return sites.pop()


def archived_modified(history: list[FetchRecord], repo_root: Path) -> dict[str, str]:
    """url -> the `modified_gmt` its archived copy was taken under: what the site's listing logged
    on the date of the URL's newest log line said of it.

    Every import archives both listings before its summaries, and a second import on one day
    cannot change a listing (the archiver never overwrites a vintage), so a date names one
    listing per site. A URL whose newest line has no listing of its site that day, or one that
    does not name it, is left out."""
    listing_on: dict[tuple[str, str], str] = {}  # (site, fetch_date) -> path of that day's listing
    newest: dict[str, FetchRecord] = {}
    site_of = {url: site for site, url in LISTINGS.items()}
    for rec in history:
        if rec.source_id != SOURCE_ID or not rec.path:
            continue
        if rec.url in site_of:
            listing_on[(site_of[rec.url], rec.fetch_date)] = rec.path
        elif rec.url != LANDING_URL:
            newest[rec.url] = rec
    read: dict[str, dict[str, str]] = {}
    out: dict[str, str] = {}
    for url, rec in newest.items():
        site = next((s for s, prefix in UPLOADS.items() if url.startswith(HOST + prefix)), None)
        path = listing_on.get((site, rec.fetch_date))
        if path is None:
            continue
        if path not in read:
            read[path] = {u.url: u.modified_gmt for u in summaries((repo_root / path).read_bytes(), site, sfy_first=0)}
        if url in read[path]:
            out[url] = read[path][url]
    return out


def unarchived(u: Upload, history: list[FetchRecord], repo_root: Path, known: dict[str, str] | None = None) -> bool:
    """True when the upload has no archived copy on disk, or the listing dates its last change
    other than the listing archived beside its copy did (`archived_modified`)."""
    last = latest_archived(history, SOURCE_ID, u.url)
    if last is None or not (repo_root / last.path).exists():
        return True
    known = archived_modified(history, repo_root) if known is None else known
    return known.get(u.url) != u.modified_gmt


def is_landing_save(path: Path) -> bool:
    return path.suffix.lower() in (".html", ".htm")


def is_listing_save(path: Path) -> bool:
    return path.suffix.lower() == ".json"


def plan_import(files: list[Path], *, raw_dir: Path = RAW_DIR, fetch_date: dt.date,
                same_bytes: Iterable[str] = ()) -> tuple[dict[Path, tuple[str, str]], dict[Path, str]]:
    """Each file's URL and archived name, and the log notes of the saves `same_bytes` admits; or
    ValueError naming every file that cannot be archived.

    `same_bytes` holds archived-form names whose bytes may equal another upload's archived copy
    (an upload posted again unchanged at a new address). Nothing is moved here; `import_hi`
    moves the files only when this returns."""
    problems: list[str] = []
    notes: dict[Path, str] = {}
    admitted = set(same_bytes)
    used: set[str] = set()
    plan: dict[Path, tuple[str, str]] = {}
    uploads: list[Upload] = []
    sites: dict[str, Path] = {}
    for p in [p for p in files if is_listing_save(p)]:
        data = p.read_bytes()
        try:
            site = listing_site(data)
            listed = summaries(data, site)
        except (ValueError, RuntimeError) as e:
            problems.append(f"{p.name}: {e}")
            continue
        if site in sites:
            problems.append(f"{p.name}: a second {site} media listing, beside {sites[site].name}; keep one")
            continue
        sites[site] = p
        uploads += listed
        plan[p] = (LISTINGS[site], f"media-{site}.json")
    absent = [site for site in LISTINGS if site not in sites]
    if absent:
        problems.append("every import needs both media listings, saved in the same sitting as the summaries beside them; "
                        "not in the drop folder: " + ", ".join(f"{site} ({LISTINGS[site]})" for site in absent))
    pages = [p for p in files if is_landing_save(p)]
    if len(pages) != 1:
        problems.append(f"{len(pages)} saved pages{' (' + ', '.join(p.name for p in pages) + ')' if pages else ''}; "
                        f"every import needs the SNAP page, {LANDING_URL}, saved once")
    for p in pages[:1] if len(pages) == 1 else []:
        try:
            linked = landing_summaries(p.read_bytes().decode("utf-8", errors="replace"))
        except RuntimeError as e:
            problems.append(f"{p.name}: {e}")
            continue
        if not linked:
            problems.append(f"{p.name}: links no summary; not the SNAP page ({LANDING_URL}), or a challenge page saved in its place")
            continue
        unlisted = linked - {u.url for u in uploads}
        if unlisted and not absent:
            problems.append(f"{p.name}: the SNAP page links summaries the media listings do not name: {sorted(unlisted)}")
            continue
        plan[p] = (LANDING_URL, LANDING_FILENAME)
    if uploads and not any(u.sfy == SFY_FIRST for u in uploads) and not absent:
        problems.append(f"the media listings name no SFY {SFY_FIRST} summary; the listings changed")
    by_archived = {u.filename: u for u in uploads}
    by_saved: dict[str, list[Upload]] = {}
    for u in uploads:
        by_saved.setdefault(filename_from_url(u.url), []).append(u)
    history = read_log(raw_dir / "fetch_log.jsonl")
    urls_of: dict[str, set[str]] = {}  # sha256 -> every URL an archived copy with those bytes is logged against
    for rec in history:
        if rec.source_id == SOURCE_ID and rec.path:
            urls_of.setdefault(rec.sha256, set()).add(rec.url)
    saves: list[tuple[Path, Upload, str]] = []  # each summary save, its upload and its digest
    for p in files:
        if is_listing_save(p) or is_landing_save(p):
            continue
        if absent:
            continue  # named above: a summary is read only against both listings
        u = by_archived.get(p.name)
        if u is None:
            named = by_saved.get(p.name, [])
            if len(named) > 1:
                # The bytes cannot say which upload a browser saved them from, so the person names it.
                problems.append(f"{p.name}: the listings name {len(named)} uploads of that name; save it under the archived name "
                                f"of the one it is: {', '.join(n.filename for n in named)}")
                continue
            if not named:
                problems.append(f"{p.name}: not the name of a summary the media listings name from SFY {SFY_FIRST} "
                                "(a second download renamed by the browser, or a file from elsewhere)")
                continue
            u = named[0]
        if u.url in NOT_SUMMARIES:
            problems.append(f"{p.name}: {u.url} is not a summary ({NOT_SUMMARIES[u.url]})")
            continue
        data = p.read_bytes()
        try:
            SUMMARY_FILE(data)
        except RefusedBytes as e:
            problems.append(f"{p.name}: {e} (a challenge page saves as HTML under the summary's name)")
            continue
        saves.append((p, u, sha256_of(data)))
    for p, u, digest in saves:
        archived = urls_of.get(digest, set())
        # Another save in this drop with these bytes for another upload counts as that upload's copy,
        # unless --same-bytes admits it, in which case it is the one that carries the note.
        peers = {v.filename for q, v, d in saves if d == digest and v.url != u.url}
        alongside = {v.url for q, v, d in saves if d == digest and v.url != u.url and v.filename not in admitted}
        elsewhere = (archived | alongside) - {u.url}
        if u.filename in admitted and peers and not elsewhere:
            # Every save with these bytes is named, so none is left as the plain copy.
            used.add(u.filename)
            problems.append(f"{p.name}: --same-bytes names every save with these bytes "
                            f"({', '.join(sorted(peers | {u.filename}))}); name all but one, which is filed as the plain copy")
            continue
        if elsewhere and u.url not in archived:
            if u.filename not in admitted:
                problems.append(f"{p.name}: its bytes are the archived copy of {', '.join(sorted(elsewhere))}, not of {u.url}, so it "
                                f"may have been saved from another upload's link; download it again from {u.url} itself, and if "
                                f"the bytes are the same, the upload was posted again unchanged: import it with "
                                f"--same-bytes {u.filename}")
                continue
            used.add(u.filename)
            notes[p] = f"bytes equal the archived copy at {', '.join(sorted(elsewhere))}"
        twin = next((q for q, (url, _) in plan.items() if url == u.url), None)
        if twin is not None:
            problems.append(f"{p.name}: the same upload as {twin.name}, {u.filename}; keep one")
            continue
        plan[p] = (u.url, u.filename)
    if not absent:
        problems += [f"--same-bytes {name}: no save in the drop folder is that upload with another upload's bytes; drop the option"
                     for name in sorted(admitted - used)]
    problems += same_day_collisions(plan, raw_dir / SOURCE_ID / fetch_date.isoformat())
    if problems:
        raise ValueError("; ".join(problems))
    return plan, notes


def check_import(data: bytes) -> None:
    """A summary's bytes, a media listing, or a page that links a summary."""
    if data.lstrip()[:1] == b"[":
        _require_listing(data)
        return
    try:
        SUMMARY_FILE(data)
        return
    except RefusedBytes:
        pass
    if not landing_summaries(data.decode("utf-8", errors="replace")):
        raise ValueError("neither a summary, a media listing nor the SNAP page")


def import_hi(
    *,
    import_dir: Path | None = None,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    log: Callable[[str], None] = lambda msg: None,
    same_bytes: Iterable[str] = (),
) -> list[FetchRecord]:
    """Archive the saved listings, landing page and summaries in the drop folder; refuse all of them if any one cannot be archived.

    The listings go first, so a fault partway never leaves a summary archived
    without the listing that dates it."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    files = pending_files(SOURCE_ID, import_dir)
    if not files:
        return []
    plan, notes = plan_import(files, raw_dir=raw_dir, fetch_date=fetch_date, same_bytes=same_bytes)
    return import_planned(
        SOURCE_ID, plan, check=check_import, import_dir=import_dir, raw_dir=raw_dir, fetch_date=fetch_date, log=log,
        order=lambda p: (not is_listing_save(p), not is_landing_save(p), p.name), notes=notes,
    )


def unarchived_message(raw_dir: Path = RAW_DIR) -> str:
    """The summaries the newest archived listings name from SFY_FIRST that are not yet archived in their listed form."""
    history = read_log(raw_dir / "fetch_log.jsonl")
    repo_root = raw_dir.parents[1]
    uploads: list[Upload] = []
    for site, url in LISTINGS.items():
        rec = latest_archived(history, SOURCE_ID, url)
        if rec is None:
            return f"{SOURCE_ID}: no {site} media listing archived"
        uploads += summaries((repo_root / rec.path).read_bytes(), site)
    uploads = [u for u in uploads if u.url not in NOT_SUMMARIES]
    known = archived_modified(history, repo_root)
    left = [u for u in uploads if unarchived(u, history, repo_root, known)]
    if not left:
        return f"{SOURCE_ID}: every summary the newest media listings name from SFY {SFY_FIRST} is archived in its listed form ({len(uploads)})"
    return (f"{SOURCE_ID}: {len(left)} of the {len(uploads)} summaries the newest media listings name from SFY {SFY_FIRST} "
            f"{'is' if len(left) == 1 else 'are'} not yet archived in {'its' if len(left) == 1 else 'their'} listed form: "
            + ", ".join(f"{u.filename} (modified {u.modified_gmt} UTC, {u.url})" for u in left))
