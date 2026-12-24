"""Assemble data/panel/panel.parquet from the interim
tables, attaching reconciliation and period flags.

Columns: state_fips, county_fips, source_unit_id, month, measure, value,
source_id, vintage, raw_sha256, flags (list). FNA state totals are included as
their own rows (source_id fns_state_monthly, county_fips null,
source_unit_id "fns:<state_fips>") so both counts travel together.

Flags the builder adds, on top of the parser's own: the reconciliation flag
for the row's month and measure (validate/reconcile.py), the period flags in
PERIOD_FLAGS, and a series-break period flag from SERIES_BREAKS and MEASURE_BREAKS.
"""

from __future__ import annotations

from pathlib import Path

import polars as pl

from snap_panel.paths import INTERIM_DIR, PANEL_DIR
from snap_panel.validate.reconcile import Reconciliation, reconcile

SCHEMA = {
    "state_fips": pl.Utf8,
    "county_fips": pl.Utf8,
    "source_unit_id": pl.Utf8,
    "month": pl.Utf8,
    "measure": pl.Utf8,
    "value": pl.Int64,
    "source_id": pl.Utf8,
    "vintage": pl.Utf8,
    "raw_sha256": pl.Utf8,
    "flags": pl.List(pl.Utf8),
}

PERIOD_FLAGS = {"2025-11": "shutdown_nov2025"}
BASELINE_MONTH = "2025-07"  # fixed in code; other baselines are sensitivity only

# Sources whose count changed definition inside the window: source_id -> the
# first month of the new series (decided 2026-10-12). The parser puts
# `series_break` on that month's rows, the event. The panel puts a period flag
# on every row on the far side of the break from BASELINE_MONTH,
# `before_series_break` or `after_series_break`, so a consumer can select the
# rows comparable with the baseline without knowing the date. A series that
# merely starts after the baseline (Oregon) has no break and no flag, and
# neither does a change of agency or format that leaves the count unchanged;
# each source's note (docs/sources/<st>.md) holds the evidence for its entry
# here or its absence. tests/test_reconcile_panel.py checks this table
# against the parsers' own constants, so the two cannot drift apart.
SERIES_BREAKS = {"al": "2026-05", "il": "2025-07"}

# The same, for a source in which only some measures break: source_id -> measure
# -> the first month of its new series. California's CF 296 form of July 2025
# changed the level of these four and left its caseload, participation and other
# counts running straight through (docs/sources/ca.md, *Flags and refusals*).
# Its other measures get no period flag. Maine's households move between counties
# where the state's workbook replaces its monthly report, and its persons and
# dollars do not (docs/sources/me.md, *In brief*). Tennessee's persons and households
# fall 7.4 percent statewide in March 2025, with a fall in every county (3.2 to 11.6
# percent on persons, 4.5 to 9.5 on households), while its dollars do not move
# (docs/sources/tn.md, *In brief*). A source is in one table or the other.
MEASURE_BREAKS = {
    "ca": dict.fromkeys(("applications_expedited", "applications_expedited_not_entitled", "recertifications_ineligible", "recertifications_overdue"), "2025-07"),
    "me": {"households": "2024-06"},
    "tn": dict.fromkeys(("persons", "households"), "2025-03"),
    # Its expedited applications step down statewide and no report says why (docs/sources/mo.md, *In brief*).
    "mo": {"applications_expedited": "2024-11"},
}


def _period_flag_expr() -> pl.Expr:
    expr = pl.lit(None, dtype=pl.Utf8)
    for month, flag in PERIOD_FLAGS.items():
        expr = pl.when(pl.col("month") == month).then(pl.lit(flag)).otherwise(expr)
    return expr


def _break_flag_expr(source_id: str | None) -> pl.Expr:
    def side(first_new: str) -> tuple[pl.Expr, str]:
        if first_new <= BASELINE_MONTH:
            return pl.col("month") < first_new, "before_series_break"
        return pl.col("month") >= first_new, "after_series_break"

    expr = pl.lit(None, dtype=pl.Utf8)
    if (first_new := SERIES_BREAKS.get(source_id or "")) is not None:
        far, flag = side(first_new)
        expr = pl.when(far).then(pl.lit(flag)).otherwise(expr)
    for measure, first_new in MEASURE_BREAKS.get(source_id or "", {}).items():
        far, flag = side(first_new)
        expr = pl.when((pl.col("measure") == measure) & far).then(pl.lit(flag)).otherwise(expr)
    return expr


def _with_flags(df: pl.DataFrame, *extra: pl.Expr) -> pl.DataFrame:
    return df.with_columns(
        pl.concat_list([pl.col("flags"), pl.concat_list([_period_flag_expr(), *extra])]).list.drop_nulls().alias("flags")
    )


def fns_panel_rows(fns: pl.DataFrame) -> pl.DataFrame:
    return (
        fns.filter(pl.col("level") == "state")
        .select(
            "state_fips",
            pl.lit(None, dtype=pl.Utf8).alias("county_fips"),
            ("fns:" + pl.col("state_fips")).alias("source_unit_id"),
            "month", "measure", "value", "source_id", "vintage", "raw_sha256", "flags",
        )
    )


def state_panel_rows(state: pl.DataFrame, rec: Reconciliation, source_id: str | None = None) -> pl.DataFrame:
    """source_id: the table's source, for SERIES_BREAKS and MEASURE_BREAKS; read from the rows when not given."""
    if source_id is None and state.height:
        source_id = state["source_id"][0]
    gaps = rec.table.select("month", "measure", "gap_flag")
    df = state.join(gaps, on=["month", "measure"], how="left")
    df = _with_flags(df, pl.col("gap_flag"), _break_flag_expr(source_id))
    return df.select(list(SCHEMA))


def build_panel(state_sources: dict[str, str], *, interim_dir: Path = INTERIM_DIR, panel_dir: Path = PANEL_DIR, tolerance: float | None = None) -> tuple[pl.DataFrame, dict[str, Reconciliation]]:
    """state_sources: source_id -> state_fips for every state interim table to include."""
    fns = pl.read_parquet(interim_dir / "fns_state_monthly.parquet")
    parts = [_with_flags(fns_panel_rows(fns), pl.lit(None, dtype=pl.Utf8)).select(list(SCHEMA))]
    recs: dict[str, Reconciliation] = {}
    for source_id, state_fips in state_sources.items():
        state = pl.read_parquet(interim_dir / f"{source_id}.parquet")
        kwargs = {"tolerance": tolerance} if tolerance is not None else {}
        rec = reconcile(state, fns, state_fips, **kwargs)
        recs[source_id] = rec
        parts.append(state_panel_rows(state, rec, source_id))
    panel = pl.concat(parts).cast(SCHEMA).sort("state_fips", "source_id", "source_unit_id", "measure", "month")
    panel_dir.mkdir(parents=True, exist_ok=True)
    panel.write_parquet(panel_dir / "panel.parquet")
    for source_id, rec in recs.items():
        rec.table.write_parquet(panel_dir / f"reconciliation_{source_id}.parquet")
    return panel, recs
