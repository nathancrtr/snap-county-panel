"""Assemble data/panel/panel.parquet from the interim
tables, attaching reconciliation and period flags.

Columns: state_fips, county_fips, source_unit_id, month, measure, value,
source_id, vintage, raw_sha256, flags (list). FNA state totals are included as
their own rows (source_id fns_state_monthly, county_fips null,
source_unit_id "fns:<state_fips>") so both counts travel together.

Flags the builder adds, on top of the parser's own: the reconciliation flag
for the row's month and measure (validate/reconcile.py), the period flags in
PERIOD_FLAGS, and a series-break period flag from SERIES_BREAKS.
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
# neither does a source that changed hands or format while its count stayed
# the same: Louisiana's October 2025 and Texas's September 2025 were breaks
# here until 2026-12-01, when a unit-by-unit comparison found no change at
# either (docs/sources/la.md, docs/sources/tx.md). No source has a break
# after the baseline today, so no row carries `after_series_break`.
# tests/test_reconcile_panel.py checks this table against the parsers' own
# constants, so the two cannot drift apart.
SERIES_BREAKS = {"il": "2025-07"}


def _period_flag_expr() -> pl.Expr:
    expr = pl.lit(None, dtype=pl.Utf8)
    for month, flag in PERIOD_FLAGS.items():
        expr = pl.when(pl.col("month") == month).then(pl.lit(flag)).otherwise(expr)
    return expr


def _break_flag_expr(source_id: str | None) -> pl.Expr:
    first_new = SERIES_BREAKS.get(source_id or "")
    if first_new is None:
        return pl.lit(None, dtype=pl.Utf8)
    if first_new <= BASELINE_MONTH:
        return pl.when(pl.col("month") < first_new).then(pl.lit("before_series_break")).otherwise(pl.lit(None, dtype=pl.Utf8))
    return pl.when(pl.col("month") >= first_new).then(pl.lit("after_series_break")).otherwise(pl.lit(None, dtype=pl.Utf8))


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
    """source_id: the table's source, for SERIES_BREAKS; read from the rows when not given."""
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
