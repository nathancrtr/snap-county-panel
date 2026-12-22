import datetime as dt
import hashlib
import io
import json
from pathlib import Path

import httpx
import openpyxl
import pytest

from snap_panel import cli
from snap_panel.fetch.ca import CF18_INDEX_URL, CF256_INDEX_URL, CF296_INDEX_URL, DASHBOARD_INDEX_URL, discover_cf18, discover_cf256, discover_cf296, discover_dashboard, fetch_ca, is_cf296_rolling, report_of
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.ca import parse_cf256, parse_cf256_sheet, parse_dashboard, parse_dashboard_sheets
from snap_panel.parse.common import ParseError, check_unique

FIX = Path(__file__).parent / "fixtures"
CF256 = FIX / "ca" / "CF256_2025-07_2026-07.xlsx"
DASH = FIX / "ca" / "dashboard_trimmed.xlsx"
CF256_PAGE = FIX / "ca" / "cf256_index.html"
DASH_PAGE = FIX / "ca" / "dashboard_index.html"
CF296_PAGE = FIX / "ca" / "cf296_index.html"
CF18_PAGE = FIX / "ca" / "cf18_index.html"
CF296_ROLLING_URL = "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Research-and-Data/DSSDS/Tables/CF%20296%20July%202025%20and%20Ongoing.xlsx"
COUNTIES = FIX / "census" / "national_county2020_ca.txt"

# Fixture rows (1-based, as openpyxl and Excel number them) and columns quoted below.
# CF 256 Data_Internal: row 7 Statewide July 2025, then counties in code order (row 7 + code),
# row 66 Statewide July 2026. Cell n sits in column 7 + n: Cell 1 H, 8 O, 15 V, 16 W,
# 17 X, 18 Y, 19 Z, 20 AA, 22 AC, 24 AE, 25 AF, 26 AG, 32 AM, 34 AO, 35 AP, 36 AQ, 38 AS, 39 AT, 40 AU.
CF_CELL1_COL = 7  # 0-based index of Cell 1 (column H)


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _sheet(path: Path, name: str) -> list[list]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return [list(r) for r in wb[name].iter_rows(values_only=True)]
    finally:
        wb.close()


def _one(rows, unit, measure, month=None):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure and (month is None or r.month == month)]
    assert len(hits) == 1, hits
    return hits[0]


def _mech(rows, unit, measure, start):
    hits = [r for r in rows if r.source_unit_id == unit and r.measure == measure and r.period_start == start]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def cf():
    m = _meta(CF256)
    return parse_cf256(CF256.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


@pytest.fixture
def cf_rows():
    return _sheet(CF256, "Data_Internal")


def _parse_cf(rows):
    return parse_cf256_sheet(rows, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


@pytest.fixture(scope="module")
def dash():
    m = _meta(DASH)
    return parse_dashboard(DASH.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


@pytest.fixture
def dash_rows():
    return _sheet(DASH, "Monthly"), _sheet(DASH, "Quarterly")


def _parse_dash(monthly, quarterly):
    return parse_dashboard_sheets(monthly, quarterly, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


# ---- CF 256


def test_cf256_known_cells(cf):
    # Statewide July 2025, row 7: H7 1,079,215 + V7 2,187,062 households;
    # O7 1,966,476 + W7 3,543,101 persons; AS7 $1,059,228,306.
    assert _one(cf, "ca:state", "households", "2025-07").value == 3266277
    assert _one(cf, "ca:state", "persons", "2025-07").value == 5509577
    assert _one(cf, "ca:state", "benefits_usd", "2025-07").value == 1059228306
    assert _one(cf, "ca:state", "households_pa", "2025-07").value == 1079215
    assert _one(cf, "ca:state", "persons_non_pa", "2025-07").value == 3543101
    # Federal persons AC7 1,917,079 + AE7 28,476 + AM7 3,467,496 + AO7 36,381; state-only
    # (CFAP) AF7 18,347 + AG7 2,574 + AP7 19,564 + AQ7 19,660; AT7 federal dollars.
    assert _one(cf, "ca:state", "persons_federal", "2025-07").value == 5449432
    assert _one(cf, "ca:state", "persons_state_only", "2025-07").value == 60145
    assert _one(cf, "ca:state", "benefits_usd_federal", "2025-07").value == 1048890890
    assert _one(cf, "ca:state", "benefits_usd_state", "2025-07").value == 10337416
    # Los Angeles (code 19) July 2025, row 26: H26 411,555 + V26 574,725; O26 669,080 + W26 891,188; AS26.
    la = _one(cf, "ca:19", "persons", "2025-07")
    assert la.value == 1560268 and la.county_fips == "06037" and la.source_unit_name == "Los Angeles"
    assert _one(cf, "ca:19", "households", "2025-07").value == 986280
    assert _one(cf, "ca:19", "benefits_usd", "2025-07").value == 310501701
    # Alpine (code 02), row 9: O9 49 + W9 118 persons.
    assert _one(cf, "ca:02", "persons", "2025-07").value == 167
    # Statewide July 2026, row 66: AS66 $988,796,086.
    assert _one(cf, "ca:state", "benefits_usd", "2026-07").value == 988796086


def test_cf256_units_and_months(cf):
    check_unique(cf)
    assert {r.month for r in cf} == {"2025-07", "2026-07"}
    assert len({r.source_unit_id for r in cf}) == 59
    assert len({r.county_fips for r in cf if r.county_fips}) == 58
    assert _one(cf, "ca:01", "persons", "2025-07").county_fips == "06001"  # Alameda
    assert _one(cf, "ca:58", "persons", "2025-07").county_fips == "06115"  # Yuba
    assert len(cf) == 2 * 59 * 11
    assert {r.state_fips for r in cf} == {"06"} and {r.source_id for r in cf} == {"ca"}


def test_star_is_null_and_flagged(cf):
    # Siskiyou (code 47) July 2025, row 54: AQ54 (Cell 36, Item 8c) is "*",
    # so state-only persons is null; its federal persons cells are all printed.
    r = _one(cf, "ca:47", "persons_state_only", "2025-07")
    assert r.value is None and r.flags == ("suppressed", "includes_state_funded")
    # AC54 3,014 + AE54 0 + AM54 6,106 + AO54 18.
    assert _one(cf, "ca:47", "persons_federal", "2025-07").value == 9138
    # A county hole means the statewide row cannot be checked against the sum.
    assert _one(cf, "ca:state", "persons_state_only", "2025-07").flags == ("state_total", "includes_state_funded")


def test_cfap_counts_carry_state_funded(cf):
    # Part A counts CFAP: Statewide July 2025 H7 1,079,215 PA households is X7 Item 5
    # (Y7 1,065,050 federal only + Z7 12,167 federal/state + AA7 1,998 state only).
    # Only Part B's federal persons and Part C's federal dollars (AT7) leave CFAP out.
    including = {"households", "persons", "benefits_usd", "households_pa", "households_non_pa",
                 "persons_pa", "persons_non_pa", "persons_state_only", "benefits_usd_state"}
    federal = {"persons_federal", "benefits_usd_federal"}
    assert {r.measure for r in cf} == including | federal
    for r in cf:
        assert ("includes_state_funded" in r.flags) == (r.measure in including), r
    assert _one(cf, "ca:19", "persons", "2025-07").flags == ("includes_state_funded",)
    assert _one(cf, "ca:19", "persons_federal", "2025-07").flags == ()
    assert _one(cf, "ca:state", "households", "2025-07").flags == ("state_total", "includes_state_funded")
    assert _one(cf, "ca:state", "benefits_usd_federal", "2025-07").flags == ("state_total",)
    # Amador (code 03) July 2025, row 10: AE10 (Cell 24, Item 6b1) is "*".
    r = _one(cf, "ca:03", "persons_federal", "2025-07")
    assert r.value is None and r.flags == ("suppressed",)


@pytest.mark.parametrize("blank", ["*", None, "", " "])
def test_suppressed_addend_nulls_the_sum(cf_rows, blank):
    cf_rows[7][CF_CELL1_COL + 14] = blank  # Alameda July 2025, Cell 15 (V8), non-PA households
    rows = _parse_cf(cf_rows)
    for measure in ("households", "households_non_pa"):
        r = _one(rows, "ca:01", measure, "2025-07")
        assert r.value is None and r.flags == ("suppressed", "includes_state_funded")
    assert _one(rows, "ca:01", "households_pa", "2025-07").value == 39302  # H8
    assert _one(rows, "ca:state", "households", "2025-07").flags == ("state_total", "includes_state_funded")


def test_non_integer_cell_rejected(cf_rows):
    cf_rows[7][CF_CELL1_COL] = 39302.5  # Alameda Cell 1
    with pytest.raises(ParseError, match="Data_Internal row 8 Cell 1: not a count"):
        _parse_cf(cf_rows)
    cf_rows[7][CF_CELL1_COL] = "n/a"
    with pytest.raises(ParseError, match="not a count"):
        _parse_cf(cf_rows)


def test_item_label_change_rejected(cf_rows):
    cf_rows[4][CF_CELL1_COL + 7] = "Item 2.\nPersons in Non-Public Assistance Households"  # O5, Cell 8's label
    with pytest.raises(ParseError, match="row 5, Cell 8: expected label"):
        _parse_cf(cf_rows)


def test_label_whitespace_is_not_a_change(cf_rows):
    cf_rows[4][CF_CELL1_COL] = "  Item 1.   Public Assistance\nHouseholds "
    assert _parse_cf(cf_rows)


def test_moved_header_rejected(cf_rows):
    cf_rows[5][CF_CELL1_COL], cf_rows[5][CF_CELL1_COL + 1] = "Cell 2", "Cell 1"
    with pytest.raises(ParseError, match="header changed"):
        _parse_cf(cf_rows)


def test_title_change_rejected(cf_rows):
    cf_rows[1][0] = "CalFresh Participation and Benefit Issuance Report (DFA 256)"
    with pytest.raises(ParseError, match="expected title"):
        _parse_cf(cf_rows)


def test_missing_county_rejected(cf_rows):
    del cf_rows[8]  # Alpine, July 2025
    with pytest.raises(ParseError, match=r"2025-07: expected the statewide row and 58 counties once each.*missing \['02'\]"):
        _parse_cf(cf_rows)


def test_repeated_county_rejected(cf_rows):
    cf_rows.insert(8, list(cf_rows[7]))  # Alameda twice in July 2025
    with pytest.raises(ParseError, match=r"repeated \['01'\]"):
        _parse_cf(cf_rows)


def test_county_name_must_match_code(cf_rows):
    cf_rows[7][1] = "Alpine"  # code 01 printed with the wrong name
    with pytest.raises(ParseError, match="code 01 is 'Alpine'"):
        _parse_cf(cf_rows)


def test_statewide_row_is_state_total(cf):
    state = [r for r in cf if r.source_unit_id == "ca:state"]
    assert len(state) == 2 * 11
    assert all(r.county_fips is None and r.source_unit_name == "Statewide" and r.flags[0] == "state_total" for r in state)
    assert {r.flags for r in state} == {("state_total",), ("state_total", "includes_state_funded")}
    assert not [r for r in cf if "state_total" in r.flags and r.source_unit_id != "ca:state"]


def test_statewide_row_checked_against_county_sum(cf_rows):
    cf_rows[7][CF_CELL1_COL] += 1  # Alameda Cell 1 (H8), PA households
    rows = _parse_cf(cf_rows)
    for measure in ("households", "households_pa"):
        assert _one(rows, "ca:state", measure, "2025-07").flags == ("state_total", "includes_state_funded", "component_mismatch")
    assert _one(rows, "ca:state", "persons", "2025-07").flags == ("state_total", "includes_state_funded")
    assert _one(rows, "ca:state", "households", "2026-07").flags == ("state_total", "includes_state_funded")


def test_funding_parts_must_add_to_total(cf_rows):
    cf_rows[7][CF_CELL1_COL + 21] += 1  # Alameda Cell 22 (AC8), federal-only PA persons
    rows = _parse_cf(cf_rows)
    assert _one(rows, "ca:01", "persons", "2025-07").flags == ("component_mismatch", "includes_state_funded")
    assert _one(rows, "ca:01", "benefits_usd", "2025-07").flags == ("includes_state_funded",)


# ---- CF 256's named defect and the copy guard
# A second trim of the release archived 2026-12-03, Data_External: June 2025 rows 7-65 (Statewide
# 7, county 7 + code: Los Angeles 26, Tehama 59), July 2025 rows 66-124 (Statewide 66, Tehama
# 118). The archive's rows are 774, 826, 833 and 885.
CF256_JUNE = FIX / "ca" / "CF256_2025-06_2025-07.xlsx"
CF256_MEASURE_NAMES = ("households", "persons", "benefits_usd", "households_pa", "households_non_pa", "persons_pa", "persons_non_pa",
                       "persons_federal", "persons_state_only", "benefits_usd_federal", "benefits_usd_state")


@pytest.fixture(scope="module")
def cf_june():
    m = _meta(CF256_JUNE)
    return parse_cf256(CF256_JUNE.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_june_fixture_is_the_archived_bytes_trimmed():

    m = _meta(CF256_JUNE)
    assert hashlib.sha256(CF256_JUNE.read_bytes()).hexdigest() == m["fixture_sha256"]
    assert m["from_archive"] == "data/raw/ca/2026-12-03/CF256 May 2024 and Ongoing.xlsx"


def test_tehama_june_2025_is_null_in_every_measure(cf_june):
    # Row 59 prints row 118's (July's) H 2,151, O 3,977, V 4,857, W 8,044, and AS 207,100,100,
    # AT 206,734,000 and AU 366,100, July's 2,071,001, 2,067,340 and 3,661 times 100.
    tehama = [r for r in cf_june if r.source_unit_id == "ca:52" and r.month == "2025-06"]
    assert sorted(r.measure for r in tehama) == sorted(CF256_MEASURE_NAMES)
    for r in tehama:
        state_funded = ("includes_state_funded",) if r.measure not in ("persons_federal", "benefits_usd_federal") else ()
        assert r.value is None and r.flags == ("source_defect", *state_funded, "partial_month"), r
    assert _one(cf_june, "ca:52", "households", "2025-07").value == 2151 + 4857
    assert _one(cf_june, "ca:52", "persons", "2025-07").value == 3977 + 8044
    assert _one(cf_june, "ca:52", "benefits_usd", "2025-07").value == 2071001
    assert _one(cf_june, "ca:52", "households", "2025-07").flags == ("includes_state_funded",)


def test_june_2025_statewide_is_null_and_the_month_partial(cf_june):
    # Statewide row 7 is the sum of the county rows, Tehama's copy in it: AS7 1,269,175,112.
    state = [r for r in cf_june if r.source_unit_id == "ca:state" and r.month == "2025-06"]
    assert len(state) == 11 and all(r.value is None and r.flags[:2] == ("state_total", "source_defect") and r.flags[-1] == "partial_month" for r in state)
    # Los Angeles row 26 keeps its counts (H 412,585 + V 578,025; AS 311,655,862), unmarked: only
    # the named row and Statewide carry partial_month.
    la = _one(cf_june, "ca:19", "households", "2025-06")
    assert la.value == 412585 + 578025 and la.flags == ("includes_state_funded",)
    assert _one(cf_june, "ca:19", "benefits_usd", "2025-06").value == 311655862
    assert {r.source_unit_id for r in cf_june if "partial_month" in r.flags} == {"ca:52", "ca:state"}
    assert all(r.month == "2025-06" for r in cf_june if "partial_month" in r.flags)
    # July 2025 is whole: Statewide row 66, AS66 1,059,228,306.
    assert not [r for r in cf_june if r.month == "2025-07" and ("partial_month" in r.flags or "source_defect" in r.flags)]
    assert _one(cf_june, "ca:state", "benefits_usd", "2025-07").value == 1059228306
    assert not [r for r in cf_june if "component_mismatch" in r.flags]


# Solano in April 2025, a trim of the same release: April 2025 rows 7-65 (Statewide 7, Los Angeles 26,
# Solano 55), April 2026 rows 66-124 (Statewide 66, Solano 114). The archive's rows are 656, 675,
# 704, 1364 and 1412.
CF256_APRIL = FIX / "ca" / "CF256_2025-04_2026-04.xlsx"


@pytest.fixture(scope="module")
def cf_april():
    m = _meta(CF256_APRIL)
    return parse_cf256(CF256_APRIL.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def test_april_fixture_is_the_archived_bytes_trimmed():

    m = _meta(CF256_APRIL)
    assert hashlib.sha256(CF256_APRIL.read_bytes()).hexdigest() == m["fixture_sha256"]
    assert m["from_archive"] == "data/raw/ca/2026-12-03/CF256 May 2024 and Ongoing.xlsx"


def test_solano_april_2025_is_null_and_april_2026_kept(cf_april):
    # Row 55 prints row 114's (April 2026's) cells: H 8,954, O 16,380, V 23,343, W 35,708,
    # AS 10,102,921, AT 10,054,467, AU 48,454.
    solano = [r for r in cf_april if r.source_unit_id == "ca:48" and r.month == "2025-04"]
    assert sorted(r.measure for r in solano) == sorted(CF256_MEASURE_NAMES)
    for r in solano:
        state_funded = ("includes_state_funded",) if r.measure not in ("persons_federal", "benefits_usd_federal") else ()
        assert r.value is None and r.flags == ("source_defect", *state_funded, "partial_month"), r
    assert _one(cf_april, "ca:48", "persons", "2026-04").value == 16380 + 35708
    assert _one(cf_april, "ca:48", "benefits_usd", "2026-04").value == 10102921
    assert _one(cf_april, "ca:48", "persons", "2026-04").flags == ("includes_state_funded",)


def test_april_2025_statewide_is_null_and_the_other_counties_unmarked(cf_april):
    # Statewide row 7 is the county sum with Solano's copy in it: H7 1,080,176, AS7 1,069,333,899.
    state = [r for r in cf_april if r.source_unit_id == "ca:state" and r.month == "2025-04"]
    assert len(state) == 11 and all(r.value is None and r.flags[:2] == ("state_total", "source_defect") and r.flags[-1] == "partial_month" for r in state)
    # Los Angeles row 26: H 412,991 + V 580,757 households, unmarked.
    la = _one(cf_april, "ca:19", "households", "2025-04")
    assert la.value == 412991 + 580757 and la.flags == ("includes_state_funded",)
    assert {r.source_unit_id for r in cf_april if "partial_month" in r.flags} == {"ca:48", "ca:state"}
    # April 2026 is whole: Statewide row 66, AS66 1,001,790,915.
    assert _one(cf_april, "ca:state", "benefits_usd", "2026-04").value == 1001790915
    assert not [r for r in cf_april if r.month == "2026-04" and ("partial_month" in r.flags or "source_defect" in r.flags)]


def test_solano_named_row_printing_other_values_refuses():
    rows = _sheet(CF256_APRIL, "Data_External")
    rows[54][CF_CELL1_COL + 7] = 16726  # Solano April 2025, Cell 8 (O55), as a corrected re-release might print it
    with pytest.raises(ParseError, match=r"row 55: Solano 2025-04 is named in CF256_DEFECT_ROWS .* but prints \(8954, 16726, 23343, 35708, 10102921, 10054467, 48454\)"):
        parse_cf256_sheet(rows, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, sheet="Data_External")


def test_cf256_named_row_printing_other_values_refuses():
    rows = _sheet(CF256_JUNE, "Data_External")
    rows[58][CF_CELL1_COL + 37] = 2071001  # Tehama June 2025, Cell 38 (AS59), as a corrected re-release might print it
    with pytest.raises(ParseError, match=r"row 59: Tehama 2025-06 is named in CF256_DEFECT_ROWS .* but prints \(2151, 3977, 4857, 8044, 2071001, 206734000, 366100\)"):
        parse_cf256_sheet(rows, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, sheet="Data_External")


def test_tulare_november_2025_is_null_and_the_state_with_it():
    path = FIX / "ca" / "CF256_2025-10_2025-11.xlsx"
    m = _meta(path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == m["fixture_sha256"]
    rows = parse_cf256(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    # Tulare rows 61 (October) and 120 (November): O 46,286, W 81,023, AS 24,625,397 in both. Statewide row 66 holds the copy.
    null = [r for r in rows if r.value is None and "source_defect" in r.flags]
    assert {(r.source_unit_id, r.month) for r in null} == {("ca:54", "2025-11"), ("ca:state", "2025-11")} and len(null) == 22
    assert all(r.flags[-1] == "partial_month" for r in null)
    assert {(r.source_unit_id, r.month) for r in rows if "partial_month" in r.flags} == {("ca:54", "2025-11"), ("ca:state", "2025-11")}
    assert _one(rows, "ca:54", "persons", "2025-10").value == 46286 + 81023
    # Statewide October, row 7: O 1,961,904, W 3,434,291.
    assert _one(rows, "ca:state", "persons", "2025-10").value == 1961904 + 3434291


CF256_DOLLARS = FIX / "ca" / "CF256_2024-07_2024-10.xlsx"


def test_a_zero_too_many_nulls_the_dollars_only():
    m = _meta(CF256_DOLLARS)
    assert hashlib.sha256(CF256_DOLLARS.read_bytes()).hexdigest() == m["fixture_sha256"]
    rows = parse_cf256(CF256_DOLLARS.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    # Tulare July 2024, row 61: AS61 26,067,433 = AT61 24,629,423 + AU61 1,438,010. Marin October
    # 2024, row 87: AS87 4,121,437 = AT87 3,176,937 + AU87 944,500.
    null = [r for r in rows if "source_defect" in r.flags]
    assert {(r.source_unit_id, r.month, r.measure) for r in null} == {
        (u, m, k) for c, m in (("ca:54", "2024-07"), ("ca:21", "2024-10"))
        for u in (c, "ca:state") for k in ("benefits_usd", "benefits_usd_state")}
    assert all(r.value is None and r.flags[-1] == "partial_month" for r in null)
    assert [r for r in rows if "partial_month" in r.flags] == null
    # The rest of the rows is kept: persons O61 46,839 + W61 85,404, federal dollars AT61 and, statewide, AT66.
    assert _one(rows, "ca:54", "persons", "2024-07").value == 46839 + 85404
    assert _one(rows, "ca:54", "benefits_usd_federal", "2024-07").value == 24629423
    assert _one(rows, "ca:state", "benefits_usd_federal", "2024-10").value == 1069107680
    # Each county's other month in the fixture is whole: AU28 87,079 and AU120 135,986.
    assert _one(rows, "ca:21", "benefits_usd_state", "2024-07").value == 87079
    assert _one(rows, "ca:54", "benefits_usd_state", "2024-10").value == 135986


def test_plumas_august_2024_federal_dollars_are_null_and_the_rest_kept():
    path = FIX / "ca" / "CF256_2024-08.xlsx"
    m = _meta(path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == m["fixture_sha256"]
    rows = parse_cf256(path.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    # Plumas, row 39: AS39 44,659 = AT39 43,067 + AU39 1,592. Persons O39 611 + W39 1,587.
    null = [r for r in rows if "source_defect" in r.flags]
    assert {(r.source_unit_id, r.measure) for r in null} == {(u, k) for u in ("ca:32", "ca:state") for k in ("benefits_usd", "benefits_usd_federal")}
    assert all(r.value is None and r.flags[-1] == "partial_month" for r in null)
    assert [r for r in rows if "partial_month" in r.flags] == null
    assert _one(rows, "ca:32", "benefits_usd_state", "2024-08").value == 1592
    assert _one(rows, "ca:32", "persons", "2024-08").value == 611 + 1587
    # Statewide, row 7: AU7 11,240,698; O7 1,960,424 + W7 3,568,791.
    assert _one(rows, "ca:state", "benefits_usd_state", "2024-08").value == 11240698
    assert _one(rows, "ca:state", "persons", "2024-08").value == 1960424 + 3568791


def test_named_dollars_printing_other_values_refuse():
    rows = _sheet(CF256_DOLLARS, "Data_External")
    rows[86][CF_CELL1_COL + 39] = 94450  # Marin October 2024, Cell 40 (AU87), as a corrected re-release might print it
    with pytest.raises(ParseError, match=r"row 87: Marin 2024-10 is named in CF256_DEFECT_DOLLARS .* but prints \(4121437, 3176937, 94450\)"):
        parse_cf256_sheet(rows, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, sheet="Data_External")


def test_solano_april_2025_must_be_april_2026s_row():
    # Cell 2 of Solano's April 2025 row (I55, 5,163, as April 2026's I114), outside the cells
    # CF256_DEFECT_ROWS reads. Printed as 5,164, the row is no longer April 2026's, and the parse refuses.
    rows = _sheet(CF256_APRIL, "Data_External")
    assert rows[54][CF_CELL1_COL + 1] == 5163
    rows[54][CF_CELL1_COL + 1] = 5164
    with pytest.raises(ParseError, match=r"Solano 2025-04 is named in CF256_COPIES as 2026-04's row with Cells \[\] times 1, but Cells \[2\] differ"):
        parse_cf256_sheet(rows, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, sheet="Data_External")


def test_tehama_june_2025_must_be_july_with_its_issuances_times_100():
    # Tehama's July 2025 Cell 38 (AS row of July) and June's (AS59, 207,100,100): June is July's
    # 2,071,001 times 100. A July printing 2,071,002 leaves June no longer its copy.
    rows = _sheet(CF256_JUNE, "Data_External")
    july = next(i for i, r in enumerate(rows) if r[1] == "Tehama" and str(r[0])[:7] == "2025-07")
    assert rows[july][CF_CELL1_COL + 37] == 2071001 and rows[58][CF_CELL1_COL + 37] == 207100100
    rows[july][CF_CELL1_COL + 37] = 2071002
    with pytest.raises(ParseError, match=r"Tehama 2025-06 is named in CF256_COPIES as 2025-07's row with Cells \[38, 39, 40\] times 100, but Cells \[38\] differ"):
        parse_cf256_sheet(rows, vintage="x", raw_sha256="x", county_codes_path=COUNTIES, sheet="Data_External")


def test_the_pages_name_each_copy_as_the_parser_does():
    # docs/site/state-notes.yaml `copied_rows` prints what each copy repeats; it must be what
    # CF256_COPIES names, which the parse checks against the workbook (the two tests above).
    import yaml
    from snap_panel.parse.ca import CF256_COPIES, CF256_DEFECT_ROWS
    said = yaml.safe_load((Path(__file__).parents[1] / "docs" / "site" / "state-notes.yaml").read_text())["ca"]["copied_rows"]
    pages = {(unit.removeprefix("ca:"), m): (v["copies"], v.get("issuances_times") or 1) for unit, ms in said.items() for m, v in ms.items()}
    parser = {k: (copies, times) for k, (copies, _, times) in CF256_COPIES.items()}
    assert pages == parser
    assert set(CF256_COPIES) == set(CF256_DEFECT_ROWS)
    assert all(bool(cells) == (times != 1) for _, cells, times in CF256_COPIES.values())


def test_cf256_county_row_copying_another_county_refuses(cf_rows):
    cf_rows[8][CF_CELL1_COL:] = cf_rows[7][CF_CELL1_COL:]  # Alpine July 2025 (row 9) printing Alameda's (row 8)
    with pytest.raises(ParseError, match=r"Data_Internal: county rows equal to another county's in every cell; name the copy once read:\n  Alameda \(01\) 2025-07 = Alpine \(02\) 2025-07 \(\d+ cells"):
        _parse_cf(cf_rows)


# ---- Dashboard
# Monthly sheet rows: 2024-07 rows 3-61, 2025-06 rows 62-120, 2025-07 rows 121-179,
# 2025-11 rows 180-238, 2026-07 rows 239-297, 2026-08 rows 298-356; Statewide first.
# Columns: AN Applications Received, AJ Applications_Denied, AH Procedural_Denials,
# AF Timeliness 30 day Percentage, AG Timeliness Expedited Services Percentage Monthly.
# Quarterly sheet rows: 2020 Q3 rows 3-61, 2020 Q4 rows 62-120.


def test_dashboard_counts_are_state_rows(dash):
    counts, _ = dash
    check_unique(counts)
    # AN121 177,783, AJ121 73,700, AH121 52,570: Statewide July 2025.
    assert _one(counts, "ca:state", "applications", "2025-07").value == 177783
    assert _one(counts, "ca:state", "denials", "2025-07").value == 73700
    assert _one(counts, "ca:state", "denials_procedural", "2025-07").value == 52570
    assert _one(counts, "ca:state", "applications", "2025-07").flags == ("state_total",)
    # Los Angeles July 2025, row 140: AN 47,248, AJ 17,451, AH 11,922.
    assert _one(counts, "ca:19", "applications", "2025-07").value == 47248
    assert _one(counts, "ca:19", "denials", "2025-07").value == 17451
    assert _one(counts, "ca:19", "denials_procedural", "2025-07").value == 11922
    # Siskiyou June 2025, row 109: AN 235.
    assert _one(counts, "ca:47", "applications", "2025-06").value == 235
    # Alameda July 2024, row 4: AN4 blank.
    r = _one(counts, "ca:01", "applications", "2024-07")
    assert r.value is None and r.flags == ("suppressed",)
    assert {r.measure for r in counts} == {"applications", "denials", "denials_procedural"}


def test_unpublished_trailing_month_dropped(dash):
    counts, mech = dash
    # 2026-08 (rows 298-356) carries unemployment only.
    assert {r.month for r in counts} == {"2024-07", "2025-06", "2025-07", "2025-11", "2026-07"}
    assert max(r.period_end for r in mech if r.period_type == "month") == dt.date(2026, 7, 31)


def test_timeliness_is_monthly_percent(dash):
    _, mech = dash
    # Alameda July 2025, row 122: AF122 0.9856620747821198.
    r = _mech(mech, "ca:01", "apps_timely_30d_pct", dt.date(2025, 7, 1))
    assert r.value == pytest.approx(98.56620747821198)
    assert (r.period_type, r.period_end, r.unit, r.flags) == ("month", dt.date(2025, 7, 31), "percent", ())
    # Statewide July 2025, row 121: AG121 0.9596874266358117.
    s = _mech(mech, "ca:state", "apps_timely_expedited_pct", dt.date(2025, 7, 1))
    assert s.value == pytest.approx(95.96874266358117) and s.flags == ("state_total",) and s.county_fips is None
    # Alpine July 2025, row 123: AF123 is the integer 1, i.e. 100%.
    assert _mech(mech, "ca:02", "apps_timely_30d_pct", dt.date(2025, 7, 1)).value == 100.0


def test_excel_error_cells_are_null(dash):
    _, mech = dash
    # Alpine November 2025, row 182: AG182 "#DIV/0!".
    r = _mech(mech, "ca:02", "apps_timely_expedited_pct", dt.date(2025, 11, 1))
    assert r.value is None and r.flags == ("source_error",) and r.period_end == dt.date(2025, 11, 30)
    # Siskiyou June 2025, row 109: AF109 "#VALUE!" though applications are printed.
    r = _mech(mech, "ca:47", "apps_timely_30d_pct", dt.date(2025, 6, 1))
    assert r.value is None and r.flags == ("source_error",) and r.period_end == dt.date(2025, 6, 30)
    # Alameda July 2024, row 4: AF4 blank.
    assert _mech(mech, "ca:01", "apps_timely_30d_pct", dt.date(2024, 7, 1)).flags == ("suppressed",)


def test_empty_string_and_na_cells(dash_rows):
    monthly, quarterly = dash_rows
    monthly[121][39] = ""  # AN122, Alameda July 2025 applications
    monthly[121][31] = "n/a"  # AF122
    counts, mech = _parse_dash(monthly, quarterly)
    assert _one(counts, "ca:01", "applications", "2025-07").flags == ("suppressed",)
    assert _mech(mech, "ca:01", "apps_timely_30d_pct", dt.date(2025, 7, 1)).flags == ("not_reported",)


def test_churn_is_quarterly(dash):
    _, mech = dash
    # Alameda 2020 Q3, Quarterly row 4: H4 0.089, L4 8 days.
    r = _mech(mech, "ca:01", "churn_30d_pct_reapplications", dt.date(2020, 7, 1))
    assert r.value == pytest.approx(8.9) and r.unit == "percent"
    assert (r.period_type, r.period_start, r.period_end) == ("quarter", dt.date(2020, 7, 1), dt.date(2020, 9, 30))
    d = _mech(mech, "ca:01", "avg_days_to_approve", dt.date(2020, 7, 1))
    assert d.value == 8.0 and d.unit == "days"
    # Statewide 2020 Q4, row 62: I62 0.2579, K62 0.1699.
    s = _mech(mech, "ca:state", "churn_90d_pct_reapplications", dt.date(2020, 10, 1))
    assert s.value == pytest.approx(25.79) and s.period_end == dt.date(2020, 12, 31) and s.flags == ("state_total",)
    assert _mech(mech, "ca:state", "churn_90d_pct_recertifications", dt.date(2020, 10, 1)).value == pytest.approx(16.99)
    quarters = {(r.period_start, r.period_end) for r in mech if r.period_type == "quarter"}
    assert quarters == {(dt.date(2020, 7, 1), dt.date(2020, 9, 30)), (dt.date(2020, 10, 1), dt.date(2020, 12, 31))}


def test_unknown_quarter_rejected(dash_rows):
    monthly, quarterly = dash_rows
    quarterly[3][6] = "Q5"
    with pytest.raises(ParseError, match="Quarterly row 4: not a calendar year and quarter"):
        _parse_dash(monthly, quarterly)


def test_rate_printed_as_percent_rejected(dash_rows):
    monthly, quarterly = dash_rows
    monthly[121][31] = 98.57  # AF122 printed as a percentage rather than a fraction
    with pytest.raises(ParseError, match="Monthly row 122 Timeliness 30 day Percentage: not a fraction"):
        _parse_dash(monthly, quarterly)


def test_dashboard_header_change_rejected(dash_rows):
    monthly, quarterly = dash_rows
    monthly[1][33] = "Procedural Denials"  # AH2
    with pytest.raises(ParseError, match="Procedural_Denials"):
        _parse_dash(monthly, quarterly)
    monthly, quarterly = _sheet(DASH, "Monthly"), _sheet(DASH, "Quarterly")
    quarterly[1][7], quarterly[1][8] = quarterly[1][8], quarterly[1][7]
    with pytest.raises(ParseError, match="measure columns changed"):
        _parse_dash(monthly, quarterly)


def test_dashboard_missing_county_rejected(dash_rows):
    monthly, quarterly = dash_rows
    del monthly[121]  # Alameda July 2025
    with pytest.raises(ParseError, match=r"Monthly 2025-07: expected the statewide row and 58 counties.*missing \['01'\]"):
        _parse_dash(monthly, quarterly)
    monthly, quarterly = _sheet(DASH, "Monthly"), _sheet(DASH, "Quarterly")
    del quarterly[62]  # Alameda 2020 Q4, row 63
    with pytest.raises(ParseError, match=r"Quarterly 2020-Q4: expected"):
        _parse_dash(monthly, quarterly)


def test_dashboard_fips_must_match_name(dash_rows):
    monthly, quarterly = dash_rows
    monthly[121][1] = "US-06003"  # Alameda printed with Alpine's FIPS
    with pytest.raises(ParseError, match="code 02 is 'Alameda'"):
        _parse_dash(monthly, quarterly)


def test_dashboard_county_row_copying_another_county_refuses(dash_rows):
    monthly, quarterly = dash_rows
    monthly[122][7:] = monthly[121][7:]  # Alpine July 2025 (row 123) printing Alameda's (row 122), every column after the keys
    with pytest.raises(ParseError, match=r"Monthly: county rows equal to another county's in every cell; name the copy once read:\n  Alameda \(01\) 2025-07 = Alpine \(02\) 2025-07"):
        _parse_dash(monthly, quarterly)


def test_empty_month_before_a_filled_one_rejected(dash_rows):
    monthly, quarterly = dash_rows
    for row in monthly[120:179]:  # every unit, July 2025
        for col in (31, 32, 33, 35, 39):  # AF AG AH AJ AN
            row[col] = None
    with pytest.raises(ParseError, match=r"no value in any column read for \['2025-07'\]"):
        _parse_dash(monthly, quarterly)


# ---- Fetch and CLI


def test_discover_from_archived_pages():
    assert discover_cf256(CF256_PAGE.read_text(encoding="utf-8")) == _meta(CF256)["url"]
    assert discover_dashboard(DASH_PAGE.read_text(encoding="utf-8")) == _meta(DASH)["url"]
    cf296 = discover_cf296(CF296_PAGE.read_text(encoding="utf-8"))
    assert cf296[0] == CF296_ROLLING_URL  # the page lists the rolling file first, then the fiscal years
    assert sorted(u.rsplit("/", 1)[1] for u in cf296[1:]) == [f"CF296FY{y}-{y + 1}.xlsx" for y in range(16, 25)]
    cf18 = discover_cf18(CF18_PAGE.read_text(encoding="utf-8"))
    assert sorted(u.rsplit("/", 1)[1] for u in cf18) == [f"CF18FY{y}-{y + 1}.xlsx" for y in range(20, 26)]


def test_report_of_sorts_the_archive():
    assert report_of("CF256 May 2024 and Ongoing.xlsx") == "cf256"
    assert report_of("CF 296 July 2025 and Ongoing.xlsx") == "cf296" and report_of("CF296FY24-25.xlsx") == "cf296"
    assert report_of("CF18FY25-26.xlsx") == "cf18"
    assert report_of("Master data PUBLIC ACCESSIBLE.xlsx") == "dashboard"
    assert is_cf296_rolling("CF 296 July 2025 and Ongoing.xlsx") and not is_cf296_rolling("CF296FY24-25.xlsx")
    with pytest.raises(ValueError, match="not a California workbook"):
        report_of("DFA256FY23-24.xlsx")


def test_discover_cf296_needs_the_rolling_file():
    page = CF296_PAGE.read_text(encoding="utf-8")
    with pytest.raises(RuntimeError, match="one rolling"):
        discover_cf296(page.replace("CF 296 July 2025 and Ongoing.xlsx", "CF296FY25-26.xlsx"))
    with pytest.raises(RuntimeError, match="links no CF18"):
        discover_cf18(page)


def test_discover_refuses_ambiguous_page():
    page = CF256_PAGE.read_text(encoding="utf-8")
    with pytest.raises(RuntimeError, match="one CF256 workbook"):
        discover_cf256(page.replace("DFA256FY23-24.xlsx", "CF256 FY23-24.xlsx"))
    with pytest.raises(RuntimeError, match="one CF256 workbook"):
        discover_cf256(page.replace("CF256 May 2024 and Ongoing.xlsx", "Ongoing.xlsx"))


def _client(workbook: bytes) -> httpx.Client:
    pages = {CF256_INDEX_URL: CF256_PAGE.read_bytes(), DASHBOARD_INDEX_URL: DASH_PAGE.read_bytes(), CF296_INDEX_URL: CF296_PAGE.read_bytes(), CF18_INDEX_URL: CF18_PAGE.read_bytes()}

    def handler(req):
        url = str(req.url)
        return httpx.Response(200, content=pages.get(url, workbook + url.encode()))

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def test_fetch_archives_pages_and_workbooks(tmp_path):
    raw = tmp_path / "data" / "raw"
    recs = fetch_ca(raw_dir=raw, fetch_date=dt.date(2026, 10, 4), client=_client(b"PK\x03\x04 fake"))
    names = [Path(r.path).name for r in recs]
    assert names[:4] == ["cf256_index.html", "CF256 May 2024 and Ongoing.xlsx", "dashboard_index.html", "Master data PUBLIC ACCESSIBLE.xlsx"]
    assert names[4] == "cf296_index.html" and names[5] == "CF 296 July 2025 and Ongoing.xlsx"
    assert sorted(names[6:15]) == [f"CF296FY{y}-{y + 1}.xlsx" for y in range(16, 25)]
    assert names[15] == "cf18_index.html" and sorted(names[16:]) == [f"CF18FY{y}-{y + 1}.xlsx" for y in range(20, 26)]
    assert recs[1].url == _meta(CF256)["url"] and recs[3].url == _meta(DASH)["url"] and recs[5].url == CF296_ROLLING_URL
    assert len(list((raw / "ca" / "2026-10-04").iterdir())) == 22


def test_fetch_refuses_a_page_served_as_workbook(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="xlsx"):
        fetch_ca(raw_dir=raw, fetch_date=dt.date(2026, 10, 4), client=_client(b"<html>Access denied</html>"))
    assert not list((raw / "ca" / "2026-10-04").glob("*.xlsx"))


@pytest.mark.parametrize("cmd", ["fetch", "parse"])
def test_cli_has_ca(cmd):
    with pytest.raises(SystemExit) as e:
        cli.main([cmd, "ca", "--help"])
    assert e.value.code == 0
    assert cli.state_sources()["ca"] == "06"


# ---- CF 256 from the release of 2026-11-04: the data sheet is named Data_External

CF256_RENAMED = FIX / "ca" / "CF256_2025-07_2026-09.xlsx"


def _workbook(sheets: dict[str, list[list]]) -> bytes:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def test_cf256_read_under_the_sheets_new_name():
    # Statewide September 2026: H 1,050,510 + V 2,019,462 households; O 1,886,999 + W 3,196,393
    # persons; AS $973,098,311. Los Angeles: H 394,456 + V 518,958; O 629,925 + W 791,346.
    # Alpine: O 46 + W 108 persons. Read from the archived workbook's Data_External sheet by eye.
    m = _meta(CF256_RENAMED)
    rows = parse_cf256(CF256_RENAMED.read_bytes(), vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)
    assert _one(rows, "ca:state", "households", "2026-09").value == 3069972
    assert _one(rows, "ca:state", "persons", "2026-09").value == 5083392
    assert _one(rows, "ca:state", "benefits_usd", "2026-09").value == 973098311
    assert _one(rows, "ca:19", "households", "2026-09").value == 913414
    assert _one(rows, "ca:19", "persons", "2026-09").value == 1421271
    assert _one(rows, "ca:02", "persons", "2026-09").value == 154
    # July 2025 is the same row the earlier release printed under Data_Internal.
    assert _one(rows, "ca:state", "persons", "2025-07").value == 5509577


def test_cf256_refusal_names_the_sheet_the_workbook_has():
    rows = _sheet(CF256_RENAMED, "Data_External")
    rows[7][CF_CELL1_COL] = "n/a"
    with pytest.raises(ParseError, match="Data_External row 8 Cell 1"):
        parse_cf256(_workbook({"Data_External": rows}), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_cf256_with_both_sheet_names_or_neither_refused():
    rows = _sheet(CF256_RENAMED, "Data_External")
    with pytest.raises(ParseError, match="has 2 of the sheets"):
        parse_cf256(_workbook({"Data_Internal": rows, "Data_External": rows}), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="has 0 of the sheets"):
        parse_cf256(_workbook({"Data": rows}), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_a_renamed_rolling_workbook_replaces_its_earlier_name():
    # CDSS renamed "CF 296 July 2025 and Ongoing.xlsx" to "CF296 July 2025 and Ongoing.xlsx"
    # by 2026-12-03. Both hold July 2025 on; reading both repeats every row.
    from types import SimpleNamespace

    from snap_panel.commands.ca import latest_workbooks

    def rec(date, name):
        return SimpleNamespace(path=f"data/raw/ca/{date}/{name}", fetch_date=date)

    log = [
        rec("2026-10-16", "CF 296 July 2025 and Ongoing.xlsx"),
        rec("2026-10-16", "CF296FY24-25.xlsx"),
        rec("2026-10-04", "CF256 May 2024 and Ongoing.xlsx"),
        rec("2026-12-03", "CF296 July 2025 and Ongoing.xlsx"),
        rec("2026-12-03", "CF256 May 2024 and Ongoing.xlsx"),
    ]
    latest = latest_workbooks(log)
    assert sorted(latest["cf296"]) == ["CF296 July 2025 and Ongoing.xlsx", "CF296FY24-25.xlsx"]
    assert latest["cf296"]["CF296 July 2025 and Ongoing.xlsx"].fetch_date == "2026-12-03"
    assert latest["cf296"]["CF296FY24-25.xlsx"].fetch_date == "2026-10-16"
    assert latest["cf256"]["CF256 May 2024 and Ongoing.xlsx"].fetch_date == "2026-12-03"


@pytest.mark.parametrize("name, known", [
    ("CF18FY20-21.xlsx", True),
    ("CF18 FY20-21.xlsx", True),  # respaced, as CDSS did to the rolling CF 296, the other way round
    ("cf296fy16-17.XLSX", True),
    ("CF18FY24-25.xlsx", False),
    ("CF296 July 2025 and Ongoing.xlsx", False),
])
def test_a_documented_refusal_is_known_under_any_spacing_of_its_name(name, known):
    from snap_panel.commands.ca import known_unparsed

    assert known_unparsed(name) is known
