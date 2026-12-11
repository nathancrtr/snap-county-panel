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


def _inputs_of(repo: Path, rev: str) -> str:
    """The script's own `inputs_of`, run on its own, so a test that changes one file and expects
    a rebuild fails when the script stops hashing that file."""
    fn = re.search(r"^inputs_of\(\) \{\n.*?^\}\n", SCRIPT.read_text(encoding="utf-8"), re.M | re.S)
    assert fn, "refresh-site-data.sh's inputs_of moved"
    return subprocess.run(["bash", "-c", f'{fn.group(0)}\ninputs_of "$1"', "inputs_of", rev], env={"PATH": "/usr/bin:/bin", "REPO": str(repo)},
                          capture_output=True, text=True, check=True).stdout.strip()


def _clone_with_a_build(tmp_path: Path) -> Path:
    """A scratch clone whose data/site/built-from.json holds the inputs hash of its HEAD."""
    repo = tmp_path / "repo"
    for d in ("src", "data/raw", "docs", "site"):
        (repo / d).mkdir(parents=True)
        (repo / d / "f").write_text(d)
    (repo / "pyproject.toml").write_text("")
    (repo / "uv.lock").write_text("")
    (repo / "CITATION.cff").write_text('version: "2026.12.01"\n')
    (repo / ".gitmodules").write_text('[submodule "data/raw"]\n\turl = https://github.com/example/archive.git\n')
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "x")
    inputs = _inputs_of(repo, "HEAD")
    assert re.fullmatch(r"[0-9a-f]{40}", inputs), inputs
    (repo / "data" / "site").mkdir()
    (repo / "data" / "site" / "built-from.json").write_text(json.dumps({"commit": "x", "inputs": inputs}))
    return repo


def _refresh(tmp_path: Path, repo: Path):
    # A failed refresh posts a desktop notification through osascript; a stub first on PATH
    # keeps a test's failure off the screen.
    stub = tmp_path / "bin"
    stub.mkdir(exist_ok=True)
    (stub / "osascript").write_text("#!/bin/sh\nexit 0\n")
    (stub / "osascript").chmod(0o755)
    # A rebuild that starts must not run the real uv in the scratch clone: this one fails at once.
    (stub / "uv").write_text("#!/bin/sh\nexit 1\n")
    (stub / "uv").chmod(0o755)
    r = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True,
                       env={"PATH": f"{stub}:/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(tmp_path), "REPO": str(repo), "LOG_DIR": str(tmp_path / "logs")})
    return r, "".join(p.read_text() for p in (tmp_path / "logs").glob("*.log"))


def test_a_fresh_clone_with_a_current_build_has_nothing_to_do(tmp_path):
    # The lock sits beside the build worktree under .claude/worktrees/, which a fresh clone
    # lacks; the script must make that folder rather than fail before it looks at the inputs.
    repo = _clone_with_a_build(tmp_path)
    assert not (repo / ".claude").exists()
    r, log = _refresh(tmp_path, repo)
    assert r.returncode == 0, log + r.stderr
    assert "nothing to do" in log, log


def test_a_change_to_the_page_alone_is_rebuilt(tmp_path):
    # site/ is an input: otherwise built-from.json keeps naming the commit before, and
    # deploy-site.sh refuses to upload the page as changed. The rebuild itself fails in this
    # scratch clone, which has no pipeline and a uv that exits 1; what matters is that it
    # starts, at the new commit.
    repo = _clone_with_a_build(tmp_path)
    (repo / "site" / "f").write_text("changed")
    _git(repo, "commit", "-q", "-am", "page")
    head = _git(repo, "rev-parse", "HEAD").strip()
    r, log = _refresh(tmp_path, repo)
    assert "nothing to do" not in log, log
    assert f"refresh {repo} at {head[:7]}" in log, log


def test_a_release_pr_is_rebuilt(tmp_path):
    # A release PR changes CITATION.cff's version and CHANGELOG.md's heading. The manifest's
    # citation is built from CITATION.cff, and release.sh refuses unless built-from.json names
    # HEAD, so the release PR's merge must start a rebuild. CHANGELOG.md is read by release.sh
    # for its notes and by nothing `site data` writes, so it is not an input.
    repo = _clone_with_a_build(tmp_path)
    (repo / "CITATION.cff").write_text('version: "2026.12.11"\n')
    _git(repo, "commit", "-q", "-am", "release")
    head = _git(repo, "rev-parse", "HEAD").strip()
    r, log = _refresh(tmp_path, repo)
    assert "nothing to do" not in log, log
    assert f"refresh {repo} at {head[:7]}" in log, log


def test_a_move_of_the_archive_repository_is_rebuilt(tmp_path):
    # `site data` reads the archive repository's address from .gitmodules for the page's
    # source-file links. A commit that moves the archive without moving its pin must rebuild,
    # or the manifest keeps the old address.
    repo = _clone_with_a_build(tmp_path)
    (repo / ".gitmodules").write_text('[submodule "data/raw"]\n\turl = https://github.com/example/moved.git\n')
    _git(repo, "commit", "-q", "-am", "archive moved")
    head = _git(repo, "rev-parse", "HEAD").strip()
    r, log = _refresh(tmp_path, repo)
    assert "nothing to do" not in log, log
    assert f"refresh {repo} at {head[:7]}" in log, log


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
