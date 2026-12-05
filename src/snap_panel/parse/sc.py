"""Parse a South Carolina DSS monthly SNAP participation PDF ("Tab 13").

One page, one table: a "State Total" row then the 46 counties alphabetically,
each with six columns. The first three are the benefit month's households,
persons and benefits; the last three are fiscal-year-to-date (SC's fiscal year
starts in July) monthly-average households, monthly-average persons and total
benefits. They become six measures:

    households, persons, benefits_usd                         the benefit month
    households_fytd_avg, persons_fytd_avg, benefits_usd_fytd  fiscal year to date

The FYTD columns are the state's own arithmetic and are wrong in some issues
(August 2025's averages are near double the monthly figures; December
2025's divide six months' sums by five, a quarter above the monthly figures),
so they are carried as published and never reconciled.

The state-total row is emitted as unit "sc:state" with county_fips None and
the flag `state_total`. Its benefit-month measures get `component_mismatch`
when they differ from the sum of the counties.

Values are placed in columns by their right edge against the header row,
because the numbers are right-aligned under centered headings. A column with
no value is null and flagged `suppressed`; a cell that is not a plain
comma-grouped integer (with `$` for benefits) raises.

The benefit month comes from the title line ("JULY 2026"), checked against the
fiscal-year line ("Fiscal Year (July 2026 to Date)") and, when given, against
the month the index page labeled the file with. The "Run Date" in the footer
is not used: it is wrong in several issues (January 2026 says 1/31/2025, March
2026 says 2/321/2026).
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "sc"
STATE_FIPS = "45"
STATE_UNIT_ID = "sc:state"
STATE_ROW_NAME = "State Total"

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]

HEADER_LINES = ["SNAP PARTICIPATION", None, None, "Current Month Monthly Average", "Total"]
COLUMN_HEADER = ["State/County", "Households", "Persons", "Benefits", "Households", "Persons", "Benefits"]
FOOTER_PREFIX = "Source: Report FR388"
CREDIT_PREFIX = "Created by"

# column index (after State/County) -> measure
MEASURES = ["households", "persons", "benefits_usd", "households_fytd_avg", "persons_fytd_avg", "benefits_usd_fytd"]
MONTH_MEASURES = MEASURES[:3]
DOLLAR_COLUMNS = {2, 5}

_TITLE = re.compile(r"^([A-Z]+) (\d{4})$")
_FISCAL = re.compile(r"^Fiscal Year \(July (\d{4}) to Date\)$")
_COUNT = re.compile(r"^\d{1,3}(,\d{3})*$")
_DOLLARS = re.compile(r"^\$\d{1,3}(,\d{3})*$")


def _lines(page) -> list[list[dict]]:
    """Words grouped into lines by their top edge, each line sorted left to right."""
    words = sorted(page.extract_words(), key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _text(line: list[dict]) -> str:
    return " ".join(w["text"] for w in line)


def benefit_month(title: str, fiscal: str) -> str:
    m = _TITLE.match(title)
    if not m or m.group(1) not in MONTHS:
        raise ParseError(f"title line is not '<MONTH> <YEAR>': {title!r}")
    month_num, year = MONTHS.index(m.group(1)) + 1, int(m.group(2))
    f = _FISCAL.match(fiscal)
    if not f:
        raise ParseError(f"fiscal-year line changed: {fiscal!r}")
    fy_start = year if month_num >= 7 else year - 1
    if int(f.group(1)) != fy_start:
        raise ParseError(f"title {title!r} is not in fiscal year starting July {f.group(1)}")
    return f"{year:04d}-{month_num:02d}"


def _cell(text: str, col: int, where: str) -> int:
    pat = _DOLLARS if col in DOLLAR_COLUMNS else _COUNT
    if not pat.match(text):
        raise ParseError(f"{where}: not a {'dollar amount' if col in DOLLAR_COLUMNS else 'count'}: {text!r}")
    return int(text.lstrip("$").replace(",", ""))


def parse_pdf(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
) -> list[StateRow]:
    """expected_month: YYYY-MM the file was labeled with on the index page; a mismatch raises."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if not pdf.pages:
            raise ParseError("PDF has no pages")
        lines = _lines(pdf.pages[0])
        # The November 2025 issue has a second page listing the unit names with no figures.
        for page in pdf.pages[1:]:
            if any(ch.isdigit() for ch in (page.extract_text() or "")):
                raise ParseError(f"page {page.page_number} has figures; only one-page reports are understood")

    texts = [_text(line) for line in lines]
    if len(texts) < 6:
        raise ParseError(f"page 1 has {len(texts)} lines; header missing")
    for i, want in enumerate(HEADER_LINES):
        if want is not None and texts[i] != want:
            raise ParseError(f"header line {i + 1} changed: {texts[i]!r}, expected {want!r}")
    month = benefit_month(texts[1], texts[2])
    if expected_month is not None and month != expected_month:
        raise ParseError(f"PDF is for {month} but was labeled {expected_month}")
    header = lines[5]
    if [w["text"] for w in header] != COLUMN_HEADER:
        raise ParseError(f"column header changed: {texts[5]!r}")

    # A value belongs to the column whose header right edge is nearest, bounded by midpoints.
    rights = [w["x1"] for w in header[1:]]
    bounds = [(a + b) / 2 for a, b in zip(rights, rights[1:])]
    name_limit = header[1]["x0"]

    counties = counties_for_state(STATE_FIPS, county_codes_path)
    parsed: dict[str, tuple[str | None, list[int | None]]] = {}  # unit id -> (county_fips, values)
    names: dict[str, str] = {}
    body = lines[6:]
    end = next((i for i, t in enumerate(texts[6:]) if t.startswith(FOOTER_PREFIX)), None)
    if end is None:
        raise ParseError(f"footer {FOOTER_PREFIX!r} not found")
    for t in texts[6 + end + 1 :]:
        if not t.startswith(CREDIT_PREFIX):
            raise ParseError(f"unexpected line after the footer: {t!r}")

    for line in body[:end]:
        name = " ".join(w["text"] for w in line if w["x1"] <= name_limit)
        where = f"{month} row {name!r}"
        values: list[int | None] = [None] * len(MEASURES)
        for w in line:
            if w["x1"] <= name_limit:
                continue
            col = sum(w["x1"] > b for b in bounds)
            if values[col] is not None:
                raise ParseError(f"{where}: two values in column {COLUMN_HEADER[col + 1]}")
            values[col] = _cell(w["text"], col, where)
        if name == STATE_ROW_NAME:
            unit, fips = STATE_UNIT_ID, None
        elif name in counties:
            fips = counties[name].county_fips
            unit = f"sc:{fips}"
        else:
            raise ParseError(f"{where}: not a South Carolina county")
        if unit in parsed:
            raise ParseError(f"{where}: appears twice")
        parsed[unit] = (fips, values)
        names[unit] = name

    if STATE_UNIT_ID not in parsed:
        raise ParseError(f"{month}: no {STATE_ROW_NAME!r} row")
    missing = sorted(set(counties) - set(names.values()))
    if missing:
        raise ParseError(f"{month}: counties missing: {missing}")

    county_sums = [
        sum(v[i] for u, (_, v) in parsed.items() if u != STATE_UNIT_ID and v[i] is not None) for i in range(len(MEASURES))
    ]
    rows: list[StateRow] = []
    for unit, (fips, values) in parsed.items():
        for i, measure in enumerate(MEASURES):
            v = values[i]
            flags: list[str] = []
            if unit == STATE_UNIT_ID:
                flags.append("state_total")
            if v is None:
                flags.append("suppressed")
            elif unit == STATE_UNIT_ID and measure in MONTH_MEASURES and v != county_sums[i]:
                flags.append("component_mismatch")
            rows.append(
                StateRow(
                    state_fips=STATE_FIPS,
                    county_fips=fips,
                    source_unit_id=unit,
                    source_unit_name=names[unit],
                    month=month,
                    measure=measure,
                    value=v,
                    flags=tuple(flags),
                    source_id=SOURCE_ID,
                    vintage=vintage,
                    raw_sha256=raw_sha256,
                )
            )
    return rows
