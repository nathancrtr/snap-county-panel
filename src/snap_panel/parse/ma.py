"""Parse DTA's monthly caseload-by-ZIP-code workbooks (docs/sources/ma.md).

One .xlsx a month. Only the sheet `Reported Month Caseload Data ` (the name
ends in a space) is read: a flat table with one row per program, city or
town, member status and ZIP code,

    CYCLE_MONTH  AU_PGM_CD  CITY  MEMB_STAT_CD  ZIP_CODE  COUNTY  CASES  CLIENTS  [LOCAL_OFFICE]

with LOCAL_OFFICE from August 2023 on. Every other sheet is a pivot table
over it, saved with whatever slicer was last clicked: the county summary
shows all three programs together in some months, EAEDC alone in July 2024
and TAFDC alone in May 2025, under the same title. None of them is read.

The rows kept are AU_PGM_CD `SNAP`, both member statuses: the report counts
cases and clients "that were active at any point for the reported month", and
ACTIVE plus CLOSED is that count. They are summed by COUNTY, which every row
names, into two measures for each of the 14 counties:

    CASES    -> households
    CLIENTS  -> persons

The report blanks a ZIP-code row's count when it is under 11 ("total
aggregated cases and clients counts fewer than 11 appear as "Blank" to protect
privacy"), or under 12 from January to May 2023, whose workbooks say "fewer
than 12" (`BLANK_BELOW`), and each count on its own: a row can print its
clients beside blank cases. A blank cell is left out of the sum, not counted
as zero, and the county's value for that measure then carries
`omits_withheld`: it is the sum of the rows the report prints and understates
the county by what the blank rows hold, at most 10 each, or 11 through May
2023. Every county has blank rows in every month from
January 2023 to September 2026. A county all of whose cells for a measure
are blank is null with `suppressed`; none is.

The report gives the withheld counts only as statewide totals, in a text box
headed "Suppressed Counts" (July 2025: "SNAP Cases: 1,406" and "SNAP Clients:
1,105", beside county sums of 658,265 and 1,072,984), and its Metadata sheet
says they "should be added to the total cases and clients count per program".
They become one row with no county, `ma:suppressed`, named "Suppressed
Counts" as the box is headed, so the state's sum is the 14 counties plus the
withheld counts. The name is the workbook's heading; the row is not the
panel's `suppressed` flag, which marks a null. The row is printed, not built,
and leaves nothing out, so it carries no flag; the counties keep
`omits_withheld`, since each still leaves out its own share, which the report
does not give. The row is a sum of withheld cells, not of people: a ZIP code's
CASES can be blanked while its CLIENTS are printed (76 SNAP rows in July
2025), so its households run above its persons, and it moves with how many
cells are blanked.

The box is a drawing, not cells: the copy read is the one on the raw-data
sheet itself (`read_withheld`), the box whose paragraph is exactly "Suppressed
Counts". The same box is drawn on four or five other sheets, and in April
2024 and August 2025 one of those copies still holds the month before, so the
raw sheet's figures must be those of more than half the copies. That rule is
what protects the figure. Each figure must also lie between the number of
blank cells of its measure and that number times the threshold less one, as
it must if each blank cell holds 1 to 10 (1 to 11 through May 2023); the box
averages 4 to 5 a cell, so the bound is two to two and a half times wider than
the figures on either side and catches only a misread of about an order of
magnitude. It does not catch a stale figure (April 2024's stale 1,433 lies in
its bound) or the two figures swapped (July 2025's 1,105 and 1,406 fit either
way round); no invariant of the workbook tells cases from clients in the box,
so there is no refusal for a swapped pair. All 45 workbooks archived on
2026-12-04 meet both rules.

Each county is named as the Census file names it, less " County"
("Barnstable"), not in the report's capitals ("BARNSTABLE"): the name is the
county the rows' COUNTY column names, one to one, and the page prints it.

Two towns are summed into a county other than the one their rows name (MOVED_TOWNS;
decided 2026-12-24; docs/sources/ma.md, *In brief*). Every workbook from January 2023
prints BRISTOL on the rows of Foxborough (ZIP code 02035) and Wrentham (02093, and
02070 from December 2023), which are Norfolk County towns in the Census Bureau's files.
Their SNAP rows, printed and blank alike, are counted in Norfolk and not in Bristol, so
a blank row of theirs puts `omits_withheld` on Norfolk's sum. The two counties' values
are then sums the workbook prints under no county of its own, and carry `derived` in
every month:

    Norfolk = the SNAP rows printed under NORFOLK + the rows of MOVED_TOWNS
    Bristol = the SNAP rows printed under BRISTOL - the rows of MOVED_TOWNS

The other twelve counties are the sums of the rows that name them, and carry no such
flag. The 14 counties' sum is unchanged.

The source prints no statewide SNAP row outside the pivots, so there is no
`ma:state` unit. The pivots' Grand Totals are sums of the printed cells, the
county sums without the withheld counts.

Refused: no raw-data sheet or two of them, a header other than the two known
ones, a filled cell beside the table, a data row after a blank one, a
CYCLE_MONTH that is not the first day of the file's month, a program or
member status not listed here, a county that is not one of the 14, a ZIP code
that is not five digits, a count that is not a whole number or is under the
month's threshold (which the report says it blanks), a program, city, status and ZIP code that
repeat, and a county with no SNAP row. On the moved towns: a row of either town
under a county other than the one MOVED_TOWNS says the workbook prints, in any program
(the state has changed its coding, and the move must be looked at again); a row that
names one of the towns or one of their ZIP codes in a pairing MOVED_TOWNS does not hold;
and a month with no ACTIVE SNAP row for Foxborough's 02035 or Wrentham's 02093
(MOVED_EVERY_MONTH), each of which every workbook from January 2023 has, since without
one Norfolk's sum would be short with nothing to say so. 02070 has no row before
December 2023 and a CLOSED row in one month only, so its rows are not required. On the box: none on the raw-data sheet
or two of them, a SNAP line missing or printed twice, a figure that is not a
whole number, a figure most copies do not print, and a figure outside what
the blank cells can hold.
"""

from __future__ import annotations

import datetime as dt
import io
import posixpath
import re
import warnings
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import openpyxl

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "ma"
STATE_FIPS = "25"
FIRST_MONTH = "2023-01"
N_COUNTIES = 14
RAW_SHEET = "Reported Month Caseload Data"  # the workbook's name for it ends in a space
BASE_HEADER = ("CYCLE_MONTH", "AU_PGM_CD", "CITY", "MEMB_STAT_CD", "ZIP_CODE", "COUNTY", "CASES", "CLIENTS")
HEADERS = (BASE_HEADER, BASE_HEADER + ("LOCAL_OFFICE",))  # January to July 2023; August 2023 on
PROGRAM = "SNAP"
PROGRAMS = frozenset({"SNAP", "TAFDC", "EAEDC"})
STATUSES = frozenset({"ACTIVE", "CLOSED"})
MEASURES = {"CASES": "households", "CLIENTS": "persons"}
# The smallest count the report prints, from the month given on: "counts fewer than 12 appear
# as "Blank"" in the text boxes of January to May 2023, "fewer than 11" from June 2023 on.
BLANK_BELOW = (("2023-01", 12), ("2023-06", 11))
OMITS_FLAG = "omits_withheld"
# (CITY, ZIP_CODE) -> (the COUNTY every workbook prints on the town's rows, the county the town is
# in). The towns' rows are summed into the second. Foxborough and Wrentham are Norfolk County
# towns (Census county subdivisions; ZIP Code Tabulation Areas 02035 and 02093 lie wholly in
# Norfolk County). 02070 is in the workbooks from December 2023, blank in every month so far.
MOVED_TOWNS: dict[tuple[str, str], tuple[str, str]] = {
    ("FOXBOROUGH", "02035"): ("BRISTOL", "NORFOLK"),
    ("WRENTHAM", "02093"): ("BRISTOL", "NORFOLK"),
    ("WRENTHAM", "02070"): ("BRISTOL", "NORFOLK"),
}
# The pairs of MOVED_TOWNS that have an ACTIVE SNAP row, with a printed count, in every workbook
# from January 2023 (47 read on 2026-12-24). A month must have each. 02070 is not among them: it
# has no row before December 2023.
MOVED_EVERY_MONTH: tuple[tuple[str, str], ...] = (("FOXBOROUGH", "02035"), ("WRENTHAM", "02093"))
MOVED_STATUS = "ACTIVE"
# On the counties a town is moved out of or into: their sums are not the sums of the rows that name them.
MOVED_FLAG = "derived"
ALL_BLANK_FLAG = "suppressed"
# The statewide withheld counts: a row with no county, named as the text box is headed.
WITHHELD_UNIT_ID = "ma:suppressed"
WITHHELD_ROW_NAME = "Suppressed Counts"
WITHHELD_LINES = {"CASES": "SNAP Cases:", "CLIENTS": "SNAP Clients:"}  # the box's line for each column's figure

_NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
_DRAWING_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing"


def _blank(cell: object) -> bool:
    return cell is None or (isinstance(cell, str) and not cell.strip())


def _text(cell: object, where: str) -> str:
    if not isinstance(cell, str) or not cell.strip():
        raise ParseError(f"{where}: not text: {cell!r}")
    return cell.strip()


def blank_below(month: str) -> int:
    """The month's threshold: the report blanks a count under it."""
    floors = [n for first, n in BLANK_BELOW if first <= month]
    if not floors:
        raise ParseError(f"{month}: before {BLANK_BELOW[0][0]}, where no blanking rule was read")
    return floors[-1]


def _count(cell: object, where: str, floor: int) -> int | None:
    """A printed count, or None for a blank (withheld) cell."""
    if cell is None:
        return None
    if isinstance(cell, bool) or not isinstance(cell, int):
        raise ParseError(f"{where}: not a whole number: {cell!r}")
    if cell < floor:
        raise ParseError(f"{where}: {cell} is under {floor}, which the report says it blanks")
    return cell


def county_lookup(county_codes_path: Path | None = None) -> dict[str, tuple[str, str]]:
    """Printed name ('BARNSTABLE') -> (county FIPS, Census name without ' County')."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise ParseError(f"Census file lists {len(census)} Massachusetts counties, expected {N_COUNTIES}")
    return {name.upper(): (c.county_fips, name) for name, c in census.items()}


def read_rows(data: bytes) -> list[tuple[int, dict[str, object]]]:
    """The raw-data sheet's rows as (sheet row number, {column: cell}), the header checked."""
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Slicer List extension is not supported", category=UserWarning)
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError) as e:
        raise ParseError(f"not a readable .xlsx: {e}") from e
    names = [n for n in wb.sheetnames if n.strip() == RAW_SHEET]
    if len(names) != 1:
        raise ParseError(f"{len(names)} sheets named {RAW_SHEET!r}; sheets are {wb.sheetnames}")
    sheet = names[0].strip()
    rows = wb[names[0]].iter_rows(values_only=True)
    first = next(rows, None)
    if first is None:
        raise ParseError(f"{sheet}: empty sheet")
    header = list(first)
    while header and _blank(header[-1]):
        header.pop()
    if tuple(header) not in HEADERS:
        raise ParseError(f"{sheet}: header changed: {header}")
    out: list[tuple[int, dict[str, object]]] = []
    blank_at: int | None = None
    for number, row in enumerate(rows, start=2):
        beside = [c for c in row[len(header):] if not _blank(c)]
        if beside:
            raise ParseError(f"{sheet} row {number}: filled cells beside the table: {beside}")
        cells = tuple(row[: len(header)]) + (None,) * (len(header) - len(row))
        if all(c is None for c in cells):
            blank_at = blank_at or number
            continue
        if blank_at is not None:
            raise ParseError(f"{sheet} row {number}: a data row after the blank row {blank_at}")
        out.append((number, dict(zip(header, cells))))
    if not out:
        raise ParseError(f"{sheet}: no data rows")
    return out


def _resolve(base: str, target: str) -> str:
    """A relationship's target as a path in the package, from the part that names it."""
    return target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(base), target))


def _withheld_boxes(z: zipfile.ZipFile) -> list[tuple[str, list[str]]]:
    """Every text box with a paragraph reading "Suppressed Counts", as (the name of the sheet it
    is drawn on, its paragraphs, each stripped)."""
    names = set(z.namelist())
    book = ElementTree.fromstring(z.read("xl/workbook.xml"))
    target = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = []
    for s in book.iterfind("main:sheets/main:sheet", _NS):
        sheet = _resolve("xl/workbook.xml", target[s.get(f"{{{_NS['r']}}}id")])
        rels = posixpath.join(posixpath.dirname(sheet), "_rels", posixpath.basename(sheet) + ".rels")
        if rels not in names:
            continue
        for rel in ElementTree.fromstring(z.read(rels)):
            if rel.get("Type") != _DRAWING_REL:
                continue
            drawing = ElementTree.fromstring(z.read(_resolve(sheet, rel.get("Target"))))
            for shape in drawing.iter(f"{{{_NS['xdr']}}}sp"):
                paras = ["".join(t.text or "" for t in p.iter(f"{{{_NS['a']}}}t")).strip() for p in shape.iter(f"{{{_NS['a']}}}p")]
                if "Suppressed Counts" in paras:
                    out.append((s.get("name"), paras))
    return out


def _box_figures(paras: list[str], where: str) -> dict[str, int]:
    """CASES and CLIENTS from a box's "SNAP Cases:" and "SNAP Clients:" lines."""
    out = {}
    for col, label in WITHHELD_LINES.items():
        lines = [p for p in paras if p.startswith(label)]
        if len(lines) != 1:
            raise ParseError(f"{where}: {len(lines)} lines start {label!r}")
        figure = lines[0][len(label):].strip()
        if not re.fullmatch(r"[0-9]+|[0-9]{1,3}(,[0-9]{3})+", figure):  # "1,406", "989", "1406"
            raise ParseError(f"{where}: {label} {figure!r} is not a whole number")
        out[col] = int(figure.replace(",", ""))
    return out


def read_withheld(data: bytes) -> dict[str, int]:
    """The statewide SNAP counts the report withheld, CASES and CLIENTS, from the "Suppressed
    Counts" text box drawn on the raw-data sheet, checked against the box's other copies."""
    try:
        boxes = _withheld_boxes(zipfile.ZipFile(io.BytesIO(data)))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
        raise ParseError(f"drawings not readable: {e}") from e
    own = [paras for sheet, paras in boxes if sheet.strip() == RAW_SHEET]
    if len(own) != 1:
        raise ParseError(f"{RAW_SHEET}: {len(own)} text boxes headed 'Suppressed Counts' on the sheet; "
                         f"sheets with one: {sorted({s.strip() for s, _ in boxes})}")
    where = f"{RAW_SHEET}: the 'Suppressed Counts' box"
    figures = _box_figures(own[0], where)
    agree = 0
    for sheet, paras in boxes:
        try:
            agree += _box_figures(paras, sheet) == figures
        except ParseError:
            pass
    if 2 * agree <= len(boxes):
        raise ParseError(f"{where}: SNAP {figures} is in {agree} of the workbook's {len(boxes)} copies of the box, not most")
    return figures


def parse_workbook(data: bytes, *, month: str, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """One month's workbook -> a households row and a persons row for each of the 14 counties and
    for the statewide withheld counts."""
    try:
        rows = read_rows(data)
        withheld = read_withheld(data)
    except ParseError as e:
        raise ParseError(f"{month}: {e}") from e
    first_day = dt.date(int(month[:4]), int(month[5:]), 1)
    floor = blank_below(month)
    counties = county_lookup(county_codes_path)
    printed: dict[str, dict[str, int]] = {name: {m: 0 for m in MEASURES} for name in counties}  # county -> column -> sum of the printed cells
    n_printed: dict[str, dict[str, int]] = {name: {m: 0 for m in MEASURES} for name in counties}
    n_blank: dict[str, dict[str, int]] = {name: {m: 0 for m in MEASURES} for name in counties}
    seen: set[tuple[str, str, str, str]] = set()
    moved_cities, moved_zips = {c for c, _ in MOVED_TOWNS}, {z for _, z in MOVED_TOWNS}
    moved_counties = {name for pair in MOVED_TOWNS.values() for name in pair}
    unknown = sorted(moved_counties - set(counties))
    if unknown:
        raise ParseError(f"MOVED_TOWNS names {unknown}, not among the counties")
    unnamed = sorted(set(MOVED_EVERY_MONTH) - set(MOVED_TOWNS))
    if unnamed:
        raise ParseError(f"MOVED_EVERY_MONTH names {unnamed}, which MOVED_TOWNS does not")
    pairs_seen: set[tuple[str, str]] = set()
    for number, r in rows:
        where = f"{month}: {RAW_SHEET} row {number}"
        cycle = r["CYCLE_MONTH"]
        if isinstance(cycle, dt.datetime):
            cycle = cycle.date() if cycle.time() == dt.time(0) else cycle
        if cycle != first_day:
            raise ParseError(f"{where}: CYCLE_MONTH {r['CYCLE_MONTH']!r} is not {first_day}")
        program, status = _text(r["AU_PGM_CD"], f"{where} AU_PGM_CD"), _text(r["MEMB_STAT_CD"], f"{where} MEMB_STAT_CD")
        if program not in PROGRAMS:
            raise ParseError(f"{where}: unknown program {program!r}")
        if status not in STATUSES:
            raise ParseError(f"{where}: unknown member status {status!r}")
        city, zip_code, county = _text(r["CITY"], f"{where} CITY"), _text(r["ZIP_CODE"], f"{where} ZIP_CODE"), _text(r["COUNTY"], f"{where} COUNTY")
        if not re.fullmatch(r"[0-9]{5}", zip_code):
            raise ParseError(f"{where}: ZIP_CODE {zip_code!r} is not five digits")
        if county not in counties:
            raise ParseError(f"{where}: {county!r} is not a Massachusetts county")
        key = (program, city, status, zip_code)
        if key in seen:
            raise ParseError(f"{where}: {' '.join(key)} repeats")
        seen.add(key)
        moved = MOVED_TOWNS.get((city, zip_code))
        if moved is None and (city in moved_cities or zip_code in moved_zips):
            raise ParseError(f"{where}: {city} {zip_code} is under {county}, and MOVED_TOWNS names the town or the ZIP code but not "
                             f"the two together; check which county the place is in, then add the pairing with the county "
                             f"printed here, or look at the move again if that is now the town's own county")
        if moved is not None:
            if county != moved[0]:
                raise ParseError(f"{where}: {city} {zip_code} is under {county}, and MOVED_TOWNS says the workbook prints {moved[0]}; "
                                 f"the state has changed its coding, so look at the move again")
            county = moved[1]
            if program == PROGRAM and status == MOVED_STATUS:
                pairs_seen.add((city, zip_code))
        values = {col: _count(r[col], f"{where} {col}", floor) for col in MEASURES}  # every program's cells are checked
        if program != PROGRAM:
            continue
        for col, value in values.items():
            if value is None:
                n_blank[county][col] += 1
            else:
                printed[county][col] += value
                n_printed[county][col] += 1
    missing = sorted(name for name in counties if not any(n_printed[name][c] + n_blank[name][c] for c in MEASURES))
    if missing:
        raise ParseError(f"{month}: no {PROGRAM} row for {missing}")
    gone = [" ".join(pair) for pair in MOVED_EVERY_MONTH if pair not in pairs_seen]
    if gone:
        raise ParseError(f"{month}: no {MOVED_STATUS} {PROGRAM} row for {gone}, which every workbook from January 2023 has "
                         f"(MOVED_EVERY_MONTH); without it the sum of the county the town is counted in is short, so open "
                         f"the workbook before this month is read")
    for col, label in WITHHELD_LINES.items():
        blanks = sum(n_blank[name][col] for name in counties)
        if not blanks <= withheld[col] <= blanks * (floor - 1):
            raise ParseError(f"{month}: {RAW_SHEET}: the 'Suppressed Counts' box's {label} {withheld[col]:,} is not what its "
                             f"{blanks} blank {PROGRAM} {col} cells can hold, 1 to {floor - 1} each")

    out: list[StateRow] = []
    for name, (fips, census_name) in sorted(counties.items(), key=lambda kv: kv[1][0]):
        for col, measure in MEASURES.items():
            if n_printed[name][col] == 0:
                value, flags = None, (ALL_BLANK_FLAG,)
            else:
                value, flags = printed[name][col], ((OMITS_FLAG,) if n_blank[name][col] else ())
            if name in moved_counties:
                flags += (MOVED_FLAG,)
            out.append(StateRow(
                state_fips=STATE_FIPS, county_fips=fips, source_unit_id=f"{SOURCE_ID}:{fips}", source_unit_name=census_name,
                month=month, measure=measure, value=value, flags=flags,
                source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
            ))
    for col, measure in MEASURES.items():
        out.append(StateRow(
            state_fips=STATE_FIPS, county_fips=None, source_unit_id=WITHHELD_UNIT_ID, source_unit_name=WITHHELD_ROW_NAME,
            month=month, measure=measure, value=withheld[col], flags=(),
            source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
        ))
    return out


def parse_files(files: list[tuple[str, bytes, str, str]], county_codes_path: Path | None = None) -> list[StateRow]:
    """files: (month, bytes, vintage, sha256), one per month; months before FIRST_MONTH are skipped."""
    months = [f[0] for f in files]
    if len(set(months)) != len(months):
        raise ParseError(f"two files for one month: {sorted(m for m in set(months) if months.count(m) > 1)}")
    rows: list[StateRow] = []
    for month, data, vintage, sha in sorted(files):
        if month >= FIRST_MONTH:
            rows += parse_workbook(data, month=month, vintage=vintage, raw_sha256=sha, county_codes_path=county_codes_path)
    if not rows:
        raise ParseError(f"no workbook from {FIRST_MONTH}")
    return rows
