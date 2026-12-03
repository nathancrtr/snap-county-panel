"""Parse Table 19 of an Alabama DHR monthly statistical report.

Each report is one month, 43 to 53 pages. Table 19, "Food Assistance
Program" (Alabama's name for SNAP), has one row per unit: `TOTAL` first, the
67 counties alphabetically, then `AESAP`, the cases of the Alabama Elderly
Simplified Application Project, which the table assigns to no county. Five
columns become measures:

    HOUSEHOLDS                                      households
    RECIPIENTS, PUBLIC ASSISTANCE                   persons_pa
    RECIPIENTS, NON-PUBLIC ASSISTANCE               persons_non_pa
    RECIPIENTS, Total                               persons
    BENEFITS ISSUED (whole dollars printed ".00")   benefits_usd

Counties are units `al:<fips>`; `TOTAL` is `al:state` with county_fips None
and the flag `state_total`; `AESAP` is `al:aesap` with county_fips None
(`crosswalk/al.py`). The footnote's statewide split of households into public
and non-public assistance and the closing "Average Per Recipient" are not
carried.

The table is found by its heading, because its page moves between issues
and it shares its pages with Tables 18 and 20. pypdfium2 finds the pages from
the first that prints "TABLE 19." to the first after it that prints "TABLE
20." (the contents page prints "Table 19." and is passed over), and
pdfplumber reads those pages as one run of lines. The table starts at the
line "TABLE 19." (the May to July 2023 issues print the page number on the
same line, "-31 TABLE 19."), then "FOOD ASSISTANCE PROGRAM", then the month,
"MAY 2026". The month is the one this heading prints; when given,
expected_month must equal it.

The rows end at "Average Per Recipient". Between the heading and that line
every line must be a row or one of the table's own fixed lines: the column
header, the continuation heading "TABLE 19. (Cont'd) FOOD ASSISTANCE PROGRAM"
with the month again under it, the footnote on households, and the printed
page number ("- 32 -"). The column header is compared with its spaces taken
out, because the January 2023 issue prints it letter-spaced ("P UBLIC",
"AS S IS TANC E", "Average P er R ecipient"); the May to July 2023 issues
print the rule line and the first word of "FOOD ASSISTANCE RECIPIENTS" on
one line. From the end line to "TABLE 20." the lines must be the AESAP
footnote, which must be there, a page number, or a column header line (the
January 2023 issue prints its second "COUNTY HOLDS" line there). Anything
else raises, with the month and page named.

A row is its name and five figures. Counts are comma-grouped integers;
dollars are comma-grouped whole dollars with ".00" and, on `TOTAL`, a "$".
None of the 43 issues from January 2023 to July 2026 has a missing cell or a
non-zero cents figure, so either raises. A name that is not `TOTAL`, a county
or `AESAP` raises, as do a duplicate, a missing county, a first row other
than `TOTAL` and a last row other than `AESAP`. In every issue the 67
counties plus AESAP equal `TOTAL` in all five columns, and public plus
non-public assistance recipients equal total recipients in every row; a file
where either fails raises.

AESAP_SHIFT_FROM is the first month of a series break on the 67 county rows
and AESAP. From April to May 2026 the AESAP row fell from 91,260 households
to 69,633 while the 67 counties together rose from 243,943 to 251,112, and
AESAP's recipients fell from 94,187 to 71,557 while the counties' rose from
573,272 to 577,363. TOTAL fell from 335,203 households to 320,745, its
largest one-month fall. Some AESAP cases appear to have moved into county
rows that month and more left the count; the report prints no note about
either and the cause is unconfirmed (`docs/sources/al.md`, *In brief*). Every
measure of those 68 units in May 2026 carries `series_break`, the event.
`al:state` carries only `state_total`; the period flag the panel adds
(`panel.SERIES_BREAKS`) covers its months from May 2026 with the units'.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium

from snap_panel.crosswalk.al import AESAP_ROW_NAME, N_COUNTIES, STATE_FIPS, STATE_ROW_NAME, STATE_UNIT_ID, build_al_crosswalk
from snap_panel.parse.common import ParseError, StateRow

SOURCE_ID = "al"

AESAP_SHIFT_FROM = "2026-05"

# Column order as printed -> measure.
MEASURES = ["households", "persons_pa", "persons_non_pa", "persons", "benefits_usd"]
HOUSEHOLDS, PA, NON_PA, PERSONS, BENEFITS = range(len(MEASURES))

MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]

FIND_START = "TABLE 19."
FIND_END = "TABLE 20."
TITLE = "FOOD ASSISTANCE PROGRAM"
CONTINUED = "TABLE 19. (Cont'd) FOOD ASSISTANCE PROGRAM"
AESAP_FOOTNOTE = "(AESAP) Alabama Elderly Simplified Application Project."

# Column header lines with their spaces removed. "=======FOOD" and "ASSISTANCERECIPIENTS" are the
# May to July 2023 continuation pages, where the rule and the first word share a line.
HEADER = {
    "FOODASSISTANCERECIPIENTS",
    "ASSISTANCERECIPIENTS",
    "NON-",
    "HOUSE-PUBLICPUBLICTOTALBENEFITS",
    "COUNTYHOLDS1/ASSISTANCEASSISTANCETotalISSUED",
}
FOOTNOTE = {"1/Re:Households:"}

_HEADING = re.compile(r"^(?:-\d+ )?TABLE 19\.$")
_TABLE_20 = re.compile(r"^(?:-\d+ )?TABLE 20\.")
_MONTH = re.compile(r"^(" + "|".join(MONTHS) + r") (\d{4})$")
_RULE = re.compile(r"^=+(?:FOOD)?$")  # spaces removed
_SHARE = re.compile(r"^(?:Non-)?PublicAssistance-\d{1,2}\.\d{2}%$")  # spaces removed
_END = re.compile(r"^AveragePerRecipient\$\d{1,3}\.\d{2}$")  # spaces removed
_PAGE_NUMBER = re.compile(r"^- ?\d+ -$")
_COUNT = re.compile(r"^\d{1,3}(,\d{3})*$")
_DOLLARS = re.compile(r"^\$?\s?\d{1,3}(,\d{3})*\.00$")


@dataclass(frozen=True)
class Line:
    page: int  # 1-based PDF page
    text: str


def _fixed_line(text: str) -> bool:
    """A column header, footnote, share or page-number line: printed inside the table, carrying no row."""
    bare = text.replace(" ", "")
    return bare in HEADER or bare in FOOTNOTE or bool(_RULE.match(bare) or _SHARE.match(bare) or _PAGE_NUMBER.match(text))


def find_table_pages(data: bytes) -> list[int]:
    """0-based indexes of the pages from the first printing "TABLE 19." to the first after it printing "TABLE 20."."""
    doc = pdfium.PdfDocument(data)
    try:
        start = end = None
        for i in range(len(doc)):
            page = doc[i]
            textpage = page.get_textpage()
            try:
                text = textpage.get_text_range()
            finally:
                textpage.close()
                page.close()
            if start is None and FIND_START in text:
                start = i
            if start is not None and FIND_END in text:
                end = i
                break
    finally:
        doc.close()
    if start is None:
        raise ParseError(f"no page prints {FIND_START!r}")
    if end is None:
        raise ParseError(f"no page from {start + 1} on prints {FIND_END!r}")
    return list(range(start, end + 1))


def _page_lines(page) -> list[str]:
    """The page's words grouped into lines by their top edge, each read left to right."""
    words = sorted(page.extract_words(), key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [" ".join(w["text"] for w in sorted(line, key=lambda w: w["x0"])) for line in lines]


def read_lines(data: bytes) -> list[Line]:
    """Every line of the pages find_table_pages names, in page order."""
    out: list[Line] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for i in find_table_pages(data):
            out += [Line(i + 1, t) for t in _page_lines(pdf.pages[i])]
    return out


def _month(line: Line) -> str:
    m = _MONTH.match(line.text)
    if not m:
        raise ParseError(f"page {line.page}: expected '<MONTH> <YYYY>' under the Table 19 heading, found {line.text!r}")
    return f"{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}"


def _figures(name: str, figures: list[str], where: str) -> list[int]:
    if len(figures) != len(MEASURES):
        raise ParseError(f"{where}: {name!r} has {len(figures)} figures {figures}, expected {len(MEASURES)}")
    values = []
    for text in figures[:BENEFITS]:
        if not _COUNT.match(text):
            raise ParseError(f"{where}: {name!r}: not a count: {text!r}")
        values.append(int(text.replace(",", "")))
    if not _DOLLARS.match(figures[BENEFITS]):
        raise ParseError(f"{where}: {name!r}: not a whole-dollar amount: {figures[BENEFITS]!r}")
    values.append(int(figures[BENEFITS].lstrip("$").strip().replace(",", "")[: -len(".00")]))
    return values


def _split_row(text: str) -> tuple[str, list[str]]:
    """(name, figures): the trailing words that hold a digit are figures, a lone "$" joining the next."""
    words = text.split(" ")
    k = len(words)
    while k > 0 and any(ch.isdigit() for ch in words[k - 1]):
        k -= 1
    figures = words[k:]
    if k > 0 and words[k - 1] == "$" and figures:
        k -= 1
        figures = [f"$ {figures[0]}"] + figures[1:]
    return " ".join(words[:k]), figures


def parse_lines(
    lines: list[Line],
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str | None = None,
) -> list[StateRow]:
    """Rows from the lines read_lines returns."""
    start = next((i for i, line in enumerate(lines) if _HEADING.match(line.text)), None)
    if start is None:
        raise ParseError(f"no line 'TABLE 19.' on pages {sorted({line.page for line in lines})}")
    if start + 2 >= len(lines) or lines[start + 1].text != TITLE:
        raise ParseError(f"page {lines[start].page}: 'TABLE 19.' is not followed by {TITLE!r}")
    month = _month(lines[start + 2])
    if expected_month is not None and month != expected_month:
        raise ParseError(f"page {lines[start + 2].page}: Table 19 is for {month} but the file is labeled {expected_month}")

    units = build_al_crosswalk(county_codes_path)
    printed: list[tuple[str, list[int]]] = []  # (name, values) in printed order
    i = start + 3
    end = None
    while i < len(lines):
        line = lines[i]
        where = f"{month} page {line.page}"
        bare = line.text.replace(" ", "")
        if _END.match(bare):
            end = i
            break
        if line.text == CONTINUED:
            if i + 1 >= len(lines) or _month(lines[i + 1]) != month:
                raise ParseError(f"{where}: the continued heading's month is not {month}")
            i += 2
            continue
        if _fixed_line(line.text):
            i += 1
            continue
        name, figures = _split_row(line.text)
        if not figures:
            raise ParseError(f"{where}: not a Table 19 line: {line.text!r}")
        if name != STATE_ROW_NAME and name not in units:
            raise ParseError(f"{where}: {name!r} is not an Alabama county, {STATE_ROW_NAME!r} or {AESAP_ROW_NAME!r}")
        if any(n == name for n, _ in printed):
            raise ParseError(f"{where}: {name!r} appears twice")
        if not printed and name != STATE_ROW_NAME:
            raise ParseError(f"{where}: first row is {name!r}, expected {STATE_ROW_NAME!r}")
        if printed and printed[-1][0] == AESAP_ROW_NAME:
            raise ParseError(f"{where}: {name!r} follows {AESAP_ROW_NAME!r}, the last row")
        values = _figures(name, figures, where)
        if values[PA] + values[NON_PA] != values[PERSONS]:
            raise ParseError(
                f"{where}: {name!r}: public assistance {values[PA]} plus non-public assistance {values[NON_PA]} "
                f"is not total recipients {values[PERSONS]}"
            )
        printed.append((name, values))
        i += 1
    if end is None:
        raise ParseError(f"{month}: no 'Average Per Recipient' line ends Table 19")

    footnotes = 0
    for line in lines[end + 1 :]:
        if _TABLE_20.match(line.text):
            break
        if line.text == AESAP_FOOTNOTE:
            footnotes += 1
        elif not _fixed_line(line.text):
            raise ParseError(f"{month} page {line.page}: not a Table 19 footer line: {line.text!r}")
    else:
        raise ParseError(f"{month}: no 'TABLE 20.' heading after Table 19")
    if footnotes != 1:
        raise ParseError(f"{month}: the AESAP footnote {AESAP_FOOTNOTE!r} appears {footnotes} times after Table 19, expected once")

    names = [n for n, _ in printed]
    if not names or names[-1] != AESAP_ROW_NAME:
        raise ParseError(f"{month}: last row is {names[-1] if names else None!r}, expected {AESAP_ROW_NAME!r}")
    missing = sorted(set(units) - set(names))
    if missing:
        raise ParseError(f"{month}: Table 19 has no row for {missing}")
    assert len(names) == N_COUNTIES + 2

    state = printed[0][1]
    for k, measure in enumerate(MEASURES):
        total = sum(values[k] for _, values in printed[1:])
        if total != state[k]:
            raise ParseError(f"{month}: the counties and {AESAP_ROW_NAME} sum to {total} {measure}, {STATE_ROW_NAME} prints {state[k]}")

    rows: list[StateRow] = []
    for name, values in printed:
        if name == STATE_ROW_NAME:
            unit_id, fips, flags = STATE_UNIT_ID, None, ("state_total",)
        else:
            unit = units[name]
            unit_id, fips = unit.unit_id, unit.county_fips
            flags = ("series_break",) if month == AESAP_SHIFT_FROM else ()
        for k, measure in enumerate(MEASURES):
            rows.append(
                StateRow(
                    state_fips=STATE_FIPS,
                    county_fips=fips,
                    source_unit_id=unit_id,
                    source_unit_name=name,
                    month=month,
                    measure=measure,
                    value=values[k],
                    flags=flags,
                    source_id=SOURCE_ID,
                    vintage=vintage,
                    raw_sha256=raw_sha256,
                )
            )
    return rows


def parse_pdf(
    data: bytes,
    *,
    vintage: str,
    raw_sha256: str,
    county_codes_path: Path | None = None,
    expected_month: str,
) -> list[StateRow]:
    """expected_month: YYYY-MM from the archived file's name; a different month in the heading raises."""
    return parse_lines(
        read_lines(data), vintage=vintage, raw_sha256=raw_sha256, county_codes_path=county_codes_path, expected_month=expected_month,
    )
