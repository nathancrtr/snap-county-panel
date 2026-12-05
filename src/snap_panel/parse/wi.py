"""Parse Wisconsin DHS FoodShare yearly workbooks.

Three workbooks per calendar year, each one sheet `fs-<series>-cy<YYYY>`:

    fs-recipients-cy<YY>   RECIPIENTS         -> persons
    fs-assistance-cy<YY>   ASSISTANCE GROUPS  -> households
    fs-benefits-cy<YY>     BENEFITS           -> benefits_usd

Layout: title rows, a `County/Tribe` header row, twelve month columns whose
headers are datetimes (the first of each month), a "Calendar YTD" column (two
for benefits: average and total) that is not read, 80 units, then a `State
Total` row and a footnote. Sheet widths differ by file (14, 15 or 16 columns).
The file extension is not trusted: the 2024 files are named .xls and hold
.xlsx, so the format is sniffed from the bytes (xlrd for OLE2, openpyxl for
zip).

Months not yet published are None in every unit and in the total, and rows are
not emitted for them; they must be a run at the end of the year. A month with
some cells None and others not raises. A printed 0 would be kept.

Units are 71 counties, Menominee (a tribal unit that is also Menominee County)
and eight tribal units with no county; see crosswalk.wi. The State Total is
unduplicated, because recipients who move within a month are counted in each
county or tribe they received benefits in but once statewide. It is emitted as
unit `wi:state` with flag `state_total`, never derived from the units, and a
persons or households unit sum below it raises (the footnote only allows the
sum to be greater). `mover_excess` reports the difference. Benefits have no
such duplication; the unit sum equals the total to the cent through November
2025 and is up to $66 below it from December 2025, where DHS typed the total
instead of summing it. The difference is not checked.

Benefit cells are dollars with cents in places (and float noise in the total),
stored as whole dollars rounded half up, as every other source's benefits_usd.
The month is the benefit month named in the header.

August 2026 is a one-month spike in every measure and every file: State Total
persons 652,645 in July, 674,442 in August, 647,734 in September, households
and benefits likewise, and the mover excess jumps from a few hundred to 7,655.
Nothing published explains it (docs/sources/wi.md). Every August 2026 row
carries `unexplained_spike` (decided 2026-10-12) so a consumer sees it before
using the month; the flag comes off when the cause is known, or if a later
vintage revises the month.
"""

from __future__ import annotations

import datetime as dt
import io
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl
import xlrd
from openpyxl.utils import get_column_letter

from snap_panel.crosswalk.wi import STATE_FIPS, Unit, build_wi_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "wi"
STATE_UNIT_ID = "wi:state"
N_UNITS = 80
# Months whose rows carry a flag in every file and unit; see the docstring.
MONTH_FLAGS: dict[str, tuple[str, ...]] = {"2026-08": ("unexplained_spike",)}


# file-name series -> (panel measure, row-3 title, header texts after the 12 months with the year removed)
SERIES = {
    "recipients": ("persons", "RECIPIENTS", ("calendar ytd monthly avg.",)),
    "assistance": ("households", "ASSISTANCE GROUPS", ("calendar ytd monthly avg.",)),
    "benefits": ("benefits_usd", "BENEFITS", ("calendar ytd monthly avg.", "calendar ytd total")),
}
_FILENAME = re.compile(r"^fs-(recipients|assistance|benefits)-cy(\d{2})\.xlsx?$")
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _read_sheet(data: bytes, label: str) -> tuple[str, list[list]]:
    """(sheet name, rows) of the workbook's only sheet; dates are datetimes, empty cells None."""
    if data.startswith(b"PK\x03\x04"):
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        if len(wb.worksheets) != 1:
            raise ParseError(f"{label}: expected one sheet, found {wb.sheetnames}")
        ws = wb.worksheets[0]
        return ws.title, [list(r) for r in ws.iter_rows(values_only=True)]
    if data.startswith(_OLE2_MAGIC):
        wb = xlrd.open_workbook(file_contents=data)
        if wb.nsheets != 1:
            raise ParseError(f"{label}: expected one sheet, found {wb.sheet_names()}")
        ws = wb.sheet_by_index(0)
        rows = []
        for r in range(ws.nrows):
            row = []
            for c in ws.row(r):
                if c.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK) or (c.ctype == xlrd.XL_CELL_TEXT and c.value == ""):
                    row.append(None)
                elif c.ctype == xlrd.XL_CELL_DATE:
                    row.append(xlrd.xldate_as_datetime(c.value, wb.datemode))
                elif c.ctype in (xlrd.XL_CELL_ERROR, xlrd.XL_CELL_BOOLEAN):
                    raise ParseError(f"{label}: error or boolean cell {c.value!r}")
                else:
                    row.append(c.value)
            rows.append(row)
        return ws.name, rows
    raise ParseError(f"{label}: neither an .xlsx nor an .xls workbook (starts {data[:8]!r})")


def _norm(cell) -> str:
    return " ".join(str(cell).split()) if cell is not None else ""


def _count(cell, where: str) -> int:
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: not a count: {cell!r}")
    if isinstance(cell, float) and not cell.is_integer():
        raise ParseError(f"{where}: non-integer count {cell!r}")
    if cell < 0:
        raise ParseError(f"{where}: negative count {cell!r}")
    return int(cell)


def _dollars(cell, where: str) -> int:
    """Whole dollars, half up, from a cell in dollars and cents. Float noise
    below a tenth of a cent (the total prints 193217213.38000003) is tolerated."""
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: not an amount: {cell!r}")
    cents = round(cell * 100)
    if abs(cell * 100 - cents) > 1e-3 or cents < 0:
        raise ParseError(f"{where}: not an amount in dollars and cents: {cell!r}")
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _check_header(header: list, series: str, year: int, label: str, row_no: int) -> None:
    months = header[1:13]
    for i, cell in enumerate(months, start=1):
        if not isinstance(cell, dt.datetime) or (cell.year, cell.month, cell.day) != (year, i, 1):
            raise ParseError(f"{label} row {row_no}: month column {get_column_letter(i + 1)} is {cell!r}, expected {dt.date(year, i, 1)}")
    expected = [f"{t} {year}" for t in SERIES[series][2]]
    got = [_norm(c).lower() for c in header[13:13 + len(expected)]]
    if got != expected:
        raise ParseError(f"{label} row {row_no}: columns after the months changed: {header[13:13 + len(expected)]}")
    extra = header[13 + len(expected):]
    if any(c is not None for c in extra):
        raise ParseError(f"{label} row {row_no}: unexpected header cells {extra}")


def parse_workbook(data: bytes, *, series: str, year: int, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    measure, title, _ = SERIES[series]
    label = f"wi {series} {year}"
    sheet, rows = _read_sheet(data, label)
    label = f"{label} sheet {sheet}"
    if sheet != f"fs-{series}-cy{year}":
        raise ParseError(f"{label}: expected sheet fs-{series}-cy{year}")
    if len(rows) < 6 or _norm(rows[0][0]) != "WISCONSIN" or _norm(rows[2][0]).rstrip("*").strip() != title:
        raise ParseError(f"{label}: title rows are not WISCONSIN / ... / {title}: {[r[0] for r in rows[:3]]}")
    heads = [i for i, r in enumerate(rows) if _norm(r[0]) == "County/Tribe"]
    if len(heads) != 1:
        raise ParseError(f"{label}: expected one County/Tribe header row, found {len(heads)}")
    h = heads[0]
    width = len(rows[h])
    if width < 14:
        raise ParseError(f"{label}: header row has only {width} columns")
    _check_header(rows[h], series, year, label, h + 1)

    # Body: unit rows up to the State Total row, then blanks and an optional footnote.
    body = []
    state_i = None
    for i in range(h + 1, len(rows)):
        if _norm(rows[i][0]).rstrip("*").strip() == "State Total":
            state_i = i
            break
        body.append(i)
    if state_i is None:
        raise ParseError(f"{label}: no State Total row")
    for i in range(state_i + 1, len(rows)):
        r = rows[i]
        if any(c is not None for c in r[1:]) or not (r[0] is None or _norm(r[0]).startswith("*")):
            raise ParseError(f"{label} row {i + 1}: unexpected content after the State Total row: {r[:3]}")
    blank = [i + 1 for i in body if rows[i][0] is None]
    if blank:
        raise ParseError(f"{label} rows {blank}: row with no unit name")

    crosswalk = build_wi_crosswalk(county_codes_path)
    names = [_norm(rows[i][0]) for i in body]
    dupes = sorted({n for n in names if names.count(n) > 1})
    unknown = sorted(set(names) - set(crosswalk))
    missing = sorted(set(crosswalk) - set(names))
    if dupes or unknown or missing or len(names) != N_UNITS:
        raise ParseError(f"{label}: expected {N_UNITS} units; duplicated {dupes}, unknown {unknown}, missing {missing}")

    state_name = _norm(rows[state_i][0])
    out: list[StateRow] = []
    ended = False  # a month with no values has been seen; no later month may have any
    for m in range(1, 13):
        col = m
        cells = [rows[i][col] for i in body] + [rows[state_i][col]]
        if all(c is None for c in cells):
            ended = True
            continue
        if ended:
            raise ParseError(f"{label}: {dt.date(year, m, 1):%B} has values after an unpublished month")
        month = f"{year}-{m:02d}"
        parse = _dollars if measure == "benefits_usd" else _count
        values = []
        for i, name in zip(body + [state_i], names + [state_name]):
            cell = rows[i][col]
            where = f"{label} {get_column_letter(col + 1)}{i + 1} {name} {month}"
            if cell is None:
                raise ParseError(f"{where}: empty cell in a published month")
            values.append(parse(cell, where))
        *unit_values, total = values
        if measure != "benefits_usd" and sum(unit_values) < total:
            raise ParseError(f"{label} {month}: unit sum {sum(unit_values)} is below the unduplicated State Total {total}")
        extra = MONTH_FLAGS.get(month, ())
        for name, v in zip(names, unit_values):
            u: Unit = crosswalk[name]
            out.append(_row(u.county_fips, u.unit_id, name, month, measure, v, extra, vintage, raw_sha256))
        out.append(_row(None, STATE_UNIT_ID, state_name, month, measure, total, ("state_total",) + extra, vintage, raw_sha256))
    if not out:
        raise ParseError(f"{label}: no month has values")
    return out


def _row(fips, unit_id, name, month, measure, value, flags, vintage, raw_sha256) -> StateRow:
    return StateRow(
        state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
        month=month, measure=measure, value=value, flags=tuple(flags),
        source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
    )


def parse_archived(path: Path, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """Parse a workbook archived by fetch.wi under its DHS name, fs-<series>-cy<YY>.xls[x]."""
    m = _FILENAME.match(path.name)
    if not m:
        raise ParseError(f"{path.name}: not a DHS FoodShare workbook name (fs-<series>-cy<YY>.xls[x])")
    return parse_workbook(path.read_bytes(), series=m[1], year=2000 + int(m[2]), vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)


def mover_excess(rows: list[StateRow]) -> dict[tuple[str, str], tuple[int, int]]:
    """(month, measure) -> (unit sum, State Total): the double counting of movers is the difference."""
    sums: dict[tuple[str, str], int] = {}
    totals: dict[tuple[str, str], int] = {}
    for r in rows:
        key = (r.month, r.measure)
        if "state_total" in r.flags:
            totals[key] = r.value
        else:
            sums[key] = sums.get(key, 0) + r.value
    return {k: (sums[k], totals[k]) for k in sorted(sums)}
