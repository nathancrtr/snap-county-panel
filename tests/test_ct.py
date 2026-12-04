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
from snap_panel.parse.ct import parse_csv

FIX = Path(__file__).parent / "fixtures"
CT_CSV = FIX / "ct" / "g7bd-zbqw_snap_rows.csv"
CROSSWALK = FIX / "census" / "ct_cou_to_cousub_crosswalk.txt"
POPEST = FIX / "census_popest" / "co-est2025-alldata.csv"
RAW = Path(__file__).parents[1] / "data" / "raw"
ARCHIVED = [RAW / "census_cb_county" / "2026-10-23" / "cb_2025_us_county_500k.zip",
            RAW / "census_popest_county" / "2026-10-03" / "co-est2025-alldata.csv",
            RAW / "census_ct_cousub_crosswalk" / "2026-12-04" / "ct_cou_to_cousub_crosswalk.txt"]

SNAP = "SNAP - Supplemental Nutritional Assistance Program - Federal"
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


def _parse(data: bytes):
    return parse_csv(data, vintage="x", raw_sha256="x", crosswalk_path=CROSSWALK)


def _line(year: int, month: int, town: str, count: str, toa: str = "TP09", description: str = SNAP) -> str:
    return f'"{year}","{month}","{toa}","{town}","{description}","{count}"'


def _text() -> str:
    return CT_CSV.read_text(encoding="utf-8")


def _swap(year: int, month: int, town: str, old: str, new_line: str | None) -> bytes:
    """The fixture with one TP09 line replaced (or dropped, for None); the line must be there once."""
    line = _line(year, month, town, old)
    text = _text()
    assert text.count(line + "\n") == 1, line
    return text.replace(line + "\n", "" if new_line is None else new_line + "\n").encode()


@pytest.fixture(scope="module")
def rows():
    meta = json.loads(CT_CSV.with_suffix(".json").read_text())
    return parse_csv(CT_CSV.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], crosswalk_path=CROSSWALK)


def _one(rows, unit, month):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month]
    assert len(hits) == 1, hits
    return hits[0]


def test_a_region_is_the_sum_of_its_towns(rows):
    # The Census file puts six towns in Greater Bridgeport (09120): Bridgeport, Easton, Fairfield,
    # Monroe, Stratford, Trumbull. Their counts are read from the archived CSV by eye and added
    # here by hand; the source prints no regional figure.
    assert _one(rows, "ct:09120", "2025-07").value == 31568 + 73 + 1590 + 428 + 4809 + 1054 == 39522
    assert _one(rows, "ct:09120", "2026-10").value == 26214 + 65 + 1342 + 309 + 3848 + 901 == 32679
    assert _one(rows, "ct:09120", "2023-01").value == 33964 + 80 + 1480 + 452 + 4918 + 1028 == 41922


def test_the_units_sum_to_the_files_snap_total(rows):
    # 359,564 is every TP09 count for July 2025 added outside the parser (171 rows, awk), and the
    # figure docs/sources/ct.md recorded in October 2026. Nothing is lost or counted twice on the way to regions.
    assert sum(r.value for r in rows if r.month == "2025-07" and r.value is not None) == 359564


def test_out_of_state_and_unknown(rows):
    oos = _one(rows, "ct:out_of_state", "2025-07")
    assert (oos.value, oos.flags, oos.county_fips, oos.source_unit_name) == (355, (), None, "Out of State")
    assert _one(rows, "ct:out_of_state", "2026-10").value == 199
    assert _one(rows, "ct:out_of_state", "2023-01").value == 303
    # Unknown prints 0 in July 2025, a withheld count, and has no row at all in January 2023.
    unknown = _one(rows, "ct:unknown", "2025-07")
    assert (unknown.value, unknown.flags, unknown.county_fips, unknown.source_unit_name) == (None, ("suppressed",), None, "Unknown")
    assert (_one(rows, "ct:unknown", "2023-01").value, _one(rows, "ct:unknown", "2023-01").flags) == (None, ("not_reported",))
    assert all(r.value is None for r in rows if r.source_unit_id == "ct:unknown")


def test_geography(rows):
    regions = {r.county_fips: r.source_unit_name for r in rows if r.county_fips}
    assert regions == REGION_NAMES
    assert {r.source_unit_id for r in rows} == {f"ct:{f}" for f in REGION_NAMES} | {"ct:out_of_state", "ct:unknown"}
    assert all(r.state_fips == "09" and r.source_id == "ct" for r in rows)
    assert all(r.source_unit_id == f"ct:{r.county_fips}" for r in rows if r.county_fips)


def test_every_region_row_is_derived_and_nothing_else_is(rows):
    assert all(r.flags == ("derived",) for r in rows if r.county_fips)
    assert not any("derived" in r.flags for r in rows if r.county_fips is None)


def test_window_and_shape(rows):
    months = sorted({r.month for r in rows})
    assert months[0] == "2023-01" and months[-1] == "2026-10" and len(months) == 46
    assert len(rows) == 46 * 11
    assert {r.measure for r in rows} == {"persons"}  # TBA rows are in the fixture and are not read
    check_unique(rows)


def test_the_newest_three_months_carry_no_flag_of_their_own(rows):
    for month in ("2026-08", "2026-09", "2026-10"):
        assert {r.flags for r in rows if r.month == month} == {("derived",), (), ("suppressed",)}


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


def test_the_tba_rows_change_nothing(rows):
    without = "\n".join(ln for ln in _text().split("\n") if '"TBA"' not in ln).encode()
    assert len(without) < CT_CSV.stat().st_size
    assert [(r.source_unit_id, r.month, r.value) for r in _parse(without)] == [(r.source_unit_id, r.month, r.value) for r in rows]


def test_a_zero_on_out_of_state_is_null_and_suppressed():
    out = _parse(_swap(2025, 7, "Out of State", "355", _line(2025, 7, "Out of State", "0")))
    oos = _one(out, "ct:out_of_state", "2025-07")
    assert (oos.value, oos.flags) == (None, ("suppressed",))


def test_a_printed_unknown_count_is_kept():
    out = _parse(_swap(2025, 7, "Unknown", "0", _line(2025, 7, "Unknown", "7")))
    assert (_one(out, "ct:unknown", "2025-07").value, _one(out, "ct:unknown", "2025-07").flags) == (7, ())


def test_a_zero_on_a_town_keeps_its_regions_sum_and_says_it_leaves_some_out(rows):
    # Union (Northeastern Connecticut, 09150) printed 25 in July 2025. Printed as 0, the source's
    # mark for a count under five, it is left out: the region keeps the sum of the towns printed
    # and carries omits_withheld beside derived (flag and keep, decided 2026-12-03 for
    # Massachusetts). Nothing else changes.
    out = _parse(_swap(2025, 7, "Union", "25", _line(2025, 7, "Union", "0")))
    region = _one(out, "ct:09150", "2025-07")
    assert (region.value, region.flags) == (_one(rows, "ct:09150", "2025-07").value - 25, ("derived", "omits_withheld"))
    assert [(r.source_unit_id, r.month) for r, was in zip(out, rows) if (r.value, r.flags) != (was.value, was.flags)] == [("ct:09150", "2025-07")]
    assert not any("omits_withheld" in r.flags for r in rows)  # no town has printed 0 so far


# Refusals.


def test_header_drift_rejected():
    with pytest.raises(ParseError, match="header changed"):
        _parse(_text().replace('"township"', '"town"', 1).encode())


def test_a_name_the_census_file_does_not_have_is_refused():
    with pytest.raises(ParseError, match="'Unionville' is not a town in the Census file"):
        _parse(_swap(2025, 7, "Union", "25", _line(2025, 7, "Unionville", "25")))
    # Case and spacing are not forgiven: a near miss is a name the parser does not know.
    with pytest.raises(ParseError, match="'EAST HARTFORD' is not a town"):
        _parse(_text().replace('"2025","7","TP09","East Hartford"', '"2025","7","TP09","EAST HARTFORD"', 1).encode())


def test_a_month_missing_a_town_is_refused():
    with pytest.raises(ParseError, match=r"2025-07: no row for \['Union'\] \(1 missing\)"):
        _parse(_swap(2025, 7, "Union", "25", None))


def test_a_month_missing_out_of_state_is_refused():
    with pytest.raises(ParseError, match=r"2025-07: no row for \['Out of State'\]"):
        _parse(_swap(2025, 7, "Out of State", "355", None))


def test_duplicate_town_month_rejected():
    with pytest.raises(ParseError, match=r"duplicate town-month \(Union, 2025-07\)"):
        _parse((_text() + _line(2025, 7, "Union", "25") + "\n").encode())


@pytest.mark.parametrize("cell", ["37,82", "37825.0", "-5", "", "*", "$37,825", "37 825"])
def test_a_count_that_is_not_a_whole_number_is_refused(cell):
    with pytest.raises(ParseError, match="2025-07 Hartford: count is not a non-negative integer"):
        _parse(_swap(2025, 7, "Hartford", "37,825", _line(2025, 7, "Hartford", cell)))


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
    earlier = (_text() + _line(2022, 12, "Hartford", "41,000") + "\n" + _line(2022, 12, "Atlantis", "3") + "\n").encode()
    assert [(r.source_unit_id, r.month, r.value) for r in _parse(earlier)] == [(r.source_unit_id, r.month, r.value) for r in rows]


def test_a_census_town_named_like_a_row_with_no_place_is_refused(tmp_path):
    odd = tmp_path / "xw.txt"
    odd.write_bytes(_xw_swap(UNION.replace("Union town", "Unknown town")))
    with pytest.raises(ParseError, match=r"the Census file has a town named \['Unknown'\]"):
        parse_csv(CT_CSV.read_bytes(), vintage="x", raw_sha256="x", crosswalk_path=odd)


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
        parse_csv(CT_CSV.read_bytes(), vintage="x", raw_sha256="x", crosswalk_path=short)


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


def test_parse_command_checks_the_census_files_and_stamps_the_archived_copy(tmp_path, monkeypatch):
    from snap_panel.commands import ct as cmd
    from snap_panel.fetch.archive import archive_bytes, gzip_bytes
    from snap_panel.fetch.census import CB_COUNTY_SOURCE_ID, CT_COUSUB_SOURCE_ID, POPEST_SOURCE_ID

    raw = tmp_path / "data" / "raw"

    def store(source_id: str, name: str, data: bytes, day: int):
        return archive_bytes(source_id, f"https://example.org/{name}", data, raw_dir=raw, fetch_date=dt.date(2026, 12, day), filename=name)

    monkeypatch.setattr(cmd, "RAW_DIR", raw)
    monkeypatch.setattr(cmd, "REPO_ROOT", tmp_path)
    written = {}
    monkeypatch.setattr(cmd, "report", lambda source_id, rows: written.setdefault(source_id, rows) and 0)

    gz = gzip_bytes(CT_CSV.read_bytes())
    store("ct", "g7bd-zbqw.csv.gz", gz, 4)
    assert cmd.parse(argparse.Namespace()) == 1  # no town file archived: said, not guessed
    store(CT_COUSUB_SOURCE_ID, "ct_cou_to_cousub_crosswalk.txt", CROSSWALK.read_bytes(), 4)
    store(CB_COUNTY_SOURCE_ID, "cb_2025_us_county_500k.zip", _boundary_zip(REGION_NAMES), 4)
    store(POPEST_SOURCE_ID, "co-est2025-alldata.csv", POPEST.read_bytes(), 4)
    assert cmd.parse(argparse.Namespace()) == 0
    rows = written["ct"]
    assert len(rows) == 46 * 11
    assert {(r.vintage, r.raw_sha256) for r in rows} == {("2026-12-04", hashlib.sha256(gz).hexdigest())}
    assert gzip.decompress(gz) == CT_CSV.read_bytes()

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
