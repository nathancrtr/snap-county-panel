"""The panel against Pukelis's county-month file (ICPSR 39331, DS0002; `pukelis2025` in
docs/literature.md) on the unit-months both hold: an independent parse of many of the same
state publications. docs/validation/pukelis-comparison.md is the result, written by `render`.

ICPSR's terms bar redistributing her data, so nothing here writes her values: the output is
agreement statistics, computed on the fly from a copy the user downloads (an ICPSR account
and its terms are needed). A statistic from which one of her values can be recovered counts
as her value, and the panel's values are public, so a percent difference over one month
gives her count away. `MIN_MONTHS` is the floor that stops that:

- A median over a few months is one month's difference (an odd number of months) or the
  mean of two (an even number). Over one month it is that month. Over two, one of them
  usually exact, it is half the other. Over three, two of them exact, it is zero, and with
  one exact it is the smaller of the other two, so a reader with the panel's values tries
  two or three months and finds her count in one of them. A figure printed to a tenth of a
  percent fits one whole number for any count under about a thousand once the month is
  known, so the protection has to come from not knowing which month.
- Not knowing which county is no protection when the month is known: a percentile over
  many counties that all differ in one month is one county's difference in that month, and
  the list of candidates is the state's counties. So a share is printed only over at least
  `MIN_MONTHS` pairs, and a median or percentile that is not zero only when at least
  `MIN_MONTHS` pairs differ and they fall in at least `MIN_MONTHS` different months (a zero
  says no more than the share exactly equal does); otherwise the cell reads "fewer than 10
  months". Every such cell does rest on fewer than ten months: fewer than ten pairs, or
  fewer than ten differing pairs, means fewer than ten months.
- A unit is named only where at least `MIN_MONTHS` of its months differ, with the median
  over all its compared months to a whole percent, which on a count of a hundred or more fits
  a whole number in every one of them, so no month is singled out by which comes out whole.
  Every other difference is counted by state, measure and month, never by unit: a statement
  that one named county differs by more than 2 percent in one month narrows its value too.
  A month's counts are printed only where at least `MIN_UNITS` units are compared that month;
  in a state of one or two counties the count of units that differ names them. A row where
  every unit compared differs says that of each unit, and nothing about by how much.
- A row that is equal in every pair says her figures there are the panel's, which are the
  state's published figures, and a note that shows a difference to be a sum or a definition
  applied to published figures (two of the panel's units added, say) says her figures there
  follow from them. That is the finding the comparison exists to report, and the report says
  so beside its promise to print no figure of hers.

Her rows are counties. A panel unit is a county, or a set of counties named in the crosswalk
(`crosswalk.members`). Where two units share a county (Illinois's Kane and Madison are each
served by two offices), the units are merged into one comparison group, so a county is never
counted twice. Her county figure for a multi-county office is her own split of it; summing
the group recovers the office total only where her office map matches the crosswalk's.
"""

from __future__ import annotations

import polars as pl

# Her column -> the panel's measure, one name each: a count both files hold under another
# name is not compared (the report's *Not compared* lists them).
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
# Her columns that identify a row, and her columns for other programs.
ID_COLUMNS = ("STATE", "STATE_ABBREV", "STATEFIPS", "COUNTY", "COUNTYFIPS", "STATECOUNTYFIPS", "YM", "YEAR", "MONTH")
OTHER_PROGRAMS = ("TANF_", "MEDICAID_")

MIN_MONTHS = 10
FEWER = f"fewer than {MIN_MONTHS} months"
# The by-month table's floor: a month's counts print only where this many units are compared.
MIN_UNITS = MIN_MONTHS
THRESHOLD = 2.0


def _fips_month(df: pl.DataFrame) -> list[pl.Expr]:
    return [pl.col("STATECOUNTYFIPS").cast(pl.Int64).cast(pl.Utf8).str.zfill(5).alias("county_fips"),
            pl.format("{}-{}", pl.col("YEAR").cast(pl.Int64), pl.col("MONTH").cast(pl.Int64).cast(pl.Utf8).str.zfill(2)).alias("month")]


def her_rows(df: pl.DataFrame) -> pl.DataFrame:
    """DS0002 as long rows: county_fips (5 characters), month (YYYY-MM), measure, pk."""
    present = [c for c in MEASURES if c in df.columns]
    out = df.select(*_fips_month(df), *[pl.col(c).cast(pl.Float64).alias(MEASURES[c]) for c in present])
    return out.unpivot(index=["county_fips", "month"], variable_name="measure", value_name="pk").drop_nulls("pk")


def _panel_rows(panel: pl.DataFrame) -> pl.DataFrame:
    if "state_fips" not in panel.columns:
        panel = panel.with_columns(pl.col("county_fips").str.slice(0, 2).alias("state_fips"))
    return panel.filter((pl.col("source_id") != "fns_state_monthly") & pl.col("value").is_not_null())


def _state_total(panel: pl.DataFrame) -> pl.Expr:
    return pl.col("flags").list.contains("state_total") if "flags" in panel.columns else pl.lit(False)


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
    unit and every county of the group. Neither value is kept: only `pct`, ours less hers over
    hers, in percent; `exact`; and `rounding`, true where the two differ by a fraction of one
    and by less than one per county (a dollar, for benefits), which only a file that keeps
    cents can do."""
    # A state's own total row (`state_total`) has no county and no members, so it joins no group.
    rows = _panel_rows(panel).filter(pl.col("measure").is_in(list(MEASURES.values())))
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
                    ((pl.col("value") != pl.col("pk")) & ((pl.col("value") - pl.col("pk")).abs() < pl.col("n_counties"))
                     & ((pl.col("value") - pl.col("pk")) % 1 != 0)).alias("rounding"),
                    pl.col("n_counties").alias("counties"))


def _within(tolerance: float) -> pl.Expr:
    """The share of all pairs within `tolerance` percent: an exact pair counts whatever `pct` is
    (both zero leaves it null), and a pair where hers is zero and ours is not counts as outside,
    so the three agreement columns share one denominator and nest."""
    return pl.when(pl.col("exact")).then(True).otherwise(pl.col("pct").abs() <= tolerance).fill_null(False).mean()


def summary(m: pl.DataFrame) -> pl.DataFrame:
    """Agreement by source and measure: groups, months, pairs, how many differ and in how many
    distinct months, the share exactly equal, within 0.5 and 2 percent (each over every pair, so the three are nested),
    and the median and 95th percentile of the absolute percent difference over the pairs that
    have one."""
    return (m.group_by("source_id", "measure").agg(
        pl.col("group").n_unique().alias("groups"), pl.col("month").min().alias("from"), pl.col("month").max().alias("to"),
        pl.len().alias("pairs"), (~pl.col("exact")).sum().alias("differ"),
        pl.col("month").filter(~pl.col("exact")).n_unique().alias("differ_months"), pl.col("rounding").sum().alias("rounding"),
        pl.col("exact").mean().alias("exact"),
        _within(0.5).alias("within_0_5"), _within(THRESHOLD).alias("within_2"),
        pl.col("pct").abs().median().alias("median_abs_pct"), pl.col("pct").abs().quantile(0.95, "nearest").alias("p95_abs_pct"))
        .sort("source_id", "measure"))


def coverage(panel: pl.DataFrame, pk: pl.DataFrame, m: pl.DataFrame) -> pl.DataFrame:
    """How much of each file the comparison reaches, by source and measure.

    Her side: her county-months in the panel's states over the months the panel source holds
    that measure, and the share of them inside a compared group-month (`covered`). A county of
    hers that no unit of ours names lowers it; a unit of ours that her file lacks does not.

    The panel's side: `panel_units`, the units (other than the state's own total row) with a
    value for the measure in the months compared (`from` to `to` in `summary`), and
    `compared_units`, how many of them reach a compared group-month. A unit her file lacks, or
    one with no county, lowers it."""
    rows = _panel_rows(panel)
    states = (rows.filter(pl.col("county_fips").is_not_null())
              .select("source_id", pl.col("county_fips").str.slice(0, 2).alias("state_fips")).unique())
    span = rows.group_by("source_id", "measure").agg(pl.col("month").min().alias("lo"), pl.col("month").max().alias("hi"))
    hers = (pk.with_columns(pl.col("county_fips").str.slice(0, 2).alias("state_fips")).join(states, on="state_fips")
            .join(span, on=["source_id", "measure"]).filter((pl.col("month") >= pl.col("lo")) & (pl.col("month") <= pl.col("hi"))))
    her_counts = hers.group_by("source_id", "measure").agg(pl.len().alias("her_county_months"))
    # A compared group-month covers one of her county-months per county in the group, so the
    # numerator sums the groups' county counts (`counties`, from `compare`), not the group-months
    # (counting group-months would understate every multi-county group).
    got = m.group_by("source_id", "measure").agg(pl.len().alias("compared_group_months"), pl.col("counties").sum().alias("compared_county_months"))
    window = m.group_by("source_id", "measure").agg(pl.col("month").min().alias("from"), pl.col("month").max().alias("to"))
    ours = (rows.filter(~_state_total(rows)).join(window, on=["source_id", "measure"])
            .filter((pl.col("month") >= pl.col("from")) & (pl.col("month") <= pl.col("to")))
            .group_by("source_id", "measure").agg(pl.col("source_unit_id").n_unique().alias("panel_units")))
    reached = (m.select("source_id", "measure", pl.col("group").str.split("+").alias("unit")).explode("unit", empty_as_null=True).unique()
               .group_by("source_id", "measure").agg(pl.len().alias("compared_units")))
    return (her_counts.join(got, on=["source_id", "measure"], how="left").fill_null(0)
            .with_columns((pl.col("compared_county_months") / pl.col("her_county_months")).alias("covered"))
            .join(ours, on=["source_id", "measure"], how="left").join(reached, on=["source_id", "measure"], how="left")
            .sort("source_id", "measure"))


def units_not_reached(panel: pl.DataFrame, pk: pl.DataFrame, m: pl.DataFrame, members: dict[str, tuple[str, ...]]) -> pl.DataFrame:
    """The panel's units with a value for a compared measure in the months compared that reach
    no compared group-month for it, one row per unit, with why: `no county` (the unit names no
    place), `not in her file` (her file has no row for any of its counties in those months), or
    `incomplete` (in no month do both files hold every unit and county of its group)."""
    rows = _panel_rows(panel)
    window = m.group_by("source_id", "measure").agg(pl.col("month").min().alias("from"), pl.col("month").max().alias("to"))
    held = (rows.filter(~_state_total(rows)).join(window, on=["source_id", "measure"])
            .filter((pl.col("month") >= pl.col("from")) & (pl.col("month") <= pl.col("to")))
            .select("source_id", "measure", "source_unit_id", "county_fips", "from", "to").unique(["source_id", "measure", "source_unit_id"]))
    reached = m.select("source_id", "measure", pl.col("group").str.split("+").alias("source_unit_id")).explode("source_unit_id", empty_as_null=True).unique()
    missing = held.join(reached, on=["source_id", "measure", "source_unit_id"], how="anti")
    out = []
    for sid, measure, uid, cf, lo, hi in missing.sort("source_id", "source_unit_id", "measure").iter_rows():
        counties = (cf,) if cf else members.get(uid, ())
        if not counties:
            why = "no county"
        else:
            hit = pk.filter(pl.col("county_fips").is_in(list(counties)) & (pl.col("measure") == measure)
                            & (pl.col("month") >= lo) & (pl.col("month") <= hi)).height
            why = "incomplete" if hit else "not in her file"
        out.append((sid, uid, measure, why))
    return pl.DataFrame(out, schema={"source_id": pl.Utf8, "source_unit_id": pl.Utf8, "measure": pl.Utf8, "why": pl.Utf8}, orient="row")


def _far(threshold: float = THRESHOLD) -> pl.Expr:
    """A pair more than `threshold` percent apart; one where hers is zero and ours is not counts."""
    return ~pl.col("exact") & (pl.col("pct").is_null() | (pl.col("pct").abs() > threshold))


def apart(m: pl.DataFrame, threshold: float = THRESHOLD) -> pl.DataFrame:
    """The groups to name: each group and measure with at least `MIN_MONTHS` months that differ
    beyond rounding (one pair a month, so months and pairs are one count), with its compared
    months, those months, how many of them are beyond `threshold`, and the median signed difference
    over all its compared months (an exact or rounding month counts as zero)."""
    differ = ~pl.col("exact") & ~pl.col("rounding")
    return (m.group_by("source_id", "group", "measure").agg(
        pl.len().alias("months"), differ.sum().alias("differ"), (differ & _far(threshold)).sum().alias("beyond"),
        pl.when(differ).then(pl.col("pct")).otherwise(0.0).median().alias("median_pct"))
        .filter(pl.col("differ") >= MIN_MONTHS).sort("source_id", "group", "measure"))


def by_month(m: pl.DataFrame, named: pl.DataFrame, threshold: float = THRESHOLD) -> pl.DataFrame:
    """Every other difference beyond rounding, counted by source, measure and month and never
    by unit: the groups compared that month, how many differ beyond rounding, and how many of
    those are beyond `threshold`. The groups in `named` (from `apart`) are left out of the counts;
    `render` prints a month's counts only where `MIN_UNITS` groups are compared."""
    rest = m.join(named.select("source_id", "group", "measure"), on=["source_id", "group", "measure"], how="anti")
    differ = ~pl.col("exact") & ~pl.col("rounding")
    return (rest.group_by("source_id", "measure", "month").agg(
        pl.len().alias("compared"), differ.sum().alias("differ"), (differ & _far(threshold)).sum().alias("beyond"))
        .filter(pl.col("differ") > 0).sort("source_id", "measure", "month"))


def printable(value: float | None, pairs: int, differ: int, differ_months: int) -> bool:
    """Whether a median or percentile may be printed: a zero needs `MIN_MONTHS` pairs, and any
    other value `MIN_MONTHS` pairs that differ, in at least `MIN_MONTHS` distinct months, since
    it is drawn from them."""
    if value is None or value == 0:
        return pairs >= MIN_MONTHS
    return differ >= MIN_MONTHS and differ_months >= MIN_MONTHS


def share(x: float | None, pairs: int) -> str:
    """A share in percent to a tenth, or `FEWER` under `MIN_MONTHS` pairs."""
    if pairs < MIN_MONTHS:
        return FEWER
    return "" if x is None else f"{100 * x:.1f}"


def stat(x: float | None, pairs: int, differ: int, differ_months: int, digits: int = 1) -> str:
    """A median or percentile of percent differences, or `FEWER` where `printable` says no."""
    if not printable(x, pairs, differ, differ_months):
        return FEWER
    return "" if x is None else f"{x:.{digits}f}"



def merged(panel: pl.DataFrame, pk: pl.DataFrame, members: dict[str, tuple[str, ...]], units: list[str]) -> pl.DataFrame:
    """The comparison for several panel units taken as one, against her rows for all their
    counties: the units' values summed in each month and measure all of them hold."""
    rows = panel.filter(pl.col("source_unit_id").is_in(units) & pl.col("value").is_not_null())
    counties = sorted({c for u in units for c in (members.get(u) or rows.filter(pl.col("source_unit_id") == u)["county_fips"].drop_nulls().unique().to_list())})
    one = "+".join(units)
    summed = (rows.group_by("source_id", "month", "measure").agg(pl.col("value").sum(), pl.col("source_unit_id").n_unique().alias("n"))
              .filter(pl.col("n") == len(units)).drop("n")
              .with_columns(pl.lit(one).alias("source_unit_id"), pl.lit(None, pl.Utf8).alias("county_fips")))
    return compare(summed, pk.filter(pl.col("county_fips").is_in(counties)), {one: tuple(counties)})


def agree(m: pl.DataFrame) -> str:
    """The share of pairs equal or apart by rounding alone, under the report's floor."""
    return share((m["exact"] | m["rounding"]).mean() if m.height else None, m.height)

def not_compared(panel: pl.DataFrame, pk: pl.DataFrame, m: pl.DataFrame) -> pl.DataFrame:
    """Each panel state and measure the map reads that has no compared pair, with why:
    `no rows` (her county file has no row for the state), `after` (the panel's series starts
    after her last month for it; `lo` and `her_hi` say when), `not held` (her file has it for the
    state and the panel holds nothing under that name), or `other` (both hold it and no
    unit-month matches). A measure neither file holds for the state is left out."""
    rows = _panel_rows(panel).filter(~_state_total(panel))
    states = rows.select("source_id", "state_fips").unique()
    hers = (pk.with_columns(pl.col("county_fips").str.slice(0, 2).alias("state_fips")).join(states, on="state_fips")
            .group_by("source_id", "measure").agg(pl.col("month").min().alias("her_lo"), pl.col("month").max().alias("her_hi")))
    ours = (rows.filter(pl.col("measure").is_in(list(MEASURES.values())))
            .group_by("source_id", "measure").agg(pl.col("month").min().alias("lo"), pl.col("month").max().alias("hi")))
    done = m.select("source_id", "measure").unique()
    out = (hers.join(ours, on=["source_id", "measure"], how="full", coalesce=True).join(done, on=["source_id", "measure"], how="anti")
           .with_columns(pl.when(pl.col("her_hi").is_null()).then(pl.lit("no rows"))
                         .when(pl.col("lo").is_null()).then(pl.lit("not held"))
                         .when(pl.col("lo") > pl.col("her_hi")).then(pl.lit("after"))
                         .otherwise(pl.lit("other")).alias("why")))
    no_rows = states.join(hers.select("source_id").unique(), on="source_id", how="anti").select(
        "source_id", pl.lit(None, pl.Utf8).alias("measure"), pl.lit("no rows").alias("why"))
    out = out.filter(pl.col("why") != "no rows").select("source_id", "measure", "lo", "her_hi", "why")
    return pl.concat([out, no_rows.with_columns(pl.lit(None, pl.Utf8).alias("lo"), pl.lit(None, pl.Utf8).alias("her_hi"))
                      .select(out.columns)]).sort("source_id", "measure", nulls_last=True)


def unmapped_columns(df: pl.DataFrame, panel: pl.DataFrame) -> pl.DataFrame:
    """Her SNAP columns the map does not read that have a value for a panel state inside the
    months the panel holds for it: (source_id, column). Other programs' columns are left out."""
    other = [c for c in df.columns if c not in MEASURES and c not in ID_COLUMNS and not c.startswith(OTHER_PROGRAMS)]
    rows = _panel_rows(panel).filter(~_state_total(panel))
    span = rows.group_by("source_id", "state_fips").agg(pl.col("month").min().alias("lo"), pl.col("month").max().alias("hi"))
    if not other:
        return pl.DataFrame(schema={"source_id": pl.Utf8, "column": pl.Utf8})
    h = (df.select(*_fips_month(df), *[pl.col(c).is_not_null().alias(c) for c in other])
         .with_columns(pl.col("county_fips").str.slice(0, 2).alias("state_fips")).join(span, on="state_fips")
         .filter((pl.col("month") >= pl.col("lo")) & (pl.col("month") <= pl.col("hi"))))
    long = h.unpivot(index=["source_id"], on=other, variable_name="column", value_name="has").filter("has")
    return long.select("source_id", "column").unique().sort("source_id", "column")


def _month(ym: str) -> str:
    y, mo = ym.split("-")
    return f"{['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][int(mo) - 1]} {y}"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def render(panel: pl.DataFrame, pk: pl.DataFrame, members: dict[str, tuple[str, ...]], *, notes: dict[str, str],
           context: dict[str, str], panel_names: dict[str, str], unmapped: pl.DataFrame, computed: str,
           unit_names: dict[str, str] | None = None) -> str:
    """The report as Markdown. `notes` explain a state's differences (written by hand, after
    reading the results); a state whose pairs differ beyond rounding and has no note is listed
    as not explained, with `context` added where there is any. `panel_names` gives, per state,
    the names under which the panel holds counts the map looks for under others. `computed` is
    the line naming the inputs; `unit_names` gives a unit's name as its state prints it."""
    m = compare(panel, pk, members)
    s = summary(m)
    cov = coverage(panel, pk, m)
    cov_by = {(r["source_id"], r["measure"]): r for r in cov.iter_rows(named=True)}
    states = sorted(s["source_id"].unique().to_list())
    pp = s.filter(pl.col("measure").is_in(["persons", "households"])).group_by("source_id").agg(pl.col("differ").sum())
    pp_states = sorted(pp["source_id"].to_list())
    pp_equal = sorted(pp.filter(pl.col("differ") == 0)["source_id"].to_list())
    lines = [
        "# The panel against Pukelis's county-month file",
        "",
        "Kelsey Pukelis's *Supplemental Nutrition Assistance Program COVID-19 Policy and Enrollment Data, United States, 1987-2024* "
        "(ICPSR 39331, `pukelis2025` in `docs/literature.md`) holds a county-month file built from many of the same state "
        "publications the panel reads, parsed independently. This compares the two on eleven measures (persons, households, "
        "benefit dollars, adults, children, and six counts of applications and their outcomes), wherever both hold a value "
        "for the same unit and month under the measure name the comparison maps (`MEASURES` in "
        "`src/snap_panel/validate/pukelis.py`). Counts both files hold under other names are not compared; *Not compared* "
        "lists them. ICPSR's terms bar redistributing her data, so this file prints agreement statistics and no figure "
        "of hers. Where every pair is equal, or where a difference is shown to be a sum or a definition applied to "
        "published figures, her figures follow from what the states published. `scripts/compare_pukelis.py` reproduces "
        "the file from a copy downloaded from ICPSR.",
        "",
        "**How the rows are matched.** Her rows are counties. A panel unit is a county or a set of counties named in the "
        "crosswalk; units that share a county are merged into one comparison group, and a group-month is compared only when "
        "the panel has every unit and her file every county. A pair is one group in one month, a county-month where the unit "
        "is one county. A pair's percent difference is the panel's value less hers, over hers.",
        "",
        f"**No median or percentile rests on differences in fewer than {MIN_MONTHS} months.** With the panel's values public, a percent "
        "difference in one month gives her count, and a median over two or three months nearly does. So a share is printed "
        f"only over at least {MIN_MONTHS} pairs, and a median or percentile that is not zero only when at least {MIN_MONTHS} "
        f"pairs differ and they fall in at least {MIN_MONTHS} different months; otherwise the cell reads \"{FEWER}\". A unit "
        f"is named only where at least {MIN_MONTHS} of its months differ, with its median to a whole percent. Every other "
        f"difference is counted by state, measure and month, never by unit, and a month's counts are printed only where at "
        f"least {MIN_UNITS} units are compared.",
        "",
        computed,
        "",
        f"**In brief.** {len(states)} states share pairs with her file. Persons or households are compared in "
        f"{len(pp_states)} of them, and in {len(pp_equal)} every pair of persons and households is equal"
        + (f" ({', '.join(pp_equal)})." if pp_equal else "."),
        "",
        "## Agreement by state and measure",
        "",
        "Shares are of pairs, in percent, each over every pair, so a pair that is exactly equal is within "
        "every tolerance (both zero included) and a pair where her value is zero and ours is not is within none; "
        "the median and 95th percentile are of the absolute percent difference, over the pairs that have one. "
        "The overlap ends where her file ends, mostly April to June 2024. `covered` is the share of her county-months "
        "in that state, over the months the panel holds the measure, that fall inside a compared pair, each county "
        "of a multi-county group counted (an Illinois office group of five counties covers five of her county-months a "
        "month); the rest are counties no unit of ours names, or months a unit of ours lacks. `units` is the panel's side: "
        "of its units with a value for the measure in the months compared, how many reach a comparison (*Not compared* "
        "names the rest).",
        "",
        "| state | measure | groups | months | pairs | exact | within 0.5% | within 2% | median abs % | 95th pct abs % | her county-months | covered | units |",
        "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in s.iter_rows(named=True):
        c = cov_by.get((r["source_id"], r["measure"]))
        n, d, dm = r["pairs"], r["differ"], r["differ_months"]
        her_n, covered, units = (c["her_county_months"], share(c["covered"], n), f"{c['compared_units']} of {c['panel_units']}") if c else ("", "", "")
        lines.append(f"| {r['source_id']} | {r['measure']} | {r['groups']} | {r['from']} to {r['to']} | {n} | {share(r['exact'], n)} "
                     f"| {share(r['within_0_5'], n)} | {share(r['within_2'], n)} | {stat(r['median_abs_pct'], n, d, dm)} "
                     f"| {stat(r['p95_abs_pct'], n, d, dm)} | {her_n} | {covered} | {units} |")

    # Which states' differences are explained: by a note, or by rounding alone (every pair that
    # differs differs by a fraction of a dollar, less than a dollar a county).
    differs = s.filter(pl.col("differ") > 0)
    rounding = sorted(differs.filter((pl.col("rounding") > 0) & (pl.col("measure") == "benefits_usd"))["source_id"].to_list())
    unexplained = sorted({sid for sid, meas, d, rd in differs.select("source_id", "measure", "differ", "rounding").iter_rows()
                          if sid not in notes and d > rd})
    lines += ["", "## Where they differ", ""]
    if rounding:
        lines += [f"Benefit dollars in {', '.join(rounding)} differ in some pairs by a fraction of a dollar, less than a dollar "
                  "a county: her file keeps cents there and the panel's dollars are whole.", ""]
    for sid, note in notes.items():
        if sid in states:
            lines += [f"**{sid}.** {note}", ""]
    for sid in unexplained:
        parts = []
        for r in m.filter((pl.col("source_id") == sid) & ~pl.col("exact") & ~pl.col("rounding")).group_by("measure").agg(
                pl.len().alias("n"), _far().sum().alias("beyond"), pl.col("month").unique().sort().alias("months")).sort("measure").iter_rows(named=True):
            pairs = s.filter((pl.col("source_id") == sid) & (pl.col("measure") == r["measure"]))["pairs"].item()
            when = _month(r["months"][0]) if len(r["months"]) == 1 else f"{len(r['months'])} months from {_month(r['months'][0])} to {_month(r['months'][-1])}"
            parts.append(f"`{r['measure']}`, {r['n']} of {pairs} pairs, {r['beyond']} of them by more than 2 percent, in {when}")
        lines += [f"**{sid}.** Not explained. The pairs that differ beyond rounding, by measure: {'; '.join(parts)}. "
                  + (context.get(sid, "") + " " if sid in context else "") + "Why her file differs is not known.", ""]

    keep = ~((pl.col("source_id") == "ca") & (pl.col("measure") == "denials")) & (pl.col("source_id") != "sd")
    a = apart(m).filter(keep)
    names = unit_names or {}
    lines += [f"The tables below leave out California's denials and South Dakota, explained above and summarized in their rows "
              f"of the first table, and pairs that differ by rounding alone. Units with at least {MIN_MONTHS} months that differ: "
              "`months` counts the unit's compared months, `differ` those that differ, `beyond 2%` those more than 2 percent "
              "apart, and `median %` is the median difference over all its compared months, to a whole percent.", "",
              "| state | unit | measure | months | differ | beyond 2% | median % |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: |"]
    for r in a.iter_rows(named=True):
        label = f"`{r['group']}`" + (f" {names[r['group']]}" if r["group"] in names else "")
        lines.append(f"| {r['source_id']} | {label} | {r['measure']} | {r['months']} | {r['differ']} | {r['beyond']} "
                     f"| {stat(r['median_pct'], r['months'], r['differ'], r['differ'], 0)} |")
    b = by_month(m.filter(keep), a)
    few = b.filter(pl.col("compared") < MIN_UNITS)
    lines += ["", f"Every other difference, by state, measure and month, in months with at least {MIN_UNITS} units compared: "
              "`compared` counts the units compared that month, `differ` those that differ, and `beyond 2%` those more than "
              "2 percent apart. No unit is named; a row where every unit compared differs says only that each of them differs.", "",
              "| state | measure | month | compared | differ | beyond 2% |", "| --- | --- | --- | ---: | ---: | ---: |"]
    for r in b.filter(pl.col("compared") >= MIN_UNITS).iter_rows(named=True):
        lines.append(f"| {r['source_id']} | {r['measure']} | {r['month']} | {r['compared']} | {r['differ']} | {r['beyond']} |")
    if few.height:
        bits = [f"{sid} `{meas}` {n} month{'' if n == 1 else 's'}" for sid, meas, n in
                few.group_by("source_id", "measure").agg(pl.len()).sort("source_id", "measure").iter_rows()]
        lines += ["", f"Months with a difference and fewer than {MIN_UNITS} units compared are counted here and not printed: "
                  f"{'; '.join(bits)}."]

    nc = not_compared(panel, pk, m)
    lines += ["", "## Not compared", "", f"States compared: {', '.join(states)}."]
    no_rows = sorted(nc.filter((pl.col("why") == "no rows") & pl.col("measure").is_null())["source_id"].to_list())
    if no_rows:
        lines[-1] += f" Her county file has no rows for {', '.join(no_rows)}."
    after = nc.filter(pl.col("why") == "after")
    if after.height:
        bits = []
        for (sid,), g in after.group_by("source_id", maintain_order=True):
            ms = g["measure"].to_list()
            what = "its series" if sid not in states else f"its {_join([f'`{x}`' for x in ms])}"
            bits.append(f"{sid} ({what}: the panel's from {_month(g['lo'].min())}, hers ending {_month(g['her_hi'].max())})")
        lines[-1] += f" The panel's series start after hers end for {_join(sorted(bits))}."
    held = nc.filter(pl.col("why") == "not held")
    if held.height:
        bits = []
        for (sid,), g in held.group_by("source_id", maintain_order=True):
            bit = f"{sid} {_join([f'`{x}`' for x in g['measure'].to_list()])}"
            if sid in panel_names:
                bit += f" ({panel_names[sid]})"
            bits.append(bit)
        lines[-1] += (" Her file holds these for the panel's states and the panel holds nothing by county under the same name: "
                      f"{'; '.join(bits)}.")
    other = nc.filter(pl.col("why") == "other")
    if other.height:
        lines[-1] += (" Both hold these and no unit-month matches: "
                      f"{'; '.join(f'{sid} `{ms}`' for sid, ms in other.select('source_id', 'measure').iter_rows())}.")
    if unmapped.height:
        bits = [f"{sid} {', '.join(f'`{c}`' for c in g['column'].to_list())}" for (sid,), g in unmapped.group_by("source_id", maintain_order=True)]
        lines[-1] += (" Her file also has columns the map does not read with values for the panel's states in months the "
                      f"panel holds: {'; '.join(bits)}. Her columns for other programs (TANF, Medicaid) are left out.")
    lost = units_not_reached(panel, pk, m, members)
    if lost.height:
        why = {"no county": "no county", "not in her file": "not in her file", "incomplete": "no month both files hold"}
        bits = []
        for (sid,), g in lost.group_by("source_id", maintain_order=True):
            units = g.group_by("source_unit_id", "why", maintain_order=True).agg(pl.col("measure"))
            every = s.filter(pl.col("source_id") == sid).height
            bits.append(f"{sid} " + ", ".join(
                f"`{u}`{' ' + names[u] if u in names else ''} ({'' if len(ms) == every else _join(ms) + ' only: '}{why[w]})"
                for u, w, ms in units.iter_rows()))
        lines[-1] += f" The panel's units with a value in the months compared that reach no comparison, and why: {'; '.join(bits)}."
    lines.append("")
    return "\n".join(lines)
