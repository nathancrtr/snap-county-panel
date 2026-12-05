"""scripts/refresh-site-data.sh in a clone that has never had a worktree."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from snap_panel.commands import register_all
from snap_panel.registry import load_registry
from snap_panel.site.data import NO_PAGE

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "refresh-site-data.sh"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          check=True, capture_output=True, text=True).stdout


def test_a_fresh_clone_with_a_current_build_has_nothing_to_do(tmp_path):
    # The lock sits beside the build worktree under .claude/worktrees/, which a fresh clone
    # lacks; the script must make that folder rather than fail before it looks at the inputs.
    repo = tmp_path / "repo"
    for d in ("src", "data/raw", "docs"):
        (repo / d).mkdir(parents=True)
        (repo / d / "f").write_text(d)
    (repo / "pyproject.toml").write_text("")
    (repo / "uv.lock").write_text("")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "x")
    trees = _git(repo, "rev-parse", "HEAD:src", "HEAD:data/raw", "HEAD:docs", "HEAD:pyproject.toml", "HEAD:uv.lock")
    inputs = subprocess.run(["shasum"], input=trees, capture_output=True, text=True, check=True).stdout[:40]
    (repo / "data" / "site").mkdir()
    (repo / "data" / "site" / "built-from.json").write_text(json.dumps({"commit": "x", "inputs": inputs}))
    assert not (repo / ".claude").exists()
    r = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(tmp_path), "REPO": str(repo), "LOG_DIR": str(tmp_path / "logs")})
    log = "".join(p.read_text() for p in (tmp_path / "logs").glob("*.log"))
    assert r.returncode == 0, log + r.stderr
    assert "nothing to do" in log, log


def test_the_refresh_parses_every_state_with_a_parser():
    # The script parses docs/site/state-notes.yaml's keys and the sources `site data` leaves off
    # the page by name. A state with a parser and neither (Georgia before it was named) would be
    # missing from the published panel with exit 0.
    text = SCRIPT.read_text(encoding="utf-8")
    assert "grep -o '^[a-z][a-z]:' docs/site/state-notes.yaml" in text
    assert "from snap_panel.site.data import NO_PAGE; print(*NO_PAGE" in text
    notes = (SCRIPT.parents[1] / "docs" / "site" / "state-notes.yaml").read_text(encoding="utf-8")
    listed = set(re.findall(r"^([a-z][a-z]):", notes, flags=re.M)) | set(NO_PAGE)
    sub = argparse.ArgumentParser().add_subparsers()
    fetch, parse, import_ = (sub.add_parser(n).add_subparsers() for n in ("fetch", "parse", "import"))
    register_all(fetch, parse, import_)
    with_parser = {sid for sid, s in load_registry().items() if s.level == "state"} & set(parse.choices)
    assert listed == with_parser
    assert not set(NO_PAGE) & set(re.findall(r"^([a-z][a-z]):", notes, flags=re.M))
