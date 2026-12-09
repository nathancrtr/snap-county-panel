"""Louisiana: LDH SNAP program statistics PDFs, one set per state fiscal year."""

from __future__ import annotations

import argparse
import re
import sys

from pathlib import Path

from snap_panel.commands._util import files_in_vintage, print_records, report, stored_date, with_vintage
from snap_panel.paths import RAW_DIR, REPO_ROOT
from snap_panel.site.pages import WAYBACK


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.la import fetch_la, fetch_la_wayback

    print_records(fetch_la())
    if args.wayback:
        print_records(fetch_la_wayback(log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def is_capture(rec) -> bool:
    """A Wayback capture, which `parse la` sets beside the file read and never reads rows from."""
    return WAYBACK in rec.url


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.archive import read_log
    from snap_panel.parse.la import SOURCE_ID, ReportFile, compare_closure_editions, parse_closures, parse_sfy, read_pages, report_kind

    pdfs = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".pdf")]
    # The newest LDH fetch, the last line logged as latest_file picks it, passing over the
    # captures, whose lines come after the fetch's own and carry their capture dates.
    own = [r for r in pdfs if not is_capture(r) and (args.vintage is None or r.fetch_date == args.vintage)]
    if not own:
        print("no archived la PDF; run `snap-panel fetch la`", file=sys.stderr)
        return 1
    by_sfy: dict[int, dict] = {}
    closures_path: dict[int, str] = {}
    # A capture logged under the same date as an LDH fetch would otherwise join its vintage.
    for rec in files_in_vintage(SOURCE_ID, own[-1].fetch_date, ".pdf", allow_fewer=args.allow_fewer, keep=lambda r: not is_capture(r)).values():
        sfy, kind = report_kind(Path(rec.path).name)
        by_sfy.setdefault(sfy, {})[kind] = ReportFile(read_pages((REPO_ROOT / rec.path).read_bytes()), stored_date(rec), rec.sha256)
        if kind == "closures":
            closures_path[sfy] = rec.path
    rows = []
    for sfy, files in sorted(by_sfy.items()):
        rows += parse_sfy(files, sfy=sfy)
    for rec in {r.path: r for r in pdfs if is_capture(r)}.values():
        sfy, kind = report_kind(re.sub(r"^\d{14}_", "", Path(rec.path).name))
        if kind != "closures" or sfy not in by_sfy:
            continue
        current = parse_closures(by_sfy[sfy]["closures"].pages)
        diffs = compare_closure_editions(parse_closures(read_pages((REPO_ROOT / rec.path).read_bytes())), current,
                                         earlier_name=f"the capture {rec.path}", current_name=closures_path[sfy])
        if diffs:
            said = "; ".join(
                (f"effective {d.month} has the same State Total, {d.current:,}, there and here, with different reasons"
                 if d.earlier == d.current else f"effective {d.month} is {d.earlier:,} there and {d.current:,} here")
                + ", and its page there is " + (f"dated {d.same_page_as} here" if d.same_page_as else "in no month here")
                for d in diffs)
            print(f"la: LDH's file captured {rec.fetch_date} ({rec.path}) prints these months differently from "
                  f"{closures_path[sfy]}: {said}", file=sys.stderr)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub) -> None:
    f = fetch_sub.add_parser("la", help="Louisiana LDH SNAP program statistics PDFs")
    f.add_argument("--wayback", action="store_true",
                   help="also archive the Wayback Machine's capture of the SFY 2026 closures report from before LDH's file of July 2026")
    f.set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("la", help="Louisiana LDH SNAP program statistics PDFs")).set_defaults(func=parse)
