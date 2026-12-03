"""Does a source's count shift at a given month? A check for a suspected series break.

    uv run python scripts/check_series_continuity.py tx 2025-09
    uv run python scripts/check_series_continuity.py la 2025-10 --first 2024-07
    uv run python scripts/check_series_continuity.py la 2025-10 --la-capture PATH/TO/fy2026_FS_Part_Reg.pdf

Reads data/panel/panel.parquet (run `snap-panel build` first) and prints, for the month before
and the month itself:

- the units present in each, a unit being present when one of its rows has a value, and the
  units that start or stop;
- the flags the two months' rows carry beyond those every row of the source carries, so a pair
  that looks odd has its reason beside it;

for each measure the source has among MEASURES, each over the months that measure has:

- for each pair of consecutive months, the state's change and the spread of the units' log
  changes (units with FLOOR or more at July 2025, or at the measure's first month with a value
  after it when the source has no July 2025), and where the pair into the month ranks;
- how many units sit more than FAR robust standard deviations (1.4826 times the median
  absolute deviation) from their own usual monthly change, net of the state's change that
  month, in the month and in every other month. A pair with no usable state sum in one of its
  months (no unit with a value, or a month flagged `partial_month`) is left out and named;

and for persons and households:

- the step in the ratio of the state's count to FNA's, beside the usual monthly step;
- the median of that ratio over up to LEVEL_MONTHS months before the month and as many from
  it, leaving out months flagged LEVEL_SKIP, where the state's month is incomplete or FNA has
  none. Months flagged `fns_gap` stay in, since a shift of more than 2 percent would put that
  flag on the very months being measured, and the median keeps one odd month from moving
  the level.

What it can see. A change that moves the units by different amounts widens the spread and
puts units far from their own history. A change that moves every unit by the same proportion
leaves both alone and shows only in the ratio to FNA, as a step and as a change in its level;
one under about 1 percent is within the ratio's usual monthly movement and does not show at
all. For a state whose total FNA takes from the state itself, the ratio is always 1 and shows
nothing. A unit that starts or stops reporting is named.

--la-capture compares another copy of one of Louisiana's four report files (a Wayback
capture of the Department of Children and Family Services' site, say) with the newest
archived copy of the same file, cell by cell, for the months both hold.
"""

from __future__ import annotations

import argparse
import math
import statistics
from pathlib import Path

import polars as pl

from snap_panel.paths import PANEL_DIR, RAW_DIR

MEASURES = ("persons", "households", "persons_children", "persons_adults", "persons_age_lt5", "persons_age_5_17",
            "persons_age_18_59", "persons_age_60_64", "persons_age_65p", "benefits_usd")
BASE = "2025-07"
FLOOR = 500
FAR = 5.0
MIN_UNITS = 10  # a pair with fewer units holding a value in both months has no spread
LEVEL_MONTHS = 12
LEVEL_SKIP = ("fns_partial", "fns_missing")
PARTIAL = "partial_month"  # a month some of whose units the source does not cover
FNS = "fns_state_monthly"


def add_months(month: str, n: int) -> str:
    i = int(month[:4]) * 12 + int(month[5:]) - 1 + n
    return f"{i // 12}-{i % 12 + 1:02d}"


def spread(wide: pl.DataFrame, a: str, b: str) -> dict | None:
    d = wide.select(d=(pl.col(b).log() - pl.col(a).log()) * 100).drop_nulls().filter(pl.col("d").is_finite())["d"]
    if d.len() < MIN_UNITS:
        return None
    return {"pair": f"{a} to {b}", "units": d.len(), "median": d.median(), "iqr": d.quantile(0.75) - d.quantile(0.25), "sd": d.std()}


def state_sums(all_units: pl.DataFrame, months: list[str], partial: set[str]) -> dict[str, int | None]:
    """Month -> the sum of the units' values; None when no unit has a value, the sum is not
    positive, or the month is partial, since a sum over some of the units is not the state's."""
    out: dict[str, int | None] = {}
    for m in months:
        col = all_units[m]
        total = col.sum() if col.null_count() < col.len() and m not in partial else None
        out[m] = total if total else None
    return out


def far_units(wide: pl.DataFrame, sums: dict[str, int | None], months: list[str]) -> tuple[dict[str, int], list[str]]:
    """Month -> units more than FAR robust sd from their own usual change, net of the state's;
    and the months whose pair from the month before has no usable state sum, left out."""
    net: dict[str, dict[str, float]] = {}
    skipped = []
    for a, b in zip(months, months[1:]):
        if sums[a] is None or sums[b] is None:
            skipped.append(b)
            continue
        state = math.log(sums[b] / sums[a]) * 100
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
    return out, skipped


def floor_month(sums: dict[str, int | None]) -> str | None:
    """The first month from BASE on with a usable state sum, or failing that the last before BASE."""
    usable = sorted(m for m, s in sums.items() if s is not None)
    return next((m for m in usable if m >= BASE), usable[-1] if usable else None)


def measure_check(own: pl.DataFrame, measure: str, month: str) -> dict:
    """The spread, rank and far-unit count for one measure, over the months the measure has."""
    rows = own.filter(pl.col("measure") == measure)
    months = sorted(rows["month"].unique())
    out: dict = {"measure": measure}
    if month not in months[1:]:
        return out | {"note": f"no {month} or no month before it"}
    before = months[months.index(month) - 1]
    all_units = rows.pivot(on="month", index="source_unit_id", values="value")
    partial = set(rows.filter(pl.col("flags").list.contains(PARTIAL))["month"])
    sums = state_sums(all_units, months, partial)
    floor = floor_month(sums)
    out |= {"before": before, "floor_month": floor}
    if sums[before] is None or sums[month] is None:
        return out | {"note": f"no usable state sum in {before} or {month} (no unit with a value, or a partial month)"}
    wide = all_units.filter(pl.col(floor) >= FLOOR)
    pairs = [s for a, b in zip(months, months[1:]) if sums[a] is not None and sums[b] is not None and (s := spread(wide, a, b))]
    here = next((s for s in pairs if s["pair"] == f"{before} to {month}"), None)
    far, skipped = far_units(wide, sums, months)
    out |= {"state_pct": (sums[month] / sums[before] - 1) * 100, "skipped": skipped,
            "far": far.get(month, 0), "far_other": sorted(v for k, v in far.items() if k != month)}
    if here is None:
        return out | {"note": f"fewer than {MIN_UNITS} units with {FLOOR} or more at {floor} have a value in both months"}
    rank = sorted(s["iqr"] for s in pairs).index(here["iqr"]) + 1
    return out | {"spread": here, "rank": rank, "pairs": len(pairs)}


def ratio_check(own: pl.DataFrame, panel: pl.DataFrame, measure: str, month: str) -> dict | None:
    """The step in the ratio of the state's count to FNA's into the month, and its median level either side."""
    fips = own["state_fips"][0]
    rows = own.filter(pl.col("measure") == measure)
    if rows.is_empty():
        return None
    st = rows.group_by("month").agg(
        state=pl.when(pl.col("value").count() > 0).then(pl.col("value").sum()),
        skip=pl.any_horizontal(*(pl.col("flags").list.contains(f) for f in LEVEL_SKIP)).any(),
    )
    fns = panel.filter((pl.col("source_id") == FNS) & (pl.col("state_fips") == fips) & (pl.col("measure") == measure)).select("month", fns="value")
    r = st.join(fns, on="month").sort("month").with_columns(ratio=pl.col("state") / pl.col("fns")).drop_nulls("ratio")
    out: dict = {"measure": measure}
    if month not in r["month"] or r.height < 6:
        return out | {"note": f"no ratio in {month} or fewer than 6 months with one"}
    whole = r.filter(~pl.col("skip"))  # a partial month's ratio is about coverage, so no step is taken from or into it
    stepped = whole.with_columns(step=pl.col("ratio") - pl.col("ratio").shift(1)).drop_nulls("step")
    steps = sorted(abs(v) for v in stepped["step"])
    mine = stepped.filter(pl.col("month") == month)["step"]
    if mine.len():
        out |= {"step": mine[0], "median_step": steps[len(steps) // 2], "larger": sum(v > abs(mine[0]) for v in steps), "steps": len(steps)}
    before = r.filter((pl.col("month") >= add_months(month, -LEVEL_MONTHS)) & (pl.col("month") < month))
    after = r.filter((pl.col("month") >= month) & (pl.col("month") < add_months(month, LEVEL_MONTHS)))
    for side, frame in (("before", before), ("from", after)):
        kept = frame.filter(~pl.col("skip"))["ratio"]
        out[f"level_{side}"] = statistics.median(kept) if kept.len() else None
        out[f"level_{side}_months"] = kept.len()
        out[f"level_{side}_left_out"] = frame.height - kept.len()
    return out


def present(own: pl.DataFrame, month: str) -> set[str]:
    return set(own.filter((pl.col("month") == month) & pl.col("value").is_not_null())["source_unit_id"])


def flag_counts(rows: pl.DataFrame) -> dict[str, int]:
    """Flag -> how many of the rows carry it."""
    counts = rows["flags"].explode(empty_as_null=True).drop_nulls().value_counts()
    return dict(zip(counts["flags"], counts["count"]))


def month_flags(own: pl.DataFrame, month: str, every: set[str]) -> dict[str, int]:
    """Flag -> how many of the month's rows carry it, for the flags not on every row of the source."""
    return {f: n for f, n in sorted(flag_counts(own.filter(pl.col("month") == month)).items()) if f not in every}


def check(panel: pl.DataFrame, source: str, month: str, first: str) -> dict:
    """Everything the check prints, from the panel's rows."""
    own = panel.filter((pl.col("source_id") == source) & ~pl.col("flags").list.contains("state_total") & (pl.col("month") >= first))
    months = sorted(own["month"].unique())
    if month not in months[1:]:
        raise SystemExit(f"{source} has no month before {month} from {first}")
    before = months[months.index(month) - 1]
    every = {f for f, n in flag_counts(own).items() if n == own.height}
    a, b = present(own, before), present(own, month)
    return {
        "source": source, "before": before, "month": month,
        "units_before": len(a), "units_month": len(b), "stop": sorted(a - b), "start": sorted(b - a),
        "flags_before": month_flags(own, before, every), "flags_month": month_flags(own, month, every),
        "flags_month_rows": own.filter(pl.col("month") == month).height, "flags_before_rows": own.filter(pl.col("month") == before).height,
        "measures": [measure_check(own, m, month) for m in MEASURES if m in set(own["measure"])],
        "ratios": [r for m in ("persons", "households") if (r := ratio_check(own, panel, m, month))],
    }


def lines(res: dict) -> list[str]:
    """The printed report."""
    source, before, month = res["source"], res["before"], res["month"]

    def flag_list(flags: dict[str, int], rows: int) -> str:
        return ", ".join(f"{f} ({n} of {rows} rows)" for f, n in flags.items()) or "none"

    out = [f"{source}: {before} to {month}. Units {res['units_before']} and {res['units_month']}; "
           f"only before {res['stop']}; only after {res['start']}",
           f"  flags beyond those on every row: {before} {flag_list(res['flags_before'], res['flags_before_rows'])}; "
           f"{month} {flag_list(res['flags_month'], res['flags_month_rows'])}"]
    floors = {m["measure"]: m["floor_month"] for m in res["measures"] if m.get("floor_month")}
    if floors:
        at = sorted(set(floors.values()))
        out.append(f"  floor: units with {FLOOR} or more at " + (at[0] if len(at) == 1 else "; ".join(f"{m} {f}" for m, f in floors.items())))
    for m in res["measures"]:
        if "state_pct" not in m:
            out.append(f"  {m['measure']}: {m['note']}")
            continue
        others = m["far_other"]
        far = f"units far from their own history {m['far']} " + (f"(other months: median {others[len(others) // 2]}, most {others[-1]})" if others else "(no other months)")
        skipped = f"; pairs into {', '.join(m['skipped'])} left out, no usable state sum" if m["skipped"] else ""
        if "spread" not in m:
            out.append(f"  {m['measure']}: state {m['state_pct']:+.2f}%; {m['note']}; {far}{skipped}")
            continue
        s = m["spread"]
        out.append(f"  {m['measure']}: state {m['state_pct']:+.2f}%; {s['units']} units, median {s['median']:+.2f}, IQR {s['iqr']:.2f} "
                   f"(rank {m['rank']} of {m['pairs']} pairs, 1 the tightest), sd {s['sd']:.2f}; {far}{skipped}")
    for r in res["ratios"]:
        if "note" in r:
            out.append(f"  ratio to FNA, {r['measure']}: {r['note']}")
            continue
        if "step" in r:
            out.append(f"  ratio to FNA, {r['measure']}: step {r['step']:+.4f} into {month}; median monthly step {r['median_step']:.4f}; "
                       f"larger in {r['larger']} of {r['steps']} months")
        lb, la_ = r["level_before"], r["level_from"]
        level = (f"median level {'none' if lb is None else f'{lb:.4f}'} over {r['level_before_months']} months before {month}, "
                 f"{'none' if la_ is None else f'{la_:.4f}'} over {r['level_from_months']} from it")
        if lb is not None and la_ is not None:
            level += f" ({la_ - lb:+.4f})"
        out.append(f"  ratio to FNA, {r['measure']}: {level}; months in the {LEVEL_MONTHS}-month windows left out for "
                   f"{', '.join(LEVEL_SKIP)}: {r['level_before_left_out']} before, {r['level_from_left_out']} from")
    return out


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
        panel = pl.read_parquet(PANEL_DIR / "panel.parquet")
        print("\n".join(lines(check(panel, args.source, args.month, args.first))))


if __name__ == "__main__":
    main()
