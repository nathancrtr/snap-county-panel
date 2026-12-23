"""`snap-panel site`: the public page's data. `geo [--state st ...]` writes one
TopoJSON of the state's units and its sidecar per panel state under
data/site/geo/, from the panel, the interim tables' unit names, the crosswalk
members and the archived Census boundary file (`fetch census-cb`).
`site/geo.py` holds the rules.

`data [--state st ...]` writes the JSON the page reads under data/site/:
national.json, dictionary.json, states/<st>.json, units/<st>/<unit>.json,
finder/, known-issues.json, notes.json and manifest.json (the last four on a full build only), from the panel, its reconciliation tables, the interim tables'
unit names, the Census population, the crosswalk members,
docs/site/state-notes.yaml, docs/site/known-issues.yaml, the fetch log and the interim mechanism table
`nc_mechanism`, for North Carolina's timeliness panel. `site/data.py` and
`site/mechanism.py` hold the rules."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import polars as pl

from snap_panel.paths import INTERIM_DIR, PANEL_DIR, RAW_DIR, REPO_ROOT

SITE_DIR = REPO_ROOT / "data" / "site"
TEMPLATE_PATH = REPO_ROOT / "site" / "index.html"  # the page, whose front page `site data` writes in
GEO_DIR = SITE_DIR / "geo"
NOTES_PATH = REPO_ROOT / "docs" / "site" / "state-notes.yaml"
FINDER_PATH = REPO_ROOT / "docs" / "site" / "finder.yaml"
SOURCE_EXAMPLE_PATH = FINDER_PATH.with_name("source-example.json")
KNOWN_ISSUES_PATH = REPO_ROOT / "docs" / "site" / "known-issues.yaml"


def cmd_geo(args: argparse.Namespace) -> int:
    from snap_panel.cli import state_sources
    from snap_panel.commands._util import latest_file
    from snap_panel.crosswalk.members import unit_members
    from snap_panel.fetch.census import CB_COUNTY_SOURCE_ID
    from snap_panel.site.geo import GeoError, build_state_geo, load_counties, panel_units
    from snap_panel.site.us_map import write_us_map

    panel_path = PANEL_DIR / "panel.parquet"
    if not panel_path.exists():
        print(f"no {panel_path.relative_to(REPO_ROOT)}; run `snap-panel build`", file=sys.stderr)
        return 1
    rec = latest_file(CB_COUNTY_SOURCE_ID, None, suffix=".zip")
    if rec is None:
        print("no archived county boundary file; run `snap-panel fetch census-cb`", file=sys.stderr)
        return 1
    panel = pl.read_parquet(panel_path, columns=["source_id", "source_unit_id", "county_fips", "measure"])
    fips_of = state_sources()
    present = sorted(set(panel["source_id"].unique()) & fips_of.keys())
    states = args.state or present
    missing = sorted(set(states) - set(present))
    if missing:
        print(f"not in the panel: {missing}", file=sys.stderr)
        return 1

    counties = load_counties((REPO_ROOT / rec.path).read_bytes())
    members = unit_members()
    boundary = {"source_id": rec.source_id, "path": rec.path, "sha256": rec.sha256}
    covers: dict[str, dict[str, tuple[str, ...]]] = {}  # state FIPS -> place -> its counties, for the home page's map
    for st in states:
        interim_path = INTERIM_DIR / f"{st}.parquet"
        interim = pl.read_parquet(interim_path) if interim_path.exists() else None
        try:
            units = panel_units(panel, st, interim)
            covers[fips_of[st]] = {u.unit_id: (u.county_fips,) if u.county_fips else members[u.unit_id]
                                   for u in units if u.county_fips or u.unit_id in members}
            geo = build_state_geo(st, fips_of[st], counties_geom=counties, units=units,
                                  members=members, out_dir=GEO_DIR, boundary=boundary)
        except GeoError as e:
            print(f"[{st}] {e}", file=sys.stderr)
            return 1
        shared = f" {geo.shared_counties}" if geo.shared_counties else ""
        combined = sum(1 for f in geo.features if f["properties"]["combined"])
        print(f"[{st}] {len(geo.features)} features, {geo.dissolved} dissolved, {combined} combined, {len(geo.shared_counties)} shared counties{shared}, "
              f"{len(geo.off_map)} off the map, {len(geo.uncovered_counties)} counties uncovered -> {(GEO_DIR / f'{st}.topojson').relative_to(REPO_ROOT)}")
    if args.state:
        print("the home page's map covers every state, so --state leaves it as it was")
        return 0
    try:
        drawn, places = write_us_map(GEO_DIR, counties, covers, boundary)
    except GeoError as e:
        print(f"the home page's map: {e}", file=sys.stderr)
        return 1
    print(f"the home page's map: {drawn // 1000} kB, and {places // 1000} kB of outlines for its marks -> {(GEO_DIR / 'us.json').relative_to(REPO_ROOT)}")
    return 0


def load_inputs(panel_dir: Path = PANEL_DIR, interim_dir: Path = INTERIM_DIR):
    """Read everything `site/data.py` needs. panel_dir holds panel.parquet and the
    reconciliation tables; a test points it at a copy."""
    import yaml

    from snap_panel.clock import waiver_ends
    from snap_panel.periods import HEADLINE_END
    from snap_panel.cli import state_sources
    from snap_panel.crosswalk.cities import load_cities
    from snap_panel.crosswalk.counties import load_counties
    from snap_panel.panel import BASELINE_MONTH
    from snap_panel.crosswalk.members import unit_members
    from snap_panel.fetch.archive import read_log
    from snap_panel.site.data import Inputs, SiteDataError, built_from_block, no_page
    from snap_panel.site.geo import feature_properties, panel_units

    fna_county = interim_dir / "fns_county_biannual.parquet"
    if not fna_county.exists():
        raise SiteDataError(f"{fna_county} is missing; run `snap-panel parse fns-county` first (docs/BUILD.md)")
    panel_path = panel_dir / "panel.parquet"
    panel = pl.read_parquet(panel_path)
    fips_of = state_sources()
    present = sorted(set(panel["source_id"].unique()) & fips_of.keys())
    # A source the page leaves out by name (Georgia, which has no persons) stays in the panel
    # and the downloads; nothing below is built for it.
    skipped = no_page(panel, present)
    present = [st for st in present if st not in skipped]
    names: dict[str, str | None] = {}
    for st in present:
        interim_path = interim_dir / f"{st}.parquet"
        interim = pl.read_parquet(interim_path, columns=["source_unit_id", "source_unit_name", "month"]) if interim_path.exists() else None
        names.update({u.unit_id: u.name for u in panel_units(panel, st, interim)})
    archive_paths: dict[str, list[str]] = {}
    fetches: dict[str, list[dict]] = {}
    for rec in read_log(RAW_DIR / "fetch_log.jsonl"):
        if rec.path and rec.path not in archive_paths.setdefault(rec.sha256, []):
            archive_paths[rec.sha256].append(rec.path)
        fetches.setdefault(rec.source_id, []).append({"url": rec.url, "fetched_at": rec.fetched_at, "fetch_date": rec.fetch_date,
                                                      "path": rec.path, "stored": bool(rec.stored)})
    notes = yaml.safe_load(NOTES_PATH.read_text())
    finder = yaml.safe_load(FINDER_PATH.read_text(encoding="utf-8"))
    known = yaml.safe_load(KNOWN_ISSUES_PATH.read_text()) or {}
    combined = {}
    for st in present:
        topo = GEO_DIR / f"{st}.topojson"
        if topo.exists():
            combined[st] = [p for p in feature_properties(topo.read_text(), st) if p["combined"]]
    fns_as_of = pl.read_parquet(interim_dir / "fns_state_monthly.parquet", columns=["data_as_of"])["data_as_of"].max()
    county_names = {c.county_fips: c.name for c in load_counties()}
    if "ct" in present:
        # Connecticut's units are its nine planning regions, which the 2020 codes file predates;
        # their names come from the Census file its towns are summed with.
        from snap_panel.crosswalk.ct import region_names

        county_names.update(region_names())
    return Inputs(
        panel=panel,
        reconciliation={st: pl.read_parquet(panel_dir / f"reconciliation_{st}.parquet") for st in present},
        state_fips={st: fips_of[st] for st in present},
        unit_names=names,
        popest=pl.read_parquet(interim_dir / "census_popest_county.parquet"),
        members=unit_members(),
        county_names=county_names,
        combined=combined,
        notes=notes,
        archive_paths=archive_paths,
        # North Carolina's timeliness table (site/mechanism.py), where `parse nc` wrote it.
        mechanism_tables={name: pl.read_parquet(interim_dir / f"{name}.parquet")
                          for name in ("nc_mechanism",) if (interim_dir / f"{name}.parquet").exists()},
        waiver_ends=waiver_ends(pl.read_parquet(interim_dir / "abawd_waivers.parquet"), BASELINE_MONTH, HEADLINE_END),
        known_issues=known.get("general"),
        notes_general=known.get("notes"),
        fetches={st: fetches.get(st, []) for st in [*present, "fns_state_monthly"]},
        built_from=built_from_block(panel, hashlib.sha256(panel_path.read_bytes()).hexdigest(), fns_as_of, notes),
        no_page=skipped,
        cities=load_cities(finder["min_population"]),
        finder=finder,
        fna_county=pl.read_parquet(fna_county),
        source_example=json.loads(SOURCE_EXAMPLE_PATH.read_text(encoding="utf-8")),
        outlines=json.loads((GEO_DIR / "us-places.json").read_text(encoding="utf-8")) if (GEO_DIR / "us-places.json").exists() else {},
    )


def _git(path: Path, *args: str) -> str | None:
    """`git -C path args`, stripped, or None where git fails or path is not the top of its own
    work tree (a scratch root inside some other checkout reads as no repository)."""
    try:
        run = lambda *a: subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True, check=True).stdout.strip()
        if Path(run("rev-parse", "--show-toplevel")).resolve() != path.resolve():
            return None
        return run(*args)
    except (OSError, subprocess.CalledProcessError):
        return None


def link_facts(repo_root: Path, raw_dir: Path) -> dict:
    """What `links_block` needs from git about the archive: its commit (the one checked out at
    data/raw, which is what the build read, not the one HEAD pins, which the deploy compares
    it with), its address from .gitmodules, and the commit's files less those changed, staged
    or deleted in its working tree. None for each where data/raw is not a git checkout of its
    own (a plain directory inside this one reads as none). And about this repository, its HEAD
    commit and the tracked files changed, staged or deleted against it, the archive submodule
    left out since its commit is the archive's own fact; None for both where repo_root is not
    a git checkout with a commit."""
    code_commit = _git(repo_root, "rev-parse", "HEAD")
    code_changed = None
    if code_commit:
        diff = _git(repo_root, "diff", "-z", "--name-only", "--ignore-submodules=all", code_commit)
        code_changed = None if diff is None else sorted(f for f in diff.split("\0") if f)
    archive_commit = _git(raw_dir, "rev-parse", "HEAD")
    files = None
    if archive_commit:
        tree = _git(raw_dir, "ls-tree", "-r", "-z", "--name-only", archive_commit)
        changed = _git(raw_dir, "diff", "-z", "--name-only", archive_commit)
        if tree is not None and changed is not None:
            files = {f for f in tree.split("\0") if f} - {f for f in changed.split("\0") if f}
    rel = raw_dir.resolve().relative_to(repo_root.resolve()).as_posix() if raw_dir.resolve().is_relative_to(repo_root.resolve()) else None
    url = _git(repo_root, "config", "-f", ".gitmodules", "--get", f"submodule.{rel}.url") if rel else None
    return {"archive_commit": archive_commit, "archive_repository": url, "archive_files": files,
            "code_commit": code_commit, "code_changed": code_changed}


def publish_downloads(panel_path: Path, log_path: Path, csv_zip: bytes, site_dir: Path) -> dict[str, dict[str, int | str]]:
    """Copy the panel and the fetch log beside the page's JSON, and write the panel as CSV
    there (`csv_zip`, site/csv_zip.py), so a deploy of `site/` and `data/site/` alone serves
    every download the page offers (decided 2026-10-29). Returns {name: {"bytes", "sha256"}}
    for the manifest; the panel's hash is the one in every file's `built_from` block, since
    both are read from the same file."""
    from snap_panel.site.csv_zip import CSV_ZIP

    out = {}
    for name, data in ((panel_path.name, panel_path.read_bytes()), (CSV_ZIP, csv_zip), (log_path.name, log_path.read_bytes())):
        (site_dir / name).write_bytes(data)
        out[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return out


def cmd_data(args: argparse.Namespace) -> int:
    import yaml

    from snap_panel.site.data import (
        NAME_OF, SiteDataError, build_site, check_geo, citation_block, dumps, github_repository, license_block, linked_archive_paths,
        links_block, missing_archive_paths, no_page_sources,
    )
    from snap_panel.site.csv_zip import panel_csv_zip
    from snap_panel.site.fna_county import FnaCounties, out_of_date
    from snap_panel.site.words import ARCHIVE_NOTE
    from snap_panel.site.front import FrontPageError, robots_txt, site_pages, sitemap_dates, sitemap_paths, sitemap_xml
    from snap_panel.site.geo import feature_properties

    if not (PANEL_DIR / "panel.parquet").exists():
        print(f"no {(PANEL_DIR / 'panel.parquet').relative_to(REPO_ROOT)}; run `snap-panel build`", file=sys.stderr)
        return 1
    try:
        inp = load_inputs()
    except SiteDataError as e:
        print(e, file=sys.stderr)
        return 1
    cff = yaml.safe_load((REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    present = sorted(inp.state_fips)
    states = sorted(args.state or present)
    # Said on every run, since the build ends with exit 0 and a panel state the page does not have.
    for st, why in sorted(inp.no_page.items()):
        print(f"[{st}] skipped: {why}; its rows are in panel.parquet and it has no page")
    if set(states) & set(inp.no_page):
        print(f"no page is built for: {sorted(set(states) & set(inp.no_page))}", file=sys.stderr)
        return 1
    missing = sorted(set(states) - set(present))
    if missing:
        print(f"not in the panel: {missing}", file=sys.stderr)
        return 1
    if args.state:
        # The manifest, the footer's hash and the copied panel.parquet are the full build's; a
        # state rebuilt from a changed panel would print one hash in its charts and another in the
        # footer, with a download that is not the build. Checked before the build, so a refused
        # run does no work.
        manifest_path = SITE_DIR / "manifest.json"
        if manifest_path.exists():
            built = json.loads(manifest_path.read_text(encoding="utf-8")).get("built_from", {}).get("panel_sha256")
            if built and built != inp.built_from["panel_sha256"]:
                print(f"the panel ({inp.built_from['panel_sha256'][:12]}) is not the one manifest.json was built from "
                      f"({built[:12]}); run a full `site data`", file=sys.stderr)
                return 1
    try:
        files = build_site(inp, states)
        skipped = no_page_sources(inp)
        # Where the page's links to archived files and to docs/methods.md go when it is not
        # served beside a local copy (decided 2026-12-04). Built before anything is written, so
        # a refused sentence leaves the last build in place.
        if not args.state:
            # The pages composed once before anything is written, so a template missing a marker
            # or its title, or a CITATION.cff with no url, leaves the last build in place.
            template = TEMPLATE_PATH.read_text(encoding="utf-8")
            site_pages(template, files, {}, cff)
            facts = link_facts(REPO_ROOT, RAW_DIR)
            links, unheld = links_block(code_repository=cff.get("repository-code"), linked=linked_archive_paths(files),
                                        archive_note=ARCHIVE_NOTE, **facts)
            csv_zip = panel_csv_zip(inp.panel, inp.unit_names, inp.county_names, NAME_OF, panel_sha256=inp.built_from["panel_sha256"],
                                    license_text=license_block(cff)["text"], cite=citation_block(cff, inp.built_from)["text"])
        for st in states:
            topo, sidecar = GEO_DIR / f"{st}.topojson", GEO_DIR / f"{st}.json"
            check_geo(st, files[f"states/{st}.json"],
                      feature_properties(topo.read_text(), st) if topo.exists() else None,
                      json.loads(sidecar.read_text()) if sidecar.exists() else None)
    except (SiteDataError, FrontPageError) as e:
        print(e, file=sys.stderr)
        return 1

    # What a person found by comparing FNA's county file is about one of its months; a later one needs another look.
    fna_county = FnaCounties(inp.fna_county) if inp.fna_county is not None else None
    for line in filter(None, (out_of_date(st, inp.notes[st], fna_county) for st in states if fna_county)):
        print(line)

    # A full build replaces states/ and units/ whole, so the manifest is the directory;
    # --state replaces only its states' files and leaves the manifest, finder/,
    # known-issues.json and notes.json alone.
    if args.state:
        for st in states:
            shutil.rmtree(SITE_DIR / "units" / st, ignore_errors=True)
    else:
        for d in ("states", "units", "finder"):
            shutil.rmtree(SITE_DIR / d, ignore_errors=True)
        (SITE_DIR / "search.json").unlink(missing_ok=True)  # an index earlier builds wrote, which a deploy would copy
    for rel, doc in files.items():
        path = SITE_DIR / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dumps(doc), encoding="utf-8")
    unit_docs = {rel: doc for rel, doc in files.items() if rel.startswith("units/")}
    no_path = missing_archive_paths(unit_docs)
    rows = sum(len(d["months"]) for d in unit_docs.values())
    if not args.state:
        downloads = publish_downloads(PANEL_DIR / "panel.parquet", RAW_DIR / "fetch_log.jsonl", csv_zip, SITE_DIR)
        manifest = {"built_from": inp.built_from, "files": sorted(files), "downloads": downloads,
                    "unit_rows": rows, "unit_rows_without_archive_path": no_path,
                    # The panel states with no page (Georgia): in panel.parquet and in no file above.
                    # scripts/release.sh counts and names them beside the states with a page.
                    "no_page": skipped,
                    "citation": citation_block(cff, inp.built_from), "license": license_block(cff)}
        manifest["links"] = links
        if unheld:
            why = ("data/raw is not a git checkout of its own" if facts["archive_commit"] is None
                   else f"{len(unheld)} archived files the page links are not in the archive commit as committed (first {unheld[0]})")
            print(f"{why}; manifest.json gives no GitHub address for the archive, and the page links "
                  "archived files only where it is served from a checkout", file=sys.stderr)
        if links["code"] is None and github_repository(cff.get("repository-code")):
            commit, changed = facts["code_commit"], facts["code_changed"]
            if not commit or changed is None:
                why = "the checkout's HEAD could not be read"
            elif changed:
                why = f"{len(changed)} tracked files differ from HEAD {commit[:7]}, so the build is of no commit (first {changed[0]})"
            else:  # a hash links_block does not take as a commit, such as a SHA-256 repository's
                why = f"HEAD {commit} is not a 40-character commit hash"
            print(f"{why}; manifest.json gives no GitHub address for the methods, and the page links them only "
                  "where it is served from a checkout", file=sys.stderr)
        (SITE_DIR / "manifest.json").write_text(dumps(manifest), encoding="utf-8")
        # The files the deploy serves at the page's root (scripts/deploy-site.sh): each page with
        # an address of its own as HTML that needs no script, 404.html for every other address,
        # and robots.txt and sitemap.xml beside them.
        html = SITE_DIR / "html"
        shutil.rmtree(html, ignore_errors=True)
        pages = site_pages(template, files, manifest, cff)
        for rel, page in pages.items():
            (html / rel).parent.mkdir(parents=True, exist_ok=True)
            (html / rel).write_text(page, encoding="utf-8")
        (html / "robots.txt").write_text(robots_txt(cff), encoding="utf-8")
        (html / "sitemap.xml").write_text(sitemap_xml(cff, sitemap_dates(files, sitemap_paths(pages))), encoding="utf-8")

    def fmt(v, spec):
        return "-" if v is None else format(v, spec)

    print(f"{'state':5} {'units':>5} {'off map':>7} {'baseline':>8} {'latest':>7} {'state %':>8} {'FNA %':>8} {'ratio':>7}")
    for st in states:
        doc = files[f"states/{st}.json"]
        h = doc["headline"]
        print(f"{st:5} {len(doc['units']):>5} {len(doc['off_map']):>7} {h['baseline_month']:>8} {fmt(h['latest_month'], ''):>7} "
              f"{fmt(h['state_change_pct'], '.1f'):>8} {fmt(h['fns_change_pct'], '.1f'):>8} {fmt(h['ratio_at_latest'], '.4f'):>7}")
    print(f"{len(files)} files, {rows} unit-month rows, {no_path} without an archive path -> {SITE_DIR.relative_to(REPO_ROOT) if SITE_DIR.is_relative_to(REPO_ROOT) else SITE_DIR}/"
          + ("" if not args.state else " (manifest not rewritten for --state)"))
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("site", help="the public page's data -> data/site/").add_subparsers(dest="what", required=True)
    g = p.add_parser("geo", help="one TopoJSON of the units per panel state -> data/site/geo/<st>.topojson and <st>.json")
    g.add_argument("--state", action="append", help="a state source id (two letters); repeat for more; default every panel state")
    g.set_defaults(func=cmd_geo)
    d = p.add_parser("data", help="the JSON the page reads -> data/site/{national,dictionary,known-issues,notes,manifest}.json, finder/, states/<st>.json, units/<st>/<unit>.json, "
                                  "and the downloads beside them, panel.parquet, panel-csv.zip and fetch_log.jsonl (full build only)")
    d.add_argument("--state", action="append", help="a state source id (two letters); repeat for more; default every panel state")
    d.set_defaults(func=cmd_data)
