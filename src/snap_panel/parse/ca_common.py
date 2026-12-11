"""What California's CDSS workbooks share: the unit check, the cell readers,
the statewide-row builder and the mechanism-row constructor.

Every DSSDS data table (CF 256, CF 296, CF 18) is one long sheet with the
same seven key columns, `Date | County Name | (blank) | County Code | SFY |
FFY | Report Month`, one row per county-month, Statewide (code "00") first
and the 58 counties ("01" Alameda ... "58" Yuba) after it. The helpers here
are the parts of reading that do not depend on which report it is.
"""

from __future__ import annotations

import calendar
import datetime as dt
import io
import re
from collections import defaultdict
from collections.abc import Collection
from pathlib import Path

import openpyxl

from snap_panel.crosswalk.ca import STATE_CODE, STATE_FIPS, STATE_ROW_NAME, CrosswalkError, build_ca_crosswalk
from snap_panel.parse.common import MechanismRow, ParseError, StateRow

SOURCE_ID = "ca"
STATE_UNIT_ID = "ca:state"
N_COUNTIES = 58
KEY_COLUMNS = ["Date", "County Name", "", "County Code", "SFY", "FFY", "Report Month"]  # the machine header before the first data cell

EXCEL_ERRORS = ("#VALUE!", "#DIV/0!", "#N/A", "#REF!", "#NAME?", "#NUM!", "#NULL!")
NOT_REPORTED = ("n/a", "blank")  # printed in a cell in place of a value


def norm(v) -> str:
    return " ".join(str(v).split()) if v is not None else ""


def get(row: tuple, i: int):
    return row[i] if i < len(row) else None


def blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def count(v, where: str) -> int:
    if isinstance(v, bool):
        raise ParseError(f"{where}: not a count: {v!r}")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if not isinstance(v, int) or v < 0:
        raise ParseError(f"{where}: not a count: {v!r}")
    return v


def month(v, where: str) -> str:
    if not isinstance(v, dt.datetime) or v.day != 1 or v.time() != dt.time(0):
        raise ParseError(f"{where}: not a first-of-month date: {v!r}")
    return f"{v.year}-{v.month:02d}"


def impossible_count(v) -> bool:
    """A number that cannot be a count: negative, or not a whole number."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and (v < 0 or (isinstance(v, float) and not v.is_integer()))


def cell_flag(v) -> str | None:
    """The null flag for a cell with no value, or None when the cell holds
    something to read: blank or `*` is `suppressed`, an Excel error is
    `source_error`, a printed placeholder (`n/a`, `BLANK`) is `not_reported`."""
    if blank(v) or (isinstance(v, str) and v.strip() == "*"):
        return "suppressed"
    if isinstance(v, str) and v.strip() in EXCEL_ERRORS:
        return "source_error"
    if isinstance(v, str) and v.strip().lower() in NOT_REPORTED:
        return "not_reported"
    return None


def count_flag(v) -> str | None:
    """cell_flag, plus `source_defect` for a number no count can be."""
    flag = cell_flag(v)
    if flag is None and impossible_count(v):
        return "source_defect"
    return flag


def month_bounds(ym: str) -> tuple[dt.date, dt.date]:
    y, m = int(ym[:4]), int(ym[5:])
    return dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1])


class Units:
    """CDSS county code -> (unit id, county FIPS, printed name), checking printed names."""

    def __init__(self, county_codes_path: Path | None):
        try:
            self.xwalk = build_ca_crosswalk(county_codes_path)
        except CrosswalkError as e:
            raise ParseError(str(e)) from e

    def check(self, code: str, name, where: str) -> str:
        if code == STATE_CODE:
            if name != STATE_ROW_NAME:
                raise ParseError(f"{where}: code {code} is {name!r}, expected {STATE_ROW_NAME!r}")
            return code
        if code not in self.xwalk:
            raise ParseError(f"{where}: unknown county code {code!r} ({name!r})")
        if name != self.xwalk[code][0]:
            raise ParseError(f"{where}: code {code} is {name!r}, but Census names {self.xwalk[code][1].county_fips} {self.xwalk[code][0]!r}")
        return code

    def code_for_name(self, name: str, where: str) -> str:
        """The code of a county the workbook names in prose (a Release Summary comment)."""
        hits = [code for code, (printed, _) in self.xwalk.items() if printed == name]
        if len(hits) != 1:
            raise ParseError(f"{where}: {name!r} is not a California county name")
        return hits[0]

    def unit(self, code: str) -> tuple[str, str | None, str]:
        if code == STATE_CODE:
            return STATE_UNIT_ID, None, STATE_ROW_NAME
        name, county = self.xwalk[code]
        return f"{SOURCE_ID}:{code}", county.county_fips, name


# A county row equal to another county's in every data cell is a copy when at least this many of
# its cells are neither blank nor zero. In every archived CF 256, CF 296 and CF 18 file and both
# dashboard workbooks, two counties' rows agree in every cell only where one prints the other's
# (48 to 66 cells neither blank nor zero) or where both are blank or zero throughout. A small
# county's few nonzero cells could agree with another's by chance; ten keeps such a pair out.
COPY_MIN_CELLS = 10


def _cell_key(v):
    return None if blank(v) or (isinstance(v, str) and v.strip() == "*") else v


def check_copied_rows(sheet: str, rows: dict[tuple[str, str], tuple[str, tuple]], named: Collection[tuple[str, str]] = ()) -> None:
    """Refuse a county row that prints another county's row.

    `rows` maps (county code, period) to (printed name, the row's data cells as
    printed), every row of the sheet read. Two rows of different counties, in
    any periods, that are equal in every data cell (blank and `*` alike) with at
    least COPY_MIN_CELLS cells neither blank nor zero, are refused unless one of
    them is in `named`, the rows the parser names as source defects. The
    Statewide row takes no part.
    """
    groups: dict[tuple, list[tuple[str, str]]] = defaultdict(list)
    names: dict[str, str] = {}
    for (code, period), (name, cells) in rows.items():
        if code == STATE_CODE:
            continue
        key = [_cell_key(v) for v in cells]
        while key and key[-1] is None:
            key.pop()
        groups[tuple(key)].append((code, period))
        names[code] = name
    copies = []
    for cells, keys in groups.items():
        substantive = sum(1 for v in cells if v is not None and v != 0)
        if substantive < COPY_MIN_CELLS:
            continue
        unnamed = [k for k in keys if k not in named]
        if len({code for code, _ in unnamed}) < 2 and len(unnamed) < len(keys):
            continue  # a named copy and the row it copies
        if len({code for code, _ in keys}) < 2:
            continue  # one county's rows in two periods: not this check
        copies.append(" = ".join(f"{names[c]} ({c}) {p}" for c, p in sorted(keys)) + f" ({substantive} cells neither blank nor zero)")
    if copies:
        raise ParseError(f"{sheet}: county rows equal to another county's in every cell; name the copy once read:\n  " + "\n  ".join(sorted(copies)))


def check_units(codes_by_period: dict, what: str) -> None:
    expected = {STATE_CODE} | {f"{n:02d}" for n in range(1, N_COUNTIES + 1)}
    for period, codes in codes_by_period.items():
        if len(codes) != len(set(codes)) or set(codes) != expected:
            dupes = sorted({c for c in codes if codes.count(c) > 1})
            raise ParseError(
                f"{what} {period}: expected the statewide row and {N_COUNTIES} counties once each, got {len(codes)} rows; "
                f"missing {sorted(expected - set(codes))}, extra {sorted(set(codes) - expected)}, repeated {dupes}"
            )


def state_rows(recs: list[dict], units: Units, *, vintage: str, raw_sha256: str, absent: frozenset[tuple[str, str]] = frozenset()) -> list[StateRow]:
    """recs: dicts with code, month, measure, value, flags (list). Flags the statewide
    row `state_total`, plus `component_mismatch` where every county in the
    statewide figure is known and their sum differs from it. `absent` is the
    (month, code) pairs of counties outside that figure: the ones the Release
    Summary says did not report, which CDSS leaves out of Statewide."""
    county_sums: dict[tuple[str, str], list[int | None]] = defaultdict(list)
    for r in recs:
        if r["code"] != STATE_CODE and (r["month"], r["code"]) not in absent:
            county_sums[(r["month"], r["measure"])].append(r["value"])
    out = []
    for r in recs:
        flags = list(r["flags"])
        if r["code"] == STATE_CODE:
            flags.insert(0, "state_total")
            parts = county_sums[(r["month"], r["measure"])]
            if r["value"] is not None and None not in parts and sum(parts) != r["value"]:
                flags.append("component_mismatch")
        unit_id, fips, name = units.unit(r["code"])
        out.append(StateRow(
            state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
            month=r["month"], measure=r["measure"], value=r["value"], flags=tuple(flags),
            source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
        ))
    return out


def mechanism_row(units: Units, code: str, period_type: str, bounds, measure: str, value, unit: str, flags: list[str], *, vintage, raw_sha256) -> MechanismRow:
    unit_id, fips, name = units.unit(code)
    if code == STATE_CODE:
        flags = ["state_total"] + flags
    return MechanismRow(
        state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
        period_type=period_type, period_start=bounds[0], period_end=bounds[1], measure=measure,
        value=value, unit=unit, flags=tuple(flags), source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
    )


def one_sheet_rows(data: bytes, names: tuple[str, ...]) -> tuple[str, list[tuple]]:
    """The rows of the one sheet among `names` the workbook has, with its name.

    For a sheet the publisher has renamed between releases. None of the names,
    or more than one, is refused: two data sheets would need a choice.
    """
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        found = [n for n in names if n in wb.sheetnames]
        if len(found) != 1:
            raise ParseError(f"workbook has {len(found)} of the sheets {list(names)}, expected exactly one; sheets are {wb.sheetnames}")
        return found[0], list(wb[found[0]].iter_rows(values_only=True))
    finally:
        wb.close()


def sheet_rows(data: bytes, sheets: list[str]) -> dict[str, list[tuple]]:
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        missing = [s for s in sheets if s not in wb.sheetnames]
        if missing:
            raise ParseError(f"workbook has no sheet {missing}; sheets are {wb.sheetnames}")
        return {s: list(wb[s].iter_rows(values_only=True)) for s in sheets}
    finally:
        wb.close()


RELEASE_SHEET = "Release Summary"
RELEASE_HEADER = ["REPORT MONTH", "RELEASE DATE", "COMMENTS"]
ALL_REPORTING = "All reporting"
NOT_REPORTING = "Not reporting:"


def parse_release_summary(rows: list[tuple], units: Units, *, title: str) -> dict[str, set[str]]:
    """The `Release Summary` sheet: month -> codes of the counties it says did
    not report that month ("Not reporting: Lake and San Joaquin"). Its A2
    must be `title`."""
    sheet = RELEASE_SHEET
    if len(rows) < 5 or norm(get(rows[1], 0)) != title:
        raise ParseError(f"{sheet} A2: expected {title!r}, got {norm(get(rows[1], 0)) if len(rows) > 1 else None!r}")
    if [norm(v) for v in rows[3][:3]] != RELEASE_HEADER:
        raise ParseError(f"{sheet} row 4: expected {RELEASE_HEADER}, got {[norm(v) for v in rows[3][:3]]}")
    out: dict[str, set[str]] = {}
    for i, row in enumerate(rows[4:], start=5):
        if all(blank(v) for v in row):
            continue
        where = f"{sheet} row {i}"
        m = month(get(row, 0), f"{where} report month")
        if not isinstance(get(row, 1), dt.datetime):
            raise ParseError(f"{where}: release date is not a date: {get(row, 1)!r}")
        comment = norm(get(row, 2))
        if comment == ALL_REPORTING:
            codes: set[str] = set()
        elif comment.startswith(NOT_REPORTING):
            names = [n.strip() for n in re.split(r",|\band\b", comment[len(NOT_REPORTING):]) if n.strip()]
            codes = {units.code_for_name(n, where) for n in names}
        else:
            raise ParseError(f"{where}: comment {comment!r} is neither {ALL_REPORTING!r} nor {NOT_REPORTING!r} and a county")
        if m in out:
            raise ParseError(f"{where}: {m} listed twice")
        out[m] = codes
    if not out:
        raise ParseError(f"{sheet}: no report months")
    return out


def check_not_reporting(sheet: str, codes_by_month: dict, blank_by_month: dict, not_reporting: dict[str, set[str]]) -> None:
    """The data sheet's months are the summary's, and in each month the counties
    whose every cell is blank are exactly the ones the summary names."""
    if set(codes_by_month) != set(not_reporting):
        raise ParseError(f"{sheet} holds months {sorted(codes_by_month)} but {RELEASE_SHEET} lists {sorted(not_reporting)}")
    for m in sorted(codes_by_month):
        if set(blank_by_month.get(m, ())) != not_reporting[m]:
            raise ParseError(
                f"{sheet} {m}: counties with every cell blank are {sorted(blank_by_month.get(m, ()))}, "
                f"but {RELEASE_SHEET} says not reporting {sorted(not_reporting[m])}"
            )
