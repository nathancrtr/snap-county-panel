import datetime as dt
import hashlib
import io
import json
from pathlib import Path

import httpx
import openpyxl
import pytest

from snap_panel.fetch.archive import USER_AGENT
from snap_panel.fetch.co import EXPORT_URL, INDEX_URL, check_xlsx, discover_workbooks, fetch_co
from snap_panel.parse.co import parse_applications, parse_archived, parse_caseload
from snap_panel.parse.common import ParseError, check_unique

FIX = Path(__file__).parent / "fixtures"
CASE_2025 = FIX / "co" / "2025_caseload.xlsx"
CASE_2026 = FIX / "co" / "2026_caseload.xlsx"
# Sheets 1026 and 1126 of the 2026 workbook archived 2026-12-22, with Denver's two wrong cells.
DENVER = FIX / "co" / "2026_caseload_2026-10_2026-11.xlsx"
APPS_2025 = FIX / "co" / "2025_applications.xlsx"
APPS_2026 = FIX / "co" / "2026_applications.xlsx"
INDEX = FIX / "co" / "index.html"
COUNTIES = FIX / "census" / "national_county2020_co.txt"


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _parse(path: Path):
    m = _meta(path)
    return parse_archived(path, vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def _edited(path: Path, edits: dict[tuple[str, str], object]) -> bytes:
    """The workbook with {(sheet, cell): value} applied, as xlsx bytes."""
    wb = openpyxl.load_workbook(path)
    for (sheet, cell), value in edits.items():
        wb[sheet][cell] = value
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _caseload(data: bytes, year: int = 2025):
    return parse_caseload(data, year=year, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _applications(data: bytes, year: int = 2025):
    return parse_applications(data, year=year, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def case25():
    return _parse(CASE_2025)


@pytest.fixture(scope="module")
def apps25():
    return _parse(APPS_2025)


def test_july_2025_statewide_total(case25):
    # Read with openpyxl from 2025_caseload.xlsx, sheet 0725, row 66 (STATEWIDE TOTAL):
    # B66 121690819.47, C66 329943.0, D66 606152.0, E66 304371.0, F66 560109.0, G66 25572.0, H66 46043.0.
    state = {r.measure: r for r in case25 if r.source_unit_id == "co:state" and r.month == "2025-07"}
    assert state["households"].value == 329943
    assert state["persons"].value == 606152
    assert state["benefits_usd"].value == 121690819  # $121,690,819.47 to whole dollars
    assert state["households_non_pa"].value == 304371
    assert state["persons_non_pa"].value == 560109
    assert state["households_pa"].value == 25572
    assert state["persons_pa"].value == 46043
    assert all(r.flags == ("state_total",) and r.county_fips is None for r in state.values())


def test_july_2025_county_cells(case25):
    # Sheet 0725, row 2 ADAMS: B2 13512218.72, C2 33623.0, D2 67692.0, G2 2330.0, H2 4728.0.
    assert _one(case25, "co:08001", "2025-07", "benefits_usd").value == 13512219  # .72 rounds up
    assert _one(case25, "co:08001", "2025-07", "households").value == 33623
    assert _one(case25, "co:08001", "2025-07", "persons").value == 67692
    assert _one(case25, "co:08001", "2025-07", "households_pa").value == 2330
    assert _one(case25, "co:08001", "2025-07", "persons_pa").value == 4728
    # Row 18 DENVER: B18 21276903.52, C18 57515.0, D18 98503.0.
    denver = _one(case25, "co:08031", "2025-07", "persons")
    assert denver.value == 98503 and denver.source_unit_name == "DENVER" and denver.county_fips == "08031"
    assert _one(case25, "co:08031", "2025-07", "benefits_usd").value == 21276904


def test_2026_cells_and_empty_future_sheets():
    rows = _parse(CASE_2026)
    # From the source note, sheet 0126 row 2: ADAMS, 12883337.38, 31947.0, 64552.0, 29725.0, 60036.0, 2222.0, 4516.0.
    expected = {"benefits_usd": 12883337, "households": 31947, "persons": 64552, "households_non_pa": 29725,
                "persons_non_pa": 60036, "households_pa": 2222, "persons_pa": 4516}
    for measure, value in expected.items():
        assert _one(rows, "co:08001", "2026-01", measure).value == value
    # Sheet 0826 C66 317054.0, D66 574156.0; sheets 0926 to 1226 have names and no values.
    assert _one(rows, "co:state", "2026-08", "households").value == 317054
    assert _one(rows, "co:state", "2026-08", "persons").value == 574156
    assert sorted({r.month for r in rows}) == [f"2026-{m:02d}" for m in range(1, 9)]
    # Sheet 0226 prints "ISSUANCE AMOUNT", "NON-PUBLIC \nASSISTANCE CASES" ...; it parses like the others.
    assert len([r for r in rows if r.month == "2026-02"]) == 65 * 7


def test_units_and_shape(case25):
    check_unique(case25)
    assert {r.state_fips for r in case25} == {"08"}
    assert len({r.month for r in case25}) == 12
    assert len({r.source_unit_id for r in case25}) == 65
    assert len({r.county_fips for r in case25 if r.county_fips}) == 64
    assert _one(case25, "co:08014", "2025-07", "persons").source_unit_name == "BROOMFIELD"
    assert len(case25) == 12 * 65 * 7


def test_whole_dollar_statewide_issuance_accepted(case25):
    # Sheet 0625 B66 is 123043091.0; the counties sum to 123,043,091.09.
    assert _one(case25, "co:state", "2025-06", "benefits_usd").value == 123043091


def test_dash_in_pa_columns_is_null_not_zero(case25):
    # Sheet 0125 row 29 HINSDALE: C29 16.0, D29 27.0, E29 16.0, F29 27.0, G29 '-', H29 '-'.
    for measure in ("households_pa", "persons_pa"):
        r = _one(case25, "co:08053", "2025-01", measure)
        assert r.value is None and r.flags == ("not_reported",)
    hh = _one(case25, "co:08053", "2025-01", "households")
    assert hh.value == 16 and hh.flags == ()


def test_dash_outside_pa_columns_rejected():
    with pytest.raises(ParseError, match="outside the public assistance"):
        _caseload(_edited(CASE_2025, {("0125", "E29"): "-"}))


def test_applications_suppression(apps25):
    # 2025_applications.xlsx sheet 0725: B2 ADAMS 2908.0, B18 DENVER 4624.0, B29 HINSDALE empty,
    # B65 YUMA 38.0; 19 of the 64 county cells are empty.
    assert _one(apps25, "co:08001", "2025-07", "applications").value == 2908
    assert _one(apps25, "co:08031", "2025-07", "applications").value == 4624
    assert _one(apps25, "co:08125", "2025-07", "applications").value == 38
    hinsdale = _one(apps25, "co:08053", "2025-07", "applications")
    assert hinsdale.value is None and hinsdale.flags == ("suppressed",)
    july = [r for r in apps25 if r.month == "2025-07"]
    assert len(july) == 64 and sum(r.value is None for r in july) == 19
    assert all(r.flags == ("suppressed",) for r in july if r.value is None)
    assert not [r for r in apps25 if r.value is None and "suppressed" not in r.flags]
    assert not [r for r in apps25 if r.county_fips is None]  # no total row


def test_applications_printed_zero_is_kept(apps25):
    # Sheet 1225 B29 HINSDALE is 0.0, printed despite the <30 suppression rule.
    r = _one(apps25, "co:08053", "2025-12", "applications")
    assert r.value == 0 and r.flags == ()


def test_applications_lag_a_month():
    # 2026_applications.xlsx: sheet 0726 B2 ADAMS 3040.0; sheet 0826 has names and no values.
    rows = _parse(APPS_2026)
    assert _one(rows, "co:08001", "2026-07", "applications").value == 3040
    assert sorted({r.month for r in rows}) == [f"2026-{m:02d}" for m in range(1, 8)]


def test_header_change_rejected():
    with pytest.raises(ParseError, match="sheet 0725: header changed"):
        _caseload(_edited(CASE_2025, {("0725", "C1"): "Household Count"}))
    with pytest.raises(ParseError, match="header changed"):
        _applications(_edited(APPS_2025, {("0725", "B1"): "Applications"}))


def test_partly_empty_sheet_rejected():
    with pytest.raises(ParseError, match=r"sheet 0725 D18 DENVER persons: empty cell"):
        _caseload(_edited(CASE_2025, {("0725", "D18"): None}))


def test_non_integer_count_rejected():
    with pytest.raises(ParseError, match=r"C2 ADAMS households: non-integer count 33623.5"):
        _caseload(_edited(CASE_2025, {("0725", "C2"): 33623.5}))
    with pytest.raises(ParseError, match="non-integer count"):
        _applications(_edited(APPS_2025, {("0725", "B2"): 2908.5}))


def test_fractional_cents_rejected():
    with pytest.raises(ParseError, match="dollars and cents"):
        _caseload(_edited(CASE_2025, {("0725", "B2"): 13512218.725}))


def test_statewide_must_equal_county_sums():
    # Counties and total edited together: the sums still agree.
    _caseload(_edited(CASE_2025, {("0725", "D2"): 67693, ("0725", "D66"): 606153}))
    with pytest.raises(ParseError, match="STATEWIDE TOTAL persons 606153 differs from the county sum 606152"):
        _caseload(_edited(CASE_2025, {("0725", "D66"): 606153}))
    # Issuance: a dollar off fails, cents within the same whole dollar pass.
    _caseload(_edited(CASE_2025, {("0725", "B66"): 121690819.01}))
    with pytest.raises(ParseError, match="benefits_usd"):
        _caseload(_edited(CASE_2025, {("0725", "B66"): 121690820.47}))


def test_component_mismatch_flagged():
    # PA cases +1 in ADAMS and the total, so the statewide check passes but PA + non-PA != cases.
    rows = _caseload(_edited(CASE_2025, {("0725", "G2"): 2331, ("0725", "G66"): 25573}))
    assert "component_mismatch" in _one(rows, "co:08001", "2025-07", "households").flags
    assert "component_mismatch" in _one(rows, "co:state", "2025-07", "households").flags
    assert "component_mismatch" not in _one(rows, "co:08001", "2025-07", "persons").flags
    assert not [r for r in _parse(CASE_2025) if "component_mismatch" in r.flags]


def _rec(rows, measure, month, unit="co:08031"):
    r = _one(rows, unit, month, measure)
    return r.value, r.flags


def test_denver_defect_cells_are_null():
    assert hashlib.sha256(DENVER.read_bytes()).hexdigest() == _meta(DENVER)["fixture_sha256"]
    rows = _caseload(DENVER.read_bytes(), 2026)
    # 1026, Denver's row 18: C 55,323, D 93,255, E 49,580, F 83,995 (100 too many), G 5,743, H 9,360.
    assert _rec(rows, "persons_non_pa", "2026-10") == (None, ("source_defect",))
    assert _rec(rows, "persons", "2026-10") == (93255, ())
    assert _rec(rows, "persons_pa", "2026-10") == (9360, ())
    assert _rec(rows, "households_non_pa", "2026-10") == (49580, ())
    # 1126: C 54,987, D 92,492, E 49,262 (one too few), F 83,177, G 5,724, H 9,315.
    assert _rec(rows, "households_non_pa", "2026-11") == (None, ("source_defect",))
    assert _rec(rows, "households", "2026-11") == (54987, ())
    assert _rec(rows, "persons_non_pa", "2026-11") == (83177, ())
    # The statewide row stands: F66 of 1026, E66 of 1126, and the persons.
    assert _rec(rows, "persons_non_pa", "2026-10", "co:state") == (525470, ("state_total",))
    assert _rec(rows, "households_non_pa", "2026-11", "co:state") == (289569, ("state_total",))
    assert _rec(rows, "persons", "2026-10", "co:state") == (569614, ("state_total",))
    assert _rec(rows, "persons", "2026-11", "co:state") == (567605, ("state_total",))
    assert len([r for r in rows if "source_defect" in r.flags]) == 2
    assert not [r for r in rows if "component_mismatch" in r.flags]


def test_denver_corrected_is_read_as_printed():
    rows = _caseload(_edited(DENVER, {("1026", "F18"): 83895, ("1126", "E18"): 49263}), 2026)
    assert _rec(rows, "persons_non_pa", "2026-10") == (83895, ())
    assert _rec(rows, "households_non_pa", "2026-11") == (49263, ())


def test_denver_right_once_the_totals_agree():
    # Denver's clients D18 and the statewide D66 and F66 raised by the 100: 83,995 is then right.
    rows = _caseload(_edited(DENVER, {("1026", "D18"): 93355, ("1026", "D66"): 569714, ("1026", "F66"): 525570}), 2026)
    assert _rec(rows, "persons_non_pa", "2026-10") == (83995, ())
    assert _rec(rows, "persons", "2026-10") == (93355, ())


def test_named_cell_leaves_the_other_statewide_checks_on():
    with pytest.raises(ParseError, match="STATEWIDE TOTAL persons 569615 differs from the county sum 569614"):
        _caseload(_edited(DENVER, {("1026", "D66"): 569615}), 2026)


def test_denver_changed_to_another_wrong_value_is_refused():
    with pytest.raises(ParseError, match="persons_non_pa 525470 differs from the county sum 525569"):
        _caseload(_edited(DENVER, {("1026", "F18"): 83994}), 2026)


def test_denver_defect_needs_row_and_statewide_to_agree():
    # Another county a client off: Denver's row still gives 83,895, the statewide row 83,894.
    with pytest.raises(ParseError, match="its row gives 83895 and STATEWIDE TOTAL gives 83894"):
        _caseload(_edited(DENVER, {("1026", "F2"): 58207}), 2026)


def test_unknown_county_rejected():
    with pytest.raises(ParseError, match="not Colorado counties"):
        _caseload(_edited(CASE_2025, {("0725", "A18"): "DENVER CITY"}))
    with pytest.raises(ParseError, match="not Colorado counties"):
        _applications(_edited(APPS_2025, {("0725", "A18"): "DENVER CITY"}))


def test_sheet_names_checked():
    with pytest.raises(ParseError, match="not a month of 2026"):
        _caseload(CASE_2025.read_bytes(), year=2026)
    wb = openpyxl.load_workbook(CASE_2025)
    wb["0725"].title = "0725 revised"
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match="unexpected sheet '0725 revised'"):
        _caseload(buf.getvalue())


def test_values_right_of_table_rejected():
    with pytest.raises(ParseError, match="right of the table"):
        _caseload(_edited(CASE_2025, {("0725", "J10"): 5}))


def test_negative_count_rejected():
    with pytest.raises(ParseError, match="negative count"):
        _caseload(_edited(CASE_2025, {("0725", "C2"): -33623.0}))


def test_dash_in_statewide_row_rejected():
    with pytest.raises(ParseError, match="STATEWIDE TOTAL households_pa is '-'"):
        _caseload(_edited(CASE_2025, {("0725", "G66"): "-"}))


def test_row_without_county_name_rejected():
    with pytest.raises(ParseError, match="row 18: values with no county name"):
        _caseload(_edited(CASE_2025, {("0725", "A18"): None}))
    with pytest.raises(ParseError, match="row 18: value with no county name"):
        _applications(_edited(APPS_2025, {("0725", "A18"): None}))


def test_suppression_note_required():
    with pytest.raises(ParseError, match="last row is not the suppression note"):
        _applications(_edited(APPS_2025, {("0725", "A66"): None}))


def test_rows_after_statewide_rejected():
    with pytest.raises(ParseError, match="rows after 'STATEWIDE TOTAL'"):
        _caseload(_edited(CASE_2025, {("0725", "A68"): "NOTE"}))


def test_archived_name_must_say_year_and_series(tmp_path):
    p = tmp_path / "Caseload by county_CY2025 YTD.xlsx"
    p.write_bytes(CASE_2025.read_bytes())
    with pytest.raises(ParseError, match="<year>_<series>"):
        parse_archived(p, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_discover_from_archived_index():
    found = discover_workbooks(INDEX.read_text(encoding="utf-8"))
    assert found == {
        (2024, "applications"): "1NV-bRrVFo53bvZewkgdiCIQBgzB72OFV",
        (2024, "caseload"): "1sFraj3dqWXko-lNjXEzQVZmN4PeMpy5U",
        (2025, "applications"): "1CJbEc9Ly-nh-WGOn1H6lwvv3vUan5_8c",
        (2025, "caseload"): "1ojmnZPGJTDcv52he5BAtnu06ryJzesxg",
        (2026, "applications"): "1jOeXmJM1dvEjqESJYufLgfCCBOf5cp_a",
        (2026, "caseload"): "1bwbtD7bGhLipnoZaGNNZCcAbwQVvuRSA",
    }
    assert EXPORT_URL.format(id=found[(2025, "caseload")]) == _meta(CASE_2025)["url"]
    # 2023 is linked too; the averages links have no leading year and are skipped.
    assert len(discover_workbooks(INDEX.read_text(encoding="utf-8"), first_year=2000)) == 8


def test_discover_rejects_unknown_yearly_link():
    page = INDEX.read_text(encoding="utf-8").replace("2025 caseloads by county", "2025 caseloads by region")
    with pytest.raises(RuntimeError, match="unrecognised yearly link '2025 caseloads by region'"):
        discover_workbooks(page)


def test_check_xlsx_refuses_html():
    check_xlsx(CASE_2025.read_bytes())
    with pytest.raises(RuntimeError, match="not an xlsx"):
        check_xlsx(b"<!DOCTYPE html><html><title>Sign in - Google Accounts</title>")
    with pytest.raises(RuntimeError, match="not an xlsx"):
        check_xlsx(b"PK\x03\x04 truncated")


def test_fetch_archives_index_and_workbooks(tmp_path):
    raw = tmp_path / "data" / "raw"
    body = CASE_2025.read_bytes()

    def handler(req):
        url = str(req.url)
        if url == INDEX_URL:
            # cdhs.colorado.gov refuses the project agent.
            return httpx.Response(403) if req.headers["user-agent"] == USER_AGENT else httpx.Response(200, content=INDEX.read_bytes())
        if url.startswith("https://docs.google.com/"):
            # Google redirects to a signed URL whose name is not the workbook's.
            return httpx.Response(307, headers={"location": "https://doc-0s-sheets.googleusercontent.com/export/abc/xyz?id=1"}, request=req)
        return httpx.Response(200, content=body + str(len(url)).encode(), request=req)

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    recs = fetch_co(raw_dir=raw, fetch_date=dt.date(2026, 10, 4), client=client)
    names = [Path(r.path).name for r in recs]
    assert names == ["index.html", "2024_applications.xlsx", "2024_caseload.xlsx", "2025_applications.xlsx",
                     "2025_caseload.xlsx", "2026_applications.xlsx", "2026_caseload.xlsx"]
    assert recs[0].user_agent != USER_AGENT
    assert recs[4].url == _meta(CASE_2025)["url"]


def test_fetch_refuses_html_served_as_200(tmp_path):
    raw = tmp_path / "data" / "raw"

    def handler(req):
        if str(req.url) == INDEX_URL:
            return httpx.Response(200, content=INDEX.read_bytes())
        return httpx.Response(200, content=b"<html>Sign in</html>")

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    with pytest.raises(RuntimeError, match="not an xlsx"):
        fetch_co(raw_dir=raw, fetch_date=dt.date(2026, 10, 4), client=client)
    assert [p.name for p in (raw / "co" / "2026-10-04").iterdir()] == ["index.html"]


def test_a_county_row_repeated_or_left_out_is_refused():
    # Row 3 of the July 2025 sheet is Alamosa, between Adams and Arapahoe.
    with pytest.raises(ParseError, match=r"0725: county listed twice: \['ADAMS'\]"):
        _caseload(_edited(CASE_2025, {("0725", "A3"): "ADAMS"}))
    wb = openpyxl.load_workbook(CASE_2025)
    assert wb["0725"]["A3"].value == "ALAMOSA"
    wb["0725"].delete_rows(3)
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ParseError, match=r"0725: expected 64 counties, missing \['ALAMOSA'\]"):
        _caseload(buf.getvalue())
