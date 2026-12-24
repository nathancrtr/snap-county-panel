"""Parse a Missouri FSD / MO HealthNet Monthly Management Report PDF.

The report is 77 pages; its SNAP section is Tables 7 to 10. Each table is
found by its heading, never by page number: a page whose text begins
`TABLE <n>`, `<TITLE>`, `<MONTH> <YYYY>`. The county tables each take two
pages, `STATEWIDE` first on the first page, the 114 counties, `ST LOUIS CITY`
and `NOT AVAILABLE` after it, and a footer line
`DSS FSD/MHD Monthly Management Report` with the printed page number.

    Table 8, SNAP APPLICATIONS     applications_received, _approved, _rejected,
                                   _processed, _expedited
    Table 9, SNAP PARTICIPATION    households, persons, benefits_usd (whole
                                   dollars); the two averages are ratios of
                                   these and are dropped
    Table 10, SNAP PERSONS         persons_children, persons_disabled,
                                   persons_age_18_59, persons_age_60plus; they
                                   must sum to its TOTAL PERSONS, which is not
                                   emitted. Where that total is not Table 9's
                                   persons (Phelps, April 2025, by one), the
                                   unit's four category rows carry
                                   `component_mismatch`
                                   persons_adults, which the report does not
                                   print: Table 9's persons less
                                   persons_children, flagged `derived`

Table 10's ADULTS heading spans only AGE 18-59 and AGE 60+; DISABLED is a
column of its own beside CHILDREN, and the report does not say whether a
disabled child is counted there or under CHILDREN (the Quality Control
microdata suggest it is: docs/sources/mo.md). persons_adults is everyone
not counted as a child, so it equals DISABLED + AGE 18-59 + AGE 60+ wherever
Table 10's total is Table 9's persons; where it is not, persons_adults
carries `component_mismatch` with the categories.

Application counts are monthly counts, so they are rows like any other
measure (parse/common.py), and never reconciled.

The column headings under each title are matched line for line, every body
line must be `NAME` followed by exactly the table's numbers in their printed
form (counts comma-grouped, dollars with `$`, averages with cents; only
STATEWIDE's issuance may lack the `$` or carry `.00`, as it does in late 2023
and early 2024), and the
unit names must be exactly Missouri's 115 Census units plus `NOT AVAILABLE`
in every table. Anything else raises ParseError naming the file and page.

The month printed under every table heading must be one month, and must equal
the month the file was archived under (its name, from the dss.mo.gov file
name or the Records Center title); Table 7's column heading must name it too.

`STATEWIDE` becomes unit `mo:state` with `state_total`. Each of its measures
is checked against the sum of the units (NOT AVAILABLE included, as the
report includes it): counts must match exactly and benefits within a dollar
per unit, since each unit's dollars are rounded; outside that the state row
carries `component_mismatch`. Its households, persons and benefits are also
checked against Table 7's report-month column, which is the same figure
printed twice (issuance within the same dollar a unit, since the two tables
differ by a dollar or two in some months); a disagreement there raises,
because it means the wrong column or the wrong table was read.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.mo import NOT_AVAILABLE, CrosswalkError, county_for, county_lookup
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "mo"
STATE_FIPS = "29"
STATE_UNIT_ID = "mo:state"
NOT_AVAILABLE_UNIT_ID = "mo:not_available"
STATE_ROW_NAME = "STATEWIDE"

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
LAST_TABLE = 10  # reading stops at the first page headed by a later table

COUNT, DOLLARS, CENTS, LOOSE_DOLLARS = "count", "dollars", "cents", "whole dollars"
_FORMS = {
    COUNT: re.compile(r"^\d{1,3}(,\d{3})*$"),
    DOLLARS: re.compile(r"^\$\d{1,3}(,\d{3})*$"),
    CENTS: re.compile(r"^\$\d{1,3}(,\d{3})*\.\d{2}$"),
    # STATEWIDE's issuance and Table 7's: printed with no `$` (Table 9 August to October 2023,
    # Table 7 in several months) or with `.00` (Table 9 January and February 2024). Whole dollars
    # either way; any other cents are refused.
    LOOSE_DOLLARS: re.compile(r"^\$?\d{1,3}(,\d{3})*(\.00)?$"),
}
_FOOTER = re.compile(r"^(\d+ )?DSS FSD/MHD Monthly Management Report( \d+)?$")
_TABLE = re.compile(r"^TABLE (\d+)$")
_MONTH = re.compile(r"^([A-Z]+) (\d{4})$")
_T7_COLUMN = re.compile(r"^[A-Za-z]{3}-\d{4} ")


@dataclass(frozen=True)
class Table:
    number: int
    title: str
    header: tuple[str, ...]  # the column-heading lines under the month line
    columns: tuple[tuple[str | None, str], ...]  # (measure or None to drop, printed form)


TABLES = (
    Table(8, "SNAP APPLICATIONS", ("EXPEDITED", "RECEIVED APPROVED REJECTED PROCESSED APPLICATIONS"), (
        ("applications_received", COUNT), ("applications_approved", COUNT), ("applications_rejected", COUNT),
        ("applications_processed", COUNT), ("applications_expedited", COUNT),
    )),
    Table(9, "SNAP PARTICIPATION", ("TOTAL AVERAGE AVERAGE", "BENEFITS BENEFITS BENEFITS", "HOUSEHOLDS PERSONS ISSUED PER HOUSEHOLD PER PERSON"), (
        ("households", COUNT), ("persons", COUNT), ("benefits_usd", DOLLARS), (None, CENTS), (None, CENTS),
    )),
    Table(10, "SNAP PERSONS", ("ADULTS ADULTS TOTAL", "CHILDREN DISABLED AGE 18-59 AGE 60+ PERSONS"), (
        ("persons_children", COUNT), ("persons_disabled", COUNT), ("persons_age_18_59", COUNT),
        ("persons_age_60plus", COUNT), ("persons_table10", COUNT),
    )),
)
PERSONS_CATEGORIES = ("persons_children", "persons_disabled", "persons_age_18_59", "persons_age_60plus")
NOT_EMITTED = ("persons_table10",)  # Table 10's TOTAL PERSONS, checked against Table 9's persons
ADULTS = "persons_adults"  # persons less persons_children; not printed
# Applications expedited fall by more than a third in November 2024, in most counties at once, stay down, and
# no report says why: a new series (decided 2026-12-24; docs/sources/mo.md, *In brief*). panel.MEASURE_BREAKS
# puts the period flag on the months before.
BREAK_MEASURE, BREAK_MONTH = "applications_expedited", "2024-11"
TABLE_OF = {m: t.number for t in TABLES for m, _ in t.columns if m} | {ADULTS: 9}
TABLE7_ROWS = {"HOUSEHOLDS RECEIVING": ("households", COUNT), "PERSONS RECEIVING": ("persons", COUNT), "TOTAL BENEFITS ISSUED": ("benefits_usd", LOOSE_DOLLARS)}


def _value(text: str, form: str, where: str) -> int:
    if not _FORMS[form].match(text):
        raise ParseError(f"{where}: not a {form} value: {text!r}")
    digits = text.lstrip("$").replace(",", "")
    if form == LOOSE_DOLLARS:
        return int(digits.removesuffix(".00"))
    if form == CENTS:
        return round(float(digits) * 100)
    return int(digits)


def report_month(line: str, where: str) -> str:
    m = _MONTH.match(line)
    if not m or m.group(1) not in MONTHS:
        raise ParseError(f"{where}: month line is not '<MONTH> <YYYY>': {line!r}")
    return f"{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}"


def table_pages(pdf, where: str) -> dict[int, list[tuple[int, list[str]]]]:
    """Table number -> [(page number, text lines)], for Tables 7 to LAST_TABLE, found by heading."""
    found: dict[int, list[tuple[int, list[str]]]] = {}
    for page in pdf.pages:
        lines = [ln.strip() for ln in (page.extract_text() or "").split("\n") if ln.strip()]
        page.flush_cache()
        m = _TABLE.match(lines[0]) if lines else None
        if not m:
            continue
        n = int(m.group(1))
        if n > LAST_TABLE:
            break
        if n >= 7:
            found.setdefault(n, []).append((page.page_number, lines))
    return found


def _read_table(spec: Table, pages: list[tuple[int, list[str]]], where: str) -> tuple[str, dict[str, list[int]]]:
    """-> (month printed, printed name -> values in column order)."""
    if len(pages) != 2:
        raise ParseError(f"{where}: Table {spec.number} is on {len(pages)} pages {[p for p, _ in pages]}, expected 2")
    months = set()
    rows: dict[str, list[int]] = {}
    width = len(spec.columns)
    for page_no, lines in pages:
        at = f"{where} page {page_no}"
        if len(lines) < 3 + len(spec.header) or lines[1] != spec.title:
            raise ParseError(f"{at}: Table {spec.number} title is not {spec.title!r}: {lines[1:2]}")
        months.add(report_month(lines[2], at))
        got = tuple(lines[3 : 3 + len(spec.header)])
        if got != spec.header:
            raise ParseError(f"{at}: Table {spec.number} column header changed: {got}, expected {spec.header}")
        body = lines[3 + len(spec.header) :]
        if not body or not _FOOTER.match(body[-1]):
            raise ParseError(f"{at}: Table {spec.number} has no footer line; last line {body[-1:]}")
        for line in body[:-1]:
            tokens = line.split()
            if len(tokens) <= width:
                raise ParseError(f"{at}: Table {spec.number} line is not a name and {width} values: {line!r}")
            name = " ".join(tokens[:-width])
            if name in rows:
                raise ParseError(f"{at}: Table {spec.number} row {name!r} appears twice")
            forms = [LOOSE_DOLLARS if name == STATE_ROW_NAME and form == DOLLARS else form for _, form in spec.columns]
            rows[name] = [_value(t, form, f"{at} Table {spec.number} row {name!r}") for t, form in zip(tokens[-width:], forms)]
    if len(months) != 1:
        raise ParseError(f"{where}: Table {spec.number} pages print different months {sorted(months)}")
    if STATE_ROW_NAME not in rows or next(iter(rows)) != STATE_ROW_NAME:
        raise ParseError(f"{where}: Table {spec.number} does not open with {STATE_ROW_NAME!r}")
    return months.pop(), rows


def _table7(pages: list[tuple[int, list[str]]], month: str, where: str) -> dict[str, int]:
    """Table 7's report-month column for households, persons and benefits."""
    if len(pages) != 1:
        raise ParseError(f"{where}: Table 7 is on {len(pages)} pages, expected 1")
    page_no, lines = pages[0]
    at = f"{where} page {page_no}"
    if lines[1] != "SNAP PROGRAM PARTICIPATION" or report_month(lines[2], at) != month:
        raise ParseError(f"{at}: Table 7 heading is not SNAP PROGRAM PARTICIPATION for {month}: {lines[1:3]}")
    y, m = month.split("-")
    column = f"{MONTHS[int(m) - 1][:3]}-{y}"  # printed Jul-2025 since 2024, JAN-2023 before
    head = next((ln for ln in lines[3:8] if _T7_COLUMN.match(ln)), None)
    if head is None or head.split()[0].upper() != column:
        raise ParseError(f"{at}: Table 7's first column is not {column}: {head!r}")
    out = {}
    for line in lines:
        for label, (measure, form) in TABLE7_ROWS.items():
            if line.startswith(label + " "):
                out[measure] = _value(line[len(label) + 1 :].split()[0], form, f"{at} Table 7 {label}")
    if set(out) != {m for m, _ in TABLE7_ROWS.values()}:
        raise ParseError(f"{at}: Table 7 rows missing: {sorted(set(m for m, _ in TABLE7_ROWS.values()) - set(out))}")
    return out


def parse_pdf(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
    where: str = "mo PDF",
) -> list[StateRow]:
    """expected_month: YYYY-MM the file was archived under; a mismatch raises. where: the file, for messages."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pages = table_pages(pdf, where)
    return parse_pages(pages, vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path, expected_month=expected_month, where=where)


def parse_pages(
    pages: dict[int, list[tuple[int, list[str]]]],
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
    where: str = "mo PDF",
) -> list[StateRow]:
    """The rows from table_pages()'s text: parse_pdf without the PDF."""
    for n in (7, *(t.number for t in TABLES)):
        if n not in pages:
            raise ParseError(f"{where}: no page headed TABLE {n}")

    values: dict[str, dict[str, int]] = {}  # printed name -> measure -> value
    month = None
    names = None
    for spec in TABLES:
        m, rows = _read_table(spec, pages[spec.number], where)
        if month is not None and m != month:
            raise ParseError(f"{where}: Table {spec.number} is for {m}, Table 8 for {month}")
        month = m
        if names is not None and set(rows) != names:
            raise ParseError(f"{where}: Table {spec.number} units differ from Table 8's: {sorted(set(rows) ^ names)}")
        names = set(rows)
        for name, vals in rows.items():
            for (measure, _), v in zip(spec.columns, vals):
                if measure is not None:
                    values.setdefault(name, {})[measure] = v
    assert month is not None
    if expected_month is not None and month != expected_month:
        raise ParseError(f"{where}: report is for {month} but was archived as {expected_month}")

    t7 = _table7(pages[7], month, where)
    state = values[STATE_ROW_NAME]
    for measure, v in t7.items():
        # Issuance is allowed a dollar a unit, as for the county sum: the two tables differ by
        # a dollar or two in some months (November 2023 $1, September 2023 $2). A wrong column is
        # tens of thousands of dollars away.
        if abs(state[measure] - v) > (len(values) - 1 if measure == "benefits_usd" else 0):
            raise ParseError(f"{where}: STATEWIDE {measure} {state[measure]} disagrees with Table 7's {month} column {v}")
    return assemble(values, month=month, sources=dict.fromkeys((t.number for t in TABLES), (vintage, raw_sha256)), county_codes_path=county_codes_path, where=where)


def assemble(
    values: dict[str, dict[str, int | None]],
    *,
    month: str,
    sources: dict[int, tuple[str, str]],
    county_codes_path: Path | None = None,
    where: str = "mo",
    derived: frozenset[str] = frozenset(),
) -> list[StateRow]:
    """One month's rows from its three tables, whichever source printed them.

    values: printed unit name -> measure -> value, None only for an expedited column not yet published.
    sources: table number -> (vintage, sha256) of the file it was read from.
    derived: units whose Processed the dashboard leaves blank (parse/mo_dashboard.py)."""
    lookup = county_lookup(county_codes_path)
    units: dict[str, tuple[str, str | None]] = {}  # printed name -> (unit id, county fips)
    for name in values:
        if name == STATE_ROW_NAME:
            units[name] = (STATE_UNIT_ID, None)
        elif name == NOT_AVAILABLE:
            units[name] = (NOT_AVAILABLE_UNIT_ID, None)
        else:
            try:
                c = county_for(name, lookup)
            except CrosswalkError as e:
                raise ParseError(f"{where}: {e}") from None
            units[name] = (f"mo:{c.county_fips}", c.county_fips)
    seen = [fips for _, fips in units.values() if fips]
    missing = sorted(set(c.county_fips for c in lookup.values()) - set(seen))
    if missing or len(seen) != len(set(seen)):
        raise ParseError(f"{where}: {month} counties missing {missing} or repeated")
    if NOT_AVAILABLE not in values:
        raise ParseError(f"{where}: {month} has no {NOT_AVAILABLE!r} row")

    # A row of Table 10 that does not add up is a misread; a Table 10 total that is not Table 9's
    # persons is the report's own (Phelps, April 2025: 4,755 against 4,754), flagged on the categories.
    split_persons = set()
    for name, v in values.items():
        if sum(v[c] for c in PERSONS_CATEGORIES) != v["persons_table10"]:
            raise ParseError(f"{where}: {name!r} Table 10 categories do not sum to its TOTAL PERSONS {v['persons_table10']}")
        if v["persons_table10"] != v["persons"]:
            split_persons.add(name)
    values = {name: v | {ADULTS: v["persons"] - v["persons_children"]} for name, v in values.items()}

    others = [v for name, v in values.items() if name != STATE_ROW_NAME]
    rows: list[StateRow] = []
    for name, v in values.items():
        unit, fips = units[name]
        for measure, value in v.items():
            if measure in NOT_EMITTED:
                continue
            flags: list[str] = []
            if unit == STATE_UNIT_ID:
                flags.append("state_total")
            if value is None:
                flags.append("not_reported")
            elif unit == STATE_UNIT_ID:
                total = sum(o[measure] for o in others)
                slack = len(others) if measure == "benefits_usd" else 0
                if abs(total - value) > slack:
                    flags.append("component_mismatch")
            if name in split_persons and measure in (*PERSONS_CATEGORIES, ADULTS) and "component_mismatch" not in flags:
                flags.append("component_mismatch")
            if measure == ADULTS or (measure == "applications_processed" and name in derived):
                flags.append("derived")
            if (measure, month) == (BREAK_MEASURE, BREAK_MONTH):
                flags.append("series_break")
            table = TABLE_OF[measure]
            rows.append(
                StateRow(
                    state_fips=STATE_FIPS,
                    county_fips=fips,
                    source_unit_id=unit,
                    source_unit_name=name,
                    month=month,
                    measure=measure,
                    value=value,
                    flags=tuple(flags),
                    source_id=SOURCE_ID,
                    vintage=sources[table][0],
                    raw_sha256=sources[table][1],
                )
            )
    return rows
