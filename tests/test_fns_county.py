import io
import json
import zipfile
from pathlib import Path

import openpyxl
import pytest

from snap_panel.parse.fns_county_biannual import (
    MEASURES,
    RELABELED_ROWS,
    ParseError,
    census_county_fips,
    iter_members,
    parse_workbook,
    parse_zip,
    to_dataframe,
)

FIXTURES = Path(__file__).parent / "fixtures" / "fns_county_biannual"
JUL2025 = FIXTURES / "JUL2025.xlsx"
JAN2017 = FIXTURES / "Jan2017.xls"
RAW = Path(__file__).parents[1] / "data" / "raw"
COUNTY_CODES = RAW / "census_county_codes" / "2026-10-02" / "national_county2020.txt"
ARCHIVE = RAW / "fns_county_biannual" / "2026-10-02" / "snap-zip-fns388a-2.zip"
# The county codes and the zip are in the archive submodule; without it (a plain clone) these skip.
pytestmark = pytest.mark.skipif(not (ARCHIVE.exists() and COUNTY_CODES.exists()), reason="archive submodule not populated")


@pytest.fixture(scope="module")
def counties():
    return census_county_fips(COUNTY_CODES)


def _parse(path: Path, counties, data: bytes | None = None):
    meta = json.loads(path.with_suffix(".json").read_text())
    return parse_workbook(data if data is not None else path.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["zip_sha256"], county_fips=counties)


@pytest.fixture(scope="module")
def jul2025(counties):
    return _parse(JUL2025, counties)


@pytest.fixture(scope="module")
def jan2017(counties):
    return _parse(JAN2017, counties)


def _one(rows, code, measure, name_contains=""):
    hits = [r for r in rows if r.fns_code == code and r.measure == measure and name_contains in r.fns_name]
    assert len(hits) == 1, hits
    return hits[0]


def _edited(mutate) -> bytes:
    wb = openpyxl.load_workbook(JUL2025)
    mutate(wb["Page"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _row_of(ws, label_prefix: str) -> int:
    for (cell,) in ws.iter_rows(min_col=1, max_col=1):
        if isinstance(cell.value, str) and cell.value.startswith(label_prefix):
            return cell.row
    raise AssertionError(label_prefix)


def test_known_cells_jul2025(jul2025):
    # Read by eye from "JUL 2025.xlsx" in the 2026-10-02 archive, sheet Page.
    # Row "0100101 AL EBT AUTAUGA CO FS OFF": 956, 6808, 7764, 613, 2984, 3597, 1513303
    assert _one(jul2025, "0100101", "persons_pa").value == 956
    assert _one(jul2025, "0100101", "persons_non_pa").value == 6808
    assert _one(jul2025, "0100101", "persons").value == 7764
    assert _one(jul2025, "0100101", "households").value == 3597
    assert _one(jul2025, "0100101", "benefits_usd").value == 1513303
    # Row "3600002 NY EBT NEW YORK STATE": persons 2940513, households 1736611
    assert _one(jul2025, "3600002", "persons").value == 2940513
    assert _one(jul2025, "3600002", "households").value == 1736611
    # Row "1202501 FL EBT DADE CO DFS": persons 532265
    assert _one(jul2025, "1202501", "persons").value == 532265


def test_known_cells_jan2017_xls(jan2017):
    # Read by eye from "Jan 2017.xls" in the 2026-10-02 archive, sheet Page.
    # Row "0100101 AL EBT AUTAUGA CO FS OFF": persons 7808, benefits 930796
    assert _one(jan2017, "0100101", "persons").value == 7808
    assert _one(jan2017, "0100101", "benefits_usd").value == 930796
    # Row "3600002 NY EBT NEW YORK STATE": persons 2944348
    assert _one(jan2017, "3600002", "persons").value == 2944348
    # Row "3500301 NM EBT CATRON COUNTY": every count blank, issuance 0
    catron = _one(jan2017, "3500301", "persons")
    assert catron.value is None and catron.flags == ("not_reported",)
    assert _one(jan2017, "3500301", "benefits_usd").value == 0


def test_month_and_data_as_of(jul2025, jan2017):
    assert {r.month for r in jul2025} == {"2025-07"}
    assert {r.data_as_of for r in jul2025} == {"2026-02-12"}
    assert {r.month for r in jan2017} == {"2017-01"}
    assert {r.data_as_of for r in jan2017} == {"2018-02-27"}


def test_code_decoding(jul2025):
    autauga = _one(jul2025, "0100101", "persons")
    assert (autauga.state_fips, autauga.county_fips, autauga.fns_name) == ("01", "01001", "AL EBT AUTAUGA CO FS OFF")
    assert autauga.flags == ()
    # FNA numbers Delaware's counties 1 to 3 where FIPS has 001, 003, 005. The rows read
    # "1000112 DE EBT KENT" 29561 persons, "1000235 DE EBT NEW CASTLE" 70180 and
    # "1000316 DE EBT SUSSEX CO." 19826; each lands on its own county.
    de = {r.fns_name: (r.county_fips, r.value, r.flags) for r in jul2025 if r.state_fips == "10" and r.measure == "persons"}
    assert de == {"DE EBT KENT": ("10001", 29561, ()), "DE EBT NEW CASTLE": ("10003", 70180, ()), "DE EBT SUSSEX CO.": ("10005", 19826, ())}
    # Dade's code still carries the pre-1997 FIPS 12025; Census 2020 has Miami-Dade as 12086.
    dade = _one(jul2025, "1202501", "persons")
    assert dade.county_fips is None and "unmatched_county" in dade.flags
    # Guam's code starts 14, its row says GU; the state is FIPS 66.
    guam = _one(jul2025, "1400002", "persons")
    assert guam.state_fips == "66" and guam.county_fips is None and guam.flags == ()


def test_statewide_row(jul2025):
    ny = _one(jul2025, "3600002", "persons")
    assert ny.state_fips == "36" and ny.county_fips is None
    assert ny.flags == ()  # a statewide row resolves; it is not an unmatched county
    assert {r.fns_code for r in jul2025 if r.state_fips == "36"} == {"3600002"}
    # Wisconsin has a statewide central-issuance row alongside its county rows.
    wi = {r.fns_code for r in jul2025 if r.state_fips == "55" and r.county_fips is None and not r.flags}
    assert wi == {"5500001"}


def test_shared_code_kept_separate_and_blank_cells(jul2025):
    # Rows "4992509 UT EBT Utah Dept. of Workforce Services" and "4992509 UT SSI ..." share a code.
    ebt = _one(jul2025, "4992509", "persons", " EBT ")
    ssi = _one(jul2025, "4992509", "persons", " SSI ")
    assert (ebt.value, ssi.value) == (172134, 1451)
    # UT EBT households: PA 2350, non-PA blank, total 2350.
    blank = _one(jul2025, "4992509", "households_non_pa", " EBT ")
    assert blank.value is None and "not_reported" in blank.flags
    assert "component_mismatch" not in _one(jul2025, "4992509", "households", " EBT ").flags


def test_every_measure_once_per_area(jul2025):
    keys = [(r.fns_code, r.fns_name, r.measure) for r in jul2025]
    assert len(keys) == len(set(keys))
    areas = {(r.fns_code, r.fns_name) for r in jul2025}
    assert len(jul2025) == len(areas) * len(MEASURES) == 2522 * 7


def test_component_mismatch_flagged_on_total(counties):
    def bump(ws):
        r = _row_of(ws, "0100101 ")
        ws.cell(r, 6).value += 1  # Calc: total persons
        s = _row_of(ws, "U.S. Summary")
        ws.cell(s, 6).value += 1

    rows = _parse(JUL2025, counties, _edited(bump))
    assert _one(rows, "0100101", "persons").flags == ("component_mismatch",)
    assert _one(rows, "0100101", "persons_pa").flags == ()
    assert _one(rows, "0100101", "households").flags == ()


def test_relabeled_rows_null_with_source_defect(jul2025):
    # Read by eye from "JUL 2025.xlsx", sheet Page: Arizona's rows print another county's
    # values. "0401301 AZ EBT MARICOPA" prints persons 3088 (La Paz's size; DES's July 2025
    # bulletin has Maricopa at 474,490) and "0401501 AZ EBT MOHAVE" prints 459808.
    for code in ("0401301", "0401501", "0400901", "0401101", "0402901"):
        for measure in MEASURES:
            row = _one(jul2025, code, measure)
            assert row.value is None and "source_defect" in row.flags, row
    la_paz = _one(jul2025, "0402901", "persons")
    assert la_paz.flags == ("source_defect", "unmatched_county")
    assert _one(jul2025, "0401301", "persons").county_fips == "04013"
    # Apache, Cochise, Coconino and Gila print their own: 21086, 20918, 16049, 10023.
    assert [_one(jul2025, c, "persons").value for c in ("0400101", "0400301", "0400501", "0400701")] == [21086, 20918, 16049, 10023]
    assert _one(jul2025, "0400101", "persons").flags == ()
    # North Carolina: "3711101 NC EBT MCDOWELL CO DSS" prints 3492, Macon's size.
    assert _one(jul2025, "3711101", "households").value is None
    assert {r.fns_code for r in jul2025 if "source_defect" in r.flags} == set(RELABELED_ROWS["2025-07"])


def test_a_recoded_delaware_row_printing_another_name_stops_the_parse(counties):
    def rename(ws):
        ws.cell(_row_of(ws, "1000316 "), 1).value = "1000316 DE EBT SOMEWHERE ELSE"

    with pytest.raises(ParseError, match="1000316 prints 'DE EBT SOMEWHERE ELSE', RECODED_COUNTIES names 'DE EBT SUSSEX CO.'"):
        _parse(JUL2025, counties, _edited(rename))


def test_relabeled_rows_in_xls(jan2017):
    # Read by eye from "Jan 2017.xls", sheet Page: "3915102 OH EBT STARK CO DHS" prints
    # persons 24096 and "3914103 OH EBT OFFICE WORLD-ROSS CO" 47112, each the other's size.
    assert _one(jan2017, "3915102", "persons").value is None
    assert _one(jan2017, "3914103", "benefits_usd").flags == ("source_defect",)
    assert _one(jan2017, "0100101", "persons").value == 7808


def test_relabeled_rows_trade_among_themselves():
    for month, rows in RELABELED_ROWS.items():
        assert sorted(carried for _, carried in rows.values()) == sorted(rows), month
        assert all(carried != code for code, (_, carried) in rows.items()), month


def test_relabeled_row_printing_other_values_refused(counties):
    # A corrected file is read again, not nulled: Maricopa printing its own count raises.
    def correct(ws):
        r = _row_of(ws, "0401301 ")
        ws.cell(r, 6).value = 459808
        ws.cell(_row_of(ws, "U.S. Summary"), 6).value += 459808 - 3088

    with pytest.raises(ParseError, match="0401301 persons 459808, RELABELED_ROWS names 3088"):
        _parse(JUL2025, counties, _edited(correct))


def test_relabeled_row_missing_refused(counties):
    def drop(ws):
        r = _row_of(ws, "0402901 ")
        ws.cell(r, 1).value = "0402903 AZ EBT LA PAZ CO DES"

    with pytest.raises(ParseError, match="RELABELED_ROWS names \\['0402901'\\]"):
        _parse(JUL2025, counties, _edited(drop))


def test_rows_must_sum_to_us_summary(counties):
    def drop_digit(ws):
        ws.cell(_row_of(ws, "0100101 "), 14).value = 151330

    with pytest.raises(ParseError, match="U.S. Summary"):
        _parse(JUL2025, counties, _edited(drop_digit))


def test_header_drift_rejected(counties):
    def rename(ws):
        ws["D4"] = "SNAP All Persons Non-PA Participation"

    with pytest.raises(ParseError, match="header"):
        _parse(JUL2025, counties, _edited(rename))

    def shift(ws):
        ws.insert_rows(1)

    with pytest.raises(ParseError, match="row 1"):
        _parse(JUL2025, counties, _edited(shift))


def test_state_code_must_match_postal_abbreviation(counties):
    def relabel(ws):
        r = _row_of(ws, "0100101 ")
        ws.cell(r, 1).value = "0100101 AK EBT AUTAUGA CO FS OFF"

    with pytest.raises(ParseError, match="AK"):
        _parse(JUL2025, counties, _edited(relabel))


def test_parse_zip_checks_month_against_member_name(tmp_path):
    z = tmp_path / "fns388a.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("Jan 2025.xlsx", JUL2025.read_bytes())
    with pytest.raises(ParseError, match="member name says 2025-01"):
        parse_zip(z, vintage="2026-10-02", raw_sha256="x", county_codes_path=COUNTY_CODES)


def test_parse_zip_reads_xls_and_xlsx(tmp_path):
    z = tmp_path / "fns388a.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("JUL 2025.xlsx", JUL2025.read_bytes())
        zf.writestr("Jan 2017.xls", JAN2017.read_bytes())
        zf.writestr("JAN 2003.xls", b"not read: before min_month")
    rows = parse_zip(z, vintage="2026-10-02", raw_sha256="x", county_codes_path=COUNTY_CODES)
    assert sorted({r.month for r in rows}) == ["2017-01", "2025-07"]


def test_archive_members_from_2015():
    members = [(name, month) for name, month, _ in iter_members(ARCHIVE)]
    assert len(members) == 22
    assert members[0] == ("Jan 2015.xls", "2015-01")
    assert members[-1] == ("JUL 2025.xlsx", "2025-07")
    assert ("Jan 2021.xls", "2021-01") in members and ("Jan 2020.xlsx", "2020-01") in members


def test_dataframe_schema(jul2025):
    df = to_dataframe(jul2025)
    assert df.columns == [
        "state_fips", "county_fips", "fns_code", "fns_name", "month", "measure", "value",
        "flags", "data_as_of", "vintage", "raw_sha256", "source_id",
    ]
    assert df.height == len(jul2025)
    assert set(df["source_id"]) == {"fns_county_biannual"}
