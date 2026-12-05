"""Connecticut: the Department of Social Services' town-by-month dataset on data.ct.gov."""

from __future__ import annotations

import argparse
import gzip
import sys

from snap_panel.commands._util import print_records, report, stored_date, with_vintage
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ct import fetch_ct

    print_records(fetch_ct())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.crosswalk.ct import check_against_archived_census, latest_crosswalk_path, load_ct_crosswalk
    from snap_panel.fetch.ct import CSV_FILENAME, STATEWIDE_FILENAME
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.ct import SOURCE_ID, Statewide, last_month, parse_csv, statewide_checks

    vintage = getattr(args, "vintage", None)
    logged = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(CSV_FILENAME)]
    recs = [r for r in logged if vintage is None or r.fetch_date == vintage]
    if not recs:
        print("no archived ct CSV; run `snap-panel fetch ct`", file=sys.stderr)
        return 1
    rec = recs[-1]
    # The statewide file the town file is checked against: the newest copy on file by the town
    # copy's fetch date. `fetch ct` takes both in one run.
    statewide_recs = [r for r in read_log(RAW_DIR / "fetch_log.jsonl")
                      if r.source_id == SOURCE_ID and r.path and r.path.endswith("/" + STATEWIDE_FILENAME) and r.fetch_date <= rec.fetch_date]
    if not statewide_recs:
        print(f"no archived ct statewide CSV ({STATEWIDE_FILENAME}) fetched by {rec.fetch_date}; run `snap-panel fetch ct`", file=sys.stderr)
        return 1
    st_rec = statewide_recs[-1]
    statewide = Statewide((REPO_ROOT / st_rec.path).read_bytes(), stored_date(st_rec), st_rec.sha256)
    copies = list(dict.fromkeys(r.path for r in logged))  # each stored copy once, oldest first
    earlier = copies[copies.index(rec.path) - 1] if copies.index(rec.path) > 0 else None
    try:
        crosswalk = latest_crosswalk_path(RAW_DIR)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1
    # The regions the towns are summed to must be the ones the map draws and the population
    # file counts; a CrosswalkError here stops the parse, as a ParseError does.
    check_against_archived_census(load_ct_crosswalk(crosswalk), RAW_DIR)
    data = gzip.decompress((REPO_ROOT / rec.path).read_bytes())
    rows = parse_csv(data, vintage=stored_date(rec), raw_sha256=rec.sha256, statewide=statewide, crosswalk_path=crosswalk)
    # The file is replaced whole and only grows. One that ends earlier than the copy before it
    # was cut short, though it can still start in January 2023 with no gap (parse/ct.py).
    if earlier is not None:
        ends, ended = max(r.month for r in rows), last_month(gzip.decompress((REPO_ROOT / earlier).read_bytes()))
        if ends < ended:
            raise ParseError(f"{rec.path} ends in {ends}, earlier than {earlier}, archived before it, which ends in {ended}")
    checks = statewide_checks(data, statewide.data)
    tight = min(checks, key=lambda c: c.slack)
    print(f"statewide check against {st_rec.path}: {len(checks)} months hold; the tightest, {tight.month}, "
          f"is {tight.gap} above the printed counts with {tight.zeros} cells printed 0 ({tight.bounds[0]} to {tight.bounds[1]})")
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ct", help="Connecticut data.ct.gov people served by town and type of assistance (stored gzipped) and statewide program participation").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("ct", help="Connecticut town CSV, TP09 and TBA summed to the nine planning regions, checked against the statewide CSV")).set_defaults(func=parse)
