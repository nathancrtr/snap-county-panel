"""Parse VDSS's monthly SNAP Participation Report workbooks (docs/sources/va.md).

One .xls a month, one sheet: title rows ("SNAP Monthly Participation Report",
"Run Date:  MM/DD/YYYY", "For the Month of:  <Month>"), a header row, then the
locality rows by region (REGION, LOCALITY, FIPS and households, persons and
issuance, each PA, NPA and TOTAL), nine "Multi FIPS" rows, five region
subtotals and `Statewide`. The header is found by its labels, not its
position. Each locality row gives three measures from its TOTAL columns:

    HOUSEHOLDS (TOTAL) -> households
    PERSONS (TOTAL)    -> persons
    ISSUANCE (TOTAL)   -> benefits_usd  (dollars and cents, rounded half up; `cents_rounded`)

The PA and NPA splits are read only to check the totals. The "Multi FIPS"
rows are sums of member rows printed beside them and are skipped. The
Statewide row is unit `va:state` (`state_total`). Units are `va:<FIPS>`;
Roanoke County (`va:161`) carries Salem city and has `county_fips` null
(crosswalk/va.py).

Checked in every workbook, to the cent: PA + NPA = TOTAL on every locality,
region and Statewide row; each region subtotal equals the sum of its
localities; the localities, and separately the regions, sum to Statewide;
132 localities, each a Virginia county or city (Salem inside Roanoke County).
The month the sheet prints ("January", or "February 2024") must be the file's
month, and the run date must fall after that month and within four months
of it.

November and December 2025, run late (12/24/2025 and 01/09/2026), are built
differently, and the differences are named here so that any other month
showing one is refused:
- NO_MONTH_LINE: there is no "For the Month of" line, so the month rests on
  the file name and the run date.
- STATEWIDE_NPA_SHORT: Statewide ISSUANCE (NPA) is exactly $100,000,000
  below the localities' sum and below TOTAL minus PA. The cell feeds no
  measure; the localities, the regions and Statewide TOTAL agree.
- FIPS is stored as a number (7.0) rather than text ('007').
If either named month is ever printed without its difference, the parser
raises, so a corrected reissue is taken up on purpose.

August 2026's issuance is wrong in print (decided 2026-12-03). The workbook
run 09/02/2026 has ISSUANCE at 2.2 to 3.6 times July's in every locality,
$356,289,434 Statewide beside $122,733,373 in July and $119,557,136 in
September, with ordinary households and persons; FNA has $120,500,716. Every
`benefits_usd` row of the month, Statewide too, is null with `source_defect`.
ISSUANCE_DEFECT names the month with the Statewide total it prints, and that
month printing any other total stops the parse, so a corrected reissue is
taken up on purpose. So that the next such month is seen when it is parsed,
`parse_files` refuses a month whose Statewide issuance is more than twice,
or less than half, the last month before it that has a figure.

Refused: a changed header, an unknown row, a blank or non-numeric cell, a
negative count, a fractional count, a FIPS or name Census does not know, a
repeated locality.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import xlrd

from snap_panel.crosswalk.va import N_LOCALITIES, STATE_FIPS, CrosswalkError, build_va_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "va"
STATE_UNIT_ID = "va:state"
STATE_LABEL = "Statewide"
FIRST_MONTH = "2023-01"
REGIONS = ("Central", "Eastern", "Northern", "Piedmont", "Western")
RUN_DATE, MONTH_LINE = "Run Date:", "For the Month of:"

EXPECTED_HEADER = [
    "REGION", "LOCALITY", "FIPS",
    "HOUSEHOLDS (PA)", "HOUSEHOLDS (NPA)", "HOUSEHOLDS (TOTAL)",
    "PERSONS (PA)", "PERSONS (NPA)", "PERSONS (TOTAL)",
    "ISSUANCE (PA)", "ISSUANCE (NPA)", "ISSUANCE (TOTAL)",
]
COLUMNS = ("hh_pa", "hh_npa", "hh", "p_pa", "p_npa", "p", "usd_pa", "usd_npa", "usd")  # usd* in cents
TRIPLES = (("hh_pa", "hh_npa", "hh"), ("p_pa", "p_npa", "p"), ("usd_pa", "usd_npa", "usd"))
MEASURES = {"hh": "households", "p": "persons", "usd": "benefits_usd"}

NO_MONTH_LINE = frozenset({"2025-11", "2025-12"})
# month -> cents by which Statewide ISSUANCE (NPA) is printed short.
STATEWIDE_NPA_SHORT: dict[str, int] = {"2025-11": 100_000_000 * 100, "2025-12": 100_000_000 * 100}
# month -> the Statewide ISSUANCE (TOTAL), in cents, of a workbook whose issuance is wrong in
# every row; the month's benefits_usd rows are null with DEFECT_FLAG.
ISSUANCE_DEFECT: dict[str, int] = {"2026-08": 356_289_434 * 100}
DEFECT_FLAG = "source_defect"


@dataclass
class Row:
    label: str  # REGION column as printed
    name: str  # LOCALITY column ("" for subtotals)
    code: str  # three-digit FIPS ("" for subtotals)
    values: dict[str, int] = field(default_factory=dict)


@dataclass
class Workbook:
    month_name: str | None  # None when the sheet has no month line
    run_date: dt.date
    localities: list[Row]
    regions: dict[str, Row]
    state: Row
    n_multi: int


def _norm(v: object) -> str:
    return re.sub(r"\s+", " ", str(v)).strip()


def _number(cell: xlrd.sheet.Cell, where: str) -> Decimal:
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        return Decimal(repr(cell.value))
    text = _norm(cell.value).replace(",", "")
    if cell.ctype == xlrd.XL_CELL_TEXT and re.fullmatch(r"\d+(\.\d+)?", text):
        return Decimal(text)
    raise ParseError(f"{where}: not a number: {cell.value!r}")


def _count(cell: xlrd.sheet.Cell, where: str) -> int:
    d = _number(cell, where)
    if d < 0 or d != d.to_integral_value():
        raise ParseError(f"{where}: not a non-negative whole count: {cell.value!r}")
    return int(d)


def _cents(cell: xlrd.sheet.Cell, where: str) -> int:
    d = _number(cell, where) * 100
    if d < 0 or d != d.to_integral_value():
        raise ParseError(f"{where}: not dollars and cents: {cell.value!r}")
    return int(d)


def _code(cell: xlrd.sheet.Cell, where: str) -> str:
    if cell.ctype == xlrd.XL_CELL_NUMBER and float(cell.value).is_integer():
        return f"{int(cell.value):03d}"  # numeric in November and December 2025
    text = _norm(cell.value)
    if not re.fullmatch(r"\d{1,3}", text):
        raise ParseError(f"{where}: FIPS {cell.value!r} is not a three-digit code")
    return text.zfill(3)


def read_workbook(data: bytes) -> Workbook:
    """The workbook's title lines and rows, every cell checked for form; no arithmetic yet."""
    try:
        sheet = xlrd.open_workbook(file_contents=data).sheet_by_index(0)
    except xlrd.XLRDError as e:
        raise ParseError(f"not a readable .xls: {e}") from e
    titles: dict[str, str] = {}
    header_at = None
    for r in range(min(sheet.nrows, 10)):
        first = _norm(sheet.cell_value(r, 0))
        if [_norm(sheet.cell_value(r, c)) for c in range(min(sheet.ncols, 12))] == EXPECTED_HEADER:
            header_at = r
            break
        for key in (RUN_DATE, MONTH_LINE):
            if first.startswith(key):
                titles[key] = first[len(key):].strip()
    if header_at is None:
        raise ParseError(f"Sheet1: no header row {EXPECTED_HEADER} in the first ten rows")
    if sheet.ncols != len(EXPECTED_HEADER):
        raise ParseError(f"Sheet1: {sheet.ncols} columns, expected {len(EXPECTED_HEADER)}")
    if RUN_DATE not in titles:
        raise ParseError(f"Sheet1: no {RUN_DATE!r} line above the header")
    try:
        run_date = dt.datetime.strptime(titles[RUN_DATE], "%m/%d/%Y").date()
    except ValueError as e:
        raise ParseError(f"Sheet1: run date {titles[RUN_DATE]!r}") from e

    localities: list[Row] = []
    regions: dict[str, Row] = {}
    state: Row | None = None
    n_multi = 0
    for r in range(header_at + 1, sheet.nrows):
        cells = sheet.row(r)
        label, name = _norm(cells[0].value), _norm(cells[1].value)
        if not any(_norm(c.value) for c in cells):
            continue
        where = f"Sheet1 row {r + 1}"
        if label.endswith("Multi FIPS"):
            n_multi += 1
            continue
        row = Row(label, name, "")
        if name:
            if label not in REGIONS:
                raise ParseError(f"{where}: locality {name!r} in unknown region {label!r}")
            row.code = _code(cells[2], f"{where} FIPS")
        elif label not in REGIONS and label != STATE_LABEL:
            raise ParseError(f"{where}: unknown row {label!r}")
        for k, col in enumerate(COLUMNS, start=3):
            cell_where = f"{where} {name or label} {EXPECTED_HEADER[k]}"
            row.values[col] = _cents(cells[k], cell_where) if col.startswith("usd") else _count(cells[k], cell_where)
        if name:
            localities.append(row)
        elif label == STATE_LABEL:
            if state is not None:
                raise ParseError(f"{where}: a second {STATE_LABEL} row")
            state = row
        else:
            if label in regions:
                raise ParseError(f"{where}: a second {label} subtotal")
            regions[label] = row
    if state is None:
        raise ParseError(f"Sheet1: no {STATE_LABEL} row")
    if sorted(regions) != sorted(REGIONS):
        raise ParseError(f"Sheet1: region subtotals {sorted(regions)}, expected {list(REGIONS)}")
    return Workbook(titles.get(MONTH_LINE), run_date, localities, regions, state, n_multi)


def _sum(rows: list[Row]) -> dict[str, int]:
    return {c: sum(r.values[c] for r in rows) for c in COLUMNS}


def check_month(wb: Workbook, month: str) -> None:
    y, m = int(month[:4]), int(month[5:])
    if wb.month_name is None:
        if month not in NO_MONTH_LINE:
            raise ParseError(f"{month}: no {MONTH_LINE!r} line")
    elif month in NO_MONTH_LINE:
        raise ParseError(f"{month}: the sheet now has a month line ({wb.month_name!r}); review NO_MONTH_LINE")
    elif wb.month_name.lower() not in (calendar.month_name[m].lower(), f"{calendar.month_name[m]} {y}".lower()):
        raise ParseError(f"{month}: the sheet says '{MONTH_LINE} {wb.month_name}'")
    end = dt.date(y, m, calendar.monthrange(y, m)[1])
    later = dt.date(y + (m + 3) // 12, (m + 3) % 12 + 1, 1)
    if not end < wb.run_date < later:
        raise ParseError(f"{month}: run date {wb.run_date} is not after the month and within four months of it")


def check_sums(wb: Workbook, month: str) -> None:
    """Raise unless every total, subtotal and Statewide figure agrees, to the cent."""
    short = STATEWIDE_NPA_SHORT.get(month, 0)
    for row in [*wb.localities, *wb.regions.values(), wb.state]:
        for pa, npa, tot in TRIPLES:
            gap = row.values[tot] - row.values[pa] - row.values[npa]
            allowed = short if row is wb.state and npa == "usd_npa" else 0
            if gap != allowed:
                raise ParseError(f"{month}: {row.name or row.label} {pa} + {npa} misses {tot} by {gap}")
    codes = [r.code for r in wb.localities]
    if len(set(codes)) != len(codes):
        raise ParseError(f"{month}: a locality repeats")
    if len(codes) != N_LOCALITIES:
        raise ParseError(f"{month}: {len(codes)} localities, expected {N_LOCALITIES}")
    for region, sub in wb.regions.items():
        local = _sum([r for r in wb.localities if r.label == region])
        if local != sub.values:
            raise ParseError(f"{month}: {region} subtotal differs from its localities: {sub.values} against {local}")
    expected_state = {c: v - (short if c == "usd_npa" else 0) for c, v in _sum(wb.localities).items()}
    for what, total in (("localities", expected_state), ("regions", {c: v - (short if c == "usd_npa" else 0) for c, v in _sum(list(wb.regions.values())).items()})):
        if total != wb.state.values:
            raise ParseError(f"{month}: Statewide {wb.state.values} against the {what}' {total}")


def check_issuance_defect(wb: Workbook, month: str) -> bool:
    """Whether the month's issuance is a named defect. Raises when the named month prints
    another Statewide total than the one named."""
    if month not in ISSUANCE_DEFECT:
        return False
    printed, named = wb.state.values["usd"], ISSUANCE_DEFECT[month]
    if printed != named:
        raise ParseError(
            f"{month}: Statewide ISSUANCE (TOTAL) is {printed / 100:,.2f}, not the {named / 100:,.2f} named as wrong in print; "
            "the workbook may be corrected, so review ISSUANCE_DEFECT"
        )
    return True


def check_issuance_run(state_dollars: dict[str, int | None]) -> None:
    """Raise on a month whose Statewide issuance is more than twice, or less than half, the
    last month before it that has a figure. A named defect's month has none (None)."""
    prev: tuple[str, int] | None = None
    for month in sorted(state_dollars):
        value = state_dollars[month]
        if value is None:
            continue
        if prev is not None and not prev[1] / 2 <= value <= prev[1] * 2:
            raise ParseError(
                f"{month}: Statewide issuance {value:,} is more than twice or less than half of {prev[0]}'s {prev[1]:,}; "
                "a defect like August 2026's? Check it and add it to ISSUANCE_DEFECT"
            )
        prev = (month, value)


def _dollars(cents: int) -> int:
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def parse_workbook(data: bytes, *, month: str, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    try:
        wb = read_workbook(data)
    except ParseError as e:
        raise ParseError(f"{month}: {e}") from e
    check_month(wb, month)
    check_sums(wb, month)
    defect = check_issuance_defect(wb, month)
    try:
        xwalk = build_va_crosswalk({r.code: r.name for r in wb.localities}, county_codes_path)
    except CrosswalkError as e:
        raise ParseError(f"{month}: {e}") from e

    rows: list[StateRow] = []

    def emit(unit_id: str, county_fips: str | None, name: str, values: dict[str, int], base: tuple[str, ...]) -> None:
        for col, measure in MEASURES.items():
            flags = list(base)
            value: int | None = values[col]
            if col == "usd" and defect:
                value = None
                flags.append(DEFECT_FLAG)
            elif col == "usd":
                if value % 100:
                    flags.append("cents_rounded")
                value = _dollars(value)
            rows.append(StateRow(
                state_fips=STATE_FIPS, county_fips=county_fips, source_unit_id=unit_id, source_unit_name=name,
                month=month, measure=measure, value=value, flags=tuple(flags),
                source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
            ))

    for row in sorted(wb.localities, key=lambda r: r.code):
        loc = xwalk[row.code]
        emit(loc.unit_id, loc.county_fips, loc.name, row.values, ())
    emit(STATE_UNIT_ID, None, STATE_LABEL, wb.state.values, ("state_total",))
    return rows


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
    check_issuance_run({r.month: r.value for r in rows if r.source_unit_id == STATE_UNIT_ID and r.measure == "benefits_usd"})
    return rows
