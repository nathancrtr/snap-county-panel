import base64
import copy
import datetime as dt
import json
from fractions import Fraction
from pathlib import Path

import httpx
import pytest

from snap_panel.commands.ga import table_record
from snap_panel.fetch import ga as fetch_ga_module
from snap_panel.fetch.archive import USER_AGENT, archive_bytes, read_log
from snap_panel.fetch.ga import (
    CARD_TABLE, CARD_URL, GROUP_COLUMNS, PAGE_URL, QUERY_URL, SCHEMA_URL, SELECT_NAMES, SUM_COLUMNS, TABLE, TABLE_URL, WINDOW,
    fetch_ga, fingerprint, model, report_url, require_columns, resource_key, schema_url, table_body, table_rows, updated_as_of,
)
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse import ga as parse_ga_module
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ga import parse

FIX = Path(__file__).parent / "fixtures"
TABLE_FILE = FIX / "ga" / "querydata_SRC_TRANS_OFI_SNAP_FS_CASES.json"
CARD_FILE = FIX / "ga" / "querydata_SHAREPOINT_COMMON_QUARTER_UPD.json"
COUNTIES = FIX / "census" / "national_county2020_ga.txt"

APPLING, BROOKS, DEKALB, FULTON, WORTH = "ga:13001", "ga:13027", "ga:13089", "ga:13121", "ga:13321"
# Positions in the fixture's row list (DM0), found by eye; each is quoted where it is used.
APPLING_DEC_2017, ATKINSON_DEC_2017, FULTON_MAY_2024, WORTH_MAY_2026 = 0, 104, 6215, 16535


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".sidecar.json").read_text())


def _parse(data: bytes, **kw):
    meta = _meta(TABLE_FILE)
    return parse(data, vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES, **kw)


@pytest.fixture(scope="module")
def rows():
    return _parse(TABLE_FILE.read_bytes())


@pytest.fixture(scope="module")
def table_doc():
    return json.loads(TABLE_FILE.read_bytes())


def _changed(table_doc, change) -> bytes:
    """The fixture with `change(dm, ds, data)` applied: dm its row list, ds the data set, data the result's `data`."""
    doc = copy.deepcopy(table_doc)
    data = doc["results"][0]["result"]["data"]
    ds = data["dsr"]["DS"][0]
    change(ds["PH"][0]["DM0"], ds, data)
    return json.dumps(doc).encode()


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _pair(rows, unit, month):
    return [_one(rows, unit, m, month).value for m in ("households", "benefits_usd")]


# --- the parser ----------------------------------------------------------------------------------


def test_known_cells(rows):
    # Read by eye from the fixture's JSON, not from the parser. A row lists its cells under "C" in
    # the order county, SFY, Year, SFY Qtr, Month, MonthYear, households, issuance, ...; "R" is a
    # bitmask of the cells left out because they repeat the row above.
    #
    # Appling is the first block. Its July 2025 row is {"C":[10,202601,1690,621953,381,...],"R":32783}:
    # month 10 in the month dictionary is "July", 202601 the first month of SFY 2026.
    assert _pair(rows, APPLING, "2025-07") == [1690, 621953]
    # Fulton, January 2023: {"C":[4,202307,87491,30617794,"370.39966992177926",...],"R":32783}.
    assert _pair(rows, FULTON, "2023-01") == [87491, 30617794]
    # Dekalb, July 2025: {"C":[10,202601,55114,21904363,381,...]}; June 2026: {"C":[7,202612,50157,19551194,377,...]}.
    assert _pair(rows, DEKALB, "2025-07") == [55114, 21904363]
    assert _pair(rows, DEKALB, "2026-06") == [50157, 19551194]
    # Worth is the last block, and its name is given as text ("Worth"), since the response's
    # dictionary of county names stops at the hundredth. July 2025: {"C":[10,202601,2031,687776,381,...]}.
    assert _pair(rows, WORTH, "2025-07") == [2031, 687776]
    # The file's last row is Worth, May 2026: {"C":[8,202611,1857,644966,376,65,31,96,133,74,207],"R":32783}.
    assert _pair(rows, WORTH, "2026-05") == [1857, 644966]


def test_a_cell_carried_from_the_row_above(rows):
    # Worth, December 2025 is {"C":[32,0,202606,2019,716137,394,...],"R":32775}; the next row, November
    # 2025, is {"C":[1,202605,712668,393,...],"R":32847}. 32847 has bit 6 set, so the row has no
    # households cell of its own and takes December's 2,019.
    assert _pair(rows, WORTH, "2025-12") == [2019, 716137]
    assert _pair(rows, WORTH, "2025-11") == [2019, 712668]
    # Brooks, February 2021 {"C":[2021,13,3,202108,1953,705120,372,...]} then January 2021
    # {"C":[4,202107,704706,373,...],"R":32847}: households 1,953 in both.
    assert _pair(rows, BROOKS, "2021-02") == [1953, 705120]
    assert _pair(rows, BROOKS, "2021-01") == [1953, 704706]


def test_statewide_sums_equal_the_figures_dhs_printed(rows):
    # DHS's "OFI Monthly Data Report" of 2/27/2024 (dhs.georgia.gov/document/document/office-family-independence/download,
    # read 2026-12-03), page 12: "There were 669,370 total SNAP families in January 2024." Page 11:
    # "SNAP issuance in January 2024 totaled $259,492,630." Both cite "DFCS Transparency Data".
    january = [r for r in rows if r.month == "2024-01"]
    assert sum(r.value for r in january if r.measure == "households") == 669370
    assert sum(r.value for r in january if r.measure == "benefits_usd") == 259492630


def test_units_months_and_measures(rows):
    check_unique(rows)
    months = sorted({r.month for r in rows})
    # October 2019 to June 2026 is 81 calendar months; the table also holds October 2017 to September 2019.
    assert months[0] == "2019-10" and months[-1] == "2026-06" and len(months) == 81
    assert {r.measure for r in rows} == {"households", "benefits_usd"}
    units = {r.source_unit_id: r for r in rows}
    assert len(units) == 159 and all(r.county_fips == u[3:] and r.county_fips.startswith("13") for u, r in units.items())
    assert len(rows) == 159 * 81 * 2
    assert units[DEKALB].source_unit_name == "Dekalb"  # as the table prints it; Census has "DeKalb County", 13089
    assert not any("state_total" in r.flags for r in rows)
    assert {r.vintage for r in rows} == {"2026-12-04"}


def test_april_2023_is_null_and_not_reported(rows):
    # Fulton's rows for SFY 2023's fourth quarter are June {"C":[22,7,202312,74233,26030101,...]} and
    # May {"C":[8,202311,74098,25927728,...]}; no row carries 202310, April 2023, here or in any county.
    assert _pair(rows, FULTON, "2023-06") == [74233, 26030101]
    assert _pair(rows, FULTON, "2023-05") == [74098, 25927728]
    april = [r for r in rows if r.month == "2023-04"]
    assert len(april) == 159 * 2
    assert all(r.value is None and r.flags == ("not_reported",) for r in april)
    assert sum("not_reported" in r.flags for r in rows) == 159 * 2


def test_only_the_copy_of_each_pair_is_null_with_source_defect(rows):
    # Read by eye from the fixture's JSON. Both months of each pair print the same dollars in every county;
    # the per-household figure (the cell after issuance) says which of the two they belong to.
    #
    # November 2021 keeps its dollars. Its rows carry them from the December row above (bit 7 of
    # R 32911): Appling December {"C":[16,0,202206,1781,883587,495,...]}, November {"C":[1,202205,1738,497,...]};
    # Dekalb December {"C":[16,0,202206,64046,30919381,495,...]}, November {"C":[1,202205,62720,497,...]};
    # Fulton December {"C":[16,0,202206,88145,40198912,495,...]}, November {"C":[1,202205,85947,497,...]}.
    assert _pair(rows, APPLING, "2021-11") == [1738, 883587]
    assert _pair(rows, DEKALB, "2021-11") == [62720, 30919381]
    assert _pair(rows, FULTON, "2021-11") == [85947, 40198912]
    # December 2021 is the copy: its households are kept and its dollars are null.
    assert _pair(rows, APPLING, "2021-12") == [1781, None]
    assert _pair(rows, FULTON, "2021-12") == [88145, None]
    # May 2024 keeps its dollars: Fulton {"C":[8,202411,67369,24496609,383,...]}, Dekalb
    # {"C":[8,202411,49638,19768181,383,...]}, Worth {"C":[8,202411,1919,655284,383,...]}.
    assert _pair(rows, FULTON, "2024-05") == [67369, 24496609]
    assert _pair(rows, DEKALB, "2024-05") == [49638, 19768181]
    assert _pair(rows, WORTH, "2024-05") == [1919, 655284]
    # April 2024 is the copy: Fulton {"C":[26,6,202410,66694,24496609,381,...]}.
    assert _pair(rows, FULTON, "2024-04") == [66694, None]
    assert _pair(rows, WORTH, "2024-04") == [1903, None]
    for month in ("2021-12", "2024-04"):
        assert _one(rows, FULTON, "benefits_usd", month).flags == ("source_defect",)
        assert _one(rows, FULTON, "households", month).flags == ()
    for month in ("2021-11", "2024-05"):
        assert _one(rows, FULTON, "benefits_usd", month).flags == ()
    # The months beside the pairs keep their dollars.
    assert all(_one(rows, c, "benefits_usd", m).value is not None for c in (FULTON, APPLING) for m in ("2021-10", "2022-01", "2024-03", "2024-06"))
    defects = {(r.month, r.measure) for r in rows if "source_defect" in r.flags}
    assert defects == {("2021-12", "benefits_usd"), ("2024-04", "benefits_usd")}
    assert sum("source_defect" in r.flags for r in rows) == 159 * 2
    assert all(r.value is None for r in rows if "source_defect" in r.flags)


def test_helene_months_are_flagged(rows):
    # Decided 2026-12-08: every row of October and November 2024, in both measures, and no other month.
    # Read by eye from the fixture's JSON: Richmond (13245), one of the 51 counties that rise in October,
    # prints 20,038 households in September 2024 ({"C":[11,202503,20038,7990143,388,...]}), 32,438 in
    # October ({"C":[2,202504,32438,10874245,374,...]}) and 20,747 in November ({"C":[1,202505,20747,
    # 8312149,...]}). Fulton, which does not rise, carries the flag all the same: it is on the month.
    for month in ("2024-10", "2024-11"):
        for unit in (APPLING, FULTON, WORTH, "ga:13245"):
            for measure in ("households", "benefits_usd"):
                assert _one(rows, unit, measure, month).flags == ("disaster_period",), (unit, measure, month)
    flagged = [r for r in rows if "disaster_period" in r.flags]
    assert {r.month for r in flagged} == {"2024-10", "2024-11"}
    assert len(flagged) == 159 * 2 * 2
    assert [_one(rows, "ga:13245", "households", m).value for m in ("2024-09", "2024-10", "2024-11")] == [20038, 32438, 20747]
    for month in ("2024-09", "2024-12"):
        assert _one(rows, FULTON, "households", month).flags == () and _one(rows, "ga:13245", "benefits_usd", month).flags == ()


def test_a_whole_figure_fits_within_half_a_dollar_and_an_unrounded_one_within_a_cent():
    fits = parse_ga_module.fits
    # $382,500 over 1,000 households is $382.50 exactly: both neighboring dollars fit.
    assert fits(1000, 382500, Fraction(382)) and fits(1000, 382500, Fraction(383))
    # One dollar more is $382.501: 383 fits and 382 is past the half.
    assert fits(1000, 382501, Fraction(383)) and not fits(1000, 382501, Fraction(382))
    # One dollar less is $382.499: 382 fits and 383 does not.
    assert fits(1000, 382499, Fraction(382)) and not fits(1000, 382499, Fraction(383))
    # An unrounded figure, as the response gives it from October 2019 to March 2020: October 2019's
    # statewide $164,274,543 over 613,409 households against its "267.80588970817189".
    assert fits(613409, 164274543, Fraction("267.80588970817189"))
    # An unrounded figure fits within a cent: against $382.50 exactly, 382.51 and 382.49 fit and
    # 382.5101 and 382.4899 do not, nor does 382.6, which a whole-dollar figure's half would let in.
    assert fits(1000, 382500, Fraction("382.51")) and fits(1000, 382500, Fraction("382.49"))
    assert not fits(1000, 382500, Fraction("382.5101")) and not fits(1000, 382500, Fraction("382.4899"))
    assert not fits(1000, 382500, Fraction("382.6"))
    # April 2025, the unrounded month furthest from its ratio: $264,851,837 over 701,994 households is
    # $0.00054 from its "377.28450629990243", inside the cent.
    assert fits(701994, 264851837, Fraction("377.28450629990243"))
    # The two copies: December 2021 ($379,227,750 over 779,283) against 495, April 2024 ($250,892,968
    # over 646,189) against 381, beside the months they were copied from.
    assert not fits(779283, 379227750, Fraction(495)) and fits(762758, 379227750, Fraction(497))
    assert not fits(646189, 250892968, Fraction(381)) and fits(655741, 250892968, Fraction(383))


def _with_rows(monkeypatch, edit, **kw):
    """Parse the fixture with `edit(rows)` applied to its decoded rows, as a table printing them would give."""
    decode = parse_ga_module.decode_dsr

    def decoded(doc, label, names):
        rows = decode(doc, label, names)
        edit(rows)
        return rows

    with monkeypatch.context() as m:
        m.setattr(parse_ga_module, "decode_dsr", decoded)
        return _parse(TABLE_FILE.read_bytes(), **kw)


def _set_figure(month: tuple[int, str], value, county: str | None = None):
    def edit(rows):
        for r in rows:
            if (r["year"], r["month"]) == month and county in (None, r["county"]):
                r["per_household"] = value
    return edit


def test_refuses_a_month_whose_rows_carry_different_figures(monkeypatch):
    with pytest.raises(ParseError, match=r"2024-05: the per-household figure differs between counties: \[383.0, 384.0\]"):
        _with_rows(monkeypatch, _set_figure((2024, "May"), 384, "Fulton"))


@pytest.mark.parametrize("value", ["n/a", None, True, "383.0.1", float("nan"), [383]])
def test_refuses_a_figure_that_is_not_a_number(monkeypatch, value):
    with pytest.raises(ParseError, match=r"2024-05 Fulton: per_household is not a number"):
        _with_rows(monkeypatch, _set_figure((2024, "May"), value, "Fulton"))


def test_a_figure_given_as_text_or_a_float_is_read(monkeypatch, rows):
    # December 2021's 495 given as "495" and May 2024's 383 as 383.0 read as the same figures.
    assert _with_rows(monkeypatch, lambda r: (_set_figure((2021, "December"), "495")(r), _set_figure((2024, "May"), 383.0)(r))) == rows


def test_refuses_a_pair_in_which_both_months_fit(monkeypatch):
    # December 2021 printing 487, its own dollars over its households rounded, fits as well as November.
    with pytest.raises(ParseError, match=r"of the copied pair \['2021-11', '2021-12'\], the months whose dollars do not fit the "
                                         r"per-household figure are \[\], expected \['2021-12'\]") as e:
        _with_rows(monkeypatch, _set_figure((2021, "December"), 487))
    assert str(e.value).endswith("2021-11 fits its figure (497.18 against 497); 2021-12 fits its figure (486.64 against 487)")


def test_refuses_a_pair_in_which_neither_month_fits(monkeypatch):
    # November 2021 printing 495, December's figure, fits neither.
    with pytest.raises(ParseError, match=r"of the copied pair \['2021-11', '2021-12'\], .* are \['2021-11', '2021-12'\], expected \['2021-12'\]"):
        _with_rows(monkeypatch, _set_figure((2021, "November"), 495))


def test_refuses_a_pair_in_which_the_month_that_fits_is_the_named_copy(monkeypatch):
    # Named the other way round, April 2024 as the original and May as the copy: May fits, so it cannot be the copy.
    monkeypatch.setattr(parse_ga_module, "COPIED_ISSUANCE", {("2021-11", "2021-12"): "2021-12", ("2024-04", "2024-05"): "2024-05"})
    with pytest.raises(ParseError, match=r"of the copied pair \['2024-04', '2024-05'\], .* are \['2024-04'\], expected \['2024-05'\]"):
        _parse(TABLE_FILE.read_bytes())
    # The same when the table's figures turn round: April printing 388 fits and May printing 381 does not.
    monkeypatch.setattr(parse_ga_module, "COPIED_ISSUANCE", {("2021-11", "2021-12"): "2021-12", ("2024-04", "2024-05"): "2024-04"})
    swap = lambda r: (_set_figure((2024, "April"), 388)(r), _set_figure((2024, "May"), 381)(r))
    with pytest.raises(ParseError, match=r"are \['2024-05'\], expected \['2024-04'\]"):
        _with_rows(monkeypatch, swap)


def test_refuses_a_county_month_built_from_two_rows(table_doc):
    def change(dm, ds, data):  # Appling, December 2017: the last cell is `rows`
        assert dm[APPLING_DEC_2017]["C"][-1] == 1
        dm[APPLING_DEC_2017]["C"][-1] = 2

    with pytest.raises(ParseError, match="2017-12 Appling: built from 2 rows"):
        _parse(_changed(table_doc, change))


def test_refuses_a_county_that_appears_twice_and_one_census_does_not_list(table_doc):
    def twice(dm, ds, data):  # Atkinson's block opens with dictionary index 1; 0 is Appling
        assert dm[ATKINSON_DEC_2017]["C"][0] == 1
        dm[ATKINSON_DEC_2017]["C"][0] = 0

    with pytest.raises(ParseError, match="2017-12 Appling: appears twice"):
        _parse(_changed(table_doc, twice))
    with pytest.raises(ParseError, match="'Atlantis' is not a Georgia county"):
        _parse(_changed(table_doc, lambda dm, ds, data: dm[ATKINSON_DEC_2017]["C"].__setitem__(0, "Atlantis")))


def test_refuses_a_month_or_year_that_is_not_one(table_doc):
    def month(dm, ds, data):
        assert ds["ValueDicts"]["D2"][10] == "July"
        ds["ValueDicts"]["D2"][10] = "Jul"

    with pytest.raises(ParseError, match="Month 'Jul' is not a month name"):
        _parse(_changed(table_doc, month))
    with pytest.raises(ParseError, match="Year '2017' is not a calendar year"):
        _parse(_changed(table_doc, lambda dm, ds, data: dm[APPLING_DEC_2017]["C"].__setitem__(2, "2017")))


@pytest.mark.parametrize("cell, value", [(1, 2017), (3, 1), (5, 201712)])
def test_refuses_fiscal_fields_that_disagree_with_the_month(table_doc, cell, value):
    # Appling, December 2017 is SFY 2018, "2018 Q2" (dictionary index 0), MonthYear 201806. A table
    # whose Year turned into the fiscal year, as the report's own month dimension has it, lands here.
    with pytest.raises(ParseError, match="December 2017 should carry"):
        _parse(_changed(table_doc, lambda dm, ds, data: dm[APPLING_DEC_2017]["C"].__setitem__(cell, value)))


@pytest.mark.parametrize("cell, value, measure", [(6, 1787.5, "households"), (6, -3, "households"), (7, "n/a", "benefits_usd"), (7, None, "benefits_usd")])
def test_refuses_a_count_that_is_not_a_whole_number(table_doc, cell, value, measure):
    with pytest.raises(ParseError, match=f"2017-12 Appling {measure}: not a"):
        _parse(_changed(table_doc, lambda dm, ds, data: dm[APPLING_DEC_2017]["C"].__setitem__(cell, value)))


def test_refuses_a_month_with_a_county_missing(table_doc):
    with pytest.raises(ParseError, match=r"2026-05: counties missing: \['Worth'\]"):
        _parse(_changed(table_doc, lambda dm, ds, data: dm.pop(WORTH_MAY_2026)))


def test_refuses_an_absent_month_not_named_and_a_named_month_that_is_present(monkeypatch):
    data = TABLE_FILE.read_bytes()
    monkeypatch.setattr(parse_ga_module, "ABSENT_MONTHS", ())
    with pytest.raises(ParseError, match=r"with no rows are \['2023-04'\], expected \[\]"):
        _parse(data)
    monkeypatch.setattr(parse_ga_module, "ABSENT_MONTHS", ("2023-04", "2023-05"))
    with pytest.raises(ParseError, match=r"with no rows are \['2023-04'\], expected \['2023-04', '2023-05'\]"):
        _parse(data)


def test_refuses_a_table_that_starts_after_the_first_month():
    with pytest.raises(ParseError, match="the table starts at 2017-10, after 2017-09"):
        _parse(TABLE_FILE.read_bytes(), first_month="2017-09")


def test_refuses_a_repeat_of_issuance_not_named_and_a_named_one_that_no_longer_repeats(table_doc, monkeypatch):
    def differ(dm, ds, data):  # Fulton, May 2024: {"C":[8,202411,67369,24496609,...]}
        assert dm[FULTON_MAY_2024]["C"][3] == 24496609
        dm[FULTON_MAY_2024]["C"][3] += 1

    both = r"\[\('2021-11', '2021-12'\), \('2024-04', '2024-05'\)\]"
    with pytest.raises(ParseError, match=r"same issuance in every county are \[\('2021-11', '2021-12'\)\], expected " + both) as e:
        _parse(_changed(table_doc, differ))
    # The refusal says how each named month stands against its per-household figure.
    assert "2024-04 does not fit its figure (388.27 against 381); 2024-05 fits its figure (382.61 against 383)" in str(e.value)
    assert "2021-11 fits its figure (497.18 against 497); 2021-12 does not fit its figure (486.64 against 495)" in str(e.value)
    monkeypatch.setattr(parse_ga_module, "COPIED_ISSUANCE", {("2024-04", "2024-05"): "2024-04"})
    with pytest.raises(ParseError, match=r"same issuance in every county are " + both + r", expected \[\('2024-04', '2024-05'\)\]"):
        _parse(TABLE_FILE.read_bytes())


def _cells(n_counties, same_households, same_dollars, month="2025-08"):
    """Two months of n counties; the first `same_*` counties print July's figure again in August."""
    prev = parse_ga_module._prev(month)
    july = {f"C{i:03d}": (1000 + i, 50000 + i) for i in range(n_counties)}
    august = {c: (hh if i < same_households else hh + 7, usd if i < same_dollars else usd + 7) for i, (c, (hh, usd)) in enumerate(july.items())}
    return {prev: july, month: august}


def test_a_month_repeating_in_a_quarter_of_the_counties_is_reported_and_none_below():
    # 0.25 of 159 is 39.75: 40 counties repeating is reported, 39 is not, for either measure.
    assert parse_ga_module.REPEAT_SHARE == 0.25
    assert parse_ga_module.repeats(_cells(159, 39, 39)) == []
    assert parse_ga_module.repeats(_cells(159, 40, 0)) == [("2025-08", "households", 40, 159)]
    # A partial copy of the dollars, which the all-county check passes, is reported.
    assert parse_ga_module.repeats(_cells(159, 0, 150)) == [("2025-08", "benefits_usd", 150, 159)]
    # Before the first month, and the named copies' dollars, which the parser already nulls, are left out.
    assert parse_ga_module.repeats(_cells(159, 159, 159, month="2019-09")) == []
    assert parse_ga_module.repeats(_cells(159, 159, 159, month="2024-05")) == [("2024-05", "households", 159, 159)]
    # January's month before is December.
    assert parse_ga_module.repeats(_cells(159, 50, 0, month="2025-01")) == [("2025-01", "households", 50, 159)]


def test_parse_reports_repeats_and_nulls_nothing_for_them(monkeypatch, rows):
    # The archived table: the most counties repeating their households from October 2019 is 9 (Aug 2025,
    # Dec 2025), so at the rule's quarter the parse says there is none.
    said = []
    assert _parse(TABLE_FILE.read_bytes(), log=said.append) == rows
    repeat_lines = [line for line in said if "per-household" not in line]
    assert len(repeat_lines) == 1 and "no month from 2019-10 repeats the month before's households or dollars in 40 or more of the 159 counties" in repeat_lines[0]
    # Lowered to 8.5 of 159, the two months are reported, and the rows are the same: nothing is nulled.
    monkeypatch.setattr(parse_ga_module, "REPEAT_SHARE", 8.5 / 159)
    said = []
    assert _parse(TABLE_FILE.read_bytes(), log=said.append) == rows
    repeat_lines = [line for line in said if "per-household" not in line]
    assert [line.split("; not named")[0] for line in repeat_lines] == [
        "ga querydata 2025-08: 9 of 159 counties' households equal the month before's exactly",
        "ga querydata 2025-12: 9 of 159 counties' households equal the month before's exactly"]
    assert all("nothing nulled" in line for line in repeat_lines)


def test_parse_reports_a_month_outside_the_pairs_whose_figure_does_not_fit_and_nulls_nothing(monkeypatch, rows):
    # December 2024: $288,170,000 over 729,564 households is $394.99, and the figure is 394
    # ({"C":[...,394,...]} on its rows). It is reported and keeps its dollars.
    said = []
    assert _parse(TABLE_FILE.read_bytes(), log=said.append) == rows
    assert [line for line in said if "per-household" in line] == [
        "ga querydata 2024-12: the statewide dollars over households, 394.99, do not fit the table's per-household figure, 394; "
        "not named in the parser, nothing nulled; open the report before trusting the month's dollars"]
    assert _one(rows, FULTON, "benefits_usd", "2024-12").value == 28858351 and _one(rows, FULTON, "benefits_usd", "2024-12").flags == ()
    # Printing 395 instead, it fits, and the parse says every month does.
    said = []
    assert _with_rows(monkeypatch, _set_figure((2024, "December"), 395), log=said.append) == rows
    assert [line for line in said if "per-household" in line] == [
        "ga querydata: every month from 2019-10 outside the named pairs fits the per-household figure"]
    # Another month that misses, June 2025 printing 300, is reported beside it, and nothing is nulled.
    said = []
    assert _with_rows(monkeypatch, _set_figure((2025, "June"), 300), log=said.append) == rows
    assert [line.split(":")[0] for line in said if "per-household" in line] == ["ga querydata 2024-12", "ga querydata 2025-06"]
    # An unrounded month just over a cent off, June 2025's "380.64462925837506" printed as "380.65463",
    # is reported; half a dollar would have let it pass.
    said = []
    assert _with_rows(monkeypatch, _set_figure((2025, "June"), "380.65463"), log=said.append) == rows
    assert [line.split(":")[0] for line in said if "per-household" in line] == ["ga querydata 2024-12", "ga querydata 2025-06"]
    # A month before the first month is not checked: September 2019 printing 1 adds nothing.
    said = []
    assert _with_rows(monkeypatch, _set_figure((2019, "September"), 1), log=said.append) == rows
    assert [line.split(":")[0] for line in said if "per-household" in line] == ["ga querydata 2024-12"]


def test_refuses_an_incomplete_result_and_columns_other_than_the_querys(table_doc):
    with pytest.raises(ParseError, match="incomplete"):
        _parse(_changed(table_doc, lambda dm, ds, data: ds.__setitem__("IC", False)))

    def renamed(dm, ds, data):
        select = next(s for s in data["descriptor"]["Select"] if s["Name"] == "households")
        select["Name"] = "cases"

    with pytest.raises(ParseError, match=r"columns \['cases'\] are not among"):
        _parse(_changed(table_doc, renamed))

    def dropped(dm, ds, data):  # the last column, `rows`, leaves the schema and the one row that states it
        assert dm[0]["S"][-1]["N"] == "M9" and all(r.get("R", 0) >> 15 & 1 for r in dm[1:])
        dm[0]["S"].pop()
        dm[0]["C"].pop()

    with pytest.raises(ParseError, match="row 0: columns .* expected"):
        _parse(_changed(table_doc, dropped))


# --- the fetcher ---------------------------------------------------------------------------------

KEY = "1782dfd3-5e9d-4a0f-876b-734ddc29e6b1"
MODEL_ID = 335716


def _page(*keys: str) -> str:
    frames = "".join(
        '<iframe src="https://app.powerbigov.us/view?r={}" allowFullScreen="true" title="OFI OIG Data Source">'.format(
            base64.b64encode(json.dumps({"k": k, "t": "512da10d-071b-4b94-8abc-9ec4044d1516"}).encode()).decode().rstrip("="))
        for k in keys)
    return f"<html><body><h1>Office of Family Independence</h1>{frames}</body></html>"


def _schema(drop: tuple[str, str] | None = None) -> bytes:
    tables = {TABLE: [c for c, _ in GROUP_COLUMNS + SUM_COLUMNS] + ["Column15"], CARD_TABLE: ["CURRENT_QUARTER_UPDATE"], "trans_county_dim": ["COUNTY_NAME"]}
    if drop:
        tables[drop[0]].remove(drop[1])
    return json.dumps({"schemas": [{"modelId": MODEL_ID, "schema": {"Entities": [{"Name": t, "Properties": [{"Name": c} for c in cols]} for t, cols in tables.items()]}}]}).encode()


class Report:
    """The DHS page and the Power BI API, answering from the archived table and card."""

    def __init__(self, table: bytes | None = None, card: bytes | None = None, refuse: str | None = None):
        self.table = table or TABLE_FILE.read_bytes()
        self.card = card or CARD_FILE.read_bytes()
        self.refuse = refuse  # a URL prefix answered 403
        self.requested: list[httpx.Request] = []

    def handler(self, req: httpx.Request) -> httpx.Response:
        self.requested.append(req)
        url = str(req.url)
        if self.refuse and url.startswith(self.refuse):
            return httpx.Response(403)
        if url == PAGE_URL:
            return httpx.Response(200, text=_page(KEY), headers={"content-type": "text/html; charset=utf-8"})
        if req.headers.get("x-powerbi-resourcekey") != KEY:
            return httpx.Response(401)
        if url == report_url(KEY) and req.method == "GET":
            return httpx.Response(200, json={"models": [{"id": MODEL_ID, "LastRefreshTime": "2026-11-02T17:30:28.63"}], "exploration": {}})
        if url == SCHEMA_URL and req.method == "POST":
            assert json.loads(req.content) == {"modelIds": [MODEL_ID], "userPreferredLocale": "en-US"}
            return httpx.Response(200, content=_schema())
        if url == QUERY_URL and req.method == "POST":
            body = json.loads(req.content)
            assert body["modelId"] == MODEL_ID
            entity = body["queries"][0]["Query"]["Commands"][0]["SemanticQueryDataShapeCommand"]["Query"]["From"][0]["Entity"]
            return httpx.Response(200, content=self.table if entity == TABLE else self.card, headers={"content-type": "text/plain; charset=utf-8"})
        return httpx.Response(404)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler))


def _fetch(raw, server, date=dt.date(2026, 12, 4)):
    return fetch_ga(raw_dir=raw, fetch_date=date, client=server.client(), pause=0, wait=0)


def _later(data: bytes) -> bytes:
    """The same response as a later pull would carry it: another job id and timestamp, the same data."""
    doc = json.loads(data)
    doc["jobIds"] = ["00000000-0000-0000-0000-000000000000"]
    doc["results"][0]["jobId"] = doc["jobIds"][0]
    doc["results"][0]["result"]["data"]["timestamp"] = "2026-12-11T12:00:00.000Z"
    return json.dumps(doc).encode()


def test_resource_key_from_the_page():
    assert resource_key(_page(KEY)) == KEY
    assert resource_key(_page(KEY, KEY)) == KEY  # the same report embedded twice is one report
    with pytest.raises(RefusedBytes, match="0 app.powerbigov.us/view iframes"):
        resource_key("<html><iframe src='https://www.youtube.com/embed/x'></iframe></html>")
    with pytest.raises(RefusedBytes, match="2 app.powerbigov.us/view iframes"):
        resource_key(_page(KEY, "2d23b1c7-0000-4000-8000-000000000000"))
    with pytest.raises(RefusedBytes, match="not base64 JSON with a key"):
        resource_key('<iframe src="https://app.powerbigov.us/view?r=bm90IGpzb24">')
    with pytest.raises(RefusedBytes, match="not a UUID"):
        resource_key(_page("../../admin"))


def test_model_id_and_refresh_time():
    assert model(json.dumps({"models": [{"id": 335716, "LastRefreshTime": "2026-11-02T17:30:28.63"}]}).encode()) == (335716, "2026-11-02T17:30:28.63")
    with pytest.raises(RefusedBytes, match="2 models"):
        model(json.dumps({"models": [{"id": 1, "LastRefreshTime": "x"}, {"id": 2, "LastRefreshTime": "y"}]}).encode())
    with pytest.raises(RefusedBytes, match="not a modelsAndExploration response"):
        model(b"<html>Sign in</html>")
    with pytest.raises(RefusedBytes, match="model id '335716'"):
        model(json.dumps({"models": [{"id": "335716", "LastRefreshTime": "x"}]}).encode())


def test_schema_must_hold_the_table_and_every_column_queried():
    require_columns(_schema())
    with pytest.raises(RefusedBytes, match=r"SRC_TRANS_OFI_SNAP_FS_CASES has no column \['Issuance'\]"):
        require_columns(_schema(drop=(TABLE, "Issuance")))
    with pytest.raises(RefusedBytes, match=r"has no column \['SNAP Renewals Received'\]"):
        require_columns(_schema(drop=(TABLE, "SNAP Renewals Received")))
    with pytest.raises(RefusedBytes, match=r"has no column \['CURRENT_QUARTER_UPDATE'\]"):
        require_columns(_schema(drop=(CARD_TABLE, "CURRENT_QUARTER_UPDATE")))
    renamed = _schema().replace(TABLE.encode(), b"SRC_TRANS_OFI_SNAP_CASES_V2")
    with pytest.raises(RefusedBytes, match="the model has no table SRC_TRANS_OFI_SNAP_FS_CASES"):
        require_columns(renamed)
    with pytest.raises(RefusedBytes, match="not a conceptual schema"):
        require_columns(b"{}")


def test_table_query_asks_for_every_named_column_once_per_county_month():
    command = table_body(MODEL_ID)["queries"][0]["Query"]["Commands"][0]["SemanticQueryDataShapeCommand"]
    select = command["Query"]["Select"]
    assert [s["Name"] for s in select] == list(SELECT_NAMES) and len(SELECT_NAMES) == 16
    assert [s["Column"]["Property"] for s in select[:6]] == ["COUNTY", "SFY", "Year", "SFY Qtr", "Month", "MonthYear"]
    sums = {s["Name"]: (s["Aggregation"]["Expression"]["Column"]["Property"], s["Aggregation"]["Function"]) for s in select[6:]}
    assert sums["households"] == ("CountOfCase_Ct", 0) and sums["benefits_usd"] == ("Issuance", 0)
    # The six applications and renewals columns are kept in every vintage, though nothing parses them.
    assert [sums[n][0] for n in SELECT_NAMES[9:15]] == [
        "SNAP Approved", "SNAP Denied", "SNAP Processed", "SNAP Renewals Approved", "SNAP Renewals Terminated", "SNAP Renewals Received"]
    assert sums["rows"] == ("COUNTY", 5)  # a count of the table's rows behind each county-month
    assert command["Query"]["From"] == [{"Name": "t", "Entity": TABLE, "Type": 0}]
    assert command["Binding"]["Primary"]["Groupings"] == [{"Projections": list(range(16))}]
    assert command["Binding"]["DataReduction"]["Primary"]["Window"]["Count"] == WINDOW > 16536


def test_card_and_table_on_the_archived_responses():
    # The card's file reads ..."DM0":[{"S":[{"N":"G0","T":1}],"G0":"2026 Q4"}]...
    assert updated_as_of(CARD_FILE.read_bytes()) == "2026 Q4"
    with pytest.raises(RefusedBytes, match="not a one-value querydata result"):
        updated_as_of(TABLE_FILE.read_bytes())
    decoded = table_rows(TABLE_FILE.read_bytes())
    assert len(decoded) == 16536  # 159 counties, 104 months
    # The applications and renewals columns of Appling, July 2025, as the file has them:
    # {"C":[10,202601,1690,621953,381,68,47,115,28,23,51],"R":32783}.
    appling = next(r for r in decoded if (r["county"], r["year"], r["month"]) == ("Appling", 2025, "July"))
    assert [appling[n] for n in SELECT_NAMES[9:15]] == [68, 47, 115, 28, 23, 51]
    with pytest.raises(RefusedBytes, match=r"no results\[0\].result.data"):
        table_rows(b'{"error": {"code": "TokenExpired"}}')
    with pytest.raises(RefusedBytes, match="not a querydata result"):
        table_rows(b"<html>Sign in</html>")
    with pytest.raises(RefusedBytes, match="columns .* are not among"):
        table_rows(CARD_FILE.read_bytes())


def test_refuses_an_empty_table_and_a_card_that_is_not_one_complete_text_value(table_doc):
    with pytest.raises(RefusedBytes, match="no rows"):
        table_rows(_changed(table_doc, lambda dm, ds, data: dm.clear()))
    card = json.loads(CARD_FILE.read_bytes())
    data = card["results"][0]["result"]["data"]

    def edited(change) -> bytes:
        doc = copy.deepcopy(card)
        change(doc["results"][0]["result"]["data"])
        return json.dumps(doc).encode()

    assert data["dsr"]["DS"][0]["PH"][0]["DM0"][0]["G0"] == "2026 Q4"
    with pytest.raises(RefusedBytes, match="expected one complete current_quarter_update text value"):
        updated_as_of(edited(lambda d: d["dsr"]["DS"][0].__setitem__("IC", False)))
    with pytest.raises(RefusedBytes, match="expected one complete current_quarter_update text value, got 20264"):
        updated_as_of(edited(lambda d: d["dsr"]["DS"][0]["PH"][0]["DM0"][0].__setitem__("G0", 20264)))
    with pytest.raises(RefusedBytes, match="for 'something_else'"):
        updated_as_of(edited(lambda d: d["descriptor"]["Select"][0].__setitem__("Name", "something_else")))
    with pytest.raises(RefusedBytes, match="not a one-value querydata result"):
        updated_as_of(edited(lambda d: d["dsr"]["DS"][0]["PH"][0]["DM0"].append({"G0": "2027 Q1"})))


def test_fingerprint_sees_the_data_and_not_the_job(table_doc):
    table, card = TABLE_FILE.read_bytes(), CARD_FILE.read_bytes()
    assert _later(table) != table
    assert fingerprint(_later(table), _later(card)) == fingerprint(table, card)
    bumped = _changed(table_doc, lambda dm, ds, data: dm[APPLING_DEC_2017]["C"].__setitem__(9, 17))  # SNAP Approved, 16 -> 17
    assert fingerprint(bumped, card) != fingerprint(table, card)
    assert fingerprint(table, card.replace(b"2026 Q4", b"2027 Q1")) != fingerprint(table, card)


def test_capture_archives_five_responses_under_the_projects_agent(tmp_path):
    raw = tmp_path / "data" / "raw"
    server = Report()
    recs = _fetch(raw, server)
    assert [(r.method, str(r.url)) for r in server.requested] == [
        ("GET", PAGE_URL), ("GET", report_url(KEY)), ("POST", SCHEMA_URL), ("POST", QUERY_URL), ("POST", QUERY_URL)]
    assert all(r.headers["user-agent"] == USER_AGENT for r in server.requested)
    assert [r.url for r in recs] == [PAGE_URL, report_url(KEY), schema_url(MODEL_ID), CARD_URL, TABLE_URL]
    day = raw / "ga" / "2026-12-04"
    assert sorted(p.name for p in day.iterdir()) == sorted([
        "division-family-children-services-office-family-independence.html", "modelsAndExploration.json", "conceptualschema.json",
        "querydata_SHAREPOINT_COMMON_QUARTER_UPD.json", "querydata_SRC_TRANS_OFI_SNAP_FS_CASES.json"])
    assert (day / "querydata_SRC_TRANS_OFI_SNAP_FS_CASES.json").read_bytes() == TABLE_FILE.read_bytes()  # as served
    assert all(r.stored and r.status == 200 and r.user_agent == USER_AGENT for r in recs)
    log = read_log(raw / "fetch_log.jsonl")
    assert len(log) == 5 and table_record(log, None).path.endswith("querydata_SRC_TRANS_OFI_SNAP_FS_CASES.json")


def test_unchanged_table_stores_nothing_and_a_change_is_captured(tmp_path, table_doc):
    raw = tmp_path / "data" / "raw"
    _fetch(raw, Report())
    # A week on: new job ids and timestamps, the same rows.
    assert _fetch(raw, Report(table=_later(TABLE_FILE.read_bytes()), card=_later(CARD_FILE.read_bytes())), date=dt.date(2026, 12, 11)) == []
    assert not (raw / "ga" / "2026-12-11").exists()
    assert len(read_log(raw / "fetch_log.jsonl")) == 5
    # One county-month revised: the capture is stored, the unchanged files logged against their first copy.
    revised = _changed(table_doc, lambda dm, ds, data: dm[WORTH_MAY_2026]["C"].__setitem__(2, 1858))
    recs = _fetch(raw, Report(table=revised), date=dt.date(2026, 12, 18))
    assert [r.stored for r in recs] == [False, False, False, False, True]
    assert sorted(p.name for p in (raw / "ga" / "2026-12-18").iterdir()) == ["querydata_SRC_TRANS_OFI_SNAP_FS_CASES.json"]
    log = read_log(raw / "fetch_log.jsonl")
    assert table_record(log, None).fetch_date == "2026-12-18" and table_record(log, "2026-12-04").fetch_date == "2026-12-04"
    assert table_record(log, "2026-12-11") is None
    # And the capture after it is compared with the revised table, not the first.
    assert _fetch(raw, Report(table=_later(revised)), date=dt.date(2026, 12, 25)) == []
    # A new quarter on the card alone is a change too.
    recs = _fetch(raw, Report(table=revised, card=CARD_FILE.read_bytes().replace(b"2026 Q4", b"2027 Q1")), date=dt.date(2027, 1, 4))
    assert [r.stored for r in recs] == [False, False, False, True, False]


def test_fingerprint_does_not_depend_on_the_order_of_the_rows(monkeypatch):
    # The response's own row order cannot be shuffled without breaking its repeat bits, so the decoded
    # rows are reversed on their way into the fingerprint.
    table, card = TABLE_FILE.read_bytes(), CARD_FILE.read_bytes()
    before = fingerprint(table, card)
    decode = fetch_ga_module.table_rows
    monkeypatch.setattr(fetch_ga_module, "table_rows", lambda data, label="ga querydata": decode(data, label)[::-1])
    assert fingerprint(table, card) == before


def _without_rows_column(table_doc) -> bytes:
    """The fixture as a query without `rows` would have returned it: the column gone from the descriptor,
    the schema and the one row that states it (every other row carries it from the row above)."""
    def drop(dm, ds, data):
        assert dm[0]["S"][-1]["N"] == "M9" and data["descriptor"]["Select"][-1]["Name"] == "rows"
        dm[0]["S"].pop()
        dm[0]["C"].pop()
        data["descriptor"]["Select"].pop()

    return _changed(table_doc, drop)


def test_a_change_to_the_querys_columns_stores_the_capture_and_says_so(tmp_path, table_doc):
    raw = tmp_path / "data" / "raw"
    # The last capture was asked for without `rows`; today's query adds it. The rows are not compared
    # (the old ones have no `rows` key): the capture is stored, and the table's log line says why.
    _fetch(raw, Report(table=_without_rows_column(table_doc)))
    said = []
    recs = fetch_ga(raw_dir=raw, fetch_date=dt.date(2026, 12, 11), client=Report().client(), pause=0, wait=0, log=said.append)
    assert [r.stored for r in recs] == [False, False, False, False, True]
    note = "the query's columns changed since the last capture (added ['rows'], taken out none); stored without comparing rows"
    assert recs[-1].note == note and all(r.note is None for r in recs[:-1])
    assert read_log(raw / "fetch_log.jsonl")[-1].note == note
    assert any(note in line for line in said)
    # The week after, the two captures share the query, and an unchanged table stores nothing.
    assert _fetch(raw, Report(table=_later(TABLE_FILE.read_bytes())), date=dt.date(2026, 12, 18)) == []


def test_a_column_taken_out_of_the_query_or_an_unreadable_capture_is_stored_and_named(tmp_path, table_doc):
    raw = tmp_path / "data" / "raw"
    # The last capture named a column today's query no longer asks for: decoding it would be refused.
    def renamed(dm, ds, data):
        next(s for s in data["descriptor"]["Select"] if s["Name"] == "snap_denied")["Name"] = "snap_denied_old"

    old = _changed(table_doc, renamed)
    for url, data, name in ((CARD_URL, CARD_FILE.read_bytes(), "card.json"), (TABLE_URL, old, "table.json")):
        archive_bytes("ga", url, data, raw_dir=raw, fetch_date=dt.date(2026, 11, 27), filename=name, status=200)
    recs = _fetch(raw, Report())
    assert recs[-1].stored and recs[-1].note == (
        "the query's columns changed since the last capture (added ['snap_denied'], taken out ['snap_denied_old']); "
        "stored without comparing rows")
    # A last capture whose table has no descriptor at all is not compared either.
    raw2 = tmp_path / "other" / "data" / "raw"
    for url, data, name in ((CARD_URL, CARD_FILE.read_bytes(), "card.json"), (TABLE_URL, b'{"results": []}', "table.json")):
        archive_bytes("ga", url, data, raw_dir=raw2, fetch_date=dt.date(2026, 11, 27), filename=name, status=200)
    recs = _fetch(raw2, Report())
    assert recs[-1].stored and recs[-1].note.startswith("the last capture's query columns could not be read")


def test_same_day_rerun_asks_nothing(tmp_path):
    raw = tmp_path / "data" / "raw"
    _fetch(raw, Report())
    server = Report(card=CARD_FILE.read_bytes().replace(b"2026 Q4", b"2027 Q1"))
    assert _fetch(raw, server) == []
    assert server.requested == []


@pytest.mark.parametrize("refused", [PAGE_URL, fetch_ga_module.API_HOST])
def test_a_refusal_is_raised_and_no_other_agent_is_tried(tmp_path, refused):
    raw = tmp_path / "data" / "raw"
    server = Report(refuse=refused)
    with pytest.raises(httpx.HTTPStatusError, match="403"):
        _fetch(raw, server)
    assert sum(str(r.url).startswith(refused) for r in server.requested) == 1
    assert {r.headers["user-agent"] for r in server.requested} == {USER_AGENT}
    assert not raw.exists()


def test_a_bad_response_archives_nothing(tmp_path, table_doc):
    raw = tmp_path / "data" / "raw"
    cut = _changed(table_doc, lambda dm, ds, data: ds.__setitem__("IC", False))
    with pytest.raises(RefusedBytes, match="incomplete"):
        _fetch(raw, Report(table=cut))
    assert not raw.exists()


def test_a_gateway_error_is_retried(tmp_path):
    raw = tmp_path / "data" / "raw"
    server = Report()
    inner, failed = server.handler, []

    def flaky(req):
        if str(req.url) == QUERY_URL and not failed:
            failed.append(req)
            return httpx.Response(503)
        return inner(req)

    server.handler = flaky
    assert len(_fetch(raw, server)) == 5
