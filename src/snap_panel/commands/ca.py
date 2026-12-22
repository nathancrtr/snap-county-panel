"""California: the CF 256, CF 296 and CF 18 workbooks and the CalFresh dashboard workbook."""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date, with_vintage
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT

# Archived workbooks the parsers refuse by design (docs/sources/ca.md,
# Flags and refusals): CF 296 FY 2016-17 to 2019-20 keep their data in a
# `FinalData` sheet of another shape; CF 18 FY 2020-21 to 2023-24 each
# contradict themselves (a Release Summary short a month, a comment that is
# not a county, a Report Month column from another year, a blank county the
# summary does not name). Any other refusal is an error.
KNOWN_UNPARSED = (
    "CF296FY16-17.xlsx", "CF296FY17-18.xlsx", "CF296FY18-19.xlsx", "CF296FY19-20.xlsx",
    "CF18FY20-21.xlsx", "CF18FY21-22.xlsx", "CF18FY22-23.xlsx", "CF18FY23-24.xlsx",
)


def _workbook_key(name: str) -> str:
    """A workbook's name without its spacing and case, which CDSS changes."""
    return "".join(name.upper().split())


def known_unparsed(name: str) -> bool:
    """Whether the workbook is one documented as refused, under any spacing or case of its name."""
    return _workbook_key(name) in {_workbook_key(n) for n in KNOWN_UNPARSED}


def latest_workbooks(records) -> dict[str, dict[str, object]]:
    """report -> archived file name -> the newest log record of that workbook.

    A workbook is the same one under a name that differs only in spacing or
    case: CDSS renamed the rolling "CF 296 July 2025 and Ongoing.xlsx" to
    "CF296 July 2025 and Ongoing.xlsx" by 2026-12-03, and both copies hold
    July 2025. The newest record wins and its own name is the key, so only
    one of them is parsed. `records` are in log order, oldest first.
    """
    from snap_panel.fetch.ca import report_of

    newest: dict[str, object] = {}
    for r in records:
        name = Path(r.path).name
        newest[_workbook_key(name)] = r
    latest: dict[str, dict[str, object]] = defaultdict(dict)
    for r in newest.values():
        name = Path(r.path).name
        latest[report_of(name)][name] = r
    return latest


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ca import fetch_ca

    print_records(fetch_ca())
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.ca import is_cf296_rolling
    from snap_panel.parse.ca import SOURCE_ID, parse_cf256, parse_dashboard
    from snap_panel.parse.ca_cf18 import check_spikes, parse_cf18
    from snap_panel.parse.ca_cf18_alignment import check_alignment
    from snap_panel.parse.ca_cf296 import compare_with_dashboard, parse_cf296
    from snap_panel.parse.common import ParseError, write_mechanism

    log = [r for r in read_log(RAW_DIR / "fetch_log.jsonl") if r.source_id == SOURCE_ID and r.path and r.path.endswith(".xlsx") and (args.vintage is None or r.fetch_date == args.vintage)]
    latest = latest_workbooks(log)
    missing = [k for k in ("cf256", "dashboard", "cf296", "cf18") if not latest[k]]
    if missing:
        print(f"no archived ca {missing} workbooks" + (f" for vintage {args.vintage}" if args.vintage else "") + "; run `snap-panel fetch ca`", file=sys.stderr)
        return 1
    if not any(is_cf296_rolling(n) for n in latest["cf296"]):
        print("no archived CF 296 rolling ('and Ongoing') workbook; run `snap-panel fetch ca`", file=sys.stderr)
        return 1

    def read(rec):
        return (REPO_ROOT / rec.path).read_bytes()

    cf = list(latest["cf256"].values())[-1]
    dash = list(latest["dashboard"].values())[-1]
    rows = parse_cf256(read(cf), vintage=stored_date(cf), raw_sha256=cf.sha256)
    dashboard_counts, mechanism = parse_dashboard(read(dash), vintage=stored_date(dash), raw_sha256=dash.sha256)

    cf296, cf18 = [], []
    refused = []
    for report_name, rows_out in (("cf296", cf296), ("cf18", cf18)):
        for name, rec in sorted(latest[report_name].items()):
            try:
                if report_name == "cf296":
                    rows_out += parse_cf296(read(rec), vintage=stored_date(rec), raw_sha256=rec.sha256)
                else:
                    counts, mech = parse_cf18(read(rec), vintage=stored_date(rec), raw_sha256=rec.sha256)
                    rows_out += counts
                    mechanism += mech
            except ParseError as e:
                if not known_unparsed(name):
                    raise
                refused.append(f"{name}: {e}")
    for line in refused:
        print(f"refused, as documented: {line}")
    unexpected_ok = [n for n in latest["cf296"] | latest["cf18"] if known_unparsed(n) and not any(line.startswith(n) for line in refused)]
    if unexpected_ok:
        print(f"documented as unparsed but parsed now; update KNOWN_UNPARSED and the docs: {unexpected_ok}", file=sys.stderr)
        return 1
    check_spikes(cf18)  # across every CF 18 file read, so a new fiscal year's first months have a median to meet
    windows = check_alignment(cf18, cf296)
    print(f"CF 18 alignment: {windows} runs of a county's rows compared with CF 296, each on the month recorded for it")

    print_repeats({"CF 256": rows, "CF 296": cf296, "CF 18": cf18})

    compared, bad = compare_with_dashboard(cf296, dashboard_counts)
    print(f"dashboard check: {compared} unit-month counts compared with CF 296, {len(bad)} differ" + ("" if not bad else ":\n  " + "\n  ".join(bad[:10])))
    status = report(SOURCE_ID, rows + cf296 + cf18)
    out = write_mechanism(SOURCE_ID, mechanism)
    print(f"{len(mechanism)} mechanism rows, measures {sorted({m.measure for m in mechanism})} -> {out}")
    return status


def print_repeats(by_report, known=None) -> None:
    """The county months whose counts all repeat an earlier month's of the same county (parse/ca_repeats.py).
    The number known goes to stdout; a new one, or a known one no longer printed, to stderr, as
    `parse fns` does. None stops the parse, because the values stand as printed."""
    from snap_panel.parse.ca_repeats import KNOWN_REPEATS, repeated_rows

    known = KNOWN_REPEATS if known is None else known
    found = {r for report_name, rows in by_report.items() for r in repeated_rows(report_name, rows)}
    print(f"repeated rows: {len(found)} county months print an earlier month's counts, {len(found & known)} of them known (KNOWN_REPEATS; kept as printed)")
    for r in sorted(found - known):
        print(f"ca: NEW repeated row, not in KNOWN_REPEATS: {r.report} {r.name} {r.month} repeats {r.repeats}", file=sys.stderr)
    for r in sorted(known - found):
        print(f"ca: NO LONGER REPEATED: KNOWN_REPEATS names {r.report} {r.name} {r.month} as repeating {r.repeats}", file=sys.stderr)
    if found ^ known:
        print("ca: the values stand as printed; read the row, then name a copy as a source defect or update KNOWN_REPEATS, "
              "and docs/sources/ca.md to match", file=sys.stderr)


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("ca", help="California CF 256, CF 296, CF 18 and CalFresh dashboard workbooks").set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("ca", help="California CF 256, CF 296, CF 18 and CalFresh dashboard workbooks")).set_defaults(func=parse)
