"""Parse California's CF 296, the CalFresh Monthly Caseload Movement
Statistical Report: applications and how they were disposed of, expedited
service, the certified caseload's movement (brought forward, added,
discontinued, carried forward) and recertifications, by county and month.

Two layouts (docs/sources/ca.md, the CF 296 and CF 18 section, Hazards). The rolling file
"CF 296 July 2025 and Ongoing.xlsx" (form CF296v2025_07) has the machine
header in row 6, cells headed `Cell 1` ... `Cell 135`, the part in row 2,
the item in row 3 and the column in rows 4 and 5. The fiscal-year files
`CF296FY<YY>-<YY>.xlsx` (form CF296v2016_07) have the header in row 5,
cells headed `1` ... `123`, the part in row 2, the item in row 3 and the
column in row 4. Items were renumbered between the two, so every measure
is found by its item's label text and the column label `TOTAL (C)` (or the
item's only column), and the cell that resolves to must be the one
ITEMS documents for that layout; the parser refuses when either side
disagrees.

Each item's total is one measure (decided 2026-10-15); the PACF / NACF and
Federal / Fed-State / State sub-columns and the signed bookkeeping items
(4.a, 4.b, 5.b, 5.c) are not carried. All counts are cases (households),
except `persons_federal_cases` (Item 6.a.1).

`series_break` goes on BREAK_MEASURES in BREAK_MONTH, the first month of
the July 2025 form, and nowhere else (decided 2026-12-08). These are the
four measures whose count steps there and stays. Over the 57 counties that filed both
June and July 2025, applications processed under expedited service (Item
3) go from 176,780 to 65,895 and those found not entitled (3.b) from
125,273 to 8,167. Statewide, Item 3 is 81 to 100 percent of Item 2, the
applications disposed of, in the 44 of the 60 months read from the 2016
form (July 2020 to June 2025) whose Statewide row prints both (June 2025:
176,780 of 176,831), and 35 to 45 percent in every month of the new one;
3.b is Item 3 less 3.a in both. Recertifications found ineligible (9.b) go
from 885 to 3,984 and overdue recertifications (10) from 4,999 to 1,890;
July to December over January to June is 3.84 and 0.34 in 2025, against
0.37 to 2.00 and 1.02 to 1.70 in 2021 to 2024, a thin comparison because
only 12 to 29 counties print those items in every month of an earlier
year. The labels are worded the same in both forms, and what the change
comes from is not known.

Recertifications disposed of (9) and those continued (9.a) rise every July,
and 2025's ratio (1.16 and 1.13) is inside 2021 to 2024's (1.13 to 1.44 and
1.12 to 1.35), so they carry no break. Nor do the five overdue age bands of
Item 9.a.1 and the five of Item 5.a.1, which begin in July 2025 and have no
earlier level (decided 2026-10-12 for a series that starts after the
baseline). Part A, the other four Part B measures and the Part C caseload
carry through. July's cases brought forward (Item 4) are June's cases at
month end (Item 8) within 0.13 percent over those 57 counties (3,001,110
against 3,004,915). Item 4.b's adjustment of 469,760 statewide in July
2025 is the caseload Alameda (106,138) and 16 counties that printed 0 in
4.a (367,414) entered there, net of the other 41 counties' adjustments
(−3,792); neither sub-item is carried.

Parts C and D count CalFresh cases and cases of the state-funded California
Food Assistance Program (CFAP) together, so their rows carry
`includes_state_funded`, Statewide, suppressed and not-reported rows
included. Item 6, cases open, is the sum of 6.a pure federal, 6.b
Federal/State combined and 6.c pure state cases, and Items 4 + 5 and 7 + 8
each add up to it. Items 5.a, 9.a and 9.b print a State column inside their
totals, and Item 9 is 9.a + 9.b. Items 5.d, 5.e, 7.a and 10 print no funding
split and are counted over the same caseload. The measures the form limits
to cases with federal funding (FEDERAL_FUNDED) are left without the flag:
6.a, 6.a.1 and 6.b, and Items 5.a.1 and 9.a.1 with their aging rows, which
the form derives from the Federal and Fed/State columns alone. A
Federal/State case has federally funded members, so it is a case FNA counts.
Parts A and B carry no flag: the form does not print whether an application
for CFAP alone is counted there.

The `Release Summary` sheet lists each report month with "All reporting"
or "Not reporting: <county>". A county named there has every data cell
blank for the month, and a county with every cell blank must be named
there; the parser refuses otherwise. Its rows are null with `not_reported`,
and every row of that month carries `partial_month`; the Statewide row is
then the sum of the reporting counties, and is checked as such. A `*` is
`suppressed`, an Excel error is `source_error`, and a sum identity that
fails (disposed = approved + denied + withdrawn; denied = ineligible +
procedural; recertifications = continued + ineligible; open = brought
forward + added = discontinued + carried forward) flags the total
`component_mismatch`. A number no count can be (negative, or fractional) is
null with `source_defect`: FY 2022-23 prints −631 other approvals for San
Luis Obispo in April 2023. A county row equal to another county's in every
cell is refused (`ca_common.check_copied_rows`); no CF 296 file archived
holds one.

One county row prints the county's own row of another month, and DEFECT_ROWS
names it: Plumas in December 2020 prints its December 2021 row in all 123
cells (decided 2026-12-22). December 2021 is the month the row belongs to, by
the caseload it brings forward (Item 4) and carries out (Item 8). Every measure
of the named row is null with `source_defect`, and so is every measure of that
month's Statewide row, which CDSS sums from the county rows. A named row
printing other values raises, so a corrected re-release is taken up on purpose.

Nineteen county rows print a few items wrong, and DEFECT_CELLS
names the items: three counts of federal persons, San Diego's recertifications in
May 2026 and its caseload brought forward in July 2023, Madera's applications in
January 2023, four rows whose denials are one item down (Imperial July 2026,
Tehama October 2021, Del Norte September 2023 and Siskiyou May 2025), and nine
that count some denials twice (April 2022 to June 2025). Those measures are null with
`source_defect` in the county's row and in that month's Statewide row, and the
rest of both rows is kept (decided 2026-12-22). A named item printing another
value raises.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from snap_panel.parse.ca_common import KEY_COLUMNS, RELEASE_SHEET, STATE_CODE, Units, blank, check_copied_rows, check_not_reporting, check_units, count, count_flag, get, month, norm, parse_release_summary, sheet_rows, state_rows
from snap_panel.parse.common import ParseError, StateRow

SHEET = "Data_External"
RELEASE_TITLE = "CalFresh Monthly Caseload Movement Statistical Report (CF 296)"  # Release Summary A2
TOTAL_COLUMN = "TOTAL (C)"  # compared case-insensitively: the old layout prints "Total (C)"
BREAK_MONTH = "2025-07"  # the first month of the CF296v2025_07 form


@dataclass(frozen=True)
class Layout:
    name: str
    header_row: int  # 1-based row of the machine header
    item_row: int  # 1-based row of the item labels
    column_rows: tuple[int, ...]  # 1-based rows that may hold the column label
    n_cells: int
    cell_header: str  # "Cell {n}" or "{n}"


NEW = Layout("2025-07", header_row=6, item_row=3, column_rows=(4, 5), n_cells=135, cell_header="Cell {n}")
OLD = Layout("2016-07", header_row=5, item_row=3, column_rows=(4,), n_cells=123, cell_header="{n}")
LAYOUTS = (NEW, OLD)


@dataclass(frozen=True)
class Item:
    measure: str
    part: str  # A, B, C, D
    new: tuple[str, int] | None  # (item label, cell) in the 2025-07 layout
    old: tuple[str, int] | None  # (item label, cell) in the 2016-07 layout


ITEMS: tuple[Item, ...] = (
    Item("applications", "A", ("1. Applications received during the month", 1), ("1. Applications received during the month", 1)),
    Item("applications_online", "A", ("1.a. Online applications received during the month", 2), ("1A. Online applications received during the month", 2)),
    Item("applications_disposed", "A", ("2. Applications disposed of during the month", 3), ("2. Applications disposed of during the month", 3)),
    Item("applications_approved", "A", ("2.a. Applications approved", 6), ("2A. Applications approved", 4)),
    Item("applications_approved_over_30d", "A", ("2.a.1) Applications approved in over 30 days (CWD caused)", 9), ("2A.1) Applications approved in over 30 days (CWD caused)", 7)),
    Item("denials", "A", ("2.b. Applications denied", 12), ("2B. Applications denied", 10)),
    Item("denials_ineligible", "A", ("2.b.1) Applications denied because determined ineligible", 15), ("2B.1) Applications denied because determined ineligible", 13)),
    Item("denials_procedural", "A", ("2.b.2) Applications denied for procedural reasons", 18), ("2B.2) Applications denied for procedural reasons", 16)),
    Item("denials_over_30d", "A", ("2.b.3) Applications denied in over 30 days (CWD caused)", 21), ("2B.C) Applications denied in over 30 days (CWD caused)", 19)),
    Item("applications_withdrawn", "A", ("2.c. Applications withdrawn", 24), ("2C. Applications withdrawn", 22)),
    Item("applications_expedited", "B", ("3. Of the applications disposed of during the month in Item 2, applications processed under ES", 27), ("3. Of the applications disposed of during the month in Item 2, applications processed under ES", 25)),
    Item("applications_expedited_entitled", "B", ("3.a. Found entitled to ES", 30), ("3A. Found entitled to ES", 28)),
    Item("applications_expedited_issued_1_3d", "B", ("3.a.1) Benefits issued in 1-3 days", 33), ("3A.1) Benefits issued in 1-3 days", 31)),
    Item("applications_expedited_issued_4_7d", "B", ("3.a.2) Benefits issued in 4-7 days", 36), ("3A.2) Benefits issued in 4-7 days", 34)),
    Item("applications_expedited_issued_over_7d", "B", ("3.a.3) Benefits issued in over 7 days", 39), ("3A.3) Benefits issued in over 7 days", 37)),
    Item("applications_expedited_not_entitled", "B", ("3.b. Found not entitled to ES", 42), ("3B. Found not entitled to ES", 40)),
    Item("cases_brought_forward", "C", ("4. Cases brought forward at the beginning of the month", 45), ("4. Cases brought forward at the beginning of the month", 43)),
    Item("cases_added", "C", ("5. Cases added during the month", 54), ("5. Cases added during the month", 52)),
    Item("cases_added_approved", "C", ("5.a. Applications approved", 63), ("5A. Applications Approved", 61)),
    Item("cases_added_approved_overdue_federal", "C", ("5.a.1) Of those applications approved in Item 5a, those approved Overdue Applications with federal funding (derived from Cells 55, 56, 58, 59)", 64), None),
    Item("cases_added_approved_overdue_1_30d", "C", ("5.a.1)I. 1-30 days", 65), None),
    Item("cases_added_approved_overdue_31_60d", "C", ("5.a.1)II. 31-60 days", 66), None),
    Item("cases_added_approved_overdue_61_90d", "C", ("5.a.1)III. 61-90 days", 67), None),
    Item("cases_added_approved_overdue_91d_plus", "C", ("5.a.1)IV. 91+days", 68), None),
    Item("cases_added_reinstated", "C", ("5.d. Cases with eligibility reinstated and benefits pro-rated during the month", 77), ("5D. Cases with eligibility reinstated and benefits pro-rated during the month", 70)),
    Item("cases_added_other", "C", ("5.e. Other approvals", 80), ("5E. Other Approvals", 73)),
    Item("cases_open", "C", ("6. Total cases open during the month (Certified eligible to participate during the month)", 83), ("6. Total cases open during the month (Certified eligible to participate during the month)", 76)),
    Item("cases_open_federal", "C", ("6.a. Pure federal cases", 86), ("6A. Pure federal cases", 79)),
    Item("persons_federal_cases", "C", ("6.a.1) Federal persons in Item 6a cases plus federal persons in Item 6b cases", 87), ("6A.1) Federal persons in Item 6A cases plus federal persons in Item 6B cases", 80)),
    Item("cases_open_federal_state", "C", ("6.b. Federal/State combined cases", 92), ("6B. Federal/State combined cases", 85)),
    Item("cases_open_state", "C", ("6.c. Pure state cases", 97), ("6C. Pure state cases", 90)),
    Item("closures", "C", ("7. Cases discontinued during the month", 100), ("7. Cases discontinued during the month", 93)),
    Item("closures_es_incomplete_application", "C", ("7.a. Households discontinued due to recipient failure to complete application process for ongoing benefits (ES only)", 103), ("7A. Households discontinued due to recipient failure to complete application process for ongoing benefits (ES only)", 96)),
    Item("cases_end_of_month", "C", ("8. Cases brought forward at the end of the month", 106), ("8. Cases brought forward at the end of the month", 99)),
    Item("recertifications", "D", ("9. Recertifications disposed of during the month", 109), ("9. Recertifications disposed of during the month", 102)),
    Item("recertifications_continued", "D", ("9.a. Determined continuing eligible", 118), ("9A. Determined continuing eligible", 111)),
    Item("recertifications_continued_overdue_federal", "D", ("9.a.1) Of the recertifications from Item 9a, those approved Overdue recertifications with federal funding (derived from Cells 110, 111, 113, 114)", 119), None),
    Item("recertifications_continued_overdue_1_30d", "D", ("9.a.1)I. 1-30 days", 120), None),
    Item("recertifications_continued_overdue_31_60d", "D", ("9.a.1)II. 31-60 days", 121), None),
    Item("recertifications_continued_overdue_61_90d", "D", ("9.a.1)III. 61-90 days", 122), None),
    Item("recertifications_continued_overdue_91d_plus", "D", ("9.a.1)IV. 91+days", 123), None),
    Item("recertifications_ineligible", "D", ("9.b. Determined ineligible", 132), ("9B. Determined ineligible", 120)),
    Item("recertifications_overdue", "D", ("10. Overdue recertifications (CWD caused) during the month", 135), ("10. Overdue recertifications (CWD caused) during the month", 123)),
)
MEASURES = tuple(i.measure for i in ITEMS)

DEFECT_FLAG = "source_defect"
DEFECT_ROWS: dict[tuple[str, str], tuple[int, int]] = {  # (county code, month) -> Cells 1 and 2 as printed
    ("32", "2020-12"): (100, 58),  # Plumas, printing its December 2021 row in every cell (#93)
}
# Single items printed wrong in a row whose other items are kept: (county code, month) -> each
# measure that is wrong, with its cell as printed. The county's measure is null with DEFECT_FLAG,
# and so is the same measure of that month's Statewide row, which CDSS sums from the counties
# (decided 2026-12-22). A cell the file suppresses ("*") keeps `suppressed`.
#
# "Moved" rows print the denials one item down: Item 2.b.1 (ineligible) holds all the denials,
# 2.b.2 (procedural) those for ineligibility and 2.b.3 (over 30 days) the procedural ones, so
# 2.b.1 = 2.b.2 + 2.b.3, and Items 2.b and 2, added up from them, are too high.
#
# "Doubled" rows print all the denials in Item 2.b.1 too, so Items 2.b and 2 count 2.b.2 twice. In
# each, Item 3 (the applications disposed of, by speed of service) equals those approved (2.a),
# 2.b.1 and those withdrawn (2.c). In seven, 2.b.2 is the procedural denials, at the county's usual
# size, and is kept. In Tuolumne's and Stanislaus's 2022 rows it is the ineligible ones, one item
# down as in the moved rows (48 and 568, where their procedural denials are usually about 85 and
# 1,260), and is null too. 2.b.3 is at its usual size in all of them.
DEFECT_CELLS: dict[tuple[str, str], dict[str, int | str]] = {
    # Siskiyou, federal persons: 8,545 in November and 8,473 in January, with 5,176 cases open.
    ("47", "2022-12"): {"persons_federal_cases": 88576},
    # Santa Barbara, federal persons: its number of federal cases (34,197 + 143). CF 256: 54,664.
    ("42", "2025-08"): {"persons_federal_cases": 34340},
    # Yolo, federal persons: 27,274 in January and 27,384 in March. CF 256: 27,247.
    ("57", "2026-02"): {"persons_federal_cases": 21668},
    # San Diego: Item 9.a (continuing) repeats 9.b (ineligible) in every column, 188 against 7,420
    # in April and 6,828 in June, below the 1,286 it prints as continued late. Item 9 is their sum.
    ("37", "2026-05"): {"recertifications": 376, "recertifications_continued": 188},
    # San Diego: the caseload brought forward (Item 4, 105, where June ended with 210,192) is in
    # Item 5.e, other approvals (210,748 against 2,922 in June and 4,158 in August), and so in Item 5.
    ("37", "2023-07"): {"cases_brought_forward": 105, "cases_added": 219789, "cases_added_other": 210748},
    # Imperial: moved, and Item 2.c (withdrawn) holds the denials over 30 days, 6 against 87 and 100.
    ("13", "2026-07"): {"applications_disposed": 1302, "denials": 475, "denials_ineligible": 371, "denials_procedural": 104,
                        "denials_over_30d": 267, "applications_withdrawn": 6},
    # Tehama, Del Norte and Siskiyou: moved, with withdrawals at their usual size.
    ("52", "2021-10"): {"applications_disposed": 539, "denials": 247, "denials_ineligible": 218, "denials_procedural": 29, "denials_over_30d": 189},
    ("08", "2023-09"): {"applications_disposed": 179, "denials": "*", "denials_ineligible": 45, "denials_procedural": 17, "denials_over_30d": 28},
    ("47", "2025-05"): {"applications_disposed": 282, "denials": 94, "denials_ineligible": 72, "denials_procedural": 22, "denials_over_30d": 50},
    # Doubled: Siskiyou, Colusa, Shasta, Tuolumne, Madera, Stanislaus twice and Siskiyou twice.
    ("47", "2022-04"): {"applications_disposed": 399, "denials": "*", "denials_ineligible": 112},
    ("06", "2022-08"): {"applications_disposed": 166, "denials": 73, "denials_ineligible": 41},
    ("45", "2022-08"): {"applications_disposed": 2401, "denials": 1452, "denials_ineligible": 808},
    ("55", "2022-09"): {"applications_disposed": 421, "denials": 194, "denials_ineligible": 146, "denials_procedural": 48},
    ("20", "2022-11"): {"applications_disposed": 1244, "denials": 517, "denials_ineligible": 330},
    ("50", "2022-11"): {"applications_disposed": 4302, "denials": 2175, "denials_ineligible": 1607, "denials_procedural": 568},
    ("50", "2023-12"): {"applications_disposed": 3795, "denials": 1928, "denials_ineligible": 1213},
    ("47", "2025-02"): {"applications_disposed": 407, "denials": 207, "denials_ineligible": 112},
    ("47", "2025-06"): {"applications_disposed": 308, "denials": 136, "denials_ineligible": 85},
    # Madera, applications received: 885 in December and 1,002 in February, with 1,002 disposed of.
    ("20", "2023-01"): {"applications": 11090},
}
BREAK_MEASURES = ("applications_expedited", "applications_expedited_not_entitled", "recertifications_ineligible", "recertifications_overdue")
# Parts C and D count pure state (CFAP) cases with the federal ones, so every measure of those
# parts carries STATE_FUNDED but the ones the form limits to cases with federal funding.
STATE_FUNDED = "includes_state_funded"
STATE_FUNDED_PARTS = ("C", "D")
FEDERAL_FUNDED = (
    "cases_open_federal", "persons_federal_cases", "cases_open_federal_state",
    "cases_added_approved_overdue_federal", "cases_added_approved_overdue_1_30d", "cases_added_approved_overdue_31_60d",
    "cases_added_approved_overdue_61_90d", "cases_added_approved_overdue_91d_plus",
    "recertifications_continued_overdue_federal", "recertifications_continued_overdue_1_30d", "recertifications_continued_overdue_31_60d",
    "recertifications_continued_overdue_61_90d", "recertifications_continued_overdue_91d_plus",
)
# total -> parts that must add up to it
COMPONENTS = {
    "applications_disposed": ("applications_approved", "denials", "applications_withdrawn"),
    "denials": ("denials_ineligible", "denials_procedural"),
    "recertifications": ("recertifications_continued", "recertifications_ineligible"),
    "cases_open": ("cases_brought_forward", "cases_added"),
    "cases_open_balance": ("closures", "cases_end_of_month"),  # checked on cases_open too
}


def detect_layout(rows: list[tuple]) -> Layout:
    for layout in LAYOUTS:
        if len(rows) > layout.header_row and [norm(v) for v in rows[layout.header_row - 1][: len(KEY_COLUMNS)]] == KEY_COLUMNS:
            return layout
    raise ParseError(f"{SHEET}: neither layout's key columns {KEY_COLUMNS} found in row {NEW.header_row} or {OLD.header_row}")


def _item_span(item_labels: list[str], label: str, where: str) -> tuple[int, int]:
    """[start, end) of the columns under an item label, which may be printed
    more than once in a row (the 2016-07 layout prints 5A twice)."""
    hits = [j for j, v in enumerate(item_labels) if v == label]
    if not hits:
        raise ParseError(f"{where}: no column is labeled {label!r}")
    start = hits[0]
    end = next((j for j in range(start + 1, len(item_labels)) if item_labels[j] and item_labels[j] != label), len(item_labels))
    if any(j >= end for j in hits):
        raise ParseError(f"{where}: {label!r} appears at columns {hits}, not contiguously")
    return start, end


def resolve_cells(rows: list[tuple], layout: Layout) -> dict[str, int]:
    """measure -> 0-based column, found by the item's label and its TOTAL (C)
    column, and checked against ITEMS' documented cell number."""
    sheet = SHEET
    header = [norm(v) for v in rows[layout.header_row - 1]]
    first = len(KEY_COLUMNS)
    expected = KEY_COLUMNS + [layout.cell_header.format(n=n) for n in range(1, layout.n_cells + 1)]
    if header[: len(expected)] != expected or any(header[len(expected):]):
        raise ParseError(f"{sheet} row {layout.header_row}: header is not the {layout.name} layout's: {header[:12]} ... ({len(header)} columns)")
    item_labels = [norm(v) for v in rows[layout.item_row - 1]] + [""] * (len(header) - len(rows[layout.item_row - 1]))
    column_labels = [[norm(get(rows[r - 1], j)).upper() for r in layout.column_rows] for j in range(len(header))]
    out: dict[str, int] = {}
    for item in ITEMS:
        spec = item.new if layout is NEW else item.old
        if spec is None:
            continue
        label, cell = spec
        where = f"{sheet} row {layout.item_row}"
        start, end = _item_span(item_labels, label, where)
        if end - start == 1:
            col = start
        else:
            totals = [j for j in range(start, end) if TOTAL_COLUMN in column_labels[j]]
            if len(totals) != 1:
                raise ParseError(f"{where}: {label!r} spans columns {start}-{end - 1} with {len(totals)} {TOTAL_COLUMN!r} columns, expected one")
            col = totals[0]
        if col != first + cell - 1:
            raise ParseError(f"{where}: {label!r} resolves to {header[col]!r}, but ITEMS documents cell {cell} for the {layout.name} layout")
        out[item.measure] = col
    return out


def parse_cf296_sheets(data_rows: list[tuple], release_rows: list[tuple], *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    sheet = SHEET
    layout = detect_layout(data_rows)
    cols = resolve_cells(data_rows, layout)
    units = Units(county_codes_path)
    not_reporting = parse_release_summary(release_rows, units, title=RELEASE_TITLE)

    codes_by_month: dict[str, list[str]] = defaultdict(list)
    blank_by_month: dict[str, set[str]] = defaultdict(set)
    defect_months = {m for _, m in DEFECT_ROWS}
    state_defects: dict[str, set[str]] = defaultdict(set)  # month -> the Statewide measures built from a wrong cell
    for (_, m), wrong in DEFECT_CELLS.items():
        state_defects[m].update(wrong)
    printed: dict[tuple[str, str], tuple[str, tuple]] = {}
    recs: list[dict] = []
    for i, row in enumerate(data_rows[layout.header_row:], start=layout.header_row + 1):
        if all(blank(v) for v in row):
            continue
        where = f"{sheet} row {i}"
        m = month(row[0], f"{where} Date")
        if month(row[6], f"{where} Report Month") != m:
            raise ParseError(f"{where}: Date {row[0]} and Report Month {row[6]} disagree")
        code = units.check(norm(row[3]), row[1], where)
        codes_by_month[m].append(code)
        data = row[len(KEY_COLUMNS):]
        printed[(code, m)] = (row[1], tuple(data))
        if all(blank(v) for v in data):
            blank_by_month[m].add(code)
            for measure in cols:
                recs.append({"code": code, "month": m, "measure": measure, "value": None, "flags": ["not_reported"]})
            continue
        defect = DEFECT_ROWS.get((code, m))
        if defect is not None and (got := (get(data, 0), get(data, 1))) != defect:
            raise ParseError(f"{where}: {row[1]} {m} is named in DEFECT_ROWS with Cells 1 and 2 {defect}, but prints {got}; a corrected re-release?")
        if defect is not None or (code == STATE_CODE and m in defect_months):
            for measure in cols:
                recs.append({"code": code, "month": m, "measure": measure, "value": None, "flags": [DEFECT_FLAG]})
            continue
        wrong = DEFECT_CELLS.get((code, m), {})
        if (got := {measure: get(row, cols[measure]) for measure in wrong}) != wrong:
            raise ParseError(f"{where}: {row[1]} {m} is named in DEFECT_CELLS with {wrong}, but prints {got}; a corrected re-release?")
        nulled = state_defects[m] if code == STATE_CODE and m in state_defects else wrong
        values: dict[str, int | None] = {}
        flags: dict[str, list[str]] = {}
        for measure, col in cols.items():
            v = get(row, col)
            flag = count_flag(v) or (DEFECT_FLAG if measure in nulled else None)
            values[measure] = None if flag else count(v, f"{where} {layout.cell_header.format(n=col - len(KEY_COLUMNS) + 1)}")
            flags[measure] = [flag] if flag else []
        for total, parts in COMPONENTS.items():
            key = "cases_open" if total == "cases_open_balance" else total
            if values[key] is not None and None not in (values[p] for p in parts) and sum(values[p] for p in parts) != values[key]:
                if "component_mismatch" not in flags[key]:
                    flags[key].append("component_mismatch")
        for measure, v in values.items():
            recs.append({"code": code, "month": m, "measure": measure, "value": v, "flags": flags[measure]})
    if not codes_by_month:
        raise ParseError(f"{sheet}: no data rows")
    check_units(codes_by_month, sheet)
    check_not_reporting(sheet, codes_by_month, blank_by_month, not_reporting)
    check_copied_rows(sheet, printed)
    parts_by_measure = {i.measure: i.part for i in ITEMS}
    for r in recs:
        if parts_by_measure[r["measure"]] in STATE_FUNDED_PARTS and r["measure"] not in FEDERAL_FUNDED:
            r["flags"] = r["flags"] + [STATE_FUNDED]
        if r["month"] == BREAK_MONTH and r["measure"] in BREAK_MEASURES and layout is NEW:
            r["flags"] = r["flags"] + ["series_break"]
        if not_reporting[r["month"]]:
            r["flags"] = r["flags"] + ["partial_month"]
    absent = frozenset((m, c) for m, cs in not_reporting.items() for c in cs)
    return state_rows(recs, units, vintage=vintage, raw_sha256=raw_sha256, absent=absent)


def parse_cf296(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    sheets = sheet_rows(data, [SHEET, RELEASE_SHEET])
    return parse_cf296_sheets(sheets[SHEET], sheets[RELEASE_SHEET], vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)


def compare_with_dashboard(cf296: list[StateRow], dashboard: list[StateRow]) -> tuple[int, list[str]]:
    """The dashboard's `applications`, `denials` and `denials_procedural` against
    CF 296's (Cells 1, 12 and 18 of the 2025-07 layout), where both are
    printed: (pairs compared, disagreements as text)."""
    ours = {(r.source_unit_id, r.month, r.measure): r.value for r in cf296 if r.value is not None}
    compared, bad = 0, []
    for r in dashboard:
        if r.value is None or (r.source_unit_id, r.month, r.measure) not in ours:
            continue
        compared += 1
        if ours[(r.source_unit_id, r.month, r.measure)] != r.value:
            bad.append(f"{r.source_unit_id} {r.month} {r.measure}: CF 296 {ours[(r.source_unit_id, r.month, r.measure)]}, dashboard {r.value}")
    return compared, bad
