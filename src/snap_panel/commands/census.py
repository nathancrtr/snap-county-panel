"""Census county codes, for the crosswalks; county boundaries, for the site's maps;
Connecticut's towns by planning region, for its crosswalk; cities by county, for the
home page's finder."""

from __future__ import annotations

import argparse


def fetch(args: argparse.Namespace) -> int:
    from snap_panel.fetch.census import fetch_county_codes

    rec = fetch_county_codes()
    print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {'stored' if rec.stored else 'unchanged'}")
    return 0


def fetch_cb(args: argparse.Namespace) -> int:
    from snap_panel.fetch.census import fetch_cb_county

    rec = fetch_cb_county()
    print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {'stored' if rec.stored else 'unchanged'}")
    return 0


def fetch_ct(args: argparse.Namespace) -> int:
    from snap_panel.fetch.census import fetch_ct_cousub

    rec = fetch_ct_cousub()
    print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {'stored' if rec.stored else 'unchanged'}")
    return 0


def fetch_cities(args: argparse.Namespace) -> int:
    from snap_panel.fetch.census import fetch_cities

    for rec in fetch_cities():
        print(f"{rec.status} {rec.source_id:24} {rec.bytes:>10} {rec.sha256[:12]} {'stored' if rec.stored else 'unchanged'}")
    return 0


def register(fetch_sub, parse_sub) -> None:
    fetch_sub.add_parser("census", help="Census county codes").set_defaults(func=fetch)
    fetch_sub.add_parser("census-cb", help="Census cartographic boundary file, counties (the site's maps)").set_defaults(func=fetch_cb)
    fetch_sub.add_parser("census-cities", help="Census cities and towns by county (the home page's finder)").set_defaults(func=fetch_cities)
    fetch_sub.add_parser("census-ct", help="Census file of Connecticut's towns by planning region (Connecticut's crosswalk)").set_defaults(func=fetch_ct)
