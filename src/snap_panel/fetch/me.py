"""Maine: OFI's monthly "Geographic Distribution Of Programs and Benefits" PDFs, archived by hand import.

maine.gov answers a non-browser request with 403 (CloudFront, rechecked
2026-12-04; docs/sources/me.md, section 6), so a person saves the files in a
browser into data/import/me/ and `snap-panel import me` archives them. There
is no parser yet: the reports are archived because the agency has replaced
files before and the Wayback Machine holds only some of them (decided
2026-12-08). Nothing here touches the network.

A report's file name does not say its month. The names are typed by hand
(`SepGEOReport2026.pdf`, `Feb Geographic Report 2024.2.pdf`,
`Feburary 2026 Geographic Distribution Report.pdf`), and three of the 45 on
the index of 2026-10-09 carry no year at all: `January (PDF) 1.pdf` (January
2023), `March Geographic Distribution.pdf` (March 2023) and `Aug GEO Report.pdf`
(August 2023). The month is the row of the index's "Geographic Distribution
of Programs and Benefits" table that links the file: its Year cell and the
month word of the link text in its Month cell. So the import reads the index
page, and the page has to be saved too.

Two shapes of name are accepted, and nothing else:

- A name ending `.html` or `.htm` is the Data & Reports page (INDEX_URL),
  whatever the browser called it. Its content must be that page: its
  canonical link is INDEX_URL and its table has the columns Year, Month and
  Overflow A, one row a month. Archived as INDEX_FILENAME.
- Any other name must be exactly the last segment, percent-decoded, of a
  Month-column link on that table, as a browser names a saved PDF
  (`MayGEORevisedReport2026%20%28002%29.pdf` is saved as
  `MayGEORevisedReport2026 (002).pdf`), on the page saved in the same import
  or on any copy of it already archived. It is logged against that link
  under FILES_BASE and must be a PDF. The 45 names, January 2023 to
  September 2026, are those on the Wayback Machine's copy of the index of
  2026-10-09 (the test fixture); the 33 reports the Wayback Machine holds,
  January 2023 to September 2025, are captured at those same addresses (its
  CDX listing, read 2026-12-08). That a browser saves each under the
  decoded name is how browsers name a download without a Content-Disposition
  name; the headers maine.gov sends with the files were not seen, since it
  refused scripted requests when this was written.

The Overflow A companions (no SNAP figures) and a browser's renamed second
download (`... (1).pdf`) are refused by name, and so is everything else.
Every file is checked before any is moved.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import unquote, urljoin, urlsplit

from snap_panel.fetch.archive import FetchRecord, read_log, sha256_of
from snap_panel.fetch.importer import import_folder, pending_files
from snap_panel.paths import RAW_DIR

SOURCE_ID = "me"
INDEX_URL = "https://www.maine.gov/dhhs/ofi/about-us/data-reports"
INDEX_FILENAME = "data-reports.html"
FILES_BASE = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/"
TABLE_HEADING = "Geographic Distribution of Programs and Benefits"
TABLE_HEADER = ["Year", "Month", "Overflow A"]
FIRST_MONTH = "2023-01"  # the first month on the index; earlier ones are on its archive page
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_YEAR = re.compile(r"\d{4}")


@dataclass(frozen=True)
class Report:
    month: str  # YYYY-MM
    url: str
    name: str  # the URL's last segment, percent-decoded: the name a browser saves it under


@dataclass(frozen=True)
class Index:
    reports: dict[str, Report]  # by name
    overflow: dict[str, str]  # Overflow A companion name -> its row's month


def _text(s: str) -> str:
    return " ".join(s.split())


class _Page(HTMLParser):
    """The page's canonical link and the rows of the first table after the heading TABLE_HEADING.

    Each row is a list of cells, and each cell its text and its links (href, text)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.canonical: str | None = None
        self.rows: list[list[tuple[str, list[tuple[str, str]]]]] | None = None
        self._h2: list[str] | None = None
        self._want = False
        self._depth = 0
        self._cell: tuple[list[str], list[tuple[str, str]]] | None = None
        self._link: tuple[str, list[str]] | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and (a.get("rel") or "").lower() == "canonical":
            self.canonical = a.get("href")
        elif tag == "h2":
            self._h2 = []
        elif tag == "table":
            if self._depth:
                raise ValueError(f"a table inside the {TABLE_HEADING} table")
            if self._want:
                self._want, self._depth, self.rows = False, 1, []
        elif self._depth and tag == "tr":
            self.rows.append([])
        elif self._depth and tag in ("td", "th"):
            if not self.rows:
                raise ValueError(f"a cell outside a row in the {TABLE_HEADING} table")
            self._cell = ([], [])
        elif self._cell is not None and tag == "a":
            self._link = (a.get("href") or "", [])

    def handle_endtag(self, tag):
        if tag == "h2" and self._h2 is not None:
            if _text("".join(self._h2)) == TABLE_HEADING and self.rows is None:
                self._want = True
            self._h2 = None
        elif tag == "table" and self._depth:
            self._depth -= 1
        elif tag == "a" and self._link is not None and self._cell is not None:
            self._cell[1].append((self._link[0], _text("".join(self._link[1]))))
            self._link = None
        elif tag in ("td", "th") and self._cell is not None:
            self.rows[-1].append((_text("".join(self._cell[0])), self._cell[1]))
            self._cell = None

    def handle_data(self, data):
        if self._h2 is not None:
            self._h2.append(data)
        if self._cell is not None:
            self._cell[0].append(data)
        if self._link is not None:
            self._link[1].append(data)


def _file(href: str, where: str) -> tuple[str, str]:
    """The absolute URL of a link on the index and the name a browser saves it under."""
    url = urljoin(INDEX_URL, href)
    parts = urlsplit(url)
    name = unquote(url[len(FILES_BASE):]) if url.startswith(FILES_BASE) else ""
    if not name or "/" in name or parts.query or parts.fragment or not name.lower().endswith(".pdf"):
        raise ValueError(f"{where} links {href!r}, not a PDF under {FILES_BASE}")
    return url, name


def read_index(html: str) -> Index:
    """Every report the Data & Reports page links, by name, with the month its row gives; ValueError if the page is not that page or its table changed."""
    page = _Page()
    page.feed(html)
    page.close()
    if page.canonical != INDEX_URL:
        raise ValueError(f"not the Data & Reports page: its canonical link is {page.canonical!r}, not {INDEX_URL} (a blocked request, the archive page or a web archive's copy)")
    if not page.rows:
        raise ValueError(f"no {TABLE_HEADING} table")
    header = [text for text, _ in page.rows[0]]
    if header != TABLE_HEADER:
        raise ValueError(f"{TABLE_HEADING} table header {header}, expected {TABLE_HEADER}")
    reports: dict[str, Report] = {}
    overflow: dict[str, str] = {}
    months: dict[str, str] = {}
    for n, row in enumerate(page.rows[1:], start=2):
        where = f"{TABLE_HEADING} table row {n}"
        if len(row) != 3:
            raise ValueError(f"{where} has {len(row)} cells, expected 3")
        (year, _), (_, links), (_, extra) = row
        if not _YEAR.fullmatch(year):
            raise ValueError(f"{where}: Year cell {year!r}")
        if len(links) != 1 or len(extra) > 1:
            raise ValueError(f"{where}: {len(links)} links in the Month cell and {len(extra)} in the Overflow A cell, expected 1 and at most 1")
        href, label = links[0]
        word = label.split(" ", 1)[0]
        if word not in MONTHS:
            raise ValueError(f"{where}: link text {label!r} does not start with a month")
        if any(y != year for y in _YEAR.findall(label)):
            raise ValueError(f"{where}: link text {label!r} names a year other than the row's {year}")
        month = f"{year}-{MONTHS.index(word) + 1:02d}"
        url, name = _file(href, where)
        if month in months:
            raise ValueError(f"{where}: {month} is linked twice, {months[month]} and {name}")
        if name in reports or name in overflow:
            raise ValueError(f"{where}: {name} is linked twice")
        months[month] = name
        reports[name] = Report(month=month, url=url, name=name)
        if extra:
            overflow[_file(extra[0][0], where)[1]] = month
    return Index(reports=reports, overflow=overflow)


def known_reports(pages: Iterable[str]) -> Index:
    """The reports every given copy of the index links; a name two copies give different months or addresses raises."""
    reports: dict[str, Report] = {}
    overflow: dict[str, str] = {}
    for html in pages:
        index = read_index(html)
        for name, rep in index.reports.items():
            if reports.setdefault(name, rep) != rep:
                raise ValueError(f"{name}: one copy of the index links it as {reports[name].month} at {reports[name].url}, another as {rep.month} at {rep.url}")
        overflow.update(index.overflow)
    return Index(reports=reports, overflow=overflow)


def is_index_save(path: Path) -> bool:
    return path.suffix.lower() in (".html", ".htm")


def check_import(data: bytes) -> None:
    """A PDF, or the Data & Reports page linking at least one report."""
    if data.startswith(b"%PDF"):
        return
    if not read_index(data.decode("utf-8", errors="replace")).reports:
        raise ValueError(f"the {TABLE_HEADING} table links no report")


def archived_index_pages(raw_dir: Path = RAW_DIR) -> list[str]:
    """The text of every distinct archived copy of the index, oldest first."""
    repo_root = raw_dir.parents[1]
    paths = dict.fromkeys(r.path for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.url == INDEX_URL and r.path)
    return [(repo_root / p).read_text(encoding="utf-8", errors="replace") for p in paths]


def plan_import(files: list[Path], *, raw_dir: Path = RAW_DIR, fetch_date: dt.date) -> dict[Path, tuple[str, str]]:
    """Each file's URL and archived name, or ValueError naming every file that cannot be archived.

    Nothing is moved here; `import_me` moves the files only when this returns."""
    problems: list[str] = []
    pages = [p for p in files if is_index_save(p)]
    if len(pages) > 1:
        problems.append(f"{len(pages)} saved pages ({', '.join(p.name for p in pages)}); keep one")
    plan: dict[Path, tuple[str, str]] = {}
    drop_pages: list[str] = []
    for p in pages[:1]:
        html = p.read_bytes().decode("utf-8", errors="replace")
        try:
            if not read_index(html).reports:
                raise ValueError(f"the {TABLE_HEADING} table links no report")
        except ValueError as e:
            problems.append(f"{p.name}: {e}")
            continue
        drop_pages.append(html)
        plan[p] = (INDEX_URL, INDEX_FILENAME)
    archived = archived_index_pages(raw_dir)
    known = known_reports(archived + drop_pages)
    for p in files:
        if is_index_save(p):
            continue
        rep = known.reports.get(p.name)
        if rep is None:
            if p.name in known.overflow:
                problems.append(f"{p.name}: the Overflow A companion of {known.overflow[p.name]}, which holds no SNAP figures; it is not archived")
            elif not archived and not drop_pages:
                problems.append(f"{p.name}: no index page is archived or in the drop folder to say what it is; save the Data & Reports page there too")
            else:
                problems.append(f"{p.name}: not the name of a report the index page links (a second download renamed by the browser, or a file from elsewhere)")
            continue
        if not p.read_bytes().startswith(b"%PDF"):
            problems.append(f"{p.name}: not a PDF (a blocked request saves an HTML page under the report's name)")
            continue
        plan[p] = (rep.url, rep.name)
    folder = raw_dir / SOURCE_ID / fetch_date.isoformat()
    for p, (_, filename) in plan.items():
        dest = folder / filename
        if dest.exists() and sha256_of(dest.read_bytes()) != sha256_of(p.read_bytes()):
            problems.append(f"{p.name}: {dest.name} was archived today with other bytes; import it tomorrow")
    if problems:
        raise ValueError("; ".join(problems))
    return plan


def import_me(
    *,
    import_dir: Path | None = None,
    raw_dir: Path = RAW_DIR,
    fetch_date: dt.date | None = None,
    log: Callable[[str], None] = lambda msg: None,
) -> list[FetchRecord]:
    """Archive the saved index page and reports in the drop folder; refuse all of them if any one cannot be archived."""
    fetch_date = fetch_date or dt.datetime.now(dt.timezone.utc).date()
    plan = plan_import(pending_files(SOURCE_ID, import_dir), raw_dir=raw_dir, fetch_date=fetch_date)

    def planned(path: Path) -> tuple[str, str]:
        if path not in plan:
            raise ValueError("arrived in the drop folder during the import; run it again")
        return plan[path]

    return import_folder(
        SOURCE_ID, url_for=lambda p: planned(p)[0], filename_for=lambda p, d: planned(p)[1], check=check_import,
        import_dir=import_dir, raw_dir=raw_dir, fetch_date=fetch_date, log=log,
    )


def _month_range(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def missing_months(raw_dir: Path = RAW_DIR) -> tuple[list[str], list[str]]:
    """(the months checked, those with no archived report).

    The months run from FIRST_MONTH to the newest month either archived or
    linked by an archived copy of the index, so a month the index lists and
    nobody saved counts as missing. A report's month is the one the archived
    index gives its address."""
    known = known_reports(archived_index_pages(raw_dir))
    month_of = {rep.url: rep.month for rep in known.reports.values()}
    have = {month_of[r.url] for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.url in month_of}
    listed = {rep.month for rep in known.reports.values()}
    if not have | listed:
        return [], []
    months = _month_range(FIRST_MONTH, max(have | listed))
    return months, [m for m in months if m not in have]


def missing_message(raw_dir: Path = RAW_DIR) -> str:
    months, missing = missing_months(raw_dir)
    if not months:
        return f"{SOURCE_ID}: no report archived and no index page to list them"
    if not missing:
        return f"{SOURCE_ID}: every month from {months[0]} to {months[-1]} has an archived report ({len(months)})"
    return f"{SOURCE_ID}: {len(missing)} of the {len(months)} months from {months[0]} to {months[-1]} have no archived report: {', '.join(missing)}"
