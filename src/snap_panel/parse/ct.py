"""Parse the archived data.ct.gov "People Served by Town and Type of Assistance" CSV (g7bd-zbqw).

The file is long, one row per year, month, type of assistance (`toa`) and
town, for every program the Department of Social Services runs. SNAP is the
rows whose `toa` is `TP09`, "SNAP - Supplemental Nutritional Assistance
Program - Federal"; their `count` is persons, the "active recipients who
received benefits" in the month. No households and no dollars are published
by town (docs/sources/ct.md section 4).

The source's unit is the town: 169 of them in every month, plus `Out of
State` in every month and `Unknown` in some. It prints no county and no
region. The panel's units are the nine planning regions, Census's county
equivalents for Connecticut (decided 2026-12-03), so each region's persons
are computed here and flagged `derived`:

    persons(region) = the sum of `count` over the region's towns

with each town's region read from the Census file `crosswalk.ct` parses,
never from a list in this code. The towns themselves are not units; their
figures stay in the archived file. Two more units have no county:

    ct:out_of_state   `Out of State`, as printed
    ct:unknown        `Unknown`, null in every month so far: `suppressed`
                      where the file prints 0, `not_reported` in the months
                      it prints no such row

The source prints 0 for a count under five ("a count of zero is used for
counts less than five"), so a 0 is a withheld count: a 0 on `Out of State`
or `Unknown` is null with `suppressed`. A town printed as 0 is left out of
its region's sum, and the region keeps the sum of the towns printed and
carries `omits_withheld` as well as `derived`, as Massachusetts's counties
do (flag and keep, decided 2026-12-03): the region is short by up to four
people for each such town. The file has no other column and no other mark,
so a town with no recipients at all cannot be told from one with one to
four; both are 0 and both are treated as withheld. No town has printed 0 so
far (the smallest is Union, 5 in July 2026 and 6 since).

The file is replaced whole each month, and the Department refreshes the
newest three months as it goes. Those months carry no flag (decided
2026-12-03); each archived copy is a vintage.

`TBA`, "SNAP TBA - Transitional Benefits Alternative", is a second, small
SNAP code (190 persons statewide in July 2025, 20 of its 33 town cells
withheld). It is not read. Its recipients receive SNAP and FNA counts them;
a recipient in two types of assistance is counted in both, and whether TP09
and TBA overlap is not confirmed, though the statewide figures suggest TBA is
additional. Whether to add it is open (docs/sources/ct.md section 4).

The copies archived from December 2026 come from the portal's export
(fetch/ct.py), which quotes every field and groups counts in threes
("37,825"); the address used before printed bare integers. Both are read.

Refused: a changed header; a `toa` or description that names SNAP and is not
one of the two known pairs; a TP09 row whose year, month or count is not a
whole number of the expected shape; a repeated town-month; a name that is
neither a town in the Census file, `Out of State` nor `Unknown`; a month
missing a town or `Out of State`; a file that does not start in January
2023 or skips a month. `parse ct` also refuses a copy whose last month is
earlier than the last month of the copy archived before it: the export
orders months as text (2023-1, 2023-10, 2023-11, 2023-12, 2023-2, ...), so a
file cut cleanly after a block still starts in January 2023 with no gap.
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from pathlib import Path

from snap_panel.crosswalk.ct import CrosswalkError, Region, STATE_FIPS, load_ct_crosswalk
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "ct"
FIRST_MONTH = "2023-01"

EXPECTED_HEADER = ["year", "month", "toa", "township", "description", "count"]
SNAP_TOA = "TP09"
# toa -> description, for every type of assistance that is SNAP
SNAP_TYPES = {
    SNAP_TOA: "SNAP - Supplemental Nutritional Assistance Program - Federal",
    "TBA": "SNAP TBA - Transitional Benefits Alternative",
}
OUT_OF_STATE = "Out of State"
UNKNOWN = "Unknown"
# printed name -> unit id, for the rows that are no town
OMITS_FLAG = "omits_withheld"  # a region one of whose towns is printed as 0, a count under five withheld
NO_PLACE_UNITS = {OUT_OF_STATE: "ct:out_of_state", UNKNOWN: "ct:unknown"}

_YEAR = re.compile(r"[0-9]{4}")
_MONTH = re.compile(r"[1-9]|1[0-2]")
_NAMES_SNAP = re.compile(r"SNAP|Supplemental Nutrition", re.IGNORECASE)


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


def parse_csv(data: bytes, *, vintage: str, raw_sha256: str, crosswalk_path: Path | None = None) -> list[StateRow]:
    """data: the CSV as the portal served it (the archive holds it gzipped; the caller unzips)."""
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if reader.fieldnames != EXPECTED_HEADER:
        raise ParseError(f"header changed: {reader.fieldnames}")
    try:
        towns: dict[str, Region] = load_ct_crosswalk(crosswalk_path)
    except CrosswalkError as e:
        raise ParseError(f"town crosswalk: {e}") from e
    clash = sorted(set(towns) & set(NO_PLACE_UNITS))
    if clash:
        raise ParseError(f"the Census file has a town named {clash}")

    by_month: dict[str, dict[str, int]] = defaultdict(dict)  # month -> printed name -> count
    withheld: dict[str, set[str]] = defaultdict(set)  # month -> the towns printed as 0, a count under five
    for i, r in enumerate(reader, start=2):
        where = f"line {i}"
        toa, description = r["toa"], r["description"]
        if toa in SNAP_TYPES or _NAMES_SNAP.search(description or ""):
            if SNAP_TYPES.get(toa) != description:
                raise ParseError(f"{where}: type of assistance {toa!r} {description!r} names SNAP and is not one this parser knows")
        if toa != SNAP_TOA:
            continue
        if not _YEAR.fullmatch(r["year"]) or not _MONTH.fullmatch(r["month"]):
            raise ParseError(f"{where}: year {r['year']!r} month {r['month']!r} is not a month")
        month = f"{r['year']}-{int(r['month']):02d}"
        name = r["township"]
        count = printed_int(r["count"])
        if count is None:
            raise ParseError(f"{where} {month} {name}: count is not a non-negative integer: {r['count']!r}")
        if month < FIRST_MONTH:
            continue
        if name not in towns and name not in NO_PLACE_UNITS:
            raise ParseError(f"{where} {month}: {name!r} is not a town in the Census file, {OUT_OF_STATE!r} or {UNKNOWN!r}")
        if name in by_month[month]:
            raise ParseError(f"{where}: duplicate town-month ({name}, {month})")
        if count == 0 and name in towns:
            withheld[month].add(name)
        by_month[month][name] = count

    if not by_month:
        raise ParseError(f"no {SNAP_TOA} rows from {FIRST_MONTH}")
    months = sorted(by_month)
    if months[0] != FIRST_MONTH:
        raise ParseError(f"the file's first month is {months[0]}, expected {FIRST_MONTH}")
    for before, after in zip(months, months[1:]):
        if after != _next_month(before):
            raise ParseError(f"no rows between {before} and {after}")
    required = set(towns) | {OUT_OF_STATE}
    for month in months:
        missing = sorted(required - set(by_month[month]))
        if missing:
            raise ParseError(f"{month}: no row for {missing[:5]}{' ...' if len(missing) > 5 else ''} ({len(missing)} missing)")

    region_names = {r.county_fips: r.name for r in towns.values()}
    rows: list[StateRow] = []

    def emit(month: str, unit_id: str, name: str, county_fips: str | None, value: int | None, flags: tuple[str, ...]) -> None:
        rows.append(
            StateRow(
                state_fips=STATE_FIPS, county_fips=county_fips, source_unit_id=unit_id, source_unit_name=name, month=month,
                measure="persons", value=value, flags=flags, source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
            )
        )

    for month in months:
        printed = by_month[month]
        sums: dict[str, int] = defaultdict(int)
        for town, region in towns.items():
            sums[region.county_fips] += printed[town]
        short = {towns[t].county_fips for t in withheld.get(month, ())}
        for fips in sorted(region_names):
            emit(month, f"{SOURCE_ID}:{fips}", region_names[fips], fips, sums[fips],
                 ("derived", OMITS_FLAG) if fips in short else ("derived",))
        for name, unit_id in NO_PLACE_UNITS.items():
            if name not in printed:
                emit(month, unit_id, name, None, None, ("not_reported",))
            elif printed[name] == 0:
                emit(month, unit_id, name, None, None, ("suppressed",))
            else:
                emit(month, unit_id, name, None, printed[name], ())
    return rows
