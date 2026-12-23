"""FNA bi-annual county file (FNS-388A), archived by `fetch fns`."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, stored_date, with_vintage
from snap_panel.paths import INTERIM_DIR, REPO_ROOT


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.fns_county_biannual import SOURCE_ID, parse_zip, to_dataframe

    rec = latest_file(SOURCE_ID, args.vintage, suffix=".zip")
    if rec is None:
        print(f"no archived {SOURCE_ID} zip" + (f" for vintage {args.vintage}" if args.vintage else "") + "; run `snap-panel fetch fns`", file=sys.stderr)
        return 1
    rows = parse_zip(REPO_ROOT / rec.path, vintage=stored_date(rec), raw_sha256=rec.sha256)
    df = to_dataframe(rows)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    out = INTERIM_DIR / f"{SOURCE_ID}.parquet"
    df.write_parquet(out)
    areas = df.select("fns_code", "fns_name").unique().height
    unmatched = df.filter(df["flags"].list.contains("unmatched_county")).select("fns_code", "fns_name").unique().height
    print(f"{df.height} rows, {df['month'].n_unique()} months {df['month'].min()}..{df['month'].max()}, {areas} project areas ({unmatched} unmatched to a county) -> {out}")
    return 0


def check(args: argparse.Namespace) -> int:
    """`validate fns-county`: the file's sums by state against FNA's state file, and the rows that print one another's figures."""
    import polars as pl

    from snap_panel.parse.fns_county_biannual import MEASURES, RELABELED_ROWS, SOURCE_ID, named_defects, parse_zip, to_dataframe
    from snap_panel.validate import fns_county as v

    rec = latest_file(SOURCE_ID, args.vintage, suffix=".zip")
    state_file = INTERIM_DIR / "fns_state_monthly.parquet"
    if rec is None or not state_file.exists():
        print("needs FNA's county file in the archive (`fetch fns`) and data/interim/fns_state_monthly.parquet (`parse fns`)", file=sys.stderr)
        return 1
    printed = to_dataframe(parse_zip(REPO_ROOT / rec.path, vintage=stored_date(rec), raw_sha256=rec.sha256, as_printed=True))
    print(f"{rec.path}, as printed\n")

    sums = v.state_sums(printed, pl.read_parquet(state_file))
    print(f"The project areas of each state, added up, against {state_file.name}:")
    for m in v.SUM_MEASURES:
        s = sums.filter(pl.col("measure") == m)
        far = v.outside(s)
        print(f"  {m}: {s.height} state-months, {s.filter(pl.col('areas') == pl.col('state')).height} equal, {far.height} outside {v.TOLERANCE_PCT:.0f} percent")
        if m == "benefits_usd" and not args.dollars:
            print("    (--dollars lists them)")
            continue
        for r in far.iter_rows(named=True):
            print(f"    {r['name']} {r['month']}: {r['areas']:,} against {r['state']:,} ({r['ratio']:.3f})")

    named = named_defects()
    found = v.find_trades(printed, named)
    right, missed = v.recovered(found.trades, RELABELED_ROWS)
    print(f"\nRows that print one another's figures. Of the {len(right) + len(missed)} in RELABELED_ROWS the search finds {len(right)}, each with the source named there"
          + (f"; not {', '.join(' '.join(k) for k in sorted(missed))}" if missed else "") + ".")
    print("Trades of the counts of people it would not have seen, the areas being of about one size: "
          + ", ".join(f"{found.unseen[k]:,} of {found.tested[k]:,} {said}" for k, said in (("alphabetical", "in alphabetical order"), ("neighbors", "between a row and the next"))) + ".")
    rest: dict[tuple, list] = {}
    for t in v.unnamed(found.trades, named):
        rest.setdefault(tuple(sorted(t.source.items())), []).append(t)
    print(f"Not named in the parser: {len(rest)}" + (". A person looks before a row is named (the gain in log likelihood after each measure):" if rest else "."))
    for source, trades in rest.items():
        print("  " + "; ".join(f"{code} {name} prints {of}'s" for (code, name), (_, of) in source))
        for t in trades:
            print(f"    {t.month}: " + ", ".join(f"{m} {t.gain[m]:.0f}" for m in MEASURES if m in t.gain))
    return 0


def register(fetch_sub, parse_sub) -> None:
    with_vintage(parse_sub.add_parser("fns-county", help="FNA bi-annual county (FNS-388A) workbooks")).set_defaults(func=parse)
