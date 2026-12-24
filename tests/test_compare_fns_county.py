"""scripts/compare_fns_county.py on made-up counties: which it lists, and what it leaves out."""

import importlib.util
from pathlib import Path

import polars as pl

SPEC = importlib.util.spec_from_file_location("compare_fns_county", Path(__file__).parents[1] / "scripts" / "compare_fns_county.py")
script = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(script)

MONTHS = ("2025-01", "2025-07")


def _rows(values: dict[str, tuple], measure: str = "persons") -> pl.DataFrame:
    """county -> its value in each of MONTHS."""
    return pl.DataFrame([{"source_id": "xa", "source_unit_id": f"xa:{c}", "county_fips": c, "month": m, "measure": measure, "value": v}
                         for c, vs in values.items() for m, v in zip(MONTHS, vs)],
                        schema_overrides={"value": pl.Int64})


FNS = {"99001": (1000, 1000), "99003": (1000, 1000), "99005": (1000, 1000), "99007": (1000, 1000), "99009": (1000, 1000)}
PANEL = {
    "99001": (1000, 1010),
    "99003": (600, 610),  # low in both months
    "99005": (600, 1000),  # low in one
    "99007": (700, 1400),  # low, then high
    "99009": (1020, 1000),
}


def _far(panel: dict, fns: dict = FNS) -> list[str]:
    return script.far_counties(script.compare(_rows(panel), _rows(fns)), "persons")[1]


def test_only_a_county_far_off_on_one_side_in_every_month_is_listed():
    assert _far(PANEL) == ["99003"]


def test_the_state_s_own_level_is_not_a_county_s_difference():
    # Every county 20 percent under FNA, as where a state counts fewer people: none stands out.
    assert _far({c: (800, 800) for c in FNS}) == []


def test_a_small_county_and_one_with_no_value_are_left_out():
    assert _far(PANEL, FNS | {"99003": (150, 150)}) == []
    pairs = script.compare(_rows(PANEL | {"99003": (None, 610)}), _rows(FNS))
    assert pairs.filter(pl.col("county_fips") == "99003")["month"].to_list() == ["2025-07"]


def test_two_project_areas_of_one_county_are_added_and_one_without_a_value_drops_the_county():
    halves = pl.concat([_rows(FNS | {"99003": (300, 300)}), _rows({"99003": (300, 310)})])
    pairs = script.compare(_rows(PANEL), halves).filter(pl.col("county_fips") == "99003")
    assert pairs["fns"].to_list() == [600, 610] and pairs["ratio"].to_list() == [1.0, 1.0]
    defect = pl.concat([_rows(FNS), _rows({"99003": (None, 0)})])  # a row the parser nulls (RELABELED_ROWS)
    assert script.compare(_rows(PANEL), defect).filter(pl.col("county_fips") == "99003")["month"].to_list() == ["2025-07"]


def test_the_report_gives_the_dollars_beside_the_people():
    panel = pl.concat([_rows(PANEL), _rows({c: (5000, 5000) for c in FNS}, "benefits_usd")])
    fns = pl.concat([_rows(FNS), _rows({c: (5000, 5000) for c in FNS}, "benefits_usd")])
    lines = script.report("xa", panel, fns)
    assert "    xa:99003 (99003), panel over FNA by month: persons 0.60 0.61; benefits_usd 1.00 1.00" in lines
    assert script.report("xb", panel, fns) == ["xb: no county and month in both"]
