"""scripts/git-hooks/post-merge starts the page's refresh, on Linux as on macOS."""

import os
import subprocess
import time
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "scripts" / "git-hooks" / "post-merge"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)


def test_the_hook_runs_a_copy_of_the_refresh_script(tmp_path):
    # A checkout on main with a stand-in refresh script that leaves a marker; the hook must copy
    # it to a temporary file and start it. GNU mktemp refused the old `mktemp -t name`, so on
    # Linux the copy was never made and nothing ran.
    repo, marker = tmp_path / "repo", tmp_path / "ran"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "refresh-site-data.sh").write_text(f'#!/bin/bash\necho "$REPO" > "{marker}"\n')
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "x")
    env = {**os.environ, "TMPDIR": str(tmp_path)}
    r = subprocess.run(["bash", str(HOOK)], cwd=repo, capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "cannot" not in r.stderr, r.stderr
    for _ in range(50):
        if marker.exists():
            break
        time.sleep(0.1)
    assert marker.exists(), r.stderr
    assert marker.read_text().strip() == str(repo.resolve())


def test_the_hook_does_nothing_off_main(tmp_path):
    repo, marker = tmp_path / "repo", tmp_path / "ran"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "refresh-site-data.sh").write_text(f'#!/bin/bash\ntouch "{marker}"\n')
    _git(repo, "init", "-q", "-b", "work")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "x")
    subprocess.run(["bash", str(HOOK)], cwd=repo, capture_output=True, env={**os.environ, "TMPDIR": str(tmp_path)})
    time.sleep(0.5)
    assert not marker.exists()
