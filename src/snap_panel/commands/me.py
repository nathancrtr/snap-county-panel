"""Maine: OFI's enrollment workbook from June 2024 and its monthly geographic distribution reports before that, imported from a browser download."""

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
        print("nothing in data/import/me/; save the Data & Reports page and the enrollment workbook it links there from a browser", file=sys.stderr)
        return 1
    print_records(records)
    print(missing_message(RAW_DIR))
    return 0


def against_reports(rows, reports) -> list[str]:
    """The workbook beside the reports for the months both hold: a line for each measure, the state's ratio and the counties'."""
    from statistics import median

    old = {(r.source_unit_id, r.month, r.measure): r.value for r in reports}
    lines = []
    for measure in ("persons", "households", "benefits_usd"):
        both = [(r.source_unit_id, r.month, r.value / old[k]) for r in rows if r.measure == measure and old.get(k := (r.source_unit_id, r.month, r.measure))]
        state = [x for u, _, x in both if u == "me:state"]
        county = [x for u, _, x in both if u not in ("me:state", "me:unknown")]
        if state and county:
            lines.append(f"  {measure}: workbook/report, state {min(state):.4f} to {max(state):.4f}; "
                         f"{len(county)} county-months {min(county):.4f} to {max(county):.4f}, median {median(county):.4f}")
    return lines


def parse(args: argparse.Namespace) -> int:
    from snap_panel.fetch.me import missing_months, reports_by_month, workbook_records
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.me import SOURCE_ID, _next_month, parse_pdf
    from snap_panel.parse.me_workbook import FIRST_MONTH, parse_workbook
    from snap_panel.parse.ut import revisions, withdrawn
    from snap_panel.paths import RAW_DIR, REPO_ROOT

    recs, copies = reports_by_month(RAW_DIR), workbook_records(RAW_DIR)
    if not recs or not copies:
        print(f"no archived me {'report' if not recs else 'workbook'}; run `snap-panel import me`", file=sys.stderr)
        return 1
    if _next_month(max(recs)) < FIRST_MONTH:
        raise ParseError(f"me: the reports end at {max(recs)}, and the workbook begins at {FIRST_MONTH}")
    replaced = missing_months(RAW_DIR)[2]
    if replaced:
        print("me: the newest index page links another file for " + ", ".join(f"{m} ({name})" for m, name in replaced.items())
              + "; the archived copy is read until it is imported", file=sys.stderr)
    reports = []
    for month, rec in recs.items():
        try:
            reports += parse_pdf((REPO_ROOT / rec.path).read_bytes(), expected_month=month, vintage=stored_date(rec), raw_sha256=rec.sha256)
        except ParseError as e:
            raise ParseError(f"{rec.path}: {e}") from e
    books = []
    for rec in copies:
        try:
            books.append(parse_workbook((REPO_ROOT / rec.path).read_bytes(), vintage=stored_date(rec), raw_sha256=rec.sha256))
        except ParseError as e:
            raise ParseError(f"{rec.path}: {e}") from e
    newest = books[-1]
    # OFI replaces the workbook whole, so a copy that lost a month would take it out of the panel unsaid.
    for rec, book in zip(copies, books[:-1]):
        if gone := withdrawn(book, newest):
            raise ParseError(f"me: {copies[-1].path} lacks {', '.join(sorted({m for _, m, _ in gone}))}, which {rec.path} holds")
    if len(books) > 1:
        revised = revisions(books[-2], newest)
        months = sorted({m for _, m, *_ in revised})
        print(f"me: {len(revised)} cells differ from the workbook archived {stored_date(copies[-2])}" + (f", in {', '.join(months)}" if months else ""), file=sys.stderr)
    if beside := against_reports(newest, reports):
        both = sorted({r.month for r in newest} & set(recs))
        print(f"me: the workbook beside the reports, {both[0]} to {both[-1]}", *beside, sep="\n", file=sys.stderr)
    return report(SOURCE_ID, [r for r in reports if r.month < FIRST_MONTH] + newest)


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    parse_sub.add_parser("me", help="Maine: the newest enrollment workbook from June 2024, and the archived monthly reports before it").set_defaults(func=parse)
    if import_sub is not None:
        import_sub.add_parser("me", help="Maine: the Data & Reports page and the enrollment workbook it links (or a monthly report) saved into data/import/me/").set_defaults(func=import_)
