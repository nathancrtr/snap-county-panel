"""Illinois: IDHS monthly SNAP Data by Servicing Office pages."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from snap_panel.commands._util import files_in_vintage, latest_file, print_records, report, stored_date, with_vintage
from snap_panel.paths import REPO_ROOT


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.il import fetch_il

    print_records(fetch_il(offices=args.offices))
    return 0


def parse(args: argparse.Namespace) -> int:
    from snap_panel.parse.il import SOURCE_ID, MONTH_FILE, parse_month_pages

    latest = latest_file(SOURCE_ID, args.vintage, suffix=".html")
    if latest is None:
        print("no archived il page; run `snap-panel fetch il`", file=sys.stderr)
        return 1
    pages = []
    # keep: the month pages only, so a vintage fetched with --offices (the locator page per county) is
    # not "fewer" the next week.
    month_pages = files_in_vintage(SOURCE_ID, latest.fetch_date, ".html", allow_fewer=args.allow_fewer,
                                   keep=lambda r: MONTH_FILE.fullmatch(Path(r.path).name) is not None)
    for rec in month_pages.values():
        name = Path(rec.path).name
        m = MONTH_FILE.fullmatch(name)
        if m:
            # fetch.il names month pages <YYYY-MM>_item-<n>.html from the year page's label.
            pages.append(((REPO_ROOT / rec.path).read_bytes(), stored_date(rec), rec.sha256, m.group(1), name))
    if not pages:
        print(f"il fetch of {latest.fetch_date} archived no month pages", file=sys.stderr)
        return 1
    return report(SOURCE_ID, parse_month_pages(pages))


def register(fetch_sub, parse_sub) -> None:
    f = fetch_sub.add_parser("il", help="Illinois IDHS SNAP Data by Servicing Office pages")
    f.add_argument("--offices", action="store_true", help="also archive the IDHS office locator page for every county")
    f.set_defaults(func=fetch)
    with_vintage(parse_sub.add_parser("il", help="Illinois IDHS SNAP Data by Servicing Office pages")).set_defaults(func=parse)
