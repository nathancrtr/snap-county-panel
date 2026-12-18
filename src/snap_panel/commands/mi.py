"""Michigan: MDHHS Green Book PDFs (Table 24, FAP), imported from a browser download."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from snap_panel.commands._util import print_records, report, stored_date
from snap_panel.paths import REPO_ROOT

_ARCHIVED_NAME = re.compile(r"^(\d{4}-\d{2})_")


def import_(args: argparse.Namespace) -> int:
    from snap_panel.fetch.importer import ImportError_, PartialImport
    from snap_panel.fetch.mi import INDEX_URL, SOURCE_ID, archived_search_url, import_mi, missing_message
    from snap_panel.paths import IMPORT_DIR, RAW_DIR

    try:
        records = import_mi(import_dir=IMPORT_DIR / SOURCE_ID, raw_dir=RAW_DIR, log=lambda m: print(m, file=sys.stderr),
                            same_bytes=args.same_bytes or ())
    except PartialImport as e:
        print(f"import mi: {e}", file=sys.stderr)
        return 1
    except (ImportError_, ValueError, OSError, RuntimeError) as e:
        print(f"import mi: {e}; nothing was archived", file=sys.stderr)
        return 1
    if not records:
        url = archived_search_url(RAW_DIR)
        where = f"the search listing at {url} (saved as JSON)" if url else f"the Green Book page, {INDEX_URL}, and the search listing its search component loads"
        print(f"nothing in data/import/mi/; save {where} and the Green Books it names there from a browser", file=sys.stderr)
        return 1
    print_records(records)
    print(missing_message(RAW_DIR))
    return 0


def green_books(source_id: str, vintage: str | None = None) -> dict[str, object]:
    """month -> the newest archived copy of its Green Book, as of `vintage` (a fetch date) when given.

    Each import archives only what was saved that day, so the series is the whole
    archive, the newest copy of each month, as Arizona's is. The month is the
    `<YYYY-MM>_` the import put on the archived name from the search listing."""
    from snap_panel.fetch.archive import read_log
    from snap_panel.parse.common import ParseError
    from snap_panel.paths import RAW_DIR

    newest: dict[str, object] = {}
    for rec in read_log(RAW_DIR / "fetch_log.jsonl"):
        if rec.source_id != source_id or not rec.path or not rec.path.endswith(".pdf"):
            continue
        if vintage is not None and rec.fetch_date > vintage:
            continue
        m = _ARCHIVED_NAME.match(Path(rec.path).name)
        if not m:
            raise ParseError(f"{rec.path}: an archived Green Book's name starts <YYYY-MM>_")
        if m.group(1) not in newest or rec.fetch_date >= newest[m.group(1)].fetch_date:
            newest[m.group(1)] = rec
    return dict(sorted(newest.items()))


def _months(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.common import ParseError
    from snap_panel.parse.mi import SOURCE_ID, parse_pdf

    recs = green_books(SOURCE_ID, args.vintage)
    if not recs:
        print("no archived mi Green Book; run `snap-panel import mi`", file=sys.stderr)
        return 1
    # The search listing names every month without a gap, and each import is read against it,
    # so a gap here is a month never imported.
    gaps = [m for m in _months(min(recs), max(recs)) if m not in recs]
    if gaps:
        raise ParseError(f"mi: no archived Green Book for {gaps}, between {min(recs)} and {max(recs)}; import it")
    rows = []
    for month, rec in recs.items():
        # name=: a ParseError names the archive path and the page.
        rows += parse_pdf(REPO_ROOT / rec.path, vintage=stored_date(rec), raw_sha256=rec.sha256, expected_month=month, name=rec.path)
    return report(SOURCE_ID, rows)


def register(fetch_sub, parse_sub, import_sub=None) -> None:
    # No --allow-fewer: the parse reads the whole archive, not one fetch, and a month missing from it stops the parse.
    p = parse_sub.add_parser("mi", help="Michigan Green Book PDFs (Table 24, FAP), the newest copy of each month")
    p.add_argument("--vintage", help="read the archive as of this fetch date, YYYY-MM-DD; default all of it")
    p.set_defaults(func=parse)
    if import_sub is not None:
        i = import_sub.add_parser("mi", help="Michigan: the Green Book search listing and the Green Books saved into data/import/mi/")
        i.add_argument("--same-bytes", action="append", metavar="YYYY-MM",
                       help="admit this month's Green Book though its bytes equal the archived copy at an earlier rev: MDHHS gave "
                            "the same file a new ?rev= (repeatable; the log line's note names the earlier address)")
        i.set_defaults(func=import_)
