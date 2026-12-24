import io
import json
import statistics
from pathlib import Path

import openpyxl
import pytest

from snap_panel import cli
from snap_panel.crosswalk.mn import CrosswalkError, build_mn_crosswalk, fips_for_code
from snap_panel.fetch.mn import LANDING_URL, check_import, discover_workbooks, url_for_import, workbook_year
from snap_panel.parse import mn
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.mn import parse_archived, parse_workbook

FIX = Path(__file__).parent / "fixtures" / "mn"
COUNTIES = Path(__file__).parent / "fixtures" / "census" / "national_county2020_mn.txt"
Y2023 = FIX / "snap-cy2023-1223v3_tcm1053-606518.xlsx"
Y2024 = FIX / "snap-cy2024v2_tcm1053-718684.xlsx"
Y2025 = FIX / "snap-cy2025_tcm1053-725257.xlsx"
Y2026 = FIX / "snap-cy2026-0326_tcm1053-742429.xlsx"


def _meta(path: Path) -> dict:
    return json.loads(path.with_suffix(".json").read_text())


def _parse(path: Path):
    m = _meta(path)
    return parse_archived(path, vintage=m["fetch_date"], raw_sha256=m["raw_sha256"], county_codes_path=COUNTIES)


def _edited(path: Path, edits: dict[tuple[str, str], object]) -> bytes:
    wb = openpyxl.load_workbook(path, data_only=True)  # the Summary by Month cells are formulas; keep their cached values
    for (sheet, cell), value in edits.items():
        wb[sheet][cell] = value
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


@pytest.fixture(scope="module")
def y2025():
    return _parse(Y2025)


@pytest.fixture(scope="module")
def y2026():
    return _parse(Y2026)


def test_july_2025_cells(y2025):
    # snap-cy2025 sheet July, read by eye: row 5 AITKIN 746 1326 208075; row 6 ANOKA 10869 21764 3482388;
    # row 75 STEARNS 6051 13917 2252854.1; row 89 MILLE-LACS-BAND TRIBE 27 99 14268;
    # row 93 TOTAL 231053 436518 72517991.71.
    assert _one(y2025, "mn:1", "2025-07", "households").value == 746
    assert _one(y2025, "mn:1", "2025-07", "persons").value == 1326
    assert _one(y2025, "mn:1", "2025-07", "benefits_usd").value == 208075
    assert _one(y2025, "mn:2", "2025-07", "persons").value == 21764
    assert _one(y2025, "mn:73", "2025-07", "benefits_usd").value == 2252854
    assert _one(y2025, "mn:88", "2025-07", "persons").value == 99
    st = _one(y2025, "mn:state", "2025-07", "persons")
    assert (st.value, st.flags, st.county_fips, st.source_unit_name) == (436518, ("state_total", "includes_state_funded"), None, "TOTAL")
    assert _one(y2025, "mn:state", "2025-07", "benefits_usd").value == 72517992  # cents rounded half up
    assert _one(y2025, "mn:state", "2025-07", "households").value == 231053


def test_units_geography_and_flags(y2025):
    check_unique(y2025)
    units = {r.source_unit_id: (r.county_fips, r.source_unit_name) for r in y2025}
    assert len(units) == 87 + 2  # 87 DHS units, OTHER, TOTAL
    assert units["mn:1"] == ("27001", "AITKIN") and units["mn:87"] == ("27173", "YELLOW MEDICINE")
    assert units["mn:69"] == ("27137", "ST. LOUIS") and units["mn:37"] == ("27073", "LAC QUI PARLE")
    assert units["mn:74"] == (None, "MNPRAIRIE") and units["mn:61"] == (None, "WPHS")
    assert units["mn:93"] == (None, "RED LAKE INDIAN RESV") and units["mn:other"] == (None, "OTHER")
    assert "mn:20" not in units and "mn:26" not in units and "mn:81" not in units
    assert all("includes_state_funded" in r.flags for r in y2025)
    southwest = {"mn:41", "mn:51", "mn:59", "mn:64", "mn:67"}  # in doubt in some months, below
    assert all(r.flags == ("includes_state_funded",) for r in y2025 if r.source_unit_id not in ("mn:state", *southwest))
    assert sorted({r.month for r in y2025}) == [f"2025-{m:02d}" for m in range(1, 13)]
    assert len(y2025) == 89 * 12 * 3


def test_crosswalk_rule_and_members():
    cw = build_mn_crosswalk(COUNTIES)
    assert fips_for_code(1) == "27001" and fips_for_code(87) == "27173"
    assert cw["74"].member_county_fips == ("27039", "27147", "27161")  # Dodge, Steele, Waseca
    assert cw["61"].member_county_fips == ("27051", "27121")  # Grant, Pope
    assert cw["93"].kind == "tribe" and cw["93"].member_county_fips == ()
    assert list(cw)[:3] == ["1", "2", "3"] and list(cw)[-3:] == ["88", "92", "93"]


def test_unpublished_months_are_skipped(y2026):
    # snap-cy2026-0326: January to March have values; April to December are empty with TOTAL 0.
    assert sorted({r.month for r in y2026}) == ["2026-01", "2026-02", "2026-03"]
    assert _one(y2026, "mn:1", "2026-01", "persons").value == 1359  # row 5 AITKIN 759 1359 216941
    assert _one(y2026, "mn:state", "2026-03", "persons").value == 421422  # TOTAL 226055 421422 71310693.74
    assert _one(y2026, "mn:state", "2026-03", "benefits_usd").value == 71310694


def test_other_row_is_a_unit_inside_total():
    rows = _parse(Y2024)
    # December 2024 OTHER row (row 92): 3 3 649.
    assert _one(rows, "mn:other", "2024-12", "households").value == 3
    assert _one(rows, "mn:other", "2024-12", "benefits_usd").value == 649
    assert _one(rows, "mn:other", "2024-07", "households").value == 0
    assert not [r for r in rows if "component_mismatch" in r.flags]


def test_summary_sheet_must_agree_with_total():
    data = _edited(Y2026, {("Summary by Month", "C4"): 421423})  # March 2026 people
    with pytest.raises(ParseError, match="differs from Summary by Month"):
        parse_workbook(data, year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_total_not_the_sum_is_flagged_not_refused():
    data = _edited(Y2026, {("March", "D93"): 421423, ("Summary by Month", "C4"): 421423})
    rows = parse_workbook(data, year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    assert "component_mismatch" in _one(rows, "mn:state", "2026-03", "persons").flags
    assert "component_mismatch" not in _one(rows, "mn:state", "2026-02", "persons").flags


def test_partly_filled_month_and_values_after_a_gap_are_refused():
    with pytest.raises(ParseError, match="some unit cells are empty"):
        parse_workbook(_edited(Y2026, {("March", "C5"): None}), year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    # Fill April's AITKIN only: a partly filled month; fill May entirely after an empty April: values after a gap.
    with pytest.raises(ParseError, match="some unit cells are empty"):
        parse_workbook(_edited(Y2026, {("April", "C5"): 1, ("April", "D5"): 1, ("April", "E5"): 1}), year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_unit_list_and_header_are_checked():
    # Row 76 is code 74 MNPRAIRIE (rows 5 to 23 are codes 1 to 19, then 21 to 25, 27 to 60, 61, 62 to 73).
    with pytest.raises(ParseError, match="crosswalk expects 74 MNPRAIRIE"):
        parse_workbook(_edited(Y2026, {("March", "B76"): "STEELE"}), year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="header is"):
        parse_workbook(_edited(Y2026, {("March", "D4"): "People"}), year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="row 3 says"):
        parse_workbook(_edited(Y2026, {("March", "D3"): "2025"}), year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="non-integer count"):
        parse_workbook(_edited(Y2026, {("March", "C5"): 759.5}), year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="negative count"):
        parse_workbook(_edited(Y2026, {("March", "C5"): -759}), year=2026, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_file_name_gives_the_year_and_the_import_url():
    assert workbook_year("snap-cy2023-1223v3_tcm1053-606518.xlsx") == 2023
    assert workbook_year("snap-cy2026-0326_tcm1053-742429.xlsx") == 2026
    with pytest.raises(ValueError):
        workbook_year("snap-cy2026.xlsx")
    assert url_for_import(Path("snap-cy2026-0326_tcm1053-742429.xlsx")) == "https://mn.gov/dhs/assets/snap-cy2026-0326_tcm1053-742429.xlsx"
    assert url_for_import(Path("Financial reports and forecasts.html")) == LANDING_URL
    with pytest.raises(ValueError):
        url_for_import(Path("notes.txt"))


def test_discovery_from_a_saved_landing_page():
    html = ('<a href="/dhs/assets/snap-cy2026-0426_tcm1053-750001.xlsx">SNAP CY2026 (Excel)</a>'
            "<a href='https://mn.gov/dhs/assets/snap-cy2025_tcm1053-725257.xlsx'>CY2025</a>"
            '<a href="/dhs/assets/snap-cy2025_tcm1053-725254.pdf">PDF</a>')
    assert discover_workbooks(html) == {2025: "https://mn.gov/dhs/assets/snap-cy2025_tcm1053-725257.xlsx", 2026: "https://mn.gov/dhs/assets/snap-cy2026-0426_tcm1053-750001.xlsx"}
    with pytest.raises(RuntimeError, match="two workbooks"):
        discover_workbooks(html + '<a href="/dhs/assets/snap-cy2026-0526_tcm1053-750002.xlsx">x</a>')
    with pytest.raises(RuntimeError, match="no snap-cy"):
        discover_workbooks("<html>validate.perfdrive.com</html>")
    check_import(html.encode())
    # The real page is over a megabyte with the links far down it, and carries the bot manager's script.
    check_import(b"<html><script src='https://validate.perfdrive.com/bot.js'></script>" + b"<p>filler</p>" * 40000 + html.encode() + b"</html>")
    with pytest.raises(ValueError, match="no"):
        check_import(b"<html><a href='http://validate.perfdrive.com/x'>bot wall</a></html>")
    with pytest.raises(ValueError):
        check_import(b"<html>a web archive with no links</html>")


def test_crosswalk_refuses_a_short_census_file(tmp_path):
    short = tmp_path / "c.txt"
    lines = COUNTIES.read_text().splitlines()
    short.write_text("\n".join(lines[:-1]) + "\n")
    with pytest.raises(CrosswalkError, match="expected 87"):
        build_mn_crosswalk(short)


def test_cli_has_mn():
    for argv in (["fetch", "mn", "--help"], ["parse", "mn", "--help"], ["import", "mn", "--help"]):
        with pytest.raises(SystemExit) as e:
            cli.main(argv)
        assert e.value.code == 0


def test_months_when_cases_move_between_southwest_counties_are_in_doubt(y2025, y2026):
    rows = [*_parse(Y2023), *_parse(Y2024), *y2025, *y2026]
    six = {"mn:41": "LINCOLN", "mn:42": "LYON", "mn:51": "MURRAY", "mn:59": "PIPESTONE", "mn:64": "REDWOOD", "mn:67": "ROCK"}
    people = {(r.source_unit_id, r.month): r.value for r in rows if r.measure == "persons" and r.source_unit_id in six}
    months = sorted({m for _, m in people})
    # The sheets of September 2025: LINCOLN 233, REDWOOD 534, ROCK 889; and of August: 218, 1,060, 667.
    assert [people[u, m] for m in ("2025-08", "2025-09") for u in ("mn:41", "mn:64", "mn:67")] == [218, 1060, 667, 233, 534, 889]
    # The months are those in which Lincoln's or Redwood's share of the six is 15 percent or more under its median.
    share = {u: {m: people[u, m] / sum(people[x, m] for x in six) for m in months} for u in six}
    low = {m for u in ("mn:41", "mn:64") for m in months if share[u][m] <= 0.85 * statistics.median(share[u].values())}
    doubted = {(r.source_unit_id, r.month) for r in rows if "doubtful_value" in r.flags}
    assert {m for _, m in doubted} == low and len(low) == 18
    # In each stretch, the rows are those whose people moved by more than 5 percent into it.
    for first, before in (("2023-07", "2023-06"), ("2024-04", "2024-03"), ("2024-12", "2024-11"), ("2025-09", "2025-08")):
        moved = {u for u in six if abs(people[u, first] / people[u, before] - 1) > 0.05}
        assert {u for u, m in doubted if m == first} == moved, first
    assert "mn:42" not in {u for u, _ in doubted}
    flagged = [r for r in rows if "doubtful_value" in r.flags]
    assert len(flagged) == 73 * 3 and {r.flags for r in flagged} == {("includes_state_funded", "doubtful_value")}


def test_a_month_no_one_has_ruled_on_stops_the_parse(monkeypatch):
    assert mn.RULED_THROUGH >= max(m for _, m in mn.DOUBTED)  # later once a month is ruled sound
    monkeypatch.setattr(mn, "RULED_THROUGH", "2025-11")
    with pytest.raises(ParseError, match="December: a month after 2025-11"):
        _parse(Y2025)


def test_a_revised_row_in_doubt_stops_the_parse(monkeypatch):
    monkeypatch.setitem(mn.DOUBTED, ("mn:41", "2025-10"), 100)
    with pytest.raises(ParseError, match="LINCOLN: 99 people, and SHIFTED names 100"):
        _parse(Y2025)
