import json
from pathlib import Path

import pytest

from snap_panel.crosswalk.pa import CrosswalkError, build_pa_crosswalk
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.pa import DEFECT_FLAG, STATE_UNIT_ID, parse_csv

FIX = Path(__file__).parent / "fixtures"
PA_CSV = FIX / "pa" / "kd9x-cq7y_trimmed.csv"
COUNTIES = FIX / "census" / "national_county2020_pa.txt"

# Column positions in the export (no field is quoted in this file).
DATE, CODE, FIPS, NAME, PERSONS, DOLLARS = 5, 6, 7, 8, 9, 10


def _parse(data: bytes):
    return parse_csv(data, vintage="x", raw_sha256="x", county_codes_path=COUNTIES)


def _lines() -> list[list[str]]:
    return [ln.split(",") for ln in PA_CSV.read_text().splitlines()]


def _join(lines: list[list[str]]) -> bytes:
    return "\n".join(",".join(p) for p in lines).encode()


def _edit(date: str, name: str, col: int, value: str) -> bytes:
    lines = _lines()
    hits = [p for p in lines if p[DATE] == date and p[NAME] == name]
    assert len(hits) == 1, (date, name)
    hits[0][col] = value
    return _join(lines)


@pytest.fixture(scope="module")
def rows():
    meta = json.loads(PA_CSV.with_suffix(".json").read_text())
    return parse_csv(PA_CSV.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], county_codes_path=COUNTIES)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_known_cells(rows):
    # Read from the archived CSV by eye (rows for 07/2025 and Warren), not from the parser.
    assert _one(rows, STATE_UNIT_ID, "2025-07", "persons").value == 1956135
    assert _one(rows, STATE_UNIT_ID, "2025-07", "benefits_usd").value == 352858799
    assert _one(rows, "pa:01", "2025-07", "persons").value == 8952  # Adams
    assert _one(rows, "pa:01", "2025-07", "benefits_usd").value == 1459889
    assert _one(rows, "pa:51", "2025-07", "persons").value == 476720  # Philadelphia
    assert _one(rows, "pa:57", "2025-07", "persons").value == 601  # Sullivan
    assert _one(rows, "pa:67", "2025-07", "benefits_usd").value == 10496086  # York
    assert _one(rows, "pa:62", "2024-02", "benefits_usd").value == 956358  # Warren
    assert _one(rows, STATE_UNIT_ID, "2025-08", "persons").value == 1936432


def test_geography(rows):
    adams = _one(rows, "pa:01", "2025-07", "persons")
    assert adams.county_fips == "42001" and adams.source_unit_name == "Adams" and adams.state_fips == "42"
    assert _one(rows, "pa:51", "2025-07", "persons").county_fips == "42101"
    assert _one(rows, "pa:67", "2025-07", "persons").county_fips == "42133"
    state = _one(rows, STATE_UNIT_ID, "2025-07", "persons")
    assert state.county_fips is None and state.flags == ("state_total",) and state.source_unit_name == "Statewide"
    assert len({r.county_fips for r in rows if r.county_fips}) == 67
    assert len({r.source_unit_id for r in rows}) == 68


def test_window_and_shape(rows):
    # December 2022 is in the fixture and before the window; the other six months are kept.
    assert sorted({r.month for r in rows}) == ["2023-12", "2024-01", "2024-02", "2025-06", "2025-07", "2025-08"]
    assert len(rows) == 6 * 68 * 2
    assert {r.measure for r in rows} == {"persons", "benefits_usd"}
    check_unique(rows)


def test_january_2024_dollars_null_and_flagged(rows):
    jan = [r for r in rows if r.month == "2024-01" and r.measure == "benefits_usd"]
    assert len(jan) == 68 and all(r.value is None and DEFECT_FLAG in r.flags for r in jan)
    assert _one(rows, STATE_UNIT_ID, "2024-01", "benefits_usd").flags == ("state_total", DEFECT_FLAG)
    # Persons that month are sound and kept: Warren 6,065, Statewide 2,027,407.
    assert _one(rows, "pa:62", "2024-01", "persons").value == 6065
    assert _one(rows, STATE_UNIT_ID, "2024-01", "persons").value == 2027407
    assert not any(DEFECT_FLAG in r.flags for r in rows if r.month != "2024-01" or r.measure != "benefits_usd")


def test_counties_sum_to_statewide(rows):
    assert not any("component_mismatch" in r.flags for r in rows)


def test_component_mismatch_flagged():
    out = _parse(_edit("07/2025", "Adams", PERSONS, "8953"))
    assert "component_mismatch" in _one(out, STATE_UNIT_ID, "2025-07", "persons").flags
    assert "component_mismatch" not in _one(out, STATE_UNIT_ID, "2025-07", "benefits_usd").flags


def test_header_drift_rejected():
    bad = PA_CSV.read_text().replace("SNAP Individuals", "SNAP Persons", 1).encode()
    with pytest.raises(ParseError, match="header"):
        _parse(bad)


def test_month_short_a_county_rejected():
    lines = [p for p in _lines() if not (p[DATE] == "07/2025" and p[NAME] == "Adams")]
    with pytest.raises(ParseError, match="2025-07: 67 rows, expected 68"):
        _parse(_join(lines))


def test_duplicate_county_month_rejected():
    lines = _lines()
    dup = next(p for p in lines if p[DATE] == "07/2025" and p[NAME] == "York")
    with pytest.raises(ParseError, match="duplicate county-month"):
        _parse(_join(lines + [list(dup)]))


@pytest.mark.parametrize("cell", ["", "8952.5", "n/a", "-3"])
def test_non_integer_count_rejected(cell):
    with pytest.raises(ParseError, match="SNAP Individuals"):
        _parse(_edit("07/2025", "Adams", PERSONS, cell))


def test_date_disagreeing_with_month_rejected():
    with pytest.raises(ParseError, match="Date"):
        _parse(_edit("07/2025", "Adams", DATE, "08/2025"))


def test_county_name_checked_against_census():
    with pytest.raises(ParseError, match="Census"):
        _parse(_join([[*p[:NAME], "Warrne", *p[NAME + 1:]] if p[NAME] == "Warren" else p for p in _lines()]))


def test_halved_statewide_dollars_rejected():
    # A repeat of January 2024 in another month: August 2025 statewide at a third of July's.
    with pytest.raises(ParseError, match="2025-08: statewide SNAP Dollars .* under half"):
        _parse(_edit("08/2025", "Statewide", DOLLARS, "117619600"))


def test_corrected_january_2024_rejected():
    # If a later vintage fixes January 2024, the null must be lifted on purpose.
    with pytest.raises(ParseError, match="2024-01: .* no longer look defective"):
        _parse(_edit("01/2024", "Statewide", DOLLARS, "367347920"))


def test_crosswalk_refuses_unknown_fips_and_gaps():
    with pytest.raises(CrosswalkError, match="not a Pennsylvania county"):
        build_pa_crosswalk({"01": ("002", "Adams")}, COUNTIES)
    with pytest.raises(CrosswalkError, match="no row"):
        build_pa_crosswalk({"01": ("001", "Adams")}, COUNTIES)
    with pytest.raises(CrosswalkError, match="two county codes share a FIPS code"):
        build_pa_crosswalk({"01": ("001", "Adams"), "68": ("001", "Adams")}, COUNTIES)


# ---- The portal's new export (from 2026-12-03): every field quoted, counts grouped in threes, dollars with a $

PA_EXPORT = FIX / "pa" / "kd9x-cq7y_export_trimmed.csv"


def test_grouped_counts_and_dollars_in_the_new_export():
    # Read from the archived CSV by eye, rows for 10/2026: Statewide "1,701,906","$324,697,292";
    # Adams "7,997","$1,330,807"; Philadelphia "409,386","$86,760,094"; Sullivan "531","$86,748".
    rows = _parse(PA_EXPORT.read_bytes())
    assert _one(rows, STATE_UNIT_ID, "2026-10", "persons").value == 1701906
    assert _one(rows, STATE_UNIT_ID, "2026-10", "benefits_usd").value == 324697292
    assert _one(rows, "pa:01", "2026-10", "persons").value == 7997
    assert _one(rows, "pa:01", "2026-10", "benefits_usd").value == 1330807
    assert _one(rows, "pa:51", "2026-10", "persons").value == 409386
    assert _one(rows, "pa:57", "2026-10", "persons").value == 531
    assert _one(rows, "pa:57", "2026-10", "benefits_usd").value == 86748
    assert {r.month for r in rows} == {"2023-12", "2024-01", "2024-02", "2026-09", "2026-10"}
    # January 2024 dollars are still the defect, null and flagged, in this export too.
    assert _one(rows, STATE_UNIT_ID, "2024-01", "benefits_usd").value is None
    assert not [r for r in rows if "component_mismatch" in r.flags]


@pytest.mark.parametrize("cell", ["$7,997", "7,99", "79,97", "7997.0", "7 997", "-7,997"])
def test_misprinted_count_in_the_new_export_rejected(cell):
    text = PA_EXPORT.read_text()
    old = '"Adams","7,997","$1,330,807"'
    assert text.count(old) == 1
    with pytest.raises(ParseError, match="SNAP Individuals"):
        _parse(text.replace(old, f'"Adams","{cell}","$1,330,807"').encode())


@pytest.mark.parametrize("cell", ["$$1,330,807", "1,330,807$", "$1,330,807.00", "$1330,807", "($1,330,807)"])
def test_misprinted_dollars_in_the_new_export_rejected(cell):
    text = PA_EXPORT.read_text()
    old = '"Adams","7,997","$1,330,807"'
    with pytest.raises(ParseError, match="SNAP Dollars"):
        _parse(text.replace(old, f'"Adams","7,997","{cell}"').encode())
