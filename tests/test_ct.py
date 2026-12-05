import argparse
import datetime as dt
import gzip
import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from snap_panel.crosswalk import ct as xw
from snap_panel.crosswalk.ct import CrosswalkError, Region, parse_crosswalk
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ct import Statewide, parse_csv, parse_statewide, statewide_checks

FIX = Path(__file__).parent / "fixtures"
CT_CSV = FIX / "ct" / "g7bd-zbqw_snap_rows.csv"
ST_CSV = FIX / "ct" / "sx77-vjbh.csv"
CROSSWALK = FIX / "census" / "ct_cou_to_cousub_crosswalk.txt"
POPEST = FIX / "census_popest" / "co-est2025-alldata.csv"
RAW = Path(__file__).parents[1] / "data" / "raw"
ARCHIVED = [RAW / "census_cb_county" / "2026-10-23" / "cb_2025_us_county_500k.zip",
            RAW / "census_popest_county" / "2026-10-03" / "co-est2025-alldata.csv",
            RAW / "census_ct_cousub_crosswalk" / "2026-12-04" / "ct_cou_to_cousub_crosswalk.txt"]

SNAP = "SNAP - Supplemental Nutritional Assistance Program - Federal"
TBA = "SNAP TBA - Transitional Benefits Alternative"
REGION_NAMES = {
    "09110": "Capitol Planning Region",
    "09120": "Greater Bridgeport Planning Region",
    "09130": "Lower Connecticut River Valley Planning Region",
    "09140": "Naugatuck Valley Planning Region",
    "09150": "Northeastern Connecticut Planning Region",
    "09160": "Northwest Hills Planning Region",
    "09170": "South Central Connecticut Planning Region",
    "09180": "Southeastern Connecticut Planning Region",
    "09190": "Western Connecticut Planning Region",
}


def _statewide(data: bytes | None = None) -> Statewide:
    return Statewide(ST_CSV.read_bytes() if data is None else data, "s", "s")


def _parse(data: bytes, statewide: bytes | None = None):
    return parse_csv(data, vintage="x", raw_sha256="x", statewide=_statewide(statewide), crosswalk_path=CROSSWALK)


def _line(year: int, month: int, town: str, count: str, toa: str = "TP09", description: str | None = None) -> str:
    description = description if description is not None else {"TP09": SNAP, "TBA": TBA}.get(toa, SNAP)
    return f'"{year}","{month}","{toa}","{town}","{description}","{count}"'


def _text() -> str:
    return CT_CSV.read_text(encoding="utf-8")


def _st_text() -> str:
    return ST_CSV.read_text(encoding="utf-8")


def _swap(year: int, month: int, town: str, old: str, new_line: str | None, toa: str = "TP09") -> bytes:
    """The fixture with one TP09 (or TBA) line replaced (or dropped, for None); the line must be there once."""
    line = _line(year, month, town, old, toa=toa)
    text = _text()
    assert text.count(line + "\n") == 1, line
    return text.replace(line + "\n", "" if new_line is None else new_line + "\n").encode()


def _st_swap(month: str, old: str, new: str | None) -> bytes:
    """The statewide fixture with one month's SNAP line given a new count (or dropped, for None)."""
    line = f'"{month}","SNAP","{old}"'
    text = _st_text()
    assert text.count(line + "\n") == 1, line
    return text.replace(line + "\n", "" if new is None else f'"{month}","SNAP","{new}"\n').encode()


@pytest.fixture(scope="module")
def rows():
    meta = json.loads(CT_CSV.with_suffix(".json").read_text())
    st_meta = json.loads(ST_CSV.with_suffix(".json").read_text())
    statewide = Statewide(ST_CSV.read_bytes(), st_meta["fetch_date"], st_meta["raw_sha256"])
    return parse_csv(CT_CSV.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], statewide=statewide, crosswalk_path=CROSSWALK)


def _one(rows, unit, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month]
    assert len(hits) == 1, hits
    return hits[0]


def test_a_region_is_its_towns_tp09_plus_their_tba(rows):
    # The Census file puts six towns in Greater Bridgeport (09120): Bridgeport, Easton, Fairfield,
    # Monroe, Stratford, Trumbull. Their counts are read from the archived CSV by eye and added
    # here by hand; the source prints no regional figure. TP09 first, then TBA: in July 2025
    # Bridgeport prints 26 and Fairfield 0 (withheld, so the region carries omits_withheld).
    jul = _one(rows, "ct:09120", "2025-07")
    assert jul.value == 31568 + 73 + 1590 + 428 + 4809 + 1054 + 26 == 39548
    assert jul.flags == ("derived", "omits_withheld")
    # October 2026: TBA Bridgeport 14, Fairfield 0.
    assert _one(rows, "ct:09120", "2026-10").value == 26214 + 65 + 1342 + 309 + 3848 + 901 + 14 == 32693
    # January 2023: TBA Bridgeport 29, Stratford 0, Trumbull 0.
    assert _one(rows, "ct:09120", "2023-01").value == 33964 + 80 + 1480 + 452 + 4918 + 1028 + 29 == 41951
    # South Central Connecticut (09170), the fifteen towns the Census file gives it, July 2025, read by
    # eye from data/raw/ct/2026-12-04/g7bd-zbqw.csv.gz: Bethany 115, Branford 1,419, East Haven 2,967,
    # Guilford 544, Hamden 6,050, Madison 275, Meriden 11,567, Milford 2,466, New Haven 31,298,
    # North Branford 528, North Haven 994, Orange 333, Wallingford 2,307, West Haven 7,523,
    # Woodbridge 191. A town moved in from a neighboring region (Warren, 18, from Northwest Hills)
    # or out of it changes this sum, though not the statewide total. TBA: West Haven 5, New Haven 19,
    # Meriden 11; Hamden and Milford print 0.
    south_central = 115 + 1419 + 2967 + 544 + 6050 + 275 + 11567 + 2466 + 31298 + 528 + 994 + 333 + 2307 + 7523 + 191
    assert _one(rows, "ct:09170", "2025-07").value == south_central + 5 + 19 + 11 == 68612


def test_the_units_sum_to_the_files_tp09_and_tba_and_the_state_row_is_the_statewide_figure(rows):
    # 359,564 is every TP09 count for July 2025 added outside the parser (171 rows, awk), and the
    # figure docs/sources/ct.md recorded in October 2026; 190 is the 33 TBA rows' printed sum.
    # Nothing is lost or counted twice on the way to regions.
    units = [r for r in rows if r.month == "2025-07" and r.source_unit_id != "ct:state"]
    assert sum(r.value for r in units if r.value is not None) == 359564 + 190 == 359754
    # The statewide file prints "2025-07","SNAP","359,811": 57 more, the 21 cells printed 0 holding 21 to 84.
    state = _one(rows, "ct:state", "2025-07")
    meta = json.loads(ST_CSV.with_suffix(".json").read_text())
    assert (state.value, state.flags, state.county_fips, state.source_unit_name) == (359811, ("state_total",), None, "Statewide")
    assert (state.vintage, state.raw_sha256) == ("2026-12-04", meta["raw_sha256"])
    assert _one(rows, "ct:state", "2026-10").value == 296067 and _one(rows, "ct:state", "2023-01").value == 393029


def test_out_of_state_and_unknown(rows):
    oos = _one(rows, "ct:out_of_state", "2025-07")
    assert (oos.value, oos.flags, oos.county_fips, oos.source_unit_name) == (355, (), None, "Out of State")
    assert _one(rows, "ct:out_of_state", "2026-10").value == 199
    assert _one(rows, "ct:out_of_state", "2023-01").value == 303
    # June 2025: TP09 333 and TBA 7. September 2023: TP09 422 and TBA printed 0, withheld.
    assert (_one(rows, "ct:out_of_state", "2025-06").value, _one(rows, "ct:out_of_state", "2025-06").flags) == (333 + 7, ())
    assert (_one(rows, "ct:out_of_state", "2023-09").value, _one(rows, "ct:out_of_state", "2023-09").flags) == (422, ("omits_withheld",))
    # Unknown prints 0 in July 2025, a withheld count, and has no row at all in January 2023.
    unknown = _one(rows, "ct:unknown", "2025-07")
    assert (unknown.value, unknown.flags, unknown.county_fips, unknown.source_unit_name) == (None, ("suppressed",), None, "Unknown")
    assert (_one(rows, "ct:unknown", "2023-01").value, _one(rows, "ct:unknown", "2023-01").flags) == (None, ("not_reported",))
    assert all(r.value is None for r in rows if r.source_unit_id == "ct:unknown")


def test_geography(rows):
    regions = {r.county_fips: r.source_unit_name for r in rows if r.county_fips}
    assert regions == REGION_NAMES
    assert {r.source_unit_id for r in rows} == {f"ct:{f}" for f in REGION_NAMES} | {"ct:out_of_state", "ct:unknown", "ct:state"}
    assert all(r.state_fips == "09" and r.source_id == "ct" for r in rows)
    assert all(r.source_unit_id == f"ct:{r.county_fips}" for r in rows if r.county_fips)


def test_every_region_row_is_derived_and_nothing_else_is(rows):
    assert all(r.flags[0] == "derived" and set(r.flags) <= {"derived", "omits_withheld"} for r in rows if r.county_fips)
    assert not any("derived" in r.flags for r in rows if r.county_fips is None)
    # Lower Connecticut River Valley prints no TBA 0 in July 2025; Capitol prints one in every month.
    assert _one(rows, "ct:09130", "2025-07").flags == ("derived",)
    assert all(r.flags == ("derived", "omits_withheld") for r in rows if r.source_unit_id == "ct:09110")


def test_window_and_shape(rows):
    months = sorted({r.month for r in rows})
    assert months[0] == "2023-01" and months[-1] == "2026-10" and len(months) == 46
    assert len(rows) == 46 * 12
    assert {r.measure for r in rows} == {"persons"}
    check_unique(rows)


def test_the_newest_three_months_carry_no_flag_of_their_own(rows):
    for month in ("2026-08", "2026-09", "2026-10"):
        assert {r.flags for r in rows if r.month == month} <= {("derived",), ("derived", "omits_withheld"), (), ("suppressed",), ("state_total",)}


def test_bare_integers_and_unquoted_fields_read_the_same(rows):
    # The shape the address used before December 2026 printed: no quotes, no grouping.
    import csv

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for rec in csv.reader(io.StringIO(_text())):
        writer.writerow([*rec[:5], rec[5].replace(",", "")])
    assert '2025,7,TP09,Hartford,SNAP - Supplemental Nutritional Assistance Program - Federal,37825\n' in out.getvalue()
    old = _parse(out.getvalue().encode())
    assert [(r.source_unit_id, r.month, r.value, r.flags) for r in old] == [(r.source_unit_id, r.month, r.value, r.flags) for r in rows]


def test_a_zero_on_out_of_state_is_null_and_suppressed():
    # Out of State has no TBA row in July 2025; printed as 0 its count is withheld. The statewide
    # figure is lowered by the 355 so the month's check still holds.
    out = _parse(_swap(2025, 7, "Out of State", "355", _line(2025, 7, "Out of State", "0")), _st_swap("2025-07", "359,811", "359,458"))
    oos = _one(out, "ct:out_of_state", "2025-07")
    assert (oos.value, oos.flags) == (None, ("suppressed",))


def test_a_printed_unknown_count_is_kept():
    out = _parse(_swap(2025, 7, "Unknown", "0", _line(2025, 7, "Unknown", "7")), _st_swap("2025-07", "359,811", "359,816"))
    assert (_one(out, "ct:unknown", "2025-07").value, _one(out, "ct:unknown", "2025-07").flags) == (7, ())


def test_a_zero_on_a_town_keeps_its_regions_sum_and_says_it_leaves_some_out(rows):
    # Lyme (Lower Connecticut River Valley, 09130) printed 41 in July 2025, and the region has no
    # TBA cell printed 0 that month. Printed as 0, the source's mark for a count under five, it is
    # left out: the region keeps the sum of the towns printed and carries omits_withheld beside
    # derived (flag and keep, decided 2026-12-03 for Massachusetts). The statewide figure is
    # lowered by 41 so the month's check still holds. Nothing else changes.
    out = _parse(_swap(2025, 7, "Lyme", "41", _line(2025, 7, "Lyme", "0")), _st_swap("2025-07", "359,811", "359,770"))
    region = _one(out, "ct:09130", "2025-07")
    assert (region.value, region.flags) == (_one(rows, "ct:09130", "2025-07").value - 41, ("derived", "omits_withheld"))
    changed = [(r.source_unit_id, r.month) for r, was in zip(out, rows, strict=True) if (r.value, r.flags) != (was.value, was.flags)]
    assert changed == [("ct:09130", "2025-07"), ("ct:state", "2025-07")]
    assert not any("omits_withheld" in r.flags for r in rows if r.source_unit_id == "ct:09130" and r.month == "2025-07")


def test_a_tba_zero_flags_its_region_and_a_printed_tba_count_adds_to_it(rows):
    # Westbrook (09130) has no TBA row in July 2025. A TBA row printed 0 flags the region and adds
    # nothing; printed 3, it adds 3. The statewide figure moves with it so the check holds.
    zero = _parse((_text() + _line(2025, 7, "Westbrook", "0", toa="TBA") + "\n").encode())
    assert (_one(zero, "ct:09130", "2025-07").value, _one(zero, "ct:09130", "2025-07").flags) == (_one(rows, "ct:09130", "2025-07").value, ("derived", "omits_withheld"))
    three = _parse((_text() + _line(2025, 7, "Westbrook", "3", toa="TBA") + "\n").encode(), _st_swap("2025-07", "359,811", "359,814"))
    assert (_one(three, "ct:09130", "2025-07").value, _one(three, "ct:09130", "2025-07").flags) == (_one(rows, "ct:09130", "2025-07").value + 3, ("derived",))


# The statewide check.


def test_every_month_holds_with_its_margin():
    # The checks, month by month, as `parse ct` prints them. July 2025, by eye: the statewide file's
    # 359,811 less the 359,564 TP09 and 190 TBA printed is 57; 21 cells print 0 (20 TBA and Unknown's TP09).
    checks = {c.month: c for c in statewide_checks(CT_CSV.read_bytes(), ST_CSV.read_bytes())}
    assert len(checks) == 46 and all(c.holds for c in checks.values())
    jul = checks["2025-07"]
    assert (jul.statewide, jul.printed, jul.zeros, jul.gap, jul.bounds, jul.slack) == (359811, 359754, 21, 57, (21, 84), 27)
    assert min(c.slack for c in checks.values()) == 17  # June 2026: 31 above, 14 cells printed 0


def test_tba_inside_tp09_would_stop_the_parse():
    # Were TBA part of TP09, the statewide figure would be the TP09 sum or less. Set July 2025 to
    # the TP09 sum, 359,564: the gap over TP09 and TBA is -190, below the 21 the withheld cells hold at least.
    with pytest.raises(ParseError, match=r"2025-07: sx77-vjbh's SNAP figure 359,564 less the printed TP09 and TBA counts \(359,754\) is -190, outside 21 to 84"):
        _parse(CT_CSV.read_bytes(), _st_swap("2025-07", "359,811", "359,564"))


def test_dropping_tba_stops_the_parse():
    # The town file without its TBA rows falls short of the statewide figure by more than its zeros can hold.
    without = "\n".join(ln for ln in _text().split("\n") if '"TBA"' not in ln).encode()
    with pytest.raises(ParseError, match=r"2023-01: sx77-vjbh's SNAP figure 393,029 .* outside"):
        _parse(without)


def test_the_check_bounds_are_one_and_four_per_withheld_cell():
    # July 2025 holds 359,754 printed and 21 cells printed 0. The edges are inside; one past either is not.
    for edge in ("359,775", "359,838"):
        _parse(CT_CSV.read_bytes(), _st_swap("2025-07", "359,811", edge))
    for past, gap in (("359,774", 20), ("359,839", 85)):
        with pytest.raises(ParseError, match=rf"2025-07: .* is {gap}, outside 21 to 84, one to four for each of the 21 cells printed 0"):
            _parse(CT_CSV.read_bytes(), _st_swap("2025-07", "359,811", past))


def test_the_withheld_cells_counted_include_unknown_and_out_of_state():
    # Of July 2025's 21 cells printed 0, one is Unknown's TP09. At 359,838 (4 x 21 above the printed
    # counts) the month holds only if that cell is counted; so does a TBA 0 on Out of State.
    _parse(CT_CSV.read_bytes(), _st_swap("2025-07", "359,811", "359,838"))
    oos = (_text() + _line(2025, 7, "Out of State", "0", toa="TBA") + "\n").encode()
    _parse(oos, _st_swap("2025-07", "359,811", "359,842"))


def test_a_month_the_statewide_file_does_not_have_stops_the_parse():
    with pytest.raises(ParseError, match="2026-10: sx77-vjbh has no SNAP figure for the month"):
        _parse(CT_CSV.read_bytes(), _st_swap("2026-10", "296,067", None))


def test_statewide_header_drift_rejected():
    with pytest.raises(ParseError, match="sx77-vjbh: header changed"):
        _parse(CT_CSV.read_bytes(), _st_text().replace('"program"', '"program_name"', 1).encode())


@pytest.mark.parametrize("cell", ["0", "", "359,81", "359811.0", "-359,811", "*"])
def test_a_statewide_count_that_is_not_a_positive_whole_number_is_refused(cell):
    with pytest.raises(ParseError, match=r"sx77-vjbh line \d+ 2025-07: SNAP count .* is not a positive whole number"):
        parse_statewide(_st_swap("2025-07", "359,811", cell))


@pytest.mark.parametrize("month", ["2025-7", "2025-13", "2025/07", "July 2025"])
def test_a_statewide_month_of_another_shape_is_refused(month):
    with pytest.raises(ParseError, match="is not a month"):
        parse_statewide(_st_text().replace('"2025-07","SNAP"', f'"{month}","SNAP"', 1).encode())


def test_a_second_statewide_snap_row_for_a_month_is_refused():
    with pytest.raises(ParseError, match="2025-07 has a second SNAP row"):
        parse_statewide((_st_text() + '"2025-07","SNAP","359,811"\n').encode())


def test_a_statewide_program_that_names_snap_and_is_not_snap_is_refused():
    with pytest.raises(ParseError, match="program 'SNAP TBA' names SNAP and is not 'SNAP'"):
        parse_statewide((_st_text() + '"2025-07","SNAP TBA","210"\n').encode())


def test_a_statewide_file_with_no_snap_rows_is_refused():
    with pytest.raises(ParseError, match="sx77-vjbh: no SNAP rows"):
        parse_statewide(b'"year_month","program","active_recipients"\n"2025-07","TFA","15,208"\n')


def test_the_statewide_programs_and_empty_rows_are_passed_over():
    # The file prints 19 programs and 14 rows with no program, each "0"; only SNAP is read.
    figures = parse_statewide(ST_CSV.read_bytes())
    assert len(figures) == 178 and min(figures) == "2012-01" and max(figures) == "2026-10"
    assert figures["2025-07"] == 359811


# Refusals in the town file.


def test_header_drift_rejected():
    with pytest.raises(ParseError, match="header changed"):
        _parse(_text().replace('"township"', '"town"', 1).encode())


def test_a_name_the_census_file_does_not_have_is_refused():
    with pytest.raises(ParseError, match="'Unionville' is not a town in the Census file"):
        _parse(_swap(2025, 7, "Union", "25", _line(2025, 7, "Unionville", "25")))
    # Case and spacing are not forgiven: a near miss is a name the parser does not know.
    with pytest.raises(ParseError, match="'EAST HARTFORD' is not a town"):
        _parse(_text().replace('"2025","7","TP09","East Hartford"', '"2025","7","TP09","EAST HARTFORD"', 1).encode())
    # A TBA row's name is checked too.
    with pytest.raises(ParseError, match="'Hartfrod' is not a town"):
        _parse(_swap(2025, 7, "Hartford", "25", _line(2025, 7, "Hartfrod", "25", toa="TBA"), toa="TBA"))


def test_a_month_missing_a_town_is_refused():
    with pytest.raises(ParseError, match=r"2025-07: no row for \['Union'\] \(1 missing\)"):
        _parse(_swap(2025, 7, "Union", "25", None))


def test_a_month_missing_out_of_state_is_refused():
    with pytest.raises(ParseError, match=r"2025-07: no row for \['Out of State'\]"):
        _parse(_swap(2025, 7, "Out of State", "355", None))


def test_duplicate_town_month_rejected():
    with pytest.raises(ParseError, match=r"duplicate town-month \(Union, 2025-07, TP09\)"):
        _parse((_text() + _line(2025, 7, "Union", "25") + "\n").encode())
    with pytest.raises(ParseError, match=r"duplicate town-month \(Hartford, 2025-07, TBA\)"):
        _parse((_text() + _line(2025, 7, "Hartford", "25", toa="TBA") + "\n").encode())


@pytest.mark.parametrize("cell", ["37,82", "37825.0", "-5", "", "*", "$37,825", "37 825"])
def test_a_count_that_is_not_a_whole_number_is_refused(cell):
    with pytest.raises(ParseError, match="2025-07 Hartford: TP09 count is not a non-negative integer"):
        _parse(_swap(2025, 7, "Hartford", "37,825", _line(2025, 7, "Hartford", cell)))


def test_a_tba_count_that_is_not_a_whole_number_is_refused():
    with pytest.raises(ParseError, match="2025-07 Hartford: TBA count is not a non-negative integer: '2 5'"):
        _parse(_swap(2025, 7, "Hartford", "25", _line(2025, 7, "Hartford", "2 5", toa="TBA"), toa="TBA"))


def test_tba_in_a_month_with_no_tp09_is_refused():
    with pytest.raises(ParseError, match="2026-11: TBA rows in a month with no TP09 rows"):
        _parse((_text() + _line(2026, 11, "Hartford", "20", toa="TBA") + "\n").encode())


@pytest.mark.parametrize("year,month", [("2025", "13"), ("2025", "0"), ("2025", "07"), ("25", "7"), ("2,025", "7"), ("2025", "July")])
def test_a_year_or_month_of_another_shape_is_refused(year, month):
    bad = _text().replace('"2025","7","TP09","Hartford"', f'"{year}","{month}","TP09","Hartford"', 1).encode()
    with pytest.raises(ParseError, match="is not a month"):
        _parse(bad)


def test_an_unknown_snap_type_of_assistance_is_refused():
    new = _line(2025, 7, "Hartford", "12", toa="TP10", description="SNAP - State Funded")
    with pytest.raises(ParseError, match="'TP10' 'SNAP - State Funded' names SNAP and is not one this parser knows"):
        _parse((_text() + new + "\n").encode())


def test_tp09_under_another_description_is_refused():
    bad = _text().replace(_line(2025, 7, "Hartford", "37,825"), _line(2025, 7, "Hartford", "37,825", description="TFA Cash"), 1).encode()
    with pytest.raises(ParseError, match="'TP09' 'TFA Cash' names SNAP"):
        _parse(bad)


def test_a_file_that_starts_after_january_2023_is_refused():
    later = "\n".join(ln for ln in _text().split("\n") if not ln.startswith('"2023","1","TP09"')).encode()
    with pytest.raises(ParseError, match="first month is 2023-02, expected 2023-01"):
        _parse(later)


def test_a_skipped_month_is_refused():
    holed = "\n".join(ln for ln in _text().split("\n") if not ln.startswith('"2025","7","TP09"')).encode()
    with pytest.raises(ParseError, match="no rows between 2025-06 and 2025-08"):
        _parse(holed)


def test_rows_before_january_2023_are_not_read(rows):
    # A month before the window is dropped whatever its town, as long as its cells are whole numbers.
    earlier = (_text() + _line(2022, 12, "Hartford", "41,000") + "\n" + _line(2022, 12, "Atlantis", "3") + "\n"
               + _line(2022, 12, "Hartford", "40", toa="TBA") + "\n").encode()
    assert [(r.source_unit_id, r.month, r.value) for r in _parse(earlier)] == [(r.source_unit_id, r.month, r.value) for r in rows]


def test_a_census_town_named_like_a_row_with_no_place_is_refused(tmp_path):
    odd = tmp_path / "xw.txt"
    odd.write_bytes(_xw_swap(UNION.replace("Union town", "Unknown town")))
    with pytest.raises(ParseError, match=r"the Census file has a town named \['Unknown'\]"):
        parse_csv(CT_CSV.read_bytes(), vintage="x", raw_sha256="x", statewide=_statewide(), crosswalk_path=odd)


def test_a_file_with_no_snap_rows_is_refused():
    with pytest.raises(ParseError, match="no TP09 rows"):
        _parse(('"year","month","toa","township","description","count"\n' + _line(2025, 7, "Hartford", "9", toa="TP01", description="TFA Cash") + "\n").encode())


# The town-to-region file.


@pytest.fixture(scope="module")
def towns():
    return parse_crosswalk(CROSSWALK.read_bytes())


def test_crosswalk_puts_169_towns_in_nine_regions(towns):
    assert len(towns) == 169
    assert xw.regions_of(towns) == REGION_NAMES
    # Read from the Census file by eye: lines 6 to 11 are Greater Bridgeport's six towns.
    assert sorted(t for t, r in towns.items() if r.county_fips == "09120") == ["Bridgeport", "Easton", "Fairfield", "Monroe", "Stratford", "Trumbull"]
    assert towns["Hartford"] == Region("09110", "Capitol Planning Region")  # line 42, old county 003
    assert towns["Union"] == Region("09150", "Northeastern Connecticut Planning Region")  # line 164, old county 013
    assert towns["Warren"].county_fips == "09160"  # line 71
    assert "County subdivisions not defined" not in towns and not any(t.endswith(" town") for t in towns)


def _xw_lines() -> list[str]:
    return CROSSWALK.read_bytes().decode("utf-8-sig").split("\n")


def _xw(lines: list[str]) -> bytes:
    return "\n".join(lines).encode()


UNION = "09|013|Tolland County|150|Northeastern Connecticut Planning Region|77830|0901377830|0915077830|Union town|00213519|43|A|T1"


def _xw_swap(new: str | None) -> bytes:
    lines = _xw_lines()
    i = lines.index(UNION)
    lines[i : i + 1] = [] if new is None else [new]
    return _xw(lines)


def test_crosswalk_header_drift_rejected():
    with pytest.raises(CrosswalkError, match="header changed"):
        parse_crosswalk(CROSSWALK.read_bytes().replace(b"NEW_COUNTY_NAMELSAD", b"COUNTY_NAMELSAD", 1))


def test_crosswalk_refuses_a_town_listed_twice():
    again = UNION.replace("|150|Northeastern Connecticut Planning Region|", "|110|Capitol Planning Region|").replace("0915077830", "0911077830")
    lines = _xw_lines()
    lines.insert(lines.index(UNION) + 1, again)
    with pytest.raises(CrosswalkError, match=r"'Union town' is listed twice \(09150 and 09110\)"):
        parse_crosswalk(_xw(lines))


def test_crosswalk_refuses_a_missing_town():
    with pytest.raises(CrosswalkError, match="168 towns in 9 regions, expected 169 in 9"):
        parse_crosswalk(_xw_swap(None))


def test_crosswalk_refuses_a_tenth_region():
    with pytest.raises(CrosswalkError, match="169 towns in 10 regions"):
        parse_crosswalk(_xw_swap(UNION.replace("|150|Northeastern Connecticut Planning Region|", "|200|Quiet Corner Planning Region|").replace("0915077830", "0920077830")))


def test_crosswalk_refuses_a_region_code_with_two_names():
    with pytest.raises(CrosswalkError, match="region 09150 is 'Northeast Planning Region', elsewhere 'Northeastern Connecticut Planning Region'"):
        parse_crosswalk(_xw_swap(UNION.replace("Northeastern Connecticut Planning Region", "Northeast Planning Region")))


def test_crosswalk_refuses_geoids_that_disagree_with_the_codes():
    with pytest.raises(CrosswalkError, match="GEOIDs 0901377830 and 0911077830 disagree"):
        parse_crosswalk(_xw_swap(UNION.replace("0915077830", "0911077830")))


def test_crosswalk_refuses_a_subdivision_that_is_not_a_town():
    with pytest.raises(CrosswalkError, match="'Union city' is not a town"):
        parse_crosswalk(_xw_swap(UNION.replace("Union town", "Union city")))


def test_crosswalk_refuses_half_an_undefined_row():
    with pytest.raises(CrosswalkError, match="half an undefined row"):
        parse_crosswalk(_xw_swap(UNION.replace("Union town", "County subdivisions not defined")))
    with pytest.raises(CrosswalkError, match="subdivision 00000 'Union town' is half an undefined row"):
        parse_crosswalk(_xw_swap(UNION.replace("77830", "00000")))


def test_crosswalk_refuses_another_states_row():
    with pytest.raises(CrosswalkError, match="state '25', expected 09"):
        parse_crosswalk(_xw_swap("25" + UNION[2:].replace("|09", "|25")))


def test_crosswalk_refuses_a_region_code_that_is_not_three_digits():
    # Consistent with its own GEOIDs, so only the shape of the code gives it away.
    with pytest.raises(CrosswalkError, match="codes '1500' '77830' are not three and five digits"):
        parse_crosswalk(_xw_swap(UNION.replace("|150|", "|1500|").replace("0915077830", "09150077830")))


def test_crosswalk_refuses_a_short_row_and_a_row_after_the_table():
    with pytest.raises(CrosswalkError, match="12 cells, expected 13"):
        parse_crosswalk(_xw_swap(UNION.rsplit("|", 1)[0]))
    lines = _xw_lines()
    lines.remove(UNION)
    with pytest.raises(CrosswalkError, match="a data row after the blank line"):
        parse_crosswalk(_xw(lines + [UNION]))


def test_a_town_the_parser_needs_and_the_crosswalk_lacks_stops_the_parse(tmp_path):
    short = tmp_path / "xw.txt"
    short.write_bytes(_xw_swap(None))
    with pytest.raises(ParseError, match="town crosswalk: 168 towns"):
        parse_csv(CT_CSV.read_bytes(), vintage="x", raw_sha256="x", statewide=_statewide(), crosswalk_path=short)


# Agreement with the other Census files.


def _boundary_zip(records: dict[str, str]) -> bytes:
    import shapefile

    shp, shx, dbf = io.BytesIO(), io.BytesIO(), io.BytesIO()
    w = shapefile.Writer(shp=shp, shx=shx, dbf=dbf)
    for name in ("STATEFP", "GEOID", "NAMELSAD"):
        w.field(name, "C", 60)
    for geoid, name in records.items():
        w.null()
        w.record(geoid[:2], geoid, name)
    w.close()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("cb_test_county.dbf", dbf.getvalue())
    return buf.getvalue()


def test_the_population_fixture_names_the_same_nine_regions(towns):
    # tests/fixtures/census_popest/co-est2025-alldata.csv holds Connecticut's rows of the archived file unchanged.
    assert xw.popest_regions(POPEST.read_bytes()) == REGION_NAMES
    xw.check_regions(xw.regions_of(towns), xw.popest_regions(POPEST.read_bytes()), "the population file")


def test_boundary_regions_reads_connecticut_only():
    data = _boundary_zip({**REGION_NAMES, "10001": "Kent County"})
    assert xw.boundary_regions(data) == REGION_NAMES


def test_a_region_another_census_file_names_differently_is_refused(towns):
    regions = xw.regions_of(towns)
    renamed = {**REGION_NAMES, "09110": "Capitol Region"}
    with pytest.raises(CrosswalkError, match=r"disagree: crosswalk only \[\('09110', 'Capitol Planning Region'\)\]; the boundary file only \[\('09110', 'Capitol Region'\)\]"):
        xw.check_regions(regions, xw.boundary_regions(_boundary_zip(renamed)), "the boundary file")
    legacy = {"09001": "Fairfield County"}
    with pytest.raises(CrosswalkError, match="'09001', 'Fairfield County'"):
        xw.check_regions(regions, legacy, "the 2020 codes")
    with pytest.raises(CrosswalkError, match="disagree"):
        xw.check_regions(regions, {k: v for k, v in REGION_NAMES.items() if k != "09190"}, "a file short a region")


def test_a_population_row_without_a_2025_estimate_is_refused():
    text = POPEST.read_bytes().decode("latin-1")
    header = text.split("\n", 1)[0].split(",")
    lines = text.split("\n")
    i = next(n for n, ln in enumerate(lines) if ln.startswith("050,1,1,09,110,"))
    cells = lines[i].split(",")
    cells[header.index("POPESTIMATE2025")] = ""
    lines[i] = ",".join(cells)
    with pytest.raises(CrosswalkError, match="Capitol Planning Region has no POPESTIMATE2025"):
        xw.popest_regions("\n".join(lines).encode("latin-1"))


@pytest.mark.skipif(not all(p.exists() for p in ARCHIVED), reason="archive submodule not populated")
def test_the_archived_census_files_agree_on_the_nine_regions():
    # The crosswalk as archived, against the boundary file the map draws and the estimates the page divides by.
    towns = parse_crosswalk(ARCHIVED[2].read_bytes())
    assert ARCHIVED[2].read_bytes() == CROSSWALK.read_bytes()
    xw.check_against_archived_census(towns, RAW)
    assert xw.boundary_regions(ARCHIVED[0].read_bytes()) == REGION_NAMES
    assert xw.popest_regions(ARCHIVED[1].read_bytes()) == REGION_NAMES


def _command_archive(tmp_path, monkeypatch, statewide: bool = True):
    """The parse command pointed at an archive under tmp_path holding the statewide fixture as of
    December 4 (or nothing, without `statewide`): (cmd, store, written)."""
    from snap_panel.commands import ct as cmd
    from snap_panel.fetch.archive import archive_bytes

    raw = tmp_path / "data" / "raw"

    def store(source_id: str, name: str, data: bytes, day: int):
        return archive_bytes(source_id, f"https://example.org/{name}", data, raw_dir=raw, fetch_date=dt.date(2026, 12, day), filename=name)

    monkeypatch.setattr(cmd, "RAW_DIR", raw)
    monkeypatch.setattr(cmd, "REPO_ROOT", tmp_path)
    written = {}
    monkeypatch.setattr(cmd, "report", lambda source_id, rows: written.setdefault(source_id, rows) and 0)
    if statewide:
        store("ct", "sx77-vjbh.csv", ST_CSV.read_bytes(), 4)
    return cmd, store, written


def _store_census(store, day: int = 4) -> None:
    from snap_panel.fetch.census import CB_COUNTY_SOURCE_ID, CT_COUSUB_SOURCE_ID, POPEST_SOURCE_ID

    store(CT_COUSUB_SOURCE_ID, "ct_cou_to_cousub_crosswalk.txt", CROSSWALK.read_bytes(), day)
    store(CB_COUNTY_SOURCE_ID, "cb_2025_us_county_500k.zip", _boundary_zip(REGION_NAMES), day)
    store(POPEST_SOURCE_ID, "co-est2025-alldata.csv", POPEST.read_bytes(), day)


def test_parse_command_checks_the_census_files_and_stamps_the_archived_copy(tmp_path, monkeypatch):
    from snap_panel.fetch.archive import gzip_bytes
    from snap_panel.fetch.census import CB_COUNTY_SOURCE_ID, POPEST_SOURCE_ID

    cmd, store, written = _command_archive(tmp_path, monkeypatch, statewide=False)
    gz = gzip_bytes(CT_CSV.read_bytes())
    store("ct", "g7bd-zbqw.csv.gz", gz, 4)
    _store_census(store)
    assert cmd.parse(argparse.Namespace()) == 1  # no statewide file archived: said, not guessed
    store("ct", "sx77-vjbh.csv", ST_CSV.read_bytes(), 4)
    assert cmd.parse(argparse.Namespace()) == 0
    rows = written["ct"]
    assert len(rows) == 46 * 12
    assert {(r.vintage, r.raw_sha256) for r in rows if r.source_unit_id != "ct:state"} == {("2026-12-04", hashlib.sha256(gz).hexdigest())}
    # The state's own row names the statewide copy it was read from.
    assert {(r.vintage, r.raw_sha256) for r in rows if r.source_unit_id == "ct:state"} == {("2026-12-04", hashlib.sha256(ST_CSV.read_bytes()).hexdigest())}
    assert gzip.decompress(gz) == CT_CSV.read_bytes()

    # A refetch on December 7 finds the same bytes and stores nothing. The newest log line is that
    # day's, pointing at the December 4 copy, and the rows still name the copy they were read from.
    again = store("ct", "g7bd-zbqw.csv.gz", gz, 7)
    assert (again.stored, again.fetch_date, again.path) == (False, "2026-12-07", "data/raw/ct/2026-12-04/g7bd-zbqw.csv.gz")
    written.clear()
    assert cmd.parse(argparse.Namespace()) == 0
    assert {(r.vintage, r.raw_sha256) for r in written["ct"] if r.source_unit_id != "ct:state"} == {("2026-12-04", hashlib.sha256(gz).hexdigest())}

    # A later population file that names a region differently stops the parse before any row is written.
    written.clear()
    store(POPEST_SOURCE_ID, "co-est2025-alldata.csv", POPEST.read_bytes().replace(b"Capitol Planning Region", b"Capitol Region"), 9)
    with pytest.raises(CrosswalkError, match="the population file co-est2025-alldata.csv only"):
        cmd.parse(argparse.Namespace())
    assert not written
    store(POPEST_SOURCE_ID, "co-est2025-alldata.csv", POPEST.read_bytes(), 10)
    assert cmd.parse(argparse.Namespace()) == 0
    # So does a later boundary file.
    store(CB_COUNTY_SOURCE_ID, "cb_2026_us_county_500k.zip", _boundary_zip({**REGION_NAMES, "09110": "Capitol Region"}), 11)
    written.clear()
    with pytest.raises(CrosswalkError, match="the boundary file cb_2026_us_county_500k.zip only"):
        cmd.parse(argparse.Namespace())
    assert not written



def _cut_after(last: str) -> bytes:
    """The fixture with every row after `last` (a month, "2026-01") dropped, the rest in the export's
    own order: what a response cut cleanly after one block of the export would hold."""
    lines = [ln for ln in _text().split("\n") if ln]
    kept = [ln for ln in lines[1:] if "{}-{:02d}".format(*(int(c.strip('"')) for c in ln.split(",", 2)[:2])) <= last]
    return "\n".join([lines[0], *kept, ""]).encode()


def test_a_copy_cut_cleanly_after_a_block_passes_the_parser_alone():
    # The export orders months as text (2023-1, 2023-10, ..., 2026-1, 2026-10, 2026-2, ...), so a
    # copy cut after the 2026-1 block starts in January 2023 and skips no month. parse_csv cannot
    # tell; the command's comparison with the copy before it can (next test).
    cut = _parse(_cut_after("2026-01"))
    months = sorted({r.month for r in cut})
    assert (months[0], months[-1], len(months)) == ("2023-01", "2026-01", 37)


def test_parse_command_refuses_a_copy_that_ends_earlier_than_the_copy_before_it(tmp_path, monkeypatch):
    from snap_panel.fetch.archive import gzip_bytes
    from snap_panel.parse.ct import last_month

    cmd, store, written = _command_archive(tmp_path, monkeypatch)
    _store_census(store)
    store("ct", "g7bd-zbqw.csv.gz", gzip_bytes(CT_CSV.read_bytes()), 4)
    assert last_month(CT_CSV.read_bytes()) == "2026-10"
    store("ct", "g7bd-zbqw.csv.gz", gzip_bytes(_cut_after("2026-01")), 14)
    with pytest.raises(ParseError, match=r"data/raw/ct/2026-12-14/g7bd-zbqw.csv.gz ends in 2026-01, earlier than "
                                         r"data/raw/ct/2026-12-04/g7bd-zbqw.csv.gz, archived before it, which ends in 2026-10"):
        cmd.parse(argparse.Namespace())
    assert not written
    # The earlier copy, asked for by its date, has nothing before it and parses.
    assert cmd.parse(argparse.Namespace(vintage="2026-12-04")) == 0
    # A later copy that ends where the first did, with a revised count, parses: it is compared
    # with the copy just before it, which it does not end before.
    written.clear()
    revised = _swap(2026, 10, "Union", "6", _line(2026, 10, "Union", "7"))
    store("ct", "g7bd-zbqw.csv.gz", gzip_bytes(revised), 21)
    assert cmd.parse(argparse.Namespace()) == 0
    assert {r.vintage for r in written["ct"] if r.source_unit_id != "ct:state"} == {"2026-12-21"}
    # The statewide copy of December 4 is the newest by December 21, and the state's row names it.
    assert {r.vintage for r in written["ct"] if r.source_unit_id == "ct:state"} == {"2026-12-04"}


def test_parse_command_takes_the_newest_statewide_copy_by_the_town_copys_date(tmp_path, monkeypatch):
    # Two statewide copies, of December 4 and 5 (the second revises a month of 2012, outside the
    # window, so both pass the check), and a town copy of December 6: the state row is read from the 5th's.
    from snap_panel.fetch.archive import gzip_bytes

    cmd, store, written = _command_archive(tmp_path, monkeypatch)
    _store_census(store)
    later = _st_text().replace('"2012-01","SNAP","416,660"', '"2012-01","SNAP","416,661"', 1).encode()
    assert later != ST_CSV.read_bytes()
    store("ct", "sx77-vjbh.csv", later, 5)
    store("ct", "g7bd-zbqw.csv.gz", gzip_bytes(CT_CSV.read_bytes()), 6)
    assert cmd.parse(argparse.Namespace()) == 0
    state = {(r.vintage, r.raw_sha256) for r in written["ct"] if r.source_unit_id == "ct:state"}
    assert state == {("2026-12-05", hashlib.sha256(later).hexdigest())}


def test_parse_command_takes_no_statewide_copy_fetched_after_the_town_copy(tmp_path, monkeypatch):
    from snap_panel.fetch.archive import gzip_bytes

    cmd, store, written = _command_archive(tmp_path, monkeypatch, statewide=False)
    _store_census(store)
    store("ct", "g7bd-zbqw.csv.gz", gzip_bytes(CT_CSV.read_bytes()), 4)
    store("ct", "sx77-vjbh.csv", ST_CSV.read_bytes(), 5)
    assert cmd.parse(argparse.Namespace()) == 1 and not written
    # Refetched on December 6, the town copy's newest log line is that day's, and the statewide copy of the 5th is taken.
    store("ct", "g7bd-zbqw.csv.gz", gzip_bytes(CT_CSV.read_bytes()), 6)
    assert cmd.parse(argparse.Namespace()) == 0
    assert {r.vintage for r in written["ct"] if r.source_unit_id == "ct:state"} == {"2026-12-05"}
