"""The panel against Pukelis's county-month file (ICPSR 39331, DS0002; `pukelis2025` in
docs/literature.md) on the unit-months both hold: an independent parse of many of the same
state publications. docs/validation/pukelis-comparison.md is the result.

ICPSR's terms bar redistributing her data, so nothing here writes her values: the output is
agreement statistics, computed on the fly from a copy the user downloads (an ICPSR account
and its terms are needed).

Her rows are counties. A panel unit is a county, or a set of counties named in the crosswalk
(`crosswalk.members`). Where two units share a county (Illinois's Kane and Madison are each
served by two offices), the units are merged into one comparison group, so a county is never
counted twice. Her county figure for a multi-county office is her own split of it; summing
the group recovers the office total only where her office map matches the crosswalk's.
"""

from __future__ import annotations

import polars as pl

# Her column -> the panel's measure.
MEASURES = {
    "INDIVIDUALS": "persons",
    "HOUSEHOLDS": "households",
    "ISSUANCE": "benefits_usd",
    "ADULTS": "persons_adults",
    "CHILDREN": "persons_children",
    "APPS_RECEIVED": "applications",
    "APPS_APPROVED": "applications_approved",
    "APPS_DENIED": "denials",
    "APPS_DENIED_PROCEDURAL": "denials_procedural",
    "APPS_DENIED_NEEDBASED": "denials_ineligible",
    "APPS_PROCESSED": "applications_disposed",
}


def her_rows(df: pl.DataFrame) -> pl.DataFrame:
    """DS0002 as long rows: county_fips (5 characters), month (YYYY-MM), measure, pk."""
    present = [c for c in MEASURES if c in df.columns]
    out = df.select(
        pl.col("STATECOUNTYFIPS").cast(pl.Int64).cast(pl.Utf8).str.zfill(5).alias("county_fips"),
        pl.format("{}-{}", pl.col("YEAR").cast(pl.Int64), pl.col("MONTH").cast(pl.Int64).cast(pl.Utf8).str.zfill(2)).alias("month"),
        *[pl.col(c).cast(pl.Float64).alias(MEASURES[c]) for c in present],
    )
    return out.unpivot(index=["county_fips", "month"], variable_name="measure", value_name="pk").drop_nulls("pk")


def groups(units: list[tuple[str, str, tuple[str, ...]]]) -> dict[str, tuple[str, list[str], list[str]]]:
    """Comparison groups from (source_id, source_unit_id, member counties): units of one source
    that share a county are merged. Returns group id -> (source_id, unit ids, county FIPS)."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for sid, uid, counties in units:
        for c in counties:
            a, b = find(f"u:{uid}"), find(f"c:{sid}:{c}")
            if a != b:
                parent[a] = b
    out: dict[str, tuple[str, list[str], list[str]]] = {}
    for sid, uid, counties in units:
        g = find(f"u:{uid}")
        _, us, cs = out.setdefault(g, (sid, [], []))
        us.append(uid)
        cs.extend(c for c in counties if c not in cs)
    return {"+".join(sorted(us)): (sid, sorted(us), sorted(cs)) for sid, us, cs in out.values()}


def compare(panel: pl.DataFrame, pk: pl.DataFrame, members: dict[str, tuple[str, ...]]) -> pl.DataFrame:
    """One row per comparison group, month and measure where both files hold a value for every
    unit and every county of the group: ours, hers is never kept, only `pct`, ours less hers
    over hers, in percent, and `exact`."""
    # A state's own total row (`state_total`) has no county and no members, so it joins no group.
    rows = panel.filter(pl.col("measure").is_in(list(MEASURES.values())) & (pl.col("source_id") != "fns_state_monthly")
                        & pl.col("value").is_not_null())
    units = []
    for sid, uid, cf in rows.select("source_id", "source_unit_id", "county_fips").unique().sort("source_unit_id").iter_rows():
        counties = (cf,) if cf else members.get(uid)
        if counties:
            units.append((sid, uid, tuple(counties)))
    g = groups(units)
    unit_group = pl.DataFrame([(u, gid, len(us)) for gid, (_, us, _) in g.items() for u in us],
                              schema={"source_unit_id": pl.Utf8, "group": pl.Utf8, "n_units": pl.Int64}, orient="row")
    county_group = pl.DataFrame([(c, gid, sid, len(cs)) for gid, (sid, _, cs) in g.items() for c in cs],
                                schema={"county_fips": pl.Utf8, "group": pl.Utf8, "source_id": pl.Utf8, "n_counties": pl.Int64}, orient="row")
    ours = (rows.join(unit_group, on="source_unit_id").group_by("group", "month", "measure")
            .agg(pl.col("value").sum(), pl.len().alias("got_units"), pl.col("n_units").first())
            .filter(pl.col("got_units") == pl.col("n_units")).drop("got_units", "n_units"))
    hers = (pk.join(county_group, on="county_fips").group_by("group", "source_id", "month", "measure")
            .agg(pl.col("pk").sum(), pl.len().alias("got"), pl.col("n_counties").first())
            .filter(pl.col("got") == pl.col("n_counties")).drop("got"))
    m = ours.join(hers, on=["group", "month", "measure"])
    # `counties` is how many of her county-months the group-month covers (coverage sums it).
    return m.select("source_id", "group", "month", "measure",
                    (pl.col("value") == pl.col("pk")).alias("exact"),
                    pl.when(pl.col("pk") != 0).then((pl.col("value") - pl.col("pk")) / pl.col("pk") * 100).alias("pct"),
                    pl.col("n_counties").alias("counties"))


def _within(tolerance: float) -> pl.Expr:
    """The share of all pairs within `tolerance` percent: an exact pair counts whatever `pct` is
    (both zero leaves it null), and a pair where hers is zero and ours is not counts as outside,
    so the three agreement columns share one denominator and nest."""
    return pl.when(pl.col("exact")).then(True).otherwise(pl.col("pct").abs() <= tolerance).fill_null(False).mean()


def summary(m: pl.DataFrame) -> pl.DataFrame:
    """Agreement by source and measure: groups, months, pairs, the share exactly equal, within
    0.5 and 2 percent (each over every pair, so the three are nested), and the median and 95th
    percentile of the absolute percent difference over the pairs that have one."""
    return (m.group_by("source_id", "measure").agg(
        pl.col("group").n_unique().alias("groups"), pl.col("month").min().alias("from"), pl.col("month").max().alias("to"),
        pl.len().alias("pairs"), pl.col("exact").mean().alias("exact"),
        _within(0.5).alias("within_0_5"), _within(2).alias("within_2"),
        pl.col("pct").abs().median().alias("median_abs_pct"), pl.col("pct").abs().quantile(0.95, "nearest").alias("p95_abs_pct"))
        .sort("source_id", "measure"))


def coverage(panel: pl.DataFrame, pk: pl.DataFrame, m: pl.DataFrame) -> pl.DataFrame:
    """How much of her file the comparison reaches, by source and measure: her county-months in
    the panel's states over the months the panel source holds that measure, and the share of
    them inside a compared group-month. Her county-months outside the panel's months are not
    counted; a county of hers that no unit of ours names is what lowers the share."""
    states = (panel.filter((pl.col("source_id") != "fns_state_monthly") & pl.col("county_fips").is_not_null())
              .select("source_id", pl.col("county_fips").str.slice(0, 2).alias("state_fips")).unique())
    span = (panel.filter(pl.col("value").is_not_null() & (pl.col("source_id") != "fns_state_monthly"))
            .group_by("source_id", "measure").agg(pl.col("month").min().alias("lo"), pl.col("month").max().alias("hi")))
    hers = (pk.with_columns(pl.col("county_fips").str.slice(0, 2).alias("state_fips")).join(states, on="state_fips")
            .join(span, on=["source_id", "measure"]).filter((pl.col("month") >= pl.col("lo")) & (pl.col("month") <= pl.col("hi"))))
    her_counts = hers.group_by("source_id", "measure").agg(pl.len().alias("her_county_months"))
    matched = m.select("source_id", "measure", "group", "month", "counties")
    # A compared group-month covers one of her county-months per county in the group, so the
    # numerator sums the groups' county counts (`counties`, from `compare`), not the group-months
    # (counting group-months would understate every multi-county group).
    got = matched.group_by("source_id", "measure").agg(pl.len().alias("compared_group_months"), pl.col("counties").sum().alias("compared_county_months"))
    return (her_counts.join(got, on=["source_id", "measure"], how="left").fill_null(0)
            .with_columns((pl.col("compared_county_months") / pl.col("her_county_months")).alias("covered")).sort("source_id", "measure"))


def outliers(m: pl.DataFrame, threshold: float = 2.0) -> pl.DataFrame:
    """Groups whose months disagree by more than `threshold` percent: how many months, the
    median signed difference and the months' span."""
    return (m.filter(pl.col("pct").abs() > threshold).group_by("source_id", "group", "measure")
            .agg(pl.len().alias("months"), pl.col("pct").median().alias("median_pct"), pl.col("month").min().alias("from"), pl.col("month").max().alias("to"))
            .sort("source_id", "group", "measure"))
