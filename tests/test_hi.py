import datetime as dt
import io
import json
from pathlib import Path

import httpx
import openpyxl
import pytest
import xlrd

from snap_panel.crosswalk.hi import MAUI_BRANCH_UNIT, build_hi_crosswalk, combined_members
from snap_panel.fetch import hi as fetch_hi
from snap_panel.parse import hi
from snap_panel.parse.common import ParseError, check_unique

FIX = Path(__file__).parent / "fixtures"
HI = FIX / "hi"
COUNTIES = FIX / "census" / "national_county2020_hi.txt"
PDF_A = HI / "main-2023-10_SFY-2023-SUMMARY.pdf"  # ten pages a month, nothing beside the tables
PDF_B = HI / "main-2025-03_SFY-2024-SUMMARY.pdf"  # three pages a month, the acronym key beside the rows
XLS = HI / "bessd-2026-10_SFY-2027-SUMMARY-1.xls"
XLSX = HI / "main-2026-06_Partic-SFY-2026-WCAG.xlsx"


def _edition(path: Path, posted: str = "2026-01-01T00:00:00") -> hi.Edition:
    meta = json.loads(path.with_suffix(".json").read_text())
    return hi.Edition(path.name, path.read_bytes(), posted, meta["fetch_date"], meta["raw_sha256"])


@pytest.fixture(scope="module")
def pdf_a_pages():
    return hi.pdf_pages(PDF_A.read_bytes())


@pytest.fixture(scope="module")
def pdf_b_pages():
    return hi.pdf_pages(PDF_B.read_bytes())


@pytest.fixture(scope="module")
def sfy2023():
    return hi.read_edition(_edition(PDF_A))


@pytest.fixture(scope="module")
def sfy2024():
    return hi.read_edition(_edition(PDF_B))


@pytest.fixture(scope="module")
def sfy2027():
    return hi.read_edition(_edition(XLS))


@pytest.fixture(scope="module")
def sfy2026():
    return hi.read_edition(_edition(XLSX))


def _total(months, month, measure, code):
    return months[month][measure][code][-1]


# --- the four layouts, values read by eye ----------------------------------------------------


def test_pdf_ten_pages_a_month(sfy2023):
    # Read by eye from the rendered fixture: page 62, "SFY 2023 SUMMARY" / "(JAN)".
    assert sorted(sfy2023) == [f"2022-{m:02d}" for m in range(7, 13)] + [f"2023-{m:02d}" for m in range(1, 7)]
    assert _total(sfy2023, "2023-01", "persons", "OB") == 90710
    assert _total(sfy2023, "2023-01", "persons", "MB") == 16085
    assert _total(sfy2023, "2023-01", "persons", "STATE") == 154477
    assert _total(sfy2023, "2023-01", "households", "OB") == 50754
    assert _total(sfy2023, "2023-01", "households", "STATE") == 86984
    assert _total(sfy2023, "2023-01", "benefits_usd", "KB") == 4150895
    assert _total(sfy2023, "2023-01", "benefits_usd", "STATE") == 79394179
    # Page 92, "(APR)": the month households fell while persons held.
    assert _total(sfy2023, "2023-04", "persons", "STATE") == 155150
    assert _total(sfy2023, "2023-04", "households", "STATE") == 83110
    assert _total(sfy2023, "2023-04", "households", "MB") == 8626
    assert sfy2023["2023-04"]["households"]["STATE"] == (1710, 5, 3105, 12422, 336, 65532, 83110)
    assert _total(sfy2023, "2023-04", "benefits_usd", "STATE") == 62079862


def test_pdf_acronyms_beside_the_rows(sfy2024, pdf_b_pages):
    # Read by eye from page 5, "SFY 2024 SUMMARY" / "(JUL)"; the acronym key runs on to the right of the rows.
    assert any("ACRONYMS" in line for line in pdf_b_pages[1][1])
    assert len(sfy2024) == 12 and min(sfy2024) == "2023-07" and max(sfy2024) == "2024-06"
    assert _total(sfy2024, "2023-07", "persons", "OB") == 92018
    assert _total(sfy2024, "2023-07", "persons", "HB") == 39809
    assert _total(sfy2024, "2023-07", "persons", "MB") == 16395
    assert _total(sfy2024, "2023-07", "persons", "STATE") == 156352
    assert _total(sfy2024, "2023-07", "households", "KB") == 4357
    assert _total(sfy2024, "2023-07", "households", "STATE") == 83772
    assert _total(sfy2024, "2023-07", "benefits_usd", "MB") == 6501332
    assert _total(sfy2024, "2023-07", "benefits_usd", "STATE") == 61891436


def test_xls(sfy2027):
    # docs/sources/hi.md section 7, read with xlrd when the note was written: sheet JUL rows 5, 11, 12, 23, 34.
    assert sorted(sfy2027) == ["2026-07", "2026-08", "2026-09"]
    assert sfy2027["2026-07"]["persons"]["OB"] == (2212, 39, 1890, 7902, 351, 81863, 94257)
    assert sfy2027["2026-07"]["persons"]["MB"] == (351, 5, 333, 1029, 20, 15504, 17242)
    assert _total(sfy2027, "2026-07", "persons", "STATE") == 158135
    assert _total(sfy2027, "2026-07", "households", "STATE") == 78231
    assert _total(sfy2027, "2026-07", "benefits_usd", "STATE") == 50737758
    # Section 5: September 2026, the latest month.
    assert _total(sfy2027, "2026-09", "persons", "STATE") == 157065
    assert _total(sfy2027, "2026-09", "households", "STATE") == 77580


def test_xlsx(sfy2026):
    # Section 5 and 7: sheet "JUL 2025" rows 8 and 15, and the branches' persons.
    assert sorted(sfy2026) == [f"2025-{m:02d}" for m in range(7, 13)] + [f"2026-{m:02d}" for m in range(1, 6)]
    assert sfy2026["2025-07"]["persons"]["OB"] == (2277, 12, 1984, 8162, 418, 85194, 98047)
    assert [_total(sfy2026, "2025-07", "persons", c) for c in ("HB", "KB", "MB")] == [40884, 8516, 18089]
    assert _total(sfy2026, "2025-07", "persons", "STATE") == 165536
    assert _total(sfy2026, "2025-07", "households", "STATE") == 84847
    assert _total(sfy2026, "2025-07", "benefits_usd", "STATE") == 57751636
    assert _total(sfy2026, "2026-01", "households", "STATE") == 80900
    assert _total(sfy2026, "2026-05", "persons", "STATE") == 157954
    assert "2026-06" not in sfy2026  # the JUN 2026 sheet is blank


# --- editions, units and rows ------------------------------------------------------------------


def test_rows_units_and_the_blank_month():
    rows, revised = hi.parse_editions([_edition(XLSX), _edition(XLS)], county_codes_path=COUNTIES,
                                      first_month="2025-07", absent_months=("2026-06",))
    check_unique(rows)
    assert revised == []
    units = {r.source_unit_id: (r.county_fips, r.source_unit_name) for r in rows}
    assert units == {"hi:15003": ("15003", "Oahu Branch"), "hi:15001": ("15001", "Hawaii Branch"),
                     "hi:15007": ("15007", "Kauai Branch"), MAUI_BRANCH_UNIT: (None, "Maui Branch"), "hi:state": (None, "STATE")}
    assert {r.month for r in rows} == {f"2025-{m:02d}" for m in range(7, 13)} | {f"2026-{m:02d}" for m in range(1, 10)}
    june = [r for r in rows if r.month == "2026-06"]
    assert len(june) == 15 and all(r.value is None and "not_reported" in r.flags for r in june)
    assert {r.raw_sha256 for r in june} == {json.loads(XLSX.with_suffix(".json").read_text())["raw_sha256"]}
    state = [r for r in rows if r.source_unit_id == "hi:state"]
    assert all("state_total" in r.flags for r in state)
    mb = next(r for r in rows if r.source_unit_id == MAUI_BRANCH_UNIT and r.month == "2026-08" and r.measure == "persons")
    assert mb.value is not None and mb.flags == ()
    assert len(rows) == 15 * 5 * 3


def test_an_absent_month_must_be_named():
    with pytest.raises(ParseError, match="no summary reports"):
        hi.parse_editions([_edition(XLSX), _edition(XLS)], county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    with pytest.raises(ParseError, match="no summary reports"):
        hi.parse_editions([_edition(XLSX), _edition(XLS)], county_codes_path=COUNTIES, first_month="2025-07",
                          absent_months=("2026-05", "2026-06"))


def test_the_window_must_start_in_the_files():
    with pytest.raises(ParseError, match="start at 2025-07, after 2025-06"):
        hi.parse_editions([_edition(XLSX)], county_codes_path=COUNTIES, first_month="2025-06", absent_months=("2026-06",))


def _fake_month(state_persons: int) -> hi.Month:
    t = {c: (0, 0, 0, 0, 0, 1, 1) for c in hi.ROWS}
    t["STATE"] = (0, 0, 0, 0, 0, state_persons, state_persons)
    return {m: dict(t) for m in hi.MEASURES}


def test_the_newest_posted_copy_is_read(monkeypatch):
    content = {"old": {"2025-07": _fake_month(10)}, "new": {"2025-07": _fake_month(11)}, "same": {"2025-07": _fake_month(10)}}
    monkeypatch.setattr(hi, "read_edition", lambda ed: content[ed.sha256])
    eds = [hi.Edition("a", b"", "2025-09-01", "2026-12-04", "new"), hi.Edition("b", b"", "2025-08-01", "2026-12-04", "old")]
    rows, revised = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    assert revised == ["2025-07"]
    assert {r.raw_sha256 for r in rows} == {"new"}
    assert next(r.value for r in rows if r.source_unit_id == "hi:state" and r.measure == "persons") == 11
    # Same posting and archive date, different figures: which is newer is unknown.
    eds = [hi.Edition("a", b"", "2025-09-01", "2026-12-04", "new"), hi.Edition("b", b"", "2025-09-01", "2026-12-04", "old")]
    with pytest.raises(ParseError, match="posted and archived at the same time"):
        hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    # ... and the same figures are no conflict.
    eds = [hi.Edition("a", b"", "2025-09-01", "2026-12-04", "same"), hi.Edition("b", b"", "2025-09-01", "2026-12-04", "old")]
    rows, revised = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    assert revised == []


def test_the_misposted_audit_is_no_summary():
    sha = next(iter(hi.NOT_A_SUMMARY))
    assert hi.read_edition(hi.Edition("main-2023-03_SFY-2023-SUMMARY-dec.pdf", b"%PDF", "", "", sha)) == {}


def test_the_crosswalk():
    branches = build_hi_crosswalk(COUNTIES)
    assert {c: (b.unit_id, b.county_fips) for c, b in branches.items()} == {
        "OB": ("hi:15003", "15003"), "HB": ("hi:15001", "15001"), "KB": ("hi:15007", "15007"), "MB": (MAUI_BRANCH_UNIT, None)}
    assert combined_members(COUNTIES) == {MAUI_BRANCH_UNIT: ("15009", "15005")}


# --- refusals: the tables ----------------------------------------------------------------------


def _copy(month: hi.Month) -> hi.Month:
    return {m: dict(t) for m, t in month.items()}


def _set(table: hi.Table, code: str, col: str, value: int) -> None:
    i = hi.COLUMNS.index(col)
    table[code] = table[code][:i] + (value,) + table[code][i + 1:]


def test_check_month_refuses_a_row_whose_categories_miss_its_total(sfy2023):
    m = _copy(sfy2023["2023-04"])
    _set(m["persons"], "OB", "NPA", m["persons"]["OB"][5] + 1)
    with pytest.raises(ParseError, match="row OB: the categories sum to"):
        hi.check_month(m, "x")


def test_check_month_refuses_branches_that_miss_the_state(sfy2023):
    m = _copy(sfy2023["2023-04"])
    _set(m["households"], "STATE", "GA", m["households"]["STATE"][2] + 1)
    _set(m["households"], "STATE", "TOTAL", m["households"]["STATE"][6] + 1)
    with pytest.raises(ParseError, match="GA: OB\\+HB\\+KB\\+MB is"):
        hi.check_month(m, "x")


def test_check_month_refuses_islands_that_miss_the_branch(sfy2023):
    m = _copy(sfy2023["2023-04"])
    for code in ("MB", "STATE"):
        _set(m["benefits_usd"], code, "TANF", m["benefits_usd"][code][0] + 5)
        _set(m["benefits_usd"], code, "TOTAL", m["benefits_usd"][code][6] + 5)
    with pytest.raises(ParseError, match="TANF: Maui\\+Molokai\\+Lanai is"):
        hi.check_month(m, "x")


def test_check_month_refuses_a_zero_total(sfy2023):
    m = _copy(sfy2023["2023-04"])
    lanai = m["persons"]["Lanai"]
    m["persons"]["Lanai"] = (0,) * 7
    for code in ("MB", "STATE"):
        m["persons"][code] = tuple(a - b for a, b in zip(m["persons"][code], lanai))
    with pytest.raises(ParseError, match="row Lanai: TOTAL is 0"):
        hi.check_month(m, "x")


def test_a_named_defect_cell_must_print_its_figure(monkeypatch, sfy2023):
    month = sfy2023["2023-04"]["benefits_usd"]
    monkeypatch.setattr(hi, "DEFECT_CELLS", {("2023-04", "benefits_usd", "STATE", "GA"): month["STATE"][2] + 1})
    with pytest.raises(ParseError, match="DEFECT_CELLS names"):
        hi.read_edition(_edition(PDF_A))


def test_a_named_defect_cell_is_replaced_by_its_column_sum(monkeypatch, pdf_a_pages):
    # Put another row's figure in April 2023's STATE GA, as July 2019's print does, and name it.
    pages = [(n, list(lines)) for n, lines in pdf_a_pages]
    page = next(lines for n, lines in pages if lines[1] == "(APR)")
    i = page.index("COUPON ISSUANCE") + 2 + hi.ROWS.index("STATE")
    assert page[i] == "STATE 2,206,343 8,154 1,577,933 4,982,631 191,162 53,113,639 62,079,862"
    page[i] = "STATE 2,206,343 8,154 376,330 4,982,631 191,162 53,113,639 62,079,862"
    monkeypatch.setattr(hi, "pdf_pages", lambda data: pages)
    with pytest.raises(ParseError, match="row STATE: the categories sum to"):
        hi.read_edition(_edition(PDF_A))
    monkeypatch.setattr(hi, "DEFECT_CELLS", {("2023-04", "benefits_usd", "STATE", "GA"): 376330})
    months = hi.read_edition(_edition(PDF_A))
    assert months["2023-04"]["benefits_usd"]["STATE"][2] == 1577933


# --- refusals: the PDF ---------------------------------------------------------------------------


def _pages_with(pdf_pages, month: str, old: str, new: str):
    out = []
    for n, lines in pdf_pages:
        if lines[1] == f"({month})":
            assert old in lines, old
            lines = [new if line == old else line for line in lines]
        out.append((n, lines))
    return out


def test_pdf_refuses_a_page_of_another_fiscal_year(pdf_a_pages):
    pages = [(n, ["SFY 2022 SUMMARY"] + lines[1:]) if lines[1] == "(MAR)" else (n, lines) for n, lines in pdf_a_pages]
    with pytest.raises(ParseError, match="titled 'SFY 2022 SUMMARY' in a file named for SFY 2023"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_pdf_refuses_an_unknown_page_title(pdf_a_pages):
    pages = [(n, lines[:1] + ["(SUMMARY)"] + lines[2:]) if lines[1] == "(MAR)" else (n, lines) for n, lines in pdf_a_pages]
    with pytest.raises(ParseError, match="neither a month nor a totals page"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_pdf_reads_no_totals_page(pdf_b_pages):
    labels = [lines[1] for _, lines in pdf_b_pages]
    assert "(STATE TOTALS)" in labels and "(MAUI COUNTY TOTALS)" in labels
    assert [m for m, _, _ in hi.read_pdf_pages(pdf_b_pages, 2024, "x")] == list(hi.MONTHS)


def test_pdf_refuses_a_moved_row(pdf_a_pages):
    pages = _pages_with(pdf_a_pages, "APR", "KB 231 0 148 523 7 7,225 8,134", "Kauai 231 0 148 523 7 7,225 8,134")
    with pytest.raises(ParseError, match="expected row 'KB'"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_pdf_refuses_a_changed_header(pdf_a_pages):
    pages = [(n, lines[:3] + ["ISL/BR TANF TAONF GA SSI ABD SNAP TOTAL"] + lines[4:]) if lines[1] == "(APR)" else (n, lines)
             for n, lines in pdf_a_pages]
    with pytest.raises(ParseError, match="header changed"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_pdf_refuses_a_row_short_of_a_figure(pdf_a_pages):
    pages = _pages_with(pdf_a_pages, "APR", "KB 231 0 148 523 7 7,225 8,134", "KB 231 0 148 523 7,225 8,134")
    with pytest.raises(ParseError, match="row KB: 6 figures, expected 7"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_pdf_reads_a_named_blank_cell_as_zero(monkeypatch, pdf_a_pages):
    pages = _pages_with(pdf_a_pages, "APR", "Lanai 15 0 5 16 0 229 265", "Lanai 15 0 5 16 229 265")
    monkeypatch.setattr(hi, "BLANK_CELLS", {("2023-04", "persons", "Lanai"): "ABD"})
    months = dict((m, t) for m, t, _ in hi.read_pdf_pages(pages, 2023, "x"))
    assert months["APR"]["persons"]["Lanai"] == (15, 0, 5, 16, 0, 229, 265)
    # A named blank that prints a figure after all stops the parse.
    with pytest.raises(ParseError, match="where BLANK_CELLS says ABD is empty"):
        hi.read_pdf_pages(pdf_a_pages, 2023, "x")


def test_pdf_refuses_a_figure_that_is_not_a_count(pdf_a_pages):
    pages = _pages_with(pdf_a_pages, "APR", "KB 231 0 148 523 7 7,225 8,134", "KB 231 0 148 523 7 7,22 8,134")
    with pytest.raises(ParseError, match="not a count: '7,22'"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_pdf_refuses_a_month_blank_in_part(pdf_a_pages):
    pages = _pages_with(pdf_a_pages, "APR", "KB 231 0 148 523 7 7,225 8,134", "KB 0")
    with pytest.raises(ParseError, match="some rows are blank"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_pdf_skips_a_page_not_read(monkeypatch, pdf_a_pages):
    sha = json.loads(PDF_A.with_suffix(".json").read_text())["raw_sha256"]
    monkeypatch.setattr(hi, "NOT_READ", {(sha, "APR"): "test"})
    assert "2023-04" not in hi.read_edition(_edition(PDF_A))
    monkeypatch.setattr(hi, "NOT_READ", {(sha, "APR"): "test", (sha, "XXX"): "a page the file lacks"})
    with pytest.raises(ParseError, match="NOT_READ names month pages \\['XXX'\\]"):
        hi.read_edition(_edition(PDF_A))


# --- refusals: order and reporting -------------------------------------------------------------


def test_months_out_of_fiscal_order_are_refused(monkeypatch, pdf_a_pages):
    pages = list(pdf_a_pages)
    jan = next(i for i, (_, lines) in enumerate(pages) if lines[1] == "(JAN)")
    pages.insert(0, pages.pop(jan))
    monkeypatch.setattr(hi, "pdf_pages", lambda data: pages)
    with pytest.raises(ParseError, match="not the fiscal year's"):
        hi.read_edition(_edition(PDF_A))
    sha = json.loads(PDF_A.with_suffix(".json").read_text())["raw_sha256"]
    monkeypatch.setattr(hi, "OUT_OF_ORDER", {sha: ("JAN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC", "FEB", "MAR", "APR", "MAY", "JUN")})
    assert len(hi.read_edition(_edition(PDF_A))) == 12


def test_a_month_printed_twice_is_refused(monkeypatch, pdf_a_pages):
    pages = list(pdf_a_pages) + [next(p for p in pdf_a_pages if p[1][1] == "(JUN)")]
    monkeypatch.setattr(hi, "pdf_pages", lambda data: pages)
    with pytest.raises(ParseError, match="a month prints twice"):
        hi.read_edition(_edition(PDF_A))


def test_a_month_reported_after_a_blank_one_is_refused(monkeypatch, pdf_a_pages):
    def blank(lines):
        return [line.split(" ")[0] + " 0" if line.split(" ")[0] in hi.ROWS else line for line in lines]
    pages = [(n, blank(lines)) if lines[1] == "(MAR)" else (n, lines) for n, lines in pdf_a_pages]
    monkeypatch.setattr(hi, "pdf_pages", lambda data: pages)
    with pytest.raises(ParseError, match="reported after .*page 82"):
        hi.read_edition(_edition(PDF_A))


def test_a_file_that_is_no_known_format_is_refused():
    with pytest.raises(ParseError, match="neither a PDF, an xls nor an xlsx"):
        hi.read_edition(hi.Edition("main-2026-06_SFY-2026-SUMMARY.csv", b"STATE,1", "", "", "x"))
    with pytest.raises(ParseError, match="not a summary's name"):
        hi.edition_sfy("main-2026-06_Report.pdf")


def test_a_pdf_with_no_month_page_is_refused(monkeypatch):
    monkeypatch.setattr(hi, "pdf_pages", lambda data: [])
    with pytest.raises(ParseError, match="no month page or sheet"):
        hi.read_edition(hi.Edition("main-2026-06_SFY-2026-SUMMARY.pdf", b"%PDF", "", "", "x"))


# --- refusals: the xls ---------------------------------------------------------------------------


class _Sheet:
    def __init__(self, sheet, overrides):
        self.sheet, self.overrides = sheet, overrides

    def cell_value(self, r, c):
        return self.overrides.get((r, c), self.sheet.cell_value(r, c))


class _Book:
    """The fixture workbook with some cells changed: {(sheet, row, col): value}, 0-based."""

    def __init__(self, overrides=None, names=None):
        self.book = xlrd.open_workbook(XLS)
        self.overrides, self.names = overrides or {}, names

    def sheet_names(self):
        return self.names or self.book.sheet_names()

    def sheet_by_name(self, name):
        return _Sheet(self.book.sheet_by_name(name), {(r, c): v for (s, r, c), v in self.overrides.items() if s == name})


def test_xls_fake_book_reads_as_the_file():
    assert [m for m, t, _ in hi.read_xls_book(_Book(), "x") if t] == ["JUL", "AUG", "SEP"]


def test_xls_refuses_other_sheets():
    names = xlrd.open_workbook(XLS).sheet_names()
    with pytest.raises(ParseError, match="expected 'Acronym Key' and JUL ... JUN"):
        hi.read_xls_book(_Book(names=[names[0], names[2], names[1], *names[3:]]), "x")


def test_xls_refuses_a_moved_title():
    with pytest.raises(ParseError, match="expected 'NUMBER OF HOUSEHOLDS'"):
        hi.read_xls_book(_Book({("AUG", 13, 0): "NUMBER OF CASES"}), "x")


def test_xls_refuses_a_changed_header():
    with pytest.raises(ParseError, match="header changed"):
        hi.read_xls_book(_Book({("AUG", 25, 6): "SNAP ONLY"}), "x")


def test_xls_refuses_a_moved_row():
    with pytest.raises(ParseError, match="'Lanai', expected 'Molokai'"):
        hi.read_xls_book(_Book({("AUG", 8, 0): "Lanai"}), "x")


def test_xls_refuses_a_cell_that_is_not_a_count():
    with pytest.raises(ParseError, match="GA: not a count: 12.5"):
        hi.read_xls_book(_Book({("AUG", 4, 3): 12.5}), "x")
    with pytest.raises(ParseError, match="TANF: not a count: ''"):
        hi.read_xls_book(_Book({("AUG", 4, 1): ""}), "x")


def test_xls_refuses_a_month_blank_in_part():
    with pytest.raises(ParseError, match="some rows are blank"):
        hi.read_xls_book(_Book({("AUG", 4, c): "" for c in range(1, 7)} | {("AUG", 4, 7): 0.0}), "x")


# --- refusals: the xlsx --------------------------------------------------------------------------


def _xlsx(edit) -> bytes:
    book = openpyxl.load_workbook(XLSX)
    edit(book)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _read_xlsx(data: bytes):
    return hi.read_xlsx(data, 2026, "x")


def test_xlsx_refuses_a_sheet_of_another_year():
    with pytest.raises(ParseError, match="expected \\['JUL 2025'"):
        _read_xlsx(_xlsx(lambda b: setattr(b["JAN 2026"], "title", "JAN 2025")))


def test_xlsx_refuses_a_title_for_another_month():
    def edit(b):
        b["AUG 2025"]["B1"] = b["AUG 2025"]["B1"].value.replace("August 2025", "August 2024")
    with pytest.raises(ParseError, match="not the report for August 2025"):
        _read_xlsx(_xlsx(edit))


def test_xlsx_refuses_a_moved_table():
    def edit(b):
        b["AUG 2025"].cell(17, 1).value = "Number of Cases"
    with pytest.raises(ParseError, match="row 17: 'Number of Cases'"):
        _read_xlsx(_xlsx(edit))


def test_xlsx_refuses_a_changed_header_or_row():
    with pytest.raises(ParseError, match="header changed"):
        _read_xlsx(_xlsx(lambda b: setattr(b["AUG 2025"].cell(7, 7), "value", "NPA")))
    with pytest.raises(ParseError, match="'Lanai', expected 'Lanai Island'"):
        _read_xlsx(_xlsx(lambda b: setattr(b["AUG 2025"].cell(13, 1), "value", "Lanai")))


def test_xlsx_refuses_cells_that_are_not_counts_or_blank_in_part():
    with pytest.raises(ParseError, match="not counts"):
        _read_xlsx(_xlsx(lambda b: setattr(b["AUG 2025"].cell(8, 2), "value", "2,277")))
    with pytest.raises(ParseError, match="some cells are blank and some are not"):
        _read_xlsx(_xlsx(lambda b: setattr(b["AUG 2025"].cell(8, 2), "value", None)))


# --- the fetch -----------------------------------------------------------------------------------


def test_the_listings_name_the_summaries():
    main = fetch_hi.summaries((HI / "media-main.json").read_bytes(), "main")
    bessd = fetch_hi.summaries((HI / "media-bessd.json").read_bytes(), "bessd")
    assert len(main) == 37 and len(bessd) == 12
    assert {u.sfy for u in main + bessd} == set(range(2020, 2028))
    names = {u.filename for u in main + bessd}
    assert "main-2020-06_SFY-may-2020-SUMMARY.pdf" in names and "main-2026-06_Partic-SFY-2026-WCAG.xlsx" in names
    assert "bessd-2026-08_SFY-2027-SUMMARY.xls" in names and "bessd-2026-10_SFY-2027-SUMMARY-1.xls" in names
    assert len(names) == 49  # one name per upload, though several folders hold SFY-2026-SUMMARY.xls
    assert not any("SCASF" in n or "LGBTQ" in n or "HiYC" in n for n in names)
    modified = fetch_hi.modified_dates([("main", (HI / "media-main.json").read_bytes()), ("bessd", (HI / "media-bessd.json").read_bytes())])
    assert modified["https://humanservices.hawaii.gov/bessd/files/2026/08/SFY-2027-SUMMARY.xls"] == "2026-10-09T12:48:14"


def test_a_summary_name_must_carry_one_year():
    assert fetch_hi.sfy_of("SFY-may-2020-SUMMARY.pdf") == 2020
    assert fetch_hi.sfy_of("SFY-2025-SCASF-Report-signed.pdf") is None
    assert fetch_hi.sfy_of("Application-Timeliness-FFY-2021-summary.pdf") is None
    with pytest.raises(RuntimeError, match="names \\['2025', '2026'\\]"):
        fetch_hi.sfy_of("SFY-2025-2026-SUMMARY.xls")
    with pytest.raises(RuntimeError, match="names no year"):
        fetch_hi.sfy_of("Partic-WCAG.xlsx")


LANDING = '<a href="https://humanservices.hawaii.gov/bessd/files/2026/10/SFY-2027-SUMMARY-1.xls">SFY 2027</a>' \
          '<a href="https://humanservices.hawaii.gov/wp-content/uploads/2020/06/SFY-2019-SUMMARY.pdf">SFY 2019</a>'


def _client(landing: str, served: dict[str, bytes] | None = None):
    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if url == fetch_hi.LISTINGS["main"]:
            return httpx.Response(200, content=(HI / "media-main.json").read_bytes())
        if url == fetch_hi.LISTINGS["bessd"]:
            return httpx.Response(200, content=(HI / "media-bessd.json").read_bytes())
        if url == fetch_hi.LANDING_URL:
            return httpx.Response(200, text=landing)
        if served and url in served:
            return httpx.Response(200, content=served[url])
        return httpx.Response(200, content=b"%PDF-1.4 " + url.encode())
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_archives_every_summary_and_stores_nothing_twice(tmp_path):
    raw = tmp_path / "data" / "raw"
    recs = fetch_hi.fetch_hi(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=_client(LANDING))
    assert len(recs) == 2 + 49 and all(r.stored for r in recs)
    assert recs[0].path.endswith("hi/2026-12-04/media-main.json")
    again = fetch_hi.fetch_hi(raw_dir=raw, fetch_date=dt.date(2026, 12, 11), client=_client(LANDING))
    assert not any(r.stored for r in again)


def test_fetch_refuses_a_linked_summary_the_listings_do_not_name(tmp_path):
    landing = LANDING + '<a href="https://humanservices.hawaii.gov/bessd/files/2026/12/SFY-2027-SUMMARY-2.xls">SFY 2027</a>'
    with pytest.raises(RuntimeError, match="SFY-2027-SUMMARY-2.xls"):
        fetch_hi.fetch_hi(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 4), client=_client(landing))


def test_fetch_refuses_bytes_that_are_no_summary(tmp_path):
    url = "https://humanservices.hawaii.gov/wp-content/uploads/2026/06/Partic-SFY-2026-WCAG.xlsx"
    with pytest.raises(Exception, match="expected a PDF, xls or xlsx summary"):
        fetch_hi.fetch_hi(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 4),
                          client=_client(LANDING, {url: b"<html>Just a moment...</html>"}))


def test_pdf_refuses_a_page_missing_a_table(pdf_a_pages):
    pages = [(n, [line for line in lines if line != "COUPON ISSUANCE"]) if lines[1] == "(APR)" else (n, lines) for n, lines in pdf_a_pages]
    with pytest.raises(ParseError, match="no 'COUPON ISSUANCE' table"):
        hi.read_pdf_pages(pages, 2023, "x")


def test_no_edition_or_no_month_is_refused(monkeypatch):
    with pytest.raises(ParseError, match="no Hawaii summary"):
        hi.parse_editions([], county_codes_path=COUNTIES)
    sha = next(iter(hi.NOT_A_SUMMARY))
    with pytest.raises(ParseError, match="no month in any Hawaii summary"):
        hi.parse_editions([hi.Edition("main-2023-03_SFY-2023-SUMMARY-dec.pdf", b"%PDF", "", "", sha)], county_codes_path=COUNTIES)


def test_an_absent_month_cites_its_fiscal_years_file(monkeypatch):
    monkeypatch.setattr(hi, "read_edition", lambda ed: {"2026-05": _fake_month(10), "2026-07": _fake_month(10)})
    eds = [hi.Edition("bessd-2026-10_SFY-2027-SUMMARY-1.xls", b"", "2026-10-09", "2026-12-04", "x")]
    with pytest.raises(ParseError, match="2026-06: no archived summary for SFY 2026"):
        hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2026-05", absent_months=("2026-06",))


def test_archive_names_need_an_upload_folder():
    assert fetch_hi.archive_filename("main", "https://humanservices.hawaii.gov/wp-content/uploads/2025/11/SFY-2026-SUMMARY.xls") == \
        "main-2025-11_SFY-2026-SUMMARY.xls"
    with pytest.raises(RuntimeError, match="not under the bessd site's uploads"):
        fetch_hi.archive_filename("bessd", "https://humanservices.hawaii.gov/wp-content/uploads/2025/11/SFY-2026-SUMMARY.xls")
    with pytest.raises(RuntimeError, match="expected /bessd/files/YYYY/MM/<name>"):
        fetch_hi.archive_filename("bessd", "https://humanservices.hawaii.gov/bessd/files/SFY-2026-SUMMARY.xls")


def test_a_listing_must_be_one_and_whole(tmp_path):
    with pytest.raises(fetch_hi.RefusedBytes):
        fetch_hi._require_listing(b"<html>Just a moment...</html>")
    with pytest.raises(fetch_hi.RefusedBytes):
        fetch_hi._require_listing(b'{"code": "rest_no_route"}')
    full = json.dumps([{"source_url": f"https://humanservices.hawaii.gov/wp-content/uploads/2026/01/x{i}.pdf", "modified": "x"}
                       for i in range(100)]).encode()
    with pytest.raises(RuntimeError, match="a second page may hold more"):
        fetch_hi.summaries(full, "main")


def test_fetch_refuses_listings_without_sfy_2020(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_hi, "SFY_FIRST", 2028)
    with pytest.raises(RuntimeError, match="name no SFY 2028 summary"):
        fetch_hi.fetch_hi(raw_dir=tmp_path / "data" / "raw", fetch_date=dt.date(2026, 12, 4), client=_client(""))
