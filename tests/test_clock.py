import datetime as dt

import polars as pl
import pytest

from snap_panel.clock import LOST_FLOOR, clock_month, clock_months, covered_in, on_the_clock, waiver_ends


def test_clock_month_skips_november_2025():
    # Ends 31 August: September, October, (November not counted), December; January can close a case.
    assert clock_month("2025-08-31") == "2026-01"
    assert clock_month("2025-09-30") == "2026-02"  # October, December, January
    assert clock_month("2025-10-31") == "2026-03"  # December, January, February
    assert clock_month("2026-01-31") == "2026-05"  # February, March, April: November is long past
    assert clock_month("2025-06-30") == "2025-10"  # July, August, September: before November


def test_clock_month_counts_no_month_before_the_states_floor():
    # California's waiver ended 31 January 2026, but ACL 25-93 assigns no countable month before
    # June 2026: June, July, August count, and September is the first month a case can close.
    assert clock_month("2026-01-31", floor="2026-06") == "2026-09"
    assert clock_month("2025-12-31", floor="2026-06") == "2026-09"  # DC: the floor, not the end, sets it
    assert clock_month("2026-01-31", floor="2025-06") == "2026-05"  # a floor already past changes nothing
    assert clock_month("2025-08-31", floor="2025-10") == "2026-02"  # October, December, January: the floor and the November skip both apply
    assert LOST_FLOOR == {"06": "2026-06", "11": "2026-06"}


def test_on_the_clock_counts_months_after_the_third_countable():
    window = ["2025-08", "2025-09", "2025-10", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06"]
    assert on_the_clock(window) == 8  # a county never waived: November falls after its third countable month
    assert on_the_clock(window[1:]) == 6  # waiver ended 31 August
    assert on_the_clock(window[2:]) == 5  # ended 30 September
    assert on_the_clock(["2025-10", "2025-11", "2025-12", "2026-01", "2026-02"]) == 1  # a waiver returns in March
    assert on_the_clock(list(reversed(window[2:]))) == 5  # order does not matter
    assert on_the_clock([]) == 0


def test_on_the_clock_counts_no_month_before_the_floor():
    # California: exposed February to June 2026 with a June floor, only June counts, nothing is on the clock.
    assert on_the_clock(["2026-02", "2026-03", "2026-04", "2026-05", "2026-06"], floor="2026-06") == 0
    assert on_the_clock(["2026-02", "2026-03", "2026-04", "2026-05", "2026-06"]) == 2
    # A floor already past changes nothing; a floor inside the run defers the count to it.
    assert on_the_clock(["2026-02", "2026-03", "2026-04", "2026-05", "2026-06"], floor="2025-06") == 2
    assert on_the_clock(["2025-10", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03"], floor="2025-12") == 1  # December, January, February count


def _w(rows):
    return pl.DataFrame(rows, schema=["state_fips", "county_fips", "quarter_start", "waiver_status", "waiver_start", "waiver_end"], orient="row", schema_overrides={"waiver_start": pl.String, "waiver_end": pl.String}).with_columns(
        pl.col("waiver_start").str.to_date(), pl.col("waiver_end").str.to_date())


def test_waiver_ends_takes_the_date_most_lost_counties_share():
    w = _w([
        # state 01: two counties lose a waiver ending 2025-09-30, one loses one ending 2025-12-31, one keeps its waiver
        ("01", "01001", "2025-07", "partial_covered", "2024-10-01", "2025-09-30"), ("01", "01001", "2026-04", "none", None, None),
        ("01", "01003", "2025-07", "partial_covered", "2024-10-01", "2025-09-30"), ("01", "01003", "2026-04", "none", None, None),
        ("01", "01005", "2025-07", "partial_covered", "2025-01-01", "2025-12-31"), ("01", "01005", "2026-04", "partial_not_covered", None, None),
        ("01", "01007", "2025-07", "partial_covered", "2025-07-01", "2026-06-30"), ("01", "01007", "2026-04", "partial_covered", "2025-07-01", "2026-06-30"),
        # state 02: one county each way, a tie: the later date wins
        ("02", "02001", "2025-07", "statewide", "2024-11-01", "2025-10-31"), ("02", "02001", "2026-04", "none", None, None),
        ("02", "02003", "2025-07", "statewide", "2024-11-01", "2026-01-31"), ("02", "02003", "2026-04", "none", None, None),
        # state 04: never waived; state 05: waived at both ends (its waiver runs past the end month)
        ("04", "04001", "2025-07", "none", None, None), ("04", "04001", "2026-04", "none", None, None),
        ("05", "05001", "2025-07", "partial_covered", "2025-07-01", "2026-06-30"), ("05", "05001", "2026-04", "partial_covered", "2025-07-01", "2026-06-30"),
        # a state-level row is ignored
        ("01", None, "2025-07", "partial_covered", None, None), ("01", None, "2026-04", "partial_covered", None, None),
    ])
    assert waiver_ends(w, "2025-07", "2026-06") == {"01": "2025-09-30", "02": "2026-01-31"}
    ends, clock = clock_months(w, "2025-07", "2026-06")
    assert clock == {"01": "2026-02", "02": "2026-05"}
    # A covered row whose dates end before the month does not cover it.
    assert waiver_ends(w, "2025-07", "2025-08") == {}


def test_a_waiver_starting_on_the_quarters_first_day_covers_that_month():
    # The common case: a waiver dated from the quarter's first day. Its first month is covered,
    # and the month before it is not.
    w = _w([("01", "01001", "2025-07", "partial_covered", "2025-07-01", "2026-06-30")])
    assert covered_in(w, "2025-07")["covered"].to_list() == [True]
    assert covered_in(w, "2025-09")["covered"].to_list() == [True]
    w = _w([("01", "01001", "2025-07", "partial_covered", "2025-08-01", "2026-06-30")])
    assert covered_in(w, "2025-07")["covered"].to_list() == [False]
    assert covered_in(w, "2025-08")["covered"].to_list() == [True]


def test_a_waiver_that_starts_inside_a_quarter_is_read_from_the_next_quarters_row():
    none = ("01", "01001", "2026-01", "none", None, None)
    w = _w([none, ("01", "01001", "2026-04", "partial_covered", "2026-03-01", "2027-02-28")])
    assert [covered_in(w, m)["covered"].to_list() for m in ("2026-01", "2026-02", "2026-03", "2026-04")] == [[False], [False], [True], [True]]
    assert covered_in(w, "2026-03")["waiver_end"].to_list() == [dt.date(2027, 2, 28)]
    # The year turns: December's next quarter is January's.
    w = _w([("01", "01001", "2025-10", "none", None, None), ("01", "01001", "2026-01", "partial_covered", "2025-12-01", "2026-11-30")])
    assert covered_in(w, "2025-12")["covered"].to_list() == [True] and covered_in(w, "2025-11")["covered"].to_list() == [False]
    # A next row that does not cover the county, or covers it with no dates, says nothing of this quarter.
    for later in (("partial_not_covered", "2026-03-01", "2027-02-28"), ("partial_covered", None, None)):
        w = _w([none, ("01", "01001", "2026-04", *later)])
        assert covered_in(w, "2026-03")["covered"].to_list() == [False]
    # The quarter's own row is the reverse: covered with no dates, it covers its whole quarter.
    w = _w([("01", "01001", "2026-01", "partial_covered", None, None)])
    assert [covered_in(w, m)["covered"].to_list() for m in ("2026-01", "2026-03")] == [[True], [True]]
    # A county its own row covers keeps that waiver's end.
    w = _w([("01", "01001", "2026-01", "statewide", "2025-02-01", "2026-01-31"), ("01", "01001", "2026-04", "partial_covered", "2025-11-01", "2026-10-31")])
    assert covered_in(w, "2026-01")["waiver_end"].to_list() == [dt.date(2026, 1, 31)]
    assert covered_in(w, "2026-02").rows() == [("01", "01001", True, dt.date(2026, 10, 31))]


def test_march_2026_covers_the_ten_counties_whose_waivers_begin_or_renew_inside_the_quarter():
    # From docs/abawd/waiver_facts.yaml: Yuma, Arizona (2026-03-01); seven California counties (their own waiver
    # after the statewide one ended 2026-01-31); Mineral, Nevada and Cape May, New Jersey (both renewed 2026-02-01).
    from snap_panel.paths import INTERIM_DIR

    path = INTERIM_DIR / "abawd_waivers.parquet"
    if not path.exists():
        pytest.skip("needs `snap-panel parse abawd`")
    w = pl.read_parquet(path)
    ten = {"04027", "06003", "06011", "06025", "06047", "06053", "06063", "06107", "32021", "34009"}
    got = covered_in(w, "2026-03").filter(pl.col("county_fips").is_in(sorted(ten)))
    assert set(got["county_fips"]) == ten and got["covered"].all()
    # The two months the page compares are read as before: no county gains or loses coverage by the next row.
    rows = w.filter(pl.col("county_fips").is_not_null())
    for month, quarter in (("2025-07", "2025-07"), ("2026-06", "2026-04")):
        assert covered_in(w, month).equals(covered_in(rows.filter(pl.col("quarter_start") == quarter), month))


def test_clock_months_takes_the_states_floor():
    # California (06): waiver ended 2026-01-31; with no floor the clock month would be May 2026,
    # with its June 2026 floor (ACL 25-93) the countable months are June to August, so September.
    w = _w([
        ("06", "06001", "2025-07", "statewide", "2024-11-01", "2026-01-31"), ("06", "06001", "2026-04", "none", None, None),
        ("01", "01001", "2025-07", "statewide", "2024-11-01", "2026-01-31"), ("01", "01001", "2026-04", "none", None, None),
    ])
    assert LOST_FLOOR["06"] == "2026-06"
    _, clock = clock_months(w, "2025-07", "2026-06")
    assert clock == {"06": "2026-09", "01": "2026-05"}
    _, clock = clock_months(w, "2025-07", "2026-06", floors={})
    assert clock == {"06": "2026-05", "01": "2026-05"}
