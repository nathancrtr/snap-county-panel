"""Arizona: DES Statistical Bulletin PDFs, imported from a browser download."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def import_(args: argparse.Namespace) -> int:
    from snap_panel.fetch.az import SOURCE_ID, check_import, url_for_import
    from snap_panel.fetch.importer import ImportError_, import_folder

    try:
        records = import_folder(SOURCE_ID, url_for=url_for_import, check=check_import, log=lambda m: print(m, file=sys.stderr))
    except (ImportError_, ValueError) as e:
        print(f"import az: {e}; nothing was archived", file=sys.stderr)
        return 1
    if not records:
        print("nothing in data/import/az/; download the bulletins from the DES Documents Center there", file=sys.stderr)
        return 1
    print_records(records)
    return 0


def bulletins_by_month(source_id: str, vintage: str | None = None) -> dict[str, object]:
    """The newest archived copy of each month's bulletin, as of `vintage` (a fetch date) when given.

    Every import adds a dated folder holding only what was downloaded that day, so the
    series is the whole archive, not the latest folder (fixed 2026-10-24, when the
    September 2026 bulletin was the first imported on its own). A month archived twice
    with different bytes (a reissue) takes the later copy."""
    from snap_panel.fetch.archive import read_log
    from snap_panel.parse.az import parse_archived_name
    from snap_panel.paths import RAW_DIR

    newest: dict[str, object] = {}
    for rec in read_log(RAW_DIR / "fetch_log.jsonl"):
        if rec.source_id != source_id or not rec.path or not rec.path.endswith(".pdf"):
            continue
        if vintage is not None and rec.fetch_date > vintage:
            continue
        month = parse_archived_name(Path(rec.path).name)
        if month not in newest or rec.fetch_date >= newest[month].fetch_date:
            newest[month] = rec
    return dict(sorted(newest.items()))


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.az import SOURCE_ID, parse_pdf

    recs = bulletins_by_month(SOURCE_ID, args.vintage)
    if not recs:
        print("no archived az bulletin; run `snap-panel import az`", file=sys.stderr)
        return 1
    rows = []
    for month, rec in recs.items():
        rows += parse_pdf((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=month, where=rec.path)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    with_vintage(parse_sub.add_parser("az", help="Arizona DES Statistical Bulletin PDFs")).set_defaults(func=parse)
    if import_sub is not None:
        import_sub.add_parser("az", help="bulletins downloaded by hand into data/import/az/").set_defaults(func=import_)
