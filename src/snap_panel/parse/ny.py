"""Parse the archived data.ny.gov SNAP caseload CSV into long rows.

One CSV row (district-month) becomes nine measures: total, TA and non-TA each
for households, persons and benefits. Totals are checked against TA + non-TA
and flagged `component_mismatch` if they differ.

Counts are bare integers in the vintages archived to October 2026 and grouped
in threes ("16,746") from December 2026, when the fetcher moved to the
portal's new export (fetch/socrata.py); both are read.

Refused: a changed header, a duplicate district-month, a non-integer, no
rows, and a county no district in the file covers (the crosswalk's check).
A month that lacks a district the file has in other months is a partial
month, as AGENTS.md's grid rule says: the absent district gets null
`not_reported` rows, every row of the month carries `partial_month` (so
reconciliation sums what is there and marks it `fns_partial` instead of
comparing), and one stderr line names the month and the districts, the
partial-month pattern Indiana uses.
"""

from __future__ import annotations

import csv
import io
import sys
from dataclasses import replace
from pathlib import Path

from snap_panel.crosswalk.ny import District, STATE_FIPS, build_ny_crosswalk, normalise_code
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "ny"
PARTIAL_FLAG = "partial_month"  # validate/reconcile.py reads it

EXPECTED_HEADER = [
    "Year", "Month", "Month Code", "District Code", "District",
    "Total SNAP Households", "Total SNAP Persons", "Total SNAP Benefits",
    "Temporary Assistance SNAP Households", "Temporary Assistance SNAP Persons", "Temporary Assistance SNAP Benefits",
    "Non-Temporary Assistance SNAP Households", "Non-Temporary Assistance SNAP Persons", "Non-Temporary Assistance SNAP Benefits",
]

# column name -> (measure, component); component is 'total', 'ta' or 'non_ta'
MEASURE_COLUMNS = {
    "Total SNAP Households": ("households", "total"),
    "Total SNAP Persons": ("persons", "total"),
    "Total SNAP Benefits": ("benefits_usd", "total"),
    "Temporary Assistance SNAP Households": ("households", "ta"),
    "Temporary Assistance SNAP Persons": ("persons", "ta"),
    "Temporary Assistance SNAP Benefits": ("benefits_usd", "ta"),
    "Non-Temporary Assistance SNAP Households": ("households", "non_ta"),
    "Non-Temporary Assistance SNAP Persons": ("persons", "non_ta"),
    "Non-Temporary Assistance SNAP Benefits": ("benefits_usd", "non_ta"),
}


def measure_name(measure: str, component: str) -> str:
    return measure if component == "total" else f"{measure}_{component}"


def _int(cell: str, where: str) -> int | None:
    cell = cell.strip()
    if cell == "":
        return None
    value = printed_int(cell)
    if value is None:
        raise ParseError(f"{where}: non-integer value {cell!r}")
    return value


def district_names(data: bytes) -> dict[int, str]:
    names: dict[int, str] = {}
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        code = normalise_code(row["District Code"])
        name = row["District"].strip()
        if names.setdefault(code, name) != name:
            raise ParseError(f"district code {code} has two names: {names[code]!r} and {name!r}")
    return names


def parse_csv(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != EXPECTED_HEADER:
        raise ParseError(f"header changed: {reader.fieldnames}")
    xwalk: dict[int, District] = build_ny_crosswalk(district_names(data), county_codes_path)
    rows: list[StateRow] = []
    seen: set[tuple[int, str]] = set()
    for i, r in enumerate(reader, start=2):
        code = normalise_code(r["District Code"])
        d = xwalk[code]
        month = f"{int(r['Year']):04d}-{int(r['Month Code']):02d}"
        key = (code, month)
        if key in seen:
            raise ParseError(f"line {i}: duplicate district-month {key}")
        seen.add(key)
        values = {col: _int(r[col], f"line {i} {col}") for col in MEASURE_COLUMNS}
        for col, (measure, component) in MEASURE_COLUMNS.items():
            flags: list[str] = []
            v = values[col]
            if v is None:
                flags.append("suppressed")
            elif component == "total":
                ta = values[[c for c, (m, k) in MEASURE_COLUMNS.items() if m == measure and k == "ta"][0]]
                nta = values[[c for c, (m, k) in MEASURE_COLUMNS.items() if m == measure and k == "non_ta"][0]]
                if ta is not None and nta is not None and ta + nta != v:
                    flags.append("component_mismatch")
            rows.append(
                StateRow(
                    state_fips=STATE_FIPS,
                    county_fips=d.county_fips,
                    source_unit_id=f"ny:{code}",
                    source_unit_name=d.name,
                    month=month,
                    measure=measure_name(measure, component),
                    value=v,
                    flags=tuple(flags),
                    source_id=SOURCE_ID,
                    vintage=vintage,
                    raw_sha256=raw_sha256,
                )
            )
    if not rows:
        raise ParseError("no rows parsed")
    districts: dict[str, set[int]] = {}
    for code, month in seen:
        districts.setdefault(month, set()).add(code)
    every = set(xwalk)
    partial: dict[str, set[int]] = {m: every - d for m, d in districts.items() if every - d}
    if not partial:
        return rows
    # A month short of a district the file has elsewhere: the panel's grid stays complete
    # with a null not_reported row per absent district and measure, and the month is
    # partial on every row, which reconciliation reads as "do not compare".
    rows = [replace(r, flags=r.flags + (PARTIAL_FLAG,)) if r.month in partial else r for r in rows]
    for month in sorted(partial):
        names = ", ".join(f"{xwalk[c].name} ({c})" for c in sorted(partial[month]))
        print(f"ny: month {month} lacks {len(partial[month])} district(s): {names}; partial month, null not_reported rows added", file=sys.stderr)
        for code in sorted(partial[month]):
            d = xwalk[code]
            for measure, component in MEASURE_COLUMNS.values():
                rows.append(
                    StateRow(
                        state_fips=STATE_FIPS,
                        county_fips=d.county_fips,
                        source_unit_id=f"ny:{code}",
                        source_unit_name=d.name,
                        month=month,
                        measure=measure_name(measure, component),
                        value=None,
                        flags=("not_reported", PARTIAL_FLAG),
                        source_id=SOURCE_ID,
                        vintage=vintage,
                        raw_sha256=raw_sha256,
                    )
                )
    return rows
