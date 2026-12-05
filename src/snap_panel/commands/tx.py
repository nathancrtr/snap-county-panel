"""Texas: HHSC SNAP county dashboard CSV, Wayback workbooks, and hand-exported dashboard months."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.fetch.archive import read_log
from snap_panel.paths import RAW_DIR, REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.tx import fetch_tx

    print_records(fetch_tx(wayback=args.wayback, log=lambda m: print(m, file=sys.stderr, flush=True)))
    return 0


def import_(args: argparse.Namespace) -> int:
    from snap_panel.fetch.importer import ImportError_, import_folder
    from snap_panel.fetch.tx import SOURCE_ID, check_import, filename_for_import, url_for_import

    try:
        records = import_folder(SOURCE_ID, url_for=url_for_import, check=check_import, filename_for=filename_for_import, log=lambda m: print(m, file=sys.stderr))
    except (ImportError_, ValueError) as e:
        print(f"import tx: {e}; nothing was archived", file=sys.stderr)
        return 1
    if not records:
        print("nothing in data/import/tx/; export a dashboard month there (Download > Crosstab > CSV, named County_Table...csv)", file=sys.stderr)
        return 1
    print_records(records)
    return 0


def archived_files(source_id: str) -> list:
    """Every distinct archived workbook or County_SNAP CSV, earliest record first."""
    first = {}
    for rec in read_log(RAW_DIR / "fetch_log.jsonl"):
        if rec.source_id != source_id or not rec.path:
            continue
        name = Path(rec.path).name.lower()
        if not (name.endswith((".xls", ".xlsx")) and "county" in name) and not name.startswith(("county_snap", "county_table")):
            continue
        if rec.sha256 not in first or rec.fetch_date < first[rec.sha256].fetch_date:
            first[rec.sha256] = rec
    return sorted(first.values(), key=lambda r: (r.fetch_date, r.path))


def parse(args: argparse.Namespace) -> int:
    """Every archived month, the newest archived file for each (a Wayback capture date, or the fetch date, is the vintage)."""
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.tx import FIRST_MONTH, SOURCE_ID, decode_dashboard_text, is_crosstab, parse_crosstab_csv, parse_dashboard_csv, parse_workbook, workbook_file_month

    recs = archived_files(SOURCE_ID)
    if not recs:
        print("no archived tx file; run `snap-panel fetch tx --wayback`", file=sys.stderr)
        return 1
    by_month: dict[str, tuple[str, list]] = {}
    disagree: dict[str, int] = {}  # months with two archived files whose values differ (a recount, or two shapes of one month)
    values = lambda rows: {(r.source_unit_id, r.measure): r.value for r in rows}  # noqa: E731
    for rec in recs:
        data = (REPO_ROOT / rec.path).read_bytes()
        name = Path(rec.path).name
        try:
            if name.lower().endswith(".csv"):
                text = decode_dashboard_text(data)
                read_csv = parse_crosstab_csv if is_crosstab(text) else parse_dashboard_csv
                rows = read_csv(text, vintage=stored_date(rec), raw_sha256=rec.sha256, label=rec.path)
            else:
                # The title's month must be the one the file name gives, so a capture filed under
                # the wrong name stops here rather than landing in the month its title names.
                rows = parse_workbook(data, vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=workbook_file_month(name), label=rec.path)
        except ParseError as e:
            raise ParseError(f"{rec.path}: {e}") from e
        month = rows[0].month
        if month < FIRST_MONTH:
            continue
        if month in by_month:
            a, b = values(by_month[month][1]), values(rows)
            cells = sum(1 for k in a.keys() | b.keys() if a.get(k) != b.get(k))
            if cells:
                disagree[month] = disagree.get(month, 0) + cells
        if month not in by_month or rec.fetch_date >= by_month[month][0]:
            by_month[month] = (rec.fetch_date, rows)
    out = [r for _, (_, rows) in sorted(by_month.items()) for r in rows]
    print(f"{len(recs)} archived files, {len(by_month)} months from {FIRST_MONTH}", file=sys.stderr)
    if disagree:
        print("months whose archived files disagree (cells): " + ", ".join(f"{m} ({n})" for m, n in sorted(disagree.items())) + "; the newest vintage is kept", file=sys.stderr)
    return report(SOURCE_ID, out)


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    f = fetch_sub.add_parser("tx", help="Texas HHSC SNAP county dashboard CSV")
    f.add_argument("--wayback", action="store_true", help="also archive Wayback captures of the monthly workbooks")
    f.set_defaults(func=fetch)
    parse_sub.add_parser("tx", help="every archived Texas workbook and dashboard month").set_defaults(func=parse)
    if import_sub is not None:
        import_sub.add_parser("tx", help="dashboard months exported by hand into data/import/tx/ (County_Table crosstab CSV, or County_SNAP CSV)").set_defaults(func=import_)
