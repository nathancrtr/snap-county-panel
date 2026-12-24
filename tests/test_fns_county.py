import io
import json
import zipfile
from pathlib import Path

import openpyxl
import pytest

from snap_panel.crosswalk.counties import load_counties
from snap_panel.parse.fns_county_biannual import (
    DEFECT_CELLS,
    MEASURES,
    NOT_THAT_COUNTY,
    RECODED_COUNTIES,
    RELABELED_ROWS,
    ParseError,
    census_county_fips,
    iter_members,
    named_defects,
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
    # Delaware's codes are not FIPS; tests/test_fns_county_delaware.py reads them.
    # Guam's code starts 14, its row says GU; the state is FIPS 66.
    guam = _one(jul2025, "1400002", "persons")
    assert guam.state_fips == "66" and guam.county_fips is None and guam.flags == ()


@pytest.mark.parametrize("code, name, fips, persons", [
    # Read by eye from "JUL 2025.xlsx", sheet Page. Each code's county part is not the county's FIPS code.
    ("1202501", "FL EBT DADE CO DFS", "12086", 532265),  # Miami-Dade
    ("4611301", "SD EBT SHANNON CO FS CSHR", "46102", 5838),  # Oglala Lakota
    ("0812701", "CO EBT ADAMS CO DSS", "08001", 67692),
    ("0812901", "CO EBT ARAPAHO CO. DSS", "08005", 68165),
    ("0813101", "CO EBT BROOMFIELD", "08014", 3586),
    ("1310001", "GA EBT ECHOLS", "13101", 869),
])
def test_a_code_that_is_not_the_countys_fips_reads_as_its_county(jul2025, code, name, fips, persons):
    row = _one(jul2025, code, "persons")
    assert (row.fns_name, row.county_fips, row.value, row.flags) == (name, fips, persons, ())


def test_virginias_recoded_rows(jan2017):
    # "Jan 2017.xls": "5101312 VA EBT Alleghany" 2219 persons, which FIPS would put on Arlington (51013), beside
    # "5101308 VA EBT ARLINGTON CO DPW" 7294; and Bedford City, with nobody left on it.
    assert (_one(jan2017, "5101312", "persons").county_fips, _one(jan2017, "5101312", "persons").value) == ("51005", 2219)
    assert (_one(jan2017, "5101308", "persons").county_fips, _one(jan2017, "5101308", "persons").value) == ("51013", 7294)
    assert _one(jan2017, "5151501", "persons").county_fips == "51019"


@pytest.mark.parametrize("code, label, persons, on", [
    # A row that carries a county's code and is not that county (`on`), read by eye from "JUL 2025.xlsx".
    ("0211005", "AK EBT ALASKA", 67168, "02110"),
    ("2714701", "MN EBT MN Prairie County Alliance", 5968, "27147"),
    ("0100999", "AL EBT AESAP - Alabama Dept. of HR", 0, "01009"),
    ("2703501", "MN SSI DIR DODGE CO SOCIAL SRVS", 0, "27035"),
    ("1703101", "IL EBT MED FIELD OPS - NORTH", 954, "17031"),
    ("1716709", "IL EBT Central Office 238", 92, "17167"),
    ("1720103", "IL EBT Stroger", 13, "17201"),
])
def test_a_row_that_is_not_the_county_its_code_names_is_unmatched(jul2025, code, label, persons, on):
    row = _one(jul2025, code, "persons", label)
    assert (row.county_fips, row.value, row.flags) == (None, persons, ("unmatched_county",))
    assert label not in {r.fns_name for r in jul2025 if r.county_fips == on}


def test_a_shared_code_keeps_its_county_where_it_prints_the_countys_name(jan2017):
    # 1703101 was a Cook County office in 2017 and is a medical unit since 2018.
    assert _one(jan2017, "1703101", "persons").county_fips == "17031"


def test_the_corrected_codes_are_counties_and_each_is_used(counties):
    assert {fips for _, fips in RECODED_COUNTIES.values()} <= counties
    assert not set(RECODED_COUNTIES) & set(NOT_THAT_COUNTY)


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
    assert (la_paz.county_fips, la_paz.flags) == ("04012", ("source_defect",))
    assert _one(jul2025, "0401301", "persons").county_fips == "04013"
    # Apache, Cochise, Coconino and Gila print their own: 21086, 20918, 16049, 10023.
    assert [_one(jul2025, c, "persons").value for c in ("0400101", "0400301", "0400501", "0400701")] == [21086, 20918, 16049, 10023]
    assert _one(jul2025, "0400101", "persons").flags == ()
    # North Carolina: "3711101 NC EBT MCDOWELL CO DSS" prints 3492, Macon's size.
    assert _one(jul2025, "3711101", "households").value is None
    whole = {r.fns_code for r in jul2025 if r.measure == "persons_pa" and "source_defect" in r.flags}
    assert whole == set(RELABELED_ROWS["2025-07"])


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


def test_a_cell_named_wrong_is_null_and_the_rest_of_its_row_stands(jul2025):
    # Read by eye from "JUL 2025.xlsx": "2602701 MI EBT CASS CO DSS" 666, 3797, 4463, 615, 2758, 3373, 1078425, where
    # the Green Book has 6,018 people; "2607901 MI EBT KALKASKA CO DSS" 317, 5311, 5628, 272, 1131, 1403, 401435, 2,436 there.
    for code, rest in (("2602701", [666, None, None, 615, 2758, 3373, 1078425]), ("2607901", [317, None, None, 272, 1131, 1403, 401435])):
        rows = [_one(jul2025, code, m) for m in MEASURES]
        assert [r.value for r in rows] == rest
        assert [r.flags for r in rows] == [("source_defect",) if v is None else () for v in rest]


def test_a_row_that_shares_its_code_is_named_by_its_label(jul2025):
    # "4992509 UT EBT Utah Dept. of Workforce Services" 5589, 166545, 172134, 2350, blank, 2350, 84260; the row
    # "4992509 UT SSI ..." below it prints 1392 households and 234238 dollars, its own.
    ebt, ssi = ({m: _one(jul2025, "4992509", m, kind) for m in MEASURES} for kind in (" EBT ", " SSI "))
    assert [ebt[m].value for m in MEASURES] == [5589, 166545, 172134, 2350, None, None, None]
    assert {m for m in MEASURES if "source_defect" in ebt[m].flags} == {"households", "benefits_usd"}
    assert not any("source_defect" in ssi[m].flags for m in MEASURES)
    assert (ssi["households"].value, ssi["benefits_usd"].value) == (1392, 234238)


# One archived month each, read by eye from the workbook in the zip: the row's figures in the order of
# MEASURES, with None where the parser nulls what is printed, and that printed figure in `wrong`.
CELLS = [
    # Dollars out of step: Wicomico prints Worcester's, Lake prints La Plata's, Monroe prints Miami's to the dollar.
    ("2015-01", "2404501", [3257, 18190, 21447, 1962, 8544, 10506, None], {"benefits_usd": 832886}),
    ("2015-01", "2404301", [3794, 21391, 25185, 2392, 9789, 12181, 2848910], {}),
    ("2019-07", "0806501", [28, 393, 421, 14, 209, 223, None], {"benefits_usd": 411158}),
    ("2020-01", "0806701", [417, 2842, 3259, 219, 1523, 1742, None], {"benefits_usd": 53218}),
    ("2021-01", "1810301", [357, 3678, 4035, 287, 1484, 1771, 856754], {}),
    ("2021-01", "1810501", [909, 7526, 8435, 797, 3651, 4448, None], {"benefits_usd": 856754}),
    ("2021-01", "1812101", [156, 1796, 1952, 126, 724, 850, None], {"benefits_usd": 434182}),
    ("2021-01", "1812301", [180, 1596, 1776, 146, 672, 818, 375181], {}),
    # New Mexico's people and households a row out, its dollars not.
    ("2021-01", "3504501", [None] * 6 + [9912963], {"persons": 9493, "households": 5582}),
    ("2021-01", "3505701", [1, 172, 173, 1, 107, 108, 1039677], {}),
    # Hawaii's blank part, and the total that is the other part alone.
    ("2023-07", "1500306", [13564, None, None, 11053, None, None, 36469522], {"persons": 13564, "households": 11053}),
    # The cut rows of Tennessee and Texas, and a whole one before each.
    ("2023-07", "4700301", [529, 5148, 5677, 448, 2337, 2785, 1120226], {}),
    ("2023-07", "4700501", [None] * 7, {"persons": 830, "benefits_usd": 155984}),
    ("2023-07", "4843701", [7, 1097, 1104, 2, 486, 488, 177823], {}),
    ("2023-07", "4843904", [None] * 7, {"persons": 182828, "benefits_usd": 32681000}),
    ("2023-07", "4844101", [None] * 7, {"persons": 3011}),
    ("2023-07", "4850701", [None] * 7, {"persons": 547}),
    ("2024-01", "0400701", [80, 10136, 10216, 25, 5202, 5227, 1896001], {}),
    ("2024-01", "0401501", [450, 35228, 35678, 131, 20147, 20278, None], {"benefits_usd": 90693647}),
    ("2024-01", "0402901", [37, 3189, 3226, 9, 1802, 1811, None], {"benefits_usd": 8138731}),
    ("2024-07", "2011701", [51, 388, 439, 46, 170, 216, None], {"benefits_usd": 192287}),
    ("2025-01", "2011501", [68, 490, 558, 62, None, None, 91083], {"households_non_pa": 440, "households": 502}),
]


@pytest.fixture(scope="module")
def named_months(counties):
    """month -> (the rows as parsed, the rows as printed), for the months of CELLS."""
    data = {month: data for _, month, data in iter_members(ARCHIVE) if month in {c[0] for c in CELLS}}
    return {month: tuple({(r.fns_code, r.measure): r for r in parse_workbook(b, vintage="2026-10-02", raw_sha256="", county_fips=counties, as_printed=p)}
                         for p in (False, True)) for month, b in data.items()}


@pytest.mark.parametrize("month, code, values, wrong", CELLS)
def test_named_cells_in_the_archive(named_months, month, code, values, wrong):
    parsed, printed = named_months[month]
    assert [parsed[code, m].value for m in MEASURES] == values
    for m, v in wrong.items():
        assert printed[code, m].value == v
        assert parsed[code, m].flags == ("source_defect",)
    assert not any("source_defect" in printed[code, m].flags for m in MEASURES)


def test_every_named_month_is_tested_and_no_cell_is_named_twice():
    assert {c[0] for c in CELLS} | {"2025-07"} == set(DEFECT_CELLS)
    cells = [(month, code, m) for month, groups in DEFECT_CELLS.items() for measures, printed in groups for code in printed for m in measures]
    cells += [(month, code, m) for month, rows in RELABELED_ROWS.items() for code in rows for m in MEASURES]
    assert len(cells) == len(set(cells)) == sum(len(ms) for ms in named_defects().values())


def test_a_named_cell_printing_another_figure_refused(counties):
    def correct(ws):
        ws.cell(_row_of(ws, "2602701 "), 6).value = 6700
        ws.cell(_row_of(ws, "U.S. Summary"), 6).value += 6700 - 4463

    with pytest.raises(ParseError, match="2602701 persons 6700, DEFECT_CELLS names 4463"):
        _parse(JUL2025, counties, _edited(correct))


def test_a_named_cell_whose_row_is_gone_refused(counties):
    def drop(ws):
        ws.cell(_row_of(ws, "2607901 "), 1).value = "2607902 MI EBT KALKASKA CO DSS"

    with pytest.raises(ParseError, match="DEFECT_CELLS names \\['2607901'\\]"):
        _parse(JUL2025, counties, _edited(drop))


def test_rows_must_sum_to_us_summary(counties):
    def drop_digit(ws):
        ws.cell(_row_of(ws, "0100101 "), 14).value = 151330

    with pytest.raises(ParseError, match="U.S. Summary"):
        _parse(JUL2025, counties, _edited(drop_digit))


def test_a_project_area_printed_twice_rejected(counties):
    def repeat(ws):
        i = _row_of(ws, "0100101 ")
        ws.insert_rows(i)
        for col in range(1, ws.max_column + 1):
            ws.cell(i, col).value = ws.cell(i + 1, col).value

    with pytest.raises(ParseError, match="duplicate project area 0100101"):
        _parse(JUL2025, counties, _edited(repeat))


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


# Rows that print their own county's name in a way the first letters do not match.
SPELLED_OTHERWISE = {
    "0105501": "Etowah", "0512301": "St. Francis", "0607105": "San Bernardino", "0805101": "Gunnison", "1100161": "District of Columbia",
    "1203901": "Gadsden", "1205301": "Hernando", "1702901": "Coles, with others", "2404301": "Washington", "2609701": "Mackinac",
    "2702501": "Chisago", "3501301": "Doña Ana", "3803301": "Golden Valley, with Billings", "4604101": "Dewey", "5115702": "Rappahannock",
    "5181002": "Virginia Beach", "5408501": "Ritchie", "5409101": "Taylor", "5500701": "Bayfield",
}


def test_every_row_on_a_county_prints_that_countys_name(counties):
    """In every archived file: a code that lands on a county of another name is a wrong county, for
    RECODED_COUNTIES or NOT_THAT_COUNTY, or a spelling to add above once a person has looked."""
    letters = lambda s: "".join(c for c in s.lower() if c.isalpha())
    names = {c.county_fips: letters(c.name.removesuffix(" County")) for c in load_counties(COUNTY_CODES)}
    wrong, used = set(), set()
    for _, _, data in iter_members(ARCHIVE):
        for r in parse_workbook(data, vintage="2026-10-02", raw_sha256="", county_fips=counties):
            used.add((r.fns_code, r.fns_name))
            if r.county_fips is None or r.fns_code in RECODED_COUNTIES or r.fns_code in SPELLED_OTHERWISE:
                continue
            # Louisiana's file writes "SAINT" where the Census writes "St."
            if names[r.county_fips][:5] not in letters(r.fns_name.replace("SAINT ", "ST ")):
                wrong.add((r.fns_code, r.fns_name, names[r.county_fips]))
    assert not wrong
    # Every entry of the two tables is a row of some file, word for word.
    assert {(code, name) for code, (name, _) in RECODED_COUNTIES.items()} <= used
    assert {(code, name) for code, ns in NOT_THAT_COUNTY.items() for name in ns} <= used


def test_dataframe_schema(jul2025):
    df = to_dataframe(jul2025)
    assert df.columns == [
        "state_fips", "county_fips", "fns_code", "fns_name", "month", "measure", "value",
        "flags", "data_as_of", "vintage", "raw_sha256", "source_id",
    ]
    assert df.height == len(jul2025)
    assert set(df["source_id"]) == {"fns_county_biannual"}
