"""Parse the archived data.ct.gov "People Served by Town and Type of Assistance" CSV (g7bd-zbqw),
checked against the Department's statewide "Program Participation by Month" CSV (sx77-vjbh).

The town file is long, one row per year, month, type of assistance (`toa`)
and town, for every program the Department of Social Services runs. SNAP is
two types of assistance: `TP09`, "SNAP - Supplemental Nutritional Assistance
Program - Federal", and `TBA`, "SNAP TBA - Transitional Benefits
Alternative", the federal option under which a household leaving cash
assistance keeps a frozen SNAP benefit for up to five months. Their `count`
is persons, the "active recipients who received benefits" in the month. TBA
is small (88 to 577 persons printed a month statewide) and has a row only for
a town with some. No households and no dollars are published by town
(docs/sources/ct.md section 4).

TBA is added to TP09. The ruling (decided 2026-12-04) adds TBA only if it is
beside the main count and not inside it; the Department's documentation
defines neither code. The evidence, in docs/sources/ct.md section 4: the
statewide file's "SNAP" figure equals the printed TP09 and TBA counts plus
what the withheld cells hold, in every month (the check below, run every
time); the Department's annual datasets show its program count counts each
person once, not a sum of its codes' cells; and so, if the monthly series
counts as the annual one does, no one is under both codes in a month. That
last step is an assumption nothing published confirms.

The source's unit is the town: 169 of them in every month, plus `Out of
State` in every month and `Unknown` in some. It prints no county and no
region. The panel's units are the nine planning regions, Census's county
equivalents for Connecticut (decided 2026-12-03), so each region's persons
are computed here and flagged `derived`:

    persons(region) = the sum, over the region's towns, of the town's TP09
                      count plus its TBA count, each as printed

with each town's region read from the Census file `crosswalk.ct` parses,
never from a list in this code. A town with no TBA row adds no TBA. The towns
themselves are not units; their figures stay in the archived file. Two more
units have no county, each its TP09 plus its TBA as printed:

    ct:out_of_state   `Out of State`
    ct:unknown        `Unknown`, null in every month so far: `suppressed`
                      where every cell it prints is 0, `not_reported` in the
                      months it has no row

The source prints 0 for a count under five ("a count of zero is used for
counts less than five"), so a 0 is a withheld count. A TP09 or TBA cell
printed 0 adds nothing to its unit's sum, and the unit keeps the sum of the
cells printed and carries `omits_withheld` (beside `derived` on a region), as
Massachusetts's counties do (flag and keep, decided 2026-12-03): it is short
by up to four people for each such cell. A no-place unit every one of whose
cells prints 0 is null with `suppressed`. A 0 is read as one to four people,
not none: the file has a row only where someone received the code (below),
and in the seven single-code programs of the statewide file the statewide
figure exceeds the printed cells by 1.08 to 2.87 per cell printed 0, never
under one, in every month. No town's TP09 has printed
0 so far (the smallest is Union, 5 in July 2026 and 6 since); TBA prints 0 in
12 to 31 cells a month.

The state's own row. The statewide file prints "SNAP" by month, the
Department's count of active recipients statewide, with no TBA program
beside it and no geography column. It becomes `ct:state`, named
"Statewide", flagged `state_total`, which
reconciliation skips. For every month of the town file it must satisfy

    z <= statewide - (every printed TP09 and TBA count) <= 4 z

where z is the number of TP09 and TBA cells printed 0 that month, every
township row counted, `Unknown` and `Out of State` included: each withheld
cell is one to four people. (A 0 cell is read as at least one because the
file has a row only where there are recipients: TBA's rows come and go by
town, and `Unknown` has a TP09 row in only 29 of the 46 months.) If the statewide
figure counts each person once and TBA were inside TP09, it would sit at or
below the TP09 sum and the check would fail by TBA's size. A month that fails
stops the parse with the month named, and so does a month of the town file
the statewide file does not have. The two files are refreshed together; a
pair from different refreshes fails in the months revised between them, and
`fetch ct` refuses to store such a pair (fetch/ct.py), so the archive holds
none.

The town file is replaced whole each month, and the Department refreshes the
newest three months as it goes. Those months carry no flag (decided
2026-12-03); each archived copy is a vintage.

The copies archived from December 2026 come from the portal's export
(fetch/ct.py), which quotes every field and groups counts in threes
("37,825"); the address used before printed bare integers. Both are read.

Refused: a changed header in either file; a `toa` or description that names
SNAP and is not one of the two known pairs; a program in the statewide file
that names SNAP and is not "SNAP"; a TP09 or TBA row whose year, month or
count is not a whole number of the expected shape; a statewide SNAP row whose
month or count is not, or whose count is 0; a repeated town-month of either
code or a repeated statewide month; a name that is neither a town in the
Census file, `Out of State` nor `Unknown`; a month missing a town's TP09 row
or `Out of State`'s; a file that does not start in January 2023 or skips a
month; and a month the statewide check above fails or cannot make. `parse
ct` also refuses a copy whose last month is earlier than the last month of
the copy archived before it: the export orders months as text (2023-1,
2023-10, 2023-11, 2023-12, 2023-2, ...), so a file cut cleanly after a block
still starts in January 2023 with no gap.
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.ct import CrosswalkError, Region, STATE_FIPS, load_ct_crosswalk
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "ct"
FIRST_MONTH = "2023-01"

EXPECTED_HEADER = ["year", "month", "toa", "township", "description", "count"]
SNAP_TOA = "TP09"
TBA_TOA = "TBA"
# toa -> description, for every type of assistance that is SNAP; both are read
SNAP_TYPES = {
    SNAP_TOA: "SNAP - Supplemental Nutritional Assistance Program - Federal",
    TBA_TOA: "SNAP TBA - Transitional Benefits Alternative",
}
OUT_OF_STATE = "Out of State"
UNKNOWN = "Unknown"
OMITS_FLAG = "omits_withheld"  # a unit one of whose TP09 or TBA cells is printed as 0, a count under five withheld
# printed name -> unit id, for the rows that are no town
NO_PLACE_UNITS = {OUT_OF_STATE: "ct:out_of_state", UNKNOWN: "ct:unknown"}

STATEWIDE_FILE = "sx77-vjbh"
STATEWIDE_HEADER = ["year_month", "program", "active_recipients"]
STATEWIDE_PROGRAM = "SNAP"
STATE_UNIT_ID = "ct:state"
# The statewide file has no geography column and labels the row only by its program, "SNAP";
# the row is named as most of the repo's state rows are.
STATE_NAME = "Statewide"
WITHHELD_MIN, WITHHELD_MAX = 1, 4  # what a cell printed 0 can hold

_YEAR = re.compile(r"[0-9]{4}")
_MONTH = re.compile(r"[1-9]|1[0-2]")
_YEAR_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")
_NAMES_SNAP = re.compile(r"SNAP|Supplemental Nutrition", re.IGNORECASE)


@dataclass(frozen=True)
class Statewide:
    """The statewide CSV as served, and the archived copy it was read from."""

    data: bytes
    vintage: str
    raw_sha256: str


@dataclass(frozen=True)
class Check:
    """One month of the statewide check: the statewide figure, the sum of every printed TP09 and
    TBA count, and the number of those cells printed 0."""

    month: str
    statewide: int
    printed: int
    zeros: int

    @property
    def gap(self) -> int:
        return self.statewide - self.printed

    @property
    def bounds(self) -> tuple[int, int]:
        return WITHHELD_MIN * self.zeros, WITHHELD_MAX * self.zeros

    @property
    def holds(self) -> bool:
        lo, hi = self.bounds
        return lo <= self.gap <= hi

    @property
    def slack(self) -> int:
        """How far the gap is from the nearer bound; negative when the check fails."""
        lo, hi = self.bounds
        return min(self.gap - lo, hi - self.gap)


def _next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + 1}-01" if m == 12 else f"{y}-{m + 1:02d}"


def last_month(data: bytes) -> str:
    """The newest month with a TP09 row, read without the rest of the parse: `parse ct` compares
    it with the copy archived before (commands/ct.py)."""
    newest = ""
    for i, r in enumerate(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))), start=2):
        if r.get("toa") != SNAP_TOA:
            continue
        if not _YEAR.fullmatch(r["year"] or "") or not _MONTH.fullmatch(r["month"] or ""):
            raise ParseError(f"line {i}: year {r['year']!r} month {r['month']!r} is not a month")
        newest = max(newest, f"{r['year']}-{int(r['month']):02d}")
    if not newest:
        raise ParseError(f"no {SNAP_TOA} rows")
    return newest


def parse_statewide(data: bytes) -> dict[str, int]:
    """month -> the statewide file's SNAP figure, every month it prints."""
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if reader.fieldnames != STATEWIDE_HEADER:
        raise ParseError(f"{STATEWIDE_FILE}: header changed: {reader.fieldnames}")
    out: dict[str, int] = {}
    for i, r in enumerate(reader, start=2):
        where = f"{STATEWIDE_FILE} line {i}"
        program = r["program"] or ""
        if program != STATEWIDE_PROGRAM:
            if _NAMES_SNAP.search(program):
                raise ParseError(f"{where}: program {program!r} names SNAP and is not {STATEWIDE_PROGRAM!r}")
            continue
        month = r["year_month"] or ""
        if not _YEAR_MONTH.fullmatch(month):
            raise ParseError(f"{where}: {month!r} is not a month")
        count = printed_int(r["active_recipients"] or "")
        if not count:  # None, not a whole number; or 0, a count under five, which a state's SNAP is not
            raise ParseError(f"{where} {month}: SNAP count {r['active_recipients']!r} is not a positive whole number")
        if month in out:
            raise ParseError(f"{where}: {month} has a second SNAP row")
        out[month] = count
    if not out:
        raise ParseError(f"{STATEWIDE_FILE}: no {STATEWIDE_PROGRAM} rows")
    return out


def statewide_checks(data: bytes, statewide: bytes) -> list[Check]:
    """The statewide check for every month of the town file, each month's figures with it, read
    without the rest of the parse: `parse ct` prints the margins. Raises as parse_csv does."""
    return _check(_snap_cells(data), parse_statewide(statewide))


def _check(cells: dict[str, dict[tuple[str, str], int]], figures: dict[str, int]) -> list[Check]:
    checks = []
    for month in sorted(cells):
        counts = cells[month].values()
        if month not in figures:
            raise ParseError(f"{month}: {STATEWIDE_FILE} has no {STATEWIDE_PROGRAM} figure for the month, so the town file cannot be checked against it")
        c = Check(month, figures[month], sum(counts), sum(1 for n in counts if n == 0))
        if not c.holds:
            lo, hi = c.bounds
            raise ParseError(
                f"{month}: {STATEWIDE_FILE}'s SNAP figure {c.statewide:,} less the printed TP09 and TBA counts ({c.printed:,}) "
                f"is {c.gap:,}, outside {lo} to {hi}, one to four for each of the {c.zeros} cells printed 0: TBA may be "
                f"inside TP09, or the two files are of different refreshes"
            )
        checks.append(c)
    return checks


def _snap_cells(data: bytes) -> dict[str, dict[tuple[str, str], int]]:
    """month -> (toa, printed name) -> count, for every TP09 and TBA row from FIRST_MONTH, with the
    row-level refusals. Names are checked against the crosswalk by parse_csv."""
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if reader.fieldnames != EXPECTED_HEADER:
        raise ParseError(f"header changed: {reader.fieldnames}")
    out: dict[str, dict[tuple[str, str], int]] = defaultdict(dict)
    for i, r in enumerate(reader, start=2):
        where = f"line {i}"
        toa, description = r["toa"], r["description"]
        if toa in SNAP_TYPES or _NAMES_SNAP.search(description or ""):
            if SNAP_TYPES.get(toa) != description:
                raise ParseError(f"{where}: type of assistance {toa!r} {description!r} names SNAP and is not one this parser knows")
        if toa not in SNAP_TYPES:
            continue
        if not _YEAR.fullmatch(r["year"]) or not _MONTH.fullmatch(r["month"]):
            raise ParseError(f"{where}: year {r['year']!r} month {r['month']!r} is not a month")
        month = f"{r['year']}-{int(r['month']):02d}"
        name = r["township"]
        count = printed_int(r["count"])
        if count is None:
            raise ParseError(f"{where} {month} {name}: {toa} count is not a non-negative integer: {r['count']!r}")
        if month < FIRST_MONTH:
            continue
        if (toa, name) in out[month]:
            raise ParseError(f"{where}: duplicate town-month ({name}, {month}, {toa})")
        out[month][(toa, name)] = count
    return out


def parse_csv(data: bytes, *, vintage: str, raw_sha256: str, statewide: Statewide, crosswalk_path: Path | None = None) -> list[StateRow]:
    """data: the town CSV as the portal served it (the archive holds it gzipped; the caller unzips).
    statewide: the statewide CSV, which gives `ct:state` and the check every month must pass."""
    try:
        towns: dict[str, Region] = load_ct_crosswalk(crosswalk_path)
    except CrosswalkError as e:
        raise ParseError(f"town crosswalk: {e}") from e
    clash = sorted(set(towns) & set(NO_PLACE_UNITS))
    if clash:
        raise ParseError(f"the Census file has a town named {clash}")

    cells = _snap_cells(data)
    for month, by in cells.items():
        for _, name in by:
            if name not in towns and name not in NO_PLACE_UNITS:
                raise ParseError(f"{month}: {name!r} is not a town in the Census file, {OUT_OF_STATE!r} or {UNKNOWN!r}")
    months = sorted(m for m, by in cells.items() if any(toa == SNAP_TOA for toa, _ in by))
    if not months:
        raise ParseError(f"no {SNAP_TOA} rows from {FIRST_MONTH}")
    if months[0] != FIRST_MONTH:
        raise ParseError(f"the file's first month is {months[0]}, expected {FIRST_MONTH}")
    for before, after in zip(months, months[1:]):
        if after != _next_month(before):
            raise ParseError(f"no rows between {before} and {after}")
    stray = sorted(set(cells) - set(months))
    if stray:
        raise ParseError(f"{stray[0]}: {TBA_TOA} rows in a month with no {SNAP_TOA} rows")
    required = set(towns) | {OUT_OF_STATE}
    for month in months:
        missing = sorted(required - {name for toa, name in cells[month] if toa == SNAP_TOA})
        if missing:
            raise ParseError(f"{month}: no row for {missing[:5]}{' ...' if len(missing) > 5 else ''} ({len(missing)} missing)")

    checks = {c.month: c for c in _check(cells, parse_statewide(statewide.data))}

    region_names = {r.county_fips: r.name for r in towns.values()}
    rows: list[StateRow] = []

    def emit(month: str, unit_id: str, name: str, county_fips: str | None, value: int | None, flags: tuple[str, ...],
             of: tuple[str, str] = (vintage, raw_sha256)) -> None:
        rows.append(
            StateRow(
                state_fips=STATE_FIPS, county_fips=county_fips, source_unit_id=unit_id, source_unit_name=name, month=month,
                measure="persons", value=value, flags=flags, source_id=SOURCE_ID, vintage=of[0], raw_sha256=of[1],
            )
        )

    for month in months:
        by_name: dict[str, list[int]] = defaultdict(list)  # printed name -> its TP09 and TBA counts
        for (_, name), count in cells[month].items():
            by_name[name].append(count)
        sums: dict[str, int] = defaultdict(int)
        short: set[str] = set()
        for town, region in towns.items():
            sums[region.county_fips] += sum(by_name[town])
            if 0 in by_name[town]:
                short.add(region.county_fips)
        for fips in sorted(region_names):
            emit(month, f"{SOURCE_ID}:{fips}", region_names[fips], fips, sums[fips],
                 ("derived", OMITS_FLAG) if fips in short else ("derived",))
        for name, unit_id in NO_PLACE_UNITS.items():
            printed = by_name.get(name, [])
            if not printed:
                emit(month, unit_id, name, None, None, ("not_reported",))
            elif not any(printed):
                emit(month, unit_id, name, None, None, ("suppressed",))
            else:
                emit(month, unit_id, name, None, sum(printed), (OMITS_FLAG,) if 0 in printed else ())
        emit(month, STATE_UNIT_ID, STATE_NAME, None, checks[month].statewide, ("state_total",),
             of=(statewide.vintage, statewide.raw_sha256))
    return rows
