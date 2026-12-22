"""Parse Hawaii's SNAP Monthly Participation summaries, every archived edition.

BESSD publishes one summary per state fiscal year (July to June), posted again
as months are added, and for SFY 2020 to 2024 also one-month files. Three
formats carry the same report, each month the same three tables:

    NUMBER OF PERSONS     -> persons
    NUMBER OF HOUSEHOLDS  -> households
    COUPON ISSUANCE       -> benefits_usd  (whole dollars)

each with eight rows (the branches OB, HB, KB, the Maui Branch's islands
Maui, Molokai and Lanai, MB, and STATE) and seven columns (TANF, TAONF, GA,
SSI, ABD, NPA, TOTAL). The panel reads TOTAL. The category columns are read
only to check the table and are not emitted: the split changed basis in April
2023 (docs/sources/hi.md).

Three readers, chosen by what the file is:

- PDF (SFY 2020 to 2025; the newest copies of SFY 2020 to 2024). A month page
  has the file's title on its first line, the month in brackets on its second
  ("(OCT)", no year) and "NUMBER OF PERSONS" on its third. Two prints occur:
  ten pages a month with nothing beside the tables, and three pages a month
  with the acronym key printed to the right of the rows (the SFY 2024 and
  SFY 2025 files posted in March 2025), so a row is its label, seven
  figures, and any text after them. The pages titled with an area's totals ("(STATE TOTALS)",
  "(OAHU TOTALS)" ...) are fiscal-year summaries and are not read.
- xls (SFY 2025 to 2027): month sheets JUL ... JUN with the three tables at
  fixed rows and the sheet name as the only month.
- xlsx (SFY 2026's accessible remake): month sheets "JUL 2025" ... "JUN 2026",
  each titled "... Participation Report for July 2025, by Island/Branch",
  spelled-out row labels ("Oahu Branch", "Maui Island") and "SNAP ONLY" for NPA.

A file that is none of these stops the parse, except the one file named in
NOT_A_SUMMARY (DHS's 2022 audit, posted under a summary's name, archived
before that was known and no longer fetched).

The year is never on a PDF page or an xls sheet. It comes from the state
fiscal year the file's name carries (`fetch.hi.sfy_of`), July to December
of the year before it and January to June of its own; a PDF whose first line
names another fiscal year stops the parse, and so do month pages or sheets
out of fiscal order (JUL before AUG ... before JUN) except in the file named
in OUT_OF_ORDER, or a month printed twice. A month not yet reported prints
every cell 0 (PDF, xls) or blank (xlsx); a month reported in part, or a
reported month after an unreported one, stops the parse.

Every table is checked: the six categories sum to TOTAL in every row, and in
every column the three branches and MB sum to STATE and the three islands to
MB. A reported month with a TOTAL of zero stops the parse. What the files print
wrong is named, and the parse stops if the named place ever prints otherwise:
DEFECT_CELLS, category cells that repeat another row's figure, each replaced
by its column's sum before the checks (no TOTAL is affected); BLANK_CELLS, a
category cell printed empty, read as 0; NOT_READ, month pages of one edition
that are incomplete there and whole in a later one.

Units (crosswalk/hi.py): OB, HB and KB are Honolulu, Hawaii and Kauai
counties; MB is `hi:maui_branch`, spanning Maui and Kalawao counties with
county_fips null (decided 2026-12-04); STATE is `hi:state` with the flag
`state_total`. The island rows are not units.

`parse_editions` reads every archived edition and keeps, for each month,
the copy in the edition posted last (the media listing's modified date, then
the archive date); it names the months an older edition printed differently.
Two things stop it, because the year comes from the file's name and a later
edition replaces an earlier one's months: an edition that prints a month
differently from the edition posted before it, unless REVISED names that
revision (April 2020 is the one), and a cumulative edition that does not
report a month an earlier edition of its year reports, unless NOT_READ names
the page.
Months before FIRST_MONTH are checked and not emitted. A month from
FIRST_MONTH to the last month printed that no edition reports gets null
`not_reported` rows citing the newest edition of the month's fiscal year;
ABSENT_MONTHS names the three such months (May and June 2021, which no SFY
2021 file reaches, and June 2026, blank in the last SFY 2026 file), and any
other month absent, or a named month present, stops the parse.

The Hawaii Branch's households for September 2021, and the STATE row's, which
sum them, are kept as printed with `doubtful_value` (DOUBTFUL_TOTALS; decided
2026-12-22): the branch's TANF households print 362 beside 1,972 persons, where
632 would fit the months beside it and make the state's households equal FNA's.
A named figure printing anything else stops the parse.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from snap_panel.crosswalk.hi import STATE_FIPS, build_hi_crosswalk
from snap_panel.fetch.hi import sfy_of
from snap_panel.parse.common import ParseError, StateRow, printed_int

SOURCE_ID = "hi"
STATE_UNIT_ID = "hi:state"
STATE_ROW_NAME = "STATE"
FIRST_MONTH = "2019-10"  # FNA's first month in fns_state_monthly; SFY 2020 runs from July 2019

MEASURES = ("persons", "households", "benefits_usd")
ROWS = ("OB", "HB", "KB", "Maui", "Molokai", "Lanai", "MB", "STATE")
BRANCHES = ("OB", "HB", "KB", "MB")
ISLANDS = ("Maui", "Molokai", "Lanai")
COLUMNS = ("TANF", "TAONF", "GA", "SSI", "ABD", "NPA", "TOTAL")
MONTHS = ("JUL", "AUG", "SEP", "OCT", "NOV", "DEC", "JAN", "FEB", "MAR", "APR", "MAY", "JUN")
MONTH_NAMES = ("July", "August", "September", "October", "November", "December",
               "January", "February", "March", "April", "May", "June")
MONTH_NUMBERS = (7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6)

# The PDF and xls tables' titles, in the order they print.
TITLES = {"persons": "NUMBER OF PERSONS", "households": "NUMBER OF HOUSEHOLDS", "benefits_usd": "COUPON ISSUANCE"}
HEADER = "ISL/BR " + " ".join(COLUMNS)
# The PDF's pages of fiscal-year totals, which carry "NUMBER OF PERSONS" too and are not read.
TOTALS_PAGES = ("(STATE TOTALS)", "(OAHU TOTALS)", "(HAWAII TOTALS)", "(KAUAI TOTALS)", "(MAUI (ISLAND) TOTALS)",
                "(MOLOKAI TOTALS)", "(LANAI TOTALS)", "(MAUI COUNTY TOTALS)")

# The xls month sheet: (title row, header row, first data row), 0-based, per table.
XLS_ROWS = {"persons": (2, 3, 4), "households": (13, 14, 15), "benefits_usd": (24, 25, 26)}

# The xlsx month sheet: (title row, header row, first data row), 1-based, and the titles as printed.
XLSX_ROWS = {"persons": (6, 7, 8), "households": (17, 18, 19), "benefits_usd": (28, 29, 30)}
XLSX_TITLES = {
    "persons": "Number of Participants Receiving SNAP Benefits, by Island/Branch and Category/Programs",
    "households": "Number of Households Receiving SNAP Benefits, by Island/Branch and Category/Programs",
    "benefits_usd": "SNAP Benefits Issued, by Island/Branch and Category/Programs",
}
XLSX_HEADER = ("Island/Branch", "TANF", "TAONF", "GA", "SSI", "ABD", "SNAP ONLY", "TOTAL")
XLSX_LABELS = {"Oahu Branch": "OB", "Hawaii Branch": "HB", "Kauai Branch": "KB", "Maui Island": "Maui",
               "Molokai Island": "Molokai", "Lanai Island": "Lanai", "Maui Branch": "MB", "STATE": "STATE"}

# sha256 -> what the file is. Posted under a summary's name and not one.
NOT_A_SUMMARY = {
    "b9c4d3f3ae29a8e8644f81c1b475d02d2306cf88f86c4977e328525fe5181607":
        "DHS's financial and compliance audit for the year to June 30, 2022, posted on 2023-03-30 as "
        "wp-content/uploads/2023/03/SFY-2023-SUMMARY-dec.pdf (December 2022 is in the BESSD site's file of that name)",
}
# sha256 -> the order its month pages print in. The SFY 2025 summary posted in March 2025 prints
# January's pages first, then July to December, then February to June (all zero); January's
# figures are those the later editions print.
OUT_OF_ORDER = {
    "57f01f2dc32a42fefbe77b13c4274e2cb5909d023471ead25ba89846bd6b45cd":
        ("JAN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC", "FEB", "MAR", "APR", "MAY", "JUN"),
}
# (month, measure, row) -> the category column a row prints empty, read as 0 (the PDF's text
# drops an empty cell, so the row has six figures). April 2021's persons: Lanai's ABD, where MB's
# ABD (2) equals Maui's (2) and Molokai's (0).
BLANK_CELLS = {("2021-04", "persons", "Lanai"): "ABD"}
# (month, measure, row, column) -> the figure printed. Category cells of the MB and STATE rows that
# repeat another row's figure instead of summing their own column: July 2019's STATE GA prints the
# Hawaii Branch's SSI, November 2020's MB GA the Kauai Branch's GA and its STATE GA Maui's GA. Each
# is checked to print that figure and replaced by the sum of its column before the table is
# checked; every TOTAL, the column the panel reads, sums. A named cell printing anything else stops
# the parse.
DEFECT_CELLS = {
    ("2019-07", "benefits_usd", "STATE", "GA"): 726409,
    ("2020-11", "benefits_usd", "MB", "GA"): 14235,
    ("2020-11", "benefits_usd", "STATE", "GA"): 20282,
}
# (month, measure, row) -> the TOTAL as printed: kept, and in doubt. The Hawaii Branch's TANF
# households print 362, most likely 632 with two digits exchanged; its TOTAL and STATE's sum it.
DOUBTFUL_TOTALS = {("2021-09", "households", "HB"): 26422, ("2021-09", "households", "STATE"): 108417}
DOUBT_FLAG = "doubtful_value"
# (sha256, month page) -> why the page is not read. Each is in an edition a later one replaced.
NOT_READ = {
    ("fa295932b72e47ca5ed4cdf035a6c9d62eba85643176418b8c87eaf429990242", "FEB"):
        "SFY 2020 through May, posted 2020-06-24: February 2020's issuance table prints four or five figures "
        "a row, and the SFY 2020 file posted 2020-07-17 prints it whole",
    ("857020b78fea38f5960b0598ee46f4aa8757eec73bd5969d8d672c5dd7ae0148", "AUG"):
        "SFY 2021 through July, posted 2020-08-20: August 2020, not yet reported, prints one TAONF household "
        "in the MB and STATE rows and nothing else",
}
# (month, older edition's sha256, newer edition's sha256) -> what the newer edition revised. The
# only month two readable editions print differently. Any other difference between an edition and
# the one posted before it stops the parse: the year comes from the file's name, so a file posted
# under another year's name would otherwise replace that year's months without a word.
# (February 2020 also prints differently in the edition of June 2020, but that page is in
# NOT_READ and is never compared.)
REVISED = {
    ("2020-04", "fa295932b72e47ca5ed4cdf035a6c9d62eba85643176418b8c87eaf429990242",
     "ed824ff840f9f084641cbe54da51d4f7a43f74ede9931727abf712d1ad565993"):
        "the Kauai Branch's GA issuance, 474,410 in the SFY 2020 summary posted 2020-06-24 and 47,410 in the one "
        "posted 2020-07-17, so KB's TOTAL goes from 2,694,032 to 2,267,032 and STATE's from 41,674,753 to 41,247,753",
}
# Months no archived edition reports; FNA has each. May and June 2021: the last SFY 2021 summary,
# posted 2021-05-04, runs through April, and neither media listing nor Wayback holds a later one.
# June 2026: the SFY 2026 summary's June sheet is blank and no later SFY 2026 file was posted.
ABSENT_MONTHS = ("2021-05", "2021-06", "2026-06")

SKIPPED: dict = {}  # a page NOT_READ names, in place of its tables
Table = dict[str, tuple[int, ...]]  # row code -> the seven columns
Month = dict[str, Table]  # measure -> table

_ARCHIVED_NAME = re.compile(r"^(?:main|bessd)-\d{4}-\d{2}_(.+)$")
_MONTH_LINE = re.compile(r"^\((" + "|".join(MONTHS) + r")\)$")
_SFY_LINE = re.compile(r"^SFY (\d{4})\b")


@dataclass(frozen=True)
class Edition:
    name: str  # the archived file name, <site>-<YYYY>-<MM>_<name as posted>
    data: bytes
    posted: str  # the media listing's modified date for the file's URL
    vintage: str
    sha256: str


def fiscal_month(sfy: int, mon: str) -> str:
    n = MONTH_NUMBERS[MONTHS.index(mon)]
    return f"{sfy - 1 if n >= 7 else sfy:04d}-{n:02d}"


def edition_sfy(name: str) -> int:
    """The state fiscal year an archived file's posted name carries."""
    m = _ARCHIVED_NAME.match(name)
    sfy = sfy_of(m.group(1) if m else name)
    if sfy is None:
        raise ParseError(f"{name}: not a summary's name")
    return sfy


def check_month(tables: Month, where: str) -> None:
    """Categories sum to TOTAL in every row; branches to STATE and islands to MB in every column;
    no row's TOTAL is zero."""
    for measure, table in tables.items():
        w = f"{where} {TITLES[measure]}"
        for code, cells in table.items():
            if sum(cells[:-1]) != cells[-1]:
                raise ParseError(f"{w} row {code}: the categories sum to {sum(cells[:-1])}, TOTAL prints {cells[-1]}")
            if cells[-1] == 0:
                raise ParseError(f"{w} row {code}: TOTAL is 0 in a month that is reported")
        for i, col in enumerate(COLUMNS):
            branches = sum(table[c][i] for c in BRANCHES)
            if branches != table["STATE"][i]:
                raise ParseError(f"{w} {col}: OB+HB+KB+MB is {branches}, STATE prints {table['STATE'][i]}")
            islands = sum(table[c][i] for c in ISLANDS)
            if islands != table["MB"][i]:
                raise ParseError(f"{w} {col}: Maui+Molokai+Lanai is {islands}, MB prints {table['MB'][i]}")


def _reported(cells: list, where: str) -> bool:
    """True when no cell is blank (None), False when every cell is; a mix raises."""
    empty = [c is None for c in cells]
    if all(empty):
        return False
    if any(empty):
        raise ParseError(f"{where}: some cells are blank and some are not")
    return True


def _month_or_none(tables: dict[str, dict[str, tuple[int, ...] | None]], where: str) -> Month | None:
    """The tables, or None for a month not yet reported: every row blank (None) or all zeros. A
    month with figures in some rows and blanks in others raises."""
    rows = [cells for t in tables.values() for cells in t.values()]
    if all(cells is None or not any(cells) for cells in rows):
        return None
    if None in rows:
        raise ParseError(f"{where}: some rows are blank in a month whose other rows have figures")
    return tables  # type: ignore[return-value]


# PDF


def _pdf_row(line: str, code: str, month: str, measure: str, where: str) -> tuple[int, ...] | None:
    """The seven figures of a row, or None for a row that prints only "0" (a month not yet
    reported prints its island and branch rows so, and MB and STATE as seven zeros). Text after
    the figures is the acronym key printed beside the table. A row of six figures is read only
    where BLANK_CELLS names its empty column, which is read as 0."""
    if not line.startswith(code + " "):
        raise ParseError(f"{where}: expected row {code!r}, found {line!r}")
    words = line[len(code) + 1:].split(" ")
    figures = []
    for w in words:
        if not w[:1].isdigit():
            break
        v = printed_int(w)
        if v is None:
            raise ParseError(f"{where} row {code}: not a count: {w!r} in {line!r}")
        figures.append(v)
    if figures == [0] and len(words) >= 1:
        return None
    blank = BLANK_CELLS.get((month, measure, code))
    if blank is not None:
        if len(figures) != 6:
            raise ParseError(f"{where} row {code}: {len(figures)} figures where BLANK_CELLS says {blank} is empty: {line!r}")
        figures.insert(COLUMNS.index(blank), 0)
    if len(figures) != 7:
        raise ParseError(f"{where} row {code}: {len(figures)} figures, expected 7: {line!r}")
    return tuple(figures)


def _is_title(line: str, title: str) -> bool:
    # The SFY 2024 and 2025 prints run the acronym key on beside a title ("NUMBER OF HOUSEHOLDS HHs
    # Household Size"). The page's "NUMBER OF HOUSEHOLDS & PEOPLE BY CATEGORY & AREA" prints after
    # the issuance table, so the search for the households title never reaches it.
    return line == title or line.startswith(title + " ")


def _pdf_tables(lines: list[str], month: str, where: str) -> Month:
    tables: Month = {}
    i = 3 - 1  # the persons title is the third line
    for measure, title in TITLES.items():
        while i < len(lines) and not _is_title(lines[i], title):
            i += 1
        if i + 9 >= len(lines):
            raise ParseError(f"{where}: no {title!r} table")
        header = lines[i + 1]
        if not (header == HEADER or header.startswith(HEADER + " ")):
            raise ParseError(f"{where} {title}: header changed: {header!r}")
        tables[measure] = {code: _pdf_row(lines[i + 2 + k], code, month, measure, f"{where} {title}") for k, code in enumerate(ROWS)}
        i += 10
    return tables


def pdf_pages(data: bytes) -> list[tuple[int, list[str]]]:
    """(page number, text lines) for every page whose third line opens a persons table."""
    pages = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            lines = (page.extract_text() or "").splitlines()
            if len(lines) >= 3 and lines[2].startswith(TITLES["persons"]):
                pages.append((page.page_number, lines))
    return pages


def read_pdf(data: bytes, sfy: int, label: str, skip: frozenset[str] = frozenset()) -> list[tuple[str, Month | None, str]]:
    return read_pdf_pages(pdf_pages(data), sfy, label, skip)


def read_pdf_pages(pages: list[tuple[int, list[str]]], sfy: int, label: str,
                   skip: frozenset[str] = frozenset()) -> list[tuple[str, Month | None, str]]:
    """(month label, tables or None when not reported, where) for each month page, in page order;
    a month in `skip` (NOT_READ) has SKIPPED for its tables."""
    out = []
    for number, lines in pages:
        where = f"{label} page {number}"
        if lines[1] in TOTALS_PAGES:
            continue
        m = _MONTH_LINE.match(lines[1])
        if not m:
            raise ParseError(f"{where}: a persons table under {lines[1]!r}, which is neither a month nor a totals page")
        y = _SFY_LINE.match(lines[0])
        if y and int(y.group(1)) != sfy:
            raise ParseError(f"{where}: the page is titled {lines[0]!r} in a file named for SFY {sfy}")
        if m.group(1) in skip:
            out.append((m.group(1), SKIPPED, where))
            continue
        out.append((m.group(1), _month_or_none(_pdf_tables(lines, fiscal_month(sfy, m.group(1)), where), where), where))
    return out


# xls


def read_xls(data: bytes, sfy: int, label: str) -> list[tuple[str, Month | None, str]]:
    import xlrd

    return read_xls_book(xlrd.open_workbook(file_contents=data), label)


def read_xls_book(book, label: str) -> list[tuple[str, Month | None, str]]:
    """The month sheets of an xlrd workbook (or anything with its `sheet_names`, `sheet_by_name`
    and a sheet's `cell_value`)."""
    names = book.sheet_names()
    if names[0] != "Acronym Key" or tuple(names[1:13]) != MONTHS:
        raise ParseError(f"{label}: sheets are {names[:13]}, expected 'Acronym Key' and JUL ... JUN")
    out = []
    for mon in MONTHS:
        sheet = book.sheet_by_name(mon)
        where = f"{label} sheet {mon}"
        tables: Month = {}
        for measure, (t, h, first) in XLS_ROWS.items():
            if sheet.cell_value(t, 0) != TITLES[measure]:
                raise ParseError(f"{where} row {t + 1}: {sheet.cell_value(t, 0)!r}, expected {TITLES[measure]!r}")
            header = " ".join(str(sheet.cell_value(h, c)) for c in range(8))
            if header != HEADER:
                raise ParseError(f"{where} row {h + 1}: header changed: {header!r}")
            table: Table = {}
            for k, code in enumerate(ROWS):
                r = first + k
                if sheet.cell_value(r, 0) != code:
                    raise ParseError(f"{where} row {r + 1}: {sheet.cell_value(r, 0)!r}, expected {code!r}")
                values = [sheet.cell_value(r, c) for c in range(1, 8)]
                if values == [""] * 6 + [0.0]:
                    # a month not yet reported: the island and branch rows' categories are empty, TOTAL 0
                    table[code] = None
                    continue
                for c, v in enumerate(values):
                    if not isinstance(v, float) or v != int(v) or v < 0:
                        raise ParseError(f"{where} row {r + 1} {COLUMNS[c]}: not a count: {v!r}")
                table[code] = tuple(int(v) for v in values)
            tables[measure] = table
        out.append((mon, _month_or_none(tables, where), where))
    return out


# xlsx


def read_xlsx(data: bytes, sfy: int, label: str) -> list[tuple[str, Month | None, str]]:
    import openpyxl

    book = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    want = [f"{mon} {fiscal_month(sfy, mon)[:4]}" for mon in MONTHS]
    if book.sheetnames[1:13] != want:
        raise ParseError(f"{label}: sheets are {book.sheetnames}, expected {want} after the title page")
    out = []
    for mon, name, month_name in zip(MONTHS, want, MONTH_NAMES):
        sheet = book[name]
        where = f"{label} sheet {name!r}"
        year = fiscal_month(sfy, mon)[:4]
        title = sheet["B1"].value or ""
        if f"Participation Report for {month_name} {year}, by Island/Branch" not in title:
            raise ParseError(f"{where}: B1 is {title!r}, not the report for {month_name} {year}")
        tables: Month = {}
        raw: list = []
        for measure, (t, h, first) in XLSX_ROWS.items():
            if sheet.cell(t, 1).value != XLSX_TITLES[measure]:
                raise ParseError(f"{where} row {t}: {sheet.cell(t, 1).value!r}, expected {XLSX_TITLES[measure]!r}")
            header = tuple(sheet.cell(h, c).value for c in range(1, 9))
            if header != XLSX_HEADER:
                raise ParseError(f"{where} row {h}: header changed: {header}")
            table: Table = {}
            for k, (printed, code) in enumerate(XLSX_LABELS.items()):
                r = first + k
                if sheet.cell(r, 1).value != printed:
                    raise ParseError(f"{where} row {r}: {sheet.cell(r, 1).value!r}, expected {printed!r}")
                values = [sheet.cell(r, c).value for c in range(2, 9)]
                raw += values
                table[code] = tuple(values)
            tables[measure] = table
        if not _reported(raw, where):
            out.append((mon, None, where))
            continue
        for measure, table in tables.items():
            for code, values in table.items():
                if not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in values):
                    raise ParseError(f"{where} {XLSX_TITLES[measure]} row {code}: not counts: {values}")
        out.append((mon, tables, where))
    return out


def read_edition(ed: Edition) -> dict[str, Month]:
    """month -> tables, for every month the edition reports. An empty dict for NOT_A_SUMMARY."""
    return read_edition_pages(ed)[1]


def read_edition_pages(ed: Edition) -> tuple[tuple[str, ...], dict[str, Month]]:
    """The month pages or sheets the edition prints (JUL ... JUN, reported or not), and month ->
    tables for every month it reports. A one-month file prints one page; a cumulative file more."""
    if ed.sha256 in NOT_A_SUMMARY:
        return (), {}
    sfy = edition_sfy(ed.name)
    skip = frozenset(mon for sha, mon in NOT_READ if sha == ed.sha256)
    if ed.data.startswith(b"%PDF"):
        pages = read_pdf(ed.data, sfy, ed.name, skip)
    elif ed.data.startswith(b"\xd0\xcf\x11\xe0"):
        pages = read_xls(ed.data, sfy, ed.name)
    elif ed.data.startswith(b"PK\x03\x04"):
        pages = read_xlsx(ed.data, sfy, ed.name)
    else:
        raise ParseError(f"{ed.name}: neither a PDF, an xls nor an xlsx: {ed.data[:16]!r}")
    if not pages:
        raise ParseError(f"{ed.name}: no month page or sheet; the layout matches none this parser reads")
    order = [mon for mon, _, _ in pages]
    if len(set(order)) != len(order):
        raise ParseError(f"{ed.name}: a month prints twice: {order}")
    want = OUT_OF_ORDER.get(ed.sha256, tuple(m for m in MONTHS if m in order))
    if tuple(order) != want:
        raise ParseError(f"{ed.name}: months print in the order {order}, not the fiscal year's")
    missing = skip - {mon for mon, tables, _ in pages if tables is SKIPPED}
    if missing:
        raise ParseError(f"{ed.name}: NOT_READ names month pages {sorted(missing)} that the file does not print")
    out: dict[str, Month] = {}
    unreported = None
    for mon, tables, where in sorted(pages, key=lambda p: MONTHS.index(p[0])):
        if tables is SKIPPED:
            continue
        if tables is None:
            unreported = unreported or where
            continue
        if unreported:
            raise ParseError(f"{where}: reported after {unreported}, which is not")
        month = fiscal_month(sfy, mon)
        for (m, measure, code, col), printed in DEFECT_CELLS.items():
            if m != month:
                continue
            table, i = tables[measure], COLUMNS.index(col)
            if table[code][i] != printed:
                raise ParseError(f"{where} {TITLES[measure]} row {code} {col}: prints {table[code][i]}; DEFECT_CELLS names {printed}")
            parts = ISLANDS if code == "MB" else BRANCHES
            table[code] = table[code][:i] + (sum(table[c][i] for c in parts),) + table[code][i + 1:]
        check_month(tables, where)
        out[month] = tables
    return tuple(order), out


def _check_no_page_lost(read: list[tuple[Edition, tuple[str, ...], dict[str, Month]]]) -> None:
    """A cumulative edition (more than one month page) reports every month that an edition of its
    fiscal year posted before it reports, unless NOT_READ names that page in it. Otherwise a page
    missing from the newer file would leave the older copy in the panel without a word."""
    by_sfy: dict[int, list[tuple[Edition, tuple[str, ...], dict[str, Month]]]] = {}
    for ed, pages, months in read:
        if ed.sha256 not in NOT_A_SUMMARY:
            by_sfy.setdefault(edition_sfy(ed.name), []).append((ed, pages, months))
    for eds in by_sfy.values():
        eds.sort(key=lambda e: (e[0].posted, e[0].vintage))
        held: dict[str, Edition] = {}  # month -> the first edition that reported it
        for ed, pages, months in eds:
            if len(pages) > 1:
                lost = [m for m in sorted(held) if m not in months and (ed.sha256, MONTHS[MONTH_NUMBERS.index(int(m[5:]))]) not in NOT_READ]
                if lost:
                    raise ParseError(f"{ed.name} does not report {lost}, which {held[lost[0]].name}, posted before it, does; "
                                     "NOT_READ names no such incomplete page")
            for m in months:
                held.setdefault(m, ed)


def _next(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def parse_editions(editions: list[Edition], *, county_codes_path: Path | None = None, first_month: str = FIRST_MONTH,
                   absent_months: tuple[str, ...] = ABSENT_MONTHS) -> tuple[list[StateRow], list[str]]:
    """The rows of the newest edition that reports each month, and the months an older edition
    printed differently."""
    if not editions:
        raise ParseError("no Hawaii summary to read")
    branches = build_hi_crosswalk(county_codes_path)
    read = [(ed, *read_edition_pages(ed)) for ed in editions]
    _check_no_page_lost(read)
    by_month: dict[str, list[tuple[tuple[str, str], Month, Edition]]] = {}
    for ed, _, months in read:
        for month, tables in months.items():
            by_month.setdefault(month, []).append(((ed.posted, ed.vintage), tables, ed))
    if not by_month:
        raise ParseError("no month in any Hawaii summary")
    revised: list[str] = []
    unnamed: dict[tuple[str, str], list[str]] = {}
    named: set[tuple[str, str, str]] = set()
    newest: dict[str, tuple[Month, Edition]] = {}
    for month, copies in sorted(by_month.items()):
        copies.sort(key=lambda c: c[0])
        top = copies[-1]
        tied = [c for c in copies if c[0] == top[0] and c[1] != top[1]]
        if tied:
            raise ParseError(f"{month}: {top[2].name} and {tied[0][2].name} were posted and archived at the same time and print it differently")
        for (_, old, before), (_, new, after) in zip(copies, copies[1:]):
            if old != new:
                key = (month, before.sha256, after.sha256)
                if key in REVISED:
                    named.add(key)
                else:
                    unnamed.setdefault((before.name, after.name), []).append(month)
        if any(c[1] != top[1] for c in copies[:-1]):
            revised.append(month)
        newest[month] = (top[1], top[2])
    if unnamed:
        said = "; ".join(f"{after} prints {months} differently from {before}, posted before it" for (before, after), months in unnamed.items())
        raise ParseError(f"{said}. REVISED names no such revision; the year of a month comes from the file's name, so a "
                         "file posted under another year's name would print that year's months differently")
    shas = {ed.sha256 for ed in editions}
    unseen = [k for k in REVISED if k[1] in shas and k[2] in shas and k not in named]
    if unseen:
        raise ParseError(f"REVISED names revisions the two editions do not show: {unseen}")

    first, last = min(newest), max(newest)
    if first > first_month:
        raise ParseError(f"the archived summaries start at {first}, after {first_month}")
    calendar, month = [], first_month
    while month <= last:
        calendar.append(month)
        month = _next(month)
    absent = [m for m in calendar if m not in newest]
    if absent != [m for m in absent_months if first_month <= m <= last]:
        raise ParseError(f"months from {first_month} to {last} that no summary reports are {absent}, expected {list(absent_months)}")

    # An absent month's rows cite the newest edition of its fiscal year, the file that leaves it blank.
    cited: dict[str, Edition] = {}
    for m in absent:
        sfy = int(m[:4]) + (1 if int(m[5:]) >= 7 else 0)
        eds = sorted((e for e in editions if e.sha256 not in NOT_A_SUMMARY and edition_sfy(e.name) == sfy), key=lambda e: (e.posted, e.vintage))
        if not eds:
            raise ParseError(f"{m}: no archived summary for SFY {sfy}")
        cited[m] = eds[-1]

    units = [(code, b.unit_id, b.county_fips, b.name) for code, b in branches.items()]
    units.append(("STATE", STATE_UNIT_ID, None, STATE_ROW_NAME))
    rows: list[StateRow] = []
    for month in calendar:
        if month in newest:
            tables, ed = newest[month]
        for code, unit_id, fips, name in units:
            flags = ("state_total",) if code == "STATE" else ()
            for measure in MEASURES:
                if month in newest:
                    value, f, vintage, sha = tables[measure][code][-1], flags, ed.vintage, ed.sha256
                    printed = DOUBTFUL_TOTALS.get((month, measure, code))
                    if printed is not None:
                        if value != printed:
                            raise ParseError(f"{ed.name} {month} {measure} row {code}: TOTAL is {value}, and DOUBTFUL_TOTALS names {printed}")
                        f += (DOUBT_FLAG,)
                else:
                    value, f, vintage, sha = None, flags + ("not_reported",), cited[month].vintage, cited[month].sha256
                rows.append(StateRow(STATE_FIPS, fips, unit_id, name, month, measure, value, f, SOURCE_ID, vintage, sha))
    return rows, sorted(revised)
