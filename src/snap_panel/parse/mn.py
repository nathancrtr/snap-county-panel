"""Parse a Minnesota DHS "SNAP statewide and county level statistics" yearly workbook.

One workbook per calendar year (docs/sources/mn.md). Sheets: `Summary by
Month` (one row per month: Report Month, Nbr Cases, Nbr People, Net
Expenditure, zeros for months not yet published) and one sheet per month
named January .. December. Other sheets (a `Summary by County`, a `CY 2024`)
are ignored. A month sheet is

    rows 1-3   title; row 3 carries the year in column D and the month in E
    row 4      County | County_Name | Nbr_of_Cases | Nbr_of_People | Net Expenditure
    rows 5-91  87 units in DHS code order (crosswalk.mn), then OTHER, then TOTAL
    then       footnotes

Measures: Nbr_of_Cases -> households, Nbr_of_People -> persons, Net
Expenditure -> benefits_usd (dollars and cents, stored as whole dollars
rounded half up). The counts include state-funded food (MFAP, and
state-funded food through MFIP), which FNA does not count, so every row
carries `includes_state_funded`. Even so its persons and households sit below
FNA in every month (docs/sources/mn.md, In brief).

An unpublished month has every unit cell empty and a TOTAL of zeros; it is
skipped, and must come after every published month. A month with some cells
filled and others empty raises. OTHER is emitted as unit `mn:other`; it is
the one row that may be negative (an expenditure of -516 in March 2023, -291
in October 2024, -184 in September 2025: adjustments, by the look of them),
so OTHER alone is read with negatives allowed. TOTAL is
unit `mn:state` with `state_total`, and `component_mismatch` when the units
plus OTHER do not sum to it (counts exactly, dollars within a dollar). The
Summary by Month row for the month must equal TOTAL, or the parse raises.

In four stretches, 18 months in all, cases move between neighboring counties of the
southwest while the sum of six (Lincoln, Lyon, Murray, Pipestone, Redwood and
Rock) hardly moves: Lincoln loses two thirds of its people from one month to the
next, or Redwood half, and Murray, Pipestone and Rock gain them. The rows that
moved carry `doubtful_value` in those months (SHIFTED; decided 2026-12-22;
docs/sources/mn.md, *In brief*), and a named row printing other persons stops
the parse.

Refused: a month after RULED_THROUGH (above), a missing Summary or month sheet, a row-3 year or month that
disagrees with the file and sheet, a changed header, a unit list that is not
the crosswalk's in order, a non-integer count, a negative or non-money
amount, a non-zero TOTAL with empty units, a published month after an
unpublished one, and a Summary row that differs from TOTAL.
"""

from __future__ import annotations

import io
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl

from snap_panel.crosswalk.mn import OTHER, OTHER_UNIT_ID, STATE_FIPS, build_mn_crosswalk
from snap_panel.fetch.mn import workbook_year
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "mn"
STATE_UNIT_ID = "mn:state"
STATE_NAME = "TOTAL"
FIRST_MONTH = "2023-01"
FLAGS = ("includes_state_funded",)

DOUBT_FLAG = "doubtful_value"
# Each stretch: its first month, and unit -> its persons as printed, month by month. A stretch is
# the months in which Lincoln's or Redwood's share of the six counties' persons is 15 percent or
# more under its median; its rows are those whose persons moved more than 5 percent into it.
# The last runs to the last month published by 2026-12-22. A later month needs a ruling of its
# own, since Redwood had not returned to its earlier count, and the parse stops at one until
# RULED_THROUGH is moved: without the flag its page would lead with the figure as sound.
SHIFTED: tuple[tuple[str, dict[str, tuple[int, ...]]], ...] = (
    ("2023-07", {  # to 2023-09
        "mn:41": (97, 92, 141),  # Lincoln
        "mn:51": (594, 594, 529),  # Murray
        "mn:59": (774, 768, 751),  # Pipestone
    }),
    ("2024-04", {  # to 2024-06
        "mn:41": (85, 84, 98),  # Lincoln
        "mn:59": (787, 772, 773),  # Pipestone
        "mn:67": (670, 678, 691),  # Rock
    }),
    ("2024-12", {  # to 2025-04
        "mn:41": (98, 105, 109, 170, 177),  # Lincoln
        "mn:51": (529, 499, 484, 485, 486),  # Murray
        "mn:59": (695, 691, 683, 647, 636),  # Pipestone
        "mn:67": (710, 687, 682, 630, 619),  # Rock
    }),
    ("2025-09", {  # to 2026-03
        "mn:41": (233, 99, 101, 100, 214, 212, 214),  # Lincoln
        "mn:51": (588, 606, 603, 567, 539, 539, 526),  # Murray
        "mn:59": (776, 849, 855, 777, 669, 606, 602),  # Pipestone
        "mn:64": (534, 518, 474, 613, 760, 874, 885),  # Redwood
        "mn:67": (889, 913, 894, 844, 725, 685, 686),  # Rock
    }),
)


# The last month someone has looked at for the shift. For a new one, read the six counties'
# persons, add the month to the last stretch where it goes on, and move this either way.
RULED_THROUGH = "2026-03"


def _doubted() -> dict[tuple[str, str], int]:
    """(unit, month) -> the persons SHIFTED names."""
    out = {}
    for first, units in SHIFTED:
        start = int(first[:4]) * 12 + int(first[5:]) - 1
        for unit, persons in units.items():
            for i, v in enumerate(persons):
                out[unit, f"{(start + i) // 12:04d}-{(start + i) % 12 + 1:02d}"] = v
    return out


DOUBTED = _doubted()

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
SUMMARY_SHEET = "Summary by Month"
SUMMARY_HEADER = ("Report Month", "Nbr Cases", "Nbr People", "Net Expenditure")
HEADER = ("County", "County_Name", "Nbr_of_Cases", "Nbr_of_People", "Net Expenditure")
HEADER_ROW = 3  # zero-based index of row 4
MEASURES = ("households", "persons", "benefits_usd")


def _norm(cell) -> str:
    return " ".join(str(cell).split()) if cell is not None else ""


def _count(cell, where: str, *, signed: bool = False) -> int:
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: not a count: {cell!r}")
    if isinstance(cell, float) and not cell.is_integer():
        raise ParseError(f"{where}: non-integer count {cell!r}")
    if cell < 0 and not signed:
        raise ParseError(f"{where}: negative count {cell!r}")
    return int(cell)


def _cents(cell, where: str, *, signed: bool = False) -> int:
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: not an amount: {cell!r}")
    cents = round(cell * 100)
    if abs(cell * 100 - cents) > 1e-3 or (cents < 0 and not signed):
        raise ParseError(f"{where}: not an amount in dollars and cents: {cell!r}")
    return int(cents)


def _dollars(cents: int) -> int:
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _code(cell) -> str:
    """DHS codes are ints except Red Lake's '93'; compare them as strings."""
    if isinstance(cell, float) and cell.is_integer():
        cell = int(cell)
    return _norm(cell)


def read_summary(ws, label: str) -> dict[str, tuple[int, int, int]]:
    """'YYYY-MM' -> (cases, people, cents) from the Summary by Month sheet."""
    rows = list(ws.iter_rows(values_only=True))
    if not rows or tuple(_norm(c) for c in rows[0][:4]) != SUMMARY_HEADER:
        raise ParseError(f"{label} {SUMMARY_SHEET}: header is {rows[0][:4] if rows else None}, expected {SUMMARY_HEADER}")
    out = {}
    for i, r in enumerate(rows[1:], start=2):
        if r[0] is None:
            continue
        parts = _norm(r[0]).split()
        if len(parts) != 2 or parts[0] not in MONTHS or not parts[1].isdigit():
            raise ParseError(f"{label} {SUMMARY_SHEET} row {i}: Report Month {r[0]!r} is not '<Month> <YYYY>'")
        month = f"{int(parts[1]):04d}-{MONTHS.index(parts[0]) + 1:02d}"
        where = f"{label} {SUMMARY_SHEET} row {i}"
        out[month] = (_count(r[1], where), _count(r[2], where), _cents(r[3], where))
    return out


def parse_workbook(data: bytes, *, year: int, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, label: str | None = None) -> list[StateRow]:
    label = label or f"mn {year}"
    units = build_mn_crosswalk(county_codes_path)
    expected_units = list(units.values())
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    try:
        missing = [s for s in [SUMMARY_SHEET, *MONTHS] if s not in wb.sheetnames]
        if missing:
            raise ParseError(f"{label}: sheets missing: {missing}; found {wb.sheetnames}")
        summary = read_summary(wb[SUMMARY_SHEET], label)
        out: list[StateRow] = []
        ended = False
        for m, sheet_name in enumerate(MONTHS, start=1):
            month = f"{year:04d}-{m:02d}"
            where = f"{label} sheet {sheet_name}"
            rows = list(wb[sheet_name].iter_rows(values_only=True))
            if len(rows) < HEADER_ROW + len(expected_units) + 3:
                raise ParseError(f"{where}: only {len(rows)} rows")
            title = rows[HEADER_ROW - 1]
            if (_norm(title[3]), _norm(title[4])) != (str(year), sheet_name):
                raise ParseError(f"{where}: row 3 says {title[3]!r} {title[4]!r}, expected {year} {sheet_name}")
            if tuple(_norm(c) for c in rows[HEADER_ROW][:5]) != HEADER:
                raise ParseError(f"{where}: header is {rows[HEADER_ROW][:5]}, expected {HEADER}")
            body = rows[HEADER_ROW + 1 : HEADER_ROW + 1 + len(expected_units) + 2]
            unit_rows, other_row, total_row = body[:-2], body[-2], body[-1]
            for r, u in zip(unit_rows, expected_units):
                if (_code(r[0]), _norm(r[1])) != (u.code, u.name):
                    raise ParseError(f"{where}: unit row {r[:2]!r} where the crosswalk expects {u.code} {u.name}")
            if (_norm(other_row[0]), _norm(other_row[1])) != (OTHER, OTHER) or (other_row[0] is None) or _norm(total_row[1]) != STATE_NAME or total_row[0] is not None:
                raise ParseError(f"{where}: rows after the units are {other_row[:2]!r} and {total_row[:2]!r}, expected OTHER and TOTAL")
            value_rows = [*unit_rows, other_row]
            cells = [c for r in value_rows for c in r[2:5]]
            if all(c is None for c in cells):
                if tuple(total_row[2:5]) != (0, 0, 0):
                    raise ParseError(f"{where}: no unit values but TOTAL is {total_row[2:5]!r}")
                ended = True
                continue
            if ended:
                raise ParseError(f"{where}: values after an unpublished month")
            if any(c is None for c in cells):
                raise ParseError(f"{where}: some unit cells are empty in a published month")
            if month < FIRST_MONTH:
                continue
            if month > RULED_THROUGH:
                raise ParseError(f"{where}: a month after {RULED_THROUGH}, the last one checked for cases moving between the southwest "
                                 "counties; add it to SHIFTED if they still have, and move RULED_THROUGH (docs/sources/mn.md, In brief)")

            def emit(unit_id: str, fips: str | None, name: str, measure: str, value: int, flags: tuple[str, ...]) -> None:
                out.append(StateRow(STATE_FIPS, fips, unit_id, name, month, measure, value, flags, SOURCE_ID, vintage, raw_sha256))

            sums = [0, 0, 0]
            for r, u in zip(unit_rows, expected_units):
                vals = (_count(r[2], f"{where} {u.name}"), _count(r[3], f"{where} {u.name}"), _cents(r[4], f"{where} {u.name}"))
                for i, v in enumerate(vals):
                    sums[i] += v
                printed = DOUBTED.get((u.unit_id, month))
                if printed is not None and vals[1] != printed:
                    raise ParseError(f"{where} {u.name}: {vals[1]} people, and SHIFTED names {printed}; the workbook was revised")
                flags = FLAGS if printed is None else FLAGS + (DOUBT_FLAG,)
                emit(u.unit_id, u.county_fips, u.name, "households", vals[0], flags)
                emit(u.unit_id, u.county_fips, u.name, "persons", vals[1], flags)
                emit(u.unit_id, u.county_fips, u.name, "benefits_usd", _dollars(vals[2]), flags)
            ov = (_count(other_row[2], f"{where} OTHER", signed=True), _count(other_row[3], f"{where} OTHER", signed=True), _cents(other_row[4], f"{where} OTHER", signed=True))
            for i, v in enumerate(ov):
                sums[i] += v
            emit(OTHER_UNIT_ID, None, OTHER, "households", ov[0], FLAGS)
            emit(OTHER_UNIT_ID, None, OTHER, "persons", ov[1], FLAGS)
            emit(OTHER_UNIT_ID, None, OTHER, "benefits_usd", _dollars(ov[2]), FLAGS)
            tv = (_count(total_row[2], f"{where} TOTAL"), _count(total_row[3], f"{where} TOTAL"), _cents(total_row[4], f"{where} TOTAL"))
            if month in summary and summary[month] != tv:
                raise ParseError(f"{where}: TOTAL {tv} differs from {SUMMARY_SHEET} {summary[month]}")
            if month not in summary:
                raise ParseError(f"{where}: {SUMMARY_SHEET} has no row for {sheet_name} {year}")
            mismatch = ("component_mismatch",) if (sums[0], sums[1]) != tv[:2] or abs(sums[2] - tv[2]) > 100 else ()
            flags = ("state_total",) + FLAGS + mismatch
            emit(STATE_UNIT_ID, None, STATE_NAME, "households", tv[0], flags)
            emit(STATE_UNIT_ID, None, STATE_NAME, "persons", tv[1], flags)
            emit(STATE_UNIT_ID, None, STATE_NAME, "benefits_usd", _dollars(tv[2]), flags)
        return out
    finally:
        wb.close()


def parse_archived(path: Path, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """Parse a workbook archived under its DHS name, snap-cy<YYYY>..._tcm1053-<id>.xlsx."""
    try:
        year = workbook_year(path.name)
    except ValueError as e:
        raise ParseError(str(e)) from e
    return parse_workbook(path.read_bytes(), year=year, vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path, label=path.name)
