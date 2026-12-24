"""Maine: OFI's enrollment workbook, and the monthly "Geographic Distribution Of Programs and Benefits" PDFs it replaced, archived by hand import.

maine.gov refuses the project's agent: it answered a generic agent with 403
on 2026-12-04 and the project's agent with 403 on the index page and a
report on 2026-12-08 (docs/sources/me.md, section 6). So a person saves the
files in a browser into data/import/me/ and `snap-panel import me` archives
them; `parse/me.py` reads them. The agency has replaced files before and the
Wayback Machine holds only some of them (hand import decided 2026-12-08).
Nothing here touches the network.

In December 2026 OFI took the monthly reports off the Data & Reports page and put
one workbook in their place, WORKBOOK_NAME, which holds every month from June 2024
and is replaced at one address as months are added. Its page is INDEX_URL still,
now headed "Data Reporting", and what tells the two apart is the reports' table:
a page that has it is read for its reports, and one that does not must link the
workbook. A save of the workbook is accepted under its own name alone, once a
saved or archived copy of the page links it. The rest of this account is of the
reports, which are still read for the months before the workbook begins.

A report's file name does not say its month. The names are typed by hand
(`SepGEOReport2026.pdf`, `Feb Geographic Report 2024.2.pdf`,
`Feburary 2026 Geographic Distribution Report.pdf`), and three of the 45 on
the index of 2026-10-09 carry no year at all: `January (PDF) 1.pdf` (January
2023), `March Geographic Distribution.pdf` (March 2023) and `Aug GEO Report.pdf`
(August 2023). The month is the row of the index's "Geographic Distribution
of Programs and Benefits" table that links the file: its Year cell and the
month word of the link text in its Month cell. So the import reads the index
page, and the page has to be saved too.

Three shapes of name are accepted, and nothing else:

- A name ending `.html` or `.htm` is the Data & Reports page (INDEX_URL),
  whatever it was saved as. Its content must be that page: its canonical
  link is INDEX_URL and its table has the columns Year, Month and Overflow
  A, one row a month. Archived as INDEX_FILENAME, before any report.
- WORKBOOK_NAME is the enrollment workbook, and must be an xlsx.
- Any other name must be exactly the last segment, percent-decoded, of a
  Month-column link on that table (`MayGEORevisedReport2026%20%28002%29.pdf`
  is accepted as `MayGEORevisedReport2026 (002).pdf`), on the page saved in
  the same import or on any copy of it already archived. It is logged
  against that link, spelled as the first copy that links it spells it,
  and must be a PDF. Copies may spell one address differently (the Wayback
  Machine holds the January 2023 report under both `%28PDF%29` and
  `(PDF)`); they must agree on its month and its decoded address. The 45
  names, January 2023 to September 2026, are those on the page as archived
  on 2026-12-09 (the test fixture), the same 45 the Wayback Machine's copy
  of 2026-10-09 lists; the 33 reports the Wayback Machine holds, January
  2023 to September 2025, are captured at those same addresses (its CDX
  listing, read 2026-12-08). What name a browser offers when it saves one
  of these files was not observed.

The Overflow A companions (no SNAP figures) and a renamed second download
(`... (1).pdf`) are refused by name, and so is everything else. Every file is
checked before any is moved.
"""

from __future__ import annotations

import datetime as dt
import io
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import quote, unquote, urljoin, urlsplit

from snap_panel.fetch.archive import FetchRecord, read_log
from snap_panel.fetch.importer import PartialImport, import_planned, pending_files, same_day_collisions  # noqa: F401 (PartialImport: commands.me catches it from here)
from snap_panel.paths import RAW_DIR

SOURCE_ID = "me"
INDEX_URL = "https://www.maine.gov/dhhs/ofi/about-us/data-reports"
INDEX_FILENAME = "data-reports.html"
FILES_BASE = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/"
WORKBOOK_NAME = "OFI Monthly Enrollment Summary.xlsx"
WORKBOOK_URL = FILES_BASE + quote(WORKBOOK_NAME)
TABLE_HEADING = "Geographic Distribution of Programs and Benefits"
TABLE_HEADER = ["Year", "Month", "Overflow A"]
FIRST_MONTH = "2023-01"  # the first month on the index; earlier ones are on its archive page
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_YEAR = re.compile(r"\b(?:19|20)\d\d\b")  # a whole word, so "May (PDF, 1024 KB)" names no year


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
        self.hrefs: list[str] = []  # every link on the page
        self._h2: list[str] | None = None
        self._want = False
        self._depth = 0
        self._cell: tuple[list[str], list[tuple[str, str]]] | None = None
        self._link: tuple[str, list[str]] | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and (a.get("rel") or "").lower() == "canonical":
            self.canonical = a.get("href")
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag == "h2":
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


def _page(html: str) -> _Page:
    """The page read; ValueError if it is not the Data & Reports page."""
    page = _Page()
    page.feed(html)
    page.close()
    if page.canonical != INDEX_URL:
        raise ValueError(f"not the Data & Reports page: its canonical link is {page.canonical!r}, not {INDEX_URL} (a blocked request, the archive page or a web archive's copy)")
    return page


def links_workbook(html: str) -> bool:
    """Whether a page without the reports' table is the page that replaced it, linking the workbook at WORKBOOK_URL.

    False for a page with the table. ValueError for a page with neither, or not the Data & Reports page."""
    page = _page(html)
    if page.rows is not None:
        return False
    if unquote(WORKBOOK_URL) not in {unquote(urljoin(INDEX_URL, h)) for h in page.hrefs}:
        raise ValueError(f"no {TABLE_HEADING} table, and no link to {WORKBOOK_NAME}")
    return True


def read_index(html: str) -> Index:
    """Every report the Data & Reports page links, by name, with the month its row gives; ValueError if the page is not that page or its table changed."""
    page = _page(html)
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
    """The reports every given copy of the index links, each spelled as the first copy spells its address.

    Two copies may percent-encode one address differently; a name they give
    different months or different decoded addresses raises."""
    reports: dict[str, Report] = {}
    overflow: dict[str, str] = {}
    for html in pages:
        index = read_index(html)
        for name, rep in index.reports.items():
            first = reports.setdefault(name, rep)
            if (first.month, unquote(first.url)) != (rep.month, unquote(rep.url)):
                raise ValueError(f"{name}: one copy of the index links it as {first.month} at {first.url}, another as {rep.month} at {rep.url}")
        overflow.update(index.overflow)
    return Index(reports=reports, overflow=overflow)


def is_index_save(path: Path) -> bool:
    return path.suffix.lower() in (".html", ".htm")


def is_workbook(data: bytes) -> bool:
    """Whether the bytes are an xlsx."""
    if not zipfile.is_zipfile(io.BytesIO(data)):
        return False
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return "xl/workbook.xml" in z.namelist()


def check_import(data: bytes) -> None:
    """A PDF, an xlsx, or the Data & Reports page linking the workbook or at least one report."""
    if data.startswith(b"%PDF") or is_workbook(data):
        return
    html = data.decode("utf-8", errors="replace")
    if not links_workbook(html) and not read_index(html).reports:
        raise ValueError(f"the {TABLE_HEADING} table links no report")


def archived_pages(raw_dir: Path = RAW_DIR) -> list[str]:
    """The text of every distinct archived copy of the Data & Reports page, oldest first.

    The archiver stores a page again unless it repeats the newest copy, so the
    last copy here is the newest page."""
    repo_root = raw_dir.parents[1]
    paths = dict.fromkeys(r.path for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.url == INDEX_URL and r.path)
    missing = [p for p in paths if not (repo_root / p).is_file()]
    if missing:
        raise ValueError(f"the fetch log names archived index pages not on disk ({', '.join(missing)}); fill data/raw with `git submodule update --init`")
    return [(repo_root / p).read_text(encoding="utf-8", errors="replace") for p in paths]


def archived_index_pages(raw_dir: Path = RAW_DIR) -> list[str]:
    """Those of `archived_pages` that list the reports, which the page has not done since December 2026."""
    return [html for html in archived_pages(raw_dir) if not links_workbook(html)]


def workbook_records(raw_dir: Path = RAW_DIR) -> list[FetchRecord]:
    """The archived copies of the enrollment workbook, oldest first, one record for each file stored."""
    records = [r for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.stored and r.url == WORKBOOK_URL]
    return sorted(records, key=lambda r: r.fetch_date)


def plan_import(files: list[Path], *, raw_dir: Path = RAW_DIR, fetch_date: dt.date) -> dict[Path, tuple[str, str]]:
    """Each file's URL and archived name, or ValueError naming every file that cannot be archived.

    Nothing is moved here; `import_me` moves the files only when this returns."""
    problems: list[str] = []
    pages = [p for p in files if is_index_save(p)]
    if len(pages) > 1:
        problems.append(f"{len(pages)} saved pages ({', '.join(p.name for p in pages)}); keep one")
    plan: dict[Path, tuple[str, str]] = {}
    drop_pages: list[str] = []  # that list the reports
    workbook_linked = False
    for p in pages[:1]:
        html = p.read_bytes().decode("utf-8", errors="replace")
        try:
            workbook_linked = links_workbook(html)
            if not workbook_linked:
                if not read_index(html).reports:
                    raise ValueError(f"the {TABLE_HEADING} table links no report")
                drop_pages.append(html)
        except ValueError as e:
            problems.append(f"{p.name}: {e}")
            continue
        plan[p] = (INDEX_URL, INDEX_FILENAME)
    every = archived_pages(raw_dir)
    archived = [html for html in every if not links_workbook(html)]
    workbook_linked = workbook_linked or len(archived) < len(every)
    known = known_reports(archived + drop_pages)
    for p in files:
        if is_index_save(p):
            continue
        if p.name == WORKBOOK_NAME:
            if not workbook_linked:
                problems.append(f"{p.name}: no saved or archived copy of the Data & Reports page links it; save the page there too")
            elif not is_workbook(p.read_bytes()):
                problems.append(f"{p.name}: not an xlsx (a blocked request saves an HTML page under the file's name)")
            else:
                plan[p] = (WORKBOOK_URL, WORKBOOK_NAME)
            continue
        rep = known.reports.get(p.name)
        if rep is None:
            if p.name in known.overflow:
                problems.append(f"{p.name}: the Overflow A companion of {known.overflow[p.name]}, which holds no SNAP figures; it is not archived")
            elif not archived and not drop_pages and not workbook_linked:
                problems.append(f"{p.name}: no index page is archived or in the drop folder to say what it is; save the Data & Reports page there too")
            else:
                problems.append(f"{p.name}: not the name of a report the index page links, nor {WORKBOOK_NAME!r} (a second download renamed by the browser, or a file from elsewhere)")
            continue
        if not p.read_bytes().startswith(b"%PDF"):
            problems.append(f"{p.name}: not a PDF (a blocked request saves an HTML page under the report's name)")
            continue
        plan[p] = (rep.url, rep.name)
    problems += same_day_collisions(plan, raw_dir / SOURCE_ID / fetch_date.isoformat())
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
    # The index page goes first, so a fault partway never leaves a report archived without the page that dates it.
    return import_planned(
        SOURCE_ID, plan, check=check_import, import_dir=import_dir, raw_dir=raw_dir, fetch_date=fetch_date, log=log,
        order=lambda p: (not is_index_save(p), p.name),
    )


def _month_range(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def missing_months(raw_dir: Path = RAW_DIR) -> tuple[list[str], list[str], dict[str, str]]:
    """(the months checked, those with no archived report, and month -> name for the
    other months whose file on the newest archived index has no archived copy).

    The months run from FIRST_MONTH to the newest month an archived copy of
    the index links, so a month the index lists and nobody saved counts as
    missing. A report's month is the one the archived index gives its
    address. A month archived under one name and relinked under another (a
    replacement) is in the third part until the new file is imported."""
    pages = archived_index_pages(raw_dir)
    known = known_reports(pages)
    month_of = {unquote(rep.url): rep.month for rep in known.reports.values()}
    archived = {unquote(r.url) for r in read_log(raw_dir / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path}
    have = {month_of[u] for u in archived if u in month_of}
    listed = {rep.month for rep in known.reports.values()}
    if not listed:
        return [], [], {}
    months = _month_range(FIRST_MONTH, max(listed))
    newest = read_index(pages[-1]).reports.values()
    replaced = {rep.month: rep.name for rep in sorted(newest, key=lambda r: r.month) if rep.month in have and unquote(rep.url) not in archived}
    return months, [m for m in months if m not in have], replaced


def reports_by_month(raw_dir: Path = RAW_DIR) -> dict[str, FetchRecord]:
    """month -> the archived report the panel reads for it, in month order.

    A replaced report comes under a new name, so one month can have several addresses. The
    one the newest archived index links is read, the newest copy of it, and where that file is
    not archived yet (`missing_months` names it), the newest copy archived for the month. A
    month with no report between FIRST_MONTH and the last raises: the index has listed every
    month, so a gap is a file nobody saved."""
    pages = archived_index_pages(raw_dir)
    month_of = {unquote(rep.url): rep.month for rep in known_reports(pages).reports.values()}
    current = {unquote(rep.url) for rep in read_index(pages[-1]).reports.values()} if pages else set()
    best: dict[str, tuple[tuple[bool, str], FetchRecord]] = {}
    for r in read_log(raw_dir / "fetch_log.jsonl"):
        if r.source_id != SOURCE_ID or not r.path or r.url in (INDEX_URL, WORKBOOK_URL):
            continue
        url = unquote(r.url)
        if url not in month_of:
            raise ValueError(f"{r.path}: no archived copy of the index links its address, so its month is unknown")
        key = (url in current, r.fetch_date)
        if month_of[url] not in best or key >= best[month_of[url]][0]:
            best[month_of[url]] = (key, r)
    if not best:
        return {}
    months = _month_range(FIRST_MONTH, max(best))
    if gaps := [m for m in months if m not in best]:
        raise ValueError(f"no archived report for {', '.join(gaps)}; save it from the index page and run `snap-panel import {SOURCE_ID}`")
    return {m: best[m][1] for m in months}


def missing_message(raw_dir: Path = RAW_DIR) -> str:
    months, missing, replaced = missing_months(raw_dir)
    if not months:
        return f"{SOURCE_ID}: no report archived and no index page to list them"
    span = f"{months[0]} to {months[-1]}"
    if len(months) == 1:
        msg = f"{SOURCE_ID}: {months[0]} has {'no' if missing else 'an'} archived report"
    elif not missing:
        msg = f"{SOURCE_ID}: every month from {span} has an archived report ({len(months)})"
    else:
        verb = "has" if len(missing) == 1 else "have"
        msg = f"{SOURCE_ID}: {len(missing)} of the {len(months)} months from {span} {verb} no archived report: {', '.join(missing)}"
    if replaced:
        msg += "; the newest index page links a file not yet archived for " + ", ".join(f"{m} ({name})" for m, name in replaced.items())
    return msg
