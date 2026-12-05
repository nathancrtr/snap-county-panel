"""Parse Texas HHSC "Month End SNAP Food Benefits Cases and Eligible Individuals by County".

Two formats, one source (docs/sources/tx.md):

Workbooks, one per month to August 2025. One sheet; a title row "*MONTH END
SNAP FOOD BENEFITS CASES and ELIGIBLE INDIVIDUALS by COUNTY - <Month> <Year>
Benefit Month"; a header row "County Name | Number of Cases | Number of
Eligible Individuals | Individuals: Ages < 5 | Ages 5-17 | Ages 18-59 | Ages
60-64 | Ages 65+ | Total SNAP Payments | Avg Payment/Case" (spacing varies);
254 county rows, "Call Centers", "State Office", "State Total"; footnotes. A
footnote marker is a digit glued to a name ("Matagorda1", "State Total1").
Files to 2024 are .xls (xlrd); July 2025 is a strict-OOXML .xlsx that
openpyxl refuses, read here from its XML.

The dashboard from September 2025, one month per file, in two shapes. The
CSV URL's file (County_SNAP.csv): long format, "County, Measure Names,
Month..., Measure Values", 256 units (254 counties upper case, CALL CENTER,
All) by 9 measures, values as strings with commas. The UI's crosstab
download (County_Table.csv, the sheet's name): UTF-16 with a byte-order
mark, tab-separated, wide, "Month, Year of Fiscal Month (Months) | County |
Number of Cases | ... | Average Payment/Case", the same 256 units with the
state row named Total, payments with a dollar sign. Both give the same
numbers for a month (September 2026 from both is the test).

Measures from both: households (cases), persons (eligible individuals),
persons_age_lt5, persons_age_5_17, persons_age_18_59, persons_age_60_64,
persons_age_65p, benefits_usd (Total SNAP Payments: benefits issued in the
month for the month, by HHSC's footnote, excluding supplements and
retroactive issuance). The average is dropped. Units are `tx:<fips>`,
`tx:call-centers` and `tx:state-office` (county_fips null; the dashboard has
no State Office row, so its months carry a null `not_reported` row for the
unit and the grid stays complete, as AGENTS.md requires), and `tx:state`
(`state_total`, with `component_mismatch` where the rows do not sum to it,
counts exactly and dollars within a dollar per row: August 2022, before the
window). Every row carries `month_end_count`: HHSC
counts cases and individuals eligible at month end, where FNA counts
participation during the month. Nothing shows the workbooks and the dashboard
counting different things, so both shapes give their rows the same FLAGS and no row carries
`series_break`: no county, household count or age band shifts between the
last workbook month and the first dashboard month (docs/sources/tx.md, "The
September 2025 change of source").

The month a workbook's title names must be the month its file name implies
(`workbook_file_month`, which `parse tx` passes to `parse_workbook`), except
for files in TITLE_TYPOS: the November 2022 capture is titled "November 2023"
and its figures sit between October and December 2022.

Refused: a workbook file name that does not end in a month and year; a title
without "<Month> <Year> Benefit Month"; a header whose
normalized columns differ; a county missing, repeated or unknown; a
non-integer count; a dashboard CSV without the four columns, a crosstab
without the eleven, either with more than one month, or with a unit or
measure it does not know.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl
import xlrd

from snap_panel.crosswalk.tx import NON_COUNTY, STATE_FIPS, STATE_OFFICE_UNIT_ID, STATE_ROW_KEYS, TxCounty, build_tx_crosswalk, name_key
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "tx"
STATE_UNIT_ID = "tx:state"
FIRST_MONTH = "2023-01"
FLAGS = ("month_end_count",)  # on every row of either shape
MEASURES = ("households", "persons", "persons_age_lt5", "persons_age_5_17", "persons_age_18_59", "persons_age_60_64", "persons_age_65p", "benefits_usd")

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_TITLE = re.compile(r"by COUNTY\s*-\s*(" + "|".join(MONTHS) + r")\s+(\d{4})\s+Benefit Month", re.IGNORECASE)
_CSV_MONTH = re.compile(r"^(" + "|".join(MONTHS) + r") (\d{4})$")
# header cells after dropping spaces and case; the ninth (average) is checked and dropped
WORKBOOK_HEADER = ("countyname", "numberofcases", "numberofeligibleindividuals", "individuals:ages<5", "individuals:ages5-17", "individuals:ages18-59", "individuals:ages60-64", "individuals:ages65+", "totalsnappayments", "avgpayment/case")
CSV_HEADER = ("County", "Measure Names", "Month, Year of Fiscal Month (Months)", "Measure Values")
# the crosstab's header cells after dropping spaces and case; the last (average) is checked and dropped
CROSSTAB_HEADER = ("month,yearoffiscalmonth(months)", "county", "numberofcases", "numberofeligibleindividuals", "individuals:age<5", "individuals:age5-17", "individuals:age18-59", "individuals:age60-64", "individuals:age65+", "totalsnappayments", "averagepayment/case")
CROSSTAB_FIRST_CELL = "Month, Year of Fiscal Month"
CSV_MEASURES = {"numberofcases": "households", "numberofeligibleindividuals": "persons", "individuals:age<5": "persons_age_lt5", "individuals:age5-17": "persons_age_5_17", "individuals:age18-59": "persons_age_18_59", "individuals:age60-64": "persons_age_60_64", "individuals:age65+": "persons_age_65p", "totalsnappayments": "benefits_usd", "averagepayment/case": None}
# sha256 of the archived file -> the month it is for, where the title says otherwise
TITLE_TYPOS = {"c094b03b1300eb78a27ed1767bb8365ecdd9cf9ac1f7d5c0f2281b454e6124b8": "2022-11"}
_STRICT_NS = "{http://purl.oclc.org/ooxml/spreadsheetml/main}"


def _squash(text) -> str:
    return "".join(str(text).split()).lower()


def _month_of(name: str, year: str) -> str:
    return f"{int(year):04d}-{MONTHS.index(name.capitalize()) + 1:02d}"


# A workbook's file name ends in its month and year, the month spelled out, cut to three letters
# or as "sept": "20230727153436_snap-cases-eligible-ind-by-county-sept-2022.xls",
# "...-eligable-ind-county-jan-2024.xls", "...-by=county-june-2025.xls", "...-july-2025.xlsx".
_FILE_MONTHS = {**{m[:3].lower(): i for i, m in enumerate(MONTHS, 1)}, **{m.lower(): i for i, m in enumerate(MONTHS, 1)}, "sept": 9}
_FILE_NAME_MONTH = re.compile(r"-([a-z]+)-(\d{4})\.xlsx?$", re.IGNORECASE)


def workbook_file_month(name: str) -> str:
    """The month ("YYYY-MM") a workbook's file name implies. Raises on a name that does not end
    in a month and year, so a renamed capture stops the parse rather than going unchecked."""
    m = _FILE_NAME_MONTH.search(name)
    if not m or m.group(1).lower() not in _FILE_MONTHS:
        raise ParseError(f"{name}: the file name does not end in a month and year (-<month>-<YYYY>.xls)")
    return f"{int(m.group(2)):04d}-{_FILE_MONTHS[m.group(1).lower()]:02d}"


def _count(cell, where: str) -> int:
    if isinstance(cell, bool) or not isinstance(cell, (int, float)) or (isinstance(cell, float) and not cell.is_integer()) or cell < 0:
        raise ParseError(f"{where}: not a count: {cell!r}")
    return int(cell)


def _dollars(cell, where: str) -> int:
    if isinstance(cell, bool) or not isinstance(cell, (int, float)) or cell < 0:
        raise ParseError(f"{where}: not an amount: {cell!r}")
    return int(Decimal(repr(float(cell))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _strict_ooxml_rows(data: bytes, label: str) -> list[list]:
    """Rows of the first sheet of a strict-conformance .xlsx, which openpyxl cannot open."""
    z = zipfile.ZipFile(io.BytesIO(data))
    try:
        shared = ["".join(t.text or "" for t in si.iter(f"{_STRICT_NS}t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{_STRICT_NS}si")]
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    except KeyError as e:
        raise ParseError(f"{label}: xlsx package lacks {e}") from e
    rows: list[list] = []
    for row in sheet.iter(f"{_STRICT_NS}row"):
        cells: list = []
        for c in row.findall(f"{_STRICT_NS}c"):
            ref = re.match(r"([A-Z]+)", c.get("r", "")).group(1)
            col = sum((ord(ch) - 64) * 26**i for i, ch in enumerate(reversed(ref))) - 1
            while len(cells) <= col:
                cells.append(None)
            v = c.find(f"{_STRICT_NS}v")
            if v is None:
                continue
            t = c.get("t")
            # An error cell (#DIV/0! in the average column of a zero-case row) is empty here.
            cells[col] = None if t == "e" else shared[int(v.text)] if t == "s" else v.text if t in ("str", "inlineStr") else float(v.text)
        rows.append(cells)
    width = max((len(r) for r in rows), default=0)
    return [r + [None] * (width - len(r)) for r in rows]


def read_rows(data: bytes, label: str) -> list[list]:
    if data.startswith(b"PK\x03\x04"):
        try:
            wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
            if wb.worksheets:
                return [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
        except Exception:
            pass
        return _strict_ooxml_rows(data, label)
    if data.startswith(b"\xd0\xcf\x11\xe0"):
        b = xlrd.open_workbook(file_contents=data)
        ws = b.sheet_by_index(0)
        empty = (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR)
        return [[None if c.ctype in empty or (c.ctype == xlrd.XL_CELL_TEXT and c.value == "") else c.value for c in ws.row(i)] for i in range(ws.nrows)]
    raise ParseError(f"{label}: neither an .xls nor an .xlsx workbook")


def parse_workbook(data: bytes, *, vintage: str, raw_sha256: str, expected_month: str | None = None, county_codes_path: Path | None = None, label: str = "tx workbook") -> list[StateRow]:
    counties = build_tx_crosswalk(county_codes_path)
    rows = read_rows(data, label)
    title = next((str(r[0]) for r in rows[:3] if r and r[0] and "Benefit Month" in str(r[0])), None)
    m = _TITLE.search(title or "")
    if not m:
        raise ParseError(f"{label}: no '... by COUNTY - <Month> <Year> Benefit Month' title in the first rows")
    month = TITLE_TYPOS.get(raw_sha256) or _month_of(m.group(1), m.group(2))
    if expected_month is not None and month != expected_month:
        raise ParseError(f"{label}: title says {month}, the file name says {expected_month}")
    hdr = next((i for i, r in enumerate(rows[:6]) if r and _squash(r[0]) == "countyname"), None)
    if hdr is None:
        raise ParseError(f"{label}: no 'County Name' header row")
    got = tuple(_squash(c) for c in rows[hdr][:10])
    if got != WORKBOOK_HEADER:
        raise ParseError(f"{label}: header is {rows[hdr][:10]!r}")

    def emit(unit_id, fips, name, vals, flags):
        for measure, v in zip(MEASURES, vals):
            out.append(StateRow(STATE_FIPS, fips, unit_id, name, month, measure, v, flags, SOURCE_ID, vintage, raw_sha256))

    out: list[StateRow] = []
    flags = FLAGS
    seen: set[str] = set()
    sums = [0] * len(MEASURES)
    total = None
    for r in rows[hdr + 1 :]:
        if not r or r[0] is None:
            continue
        printed = re.sub(r"\d+$", "", str(r[0]).strip())
        key = name_key(printed)
        if not isinstance(r[1], (int, float)):
            # A labelled row with no cases number: a note under the table, or a county, Call
            # Centers or State Office row printed blank. Only the first is skipped; a unit row
            # with a blank cell is refused (a county's absence is also caught by the missing-county
            # check).
            if key in STATE_ROW_KEYS or key in NON_COUNTY or key in counties:
                raise ParseError(f"{label} {printed}: no cases number in the row")
            continue
        where = f"{label} {printed}"
        vals = [_count(c, where) for c in r[1:8]] + [_dollars(r[8], where)]
        if key in STATE_ROW_KEYS:
            if total is not None:
                raise ParseError(f"{label}: two State Total rows")
            total = vals
            continue
        if key in NON_COUNTY:
            unit_id, fips, name = NON_COUNTY[key], None, printed
        elif key in counties:
            c: TxCounty = counties[key]
            unit_id, fips, name = c.unit_id, c.county_fips, c.name
        else:
            raise ParseError(f"{where}: not a Texas county, Call Centers, State Office or State Total")
        if unit_id in seen:
            raise ParseError(f"{where}: appears twice")
        seen.add(unit_id)
        for i, v in enumerate(vals):
            sums[i] += v
        emit(unit_id, fips, name, vals, flags)
    missing = sorted(c.name for c in counties.values() if c.unit_id not in seen)
    if missing:
        raise ParseError(f"{label}: counties missing: {missing[:5]}{'...' if len(missing) > 5 else ''}")
    if total is None:
        raise ParseError(f"{label}: no State Total row")
    emit(STATE_UNIT_ID, None, "State Total", total, ("state_total",) + flags + _mismatch(sums, total, len(seen)))
    return out


def _mismatch(sums: list[int], total: list[int], units: int) -> tuple[str, ...]:
    """Counts must sum exactly; dollars within a dollar per row, since rows are
    rounded one by one and the total carries cents (August 2023 is $1 off)."""
    if sums[:-1] != total[:-1] or abs(sums[-1] - total[-1]) > units:
        return ("component_mismatch",)
    return ()


def parse_dashboard_csv(text: str, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, label: str = "tx County_SNAP.csv") -> list[StateRow]:
    counties = build_tx_crosswalk(county_codes_path)
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    header = next(reader, None)
    if header is None or tuple(h.strip() for h in header) != CSV_HEADER:
        raise ParseError(f"{label}: header is {header!r}, expected {CSV_HEADER}")
    cells: dict[tuple[str, str], int] = {}
    months: set[str] = set()
    for n, row in enumerate(reader, start=2):
        if len(row) != 4:
            raise ParseError(f"{label} line {n}: {len(row)} fields")
        unit, mname, mon, val = (x.strip() for x in row)
        mm = _CSV_MONTH.match(mon)
        if not mm:
            raise ParseError(f"{label} line {n}: month {mon!r}")
        months.add(_month_of(mm.group(1), mm.group(2)))
        measure_key = _squash(mname)
        if measure_key not in CSV_MEASURES:
            raise ParseError(f"{label} line {n}: unknown measure {mname!r}")
        measure = CSV_MEASURES[measure_key]
        if measure is None:
            continue
        value = _value(measure, val, f"{label} line {n}: {mname}")
        if (unit, measure) in cells:
            raise ParseError(f"{label} line {n}: {unit} {mname} appears twice")
        cells[(unit, measure)] = value
    if len(months) != 1:
        raise ParseError(f"{label}: months {sorted(months)}, expected one")
    return _from_cells(cells, months.pop(), counties, vintage=vintage, raw_sha256=raw_sha256, label=label)


def _value(measure: str, val: str, where: str) -> int:
    """A dashboard cell: digits with thousands separators, a dollar sign on payments, decimals on dollars only."""
    v = val.replace(",", "").replace("$", "").strip()
    if not re.fullmatch(r"\d+(\.\d+)?", v) or (measure != "benefits_usd" and "." in v):
        raise ParseError(f"{where} value {val!r}")
    return _dollars(float(v), where) if measure == "benefits_usd" else int(v)


def _from_cells(cells: dict[tuple[str, str], int], month: str, counties: dict, *, vintage: str, raw_sha256: str, label: str) -> list[StateRow]:
    """StateRows for one dashboard month from its (printed unit, measure) cells, either shape."""
    flags = FLAGS
    out: list[StateRow] = []
    sums = [0] * len(MEASURES)
    total = None
    total_name = None
    seen: set[str] = set()
    for unit in sorted({u for u, _ in cells}):
        vals = [cells.get((unit, m)) for m in MEASURES]
        if any(v is None for v in vals):
            raise ParseError(f"{label}: {unit} lacks {[m for m, v in zip(MEASURES, vals) if v is None]}")
        key = name_key(unit)
        if key in STATE_ROW_KEYS:
            if total is not None:
                raise ParseError(f"{label}: two state rows ({total_name!r}, {unit!r})")
            total, total_name = vals, unit
            continue
        if key in NON_COUNTY:
            unit_id, fips, name = NON_COUNTY[key], None, unit
        elif key in counties:
            c = counties[key]
            unit_id, fips, name = c.unit_id, c.county_fips, c.name
        else:
            raise ParseError(f"{label}: {unit!r} is not a Texas county, CALL CENTER, All or Total")
        seen.add(unit_id)
        for i, v in enumerate(vals):
            sums[i] += v
        for measure, v in zip(MEASURES, vals):
            out.append(StateRow(STATE_FIPS, fips, unit_id, name, month, measure, v, flags, SOURCE_ID, vintage, raw_sha256))
    missing = sorted(c.name for c in counties.values() if c.unit_id not in seen)
    if missing:
        raise ParseError(f"{label}: counties missing: {missing[:5]}")
    if total is None:
        raise ParseError(f"{label}: no All or Total row")
    if STATE_OFFICE_UNIT_ID not in seen:
        # The workbooks print a State Office row (zero in every month); the dashboard does not.
        for measure in MEASURES:
            out.append(StateRow(STATE_FIPS, None, STATE_OFFICE_UNIT_ID, "State Office", month, measure, None, ("not_reported",) + flags, SOURCE_ID, vintage, raw_sha256))
    mismatch = _mismatch(sums, total, len(seen))
    for measure, v in zip(MEASURES, total):
        out.append(StateRow(STATE_FIPS, None, STATE_UNIT_ID, total_name, month, measure, v, ("state_total",) + flags + mismatch, SOURCE_ID, vintage, raw_sha256))
    return out


def decode_dashboard_text(data: bytes) -> str:
    """A dashboard export as text: the UI's crosstab is UTF-16 with a byte-order mark, the CSV URL's file UTF-8."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    return data.decode("utf-8-sig", errors="replace")


def is_crosstab(text: str) -> bool:
    return text.lstrip("\ufeff").split("\n", 1)[0].startswith(CROSSTAB_FIRST_CELL)


def parse_crosstab_csv(text: str, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, label: str = "tx County_Table.csv") -> list[StateRow]:
    """The UI's crosstab download of the County_Table sheet, one month: tab-separated, one row per unit."""
    counties = build_tx_crosswalk(county_codes_path)
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), delimiter="\t")
    header = next(reader, None)
    if header is None or tuple(_squash(h) for h in header) != CROSSTAB_HEADER:
        raise ParseError(f"{label}: header is {header!r}, expected the County_Table crosstab's eleven columns")
    cells: dict[tuple[str, str], int] = {}
    months: set[str] = set()
    for n, row in enumerate(reader, start=2):
        if not any(c.strip() for c in row):
            continue
        if len(row) != 11:
            raise ParseError(f"{label} line {n}: {len(row)} fields")
        mm = _CSV_MONTH.match(row[0].strip())
        if not mm:
            raise ParseError(f"{label} line {n}: month {row[0]!r}")
        months.add(_month_of(mm.group(1), mm.group(2)))
        unit = row[1].strip()
        if (unit, MEASURES[0]) in cells:
            raise ParseError(f"{label} line {n}: {unit} appears twice")
        for measure, val in zip(MEASURES, row[2:10]):
            cells[(unit, measure)] = _value(measure, val, f"{label} line {n}: {unit} {measure}")
    if len(months) != 1:
        raise ParseError(f"{label}: months {sorted(months)}, expected one")
    return _from_cells(cells, months.pop(), counties, vintage=vintage, raw_sha256=raw_sha256, label=label)


def csv_month(text: str) -> str:
    """The one month a dashboard export holds: the third column of a County_SNAP CSV, the first of a County_Table crosstab."""
    text = text.lstrip("\ufeff")
    crosstab = is_crosstab(text)
    reader = csv.reader(io.StringIO(text), delimiter="\t" if crosstab else ",")
    next(reader, None)
    months = set()
    for row in reader:
        cell = row[0] if crosstab and len(row) == 11 else row[2] if not crosstab and len(row) == 4 else None
        if cell is not None:
            mm = _CSV_MONTH.match(cell.strip())
            if mm:
                months.add(_month_of(mm.group(1), mm.group(2)))
    if len(months) != 1:
        raise ValueError(f"CSV holds months {sorted(months)}, expected exactly one")
    return months.pop()
