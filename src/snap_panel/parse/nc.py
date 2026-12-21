"""Parse North Carolina DSS FNS statistics (docs/sources/nc.md).

Three publications, one source id:

Caseload. "FNS Cases and Participants" is one workbook with a sheet per
month named YYYYMM and a Summary sheet of statewide totals. Every month
sheet from FIRST_MONTH has the header REPORTMONTH | COUNTYNAME | CASES |
PARTICIPANTS, 100 county rows and a total row of SUM formulas. Cases are
households and participants persons; no county benefit figures exist. The
sheet name is the month: the Summary totals equal the sheet sums, while the
REPORTMONTH column names the previous month in a few rows whose values are
not the previous month's. A REPORTMONTH one month early is flagged
`reportmonth_mismatch`; anything else raises. The Summary row becomes unit
"nc:state" with flag `state_total`, plus `component_mismatch` where it
differs from the county sum (March 2025 and April 2023 cases). Sheets before
FIRST_MONTH have stray rows and columns and are not read.

ABAWD counts. "FNS Monthly ABAWD Counts" has the caseload workbook's shape:
a Summary sheet (REPORT MONTH | ACTIVE COUNT | CLOSED COUNT) and a sheet per
month from January 2021 with the header COUNTY | ACTIVE COUNT | CLOSED COUNT,
100 county rows and a "Grand Total" row of SUM formulas. Active and closed
able-bodied adults without dependents become `abawd_active` and
`abawd_closed`, from ABAWD_FIRST_MONTH: the whole series, because the months
before July 2023, when the counts jump from near zero, are the comparison
period for the work requirement. The Summary row is unit "nc:state" as for the caseload. A
few county rows carry a number in an unheaded column to the right; those
listed in ABAWD_STRAY_CELLS are ignored and any other raises.

Weekly application timeliness. One report per week, titled "... TIMELINESS
RATE BY COUNTY FOR THE WEEK ENDING JULY 12, 2026", as a PDF, except one week
published as the xlsx it is printed from (sheet "County", and "Weekly" for
the summary). Per county, for each of three groups (Not Expedited,
Expedited, All Approved): timely count and percent, untimely count and
percent. Only approved applications are counted (the xlsx's Instructions
sheet). Each value is one MechanismRow for the seven days ending on the
printed date:

    apps_timely_<group>, apps_untimely_<group>              unit count
    apps_timely_<group>_pct, apps_untimely_<group>_pct      unit percent

with <group> one of not_expedited, expedited, all. When a group has no
approvals the report prints 0 for its percentages; those are null and
flagged `no_approvals`. A percentage that disagrees with its counts by more
than rounding raises, because it means a misread column. "All Counties" is
unit "nc:state" (`state_total`); its counts get `component_mismatch` where
they differ from the county sums, and any unit's All Approved counts get it
where they differ from the two groups' sums. The PDF's last page, and the
xlsx's Weekly sheet, restate the statewide figures; when present they must
equal the All Counties row. PDFs for the weeks ending July 6 to September
28 and October 12, 2025 have no such page.

A file whose title is not the weekly report raises. NOT_TIMELINESS lists the
files known to be linked as weekly reports but to be something else.
"""

from __future__ import annotations

import datetime as dt
import io
import re
from dataclasses import dataclass
from pathlib import Path

import openpyxl
import pdfplumber
from openpyxl.utils import get_column_letter

from snap_panel.crosswalk.nc import STATE_FIPS, CrosswalkError, build_nc_crosswalk
from snap_panel.parse.common import MechanismRow, ParseError, StateRow

SOURCE_ID = "nc"
STATE_UNIT_ID = "nc:state"
FIRST_MONTH = "2023-01"

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]

# sha256 -> what the file is. Linked from the timeliness index but not a weekly report.
NOT_TIMELINESS = {
    "7f37a0fb82409cdeeb5a0d023fdf94bf23598c1f2449e379e9125da4b4b43169":
        'the "December 1 - December 7" 2025 link serves "November 2025.pdf", the November 2025 recertification timeliness report',
}

# --- caseload -----------------------------------------------------------------

# The served name, e.g. FNS-Cases-and-Participants-Website-Data-thru-08-2026.xlsx
CASELOAD_FILE_PREFIX = "FNS-Cases-and-Participants"
CASELOAD_HEADER = ("REPORTMONTH", "COUNTYNAME", "CASES", "PARTICIPANTS")
CASELOAD_TOTAL_LABELS = ("Statewide Total", "Statewide Totals", "Total")
SUMMARY_HEADER = ("Report Month", "Cases", "Participants", "Change in Cases", "Change in Participants")
CASELOAD_MEASURES = (("CASES", "households"), ("PARTICIPANTS", "persons"))
_SHEET = re.compile(r"^(\d{4})(\d{2})$")


def _trim(row: tuple) -> tuple:
    """A worksheet row without its trailing empty cells."""
    row = list(row)
    while row and (row[-1] is None or (isinstance(row[-1], str) and not row[-1].strip())):
        row.pop()
    return tuple(row)


def _int(v, where: str) -> int | None:
    if v is None:
        return None
    if isinstance(v, bool) or not (isinstance(v, int) or (isinstance(v, float) and v.is_integer())):
        raise ParseError(f"{where}: not a count: {v!r}")
    if v < 0:
        raise ParseError(f"{where}: negative count {v!r}")
    return int(v)


def _previous(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def _summary_totals(ws, header: tuple[str, ...] = SUMMARY_HEADER) -> dict[str, tuple[int, int]]:
    """Month -> the Summary sheet's first two counts, under a header that must equal `header`."""
    rows = [_trim(r) for r in ws.iter_rows(values_only=True)]
    if not rows or rows[0] != header:
        raise ParseError(f"sheet Summary: header changed: {rows[0] if rows else None}")
    out: dict[str, tuple[int, int]] = {}
    for i, r in enumerate(rows[1:], start=2):
        if not r:
            continue
        if not isinstance(r[0], dt.datetime):
            raise ParseError(f"sheet Summary row {i}: Report Month is not a date: {r[0]!r}")
        month = f"{r[0].year}-{r[0].month:02d}"  # the day is noise (2025-10-25)
        if month in out:
            raise ParseError(f"sheet Summary: {month} listed twice")
        out[month] = (_int(r[1], f"Summary {month} {header[1]}"), _int(r[2], f"Summary {month} {header[2]}"))
    return out


def parse_caseload(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    first_month: str = FIRST_MONTH,
) -> list[StateRow]:
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    if "Summary" not in wb.sheetnames:
        raise ParseError("caseload workbook has no Summary sheet")
    summary = _summary_totals(wb["Summary"])

    def row(unit_id, fips, name, month, measure, value, flags):
        return StateRow(
            state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
            month=month, measure=measure, value=value, flags=tuple(flags),
            source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
        )

    out: list[StateRow] = []
    months: list[str] = []
    for title in wb.sheetnames:
        if title == "Summary":
            continue
        m = _SHEET.match(title)
        if not m:
            raise ParseError(f"unexpected sheet {title!r} in caseload workbook")
        month = f"{m[1]}-{m[2]}"
        if month < first_month:
            continue
        months.append(month)
        rows = [_trim(r) for r in wb[title].iter_rows(values_only=True)]
        if not rows or rows[0] != CASELOAD_HEADER:
            raise ParseError(f"sheet {title}: header changed: {rows[0] if rows else None}")
        end = next((i for i, r in enumerate(rows) if r and r[0] in CASELOAD_TOTAL_LABELS), None)
        if end is None:
            raise ParseError(f"sheet {title}: no total row ({' / '.join(CASELOAD_TOTAL_LABELS)})")
        if any(rows[end + 1:]):
            raise ParseError(f"sheet {title}: rows after the total row")
        counties = rows[1:end]
        names = [r[1] if len(r) > 1 else None for r in counties]
        try:
            xwalk = build_nc_crosswalk(names, county_codes_path)
        except CrosswalkError as e:
            raise ParseError(f"sheet {title}: {e}") from e
        sums = [0, 0]
        complete = [True, True]
        for r in counties:
            name = r[1]
            if len(r) > 4:
                raise ParseError(f"sheet {title} {name}: values beyond the PARTICIPANTS column: {r}")
            label = str(r[0]).strip()
            if label == title:
                flags: list[str] = []
            elif label == _previous(month).replace("-", ""):
                flags = ["reportmonth_mismatch"]
            else:
                raise ParseError(f"sheet {title} {name}: REPORTMONTH {r[0]!r}")
            unit_id, fips = xwalk[name]
            for k, (column, measure) in enumerate(CASELOAD_MEASURES):
                v = _int(r[2 + k] if len(r) > 2 + k else None, f"sheet {title} {name} {column}")
                if v is None:
                    complete[k] = False
                else:
                    sums[k] += v
                out.append(row(unit_id, fips, name, month, measure, v, flags + (["not_reported"] if v is None else [])))
        if month not in summary:
            raise ParseError(f"sheet {title} has no Summary row")
        for k, (_, measure) in enumerate(CASELOAD_MEASURES):
            v = summary[month][k]
            flags = ["state_total"] + (["component_mismatch"] if complete[k] and v != sums[k] else [])
            out.append(row(STATE_UNIT_ID, None, "Statewide Total", month, measure, v, flags))
    if not months:
        raise ParseError(f"caseload workbook has no month sheet from {first_month}")
    if len(set(months)) != len(months):
        raise ParseError("caseload workbook repeats a month sheet")
    return out


# --- ABAWD counts -------------------------------------------------------------

# The served name, e.g. FNS-ABAWDS-By-Month-By-County-thru-09-2026.xlsx
ABAWD_FILE_PREFIX = "FNS-ABAWDS"
ABAWD_FIRST_MONTH = "2021-01"
ABAWD_HEADER = ("COUNTY", "ACTIVE COUNT", "CLOSED COUNT")
ABAWD_SUMMARY_HEADER = ("REPORT MONTH", "ACTIVE COUNT", "CLOSED COUNT")
ABAWD_TOTAL_LABEL = "Grand Total"
ABAWD_MEASURES = (("ACTIVE COUNT", "abawd_active"), ("CLOSED COUNT", "abawd_closed"))
# (county, column, value) -> the sheets where that cell sits right of the
# counts under no header. The county sums equal the Summary without them.
ABAWD_STRAY_CELLS = {
    ("Richmond", "E", 2): {"202307", "202308", "202309", "202310", "202311", "202312", "202401", "202402", "202403", "202404"},
    ("Vance", "L", 34): {"202502", "202503"},
}


def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def parse_abawd(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    first_month: str = ABAWD_FIRST_MONTH,
) -> list[StateRow]:
    """The ABAWD workbook as StateRows: abawd_active and abawd_closed per county and month, plus nc:state."""
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    if "Summary" not in wb.sheetnames:
        raise ParseError("ABAWD workbook has no Summary sheet")
    summary = _summary_totals(wb["Summary"], ABAWD_SUMMARY_HEADER)

    def row(unit_id, fips, name, month, measure, value, flags):
        return StateRow(
            state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
            month=month, measure=measure, value=value, flags=tuple(flags),
            source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
        )

    out: list[StateRow] = []
    months: list[str] = []
    for title in wb.sheetnames:
        if title == "Summary":
            continue
        m = _SHEET.match(title)
        if not m:
            raise ParseError(f"unexpected sheet {title!r} in ABAWD workbook")
        month = f"{m[1]}-{m[2]}"
        if month < first_month:
            continue
        months.append(month)
        rows = [_trim(r) for r in wb[title].iter_rows(values_only=True)]
        if not rows or rows[0] != ABAWD_HEADER:
            raise ParseError(f"ABAWD sheet {title}: header changed: {rows[0] if rows else None}")
        end = next((i for i, r in enumerate(rows) if r and r[0] == ABAWD_TOTAL_LABEL), None)
        if end is None:
            raise ParseError(f"ABAWD sheet {title}: no {ABAWD_TOTAL_LABEL!r} row")
        if any(rows[end + 1:]):
            raise ParseError(f"ABAWD sheet {title}: rows after the total row")
        counties = rows[1:end]
        if len(counties) != 100:
            raise ParseError(f"ABAWD sheet {title}: {len(counties)} county rows, expected 100")
        names = [r[0] if r else None for r in counties]
        try:
            xwalk = build_nc_crosswalk(names, county_codes_path)
        except CrosswalkError as e:
            raise ParseError(f"ABAWD sheet {title}: {e}") from e
        sums = [0, 0]
        complete = [True, True]
        for r in counties:
            name = r[0]
            for i, v in enumerate(r[3:], start=3):
                col = get_column_letter(i + 1)
                if not _blank(v) and title not in ABAWD_STRAY_CELLS.get((name, col, v), ()):
                    raise ParseError(f"ABAWD sheet {title} {name}: {v!r} in unheaded column {col}")
            unit_id, fips = xwalk[name]
            for k, (column, measure) in enumerate(ABAWD_MEASURES):
                v = _int(r[1 + k] if len(r) > 1 + k else None, f"ABAWD sheet {title} {name} {column}")
                if v is None:
                    complete[k] = False
                else:
                    sums[k] += v
                out.append(row(unit_id, fips, name, month, measure, v, ["not_reported"] if v is None else []))
        if month not in summary:
            raise ParseError(f"ABAWD sheet {title} has no Summary row")
        for k, (_, measure) in enumerate(ABAWD_MEASURES):
            v = summary[month][k]
            flags = ["state_total"] + (["component_mismatch"] if complete[k] and v != sums[k] else [])
            out.append(row(STATE_UNIT_ID, None, ABAWD_TOTAL_LABEL, month, measure, v, flags))
    if not months:
        raise ParseError(f"ABAWD workbook has no month sheet from {first_month}")
    if len(set(months)) != len(months):
        raise ParseError("ABAWD workbook repeats a month sheet")
    unsheeted = sorted(m for m in summary if m >= first_month and m not in months)
    if unsheeted:
        raise ParseError(f"ABAWD Summary lists months with no sheet: {unsheeted}")
    return out


# --- weekly timeliness --------------------------------------------------------

TITLE_PREFIX = "NORTH CAROLINA FNS APPLICATION PROCESSING TIMELINESS RATE BY COUNTY FOR THE WEEK ENDING "
SUMMARY_TITLE_PREFIX = "NORTH CAROLINA FNS APPLICATION PROCESSING FOR THE WEEK ENDING "
HEADER = (
    "Not Expedited Expedited All Approved",
    "Timely Untimely Timely Untimely Timely Untimely",
    "Count Percent Count Percent Count Percent Count Percent Count Percent Count Percent",
)
SUMMARY_HEADER_LINES = ("Timely Untimely", "Count Percent Count Percent ALL")
SUMMARY_LABELS = ("Not Expedited", "Expedited", "ALL")
STATE_ROW = "All Counties"
GROUPS = ("not_expedited", "expedited", "all")
# Two decimals, so a printed percentage can be off its counts by half a hundredth.
PCT_TOLERANCE = 0.0051

# The month is spelled out, or cut to three letters ("DEC 13, 2026", the first such title).
_DATE = re.compile(r"^(" + "|".join(MONTHS + [m[:3] for m in MONTHS]) + r") (\d{1,2}), (\d{4})$")
_PCT_TEXT = re.compile(r"^\d{1,3}\.\d{2}$")
_COUNT_TEXT = re.compile(r"^\d+$")


def _week_end(text: str, prefix: str, where: str) -> dt.date:
    text = " ".join(text.split())
    if not text.startswith(prefix):
        raise ParseError(f"{where}: not a weekly FNS application timeliness report: {text[:90]!r}")
    m = _DATE.match(text[len(prefix):])
    if not m:
        raise ParseError(f"{where}: no week-ending date in {text!r}")
    return dt.date(int(m[3]), [name[:3] for name in MONTHS].index(m[1][:3]) + 1, int(m[2]))


@dataclass(frozen=True)
class _Pct:
    """A percentage as printed. `zero_mark` is the bare 0 printed for a group with no approvals."""
    value: float
    zero_mark: bool


def _pdf_count(tok: str, where: str) -> int:
    if not _COUNT_TEXT.match(tok):
        raise ParseError(f"{where}: not a count: {tok!r}")
    return int(tok)


def _pdf_pct(tok: str, where: str) -> _Pct:
    if tok == "0":
        return _Pct(0.0, True)
    if not _PCT_TEXT.match(tok):
        raise ParseError(f"{where}: not a percentage: {tok!r}")
    return _Pct(float(tok), False)


def _xlsx_pct(v, where: str) -> _Pct:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ParseError(f"{where}: not a percentage: {v!r}")
    # Excel stores 100 and 0 as integers; a zero is the no-approvals mark only if its group is empty.
    return _Pct(float(v), v == 0)


def _values(cells: list, where: str, pdf: bool, width: int = 12) -> list:
    """Alternating count, percentage cells -> [int, _Pct, int, _Pct, ...]."""
    if len(cells) != width:
        raise ParseError(f"{where}: expected {width} values, got {len(cells)}: {cells}")
    out = []
    for i, c in enumerate(cells):
        if i % 2 == 0:
            out.append(_pdf_count(c, where) if pdf else _int(c, where))
            if out[-1] is None:
                raise ParseError(f"{where}: empty count cell")
        else:
            out.append(_pdf_pct(c, where) if pdf else _xlsx_pct(c, where))
    return out


@dataclass(frozen=True)
class _Report:
    end: dt.date
    counties: list[tuple[str, list]]  # printed name -> 12 values
    state: list
    summary: dict[str, list] | None  # label -> [timely, pct, untimely, pct, all]


def pdf_lines(data: bytes) -> list[list[str]]:
    """Each page's text lines, whitespace collapsed, blank lines dropped."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return [[" ".join(line.split()) for line in (p.extract_text() or "").splitlines() if line.strip()] for p in pdf.pages]


def _pdf_report(pages: list[list[str]]) -> _Report:
    if not pages or not pages[0]:
        raise ParseError("empty report")
    end = _week_end(pages[0][0], TITLE_PREFIX, "page 1")
    title = pages[0][0]
    counties: list[tuple[str, list]] = []
    state = None
    summary = None
    for i, lines in enumerate(pages, start=1):
        if not lines:
            raise ParseError(f"page {i}: empty")
        if summary is not None:
            raise ParseError(f"page {i}: follows the statewide summary page")
        if lines[0].startswith(TITLE_PREFIX):
            if lines[0] != title:
                raise ParseError(f"page {i}: title {lines[0]!r} differs from page 1")
            if tuple(lines[1:4]) != HEADER:
                raise ParseError(f"page {i}: column header changed: {lines[1:4]}")
            for line in lines[4:]:
                if state is not None:
                    raise ParseError(f"page {i}: row after {STATE_ROW!r}: {line!r}")
                # A short row fails the width check; a long one leaves a name the crosswalk refuses.
                toks = line.split()
                name = " ".join(toks[:-12])
                values = _values(toks[-12:], f"page {i} {name or line!r}", pdf=True)
                if name == STATE_ROW:
                    state = values
                else:
                    counties.append((name, values))
        else:
            k = next((j for j, line in enumerate(lines) if line == SUMMARY_HEADER_LINES[0]), None)
            if k is None:
                raise ParseError(f"page {i}: neither a county page nor the statewide summary: {lines[0]!r}")
            if _week_end(" ".join(lines[:k]), SUMMARY_TITLE_PREFIX, f"page {i}") != end:
                raise ParseError(f"page {i}: summary week differs from the title's {end}")
            if tuple(lines[k:k + 2]) != SUMMARY_HEADER_LINES:
                raise ParseError(f"page {i}: summary header changed: {lines[k:k + 2]}")
            body = lines[k + 2:]
            summary = {}
            for label, line in zip(SUMMARY_LABELS, body):
                if not line.startswith(label + " "):
                    raise ParseError(f"page {i}: expected summary row {label!r}, got {line!r}")
                toks = line[len(label):].split()
                summary[label] = _values(toks, f"page {i} summary {label}", pdf=True, width=5)
            if len(body) != len(SUMMARY_LABELS):
                raise ParseError(f"page {i}: summary has {len(body)} rows, expected {len(SUMMARY_LABELS)}")
    if state is None:
        raise ParseError(f"no {STATE_ROW!r} row")
    return _Report(end, counties, state, summary)


def _xlsx_report(data: bytes) -> _Report:
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    if "County" not in wb.sheetnames:
        raise ParseError(f"timeliness workbook has no County sheet: {wb.sheetnames}")
    rows = [r for r in (_trim(r) for r in wb["County"].iter_rows(values_only=True)) if r]
    if not rows or not isinstance(rows[0][0], str):
        raise ParseError("sheet County: no title")
    end = _week_end(rows[0][0], TITLE_PREFIX, "sheet County")
    header = tuple(" ".join(str(c) for c in r if c is not None) for r in rows[1:4])
    if header != HEADER:
        raise ParseError(f"sheet County: column header changed: {header}")
    counties: list[tuple[str, list]] = []
    state = None
    for r in rows[4:]:
        if state is not None:
            raise ParseError(f"sheet County: row after {STATE_ROW!r}: {r}")
        name = r[0]
        if not isinstance(name, str):
            raise ParseError(f"sheet County: row with no county name: {r}")
        values = _values(list(r[1:]), f"sheet County {name}", pdf=False)
        if name == STATE_ROW:
            state = values
        else:
            counties.append((name, values))
    if state is None:
        raise ParseError(f"sheet County: no {STATE_ROW!r} row")

    summary = None
    if "Weekly" in wb.sheetnames:
        rows = [r for r in (_trim(r) for r in wb["Weekly"].iter_rows(values_only=True)) if r]
        if not rows or _week_end(str(rows[0][0]), SUMMARY_TITLE_PREFIX, "sheet Weekly") != end:
            raise ParseError(f"sheet Weekly: summary week differs from the title's {end}")
        block = rows[1:6]
        if rows[6:]:
            raise ParseError(f"sheet Weekly: rows after the summary: {rows[6:]}")
        if tuple(" ".join(str(c) for c in r if c is not None) for r in block[:2]) != SUMMARY_HEADER_LINES:
            raise ParseError(f"sheet Weekly: summary header changed: {block[:2]}")
        summary = {}
        for label, r in zip(SUMMARY_LABELS, block[2:]):
            if r[0] != label:
                raise ParseError(f"sheet Weekly: expected summary row {label!r}, got {r}")
            summary[label] = _values(list(r[1:]), f"sheet Weekly {label}", pdf=False, width=5)
        if len(block) != 5:
            raise ParseError(f"sheet Weekly: summary has {len(block) - 2} rows, expected {len(SUMMARY_LABELS)}")
    return _Report(end, counties, state, summary)


def _group_rows(values: list, where: str) -> list[tuple[str, float | None, str, tuple[str, ...]]]:
    """(measure, value, unit, flags) for the twelve cells of one unit."""
    out = []
    for g, group in enumerate(GROUPS):
        timely, timely_pct, untimely, untimely_pct = values[4 * g: 4 * g + 4]
        total = timely + untimely
        for kind, count, pct in (("timely", timely, timely_pct), ("untimely", untimely, untimely_pct)):
            measure = f"apps_{kind}_{group}"
            out.append((measure, float(count), "count", ()))
            if total == 0:
                if not pct.zero_mark:
                    raise ParseError(f"{where} {measure}_pct: {pct.value} printed for a group with no approvals")
                out.append((measure + "_pct", None, "percent", ("no_approvals",)))
                continue
            if pct.zero_mark and count != 0:
                raise ParseError(f"{where} {measure}_pct: printed 0 for {count} of {total}")
            if abs(100 * count / total - pct.value) > PCT_TOLERANCE:
                raise ParseError(f"{where} {measure}_pct: {pct.value} does not match {count} of {total}")
            out.append((measure + "_pct", pct.value, "percent", ()))
    return out


def parse_timeliness(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_end: dt.date | None = None,
) -> list[MechanismRow]:
    """One weekly report, PDF or xlsx, as MechanismRows."""
    if data[:4] == b"%PDF":
        report = _pdf_report(pdf_lines(data))
    elif data[:2] == b"PK":
        report = _xlsx_report(data)
    else:
        raise ParseError(f"neither a PDF nor an xlsx: {data[:8]!r}")
    return _timeliness_rows(report, vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path, expected_end=expected_end)


def parse_timeliness_lines(pages: list[list[str]], **kw) -> list[MechanismRow]:
    """A PDF report from its `pdf_lines`; `parse_timeliness` is the entry point."""
    return _timeliness_rows(_pdf_report(pages), **kw)


def _timeliness_rows(
    report: _Report,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_end: dt.date | None = None,
) -> list[MechanismRow]:
    if expected_end is not None and report.end != expected_end:
        raise ParseError(f"report is for the week ending {report.end} but was labeled {expected_end}")
    try:
        xwalk = build_nc_crosswalk([n for n, _ in report.counties], county_codes_path)
    except CrosswalkError as e:
        raise ParseError(f"week ending {report.end}: {e}") from e

    state = report.state
    if report.summary is not None:
        for g, label in enumerate(SUMMARY_LABELS):
            s = report.summary[label]
            expect = state[4 * g: 4 * g + 4]
            if [s[0], s[1].value, s[2], s[3].value, s[4]] != [expect[0], expect[1].value, expect[2], expect[3].value, expect[0] + expect[2]]:
                raise ParseError(f"week ending {report.end}: summary {label} {s} differs from {STATE_ROW}")

    start = report.end - dt.timedelta(days=6)
    count_sums = {}
    for idx in range(0, 12, 2):
        count_sums[idx] = sum(v[idx] for _, v in report.counties)

    def mrow(unit_id, fips, name, measure, value, unit, flags):
        return MechanismRow(
            state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
            period_type="week", period_start=start, period_end=report.end, measure=measure,
            value=value, unit=unit, flags=tuple(flags), source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
        )

    out: list[MechanismRow] = []
    units = [(xwalk[n][0], xwalk[n][1], n, v) for n, v in report.counties] + [(STATE_UNIT_ID, None, STATE_ROW, state)]
    for unit_id, fips, name, values in units:
        is_state = unit_id == STATE_UNIT_ID
        # _group_rows yields one row per cell, in cell order, so `cell` indexes `values`.
        for cell, (measure, value, unit, flags) in enumerate(_group_rows(values, f"week ending {report.end} {name}")):
            flags = (("state_total",) if is_state else ()) + flags
            if unit == "count":
                # Cells 8 to 11 are All Approved; cells 0 to 3 and 4 to 7 its two groups.
                off_groups = cell >= 8 and values[cell] != values[cell - 8] + values[cell - 4]
                off_counties = is_state and values[cell] != count_sums[cell]
                if off_groups or off_counties:
                    flags += ("component_mismatch",)
            out.append(mrow(unit_id, fips, name, measure, value, unit, flags))
    return out
