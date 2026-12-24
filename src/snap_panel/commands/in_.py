"""Indiana: STATS Indiana's monthly tables and the DFR Monthly Management Report PDFs (named in_
because `in` is a keyword)."""

from __future__ import annotations

import argparse
import gzip
import sys

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.in_ import fetch_in

    log = lambda m: print(m, file=sys.stderr, flush=True)  # noqa: E731
    if args.stats_only:
        from snap_panel.fetch.in_stats import fetch_stats

        print_records(fetch_stats(all_months=args.all_months, log=log))
    else:
        print_records(fetch_in(wayback=args.wayback, all_months=args.all_months, log=log))
    return 0


def expected_unit(path: str) -> str:
    """The cover name an archived file's name implies: "<County> County" or "Statewide".
    The rule is the fetcher's too (parse/in_.py, unit_from_file_name)."""
    from snap_panel.parse.in_ import unit_from_file_name

    return unit_from_file_name(path)


def archived_reports(source_id: str) -> list:
    """The earliest fetch-log record of each distinct PDF archived for the source.

    Every distinct PDF is one report month, so the parser reads the whole
    archive rather than one fetch date. A file's earliest record (the capture
    date, for a Wayback copy) is its vintage."""
    first = {}
    for rec in read_log(RAW_DIR / "fetch_log.jsonl"):
        if rec.source_id != source_id or not rec.path or not rec.path.endswith(".pdf"):
            continue
        if rec.sha256 not in first or rec.fetch_date < first[rec.sha256].fetch_date:
            first[rec.sha256] = rec
    return sorted(first.values(), key=lambda r: (r.fetch_date, r.path))


def archived_pages() -> list[list]:
    """Every archived copy of each month's STATS Indiana page: a list a month, oldest copy first."""
    from snap_panel.fetch.in_stats import archived_copies
    from snap_panel.parse.in_stats import Page

    return [
        [Page(month, gzip.decompress((REPO_ROOT / rec.path).read_bytes()), stored_date(rec), rec.sha256, rec.path) for rec in recs]
        for month, recs in sorted(archived_copies(read_log(RAW_DIR / "fetch_log.jsonl")).items())
    ]


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse import in_stats
    from snap_panel.parse.in_ import SOURCE_ID, check_against_stats, read_report, select_rows

    copies = archived_pages()
    pages = [c[-1] for c in copies]  # the newest is read
    recs = archived_reports(SOURCE_ID)
    if not pages or not recs:
        print(f"no archived in {'PDF' if pages else 'STATS Indiana page'}; run `snap-panel fetch in`", file=sys.stderr)
        return 1
    stats = in_stats.parse(pages)
    if revised := {c[0].month: n for c in copies if (n := in_stats.cells_that_differ(c))}:
        print(f"in: months whose archived STATS Indiana copies differ (the newest is read): "
              + ", ".join(f"{month} ({n} cells)" for month, n in revised.items()), file=sys.stderr)
    reports = [
        read_report((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256, where=rec.path, expected_unit=expected_unit(rec.path))
        for rec in recs
    ]
    compared, settled, ahead = check_against_stats(reports, stats)
    print(f"{len(pages)} STATS Indiana pages, {pages[0].month} to {pages[-1].month}; {len(reports)} distinct FSSA reports print "
          f"{compared} of their figures, " + (f"the same but for {settled} settled by a person" if settled else "all the same") + (f"; {ahead} more are for later months" if ahead else ""), file=sys.stderr)
    applications, disagreements = select_rows(reports)
    print(f"{len(disagreements)} application counts printed differently by two reports", file=sys.stderr)
    for d in disagreements:
        print(f"  {d}", file=sys.stderr)
    return report(SOURCE_ID, stats + applications)


def register(fetch_sub, parse_sub) -> None:
    f = fetch_sub.add_parser("in", help="Indiana: STATS Indiana's county tables for the last 19 months and any not on file, and the DFR Monthly Management Report PDFs")
    f.add_argument("--all-months", action="store_true", help="ask STATS Indiana for every month since January 2023")
    f.add_argument("--stats-only", action="store_true", help="leave the PDFs out")
    f.add_argument("--wayback", action="store_true", help="also archive Wayback captures of the county PDFs")
    f.set_defaults(func=fetch)
    parse_sub.add_parser("in", help="Indiana persons, households and dollars from STATS Indiana, checked against every archived Monthly Management Report, and applications from the reports").set_defaults(func=parse)
