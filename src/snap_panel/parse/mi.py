"""Parse Table 24 of a Michigan Green Book (MDHHS DHS-Pub-67).

Each Green Book holds one month, about 125 pages. Table 24, "Food Assistance
Program (FAP): Cases, Recipients and Payments", runs over three pages ("Page
1 of 3" to "Page 3 of 3"), one row per unit: `Entire State` first, the 83
counties alphabetically, `x-Unassigned`, and `Entire State` again at the end.
Five columns become measures:

    Cases               households
    Recipients          persons
    Adult Recipients    persons_adults
    Child Recipients    persons_children
    Payments            benefits_usd (printed with cents; rounded half up to dollars)

The three averages (per case, per person, recipients per case) are ratios of
those and are not carried.

The table is found by its heading, not its page number: the pages whose first
line is the heading, in one run, then the scan stops. pypdfium2 reads each
page's first line to find them, because pdfplumber takes about 19 seconds to
lay out the 80 pages before the table; pdfplumber then reads only those three
and checks the heading again itself. Every line of a table page must be the
heading, the month, the three header lines, a row, the footnotes or the page
label; anything else raises.

The month printed under the heading must be the same on all three pages and,
when given, equal the month the search listing labeled the file with.
Adult plus child recipients must equal recipients in every row, as they do in
every issue checked; a row where they do not raises. The two `Entire State`
rows must agree. `Entire State` is unit `mi:state` with county_fips None and
the flag `state_total`; a measure where the 84 units do not sum to it gets
`component_mismatch` (counts exactly, dollars within a dollar per unit, since
each unit's payment is rounded on its own).
"""

from __future__ import annotations

import io
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium

from snap_panel.crosswalk.mi import STATE_FIPS, STATE_ROW_NAME, STATE_UNIT_ID, build_mi_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "mi"

HEADING = "Table 24 Food Assistance Program (FAP): Cases, Recipients and Payments*"
HEADER_LINES = [
    "Average Per Average Per Avg. Recipients",
    "County Cases Recipients Adult Recipients Child Recipients Payments",
    "Case Person Per Case",
]
FOOTNOTES = [
    "Footnotes:",
    "- Case and recipient totals are based on those eligible to receive benefits for the report month.",
    "- Payments are the total amount paid based for eligible cases.",
    "- Cases listed in Unassigned county may not have a residential address available at time of report.",
]
N_PAGES = 3

MEASURES = ["households", "persons", "persons_adults", "persons_children", "benefits_usd"]
COUNT_MEASURES = MEASURES[:4]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

_INT = r"\d{1,3}(?:,\d{3})*"
_MONEY = r"\$\d{1,3}(?:,\d{3})*\.\d{2}"
_ROW = re.compile(
    rf"^(?P<name>[A-Za-z][A-Za-z.\- ]*?) (?P<cases>{_INT}) (?P<recipients>{_INT}) (?P<adults>{_INT}) (?P<children>{_INT}) "
    rf"(?P<payments>{_MONEY}) {_MONEY} {_MONEY} \d+\.\d{{2}}$"
)
_MONTH = re.compile(r"^(" + "|".join(MONTHS) + r") (\d{4})$")
_PAGE_LABEL = re.compile(r"^Page (\d) of (\d)$")


def _label(source: Path | bytes, name: str | None) -> str:
    return name or (source.name if isinstance(source, Path) else "<bytes>")


def find_table_pages(source: Path | bytes, *, name: str | None = None) -> list[int]:
    """0-based indexes of the pages whose first line starts with the Table 24 heading.

    Pages are read in order and the scan stops at the first page after the run."""
    pages: list[int] = []
    doc = pdfium.PdfDocument(source if isinstance(source, bytes) else str(source))
    try:
        for i in range(len(doc)):
            page = doc[i]
            textpage = page.get_textpage()
            try:
                lines = textpage.get_text_range().strip().splitlines()
            finally:
                textpage.close()
                page.close()
            first = lines[0].strip() if lines else ""
            if first.startswith(HEADING.rstrip("*")):
                pages.append(i)
            elif pages:
                break
    finally:
        doc.close()
    if not pages:
        raise ParseError(f"{_label(source, name)}: no page starts with {HEADING!r}")
    return pages


def _lines(page) -> list[str]:
    """The page's words grouped into lines by their top edge, each read left to right."""
    words = sorted(page.extract_words(), key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [" ".join(w["text"] for w in sorted(line, key=lambda w: w["x0"])) for line in lines]


def read_table_pages(source: Path | bytes, *, name: str | None = None) -> list[tuple[int, list[str]]]:
    """(1-based page number, line texts) for each Table 24 page, read with pdfplumber."""
    indexes = find_table_pages(source, name=name)
    out = []
    with pdfplumber.open(io.BytesIO(source) if isinstance(source, bytes) else source) as pdf:
        for i in indexes:
            page = pdf.pages[i]
            out.append((i + 1, _lines(page)))
            page.close()
    return out


def to_dollars(cents: int) -> int:
    return int((Decimal(cents) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _int(text: str) -> int:
    return int(text.replace(",", ""))


def _cents(text: str) -> int:
    dollars, cents = text.lstrip("$").replace(",", "").split(".")
    return int(dollars) * 100 + int(cents)


def parse_table(
    pages: list[tuple[int, list[str]]],
    *,
    vintage: str,
    raw_sha256: str,
    file: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
) -> list[StateRow]:
    """Rows from Table 24's pages as read by read_table_pages; `file` names the PDF in errors."""
    if len(pages) != N_PAGES:
        raise ParseError(f"{file}: Table 24 is on {len(pages)} pages ({[n for n, _ in pages]}), expected {N_PAGES}")
    units = build_mi_crosswalk(county_codes_path)
    month: str | None = None
    parsed: dict[str, tuple[str, str | None, list[int]]] = {}  # unit id -> (printed name, county_fips, values; payments in cents)
    state_rows: list[tuple[int, list[int]]] = []

    for k, (page_no, lines) in enumerate(pages, 1):
        where = f"{file} page {page_no}"
        if len(lines) < 2 + len(HEADER_LINES) + len(FOOTNOTES) + 1:
            raise ParseError(f"{where}: {len(lines)} lines; too few for a Table 24 page")
        if lines[0] != HEADING:
            raise ParseError(f"{where}: first line is {lines[0]!r}, expected {HEADING!r}")
        m = _MONTH.match(lines[1])
        if not m:
            raise ParseError(f"{where}: second line is not '<Month> <YYYY>': {lines[1]!r}")
        page_month = f"{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}"
        if month is None:
            month = page_month
            if expected_month is not None and month != expected_month:
                raise ParseError(f"{where}: Table 24 is for {month} but the file is labeled {expected_month}")
        elif page_month != month:
            raise ParseError(f"{where}: month {page_month} differs from {month} on the table's first page")
        for i, want in enumerate(HEADER_LINES, 2):
            if lines[i] != want:
                raise ParseError(f"{where}: header line {i + 1} is {lines[i]!r}, expected {want!r}")
        tail = lines[-(len(FOOTNOTES) + 1) :]
        if tail[:-1] != FOOTNOTES:
            raise ParseError(f"{where}: footnotes changed: {tail[:-1]!r}")
        label = _PAGE_LABEL.match(tail[-1])
        if not label or (int(label.group(1)), int(label.group(2))) != (k, N_PAGES):
            raise ParseError(f"{where}: page label is {tail[-1]!r}, expected 'Page {k} of {N_PAGES}'")

        for line in lines[2 + len(HEADER_LINES) : -(len(FOOTNOTES) + 1)]:
            r = _ROW.match(line)
            if not r:
                raise ParseError(f"{where}: not a Table 24 row: {line!r}")
            name = r.group("name")
            values = [_int(r.group(g)) for g in ("cases", "recipients", "adults", "children")] + [_cents(r.group("payments"))]
            if values[2] + values[3] != values[1]:
                raise ParseError(f"{where}: {name}: adults {values[2]} plus children {values[3]} is not recipients {values[1]}")
            if name == STATE_ROW_NAME:
                state_rows.append((page_no, values))
                continue
            unit = units.get(name)
            if unit is None:
                raise ParseError(f"{where}: {name!r} is not a Michigan county or x-Unassigned")
            if unit.unit_id in parsed:
                raise ParseError(f"{where}: {name!r} appears twice")
            parsed[unit.unit_id] = (name, unit.county_fips, values)

    assert month is not None
    if len(state_rows) != 2:
        raise ParseError(f"{file}: {len(state_rows)} {STATE_ROW_NAME!r} rows (pages {[p for p, _ in state_rows]}), expected two")
    if state_rows[0][1] != state_rows[1][1]:
        raise ParseError(f"{file}: the two {STATE_ROW_NAME!r} rows differ: {state_rows[0][1]} and {state_rows[1][1]}")
    missing = sorted(set(units) - {name for name, _, _ in parsed.values()})
    if missing:
        raise ParseError(f"{file}: Table 24 has no row for {missing}")

    state_values = state_rows[0][1]
    state_usd = to_dollars(state_values[4])
    rows: list[StateRow] = []

    def row(unit_id: str, name: str, fips: str | None, measure: str, value: int, flags: tuple[str, ...]) -> StateRow:
        return StateRow(
            state_fips=STATE_FIPS, county_fips=fips, source_unit_id=unit_id, source_unit_name=name, month=month,
            measure=measure, value=value, flags=flags, source_id=SOURCE_ID, vintage=vintage, raw_sha256=raw_sha256,
        )

    for unit_id, (name, fips, values) in parsed.items():
        for i, measure in enumerate(MEASURES):
            rows.append(row(unit_id, name, fips, measure, to_dollars(values[i]) if measure == "benefits_usd" else values[i], ()))
    unit_usd = [r.value for r in rows if r.measure == "benefits_usd"]
    for i, measure in enumerate(MEASURES):
        if measure == "benefits_usd":
            value, mismatch = state_usd, abs(state_usd - sum(unit_usd)) > len(unit_usd)
        else:
            value, mismatch = state_values[i], state_values[i] != sum(v[i] for _, _, v in parsed.values())
        rows.append(row(STATE_UNIT_ID, STATE_ROW_NAME, None, measure, value, ("state_total", "component_mismatch") if mismatch else ("state_total",)))
    return rows


def parse_pdf(
    source: Path | bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
    name: str | None = None,
) -> list[StateRow]:
    """source: the PDF's path (read lazily) or bytes. expected_month: YYYY-MM the file was labeled with.

    name: what errors call the file; defaults to the path's file name."""
    file = _label(source, name)
    return parse_table(
        read_table_pages(source, name=file), vintage=vintage, raw_sha256=raw_sha256, file=file,
        county_codes_path=county_codes_path, expected_month=expected_month,
    )
