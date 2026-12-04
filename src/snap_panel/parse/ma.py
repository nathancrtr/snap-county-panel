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
January 2023 to September 2026. The report gives the withheld counts only as
statewide totals in a text box (July 2025: 1,406 SNAP cases and 1,105 SNAP
clients, beside county sums of 658,265 and 1,072,984), and that box is not
read here. A county all of whose cells for a measure are blank is null with
`suppressed`; none is.

Each county is named as the Census file names it, less " County"
("Barnstable"), not in the report's capitals ("BARNSTABLE"): the name is the
county the rows' COUNTY column names, one to one, and the page prints it.

The source prints no statewide SNAP row outside the pivots, so there is no
`ma:state` unit.

Refused: no raw-data sheet or two of them, a header other than the two known
ones, a filled cell beside the table, a data row after a blank one, a
CYCLE_MONTH that is not the first day of the file's month, a program or
member status not listed here, a county that is not one of the 14, a ZIP code
that is not five digits, a count that is not a whole number or is under the
month's threshold (which the report says it blanks), a program, city, status and ZIP code that
repeat, and a county with no SNAP row.
"""

from __future__ import annotations

import datetime as dt
import io
import re
import warnings
import zipfile
from pathlib import Path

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
ALL_BLANK_FLAG = "suppressed"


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


def parse_workbook(data: bytes, *, month: str, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """One month's workbook -> a households row and a persons row for each of the 14 counties."""
    try:
        rows = read_rows(data)
    except ParseError as e:
        raise ParseError(f"{month}: {e}") from e
    first_day = dt.date(int(month[:4]), int(month[5:]), 1)
    floor = blank_below(month)
    counties = county_lookup(county_codes_path)
    printed: dict[str, dict[str, int]] = {name: {m: 0 for m in MEASURES} for name in counties}  # county -> column -> sum of the printed cells
    n_printed: dict[str, dict[str, int]] = {name: {m: 0 for m in MEASURES} for name in counties}
    n_blank: dict[str, dict[str, int]] = {name: {m: 0 for m in MEASURES} for name in counties}
    seen: set[tuple[str, str, str, str]] = set()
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

    out: list[StateRow] = []
    for name, (fips, census_name) in sorted(counties.items(), key=lambda kv: kv[1][0]):
        for col, measure in MEASURES.items():
            if n_printed[name][col] == 0:
                value, flags = None, (ALL_BLANK_FLAG,)
            else:
                value, flags = printed[name][col], ((OMITS_FLAG,) if n_blank[name][col] else ())
            out.append(StateRow(
                state_fips=STATE_FIPS, county_fips=fips, source_unit_id=f"{SOURCE_ID}:{fips}", source_unit_name=census_name,
                month=month, measure=measure, value=value, flags=flags,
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
