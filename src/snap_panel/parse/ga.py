"""Parse Georgia's county SNAP table: the DHS "Office of Family Independence Data" Power BI report.

One archived response holds the whole table (fetch/ga.py has the query): one
row for each of the 159 counties in each month from October 2017, in Power
BI's compressed DSR form, which `parse/sd.py` `decode_dsr` reads. Each row
carries the county's name, the calendar fields, the measures, and `rows`,
the count of the table's rows behind it.

Measures: `households` (the table's `CountOfCase_Ct`, which the report
labels "Households Receiving SNAP") and `benefits_usd` (`Issuance`, whole
dollars). The table has no count of persons at any level, so Georgia is the
one panel state without one (docs/sources/ga.md). The statewide
per-household figure and the six applications and renewals columns are in
the archived response and are not read (decided 2026-12-03).

The benefit month is the table's own `Year` and `Month` (an English month
name). The report's month dimension holds the state fiscal year where a
calendar year is expected, so the row's other calendar fields are checked
against the month read: `SFY` (July to June, named for the year it ends
in), `SFY Qtr` ("2026 Q1") and `MonthYear` (the fiscal year and the month's
place in it, 202601 for July 2025).

Months are emitted from FIRST_MONTH, October 2019, where FNA's state series
starts (decided 2026-12-03); the two fiscal years before it stay in the
archive. Counties map one to one onto Census counties; the table prints
"Dekalb" for DeKalb. It has no statewide row and none is emitted.

Two defects are named, and the table is refused when it no longer shows
them or shows another:

- ABSENT_MONTHS. April 2023 has no row for any county. Every county gets a
  null row flagged `not_reported` for each measure.
- COPIED_ISSUANCE. In December 2021 and May 2024 every county's issuance
  equals the month before's to the dollar while its households differ. The
  later month is taken as the copy: its `benefits_usd` is null with
  `source_defect`.

Refused: an error or incomplete result, or columns other than the query's;
a county-month built from more than one row of the table, or appearing
twice; a name that is not a Georgia county; a month name or year that is
not one; calendar fields that disagree with the month; a count that is not
a whole number; a month with a county missing; a month absent that is not
named, or a named one that is present; a table that starts after
FIRST_MONTH; and a repeat of issuance that is not named, or a named one
that no longer repeats.
"""

from __future__ import annotations

import json
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.fetch.ga import SELECT_NAMES
from snap_panel.parse.common import ParseError, StateRow
from snap_panel.parse.sd import _whole, decode_dsr

SOURCE_ID = "ga"
STATE_FIPS = "13"
FIRST_MONTH = "2019-10"  # FNA's first month in fns_state_monthly; the table itself starts in October 2017
MEASURES = ("households", "benefits_usd")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
PRINTED_AS = {"Dekalb": "DeKalb"}  # the table's spelling -> the Census name
ABSENT_MONTHS = ("2023-04",)  # in no county's rows
COPIED_ISSUANCE = ("2021-12", "2024-05")  # every county's issuance equals the month before's


def _counties(county_codes_path: Path | None) -> dict[str, str]:
    """The table's county name -> five-digit FIPS, for Georgia's 159 counties."""
    census = {name: c.county_fips for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}
    for printed, name in PRINTED_AS.items():
        census[printed] = census.pop(name)
    return census


def _next(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def _month(r: dict[str, object], where: str) -> str:
    """YYYY-MM from the row's Year and Month, after checking its fiscal fields say the same month."""
    year, name = r["year"], r["month"]
    if isinstance(year, bool) or not isinstance(year, int) or not 2000 <= year <= 2100:
        raise ParseError(f"{where}: Year {year!r} is not a calendar year")
    if name not in MONTHS:
        raise ParseError(f"{where}: Month {name!r} is not a month name")
    m = MONTHS.index(name) + 1
    sfy = year + (m >= 7)  # the fiscal year runs July to June and is named for the year it ends in
    place = (m - 7) % 12 + 1  # July is the fiscal year's first month
    expected = {"sfy": sfy, "sfy_qtr": f"{sfy} Q{(place - 1) // 3 + 1}", "month_year": sfy * 100 + place}
    got = {k: r[k] for k in expected}
    if got != expected:
        raise ParseError(f"{where}: {name} {year} should carry {expected}, the row has {got}")
    return f"{year:04d}-{m:02d}"


def parse(
    data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, first_month: str = FIRST_MONTH,
    label: str = "ga querydata",
) -> list[StateRow]:
    """Households and benefit dollars for the 159 counties, every month from `first_month` to the table's last."""
    counties = _counties(county_codes_path)
    cells: dict[str, dict[str, tuple[int, int]]] = {}  # month -> county name -> (households, issuance)
    for n, r in enumerate(decode_dsr(json.loads(data), label, SELECT_NAMES)):
        if set(r) != set(SELECT_NAMES):
            raise ParseError(f"{label} row {n}: columns {sorted(r)}, expected {sorted(SELECT_NAMES)}")
        name = r["county"]
        if name not in counties:
            raise ParseError(f"{label} row {n}: {name!r} is not a Georgia county")
        month = _month(r, f"{label} row {n} {name}")
        where = f"{label} {month} {name}"
        if r["rows"] != 1:
            raise ParseError(f"{where}: built from {r['rows']!r} rows of the table, expected one")
        if name in cells.setdefault(month, {}):
            raise ParseError(f"{where}: appears twice")
        cells[month][name] = (_whole(r["households"], f"{where} households"), _whole(r["benefits_usd"], f"{where} benefits_usd"))
    if not cells:
        raise ParseError(f"{label}: no rows")

    first, last = min(cells), max(cells)
    if first > first_month:
        raise ParseError(f"{label}: the table starts at {first}, after {first_month}; the months before it are in an earlier capture only")
    calendar = []
    month = first
    while month <= last:
        calendar.append(month)
        month = _next(month)
    absent = [m for m in calendar if m not in cells]
    if sorted(absent) != sorted(ABSENT_MONTHS):
        raise ParseError(f"{label}: months {first}..{last} with no rows are {absent}, expected {list(ABSENT_MONTHS)}")
    for month, by_county in cells.items():
        missing = sorted(set(counties) - set(by_county))
        if missing:
            raise ParseError(f"{label} {month}: counties missing: {missing}")
    copied = [
        m for prev, m in zip(calendar, calendar[1:])
        if prev in cells and m in cells and all(cells[m][c][1] == cells[prev][c][1] for c in counties)
    ]
    if copied != sorted(COPIED_ISSUANCE):
        raise ParseError(f"{label}: months whose issuance repeats the month before's in every county are {copied}, expected {sorted(COPIED_ISSUANCE)}")

    out: list[StateRow] = []
    for month in calendar:
        if month < first_month:
            continue
        for name, fips in sorted(counties.items()):
            if month in ABSENT_MONTHS:
                values, flags = (None, None), (("not_reported",), ("not_reported",))
            else:
                households, usd = cells[month][name]
                values = (households, None if month in COPIED_ISSUANCE else usd)
                flags = ((), ("source_defect",) if month in COPIED_ISSUANCE else ())
            out += [
                StateRow(STATE_FIPS, fips, f"{SOURCE_ID}:{fips}", name, month, measure, v, f, SOURCE_ID, vintage, raw_sha256)
                for measure, v, f in zip(MEASURES, values, flags)
            ]
    return out
