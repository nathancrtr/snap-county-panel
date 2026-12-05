"""Parse Kansas DCF's Caseload Detail Report, one cumulative PDF per state fiscal year.

Each file (July to June, `SFY<YYYY>` in its name) prints, for every month it
holds, a county table and a region table under one program line:

    "<label> Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)"
    "County of Residence DCF Mgmt Region Households Adults Children Total Persons Households ... Children"
    "Allen EAST 13 7 19 26 607 681 450 1131 53 94"            (105 rows, over two pages)
    "State Totals 2,616 1,824 4,369 6,193 90,218 99,025 81,662 180,687 8,758 15,128"
    "<label> Temporary Assistance ... Child Care Assistance (CC)"
    "DCF Mgmt Region Households Adults ..."
    "KANSAS CITY ..." "EAST ..." "WEST ..." "WICHITA ..."     (the four DCF management regions)
    "STATE TOTALS ..."

Ten numbers a row: TANF households, adults, children, persons; SNAP
households, adults, children, persons; child care households, children. The
four SNAP columns become `households`, `persons_adults`, `persons_children`
and `persons`, all printed, so none is `derived`. The TANF and child care
columns are not parsed; the archived PDF keeps them. The same tables are
printed for "Monthly Averages" of the year so far, which are recognized and
not read.

The file says which of three layouts it is by what it prints:

    title-month  SFY2020, SFY2021: before each month a title line ("SFY2020 Caseload
                 Detail Report for Selected Assistance Programs") and a line with
                 the month alone ("October 2019", "MAY 2020"); the program line has no
                 label, and "DCF Mgmt" stands on a line of its own above the header.
    title-label  SFY2022, SFY2023: the title line and the month line, and the month
                 again on the program line ("August 2021 Temporary Assistance ...",
                 its year wrong in SFY2023), some with "Column1" to "Column8" in it.
                 Charts and a running Monthly Averages table come between months.
    label        SFY2024 on: no title lines; the program line carries the month
                 ("July 2025", or "Jul-26" in SFY2027). Cover, region charts and
                 Monthly Averages come first.

A file that prints none of these, or a mix, is refused. The month is the
fiscal year from the file name and the month's place in the file: the first
month table is July, and each next one the month after. The printed month
name must be that month's; the printed year is not read, because the files
print it wrong (SFY2023 titles August 2022 "August 2021"). The fiscal year is
checked against what the file prints of it: every title line, and every
chart title "Monthly ... Households in SFY<YYYY>", must name it, and the
region charts' dates ("7/1/2026 8/1/2026 ...") must be its twelve months.
(The cover is not checked; SFY2026's says SFY2025.)

Checks on every month: the 105 rows are the 105 Kansas counties, each once,
each in its DCF region; every count is a whole number; SNAP adults plus
children equal persons in every row; the counties of each region sum to the
region's row; and the counties sum to STATE TOTALS in the region table. The
county table's own "State Totals" row must print the same ten numbers, except
where it is named in SHORT_STATE_TOTALS with the cells it prints (two Marches
print only the child care cells). Numbers the text layer runs together
("97,661111,997") are read apart by extracting characters with a tighter
spacing tolerance than pdfplumber's default.

The statewide row is unit `ks:state` with county_fips None and the flag
`state_total`, from STATE TOTALS. Counties are `ks:<FIPS>`, named as Census
names them; the report prints McPherson as "Mcpherson", which is read only to
match its rows.

`parse_editions` reads every archived edition of every year: a year's file is
overwritten in place as months are added, so the archive holds several
editions of a year in progress. The newest copy of each month is kept, the
one from the edition that prints the most of its fiscal year, the later
archive date breaking a tie, and the months an older edition printed
differently are named. Months before FIRST_MONTH are checked and not
emitted. ABSENT_MONTHS are the months from FIRST_MONTH through the newest
month that no file prints (SFY2021 stops at March 2021 and SFY2024 at
January 2024); each county gets a null row flagged `not_reported` for each
measure, carrying the vintage and sha256 of the newest edition of the month's
own fiscal year (the file that stops short of it), and `ks:state` gets no
row. A month absent and not named, or named and printed, stops the parse. Rows of a month in MONTH_FLAGS carry its flags in every unit.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "ks"
STATE_FIPS = "20"
STATE_UNIT_ID = "ks:state"
STATE_ROW_NAME = "State Totals"
REGION_TOTAL_NAME = "STATE TOTALS"
FIRST_MONTH = "2019-10"  # the first month of FNA's state series (decided 2026-12-03, Iowa's ruling)
N_COUNTIES = 105

LAYOUTS = ("title-month", "title-label", "label")
REGIONS = ("KANSAS CITY", "EAST", "WEST", "WICHITA")
# The four SNAP columns of the ten, by position.
SNAP_COLUMNS = {4: "households", 5: "persons_adults", 6: "persons_children", 7: "persons"}
MEASURES = ("households", "persons_adults", "persons_children", "persons")
# Census name (without " County") -> the name the report prints, where they differ. The
# printed name matches the report's rows; the rows carry the Census name.
PRINTED_NAMES = {"McPherson": "Mcpherson"}
CENSUS_NAMES = {printed: census for census, printed in PRINTED_NAMES.items()}

# Months from FIRST_MONTH that no file prints. SFY2021's file ends with March 2021 (its last
# table is "MONTHLY AVERAGES (JULY 2020 - MARCH 2021)"; the Wayback captures hold no fuller
# edition) and SFY2024's with January 2024 (Last-Modified 2024-02-22; docs/sources/ks.md).
ABSENT_MONTHS = ("2021-04", "2021-05", "2021-06", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06")
# Months whose rows carry a flag in every unit. June 2023, May 2025 and July 2025 are one-month
# dips, each 2 to 7 percent below FNA and back near it the next month: nearly every county of
# 1,000 or more persons fell into the month and rose out of it, while FNA's count of persons rose
# into June 2023 and July 2025 and fell 0.08 percent into May 2025, where the state's fell 3.0
# (decided 2026-12-04; docs/sources/ks.md, In brief). The four months from December 2024 to
# March 2025 and August 2026 are below FNA too and are not one-month events, so they carry no
# flag of this kind.
MONTH_FLAGS: dict[str, tuple[str, ...]] = {
    "2023-06": ("unexplained_spike",),
    "2025-05": ("unexplained_spike",),
    "2025-07": ("unexplained_spike",),
}
# Months whose county table's "State Totals" row prints only some cells, as printed. The region
# table's STATE TOTALS is complete in both.
SHORT_STATE_TOTALS = {"2022-03": "State Totals 7,054 11,992", "2023-03": "State Totals 7,280 12,342"}

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
FISCAL_ORDER = [7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6]
X_TOLERANCE = 1.5  # pdfplumber's default, 3, runs "97,661" and "111,997" together; the gap is 2.9 points

PROGRAMS = "Temporary Assistance for Needy Families (TANF) Food Assistance (SNAP) Child Care Assistance (CC)"
COLUMNS = "Households Adults Children Total Persons Households Adults Children Total Persons Households Children"
_PROGRAM_LINE = re.compile(r"^(.*?) ?Temporary Assistance for Needy Families \(TANF\)")
_COLUMN_N = re.compile(r" ?Column\d")
_TITLE = re.compile(r"^SFY ?(\d{4}) ?Caseload Detail Report for Selected Assistance Programs$", re.IGNORECASE)
_CHART_SFY = re.compile(r"^Monthly .*Households in SFY ?(\d{4})(?: by Management Region)?$")
_CHART_DATES = re.compile(r"^(\d{1,2}/1/\d{4} ){11}\d{1,2}/1/\d{4}$")
_MONTH_LONG = re.compile(r"^(" + "|".join(MONTH_NAMES) + r") ?(\d{4})$", re.IGNORECASE)
_MONTH_SHORT = re.compile(r"^(" + "|".join(m[:3] for m in MONTH_NAMES) + r")-(\d{2})$")
_AVERAGES = re.compile(r"^monthly averages\b", re.IGNORECASE)
_COUNTY_ROW = re.compile(r"^([A-Z][a-z]+(?: [A-Z][a-z]+)?) (" + "|".join(REGIONS) + r") (\S.*)$")
_REGION_ROW = re.compile(r"^(" + "|".join(REGIONS) + r") (\S.*)$")


@dataclass
class Table:
    """One program line and the rows under it."""

    kind: str  # "county" or "region"
    label: str  # "month" or "averages"
    month_name: str | None  # as printed, for a month table
    page: int
    has_prefix: bool  # the month or averages label is on the program line
    titled: bool  # a title line stands between this table and the one before
    rows: dict[str, list[int]]  # row name -> the ten numbers
    region_of: dict[str, str]  # county row -> region, county tables only
    total_line: str  # the totals line as printed


def fiscal_months(sfy: int) -> list[str]:
    """The twelve months of a state fiscal year, July of the year before to June."""
    return [f"{sfy - 1 if n >= 7 else sfy:04d}-{n:02d}" for n in FISCAL_ORDER]


def page_lines(data: bytes) -> list[tuple[int, str]]:
    """(page number, line) for every text line of the PDF, in order."""
    out = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            for line in (page.extract_text(x_tolerance=X_TOLERANCE) or "").splitlines():
                out.append((page.page_number, line.strip()))
    return out


def _numbers(text: str, where: str) -> list[int]:
    cells = text.split(" ")
    values = [printed_int(c) for c in cells]
    if len(cells) != 10 or any(v is None for v in values):
        raise ParseError(f"{where}: expected ten whole numbers, found {text!r}")
    return values  # type: ignore[return-value]


def _month_label(text: str) -> str | None:
    """The month name a label prints ("July 2025", "MAY 2020", "Jul-26"), title case, or None."""
    m = _MONTH_LONG.match(text) or _MONTH_SHORT.match(text)
    if not m:
        return None
    word = m.group(1).title()
    return next(n for n in MONTH_NAMES if n.startswith(word))


def read_tables(lines: list[tuple[int, str]], sfy: int) -> tuple[list[Table], int]:
    """Every table in the file, and how many title lines it prints. Checks the fiscal year
    against the title lines, chart titles and chart dates."""
    titles = 0
    titled = False
    sfy_seen = 0
    want_dates = " ".join(f"{int(m[5:])}/1/{m[:4]}" for m in fiscal_months(sfy))
    tables: list[Table] = []
    i = 0
    while i < len(lines):
        page, line = lines[i]
        where = f"SFY{sfy} page {page}"
        if m := _TITLE.match(line):
            titles += 1
            titled = True
            sfy_seen += 1
            if int(m.group(1)) != sfy:
                raise ParseError(f"{where}: title names SFY{m.group(1)}: {line!r}")
        elif m := _CHART_SFY.match(line):
            sfy_seen += 1
            if int(m.group(1)) != sfy:
                raise ParseError(f"{where}: chart title names SFY{m.group(1)}: {line!r}")
        elif _CHART_DATES.match(line) and line != want_dates:
            raise ParseError(f"{where}: chart dates are not SFY{sfy}'s months: {line!r}")
        elif _COUNTY_ROW.match(line):
            raise ParseError(f"{where}: a county row outside any table: {line!r}")
        bare = _COLUMN_N.sub("", line)  # "December 2021 Column1 Temporary ... Column8" in SFY2022 and SFY2023
        prog = _PROGRAM_LINE.match(bare)
        if not prog:
            i += 1
            continue
        if bare[len(prog.group(1)) :].strip() != PROGRAMS:
            raise ParseError(f"{where}: program line changed: {line!r}")
        prefix = prog.group(1).strip()
        before = lines[i - 1][1] if i else ""
        j = i + 1
        if j < len(lines) and lines[j][1] == "DCF Mgmt":
            j += 1
        if j >= len(lines):
            raise ParseError(f"{where}: no header under the program line")
        header = lines[j][1].replace("PersonsHouseholds", "Persons Households")
        if header.startswith("County of Residence "):
            kind = "county"
            cols = header[len("County of Residence ") :].removeprefix("DCF Mgmt ").removeprefix("Region ")
        elif header.startswith("DCF Mgmt Region "):
            kind = "region"
            cols = header[len("DCF Mgmt Region ") :]
        else:
            raise ParseError(f"{where}: header changed: {header!r}")
        if cols != COLUMNS:
            raise ParseError(f"{where}: columns changed: {header!r}")
        label_text = prefix or before
        if _AVERAGES.match(label_text):
            label, month_name = "averages", None
        elif (name := _month_label(label_text)) is not None:
            label, month_name = "month", name
        elif not prefix and kind == "region" and tables and tables[-1].kind == "county":
            label, month_name = tables[-1].label, tables[-1].month_name  # title-month: the region table follows its county table
        else:
            raise ParseError(f"{where}: a table whose label is not a month or the year's averages: {label_text!r}")
        rows: dict[str, list[int]] = {}
        region_of: dict[str, str] = {}
        total = REGION_TOTAL_NAME if kind == "region" else STATE_ROW_NAME
        j += 1
        while True:
            if j >= len(lines):
                raise ParseError(f"{where}: the table ends without a {total!r} row")
            rpage, row = lines[j]
            rwhere = f"SFY{sfy} page {rpage}"
            if row.startswith(total + " "):
                total_line = row
                break
            if kind == "county":
                m = _COUNTY_ROW.match(row)
                if not m:
                    raise ParseError(f"{rwhere}: not a county row: {row!r}")
                name, region, cells = m.groups()
                region_of[name] = region
            else:
                m = _REGION_ROW.match(row)
                if not m:
                    raise ParseError(f"{rwhere}: not a region row: {row!r}")
                name, cells = m.groups()
            if name in rows:
                raise ParseError(f"{rwhere}: {name!r} twice in one table")
            rows[name] = _numbers(cells, f"{rwhere} row {name!r}")
            j += 1
        tables.append(Table(kind, label, month_name, page, bool(prefix), titled, rows, region_of, total_line))
        titled = False
        i = j + 1
    if not sfy_seen:
        raise ParseError(f"SFY{sfy}: no title or chart title names the fiscal year")
    return tables, titles


def detect_layout(tables: list[Table], titles: int, sfy: int) -> str:
    """Which of LAYOUTS the file prints; refuses a file that prints none or a mix."""
    months = [t for t in tables if t.label == "month" and t.kind == "county"]
    if not months:
        raise ParseError(f"SFY{sfy}: no month table")
    prefixed = {t.has_prefix for t in months}
    if len(prefixed) != 1:
        raise ParseError(f"SFY{sfy}: some month tables carry the month on the program line and some do not; no known layout")
    if titles == 0:
        if prefixed == {False}:
            raise ParseError(f"SFY{sfy}: month tables with no label and no title lines; no known layout")
        return "label"
    untitled = [t.month_name for t in months if not t.titled]
    if untitled:
        raise ParseError(f"SFY{sfy}: the file prints title lines and none above the month table of {untitled}; no known layout")
    return "title-label" if prefixed == {True} else "title-month"


@dataclass
class Month:
    month: str
    page: int
    counties: dict[str, list[int]]  # printed name -> ten numbers
    state: list[int]


def read_months(data: bytes, *, sfy: int, counties: dict[str, str]) -> tuple[str, list[Month]]:
    """The file's layout and every month it prints, checked. counties: printed name -> FIPS."""
    return months_from_lines(page_lines(data), sfy=sfy, counties=counties)


def months_from_lines(lines: list[tuple[int, str]], *, sfy: int, counties: dict[str, str]) -> tuple[str, list[Month]]:
    tables, titles = read_tables(lines, sfy)
    layout = detect_layout(tables, titles, sfy)
    expected = fiscal_months(sfy)
    out: list[Month] = []
    pending: Table | None = None
    for t in tables:
        if t.label == "averages":
            continue
        where = f"SFY{sfy} page {t.page}"
        if t.kind == "county":
            if pending is not None:
                raise ParseError(f"SFY{sfy} page {pending.page}: {pending.month_name}'s county table has no region table after it")
            pending = t
            continue
        if pending is None or pending.month_name != t.month_name:
            raise ParseError(f"{where}: a region table for {t.month_name} with no county table for it before")
        county, pending = pending, None
        if len(out) == len(expected):
            raise ParseError(f"{where}: a thirteenth month")
        month = expected[len(out)]
        want = MONTH_NAMES[int(month[5:]) - 1]
        if county.month_name != want:
            raise ParseError(f"{where}: month {len(out) + 1} of SFY{sfy} should be {want}, the table prints {county.month_name}")
        out.append(_check_month(county, t, month, counties, f"SFY{sfy} {month} (page {county.page})"))
    if pending is not None:
        raise ParseError(f"SFY{sfy} page {pending.page}: {pending.month_name}'s county table has no region table after it")
    return layout, out


def _check_month(county: Table, region: Table, month: str, counties: dict[str, str], where: str) -> Month:
    names = set(county.rows)
    if names != set(counties):
        raise ParseError(f"{where}: rows not Kansas counties: {sorted(names - set(counties))}; counties without a row: {sorted(set(counties) - names)}")
    if list(region.rows) != list(REGIONS):
        raise ParseError(f"{where}: region rows are {list(region.rows)}, expected {list(REGIONS)}")
    state = _numbers(region.total_line[len(REGION_TOTAL_NAME) + 1 :], f"{where} {REGION_TOTAL_NAME}")
    for name, v in [*county.rows.items(), *region.rows.items(), (REGION_TOTAL_NAME, state)]:
        if v[5] + v[6] != v[7]:
            raise ParseError(f"{where} row {name!r}: SNAP adults {v[5]} and children {v[6]} do not sum to persons {v[7]}")
    for r in REGIONS:
        parts = [sum(v[k] for n, v in county.rows.items() if county.region_of[n] == r) for k in range(10)]
        if parts != region.rows[r]:
            raise ParseError(f"{where}: the {r} counties sum to {parts}, its region row prints {region.rows[r]}")
    if [sum(rs[k] for rs in region.rows.values()) for k in range(10)] != state:
        raise ParseError(f"{where}: the regions do not sum to {REGION_TOTAL_NAME} {state}")
    short = SHORT_STATE_TOTALS.get(month)
    if short is not None:
        if county.total_line != short:
            raise ParseError(f"{where}: the county table's totals row is {county.total_line!r}; named as {short!r}")
    else:
        printed = _numbers(county.total_line[len(STATE_ROW_NAME) + 1 :], f"{where} {STATE_ROW_NAME}")
        if printed != state:
            raise ParseError(f"{where}: {STATE_ROW_NAME} {printed} and {REGION_TOTAL_NAME} {state} differ")
    return Month(month, county.page, county.rows, state)


def county_names(county_codes_path: Path | None = None) -> dict[str, str]:
    """Printed county name -> FIPS for the 105 Kansas counties."""
    census = counties_for_state(STATE_FIPS, county_codes_path)
    if len(census) != N_COUNTIES:
        raise ParseError(f"Census file lists {len(census)} Kansas counties, expected {N_COUNTIES}")
    return {PRINTED_NAMES.get(name, name): c.county_fips for name, c in census.items()}


def month_rows(m: Month, counties: dict[str, str], *, vintage: str, raw_sha256: str) -> list[StateRow]:
    extra = MONTH_FLAGS.get(m.month, ())
    rows = []
    for name, v in sorted(m.counties.items()):
        fips = counties[name]
        for k, measure in SNAP_COLUMNS.items():
            rows.append(StateRow(STATE_FIPS, fips, f"{SOURCE_ID}:{fips}", CENSUS_NAMES.get(name, name), m.month, measure, v[k], extra, SOURCE_ID, vintage, raw_sha256))
    for k, measure in SNAP_COLUMNS.items():
        rows.append(StateRow(STATE_FIPS, None, STATE_UNIT_ID, REGION_TOTAL_NAME, m.month, measure, m.state[k], ("state_total", *extra), SOURCE_ID, vintage, raw_sha256))
    return rows


def parse_report(data: bytes, *, sfy: int, vintage: str, raw_sha256: str, county_codes_path: Path | None = None) -> list[StateRow]:
    """The rows of every month from FIRST_MONTH that one file prints."""
    counties = county_names(county_codes_path)
    _, months = read_months(data, sfy=sfy, counties=counties)
    return [r for m in months if m.month >= FIRST_MONTH for r in month_rows(m, counties, vintage=vintage, raw_sha256=raw_sha256)]


def _months_through(first: str, last: str) -> list[str]:
    y, mo = int(first[:4]), int(first[5:])
    out = []
    while f"{y:04d}-{mo:02d}" <= last:
        out.append(f"{y:04d}-{mo:02d}")
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    return out


def parse_editions(files: list[tuple[int, bytes, str, str]], *, county_codes_path: Path | None = None) -> tuple[list[StateRow], list[str], dict[str, str]]:
    """files: (sfy, bytes, vintage, sha256), one per archived edition, in any order.

    Returns the rows of the newest edition that prints each month, with null `not_reported`
    rows for ABSENT_MONTHS; the months an older edition printed differently; and the layout of
    each file read, by sha256. Of two editions of one fiscal year, the one that prints more
    months is the newer whatever the date it was archived; between editions that print the
    same months, the later archive date is the newer."""
    if not files:
        raise ParseError("no Kansas report to read")
    counties = county_names(county_codes_path)
    layouts: dict[str, str] = {}
    newest_of_year: dict[int, tuple[tuple[int, str], str, str]] = {}  # sfy -> (key, vintage, sha256)
    by_month: dict[str, list[tuple[tuple[int, str], list[int], Month, str, str]]] = {}
    for sfy, data, vintage, sha in files:
        layout, months = read_months(data, sfy=sfy, counties=counties)
        layouts[sha] = layout
        key = (len(months), vintage)
        if sfy not in newest_of_year or key > newest_of_year[sfy][0]:
            newest_of_year[sfy] = (key, vintage, sha)
        for m in months:
            cells = [x for name in sorted(m.counties) for x in m.counties[name]] + m.state
            by_month.setdefault(m.month, []).append((key, cells, m, vintage, sha))
    rows: list[StateRow] = []
    revised: list[str] = []
    for month in sorted(by_month):
        copies = sorted(by_month[month], key=lambda c: c[0])
        if len({c[0] for c in copies}) != len(copies) and len({tuple(c[1]) for c in copies}) > 1:
            raise ParseError(f"{month}: two editions that print the same months and were archived on one date print it differently")
        newest = copies[-1]
        if any(c[1] != newest[1] for c in copies[:-1]):
            revised.append(month)
        if month >= FIRST_MONTH:
            rows += month_rows(newest[2], counties, vintage=newest[3], raw_sha256=newest[4])
    printed = {m for m in by_month if m >= FIRST_MONTH}
    if not printed:
        raise ParseError(f"no month from {FIRST_MONTH} in any report")
    window = _months_through(FIRST_MONTH, max(printed))
    absent = [m for m in window if m not in printed]
    named = [m for m in ABSENT_MONTHS if m <= max(printed)]
    if absent != named:
        raise ParseError(f"months from {FIRST_MONTH} to {max(printed)} that no file prints are {absent}, expected {named} (ABSENT_MONTHS)")
    for month in absent:
        # Stamped with the newest edition of the fiscal year that does not print the month.
        _, vintage, sha = newest_of_year[int(month[:4]) + (1 if int(month[5:]) >= 7 else 0)]
        for name, fips in sorted(counties.items()):
            rows += [StateRow(STATE_FIPS, fips, f"{SOURCE_ID}:{fips}", CENSUS_NAMES.get(name, name), month, measure, None, ("not_reported",), SOURCE_ID, vintage, sha)
                     for measure in MEASURES]
    return rows, revised, layouts
