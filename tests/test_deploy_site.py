"""scripts/deploy-site.sh uploads only to a Cloudflare account it was told by name."""
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "deploy-site.sh"
ACCOUNT = "0123456789abcdef0123456789abcdef"


def run(tmp_path: Path, *args: str, account: str | None = None, account_file: str | None = None):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    if account_file is not None:
        f = home / ".config" / "snap-county-panel" / "cloudflare-account-id"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(account_file)
    (tmp_path / "not-a-checkout").mkdir(exist_ok=True)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "REPO": str(tmp_path / "not-a-checkout")}
    if account is not None:
        env["CLOUDFLARE_ACCOUNT_ID"] = account
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env)


def test_an_upload_without_a_named_account_stops_first(tmp_path):
    r = run(tmp_path)
    assert r.returncode == 1 and "no Cloudflare account named" in r.stderr, r.stderr


def test_a_malformed_account_id_is_refused(tmp_path):
    r = run(tmp_path, account="my-account")
    assert r.returncode == 1 and "not a 32-character hex account ID" in r.stderr, r.stderr


def test_the_account_comes_from_the_environment_or_the_config_file(tmp_path):
    # Past the account check the script reaches git, which fails on the scratch path; what
    # matters is that it got there.
    for r in (run(tmp_path, account=ACCOUNT), run(tmp_path, account_file=ACCOUNT + "\n")):
        assert "Cloudflare account" not in r.stderr and "account ID" not in r.stderr, r.stderr
        assert "not a git repository" in r.stderr, r.stderr


def test_a_dry_run_needs_no_account(tmp_path):
    r = run(tmp_path, "--dry-run")
    assert "Cloudflare account" not in r.stderr and "not a git repository" in r.stderr, r.stderr
