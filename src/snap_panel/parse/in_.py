"""Parse Indiana DFR Monthly Management Reports (MMR), county and statewide.

There is one PDF per county and one statewide PDF per month. The statewide
report has the same layout without the ZIP table. County files are
overwritten in place on in.gov, so each distinct archived file (a live fetch
or a Wayback capture) is one report month: the month printed in the report,
never the capture date.

The SNAP table (page 6 of a county report) has six rows and the columns

    <report month>  <prior month>  <same month a year earlier>  Annual Change

Four rows become measures:

    Total issuance                                  benefits_usd
    Number of households receiving SNAP benefits    households
    Number of recipients                            persons
    Number of Applications                          applications

The two averages (issuance per household and per recipient) are quotients of
the others; their shape is checked but they are not emitted.

So one (county, month) can be printed by up to three reports. `select_rows`
takes it from the report whose own month it is; when the archive has no such
report, from a report where it is the prior month (flag
`from_prior_month_column`), and failing that from the year-ago column (flag
`from_year_ago_column`). Every other printing of the same cell is compared
with the one kept and returned as a `Disagreement` when it differs.

A county report's "SNAP - RECIPIENTS BY ZIP CODE" table ends in a Totals line
that must equal the report month's households and recipients, or the report
is refused.

The statewide report is unit "in:state" (county_fips None, flag
`state_total`). In a month where all 92 counties are present, a state row that
differs from their sum gets `component_mismatch`.

Months with counties missing (decided 2026-10-12). County reports are
overwritten in place, so the archive covers some months for every county and
others for a few. From the first county month kept to the last, every county
gets a row for every measure: a county no report covers gets a null row
flagged `not_reported`, and every county row of such a month also carries
`partial_month`, which reconciliation reads as "the sum is incomplete, do not
compare" (`fns_partial`). A null row's vintage is the archive's latest fetch
date, the date as of which the county was absent, and it has no raw_sha256.
The statewide row is complete in itself and is never marked `partial_month`;
`build` still flags it `fns_partial` in a partial month, with every persons,
households and benefits row of the state.

Which report a file is comes from its name, by `unit_from_file_name`, and the
cover must then print that unit. The fetcher and `parse in` both use it, so
they cannot disagree about a file.
"""

from __future__ import annotations

import io
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

import pdfplumber

from snap_panel.crosswalk.in_ import N_COUNTIES, STATE_FIPS, in_counties
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "in"
STATE_UNIT_ID = "in:state"
STATE_NAME = "Statewide"
FIRST_MONTH = "2023-01"

TITLE = "Monthly Management Report"
SNAP_HEADING = "SUPPLEMENTAL NUTRITION ASSISTANCE PROGRAM (SNAP)"
ZIP_HEADING = "SNAP - RECIPIENTS BY ZIP CODE"

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_MONTH = "(?:" + "|".join(MONTHS) + r") \d{4}"
_COUNT = r"\d{1,3}(?:,\d{3})*"
_DOLLARS = r"\$" + _COUNT
_AVERAGE = _DOLLARS + r"(?:\.\d{1,2})?"
_CHANGE = r"-?\d+(?:\.\d+)?%"

# printed row label, cell pattern, measure (None: checked, not emitted), in printed order
ROWS = (
    ("Total issuance", _DOLLARS, "benefits_usd"),
    ("Number of households receiving SNAP benefits", _COUNT, "households"),
    ("Number of recipients", _COUNT, "persons"),
    ("Average issuance per household", _AVERAGE, None),
    ("Average issuance per recipient", _AVERAGE, None),
    ("Number of Applications", _COUNT, "applications"),
)
MEASURES = tuple(m for _, _, m in ROWS if m)
COLUMNS = ("report month", "prior month", "year ago")
COLUMN_FLAGS = ((), ("from_prior_month_column",), ("from_year_ago_column",))
PARTIAL_FLAG = "partial_month"  # validate/reconcile.py reads it

_COLUMN_HEADER = re.compile(rf"^({_MONTH}) ({_MONTH}) ({_MONTH}) Annual Change$")
_REPORTING = re.compile(rf"^Reporting Month: ({_MONTH}) Location: (.+)$")
_ZIP_TOTALS = re.compile(rf"(?:^| )Totals ({_COUNT}) ({_COUNT})(?= |$)", re.MULTILINE)


@dataclass(frozen=True)
class Report:
    unit_name: str  # as printed on the cover: "Shelby County", "Saint Joseph County", "Statewide"
    month: str  # report month, YYYY-MM
    column_months: tuple[str, str, str]  # report month, prior month, year ago
    values: dict[str, tuple[int, int, int]]  # measure -> one value per column
    vintage: str
    raw_sha256: str
    where: str  # the archived file, for messages


@dataclass(frozen=True)
class Disagreement:
    unit_name: str
    month: str
    measure: str
    kept: int
    kept_from: str  # "<report month> report, <column>"
    other: int
    other_from: str

    def __str__(self) -> str:
        return f"{self.unit_name} {self.month} {self.measure}: kept {self.kept} ({self.kept_from}), other {self.other} ({self.other_from})"


def month_key(text: str) -> str:
    name, year = text.split()
    return f"{year}-{MONTHS.index(name) + 1:02d}"


def _shift(month: str, months: int) -> str:
    y, m = int(month[:4]), int(month[5:])
    n = y * 12 + (m - 1) + months
    return f"{n // 12:04d}-{n % 12 + 1:02d}"


def _int(text: str) -> int:
    return int(text.lstrip("$").replace(",", ""))


# File names. A county report is always MMR-<County>-en-us.pdf. Statewide
# reports are named irregularly; every one archived, and every one in the Wayback
# listing, says "statewide" in some case. The statistics page linked the July 2026
# report as MMR_SW_Jul2026.pdf (seen 2026-12-04), so "SW" as a whole part of the
# name counts too.
# The statewide test comes first: the bare MMR-STATEWIDE-en-us.pdf (a Wayback
# capture) is county-shaped. fetch.wayback names a capture <YYYYMMDDhhmmss>_<name>.
_WAYBACK_PREFIX = re.compile(r"^\d{14}_")
_COUNTY_FILE = re.compile(r"MMR-(.+)-en-us\.pdf")
_STATEWIDE_FILE = re.compile(r"statewide|(?:^|[-_ ])sw(?=[-_ .])", re.IGNORECASE)


def unit_from_file_name(name: str) -> str:
    """The cover name a report's file name implies: "<County> County" or "Statewide".

    `name` may be a bare file name, an archive path or a URL (an href or a
    Wayback original); only its last part is read, unquoted, without a Wayback
    timestamp. A name of neither kind raises ParseError."""
    base = _WAYBACK_PREFIX.sub("", unquote(name.rsplit("/", 1)[-1]))
    if _STATEWIDE_FILE.search(base):
        return STATE_NAME
    if m := _COUNTY_FILE.fullmatch(base):
        return f"{m.group(1)} County"
    raise ParseError(
        f"{name}: neither a county report name (MMR-<County>-en-us.pdf) nor a statewide one "
        "('statewide' or 'SW' in the name). Open the PDF: if its cover reads '<Name> County' or "
        f"'Statewide' over {TITLE!r}, add the name to unit_from_file_name in parse/in_.py and its "
        "test, and note it in docs/sources/in.md, section 1."
    )


def read_report(data: bytes, *, vintage: str, raw_sha256: str, where: str, expected_unit: str | None = None) -> Report:
    """One MMR PDF -> its SNAP table. expected_unit: the cover name the file name implies; a mismatch raises."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pages = [(p.extract_text() or "").splitlines() for p in pdf.pages]
    if not pages:
        raise ParseError(f"{where}: PDF has no pages")

    cover = pages[0]
    if len(cover) < 3 or cover[1] != TITLE:
        raise ParseError(f"{where} page 1: cover is not '<unit>' / {TITLE!r} / '<Month YYYY>': {cover[:3]}")
    unit_name = cover[0]
    if not re.fullmatch(_MONTH, cover[2]):
        raise ParseError(f"{where} page 1: cover month {cover[2]!r} is not '<Month YYYY>'")
    month = month_key(cover[2])
    if expected_unit is not None and unit_name != expected_unit:
        raise ParseError(f"{where} page 1: cover names {unit_name!r}, the file name {expected_unit!r}")
    is_county = unit_name != STATE_NAME
    if is_county and not unit_name.endswith(" County"):
        raise ParseError(f"{where} page 1: cover unit {unit_name!r} is neither {STATE_NAME!r} nor '<Name> County'")

    # The SNAP heading also tops the chart page; the table page is the one whose next line is the column header.
    tables = [
        (n, lines, i)
        for n, lines in enumerate(pages, 1)
        for i, line in enumerate(lines[:-1])
        if line == SNAP_HEADING and _COLUMN_HEADER.match(lines[i + 1])
    ]
    if len(tables) != 1:
        raise ParseError(f"{where}: {len(tables)} SNAP tables found (pages {[n for n, _, _ in tables]}), expected 1")
    n, lines, i = tables[0]
    page = f"{where} page {n}"
    if len(lines) < 2 or lines[0] != TITLE or not (r := _REPORTING.match(lines[1])):
        raise ParseError(f"{page}: no 'Reporting Month: ... Location: ...' line under the title")
    if month_key(r.group(1)) != month or r.group(2) != unit_name:
        raise ParseError(f"{page}: page says {lines[1]!r}, cover says {unit_name} {month}")

    columns = tuple(month_key(m) for m in _COLUMN_HEADER.match(lines[i + 1]).groups())
    if columns != (month, _shift(month, -1), _shift(month, -12)):
        raise ParseError(f"{page}: column months {columns} are not {month}, the month before and the year before")

    values: dict[str, tuple[int, int, int]] = {}
    body = lines[i + 2 : i + 2 + len(ROWS)]
    if len(body) != len(ROWS):
        raise ParseError(f"{page}: SNAP table has {len(body)} rows, expected {len(ROWS)}")
    for line, (label, cell, measure) in zip(body, ROWS):
        m = re.fullmatch(rf"{re.escape(label)} ({cell}) ({cell}) ({cell}) ({_CHANGE})", line)
        if not m:
            raise ParseError(f"{page}: expected row {label!r} with three values and a change, got {line!r}")
        if measure:
            values[measure] = tuple(_int(v) for v in m.groups()[:3])

    if is_county:
        zips = [(k, z) for k, z in enumerate(pages, 1) if ZIP_HEADING in z]
        if len(zips) != 1:
            raise ParseError(f"{where}: {len(zips)} pages headed {ZIP_HEADING!r}, expected 1")
        k, z = zips[0]
        totals = _ZIP_TOTALS.findall("\n".join(z))
        if len(totals) != 1:
            raise ParseError(f"{where} page {k}: {len(totals)} ZIP 'Totals' lines, expected 1")
        zh, zp = (_int(v) for v in totals[0])
        if (zh, zp) != (values["households"][0], values["persons"][0]):
            raise ParseError(
                f"{where} page {k}: ZIP Totals {zh} households, {zp} recipients; "
                f"SNAP table {values['households'][0]}, {values['persons'][0]}"
            )

    return Report(unit_name, month, columns, values, vintage, raw_sha256, where)


def select_rows(reports: list[Report], *, county_codes_path: Path | None = None) -> tuple[list[StateRow], list[Disagreement]]:
    """One row per (unit, month, measure) from January 2023 on, each from the most direct
    report that prints it (see the module docstring), and every printing that differs."""
    counties = in_counties(county_codes_path)
    # (unit id, month, measure) -> [(column, vintage, report)]
    cands: dict[tuple[str, str, str], list[tuple[int, str, Report]]] = defaultdict(list)
    units: dict[str, tuple[str | None, str]] = {}  # unit id -> (county_fips, printed name)
    seen: set[str] = set()
    for r in sorted(reports, key=lambda r: (r.vintage, r.raw_sha256)):
        if r.raw_sha256 in seen:
            continue
        seen.add(r.raw_sha256)
        if r.unit_name == STATE_NAME:
            unit, fips = STATE_UNIT_ID, None
        elif r.unit_name in counties:
            fips = counties[r.unit_name].county_fips
            unit = f"{SOURCE_ID}:{fips}"
        else:
            raise ParseError(f"{r.where}: {r.unit_name!r} is not an Indiana county")
        units[unit] = (fips, r.unit_name)
        for col, month in enumerate(r.column_months):
            for measure in MEASURES:
                cands[(unit, month, measure)].append((col, r.vintage, r))

    kept: dict[tuple[str, str, str], tuple[int, Report]] = {}
    disagreements: list[Disagreement] = []
    for key, cs in cands.items():
        unit, month, measure = key
        cs.sort(key=lambda c: (c[0], c[1]))
        col, _, best = cs[0]
        value = best.values[measure][col]
        for ocol, _, other in cs[1:]:
            if other.values[measure][ocol] != value:
                disagreements.append(Disagreement(
                    units[unit][1], month, measure,
                    value, f"{best.month} report, {COLUMNS[col]}",
                    other.values[measure][ocol], f"{other.month} report, {COLUMNS[ocol]}",
                ))
        if month >= FIRST_MONTH:
            kept[key] = (col, best)

    county_sums: dict[tuple[str, str], list[int]] = defaultdict(list)
    present: dict[str, set[str]] = defaultdict(set)
    for (unit, month, measure), (col, r) in kept.items():
        if unit != STATE_UNIT_ID:
            county_sums[(month, measure)].append(r.values[measure][col])
            present[month].add(unit)

    # Every county, for the grid: the name a report printed when one did, else Census's.
    all_units = {f"{SOURCE_ID}:{c.county_fips}": (c.county_fips, c.name) for c in counties.values()}
    all_units.update({u: units[u] for u in all_units if u in units})
    partial_months: set[str] = set()
    absent: list[tuple[str, str]] = []  # (unit, month)
    county_months = sorted(present)
    if county_months:
        for month in _months_between(county_months[0], county_months[-1]):
            missing = sorted(set(all_units) - present.get(month, set()))
            if missing:
                partial_months.add(month)
                absent += [(unit, month) for unit in missing]
    latest_vintage = max((r.vintage for r in reports), default="")

    rows: list[StateRow] = []
    for (unit, month, measure), (col, r) in kept.items():
        value = r.values[measure][col]
        flags = list(COLUMN_FLAGS[col])
        if unit == STATE_UNIT_ID:
            flags.append("state_total")
            parts = county_sums.get((month, measure), [])
            if len(parts) == N_COUNTIES and sum(parts) != value:
                flags.append("component_mismatch")
        elif month in partial_months:
            flags.append(PARTIAL_FLAG)
        fips, name = units[unit]
        rows.append(StateRow(
            state_fips=STATE_FIPS,
            county_fips=fips,
            source_unit_id=unit,
            source_unit_name=name,
            month=month,
            measure=measure,
            value=value,
            flags=tuple(flags),
            source_id=SOURCE_ID,
            vintage=r.vintage,
            raw_sha256=r.raw_sha256,
        ))
    for unit, month in absent:
        fips, name = all_units[unit]
        for measure in MEASURES:
            rows.append(StateRow(
                state_fips=STATE_FIPS,
                county_fips=fips,
                source_unit_id=unit,
                source_unit_name=name,
                month=month,
                measure=measure,
                value=None,
                flags=("not_reported", PARTIAL_FLAG),
                source_id=SOURCE_ID,
                vintage=latest_vintage,
                raw_sha256=None,
            ))
    rows.sort(key=lambda x: (x.source_unit_id, x.month, x.measure))
    return rows, disagreements


def _months_between(first: str, last: str) -> list[str]:
    out = [first]
    while out[-1] < last:
        out.append(_shift(out[-1], 1))
    return out
