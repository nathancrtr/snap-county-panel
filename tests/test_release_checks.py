"""scripts/release.sh releases only a build whose manifest sends the methods link to GitHub at the
commit being released and the source-file links to the archive commit it pins, as
scripts/deploy-site.sh requires (decided 2026-12-11). Run against a scratch checkout pushed to a
scratch origin; a build that passes the check goes on to the version check, where the scratch
CITATION.cff stops it before anything is uploaded."""

import json
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "release.sh"
ARCHIVE_SHA = "2c55664a385e482066cd279a4043da62a54d5031"


def _checkout(tmp_path: Path) -> tuple[Path, str]:
    """A clean checkout on main, pushed: a data/raw gitlink pinning ARCHIVE_SHA (its directory
    empty, as an uninitialized submodule's is), a CITATION.cff whose version is not today's, and
    an ignored data/site built from its HEAD with every file the release attaches."""
    git = lambda *a, cwd=tmp_path: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a],
                                                  cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()
    git("init", "-q", "--bare", "origin.git")
    repo = tmp_path / "repo"
    repo.mkdir()
    git("init", "-q", "-b", "main", str(repo))
    (repo / ".gitignore").write_text("data/site/\n")
    (repo / "CITATION.cff").write_text('version: "2000.01.01"\ndate-released: "2000-01-01"\n')
    git("add", ".gitignore", "CITATION.cff", cwd=repo)
    git("update-index", "--add", "--cacheinfo", f"160000,{ARCHIVE_SHA},data/raw", cwd=repo)
    git("commit", "-q", "-m", "release", cwd=repo)
    git("remote", "add", "origin", str(tmp_path / "origin.git"), cwd=repo)
    git("push", "-q", "origin", "main", cwd=repo)
    head = git("rev-parse", "HEAD", cwd=repo)
    (repo / "data" / "raw").mkdir(parents=True)
    site = repo / "data" / "site"
    site.mkdir()
    (site / "built-from.json").write_text(json.dumps({"commit": head}))
    for f in ("panel.parquet", "panel-csv.zip", "dictionary.json", "fetch_log.jsonl", "national.json"):
        (site / f).write_text("x\n")
    return repo, head


def _release(tmp_path: Path, repo: Path, links: dict | None):
    (repo / "data" / "site" / "manifest.json").write_text(json.dumps({} if links is None else {"links": links}))
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "TMPDIR": str(tmp_path), "REPO": str(repo)}
    return subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env)


def test_a_release_needs_the_code_repository_at_head_and_the_archive_at_the_commit_head_pins(tmp_path):
    repo, head = _checkout(tmp_path)
    right = {"archive": f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/",
             "code": f"https://github.com/nathancrtr/snap-county-panel/blob/{head}/", "archive_note": None}
    r = _release(tmp_path, repo, right)
    assert r.returncode == 1 and "CITATION.cff version is '2000.01.01'" in r.stderr, r.stderr
    # The methods at a branch, or at another commit (a manifest left from an earlier build), is
    # refused like a missing link, and so is the archive anywhere but the commit HEAD pins.
    for links in (None, {**right, "code": None}, {**right, "archive": None},
                  {**right, "code": "https://github.com/nathancrtr/snap-county-panel/blob/main/"},
                  {**right, "code": right["code"].replace(head, "0" * 40)},
                  {**right, "archive": right["archive"].replace(ARCHIVE_SHA, "0" * 40)},
                  {**right, "archive": right["archive"].replace("-sources/", "-archive/")}):
        r = _release(tmp_path, repo, links)
        assert r.returncode == 1 and "links do not name the code repository at HEAD" in r.stderr, (links, r.stderr)
