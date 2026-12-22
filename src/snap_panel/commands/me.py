"""Maine: OFI's monthly geographic distribution reports, imported from a browser download; the newest copy of each month is read."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records, report, stored_date


def import_(args: argparse.Namespace) -> int:
    from snap_panel.fetch.importer import ImportError_
    from snap_panel.fetch.me import SOURCE_ID, PartialImport, import_me, missing_message
    from snap_panel.paths import IMPORT_DIR, RAW_DIR

    try:
        records = import_me(import_dir=IMPORT_DIR / SOURCE_ID, raw_dir=RAW_DIR, log=lambda m: print(m, file=sys.stderr))
    except PartialImport as e:
        print(f"import me: {e}", file=sys.stderr)
        return 1
    except (ImportError_, ValueError, OSError) as e:
        print(f"import me: {e}; nothing was archived", file=sys.stderr)
        return 1
    if not records:
        print("nothing in data/import/me/; save the Data & Reports page and the monthly reports there from a browser", file=sys.stderr)
        return 1
    print_records(records)
    print(missing_message(RAW_DIR))
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.me import missing_months, reports_by_month
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.me import SOURCE_ID, parse_pdf
    from snap_panel.paths import RAW_DIR, REPO_ROOT

    recs = reports_by_month(RAW_DIR)
    if not recs:
        print("no archived me report; run `snap-panel import me`", file=sys.stderr)
        return 1
    replaced = missing_months(RAW_DIR)[2]
    if replaced:
        print("me: the newest index page links another file for " + ", ".join(f"{m} ({name})" for m, name in replaced.items())
              + "; the archived copy is read until it is imported", file=sys.stderr)
    rows = []
    for month, rec in recs.items():
        try:
            rows += parse_pdf((REPO_ROOT / rec.path).read_bytes(), expected_month=month, vintage=stored_date(rec), raw_sha256=rec.sha256)
        except ParseError as e:
            raise ParseError(f"{rec.path}: {e}") from e
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    parse_sub.add_parser("me", help="Maine: every archived monthly report, the newest copy of each month").set_defaults(func=parse)
    if import_sub is not None:
        import_sub.add_parser("me", help="Maine: the Data & Reports page and the monthly geographic distribution reports saved into data/import/me/").set_defaults(func=import_)
