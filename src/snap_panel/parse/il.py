"""Parse an Illinois IDHS "SNAP Data by Servicing Office" month page.

The first table on the page has the header `Office Number | Office |
Households | Persons`: one row per numbered downstate Family Community
Resource Center, then summary rows. Measures are `households` and `persons`;
the pages carry nothing else.

    numbered office rows   unit il:<number>   county_fips from crosswalk.il
    COOK COUNTY            unit il:cook       17031; all of Cook, Chicago included
    SPECIALTY OFFICES      unit il:specialty  no county (medical field operations, All Kids, ...)
    TOTAL STATE            unit il:state      no county, flag state_total
    DOWNSTATE              not emitted; must equal the sum of the numbered rows

Units are keyed on the office number, never the name: names change spelling
from month to month ("Madions County Granite City FCRC", "St. Clari County
FCRC"), and changed style altogether between 2023 ("Kane - Elgin") and 2025
("Kane County Elgin FCRC"). A printed name must still be closer to its own
office's names than to any other office's, which catches a renumbering
without tripping on typos.

July 2025 is a series break. Pages before it have no SPECIALTY OFFICES row,
their TOTAL STATE is DOWNSTATE plus COOK COUNTY, and that total runs 0 to 4%
above FNA. From July 2025 the specialty row appears and the total is within
0.15% of FNA persons and households, exactly equal in most months. Between June and July 2025
Cook lost 25,241 persons and the downstate offices 32,948, while FNA rose by
18,173: cases moved out of the offices, presumably into the specialty row,
and the count changed definition. Every July 2025 row carries `series_break`,
and il:specialty is null with `not_reported` before it. The parser refuses a
page whose SPECIALTY OFFICES row is present before SPECIALTY_FROM or missing
after it, since that would mean IDHS revised the history.

TOTAL STATE gets `component_mismatch` when it differs from the sum of the
emitted units.

The benefit month comes from the page heading ("July 2025 - SNAP Data by
Servicing Office"), checked against the month the year page labeled the link
with, and against the table summary when the summary names a month.

The parser refuses (ParseError naming the file) an unknown or repeated office
number, a name that matches another office better than its own, a moved or
renamed column, a summary row it does not know, a non-integer count, a
DOWNSTATE row that differs from its offices, an office that disappears, a gap
in the months, and a consolidated-offices table ("Office Consolidated With",
present on every page so far) that disagrees with crosswalk.il.CONSOLIDATED.
"""

from __future__ import annotations

import difflib
import re
from html.parser import HTMLParser

from snap_panel.crosswalk.il import CONSOLIDATED, COOK_FIPS, OFFICES, check_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "il"
STATE_FIPS = "17"
STATE_UNIT_ID = "il:state"
COOK_UNIT_ID = "il:cook"
SPECIALTY_UNIT_ID = "il:specialty"
FIRST_MONTH = "2023-01"
SPECIALTY_FROM = "2025-07"  # first month with a SPECIALTY OFFICES row; a series break, see above

HEADER = ["Office Number", "Office", "Households", "Persons"]
MEASURES = ["households", "persons"]
SUMMARY_ROWS = {"DOWNSTATE", "COOK COUNTY", "SPECIALTY OFFICES", "TOTAL STATE"}
# Summary rows print an empty or "-" name cell.
SUMMARY_NAME_CELLS = {"", "-"}
CONSOLIDATED_HEADER = ["Office", "Office Consolidated With"]  # last two cells; the first is "Office Number" or "Office"
NAME_SIMILARITY = 0.75

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MONTH_FILE = re.compile(r"(\d{4}-\d{2})_item-\d+\.html")

# "February 2023- Snap Data by Servicing Office": spacing and case vary.
_HEADING = re.compile(r"(" + "|".join(MONTHS) + r") (\d{4}) ?- SNAP Data by Servicing Office", re.IGNORECASE)
_SUMMARY_MONTH = re.compile(r"(" + "|".join(MONTHS) + r") (\d{4})", re.IGNORECASE)
_OFFICE_NUMBER = re.compile(r"\d{3}")
_COUNT = re.compile(r"\d{1,3}(,\d{3})*")
_NAME_NOISE = re.compile(r"\b(county|fcrc|idhs|family|community|resource|center)\b|[^a-z ]")


class _Tables(HTMLParser):
    """Collects the <h1> text and every <table>: its summary attribute and rows of cell text.

    A cell spanning n columns is followed by n - 1 empty cells, so February
    2023's `<th colspan="2">Downstate</th>` lines up with the other months."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.h1: list[str] = []
        self.tables: list[tuple[str, list[list[str]]]] = []
        self._in_h1 = False
        self._depth = 0
        self._cell: list[str] | None = None
        self._span = 1

    def handle_starttag(self, tag, attrs):
        if tag == "h1":
            self._in_h1 = True
            self.h1.append("")
        elif tag == "table":
            self._depth += 1
            if self._depth > 1:
                raise ParseError("nested <table>")
            self.tables.append((dict(attrs).get("summary") or "", []))
        elif self._depth and tag == "tr":
            self.tables[-1][1].append([])
        elif self._depth and tag in ("td", "th"):
            self._cell = []
            span = dict(attrs).get("colspan") or "1"
            if not span.isdigit() or int(span) < 1:
                raise ParseError(f"colspan {span!r}")
            self._span = int(span)

    def handle_endtag(self, tag):
        if tag == "h1":
            self._in_h1 = False
        elif tag == "table":
            self._depth -= 1
        elif self._depth and tag in ("td", "th") and self._cell is not None:
            if not self.tables[-1][1]:
                raise ParseError("table cell outside a row")
            self.tables[-1][1][-1].extend([" ".join("".join(self._cell).split())] + [""] * (self._span - 1))
            self._cell = None

    def handle_data(self, data):
        if self._in_h1:
            self.h1[-1] += data
        if self._cell is not None:
            self._cell.append(data)


def _month_of(match: re.Match) -> str:
    return f"{int(match.group(2)):04d}-{MONTHS.index(match.group(1).capitalize()) + 1:02d}"


def _count(text: str, where: str) -> int:
    if not _COUNT.fullmatch(text):
        raise ParseError(f"{where}: not a count: {text!r}")
    return int(text.replace(",", ""))


def _plain(name: str) -> str:
    return " ".join(_NAME_NOISE.sub(" ", name.lower()).split())


def _similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _plain(a), _plain(b)).ratio()


def closest_office(printed: str) -> tuple[str, float]:
    """(office number, similarity) of the crosswalk office whose names best match a printed name.

    Names are compared after dropping case, punctuation and the words County,
    FCRC and the like, against every name IDHS has used for each office."""
    return max(((o.number, max(_similarity(printed, n) for n in o.names)) for o in OFFICES.values()), key=lambda t: t[1])


def name_matches(printed: str, number: str) -> bool:
    """Whether a printed name is office `number` with at most a typo: it must be
    close to one of that office's names and closer to it than to any other office."""
    best, score = closest_office(printed)
    return best == number and score >= NAME_SIMILARITY


def _check_consolidated(rows: list[list[str]], where: str) -> None:
    """The "Office Consolidated With" table must say what crosswalk.CONSOLIDATED says."""
    seen: dict[str, str] = {}
    for cells in rows[1:]:
        if len(cells) != 3 or not _OFFICE_NUMBER.fullmatch(cells[0]):
            raise ParseError(f"{where}: consolidated-offices row {cells!r} is not 'number | office | consolidated with'")
        number, county, target = cells
        if number not in CONSOLIDATED:
            raise ParseError(f"{where}: consolidated office {number} {county!r} is not in crosswalk.il.CONSOLIDATED")
        want_county, want_office = CONSOLIDATED[number]
        if _similarity(county, want_county) < NAME_SIMILARITY:
            raise ParseError(f"{where}: consolidated office {number} is {county!r}, crosswalk says {want_county!r}")
        # The target is a surviving office, or a closed one (Moultrie -> "Douglas") followed to its office.
        via = next((CONSOLIDATED[n][1] for n in CONSOLIDATED if _plain(CONSOLIDATED[n][0]) == _plain(target)), None)
        office = via or closest_office(target)[0]
        if office != want_office or (via is None and closest_office(target)[1] < NAME_SIMILARITY):
            raise ParseError(f"{where}: {county} consolidated with {target!r}, crosswalk says office {want_office}")
        seen[number] = county
    if set(seen) != set(CONSOLIDATED):
        raise ParseError(f"{where}: consolidated-offices table lacks {sorted(set(CONSOLIDATED) - set(seen))}")


def parse_page(data: bytes, *, expected_month: str, where: str) -> tuple[str, dict[str, tuple[str, list[int]]], dict[str, list[int]]]:
    """(month, {office number: (printed name, [households, persons])}, {summary row: values})."""
    p = _Tables()
    p.feed(data.decode("utf-8"))
    p.close()

    headings = [m for h in p.h1 if (m := _HEADING.fullmatch(" ".join(h.split())))]
    if len(headings) != 1:
        raise ParseError(f"{where}: expected one '<Month> <Year> - SNAP Data by Servicing Office' heading, found {p.h1!r}")
    month = _month_of(headings[0])
    if month != expected_month:
        raise ParseError(f"{where}: page is for {month} but was labeled {expected_month}")

    found = [(s, rows) for s, rows in p.tables if rows and rows[0][:2] == HEADER[:2] and len(rows[0]) == len(HEADER)]
    if len(found) != 1:
        raise ParseError(f"{where}: expected one table headed {HEADER}, found {len(found)}")
    consolidated = [rows for _, rows in p.tables if rows and rows[0][-2:] == CONSOLIDATED_HEADER]
    if len(consolidated) > 1:
        raise ParseError(f"{where}: {len(consolidated)} consolidated-offices tables")
    if consolidated:
        _check_consolidated(consolidated[0], where)

    summary, rows = found[0]
    if rows[0] != HEADER:
        raise ParseError(f"{where}: column header changed: {rows[0]!r}")
    if (sm := _SUMMARY_MONTH.search(summary)) and _month_of(sm) != month:
        raise ParseError(f"{where}: table summary {summary!r} names another month than {month}")

    offices: dict[str, tuple[str, list[int]]] = {}
    totals: dict[str, list[int]] = {}
    for cells in rows[1:]:
        if len(cells) != len(HEADER):
            raise ParseError(f"{where}: row has {len(cells)} cells, expected {len(HEADER)}: {cells!r}")
        # Summary labels are upper case except in February 2023 ("Downstate").
        key, name = (cells[0].upper() if cells[0].upper() in SUMMARY_ROWS else cells[0]), cells[1]
        row_where = f"{where} row {key!r}"
        values = [_count(c, row_where) for c in cells[2:]]
        if _OFFICE_NUMBER.fullmatch(key):
            if key not in OFFICES:
                raise ParseError(f"{row_where} {name!r}: office number not in crosswalk.il")
            if not name_matches(name, key):
                raise ParseError(f"{row_where}: name {name!r} does not look like office {key} {OFFICES[key].names[0]!r}")
            if key in offices:
                raise ParseError(f"{row_where}: office appears twice")
            offices[key] = (name, values)
        elif key in SUMMARY_ROWS:
            if name not in SUMMARY_NAME_CELLS:
                raise ParseError(f"{row_where}: summary row has a name cell {name!r}")
            if key in totals:
                raise ParseError(f"{row_where}: appears twice")
            totals[key] = values
        else:
            raise ParseError(f"{row_where}: neither a three-digit office number nor a known summary row")

    for need in ("DOWNSTATE", "COOK COUNTY", "TOTAL STATE"):
        if need not in totals:
            raise ParseError(f"{where}: no {need} row")
    downstate = [sum(v[i] for _, v in offices.values()) for i in range(len(MEASURES))]
    if downstate != totals["DOWNSTATE"]:
        raise ParseError(f"{where}: DOWNSTATE {totals['DOWNSTATE']} is not the sum of the {len(offices)} office rows {downstate}")
    return month, offices, totals


def _next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def parse_month_pages(pages: list[tuple[bytes, str, str, str, str]], *, first_month: str = FIRST_MONTH, county_codes_path=None) -> list[StateRow]:
    """pages: (bytes, vintage, raw_sha256, labeled month YYYY-MM, file name) per month page.

    Months before first_month are skipped; a month missing between the first
    and last page, or given twice, raises. The office set is compared month to
    month: an office that appears after the first month emitted gets
    `series_break` on its first month, and an office that disappears raises,
    because its cases moved somewhere the crosswalk does not yet say."""
    check_crosswalk(county_codes_path)
    pages = sorted((p for p in pages if p[3] >= first_month), key=lambda p: p[3])
    labels = [p[3] for p in pages]
    for a, b in zip(labels, labels[1:]):
        if b != _next_month(a):
            raise ParseError(f"month pages go from {a} to {b}; a month is missing or labeled twice")
    rows: list[StateRow] = []
    previous: set[str] | None = None
    for data, vintage, sha, label, name in pages:
        month, offices, totals = parse_page(data, expected_month=label, where=name)
        current = set(offices)
        if previous is not None and previous - current:
            raise ParseError(f"{name}: offices {sorted(previous - current)} reported in the month before {month} and not in it")
        added = current - previous if previous is not None else set()
        previous = current

        def row(unit: str, fips: str | None, printed: str, measure: str, value: int | None, flags: tuple[str, ...]) -> StateRow:
            return StateRow(
                state_fips=STATE_FIPS,
                county_fips=fips,
                source_unit_id=unit,
                source_unit_name=printed,
                month=month,
                measure=measure,
                value=value,
                flags=flags,
                source_id=SOURCE_ID,
                vintage=vintage,
                raw_sha256=sha,
            )

        if ("SPECIALTY OFFICES" in totals) != (month >= SPECIALTY_FROM):
            raise ParseError(f"{name}: SPECIALTY OFFICES row {'present' if 'SPECIALTY OFFICES' in totals else 'missing'} in {month}; expected from {SPECIALTY_FROM} on only")
        brk = ("series_break",) if month == SPECIALTY_FROM else ()

        units: list[tuple[str, str | None, str, list[int | None], tuple[str, ...]]] = []
        for number, (printed, values) in sorted(offices.items()):
            new = ("series_break",) if number in added and not brk else ()
            units.append((f"il:{number}", OFFICES[number].county_fips, printed, values, brk + new))
        units.append((COOK_UNIT_ID, COOK_FIPS, "COOK COUNTY", totals["COOK COUNTY"], brk))
        if "SPECIALTY OFFICES" in totals:
            units.append((SPECIALTY_UNIT_ID, None, "SPECIALTY OFFICES", totals["SPECIALTY OFFICES"], brk))
        else:
            units.append((SPECIALTY_UNIT_ID, None, "SPECIALTY OFFICES", [None] * len(MEASURES), ("not_reported",)))

        for i, measure in enumerate(MEASURES):
            unit_sum = 0
            for unit, fips, printed, values, flags in units:
                rows.append(row(unit, fips, printed, measure, values[i], flags))
                unit_sum += values[i] or 0
            total = totals["TOTAL STATE"][i]
            mismatch = ("component_mismatch",) if total != unit_sum else ()
            rows.append(row(STATE_UNIT_ID, None, "TOTAL STATE", measure, total, ("state_total",) + brk + mismatch))
    return rows
