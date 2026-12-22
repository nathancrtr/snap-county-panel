"""Parse an Ohio PAMS Caseload Summary Report PDF into long rows.

Each report covers one month and three programs. Page 1 is a title page
("Caseload Summary Statistics Report" then "May 2026"), page 2 defines terms,
page 3 ("Summary Data") gives statewide OWF and SNAP individuals and total
issuance, then come the OWF county table and the SNAP county table, each
running over two pages. Every page after the first ends with the month as a
footer. The SNAP table's first column is "Issuance County" (the county that
issued the benefit; "Issuance" is printed above "County"), then per unit:

    Households      -> households
    Active Members  -> persons
    Adults          -> persons_adults    (Ohio's key terms: over age 22)
    Children        -> persons_children  (under 22 and living with a parent)

A unit name that wraps onto a second line is joined to it; the crosswalk then
refuses the joined name unless it is a known unit, so a row printed with no
figures at all cannot silently merge into its neighbor.

The units are 83 counties, two combined units, "No Caseworker Assigned" and
"Statewide" (see `snap_panel.crosswalk.oh`). Statewide is emitted as unit
"oh:state" with county_fips None and the flag `state_total`, plus the SNAP
total issuance from the summary page as its benefits_usd; counties have no
benefit figure, so reconciliation compares that statewide figure with FNA's
dollars (validate/reconcile.py). Its measures get `component_mismatch` when
they differ from the sum of the other units, and any unit's persons gets it
when adults plus children differ from persons.

February 2026 adds Ottawa County's row into "No Caseworker Assigned" and prints
it as Ottawa's own row too, so the units exceed Statewide by exactly Ottawa's
four figures. DOUBLED_ROWS names the row with the values it prints; it is null
with `source_defect` (decided 2026-12-22), and Statewide, which is right and
equals the summary page, is not compared with a sum that lacks it. The named row
printing anything else raises.

From September 2026 the table prints Defiance and Paulding as rows of their
own where it printed "Def/Paulding" (crosswalk.oh `SPLIT_FROM`). The panel
keeps the combined unit, built here and flagged `derived`:

    Def/Paulding  =  Defiance + Paulding, measure by measure

and the two rows are not emitted. A measure either row lacks is null and
`suppressed`. The members printed apart in an earlier month, or beside the
combined row, are refused.

Values are placed in columns by their horizontal center against the header
words, because the numbers are centered under their headings. A column with no
value is null and flagged `suppressed`; a cell that is not a comma-grouped
integer raises.

The month comes from the title page and must match every page footer and,
when given, the month the report list labeled the file with. It is the
month benefits were issued, not the month of eligibility they pay for, so
every row is flagged `issuance_month`. The months are stored as printed. The
October 2025 note says November eligibility is normally issued in October,
which makes the report month one month before the benefit month; comparison
with FNA does not settle it, so the shift is left to a sensitivity check. The
October 2025 report carries a note that the federal shutdown delayed
issuance, and its counts are about a tenth of a normal month because they
count issuances made in the month (its dollars are 0.088 of FNA's, November's
1.857); every row parsed from a report with that note is flagged
`issuance_delayed`. Any other note on the summary page raises.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.oh import COMBINED_UNITS, NAME_ALIASES, SPLIT_FROM, STATE_FIPS, STATE_ROW_NAME, UNASSIGNED_ROW_NAME, CrosswalkError, build_oh_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "oh"
STATE_UNIT_ID = "oh:state"

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

TITLE = "Caseload Summary Statistics Report"
SUMMARY_TITLE = "Summary Data"
SUMMARY_HEADER = ["Individuals in Total Monthly Average Monthly", "Statewide", "Receipt Issuance Issuance"]
# From July 2026 the summary page sets "Average" on a line of its own above the header,
# so the header runs to five lines; the column words the figures are placed by
# ("Individuals in" | "Total Monthly") are the same, on the second line (seen 2026-10-24).
SUMMARY_HEADER_2026_07 = ["Average", "Individuals in Total Monthly", "Statewide Monthly", "Receipt Issuance", "Issuance"]
# A SNAP table whose Statewide row is a copy of an earlier month's, named by month with the
# exact values printed (households, persons, adults, children). The county rows are the
# month's own (they sum to within the usual few thousand of the summary page, as in every
# other issue); the Statewide row is null with `source_defect` and the summary-page check is
# skipped for it. July 2026 prints May 2026's row (seen 2026-10-24). Any other month whose row
# disagrees with its summary page, or this month printing other values, still raises.
STALE_STATE_ROWS = {"2026-07": (667154, 1281674, 749807, 531867)}
DEFECT_FLAG = "source_defect"
# A row that holds another unit's figures on top of its own, by month and printed name, with the
# exact values printed (households, persons, adults, children). February 2026's No Caseworker
# Assigned less Ottawa's row (1,579, 2,850, 1,819 and 1,031) is 13, 14, 13 and 1, an ordinary
# month's (seen 2026-12-22).
DOUBLED_ROWS = {("2026-02", UNASSIGNED_ROW_NAME): (1592, 2864, 1832, 1032)}
# An issue whose page footers all carry an earlier month's name under its own title, named
# by the title's month with the footer text printed. The values are the title month's (they
# differ from the footer month's issue, and the file is named for the title month), so no row
# is flagged. August 2026 prints "July 2026" on every footer (seen 2026-10-24); any other
# disagreement between title and footer still raises.
STALE_FOOTERS = {"August 2026": "July 2026"}
SNAP_TITLE = "Program Detail: Supplemental Nutrition Assistance Program"
SNAP_HEADER = ["SNAP Caseload Demographics", "Issuance"]
COLUMN_HEADER = ["County", "Households", "Active", "Members", "Adults", "Children"]
# header words spanned by each value column, left to right
COLUMNS = [("Households",), ("Active", "Members"), ("Adults",), ("Children",)]
MEASURES = ["households", "persons", "persons_adults", "persons_children"]
SHUTDOWN_NOTE = "Federal Government Shutdown"

_MONTH = re.compile(r"^(" + "|".join(MONTHS) + r") (\d{4})$")
_COUNT = re.compile(r"^\d{1,3}(,\d{3})*$")


def _lines(words: list[dict]) -> list[list[dict]]:
    """Words grouped into lines by their top edge, each line sorted left to right.

    Numbers sit about a point lower than the county name on the same row."""
    lines: list[list[dict]] = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _text(line: list[dict]) -> str:
    return " ".join(w["text"] for w in line)


def _count(cell: str, where: str) -> int:
    if not _COUNT.match(cell):
        raise ParseError(f"{where}: not a count: {cell!r}")
    return int(cell.replace(",", ""))


def report_month(pages: list[list[list[dict]]]) -> tuple[str, str]:
    """(YYYY-MM, printed month) from the title page, checked against every footer."""
    first = [_text(line) for line in pages[0]]
    if len(first) < 2 or first[0] != TITLE:
        raise ParseError(f"page 1: expected title {TITLE!r}, got {first[:2]}")
    m = _MONTH.match(first[1])
    if not m:
        raise ParseError(f"page 1: no report month under the title, got {first[1]!r}")
    printed = first[1]
    allowed = STALE_FOOTERS.get(printed, printed)
    for i, page in enumerate(pages[1:], start=2):
        footer = _text(page[-1]) if page else ""
        if footer != allowed:
            raise ParseError(f"page {i}: footer {footer!r} disagrees with title month {printed!r}")
    return f"{m[2]}-{MONTHS.index(m[1]) + 1:02d}", printed


def _summary(pages: list[list[list[dict]]], printed: str) -> tuple[int, int, bool]:
    """(SNAP individuals, SNAP total issuance, shutdown note present) from the summary page.

    The figures are not reliably on one line with their label: some issues put
    the label a line below, and June 2025 prints the SNAP individuals a line
    below the SNAP issuance. So figures are placed by column (center within the
    first header line's "Individuals in" / "Total Monthly" words) and by order
    within the column, OWF above SNAP, which the labels must confirm."""
    hits = [i for i, p in enumerate(pages) if p and _text(p[0]) == SUMMARY_TITLE]
    if len(hits) != 1:
        raise ParseError(f"{printed}: expected one {SUMMARY_TITLE!r} page, found {len(hits)}")
    i = hits[0]
    lines = pages[i]
    if [_text(line) for line in lines[1:4]] == SUMMARY_HEADER:
        head, body = lines[1], lines[4:-1]  # last line is the footer
    elif [_text(line) for line in lines[1:6]] == SUMMARY_HEADER_2026_07:
        head, body = lines[2], lines[6:-1]
    else:
        raise ParseError(f"{printed} page {i + 1}: summary header changed: {[_text(line) for line in lines[1:6]]}")
    spans = [(head[0]["x0"], head[1]["x1"]), (head[2]["x0"], head[3]["x1"])]  # Individuals in | Total Monthly
    note_at = next((k for k, line in enumerate(body) if line[0]["text"].startswith("*")), len(body))
    note = " ".join(_text(line) for line in body[note_at:])
    if note and SHUTDOWN_NOTE not in note:
        raise ParseError(f"{printed} page {i + 1}: unrecognised note on the summary page: {note!r}")
    words = sorted((w for line in body[:note_at] for w in line), key=lambda w: w["top"])
    labels = [w["text"] for w in words if w["text"] in ("OWF", "SNAP")]
    if labels != ["OWF", "SNAP"]:
        raise ParseError(f"{printed} page {i + 1}: expected OWF then SNAP summary rows, got labels {labels}")
    columns: list[list[int]] = [[], []]
    for w in words:
        if w["text"] in ("OWF", "SNAP", "$"):
            continue
        center = (w["x0"] + w["x1"]) / 2
        col = next((k for k, (a, b) in enumerate(spans) if a <= center <= b), None)
        if col is None:
            continue  # the average-issuance column
        columns[col].append(_count(w["text"].removeprefix("$"), f"{printed} page {i + 1} summary"))
    if [len(c) for c in columns] != [2, 2]:
        raise ParseError(f"{printed} page {i + 1}: expected two figures per summary column, got {columns}")
    return columns[0][1], columns[1][1], bool(note)


def _snap_table(pages: list[list[list[dict]]], printed: str) -> list[tuple[str, list[int | None]]]:
    """(printed unit name, [households, persons, adults, children]) for every row through Statewide."""
    hits = [i for i, p in enumerate(pages) if p and _text(p[0]) == SNAP_TITLE]
    if len(hits) != 1:
        raise ParseError(f"expected one SNAP table titled {SNAP_TITLE!r}, found {len(hits)}")
    start = hits[0]
    page = pages[start]
    if [_text(line) for line in page[1:3]] != SNAP_HEADER:
        raise ParseError(f"page {start + 1}: SNAP header changed: {[_text(line) for line in page[1:3]]}")
    header = page[3]
    if [w["text"] for w in header] != COLUMN_HEADER:
        raise ParseError(f"page {start + 1}: SNAP column header changed: {_text(header)!r}")
    by_text = {w["text"]: w for w in header}
    spans = [(min(by_text[t]["x0"] for t in col), max(by_text[t]["x1"] for t in col)) for col in COLUMNS]
    name_right = spans[0][0]

    out: list[tuple[str, list[int | None]]] = []
    wrapped = ""  # a name that wrapped onto the next line ("No Caseworker" / "Assigned 22 25 23 2")
    body = [(start, line) for line in page[4:]] + [(j, line) for j in range(start + 1, len(pages)) for line in pages[j]]
    for j, line in body:
        text = _text(line)
        if text == STALE_FOOTERS.get(printed, printed):  # page footer (an issue named in STALE_FOOTERS prints another month)
            continue
        if text.startswith("Program Detail:"):
            raise ParseError(f"page {j + 1}: next section began before the SNAP Statewide row")
        name_words = [w for w in line if w["x1"] < name_right]
        name = " ".join(w["text"] for w in name_words)
        if not name:
            raise ParseError(f"page {j + 1}: row with no unit name: {text!r}")
        if len(name_words) == len(line):
            if wrapped:
                raise ParseError(f"page {j + 1}: two rows with no figures: {wrapped!r}, {name!r}")
            wrapped = name
            continue
        name, wrapped = f"{wrapped} {name}".strip(), ""
        values: list[int | None] = [None] * len(COLUMNS)
        for w in line[len(name_words):]:
            center = (w["x0"] + w["x1"]) / 2
            col = next((k for k, (a, b) in enumerate(spans) if a <= center <= b), None)
            if col is None:
                raise ParseError(f"page {j + 1} {name}: {w['text']!r} is under no column")
            if values[col] is not None:
                raise ParseError(f"page {j + 1} {name}: two values under {MEASURES[col]}")
            values[col] = _count(w["text"], f"page {j + 1} {name} {MEASURES[col]}")
        out.append((name, values))
        if name == STATE_ROW_NAME:
            return out
    raise ParseError(f"SNAP table has no {STATE_ROW_NAME!r} row")


def _recombine(table: list[tuple[str, list]], month: str) -> tuple[list[tuple[str, list]], set[str]]:
    """The table with a split combined unit's member rows added back into one row, and the
    names of the units so built. The row takes the first member's place."""
    printed = {NAME_ALIASES.get(n, n) for n, _ in table}
    built: set[str] = set()
    for unit, start in SPLIT_FROM.items():
        members = COMBINED_UNITS[unit]
        if not all(m in printed for m in members):
            continue  # printed as one unit, or a member is missing and the crosswalk refuses it
        if unit in printed:
            raise ParseError(f"{month}: {unit!r} is printed beside its member counties {list(members)}")
        if month < start:
            raise ParseError(f"{month}: {list(members)} are printed as rows of their own before {start}, the first month named for the split of {unit!r}")
        rows = dict(table)
        parts = [rows[m] for m in members]
        total = [None if any(v is None for v in col) else sum(col) for col in zip(*parts)]
        out: list[tuple[str, list]] = []
        for name, values in table:
            if name == members[0]:
                out.append((unit, total))
            elif name not in members:
                out.append((name, values))
        table = out
        built.add(unit)
    return table, built


def parse_pages(
    pages_words: list[list[dict]],
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
) -> list[StateRow]:
    """Parse from pdfplumber words, one list per page. `parse_pdf` is the entry point."""
    pages = [_lines(words) for words in pages_words]
    if not pages or not pages[0]:
        raise ParseError("empty report")
    month, printed = report_month(pages)
    if expected_month is not None and month != expected_month:
        raise ParseError(f"report says {month} ({printed}) but was labeled {expected_month}")
    summary_persons, issuance, delayed = _summary(pages, printed)
    table = _snap_table(pages, printed)

    names = [n for n, _ in table]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ParseError(f"{month}: unit listed twice: {dupes}")
    table, recombined = _recombine(table, month)
    names = [n for n, _ in table]
    try:
        xwalk = build_oh_crosswalk(names[:-1], county_codes_path)
    except CrosswalkError as e:
        raise ParseError(f"{month}: {e}") from e
    state_values = table[-1][1]
    stale = month in STALE_STATE_ROWS
    if stale and tuple(state_values) != STALE_STATE_ROWS[month]:
        raise ParseError(f"{month}: Statewide row {tuple(state_values)} is not the stale row named in STALE_STATE_ROWS; the source may have corrected it")
    if not stale and state_values[1] != summary_persons:
        raise ParseError(f"{month}: SNAP table Statewide persons {state_values[1]} differ from summary page {summary_persons}")

    doubled = {name: values for (m, name), values in DOUBLED_ROWS.items() if m == month}
    for name, expected in doubled.items():
        got = next((tuple(v) for n, v in table if n == name), None)
        if got != expected:
            raise ParseError(f"{month}: {name} prints {got}, not the {expected} DOUBLED_ROWS names; the source may have corrected it")

    base_flags = ("issuance_month",) + (("issuance_delayed",) if delayed else ())

    def row(unit_id, fips, name, measure, value, flags):
        return StateRow(
            state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name,
            month=month, measure=measure, value=value, flags=tuple(flags) + base_flags,
            source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
        )

    rows: list[StateRow] = []
    for name, values in table:
        is_state = name == STATE_ROW_NAME
        unit_id, fips = (STATE_UNIT_ID, None) if is_state else (xwalk[name].unit_id, xwalk[name].county_fips)
        for k, (measure, v) in enumerate(zip(MEASURES, values)):
            flags: list[str] = ["state_total"] if is_state else ["derived"] if name in recombined else []
            if (is_state and stale) or name in doubled:
                rows.append(row(unit_id, fips, name, measure, None, flags + [DEFECT_FLAG]))
                continue
            if v is None:
                flags.append("suppressed")
            else:
                if measure == "persons" and values[2] is not None and values[3] is not None and values[2] + values[3] != v:
                    flags.append("component_mismatch")
                if is_state:
                    parts = [None if n in doubled else vals[k] for n, vals in table[:-1]]
                    if None not in parts and sum(parts) != v:
                        flags.append("component_mismatch")
            rows.append(row(unit_id, fips, name, measure, v, flags))
    rows.append(row(STATE_UNIT_ID, None, STATE_ROW_NAME, "benefits_usd", issuance, ["state_total"]))
    return rows


def parse_pdf(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
) -> list[StateRow]:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pages_words = [p.extract_words() for p in pdf.pages]
    return parse_pages(pages_words, vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path, expected_month=expected_month)
