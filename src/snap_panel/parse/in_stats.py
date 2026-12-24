"""Read STATS Indiana's monthly table of FSSA data: persons, households and SNAP dollars by county.

STATS Indiana, run by the Indiana Business Research Center at Indiana University,
publishes the Family and Social Services Administration's monthly counts for
the state and its 92 counties (docs/sources/in.md, *STATS Indiana*). One archived page
(fetch/in_stats.py) is one month: a heading that names the month, and a table of
three columns, Area, Description and Data, with one row for each area and item.
Three of its items become measures, and it keeps the program's old name:

    Total food stamps issued                    benefits_usd
    Number of households receiving food stamps  households
    Number of food stamp recipients             persons

The other items (TANF, child support, child care, employment and training) are
not read. The page prints no count of applications.

What is refused (`ParseError`): a heading for another month than the one asked
for; a table whose header or row markup has changed; an area that is not
"Indiana" or one of the 92 counties as Census spells them; an area's item absent
or printed twice; a value that is not a whole number, comma-grouped, with a "$"
on dollars alone; a zero, since no county has a month with no one on the program;
counties that do not sum to the "Indiana" row; a month missing
between January 2023 and the newest one; and a month in which every county
prints another month's figure for a measure, which this source has done once
(October 2021 is August 2021 again).
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.crosswalk.in_ import COUNTY_SUFFIX, N_COUNTIES, STATE_FIPS
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "in"
STATE_UNIT_ID = "in:state"
STATE_NAME = "Statewide"
FIRST_MONTH = "2023-01"

STATE_AREA = "Indiana"
ITEMS = {
    "Total food stamps issued": "benefits_usd",
    "Number of households receiving food stamps": "households",
    "Number of food stamp recipients": "persons",
}
MEASURES = tuple(ITEMS.values())
NO_DATA = "There is no data available for the selected month."  # what an unpublished month answers, with status 200

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_HEADING = re.compile(rf"<H1 id=l>Family and Social Services Data in ({'|'.join(MONTHS)}) (\d{{4}}) </h1>")
_OPEN, _CLOSE = '<table class="formatted">', "</table>"
_HEADER = "<tr><th>Area</th><th>Description</th><th>Data</th>"  # the source leaves this row unclosed
_ROW = re.compile(r'<tr><td>([^<]*)</td><td>([^<]*)</td><td class="rightAlign">([^<]*)</td></tr>')


@dataclass(frozen=True)
class Page:
    """One archived page."""
    month: str  # YYYY-MM, as asked for
    data: bytes  # the page as served
    vintage: str
    raw_sha256: str  # of the archived file, which is gzipped
    where: str


def read_table(data: bytes, month: str, where: str) -> list[tuple[str, str, str]] | None:
    """The page's rows as (area, item, value), as printed; None where the page says the month has no data.

    Refuses a page for another month, or one whose table is not the shape described above."""
    text = data.decode("utf-8", errors="replace")
    headings = _HEADING.findall(text)
    if not headings and _OPEN not in text and NO_DATA in text:
        return None
    printed = [f"{year}-{MONTHS.index(name) + 1:02d}" for name, year in headings]
    if printed != [month]:
        raise ParseError(f"{where}: asked for {month}, and the page's headings name {printed or 'no month'}")
    if text.count(_OPEN) != 1:
        raise ParseError(f"{where}: {text.count(_OPEN)} data tables, expected one")
    table = text.split(_OPEN)[1].split(_CLOSE)[0]
    if (rest := _ROW.sub("", table).strip()) != _HEADER:
        raise ParseError(f"{where}: the table holds more than its header and rows of three cells: {rest[:200]!r}")
    rows = [tuple(html.unescape(c).strip() for c in r) for r in _ROW.findall(table)]
    if not rows:
        raise ParseError(f"{where}: the table has no rows")
    return rows


def read_month(page: Page, county_codes_path: Path | None = None) -> dict[tuple[str, str], int]:
    """(area as printed, measure) -> value, for the state and the 92 counties, each present once and summing."""
    rows = read_table(page.data, page.month, page.where)
    if rows is None:
        raise ParseError(f"{page.where}: the page has no data for {page.month}")
    counties = {name + COUNTY_SUFFIX for name in counties_for_state(STATE_FIPS, county_codes_path)}
    if len(counties) != N_COUNTIES:
        raise ParseError(f"the Census file lists {len(counties)} Indiana counties, expected {N_COUNTIES}")
    areas = {r[0] for r in rows}
    if areas != counties | {STATE_AREA}:
        raise ParseError(f"{page.where}: areas not known {sorted(areas - counties - {STATE_AREA})}, areas missing {sorted((counties | {STATE_AREA}) - areas)}")
    out: dict[tuple[str, str], int] = {}
    for area, item, printed in rows:
        if (measure := ITEMS.get(item)) is None:
            continue
        if (area, measure) in out:
            raise ParseError(f"{page.where}: {area} prints {item!r} twice")
        dollars = measure == "benefits_usd"
        value = printed_int(printed, dollars=dollars)
        if value is None or dollars != printed.startswith("$"):
            raise ParseError(f"{page.where}: {area}, {item!r}: {printed!r} is not a whole number" + (" of dollars" if dollars else ""))
        if value == 0:
            raise ParseError(f"{page.where}: {area} prints {printed!r} for {item!r}, which no county's month can be; it stands for a figure not reported")
        out[area, measure] = value
    if absent := sorted((a, i) for a in areas for i, m in ITEMS.items() if (a, m) not in out):
        raise ParseError(f"{page.where}: {len(absent)} figures missing, the first {absent[0][1]!r} for {absent[0][0]}")
    for measure in MEASURES:
        total, printed = sum(out[c, measure] for c in counties), out[STATE_AREA, measure]
        if total != printed:
            raise ParseError(f"{page.where}: the counties' {measure} sum to {total}, and the {STATE_AREA} row prints {printed}")
    return out


def cells_that_differ(copies: list[Page]) -> int:
    """How many of the figures read here are not printed alike by every archived copy of one month.
    An earlier copy this reader refuses, of a shape the site has since dropped, counts as printing
    none of them: it cannot leave the archive, and the panel does not read it."""
    def figures(p: Page) -> dict[tuple[str, str], str]:
        try:
            return {(area, item): value for area, item, value in read_table(p.data, p.month, p.where) or () if item in ITEMS}
        except ParseError:
            if p is copies[-1]:
                raise
            return {}

    printed = [figures(p) for p in copies]
    return sum(len({t.get(cell) for t in printed}) > 1 for cell in set().union(*printed))


def months_between(first: str, last: str) -> list[str]:
    """Every month from `first` to `last`, both YYYY-MM and both included."""
    a, b = (int(m[:4]) * 12 + int(m[5:]) - 1 for m in (first, last))
    return [f"{n // 12:04d}-{n % 12 + 1:02d}" for n in range(a, b + 1)]


def parse(pages: list[Page], *, county_codes_path: Path | None = None) -> list[StateRow]:
    """The rows of one page a month, from January 2023 to the newest: three measures for each
    county (`in:<fips>`) and for the state (`in:state`, flag `state_total`)."""
    by_month = {p.month: p for p in pages}
    if len(by_month) != len(pages):
        raise ParseError("in: two STATS Indiana pages for one month")
    expected = months_between(FIRST_MONTH, max(by_month, default=FIRST_MONTH))
    if absent := sorted(set(expected) - set(by_month)):
        raise ParseError(f"in: no STATS Indiana page is archived for {', '.join(absent)}; run `snap-panel fetch in`")
    fips = {name + COUNTY_SUFFIX: c.county_fips for name, c in counties_for_state(STATE_FIPS, county_codes_path).items()}
    rows: list[StateRow] = []
    seen: dict[tuple[str, tuple[int, ...]], str] = {}
    for month in expected:
        page = by_month[month]
        values = read_month(page, county_codes_path)
        for measure in MEASURES:
            if (earlier := seen.setdefault((measure, tuple(values[c, measure] for c in sorted(fips))), month)) != month:
                raise ParseError(f"{page.where}: every county's {measure} for {month} is its figure for {earlier}, printed again")
        for (area, measure), value in values.items():
            state = area == STATE_AREA
            rows.append(StateRow(
                state_fips=STATE_FIPS,
                county_fips=None if state else fips[area],
                source_unit_id=STATE_UNIT_ID if state else f"{SOURCE_ID}:{fips[area]}",
                source_unit_name=STATE_NAME if state else area,
                month=month,
                measure=measure,
                value=value,
                flags=("state_total",) if state else (),
                source_id=SOURCE_ID,
                vintage=page.vintage,
                raw_sha256=page.raw_sha256,
            ))
    return rows
