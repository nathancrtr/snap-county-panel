"""Does a source's count shift at a given month? A check for a suspected series break.

    uv run python scripts/check_series_continuity.py tx 2025-09
    uv run python scripts/check_series_continuity.py la 2025-10 --first 2024-07
    uv run python scripts/check_series_continuity.py la 2025-10 --la-capture PATH/TO/fy2026_FS_Part_Reg.pdf

Reads data/panel/panel.parquet (run `snap-panel build` first) and prints, for each measure the
source has among persons, households and the age measures:

- the units present the month before and in the month itself;
- for each pair of consecutive months, the state's change and the spread of the units' log
  changes (units with 500 or more at July 2025), and where the pair into the month ranks;
- how many units sit more than five robust standard deviations (1.4826 times the median
  absolute deviation) from their own usual monthly change, net of the state's change that
  month, in the month and in every other month;
- the step in the ratio of the state's count to FNA's, beside the usual monthly step.

A change in what is counted shows as a wide or shifted pair, as units far from their own
history, or as a step in the ratio. None of the three shows at Texas's September 2025 (the
first dashboard month) or Louisiana's October 2025 (the first month under the Department of
Health), which is why neither is a `series_break` (docs/sources/tx.md, docs/sources/la.md).

--la-capture compares another copy of one of Louisiana's four report files (a Wayback
capture of the Department of Children and Family Services' site, say) with the newest
archived copy of the same file, cell by cell, for the months both hold.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import polars as pl

from snap_panel.paths import PANEL_DIR, RAW_DIR

MEASURES = ("persons", "households", "persons_children", "persons_adults",
            "persons_age_lt5", "persons_age_5_17", "persons_age_18_59", "persons_age_65p")
BASE = "2025-07"
FLOOR = 500
FAR = 5.0


def spread(wide: pl.DataFrame, a: str, b: str) -> dict | None:
    d = wide.select(d=(pl.col(b).log() - pl.col(a).log()) * 100).drop_nulls().filter(pl.col("d").is_finite())["d"]
    if d.len() < 10:
        return None
    return {"pair": f"{a} to {b}", "units": d.len(), "median": d.median(), "iqr": d.quantile(0.75) - d.quantile(0.25), "sd": d.std()}


def far_units(wide: pl.DataFrame, all_units: pl.DataFrame, months: list[str]) -> dict[str, int]:
    """Month -> units more than FAR robust sd from their own usual change, net of the state's."""
    net: dict[str, dict[str, float]] = {}
    for a, b in zip(months, months[1:]):
        state = math.log(all_units[b].sum() / all_units[a].sum()) * 100
        d = wide.select("source_unit_id", d=(pl.col(b).log() - pl.col(a).log()) * 100 - state)
        net[b] = {u: v for u, v in zip(d["source_unit_id"], d["d"]) if v is not None and math.isfinite(v)}
    out = {}
    for b, here in net.items():
        n = 0
        for u, v in here.items():
            hist = sorted(net[x][u] for x in net if x != b and u in net[x])
            if len(hist) < 8:
                continue
            med = hist[len(hist) // 2]
            mad = sorted(abs(h - med) for h in hist)[len(hist) // 2] or 0.05
            n += abs(v - med) / (1.4826 * mad) > FAR
        out[b] = n
    return out


def check(source: str, month: str, first: str) -> None:
    panel = pl.read_parquet(PANEL_DIR / "panel.parquet")
    own = panel.filter((pl.col("source_id") == source) & ~pl.col("flags").list.contains("state_total") & (pl.col("month") >= first))
    months = sorted(own["month"].unique())
    if month not in months[1:]:
        raise SystemExit(f"{source} has no month before {month} from {first}")
    before = months[months.index(month) - 1]
    ids = lambda m: set(own.filter(pl.col("month") == m)["source_unit_id"])  # noqa: E731
    print(f"{source}: {before} to {month}. Units {len(ids(before))} and {len(ids(month))}; "
          f"only before {sorted(ids(before) - ids(month))}; only after {sorted(ids(month) - ids(before))}")
    for measure in [m for m in MEASURES if m in set(own["measure"])]:
        all_units = own.filter(pl.col("measure") == measure).pivot(on="month", index="source_unit_id", values="value")
        wide = all_units.filter(pl.col(BASE) >= FLOOR)
        pairs = [s for a, b in zip(months, months[1:]) if (s := spread(wide, a, b))]
        here = next(s for s in pairs if s["pair"].endswith(month))
        rank = sorted(s["iqr"] for s in pairs).index(here["iqr"]) + 1
        state = (all_units[month].sum() / all_units[before].sum() - 1) * 100
        far = far_units(wide, all_units, months)
        others = sorted(v for k, v in far.items() if k != month)
        print(f"  {measure}: state {state:+.2f}%; {here['units']} units, median {here['median']:+.2f}, IQR {here['iqr']:.2f} "
              f"(rank {rank} of {len(pairs)} pairs, 1 the tightest), sd {here['sd']:.2f}; "
              f"units far from their own history {far[month]} (other months: median {others[len(others) // 2]}, most {others[-1]})")
    fips = own["state_fips"][0]
    for measure in ("persons", "households"):
        st = own.filter(pl.col("measure") == measure).group_by("month").agg(state=pl.col("value").sum())
        fns = panel.filter((pl.col("source_id") == "fns_state_monthly") & (pl.col("state_fips") == fips) & (pl.col("measure") == measure)).select("month", fns="value")
        r = st.join(fns, on="month").sort("month").with_columns(ratio=pl.col("state") / pl.col("fns")).drop_nulls("ratio")
        if month not in r["month"] or r.height < 6:
            continue
        r = r.with_columns(step=pl.col("ratio") - pl.col("ratio").shift(1)).drop_nulls("step")
        steps = sorted(abs(v) for v in r["step"])
        mine = r.filter(pl.col("month") == month)["step"][0]
        print(f"  ratio to FNA, {measure}: step {mine:+.4f} into {month}; median monthly step {steps[len(steps) // 2]:.4f}; "
              f"larger in {sum(v > abs(mine) for v in steps)} of {len(steps)} months")


def compare_la_capture(path: Path) -> None:
    from snap_panel.parse import la

    name = path.name.split("_", 1)[1] if path.name[:8].isdigit() else path.name
    _, kind = la.report_kind(name)
    archived = sorted(RAW_DIR.glob(f"la/*/{name}"))
    if not archived:
        raise SystemExit(f"no archived copy of {name} under data/raw/la")

    def read(p: Path) -> dict[str, list]:
        """Month -> every printed cell, in order."""
        pages = la.read_pages(p.read_bytes())
        if kind == "closures":
            return {m: sorted(c.values.items()) for m, c in la.parse_closures(pages).items()}
        out = {}
        for m, t in la.parse_table(kind, pages).items():
            rows = [*sorted(t.parishes.items()), *sorted(t.others.items()), ("state", t.state)]
            out[m] = [(label, i, v) for label, row in rows for i, v in enumerate(row.values)]
        return out

    theirs, ours = read(path), read(archived[-1])
    print(f"{path.name} against {archived[-1].relative_to(RAW_DIR.parent.parent)}")
    for month in sorted(theirs):
        a, b = theirs[month], ours.get(month)
        if b is None:
            print(f"  {month}: not in the archived copy")
            continue
        differ = len(a) != len(b) or sum(x != y for x, y in zip(a, b))
        print(f"  {month}: {len(a)} cells, {differ if differ is not True else 'row lists'} differ")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source")
    ap.add_argument("month", help="YYYY-MM, the month suspected of starting a new series")
    ap.add_argument("--first", default="2024-01", help="the first month to read (default 2024-01)")
    ap.add_argument("--la-capture", type=Path, help="another copy of a Louisiana report PDF to compare with the archived one")
    args = ap.parse_args()
    if args.la_capture:
        compare_la_capture(args.la_capture)
    else:
        check(args.source, args.month, args.first)


if __name__ == "__main__":
    main()
