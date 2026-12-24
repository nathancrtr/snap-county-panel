"""Parse Tennessee DHS "SNAP Participation Report" workbooks.

One sheet per workbook (named "Sheet1" or "Table 1"). Each report holds the
report month and the two before it, three columns each:

    Individuals -> persons
    Caseloads   -> households
    Issuance    -> benefits_usd   (whole dollars; the October and November 2023
                                   reports print three counties with cents,
                                   rounded half up)

The sheet starts with a title row, then the header row whose first cell is
`COUNTY`, with the month labels ("May 2025") over columns B, E and H, then a
row of measure names. 95 county rows follow, then `Total` (spelled "Total " in
most files), a blank row, the two header rows repeated without `COUNTY`, and
`TOTAL`. Both total rows are formulas over the county rows; Excel's cached
values are read. They must agree with each other and with the county sums
(to a dollar, for issuance) or the file is refused.

The workbook has only the month labels to say which months it holds, so the
third label must equal the report month taken from the file name, and the
first two must be the two months before it. One label is misspelled in the
archive ("Febuary 2024", in the April 2024 report); it is read as February.

The total row is emitted as unit "tn:state" with county_fips None and the flag
`state_total`. County names match the Census list case-insensitively (the
report prints "Dekalb", Census "DeKalb").

Months are revised between reports. `parse_reports` takes every month from the
newest report that contains it and returns a `Revisions` comparing the older
copies with the one kept. Months before FIRST_MONTH (the two earliest months of
the January and February 2023 reports) are dropped.

June 2023 carries `unexplained_spike` on every measure of the twenty counties in
JUNE_2023_COUNTIES (decided 2026-12-22): their counts and dollars jump by 40 to 61
percent from May and are back in July, in all three reports that print the month,
and no other county's rise by more than 1.3 percent. Two of their cells miss the jump as
printed: Henderson's persons (4,059, beside 3,842 in May and 57 percent more
households) and Montgomery's households (8,340, beside 9,446 in May and 49 percent
more persons). The statewide row carries no flag; it moves about 2 percent, and `fns_gap`
marks the month where it differs from FNA (docs/sources/tn.md, *In brief*).

Sumner's households for February 2023 are kept as printed with `doubtful_value`, and
so is the statewide row, which sums them (DOUBTFUL_CELLS; decided 2026-12-22): 5,374
beside 6,267 and 6,320, with persons and dollars level, and the state's households 902
below FNA's in that month and within 18 in the months beside it. The cell printing
anything else stops the parse.

March 2025 is a `series_break` on persons and households, in every county and the
statewide row (BREAK_MONTH, BREAK_MEASURES; decided 2026-12-24). The state's counts of both fall 7.4
percent from February, with a fall in each of the 95 counties (3.2 to 11.6 percent on
persons, 4.5 to 9.5 on households), while issuance does not move, so dollars a
person step from about $191 to $207 and stay; the report gives no reason
(docs/sources/tn.md, *In brief*). Issuance does not break. The panel puts
`before_series_break` on the two counts' earlier months (`panel.MEASURE_BREAKS`).
"""

from __future__ import annotations

import io
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "tn"
STATE_FIPS = "47"
STATE_UNIT_ID = "tn:state"
N_COUNTIES = 95
FIRST_MONTH = "2023-01"
SHEETS = frozenset({"Sheet1", "Table 1"})
MONTH_COLUMNS = (1, 4, 7)  # zero-based: B, E, H
MEASURE_HEADERS = ["Individuals", "Caseloads", "Issuance"]
MEASURES = ["persons", "households", "benefits_usd"]
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
LABEL_ALIASES = {"Febuary": 2}  # the April 2024 report's first label
# The counties whose June 2023 jumps and is gone in July: Benton, Cheatham, Decatur, Dickson, Giles, Hardin,
# Henderson, Henry, Hickman, Houston, Humphreys, Lawrence, Lewis, Marshall, Maury, Montgomery, Perry, Robertson,
# Stewart and Wayne.
JUNE_2023_COUNTIES = frozenset({
    "47005", "47021", "47039", "47043", "47055", "47071", "47077", "47079", "47081", "47083",
    "47085", "47099", "47101", "47117", "47119", "47125", "47135", "47147", "47161", "47181",
})


# The first month of the new series of persons and households, and the measures that break there.
BREAK_MONTH = "2025-03"
BREAK_MEASURES = ("persons", "households")

DOUBT_FLAG = "doubtful_value"
# (unit, month, measure) -> the figure as printed: kept, and in doubt. Sumner's households, and the
# statewide row that sums them.
DOUBTFUL_CELLS = {("tn:47165", "2023-02", "households"): 5374, (STATE_UNIT_ID, "2023-02", "households"): 415423}


def _prev(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def _month_of_label(label, where: str) -> str:
    parts = label.split() if isinstance(label, str) else []
    if len(parts) != 2 or not parts[1].isdigit():
        raise ParseError(f"{where}: month label is not '<Month> <YYYY>': {label!r}")
    if parts[0] in LABEL_ALIASES:
        num = LABEL_ALIASES[parts[0]]
    elif parts[0] in MONTH_NAMES:
        num = MONTH_NAMES.index(parts[0]) + 1
    else:
        raise ParseError(f"{where}: unknown month name in {label!r}")
    return f"{int(parts[1]):04d}-{num:02d}"


def _number(cell, where: str, *, dollars: bool) -> Decimal:
    if isinstance(cell, bool) or not isinstance(cell, (int, float)):
        raise ParseError(f"{where}: not a number: {cell!r}")
    d = Decimal(str(cell))
    if d < 0 or (not dollars and d != d.to_integral_value()):
        raise ParseError(f"{where}: not a whole non-negative count: {cell!r}")
    return d


def _flags(unit: str, fips: str | None, month: str, measure: str, value: int) -> tuple[str, ...]:
    doubt = ()
    printed = DOUBTFUL_CELLS.get((unit, month, measure))
    if printed is not None:
        if value != printed:
            raise ParseError(f"{unit} {measure} {month}: prints {value}, and DOUBTFUL_CELLS names {printed}; the report was corrected or changed")
        doubt = (DOUBT_FLAG,)
    brk = ("series_break",) if month == BREAK_MONTH and measure in BREAK_MEASURES else ()
    if unit == STATE_UNIT_ID:
        return ("state_total",) + doubt + brk
    return (("unexplained_spike",) if month == "2023-06" and fips in JUNE_2023_COUNTIES else ()) + doubt + brk


def _whole(d: Decimal) -> int:
    return int(d.quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Report:
    """One workbook: report month, and unit -> month -> measure -> exact value."""

    report_month: str
    values: dict[str, dict[str, dict[str, Decimal]]]
    names: dict[str, str]  # unit id -> name as printed
    fips: dict[str, str | None]
    vintage: str
    raw_sha256: str


def parse_report(
    data: bytes,
    *,
    report_month: str,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
) -> Report:
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    if len(wb.sheetnames) != 1 or wb.sheetnames[0] not in SHEETS:
        raise ParseError(f"report {report_month}: sheets {wb.sheetnames}, expected one of {sorted(SHEETS)}")
    ws = wb.worksheets[0]
    where = f"report {report_month} sheet {ws.title!r}"
    rows = [tuple(r) for r in ws.iter_rows(values_only=True)]
    if any(len(r) != 10 for r in rows):
        raise ParseError(f"{where}: expected ten columns")

    head = next((i for i, r in enumerate(rows[:6]) if r[0] == "COUNTY"), None)
    if head is None or head + 2 >= len(rows):
        raise ParseError(f"{where}: no COUNTY header row in the first six rows")

    def labels(row, at: str) -> list[str]:
        if row[0] not in (None, "COUNTY") or any((row[c] is not None) != (c in MONTH_COLUMNS) for c in range(1, 10)):
            raise ParseError(f"{where} {at}: month labels are not over columns B, E and H: {row!r}")
        return [_month_of_label(row[c], f"{where} {at}") for c in MONTH_COLUMNS]

    months = labels(rows[head], f"row {head + 1}")
    if months[2] != report_month or months[1] != _prev(months[2]) or months[0] != _prev(months[1]):
        raise ParseError(f"{where}: labels {months} are not the three months ending {report_month}")
    if list(rows[head + 1][1:]) != MEASURE_HEADERS * 3 or rows[head + 1][0] is not None:
        raise ParseError(f"{where} row {head + 2}: measure headers changed: {rows[head + 1]!r}")

    counties = counties_for_state(STATE_FIPS, county_codes_path)
    by_fold = {n.casefold(): c for n, c in counties.items()}
    values: dict[str, dict[str, dict[str, Decimal]]] = {}
    names: dict[str, str] = {}
    fips: dict[str, str | None] = {}

    def read(r, rown: int, name: str) -> dict[str, dict[str, Decimal]]:
        out: dict[str, dict[str, Decimal]] = {}
        for k, month in enumerate(months):
            for j, measure in enumerate(MEASURES):
                c = 1 + 3 * k + j
                cell_where = f"{where} row {rown} ({name!r}) column {openpyxl.utils.get_column_letter(c + 1)}"
                out.setdefault(month, {})[measure] = _number(r[c], cell_where, dollars=measure == "benefits_usd")
        return out

    i = head + 2
    while i < len(rows) and not (isinstance(rows[i][0], str) and rows[i][0].strip() == "Total"):
        r = rows[i]
        name = r[0].strip() if isinstance(r[0], str) else None
        if name is None or name.casefold() not in by_fold:
            raise ParseError(f"{where} row {i + 1}: not a Tennessee county: {r[0]!r}")
        county = by_fold[name.casefold()]
        unit = f"tn:{county.county_fips}"
        if unit in values:
            raise ParseError(f"{where} row {i + 1}: {name!r} appears twice")
        values[unit], names[unit], fips[unit] = read(r, i + 1, name), r[0].strip(), county.county_fips
        i += 1
    if i == len(rows):
        raise ParseError(f"{where}: no Total row")
    if len(values) != N_COUNTIES or set(by_fold) != {names[u].casefold() for u in values}:
        raise ParseError(f"{where}: {len(values)} counties, expected the {N_COUNTIES} on the Census list")
    total = read(rows[i], i + 1, "Total")

    # Below Total: a blank row, the headers again, TOTAL, nothing else.
    tail = rows[i + 1 :]
    while tail and not any(c is not None for c in tail[0]):
        tail = tail[1:]
    if len(tail) != 3:
        raise ParseError(f"{where}: expected repeated headers and TOTAL below Total, found {len(tail)} rows")
    if labels(tail[0], "repeated header") != months or list(tail[1][1:]) != MEASURE_HEADERS * 3:
        raise ParseError(f"{where}: repeated header differs from the first")
    if tail[2][0] != "TOTAL":
        raise ParseError(f"{where}: last row is {tail[2][0]!r}, expected 'TOTAL'")
    if read(tail[2], len(rows), "TOTAL") != total:
        raise ParseError(f"{where}: Total and TOTAL rows disagree")

    for month in months:
        for measure in MEASURES:
            s = sum(values[u][month][measure] for u in values)
            if abs(s - total[month][measure]) >= (1 if measure == "benefits_usd" else 0.5):
                raise ParseError(f"{where}: {month} {measure}: counties sum to {s}, Total row says {total[month][measure]}")
    values[STATE_UNIT_ID], names[STATE_UNIT_ID], fips[STATE_UNIT_ID] = total, "Total", None
    return Report(report_month, values, names, fips, vintage, raw_sha256)


@dataclass
class Revisions:
    """Differences between older copies of a month and the copy kept (the newest report's)."""

    # (month, older report, measure) -> list of (unit, old value, kept value)
    cells: dict[tuple[str, str, str], list[tuple[str, Decimal, Decimal]]] = field(default_factory=lambda: defaultdict(list))
    compared: dict[tuple[str, str], int] = field(default_factory=dict)  # (month, older report) -> units compared

    def summary(self) -> str:
        pairs = sorted(self.compared)
        revised_pairs = {(m, r) for (m, r, _), v in self.cells.items() if v}
        lines = [f"{len(pairs)} older copies of a month compared with the kept one; {len(revised_pairs)} differ in at least one cell"]
        for measure in MEASURES:
            diffs = [(m, r, u, a, b) for (m, r, meas), v in self.cells.items() if meas == measure for u, a, b in v]
            counties = [d for d in diffs if d[2] != STATE_UNIT_ID]
            state = [d for d in diffs if d[2] == STATE_UNIT_ID]
            worst = max((abs(b - a) / a for *_, a, b in counties if a), default=Decimal(0))
            lines.append(
                f"  {measure}: {len(counties)} county cells and {len(state)} statewide cells differ; "
                f"largest county change {float(worst):.2%}"
            )
        return "\n".join(lines)


def parse_reports(
    reports: list[tuple[str, bytes, str, str]],
    *,
    county_codes_path: Path | None = None,
    first_month: str = FIRST_MONTH,
) -> tuple[list[StateRow], Revisions]:
    """reports: (report month, workbook bytes, vintage, sha256) for each file.

    Each month from first_month on comes from the newest report holding it."""
    parsed = sorted(
        (parse_report(d, report_month=m, vintage=v, raw_sha256=h, county_codes_path=county_codes_path) for m, d, v, h in reports),
        key=lambda r: r.report_month,
    )
    holders: dict[str, list[Report]] = defaultdict(list)
    for rep in parsed:
        for month in next(iter(rep.values.values())):
            if month >= first_month:
                holders[month].append(rep)
    rev = Revisions()
    rows: list[StateRow] = []
    for month in sorted(holders):
        kept = holders[month][-1]
        for older in holders[month][:-1]:
            if older.names != kept.names:
                raise ParseError(f"{month}: reports {older.report_month} and {kept.report_month} list different units")
            rev.compared[(month, older.report_month)] = len(kept.values)
            for unit, by_month in kept.values.items():
                for measure in MEASURES:
                    a, b = _whole_if(older.values[unit][month][measure], measure), _whole_if(by_month[month][measure], measure)
                    if a != b:
                        rev.cells[(month, older.report_month, measure)].append((unit, a, b))
        for unit, by_month in kept.values.items():
            for measure in MEASURES:
                value = _whole(by_month[month][measure])
                rows.append(
                    StateRow(
                        state_fips=STATE_FIPS,
                        county_fips=kept.fips[unit],
                        source_unit_id=unit,
                        source_unit_name=kept.names[unit],
                        month=month,
                        measure=measure,
                        value=value,
                        flags=_flags(unit, kept.fips[unit], month, measure, value),
                        source_id=SOURCE_ID,
                        vintage=kept.vintage,
                        raw_sha256=kept.raw_sha256,
                    )
                )
    return rows, rev


def _whole_if(d: Decimal, measure: str) -> Decimal:
    return Decimal(_whole(d)) if measure == "benefits_usd" else d
