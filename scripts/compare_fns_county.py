"""Each state's county counts beside FNA's own county file (FNS-388A, every January and July).

    uv run snap-panel parse fns-county && uv run snap-panel build
    uv run python scripts/compare_fns_county.py            # every state
    uv run python scripts/compare_fns_county.py la oh      # some

The build's own check compares a state's sum with FNA's, so it cannot see people counted in the
wrong county. This one can. For each state it prints the median ratio of the panel's county to
FNA's, and every county whose ratio is more than FAR from that median in the same direction in
every month both hold, for persons and then for households, with the county's benefit dollars
beside it. Dollars that agree where people do not mean the two count the same cases' people in
different counties.

It needs no network and no model, and it changes nothing. A county listed is a question, not a
defect: FNA's file has figures on the wrong county too, and counts cut short (`RELABELED_ROWS` and
`DEFECT_CELLS` in src/snap_panel/parse/fns_county_biannual.py, left out here), and the two can assign one case to
different counties. Left out: units that are not one county, a county either side has no value
for, and counties under FLOOR in FNA's file. FNA posts the file months late, so it says nothing
of a state's recent months.
"""

from __future__ import annotations

import argparse
import statistics

import polars as pl

from snap_panel.paths import INTERIM_DIR, PANEL_DIR

MEASURES = ("persons", "households", "benefits_usd")
FAR = 0.10
FLOOR = 200


def county_totals(df: pl.DataFrame) -> pl.DataFrame:
    """One value per county, month and measure: the sum of its rows, or none if any has no value."""
    return (df.filter(pl.col("county_fips").is_not_null() & pl.col("measure").is_in(MEASURES))
            .group_by("county_fips", "month", "measure")
            .agg(pl.when(pl.col("value").is_null().any()).then(None).otherwise(pl.col("value").sum()).alias("value"))
            .filter(pl.col("value").is_not_null()))


def compare(panel: pl.DataFrame, fns: pl.DataFrame) -> pl.DataFrame:
    """county_fips, month, measure, value (the panel's), fns, ratio."""
    return (county_totals(panel).join(county_totals(fns).rename({"value": "fns"}), on=["county_fips", "month", "measure"])
            .filter(pl.col("fns") > 0).with_columns((pl.col("value") / pl.col("fns")).alias("ratio")).sort("county_fips", "month"))


def far_counties(pairs: pl.DataFrame, measure: str) -> tuple[float | None, list[str]]:
    """(the state's median ratio, the counties more than FAR from it on one side in every month)."""
    own = pairs.filter(pl.col("measure") == measure)
    if not own.height:
        return None, []
    mid = statistics.median(own["ratio"])
    out = []
    for (fips,), g in own.group_by("county_fips", maintain_order=True):
        rel = [r / mid - 1 for r in g["ratio"]]
        if g["fns"].min() >= FLOOR and (min(rel) > FAR or max(rel) < -FAR):
            out.append(fips)
    return mid, out


def report(st: str, panel: pl.DataFrame, fns: pl.DataFrame) -> list[str]:
    rows = panel.filter(pl.col("source_id") == st)
    pairs = compare(rows, fns)
    if not pairs.height:
        return [f"{st}: no county and month in both"]
    names = dict(rows.filter(pl.col("county_fips").is_not_null()).select("county_fips", "source_unit_id").iter_rows())
    months = sorted(pairs["month"].unique())
    lines = [f"{st}: {pairs['county_fips'].n_unique()} counties, {', '.join(months)}"]
    for measure in MEASURES:
        mid, far = far_counties(pairs, measure)
        if mid is None:
            continue
        lines.append(f"  {measure}: median ratio {mid:.3f}, more than {FAR:.0%} from it in every month: {len(far) or 'none'}")
        for fips in far if measure != "benefits_usd" else ():
            own = pairs.filter(pl.col("county_fips") == fips)
            said = []
            for m in dict.fromkeys((measure, "benefits_usd")):
                r = own.filter(pl.col("measure") == m)["ratio"].to_list()
                if r:
                    said.append(f"{m} " + " ".join(f"{x:.2f}" for x in r))
            lines.append(f"    {names[fips]} ({fips}), panel over FNA by month: " + "; ".join(said))
    return lines


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("states", nargs="*", help="source ids; every panel state when none is given")
    args = ap.parse_args()
    panel = pl.read_parquet(PANEL_DIR / "panel.parquet")
    fns = pl.read_parquet(INTERIM_DIR / "fns_county_biannual.parquet")
    known = sorted(set(panel["source_id"]) - {"fns_state_monthly"})
    unknown = sorted(set(args.states) - set(known))
    if unknown:
        ap.error(f"not in the panel: {', '.join(unknown)}")
    for st in args.states or known:
        print("\n".join(report(st, panel, fns)))


if __name__ == "__main__":
    main()
