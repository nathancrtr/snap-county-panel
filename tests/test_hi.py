import dataclasses
import datetime as dt
import io
import json
import re
from pathlib import Path

import openpyxl
import pytest
import xlrd

from snap_panel import cli
from snap_panel.crosswalk.hi import MAUI_BRANCH_UNIT, build_hi_crosswalk, combined_members
from snap_panel.fetch import hi as fetch_hi
from snap_panel.parse import hi
from snap_panel.parse.common import ParseError, check_unique

FIX = Path(__file__).parent / "fixtures"
HI = FIX / "hi"
COUNTIES = FIX / "census" / "national_county2020_hi.txt"
PDF_A = HI / "main-2023-10_SFY-2023-SUMMARY.pdf"  # ten pages a month, nothing beside the tables
PDF_B = HI / "main-2025-03_SFY-2024-SUMMARY.pdf"  # three pages a month, the acronym key beside the rows
PDF_2022 = HI / "main-2022-12_SFY-2022-SUMMARY.pdf"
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
    """Every value read from the fixture's cells as printed by xlrd, used only to print each sheet's
    rows A to H (2026-12-04): sheet JUL rows 5, 11, 12, 23 and 34, sheet SEP rows 12 and 23. They
    equal the readings in docs/sources/hi.md sections 5 and 7."""
    assert sorted(sfy2027) == ["2026-07", "2026-08", "2026-09"]
    assert sfy2027["2026-07"]["persons"]["OB"] == (2212, 39, 1890, 7902, 351, 81863, 94257)
    assert sfy2027["2026-07"]["persons"]["MB"] == (351, 5, 333, 1029, 20, 15504, 17242)
    assert _total(sfy2027, "2026-07", "persons", "STATE") == 158135
    assert _total(sfy2027, "2026-07", "households", "STATE") == 78231
    assert _total(sfy2027, "2026-07", "benefits_usd", "STATE") == 50737758
    # Sheet SEP: September 2026, the latest month.
    assert _total(sfy2027, "2026-09", "persons", "STATE") == 157065
    assert _total(sfy2027, "2026-09", "households", "STATE") == 77580


def test_xlsx(sfy2026):
    """Every value read from the fixture's cells as printed by openpyxl, used only to print each
    sheet's rows A to H (2026-12-04): sheet "JUL 2025" rows 8 to 15, 26 and 37, "JAN 2026" row 26,
    "MAY 2026" row 15, and "JUN 2026", every cell of whose three tables is empty. They equal the
    readings in docs/sources/hi.md sections 5 and 7."""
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
    """The values are the TOTAL column as the files print it, read from the cells printed by openpyxl
    (xlsx, sheet "JUL 2025": rows 8, 14 and 15 of the persons table, 19, 25 and 26 of the households
    table, 30, 36 and 37 of the issuance table) and xlrd (xls, sheet SEP: rows 6, 12, 22, 23 and 34),
    each library used only to print the cells (2026-12-04)."""
    rows, revised = hi.parse_editions([_edition(XLSX), _edition(XLS)], county_codes_path=COUNTIES,
                                      first_month="2025-07", absent_months=("2026-06",))
    check_unique(rows)
    value = {(r.source_unit_id, r.month, r.measure): r.value for r in rows}
    assert {m: value[("hi:15003", "2025-07", m)] for m in hi.MEASURES} == {"persons": 98047, "households": 49842, "benefits_usd": 34137639}
    assert {m: value[(MAUI_BRANCH_UNIT, "2025-07", m)] for m in hi.MEASURES} == {"persons": 18089, "households": 9230, "benefits_usd": 6257451}
    assert {m: value[("hi:state", "2025-07", m)] for m in hi.MEASURES} == {"persons": 165536, "households": 84847, "benefits_usd": 57751636}
    assert {m: value[("hi:state", "2026-09", m)] for m in hi.MEASURES} == {"persons": 157065, "households": 77580, "benefits_usd": 50303195}
    assert value[("hi:15001", "2026-09", "persons")] == 38223
    assert value[(MAUI_BRANCH_UNIT, "2026-09", "households")] == 8360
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
    """STATE prints `state_persons` persons, ten times as many households and a hundred times as many
    dollars, its SNAP-only column one less than TOTAL; every other row prints 1."""
    out = {}
    for k, m in enumerate(hi.MEASURES):
        n = state_persons * 10 ** k
        t = {c: (0, 0, 0, 0, 0, 1, 1) for c in hi.ROWS}
        t["STATE"] = (1, 0, 0, 0, 0, n - 1, n)
        out[m] = t
    return out


def _fake_read(content: dict, pages=("JUL",)):
    """read_edition_pages for editions whose sha256 names their months in `content`."""
    return lambda ed: (pages, content[ed.sha256])


def _state(rows, month="2025-07") -> dict:
    return {r.measure: r.value for r in rows if r.source_unit_id == "hi:state" and r.month == month}


def test_the_newest_posted_copy_is_read(monkeypatch):
    content = {"old": {"2025-07": _fake_month(10)}, "new": {"2025-07": _fake_month(11)}, "same": {"2025-07": _fake_month(10)}}
    monkeypatch.setattr(hi, "read_edition_pages", _fake_read(content))
    monkeypatch.setattr(hi, "REVISED", {("2025-07", "old", "new"): "test"})
    eds = [hi.Edition("main-2025-09_SFY-2026-SUMMARY-a.xls", b"", "2025-09-01", "2026-12-04", "new"), hi.Edition("main-2025-09_SFY-2026-SUMMARY-b.xls", b"", "2025-08-01", "2026-12-04", "old")]
    rows, revised = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    assert revised == ["2025-07"]
    assert {r.raw_sha256 for r in rows} == {"new"}
    assert _state(rows) == {"persons": 11, "households": 110, "benefits_usd": 1100}
    # Same posting and archive date, different figures: which is newer is unknown.
    eds = [hi.Edition("main-2025-09_SFY-2026-SUMMARY-a.xls", b"", "2025-09-01", "2026-12-04", "new"), hi.Edition("main-2025-09_SFY-2026-SUMMARY-b.xls", b"", "2025-09-01", "2026-12-04", "old")]
    with pytest.raises(ParseError, match="posted and archived at the same time"):
        hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    # ... and the same figures are no conflict.
    eds = [hi.Edition("main-2025-09_SFY-2026-SUMMARY-a.xls", b"", "2025-09-01", "2026-12-04", "same"), hi.Edition("main-2025-09_SFY-2026-SUMMARY-b.xls", b"", "2025-09-01", "2026-12-04", "old")]
    rows, revised = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    assert revised == []


def test_the_posting_date_outranks_the_archive_date(monkeypatch):
    # "new" was posted later and archived earlier than "old"; the posting decides.
    content = {"old": {"2025-07": _fake_month(10)}, "new": {"2025-07": _fake_month(11)}}
    monkeypatch.setattr(hi, "read_edition_pages", _fake_read(content))
    monkeypatch.setattr(hi, "REVISED", {("2025-07", "old", "new"): "test"})
    eds = [hi.Edition("main-2025-09_SFY-2026-SUMMARY-a.xls", b"", "2025-09-01", "2026-12-04", "new"), hi.Edition("main-2025-09_SFY-2026-SUMMARY-b.xls", b"", "2025-08-01", "2026-12-11", "old")]
    rows, _ = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    assert _state(rows)["persons"] == 11
    # The same posting date: the copy archived later is read.
    eds = [hi.Edition("main-2025-09_SFY-2026-SUMMARY-a.xls", b"", "2025-09-01", "2026-12-04", "old"), hi.Edition("main-2025-09_SFY-2026-SUMMARY-b.xls", b"", "2025-09-01", "2026-12-11", "new")]
    rows, _ = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    assert _state(rows)["persons"] == 11


def test_a_revision_must_be_named(monkeypatch):
    # A later file under the same year's name printing other figures for a month it shares with an
    # earlier one, as a file posted under the wrong year's name would.
    content = {"old": {"2025-07": _fake_month(10), "2025-08": _fake_month(10)},
               "new": {"2025-07": _fake_month(11), "2025-08": _fake_month(12)}}
    monkeypatch.setattr(hi, "read_edition_pages", _fake_read(content, ("JUL", "AUG")))
    eds = [hi.Edition("main-2025-09_SFY-2026-SUMMARY.xls", b"", "2025-09-01", "2026-12-04", "old"),
           hi.Edition("main-2025-10_SFY-2026-SUMMARY.xls", b"", "2025-10-01", "2026-12-04", "new")]
    monkeypatch.setattr(hi, "REVISED", {})
    with pytest.raises(ParseError, match=r"main-2025-10_SFY-2026-SUMMARY.xls prints \['2025-07', '2025-08'\] differently "
                                         r"from main-2025-09_SFY-2026-SUMMARY.xls"):
        hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    monkeypatch.setattr(hi, "REVISED", {("2025-07", "old", "new"): "test"})
    with pytest.raises(ParseError, match=r"prints \['2025-08'\] differently"):
        hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    monkeypatch.setattr(hi, "REVISED", {("2025-07", "old", "new"): "test", ("2025-08", "old", "new"): "test"})
    rows, revised = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())
    assert revised == ["2025-07", "2025-08"] and _state(rows, "2025-08")["persons"] == 12
    # A named revision the two editions do not show stops the parse too.
    content["new"]["2025-08"] = _fake_month(10)
    with pytest.raises(ParseError, match="REVISED names revisions the two editions do not show"):
        hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2025-07", absent_months=())


def test_the_april_2020_revision_is_named():
    (month, older, newer), = hi.REVISED
    assert month == "2020-04"
    assert older not in hi.NOT_A_SUMMARY and newer not in hi.NOT_A_SUMMARY and older != newer


def test_a_page_an_earlier_edition_holds_must_not_go_missing(monkeypatch):
    # The newer cumulative file prints no March page; the older one reported March.
    content = {"old": {"2026-01": _fake_month(10), "2026-02": _fake_month(10), "2026-03": _fake_month(10)},
               "new": {"2026-01": _fake_month(10), "2026-02": _fake_month(10), "2026-04": _fake_month(10)}}
    pages = {"old": tuple(hi.MONTHS), "new": tuple(m for m in hi.MONTHS if m != "MAR")}
    monkeypatch.setattr(hi, "read_edition_pages", lambda ed: (pages[ed.sha256], content[ed.sha256]))
    eds = [hi.Edition("main-2026-04_SFY-2026-SUMMARY.xls", b"", "2026-04-01", "2026-12-04", "old"),
           hi.Edition("main-2026-05_SFY-2026-SUMMARY.xls", b"", "2026-05-01", "2026-12-04", "new")]
    with pytest.raises(ParseError, match=r"main-2026-05_SFY-2026-SUMMARY.xls does not report \['2026-03'\], which "
                                         r"main-2026-04_SFY-2026-SUMMARY.xls, posted before it, does"):
        hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2026-01", absent_months=())
    # Named in NOT_READ, the page is incomplete there and the older copy is read.
    monkeypatch.setattr(hi, "NOT_READ", {("new", "MAR"): "test"})
    rows, _ = hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2026-01", absent_months=())
    assert {r.raw_sha256 for r in rows if r.month == "2026-03"} == {"old"}
    # A one-month file posted later is no cumulative edition and lacks the other months by design.
    monkeypatch.setattr(hi, "NOT_READ", {})
    pages["new"] = ("APR",)
    content["new"] = {"2026-04": _fake_month(10)}
    hi.parse_editions(eds, county_codes_path=COUNTIES, first_month="2026-01", absent_months=())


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


def test_a_named_defect_cell_of_the_maui_branch_is_replaced_by_its_islands_sum(monkeypatch, pdf_a_pages):
    # Put the Kauai Branch's GA in April 2023's MB GA, as November 2020's print does, and name it.
    pages = [(n, list(lines)) for n, lines in pdf_a_pages]
    page = next(lines for n, lines in pages if lines[1] == "(APR)")
    i = page.index("COUPON ISSUANCE") + 2 + hi.ROWS.index("MB")
    assert page[i] == "MB 202,277 3,244 108,825 419,262 11,778 5,737,021 6,482,407"
    page[i] = "MB 202,277 3,244 73,771 419,262 11,778 5,737,021 6,482,407"
    monkeypatch.setattr(hi, "pdf_pages", lambda data: pages)
    monkeypatch.setattr(hi, "DEFECT_CELLS", {("2023-04", "benefits_usd", "MB", "GA"): 73771})
    months = hi.read_edition(_edition(PDF_A))
    assert months["2023-04"]["benefits_usd"]["MB"][2] == 108825  # Maui 89,794 + Molokai 16,509 + Lanai 2,522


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


# --- the listings and names --------------------------------------------------------------------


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


def test_a_later_listing_dates_an_upload():
    url = "https://humanservices.hawaii.gov/bessd/files/2026/08/SFY-2027-SUMMARY.xls"
    gone = "https://humanservices.hawaii.gov/bessd/files/2026/07/SFY-2027-SUMMARY.xls"

    def listing(*items):
        return json.dumps([{"source_url": u, "modified": m, "modified_gmt": m} for u, m in items]).encode()
    first = listing((url, "2026-08-11T16:44:02"), (gone, "2026-07-01T00:00:00"))
    later = listing((url, "2026-10-09T12:48:14"))
    assert fetch_hi.modified_dates([("bessd", first), ("bessd", later)]) == {url: "2026-10-09T12:48:14", gone: "2026-07-01T00:00:00"}


def test_a_summary_name_must_carry_one_year():
    assert fetch_hi.sfy_of("SFY-may-2020-SUMMARY.pdf") == 2020
    assert fetch_hi.sfy_of("SFY-2025-SCASF-Report-signed.pdf") is None
    assert fetch_hi.sfy_of("Application-Timeliness-FFY-2021-summary.pdf") is None
    with pytest.raises(RuntimeError, match="names \\['2025', '2026'\\]"):
        fetch_hi.sfy_of("SFY-2025-2026-SUMMARY.xls")
    with pytest.raises(RuntimeError, match="names no year"):
        fetch_hi.sfy_of("Partic-WCAG.xlsx")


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
    monkeypatch.setattr(hi, "read_edition_pages", lambda ed: (("JUL",), {"2026-05": _fake_month(10), "2026-07": _fake_month(10)}))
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


# --- the hand import -----------------------------------------------------------------------------

DAY = dt.date(2026, 12, 11)
FILES = "https://humanservices.hawaii.gov/bessd/files/"
UPLOADS = "https://humanservices.hawaii.gov/wp-content/uploads/"
MAIN = (HI / "media-main.json").read_bytes()  # as archived on 2026-12-04
BESSD = (HI / "media-bessd.json").read_bytes()
LANDING = ('<a href="https://humanservices.hawaii.gov/bessd/files/2026/10/SFY-2027-SUMMARY-1.xls">SFY 2027</a>'
           '<a href="https://humanservices.hawaii.gov/wp-content/uploads/2020/06/SFY-2019-SUMMARY.pdf">SFY 2019</a>').encode()
XLS_BYTES = b"\xd0\xcf\x11\xe0 an xls"
SAVES = {"media.json": MAIN, "media (1).json": BESSD, "SNAP _ Department of Human Services.html": LANDING}  # the three saves every import holds
# Read off the listings by eye: the five uploads named SFY-2026-SUMMARY.xls.
SFY_2026 = ["bessd-2026-02_SFY-2026-SUMMARY.xls", "main-2025-09_SFY-2026-SUMMARY.xls", "main-2025-11_SFY-2026-SUMMARY.xls",
            "main-2025-12_SFY-2026-SUMMARY.xls", "main-2026-03_SFY-2026-SUMMARY.xls"]


def _drop(tmp_path: Path, files: dict[str, bytes]) -> tuple[Path, Path]:
    drop = tmp_path / "data" / "import" / "hi"
    drop.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (drop / name).write_bytes(data)
    return drop, tmp_path / "data" / "raw"


def test_import_archives_the_listings_the_page_then_each_summary_against_its_address(tmp_path):
    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    recs = fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert [(r.path, r.url) for r in recs] == [
        ("data/raw/hi/2026-12-11/media-bessd.json", "https://humanservices.hawaii.gov/bessd/wp-json/wp/v2/media?search=SFY&per_page=100"),
        ("data/raw/hi/2026-12-11/media-main.json", "https://humanservices.hawaii.gov/wp-json/wp/v2/media?search=SFY&per_page=100"),
        ("data/raw/hi/2026-12-11/snap.html", "https://humanservices.hawaii.gov/bessd/snap/"),
        ("data/raw/hi/2026-12-11/bessd-2026-10_SFY-2027-SUMMARY-1.xls", FILES + "2026/10/SFY-2027-SUMMARY-1.xls"),
    ]
    assert all(r.user_agent == "import" and r.status == 0 and r.stored for r in recs)
    assert (raw / "hi/2026-12-11/bessd-2026-10_SFY-2027-SUMMARY-1.xls").read_bytes() == XLS_BYTES
    assert list(drop.iterdir()) == []


def test_a_name_several_uploads_share_stops_the_import_until_it_is_saved_under_its_archived_name(tmp_path):
    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2026-SUMMARY.xls": XLS_BYTES})
    with pytest.raises(ValueError, match=re.escape("SFY-2026-SUMMARY.xls: the listings name 5 uploads of that name; save it under the "
                                                   "archived name of the one it is: " + ", ".join(SFY_2026))):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert (drop / "SFY-2026-SUMMARY.xls").exists() and not (raw / "fetch_log.jsonl").exists()
    # Saved under its archived name, each is the upload that name gives.
    (drop / "SFY-2026-SUMMARY.xls").unlink()
    for name in SFY_2026:
        (drop / name).write_bytes(XLS_BYTES + name.encode())
    recs = fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert [r.url for r in recs[3:]] == [FILES + "2026/02/SFY-2026-SUMMARY.xls", UPLOADS + "2025/09/SFY-2026-SUMMARY.xls",
                                         UPLOADS + "2025/11/SFY-2026-SUMMARY.xls", UPLOADS + "2025/12/SFY-2026-SUMMARY.xls",
                                         UPLOADS + "2026/03/SFY-2026-SUMMARY.xls"]
    # With every one archived, the shared name still names none of them: 2025/11 replaced in place and the
    # SNAP page's link (2026/03) saved in its place must not be filed as 2025/11.
    _drop(tmp_path, {**SAVES, "SFY-2026-SUMMARY.xls": XLS_BYTES + b"main-2026-03_SFY-2026-SUMMARY.xls"})
    with pytest.raises(ValueError, match="the listings name 5 uploads of that name"):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12))


def test_a_save_whose_bytes_are_another_uploads_copy_is_refused(tmp_path):
    drop, raw = _drop(tmp_path, {**SAVES, "main-2026-03_SFY-2026-SUMMARY.xls": XLS_BYTES})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    _drop(tmp_path, {**SAVES, "main-2025-11_SFY-2026-SUMMARY.xls": XLS_BYTES})
    with pytest.raises(ValueError, match=re.escape(f"main-2025-11_SFY-2026-SUMMARY.xls: its bytes are the archived copy of "
                                                   f"{UPLOADS}2026/03/SFY-2026-SUMMARY.xls, not of {UPLOADS}2025/11/SFY-2026-SUMMARY.xls")):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12))
    # Other bytes under that name are its own copy; saved again unchanged, they are logged and not stored.
    (drop / "main-2025-11_SFY-2026-SUMMARY.xls").write_bytes(XLS_BYTES + b" 2025/11")
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12))
    _drop(tmp_path, {**SAVES, "main-2025-11_SFY-2026-SUMMARY.xls": XLS_BYTES + b" 2025/11"})
    [*_, rec] = fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 13))
    assert (rec.url, rec.stored) == (UPLOADS + "2025/11/SFY-2026-SUMMARY.xls", False)


def test_a_unique_name_saved_again_unchanged_is_logged_and_not_stored(tmp_path):
    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    [*_, rec] = fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12))
    assert (rec.url, rec.stored, rec.path) == (FILES + "2026/10/SFY-2027-SUMMARY-1.xls", False,
                                               "data/raw/hi/2026-12-11/bessd-2026-10_SFY-2027-SUMMARY-1.xls")


def test_the_misposted_audit_is_refused_and_the_summary_it_shadows_is_saved_under_its_archived_name(tmp_path):
    drop, raw = _drop(tmp_path, {**SAVES, "main-2023-03_SFY-2023-SUMMARY-dec.pdf": b"%PDF audit"})
    with pytest.raises(ValueError, match="SFY-2023-SUMMARY-dec.pdf is not a summary .DHS's financial and compliance audit"):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    (drop / "main-2023-03_SFY-2023-SUMMARY-dec.pdf").rename(drop / "SFY-2023-SUMMARY-dec.pdf")
    with pytest.raises(ValueError, match="the listings name 2 uploads of that name"):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    (drop / "SFY-2023-SUMMARY-dec.pdf").rename(drop / "bessd-2023-03_SFY-2023-SUMMARY-dec.pdf")
    assert fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)[-1].url == FILES + "2023/03/SFY-2023-SUMMARY-dec.pdf"


@pytest.mark.parametrize("name, data, match", [
    ("SFY-2027-SUMMARY-1 (1).xls", XLS_BYTES, "not the name of a summary the media listings name from SFY 2020"),
    ("SFY-2019-SUMMARY.pdf", b"%PDF", "not the name of a summary"),
    ("SFY-2027-SUMMARY.xls", b"<html>Just a moment...</html>", "expected a PDF, xls or xlsx summary"),
    ("bessd-2026-10_SFY-2027-SUMMARY-1.xls", XLS_BYTES, "the same upload as SFY-2027-SUMMARY-1.xls"),
    ("media (2).json", BESSD, "a second bessd media listing, beside media .1..json; keep one"),
    ("snap.htm", LANDING, "2 saved pages"),
])
def test_a_name_or_file_it_does_not_recognize_stops_the_import_before_anything_moves(tmp_path, name, data, match):
    files = {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES, name: data}
    drop, raw = _drop(tmp_path, files)
    with pytest.raises(ValueError, match=match):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert sorted(p.name for p in drop.iterdir()) == sorted(files)
    assert not (raw / "fetch_log.jsonl").exists()


def _without(name: str) -> dict[str, bytes]:
    return {k: v for k, v in SAVES.items() if k != name}


def _listing(*urls: str) -> bytes:
    return json.dumps([{"source_url": u, "modified": "2026-01-01T00:00:00", "modified_gmt": "2026-01-01T10:00:00"} for u in urls]).encode()


@pytest.mark.parametrize("files, match", [
    (_without("media (1).json"), r"every import needs both media listings.*not in the drop folder: bessd \(https://humanservices.hawaii.gov/bessd/wp-json"),
    (_without("SNAP _ Department of Human Services.html"), "0 saved pages; every import needs the SNAP page"),
    ({**SAVES, "SNAP _ Department of Human Services.html": LANDING + b'<a href="/bessd/files/2026/12/SFY-2027-SUMMARY-2.xls">'},
     "the SNAP page links summaries the media listings do not name: .'https://humanservices.hawaii.gov/bessd/files/2026/12/SFY-2027-SUMMARY-2.xls'"),
    ({**SAVES, "SNAP _ Department of Human Services.html": b"<html>Just a moment...</html>"}, "links no summary; not the SNAP page"),
    ({**SAVES, "media (1).json": b'{"code": "rest_no_route"}'}, "media .1..json: not a media listing"),
    ({**SAVES, "media (1).json": _listing(FILES + "2026/10/SFY-2027-SUMMARY-1.xls", UPLOADS + "2026/06/x.pdf")}, "uploads of both sites"),
    ({**SAVES, "media (1).json": _listing(FILES + "2026/10/SFY-2027-SUMMARY-1.xls", "https://humanservices.hawaii.gov/fns/files/2026/06/x.pdf")},
     "naming https://humanservices.hawaii.gov/fns/files/2026/06/x.pdf, under neither site's uploads"),
    ({**SAVES, "media (1).json": _listing(*(f"{FILES}2026/01/x{i}.pdf" for i in range(100)))}, "a second page may hold more"),
])
def test_an_import_without_both_listings_and_the_page_that_agrees_with_them_is_refused(tmp_path, files, match):
    drop, raw = _drop(tmp_path, {**files, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    with pytest.raises(ValueError, match=match):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert len(list(drop.iterdir())) == len(files) + 1


def test_listings_without_sfy_2020_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_hi, "SFY_FIRST", 2028)
    drop, raw = _drop(tmp_path, SAVES)
    with pytest.raises(ValueError, match="the media listings name no SFY 2028 summary"):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)


def test_a_file_archived_today_with_other_bytes_is_refused_before_anything_moves(tmp_path):
    drop, raw = _drop(tmp_path, SAVES)
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    lines = (raw / "fetch_log.jsonl").read_text()
    _drop(tmp_path, {**SAVES, "media.json": MAIN + b" "})
    with pytest.raises(ValueError, match="media.json: media-main.json was archived today with other bytes; import it tomorrow"):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert (raw / "fetch_log.jsonl").read_text() == lines


def test_the_import_names_what_the_listings_hold_that_is_not_yet_archived(tmp_path):
    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert fetch_hi.unarchived_message(raw).startswith("hi: 47 of the 48 summaries the newest media listings name from SFY 2020 are not yet "
                                                       "archived in their listed form: ")
    # The SFY 2027 file replaced in place after it was imported is named again; its name, shared with
    # the newer upload beside it, reads as that one only while the other is archived.
    items = json.loads(BESSD)
    item = next(i for i in items if i["source_url"] == FILES + "2026/10/SFY-2027-SUMMARY-1.xls")
    item["modified_gmt"] = "2099-01-01T00:00:00"
    _drop(tmp_path, {**SAVES, "media (1).json": json.dumps(items).encode()})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12))
    msg = fetch_hi.unarchived_message(raw)
    assert "48 of the 48" in msg and "bessd-2026-10_SFY-2027-SUMMARY-1.xls (modified 2099-01-01T00:00:00 UTC" in msg
    assert fetch_hi.unarchived_message(tmp_path / "empty" / "data" / "raw") == "hi: no main media listing archived"


def test_the_command_imports_and_names_what_is_left(tmp_path, monkeypatch, capsys):
    from snap_panel import paths

    drop, raw = _drop(tmp_path, {})
    monkeypatch.setattr(paths, "RAW_DIR", raw)
    monkeypatch.setattr(paths, "IMPORT_DIR", drop.parent)
    assert cli.main(["import", "hi"]) == 1
    err = capsys.readouterr().err
    assert "nothing in data/import/hi/; from a browser, save there first the SNAP page (https://humanservices.hawaii.gov/bessd/snap/)" in err
    assert "then the summaries they list" in err and "a summary saved before the listings is filed beside their dates" in err
    _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    assert cli.main(["import", "hi"]) == 0
    assert "hi: 47 of the 48 summaries" in capsys.readouterr().out
    _drop(tmp_path, {"stray.xls": XLS_BYTES})
    assert cli.main(["import", "hi"]) == 1
    err = capsys.readouterr().err
    assert "every import needs both media listings" in err and "nothing was archived" in err and (drop / "stray.xls").exists()
    with pytest.raises(SystemExit) as e:
        cli.main(["fetch", "hi"])
    assert e.value.code == 2


def test_parse_reads_no_landing_page_as_a_summary(tmp_path, monkeypatch):
    from snap_panel.commands import hi as cmd

    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS.read_bytes()})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    monkeypatch.setattr(cmd, "RAW_DIR", raw)
    monkeypatch.setattr(cmd, "REPO_ROOT", tmp_path)
    seen = []
    monkeypatch.setattr(hi, "parse_editions", lambda eds: (seen.extend(eds), ([], {}))[1])
    monkeypatch.setattr(cmd, "report", lambda source_id, rows: 0)
    assert cli.main(["parse", "hi"]) == 0
    assert [(e.name, e.posted) for e in seen] == [("bessd-2026-10_SFY-2027-SUMMARY-1.xls", "2026-10-09T12:49:41")]


def _summary(listing: bytes, site: str, url: str) -> fetch_hi.Upload:
    return next(u for u in fetch_hi.summaries(listing, site) if u.url == url)


def test_an_upload_is_unarchived_when_its_listed_date_differs_from_the_listing_archived_beside_its_copy(tmp_path):
    from snap_panel.fetch.archive import read_log

    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    history = read_log(raw / "fetch_log.jsonl")
    url = FILES + "2026/10/SFY-2027-SUMMARY-1.xls"
    listed = _summary(BESSD, "bessd", url)
    assert listed.modified_gmt == "2026-10-09T22:49:41"  # read off the fixture listing
    assert fetch_hi.archived_modified(history, tmp_path) == {url: "2026-10-09T22:49:41"}
    assert not fetch_hi.unarchived(listed, history, tmp_path)
    # Replaced a second later, long before the import ran: named again, whatever the import's clock said.
    later = dataclasses.replace(listed, modified_gmt="2026-10-09T22:49:42")
    assert later.modified_gmt < history[-1].fetched_at and fetch_hi.unarchived(later, history, tmp_path)
    # Never imported: unarchived.
    assert fetch_hi.unarchived(_summary(BESSD, "bessd", FILES + "2026/08/SFY-2027-SUMMARY.xls"), history, tmp_path)


def test_a_fault_after_the_first_file_says_the_import_stopped_partway(tmp_path, monkeypatch, capsys):
    from snap_panel import paths
    from snap_panel.fetch import importer

    real = importer.archive_bytes
    calls = []

    def flaky(*a, **kw):
        calls.append(a[1])
        if len(calls) == 2:
            raise OSError("disk full")
        return real(*a, **kw)

    monkeypatch.setattr(importer, "archive_bytes", flaky)
    drop, raw = _drop(tmp_path, SAVES)
    with pytest.raises(importer.PartialImport, match="disk full; the import stopped after archiving 1 of 3 files"):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert len(list(drop.iterdir())) == 2
    # The command says so, without "nothing was archived", for the rest left in the folder.
    _drop(tmp_path, SAVES)
    monkeypatch.setattr(paths, "RAW_DIR", raw)
    monkeypatch.setattr(paths, "IMPORT_DIR", drop.parent)
    calls.clear()
    assert cli.main(["import", "hi"]) == 1
    err = capsys.readouterr().err
    assert "the import stopped after archiving 1 of 3 files" in err and "nothing was archived" not in err


SECOND = FILES + "2026/12/SFY-2027-SUMMARY-2.xls"  # a later upload of the same file, at a new address


def _with_second_upload() -> bytes:
    items = json.loads(BESSD)
    first = next(i for i in items if i["source_url"] == FILES + "2026/10/SFY-2027-SUMMARY-1.xls")
    return json.dumps(items + [dict(first, source_url=SECOND, modified="2026-12-10T09:00:00", modified_gmt="2026-12-10T19:00:00")]).encode()


def test_an_upload_posted_again_unchanged_at_a_new_address_needs_same_bytes(tmp_path):
    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    day2 = {**SAVES, "media (1).json": _with_second_upload(), "SFY-2027-SUMMARY-2.xls": XLS_BYTES}
    _drop(tmp_path, day2)
    with pytest.raises(ValueError, match=re.escape(
            f"SFY-2027-SUMMARY-2.xls: its bytes are the archived copy of {FILES}2026/10/SFY-2027-SUMMARY-1.xls, not of {SECOND}, so it "
            f"may have been saved from another upload's link; download it again from {SECOND} itself, and if the bytes are the same, "
            "the upload was posted again unchanged: import it with --same-bytes bessd-2026-12_SFY-2027-SUMMARY-2.xls")):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12))
    # An override that names no such save is refused too, so the note is never written by mistake.
    with pytest.raises(ValueError, match="--same-bytes main-2026-03_SFY-2026-SUMMARY.xls: no save in the drop folder"):
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12),
                           same_bytes=["bessd-2026-12_SFY-2027-SUMMARY-2.xls", "main-2026-03_SFY-2026-SUMMARY.xls"])
    assert sorted(p.name for p in drop.iterdir()) == sorted(day2)
    [*_, rec] = fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 12),
                                   same_bytes=["bessd-2026-12_SFY-2027-SUMMARY-2.xls"])
    assert (rec.url, rec.path, rec.stored) == (SECOND, "data/raw/hi/2026-12-12/bessd-2026-12_SFY-2027-SUMMARY-2.xls", True)
    assert rec.note == f"bytes equal the archived copy at {FILES}2026/10/SFY-2027-SUMMARY-1.xls"
    # Saved again later, it is its own copy and needs no override.
    _drop(tmp_path, {**day2})
    [*_, again] = fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 13))
    assert (again.url, again.stored, again.note) == (SECOND, False, None)


def test_the_command_passes_same_bytes(tmp_path, monkeypatch, capsys):
    from snap_panel import paths

    drop, raw = _drop(tmp_path, {**SAVES, "SFY-2027-SUMMARY-1.xls": XLS_BYTES})
    fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    _drop(tmp_path, {**SAVES, "media (1).json": _with_second_upload(), "SFY-2027-SUMMARY-2.xls": XLS_BYTES})
    monkeypatch.setattr(paths, "RAW_DIR", raw)
    monkeypatch.setattr(paths, "IMPORT_DIR", drop.parent)
    assert cli.main(["import", "hi"]) == 1
    assert "--same-bytes bessd-2026-12_SFY-2027-SUMMARY-2.xls" in capsys.readouterr().err
    assert cli.main(["import", "hi", "--same-bytes", "bessd-2026-12_SFY-2027-SUMMARY-2.xls"]) == 0
    from snap_panel.fetch.archive import read_log
    assert read_log(raw / "fetch_log.jsonl")[-1].note == f"bytes equal the archived copy at {FILES}2026/10/SFY-2027-SUMMARY-1.xls"



def test_two_saves_in_one_drop_with_equal_bytes_for_two_uploads_need_same_bytes(tmp_path):
    # 2026/03's file saved twice, once under 2025/11's name: the drop's own copy counts as archived.
    files = {**SAVES, "main-2025-11_SFY-2026-SUMMARY.xls": XLS_BYTES, "main-2026-03_SFY-2026-SUMMARY.xls": XLS_BYTES}
    drop, raw = _drop(tmp_path, files)
    with pytest.raises(ValueError) as e:
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert (f"main-2025-11_SFY-2026-SUMMARY.xls: its bytes are the archived copy of {UPLOADS}2026/03/SFY-2026-SUMMARY.xls, "
            f"not of {UPLOADS}2025/11/SFY-2026-SUMMARY.xls") in str(e.value)
    assert (f"main-2026-03_SFY-2026-SUMMARY.xls: its bytes are the archived copy of {UPLOADS}2025/11/SFY-2026-SUMMARY.xls, "
            f"not of {UPLOADS}2026/03/SFY-2026-SUMMARY.xls") in str(e.value)
    assert sorted(p.name for p in drop.iterdir()) == sorted(files) and not (raw / "fetch_log.jsonl").exists()
    # Naming one admits the pair: that one carries the note, the other is the plain copy.
    recs = fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY, same_bytes=["main-2025-11_SFY-2026-SUMMARY.xls"])
    assert [(r.url, r.note) for r in recs[3:]] == [
        (UPLOADS + "2025/11/SFY-2026-SUMMARY.xls", f"bytes equal the archived copy at {UPLOADS}2026/03/SFY-2026-SUMMARY.xls"),
        (UPLOADS + "2026/03/SFY-2026-SUMMARY.xls", None),
    ]


def test_naming_every_save_of_equal_bytes_is_refused_as_such(tmp_path):
    # Both saves of a pair named: neither would be the plain copy, so the import says that, not "drop the option".
    files = {**SAVES, "main-2025-11_SFY-2026-SUMMARY.xls": XLS_BYTES, "main-2026-03_SFY-2026-SUMMARY.xls": XLS_BYTES}
    drop, raw = _drop(tmp_path, files)
    names = ["main-2025-11_SFY-2026-SUMMARY.xls", "main-2026-03_SFY-2026-SUMMARY.xls"]
    with pytest.raises(ValueError) as e:
        fetch_hi.import_hi(import_dir=drop, raw_dir=raw, fetch_date=DAY, same_bytes=names)
    msg = str(e.value)
    assert "--same-bytes names every save with these bytes (main-2025-11_SFY-2026-SUMMARY.xls, main-2026-03_SFY-2026-SUMMARY.xls); name all but one" in msg
    assert "drop the option" not in msg
    assert sorted(p.name for p in drop.iterdir()) == sorted(files) and not (raw / "fetch_log.jsonl").exists()


def test_the_hawaii_branchs_september_2021_households_are_in_doubt(monkeypatch):
    # Page 32, (SEP), NUMBER OF HOUSEHOLDS: HB "362 2 7 5 0 26,046 26,422", STATE "... 105,986 108,417".
    def parsed():
        return hi.parse_editions([_edition(PDF_2022)], county_codes_path=COUNTIES, first_month="2021-07", absent_months=())[0]

    rows = parsed()
    got = {(r.source_unit_id, r.month, r.measure, r.value, r.flags) for r in rows if "doubtful_value" in r.flags}
    assert got == {("hi:15001", "2021-09", "households", 26422, ("doubtful_value",)),
                   ("hi:state", "2021-09", "households", 108417, ("state_total", "doubtful_value"))}
    monkeypatch.setitem(hi.DOUBTFUL_TOTALS, ("2021-09", "households", "HB"), 26692)
    with pytest.raises(ParseError, match="TOTAL is 26422, and DOUBTFUL_TOTALS names 26692"):
        parsed()
