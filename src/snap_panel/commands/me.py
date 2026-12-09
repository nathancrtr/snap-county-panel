"""Maine: OFI's monthly geographic distribution reports, imported from a browser download and archived only (no parser yet)."""

from __future__ import annotations

import argparse
import sys

from snap_panel.commands._util import print_records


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


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    if import_sub is not None:
        import_sub.add_parser("me", help="Maine: the Data & Reports page and the monthly geographic distribution reports saved into data/import/me/").set_defaults(func=import_)
