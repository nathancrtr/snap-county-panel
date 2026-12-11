"""docs/BUILD.md must build what the code builds: its state loop names every state
source with a `parse` command, and its page section runs `parse abawd` before
`site data`, which refuses without the waiver table. A loop missing a state
builds a smaller panel with exit 0, and a page section missing abawd ends in a
FileNotFoundError, so the document is checked, not trusted."""

import argparse
import re

import pytest

from snap_panel.commands import register_all
from snap_panel.paths import REPO_ROOT
from snap_panel.registry import load_registry

BUILD = (REPO_ROOT / "docs" / "BUILD.md").read_text(encoding="utf-8")


def parse_commands() -> set[str]:
    sub = argparse.ArgumentParser().add_subparsers()
    fetch, parse, import_ = (sub.add_parser(n).add_subparsers() for n in ("fetch", "parse", "import"))
    register_all(fetch, parse, import_)
    return set(parse.choices)


def test_the_state_loop_names_every_state_source_with_a_parser():
    states = {sid for sid, s in load_registry().items() if s.level == "state"} & parse_commands()
    loops = re.findall(r"^for st in (.+?); do$", BUILD, flags=re.M)
    assert len(loops) == 1, loops
    assert set(loops[0].split()) == states


def test_the_page_section_runs_parse_abawd_before_site_data():
    page = BUILD.split("## Build the panel and view the page", 1)[1].split("\n## ", 1)[0]
    assert "snap-panel parse abawd" in page
    assert page.index("snap-panel parse abawd") < page.index("snap-panel site data")


def test_build_says_only_the_refresh_script_writes_built_from_json():
    # The manual steps write no data/site/built-from.json, and the deploy and release scripts
    # refuse without it, so a clean-clone rebuild by hand cannot deploy until the page says so.
    scripts = {p.name: p.read_text(encoding="utf-8") for p in (REPO_ROOT / "scripts").glob("*.sh")}
    writers = sorted(n for n, t in scripts.items() if re.search(r">\s*\"?data/site/built-from\.json", t))
    readers = sorted(n for n, t in scripts.items() if "built-from.json" in t and n not in writers)
    assert writers == ["refresh-site-data.sh"]
    assert {"deploy-site.sh", "release.sh"} <= set(readers)
    page = BUILD.split("## Build the panel and view the page", 1)[1].split("\n## ", 1)[0]
    said = " ".join(page.split())
    assert "These steps write no `data/site/built-from.json`. Only `scripts/refresh-site-data.sh`" in said
    assert all(f"`scripts/{n}`" in said for n in ("deploy-site.sh", "release.sh"))


def test_agents_does_not_send_a_rebuild_to_fetch_the_boundary_file():
    # `site geo` reads the Census boundary file from the archive, so a rebuild from a clean
    # clone needs only `build` before it.
    from snap_panel.commands._util import latest_file
    from snap_panel.fetch.census import CB_COUNTY_SOURCE_ID

    if not (REPO_ROOT / "data" / "raw" / "fetch_log.jsonl").exists():
        pytest.skip("data/raw not checked out")
    assert latest_file(CB_COUNTY_SOURCE_ID, None, suffix=".zip") is not None
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    (line,) = [ln for ln in agents.splitlines() if ln.startswith("uv run snap-panel site geo")]
    assert "needs build (" in line and "needs build, fetch census-cb" not in line
