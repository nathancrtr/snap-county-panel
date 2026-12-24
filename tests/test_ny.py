import json
from pathlib import Path

import polars as pl
import pytest

from snap_panel.crosswalk.ny import CrosswalkError, build_ny_crosswalk, normalise_code
from snap_panel.parse.common import ParseError
from snap_panel.parse.ny import parse_csv

FIX = Path(__file__).parent / "fixtures"
NY_CSV = FIX / "ny" / "dq6j-8u8z_2025on.csv"
COUNTIES = FIX / "census" / "national_county2020_ny.txt"


@pytest.fixture(scope="module")
def rows():
    meta = json.loads(NY_CSV.with_suffix(".json").read_text())
    return parse_csv(NY_CSV.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_known_cells(rows):
    # Read from the data.ny.gov API response on 2026-10-02, not from the parser.
    assert _one(rows, "ny:57", "2026-05", "persons").value == 1877
    assert _one(rows, "ny:57", "2026-05", "households").value == 1178
    assert _one(rows, "ny:57", "2026-05", "benefits_usd").value == 306990
    assert _one(rows, "ny:57", "2026-05", "persons_ta").value == 349
    assert _one(rows, "ny:57", "2026-05", "persons_non_ta").value == 1528
    assert _one(rows, "ny:66", "2026-05", "persons").value == 1685281
    assert _one(rows, "ny:55", "2026-05", "households").value == 42675


def test_geography(rows):
    nyc = _one(rows, "ny:66", "2026-05", "persons")
    assert nyc.county_fips is None and nyc.source_unit_name == "New York City"
    yates = _one(rows, "ny:57", "2026-05", "persons")
    assert yates.county_fips == "36123" and yates.state_fips == "36"
    assert len({r.source_unit_id for r in rows}) == 58
    assert len({r.county_fips for r in rows if r.county_fips}) == 57


def test_zero_padding_normalised(rows):
    # The raw file has both "01" and "1" for Albany; they must collapse to one unit.
    albany = {r.source_unit_id for r in rows if r.source_unit_name == "Albany"}
    assert albany == {"ny:1"}
    assert normalise_code("01") == normalise_code("1") == 1


def test_every_measure_per_district_month(rows):
    months = {r.month for r in rows}
    assert len(rows) == 58 * len(months) * 9


def test_crosswalk_requires_every_county_covered():
    with pytest.raises(CrosswalkError, match="no district"):
        build_ny_crosswalk({66: "New York City", 1: "Albany"}, COUNTIES)


def test_crosswalk_rejects_unknown_and_borough_names():
    names = {i: n for i, n in enumerate(["Albany"], start=1)}
    with pytest.raises(CrosswalkError, match="not a New York county"):
        build_ny_crosswalk({**names, 99: "Gotham"}, COUNTIES)
    with pytest.raises(CrosswalkError, match="borough"):
        build_ny_crosswalk({**names, 98: "Kings"}, COUNTIES)


def test_crosswalk_rejects_another_name_for_district_66():
    with pytest.raises(CrosswalkError, match="district 66 is 'Kings', expected New York City"):
        build_ny_crosswalk({66: "Kings"}, COUNTIES)


def test_full_crosswalk_from_fixture(rows):
    from snap_panel.parse.ny import district_names

    xw = build_ny_crosswalk(district_names(NY_CSV.read_bytes()), COUNTIES)
    assert xw[66].member_county_fips == ("36005", "36047", "36061", "36081", "36085")
    assert xw[40].name == "St. Lawrence" and xw[40].county_fips == "36089"


def test_header_drift_rejected():
    bad = NY_CSV.read_text().replace("Total SNAP Persons", "Persons", 1).encode()
    with pytest.raises(ParseError, match="header"):
        parse_csv(bad, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_a_month_missing_a_district_is_a_partial_month_with_the_grid_complete(capsys):
    # Albany's January 2025 line dropped: AGENTS.md's grid rule makes it a partial month with the
    # district's null rows, as Indiana's parser does, not a silent 9,909-row file and not a refusal.
    text = (FIX / "ny" / "dq6j-8u8z_2025on.csv").read_text(encoding="utf-8-sig")
    line = next(l for l in text.splitlines() if l.startswith("2025,January,1,01,Albany"))
    broken = text.replace(line + "\n", "", 1)
    assert broken != text
    whole = parse_csv(text.encode("utf-8"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    rows = parse_csv(broken.encode("utf-8"), vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    assert len(rows) == len(whole)  # the grid is complete: nine null rows stand in for the line
    albany = [r for r in rows if r.source_unit_id == "ny:1" and r.month == "2025-01"]
    assert len(albany) == 9 and all(r.value is None and r.flags == ("not_reported", "partial_month") for r in albany)
    assert albany[0].county_fips == "36001" and albany[0].source_unit_name == "Albany"
    january = [r for r in rows if r.month == "2025-01"]
    assert all("partial_month" in r.flags for r in january)
    assert not any("partial_month" in r.flags for r in rows if r.month != "2025-01")
    assert "month 2025-01 lacks 1 district(s): Albany (1)" in capsys.readouterr().err
    # A whole file carries no partial month.
    assert not any("partial_month" in r.flags for r in whole)


def test_duplicate_district_month_rejected():
    text = NY_CSV.read_text().splitlines()
    dup = "\n".join(text + [text[1]]).encode()
    with pytest.raises(ParseError, match="duplicate"):
        parse_csv(dup, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def test_blank_cell_is_null_and_flagged():
    text = NY_CSV.read_text().splitlines()
    parts = text[1].split(",")
    parts[6] = ""  # Total SNAP Persons
    patched = "\n".join([text[0], ",".join(parts)] + text[2:]).encode()
    rows = parse_csv(patched, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    unit = f"ny:{int(parts[3])}"
    month = f"{int(parts[0]):04d}-{int(parts[2]):02d}"
    r = [x for x in rows if x.source_unit_id == unit and x.month == month and x.measure == "persons"][0]
    assert r.value is None and r.flags == ("suppressed",)


def test_component_mismatch_flagged():
    text = NY_CSV.read_text().splitlines()
    parts = text[1].split(",")
    parts[6] = str(int(parts[6]) + 1)
    patched = "\n".join([text[0], ",".join(parts)] + text[2:]).encode()
    rows = parse_csv(patched, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)
    unit = f"ny:{int(parts[3])}"
    month = f"{int(parts[0]):04d}-{int(parts[2]):02d}"
    r = [x for x in rows if x.source_unit_id == unit and x.month == month and x.measure == "persons"][0]
    assert "component_mismatch" in r.flags


# ---- The portal's new export (from 2026-12-03): every field quoted, counts grouped in threes

NY_EXPORT = FIX / "ny" / "dq6j-8u8z_export_2026.csv"


def _parse_export(data: bytes):
    return parse_csv(data, vintage="2026-12-03", raw_sha256="x", county_codes_path=COUNTIES)


def test_grouped_counts_in_the_new_export():
    # Read from the archived CSV by eye. Albany (01), September 2026: "16,667","28,467","5,609,615",
    # TA "5,398","7,256","1,703,147". New York City (66): "974,109","1,604,843","380,740,790".
    # Yates (57): "1,094","1,658","270,167". Albany, July 2026: "16,746","28,647".
    rows = _parse_export(NY_EXPORT.read_bytes())
    assert _one(rows, "ny:1", "2026-09", "households").value == 16667
    assert _one(rows, "ny:1", "2026-09", "persons").value == 28467
    assert _one(rows, "ny:1", "2026-09", "benefits_usd").value == 5609615
    assert _one(rows, "ny:1", "2026-09", "persons_ta").value == 7256
    assert _one(rows, "ny:66", "2026-09", "persons").value == 1604843
    assert _one(rows, "ny:66", "2026-09", "benefits_usd").value == 380740790
    assert _one(rows, "ny:57", "2026-09", "households").value == 1094
    assert _one(rows, "ny:1", "2026-07", "persons").value == 28647
    assert not [r for r in rows if r.flags]


@pytest.mark.parametrize("cell", ["28,46", "2,8467", "28467.0", "$28,467", "28 467", "-28,467", "28,467,"])
def test_misgrouped_count_in_the_new_export_rejected(cell):
    text = NY_EXPORT.read_text()
    assert text.count('"28,467"') == 1
    with pytest.raises(ParseError, match="Total SNAP Persons: non-integer value"):
        _parse_export(text.replace('"28,467"', f'"{cell}"').encode())
