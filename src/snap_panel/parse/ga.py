"""Parse Georgia's county SNAP table: the DHS "Office of Family Independence Data" Power BI report.

One archived response holds the whole table (fetch/ga.py has the query): one
row for each of the 159 counties in each month from October 2017, in Power
BI's compressed DSR form, which `parse/sd.py` `decode_dsr` reads. Each row
carries the county's name, the calendar fields, the measures, and `rows`,
the count of the table's rows behind it.

Measures: `households` (the table's `CountOfCase_Ct`, which the report
labels "Households Receiving SNAP") and `benefits_usd` (`Issuance`, whole
dollars). The table has no count of persons at any level, so Georgia is the
one panel state without one (docs/sources/ga.md). The six applications and
renewals columns are in the archived response and are not read (decided
2026-12-03). The statewide per-household figure (`PerHousehold`, read as
`per_household`) is read as a check on the dollars (below). It is never
emitted, and no dollar value is built from it.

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
- COPIED_ISSUANCE. In November and December 2021, and again in April and
  May 2024, every county prints the same dollars in both months, while its
  households differ (in all 159 counties in 2021, in 157 in 2024). The
  table's per-household figure tells which month of a pair the dollars
  belong to. It is one statewide figure, the same on every county's row of
  a month, and in 77 of the 80 months from October 2019 it fits the month's
  statewide dollars over its statewide households (below). In each pair one
  month fits and the other does not: November 2021 fits (the dollars give
  $497.18 a household, the figure is 497) and December 2021 does not
  ($486.64 against 495); May 2024 fits ($382.61 against 383) and April 2024
  does not ($388.27 against 381). So December 2021 holds November's dollars
  and April 2024 holds May's. That is inferred, on the reading that the
  figure was computed from the dollars the agency meant to print; the two
  copies' figures are not their neighbors' (495 beside 497 and 493, 381
  beside 379 and 383), so they were computed from dollars the table does
  not print. A month's dollars fit the figure of the month beside it by
  chance in 1 of 144 tries. Only the copy is null with `source_defect`,
  `benefits_usd` in December 2021 and April 2024 in every county; November
  2021 and May 2024 keep the dollars the table prints (decided 2026-12-04).
  FNA's dollars are silent on both pairs (docs/sources/ga.md).

"Fits" depends on the figure's form. From October 2019 the table prints it
as a whole number of dollars in 68 months, 65 of them the ratio rounded to
the nearest dollar (the other three are the misses), and unrounded in 12
(October 2019 to March 2020, January to March 2023, April to June 2025),
each within $0.00054 of the ratio. The parser tells the forms apart by
value: a figure with no fractional part is taken as rounded to the dollar
and fits when it is within half a dollar of the ratio, computed exactly; at
an exact half both neighboring dollars fit, since no month shows which way
the report rounds a half. Any other figure is taken as unrounded and fits
when it is within a cent. The copies miss by $8.36 (December 2021) and
$7.27 (April 2024).

For each named pair exactly one month must fit, and the one that does not
must be the one named as the copy: the parse is refused when both fit, when
neither does, or when the one that fits is the named copy. It is refused
too when a month's rows do not all carry the same figure, or a figure is
not a number.

A month outside the named pairs whose figure does not fit is not refused
and nulls nothing, but `parse ga` reports it (`misfits`). In the capture of
2026-12-04 that is December 2024 alone, by $0.99 or 0.25 percent ($394.99
against 394, which is November's figure too), and no county's dollars
repeat November's. A statewide figure that misses does not say which
county's dollars are wrong, or whether the dollars are wrong at all rather
than the figure, which the table has carried unchanged from month to month
before. The parser would have nothing to null, and a refusal would stop
every later parse over a figure the panel does not publish. The named pairs
differ: there every county prints the same dollars in two months, and the
figure says only which of the two they belong to.

October and November 2024 carry `disaster_period` on every row (MONTH_FLAGS;
decided 2026-12-08), as Florida's November and December 2024 do. In October
51 counties report 61 to 75 percent more households than in September and
fall back in November, and all 51 are among the 55 counties DFCS's Hurricane
Helene disaster SNAP flyer names (docs/sources/ga.md). The households are
0.888 and 0.977 of FNA's in the two months. The flag asserts no cause, and
what the October addition counts, and why FNA's is larger, is unconfirmed.

A repeat in fewer than every county is not refused and nulls nothing, but
`parse ga` reports it: any month from FIRST_MONTH in which REPEAT_SHARE or
more of the counties (40 of 159) print the month before's households, or
its dollars, exactly (`repeats`). In the capture of 2026-12-04 no month
from October 2019 comes near it: outside the two named pairs at most 9
counties repeat their households, and one county its dollars. In May 2024,
beside the copied dollars, 2 counties' households repeat too.

Refused: an error or incomplete result, or columns other than the query's;
a county-month built from more than one row of the table, or appearing
twice; a name that is not a Georgia county; a month name or year that is
not one; calendar fields that disagree with the month; a count that is not
a whole number; a month with a county missing; a month absent that is not
named, or a named one that is present; a table that starts after
FIRST_MONTH; a pair of months with the same issuance in every county that
is not named, or a named one that no longer has it; a per-household figure that differs between a
month's rows or is not a number; and a named pair in which the month that
does not fit the figure is not the named copy alone.
"""

from __future__ import annotations

import json
import math
import re
from fractions import Fraction
from pathlib import Path
from typing import Callable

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
# Months whose rows carry a flag in every county and measure; see the docstring.
MONTH_FLAGS: dict[str, tuple[str, ...]] = {"2024-10": ("disaster_period",), "2024-11": ("disaster_period",)}
# Each pair of months in which every county prints the same issuance in both, and the one of the two
# that holds the copy: the month whose dollars do not fit its own per-household figure (`fits`).
COPIED_ISSUANCE = {("2021-11", "2021-12"): "2021-12", ("2024-04", "2024-05"): "2024-04"}
# How far a per-household figure may be from the statewide dollars over households and fit: half a
# dollar for a figure rounded to the dollar (a whole number), a cent for an unrounded one.
FIT_ROUNDED = Fraction(1, 2)
FIT_UNROUNDED = Fraction(1, 100)
# A month in which this share of the counties or more repeat the month before's households or
# dollars exactly is reported by `parse ga` (`repeats`). A quarter, 40 of 159: at most 9 counties
# repeat either in any month of the 2026-12-04 capture outside the two named pairs.
REPEAT_SHARE = 0.25


def _counties(county_codes_path: Path | None) -> dict[str, str]:
    """The table's county name -> five-digit FIPS, for Georgia's 159 counties."""
    census = {name: c.county_fips for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}
    for printed, name in PRINTED_AS.items():
        census[printed] = census.pop(name)
    return census


def _next(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def _prev(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y - (m == 1):04d}-{(m - 2) % 12 + 1:02d}"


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


def _later_months() -> set[str]:
    """The later month of each named pair, where `repeats` would see the pair's dollars as a repeat."""
    return {later for _, later in COPIED_ISSUANCE}


def _figure(v: object, where: str) -> Fraction:
    """The table's per-household figure, exactly: a whole number, or a decimal the response gives as text."""
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ParseError(f"{where}: per_household is not a number: {v!r}")
    if isinstance(v, str) and not re.fullmatch(r"\d+(\.\d+)?", v):
        raise ParseError(f"{where}: per_household is not a number: {v!r}")
    if isinstance(v, float) and not math.isfinite(v):
        raise ParseError(f"{where}: per_household is not a number: {v!r}")
    return Fraction(v)


def fits(households: int, dollars: int, figure: Fraction) -> bool:
    """Whether a month's per-household figure fits its dollars over its households: within half a dollar when
    the figure is a whole number (rounded to the dollar), within a cent when it is not (unrounded)."""
    return abs(figure - Fraction(dollars, households)) <= (FIT_ROUNDED if figure.denominator == 1 else FIT_UNROUNDED)


def misfits(sums: dict[str, tuple[int, int, Fraction]], first_month: str = FIRST_MONTH) -> list[tuple[str, Fraction, Fraction]]:
    """(month, dollars over households, figure) for each month from `first_month` outside the named pairs
    whose per-household figure does not fit. `sums` is month -> statewide (households, dollars, figure)."""
    named = {m for pair in COPIED_ISSUANCE for m in pair}
    return [
        (m, Fraction(usd, hh), fig) for m, (hh, usd, fig) in sorted(sums.items())
        if m >= first_month and m not in named and not fits(hh, usd, fig)
    ]


def repeats(cells: dict[str, dict[str, tuple[int, int]]], first_month: str = FIRST_MONTH) -> list[tuple[str, str, int, int]]:
    """(month, measure, counties repeating, counties) for each month from `first_month` in which REPEAT_SHARE
    or more of the counties print exactly the month before's figure. The named pairs' dollars are left out:
    the parser already checks them."""
    out = []
    for month in sorted(cells):
        prev = _prev(month)
        if month < first_month or prev not in cells:
            continue
        shared = sorted(set(cells[month]) & set(cells[prev]))
        for i, measure in enumerate(MEASURES):
            if measure == "benefits_usd" and month in _later_months():
                continue
            n = sum(cells[month][c][i] == cells[prev][c][i] for c in shared)
            if shared and n >= REPEAT_SHARE * len(shared):
                out.append((month, measure, n, len(shared)))
    return out


def parse(
    data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, first_month: str = FIRST_MONTH,
    label: str = "ga querydata", log: Callable[[str], None] | None = None,
) -> list[StateRow]:
    """Households and benefit dollars for the 159 counties, every month from `first_month` to the table's last.
    `log`, when given, receives a line for each month `repeats` finds, or one saying there is none, and the
    same for `misfits`."""
    counties = _counties(county_codes_path)
    cells: dict[str, dict[str, tuple[int, int]]] = {}  # month -> county name -> (households, issuance)
    figures: dict[str, dict[str, Fraction]] = {}  # month -> county name -> the statewide per-household figure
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
        figures.setdefault(month, {})[name] = _figure(r["per_household"], where)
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
    # The per-household figure: one per month, checked against the month's statewide dollars over households.
    sums: dict[str, tuple[int, int, Fraction]] = {}
    for month, by_county in sorted(figures.items()):
        distinct = sorted(set(by_county.values()))
        if len(distinct) != 1:
            raise ParseError(f"{label} {month}: the per-household figure differs between counties: {[float(f) for f in distinct]}")
        sums[month] = (sum(hh for hh, _ in cells[month].values()), sum(usd for _, usd in cells[month].values()), distinct[0])

    def said(month: str) -> str:
        hh, usd, fig = sums[month]
        return f"{month} {'fits' if fits(hh, usd, fig) else 'does not fit'} its figure ({float(Fraction(usd, hh)):.2f} against {float(fig):g})"

    copied = [
        (prev, m) for prev, m in zip(calendar, calendar[1:])
        if prev in cells and m in cells and all(cells[m][c][1] == cells[prev][c][1] for c in counties)
    ]
    if copied != sorted(COPIED_ISSUANCE):
        raise ParseError(
            f"{label}: pairs of months printing the same issuance in every county are {copied}, expected {sorted(COPIED_ISSUANCE)}; "
            + "; ".join(said(m) for pair in sorted(COPIED_ISSUANCE) for m in pair if m in sums))
    for pair, copy in COPIED_ISSUANCE.items():  # both months have rows: the check above found the pair
        misfit = [m for m in pair if not fits(*sums[m])]
        if misfit != [copy]:
            raise ParseError(
                f"{label}: of the copied pair {list(pair)}, the months whose dollars do not fit the per-household figure are "
                f"{misfit}, expected ['{copy}'], the month named as the copy: " + "; ".join(said(m) for m in pair))

    if log is not None:
        found = repeats(cells, first_month)
        for month, measure, n, of in found:
            log(f"{label} {month}: {n} of {of} counties' {measure} equal the month before's exactly; not named in the parser, "
                f"nothing nulled; open the report before trusting the month")
        if not found:
            log(f"{label}: no month from {first_month} repeats the month before's households or dollars in "
                f"{math.ceil(REPEAT_SHARE * len(counties))} or more of the {len(counties)} counties, apart from the dollars of "
                f"the named pairs {sorted(COPIED_ISSUANCE)}")
        off = misfits(sums, first_month)
        for month, ratio, figure in off:
            log(f"{label} {month}: the statewide dollars over households, {float(ratio):.2f}, do not fit the table's per-household "
                f"figure, {float(figure):g}; not named in the parser, nothing nulled; open the report before trusting the month's dollars")
        if not off:
            log(f"{label}: every month from {first_month} outside the named pairs fits the per-household figure")

    # The copy of each pair: the month whose dollars do not fit its own per-household figure.
    copies = set(COPIED_ISSUANCE.values())
    out: list[StateRow] = []
    for month in calendar:
        if month < first_month:
            continue
        for name, fips in sorted(counties.items()):
            if month in ABSENT_MONTHS:
                values, flags = (None, None), (("not_reported",), ("not_reported",))
            else:
                households, usd = cells[month][name]
                values = (households, None if month in copies else usd)
                flags = ((), ("source_defect",) if month in copies else ())
            out += [
                StateRow(STATE_FIPS, fips, f"{SOURCE_ID}:{fips}", name, month, measure, v, f + MONTH_FLAGS.get(month, ()), SOURCE_ID, vintage, raw_sha256)
                for measure, v, f in zip(MEASURES, values, flags)
            ]
    return out
