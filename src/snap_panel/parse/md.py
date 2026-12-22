"""Parse Maryland's All Program Monthly Statistical Report, one PDF per state fiscal year.

Each report prints three SNAP tables the panel reads, one per page, every one
a grid of 24 jurisdictions by the twelve months July to June:

    "SNAP" / "Cases"                         -> households
    "SNAP" / "Participants" (or "Recipients") -> persons
    "Net" / "Expenditures" (or "Issuances")   -> benefits_usd  (dollars and cents, rounded half up; `cents_rounded`)

The pages are found by their title line ("Supplemental Nutrition Assistance
Program: Cases, Participants, & ...") and told apart by the first words of the
two header lines under it; any other label raises. The SFY 2027 report renamed
two of them, which is why each measure has two labels. The report's other
SNAP pages (applications, households and recipients by age) have other titles
and are not read.

The header (a line of years over a line of month names) must print the fiscal
year the file name carries, July to December of the year before it and
January to June of its own, and all twelve month names whatever the edition
has filled. A year still in progress prints only the months published so far,
so a row has one cell per published month and a last cell, the fiscal-year
average, which is checked and dropped. The cells say nothing about which
months they are, so they are taken in order from July, and two checks stand
between a blank cell and a shifted month. Every row of all three tables must
print as many months as the file name says the edition runs through (`through`,
`...-October-2026.pdf` for July to October). And the last cell of every row must
be the average of the cells before it, rounded to the whole count or cent; a
tie may round either way, because four rows of the SFY 2024 participants table
round a half down where every other table rounds it up.

The 24 jurisdictions are Maryland's 23 counties and Baltimore City, one to one
with Census county-equivalents, in the report's fixed order (Baltimore City
last). "State Totals" is emitted as unit "md:state" with county_fips None and
the flag `state_total`. The jurisdictions must sum to it in every month and
measure, to the cent for dollars. The one printed total that does not is named
in KNOWN_MISMATCHES with both figures; it is kept as printed with
`component_mismatch`, and that cell printing anything else stops the parse.

A month whose dollars the report's footnote says include state funds is named
in STATE_FUNDS with the footnote's words, and its 25 `benefits_usd` rows carry
`state_funds_in_benefits`. An edition that prints the month without those
words, or a dollars table whose footnote speaks of state funds for a month
not named here, stops the parse.

Each edition restates its whole fiscal year, and the year in progress is
reissued every month. `parse_editions` reads every archived edition and keeps
the newest copy of each month, the one from the edition that prints the most
of its fiscal year, the later archive date breaking a tie; it also names the
months an older edition printed differently. Months before FIRST_MONTH are
checked and not emitted.
"""

from __future__ import annotations

import io
import re
from decimal import ROUND_HALF_UP, Decimal

import pdfplumber

from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "md"
STATE_FIPS = "24"
STATE_UNIT_ID = "md:state"
STATE_ROW_NAME = "State Totals"
FIRST_MONTH = "2023-01"

TITLE_PREFIX = "Supplemental Nutrition Assistance Program: Cases, Participants, &"

# (first word of the years line, the label before "July" on the months line) -> measure
LABELS = {
    ("SNAP", "Cases"): "households",
    ("SNAP", "Participants"): "persons",
    ("SNAP", "Recipients"): "persons",
    ("Net", "Expenditures"): "benefits_usd",
    ("Net", "Issuances"): "benefits_usd",
}
MEASURES = ("households", "persons", "benefits_usd")

FISCAL_MONTHS = ["July", "August", "September", "October", "November", "December", "January", "February", "March", "April", "May", "June"]
MONTH_NUMBERS = [7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6]

# Printed row name -> county FIPS, in the order the report prints them.
JURISDICTIONS = {
    "Allegany": "24001",
    "Anne Arundel": "24003",
    "Baltimore Co": "24005",
    "Calvert": "24009",
    "Caroline": "24011",
    "Carroll": "24013",
    "Cecil": "24015",
    "Charles": "24017",
    "Dorchester": "24019",
    "Frederick": "24021",
    "Garrett": "24023",
    "Harford": "24025",
    "Howard": "24027",
    "Kent": "24029",
    "Montgomery": "24031",
    "Prince George's": "24033",
    "Queen Anne's": "24035",
    "Saint Mary's": "24037",
    "Somerset": "24039",
    "Talbot": "24041",
    "Washington": "24043",
    "Wicomico": "24045",
    "Worcester": "24047",
    "Baltimore City": "24510",
}
ROW_NAMES = [*JURISDICTIONS, STATE_ROW_NAME]

# (measure, month) -> (sum of the 24 rows, the State Totals cell as printed). September 2023's
# participants total is five under its rows in the SFY 2024 report.
KNOWN_MISMATCHES = {("persons", "2023-09"): (681830, 681825)}

# month -> the words of the net expenditures table's footnote that say the month's dollars
# include state money. November 2025 is the month of the federal funding lapse.
STATE_FUNDS = {"2025-11": "November 2025 includes $2,685,524 in state funds"}
STATE_FUNDS_FLAG = "state_funds_in_benefits"

# month -> Baltimore City's participants as printed. In these two months the report divides the
# state's participants among the jurisdictions in a way its own other tables contradict: the
# city's persons per case fall from 1.65 to 1.59 and 1.52 and return to 1.65, most other
# jurisdictions' rise and return, and cases, dollars and the counts by age do not move with
# them. Which rows are right is not known, so all 24 are kept with `doubtful_value` (decided
# 2026-12-22); State Totals, whose persons per case do not move, is not. An edition that prints
# the city otherwise stops the parse.
DOUBTFUL_PERSONS = {"2023-08": 144718, "2023-09": 137265}
DOUBT_FLAG = "doubtful_value"

_COUNT = re.compile(r"^\d{1,3}(,\d{3})*$")
_DOLLARS = re.compile(r"^\$\d{1,3}(,\d{3})*\.\d\d$")


def _dollars(cents: int) -> int:
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _cell(text: str, measure: str, where: str) -> int:
    """A count, or for benefits the amount in cents."""
    if measure == "benefits_usd":
        if not _DOLLARS.match(text):
            raise ParseError(f"{where}: not an amount in dollars and cents: {text!r}")
        return int(text[1:].replace(",", "").replace(".", ""))
    if not _COUNT.match(text):
        raise ParseError(f"{where}: not a count: {text!r}")
    return int(text.replace(",", ""))


def fiscal_months(sfy: int) -> list[str]:
    """The twelve months of a state fiscal year, July of the year before to June."""
    return [f"{sfy - 1 if n >= 7 else sfy:04d}-{n:02d}" for n in MONTH_NUMBERS]


def _header(lines: list[str], sfy: int, where: str) -> str:
    """Check the two header lines against the fiscal year and return the table's measure."""
    years, months = lines[1].split(" "), lines[2].split(" ")
    want_years = [str(sfy - 1)] * 6 + [str(sfy)] * 6 + ["FY", f"'{sfy % 100:02d}"]
    if years[1:] != want_years:
        raise ParseError(f"{where}: years line is not SFY {sfy}: {lines[1]!r}")
    if months[-13:] != FISCAL_MONTHS + ["Average"]:
        raise ParseError(f"{where}: months line changed: {lines[2]!r}")
    label = (years[0], " ".join(months[:-13]))
    if label not in LABELS:
        raise ParseError(f"{where}: unknown table label {label[0]!r} / {label[1]!r}")
    return LABELS[label]


def _table(lines: list[str], sfy: int, where: str) -> tuple[str, dict[str, list[int]], str]:
    """measure, row name -> one value per published month (the average checked and dropped), and
    the text under State Totals (the footnote and the page code) as one string."""
    measure = _header(lines, sfy, where)
    body = lines[3:]
    if len(body) < len(ROW_NAMES):
        raise ParseError(f"{where}: {len(body)} lines under the header, expected {len(ROW_NAMES)} rows")
    table: dict[str, list[int]] = {}
    for name, line in zip(ROW_NAMES, body):
        if not line.startswith(name + " "):
            raise ParseError(f"{where}: expected row {name!r}, found {line!r}")
        cells = line[len(name) + 1 :].split(" ")
        table[name] = [_cell(c, measure, f"{where} row {name!r}") for c in cells]
    for line in body[len(ROW_NAMES) :]:
        # Below State Totals come a footnote, sometimes several lines long, and the page code. A
        # line whose last two words are cells as the tables print them (counts with thousands
        # commas, dollars with cents) is another row; a footnote ending in a date ("February 27,
        # 2026") is not.
        words = line.split(" ")
        if len(words) > 2 and all(_COUNT.match(w) or _DOLLARS.match(w) for w in words[-2:]):
            raise ParseError(f"{where}: a row of figures after {STATE_ROW_NAME!r}: {line!r}")
    widths = {len(v) for v in table.values()}
    if len(widths) != 1:
        short = sorted(n for n, v in table.items() if len(v) != max(widths))
        raise ParseError(f"{where}: rows differ in length (shorter: {short}); a cell is blank")
    n = widths.pop() - 1  # the last cell is the fiscal-year average
    if not 1 <= n <= 12:
        raise ParseError(f"{where}: {n + 1} cells a row; expected 2 to 13")
    for name, v in table.items():
        # The average of the n months, to the nearest whole count or cent, a tie either way.
        # A blank month or a blank average leaves a last cell that is no such average.
        total, average = sum(v[:n]), v[n]
        if abs(2 * (average * n - total)) > n:
            raise ParseError(f"{where} row {name!r}: the last cell, {average}, is not the average of the {n} before it "
                             f"({total}/{n}); a month or the average is blank")
    return measure, {name: v[:n] for name, v in table.items()}, " ".join(body[len(ROW_NAMES) :])


def snap_pages(data: bytes) -> list[tuple[int, list[str]]]:
    """(page number, text lines) for each page titled TITLE_PREFIX."""
    pages = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            lines = (page.extract_text() or "").splitlines()
            if len(lines) >= 3 and lines[0].startswith(TITLE_PREFIX):
                pages.append((page.page_number, lines))
    return pages


def parse_report(data: bytes, *, sfy: int, through: str, vintage: str, raw_sha256: str) -> list[StateRow]:
    """Every month one fiscal-year report prints, all three measures.

    sfy and through are the fiscal year and the last month ("YYYY-MM") the file's name carries
    (`fetch.md.sfy_of`, `fetch.md.through_month`)."""
    return parse_pages(snap_pages(data), sfy=sfy, through=through, vintage=vintage, raw_sha256=raw_sha256)


def parse_pages(pages: list[tuple[int, list[str]]], *, sfy: int, through: str, vintage: str, raw_sha256: str) -> list[StateRow]:
    """The rows of one report, from the text lines of its three SNAP pages."""
    if through not in fiscal_months(sfy):
        raise ParseError(f"SFY {sfy}: the file name's last month, {through}, is not in the fiscal year")
    tables: dict[str, dict[str, list[int]]] = {}
    for number, lines in pages:
        where = f"SFY {sfy} page {number}"
        measure, table, footer = _table(lines, sfy, where)
        if measure == "benefits_usd":
            dollars_footer, dollars_where = footer, where
        if measure in tables:
            raise ParseError(f"{where}: a second {measure} table")
        tables[measure] = table
    missing = [m for m in MEASURES if m not in tables]
    if missing:
        raise ParseError(f"SFY {sfy}: no table for {missing}; the pages titled {TITLE_PREFIX!r} changed")
    published = {len(t[STATE_ROW_NAME]) for t in tables.values()}
    if len(published) != 1:
        raise ParseError(f"SFY {sfy}: the three tables print different numbers of months: {sorted(published)}")
    months = fiscal_months(sfy)[: published.pop()]
    if months[-1] != through:
        raise ParseError(f"SFY {sfy}: the tables print {len(months)} months, {months[0]} to {months[-1]}, and the file name says "
                         f"the edition runs through {through}; a month is blank")

    state_funds = {m for m in months if m in STATE_FUNDS}
    for m in state_funds:
        if STATE_FUNDS[m] not in dollars_footer:
            raise ParseError(f"{dollars_where}: the footnote no longer says {STATE_FUNDS[m]!r}")
    if "state funds" in dollars_footer.lower() and not state_funds:
        raise ParseError(f"{dollars_where}: the footnote speaks of state funds for a month STATE_FUNDS does not name: {dollars_footer!r}")

    rows: list[StateRow] = []
    for measure in MEASURES:
        table = tables[measure]
        for i, month in enumerate(months):
            total = table[STATE_ROW_NAME][i]
            parts = sum(table[name][i] for name in JURISDICTIONS)
            known = KNOWN_MISMATCHES.get((measure, month))
            if known is not None and (parts, total) != known:
                raise ParseError(f"SFY {sfy} {measure} {month}: rows sum to {parts} and the total prints {total}; the known mismatch is {known}")
            if known is None and parts != total:
                raise ParseError(f"SFY {sfy} {measure} {month}: the 24 rows sum to {parts}, {STATE_ROW_NAME} prints {total}")
            if month < FIRST_MONTH:
                continue
            doubtful = measure == "persons" and month in DOUBTFUL_PERSONS
            if doubtful and table["Baltimore City"][i] != DOUBTFUL_PERSONS[month]:
                raise ParseError(f"SFY {sfy} {measure} {month}: Baltimore City prints {table['Baltimore City'][i]}, and DOUBTFUL_PERSONS "
                                 f"names {DOUBTFUL_PERSONS[month]}; the month was revised")
            for name in ROW_NAMES:
                fips = JURISDICTIONS.get(name)
                value = table[name][i]
                flags: list[str] = []
                if name == STATE_ROW_NAME:
                    flags.append("state_total")
                    if parts != total:
                        flags.append("component_mismatch")
                elif doubtful:
                    flags.append(DOUBT_FLAG)
                if measure == "benefits_usd":
                    if month in state_funds:
                        flags.append(STATE_FUNDS_FLAG)
                    if value % 100:
                        flags.append("cents_rounded")
                    value = _dollars(value)
                rows.append(
                    StateRow(
                        state_fips=STATE_FIPS,
                        county_fips=fips,
                        source_unit_id=f"md:{fips}" if fips else STATE_UNIT_ID,
                        source_unit_name=name,
                        month=month,
                        measure=measure,
                        value=value,
                        flags=tuple(flags),
                        source_id=SOURCE_ID,
                        vintage=vintage,
                        raw_sha256=raw_sha256,
                    )
                )
    return rows


def parse_editions(files: list[tuple[int, str, bytes, str, str]]) -> tuple[list[StateRow], list[str]]:
    """files: (sfy, through, bytes, vintage, sha256), one per archived edition, in any order.

    Returns the rows of the newest edition that prints each month, and the months for which an
    older edition printed a different value in any cell. Of two editions of one fiscal year, the
    one that prints more months is the newer whatever the date it was archived (an in-progress
    edition can be archived after the final one, from a Wayback capture); between editions that
    print the same months, the later archive date is the newer."""
    if not files:
        raise ParseError("no Maryland report to read")
    # month -> ((months the edition prints, vintage), cell values, rows), one per edition printing it
    by_month: dict[str, list[tuple[tuple[int, str], dict[tuple[str, str], int | None], list[StateRow]]]] = {}
    for sfy, through, data, vintage, sha in files:
        per_month: dict[str, list[StateRow]] = {}
        for r in parse_report(data, sfy=sfy, through=through, vintage=vintage, raw_sha256=sha):
            per_month.setdefault(r.month, []).append(r)
        key = (fiscal_months(sfy).index(through) + 1, vintage)
        for month, rs in per_month.items():
            by_month.setdefault(month, []).append((key, {(r.source_unit_id, r.measure): r.value for r in rs}, rs))
    rows: list[StateRow] = []
    revised: list[str] = []
    for month in sorted(by_month):
        copies = sorted(by_month[month], key=lambda c: c[0])
        if len({c[0] for c in copies}) != len(copies):
            raise ParseError(f"{month}: two editions that print the same months and were archived on one date print it; "
                             f"which is newer is unknown")
        newest = copies[-1]
        if any(c[1] != newest[1] for c in copies[:-1]):
            revised.append(month)
        rows += newest[2]
    if not rows:
        raise ParseError(f"no month from {FIRST_MONTH} in any report")
    return rows, revised
