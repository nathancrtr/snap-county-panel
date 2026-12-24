"""Parse Florida DCF's Caseload workbook (ESS Standard Data Reports).

One rolling workbook holds every month since January 1993. Its `Data` sheet is
a stack of blocks, one per element, each laid out the same way:

    <block title>                     column A
    County | 1993-01-01 | 1993-02-01 | ...   header row, one column per month
    1 .. 67                           county rows, DCF code in column A
    1 .. 20                           judicial circuit subtotals (formulas)
    Northwest .. Suncoast             six region subtotals (formulas)
    State                             =SUM of the regions
    99                                RFAs Received only; inside its State formula

Circuit codes reuse the integers 1 to 20, so a circuit row cannot be told from
a county row by its label. Rows are therefore taken by position: the 67 rows
under the header must carry codes 1 to 67 in order, the next 20 codes 1 to 20,
then the regions and State in order. Any other shape raises. Blocks are found
by their title in column A (the row below must say "County"), never by row
number.

Blocks read, and the measure each becomes:

    Food Assistance Households      households
    Food Assistance Clients         persons
    Food Assistance Issuance        benefits_usd (cents, rounded half up to dollars)
    RFAs Received                   applications (requests for assistance; not limited to food assistance by the source)
    Food Assistance Adults          persons_adults
    Food Assistance Children        persons_children
    Food Assistance "Only" Clients  persons_fa_only (not defined in the workbook or on its index page; DCF's policy manual not searched)

Adults plus children differ from clients by a few persons in about one
county-month in ten, so no component check is made between them.

The header runs past the data (to 2028), so each block's latest month is the
last column in which all 67 county cells are numbers. A month with some county
cells filled and some empty raises, as does a filled month after an empty one.
Months before FIRST_MONTH are not emitted.

The State row is a live formula. Its cached value (the one Excel stored when
the file was saved) is read with openpyxl's data_only; the archived vintages
carry cached values. The row is emitted as `fl:state` with the flag
`state_total`, and `component_mismatch` when it differs from the sum of the
county rows (plus code 99 in RFAs Received). A State cell with no cached value,
or with an Excel error such as the `#REF!` in Food Assistance Children for July
2024, is null and flagged `not_reported`. Circuit and region rows are never
emitted.

November and December 2024, the months after Hurricanes Helene and Milton,
are two of the three months in which FNA is above DCF on all three measures
(persons by 11% and 8%; January 2023 is the third, by 1.2% on persons);
disaster SNAP counted by FNA and not in DCF's caseload would explain the two,
unconfirmed (docs/sources/fl.md). Every row of November and December 2024
carries `disaster_period` (decided 2026-10-12).

St. Lucie's applications for February 2026 carry `unexplained_spike` (SPIKE_CELLS;
decided 2026-12-24): 7,564 between 3,021 in January and 2,669 in March, with the
county's households falling and no reason given in the workbook. The figure is
kept as printed, and the cell printing anything else stops the parse.
"""

from __future__ import annotations

import datetime as dt
import io
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter

from snap_panel.crosswalk.fl import N_COUNTIES, STATE_FIPS, UNASSIGNED_CODE, CrosswalkError, FlCounty, build_fl_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "fl"
STATE_UNIT_ID = "fl:state"
UNASSIGNED_UNIT_ID = f"fl:{UNASSIGNED_CODE}"
FIRST_MONTH = "2023-01"
# Months whose rows carry a flag in every block and unit; see the docstring.
MONTH_FLAGS: dict[str, tuple[str, ...]] = {"2024-11": ("disaster_period",), "2024-12": ("disaster_period",)}

SPIKE_FLAG = "unexplained_spike"
# (DCF county code, month, measure) -> the figure as printed: kept, and marked a one-month jump.
# St. Lucie's requests for assistance: 3,021 in January 2026 and 2,669 in March.
SPIKE_CELLS: dict[tuple[int, str, str], int] = {(56, "2026-02", "applications"): 7564}

DATA_SHEET = "Data"
LOOKUP_SHEET = "Lookup"
LOOKUP_HEADER = ("County", "County Name", "Circuit")
HEADER_LABEL = "County"

BLOCKS = {
    "Food Assistance Households": "households",
    "Food Assistance Clients": "persons",
    "Food Assistance Issuance": "benefits_usd",
    "RFAs Received": "applications",
    "Food Assistance Adults": "persons_adults",
    "Food Assistance Children": "persons_children",
    'Food Assistance "Only" Clients': "persons_fa_only",
}
DOLLAR_MEASURES = {"benefits_usd"}
WITH_UNASSIGNED = {"applications"}

N_CIRCUITS = 20
REGIONS = ("Northwest", "Northeast", "Central", "Southeast", "Southern", "Suncoast")
STATE_ROW = "State"


def _cell(row: int, col: int) -> str:
    """A1 reference from 0-based row and column indexes into the sheet."""
    return f"{get_column_letter(col + 1)}{row + 1}"


def _count(value, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ParseError(f"{where}: not a count: {value!r}")
    if value != int(value):
        raise ParseError(f"{where}: non-integer count {value!r}")
    if value < 0:
        raise ParseError(f"{where}: negative count {value!r}")
    return int(value)


def _cents(value, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ParseError(f"{where}: not an amount: {value!r}")
    d = Decimal(repr(value))
    if d != d.quantize(Decimal("0.01")) or d < 0:
        raise ParseError(f"{where}: not an amount in dollars and cents: {value!r}")
    return int(d * 100)


def _dollars(cents: int) -> int:
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _numeric(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _rows(ws) -> list[tuple]:
    rows = [tuple(r) for r in ws.iter_rows(values_only=True)]
    width = max((len(r) for r in rows), default=0)
    return [r + (None,) * (width - len(r)) for r in rows]


def county_codes(wb, label: str) -> dict[int, str]:
    """DCF code -> county name from the Lookup sheet's `County | County Name | Circuit` table."""
    if LOOKUP_SHEET not in wb.sheetnames:
        raise ParseError(f"{label}: no {LOOKUP_SHEET!r} sheet")
    rows = _rows(wb[LOOKUP_SHEET])
    hits = [(r, c) for r, row in enumerate(rows) for c in range(len(row) - 2) if tuple(row[c:c + 3]) == LOOKUP_HEADER]
    if len(hits) != 1:
        raise ParseError(f"{label} {LOOKUP_SHEET}: expected one {' | '.join(LOOKUP_HEADER)} header, found {len(hits)}")
    r0, c0 = hits[0]
    out: dict[int, str] = {}
    for r in range(r0 + 1, len(rows)):
        code, name = rows[r][c0], rows[r][c0 + 1]
        if code is None and name is None:
            break
        if not isinstance(code, int) or not isinstance(name, str) or code in out:
            raise ParseError(f"{label} {LOOKUP_SHEET}!{_cell(r, c0)}: not a new county code and name: {code!r} {name!r}")
        out[code] = name.strip()
    return out


def find_blocks(rows: list[tuple], label: str) -> dict[str, int]:
    """Block title -> 0-based row of the title, for every block in BLOCKS.

    A title is a text cell in column A whose next row says "County". Each
    required title must appear exactly once."""
    titles: dict[str, list[int]] = {}
    for r in range(len(rows) - 1):
        a = rows[r][0]
        if isinstance(a, str) and rows[r + 1][0] == HEADER_LABEL:
            titles.setdefault(a.strip(), []).append(r)
    out = {}
    for title in BLOCKS:
        found = titles.get(title, [])
        if len(found) != 1:
            raise ParseError(f"{label} {DATA_SHEET}: block {title!r} found {len(found)} times; blocks present: {sorted(titles)}")
        out[title] = found[0]
    return out


def header_months(header: tuple, header_row: int, label: str) -> dict[int, str]:
    """0-based column -> YYYY-MM for the header row (column A, "County", is how
    find_blocks found it). Months must run on consecutively from column B; only
    empty cells may follow them."""
    months: dict[int, str] = {}
    prev: dt.datetime | None = None
    ended = False
    for c in range(1, len(header)):
        v = header[c]
        if v is None:
            ended = True
            continue
        where = f"{label} {DATA_SHEET}!{_cell(header_row, c)}"
        if ended:
            raise ParseError(f"{where}: header value {v!r} after an empty header cell")
        if not isinstance(v, dt.datetime) or v.day != 1 or v.time() != dt.time():
            raise ParseError(f"{where}: header cell is not a first-of-month date: {v!r}")
        if prev is not None and (v.year * 12 + v.month) - (prev.year * 12 + prev.month) != 1:
            raise ParseError(f"{where}: header jumps from {prev:%Y-%m} to {v:%Y-%m}")
        months[c] = f"{v:%Y-%m}"
        prev = v
    if not months:
        raise ParseError(f"{label} {DATA_SHEET} row {header_row + 1}: no month headers")
    return months


def _check_shape(rows: list[tuple], first: int, measure: str, where: str) -> tuple[list[int], int, int | None]:
    """Row indexes of the 67 counties, the State row and the code-99 row (None outside RFAs Received)."""
    expected: list[object] = list(range(1, N_COUNTIES + 1)) + list(range(1, N_CIRCUITS + 1)) + list(REGIONS) + [STATE_ROW]
    if measure in WITH_UNASSIGNED:
        expected.append(UNASSIGNED_CODE)
    for i, want in enumerate(expected):
        r = first + i
        got = rows[r][0] if r < len(rows) else None
        if isinstance(got, str):
            got = got.strip()
        if got != want or isinstance(got, bool):
            kind = "county" if i < N_COUNTIES else "circuit" if i < N_COUNTIES + N_CIRCUITS else "summary"
            raise ParseError(f"{where}!{_cell(r, 0)}: expected {kind} row {want!r}, found {rows[r][0] if r < len(rows) else None!r}; the block's rows moved")
    after = first + len(expected)
    if after < len(rows) and rows[after][0] is not None:
        raise ParseError(f"{where}!{_cell(after, 0)}: unexpected row {rows[after][0]!r} after the block")
    state = first + N_COUNTIES + N_CIRCUITS + len(REGIONS)
    return list(range(first, first + N_COUNTIES)), state, (state + 1 if measure in WITH_UNASSIGNED else None)


def _filled_columns(rows: list[tuple], county_rows: list[int], months: dict[int, str], where: str) -> list[int]:
    """Month columns from FIRST_MONTH to the latest month with all county cells numeric."""
    width = len(rows[county_rows[0]])
    filled: list[int] = []
    empty_from: str | None = None
    for c in range(1, width):
        cells = [rows[r][c] for r in county_rows]
        n_numeric = sum(_numeric(v) for v in cells)
        n_present = sum(v is not None for v in cells)
        month = months.get(c)
        if n_present == 0:
            if month is not None and month >= FIRST_MONTH and empty_from is None:
                empty_from = month
            continue
        if month is None:
            raise ParseError(f"{where} column {get_column_letter(c + 1)}: county values under no month header")
        if month < FIRST_MONTH:
            continue
        if n_numeric != N_COUNTIES:
            r = next(r for r in county_rows if not _numeric(rows[r][c]))
            if rows[r][c] is None:
                raise ParseError(f"{where}!{_cell(r, c)} ({month}): empty cell in a partly filled month, {n_present} of {N_COUNTIES} county cells present")
            raise ParseError(f"{where}!{_cell(r, c)} ({month}): not a number: {rows[r][c]!r}")
        if empty_from is not None:
            raise ParseError(f"{where} {month}: county values after the empty month {empty_from}")
        filled.append(c)
    if not filled or months[filled[0]] != FIRST_MONTH:
        raise ParseError(f"{where}: no county values for {FIRST_MONTH}")
    return filled


def parse_block(
    rows: list[tuple], title_row: int, measure: str, counties: dict[int, FlCounty], *, vintage: str, raw_sha256: str, label: str
) -> list[StateRow]:
    where = f"{label} {DATA_SHEET}"
    months = header_months(rows[title_row + 1], title_row + 1, label)
    county_rows, state_row, extra_row = _check_shape(rows, title_row + 2, measure, where)
    dollars = measure in DOLLAR_MEASURES
    read = _cents if dollars else _count
    out: list[StateRow] = []

    def emit(fips, unit_id, name, month, value, flags):
        out.append(StateRow(STATE_FIPS, fips, unit_id, name, month, measure, value, tuple(flags) + MONTH_FLAGS.get(month, ()), SOURCE_ID, vintage, raw_sha256))

    for c in _filled_columns(rows, county_rows, months, where):
        month = months[c]
        total = 0
        for code, r in enumerate(county_rows, start=1):
            v = read(rows[r][c], f"{where}!{_cell(r, c)} county {code} {measure} {month}")
            total += v
            k = counties[code]
            value = _dollars(v) if dollars else v
            named = SPIKE_CELLS.get((code, month, measure))
            if named is not None and value != named:
                raise ParseError(f"{where}!{_cell(r, c)} county {code} {measure} {month}: prints {value}, and SPIKE_CELLS names {named}; the workbook was corrected or changed")
            emit(k.county_fips, k.unit_id, k.printed, month, value, [SPIKE_FLAG] if named is not None else [])
        if extra_row is not None:
            v = read(rows[extra_row][c], f"{where}!{_cell(extra_row, c)} code {UNASSIGNED_CODE} {measure} {month}")
            total += v
            emit(None, UNASSIGNED_UNIT_ID, str(UNASSIGNED_CODE), month, v, [])
        cached = rows[state_row][c]
        if not _numeric(cached):
            # No cached value (a file saved without computing), or an Excel error string.
            emit(None, STATE_UNIT_ID, STATE_ROW, month, None, ["state_total", "not_reported"])
            continue
        if dollars:
            # Excel's cached SUM carries float error (527008012.03000003); round it to the cent.
            v = int(Decimal(repr(cached)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)
        else:
            v = _count(cached, f"{where}!{_cell(state_row, c)} State {measure} {month}")
        flags = ["state_total"] + (["component_mismatch"] if v != total else [])
        emit(None, STATE_UNIT_ID, STATE_ROW, month, _dollars(v) if dollars else v, flags)
    return out


def parse_workbook(
    data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, label: str = "FL Caseload workbook"
) -> list[StateRow]:
    """Every BLOCKS measure for the 67 counties, the State row and RFA code 99, FIRST_MONTH onward."""
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    try:
        try:
            counties = build_fl_crosswalk(county_codes(wb, label), county_codes_path)
        except CrosswalkError as e:
            raise ParseError(f"{label} {LOOKUP_SHEET}: {e}") from e
        if DATA_SHEET not in wb.sheetnames:
            raise ParseError(f"{label}: no {DATA_SHEET!r} sheet")
        rows = _rows(wb[DATA_SHEET])
    finally:
        wb.close()
    out: list[StateRow] = []
    for title, r in find_blocks(rows, label).items():
        out += parse_block(rows, r, BLOCKS[title], counties, vintage=vintage, raw_sha256=raw_sha256, label=label)
    return out
