"""docs/BUILD.md must build what the code builds: its state loop names every state
source with a `parse` command, and its page section runs `parse abawd` before
`site data`, which refuses without the waiver table. A loop missing a state
builds a smaller panel with exit 0, and a page section missing abawd ends in a
FileNotFoundError, so the document is checked, not trusted."""

import argparse
import re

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
