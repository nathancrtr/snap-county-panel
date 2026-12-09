import dataclasses
import json
import re
import zlib
from pathlib import Path
from urllib.parse import unquote

import pytest

from snap_panel.commands.in_ import expected_unit
from snap_panel.crosswalk.in_ import N_COUNTIES, in_counties
from snap_panel.fetch.archive import read_log
from snap_panel.fetch.in_ import discover
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.in_ import MEASURES, STATE_UNIT_ID, Report, read_report, select_rows, unit_from_file_name
from snap_panel.paths import RAW_DIR

FIX = Path(__file__).parent / "fixtures"
NOV = FIX / "in" / "20250111005701_MMR-Shelby-en-us.pdf"  # Shelby County, November 2024
DEC = FIX / "in" / "20250210191654_MMR-Shelby-en-us.pdf"  # Shelby County, December 2024
STATE_OCT = FIX / "in" / "MMR-STATEWIDE-en-us_Oct2024.pdf"  # Statewide, October 2024
IN_INDEX = FIX / "in" / "index.html"
COUNTIES = FIX / "census" / "national_county2020_in.txt"
SHELBY = "in:18145"
# The text stream of the SNAP table page; "Average issuance per household" appears nowhere else.
SNAP_TABLE = b"Average issuance per household"
ZIP_TABLE = b"Totals"


def _read(path: Path, data: bytes | None = None, **kw) -> Report:
    meta = json.loads(path.with_suffix(".json").read_text())
    return read_report(data or path.read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["raw_sha256"], where=meta["from_archive"], **kw)


def _mangle(data: bytes, old: bytes, new: bytes, within: bytes) -> bytes:
    """Replace `old` with `new` in the Flate content stream that also contains `within`,
    recompressing in place and padding so every byte offset in the xref stays valid."""
    for m in re.finditer(rb"<<([^<>]*)>>stream\r?\n", data):
        length = re.search(rb"/Length(\s+)(\d+)", m.group(1))
        if b"/FlateDecode" not in m.group(1) or not length:
            continue
        n, start = int(length.group(2)), m.end()
        try:
            text = zlib.decompress(data[start : start + n])
        except zlib.error:
            continue
        if within not in text or old not in text:
            continue
        text = text.replace(old, new, 1)
        # The producer's settings are unknown; any that fit the original length will do.
        z = min(
            (_deflate(text, level, mem) for level in range(1, 10) for mem in range(1, 10)),
            key=len,
        )
        assert len(z) <= n, f"recompressed stream is {len(z)} bytes, {n} available"
        width = len(length.group(1)) + len(length.group(2))
        field = b"/Length" + str(len(z)).rjust(width).encode()
        dict_start = m.start(1)
        head = data[: dict_start + length.start()] + field + data[dict_start + length.end() : start]
        return head + z + b"\n" * (n - len(z)) + data[start + n :]
    raise AssertionError(f"{old!r} not in a stream containing {within!r}")


def _deflate(text: bytes, level: int, mem: int) -> bytes:
    c = zlib.compressobj(level, zlib.DEFLATED, 15, mem)
    return c.compress(text) + c.flush()


@pytest.fixture(scope="module")
def nov():
    return _read(NOV)


@pytest.fixture(scope="module")
def dec():
    return _read(DEC)


@pytest.fixture(scope="module")
def state_oct():
    return _read(STATE_OCT)


@pytest.fixture(scope="module")
def selected(nov, dec, state_oct):
    return select_rows([dec, state_oct, nov], county_codes_path=COUNTIES)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_report_cells(nov):
    # Read by eye from the rendered fixture, page 6 (footer "Page 5 of 9"), SNAP table;
    # columns November 2024, October 2024, November 2023.
    assert nov.unit_name == "Shelby County"
    assert nov.month == "2024-11"
    assert nov.column_months == ("2024-11", "2024-10", "2023-11")
    assert nov.values["benefits_usd"] == (610118, 629159, 652808)  # Total issuance
    assert nov.values["households"] == (1571, 1612, 1687)  # Number of households receiving SNAP benefits
    assert nov.values["persons"] == (3164, 3235, 3390)  # Number of recipients
    assert nov.values["applications"] == (171, 206, 210)  # Number of Applications
    assert set(nov.values) == {"benefits_usd", "households", "persons", "applications"}


def test_statewide_report_cells(state_oct):
    # Read by eye from the rendered fixture, page 6 (footer "Page 5 of 8"), SNAP table;
    # columns October 2024, September 2024, October 2023. This report has no ZIP table.
    assert state_oct.unit_name == "Statewide"
    assert state_oct.column_months == ("2024-10", "2024-09", "2023-10")
    assert state_oct.values["benefits_usd"] == (122775640, 122563736, 123572940)
    assert state_oct.values["households"] == (290103, 292940, 292101)
    assert state_oct.values["persons"] == (609551, 612340, 612855)
    assert state_oct.values["applications"] == (43271, 41006, 46420)


def test_each_month_comes_from_the_most_direct_report(selected, nov, dec):
    rows, disagreements = selected
    check_unique(rows)
    # November 2024 is the November report's own month and the December report's prior month.
    # Values from the November report's page 6 (December's prior column prints the same).
    # Shelby is the only county in the archive, so every month is partial (see test_absent_counties...).
    r = _one(rows, SHELBY, "2024-11", "persons")
    assert (r.value, r.flags, r.raw_sha256, r.vintage) == (3164, ("partial_month",), nov.raw_sha256, "2025-01-11")
    # December 2024, the December report's own month (its page 6: $610,823, 1,566 households).
    assert _one(rows, SHELBY, "2024-12", "benefits_usd").value == 610823
    assert _one(rows, SHELBY, "2024-12", "households").flags == ("partial_month",)
    # October 2024 is printed only as the November report's prior month.
    r = _one(rows, SHELBY, "2024-10", "persons")
    assert (r.value, r.flags) == (3235, ("from_prior_month_column", "partial_month"))
    # December 2023 only as the December report's year-ago column (1,702 households).
    r = _one(rows, SHELBY, "2023-12", "households")
    assert (r.value, r.flags, r.raw_sha256) == (1702, ("from_year_ago_column", "partial_month"), dec.raw_sha256)
    assert disagreements == []


def test_units_months_and_names(selected):
    rows, _ = selected
    shelby = [r for r in rows if r.source_unit_id == SHELBY]
    printed = {r.month for r in shelby if r.value is not None}
    assert printed == {"2023-11", "2023-12", "2024-10", "2024-11", "2024-12"}
    assert all(r.county_fips == "18145" and r.state_fips == "18" and r.source_unit_name == "Shelby County" for r in shelby)
    # The grid runs from the first county month to the last: 14 months, the other 9 null.
    assert len(shelby) == 14 * 4
    assert {r.month for r in shelby if r.value is None} == {"2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06", "2024-07", "2024-08", "2024-09"}


def test_absent_counties_get_null_rows_and_the_month_is_partial(nov, dec):
    rows, _ = select_rows([dec, nov], county_codes_path=COUNTIES)
    check_unique(rows)
    counties = [r for r in rows if r.source_unit_id != STATE_UNIT_ID]
    # 92 counties, 14 months (2023-11 to 2024-12), 4 measures; Shelby printed in 5 of them.
    assert len(counties) == N_COUNTIES * 14 * 4
    absent = [r for r in counties if r.source_unit_id != SHELBY]
    assert all(r.value is None and r.flags == ("not_reported", "partial_month") and r.raw_sha256 is None for r in absent)
    # As of the archive's latest fetch, which is December's capture.
    assert {r.vintage for r in absent} == {dec.vintage} and dec.vintage > nov.vintage
    # Census names for counties no report printed; Shelby's 18145 is in the list once.
    r = _one(rows, "in:18141", "2024-11", "persons")
    assert (r.county_fips, r.source_unit_name) == ("18141", "St. Joseph County")
    assert all("partial_month" in r.flags for r in counties)
    # The statewide row is complete in itself: never partial.
    assert not [r for r in rows if r.source_unit_id == STATE_UNIT_ID and "partial_month" in r.flags]


def test_a_complete_month_is_not_partial_and_a_gap_month_is_all_null():
    names = sorted(in_counties(COUNTIES))
    names = [n for n in names if n not in ("Dekalb County", "Lagrange County", "Laporte County", "Saint Joseph County")]
    july = [_county_report(n, 10) for n in names]
    # One county's September report: August printed as its prior month, September as its own.
    sept = Report("Shelby County", "2025-09", ("2025-09", "2025-08", "2024-09"), {m: (7, 8, 9) for m in MEASURES}, "2025-10-31", "sha-sept", "sept")
    rows, _ = select_rows([*july, sept], county_codes_path=COUNTIES)
    check_unique(rows)
    by_month = {}
    for r in rows:
        by_month.setdefault(r.month, []).append(r)
    assert not [r for r in by_month["2025-07"] if "partial_month" in r.flags or r.value is None]
    for month in ("2025-08", "2025-09"):
        assert len(by_month[month]) == N_COUNTIES * 4
        assert all("partial_month" in r.flags for r in by_month[month])
        assert len([r for r in by_month[month] if r.value is None]) == (N_COUNTIES - 1) * 4
    assert _one(rows, SHELBY, "2025-08", "persons").flags == ("from_prior_month_column", "partial_month")
    assert _one(rows, SHELBY, "2025-09", "persons").flags == ("partial_month",)
    # The July reports' year-ago column makes 2024-07 the first county month, so the grid
    # runs 2024-07 to 2025-09: 15 months. 2024-07 and 2025-06 are complete from the
    # year-ago and prior-month columns; 2024-08 to 2025-05 are all null.
    assert sorted(by_month) == [f"2024-{m:02d}" for m in range(7, 13)] + [f"2025-{m:02d}" for m in range(1, 10)]
    for month in ("2024-07", "2025-06"):
        assert len(by_month[month]) == N_COUNTIES * 4 and not [r for r in by_month[month] if r.value is None or "partial_month" in r.flags]
    assert len(by_month["2025-03"]) == N_COUNTIES * 4 and all(r.value is None for r in by_month["2025-03"])


def test_state_rows(selected):
    rows, _ = selected
    st = [r for r in rows if r.source_unit_id == STATE_UNIT_ID]
    assert all(r.county_fips is None and r.source_unit_name == "Statewide" for r in st)
    # Statewide October 2024 report, page 6.
    assert _one(rows, STATE_UNIT_ID, "2024-10", "persons").flags == ("state_total",)
    r = _one(rows, STATE_UNIT_ID, "2024-09", "households")
    assert (r.value, r.flags) == (292940, ("from_prior_month_column", "state_total"))
    r = _one(rows, STATE_UNIT_ID, "2023-10", "applications")
    assert (r.value, r.flags) == (46420, ("from_year_ago_column", "state_total"))


def test_a_differing_printing_is_reported_and_the_direct_one_kept(nov, dec):
    # Restate November 2024 persons in the December report's prior-month column.
    v = dict(dec.values)
    v["persons"] = (v["persons"][0], 3200, v["persons"][2])
    revised = dataclasses.replace(dec, values=v, raw_sha256="revised")
    rows, disagreements = select_rows([revised, nov], county_codes_path=COUNTIES)
    assert _one(rows, SHELBY, "2024-11", "persons").value == 3164
    assert len(disagreements) == 1
    d = disagreements[0]
    assert (d.month, d.measure, d.kept, d.other) == ("2024-11", "persons", 3164, 3200)
    assert d.kept_from == "2024-11 report, report month" and d.other_from == "2024-12 report, prior month"


def test_identical_files_are_read_once_with_the_earliest_vintage(nov):
    later = dataclasses.replace(nov, vintage="2026-10-03")
    rows, _ = select_rows([later, nov], county_codes_path=COUNTIES)
    check_unique(rows)
    assert {r.vintage for r in rows if r.value is not None} == {"2025-01-11"}


def _county_report(name: str, persons: int) -> Report:
    vals = {m: (persons, persons, persons) for m in ("benefits_usd", "households", "persons", "applications")}
    return Report(name, "2025-07", ("2025-07", "2025-06", "2024-07"), vals, "2025-08-31", f"sha-{name}", name)


def test_state_row_differing_from_a_complete_county_sum_is_flagged():
    names = sorted(in_counties(COUNTIES))
    names = [n for n in names if n not in ("Dekalb County", "Lagrange County", "Laporte County", "Saint Joseph County")]
    assert len(names) == N_COUNTIES
    counties = [_county_report(n, 10) for n in names]
    state = dataclasses.replace(_county_report("Statewide", 920), raw_sha256="sha-state")
    rows, _ = select_rows([*counties, state], county_codes_path=COUNTIES)
    assert "component_mismatch" not in _one(rows, STATE_UNIT_ID, "2025-07", "persons").flags
    state = dataclasses.replace(_county_report("Statewide", 921), raw_sha256="sha-state")
    rows, _ = select_rows([*counties, state], county_codes_path=COUNTIES)
    assert _one(rows, STATE_UNIT_ID, "2025-07", "persons").flags == ("state_total", "component_mismatch")
    # With a county missing the sum is not checked.
    rows, _ = select_rows([*counties[1:], state], county_codes_path=COUNTIES)
    assert _one(rows, STATE_UNIT_ID, "2025-07", "persons").flags == ("state_total",)


def test_months_before_2023_are_dropped(nov):
    old = dataclasses.replace(nov, month="2023-01", column_months=("2023-01", "2022-12", "2022-01"), raw_sha256="old")
    rows, _ = select_rows([old], county_codes_path=COUNTIES)
    assert {r.month for r in rows} == {"2023-01"}


def test_identity_mangle_still_parses():
    data = NOV.read_bytes()
    assert _read(NOV, _mangle(data, b"[(3,164)]TJ", b"[(3,164)]TJ", SNAP_TABLE)).values["persons"][0] == 3164


def test_zip_totals_must_match_the_table():
    # ZIP table Totals line (page 7): recipients 3,164 -> 3,165.
    bad = _mangle(NOV.read_bytes(), b"/R6 8 Tf\n[(3,164)]TJ", b"/R6 8 Tf\n[(3,165)]TJ", ZIP_TABLE)
    with pytest.raises(ParseError, match=r"page 7: ZIP Totals 1571 households, 3165 recipients"):
        _read(NOV, bad)


def test_column_months_must_be_the_month_before_and_the_year_before():
    bad = _mangle(NOV.read_bytes(), b"[(October 2024)]TJ", b"[(October 2023)]TJ", SNAP_TABLE)
    with pytest.raises(ParseError, match="page 6: column months"):
        _read(NOV, bad)


def test_changed_row_label_is_refused():
    bad = _mangle(NOV.read_bytes(), b"[(Number of recipients)]TJ", b"[(Number of recipientz)]TJ", SNAP_TABLE)
    with pytest.raises(ParseError, match="expected row 'Number of recipients'"):
        _read(NOV, bad)


def test_file_name_must_agree_with_the_cover():
    with pytest.raises(ParseError, match="cover names 'Shelby County', the file name 'Adams County'"):
        _read(NOV, expected_unit="Adams County")


def test_unknown_county_is_refused(nov):
    with pytest.raises(ParseError, match="not an Indiana county"):
        select_rows([dataclasses.replace(nov, unit_name="Shelbyx County")], county_codes_path=COUNTIES)


def test_expected_unit_from_archive_names():
    assert expected_unit("data/raw/in/2025-01-11/20250111005701_MMR-Shelby-en-us.pdf") == "Shelby County"
    assert expected_unit("data/raw/in/2026-10-03/MMR-Saint Joseph-en-us.pdf") == "Saint Joseph County"
    assert expected_unit("data/raw/in/2026-10-03/JAN2026-MMR-STATEWIDE-en-us.pdf") == "Statewide"
    assert expected_unit("data/raw/in/2026-10-03/May2026MMR-Statewide.pdf") == "Statewide"
    with pytest.raises(ValueError):
        expected_unit("data/raw/in/2026-10-03/index.pdf")


# Every statewide file name in the fetch log as of 2026-11-16, as archived.
ARCHIVED_STATEWIDE = (
    "August2026MMR-STATEWIDE-en-us.pdf", "DEC2025MMR-STATEWIDE-en-us.pdf", "JAN2026-MMR-STATEWIDE-en-us.pdf",
    "June2026MMR-Statewide.pdf", "MMR-STATEWIDE-en-us-Apr-2024.pdf", "MMR-STATEWIDE-en-us-Feb-2024.pdf",
    "MMR-STATEWIDE-en-us-Jan-24.pdf", "MMR-STATEWIDE-en-us-July-24.pdf", "MMR-STATEWIDE-en-us-June-24.pdf",
    "MMR-STATEWIDE-en-us-May-24.pdf", "MMR-STATEWIDE-en-us1-2025.pdf", "MMR-STATEWIDE-en-usAPR2025.pdf",
    "MMR-STATEWIDE-en-usAug2025.pdf", "MMR-STATEWIDE-en-usAugust2024.pdf", "MMR-STATEWIDE-en-usDEC2024.pdf",
    "MMR-STATEWIDE-en-usFeb2026.pdf", "MMR-STATEWIDE-en-usFeb25.pdf", "MMR-STATEWIDE-en-usJuly2025.pdf",
    "MMR-STATEWIDE-en-usJune2025.pdf", "MMR-STATEWIDE-en-usMARCH2025.pdf", "MMR-STATEWIDE-en-usMar2026.pdf",
    "MMR-STATEWIDE-en-usMay2025.pdf", "MMR-STATEWIDE-en-usNOV2024.pdf", "MMR-STATEWIDE-en-usSept2024.pdf",
    "MMR-STATEWIDE-en-usSept2025.pdf", "MMR-STATEWIDE-en-us_MAR_2024.pdf", "MMR-STATEWIDE-en-us_Oct2024.pdf",
    "MMRApr2026Statewide.pdf", "May2026MMR-Statewide.pdf", "NOV2025MMR-STATEWIDE-en-us.pdf",
    "OCT2025MMR-STATEWIDE-en-us.pdf", "Sept2026MMR-STATEWIDE-en-us.pdf",
)
# Shapes from the Wayback listing; the bare one is also county-shaped.
WAYBACK_STATEWIDE = ("MMR-STATEWIDE-en-us.pdf", "mmr-statewide-en-us_feb16.pdf", "MMR-STATEWIDE-en-us_April_2018.pdf")
# Linked on the statistics page on 2026-12-04, not yet archived.
JULY_2026 = "MMR_SW_Jul2026.pdf"


def _old_rule(name: str) -> str:
    """expected_unit as it was before 2026-12-04, the oracle for names archived until then."""
    name = re.sub(r"^\d{14}_", "", Path(name).name)
    if "statewide" in name.lower():
        return "Statewide"
    county = re.fullmatch(r"MMR-(.+)-en-us\.pdf", name).group(1)
    return f"{county} County"


def test_statewide_names_archived_and_new():
    assert len(ARCHIVED_STATEWIDE) == 32
    for name in (*ARCHIVED_STATEWIDE, *WAYBACK_STATEWIDE, JULY_2026):
        for path in (f"data/raw/in/2026-12-07/{name}", f"data/raw/in/2025-02-18/20250218000000_{name}"):
            assert expected_unit(path) == "Statewide", path
    # The forms an href or a Wayback original takes.
    assert unit_from_file_name(f"https://www.in.gov/fssa/dfr/files/statewide-mmr/{JULY_2026}") == "Statewide"
    assert unit_from_file_name("SW-MMR-Aug2026.pdf") == unit_from_file_name("MMR-SW.pdf") == "Statewide"


def test_county_names_stay_counties():
    assert expected_unit("data/raw/in/2026-10-03/MMR-Switzerland-en-us.pdf") == "Switzerland County"
    assert expected_unit("data/raw/in/2025-10-30/20251030231211_MMR-Swiss-en-us.pdf") == "Swiss County"
    assert unit_from_file_name("https://www.in.gov/fssa/dfr/files/MMR-Saint%20Joseph-en-us.pdf") == "Saint Joseph County"
    assert unit_from_file_name("/fssa/dfr/files/statewide-mmr/MMR-Shelby-en-us.pdf") == "Shelby County"  # the folder is not read
    county_urls, _ = discover(IN_INDEX.read_text(encoding="utf-8"))
    assert [unit_from_file_name(u) for u in county_urls] == [_old_rule(unquote(u)) for u in county_urls]


@pytest.mark.parametrize("name", ["index.pdf", "MMRJul2026SW.pdf", "MMR-Shelby-2026.pdf", "SWMMR-Jul2026.pdf", "Report.pdf"])
def test_a_name_of_neither_kind_is_refused_with_what_to_do(name):
    with pytest.raises(ParseError, match=r"neither a county report name .* add the name to unit_from_file_name in parse/in_\.py"):
        expected_unit(f"data/raw/in/2026-12-07/{name}")


# The day the rule changed. No Indiana fetch has that date; the fetches before it end on
# 2026-11-09 and the next is 2026-12-07, whose names are new to the old rule.
OLD_RULE_THROUGH = "2026-12-04"


@pytest.mark.skipif(not (RAW_DIR / "fetch_log.jsonl").exists(), reason="data/raw submodule not checked out")
def test_every_archived_name_keeps_its_class():
    # The real archive; test_statewide_names_archived_and_new is its twin for CI. A file is
    # dated by its directory, data/raw/in/<fetch date>/<file>. Through 2026-12-04 every name
    # classifies as the old rule did, and the statewide names are the ones pinned above.
    paths = [r.path for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == "in" and r.path and r.path.endswith(".pdf")]
    old = [p for p in paths if Path(p).parts[-2] <= OLD_RULE_THROUGH]
    assert all(expected_unit(p) == _old_rule(p) for p in old)
    assert {Path(p).name for p in old if expected_unit(p) == "Statewide"} == set(ARCHIVED_STATEWIDE)
    assert len({_old_rule(p) for p in old} - {"Statewide"}) == N_COUNTIES
    # Indiana names each month's statewide report anew. A later name classifies as Statewide or as
    # a county the crosswalk knows; one of neither kind stops expected_unit, the guard
    # test_a_name_of_neither_kind_is_refused_with_what_to_do pins. This does not say a later
    # name has the right class of the two. The guard for that is read_report's check of the
    # name against the report's cover at parse time
    # (test_a_statewide_report_under_the_new_name_reaches_the_cover_check).
    counties = set(in_counties(COUNTIES))
    for p in paths:
        if Path(p).parts[-2] > OLD_RULE_THROUGH:
            assert expected_unit(p) == "Statewide" or expected_unit(p) in counties, p


def test_a_july_2026_statewide_report_replaces_the_august_prior_month_column():
    aug_vals = {m: (200, 100, 0) for m in MEASURES}
    jul_vals = {m: (101, 90, 0) for m in MEASURES}
    aug = Report("Statewide", "2026-08", ("2026-08", "2026-07", "2025-08"), aug_vals, "2026-10-24", "sha-aug", "aug")
    # Archived after the August report, as it will be.
    jul = Report("Statewide", "2026-07", ("2026-07", "2026-06", "2025-07"), jul_vals, "2026-12-07", "sha-jul", f"data/raw/in/2026-12-07/{JULY_2026}")
    rows, disagreements = select_rows([aug], county_codes_path=COUNTIES)
    assert _one(rows, STATE_UNIT_ID, "2026-07", "persons").flags == ("from_prior_month_column", "state_total")
    rows, disagreements = select_rows([aug, jul], county_codes_path=COUNTIES)
    r = _one(rows, STATE_UNIT_ID, "2026-07", "persons")
    assert (r.value, r.flags, r.raw_sha256, r.vintage) == (101, ("state_total",), "sha-jul", "2026-12-07")
    assert [(d.month, d.kept, d.other, d.other_from) for d in disagreements if d.measure == "persons"] == [
        ("2026-07", 101, 100, "2026-08 report, prior month")
    ]


def test_a_statewide_report_under_the_new_name_reaches_the_cover_check():
    # The October 2024 statewide fixture, as though stored under the July 2026 name.
    assert _read(STATE_OCT, expected_unit=expected_unit(f"data/raw/in/2026-12-07/{JULY_2026}")).unit_name == "Statewide"
    with pytest.raises(ParseError, match="cover names 'Statewide', the file name 'Shelby County'"):
        _read(STATE_OCT, expected_unit=expected_unit("data/raw/in/2026-12-07/MMR-Shelby-en-us.pdf"))


def test_every_linked_county_maps_to_its_own_census_county():
    county_urls, _ = discover(IN_INDEX.read_text(encoding="utf-8"))
    lookup = in_counties(COUNTIES)
    fips = {lookup[expected_unit(unquote(u))].county_fips for u in county_urls}
    census = {line.split("|")[1] + line.split("|")[2] for line in COUNTIES.read_text().splitlines()[1:]}
    assert len(fips) == N_COUNTIES and fips == census
    # The four names printed differently from Census.
    assert lookup["Saint Joseph County"].county_fips == "18141"
    assert lookup["Dekalb County"].county_fips == lookup["DeKalb County"].county_fips == "18033"
