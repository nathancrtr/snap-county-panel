"""scripts/refresh-site-data.sh in a clone that has never had a worktree."""

import json
import subprocess
from pathlib import Path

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
