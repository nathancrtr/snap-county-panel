"""Michigan: MDHHS Green Book (DHS-Pub-67), one PDF a month, archived by hand import.

michigan.gov's policies forbid automated access, and its Akamai front refuses
the project's agent, so the scripted fetch it had until 2026-12-11 went
through the archiver's browser-agent fallback. Since then a person saves the
files in a browser into data/import/mi/ and `snap-panel import mi` archives
them (decided 2026-12-11). Nothing here touches the network.

The Green Book index page holds no file links. Its list is a Sitecore SXA
search component that loads results by script, from a search JSON whose
query's `s`, `v` and `itemid` GUIDs are in the page's `search-results`
component (its `data-properties` attribute). The JSON gives each Green Book
its month (the link text, "Green Book - DHS-Pub-67 July 2025") and its
address, with a `?rev=` hash that changes when the file is re-uploaded.

A browser saves a Green Book under the last segment of its address, without
the `?rev=` (`2025_07_GreenBook.pdf`), so the name alone says neither which
upload it is nor, in general, which month. The search JSON says both, so it
is saved too, in the same drop as the Green Books. Three kinds of file are
accepted, and nothing else:

- A name ending `.html` or `.htm` is the index page (INDEX_URL), optional:
  it is needed only when no copy is archived or the site has rebuilt the
  search component. Archived as `index.html`.
- A name ending `.json` is the search JSON, required in every import. It
  must hold every result (`Count` equal to the results it returns) and list
  every month from FIRST_MONTH to its newest without a gap. It is logged
  against `search_url` of the index page in the drop, or else of the newest
  archived one: the address `import mi` names for the person to open.
  Archived as `search.json`.
- Any other name must be the saved name of exactly one Green Book that JSON
  lists from FIRST_MONTH on, and a PDF. It is logged against the address the
  JSON gives it, `?rev=` and all, the address the scripted fetch logged, so
  a Green Book saved again unchanged is not stored again. Its bytes must be
  no archived copy of another address for the same month (a copy saved
  before a re-upload, filed under the new `?rev=`), unless `--same-bytes
  <YYYY-MM>` says the new rev is the same file, which the log line's `note`
  then records; and when its address is archived, they must be that copy's.
  Archived as
  `<YYYY-MM>_<saved name>`, the month from the JSON's link text; the parser
  checks it against the month printed on Table 24.

A second download renamed by the browser (`2025_07_GreenBook (1).pdf`) and a
Green Book listed before FIRST_MONTH are refused by name. Every file is
checked before any is moved.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import quote, urljoin

from snap_panel.fetch.archive import FetchRecord, filename_from_url, read_log, sha256_of
from snap_panel.fetch.importer import import_planned, pending_files, same_day_collisions
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.paths import RAW_DIR

SOURCE_ID = "mi"
INDEX_URL = "https://www.michigan.gov/mdhhs/inside-mdhhs/reports-stats/green-book"
FIRST_MONTH = "2023-01"
PAGE_SIZE = 500  # 260 results on 2026-10-13, 262 on 2026-12-03

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

_PROPERTIES = re.compile(r"""data-properties=(?:"([^"]*)"|'([^']*)')""")
_LINK = re.compile(r'<a\s[^>]*class="content-title-link"[^>]*href="([^"]+)"[^>]*>\s*(.*?)\s*</a>', re.S)
_ANY_MONTH = re.compile(r"(" + "|".join(MONTHS) + r")[ -](\d{4})\s*$", re.I)
_TITLE = re.compile(r"^Green Book - DHS-Pub-67 (" + "|".join(MONTHS) + r") (\d{4})$")


def search_properties(page_html: str) -> dict:
    """The search-results component's properties: endpoint, s, v, itemid, defaultSortOrder.

    Several components carry data-properties (the search box has an itemid but
    empty s and v); the results list is the one with all three GUIDs and
    autoFireSearch."""
    found = []
    for dq, sq in _PROPERTIES.findall(page_html):
        try:
            props = json.loads(html.unescape(dq or sq))
        except json.JSONDecodeError:
            continue
        if isinstance(props, dict) and props.get("autoFireSearch") and all(props.get(k) for k in ("endpoint", "s", "v", "itemid")):
            found.append(props)
    if len(found) != 1:
        raise RuntimeError(f"MI index has {len(found)} search-results components with s, v and itemid; expected one")
    return found[0]


def search_url(props: dict, base_url: str = INDEX_URL, page_size: int = PAGE_SIZE) -> str:
    order = props.get("defaultSortOrder") or "Created Date sort,Descending"
    return (
        f"{urljoin(base_url, props['endpoint'])}?s={props['s']}&itemid={props['itemid']}&v={props['v']}"
        f"&p={page_size}&o={quote(order, safe=',')}"
    )


def check_search_json(data: bytes) -> None:
    """The bytes are the search JSON and hold every result."""
    try:
        doc = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise RefusedBytes(f"expected the SXA search JSON, got {data[:40]!r}") from e
    if not isinstance(doc, dict) or "Results" not in doc or "Count" not in doc:
        raise RefusedBytes(f"search JSON has no Results/Count: keys {sorted(doc) if isinstance(doc, dict) else type(doc)}")
    if doc["Count"] != len(doc["Results"]):
        raise RefusedBytes(f"search JSON reports {doc['Count']} results but returns {len(doc['Results'])}; its page size `p` is too small")


def discover_reports(search_json: str, base_url: str = INDEX_URL, first_month: str = FIRST_MONTH) -> dict[str, str]:
    """Map YYYY-MM -> absolute PDF URL for every Green Book from first_month on.

    A result is in the window when its link text, or failing that its Path,
    ends in a month and year >= first_month. Inside the window a result must
    have exactly one PDF link titled "Green Book - DHS-Pub-67 <Month> <YYYY>",
    no month may appear twice, and no month may be missing between
    first_month and the latest listed."""
    found: dict[str, str] = {}
    for r in json.loads(search_json)["Results"]:
        links = _LINK.findall(r.get("Html") or "")
        label = links[0][1] if len(links) == 1 else (r.get("Path") or "").rsplit("/", 1)[-1]
        m = _ANY_MONTH.search(label)
        if not m:
            continue
        month = f"{m.group(2)}-{MONTHS.index(m.group(1).capitalize()) + 1:02d}"
        if month < first_month:
            continue
        if len(links) != 1:
            raise RuntimeError(f"MI search result {r.get('Path')!r} has {len(links)} links; expected one PDF")
        href, title = links[0][0], html.unescape(links[0][1])
        t = _TITLE.match(title)
        if not t:
            raise RuntimeError(f"MI search result title is not 'Green Book - DHS-Pub-67 <Month> <YYYY>': {title!r}")
        url = urljoin(base_url, html.unescape(href))
        if not filename_from_url(url).lower().endswith(".pdf"):
            raise RuntimeError(f"MI {month} links to {url}, not a PDF")
        if found.setdefault(month, url) != url:
            raise RuntimeError(f"MI search lists {month} twice: {found[month]} and {url}")
    if found:
        y, mo = map(int, first_month.split("-"))
        expected = []
        while f"{y:04d}-{mo:02d}" <= max(found):
            expected.append(f"{y:04d}-{mo:02d}")
            y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
        missing = [m for m in expected if m not in found]
        if missing:
            raise RuntimeError(f"MI search lists no Green Book for {missing}")
    return dict(sorted(found.items()))


def archive_filename(month: str, url: str) -> str:
    return f"{month}_{filename_from_url(url)}"


def is_index_save(path: Path) -> bool:
    return path.suffix.lower() in (".html", ".htm")


def is_search_save(path: Path) -> bool:
    return path.suffix.lower() == ".json"


def _archived(raw_dir: Path, url_test: Callable[[str], bool]) -> Path | None:
    """The newest archived copy of a URL the test accepts, or None."""
    recs = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and url_test(r.url)]
    if not recs:
        return None
    path = raw_dir.parents[1] / recs[-1].path
    if not path.is_file():
        raise ValueError(f"the fetch log names {recs[-1].path}, which is not on disk; fill data/raw with `git submodule update --init`")
    return path


def archived_search_url(raw_dir: Path = RAW_DIR) -> str | None:
    """The search JSON's address from the newest archived index page, or None when none is archived."""
    index = _archived(raw_dir, lambda u: u == INDEX_URL)
    return search_url(search_properties(index.read_text(encoding="utf-8", errors="replace"))) if index else None


def plan_import(files: list[Path], *, raw_dir: Path = RAW_DIR, fetch_date: dt.date,
                same_bytes: Iterable[str] = ()) -> tuple[dict[Path, tuple[str, str]], dict[Path, str]]:
    """Each file's URL and archived name, and the log notes of the saves `same_bytes` admits; or
    ValueError naming every file that cannot be archived.

    `same_bytes` holds months (YYYY-MM) whose Green Book may equal an archived copy at another
    address (MDHHS gave an unchanged file a new `?rev=`). Nothing is moved here; `import_mi`
    moves the files only when this returns."""
    problems: list[str] = []
    notes: dict[Path, str] = {}
    admitted = set(same_bytes)
    used: set[str] = set()
    plan: dict[Path, tuple[str, str]] = {}
    pages = [p for p in files if is_index_save(p)]
    searches = [p for p in files if is_search_save(p)]
    if len(pages) > 1:
        problems.append(f"{len(pages)} saved pages ({', '.join(p.name for p in pages)}); keep one")
    if len(searches) != 1:
        problems.append(f"{len(searches)} saved search listings{' (' + ', '.join(p.name for p in searches) + ')' if searches else ''}; "
                        "every import needs exactly one, saved beside the Green Books from the address `import mi` names")
    url = None
    for p in pages[:1]:
        try:
            url = search_url(search_properties(p.read_bytes().decode("utf-8", errors="replace")))
        except RuntimeError as e:
            problems.append(f"{p.name}: not the Green Book index page: {e}")
            continue
        plan[p] = (INDEX_URL, "index.html")
    if url is None and not pages:
        url = archived_search_url(raw_dir)
        if url is None:
            problems.append("no index page is archived or in the drop folder to give the search listing its address; save the Green Book page there too")
    reports: dict[str, tuple[str, str]] = {}  # saved name -> (month, address)
    for p in searches[:1] if len(searches) == 1 else []:
        data = p.read_bytes()
        try:
            check_search_json(data)
            listed = discover_reports(data.decode("utf-8"), first_month=FIRST_MONTH)
        except (RuntimeError, UnicodeDecodeError) as e:
            problems.append(f"{p.name}: {e}")
            continue
        if not listed:
            problems.append(f"{p.name}: lists no Green Book from {FIRST_MONTH}")
            continue
        for month, address in listed.items():
            name = filename_from_url(address)
            if name in reports:
                problems.append(f"{p.name}: {reports[name][0]} and {month} are both saved as {name}")
            reports[name] = (month, address)
        if url is not None:
            plan[p] = (url, "search.json")
    copies: dict[str, list[tuple[str, str]]] = {}  # month -> (url, sha256) of every archived Green Book of that month
    for rec in read_log(raw_dir / "fetch_log.jsonl"):
        if rec.source_id == SOURCE_ID and rec.path and rec.path.endswith(".pdf"):
            copies.setdefault(Path(rec.path).name[:7], []).append((rec.url, rec.sha256))
    for p in files:
        if is_index_save(p) or is_search_save(p):
            continue
        if p.name not in reports:
            if len(searches) == 1 and reports:
                problems.append(f"{p.name}: not the saved name of a Green Book the search listing names from {FIRST_MONTH} "
                                "(a second download renamed by the browser, or a file from elsewhere)")
            continue
        data = p.read_bytes()
        if not data.startswith(b"%PDF"):
            problems.append(f"{p.name}: not a PDF (a blocked request saves an HTML page under the Green Book's name)")
            continue
        month, address = reports[p.name]
        digest = sha256_of(data)
        # A save is a copy of the upload the listing names only if its bytes are not another upload's.
        same_month = copies.get(month, [])
        stale = sorted({url for url, sha in same_month if sha == digest and url != address})
        if stale:
            if month not in admitted:
                problems.append(f"{p.name}: its bytes are the archived copy of {month} at {', '.join(stale)}, an earlier upload, and "
                                f"the listing now gives {address}; download it again from that link, and if the bytes are the same, "
                                f"the new rev is the same file: import it with --same-bytes {month}")
                continue
            used.add(month)
            notes[p] = f"bytes equal the archived copy at {', '.join(stale)}"
        held = {sha for url, sha in same_month if url == address}
        if held and digest not in held:
            problems.append(f"{p.name}: {address} is archived with other bytes; a `?rev=` names one upload, so this file "
                            "was saved from another")
            continue
        plan[p] = (address, archive_filename(month, address))
    if reports:
        problems += [f"--same-bytes {month}: no save in the drop folder is that month's Green Book with an earlier upload's bytes; "
                     "drop the option" for month in sorted(admitted - used)]
    problems += same_day_collisions(plan, raw_dir / SOURCE_ID / fetch_date.isoformat())
    if problems:
        raise ValueError("; ".join(problems))
    return plan, notes


def check_import(data: bytes) -> None:
    """A PDF, the search JSON, or the index page with its search component."""
    if data.startswith(b"%PDF"):
        return
    if data.lstrip()[:1] == b"{":
        check_search_json(data)
        return
    search_properties(data.decode("utf-8", errors="replace"))


def import_mi(
    *,
    import_dir: Path | None = None,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    log: Callable[[str], None] = lambda msg: None,
    same_bytes: Iterable[str] = (),
) -> list[FetchRecord]:
    """Archive the saved index page, search JSON and Green Books in the drop folder; refuse all of them if any one cannot be archived.

    The index page goes first and the search JSON second, so a fault partway
    never leaves a Green Book archived without the listing that dates it."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    files = pending_files(SOURCE_ID, import_dir)
    if not files:
        return []
    plan, notes = plan_import(files, raw_dir=raw_dir, fetch_date=fetch_date, same_bytes=same_bytes)
    return import_planned(
        SOURCE_ID, plan, check=check_import, import_dir=import_dir, raw_dir=raw_dir, fetch_date=fetch_date, log=log,
        order=lambda p: (not is_index_save(p), not is_search_save(p), p.name), notes=notes,
    )


def missing_message(raw_dir: Path = RAW_DIR) -> str:
    """The Green Books the newest archived search listing names from FIRST_MONTH that are not archived at the address it gives them.

    A month re-uploaded under a new `?rev=` is named until the new upload is imported."""
    search = _archived(raw_dir, lambda u: "/sxa/search/results/" in u)
    if search is None:
        return f"{SOURCE_ID}: no search listing archived"
    listed = discover_reports(search.read_text(encoding="utf-8"), first_month=FIRST_MONTH)
    archived = {r.url for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".pdf")}
    missing = [m for m, address in listed.items() if address not in archived]
    span = f"{min(listed)} to {max(listed)}" if listed else "none"
    if not missing:
        return f"{SOURCE_ID}: every Green Book the newest search listing names from {span} is archived at its address ({len(listed)})"
    return (f"{SOURCE_ID}: {len(missing)} of the {len(listed)} Green Books the newest search listing names from {span} "
            f"{'is' if len(missing) == 1 else 'are'} not archived at the address it gives: "
            + ", ".join(f"{m} ({filename_from_url(listed[m])})" for m in missing))
