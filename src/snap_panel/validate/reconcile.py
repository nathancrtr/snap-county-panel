"""Reconcile a state's source units against FNA state totals.

For each month and measure, sum the state's source units and compare with the
FNA monthly state figure. The result is a table, not a verdict: every month
gets a ratio and at most one flag, the first of these that applies.

    fns_partial           the state's own rows say the month is incomplete (a
                          row carries `partial_month`), or every unit is null
                          (a month the source nulled, such as Pennsylvania's
                          January 2024 dollars): the sum is of the units
                          present, null when there are none, and is not
                          compared with FNA
    fns_missing           FNA has no figure for the month yet (FNA lags the states)
    fns_gap               persons or households outside the tolerance: the gate
    fns_benefits_diverge  benefits_usd outside the coarse guard

Persons and households are the gate (decided 2026-10-12). They are what the
panel is for, and in every state that publishes them cleanly they match FNA to
the person. Benefit dollars are not comparable the same way: the states
publish what they issued by issuance month, while FNA's "Cost" reads as a net
federal obligation after returns and expungements, without replacements; FNA
does not say which line of its form it publishes (docs/notes/ny-benefits-gap.md).
In most states the steady state is about 1% above FNA, an exact match means FNA
has not reconciled the month yet, and one-month FNA-side dips reach twice the
state figure. So benefits keep their ratio in the table,
and only a ratio outside BENEFITS_GUARD sets a flag: wide enough to pass every
known definitional month, narrow enough to catch a state total that is far off
(a missing unit holding more than about 5 percent of the state's dollars, or a
doubled file). It cannot see a small county dropped or doubled.

Only the three measures FNA publishes are reconciled: persons, households,
benefits_usd. Component measures (ta_, non_ta_) are left alone. Rows flagged
`state_total` (a state's own statewide row, emitted by parsers so the county
sum can be checked against it) are excluded from the sum, except for a measure
for which the state has no other row in any month: there the statewide row
is compared with FNA in place of the sum (its `units` is 1), so the measure
is not left unchecked (decided 2026-12-04). In the build of
2026-12-04 the one such measure is Ohio's benefit dollars, which Ohio prints
on its statewide row only.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import polars as pl

DEFAULT_TOLERANCE = 0.02  # decided 2026-10-02; "a gap over 2 percent", so exactly 2 percent is inside
GATE_MEASURES = ("persons", "households")
BENEFITS_GUARD = (0.95, 1.60)  # decided 2026-10-12; docs/notes/ny-benefits-gap.md section 4
FNS_MEASURES = GATE_MEASURES + ("benefits_usd",)
PARTIAL_FLAG = "partial_month"  # set by a parser on every row of a month some of whose units are absent
FLAGS = ("fns_partial", "fns_missing", "fns_gap", "fns_benefits_diverge")


@dataclass(frozen=True)
class Reconciliation:
    table: pl.DataFrame  # state_fips, month, measure, units, null_units, state_sum, fns_value, ratio, gap_flag

    def flags_for(self, month: str, measure: str) -> tuple[str, ...]:
        hit = self.table.filter((pl.col("month") == month) & (pl.col("measure") == measure))
        if hit.height == 0:
            return ()
        f = hit["gap_flag"][0]
        return (f,) if f else ()

    def summary(self) -> str:
        t = self.table
        counts = ", ".join(f"{t.filter(pl.col('gap_flag') == f).height} {f}" for f in FLAGS)
        compared = t.filter(pl.col("ratio").is_not_null() & (pl.col("gap_flag") != "fns_partial").fill_null(True))
        worst = compared.with_columns((pl.col("ratio") - 1).abs().alias("dev")).sort("dev", descending=True).head(3)
        lines = [f"{t.height} month-measures: {counts}"]
        for r in worst.iter_rows(named=True):
            lines.append(f"  worst {r['month']} {r['measure']}: state {r['state_sum']} vs FNA {r['fns_value']} (ratio {r['ratio']:.4f})")
        return "\n".join(lines)


def statewide_measures(state_rows: pl.DataFrame) -> list[str]:
    """The FNA measures reconciliation compares from the state's statewide row: those the state
    has a `state_total` row for and no other row for, in any month. Unit rows that are all null
    are not absent: their months stay fns_partial, so a parser that nulls every county shows in
    the build instead of passing on the statewide figure."""
    is_total = pl.col("flags").list.contains("state_total")
    measures = state_rows.filter(pl.col("measure").is_in(FNS_MEASURES))
    from_units = set(measures.filter(~is_total)["measure"].unique())
    return sorted(set(measures.filter(is_total)["measure"].unique()) - from_units)


def reconcile(state_rows: pl.DataFrame, fns_rows: pl.DataFrame, state_fips: str, *, tolerance: float = DEFAULT_TOLERANCE) -> Reconciliation:
    """state_rows: long rows for one source (month, measure, value, source_unit_id, flags).
    fns_rows: fns_state_monthly rows (state_fips, month, measure, value)."""
    # A row with a null flags list is refused: `list.contains` is null on it, and the filter
    # below would drop the row from the state sum without a word.
    if state_rows["flags"].is_null().any():
        r = state_rows.filter(pl.col("flags").is_null()).row(0, named=True)
        raise ValueError(f"{state_fips}: unit {r['source_unit_id']} {r['month']} {r['measure']} has a null flags list; a parser writes [] for no flags")
    is_total = pl.col("flags").list.contains("state_total")
    measures = state_rows.filter(pl.col("measure").is_in(FNS_MEASURES))
    stand_in = statewide_measures(state_rows)
    if stand_in:
        twice = measures.filter(is_total & pl.col("measure").is_in(stand_in)).group_by("month", "measure").len().filter(pl.col("len") > 1)
        if twice.height:
            r = twice.row(0, named=True)
            raise ValueError(f"{state_fips}: {r['len']} statewide rows for {r['month']} {r['measure']}, which no unit carries; one is expected")
    sums = (
        measures.filter(pl.when(pl.col("measure").is_in(stand_in)).then(is_total).otherwise(~is_total))
        .group_by("month", "measure")
        .agg(
            pl.col("value").sum().alias("state_sum"),
            pl.col("value").null_count().alias("null_units"),
            pl.len().alias("units"),
            pl.col("flags").list.contains(PARTIAL_FLAG).any().alias("partial"),
        )
    )
    fns = (
        fns_rows.filter((pl.col("state_fips") == state_fips) & pl.col("measure").is_in(FNS_MEASURES))
        .select("month", "measure", pl.col("value").alias("fns_value"))
    )
    # One FNA row per month and measure, or the join below would multiply the state's rows.
    dup = fns.group_by("month", "measure").len().filter(pl.col("len") > 1)
    if dup.height:
        r = dup.row(0, named=True)
        raise ValueError(f"{state_fips}: FNA has {r['len']} rows for {r['month']} {r['measure']}; one is expected")
    # polars sums a column of nulls to 0; a month with no values has no sum.
    sums = sums.with_columns(
        pl.when(pl.col("null_units") == pl.col("units")).then(pl.lit(None, dtype=pl.Int64)).otherwise(pl.col("state_sum")).alias("state_sum"),
        (pl.col("partial") | (pl.col("null_units") == pl.col("units"))).alias("partial"),
    )
    t = sums.join(fns, on=["month", "measure"], how="left").with_columns(
        (pl.col("state_sum") / pl.col("fns_value")).alias("ratio")
    )
    lo, hi = BENEFITS_GUARD
    # The gate is decided on the counts, not the float ratio: |state - fns| * den > num * fns, with
    # tolerance = num / den, so a month exactly at the tolerance is inside it (0.02 is not a binary
    # fraction, and 1020 / 1000 - 1 is 0.020000000000000018).
    tol = Fraction(tolerance).limit_denominator(10**6)
    over = (pl.col("state_sum") - pl.col("fns_value")).abs() * tol.denominator > pl.col("fns_value") * tol.numerator
    t = t.with_columns(
        pl.when(pl.col("partial"))
        .then(pl.lit("fns_partial"))
        .when(pl.col("fns_value").is_null())
        .then(pl.lit("fns_missing"))
        .when(pl.col("measure").is_in(GATE_MEASURES) & over)
        .then(pl.lit("fns_gap"))
        .when((pl.col("measure") == "benefits_usd") & ((pl.col("ratio") < lo) | (pl.col("ratio") > hi)))
        .then(pl.lit("fns_benefits_diverge"))
        .otherwise(pl.lit(None))
        .alias("gap_flag"),
        pl.lit(state_fips).alias("state_fips"),
    ).sort("month", "measure")
    return Reconciliation(t.select("state_fips", "month", "measure", "units", "null_units", "state_sum", "fns_value", "ratio", "gap_flag"))
