"""Parse the county summary of Maine OFI's monthly "Geographic Distribution Of Programs and Benefits" (RE-PM001).

Each report is one month, 20 to 31 landscape pages. One page is the county
summary; the rest are town tables, which are not read. The summary has 17 rows,
the 16 counties and County Unknown, then a total row. Three of its columns
become measures, called FS (food supplement, Maine's name for SNAP) through
April 2026 and SNAP since:

    FS Cases / SNAP Cases                  households
    FS Individuals / SNAP Individuals      persons
    Total FS Issuance / Total SNAP Issuance   benefits_usd

Counties are units `me:<fips>`. County Unknown, which names no county, is
`me:unknown` with county_fips None. The total row is `me:state` with
county_fips None and the flag `state_total`. The other columns (TANF, PAS,
RCA, ASPIRE and the unduplicated counts across all programs) are not carried.

The summary is the report's first page or its last (`LAYOUTS`):

- Last page, January 2023 to January 2024 and December 2024. The column header
  wraps over three lines, the total row is "Final Totals" and nothing repeats
  it. The FS Cases column is too narrow for a six-digit total, so its last
  digit prints alone on the next line ("106,36" over "7" is 106,367).
- First page, every other month. The header is one line, and under the total
  row a second table of one row, State / Maine, prints the same figures
  again. February and March 2024 head the first column "County" and call the
  total row "Grand Total"; March 2024's State header has two of its columns
  exchanged, neither of them read here. From May 2026 the two RCA columns are
  gone and FS is SNAP.

A line is cut into cells where two characters are more than CELL_GAP points
apart, and the spaces inside a cell are dropped, because the first-page
reports print a stray space inside some figures ("1 7,229", "$ 3 0,898,358.00"
in 2026). In the 45 reports of January 2023 to September 2026 no two
characters of one figure are more than 3 points apart and no two columns
less than 5; the one exception is the "$" of May and June 2026, set 6 to 8
points left of its figure, so a "$" alone joins the cell after it. A row must
have exactly as many cells as the header has columns, so a figure cut in two,
or two run together, stops the parse.

Dollars print with cents, as "$3,221,234.00", or from July 2026 as a bare
whole number ("3184332"). Cents are summed as printed and the row's value is
rounded half up to whole dollars, with `cents_rounded` where they were not
zero (every county in August 2023, and most in September and October).

Every line of the page must be one this module knows, every county must be
there once, and the 17 rows must sum to the total row, and to the Maine row
where there is one, on all three measures to the cent. Anything else raises.

The month is the caller's (`expected_month`), from the row of the agency's
index page that links the file (`fetch/me.py`), because the reports of April
2024 to May 2026, December 2024 apart, print none. Where the page prints a
month it must be that one; where it does not, the date in "Report run on:"
must fall in the month after.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "me"
STATE_FIPS = "23"
N_COUNTIES = 16
UNKNOWN_ROW_NAME = "County Unknown"
UNKNOWN_UNIT_ID = "me:unknown"
STATE_UNIT_ID = "me:state"
STATE_ROW_NAME = "Maine"
MEASURES = ("households", "persons", "benefits_usd")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

CELL_GAP = 4.0  # points
LINE_GAP = 3.0

TITLE = "GeographicDistributionOfProgramsandBenefits"  # fixed lines are compared with their spaces removed
_FS = "PASCasesTANFCasesChildrenOnTANFTotalTANF&PasBenefitsFSCasesFSIndividualsTotalFSIssuance"
_RCA_FS = "RCACasesTotalRCABenefits" + _FS
_SNAP = _FS.replace("FS", "SNAP")
_END = "ASPIREParticipantsAllUndupIndividualsUndupCases"
_END_MARCH_2024 = "AllUndupIndividualsASPIREParticipantsUndupCases"


@dataclass(frozen=True)
class Layout:
    header: tuple[str, ...]  # the header's lines
    columns: int  # the row's name included
    first: int  # the households cell; persons and dollars follow it
    total: str  # the total row's name
    state_header: tuple[str, ...]  # any of these heads the Maine row; empty where the page has none
    page: str  # "first" or "last"


LAYOUTS = (
    Layout(("COUNTYNAMERCATotalRCAPASTANFChildrenTotalTANF&FSFSTotalFSASPIREAllUndupUndup",
            "CasesBenefitsCasesCasesOnPasBenefitsCasesIndividualsIssuanceParticipantsIndividualsCases",
            "TANF"), 13, 7, "Final Totals", (), "last"),
    Layout(("CountyName" + _RCA_FS + _END,), 13, 7, "Final Totals", ("State" + _RCA_FS + _END,), "first"),
    Layout(("County" + _RCA_FS + _END,), 13, 7, "Grand Total", ("State" + _RCA_FS + _END, "State" + _RCA_FS + _END_MARCH_2024), "first"),
    Layout(("CountyName" + _SNAP + _END,), 11, 5, "Final Totals", ("State" + _SNAP + _END,), "first"),
)

_MONTH_LINE = re.compile(r"^(" + "|".join(MONTHS) + r")(\d{4})$")
_RUN_LINE = re.compile(r"^Reportrunon:([A-Z][a-z]{2})(\d{2}),(\d{4})(?:Page\d+of\d+)?ReportID:RE-PM001$")
_FIGURE = re.compile(r"^\$?\d[\d,]*(?:\.\d\d)?$")
_CENTS = re.compile(r"\.(\d\d)$")


@dataclass(frozen=True)
class Cell:
    text: str  # its spaces removed
    x0: float
    x1: float


Line = tuple[Cell, ...]


def _bare(line: Line) -> str:
    return "".join(c.text for c in line).replace(" ", "")


def _cells(chars: list[dict]) -> Line:
    """One line's cells. A row's name keeps its space ("Final Totals"); a figure keeps none."""
    chars = sorted(chars, key=lambda c: c["x0"])
    groups: list[list[dict]] = []
    for c in chars:
        if groups and (c["x0"] - groups[-1][-1]["x1"] <= CELL_GAP or [g["text"] for g in groups[-1]] == ["$"]):
            groups[-1].append(c)
        else:
            groups.append([c])
    out = []
    for g in groups:
        text = "".join((" " if k and c["x0"] - g[k - 1]["x1"] > 1 else "") + c["text"] for k, c in enumerate(g))
        out.append(Cell(text if text[0].isalpha() else text.replace(" ", ""), g[0]["x0"], g[-1]["x1"]))
    return tuple(out)


def page_lines(page) -> list[Line]:
    """The page's printed characters as lines, top to bottom, each cut into cells."""
    chars = sorted((c for c in page.chars if c["text"].strip()), key=lambda c: c["bottom"])
    lines: list[list[dict]] = []
    for c in chars:
        if lines and c["bottom"] - lines[-1][0]["bottom"] < LINE_GAP:
            lines[-1].append(c)
        else:
            lines.append([c])
    return [_cells(line) for line in lines]


def _is_summary(lines: list[Line], names: set[str]) -> bool:
    return names <= {line[0].text for line in lines}


def read_summary(data: bytes, county_codes_path: Path | None = None) -> tuple[str, list[Line]]:
    """("first" or "last", the lines of the county summary page), whichever of the report's first and last pages it is."""
    names = set(_counties(county_codes_path))
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for where, page in (("first", pdf.pages[0]), ("last", pdf.pages[-1])):
            lines = page_lines(page)
            if _is_summary(lines, names):
                return where, lines
    raise ParseError(f"neither the first page nor the last of {len(pdf.pages)} has a row for each of Maine's {N_COUNTIES} counties")


def _counties(county_codes_path: Path | None) -> dict[str, str]:
    """County name -> five-digit FIPS."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise ParseError(f"the Census file lists {len(census)} Maine counties, expected {N_COUNTIES}")
    return {name: c.county_fips for name, c in census.items()}


def _layout(lines: list[Line], start: int, where: str, page: str) -> Layout:
    for layout in LAYOUTS:
        got = tuple(_bare(line) for line in lines[start:start + len(layout.header)])
        if got == layout.header and layout.page == page:
            return layout
    raise ParseError(f"{where}: not a county summary header on the {page} page: {_bare(lines[start]) if start < len(lines) else None!r}")


def _values(line: Line, layout: Layout, where: str, wrapped: Cell | None = None) -> tuple[int, int, int]:
    """(households, persons, benefits in cents) of a row."""
    name = line[0].text
    if len(line) != layout.columns:
        raise ParseError(f"{where}: {name!r} has {len(line)} cells {[c.text for c in line]}, expected {layout.columns}")
    for c in line[1:]:
        if not _FIGURE.match(c.text):
            raise ParseError(f"{where}: {name!r}: not a figure: {c.text!r}")
    cases, people, dollars = line[layout.first:layout.first + 3]
    text = cases.text
    if wrapped is not None:
        if not (cases.x0 <= wrapped.x0 and wrapped.x1 <= cases.x1 + 1):
            raise ParseError(f"{where}: the digit {wrapped.text!r} printed alone under {name!r} is not under its cases")
        text += wrapped.text
    counts = []
    for t in (text, people.text):
        n = printed_int(t)
        if n is None:
            raise ParseError(f"{where}: {name!r}: not a count: {t!r}")
        counts.append(n)
    cents = _CENTS.search(dollars.text)
    whole = printed_int(_CENTS.sub("", dollars.text), dollars=True)
    if whole is None:
        raise ParseError(f"{where}: {name!r}: not an amount in dollars: {dollars.text!r}")
    return counts[0], counts[1], whole * 100 + (int(cents.group(1)) if cents else 0)


def _dollars(cents: int) -> int:
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + 1:04d}-01" if m == 12 else f"{y:04d}-{m + 1:02d}"


def parse_lines(
    page: str,
    lines: list[Line],
    *,
    expected_month: str,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
) -> list[StateRow]:
    """Rows from what read_summary returns."""
    where = f"{expected_month} county summary"
    if not lines or _bare(lines[0]) != TITLE:
        raise ParseError(f"{where}: first line is {_bare(lines[0]) if lines else None!r}, expected {TITLE!r}")
    printed_month: str | None = None
    run_month: str | None = None

    def dated(line: Line) -> bool:
        """Take the line's month or run date if it prints one."""
        nonlocal printed_month, run_month
        bare = _bare(line)
        if m := _MONTH_LINE.match(bare):
            if printed_month is not None:
                raise ParseError(f"{where}: two month lines")
            printed_month = f"{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}"
            return True
        if m := _RUN_LINE.match(bare):
            short = [name[:3] for name in MONTHS]
            if run_month is not None or m.group(1) not in short:
                raise ParseError(f"{where}: a second or unreadable run date: {bare!r}")
            run_month = f"{m.group(3)}-{short.index(m.group(1)) + 1:02d}"
            return True
        return False

    i = 1
    while i < len(lines) and dated(lines[i]):
        i += 1
    layout = _layout(lines, i, where, page)
    i += len(layout.header)

    counties = _counties(county_codes_path)
    units = {name: (f"{SOURCE_ID}:{fips}", fips) for name, fips in counties.items()} | {UNKNOWN_ROW_NAME: (UNKNOWN_UNIT_ID, None)}
    printed: dict[str, tuple[int, int, int]] = {}
    while i < len(lines) and lines[i][0].text != layout.total:
        name = lines[i][0].text
        if name not in units:
            raise ParseError(f"{where}: {name!r} is not a Maine county, {UNKNOWN_ROW_NAME!r} or {layout.total!r}")
        if name in printed:
            raise ParseError(f"{where}: {name!r} appears twice")
        printed[name] = _values(lines[i], layout, where)
        i += 1
    if missing := sorted(set(units) - set(printed)):
        raise ParseError(f"{where}: no row for {missing}")
    if i == len(lines):
        raise ParseError(f"{where}: no {layout.total!r} row")
    total_line = lines[i]
    i += 1
    wrapped = None
    if i < len(lines) and re.fullmatch(r"\d", _bare(lines[i])):
        wrapped = lines[i][0]
        i += 1
    total = _values(total_line, layout, where, wrapped)

    if layout.state_header:
        if i + 1 >= len(lines) or _bare(lines[i]) not in layout.state_header or lines[i + 1][0].text != STATE_ROW_NAME:
            raise ParseError(f"{where}: {layout.total!r} is not followed by the State header and the {STATE_ROW_NAME} row")
        again = _values(lines[i + 1], layout, where)
        if again != total:
            raise ParseError(f"{where}: the {STATE_ROW_NAME} row {again} is not {layout.total!r} {total} (cases, individuals, cents)")
        i += 2
    for line in lines[i:]:
        if not dated(line):
            raise ParseError(f"{where}: not a line of the county summary: {_bare(line)!r}")

    if printed_month is not None and printed_month != expected_month:
        raise ParseError(f"{where}: the page is for {printed_month}, and the index links it as {expected_month}")
    if run_month is None:
        raise ParseError(f"{where}: no 'Report run on:' date")
    if printed_month is None and run_month != _next_month(expected_month):
        raise ParseError(f"{where}: the page prints no month and was run in {run_month}, not in the month after {expected_month}")

    for k, measure in enumerate(MEASURES):
        s = sum(v[k] for v in printed.values())
        if s != total[k]:
            unit = " (cents)" if measure == "benefits_usd" else ""
            raise ParseError(f"{where}: the rows sum to {s} {measure}{unit}, {layout.total!r} prints {total[k]}")

    rows: list[StateRow] = []
    for name, values in [*printed.items(), (STATE_ROW_NAME, total)]:
        unit_id, fips = units.get(name, (STATE_UNIT_ID, None))
        base = ("state_total",) if unit_id == STATE_UNIT_ID else ()
        for measure, v in zip(MEASURES, values):
            flags = base
            if measure == "benefits_usd":
                if v % 100:
                    flags = (*base, "cents_rounded")
                v = _dollars(v)
            rows.append(StateRow(
                state_fips=STATE_FIPS,
                county_fips=fips,
                source_unit_id=unit_id,
                source_unit_name=name,
                month=expected_month,
                measure=measure,
                value=v,
                flags=flags,
                source_id=SOURCE_ID,
                vintage=vintage,
                raw_sha256=raw_sha256,
            ))
    return rows


def parse_pdf(data: bytes, *, expected_month: str, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    page, lines = read_summary(data, county_codes_path)
    return parse_lines(page, lines, expected_month=expected_month, vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path)
