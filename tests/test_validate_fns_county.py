"""validate/fns_county.py: made-up counties whose trades are known, then FNA's own file."""

import math
from pathlib import Path

import polars as pl
import pytest

from snap_panel.parse import fns_county_biannual as parser
from snap_panel.validate import fns_county as v

MONTHS = [f"{y}-{m}" for y in range(2018, 2026) for m in ("01", "07")]
# Code order is not alphabetical order from McAdoo to Marsh, as in North Carolina.
NAMES = ["ADAIR", "BAKER", "CLARK", "MCADOO", "MACON", "MARSH", "NOBLE", "OHIO", "PERRY", "STONE"]
SIZES = [900, 21000, 4300, 8000, 3100, 5200, 1500, 12500, 2600, 6900]
CODES = [f"01{2 * i + 1:03d}01" for i in range(len(NAMES))]


def _file(change=None, sizes=SIZES, measures=("persons", "benefits_usd")) -> pl.DataFrame:
    """Ten areas over sixteen months, each moving a percent or two about its size; `change(month, measure, figures)` edits a month's column."""
    rows = []
    for k, month in enumerate(MONTHS):
        for m in measures:
            figures = [round(s * (150 if m == "benefits_usd" else 1) * (1 + 0.02 * math.sin(3 * k + i)) * (1 + 0.01 * k)) for i, s in enumerate(sizes)]
            if change:
                figures = change(month, m, figures) or figures
            rows += [{"state_fips": "01", "fns_code": c, "fns_name": f"AL EBT {n}", "month": month, "measure": m, "value": x}
                     for c, n, x in zip(CODES, NAMES, figures)]
    return pl.DataFrame(rows)


def _trades(frame, named=None):
    """(month, measures, row -> the row whose figure it prints), by position."""
    at = {c: i for i, c in enumerate(CODES)}
    return [(t.month, set(t.gain), {at[a]: at[b] for (a, _), (b, _) in t.source.items()}) for t in v.find_trades(frame, named).trades]


def test_figures_in_their_own_rows_are_no_trade():
    assert _trades(_file()) == []


def test_alphabetical_order_is_found_with_the_area_each_row_prints():
    def alphabetical(month, m, f):
        if month == "2021-07":
            return [*f[:3], f[4], f[5], f[3], *f[6:]]  # McAdoo prints Macon, Macon prints Marsh, Marsh prints McAdoo
    assert _trades(_file(alphabetical)) == [("2021-07", {"persons", "benefits_usd"}, {3: 4, 4: 5, 5: 3})]


def test_a_trade_of_the_dollars_alone_is_found_in_the_dollars_alone():
    def two(month, m, f):
        if month == "2022-01" and m == "benefits_usd":
            return [f[1], f[0], *f[2:]]
    assert _trades(_file(two)) == [("2022-01", {"benefits_usd"}, {0: 1, 1: 0})]


def test_a_run_that_prints_the_row_above():
    def slide(month, m, f):
        if month == "2020-01" and m == "persons":
            return [*f[:5], *f[4:8], *f[9:9], f[8], f[9]][:10]  # Marsh to Perry print Macon to Ohio
    (month, measures, source), = _trades(_file(slide))
    assert (month, measures) == ("2020-01", {"persons"})
    assert {5: 4, 6: 5, 7: 6}.items() <= source.items()


def test_a_trade_that_lasts_for_years_is_seen_once_its_months_are_named():
    """North Carolina's four counties: where most months near by are wrong, the usual level is too, and the months that are right look wrong."""
    wrong = MONTHS[4:13]

    def alphabetical(month, m, f):
        if month in wrong:
            return [*f[:3], f[4], f[5], f[3], *f[6:]]
    frame = _file(alphabetical)
    named = {(t, CODES[i]): frozenset({"persons", "benefits_usd"}) for t in wrong for i in (3, 4, 5)}
    found = _trades(frame, named)
    assert [t for t, _, _ in found] == wrong and all(source == {3: 4, 4: 5, 5: 3} for _, _, source in found)
    assert sorted(t for t, _, _ in _trades(frame)) != wrong


def test_areas_of_one_size_are_counted_as_unseen_and_not_guessed_at():
    sizes = [900, 21000, 4300, 8000, 3100, 5200, 1500, 12500, 2600, 2650]  # Perry and Stone

    def two(month, m, f):
        if month == "2022-01":
            return [*f[:8], f[9], f[8]]
    assert _trades(_file(two, sizes)) == []
    found = v.find_trades(_file(two, sizes))
    assert (found.tested["neighbors"], found.unseen["neighbors"]) == (9 * len(MONTHS), len(MONTHS))
    assert v.find_trades(_file()).unseen["neighbors"] == 0


def test_unnamed_leaves_out_a_trade_the_parser_names_and_a_run_one_row_too_long():
    area = lambda i: (CODES[i], NAMES[i])
    trade = v.Trade("01", "2021-07", {area(3): area(4), area(4): area(5), area(5): area(3)}, {"persons": 30.0})
    names = lambda rows, m="persons": {("2021-07", CODES[i]): frozenset({m}) for i in rows}
    assert v.unnamed([trade], {}) == [trade]
    assert v.unnamed([trade], names((3, 4, 5))) == [] == v.unnamed([trade], names((3, 4)))
    assert v.unnamed([trade], names((3, 4, 5), "benefits_usd")) == [trade]


def test_state_sums_against_the_state_file():
    county = pl.DataFrame([("01", "2024-01", "persons", 600), ("01", "2024-01", "persons", 400), ("01", "2024-07", "persons", 970), ("01", "2025-01", "persons", None),
                           ("02", "2024-01", "persons", 500), ("02", "2024-07", "persons", 981), ("03", "2024-01", "persons", 5)],
                          schema=["state_fips", "month", "measure", "value"], orient="row")
    state = pl.DataFrame([("01", "A", "state", "2024-01", "persons", 1000), ("01", "A", "state", "2024-07", "persons", 1000), ("01", "A", "state", "2025-01", "persons", 1000),
                          ("02", "B", "territory", "2024-01", "persons", 400), ("02", "B", "territory", "2024-07", "persons", 1000), ("03", "R", "region", "2024-01", "persons", 5)],
                         schema=["state_fips", "name", "level", "month", "measure", "value"], orient="row")
    sums = v.state_sums(county, state)
    assert sums.select("name", "month", "areas", "state").rows() == [("A", "2024-01", 1000, 1000), ("B", "2024-01", 500, 400), ("A", "2024-07", 970, 1000), ("B", "2024-07", 981, 1000)]
    assert v.outside(sums).select("name", "month").rows() == [("B", "2024-01"), ("A", "2024-07")]


# --- FNA's file of 2026-10-02 ----------------------------------------------------------------

RAW = Path(__file__).parents[1] / "data" / "raw"
ARCHIVE = RAW / "fns_county_biannual" / "2026-10-02" / "snap-zip-fns388a-2.zip"
STATE = RAW / "fns_state_monthly" / "2026-10-02" / "snap-zip-fy69tocurrent-9.zip"
COUNTY_CODES = RAW / "census_county_codes" / "2026-10-02" / "national_county2020.txt"
real = pytest.mark.skipif(not (ARCHIVE.exists() and STATE.exists() and COUNTY_CODES.exists()), reason="archive submodule not populated")


@pytest.fixture(scope="module")
def printed():
    return parser.to_dataframe(parser.parse_zip(ARCHIVE, vintage="2026-10-02", raw_sha256="", county_codes_path=COUNTY_CODES, as_printed=True))


@real
def test_the_sums_the_inventory_quotes(printed):
    from snap_panel.parse import fns_state_monthly as state
    sums = v.state_sums(printed, state.to_dataframe(state.parse_zip(STATE, vintage="2026-10-02", raw_sha256="")))
    people = sums.filter(pl.col("measure") == "persons")
    assert (people.height, people.filter(pl.col("areas") == pl.col("state")).height, v.outside(people).height) == (624, 577, 13)
    assert v.outside(sums.filter(pl.col("measure") == "benefits_usd")).height == 246
    # Read by eye: Hawaii's four rows of "JUL 2023.xlsx" print 5538, 13564, 857, and 1868 people; the state file has 156,352.
    assert people.filter((pl.col("name") == "Hawaii") & (pl.col("month") == "2023-07")).select("areas", "state").row(0) == (21827, 156352)


@real
def test_the_search_finds_the_trades_the_parser_names_without_being_told(printed):
    """Only RELABELED_ROWS is given, so the trades of DEFECT_CELLS are found cold."""
    told = {(month, code): frozenset(parser.MEASURES) for month, rows in parser.RELABELED_ROWS.items() for code in rows}
    found = v.find_trades(printed, told).trades
    right, missed = v.recovered(found, parser.RELABELED_ROWS)
    assert len(right) == 54 and missed == {("2020-07", "0513501"), ("2021-07", "0513501")}  # Sharp, within Arkansas's runs
    new = {(t.month, code): (source, set(t.gain)) for t in v.unnamed(found, told) for (code, _), (source, _) in t.source.items()}
    assert new["2015-01", "2404501"] == ("2404701", {"benefits_usd"})  # Wicomico prints Worcester's
    assert new["2019-07", "0806501"] == new["2020-01", "0806501"] == ("0806701", {"benefits_usd"})  # Lake prints La Plata's
    assert new["2021-01", "1810501"] == ("1810301", {"benefits_usd"})  # Monroe prints Miami's
    assert new["2024-01", "0401501"] == ("0401301", {"benefits_usd"})  # Mohave prints Maricopa's
    assert new["2024-07", "2011701"] == ("2011301", {"benefits_usd"})  # Marshall prints McPherson's
    assert new["2025-01", "2011501"] == ("2011301", {"households_non_pa"})  # Marion prints McPherson's
    assert new["2021-01", "3504501"][0] == "3504701"  # San Juan prints San Miguel's
    # With every defect named, what is left has been looked at (docs/snap_county_data_inventory.csv).
    left = {(t.month, *sorted(c for c, _ in t.source)) for t in v.unnamed(v.find_trades(printed, parser.named_defects()).trades, parser.named_defects())}
    ingham = {(m, "2606501", "2606502") for m in ("2015-07", "2016-01", "2016-07", "2017-01", "2017-07", "2018-01")}
    assert left == ingham | {("2016-07", "3715102", "3716102"), ("2024-01", "4711501", "4712301")}
