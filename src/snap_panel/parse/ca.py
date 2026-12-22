"""Parse California's CF 256 workbook and CalFresh dashboard workbook.

CF 256 ("CalFresh Participation and Benefit Issuance Report"), sheet
`Data_Internal`, named `Data_External` from the release of 2026-11-04 with
the same six header rows and every earlier row unchanged: one row per
county-month from May 2024, Statewide first in each month. Row 2 is the report title, row 5 the item label of each data
cell, row 6 the machine header (Date, County Name, a blank, County Code, SFY,
FFY, Report Month, Cell 1 ... Cell 50), data from row 7. Measures:

    households             Cell 1 + Cell 15   Items 1 + 3, PA + non-PA households
    persons                Cell 8 + Cell 16   Items 2 + 4, PA + non-PA persons
    benefits_usd           Cell 38            Item 10, issuance value excluding replacements
    households_pa, households_non_pa          Cells 1, 15
    persons_pa, persons_non_pa                Cells 8, 16
    persons_federal        Cells 22+24+32+34  Items 6a, 6b1, 8a, 8b1
    persons_state_only     Cells 25+26+35+36  Items 6b2, 6c, 8b2, 8c (CFAP)
    benefits_usd_federal, benefits_usd_state  Cells 39, 40 (Items 10a, 10b)

"Federal" and "State Only" are Part B's split by funding; state-only persons
are the California Food Assistance Program (CFAP), which FNA does not count.
So `persons` and `benefits_usd` include CFAP and FNA figures do not; the
`_federal` measures are the ones comparable to FNA. `persons` and
`benefits_usd` get `component_mismatch` when their federal and state parts
do not add up to them.

Every measure but the two `_federal` ones (CF256_FEDERAL) counts CFAP, so its
rows carry `includes_state_funded`, Statewide and suppressed rows included.
Part A's households and persons are Part B's totals, which hold the state-only
households and persons: Item 1 equals Item 5 (5a + 5b + 5c, where 5c is the
state-only households) and Item 2 equals Item 6 (6a + 6b + 6c); Items 3 and 4
equal Items 7 and 8 the same way. The `_state` and `_state_only` measures are
CFAP alone.

The label in row 5 above every cell read must match ITEM_LABELS (whitespace
collapsed). "*" and blank cells are null and flagged `suppressed`; a sum with a
suppressed addend is null and flagged too. Each month must hold the
Statewide row (code "00") and the 58 counties exactly once, each named as the
Census names its code (see `snap_panel.crosswalk.ca`). Statewide becomes unit
"ca:state" with the flag `state_total`, and `component_mismatch` where it
differs from the sum of the 58 counties.

Three county rows are copies of another month's, and CF256_DEFECT_ROWS names
them. Tehama's June 2025 row is its July 2025 row with its benefit issuances
excluding replacements (Items 10, 10a, 10b; Cells 38 to 40) multiplied by 100, $207,100,100 against July's
$2,071,001 (decided 2026-12-04). Solano's April 2025 row is its April 2026
row in all 50 cells (decided 2026-12-08), and Tulare's November 2025 row its
October 2025 row in all 50 (decided 2026-12-22). The dashboard prints other
counts for the first two months and zero for Tulare's. Every measure of a named row is null with `source_defect`,
and so is every measure of that month's Statewide row, which CDSS sums from
the county rows and which therefore holds the copy; the check of Statewide
against the county sum cannot see a copy for that reason. The named row and
the Statewide row carry `partial_month` (decided 2026-12-08), which keeps
the state's month from being summed, compared with FNA or drawn; the other
57 counties' rows of the month are left unmarked, since their counts are
whole. A named row printing other values raises, so a corrected re-release
is taken up on purpose.

Three more county rows print only their dollars wrong, and CF256_DEFECT_DOLLARS
names them: the state-funded dollars (Item 10b) of Tulare's July 2024 and Marin's
October 2024 have a zero too many, and Plumas's August 2024 prints about a tenth of
its usual federal dollars (Item 10a) and September's state-funded ones. The wrong
parts and `benefits_usd`, and the Statewide row's, are null with `source_defect` and `partial_month`; every other
measure of the rows is kept (decided 2026-12-22).

Each data sheet read (CF 256, the dashboard's `Monthly`) refuses a county
row equal to another county's in every cell (`ca_common.check_copied_rows`).
The dashboard's `Quarterly` prints five cells a row, too few to tell a copy
from chance, and is not checked. A county row repeating its own row of
another month, as those three do, is not refused: a county whose
caseload did not change could print one (decided 2026-12-08). `parse ca` lists
them (`ca_repeats`). The others in the archive are described in docs/sources/ca.md and kept as printed.

Dashboard ("Master data PUBLIC ACCESSIBLE.xlsx"), sheets `Monthly` and
`Quarterly`, header in row 2, Statewide plus the 58 counties per period with
FIPS printed "US-06001". From `Monthly`, months from FIRST_MONTH (the CF 256's
first month): three monthly counts as StateRows (applications, denials,
denials_procedural) and two timeliness rates as monthly MechanismRows. From
`Quarterly`, every quarter: four churn rates and average days to approve as
quarterly MechanismRows. Rates are printed as fractions (0.9847) and stored as
percent (98.47). Blank cells are null and `suppressed` (the dashboard blanks
cells for de-identification); cells holding an Excel error ("#VALUE!",
"#DIV/0!") are null and `source_error`; "n/a" is null and `not_reported`.
Trailing months with no value in any column read are unpublished (the sheet's
last month carries only unemployment) and are dropped; an empty month before
a filled one raises.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from collections import defaultdict
from pathlib import Path

from snap_panel.crosswalk.ca import STATE_CODE, STATE_ROW_NAME, CrosswalkError, code_for_dashboard_fips
from snap_panel.parse.ca_common import EXCEL_ERRORS, KEY_COLUMNS, N_COUNTIES, NOT_REPORTED, SOURCE_ID, STATE_UNIT_ID, Units as _Units  # noqa: F401
from snap_panel.parse.ca_common import blank as _blank, cell_flag as _cell_flag, check_copied_rows as _check_copied_rows, check_units as _check_units, count as _count, get as _get, mechanism_row as _mech, month as _month, month_bounds as _month_bounds, norm as _norm, one_sheet_rows as _one_sheet_rows, sheet_rows as _sheet_rows, state_rows as _state_rows
from snap_panel.parse.common import MechanismRow, ParseError, StateRow

FIRST_MONTH = "2024-05"  # the CF 256 series starts May 2024; the dashboard is read from the same month

# ---- CF 256

CF256_SHEET = "Data_Internal"  # to the release archived 2026-10-04
CF256_SHEETS = (CF256_SHEET, "Data_External")  # a workbook has exactly one of them
CF256_TITLE = "CalFresh Participation and Benefit Issuance Report (CF 256)"  # row 2, column A
CF256_KEYS = KEY_COLUMNS  # row 6, before Cell 1
CF256_N_CELLS = 50
LABEL_ROW, HEADER_ROW = 5, 6  # 1-based sheet rows

ITEM_LABELS = {
    1: "Item 1. Public Assistance Households",
    8: "Item 2. Persons in Public Assistance Households",
    15: "Item 3. Non-Public Assistance Households",
    16: "Item 4. Persons in Non-Public Assistance Households",
    22: "Item 6a. Persons in Item 6 participating in Federal Only",
    24: "Item 6b1. Persons in Item 6b in Federal/State Households participating in Federal Only",
    25: "Item 6b2. Persons in Item 6b in Federal/State Households participating in State Only",
    26: "Item 6c. Persons in Item 6 participating in State Only",
    32: "Item 8a. Persons in Item 8 participating in Federal Only",
    34: "Item 8b1. Persons in Item 8b in Federal/State Households participating in Federal Only",
    35: "Item 8b2. Persons in Item 8b in Federal/State Households participating in State Only",
    36: "Item 8c. Persons in Item 8 participating in State Only",
    38: "Item 10. Total value of benefit issuances, excluding replacements (dollar amount)",
    39: "Item 10a. Value of federal benefit issuances (dollar amount)",
    40: "Item 10b. Value of state benefit issuances (dollar amount)",
}

# measure -> the cells it sums
CF256_MEASURES = {
    "households": (1, 15),
    "persons": (8, 16),
    "benefits_usd": (38,),
    "households_pa": (1,),
    "households_non_pa": (15,),
    "persons_pa": (8,),
    "persons_non_pa": (16,),
    "persons_federal": (22, 24, 32, 34),
    "persons_state_only": (25, 26, 35, 36),
    "benefits_usd_federal": (39,),
    "benefits_usd_state": (40,),
}
# total -> parts that must add up to it
CF256_COMPONENTS = {
    "persons": ("persons_federal", "persons_state_only"),
    "benefits_usd": ("benefits_usd_federal", "benefits_usd_state"),
}
# the measures that leave CFAP out; every other one carries STATE_FUNDED
CF256_FEDERAL = ("persons_federal", "benefits_usd_federal")
STATE_FUNDED = "includes_state_funded"

DEFECT_FLAG = "source_defect"
PARTIAL_FLAG = "partial_month"
# County rows printed wrong whole, by county code and month, with the cells checked as printed
# (CF256_DEFECT_CELLS). Every measure of the row is null with DEFECT_FLAG, and so is every
# measure of that month's Statewide row, which CDSS sums from the county rows. The named row and
# the Statewide row carry PARTIAL_FLAG, and the other counties' rows of the month do not. A
# named row printing other values raises.
CF256_DEFECT_CELLS = (1, 8, 15, 16, 38, 39, 40)
CF256_DEFECT_ROWS: dict[tuple[str, str], tuple[int, ...]] = {
    # Tehama, June 2025: July 2025's row in Cells 1 to 37 and 41 to 50, and July's Cells 38 to 40
    # (dollars) times 100. The dashboard prints 7,068 households and 12,164 persons for June.
    ("52", "2025-06"): (2151, 3977, 4857, 8044, 207100100, 206734000, 366100),
    # Solano, April 2025: April 2026's row in all 50 cells. The dashboard prints 33,155 households
    # and 54,212 persons for April 2025, and the CF 256's March and May have 54,325 and 54,616.
    ("48", "2025-04"): (8954, 16380, 23343, 35708, 10102921, 10054467, 48454),
    # Tulare, November 2025: October 2025's row in all 50 cells. The dashboard prints 0 households
    # and 0 persons for November, and the CF 256's December has 127,054 persons against 127,309.
    ("54", "2025-11"): (19327, 46286, 43334, 81023, 24625397, 24465194, 160203),
}
# County rows with their dollars printed wrong, by county code and month: Cells 38 to 40 as
# printed (CF256_DOLLAR_CELLS), and the parts that are wrong, federal (Item 10a), state-funded
# (10b) or both. Item 10, their sum, is wrong with them, so it and they are null with DEFECT_FLAG in
# the row and in that month's Statewide row (decided 2026-12-22). Both rows carry PARTIAL_FLAG on
# those measures, so the state's dollars are not summed without the county or compared with
# FNA; a sound part, persons and households are kept. A named row printing other values raises.
CF256_DOLLAR_CELLS = (38, 39, 40)
CF256_DEFECT_DOLLARS: dict[tuple[str, str], tuple[tuple[int, ...], tuple[str, ...]]] = {
    # Tulare, July 2024: $1,438,010 against $141,469 in June and $146,393 in August.
    ("54", "2024-07"): ((26067433, 24629423, 1438010), ("benefits_usd_state",)),
    # Marin, October 2024: $944,500 against $88,805 in September and $90,797 in November.
    ("21", "2024-10"): ((4121437, 3176937, 944500), ("benefits_usd_state",)),
    # Plumas, August 2024: $43,067 of federal dollars against $394,990 in July and $403,067 in
    # September, and September's $1,592 of state-funded ones. The dashboard prints $368,591 and
    # $1,057 for August. The row's other cells equal September's and are kept.
    ("32", "2024-08"): ((44659, 43067, 1592), ("benefits_usd_federal", "benefits_usd_state")),
}
# What each named row copies: (code, month) -> (the month whose row it repeats, the cells it
# prints multiplied, and by how much). The parse refuses a sheet that holds both months where the
# named row is not that copy. docs/site/state-notes.yaml `copied_rows` says the same for the
# pages, and tests/test_ca.py holds the two to each other.
CF256_COPIES: dict[tuple[str, str], tuple[str, tuple[int, ...], int]] = {
    ("52", "2025-06"): ("2025-07", (38, 39, 40), 100),  # Item 10 and its federal and state parts, 10a and 10b
    ("48", "2025-04"): ("2026-04", (), 1),
    ("54", "2025-11"): ("2025-10", (), 1),
}

# ---- Dashboard

MONTHLY_SHEET, QUARTERLY_SHEET = "Monthly", "Quarterly"
DASHBOARD_HEADER_ROW = 2
MONTHLY_KEYS = ["County", "FIPS", "County Center X", "County Center Y", "Consortium", "Month", "Date"]
MONTHLY_COUNTS = {
    "Applications Received": "applications",
    "Applications_Denied": "denials",
    "Procedural_Denials": "denials_procedural",
}
MONTHLY_RATES = {
    "Timeliness 30 day Percentage": "apps_timely_30d_pct",
    "Timeliness Expedited Services Percentage  Monthly": "apps_timely_expedited_pct",  # two spaces, as printed
}
QUARTERLY_KEYS = ["County", "FIPS", "County Center X", "County Center Y", "Consortium", "Calendar Year", "Quarter"]
# printed header -> (measure, unit); every column after the keys, in order
QUARTERLY_MEASURES = {
    "30 Day Churn Pct of Reapplications": ("churn_30d_pct_reapplications", "percent"),
    "90 Day Churn Pct of Reapplications": ("churn_90d_pct_reapplications", "percent"),
    "30 Day Percentage of Scheduled Recertifications": ("churn_30d_pct_recertifications", "percent"),
    "90 Day Percentage of Scheduled Recertifications": ("churn_90d_pct_recertifications", "percent"),
    "Average Days to Approve": ("avg_days_to_approve", "days"),
}

_QUARTER = re.compile(r"^Q([1-4])$")


def parse_cf256_sheet(rows: list[tuple], *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, sheet: str = CF256_SHEET) -> list[StateRow]:
    """Parse the data sheet's rows (every row from row 1, values only); `sheet` names it in a refusal."""
    if len(rows) <= HEADER_ROW:
        raise ParseError(f"{sheet}: only {len(rows)} rows")
    title = _norm(_get(rows[1], 0))
    if title != CF256_TITLE:
        raise ParseError(f"{sheet} A2: expected title {CF256_TITLE!r}, got {title!r}")
    header = [_norm(v) for v in rows[HEADER_ROW - 1]]
    expected_header = CF256_KEYS + [f"Cell {n}" for n in range(1, CF256_N_CELLS + 1)]
    if header[: len(expected_header)] != expected_header or any(header[len(expected_header):]):
        raise ParseError(f"{sheet} row {HEADER_ROW}: header changed: {header}")
    first = len(CF256_KEYS)  # column index of Cell 1
    labels = rows[LABEL_ROW - 1]
    for n, label in ITEM_LABELS.items():
        got = _norm(_get(labels, first + n - 1))
        if got != label:
            raise ParseError(f"{sheet} row {LABEL_ROW}, Cell {n}: expected label {label!r}, got {got!r}")

    units = _Units(county_codes_path)
    defect_months = {m for _, m in CF256_DEFECT_ROWS}
    state_dollars: dict[str, set[str]] = defaultdict(set)  # month -> the Statewide dollars built from a wrong cell
    for (_, m), (_, parts) in CF256_DEFECT_DOLLARS.items():
        state_dollars[m].update(("benefits_usd", *parts))
    codes_by_month: dict[str, list[str]] = defaultdict(list)
    printed: dict[tuple[str, str], tuple[str, tuple]] = {}
    recs: list[dict] = []
    for i, row in enumerate(rows[HEADER_ROW:], start=HEADER_ROW + 1):
        if all(_blank(v) for v in row):
            continue
        where = f"{sheet} row {i}"
        month = _month(row[0], f"{where} Date")
        if _month(row[6], f"{where} Report Month") != month:
            raise ParseError(f"{where}: Date {row[0]} and Report Month {row[6]} disagree")
        code = units.check(_norm(row[3]), row[1], where)
        codes_by_month[month].append(code)
        printed[(code, month)] = (row[1], tuple(row[first:first + CF256_N_CELLS]))
        defect = CF256_DEFECT_ROWS.get((code, month))
        if defect is not None:
            got = tuple(_get(row, first + n - 1) for n in CF256_DEFECT_CELLS)
            if got != defect:
                raise ParseError(f"{where}: {row[1]} {month} is named in CF256_DEFECT_ROWS with Cells {CF256_DEFECT_CELLS} {defect}, but prints {got}; a corrected re-release?")
        dollars = CF256_DEFECT_DOLLARS.get((code, month))
        if dollars is not None:
            got = tuple(_get(row, first + n - 1) for n in CF256_DOLLAR_CELLS)
            if got != dollars[0]:
                raise ParseError(f"{where}: {row[1]} {month} is named in CF256_DEFECT_DOLLARS with Cells {CF256_DOLLAR_CELLS} {dollars[0]}, but prints {got}; a corrected re-release?")
        null_measures: tuple[str, ...] = ()
        if defect is not None or (code == STATE_CODE and month in defect_months):
            null_measures = tuple(CF256_MEASURES)
        elif dollars is not None:
            null_measures = ("benefits_usd", *dollars[1])
        elif code == STATE_CODE and month in state_dollars:
            null_measures = tuple(state_dollars[month])
        cells: dict[int, int | None] = {}
        for n in {n for ns in CF256_MEASURES.values() for n in ns}:
            v = _get(row, first + n - 1)
            cells[n] = None if _blank(v) or (isinstance(v, str) and v.strip() == "*") else _count(v, f"{where} Cell {n}")
        values: dict[str, int | None] = {}
        for measure, ns in CF256_MEASURES.items():
            parts = [cells[n] for n in ns]
            values[measure] = None if measure in null_measures or None in parts else sum(parts)
        for measure, v in values.items():
            nulled = measure in null_measures
            flags = [DEFECT_FLAG] if nulled else ["suppressed"] if v is None else []
            parts = CF256_COMPONENTS.get(measure, ())
            if v is not None and parts and None not in (values[p] for p in parts) and sum(values[p] for p in parts) != v:
                flags.append("component_mismatch")
            if measure not in CF256_FEDERAL:
                flags.append(STATE_FUNDED)
            if nulled:
                flags.append(PARTIAL_FLAG)
            recs.append({"code": code, "month": month, "measure": measure, "value": v, "flags": flags})
    if not codes_by_month:
        raise ParseError(f"{sheet}: no data rows")
    _check_units(codes_by_month, sheet)
    _check_copied_rows(sheet, printed, CF256_DEFECT_ROWS)
    _check_named_copies(sheet, printed)
    return _state_rows(recs, units, vintage=vintage, raw_sha256=raw_sha256)


def _check_named_copies(sheet: str, printed: dict[tuple[str, str], tuple[str, tuple]]) -> None:
    """Refuses a sheet in which a CF256_COPIES row is not the copy it is named as: every cell the
    row it repeats prints, and the multiplied cells that times the factor. A sheet without the
    named month is not checked; one with the named month and not the month it copies is refused."""
    for (code, month), (copies, multiplied, times) in CF256_COPIES.items():
        if (code, month) not in printed:
            continue
        if (code, copies) not in printed:
            raise ParseError(f"{sheet}: {printed[(code, month)][0]} {month} is named in CF256_COPIES as a copy of {copies}, which the sheet does not hold")
        name, got = printed[(code, month)]
        _, of = printed[(code, copies)]
        want = tuple(v * times if n + 1 in multiplied and isinstance(v, int) else v for n, v in enumerate(of))
        if got != want:
            off = [n + 1 for n in range(len(got)) if got[n] != want[n]]
            raise ParseError(f"{sheet}: {name} {month} is named in CF256_COPIES as {copies}'s row with Cells {list(multiplied)} times {times}, "
                             f"but Cells {off} differ")


def parse_cf256(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    sheet, rows = _one_sheet_rows(data, CF256_SHEETS)
    return parse_cf256_sheet(rows, vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path, sheet=sheet)


# ---- Dashboard


def _dashboard_header(rows: list[tuple], sheet: str, keys: list[str], wanted: list[str]) -> dict[str, int]:
    if len(rows) <= DASHBOARD_HEADER_ROW:
        raise ParseError(f"{sheet}: only {len(rows)} rows")
    header = [_norm(v) if v is not None else None for v in rows[DASHBOARD_HEADER_ROW - 1]]
    if header[: len(keys)] != keys:
        raise ParseError(f"{sheet} row {DASHBOARD_HEADER_ROW}: key columns changed: {header[: len(keys)]}")
    raw = rows[DASHBOARD_HEADER_ROW - 1]
    out = {}
    for name in wanted:
        hits = [i for i, h in enumerate(raw) if h == name]
        if len(hits) != 1:
            raise ParseError(f"{sheet} row {DASHBOARD_HEADER_ROW}: expected one column headed {name!r}, found {len(hits)}")
        out[name] = hits[0]
    return out


def _dashboard_code(row: tuple, units: _Units, where: str) -> str:
    county, fips = row[0], row[1]
    if county == STATE_ROW_NAME and fips is None:
        return STATE_CODE
    try:
        code = code_for_dashboard_fips(fips)
    except CrosswalkError as e:
        raise ParseError(f"{where}: {e}") from e
    return units.check(code, county, where)


def _fraction_to_percent(v, where: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1:
        raise ParseError(f"{where}: not a fraction between 0 and 1: {v!r}")
    return round(v * 100, 10)


def _quarter_bounds(year: int, q: int) -> tuple[dt.date, dt.date]:
    last = 3 * q
    return dt.date(year, last - 2, 1), dt.date(year, last, calendar.monthrange(year, last)[1])


def parse_monthly_sheet(rows: list[tuple], units: _Units, *, vintage: str, raw_sha256: str, first_month: str = FIRST_MONTH) -> tuple[list[StateRow], list[MechanismRow]]:
    sheet = MONTHLY_SHEET
    cols = _dashboard_header(rows, sheet, MONTHLY_KEYS, list(MONTHLY_COUNTS) + list(MONTHLY_RATES))
    by_month: dict[str, list[tuple[int, tuple]]] = defaultdict(list)
    for i, row in enumerate(rows[DASHBOARD_HEADER_ROW:], start=DASHBOARD_HEADER_ROW + 1):
        if all(_blank(v) for v in row):
            continue
        month = _month(row[6], f"{sheet} row {i} Date")
        if row[5] != calendar.month_name[int(month[5:])]:
            raise ParseError(f"{sheet} row {i}: Month {row[5]!r} disagrees with Date {month}")
        if month >= first_month:
            by_month[month].append((i, row))
    filled = [m for m in sorted(by_month) if any(not _blank(_get(row, c)) for _, row in by_month[m] for c in cols.values())]
    if not filled:
        raise ParseError(f"{sheet}: no values from {first_month}")
    empty = [m for m in sorted(by_month) if m not in filled]
    early = [m for m in empty if m < filled[-1]]
    if early:
        raise ParseError(f"{sheet}: no value in any column read for {early}, before later filled months")

    codes_by_month: dict[str, list[str]] = defaultdict(list)
    printed: dict[tuple[str, str], tuple[str, tuple]] = {}
    recs: list[dict] = []
    mech: list[MechanismRow] = []
    for month in filled:
        bounds = _month_bounds(month)
        for i, row in by_month[month]:
            where = f"{sheet} row {i}"
            code = _dashboard_code(row, units, where)
            codes_by_month[month].append(code)
            printed[(code, month)] = (row[0], tuple(row[len(MONTHLY_KEYS):]))
            for header, measure in MONTHLY_COUNTS.items():
                v = _get(row, cols[header])
                flag = _cell_flag(v)
                if flag is not None:
                    recs.append({"code": code, "month": month, "measure": measure, "value": None, "flags": [flag]})
                else:
                    recs.append({"code": code, "month": month, "measure": measure, "value": _count(v, f"{where} {header}"), "flags": []})
            for header, measure in MONTHLY_RATES.items():
                v = _get(row, cols[header])
                flag = _cell_flag(v)
                value = None if flag else _fraction_to_percent(v, f"{where} {header}")
                mech.append(_mech(units, code, "month", bounds, measure, value, "percent", [flag] if flag else [], vintage=vintage, raw_sha256=raw_sha256))
    _check_units(codes_by_month, sheet)
    _check_copied_rows(sheet, printed)
    return _state_rows(recs, units, vintage=vintage, raw_sha256=raw_sha256), mech


def parse_quarterly_sheet(rows: list[tuple], units: _Units, *, vintage: str, raw_sha256: str) -> list[MechanismRow]:
    sheet = QUARTERLY_SHEET
    header = rows[DASHBOARD_HEADER_ROW - 1] if len(rows) >= DASHBOARD_HEADER_ROW else ()
    measures_printed = [_norm(v) for v in header[len(QUARTERLY_KEYS):] if v is not None]
    if measures_printed != list(QUARTERLY_MEASURES):
        raise ParseError(f"{sheet} row {DASHBOARD_HEADER_ROW}: measure columns changed: {measures_printed}")
    cols = _dashboard_header(rows, sheet, QUARTERLY_KEYS, list(QUARTERLY_MEASURES))
    codes_by_quarter: dict[str, list[str]] = defaultdict(list)
    out: list[MechanismRow] = []
    for i, row in enumerate(rows[DASHBOARD_HEADER_ROW:], start=DASHBOARD_HEADER_ROW + 1):
        if all(_blank(v) for v in row):
            continue
        where = f"{sheet} row {i}"
        year, quarter = row[5], row[6]
        m = _QUARTER.match(quarter) if isinstance(quarter, str) else None
        if isinstance(year, bool) or not isinstance(year, int) or not m:
            raise ParseError(f"{where}: not a calendar year and quarter: {year!r} {quarter!r}")
        bounds = _quarter_bounds(year, int(m[1]))
        code = _dashboard_code(row, units, where)
        codes_by_quarter[f"{year}-{quarter}"].append(code)
        for header_text, (measure, unit) in QUARTERLY_MEASURES.items():
            v = _get(row, cols[header_text])
            flag = _cell_flag(v)
            if flag:
                value = None
            elif unit == "percent":
                value = _fraction_to_percent(v, f"{where} {header_text}")
            elif isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
                value = float(v)
            else:
                raise ParseError(f"{where} {header_text}: not a number of days: {v!r}")
            out.append(_mech(units, code, "quarter", bounds, measure, value, unit, [flag] if flag else [], vintage=vintage, raw_sha256=raw_sha256))
    if not codes_by_quarter:
        raise ParseError(f"{sheet}: no data rows")
    _check_units(codes_by_quarter, sheet)
    return out


def parse_dashboard_sheets(
    monthly: list[tuple],
    quarterly: list[tuple],
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    first_month: str = FIRST_MONTH,
) -> tuple[list[StateRow], list[MechanismRow]]:
    units = _Units(county_codes_path)
    state_rows, mech = parse_monthly_sheet(monthly, units, vintage=vintage, raw_sha256=raw_sha256, first_month=first_month)
    mech += parse_quarterly_sheet(quarterly, units, vintage=vintage, raw_sha256=raw_sha256)
    return state_rows, mech


def parse_dashboard(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None, first_month: str = FIRST_MONTH) -> tuple[list[StateRow], list[MechanismRow]]:
    sheets = _sheet_rows(data, [MONTHLY_SHEET, QUARTERLY_SHEET])
    return parse_dashboard_sheets(
        sheets[MONTHLY_SHEET], sheets[QUARTERLY_SHEET], vintage=vintage, raw_sha256=raw_sha256,
        county_codes_path=county_codes_path, first_month=first_month,
    )
