"""Parse the archived data.pa.gov SNAP individuals and dollars CSV (kd9x-cq7y).

One row per county per month, long format, plus a `Statewide` row (County
Code 00, FIPS County Code 000) in every month: 68 rows a month. The export's
rows are unordered; they are sorted here. Rows before January 2023 are not
read (the panel's window). Each kept row gives two measures:

    SNAP Individuals  -> persons        ("deemed eligible", adults and children)
    SNAP Dollars      -> benefits_usd   (benefits issued for the month, whole dollars)

There are no households in this source (docs/sources/pa.md section 4).

The vintages archived to October 2026 print bare integers; from December 2026,
when the fetcher moved to the portal's new export (fetch/socrata.py), counts
are grouped in threes ("7,997") and dollars carry a "$" ("$1,330,807"). Both
are read; a "$" on a count is refused.

Counties map to FIPS through crosswalk.pa, which checks the printed FIPS code
and name against the Census list. The Statewide row is unit `pa:state` with
county_fips None and flag `state_total`, and its measures get
`component_mismatch` when the 67 counties do not sum to it (they do in every
month from January 2023 to August 2026).

January 2024 dollars are wrong in the open data and are not used: every
county's and the state's `benefits_usd` that month is null with the flag
`source_defect` (decided 2026-10-13). The dataset has $165,131,072 statewide,
where December 2023 has $365.7 million, February 2024 $359.5 million, DHS's
own historical workbook $367.3 million for January 2024 and FNA $363.6
million; 55 of 67 counties are low, Warren at a twentieth of its usual
figure. Persons that month are sound and are kept. So that a repeat is caught
rather than reconciled away, the parser raises if any other month's statewide
dollars fall below half of the month before; and if January 2024 itself no
longer looks broken (a later vintage corrected it), it raises too, so the
null is lifted on purpose rather than kept over good data.

Refused: a changed header, a month with other than 68 rows, a repeated
county-month, a blank or non-integer count, a `Date` that disagrees with
`Calendar Year` and `Month`, and a county the Census list does not know.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from pathlib import Path

from snap_panel.crosswalk.pa import CrosswalkError, N_COUNTIES, STATE_FIPS, build_pa_crosswalk
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "pa"
STATE_UNIT_ID = "pa:state"
STATE_CODE = "00"
STATE_NAME = "Statewide"
FIRST_MONTH = "2023-01"
ROWS_PER_MONTH = N_COUNTIES + 1

EXPECTED_HEADER = [
    "State Name", "FIPS State Code", "Calendar Year", "Month", "Month Name", "Date",
    "County Code", "FIPS County Code", "County Name", "SNAP Individuals", "SNAP Dollars",
    "State Fiscal Year", "Latitude", "Longitude", "Georeferenced Latitude & Longitude",
]
MEASURE_COLUMNS = {"SNAP Individuals": "persons", "SNAP Dollars": "benefits_usd"}

# month -> measures the open data has wrong; their rows are null with DEFECT_FLAG.
DEFECT_FLAG = "source_defect"
KNOWN_DEFECTS: dict[str, frozenset[str]] = {"2024-01": frozenset({"benefits_usd"})}


def _int(cell: str, where: str, *, dollars: bool = False) -> int:
    value = printed_int(cell.strip(), dollars=dollars)
    if value is None:
        raise ParseError(f"{where}: not a non-negative integer: {cell!r}")
    return value


def _previous_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def _check_statewide_dollars(state_dollars: dict[str, int]) -> None:
    """Raise on a month whose statewide dollars are under half the month before,
    and on a known defect month that no longer is one."""
    for month in sorted(state_dollars):
        prev = _previous_month(month)
        if prev not in state_dollars or "benefits_usd" in KNOWN_DEFECTS.get(prev, ()):
            continue
        low = state_dollars[month] * 2 < state_dollars[prev]
        known = "benefits_usd" in KNOWN_DEFECTS.get(month, ())
        if low and not known:
            raise ParseError(
                f"{month}: statewide SNAP Dollars {state_dollars[month]:,} are under half of {prev}'s "
                f"{state_dollars[prev]:,}; a defect like January 2024's? Check it and add it to KNOWN_DEFECTS"
            )
        if known and not low:
            raise ParseError(
                f"{month}: statewide SNAP Dollars {state_dollars[month]:,} no longer look defective against "
                f"{prev}'s {state_dollars[prev]:,}; the open data may be corrected, so review KNOWN_DEFECTS"
            )


def parse_csv(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if reader.fieldnames != EXPECTED_HEADER:
        raise ParseError(f"header changed: {reader.fieldnames}")

    # month -> code -> (fips3, name, {measure: value})
    by_month: dict[str, dict[str, tuple[str, str, dict[str, int]]]] = defaultdict(dict)
    printed: dict[str, tuple[str, str]] = {}
    for i, r in enumerate(reader, start=2):
        where = f"line {i}"
        if r["State Name"] != "PA" or r["FIPS State Code"] != STATE_FIPS:
            raise ParseError(f"{where}: state {r['State Name']!r} {r['FIPS State Code']!r}, expected PA 42")
        year, mon = _int(r["Calendar Year"], f"{where} Calendar Year"), _int(r["Month"], f"{where} Month")
        if not 1 <= mon <= 12:
            raise ParseError(f"{where}: Month {mon} out of range")
        month = f"{year:04d}-{mon:02d}"
        if r["Date"] != f"{mon:02d}/{year:04d}":
            raise ParseError(f"{where}: Date {r['Date']!r} disagrees with {month}")
        if month < FIRST_MONTH:
            continue
        code, fips3, name = r["County Code"], r["FIPS County Code"], r["County Name"]
        if code in by_month[month]:
            raise ParseError(f"{where}: duplicate county-month ({code} {name}, {month})")
        if printed.setdefault(code, (fips3, name)) != (fips3, name):
            raise ParseError(f"{where}: county code {code} is {(fips3, name)}, elsewhere {printed[code]}")
        values = {m: _int(r[col], f"{where} {month} {name} {col}", dollars=m == "benefits_usd") for col, m in MEASURE_COLUMNS.items()}
        by_month[month][code] = (fips3, name, values)

    if not by_month:
        raise ParseError(f"no rows from {FIRST_MONTH}")
    for month, units in sorted(by_month.items()):
        if len(units) != ROWS_PER_MONTH:
            raise ParseError(f"{month}: {len(units)} rows, expected {ROWS_PER_MONTH} (67 counties and Statewide)")
    if printed.pop(STATE_CODE, None) != ("000", STATE_NAME):
        raise ParseError(f"county code {STATE_CODE} is not the {STATE_NAME!r} row with FIPS 000")
    try:
        xwalk = build_pa_crosswalk(printed, county_codes_path)
    except CrosswalkError as e:
        raise ParseError(str(e)) from e

    _check_statewide_dollars({m: u[STATE_CODE][2]["benefits_usd"] for m, u in by_month.items()})

    rows: list[StateRow] = []
    for month, units in sorted(by_month.items()):
        defective = KNOWN_DEFECTS.get(month, frozenset())
        county_sums = {m: sum(v[2][m] for c, v in units.items() if c != STATE_CODE) for m in MEASURE_COLUMNS.values()}
        for code in sorted(units):
            _, name, values = units[code]
            is_state = code == STATE_CODE
            for measure in MEASURE_COLUMNS.values():
                flags: list[str] = ["state_total"] if is_state else []
                value: int | None = values[measure]
                if measure in defective:
                    value = None
                    flags.append(DEFECT_FLAG)
                elif is_state and value != county_sums[measure]:
                    flags.append("component_mismatch")
                rows.append(
                    StateRow(
                        state_fips=STATE_FIPS,
                        county_fips=None if is_state else xwalk[code].county_fips,
                        source_unit_id=STATE_UNIT_ID if is_state else f"{SOURCE_ID}:{code}",
                        source_unit_name=name,
                        month=month,
                        measure=measure,
                        value=value,
                        flags=tuple(flags),
                        source_id=SOURCE_ID,
                        vintage=vintage,
                        raw_sha256=raw_sha256,
                    )
                )
    return rows
