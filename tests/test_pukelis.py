"""The Pukelis comparison on hand-built rows; expected values worked out by hand."""

import re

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


# The report's floor, as the report states it. Every value below is invented; none is from her file.
N = 10
NO_UNMAPPED = pl.DataFrame(schema={"source_id": pl.Utf8, "column": pl.Utf8})


def months(n, start=2023):
    return [f"{start + i // 12}-{i % 12 + 1:02d}" for i in range(n)]


class Rows:
    """Panel and her rows built side by side, one county per unit."""

    def __init__(self):
        self.p, self.h = [], []

    def add(self, sid, uid, cf, month, ours, hers, measure="persons"):
        self.p.append({"source_id": sid, "source_unit_id": uid, "county_fips": cf, "month": month, "measure": measure, "value": ours})
        self.h.append((cf, month, measure, hers))

    def frames(self):
        return panel(self.p), hers(self.h)


def synthetic():
    """Two states. Minnesota: one county compared in one month (+37.3 percent), one in three
    months of which one differs (-23.7), one in 12 months of which seven differ by about 41
    percent, and nine exact counties over 12 months. Iowa: one county in two months, both
    apart (+58.9 and -31.4)."""
    r = Rows()
    r.add("mn", "mn:01", "27001", "2023-01", 1630.0, 1187.0)
    for i, mo in enumerate(months(3)):
        r.add("mn", "mn:03", "27003", mo, 2000.0 + i if i else 1586.0, 2000.0 + i if i else 2079.0)
    for i, mo in enumerate(months(12)):
        v = 3001.0 + 7 * i
        r.add("mn", "mn:05", "27005", mo, round(v * (1.41 + i / 1000)) if i < 7 else v, v)
    for c in range(9):
        for mo in months(12):
            r.add("mn", f"mn:{11 + 2 * c}", f"270{11 + 2 * c}", mo, 500.0 + c, 500.0 + c)
    r.add("ia", "ia:01", "19001", "2023-01", 7151.0, 4501.0)
    r.add("ia", "ia:01", "19001", "2023-02", 3289.0, 4793.0)
    return r.frames()


def maryland():
    """Maryland's shape: 24 counties over 12 months, equal in every month but the last, where
    all 24 differ, from 11.3 to 19.8 percent."""
    r = Rows()
    for c in range(24):
        for i, mo in enumerate(months(12)):
            v = 4000.0 + 37 * c + i
            r.add("md", f"md:24{c:03d}", f"24{c:03d}", mo, v if i < 11 else round(v * (1 + (11.3 + 0.37 * c) / 100)), v)
    return r.frames()


def kansas():
    """Units to name or not, each 12 months with hers 1000 a month.
    ks:01 differs every month, by -7.0 to -8.1 percent; ks:03 in ten months, by -3 to -12, and is
    equal in two; ks:05 differs by +5 in three months; ks:07 by +4 in exactly ten; ks:09 by +6 in
    nine; ks:11 by +1 in three; ten more are equal, one of them zero in both files. In benefit
    dollars ks:15 differs by +1 to +10 percent in ten months and by cents in two, where hers is
    9.5 and ours 10. Also a South Dakota county apart every month, California's denials apart
    every month, a Colorado county apart by cents, New Jersey equal in persons and apart in one
    household and one month's benefit dollars, and Virginia with exactly ten pairs."""
    r = Rows()
    for i, mo in enumerate(months(12)):
        r.add("ks", "ks:01", "20001", mo, 1000.0 - 70 - i, 1000.0)
        r.add("ks", "ks:03", "20003", mo, 1000.0 - 30 - 10 * i if i < 10 else 1000.0, 1000.0)
        r.add("ks", "ks:05", "20005", mo, 1050.0 if i < 3 else 1000.0, 1000.0)
        r.add("ks", "ks:07", "20007", mo, 1040.0 if i < 10 else 1000.0, 1000.0)
        r.add("ks", "ks:09", "20009", mo, 1060.0 if i < 9 else 1000.0, 1000.0)
        r.add("ks", "ks:11", "20011", mo, 1010.0 if i < 3 else 1000.0, 1000.0)
        for c in range(10):
            v = 0.0 if c == 9 else 1000.0
            r.add("ks", f"ks:{21 + 2 * c}", f"200{21 + 2 * c}", mo, v, v)
        r.add("ks", "ks:15", "20015", mo, 1000.0 + 10 * (i + 1) if i < 10 else 10.0, 1000.0 if i < 10 else 9.5, "benefits_usd")
        r.add("sd", "sd:46001", "46001", mo, 1100.0, 1000.0)
        r.add("ca", "ca:06001", "06001", mo, 1100.0, 1000.0, "denials")
        r.add("co", "co:08001", "08001", mo, 1000.0, 1000.4, "benefits_usd")
        r.add("nj", "nj:34001", "34001", mo, 900.0, 900.0)
        r.add("nj", "nj:34001", "34001", mo, 400.0 if i else 401.0, 400.0, "households")
        r.add("nj", "nj:34001", "34001", mo, 810.0 if i == 5 else 800.0, 800.0, "benefits_usd")
    for c in range(10):
        r.add("va", f"va:51{c:03d}", f"51{c:03d}", "2023-01", 700.0, 700.0)
    return r.frames()


def report(p, h, notes=None):
    return pk.render(p, h, {}, notes=notes or {}, context={}, panel_names={}, unmapped=NO_UNMAPPED, computed="Computed in a test.")


def tables(text):
    """Each Markdown table in the report as a list of dicts, header to cell."""
    out, cur, head = [], None, None
    for line in text.splitlines():
        if line.startswith("| ") and not line.startswith("| ---"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cur is None:
                cur, head = [], cells
                out.append(cur)
            else:
                cur.append(dict(zip(head, cells)))
        elif not line.startswith("| ---"):
            cur = None
    return out


def first_row(text, state, measure="persons"):
    return next(r for r in tables(text)[0] if r["state"] == state and r["measure"] == measure)


def test_printable_needs_the_floor_of_pairs_differences_and_months():
    assert pk.printable(0.0, N, 0, 0) and not pk.printable(0.0, N - 1, 0, 0)
    assert pk.printable(4.2, 50, N, N) and not pk.printable(4.2, 50, N - 1, N) and not pk.printable(4.2, 50, 50, N - 1)
    assert pk.share(0.5, N) == "50.0" and pk.share(0.5, N - 1) == pk.FEWER
    assert pk.stat(4.2, 50, N - 1, N) == pk.FEWER and pk.stat(0.0, N, 0, 0) == "0.0" and pk.stat(-4.25, 50, N, N, 0) == "-4"


def test_the_report_prints_no_statistic_over_fewer_than_the_floor():
    p, h = synthetic()
    text = report(p, h)
    assert f"No median or percentile rests on differences in fewer than {N} months" in text and f"fewer than {N} months" == pk.FEWER
    assert ("no figure of hers. Where every pair is equal, or where a difference is shown to be a sum or a definition applied "
            "to published figures, her figures follow from what the states published.") in text
    s = {(r["source_id"], r["measure"]): r for r in pk.summary(pk.compare(p, h, {})).iter_rows(named=True)}
    first = tables(text)[0]
    assert {r["state"] for r in first} == {"mn", "ia"}
    for row in first:
        r = s[(row["state"], row["measure"])]
        if r["pairs"] < N:
            assert all(row[c] == pk.FEWER for c in ("exact", "within 0.5%", "within 2%", "median abs %", "95th pct abs %", "covered")), row
        for c, v in (("median abs %", r["median_abs_pct"]), ("95th pct abs %", r["p95_abs_pct"])):
            if v and (r["differ"] < N or r["differ_months"] < N):
                assert row[c] == pk.FEWER, (row, c)
    assert first_row(text, "mn")["95th pct abs %"] == pk.FEWER and first_row(text, "mn")["median abs %"] == "0.0"
    # No unit has ten months that differ, so none is named; the differences are counted by month,
    # and Iowa's one county prints no row: its months are counted without their figures.
    units, by_month = tables(text)[1:3]
    assert units == [] and {r["state"] for r in by_month} == {"mn"}
    assert by_month[0] == {"state": "mn", "measure": "persons", "month": "2023-01", "compared": "12", "differ": "3", "beyond 2%": "3"}
    assert f"fewer than {N} units compared are counted here and not printed: ia `persons` 2 months." in text
    assert not re.search(r"`(mn|ia):\d+`", text.split("## Not compared")[0])


def test_many_counties_apart_in_one_month_give_no_magnitude():
    p, h = maryland()
    text = report(p, h)
    row = first_row(text, "md")
    assert (row["pairs"], row["exact"], row["median abs %"], row["95th pct abs %"]) == ("288", "91.7", "0.0", pk.FEWER)
    assert tables(text)[1] == [] and tables(text)[2] == [{"state": "md", "measure": "persons", "month": "2023-12", "compared": "24", "differ": "24", "beyond 2%": "24"}]
    assert "md:24" not in text
    assert "a row where every unit compared differs says only that each of them differs" in text
    assert "fewer than 10 units compared" not in text


def test_no_figure_from_a_month_that_differs_reaches_the_report():
    # Every pair that differs in the synthetic and Maryland cases rests on too few months: its
    # percent (to a tenth or a hundredth, either sign) and her value must appear nowhere.
    for p, h in (synthetic(), maryland()):
        text = report(p, h)
        m = pk.compare(p, h, {}).filter(~pl.col("exact"))
        needles = {f"{v:.{d}f}" for x in m["pct"].to_list() for v in (x, -x) for d in (1, 2)}
        county = dict(p.select("source_unit_id", "county_fips").unique().iter_rows())
        keys = {(county[g], mo) for g, mo in m.select("group", "month").iter_rows()}
        needles |= {f"{v:.0f}" for cf, mo, _, v in h.iter_rows() if (cf, mo) in keys}
        found = [n for n in needles if re.search(rf"(?<![\d.]){re.escape(n)}(?![\d])", text)]
        assert not found, found


def test_units_are_named_only_with_ten_months_that_differ():
    p, h = kansas()
    text = report(p, h)
    units = {(r["unit"], r["measure"]): r for r in tables(text)[1]}
    assert set(units) == {("`ks:01`", "persons"), ("`ks:03`", "persons"), ("`ks:07`", "persons"), ("`ks:15`", "benefits_usd")}
    # ks:01: twelve months, -7.0 to -8.1; the median is -7.55, printed to a whole percent.
    assert (units[("`ks:01`", "persons")]["differ"], units[("`ks:01`", "persons")]["beyond 2%"], units[("`ks:01`", "persons")]["median %"]) == ("12", "12", "-8")
    # ks:03: ten months from -3 to -12 and two equal; over all twelve the median is -6.5.
    assert (units[("`ks:03`", "persons")]["differ"], units[("`ks:03`", "persons")]["median %"]) == ("10", "-6")
    assert (units[("`ks:07`", "persons")]["differ"], units[("`ks:07`", "persons")]["median %"]) == ("10", "4")
    # ks:15: ten months from +1 to +10, eight of them beyond 2 percent; its two cents months
    # count as zero, so the median over twelve is 4.5, not the 5.26 those months would make it.
    assert (units[("`ks:15`", "benefits_usd")]["months"], units[("`ks:15`", "benefits_usd")]["differ"],
            units[("`ks:15`", "benefits_usd")]["beyond 2%"], units[("`ks:15`", "benefits_usd")]["median %"]) == ("12", "10", "8", "4")
    # ks:05, ks:09 and ks:11 are counted by month, without names, beside the ten equal counties;
    # ks:11's one percent is not beyond 2, and the county zero in both files is equal.
    by_month = {(r["state"], r["measure"], r["month"]): r for r in tables(text)[2]}
    assert {k[0] for k in by_month} == {"ks"}
    assert by_month[("ks", "persons", "2023-01")] == {"state": "ks", "measure": "persons", "month": "2023-01", "compared": "13", "differ": "3", "beyond 2%": "2"}
    assert ("ks", "persons", "2023-10") not in by_month and by_month[("ks", "persons", "2023-09")]["differ"] == "1"
    # South Dakota and California's denials are left out of both tables; New Jersey's one county
    # is counted without a row.
    assert not any(r["state"] in ("sd", "ca") for r in tables(text)[1] + tables(text)[2])
    assert "not printed: nj `benefits_usd` 1 month; nj `households` 1 month." in text


def test_the_first_tables_percentile_is_the_nearest_rank_not_the_largest():
    p, h = kansas()
    m = pk.compare(p, h, {}).filter((pl.col("source_id") == "ks") & (pl.col("measure") == "persons"))
    a = sorted(abs(x) for x in m["pct"].drop_nulls().to_list())
    p95 = a[round(0.95 * (len(a) - 1))]
    assert p95 != a[-1]
    assert first_row(report(p, h), "ks")["95th pct abs %"] == f"{p95:.1f}"


def test_a_row_of_exactly_ten_pairs_prints_its_shares():
    p, h = kansas()
    row = first_row(report(p, h), "va")
    assert (row["pairs"], row["exact"], row["covered"]) == ("10", "100.0", "100.0")


def test_in_brief_counts_persons_and_households_both():
    p, h = kansas()
    text = report(p, h)
    assert "in 1 every pair of persons and households is equal (va)." in text


def test_apart_takes_the_median_over_every_compared_month():
    p, h = kansas()
    a = {r["group"]: r for r in pk.apart(pk.compare(p, h, {})).iter_rows(named=True)}
    assert set(a) == {"ks:01", "ks:03", "ks:07", "ks:15", "sd:46001", "ca:06001"}
    assert (a["ks:03"]["months"], a["ks:03"]["differ"], a["ks:03"]["beyond"], a["ks:03"]["median_pct"]) == (12, 10, 10, -6.5)


def test_coverage_counts_the_panels_units_her_file_lacks():
    # Two Arizona counties in the panel, one in her file: her side is fully covered, the
    # panel's is one unit of two, and the missing unit is named as not in her file.
    p = panel([{"source_id": "az", "source_unit_id": f"az:0400{c}", "county_fips": f"0400{c}", "month": "2023-01", "measure": "persons", "value": 10.0}
               for c in (1, 3)])
    h = hers([("04001", "2023-01", "persons", 10.0)])
    m = pk.compare(p, h, {})
    c = pk.coverage(p, h, m).row(0, named=True)
    assert (c["covered"], c["compared_units"], c["panel_units"]) == (1.0, 1, 2)
    assert pk.units_not_reached(p, h, m, {}).rows() == [("az", "az:04003", "persons", "not in her file")]


def test_rounding_is_a_fraction_of_a_dollar_a_county():
    # Cents in one county; a whole dollar in another; equal in a third; $50.40 in a fourth; and
    # two three-county units, one $2.50 apart (cents, under a dollar a county) and one two whole
    # dollars apart (under a dollar a county, not a matter of cents).
    p = panel([{"source_id": "co", "source_unit_id": f"co:0800{c}", "county_fips": f"0800{c}", "month": "2023-01", "measure": "benefits_usd", "value": 1000.0}
               for c in (1, 3, 5, 7)]
              + [{"source_id": "co", "source_unit_id": u, "county_fips": None, "month": "2023-01", "measure": "benefits_usd", "value": 3000.0}
                 for u in ("co:j1", "co:j2")])
    h = hers([("08001", "2023-01", "benefits_usd", 1000.4), ("08003", "2023-01", "benefits_usd", 1001.0), ("08005", "2023-01", "benefits_usd", 1000.0),
              ("08007", "2023-01", "benefits_usd", 1050.4),
              ("08011", "2023-01", "benefits_usd", 1000.0), ("08013", "2023-01", "benefits_usd", 1001.0), ("08015", "2023-01", "benefits_usd", 1001.5),
              ("08021", "2023-01", "benefits_usd", 1000.0), ("08023", "2023-01", "benefits_usd", 1001.0), ("08025", "2023-01", "benefits_usd", 1001.0)])
    m = pk.compare(p, h, {"co:j1": ("08011", "08013", "08015"), "co:j2": ("08021", "08023", "08025")}).sort("group")
    assert m.select("group", "exact", "rounding").rows() == [
        ("co:08001", False, True), ("co:08003", False, False), ("co:08005", True, False), ("co:08007", False, False),
        ("co:j1", False, True), ("co:j2", False, False)]


def test_a_state_that_differs_by_cents_alone_is_explained_by_rounding():
    # Colorado and Kansas differ in benefit dollars by cents; New Jersey's one benefits month is
    # ten whole dollars, so it is not in the sentence.
    p, h = kansas()
    text = report(p, h)
    assert "Benefit dollars in co, ks differ" in text and "**co.**" not in text


def test_the_not_explained_paragraph_counts_differences_beyond_rounding():
    # Kansas's benefit dollars: ten months apart, eight by more than 2 percent, and two by cents,
    # which the paragraph leaves out.
    p, h = kansas()
    text = report(p, h)
    assert ("`benefits_usd`, 10 of 12 pairs, 8 of them by more than 2 percent, in 10 months from January 2023 "
            "to October 2023") in text


def test_a_state_that_differs_without_a_note_is_reported_as_not_explained():
    p, h = synthetic()
    text = report(p, h)
    assert "**ia.** Not explained." in text and "**mn.** Not explained." in text
    assert "**ia.** Not explained. The pairs that differ beyond rounding, by measure: `persons`, 2 of 2 pairs, 2 of them by more than 2 percent, in 2 months" in text
    text = pk.render(p, h, {}, notes={"mn": "A note."}, context={"ia": "A fact."}, panel_names={}, unmapped=NO_UNMAPPED, computed="")
    assert "**mn.** A note." in text and "**mn.** Not explained." not in text and "A fact. Why her file differs is not known." in text


def test_not_compared_gives_each_states_reason():
    p = panel([
        # Oregon's series starts after hers ends; Utah is not in her file; Missouri's
        # applications are named otherwise in the panel; Minnesota is compared.
        {"source_id": "or", "source_unit_id": "or:41001", "county_fips": "41001", "month": "2025-08", "measure": "persons", "value": 5.0},
        {"source_id": "ut", "source_unit_id": "ut:49001", "county_fips": "49001", "month": "2023-01", "measure": "persons", "value": 5.0},
        {"source_id": "mo", "source_unit_id": "mo:29001", "county_fips": "29001", "month": "2023-01", "measure": "applications_received", "value": 5.0},
        {"source_id": "mn", "source_unit_id": "mn:01", "county_fips": "27001", "month": "2023-01", "measure": "persons", "value": 5.0},
    ])
    h = hers([("41001", "2020-11", "persons", 5.0), ("29001", "2023-01", "applications", 5.0), ("27001", "2023-01", "persons", 5.0)])
    nc = pk.not_compared(p, h, pk.compare(p, h, {}))
    assert nc.select("source_id", "measure", "why").rows() == [("mo", "applications", "not held"), ("or", "persons", "after"), ("ut", None, "no rows")]
    assert nc.filter(pl.col("source_id") == "or").select("lo", "her_hi").row(0) == ("2025-08", "2020-11")


def test_unmapped_columns_are_hers_with_a_value_in_the_panels_months():
    p = panel([{"source_id": "nj", "source_unit_id": "nj:34001", "county_fips": "34001", "month": "2023-01", "measure": "persons", "value": 5.0}])
    df = pl.DataFrame({"STATECOUNTYFIPS": [34001, 34001], "YEAR": [2023, 2019], "MONTH": [1, 1], "INDIVIDUALS": [5.0, 5.0],
                       "ELDERLY": [1.0, None], "INFANTS": [None, 1.0], "TANF_ADULTS": [1.0, 1.0]})
    assert pk.unmapped_columns(df, p).rows() == [("nj", "ELDERLY")]


def test_a_pair_where_hers_is_zero_counts_as_beyond_two_percent():
    p = panel([{"source_id": "ca", "source_unit_id": "ca:01", "county_fips": "06001", "month": "2023-01", "measure": "applications", "value": 5.0}])
    h = hers([("06001", "2023-01", "applications", 0.0)])
    m = pk.compare(p, h, {})
    assert pk.by_month(m, pk.apart(m)).select("compared", "differ", "beyond").rows() == [(1, 1, 1)]
    # Zero in both files is equal, not beyond (the script counts California's pairs with `_far`).
    z = pk.compare(panel([{"source_id": "ca", "source_unit_id": "ca:01", "county_fips": "06001", "month": "2023-01", "measure": "applications", "value": 0.0}]), h, {})
    assert z.select("exact", pk._far().alias("far")).rows() == [(True, False)]


def test_a_by_month_row_needs_ten_units_compared():
    # Ten counties in one month, two of them apart and one by a fraction under one, which is
    # rounding however large its percent: a row. Nine: the month is counted, not printed.
    for n, row in ((N, True), (N - 1, False)):
        r = Rows()
        for c in range(n):
            r.add("ne", f"ne:31{c:03d}", f"31{c:03d}", "2023-01", 530.0 if c < 2 else 10.0 if c == 2 else 500.0, 9.5 if c == 2 else 500.0)
        text = report(*r.frames())
        assert (tables(text)[2] == [{"state": "ne", "measure": "persons", "month": "2023-01", "compared": str(n), "differ": "2", "beyond 2%": "2"}]) is row
        assert ("not printed: ne `persons` 1 month." in text) is not row


def test_merged_sums_the_units_in_the_months_every_one_of_them_holds():
    # Two units, one with a county and one without, against her one county: hers is their sum in
    # every month, by cents in one benefits month. In the twelfth month the second unit has no
    # row, so the month is not compared; summed without it, it would differ.
    rows = []
    for i, mo in enumerate(months(12)):
        rows.append({"source_id": "mn", "source_unit_id": "mn:01", "county_fips": "27001", "month": mo, "measure": "persons", "value": 300.0 + i})
        rows.append({"source_id": "mn", "source_unit_id": "mn:01", "county_fips": "27001", "month": mo, "measure": "benefits_usd", "value": 1000.0})
        if i < 11:
            rows.append({"source_id": "mn", "source_unit_id": "mn:90", "county_fips": None, "month": mo, "measure": "persons", "value": 40.0})
            rows.append({"source_id": "mn", "source_unit_id": "mn:90", "county_fips": None, "month": mo, "measure": "benefits_usd", "value": 200.0})
    h = hers([("27001", mo, "persons", 340.0 + i) for i, mo in enumerate(months(12))]
             + [("27001", mo, "benefits_usd", 1200.5 if i == 3 else 1200.0) for i, mo in enumerate(months(12))])
    m = pk.merged(panel(rows), h, {}, ["mn:01", "mn:90"])
    assert (m.height, m["month"].max(), int(m["exact"].sum()), int(m["rounding"].sum())) == (22, "2023-11", 21, 1)
    assert pk.agree(m) == "100.0" and pk.agree(m.head(N - 1)) == pk.FEWER
