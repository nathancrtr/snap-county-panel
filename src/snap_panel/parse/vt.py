"""Parse Vermont DCF's 3SquaresVT report by county, every archived copy.

The report is one page, a Word document printed to PDF, at one fixed address
overwritten each month (docs/sources/vt.md). Its text, line by line:

    "3SquaresVT"
    "Households, Recipients and Benefits"
    "By Vermont County for <Month> <YYYY>"
    "Children Monthly Allotments"
    "Households Recipients Under 18 Allotments Percentage"
    "ADDISON COUNTY 1471 2305 632 $446,450 4%"      (14 counties, A to W)
    "UNKNOWN COUNTY 94 167 58 $31,116 0%"
    "State Total 36424 58411 16762 $11,425,432 100%"
    "These figures are not fully reconciled with accounting totals."
    ...

Households, Recipients, Children Under 18 and Monthly Allotments become
`households`, `persons`, `persons_children` and `benefits_usd`, all printed,
so none is `derived`. The percentage column (a county's share of the
allotments) is not read.

The month is the one the page prints on its third line, and the PDF's
metadata title (`Microsoft Word - <YYYY-MM>.docx`) must name the same month;
an upload, fetch or capture date never dates a file. A file of more than one
page, a moved or changed title or header line, a row that is not one of the
16 in their printed order, a figure that is not a whole number, or 15 rows
that do not sum to State Total on all four counts stops the parse.

Units: the 14 counties are `vt:<FIPS>`, one to one with Census counties
(50001 Addison to 50027 Windsor). UNKNOWN COUNTY is `vt:unknown`, a
remainder with no county (county_fips None), as Iowa's DHS row is. State
Total is `vt:state` with county_fips None and the flag `state_total`.

`parse_copies` reads every archived copy. They come by three routes: the
live file (`3SqVT-County.pdf`, archived under the fetch date), the versions
SharePoint keeps (`version-<major>.<minor>_3SqVT-County.pdf`) and Wayback
captures of the live file (`<14-digit timestamp>_3SqVT-County.pdf`, under the
capture date). Where a month has more than one copy the newest is read, by
when each copy was the current file: a version from the time SharePoint
created it (the feed's `Created`, which the fetch log's note keeps), the live
file at the time it was fetched, a capture at the time it was taken (`ranks`).
Two copies of one month that rank alike and differ stop the parse; the months
whose older copies differ from the one read are named.

The window runs from FIRST_MONTH, the first month any archived copy reports,
to the latest. A month in it that no copy reports gets null rows flagged
`not_reported` for every unit and measure, citing no file (raw_sha256 None),
as Indiana's counties with no report do; ABSENT_MONTHS names them. Any other
month absent, a named month that a copy reports or that lies outside the
window, or a copy from before FIRST_MONTH stops the parse, the message saying
what to edit.
"""

from __future__ import annotations

import calendar
import datetime as dt
import io
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "vt"
STATE_FIPS = "50"
STATE_UNIT_ID = "vt:state"
UNKNOWN_UNIT_ID = "vt:unknown"
STATE_ROW_NAME = "State Total"
UNKNOWN_ROW_NAME = "UNKNOWN COUNTY"
N_COUNTIES = 14
# The first month any archived copy reports (the April 2023 Wayback capture). FNA's series starts
# in October 2019; as for Georgia, the window starts at the source's first month where that is later.
FIRST_MONTH = "2023-04"

MEASURES = ("households", "persons", "persons_children", "benefits_usd")  # the printed column order
TITLE_LINES = ("3SquaresVT", "Households, Recipients and Benefits")
HEADER_LINES = ("Children Monthly Allotments", "Households Recipients Under 18 Allotments Percentage")
FOOTER_LINE = "These figures are not fully reconciled with accounting totals."

# Months from FIRST_MONTH to October 2026 that no archived copy reports (docs/sources/vt.md, section 5).
# August 2025 was read from the version history on 2026-10-15 and dropped from it before it was archived;
# the others are in no file found.
ABSENT_MONTHS = (
    "2023-05", "2023-06", "2023-07", "2023-08", "2023-09", "2023-10", "2023-11", "2023-12",
    "2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06", "2024-07", "2024-08",
    "2024-10", "2024-11",
    "2025-02", "2025-03", "2025-05", "2025-06", "2025-08", "2025-10", "2025-11",
)

LIVE_NAME = "3SqVT-County.pdf"
_VERSION_NAME = re.compile(r"^version-(\d+)\.(\d+)_3SqVT-County\.pdf$")
_CAPTURE_NAME = re.compile(r"^\d{14}_3SqVT-County\.pdf$")
_MONTHS = {name: i for i, name in enumerate(calendar.month_name) if name}
_MONTH_LINE = re.compile(r"^By Vermont County for ([A-Z][a-z]+) (\d{4})$")
_META_TITLE = re.compile(r"^Microsoft Word - (\d{4}-\d{2})\.docx$")
_ROW = re.compile(r"^([A-Z][A-Z ]* COUNTY|State Total) (\S+) (\S+) (\S+) (\S+) (\d+)%$")

Table = dict[str, tuple[int, int, int, int]]  # printed row name -> households, recipients, children, allotments


@dataclass(frozen=True)
class Copy:
    name: str  # the archived file's name
    data: bytes
    fetch_date: str  # the date the file is archived under: the fetch, or a capture's date
    sha256: str
    created: str | None = None  # a version's: when SharePoint created it, as the feed lists it (`created_in_note`)
    fetched_at: str | None = None  # the live file's: when it was fetched (the fetch log's `fetched_at`)


# How `fetch vt` ends a version's log note (fetch/vt.py, fetch_versions): "...; version 43.0, created 2026-01-20T15:58:44Z".
_NOTE_CREATED = re.compile(r"; version (\d+\.\d+), created (\S+)$")


def created_in_note(name: str, note: str | None) -> str | None:
    """A version's `created` time from its fetch-log note, which must name the version the file's
    name does; None for a file that is not a version."""
    v = _VERSION_NAME.match(name)
    if not v:
        return None
    m = _NOTE_CREATED.search(note or "")
    if not m or m.group(1) != f"{v.group(1)}.{v.group(2)}":
        raise ParseError(f"{name}: the fetch log's note {note!r} does not give the version's created time")
    return m.group(2)


def _instant(text: str, label: str) -> dt.datetime:
    try:
        t = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        t = None
    if t is None or t.tzinfo is None:
        raise ParseError(f"{label}: {text!r} is not a time in UTC")
    return t.astimezone(dt.timezone.utc)


def county_names(county_codes_path: Path | None = None) -> dict[str, str]:
    """Printed row name ("ADDISON COUNTY") -> FIPS, for the 14 Vermont counties."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise ParseError(f"Census file lists {len(census)} Vermont counties, expected {N_COUNTIES}")
    return {f"{name.upper()} COUNTY": c.county_fips for name, c in sorted(census.items())}


def read_page(text: str, title: str, label: str, rows_expected: tuple[str, ...]) -> tuple[str, Table]:
    """(YYYY-MM, row name -> four counts) from the page's text and the PDF's metadata title."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if tuple(lines[:2]) != TITLE_LINES:
        raise ParseError(f"{label}: the page begins {lines[:2]}, expected {list(TITLE_LINES)}")
    m = _MONTH_LINE.match(lines[2]) if len(lines) > 2 else None
    if not m or m.group(1) not in _MONTHS:
        raise ParseError(f"{label}: line 3 is {lines[2:3]}, not 'By Vermont County for <Month> <YYYY>'")
    month = f"{m.group(2)}-{_MONTHS[m.group(1)]:02d}"
    meta = _META_TITLE.match(title.strip())
    if not meta or meta.group(1) != month:
        raise ParseError(f"{label}: the page reports {month} and the PDF's metadata title is {title!r}")
    if tuple(lines[3:5]) != HEADER_LINES:
        raise ParseError(f"{label}: header changed: {lines[3:5]}")
    body = lines[5:5 + len(rows_expected)]
    if len(body) != len(rows_expected) or lines[5 + len(rows_expected):6 + len(rows_expected)] != [FOOTER_LINE]:
        raise ParseError(f"{label}: expected {len(rows_expected)} rows and then {FOOTER_LINE!r}; the page has {lines[5:]}")
    table: Table = {}
    for want, line in zip(rows_expected, body):
        r = _ROW.match(line)
        if not r or r.group(1) != want:
            raise ParseError(f"{label}: expected row {want!r}, found {line!r}")
        cells = [printed_int(c, dollars=(i == 3)) for i, c in enumerate(r.groups()[1:5])]
        if None in cells or not r.group(5).startswith("$"):
            raise ParseError(f"{label} row {want}: not counts and dollars: {line!r}")
        table[want] = tuple(cells)  # type: ignore[assignment]
    parts = [table[name] for name in rows_expected if name != STATE_ROW_NAME]
    for i, measure in enumerate(MEASURES):
        total = sum(p[i] for p in parts)
        if total != table[STATE_ROW_NAME][i]:
            raise ParseError(f"{label}: the 15 rows' {measure} sum to {total}, State Total prints {table[STATE_ROW_NAME][i]}")
    return month, table


def read_pdf(data: bytes, label: str, rows_expected: tuple[str, ...]) -> tuple[str, Table]:
    if not data.startswith(b"%PDF"):
        raise ParseError(f"{label}: not a PDF: {data[:16]!r}")
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if len(pdf.pages) != 1:
            raise ParseError(f"{label}: {len(pdf.pages)} pages; the report is one")
        text = pdf.pages[0].extract_text() or ""
        title = str((pdf.metadata or {}).get("Title") or "")
    return read_page(text, title, label, rows_expected)


def expected_rows(counties: dict[str, str]) -> tuple[str, ...]:
    return (*sorted(counties), UNKNOWN_ROW_NAME, STATE_ROW_NAME)


def ranks(copies: list[Copy]) -> dict[Copy, tuple]:
    """Copy -> a key that orders copies of one month oldest first, by when each was the current file.

    A version became the current file when SharePoint created it. The live file was the current
    file when it was fetched, and a capture when the Wayback Machine took it, so each holds the
    version created last before then: it ranks above every version created by then and below
    every version created after, whatever day either was archived. Of two such copies, the later
    ranks higher.

    Ties, to the second: a version and a capture or the live file at the same instant rank the
    version higher, the site's own record of the file over a copy taken of it; a capture and the
    live file at the same instant rank alike, so where they differ the parse stops."""
    out = {}
    for c in copies:
        label = f"{c.fetch_date}/{c.name}"
        if _VERSION_NAME.match(c.name):
            if not c.created:
                raise ParseError(f"{label}: a version with no created time")
            out[c] = (_instant(c.created, label), 1)
        elif _CAPTURE_NAME.match(c.name):
            out[c] = (dt.datetime.strptime(c.name[:14], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc), 0)
        elif c.name == LIVE_NAME:
            if not c.fetched_at:
                raise ParseError(f"{label}: the live file with no fetch time")
            out[c] = (_instant(c.fetched_at, label), 0)
        else:
            raise ParseError(f"{c.name}: neither the live file, a version nor a Wayback capture of the county report")
    return out


def _months_through(first: str, last: str) -> list[str]:
    out, (y, m) = [], (int(first[:4]), int(first[5:]))
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def parse_copies(copies: list[Copy], *, county_codes_path: Path | None = None, first_month: str = FIRST_MONTH,
                 absent_months: tuple[str, ...] = ABSENT_MONTHS) -> tuple[list[StateRow], list[str]]:
    """The rows of the newest copy of each month, null `not_reported` rows for the months no copy
    reports, and the months an older copy printed differently."""
    if not copies:
        raise ParseError("no Vermont report to read")
    counties = county_names(county_codes_path)
    rows_expected = expected_rows(counties)
    rank = ranks(copies)
    by_month: dict[str, list[tuple[tuple, Table, Copy]]] = {}
    for c in copies:
        month, table = read_pdf(c.data, f"{c.fetch_date}/{c.name}", rows_expected)
        by_month.setdefault(month, []).append((rank[c], table, c))

    revised: list[str] = []
    newest: dict[str, tuple[Table, Copy]] = {}
    for month, found in sorted(by_month.items()):
        found.sort(key=lambda f: f[0])
        top = found[-1]
        tied = [f for f in found[:-1] if f[0] == top[0] and f[1] != top[1]]
        if tied:
            raise ParseError(f"{month}: {top[2].fetch_date}/{top[2].name} and {tied[0][2].fetch_date}/{tied[0][2].name} "
                             "rank alike and print it differently")
        if any(f[1] != top[1] for f in found[:-1]):
            revised.append(month)
        newest[month] = (top[1], top[2])

    first, last = min(newest), max(newest)
    if first != first_month:
        raise ParseError(f"the archived copies start at {first}, not FIRST_MONTH {first_month}")
    window = _months_through(first_month, last)
    absent = [m for m in window if m not in newest]
    lost = [m for m in absent if m not in absent_months]
    if lost:
        raise ParseError(
            f"no archived copy reports {', '.join(lost)}, between the first and the latest month the copies report ({first_month} to "
            f"{last}), and ABSENT_MONTHS does not name it. Look for a copy (the SharePoint version history keeps ten versions; "
            f"the Wayback Machine may have one). Once someone has confirmed the copy is lost, add {', '.join(lost)} to ABSENT_MONTHS "
            "in src/snap_panel/parse/vt.py, and to docs/sources/vt.md (section 5 and In brief).")
    stale = [m for m in absent_months if m not in absent]
    if stale:
        raise ParseError(
            f"ABSENT_MONTHS in src/snap_panel/parse/vt.py names {', '.join(stale)}, which "
            + ("an archived copy now reports" if all(m in newest for m in stale) else f"is not a month the copies leave out between {first_month} and {last}")
            + "; take it out of the list, and out of docs/sources/vt.md (section 5 and In brief).")

    units = [(name, f"{SOURCE_ID}:{fips}", fips, ()) for name, fips in sorted(counties.items())]
    units += [(UNKNOWN_ROW_NAME, UNKNOWN_UNIT_ID, None, ()), (STATE_ROW_NAME, STATE_UNIT_ID, None, ("state_total",))]
    latest = max((c for _, c in newest.values()), key=lambda c: c.fetch_date)
    rows: list[StateRow] = []
    for month in window:
        for name, unit_id, fips, flags in units:
            for i, measure in enumerate(MEASURES):
                if month in newest:
                    table, c = newest[month]
                    rows.append(StateRow(STATE_FIPS, fips, unit_id, name, month, measure, table[name][i], flags, SOURCE_ID,
                                         c.fetch_date, c.sha256))
                else:
                    rows.append(StateRow(STATE_FIPS, fips, unit_id, name, month, measure, None, flags + ("not_reported",),
                                         SOURCE_ID, latest.fetch_date, None))
    return rows, revised
