"""The Pukelis comparison on hand-built rows; expected values worked out by hand."""

import polars as pl

from snap_panel.validate import pukelis as pk


def panel(rows):
    return pl.DataFrame([dict(r, flags=r.get("flags", [])) for r in rows],
                        schema={"source_id": pl.Utf8, "source_unit_id": pl.Utf8, "county_fips": pl.Utf8, "month": pl.Utf8,
                                "measure": pl.Utf8, "value": pl.Float64, "flags": pl.List(pl.Utf8)})


def hers(rows):
    return pl.DataFrame(rows, schema={"county_fips": pl.Utf8, "month": pl.Utf8, "measure": pl.Utf8, "pk": pl.Float64}, orient="row")


P = panel([
    # Two Illinois offices sharing Kane (17089): compared as one group, Kane counted once.
    {"source_id": "il", "source_unit_id": "il:053", "county_fips": None, "month": "2023-01", "measure": "persons", "value": 100},
    {"source_id": "il", "source_unit_id": "il:114", "county_fips": "17089", "month": "2023-01", "measure": "persons", "value": 50},
    # In February her file lacks Scott (17093), so the group's month is not compared.
    {"source_id": "il", "source_unit_id": "il:053", "county_fips": None, "month": "2023-02", "measure": "persons", "value": 100},
    {"source_id": "il", "source_unit_id": "il:114", "county_fips": "17089", "month": "2023-02", "measure": "persons", "value": 50},
    # In March the panel lacks office 053, so the group's month is not compared either.
    {"source_id": "il", "source_unit_id": "il:114", "county_fips": "17089", "month": "2023-03", "measure": "persons", "value": 50},
    # A county 1 percent below hers; its February has no row of hers and drops out.
    {"source_id": "mn", "source_unit_id": "mn:01", "county_fips": "27001", "month": "2023-01", "measure": "persons", "value": 99},
    {"source_id": "mn", "source_unit_id": "mn:01", "county_fips": "27001", "month": "2023-02", "measure": "persons", "value": 100},
    # The state's own total row is never compared.
    {"source_id": "mn", "source_unit_id": "mn:state", "county_fips": None, "month": "2023-01", "measure": "persons", "value": 5, "flags": ["state_total"]},
])
H = hers([("17089", "2023-01", "persons", 120.0), ("17089", "2023-02", "persons", 150.0), ("17093", "2023-01", "persons", 30.0), ("17089", "2023-03", "persons", 50.0), ("17093", "2023-03", "persons", 0.0), ("27001", "2023-01", "persons", 100.0)])
MEMBERS = {"il:053": ("17089", "17093")}


def test_units_sharing_a_county_are_one_group():
    g = pk.groups([("il", "il:053", ("17089", "17093")), ("il", "il:114", ("17089",)), ("mn", "mn:01", ("27001",))])
    assert g == {"il:053+il:114": ("il", ["il:053", "il:114"], ["17089", "17093"]), "mn:01": ("mn", ["mn:01"], ["27001"])}


def test_compare_sums_each_side_and_keeps_only_months_both_hold():
    m = pk.compare(P, H, MEMBERS).sort("group")
    assert m.select("group", "month", "exact").rows() == [("il:053+il:114", "2023-01", True), ("mn:01", "2023-01", False)]
    assert m["pct"].to_list() == [0.0, -1.0]


def test_summary_counts_shares():
    s = pk.summary(pk.compare(P, H, MEMBERS)).filter(pl.col("source_id") == "mn").row(0, named=True)
    assert (s["pairs"], s["exact"], s["within_0_5"], s["within_2"], s["median_abs_pct"]) == (1, 0.0, 0.0, 1.0, 1.0)


def test_the_three_agreement_shares_are_nested_over_every_pair():
    # Four Minnesota pairs: both zero (exact, within everything though pct is null); hers zero and
    # ours not (within nothing); 1 percent off; exact and nonzero. Over the two pairs with a pct
    # alone, within 0.5 would read 50 percent beside exact 50 percent, and the columns would not nest.
    p = panel([{"source_id": "mn", "source_unit_id": f"mn:0{i}", "county_fips": f"2700{i}", "month": "2023-01", "measure": "persons", "value": v}
               for i, v in ((1, 0.0), (3, 10.0), (5, 99.0), (7, 100.0))])
    h = hers([("27001", "2023-01", "persons", 0.0), ("27003", "2023-01", "persons", 0.0), ("27005", "2023-01", "persons", 100.0), ("27007", "2023-01", "persons", 100.0)])
    s = pk.summary(pk.compare(p, h, {})).row(0, named=True)
    assert (s["pairs"], s["exact"], s["within_0_5"], s["within_2"]) == (4, 0.5, 0.5, 0.75)
    assert s["median_abs_pct"] == 0.5  # over the two pairs with a pct: 0 and 1


def test_coverage_counts_her_county_months_the_comparison_reaches():
    # Her file: Kane and Scott in January (matched as one group), Kane alone in February and March
    # (unmatched), and a county no unit names (17001), all inside the panel's January to March.
    h = hers([("17089", "2023-01", "persons", 120.0), ("17093", "2023-01", "persons", 30.0), ("17089", "2023-02", "persons", 150.0),
              ("17089", "2023-03", "persons", 50.0), ("17001", "2023-02", "persons", 5.0), ("17001", "2024-01", "persons", 5.0)])
    c = pk.coverage(P, h, pk.compare(P, h, MEMBERS)).filter(pl.col("source_id") == "il").row(0, named=True)
    # Five of her county-months are in the panel's months (17001's 2024-01 is not); the one compared
    # group-month holds two of them (Kane and Scott in January), so covered is 2 of 5.
    assert (c["her_county_months"], c["compared_group_months"], c["compared_county_months"], c["covered"]) == (5, 1, 2, 0.4)


def test_her_rows_reads_her_columns():
    df = pl.DataFrame({"STATECOUNTYFIPS": [1001], "YEAR": [2023], "MONTH": [3], "INDIVIDUALS": [10.0], "HOUSEHOLDS": [None]})
    assert pk.her_rows(df).rows() == [("01001", "2023-03", "persons", 10.0)]
