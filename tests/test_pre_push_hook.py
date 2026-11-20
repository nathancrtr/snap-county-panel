"""scripts/git-hooks/pre-push: a push to this repository of a replaced history is refused.

Each case builds a small repository, then runs the hook as git does: the remote's name
and URL as arguments, one `<local ref> <local sha> <remote ref> <remote sha>` line per
ref on stdin. The markers and the blob are overridden to commits and a blob of the
test repository, so the checks run on the same code as the defaults.
"""

import os
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "scripts" / "git-hooks" / "pre-push"
CODE = "https://github.com/nathancrtr/snap-county-panel.git"
ZERO = "0" * 40


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=repo, check=True, capture_output=True, text=True,
    )
    return out.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> dict:
    """An old line (old_root -> old_tip, carrying the secret file) and an unrelated new root."""
    r = tmp_path / "r"
    r.mkdir()
    git(r, "init", "-q", "-b", "old")
    (r / "secret.xlsx").write_text("record-level rows\n")
    git(r, "add", "secret.xlsx")
    git(r, "commit", "-q", "-m", "old root")
    old_root = git(r, "rev-parse", "HEAD")
    blob = git(r, "rev-parse", "HEAD:secret.xlsx")
    (r / "notes.md").write_text("later work\n")
    git(r, "add", "notes.md")
    git(r, "commit", "-q", "-m", "old tip")
    old_tip = git(r, "rev-parse", "HEAD")
    git(r, "checkout", "-q", "--orphan", "new")
    git(r, "rm", "-q", "-rf", "--cached", ".")
    (r / "secret.xlsx").unlink()
    git(r, "add", "notes.md")
    git(r, "commit", "-q", "-m", "new root")
    new_tip = git(r, "rev-parse", "HEAD")
    return {"path": r, "old_root": old_root, "old_tip": old_tip, "new_tip": new_tip, "blob": blob}


def run_hook(repo: dict, url: str, sha: str, *, markers: str | None = None, blob: str = ZERO) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["SNAP_PUSH_GUARD_MARKERS"] = repo["old_root"] if markers is None else markers
    env["SNAP_PUSH_GUARD_BLOB"] = blob
    return subprocess.run(
        ["bash", str(HOOK), "origin", url],
        cwd=repo["path"], env=env, text=True, capture_output=True,
        input=f"refs/heads/b {sha} refs/heads/b {ZERO}\n",
    )


def test_refuses_a_branch_descending_from_a_marker(repo):
    result = run_hook(repo, CODE, repo["old_tip"])
    assert result.returncode == 1
    assert "private history" in result.stderr


def test_refuses_over_ssh_and_without_dot_git(repo):
    assert run_hook(repo, "git@github.com:nathancrtr/snap-county-panel.git", repo["old_tip"]).returncode == 1
    assert run_hook(repo, "https://github.com/nathancrtr/snap-county-panel", repo["old_tip"]).returncode == 1


def test_passes_the_new_history(repo):
    result = run_hook(repo, CODE, repo["new_tip"])
    assert result.returncode == 0, result.stderr


def test_other_repositories_are_not_guarded(repo):
    for url in (
        "https://github.com/nathancrtr/some-other-repository.git",
        "git@github.com:nathancrtr/snap-county-panel-archive.git",
    ):
        assert run_hook(repo, url, repo["old_tip"]).returncode == 0, url


def test_refuses_the_purged_blob_without_any_marker(repo):
    result = run_hook(repo, CODE, repo["old_tip"], markers=ZERO, blob=repo["blob"])
    assert result.returncode == 1
    assert "purged" in result.stderr


def test_a_marker_the_clone_lacks_is_skipped(repo):
    assert run_hook(repo, CODE, repo["old_tip"], markers="1" * 40).returncode == 0


def test_a_deletion_is_allowed(repo):
    assert run_hook(repo, CODE, ZERO).returncode == 0

