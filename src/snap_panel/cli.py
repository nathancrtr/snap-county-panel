"""snap-panel command line.

    snap-panel registry           list sources from the inventory CSV
    snap-panel fetch <source>     archive a source's raw files under data/raw/
    snap-panel parse <source>     parse archived raw files into data/interim/
    snap-panel import <source>    archive files downloaded by hand from data/import/<source>/
    snap-panel build              reconcile every parsed state against FNA and write data/panel/
    snap-panel freshness          each source's newest month in the panel beside when its next is due
    snap-panel validate double-read plan|submit|collect|diff|adjudicate
                                  an independent model read of the parsers' PDF pages
                                  (snap_panel/validate/double_read.py)
    snap-panel site geo           one TopoJSON of the units per panel state (snap_panel/site/geo.py)

`snap-panel fetch -h` and `snap-panel parse -h` list the sources. Each source's
commands live in its own module under snap_panel/commands/; add a source there,
not here. `validate double-read` is not a source, so it lives here beside
`build`; nor is `site`, which registers its group from snap_panel/site/commands.py.
A package installed beside this one can add sources through the `snap_panel.sources`
entry point (snap_panel/commands/__init__.py), command groups of its own through
`snap_panel.commands`, and `validate` subcommands through `snap_panel.validate`.
"""

from __future__ import annotations

import argparse
import sys
from importlib.metadata import entry_points

from snap_panel.commands import register_all, register_plugins
from snap_panel.paths import INTERIM_DIR, PANEL_DIR


def cmd_registry(args: argparse.Namespace) -> int:
    from snap_panel.registry import load_registry

    for s in load_registry().values():
        if args.confirmed and not s.monthly_county_confirmed:
            continue
        print(f"{s.source_id:24} {s.status:24} {s.geography:22} {s.latest_seen or '-':10} {s.url or ''}")
    return 0


def state_sources() -> dict[str, str]:
    """source_id -> state FIPS for every state row in the sources registry."""
    from snap_panel.registry import load_registry

    return {s.source_id: s.state_fips for s in load_registry().values() if s.level == "state"}


def cmd_build(args: argparse.Namespace) -> int:
    from snap_panel.panel import build_panel

    present = {k: v for k, v in state_sources().items() if (INTERIM_DIR / f"{k}.parquet").exists()}
    panel, recs = build_panel(present, interim_dir=INTERIM_DIR, panel_dir=PANEL_DIR)
    print(f"panel: {panel.height} rows, sources {sorted(panel['source_id'].unique())} -> {PANEL_DIR / 'panel.parquet'}")
    for sid, rec in recs.items():
        print(f"[{sid}] {rec.summary()}")
    return 0


def cmd_freshness(args: argparse.Namespace) -> int:
    """Exit 3 when a source is overdue and 0 when none is; any other status is a failure."""
    import datetime as dt

    import polars as pl

    from snap_panel import freshness
    from snap_panel.commands import parse_commands
    from snap_panel.paths import RAW_DIR, REPO_ROOT
    from snap_panel.registry import load_registry

    panel_path, log_path = PANEL_DIR / "panel.parquet", RAW_DIR / "fetch_log.jsonl"
    for path, how in ((panel_path, "run `snap-panel build`"), (log_path, "fill data/raw (`git submodule update --init`)")):
        if not path.exists():
            print(f"{path} is missing; {how}", file=sys.stderr)
            return 1
    as_of = dt.date.fromisoformat(args.as_of) if args.as_of else dt.date.today()
    try:
        statuses, archive_only = freshness.check(
            as_of,
            load_registry(),
            pl.read_parquet(panel_path, columns=["source_id", "month", "measure", "value", "flags"]),
            freshness.last_stored(log_path),
            parse_commands(),
        )
    except freshness.FreshnessError as e:
        print(e, file=sys.stderr)
        return 1
    built = freshness.built_from(panel_path, REPO_ROOT / "data" / "site" / "built-from.json")
    render = freshness.render_markdown if args.markdown else freshness.render_text
    print(render(as_of, statuses, archive_only, built), end="")
    return 3 if any(s.overdue for s in statuses) else 0


def cmd_double_read(args: argparse.Namespace) -> int:
    from snap_panel.validate import double_read, double_read_api as api

    if args.verb == "plan":
        return api.plan(args.source, args.all_pages)
    if args.verb == "submit":
        return api.submit(args.source, args.all_pages, args.confirm, retry_failed=args.retry_failed)
    if args.verb == "collect":
        return api.collect()
    if args.verb == "diff":
        try:
            print(double_read.run_diff(), end="")
        except double_read.DoubleReadError as e:
            print(e, file=sys.stderr)
            return 1
        return 0
    if args.step == "submit":
        return api.adjudicate_submit(args.confirm)
    return api.adjudicate_collect()




def add_validate(sub: argparse._SubParsersAction) -> None:
    from snap_panel.commands import fns, fns_county

    validate = sub.add_parser("validate", help="checks on the parsed data beyond FNA reconciliation").add_subparsers(dest="check", required=True)
    dr = validate.add_parser("double-read", help="an independent model read of the county-table pages of the PDFs the parsers used").add_subparsers(dest="verb", required=True)
    plan = dr.add_parser("plan", help="list every page, mark the candidates, write the manifest, print the estimate (free)")
    plan.add_argument("--source", action="append", help="a state source id; repeat for more; default every state source")
    plan.add_argument("--all-pages", action="store_true", help="estimate for every page, not only the candidates")
    submit = dr.add_parser("submit", help="send the candidate pages to the Batch API (bills; needs --confirm)")
    submit.add_argument("--source", action="append", help="a state source id; repeat for more; default every source in the manifest")
    submit.add_argument("--all-pages", action="store_true", help="send every page not yet sent, not only the candidates")
    submit.add_argument("--confirm", action="store_true", help="actually send; without it the estimate is printed and nothing is sent")
    submit.add_argument("--retry-failed", action="store_true", help="also resend the pages whose last request came back errored, expired or canceled")
    dr.add_parser("collect", help="fetch ended batches' raw results and write reads.parquet")
    dr.add_parser("diff", help="compare the reads with data/interim; write diff.parquet and summary.md")
    adj = dr.add_parser("adjudicate", help="Opus rereads each disagreement").add_subparsers(dest="step", required=True)
    adj_submit = adj.add_parser("submit", help="send the disagreements to the Batch API (bills; needs --confirm)")
    adj_submit.add_argument("--confirm", action="store_true", help="actually send; without it the estimate is printed and nothing is sent")
    adj.add_parser("collect", help="fetch the adjudications; write adjudications.parquet and hand_check.md")
    for p in (*dr.choices.values(), *adj.choices.values()):
        p.set_defaults(func=cmd_double_read)
    fc = validate.add_parser("fns-county", help="FNA's county file: its sums by state against FNA's state file, and rows that print one another's figures")
    fc.add_argument("--vintage", help="fetch date YYYY-MM-DD; default latest")
    fc.add_argument("--dollars", action="store_true", help="list the state-months whose benefit dollars differ, too")
    fc.set_defaults(func=fns_county.check)
    fv = validate.add_parser("fns-vintages", help="what FNA changed between two archived copies of its state file")
    fv.add_argument("before", help="fetch date of the earlier file, YYYY-MM-DD")
    fv.add_argument("after", help="fetch date of the later file, YYYY-MM-DD")
    fv.set_defaults(func=fns.vintages)
    # Checks a separate package adds (the study's implementation review) register here.
    _plugins("snap_panel.validate", validate)






def _plugins(group: str, sub: argparse._SubParsersAction) -> None:
    """Call `register(sub)` for each entry point in `group`, by name, so a package installed beside
    this one adds its own commands. This package's pyproject.toml names the study's for now."""
    for ep in sorted(entry_points(group=group), key=lambda e: e.name):
        ep.load()(sub)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="snap-panel")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("registry", help="list sources")
    r.add_argument("--confirmed", action="store_true", help="only states with confirmed monthly county data")
    r.set_defaults(func=cmd_registry)
    fetch = sub.add_parser("fetch", help="archive raw files").add_subparsers(dest="what", required=True)
    parse = sub.add_parser("parse", help="parse archived raw files").add_subparsers(dest="what", required=True)
    import_ = sub.add_parser("import", help="archive files downloaded by hand from data/import/<source>/").add_subparsers(dest="what", required=True)
    register_all(fetch, parse, import_)
    register_plugins(fetch, parse, import_)
    sub.add_parser("build", help="reconcile and write data/panel/").set_defaults(func=cmd_build)
    fr = sub.add_parser("freshness", help="each source's newest month in the panel beside when its next month is due; exits 3 when one is overdue")
    fr.add_argument("--as-of", help="the date to check against (YYYY-MM-DD); default today")
    fr.add_argument("--markdown", action="store_true", help="print the body of the \"Sources overdue\" issue")
    fr.set_defaults(func=cmd_freshness)
    from snap_panel.site.commands import register as register_site

    register_site(sub)
    add_validate(sub)
    # Command groups a separate package adds (the study's analysis and evidence) register here.
    _plugins("snap_panel.commands", sub)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
