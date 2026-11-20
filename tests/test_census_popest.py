import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch.census import POPEST_SOURCE_ID, POPEST_URLS, fetch_popest
from snap_panel.parse.census_popest import (
    AGESEX_FILES,
    CT_LEGACY_COUNTIES,
    CT_PLANNING_REGIONS,
    parse_agesex,
    parse_files,
    parse_totals,
    to_dataframe,
)
from snap_panel.parse.common import ParseError

FIX = Path(__file__).parent / "fixtures" / "census_popest"
NAMES = ("co-est2025-alldata.csv", "cc-est2025-agesex-all.csv", "cc-est2020int-agesex-all.csv")


def _files(**replace: bytes):
    out = {}
    for name in NAMES:
        meta = json.loads((FIX / name).with_suffix(".json").read_text())
        out[name] = (replace.get(name, (FIX / name).read_bytes()), meta["fetch_date"], meta["raw_sha256"])
    return out


@pytest.fixture(scope="module")
def rows():
    return parse_files(_files())


def _one(rows, county_fips, year, measure):
    hits = [r for r in rows if r.county_fips == county_fips and r.year == year and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def test_known_values(rows):
    # Read by eye from the archived CSVs (fetched 2026-10-03), not from the parser.
    # co-est2025-alldata.csv, "050,3,5,10,001,Delaware,Kent County,...": POPESTIMATE2025
    assert _one(rows, "10001", 2025, "population").value == 194786
    # co-est2025-alldata.csv, "050,1,1,09,110,Connecticut,Capitol Planning Region,...": POPESTIMATE2022
    assert _one(rows, "09110", 2022, "population").value == 975074
    # co-est2025-alldata.csv, Dona Ana County (Latin-1 name): POPESTIMATE2025
    assert _one(rows, "35013", 2025, "population").value == 229091
    # cc-est2025-agesex-all.csv, Sussex County YEAR 7: AGE18PLUS_TOT 230046 - AGE65PLUS_TOT 90887
    assert _one(rows, "10005", 2025, "population_18_64").value == 139159
    # cc-est2025-agesex-all.csv, Western Connecticut Planning Region YEAR 4: 489466 - 106982
    assert _one(rows, "09190", 2022, "population_18_64").value == 382484
    # cc-est2020int-agesex-all.csv, "50,9,1,Connecticut,Fairfield County,11,957231,...": 741550 - 151978
    assert _one(rows, "09001", 2019, "population").value == 957231
    assert _one(rows, "09001", 2019, "population_18_64").value == 589572
    # cc-est2020int-agesex-all.csv, "50,10,3,Delaware,New Castle County,11,568466,..."
    assert _one(rows, "10003", 2019, "population").value == 568466


def test_counties_sum_to_dropped_state_rows(rows):
    # SUMLEV 040 rows of co-est2025-alldata.csv, POPESTIMATE2025: Connecticut 3688496, Delaware 1059952.
    assert all(len(r.county_fips) == 5 and not r.county_fips.endswith("000") for r in rows)
    for state, total in (("09", 3688496), ("10", 1059952)):
        assert sum(r.value for r in rows if r.state_fips == state and r.year == 2025 and r.measure == "population") == total


def test_provenance(rows):
    by_sha = {json.loads((FIX / n).with_suffix(".json").read_text())["raw_sha256"]: n for n in NAMES}
    assert by_sha[_one(rows, "10001", 2025, "population").raw_sha256] == "co-est2025-alldata.csv"
    assert by_sha[_one(rows, "10001", 2025, "population_18_64").raw_sha256] == "cc-est2025-agesex-all.csv"
    assert by_sha[_one(rows, "10001", 2019, "population").raw_sha256] == "cc-est2020int-agesex-all.csv"
    assert {r.vintage for r in rows} == {"2026-10-03"} and {r.source_id for r in rows} == {"census_popest_county"}


def test_years_and_vintages(rows):
    # Intercensal YEAR 12 (April 2020 census) and both April estimates bases are not July estimates.
    assert {r.year for r in rows if r.county_fips == "35013"} == set(range(2019, 2026))
    r19 = _one(rows, "35013", 2019, "population")
    assert r19.estimate_vintage == 2020 and "intercensal" in r19.flags
    r20 = _one(rows, "35013", 2020, "population")
    assert r20.estimate_vintage == 2025 and r20.flags == () and r20.value == 220059


def test_connecticut_keeps_both_code_sets(rows):
    ct = {(r.year, r.county_fips) for r in rows if r.state_fips == "09"}
    assert {c for y, c in ct if y == 2019} == CT_LEGACY_COUNTIES
    for y in range(2020, 2026):
        assert {c for yy, c in ct if yy == y} == CT_PLANNING_REGIONS
    assert _one(rows, "09001", 2019, "population").flags == ("intercensal", "ct_legacy_county")
    assert _one(rows, "09110", 2022, "population_18_64").flags == ("ct_planning_region",)


def test_changed_header_raises():
    data = (FIX / "co-est2025-alldata.csv").read_bytes().replace(b"POPESTIMATE2025", b"POPESTIMATE_2025", 1)
    with pytest.raises(ParseError, match="header changed"):
        parse_totals(data, estimate_vintage=2025, vintage="x", raw_sha256="x")
    data = (FIX / "cc-est2025-agesex-all.csv").read_bytes().replace(b"AGE65PLUS_TOT", b"AGE65_TOT", 1)
    with pytest.raises(ParseError, match="AGE65PLUS_TOT"):
        parse_agesex(data, layout=AGESEX_FILES["cc-est2025-agesex-all.csv"], vintage="x", raw_sha256="x")


def test_newer_vintage_column_raises():
    # A vintage 2026 totals file read with the 2025 layout must not silently drop 2026.
    data = (FIX / "co-est2025-alldata.csv").read_bytes().replace(b"POPESTIMATE2025,", b"POPESTIMATE2025,POPESTIMATE2026,", 1)
    with pytest.raises(ParseError, match="header changed"):
        parse_totals(data, estimate_vintage=2025, vintage="x", raw_sha256="x")


def test_unknown_year_code_raises():
    data = (FIX / "cc-est2020int-agesex-all.csv").read_bytes().replace(b",Fairfield County,12,", b",Fairfield County,13,", 1)
    with pytest.raises(ParseError, match="YEAR code 13"):
        parse_agesex(data, layout=AGESEX_FILES["cc-est2020int-agesex-all.csv"], vintage="x", raw_sha256="x")


def test_age_file_total_must_match_totals_file():
    data = (FIX / "cc-est2025-agesex-all.csv").read_bytes().replace(b",Sussex County,7,277140,", b",Sussex County,7,277141,", 1)
    with pytest.raises(ParseError, match="differs from totals"):
        parse_files(_files(**{"cc-est2025-agesex-all.csv": data}))


def test_non_integer_raises():
    data = (FIX / "co-est2025-alldata.csv").read_bytes().replace(b",Kent County,181849,182322,", b",Kent County,181849,182322.5,", 1)
    with pytest.raises(ParseError, match="non-integer"):
        parse_totals(data, estimate_vintage=2025, vintage="x", raw_sha256="x")


def test_unknown_summary_level_raises():
    data = (FIX / "co-est2025-alldata.csv").read_bytes().replace(b"050,3,5,10,001,", b"060,3,5,10,001,", 1)
    with pytest.raises(ParseError, match="unknown SUMLEV '060'"):
        parse_totals(data, estimate_vintage=2025, vintage="x", raw_sha256="x")


def test_missing_file_raises():
    files = _files()
    del files["cc-est2020int-agesex-all.csv"]
    with pytest.raises(ParseError, match="missing archived files"):
        parse_files(files)


def test_dataframe(rows):
    df = to_dataframe(rows)
    assert df.height == len(rows)
    assert df.columns == ["county_fips", "state_fips", "year", "measure", "value", "estimate_vintage", "flags", "source_id", "vintage", "raw_sha256"]
    assert df.select("county_fips", "year", "measure", "estimate_vintage").is_unique().all()
    assert df["value"].null_count() == 0


def test_fetch_popest_archives_every_file(tmp_path):
    raw = tmp_path / "data" / "raw"
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=req.url.path.encode())))
    recs = fetch_popest(raw_dir=raw, fetch_date=dt.date(2026, 10, 3), client=client)
    assert [r.url for r in recs] == list(POPEST_URLS)
    assert {r.source_id for r in recs} == {POPEST_SOURCE_ID}
    stored = sorted(p.name for p in (raw / POPEST_SOURCE_ID / "2026-10-03").iterdir())
    assert stored == sorted(["co-est2025-alldata.csv", "CO-EST2025-ALLDATA.pdf", "cc-est2025-agesex-all.csv", "CC-EST2025-AGESEX.pdf", "cc-est2020int-agesex-all.csv", "CC-EST2020INT-AGESEX.pdf"])
