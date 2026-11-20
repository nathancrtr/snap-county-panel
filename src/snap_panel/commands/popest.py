"""Census county population estimates."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import latest_file, stored_date, with_vintage
from snap_panel.paths import INTERIM_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.census import fetch_popest

    for rec in fetch_popest():
        print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {'stored' if rec.stored else 'unchanged'}")
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.census_popest import AGESEX_FILES, SOURCE_ID, TOTALS_FILES, parse_files, to_dataframe

    files = {}
    for name in TOTALS_FILES.keys() | AGESEX_FILES.keys():
        rec = latest_file(SOURCE_ID, args.vintage, suffix="/" + name)
        if rec is None:
            print(f"no archived {name}" + (f" for vintage {args.vintage}" if args.vintage else "") + "; run `snap-panel fetch popest`", file=sys.stderr)
            return 1
        files[name] = ((REPO_ROOT / rec.path).read_bytes(), stored_date(rec), rec.sha256)
    df = to_dataframe(parse_files(files))
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    out = INTERIM_DIR / f"{SOURCE_ID}.parquet"
    df.write_parquet(out)
    print(f"{df.height} rows, years {df['year'].min()}..{df['year'].max()}, {df['county_fips'].n_unique()} county codes, measures {sorted(df['measure'].unique())} -> {out}")
    return 0


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("popest", help="Census county population estimates").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("popest", help="Census county population estimates")).set_defaults(func=parse)
