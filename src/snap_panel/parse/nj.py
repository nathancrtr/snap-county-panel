"""Parse Table 7 of a New Jersey DFD Current Program Statistics (CPS) PDF.

The CPS report runs to 23 or 24 pages covering several programs. Table 7,
"NJ SNAP NUMBER OF PARTICIPATING HOUSEHOLDS, PERSONS, ADULTS AND CHILDREN BY
COUNTRY [sic] FOR <MONTH> <YYYY>", has one row per county (21, upper case) and
an `NJ TOTAL` row, each with ten columns:

    WFNJ/TANF households        -> households_tanf
    Other low income households    (not emitted; total minus TANF)
    TOTAL households            -> households
    % Chng (1 Yr)                  (skipped)
    Adults                      -> persons_adults
    Children                    -> persons_children
    TOTAL persons               -> persons
    % Chng (1 Yr)                  (skipped)
    Age 60+                     -> persons_age_60plus
    People with a disability    -> persons_disabled

Age 60+ and disability are independent subsets of persons (the page's own
footnote); a person can be in both. The table has no benefit dollars.

pdfplumber splits some numbers into fragments that touch ("7" "39,593", or
"7" ",419"), so values are rebuilt from word positions: touching numeric
fragments are joined, then each value is placed in the column whose header
word's right edge is nearest, bounded by midpoints, because the numbers are
right-aligned. A column with no value is null and flagged `suppressed`. A
count that is not an integer, a second value in one column, or a % column
holding anything but a percentage or a caseload marker (`∆`, `*`, `#`)
raises. Households TANF + other must equal households total, and adults +
children must equal persons, in every row; a row that does not add up raises,
because that is how a token placed in the wrong column shows itself.

The `NJ TOTAL` row is emitted as unit "nj:state" with county_fips None and
the flag `state_total`; a measure gets `component_mismatch` when it differs
from the sum of the 21 counties.

The month comes from the table title, must equal the chart caption below the
table ("<MONTH> <YYYY> by County") and, when given, the month the index page
labeled the file with.

Two months carry a flag of their own (decided 2026-12-22; docs/sources/nj.md, *In
brief*), and each stops the parse if NJ TOTAL's persons are not the figure named
here. July 2025: eight counties' counts fall 4 to 6 percent for the month and
return in August, and their rows carry `unexplained_spike`. May 2026: adults fall
a month before households do, so adults per household drop for the month in every
county but Cape May; the adults and persons of those 20 counties and NJ TOTAL carry
`doubtful_value`.
"""

from __future__ import annotations

import io
import re
from collections import Counter
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.counties import counties_for_state
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "nj"
STATE_FIPS = "34"
STATE_UNIT_ID = "nj:state"
STATE_ROW_NAME = "NJ TOTAL"
FIRST_MONTH = "2023-01"

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]

DIP_MONTH = "2025-07"
DIP_COUNTIES = frozenset({"BURLINGTON", "CAMDEN", "CUMBERLAND", "MERCER", "MIDDLESEX", "MONMOUTH", "MORRIS", "PASSAIC"})
DOUBT_MONTH = "2026-05"
DOUBT_MEASURES = frozenset({"persons", "persons_adults"})
NOT_DOUBTED = frozenset({"CAPE MAY"})
DOUBT_FLAG = "doubtful_value"
# NJ TOTAL's persons as printed in the two months: a report issued again with other figures stops the parse.
FLAGGED_TOTALS = {DIP_MONTH: 793116, DOUBT_MONTH: 748124}

PAGE_HEADER = "New Jersey Department of Human Services Division of Family Development"
TABLE_MARK = "NUMBER OF PARTICIPATING HOUSEHOLDS"
_TITLE = re.compile(
    r"^TABLE 7 ?: NJ SNAP NUMBER OF PARTICIPATING HOUSEHOLDS, PERSONS, ADULTS AND CHILDREN BY COUNTRY FOR ([A-Z]+) (\d{4})$"
)
HEADER_LINES = [
    "HOUSEHOLDS PERSONS",
    "WFNJ/ Other TOTAL % Chng Adults Children TOTAL % Chng Age 60+ People with",
    "County TANF low income (1 Yr) (1 Yr) a disability",
]
LEGEND_PREFIX = "∆=higher caseload % change"
CHART_TITLE = "Total NJ SNAP Recipients"
_CAPTION = re.compile(r"^([A-Z]+) (\d{4}) by County$")

# (header line index, word, occurrence) whose right edge anchors each column, left to right.
COLUMN_ANCHORS = [
    (2, "TANF", 0),
    (2, "income", 0),
    (1, "TOTAL", 0),
    (2, "Yr)", 0),
    (1, "Adults", 0),
    (1, "Children", 0),
    (1, "TOTAL", 1),
    (2, "Yr)", 1),
    (1, "60+", 0),
    (2, "disability", 0),
]
COLUMN_NAMES = ["WFNJ/TANF", "Other low income", "households TOTAL", "households % Chng", "Adults", "Children", "persons TOTAL", "persons % Chng", "Age 60+", "People with a disability"]
HH_TANF, HH_OTHER, HH_TOTAL, HH_PCT, ADULTS, CHILDREN, PERSONS, PERSONS_PCT, AGE60P, DISABLED = range(10)
PCT_COLUMNS = {HH_PCT, PERSONS_PCT}

# column -> measure, for the columns that are emitted
MEASURES = {
    HH_TOTAL: "households",
    PERSONS: "persons",
    HH_TANF: "households_tanf",
    ADULTS: "persons_adults",
    CHILDREN: "persons_children",
    AGE60P: "persons_age_60plus",
    DISABLED: "persons_disabled",
}

_COUNT = re.compile(r"^(\d{1,3}(,\d{3})*|\d+)$")
_FRAGMENT = re.compile(r"^[\d,]+$")
_MARKED_NUMBER = re.compile(r"^(?:∆|\*)([\d,]+)$")
_PCT = re.compile(r"^-?\d+\.\d%(∆|\*|#+|\d{1,2}/\d{1,2}/\d{4})?$")
_MARKER = re.compile(r"^(∆|\*|#+)$")
_DATE = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")
# Two fragments of one number touch; separate words on this page are at least a space apart.
_TOUCH = 0.5
# Text smaller than this share of the table's digit size is dropped. June 2025 has a stray "3"
# under the NJ TOTAL row at two-thirds size that does not show on the rendered page; the
# smallest printed text elsewhere on the page is at least 0.76 of it in every issue from 2023.
_SMALL_TEXT = 0.72


def _lines(page) -> list[list[dict]]:
    """Words grouped into lines by their top edge, each line sorted left to right."""
    words = sorted(page.extract_words(return_chars=True), key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _text(line: list[dict]) -> str:
    return " ".join(w["text"] for w in line)


def _month(name: str, year: str, where: str) -> str:
    if name not in MONTHS:
        raise ParseError(f"{where}: {name!r} is not a month")
    return f"{int(year):04d}-{MONTHS.index(name) + 1:02d}"


def _join_fragments(words: list[dict]) -> list[dict]:
    """Join numeric words that touch ("7" + "39,593") into one word."""
    out: list[dict] = []
    for w in words:
        prev = out[-1] if out else None
        if prev and w["x0"] - prev["x1"] < _TOUCH and _FRAGMENT.match(prev["text"]) and _FRAGMENT.match(w["text"]):
            out[-1] = {**prev, "text": prev["text"] + w["text"], "x1": w["x1"]}
        else:
            out.append(dict(w))
    return out


def _find_table_page(pdf) -> tuple[int, list[list[dict]]]:
    hits = []
    for page in pdf.pages:
        text = page.extract_text() or ""
        if "TABLE 7" in text and TABLE_MARK in text:
            hits.append(page)
    if len(hits) != 1:
        raise ParseError(f"expected one page with TABLE 7 {TABLE_MARK!r}, found {len(hits)}")
    page = hits[0]
    sizes = Counter(round(c["size"], 2) for c in page.chars if c["text"].isdigit())
    if not sizes:
        raise ParseError(f"page {page.page_number}: Table 7 has no digits")
    floor = _SMALL_TEXT * sizes.most_common(1)[0][0]
    page = page.filter(lambda obj: obj.get("object_type") != "char" or obj["size"] >= floor)
    return page.page_number, _lines(page)


def parse_pdf(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
) -> list[StateRow]:
    """expected_month: YYYY-MM the index page labeled the file with; a mismatch raises."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        page_no, lines = _find_table_page(pdf)
    texts = [_text(line) for line in lines]
    where = f"page {page_no}"

    if not texts[0].startswith(PAGE_HEADER):
        raise ParseError(f"{where}: page header changed: {texts[0]!r}")
    try:
        head = texts.index(HEADER_LINES[0])
    except ValueError:
        raise ParseError(f"{where}: no column header line {HEADER_LINES[0]!r}") from None
    title = " ".join(texts[1:head])
    m = _TITLE.match(title)
    if not m:
        raise ParseError(f"{where}: Table 7 title changed: {title!r}")
    month = _month(m.group(1), m.group(2), where)
    where = f"{month} {where}"
    if expected_month is not None and month != expected_month:
        raise ParseError(f"{where}: PDF is for {month} but was labeled {expected_month}")
    for i, want in enumerate(HEADER_LINES):
        if head + i >= len(texts) or texts[head + i] != want:
            got = texts[head + i] if head + i < len(texts) else None
            raise ParseError(f"{where}: column header line {i + 1} changed: {got!r}, expected {want!r}")
    header = lines[head : head + len(HEADER_LINES)]

    rights = []
    for line_i, word, occurrence in COLUMN_ANCHORS:
        rights.append([w for w in header[line_i] if w["text"] == word][occurrence]["x1"])
    if rights != sorted(rights):
        raise ParseError(f"{where}: column headers out of order: {rights}")
    bounds = [(a + b) / 2 for a, b in zip(rights, rights[1:])]
    name_limit = header[1][0]["x0"]  # left edge of "WFNJ/"

    body_start = head + len(HEADER_LINES)
    end = next((i for i in range(body_start, len(texts)) if texts[i].startswith(LEGEND_PREFIX)), None)
    if end is None:
        raise ParseError(f"{where}: legend {LEGEND_PREFIX!r} not found below the table")
    if end + 2 >= len(texts) or texts[end + 1] != CHART_TITLE:
        raise ParseError(f"{where}: expected {CHART_TITLE!r} below the legend")
    c = _CAPTION.match(texts[end + 2])
    if not c or _month(c.group(1), c.group(2), where) != month:
        raise ParseError(f"{where}: chart caption {texts[end + 2]!r} disagrees with the title month")

    counties = {name.upper(): county for name, county in counties_for_state(STATE_FIPS, county_codes_path).items()}
    parsed: dict[str, tuple[str | None, str, list[int | None]]] = {}  # unit -> (county_fips, name, values)
    for line in lines[body_start:end]:
        name = " ".join(w["text"] for w in line if w["x1"] <= name_limit)
        row_where = f"{where} row {name!r}"
        cells: list[list[str]] = [[] for _ in COLUMN_ANCHORS]
        for w in _join_fragments([w for w in line if w["x1"] > name_limit]):
            text = w["text"]
            marked = _MARKED_NUMBER.match(text)
            if marked:
                # A marker printed against the next column's number ("∆23,125"); the number keeps its right edge.
                text = marked.group(1)
            pct = _PCT.match(text)
            if pct and pct.group(1):
                # A marker or date printed against the percentage ("-2.7%6/1/2025"); place it by the "%".
                w = {**w, "x1": w["chars"][text.index("%")]["x1"]}
            if _MARKER.match(text) or _DATE.match(text):
                # Markers and stray dates trail a % value and spill right, so they are placed by their left edge.
                col = sum(w["x0"] > b for b in bounds)
                if col not in PCT_COLUMNS:
                    raise ParseError(f"{row_where}: {text!r} sits in column {COLUMN_NAMES[col]}, not a % column")
                continue
            cells[sum(w["x1"] > b for b in bounds)].append(text)
        values: list[int | None] = [None] * len(COLUMN_ANCHORS)
        for col, toks in enumerate(cells):
            if col in PCT_COLUMNS:
                if len(toks) > 1 or any(not _PCT.match(t) for t in toks):
                    raise ParseError(f"{row_where}: column {COLUMN_NAMES[col]} holds {toks}, not one percentage")
                continue
            if len(toks) > 1:
                raise ParseError(f"{row_where}: two values in column {COLUMN_NAMES[col]}: {toks}")
            if toks:
                if not _COUNT.match(toks[0]):
                    raise ParseError(f"{row_where}: column {COLUMN_NAMES[col]}: not a count: {toks[0]!r}")
                values[col] = int(toks[0].replace(",", ""))
        for parts, total in (((HH_TANF, HH_OTHER), HH_TOTAL), ((ADULTS, CHILDREN), PERSONS)):
            got = [values[i] for i in (*parts, total)]
            if None not in got and got[0] + got[1] != got[2]:
                raise ParseError(
                    f"{row_where}: {COLUMN_NAMES[parts[0]]} {got[0]} + {COLUMN_NAMES[parts[1]]} {got[1]} != {COLUMN_NAMES[total]} {got[2]}"
                )
        if name == STATE_ROW_NAME:
            unit, fips = STATE_UNIT_ID, None
        elif name in counties:
            fips = counties[name].county_fips
            unit = f"{SOURCE_ID}:{fips}"
        else:
            raise ParseError(f"{row_where}: not a New Jersey county")
        if unit in parsed:
            raise ParseError(f"{row_where}: appears twice")
        parsed[unit] = (fips, name, values)

    if STATE_UNIT_ID not in parsed:
        raise ParseError(f"{where}: no {STATE_ROW_NAME!r} row")
    missing = sorted(set(counties) - {n for _, n, _ in parsed.values()})
    if missing:
        raise ParseError(f"{where}: counties missing: {missing}")

    county_sums = {
        col: sum(v[col] for u, (_, _, v) in parsed.items() if u != STATE_UNIT_ID and v[col] is not None) for col in MEASURES
    }
    total = parsed[STATE_UNIT_ID][2][PERSONS]
    if month in FLAGGED_TOTALS and total != FLAGGED_TOTALS[month]:
        raise ParseError(f"{where}: {STATE_ROW_NAME} persons are {total}, and FLAGGED_TOTALS names {FLAGGED_TOTALS[month]}; the month was reissued")
    rows: list[StateRow] = []
    for unit, (fips, name, values) in parsed.items():
        for col, measure in MEASURES.items():
            v = values[col]
            flags: list[str] = []
            if unit == STATE_UNIT_ID:
                flags.append("state_total")
            if v is None:
                flags.append("suppressed")
            elif unit == STATE_UNIT_ID and v != county_sums[col]:
                flags.append("component_mismatch")
            if month == DIP_MONTH and name in DIP_COUNTIES:
                flags.append("unexplained_spike")
            if month == DOUBT_MONTH and measure in DOUBT_MEASURES and name not in NOT_DOUBTED:
                flags.append(DOUBT_FLAG)
            rows.append(
                StateRow(
                    state_fips=STATE_FIPS,
                    county_fips=fips,
                    source_unit_id=unit,
                    source_unit_name=name,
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
