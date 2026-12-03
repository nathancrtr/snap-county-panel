"""scripts/check_series_continuity.py on made-up panels: a source "xx" of 40 units whose counts
move by seeded noise of about 1 percent a month around 100,000 to 780,000, and FNA's state total for it."""

import importlib.util
import math
import random
from pathlib import Path

import polars as pl
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_series_continuity.py"
_spec = importlib.util.spec_from_file_location("check_series_continuity", SCRIPT)
csc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(csc)

SCHEMA = {"state_fips": pl.Utf8, "county_fips": pl.Utf8, "source_unit_id": pl.Utf8, "month": pl.Utf8, "measure": pl.Utf8,
          "value": pl.Int64, "source_id": pl.Utf8, "vintage": pl.Utf8, "raw_sha256": pl.Utf8, "flags": pl.List(pl.Utf8)}
M = "2025-10"  # the month tested
FIRST = "2024-01"
UNITS = 40


def _months(first: str, last: str) -> list[str]:
    out = [first]
    while out[-1] < last:
        out.append(csc.add_months(out[-1], 1))
    return out


def panel(*, first=FIRST, last="2026-06", shift=None, start=None, null_month=None, flags=None, measure_first=None):
    """xx's unit rows and FNA's rows. `shift`: unit index -> factor on its counts from M on.
    `start`: one more unit, null and `not_reported` before M. `null_month`: every unit null and
    `not_reported`. `flags`: month -> flags on every unit row of the month. `measure_first`:
    measure -> its first month. FNA prints the units' sum before any shift, within 0.2 percent."""
    rng = random.Random(7)
    rows = []
    fns: dict[tuple[str, str], float] = {}
    n = UNITS + (start is not None)
    for measure, scale in (("persons", 1.0), ("households", 0.48)):
        for i in range(n):
            base = (100_000 + 17_500 * i) * scale  # large enough that rounding to whole people moves no rank
            for t, m in enumerate(_months((measure_first or {}).get(measure, first), last)):
                v = base * math.exp(-0.002 * t + rng.gauss(0, 0.01))
                if i < UNITS:
                    fns[(measure, m)] = fns.get((measure, m), 0) + v
                if shift and m >= M:
                    v *= shift.get(i, 1.0)
                f = ["month_end_count", *(flags or {}).get(m, ())]
                if (i == UNITS and m < M) or m == null_month:
                    v, f = None, f + ["not_reported"]
                rows.append({"state_fips": "99", "county_fips": f"99{i:03d}", "source_unit_id": f"xx:{i:02d}", "month": m,
                             "measure": measure, "value": None if v is None else round(v), "source_id": "xx",
                             "vintage": "x", "raw_sha256": "x", "flags": f})
    for (measure, m), v in fns.items():
        rows.append({"state_fips": "99", "county_fips": None, "source_unit_id": "fns:99", "month": m, "measure": measure,
                     "value": round(v * (1 + rng.gauss(0, 0.002))), "source_id": "fns_state_monthly", "vintage": "x",
                     "raw_sha256": "x", "flags": []})
    return pl.DataFrame(rows, schema=SCHEMA)


def _measure(res, measure="persons"):
    return next(m for m in res["measures"] if m["measure"] == measure)


def _ratio(res, measure="persons"):
    return next(r for r in res["ratios"] if r["measure"] == measure)


@pytest.fixture(scope="module")
def plain():
    return csc.check(panel(), "xx", M, FIRST)


def test_a_steady_panel_has_nothing_to_show(plain):
    p = _measure(plain)
    assert p["far"] == 0 and p["rank"] < p["pairs"]
    assert plain["start"] == plain["stop"] == [] and plain["units_before"] == plain["units_month"] == UNITS
    assert abs(_ratio(plain)["level_from"] - _ratio(plain)["level_before"]) < 0.002


def test_an_uneven_shift_widens_the_spread_and_puts_units_far_from_their_history(plain):
    # From M, half the units rise 15 percent and half fall 12: the pair into M is the widest of
    # all, and most units sit far from their own history there and nowhere else.
    res = csc.check(panel(shift={i: 1.15 if i % 2 else 0.88 for i in range(UNITS)}), "xx", M, FIRST)
    p = _measure(res)
    assert p["rank"] == p["pairs"] and p["spread"]["iqr"] > 10 * _measure(plain)["spread"]["iqr"]
    assert p["far"] >= UNITS * 3 // 4 and p["far"] > max(p["far_other"])


def test_a_uniform_shift_shows_only_in_the_ratio_to_fna(plain):
    # Every unit 5 percent higher from M: the units' changes move together, so the spread and the
    # far-unit count are those of the steady panel, and the ratio to FNA steps and stays up.
    res = csc.check(panel(shift={i: 1.05 for i in range(UNITS)}), "xx", M, FIRST)
    p, q = _measure(res), _measure(plain)
    assert p["spread"]["iqr"] == pytest.approx(q["spread"]["iqr"], abs=0.02)
    assert (p["rank"], p["far"]) == (q["rank"], q["far"])
    r = _ratio(res)
    assert r["step"] == pytest.approx(0.05, abs=0.01) and r["larger"] == 0
    assert r["level_from"] - r["level_before"] == pytest.approx(0.05, abs=0.005)
    assert (r["level_before_months"], r["level_from_months"]) == (12, 9)  # M to June 2026 is nine months


def test_months_flagged_against_fna_are_left_out_of_the_level():
    # fns_gap is the flag a real shift would set, so its months stay in.
    res = csc.check(panel(flags={"2025-10": ["fns_partial"], "2025-11": ["fns_missing"], "2025-01": ["fns_missing"], "2025-12": ["fns_gap"]}), "xx", M, FIRST)
    r = _ratio(res)
    assert (r["level_before_months"], r["level_before_left_out"], r["level_from_months"], r["level_from_left_out"]) == (11, 1, 7, 2)


def test_a_unit_that_starts_reporting_is_named():
    # The grid gives the unit null `not_reported` rows before M, so it has rows in both months.
    res = csc.check(panel(start=True), "xx", M, FIRST)
    assert res["start"] == [f"xx:{UNITS:02d}"] and res["stop"] == []
    assert (res["units_before"], res["units_month"]) == (UNITS, UNITS + 1)
    assert f"only after ['xx:{UNITS:02d}']" in csc.lines(res)[0]


def test_flags_beside_the_pair_leave_out_those_on_every_row():
    res = csc.check(panel(flags={M: ["issuance_delayed"]}), "xx", M, FIRST)
    assert res["flags_month"] == {"issuance_delayed": 2 * UNITS} and res["flags_before"] == {}
    assert csc.lines(res)[1] == f"  flags beyond those on every row: 2025-09 none; {M} issuance_delayed (80 of 80 rows)"


def test_a_source_with_no_july_2025_takes_its_floor_at_its_first_month():
    res = csc.check(panel(first="2025-08"), "xx", "2026-01", FIRST)
    assert _measure(res)["floor_month"] == "2025-08" and "rank" in _measure(res)
    assert "  floor: units with 500 or more at 2025-08" in csc.lines(res)


def test_each_measure_is_read_over_its_own_months():
    # Households start in May 2024, four months after persons.
    res = csc.check(panel(measure_first={"households": "2024-05"}), "xx", M, FIRST)
    assert _measure(res, "persons")["pairs"] == _measure(res, "households")["pairs"] + 4


def test_a_month_where_every_unit_is_null_is_named_and_left_out():
    null = "2025-08"
    res = csc.check(panel(null_month=null), "xx", M, FIRST)
    p = _measure(res)
    assert p["skipped"] == ["2025-08", "2025-09"] and "rank" in p
    assert any("pairs into 2025-08, 2025-09 left out, no usable state sum" in line for line in csc.lines(res))
    at = csc.check(panel(null_month=null), "xx", null, FIRST)
    assert _measure(at)["note"] == "no usable state sum in 2025-07 or 2025-08 (no unit with a value, or a partial month)"
    assert at["units_month"] == 0 and len(at["stop"]) == UNITS
    csc.lines(at)


def test_one_odd_month_does_not_move_the_level():
    # FNA's figure for one month a tenth too high, as in a month of a funding lapse: the level
    # from M is a median, so the month stays in and the level stays where it was.
    p = panel()
    odd = p.with_columns(value=pl.when((pl.col("source_id") == "fns_state_monthly") & (pl.col("month") == "2025-12"))
                         .then((pl.col("value") * 1.1).round().cast(pl.Int64)).otherwise(pl.col("value")))
    r, plain_r = _ratio(csc.check(odd, "xx", M, FIRST)), _ratio(csc.check(p, "xx", M, FIRST))
    assert r["level_from_months"] == plain_r["level_from_months"] == 9
    assert r["level_from"] == pytest.approx(plain_r["level_from"], abs=0.001)


def test_a_partial_month_is_left_out_like_a_month_with_no_unit(plain):
    # Half the units have no value in a month flagged partial_month: the sum of the rest is not the
    # state's, so the pairs on either side of it are named and left out, and the pair into M reads
    # as it does on the steady panel.
    p = panel(flags={"2025-06": ["partial_month", "fns_partial"]})  # the build flags a partial month both ways
    p = p.with_columns(value=pl.when((pl.col("source_id") == "xx") & (pl.col("month") == "2025-06")
                                     & (pl.col("source_unit_id") < "xx:20")).then(None).otherwise(pl.col("value")))
    res = csc.check(p, "xx", M, FIRST)
    m = _measure(res)
    assert m["skipped"] == ["2025-06", "2025-07"] and m["pairs"] == _measure(plain)["pairs"] - 2
    # Summed as if whole, the month would halve the state and put every unit far from its history.
    assert m["far"] == 0 and max(m["far_other"]) <= 1
    at = csc.check(p, "xx", "2025-06", FIRST)
    assert "partial month" in _measure(at)["note"] and "state_pct" not in _measure(at)
    # The ratio takes no step into the partial month, and the step into M is the steady panel's size.
    assert "step" not in _ratio(at) and abs(_ratio(res)["step"]) < 0.01
    assert _ratio(res)["steps"] == _ratio(plain)["steps"] - 1  # the step after it is taken from the month before it
