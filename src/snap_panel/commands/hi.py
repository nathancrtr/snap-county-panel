"""Hawaii: DHS BESSD's SNAP Monthly Participation summaries, every archived edition."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import RAW_DIR, REPO_ROOT


def import_(args: argparse.Namespace) -> int:
    from snap_panel.fetch.hi import LANDING_URL, LISTINGS, SOURCE_ID, import_hi, unarchived_message
    from snap_panel.fetch.importer import ImportError_, PartialImport
    from snap_panel.paths import IMPORT_DIR, RAW_DIR

    try:
        records = import_hi(import_dir=IMPORT_DIR / SOURCE_ID, raw_dir=RAW_DIR, log=lambda m: print(m, file=sys.stderr),
                            same_bytes=args.same_bytes or ())
    except PartialImport as e:
        print(f"import hi: {e}", file=sys.stderr)
        return 1
    except (ImportError_, ValueError, OSError, RuntimeError) as e:
        print(f"import hi: {e}; nothing was archived", file=sys.stderr)
        return 1
    if not records:
        print(f"nothing in data/import/hi/; from a browser, save there first the SNAP page ({LANDING_URL}) and both media listings "
              f"({', '.join(LISTINGS.values())}), then the summaries they list that are new or modified; a summary saved before the "
              "listings is filed beside their dates, so a replacement posted in between would go unnoticed", file=sys.stderr)
        return 1
    print_records(records)
    print(unarchived_message(RAW_DIR))
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.commands.md import editions
    from snap_panel.fetch.archive import read_log
    from snap_panel.fetch.hi import LANDING_URL, LISTINGS, modified_dates
    from snap_panel.parse.hi import SOURCE_ID, Edition, parse_editions

    log = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path]
    site_of = {url: site for site, url in LISTINGS.items()}
    listings = [(site_of[r.url], (REPO_ROOT / r.path).read_bytes()) for r in log if r.url in site_of]
    files = [r for r in log if r.url not in site_of and r.url != LANDING_URL]
    if not files:
        print("no archived hi summary; run `snap-panel import hi`", file=sys.stderr)
        return 1
    modified = modified_dates(listings)
    eds = []
    for r in editions(files):
        if r.url not in modified:
            print(f"hi: {r.path} is in no archived media listing, so when it was posted is unknown", file=sys.stderr)
            return 1
        eds.append(Edition(name=r.path.rsplit("/", 1)[-1], data=(REPO_ROOT / r.path).read_bytes(), posted=modified[r.url],
                           vintage=stored_date(r), sha256=r.sha256))
    rows, revised = parse_editions(eds)
    if revised:
        print(f"hi: months whose archived editions differ (the newest is read): {revised}", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    parse_sub.add_parser("hi", help="Hawaii: every archived summary, the newest copy of each month").set_defaults(func=parse)
    if import_sub is not None:
        i = import_sub.add_parser("hi", help="Hawaii: the SNAP page, both BESSD media listings and the summaries saved into data/import/hi/")
        i.add_argument("--same-bytes", action="append", metavar="ARCHIVED_NAME",
                       help="admit this summary (<site>-<YYYY>-<MM>_<name>) though its bytes equal another upload's archived copy: "
                            "the upload was posted again unchanged (repeatable; the log line's note names the other address)")
        i.set_defaults(func=import_)
