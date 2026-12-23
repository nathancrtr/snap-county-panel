"""Parse the SNAP tables of Maine OFI's "OFI Monthly Enrollment Summary" workbook.

The workbook replaced the monthly reports (`parse/me.py`) in December 2026. One
file holds every month from June 2024, and OFI replaces it as it adds months,
about three months after each ends. It is a dashboard over source tables; the
sheet "SNAP Source" has the ones read here, each found by its header (`TABLES`):

    county     MEMBER_COUNT, SNAP_ISSUANCE     persons, benefits_usd
    households TOTAL_HOUSEHOLDS                households
    monthly    TOTAL_MEMBERS, TOTAL_HOUSEHOLDS the statewide persons, households
    totals     SNAP_ISSUANCE                   the statewide benefits_usd

A county row is a unit `me:<fips>`. The row "Other" is `me:unknown`, the unit of
the reports' "County Unknown": the data dictionary says a statewide total also
counts "Unknown, out-of-state, non-Maine-resident, and uncoded records". It holds
about ten times the people County Unknown did. The statewide figures are
`me:state`, with `state_total`.

This is a second count, and not the reports' count in a new format. The two were
published for the same 28 months, June 2024 to September 2026, and differ in
persons and households in most counties. Households carry `series_break` in
FIRST_MONTH, because some 780 of them leave Cumberland, Androscoggin and York
Counties there and most turn up under Other. Persons step by 0.6 percent
statewide and by under 2 in any county, within an ordinary month's movement, and
dollars agree, so neither carries it (decided 2026-12-23; docs/sources/me.md, *In brief*).

The dictionary defines what is counted (`DEFINITION`): members and households
open on federal, state or transitional SNAP benefits. State-funded benefits are
not in FNA's count, so every row carries `includes_state_funded`. A workbook with
another definition stops the parse.

The months must run from FIRST_MONTH with no gap and be the same in all four
tables, each month must have the 16 counties and Other once in each county
table, a county's PARTICIPATION_RATE must be its persons over the population
beside them, and the 17 rows must sum to the statewide figure: to the household,
to the dollar, and for persons within PERSONS_TOLERANCE, because the state's
persons are fewer than the sum of its rows by 0 to 86 a month (a person counted in
two counties in one month would do that; the workbook does not say).

One figure so far prints cents (November 2024). It is rounded half up to whole
dollars with `cents_rounded`, as the reports' are.
"""

from __future__ import annotations

import datetime as dt
import io
import warnings
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl

from snap_panel.parse.common import ParseError, StateRow
from snap_panel.parse.me import SOURCE_ID, STATE_FIPS, STATE_ROW_NAME, STATE_UNIT_ID, UNKNOWN_UNIT_ID, _counties, _next_month

SHEET = "SNAP Source"
DICTIONARY_SHEET = "Data Dictionary"
FIRST_MONTH = "2024-06"
OTHER_ROW_NAME = "Other"
BREAK_MEASURES = ("households",)
FLAGS = ("includes_state_funded",)
DEFINITION = "Includes all OFI members/households open on Federal, State, or Transitional Snap benefits."
PERSONS_TOLERANCE = 0.001  # of the statewide figure; the largest difference so far is 0.0005 (April 2026)
RATE_TOLERANCE = 0.0000501  # the rate is printed to four places

TABLES = {
    "county": ("REPORT_MONTH", "COUNTY", "POPULATION_YEAR", "COUNTY_POPULATION", "MEMBER_COUNT", "PARTICIPATION_RATE", "EMPLOYED_COUNT", "SNAP_ISSUANCE"),
    "households": ("REPORT_MONTH", "COUNTY", "TOTAL_HOUSEHOLDS", "EMPLOYED_HOUSEHOLDS", "PCT_HOUSEHOLDS_EMPLOYED"),
    "monthly": ("REPORT_MONTH", "TOTAL_MEMBERS", "DISABLED_OR_ELDERLY (60+)", "DISABLED", "VETERAN_COUNT", "UNHOUSED_COUNT", "FOSTER_CARE",
                "AGED_OUT_FOSTER", "WORKING_AGE_19_64", "EMPLOYED_AGE_19_64", "EMPLOYED_SHARE", "ABLE_BODIED_19_64", "EMPLOYED_ABLE_BODIED_19_64",
                "ABLE_BODIED_EMPLOYED_SHARE", "TOTAL_HOUSEHOLDS", "ELDERLY (60+)_DISABLED_HH_COUNT", "EMPLOYED_HOUSEHOLDS (HH)",
                "PCT_HOUSEHOLDS_EMPLOYED2", "ABLE_BODIED_HOUSEHOLDS", "ABLE_BODIED_HH_WITH_EMPLOYMENT", "ABLE_BODIED_HH_EXACTLY_1_EMPLOYED"),
    "totals": ("REPORT_MONTH", "TOTAL_MEMBERS", "HOUSEHOLD_COUNT", "ELDERLY(60+)_DISABLED_HH_COUNT", "CASE_COUNT", "SNAP_ISSUANCE"),
}

Record = dict[str, object]


def _month(v: object, where: str) -> str:
    if not isinstance(v, dt.datetime) or (v.day, v.hour, v.minute, v.second) != (1, 0, 0, 0):
        raise ParseError(f"{where}: REPORT_MONTH {v!r} is not the first of a month")
    return f"{v.year:04d}-{v.month:02d}"


def _count(v: object, where: str) -> int:
    if type(v) is not int or v < 0:
        raise ParseError(f"{where}: not a count: {v!r}")
    return v


def _amount(v: object, where: str) -> Decimal:
    """Dollars and cents; a figure with a part of a cent is refused."""
    if type(v) not in (int, float) or v < 0:
        raise ParseError(f"{where}: not an amount in dollars: {v!r}")
    d = Decimal(repr(v))
    if d != round(d, 2):
        raise ParseError(f"{where}: not an amount in dollars: {v!r}")
    return d


def read_tables(data: bytes) -> dict[str, list[Record]]:
    """The rows of each of TABLES that hold anything, as header -> value, with "month" added; the definition is checked too."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # the dashboard's dropdowns, which openpyxl does not read
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    for sheet in (SHEET, DICTIONARY_SHEET):
        if sheet not in wb.sheetnames:
            raise ParseError(f"no sheet {sheet!r} among {wb.sheetnames}")
    if not any(v == DEFINITION for row in wb[DICTIONARY_SHEET].iter_rows(values_only=True) for v in row):
        raise ParseError(f"{DICTIONARY_SHEET}: does not say {DEFINITION!r}; read what it counts now")
    ws = wb[SHEET]
    found: dict[str, list[Record]] = {}
    for name in ws.tables:
        ref = ws.tables[name].ref
        rows = [[c.value for c in row] for row in ws[ref]]
        header = tuple(rows[0])
        kind = next((k for k, h in TABLES.items() if h == header), None)
        if kind is None:
            continue
        where = f"{SHEET} table {name} ({ref})"
        if kind in found:
            raise ParseError(f"{where}: a second table with the header of the {kind} table")
        out = []
        for n, row in enumerate(rows[1:], start=2):
            if all(v is None for v in row):  # the tables end in blank rows
                continue
            rec: Record = dict(zip(header, row))
            rec["month"] = _month(rec["REPORT_MONTH"], f"{where} row {n}")
            out.append(rec)
        # A month typed under a table and left out of it would otherwise go unseen.
        last, first_col = ws[ref][-1][0].row, ws[ref][0][0].column
        if ws.cell(row=last + 1, column=first_col).value is not None:
            raise ParseError(f"{where}: a row under the table is not part of it")
        found[kind] = out
    if missing := sorted(set(TABLES) - set(found)):
        raise ParseError(f"{SHEET}: no table with the header of the {', '.join(missing)} table")
    return found


def _by_county(rows: list[Record], kind: str, months: list[str], names: set[str]) -> dict[tuple[str, str], Record]:
    out: dict[tuple[str, str], Record] = {}
    for r in rows:
        key = (str(r["month"]), str(r["COUNTY"]))
        if key[1] not in names:
            raise ParseError(f"{kind} table: {r['COUNTY']!r} in {key[0]} is not a Maine county or {OTHER_ROW_NAME!r}")
        if key in out:
            raise ParseError(f"{kind} table: {key[1]} appears twice in {key[0]}")
        out[key] = r
    if gone := sorted({(m, n) for m in months for n in names} - set(out)):
        raise ParseError(f"{kind} table: no row for {gone[0][1]} in {gone[0][0]}" + (f" and {len(gone) - 1} more" if len(gone) > 1 else ""))
    return out


def _by_month(rows: list[Record], kind: str) -> dict[str, Record]:
    out: dict[str, Record] = {}
    for r in rows:
        if r["month"] in out:
            raise ParseError(f"{kind} table: {r['month']} appears twice")
        out[str(r["month"])] = r
    return out


def parse_tables(tables: dict[str, list[Record]], *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """Rows from what read_tables returns."""
    listed = {kind: sorted({str(r["month"]) for r in rows}) for kind, rows in tables.items()}
    months = listed["county"]
    for kind, got in listed.items():
        if got != months:
            raise ParseError(f"the {kind} table's months are not the county table's: {sorted(set(got) ^ set(months))}")
    if not months or months[0] != FIRST_MONTH:
        raise ParseError(f"the first month is {months[0] if months else None}, expected {FIRST_MONTH}")
    for a, b in zip(months, months[1:]):
        if b != _next_month(a):
            raise ParseError(f"no month between {a} and {b}")

    units = {name: (f"{SOURCE_ID}:{fips}", fips) for name, fips in _counties(county_codes_path).items()} | {OTHER_ROW_NAME: (UNKNOWN_UNIT_ID, None)}
    county = _by_county(tables["county"], "county", months, set(units))
    households = _by_county(tables["households"], "households", months, set(units))
    monthly, totals = _by_month(tables["monthly"], "monthly"), _by_month(tables["totals"], "totals")

    rows: list[StateRow] = []

    def emit(name: str, month: str, values: dict[str, int | Decimal]) -> None:
        unit_id, fips = units.get(name, (STATE_UNIT_ID, None))
        for measure, v in values.items():
            flags = FLAGS + (("state_total",) if unit_id == STATE_UNIT_ID else ())
            if month == FIRST_MONTH and measure in BREAK_MEASURES:
                flags += ("series_break",)
            if isinstance(v, Decimal):
                whole = int(v.quantize(Decimal(1), rounding=ROUND_HALF_UP))
                if v != int(v):
                    flags += ("cents_rounded",)
                v = whole
            rows.append(StateRow(
                state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name, month=month, measure=measure,
                value=v, flags=flags, source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
            ))

    for month in months:
        summed: dict[str, int | Decimal] = {"households": 0, "persons": 0, "benefits_usd": Decimal(0)}
        for name in units:
            where = f"{name} in {month}"
            c = county[month, name]
            values = {
                "households": _count(households[month, name]["TOTAL_HOUSEHOLDS"], where),
                "persons": _count(c["MEMBER_COUNT"], where),
                "benefits_usd": _amount(c["SNAP_ISSUANCE"], where),
            }
            if name != OTHER_ROW_NAME:
                rate, population = c["PARTICIPATION_RATE"], _count(c["COUNTY_POPULATION"], where)
                if type(rate) not in (int, float) or not population or abs(rate - values["persons"] / population) > RATE_TOLERANCE:
                    raise ParseError(f"{where}: {values['persons']} persons of {population} is not the rate beside them, {rate!r}")
            for measure, v in values.items():
                summed[measure] += v
            emit(name, month, values)
        state = {
            "households": _count(monthly[month]["TOTAL_HOUSEHOLDS"], f"statewide households in {month}"),
            "persons": _count(monthly[month]["TOTAL_MEMBERS"], f"statewide persons in {month}"),
            "benefits_usd": _amount(totals[month]["SNAP_ISSUANCE"], f"statewide dollars in {month}"),
        }
        for measure, allowed in (("households", 0), ("persons", PERSONS_TOLERANCE * state["persons"]), ("benefits_usd", 1)):
            if abs(summed[measure] - state[measure]) > allowed:
                raise ParseError(f"{month}: the rows sum to {summed[measure]} {measure}, and the state's figure is {state[measure]}")
        emit(STATE_ROW_NAME, month, state)
    return rows


def parse_workbook(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    return parse_tables(read_tables(data), vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)
