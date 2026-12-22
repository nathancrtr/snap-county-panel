"""Parse California's CF 18, the CalFresh Churn Monthly Report: for the
households whose SAR 7 (semi-annual report) or RRR (redetermination,
recertification or reapplication: the annual renewal) fell
due in a month, whether it came in timely, untimely, late or not at all and
whether they were found eligible; households that did not renew and
reapplied within four months; applications from households recently
discontinued; and days to approve initial applications.

One layout, `CF18FY<YY>-<YY>.xlsx` (form CF18v2021_02) from FY 2020-21 on,
sheet `Data_Internal`: the machine header in row 6 (`Cell 1` ... `Cell 68`),
the churn measurement in row 2, the part in row 3, the item in row 4 at the
item's first cell and the column (`SAR 7`, `RRR`, `TOTAL`) in row 5. The
label at every cell read must match CELLS; the parser refuses otherwise.
The `DataDictionary` sheet describes the same cells in its own words, though it
puts Cells 37 and 38 under Churn Measurement 1 where row 2 puts them under #2;
it is not read.

A row's `Date` and `Report Month` are the month the county selects on the
form. By the form's instructions (All County Letter 18-117), the renewal
items (1 to 16, Cells 1 to 36, the form's Churn Measurement #1) count the
households whose SAR 7 or RRR fell due in the *data cohort month*, four
months before that month, with their outcomes counted through it. The
parser dates those items by the due month, the printed month less
COHORT_LAG, in `due_month` (decided 2026-12-04), so their rows run from
March 2024 (printed July 2024) to May 2026 (printed September 2026). Four
months is the form's rule and the parser applies it to every county
(decided 2026-12-09), but in 22 to 36 of the 58 counties, by the month, the
archive's rows run one month later (LATE_ROWS in `ca_cf18_alignment.py`
records them and `check_alignment` there holds the files to it), so those
counties' renewal rows are one month after the due month and each Statewide
renewal row mixes two neighboring cohorts. The other items (17 to 38, applications disposed of
and days to approve) keep the printed month; in the same counties they
count the month before it. Every refusal names the row by its printed
month, and so does DEFECT_ROWS; a row's flags move with it. Only the
renewal rows carry `cohort_month` (decided 2026-12-09). The report counts
CalFresh and CFAP (state-funded) households together, so every row carries
`includes_state_funded`, as Minnesota's do. Counts are StateRows; the four
averages (days of benefits lost, days to approve) are MechanismRows in days.

A `*` or blank is `suppressed`, an Excel error `source_error`, the printed
word `BLANK` `not_reported`; a county the `Release Summary` names as not
reporting has every cell blank and its rows are null with `not_reported`,
every row of that month carrying `partial_month`. A number no count can
be is null with `source_defect`: Item 20 (denied applications after a
restoration) holds −1 and −2 in a few county-months, and the Statewide row
for November 2025 prints 446.63 in Cell 61.

Twelve county rows are wrong whole, and DEFECT_ROWS names them: Merced in May
and December 2025 and Contra Costa in June, July and September 2026 print the
churn measurement (Items 1 to 28) at tens of times the county's other months,
September's with Items 29 to 38 inflated too, Alpine in
October 2025 prints Amador's row cell for cell, Sacramento in March 2025
and March 2026 prints Ventura's (decided 2026-12-04), Glenn in September
2026 prints 0 in every cell, and Madera and Mariposa in January 2026 and
Fresno in January 2025 print rows of their own from six months to three years
earlier (decided 2026-12-22), each month as printed.
Their cells are null with `source_defect`, and so are the same cells of that
month's Statewide row, which CDSS builds from the county rows (a sum for the
counts, the unweighted mean of the 58 counties for the averages); the
renewal cells among them are dated by their due month, four months earlier,
like every renewal cell. A named row printing other values raises, so a
corrected re-release is taken up on purpose. `check_spikes` refuses any other county
month of the first kind; `snap-panel parse ca` runs it over every CF 18 file
it reads. `ca_common.check_copied_rows` refuses any other county row equal
to another county's in every cell, and a county row of zeros throughout is
refused unless DEFECT_ROWS names it.
"""

from __future__ import annotations

import dataclasses
import statistics
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.ca import STATE_CODE
from snap_panel.parse.ca_common import (
    KEY_COLUMNS,
    STATE_UNIT_ID,
    Units,
    blank,
    cell_flag,
    check_copied_rows,
    check_not_reporting,
    count_flag,
    check_units,
    count,
    get,
    mechanism_row,
    month,
    month_bounds,
    norm,
    parse_release_summary,
    sheet_rows,
    state_rows,
)
from snap_panel.parse.common import MechanismRow, ParseError, StateRow

SHEET = "Data_Internal"
TITLE = "CalFresh Churn Monthly Caseload Report (CF 18)"  # A2 of the data sheet and of the Release Summary
HEADER_ROW, ITEM_ROW, COLUMN_ROW = 6, 4, 5
N_CELLS = 68
COHORT_FLAG = "cohort_month"  # on the renewal rows only (decided 2026-12-09)
ROW_FLAGS = ("includes_state_funded",)
# The two renewal reports a cohort is due (measure suffixes) and the six outcomes of a returned
# one (`renewals_<outcome>_<kind>`), as the page groups them.
CA_RENEWAL_KINDS = ("sar7", "rrr")
CA_SUBMITTED = ("timely_eligible", "timely_ineligible", "untimely_eligible", "untimely_ineligible", "late_eligible", "late_ineligible")


@dataclass(frozen=True)
class Cell:
    n: int
    measure: str
    item: str | None  # row 4 at this cell: the item's label at its first cell, blank at the rest
    column: str  # row 5
    kind: str = "count"  # or "days"


def _pair(first: int, stem: str, item: str) -> tuple[Cell, Cell]:
    return Cell(first, f"{stem}_sar7", item, "SAR 7"), Cell(first + 1, f"{stem}_rrr", None, "RRR")


_M = ("First", "Second", "Third", "Fourth")
CELLS: tuple[Cell, ...] = (
    *_pair(1, "renewals_due", "1. CalFresh and CFAP households scheduled for submission within the Data Cohort Month"),
    *_pair(3, "renewals_timely_eligible", "2. Timely submissions received from households within the Data Cohort Month that were disposed and subsequently deemed eligible"),
    *_pair(5, "renewals_timely_ineligible", "3. Timely submissions received from households within the Data Cohort Month that were disposed and subsequently deemed ineligible"),
    *_pair(7, "renewals_untimely_eligible", "4. Untimely submissions received from households within the Data Cohort Month that were disposed and subsequently deemed eligible with no loss of benefits"),
    *_pair(9, "renewals_untimely_ineligible", "5. Untimely submissions received from households within the Data Cohort Month that were disposed and subsequently deemed ineligible"),
    *_pair(11, "renewals_late_eligible", "6. Late submissions received from households within the First Month Following Data Cohort Month that were disposed and deemed eligible and experienced either no loss or loss of benefits."),
    *_pair(13, "renewals_late_eligible_no_loss", "6a. Late submissions received from households within the First Month Following Data Cohort Month that were disposed, deemed eligible and experienced no loss of benefits."),
    *_pair(15, "renewals_late_eligible_loss", "6b. Late submissions received from households within the First Month Following Data Cohort Month that were disposed, deemed eligible and experienced a loss of benefits. (This includes prorated applications)"),
    Cell(17, "renewals_late_days_lost_avg_sar7", "7. Average number of days where benefits were lost due to late submissions and the household experienced a loss of benefits within the First Month Following Data Cohort Month", "SAR 7", "days"),
    Cell(18, "renewals_late_days_lost_avg_rrr", None, "RRR", "days"),
    *_pair(19, "renewals_late_ineligible", "8. Late submissions received from households within the First Month Following Data Cohort Month that were disposed and subsequently deemed ineligible"),
    *_pair(21, "renewals_not_renewed_reapplied_m1_eligible", "9. Households who do not renew in the Data Cohort Month, but submit a new application in the First Month Following Data Cohort Month were disposed and subsequently deemed eligible for benefits"),
    *_pair(23, "renewals_not_renewed_reapplied_m1_ineligible", "10. Households who do not renew in the Data Cohort Month, but submit a new application in the First Month Following Data Cohort Month were disposed and subsequently deemed ineligible (include withdrawals) for benefits"),
    *_pair(25, "renewals_not_renewed_reapplied_m2_eligible", "11. Households who do not renew in the Data Cohort Month, but submit a new application in the Second Month Following Data Cohort Month were disposed and subsequently deemed eligible for benefits"),
    *_pair(27, "renewals_not_renewed_reapplied_m2_ineligible", "12. Households who do not renew in the Data Cohort Month, but submit a new application in the Second Month Following Data Cohort Month were disposed and subsequently deemed ineligible (include withdrawals) for benefits."),
    *_pair(29, "renewals_not_renewed_reapplied_m3_eligible", "13. Households who do not renew in the Data Cohort Month, but submit a new application in the Third Month Following Data Cohort Month were disposed and subsequently deemed eligible for benefits"),
    *_pair(31, "renewals_not_renewed_reapplied_m3_ineligible", "14. Households who do not renew in the Data Cohort Month, but submit a new application in the Third Month Following Data Cohort Month were disposed and subsequently deemed ineligible (include withdrawals) for benefits"),
    *_pair(33, "renewals_not_renewed_reapplied_m4_eligible", "15. The total number of SAR 7 & RRR households who do not renew in the Data Cohort Month, but submit a new application in the Fourth Month Following Data Cohort Month were disposed and subsequently deemed eligible for benefits"),
    *_pair(35, "renewals_not_renewed_reapplied_m4_ineligible", "16. Households who do not renew in the Data Cohort Month, but submit a new application in the Fourth Month Following Data Cohort Month were disposed and subsequently deemed ineligible (include withdrawals) for benefits"),
    Cell(37, "churn_applications_disposed", "17. CalFresh and CFAP applications disposed of during the Data Cohort Month", ""),
    Cell(38, "churn_applications_recent_participant", "18. CalFresh and CFAP applications disposed of during the Data Cohort Month from a household who participated in CalFresh/CFAP within the prior four full calendar months", ""),
    *_pair(39, "churn_applications_recent_renewal", "19. CalFresh and CFAP applications disposed of during the Data Cohort Month from a household who had a SAR 7 or RRR due within the prior four full calendar months"),
    *_pair(41, "churn_denials_after_restoration", "20. Denied CalFresh and CFAP applications disposed of during the Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was restored in the First Month Prior to Data Cohort Month"),
    *_pair(43, "churn_denials_closed_m1", "21. Denied CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the First Month Prior to Data Cohort Month"),
    *_pair(45, "churn_approvals_closed_m1", "22. Approved CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the First Month Prior to Data Cohort Month"),
    *_pair(47, "churn_denials_closed_m2", "23. Denied CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the Second Month Prior to Data Cohort Month"),
    *_pair(49, "churn_approvals_closed_m2", "24. Approved CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the Second Month Prior to Data Cohort Month"),
    *_pair(51, "churn_denials_closed_m3", "25. The total number of denied CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the Third Month Prior to Data Cohort Month"),
    *_pair(53, "churn_approvals_closed_m3", "26. The total number of approved CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the Third Month Prior to Data Cohort Month"),
    *_pair(55, "churn_denials_closed_m4", "27. Denied CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the Fourth Month Prior to Data Cohort Month"),
    *_pair(57, "churn_approvals_closed_m4", "28. Approved CalFresh and CFAP applications disposed of during Data Cohort Month from a household who was required to submit a SAR 7 or RRR and whose case was closed/discontinued in the Fourth Month Prior to Data Cohort Month"),
    Cell(59, "adp_expedited_days_avg", "29. Average number of days to approval of initial CalFresh and CFAP applications with expedited service from the date of application or date of discovery, if applicable", "TOTAL", "days"),
    Cell(60, "adp_expedited_approved_1_3d", "30. Initial applications with expedited service approved within one to three days", "TOTAL"),
    Cell(61, "adp_expedited_approved_4_7d", "31. Initial applications with expedited service approved within four to seven days", "TOTAL"),
    Cell(62, "adp_expedited_approved_over_7d", "32. Initial applications with expedited service approved after seven days", "TOTAL"),
    Cell(63, "adp_nonexpedited_days_avg", "33. Average number of days to approval of initial CalFresh and CFAP applications with non-expedited service from the date of application", "TOTAL", "days"),
    Cell(64, "adp_nonexpedited_approved_1_7d", "34. Initial applications non-expedited service approved within one to seven days", "TOTAL"),
    Cell(65, "adp_nonexpedited_approved_8_15d", "35. Initial applications with non-expedited service approved within eight to fifteen days", "TOTAL"),
    Cell(66, "adp_nonexpedited_approved_16_22d", "36. Initial applications with non-expedited service approved within sixteen to twenty-two days", "TOTAL"),
    Cell(67, "adp_nonexpedited_approved_23_30d", "37. Initial applications with non-expedited service approved within twenty-three to thirty days", "TOTAL"),
    Cell(68, "adp_nonexpedited_approved_over_30d", "38. Initial applications with non-expedited service approved over thirty days", "TOTAL"),
)
assert [c.n for c in CELLS] == list(range(1, N_CELLS + 1))
COUNT_MEASURES = tuple(c.measure for c in CELLS if c.kind == "count")
DAYS_MEASURES = tuple(c.measure for c in CELLS if c.kind == "days")

# The renewal items (1 to 16, Cells 1 to 36) are counted for the households whose SAR 7 or RRR
# fell due COHORT_LAG months before the Report Month the row prints; the rest count that month.
COHORT_LAG = 4
RENEWAL_CELLS = frozenset(range(1, 37))
RENEWAL_MEASURES = frozenset(c.measure for c in CELLS if c.n in RENEWAL_CELLS)


def _shift(ym: str, months: int) -> str:
    n = int(ym[:4]) * 12 + int(ym[5:7]) - 1 + months
    return f"{n // 12}-{n % 12 + 1:02d}"


def due_month(report_month: str) -> str:
    """The month a renewal row is dated by, the month its SAR 7s and RRRs fell due by the form's rule."""
    return _shift(report_month, -COHORT_LAG)


def report_month(due: str) -> str:
    """The Report Month the file prints on the row of a renewal cohort."""
    return _shift(due, COHORT_LAG)


def printed_month(measure: str, month: str) -> str:
    """The month the file prints for a parsed row's measure and month."""
    return report_month(month) if measure in RENEWAL_MEASURES else month


def _row_flags(measure: str) -> list[str]:
    """The flags every row of a measure carries."""
    return ([COHORT_FLAG] if measure in RENEWAL_MEASURES else []) + list(ROW_FLAGS)


DEFECT_FLAG = "source_defect"
CHURN_CELLS = frozenset(range(1, 59))  # Items 1 to 28; Items 29 to 38, days to approve, are parts of their own
ALL_CELLS = frozenset(range(1, N_CELLS + 1))
# County rows printed wrong whole, by county code and the Report Month the file prints: Cells 1 and 2 (SAR 7
# and RRR due) as printed, and the cells nulled on the row and on that month's Statewide row.
# The inflated rows' Items 29 to 38 are at the county's usual size and are kept, but for Contra
# Costa's September 2026, where they are inflated too (Cell 60 prints 19,798). Their Items 1 to
# 28 are inflated throughout, and the two averages among them (Cells 17 and 18) are taken over
# the inflated Item 6b. CF 296 prints all twelve county-months at their usual size.
DEFECT_ROWS: dict[tuple[str, str], tuple[tuple[int, int], frozenset[int]]] = {
    ("24", "2025-05"): ((155480, 115831), CHURN_CELLS),  # Merced, about 2,000 due of each in other months
    ("24", "2025-12"): ((140872, 125722), CHURN_CELLS),  # Merced
    ("07", "2026-06"): ((148968, 110057), CHURN_CELLS),  # Contra Costa, about 3,500 of each otherwise
    ("07", "2026-07"): ((144054, 111348), CHURN_CELLS),  # Contra Costa
    ("07", "2026-09"): ((133632, 91355), ALL_CELLS),  # Contra Costa, its Items 29 to 38 inflated too
    ("02", "2025-10"): ((163, 117), ALL_CELLS),  # Alpine, printing Amador's row (code 03) in every cell
    ("34", "2025-03"): ((2597, 2460), ALL_CELLS),  # Sacramento, printing Ventura's row (code 56) in every cell
    ("34", "2026-03"): ((2519, 2261), ALL_CELLS),  # Sacramento, printing Ventura's row; about 8,000 of each otherwise
    # A county's own row from a distant month (#93). In each pair the earlier row's applications disposed
    # (Cell 37) fit the CF 296's of the month the row should count, and the later row's do not (docs/sources/ca.md).
    ("20", "2026-01"): ((935, 959), ALL_CELLS),  # Madera, printing its February 2023 row in every cell
    ("22", "2026-01"): ((121, 108), ALL_CELLS),  # Mariposa, printing its January 2025 row in Cells 1 to 58
    ("10", "2025-01"): ((8486, 5954), ALL_CELLS),  # Fresno, printing its July 2024 row in Cells 1 to 16 and 40 others
    ("11", "2026-09"): ((0, 0), ALL_CELLS),  # Glenn, 0 in every cell; about 130 and 100 otherwise, and 130 applications disposed in CF 296
}

# A county month whose renewals due or applications disposed run more than SPIKE_RATIO times
# the county's median month is refused. From July 2024 to September 2026, outside DEFECT_ROWS,
# the largest such ratio is 2.8 (4,635 county-month values; 99th percentile 1.7) and the smallest
# in Merced's, Contra Costa's and Alpine's DEFECT_ROWS is 27 (Sacramento's copies run below its
# median, and check_copied_rows is the guard for them). A county with fewer than
# SPIKE_MIN_MONTHS months has no median to judge by.
SPIKE_MEASURES = ("renewals_due_sar7", "renewals_due_rrr", "churn_applications_disposed")
SPIKE_RATIO = 5
SPIKE_MIN_MONTHS = 3


def check_labels(rows: list[tuple]) -> None:
    sheet = SHEET
    if len(rows) <= HEADER_ROW:
        raise ParseError(f"{sheet}: only {len(rows)} rows")
    if norm(get(rows[1], 0)) != TITLE:
        raise ParseError(f"{sheet} A2: expected {TITLE!r}, got {norm(get(rows[1], 0))!r}")
    header = [norm(v) for v in rows[HEADER_ROW - 1]]
    expected = KEY_COLUMNS + [f"Cell {n}" for n in range(1, N_CELLS + 1)]
    if header[: len(expected)] != expected or any(header[len(expected):]):
        raise ParseError(f"{sheet} row {HEADER_ROW}: header changed: {header[:12]} ... ({len(header)} columns)")
    first = len(KEY_COLUMNS)
    for c in CELLS:
        item, column = norm(get(rows[ITEM_ROW - 1], first + c.n - 1)), norm(get(rows[COLUMN_ROW - 1], first + c.n - 1))
        if item != (c.item or ""):
            raise ParseError(f"{sheet} row {ITEM_ROW}, Cell {c.n}: expected item {c.item or ''!r}, got {item!r}")
        if column != c.column:
            raise ParseError(f"{sheet} row {COLUMN_ROW}, Cell {c.n}: expected column {c.column!r}, got {column!r}")


def _days(v, where: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
        raise ParseError(f"{where}: not a number of days: {v!r}")
    return float(v)


def parse_cf18_sheets(data_rows: list[tuple], release_rows: list[tuple], *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> tuple[list[StateRow], list[MechanismRow]]:
    sheet = SHEET
    check_labels(data_rows)
    units = Units(county_codes_path)
    not_reporting = parse_release_summary(release_rows, units, title=TITLE)
    first = len(KEY_COLUMNS)

    state_defects: dict[str, frozenset[int]] = defaultdict(frozenset)  # month -> Statewide cells built from a named row
    for (_, m), (_, cells) in DEFECT_ROWS.items():
        state_defects[m] |= cells

    codes_by_month: dict[str, list[str]] = defaultdict(list)
    blank_by_month: dict[str, set[str]] = defaultdict(set)
    row_cells: dict[tuple[str, str], tuple[str, tuple]] = {}
    recs: list[dict] = []
    mech: list[tuple] = []  # (code, month, measure, value, flags)
    for i, row in enumerate(data_rows[HEADER_ROW:], start=HEADER_ROW + 1):
        if all(blank(v) for v in row):
            continue
        where = f"{sheet} row {i}"
        m = month(row[0], f"{where} Date")
        if month(row[6], f"{where} Report Month") != m:
            raise ParseError(f"{where}: Date {row[0]} and Report Month {row[6]} disagree")
        code = units.check(norm(row[3]), row[1], where)
        codes_by_month[m].append(code)
        data = row[first:]
        row_cells[(code, m)] = (row[1], tuple(data))
        row_blank = all(blank(v) for v in data)
        if row_blank:
            blank_by_month[m].add(code)
        defect = DEFECT_ROWS.get((code, m))
        if defect is None and not row_blank and code != STATE_CODE and all(v == 0 for v in data[:N_CELLS]):
            raise ParseError(f"{where}: {row[1]} {m} prints 0 in every cell, and the Release Summary does not say it did not report; name the row in DEFECT_ROWS once read")
        if defect is not None:
            printed = (get(row, first), get(row, first + 1))
            if printed != defect[0]:
                raise ParseError(f"{where}: {row[1]} {m} is named in DEFECT_ROWS with Cells 1 and 2 {defect[0]}, but prints {printed}; a corrected re-release?")
        nulled = defect[1] if defect is not None else state_defects.get(m, frozenset()) if code == STATE_CODE else frozenset()
        for c in CELLS:
            v = get(row, first + c.n - 1)
            if c.n in nulled:
                flag = DEFECT_FLAG
            else:
                flag = "not_reported" if row_blank else (cell_flag(v) if c.kind == "days" else count_flag(v))
            flags = [flag] if flag else []
            if c.kind == "days":
                value = None if flag else _days(v, f"{where} Cell {c.n}")
                mech.append((code, m, c.n in RENEWAL_CELLS, c.measure, value, flags))
            else:
                value = None if flag else count(v, f"{where} Cell {c.n}")
                recs.append({"code": code, "month": m, "measure": c.measure, "value": value, "flags": flags})
    if not codes_by_month:
        raise ParseError(f"{sheet}: no data rows")
    check_units(codes_by_month, sheet)
    check_not_reporting(sheet, codes_by_month, blank_by_month, not_reporting)
    check_copied_rows(sheet, row_cells, DEFECT_ROWS)
    for r in recs:
        r["flags"] = r["flags"] + _row_flags(r["measure"]) + (["partial_month"] if not_reporting[r["month"]] else [])
    absent = frozenset((m, c) for m, cs in not_reporting.items() for c in cs)
    out = state_rows(recs, units, vintage=vintage, raw_sha256=raw_sha256, absent=absent)
    # Everything above is in the printed month; the renewal rows move to their due month here,
    # flags and all.
    out = [dataclasses.replace(r, month=due_month(r.month)) if r.measure in RENEWAL_MEASURES else r for r in out]
    mech_rows = [
        mechanism_row(units, code, "month", month_bounds(due_month(m) if renewal else m), measure, value, "days",
                      flags + _row_flags(measure) + (["partial_month"] if not_reporting[m] else []), vintage=vintage, raw_sha256=raw_sha256)
        for code, m, renewal, measure, value, flags in mech
    ]
    return out, mech_rows


def check_spikes(rows: Iterable[StateRow]) -> None:
    """Raise on any county month whose SPIKE_MEASURES value is more than SPIKE_RATIO
    times the county's median month for that measure, over every month in `rows`
    (the counts of one or more CF 18 files). Null values, DEFECT_ROWS among them,
    take no part. A month is named as the file prints it."""
    series: dict[tuple[str, str, str], dict[str, int]] = defaultdict(dict)
    for r in rows:
        if r.measure in SPIKE_MEASURES and r.source_unit_id != STATE_UNIT_ID and r.value is not None:
            series[(r.source_unit_id, r.source_unit_name, r.measure)][r.month] = r.value
    spikes = []
    for (unit, name, measure), by_month in sorted(series.items()):
        if len(by_month) < SPIKE_MIN_MONTHS:
            continue
        median = statistics.median(by_month.values())
        spikes += [
            f"{name} ({unit}) {printed_month(measure, m)} {measure}: {v:,}, against a median month of {median:,}"
            for m, v in sorted(by_month.items()) if v > SPIKE_RATIO * median
        ]
    if spikes:
        raise ParseError(f"CF 18: {len(spikes)} county values more than {SPIKE_RATIO} times the county's median month; name the row in DEFECT_ROWS once read:\n  " + "\n  ".join(spikes))


def parse_cf18(data: bytes, *, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> tuple[list[StateRow], list[MechanismRow]]:
    from snap_panel.parse.ca_common import RELEASE_SHEET

    sheets = sheet_rows(data, [SHEET, RELEASE_SHEET])
    return parse_cf18_sheets(sheets[SHEET], sheets[RELEASE_SHEET], vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)
