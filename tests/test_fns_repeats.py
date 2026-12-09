"""The months FNA prints another month's persons and households in: found, set against
KNOWN_REPEATS, and printed by `parse fns` without changing a value."""

from pathlib import Path

import polars as pl
import pytest

from snap_panel.commands.fns import print_repeats
from snap_panel.parse.fns_state_monthly import (
    KNOWN_REPEATS,
    RepeatedMonth,
    compare_repeats,
    parse_zip,
    repeated_months,
    to_dataframe,
)

RAW = Path(__file__).parents[1] / "data" / "raw" / "fns_state_monthly"
ZIP_DEC = RAW / "2026-12-03" / "snap-zip-fy69tocurrent-11.zip"
ZIP_OCT = RAW / "2026-10-23" / "snap-zip-fy69tocurrent-10.zip"


def _frame(series: dict[tuple[str, str], tuple[int | None, int | None]], *, level: str = "state", benefits: int = 1_000) -> pl.DataFrame:
    """(name, month) -> (persons, households), as long rows; benefits differ every month."""
    rows = []
    for i, ((name, month), (persons, households)) in enumerate(series.items()):
        for measure, value in (("persons", persons), ("households", households), ("benefits_usd", benefits + i)):
            rows.append({"name": name, "level": level, "month": month, "measure": measure, "value": value})
    return pl.DataFrame(rows, schema={"name": pl.Utf8, "level": pl.Utf8, "month": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64})


def test_a_repeat_of_the_month_before_is_found():
    df = _frame({("Wyoming", "2020-11"): (30_100, 13_500), ("Wyoming", "2020-12"): (30_038, 13_414), ("Wyoming", "2021-01"): (30_038, 13_414)})
    assert repeated_months(df) == [RepeatedMonth("Wyoming", "2021-01", "2020-12", 30_038, 13_414)]


def test_a_repeat_of_the_same_month_a_year_earlier_is_found():
    series = {("Hawaii", f"{y}-{m:02d}"): (150_000 + 100 * m + y, 80_000 + 50 * m + y) for y in (2023, 2024) for m in range(1, 13)}
    series[("Hawaii", "2024-07")] = series[("Hawaii", "2023-07")]
    assert repeated_months(_frame(series)) == [RepeatedMonth("Hawaii", "2024-07", "2023-07", *series[("Hawaii", "2023-07")])]


def test_persons_equal_and_households_not_is_no_repeat():
    df = _frame({("Idaho", "2025-12"): (123_859, 63_515), ("Idaho", "2026-01"): (123_859, 63_343)})
    assert repeated_months(df) == []
    df = _frame({("Guam", "2025-12"): (40_585, 14_855), ("Guam", "2026-01"): (40_815, 14_855)}, level="territory")
    assert repeated_months(df) == []


def test_nulls_never_match():
    # Puerto Rico, American Samoa and the Northern Mariana Islands print "--" in every month.
    df = _frame({("Puerto Rico", f"2025-{m:02d}"): (None, None) for m in range(1, 13)}, level="territory")
    assert repeated_months(df) == []
    df = _frame({("Wyoming", "2025-01"): (None, 13_000), ("Wyoming", "2025-02"): (None, 13_000)})
    assert repeated_months(df) == []


def test_the_same_counts_in_another_state_are_no_repeat():
    df = _frame({("Wyoming", "2025-01"): (30_000, 13_000), ("Vermont", "2025-02"): (30_000, 13_000)})
    assert repeated_months(df) == []


def test_three_months_alike_all_repeat_the_earliest():
    df = _frame({("Wyoming", "2025-01"): (30_000, 13_000), ("Wyoming", "2025-02"): (30_000, 13_000), ("Wyoming", "2025-03"): (30_000, 13_000)})
    assert [(r.month, r.repeats) for r in repeated_months(df)] == [("2025-02", "2025-01"), ("2025-03", "2025-01")]


def test_regions_and_the_national_total_take_no_part():
    df = _frame({("MPRO", "2025-01"): (500_000, 250_000), ("MPRO", "2025-02"): (500_000, 250_000)}, level="region")
    assert repeated_months(df) == []


KNOWN = {("Wyoming", "2021-01"): "2020-12", ("Virginia", "2026-01"): "2025-12"}


def test_compare_sorts_known_new_and_vanished():
    wy = RepeatedMonth("Wyoming", "2021-01", "2020-12", 30_038, 13_414)
    ri = RepeatedMonth("Rhode Island", "2025-02", "2024-12", 147_940, 92_703)
    known, new, vanished = compare_repeats([wy, ri], KNOWN)
    assert known == [wy]
    assert new == [ri]
    assert vanished == [("Virginia", "2026-01", "2025-12")]


def test_a_known_month_repeating_another_month_is_new_and_the_entry_vanished():
    wy = RepeatedMonth("Wyoming", "2021-01", "2020-11", 30_038, 13_414)
    known, new, vanished = compare_repeats([wy], KNOWN)
    assert known == [] and new == [wy]
    assert ("Wyoming", "2021-01", "2020-12") in vanished


def test_known_repeats_print_quietly_and_new_or_vanished_ones_on_stderr(capsys):
    wy = RepeatedMonth("Wyoming", "2021-01", "2020-12", 30_038, 13_414)
    print_repeats([wy], KNOWN)
    out, err = capsys.readouterr()
    assert "Wyoming 2021-01 repeats 2020-12: 30,038 persons, 13,414 households" in out
    assert "NO LONGER PRINTED" in err and "Virginia 2026-01" in err
    assert "NEW" not in err

    ri = RepeatedMonth("Rhode Island", "2025-02", "2024-12", 147_940, 92_703)
    va = RepeatedMonth("Virginia", "2026-01", "2025-12", 721_486, 376_387)
    print_repeats([wy, ri, va], KNOWN)
    out, err = capsys.readouterr()
    assert "NEW repeated month" in err and "Rhode Island 2025-02 repeats 2024-12: 147,940 persons, 92,703 households" in err
    assert "Rhode Island" not in out
    assert "NO LONGER PRINTED" not in err

    print_repeats([wy, va], KNOWN)
    out, err = capsys.readouterr()
    assert err == ""


# Read by eye from the FY21, FY22, FY24, FY25 and FY26 workbooks of the zip archived 2026-12-03:
# (state, month) -> (the month it repeats, persons, households). Benefit dollars differ in every pair.
ELEVEN = {
    ("South Carolina", "2021-01"): ("2020-11", 604_551, 288_318),
    ("Wyoming", "2021-01"): ("2020-12", 30_038, 13_414),
    ("Wyoming", "2022-01"): ("2021-11", 30_370, 14_033),
    ("Maine", "2022-07"): ("2022-06", 164_604, 94_820),
    ("Hawaii", "2024-07"): ("2023-07", 156_352, 83_772),
    ("Rhode Island", "2025-02"): ("2024-12", 147_940, 92_703),
    ("Rhode Island", "2025-03"): ("2025-01", 146_390, 91_469),
    ("Wyoming", "2025-10"): ("2025-08", 26_347, 12_693),
    ("South Dakota", "2025-12"): ("2025-11", 70_961, 35_890),
    ("Virginia", "2026-01"): ("2025-12", 721_486, 376_387),
    ("Arkansas", "2026-04"): ("2026-03", 222_385, 118_566),
}


@pytest.mark.skipif(not ZIP_DEC.exists(), reason="archive submodule not populated")
def test_the_file_archived_2026_12_03_repeats_exactly_the_eleven():
    found = repeated_months(to_dataframe(parse_zip(ZIP_DEC, vintage="2026-12-03", raw_sha256="")))
    assert {(r.name, r.month): (r.repeats, r.persons, r.households) for r in found} == ELEVEN
    assert compare_repeats(found) == (found, [], [])
    assert KNOWN_REPEATS == {k: v[0] for k, v in ELEVEN.items()}


@pytest.mark.skipif(not ZIP_OCT.exists(), reason="archive submodule not populated")
def test_the_file_archived_2026_10_23_had_not_yet_repeated_virginia():
    found = repeated_months(to_dataframe(parse_zip(ZIP_OCT, vintage="2026-10-23", raw_sha256="")))
    known, new, vanished = compare_repeats(found)
    assert new == []
    assert vanished == [("Virginia", "2026-01", "2025-12")]
