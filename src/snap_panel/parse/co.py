"""Parse Colorado CDHS yearly workbooks: caseload ("Issuance data") and applications.

Each workbook covers one calendar year, one sheet per month named MMYY
("0725"), plus "CY AVG" (formulas) and "Definitions". Sheets for months not
yet published exist with county names and no values; they are skipped. Any
other sheet name, a year that differs from the workbook's, or a header that
differs after lower-casing and collapsing whitespace raises. Columns to the
right of the header and rows below the table must be empty (the 2024 and 2025
caseload sheets are 26 columns by 266 or 1000 rows, all blank past the table).

Caseload sheets: 64 counties (upper case, alphabetical) then STATEWIDE TOTAL.

    Issuance Amount                 -> benefits_usd       (dollars and cents)
    Case Count                      -> households
    Client Count                    -> persons
    Non-Public Assistance Cases     -> households_non_pa
    Non-Public Assistance Clients   -> persons_non_pa
    Public Assistance Cases         -> households_pa
    Public Assistance Clients       -> persons_pa

"Public assistance" is cash assistance; the Definitions sheet calls PA and
non-PA "mutually exclusive subgroups" of the totals, so a total that differs
from its two parts is flagged `component_mismatch`. Counts arrive as floats
(31947.0) and must be whole. Issuance is stored as whole dollars, rounded
half up, because every other source's benefits_usd is whole dollars.

A few small counties print "-" in the PA columns (San Juan, Hinsdale). Their
totals equal the non-PA figures, so the dash reads as zero, but the sheet does
not say so: the value is null and flagged `not_reported`, as FNA's "--" is.
"-" anywhere else raises, as does an empty cell in a sheet that has values.

STATEWIDE TOTAL is emitted as unit "co:state" with county_fips None and the
flag `state_total`. It must equal the county sums or the sheet is refused:
counts exactly, issuance at whole-dollar precision, because some months print
the statewide issuance as a whole-dollar figure (June 2025: 123,043,091.00
against a county sum of 123,043,091.09).

A county cell the sheet itself contradicts is named in DEFECT_CELLS with the
value it prints, and is null with `source_defect`. The two so far are Denver's
(decided 2026-12-22): its non-PA clients of October 2026 are 100 more, and its
non-PA cases of November 2026 one fewer, than both the county's own total less
its PA figure and the statewide figure less the other 63 counties. Those two
must agree with each other or the sheet is refused. A named cell that prints
another value is read like any other, and so is one the totals have come to
agree with, so a corrected workbook needs no change
here: it passes when the counties sum to the statewide row and is refused when
they do not.

Application sheets: "County | Applications Count", 64 counties, no total, and
a last row reading "Cells with <30 counts have been suppressed per Department
policy..." which must be present. A blank cell is suppressed: null with the
flag `suppressed`. A printed 0 is kept (Hinsdale prints 0 in some months).
CDHS lags the counts a month to let applications be processed, so the latest
month is one behind the caseload; months are stored as labeled.

Caseload months are benefit months: persons and households equal the FNA
state figures for the same month.
"""

from __future__ import annotations

import io
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter

from snap_panel.crosswalk.counties import County, counties_for_state
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "co"
STATE_FIPS = "08"
STATE_UNIT_ID = "co:state"
STATE_ROW_NAME = "STATEWIDE TOTAL"
N_COUNTIES = 64
OTHER_SHEETS = frozenset({"CY AVG", "Definitions"})
SUPPRESSION_NOTE = "Cells with <30 counts have been suppressed per Department policy."
DASH = "-"

# normalized header -> measure; None for the county name column
CASELOAD_COLUMNS = {
    "county": None,
    "issuance amount": "benefits_usd",
    "case count": "households",
    "client count": "persons",
    "non-public assistance cases": "households_non_pa",
    "non-public assistance clients": "persons_non_pa",
    "public assistance cases": "households_pa",
    "public assistance clients": "persons_pa",
}
APPLICATION_COLUMNS = {"county": None, "applications count": "applications"}
DASH_MEASURES = frozenset({"households_pa", "persons_pa"})
# total -> (non-PA part, PA part)
COMPONENTS = {"households": ("households_non_pa", "households_pa"), "persons": ("persons_non_pa", "persons_pa")}
DEFECT_FLAG = "source_defect"
# (month, county as printed, non-PA measure) -> the wrong value printed
DEFECT_CELLS = {
    ("2026-10", "DENVER", "persons_non_pa"): 83995,  # 93,255 clients less 9,360 on PA is 83,895
    ("2026-11", "DENVER", "households_non_pa"): 49262,  # 54,987 cases less 5,724 on PA is 49,263
}

_SHEET = re.compile(r"^(\d{2})(\d{2})$")


def normalize_header(cell) -> str:
    return " ".join(str(cell).split()).lower() if cell is not None else ""


def _count(cell, where: str) -> int | None:
    if cell is None:
        return None
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: not a count: {cell!r}")
    if isinstance(cell, float) and not cell.is_integer():
        raise ParseError(f"{where}: non-integer count {cell!r}")
    if cell < 0:
        raise ParseError(f"{where}: negative count {cell!r}")
    return int(cell)


def _cents(cell, where: str) -> int | None:
    if cell is None:
        return None
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: not an amount: {cell!r}")
    d = Decimal(repr(cell))
    if d != d.quantize(Decimal("0.01")) or d < 0:
        raise ParseError(f"{where}: not an amount in dollars and cents: {cell!r}")
    return int(d * 100)


def _dollars(cents: int) -> int:
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _county_lookup(county_codes_path: Path | None) -> dict[str, County]:
    return {name.upper(): c for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}


def month_sheets(wb, year: int, label: str) -> list[tuple[str, object]]:
    """(YYYY-MM, worksheet) for every MMYY sheet; other sheets must be known."""
    out = []
    for ws in wb.worksheets:
        m = _SHEET.match(ws.title)
        if m is None:
            if ws.title.strip() not in OTHER_SHEETS:
                raise ParseError(f"{label}: unexpected sheet {ws.title!r}")
            continue
        mm, yy = int(m[1]), int(m[2])
        if not 1 <= mm <= 12 or 2000 + yy != year:
            raise ParseError(f"{label} sheet {ws.title}: not a month of {year}")
        out.append((f"{year}-{mm:02d}", ws))
    if not out:
        raise ParseError(f"{label}: no MMYY month sheets")
    return out


def _table(ws, columns: dict[str, str | None], label: str) -> list[tuple[int, list]]:
    """(sheet row number, cells) for each non-empty row below the header, after
    checking the header and that nothing sits right of it."""
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ParseError(f"{label}: empty sheet")
    header = list(rows[0])
    while header and header[-1] is None:
        header.pop()
    if [normalize_header(c) for c in header] != list(columns):
        raise ParseError(f"{label}: header changed: {rows[0][:len(header)]}")
    width = len(header)
    out = []
    for i, r in enumerate(rows[1:], start=2):
        if any(c is not None for c in r[width:]):
            raise ParseError(f"{label} row {i}: values right of the table: {r[width:]}")
        if any(c is not None for c in r[:width]):
            out.append((i, list(r[:width]) + [None] * (width - len(r))))
    return out


def _check_counties(names: list[str], lookup: dict[str, County], label: str) -> None:
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ParseError(f"{label}: county listed twice: {dupes}")
    unknown = sorted(set(names) - set(lookup))
    if unknown:
        raise ParseError(f"{label}: not Colorado counties: {unknown}")
    missing = sorted(set(lookup) - set(names))
    if missing or len(names) != N_COUNTIES:
        raise ParseError(f"{label}: expected {N_COUNTIES} counties, missing {missing}")


def _row(fips, unit_id, name, month, measure, value, flags, vintage, raw_sha256) -> StateRow:
    return StateRow(
        state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
        month=month, measure=measure, value=value, flags=tuple(flags),
        source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
    )


def _caseload_sheet(ws, month: str, lookup, *, vintage: str, raw_sha256: str, label: str) -> list[StateRow]:
    body = _table(ws, CASELOAD_COLUMNS, label)
    names = [str(r[0]).strip() if r[0] is not None else None for _, r in body]
    if STATE_ROW_NAME not in names:
        raise ParseError(f"{label}: no {STATE_ROW_NAME!r} row")
    k = names.index(STATE_ROW_NAME)
    if k != len(body) - 1:
        raise ParseError(f"{label} row {body[k + 1][0]}: rows after {STATE_ROW_NAME!r}")
    for (i, _), n in zip(body, names):
        if n is None:
            raise ParseError(f"{label} row {i}: values with no county name")
    _check_counties(names[:k], lookup, label)

    cells = [(i, r[1:]) for i, r in body]
    if all(c is None for _, vals in cells for c in vals):
        return []  # month not yet published
    measures = list(CASELOAD_COLUMNS.values())[1:]
    parsed: list[dict[str, int | None]] = []
    for (i, vals), name in zip(cells, names):
        rec: dict[str, int | None] = {}
        for col, (measure, cell) in enumerate(zip(measures, vals), start=2):
            where = f"{label} {get_column_letter(col)}{i} {name} {measure}"
            if cell is None:
                raise ParseError(f"{where}: empty cell in a sheet with values")
            if isinstance(cell, str) and cell.strip() == DASH:
                if measure not in DASH_MEASURES:
                    raise ParseError(f"{where}: '-' outside the public assistance columns")
                rec[measure] = None
            else:
                rec[measure] = _cents(cell, where) if measure == "benefits_usd" else _count(cell, where)
        parsed.append(rec)

    *counties, state = parsed
    defects: set[tuple[str, str]] = set()  # (county, measure) nulled as DEFECT_CELLS names them
    for (m, name, measure), printed in DEFECT_CELLS.items():
        if m != month:
            continue
        rec = counties[names.index(name)]
        if rec[measure] != printed:
            continue  # corrected, or wrong some other way: the statewide check below decides
        whole, pa = next((t, parts[1]) for t, parts in COMPONENTS.items() if parts[0] == measure)
        by_row = rec[whole] - (rec[pa] or 0)
        by_column = (state[measure] or 0) - sum(r[measure] for r in counties if r is not rec)
        if by_row != by_column:
            raise ParseError(f"{label}: {name} {measure} prints {printed}, which DEFECT_CELLS names, but its row gives {by_row} and {STATE_ROW_NAME} gives {by_column}")
        if by_row == printed:
            continue  # the totals moved to meet the cell: it is right now
        rec[measure] = None
        defects.add((name, measure))
    for measure in measures:
        if any(d[1] == measure for d in defects):
            continue  # checked above, against the county's own row
        total = sum(r[measure] for r in counties if r[measure] is not None)
        stated = state[measure]
        if stated is None:
            raise ParseError(f"{label}: {STATE_ROW_NAME} {measure} is '-'")
        if (_dollars(total) != _dollars(stated)) if measure == "benefits_usd" else (total != stated):
            unit = " (cents)" if measure == "benefits_usd" else ""
            raise ParseError(f"{label}: {STATE_ROW_NAME} {measure}{unit} {stated} differs from the county sum {total}")

    rows: list[StateRow] = []
    for name, rec in zip(names, parsed):
        is_state = name == STATE_ROW_NAME
        fips, unit_id = (None, STATE_UNIT_ID) if is_state else (lookup[name].county_fips, f"co:{lookup[name].county_fips}")
        for measure in measures:
            v = rec[measure]
            flags = ["state_total"] if is_state else []
            if v is None:
                flags.append(DEFECT_FLAG if (name, measure) in defects else "not_reported")
            elif measure == "benefits_usd":
                v = _dollars(v)
            elif measure in COMPONENTS:
                parts = [rec[p] for p in COMPONENTS[measure]]
                if not any((name, p) in defects for p in COMPONENTS[measure]) and sum(p or 0 for p in parts) != v:
                    flags.append("component_mismatch")
            rows.append(_row(fips, unit_id, name, month, measure, v, flags, vintage, raw_sha256))
    return rows


def _applications_sheet(ws, month: str, lookup, *, vintage: str, raw_sha256: str, label: str) -> list[StateRow]:
    body = _table(ws, APPLICATION_COLUMNS, label)
    if not body or not str(body[-1][1][0] or "").startswith(SUPPRESSION_NOTE):
        raise ParseError(f"{label}: last row is not the suppression note {SUPPRESSION_NOTE!r}")
    i_note, note = body[-1]
    if note[1] is not None:
        raise ParseError(f"{label} row {i_note}: value beside the suppression note")
    body = body[:-1]
    for i, r in body:
        if r[0] is None:
            raise ParseError(f"{label} row {i}: value with no county name")
    names = [str(r[0]).strip() for _, r in body]
    _check_counties(names, lookup, label)
    if all(r[1] is None for _, r in body):
        return []  # month not yet published
    rows = []
    for (i, r), name in zip(body, names):
        v = _count(r[1], f"{label} B{i} {name} applications")
        c = lookup[name]
        rows.append(_row(c.county_fips, f"co:{c.county_fips}", name, month, "applications", v, ["suppressed"] if v is None else [], vintage, raw_sha256))
    return rows


def _parse(data: bytes, sheet_parser, *, year: int, series: str, vintage: str, raw_sha256: str, county_codes_path: Path | None) -> list[StateRow]:
    lookup = _county_lookup(county_codes_path)
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    label = f"{year} {series}"
    rows: list[StateRow] = []
    for month, ws in month_sheets(wb, year, label):
        rows += sheet_parser(ws, month, lookup, vintage=vintage, raw_sha256=raw_sha256, label=f"{label} sheet {ws.title}")
    if not rows:
        raise ParseError(f"{label}: every month sheet is empty")
    return rows


def parse_caseload(data: bytes, *, year: int, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    return _parse(data, _caseload_sheet, year=year, series="caseload", vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)


def parse_applications(data: bytes, *, year: int, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    return _parse(data, _applications_sheet, year=year, series="applications", vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)


PARSERS = {"caseload": parse_caseload, "applications": parse_applications}
_FILENAME = re.compile(r"^(\d{4})_(caseload|applications)\.xlsx$")


def parse_archived(path: Path, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """Parse a workbook archived by fetch.co as <year>_<series>.xlsx."""
    m = _FILENAME.match(path.name)
    if not m:
        raise ParseError(f"{path.name}: not a fetch.co workbook name (<year>_<series>.xlsx)")
    return PARSERS[m[2]](path.read_bytes(), year=int(m[1]), vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)
