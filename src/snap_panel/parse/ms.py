"""Parse a Mississippi DHS monthly SNAP caseload PDF (report FS300A).

Two pages of mainframe text, one line per office:

    10 ADAMS COUNTY DHS 1,981 3,574 611,582.00

after a header block that repeats on each page (the "Job Name" and "Pgm Name"
lines appear on page 1 only):

    Report : FS300A SNAP CASELOAD DATA REPORT
    JULY 2026
    TOTAL FS
    COUNTY CASES INDIVIDUALS ISSUANCES

CASES are households, INDIVIDUALS persons and ISSUANCES benefits in dollars
with cents (rounded half up to whole dollars here; the cents are .00 in
every file seen). There are 82 county offices, then "SO STATE OFFICE".

SO STATE OFFICE is the statewide total. In all 21 archived months (December
2024 to August 2026) the 82 county rows sum exactly to it on all three
columns; a separate unit would add to the county sum instead. It is emitted
as unit "ms:state" with county_fips None and the flag `state_total`, and its
measures get `component_mismatch` when they differ from the county sum.

The benefit month is the title line ("JULY 2026"), identical on both pages and,
when given, checked against the month the fetch labeled the file with. The
"Run Date" is the following month's 2nd or later and is not used.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.ms import CrosswalkError, STATE_FIPS, STATE_ROW_NAME, county_for, county_lookup
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "ms"
STATE_UNIT_ID = "ms:state"
N_COUNTIES = 82

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
MEASURES = ["households", "persons", "benefits_usd"]

REPORT_LINE = "Report : FS300A SNAP CASELOAD DATA REPORT"
COLUMN_HEADER = ["TOTAL FS", "COUNTY CASES INDIVIDUALS ISSUANCES"]
_TITLE = re.compile(r"^([A-Z]+) (\d{4})$")
_RULE = re.compile(r"^-+( -+)*$")
_HEADER_PREFIXES = ("Job Name:", "Pgm Name:")
_COUNT = r"\d{1,3}(?:,\d{3})*"
_ROW = re.compile(rf"^(\d+) (.+?) ({_COUNT}) ({_COUNT}) ({_COUNT})\.(\d\d)$")


def benefit_month(title: str) -> str:
    m = _TITLE.match(title)
    if not m or m.group(1) not in MONTHS:
        raise ParseError(f"title line is not '<MONTH> <YEAR>': {title!r}")
    return f"{int(m.group(2)):04d}-{MONTHS.index(m.group(1)) + 1:02d}"


def _int(text: str) -> int:
    return int(text.replace(",", ""))


def extract_pages(data: bytes) -> list[list[str]]:
    """The text lines of each page."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return [(page.extract_text() or "").split("\n") for page in pdf.pages]


def parse_pdf(data: bytes, **kw) -> list[StateRow]:
    return parse_pages(extract_pages(data), **kw)


def parse_pages(
    pages: list[list[str]],
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
) -> list[StateRow]:
    if len(pages) != 2:
        raise ParseError(f"expected 2 pages, found {len(pages)}")

    month: str | None = None
    # (code, label, county_fips or None for the state row, values)
    entries: list[tuple[str, str, str | None, list[int]]] = []
    lookup = county_lookup(county_codes_path)
    seen_state = False
    for pageno, lines in enumerate(pages, start=1):
        where = f"page {pageno}"
        head = [l for l in lines if not l.startswith(_HEADER_PREFIXES)]
        if len(head) < 5 or head[0] != REPORT_LINE:
            raise ParseError(f"{where}: report line changed: {head[:1]!r}, expected {REPORT_LINE!r}")
        page_month = benefit_month(head[1])
        if month is not None and page_month != month:
            raise ParseError(f"{where}: title says {page_month} but page 1 said {month}")
        month = page_month
        if head[2:4] != COLUMN_HEADER:
            raise ParseError(f"{where}: column header changed: {head[2:4]!r}")
        if not _RULE.match(head[4]):
            raise ParseError(f"{where}: header rule missing: {head[4]!r}")
        for line in head[5:]:
            if seen_state:
                raise ParseError(f"{where}: line after the state office row: {line!r}")
            if line.startswith(STATE_ROW_NAME + " "):
                m = re.match(rf"^{re.escape(STATE_ROW_NAME)} ({_COUNT}) ({_COUNT}) ({_COUNT})\.(\d\d)$", line)
                if not m:
                    raise ParseError(f"{where}: unreadable state office row: {line!r}")
                entries.append(("state", STATE_ROW_NAME, None, [_int(m.group(1)), _int(m.group(2)), _int(m.group(3)) + (int(m.group(4)) >= 50)]))
                seen_state = True
                continue
            m = _ROW.match(line)
            if not m:
                raise ParseError(f"{where}: unreadable row: {line!r}")
            code, label = m.group(1), m.group(2)
            try:
                county = county_for(label, lookup)
            except CrosswalkError as e:
                raise ParseError(f"{where}: {e}") from e
            dollars = _int(m.group(5)) + (int(m.group(6)) >= 50)
            entries.append((code, label, county.county_fips, [_int(m.group(3)), _int(m.group(4)), dollars]))
    assert month is not None
    if expected_month is not None and month != expected_month:
        raise ParseError(f"PDF is for {month} but was labeled {expected_month}")
    if not seen_state:
        raise ParseError(f"{month}: no {STATE_ROW_NAME!r} row")

    county_entries = [e for e in entries if e[0] != "state"]
    if len(county_entries) != N_COUNTIES:
        raise ParseError(f"{month}: {len(county_entries)} county offices, expected {N_COUNTIES}")
    codes = [e[0] for e in county_entries]
    fips = [e[2] for e in county_entries]
    if len(set(codes)) != N_COUNTIES or len(set(fips)) != N_COUNTIES:
        raise ParseError(f"{month}: an office code or county appears twice")
    missing = sorted(set(c.county_fips for c in lookup.values()) - set(fips))
    if missing:
        raise ParseError(f"{month}: counties missing: {missing}")

    county_sums = [sum(e[3][i] for e in county_entries) for i in range(len(MEASURES))]
    rows: list[StateRow] = []
    for code, label, county_fips, values in entries:
        is_state = code == "state"
        unit = STATE_UNIT_ID if is_state else f"{SOURCE_ID}:{code}"
        for i, measure in enumerate(MEASURES):
            flags: list[str] = []
            if is_state:
                flags.append("state_total")
                if values[i] != county_sums[i]:
                    flags.append("component_mismatch")
            rows.append(
                StateRow(
                    state_fips=STATE_FIPS,
                    county_fips=county_fips,
                    source_unit_id=unit,
                    source_unit_name=label,
                    month=month,
                    measure=measure,
                    value=values[i],
                    flags=tuple(flags),
                    source_id=SOURCE_ID,
                    vintage=vintage,
                    raw_sha256=raw_sha256,
                )
            )
    return rows
