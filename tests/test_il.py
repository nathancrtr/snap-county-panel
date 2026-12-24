import json
from pathlib import Path

import pytest

from snap_panel.crosswalk.il import CONSOLIDATED, LOCATOR_DISAGREES, OFFICES, CrosswalkError, check_against_locator, check_crosswalk, locator_offices
from snap_panel.fetch.il import discover_months, discover_years, month_filename
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.il import COOK_UNIT_ID, SPECIALTY_UNIT_ID, STATE_UNIT_ID, name_matches, parse_month_pages

FIX = Path(__file__).parent / "fixtures"
IL = FIX / "il"
COUNTIES = FIX / "census" / "national_county2020_il.txt"
JAN_2023 = IL / "2023-01_item-149852.html"
JUL_2025 = IL / "2025-07_item-174387.html"
JUN_2026 = IL / "2026-06_item-179702.html"


def _page(path: Path, data: bytes | None = None, label: str | None = None):
    meta = json.loads(path.with_suffix(".json").read_text())
    return (path.read_bytes() if data is None else data, meta["fetch_date"], meta["raw_sha256"], label or path.name[:7], path.name)


def _parse(*pages):
    return parse_month_pages(list(pages), county_codes_path=COUNTIES)


def _one(rows, unit, measure, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _mangle(path: Path, old: str, new: str, count: int = 1) -> bytes:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) >= count, old
    return text.replace(old, new, count).encode("utf-8")


@pytest.fixture(scope="module")
def jul():
    return _parse(_page(JUL_2025))


@pytest.fixture(scope="module")
def jan():
    return _parse(_page(JAN_2023))


def test_july_2025_cells(jul):
    # Read by eye from the July 2025 page's first table ("SNAP Cases and Persons July 2025").
    m = "2025-07"
    # TOTAL STATE row: 1,040,717 households, 1,887,917 persons (the figures in docs/sources/il.md).
    assert _one(jul, STATE_UNIT_ID, "households", m).value == 1040717
    assert _one(jul, STATE_UNIT_ID, "persons", m).value == 1887917
    # First office row: 010 Adams County FCRC, 7,896 and 14,745.
    assert _one(jul, "il:010", "households", m).value == 7896
    assert _one(jul, "il:010", "persons", m).value == 14745
    # COOK COUNTY row: 500,867 and 864,721.
    assert _one(jul, COOK_UNIT_ID, "households", m).value == 500867
    assert _one(jul, COOK_UNIT_ID, "persons", m).value == 864721
    # SPECIALTY OFFICES row: 8,818 and 18,008.
    assert _one(jul, SPECIALTY_UNIT_ID, "persons", m).value == 18008
    # Last office row: 115 Madison County East Alton FCRC, 11,286 and 20,255.
    assert _one(jul, "il:115", "households", m).value == 11286
    assert _one(jul, "il:115", "persons", m).value == 20255
    # 111 "St. Claire County FCRC" (IDHS's spelling): 25,985 households.
    assert _one(jul, "il:111", "households", m).value == 25985
    assert _one(jul, "il:111", "households", m).source_unit_name == "St. Claire County FCRC"


def test_july_2025_units_and_geography(jul):
    units = {r.source_unit_id for r in jul}
    assert len(units) == 53 + 3  # offices, Cook, specialty, state
    assert len(jul) == len(units) * 2
    check_unique(jul)
    assert _one(jul, "il:111", "persons", "2025-07").county_fips == "17163"  # St. Clair alone
    assert _one(jul, "il:114", "persons", "2025-07").county_fips == "17089"  # Elgin: part of Kane
    assert _one(jul, "il:065", "persons", "2025-07").county_fips == "17119"  # Granite City: part of Madison
    assert _one(jul, "il:053", "persons", "2025-07").county_fips is None  # Aurora: Kane and Kendall
    assert _one(jul, "il:024", "persons", "2025-07").county_fips is None  # Mid Illinois: eight counties
    assert _one(jul, COOK_UNIT_ID, "persons", "2025-07").county_fips == "17031"
    assert _one(jul, SPECIALTY_UNIT_ID, "persons", "2025-07").county_fips is None
    assert all(r.state_fips == "17" and r.source_id == "il" for r in jul)


def test_july_2025_state_total_and_series_break(jul):
    st = [r for r in jul if r.source_unit_id == STATE_UNIT_ID]
    assert all(r.flags == ("state_total", "series_break") and r.county_fips is None for r in st)
    # DOWNSTATE 1,005,188 + COOK COUNTY 864,721 + SPECIALTY OFFICES 18,008 persons, from the page.
    units = sum(r.value for r in jul if r.measure == "persons" and r.source_unit_id != STATE_UNIT_ID)
    assert units == 1005188 + 864721 + 18008 == 1887917
    # July 2025 is the first month with a SPECIALTY OFFICES row: every unit carries series_break.
    assert all(r.flags == ("series_break",) for r in jul if r.source_unit_id != STATE_UNIT_ID)


def test_january_2023_old_layout(jan):
    # Read by eye from the January 2023 page: short names, "-" in the summary rows' name cells, no SPECIALTY OFFICES row.
    m = "2023-01"
    assert _one(jan, "il:010", "households", m).value == 8679  # 010 Adams
    assert _one(jan, "il:109", "persons", m).value == 77637  # 109 Winnebago
    assert _one(jan, "il:114", "persons", m).value == 39572  # 114 Kane - Elgin
    assert _one(jan, "il:114", "persons", m).source_unit_name == "Kane - Elgin"
    assert _one(jan, COOK_UNIT_ID, "households", m).value == 547712
    assert _one(jan, STATE_UNIT_ID, "persons", m).value == 2058605
    spec = _one(jan, SPECIALTY_UNIT_ID, "persons", m)
    assert spec.value is None and spec.flags == ("not_reported",)
    # TOTAL STATE is DOWNSTATE 1,092,442 + COOK COUNTY 966,163 in this month.
    assert _one(jan, STATE_UNIT_ID, "persons", m).flags == ("state_total",)


def test_misspelled_names_keep_their_office():
    rows = _parse(_page(JUN_2026))
    # June 2026, read by eye: 065 "Madions County Granite City FCRC" 8,447 households; 111 "St. Clari County FCRC" 38,566 persons.
    assert _one(rows, "il:065", "households", "2026-06").value == 8447
    assert _one(rows, "il:111", "persons", "2026-06").value == 38566
    assert _one(rows, STATE_UNIT_ID, "households", "2026-06").value == 830342
    assert _one(rows, SPECIALTY_UNIT_ID, "persons", "2026-06").value == 17900
    assert all(r.flags == () for r in rows if r.source_unit_id != STATE_UNIT_ID)


def test_name_check_tells_similar_offices_apart():
    assert name_matches("Madions County Granite City FCRC", "065")
    assert name_matches("St. Clari County FCRC", "111")
    assert not name_matches("Mason County FCRC", "063")  # Macon's number with Mason's name


def test_swapped_office_numbers_rejected():
    data = _mangle(JUN_2026, '<th scope="row">063</th>\n<td>Macon County FCRC</td>', '<th scope="row">063</th>\n<td>Mason County FCRC</td>')
    with pytest.raises(ParseError, match="does not look like office 063"):
        _parse(_page(JUN_2026, data))


def test_moved_column_rejected():
    data = _mangle(JUL_2025, "<strong>Households</strong>", "<strong>Persons</strong>")
    with pytest.raises(ParseError, match="column header changed"):
        _parse(_page(JUL_2025, data))


def test_non_integer_count_rejected():
    data = _mangle(JUL_2025, "<td>7,896</td>", "<td>7,89G</td>")
    with pytest.raises(ParseError, match="not a count: '7,89G'"):
        _parse(_page(JUL_2025, data))


def test_missing_office_row_rejected():
    # Drop 010 Adams: DOWNSTATE no longer equals the sum of the office rows.
    data = _mangle(JUL_2025, '<tr>\n<th scope="row">010</th>\n<td>Adams County FCRC</td>\n<td>7,896</td>\n<td>14,745</td>\n</tr>', "")
    with pytest.raises(ParseError, match="DOWNSTATE"):
        _parse(_page(JUL_2025, data))


def test_row_printed_twice_rejected():
    # An office with no cases twice, so that DOWNSTATE is still the sum of the office rows; and the Cook County row twice.
    adams = '<tr>\n<th scope="row">010</th>\n<td>Adams County FCRC</td>\n<td>7,896</td>\n<td>14,745</td>\n</tr>'
    empty = adams.replace("7,896", "0").replace("14,745", "0")
    with pytest.raises(ParseError, match="row '010': office appears twice"):
        _parse(_page(JUL_2025, _mangle(JUL_2025, adams, empty + adams)))
    text = JUL_2025.read_text(encoding="utf-8")
    cook = text[text.rindex("<tr>", 0, text.index("COOK COUNTY</th>")) :]
    cook = cook[: cook.index("</tr>") + len("</tr>")]
    with pytest.raises(ParseError, match="row 'COOK COUNTY': appears twice"):
        _parse(_page(JUL_2025, _mangle(JUL_2025, cook, cook + cook)))


def test_consolidation_table_short_of_an_office_rejected():
    data = _mangle(JUL_2025, '<tr>\n<th scope="row">011</th>\n<td>Alexander</td>\n<td>Pulaski</td>\n</tr>', "")
    with pytest.raises(ParseError, match=r"consolidated-offices table lacks \['011'\]"):
        _parse(_page(JUL_2025, data))


def test_unknown_office_rejected():
    data = _mangle(JUL_2025, '<th scope="row">010</th>', '<th scope="row">012</th>')
    with pytest.raises(ParseError, match="012.*not in crosswalk"):
        _parse(_page(JUL_2025, data))


def test_unknown_summary_row_rejected():
    data = _mangle(JUL_2025, '<th scope="row">SPECIALTY OFFICES</th>', '<th scope="row">OTHER OFFICES</th>')
    with pytest.raises(ParseError, match="OTHER OFFICES"):
        _parse(_page(JUL_2025, data))


def test_consolidation_change_rejected():
    # Alexander moved from Pulaski to Union in the consolidated-offices table.
    data = _mangle(JUL_2025, "<td>Alexander</td>\n<td>Pulaski</td>", "<td>Alexander</td>\n<td>Union</td>")
    with pytest.raises(ParseError, match="Alexander consolidated with 'Union'"):
        _parse(_page(JUL_2025, data))


def test_consolidation_row_of_another_shape_rejected():
    # Alexander's row without the office it was consolidated with, as a cell IDHS merged or left out would leave it.
    data = _mangle(JUL_2025, "<td>Alexander</td>\n<td>Pulaski</td>", "<td>Alexander</td>")
    with pytest.raises(ParseError, match=r"consolidated-offices row \['011', 'Alexander'\] is not"):
        _parse(_page(JUL_2025, data))


def test_specialty_row_before_the_break_rejected():
    # A SPECIALTY OFFICES row in January 2023 would mean IDHS revised the old pages.
    total = '<tr>\n<th scope="row"><strong>TOTAL STATE</strong></th>'
    data = _mangle(JAN_2023, total, '<tr>\n<th scope="row">SPECIALTY OFFICES</th>\n<td>-</td>\n<td>0</td>\n<td>0</td>\n</tr>\n' + total)
    with pytest.raises(ParseError, match="SPECIALTY OFFICES row present in 2023-01"):
        _parse(_page(JAN_2023, data))


def test_specialty_row_missing_after_the_break_rejected():
    data = _mangle(JUN_2026, '<tr>\n<th scope="row">SPECIALTY OFFICES</th>\n<td></td>\n<td>7,432</td>\n<td>17,900</td>\n</tr>', "")
    with pytest.raises(ParseError, match="SPECIALTY OFFICES row missing in 2026-06"):
        _parse(_page(JUN_2026, data))


def test_month_label_must_match_heading():
    with pytest.raises(ParseError, match="labeled 2025-08"):
        _parse(_page(JUL_2025, label="2025-08"))


def test_month_gap_rejected():
    with pytest.raises(ParseError, match="from 2023-01 to 2025-07"):
        _parse(_page(JAN_2023), _page(JUL_2025))


def test_months_before_first_month_skipped():
    assert parse_month_pages([_page(JAN_2023)], first_month="2023-02", county_codes_path=COUNTIES) == []


def test_crosswalk_covers_every_county():
    check_crosswalk(COUNTIES)
    members = [f for o in OFFICES.values() for f in o.member_county_fips]
    # 101 counties outside Cook; Kane and Madison are each served by two offices.
    assert len(set(members)) == 101 and len(members) == 103
    assert sum(o.county_fips is not None for o in OFFICES.values()) == 21
    assert len(CONSOLIDATED) == 31


def test_a_census_list_one_county_short_is_refused(tmp_path):
    short = tmp_path / "il.txt"
    short.write_text("".join(l for l in COUNTIES.read_text().splitlines(True) if "|Pope County|" not in l))
    with pytest.raises(CrosswalkError, match="Census lists 101 Illinois counties, expected 102"):
        check_crosswalk(short)


def test_a_county_no_office_serves_is_refused(monkeypatch):
    # Adams and Pike Counties are served by office 010 alone.
    from snap_panel.crosswalk import il

    monkeypatch.setattr(il, "OFFICES", {k: v for k, v in OFFICES.items() if k != "010"})
    with pytest.raises(CrosswalkError, match=r"counties served by no office: \['Adams'"):
        check_crosswalk(COUNTIES)


def test_locator_pages_agree_with_crosswalk():
    pages = {p.stem: p.read_text(encoding="utf-8") for p in IL.glob("office-locator_*.html")}
    got = check_against_locator(list(pages.values()))
    # Read on each page: Clark's only FCRC is "Mid-Illinois" (Charleston); Kane lists Aurora and Elgin;
    # Montgomery's entry lacks the "IDHS " prefix; Pope lists Saline (Harrisburg), not Massac.
    assert got["Clark"] == ["024"]
    assert got["Kane"] == ["053", "114"]
    assert got["Montgomery"] == ["076"]
    assert got["Pope"] == list(LOCATOR_DISAGREES["Pope"]) == ["090"]
    assert got["Bond"] == ["115"]
    assert "Pope" in OFFICES["069"].counties
    assert locator_offices(pages["office-locator_Clark"]) == ("Clark", ["Mid-Illinois"])


def test_locator_disagreement_is_caught():
    page = (IL / "office-locator_Clark.html").read_text(encoding="utf-8").replace("Resource Center in Mid-Illinois", "Resource Center in Crawford County")
    with pytest.raises(Exception, match="Clark from \\['025'\\]"):
        check_against_locator([page])


def test_discovery_from_archived_pages():
    years = discover_years((IL / "index.html").read_text(encoding="utf-8"))
    assert list(years) == [2023, 2024, 2025, 2026]
    assert years[2025] == "https://www.dhs.state.il.us/page.aspx?item=171902"
    m23 = discover_months((IL / "snap-data-2023.html").read_text(encoding="utf-8"), 2023, years[2023])
    # The 2023 page links February as "February 2023- Snap Data by Servicing Office" (item 150419).
    assert len(m23) == 12 and m23["2023-02"] == "https://www.dhs.state.il.us/page.aspx?item=150419"
    # The 2024 page links February twice, once as page.aspx?item=163479 and once as ?item=163479.
    m24 = discover_months((IL / "snap-data-2024.html").read_text(encoding="utf-8"), 2024, years[2024])
    assert len(m24) == 12 and m24["2024-02"].endswith("item=163479")
    assert month_filename("2024-02", m24["2024-02"]) == "2024-02_item-163479.html"
