"""scripts/deploy-site.sh uploads only to a Cloudflare account it was told by name, and only a
build whose manifest sends the page's source-file and methods links to GitHub at HEAD and at the
archive commit HEAD pins."""
import json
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


ARCHIVE_SHA = "2c55664a385e482066cd279a4043da62a54d5031"


def _checkout(tmp_path: Path) -> tuple[Path, str]:
    """A scratch checkout pushed to a scratch origin: site/, a data/raw gitlink pinning
    ARCHIVE_SHA, and data/site built from its HEAD."""
    git = lambda *a, cwd=tmp_path: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a],
                                                  cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()
    git("init", "-q", "--bare", "origin.git")
    repo = tmp_path / "repo"
    (repo / "site").mkdir(parents=True)
    (repo / "site" / "index.html").write_text("<!doctype html>\n")
    git("init", "-q", "-b", "main", str(repo))
    git("add", "site", cwd=repo)
    git("update-index", "--add", "--cacheinfo", f"160000,{ARCHIVE_SHA},data/raw", cwd=repo)
    git("commit", "-q", "-m", "page", cwd=repo)
    git("remote", "add", "origin", str(tmp_path / "origin.git"), cwd=repo)
    git("push", "-q", "origin", "main", cwd=repo)
    head = git("rev-parse", "HEAD", cwd=repo)
    (repo / "data" / "site" / "html").mkdir(parents=True)
    (repo / "data" / "site" / "built-from.json").write_text(json.dumps({"commit": head}))
    (repo / "data" / "site" / "html" / "index.html").write_text("<!doctype html>\n<p>front</p>\n")
    (repo / "data" / "site" / "html" / "robots.txt").write_text("User-agent: *\n")
    (repo / "data" / "site" / "html" / "404.html").write_text("<!doctype html>\n<p>shell</p>\n")
    (repo / "data" / "site" / "html" / "state" / "oh").mkdir(parents=True)
    (repo / "data" / "site" / "html" / "state" / "oh" / "index.html").write_text("<p>ohio</p>\n")
    return repo, head


def _dry_run(tmp_path: Path, repo: Path, links: dict | None):
    (repo / "data" / "site" / "manifest.json").write_text(json.dumps({} if links is None else {"links": links}))
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "TMPDIR": str(tmp_path), "REPO": str(repo)}
    return subprocess.run(["bash", str(SCRIPT), "--dry-run"], capture_output=True, text=True, env=env)


def test_a_deploy_needs_the_code_repository_at_head_and_the_archive_at_the_commit_head_pins(tmp_path):
    repo, head = _checkout(tmp_path)
    right = {"archive": f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/",
             "code": f"https://github.com/nathancrtr/snap-county-panel/blob/{head}/", "archive_note": "x"}
    r = _dry_run(tmp_path, repo, right)
    assert r.returncode == 0 and "built from" in r.stdout, r.stderr
    # The methods link at a branch, or at another commit (a manifest left from an earlier build),
    # is refused like a missing one (decided 2026-12-11).
    for links in (None, {**right, "archive": None}, {**right, "code": None},
                  {**right, "code": "https://github.com/nathancrtr/snap-county-panel/blob/main/"},
                  {**right, "code": right["code"].replace(head, "0" * 40)},
                  {**right, "code": right["code"].replace(head, ARCHIVE_SHA)},
                  {**right, "archive": right["archive"].replace(ARCHIVE_SHA, "0" * 40)},
                  {**right, "archive": right["archive"].replace(ARCHIVE_SHA, head)},
                  # the private repository the public archive was filtered from
                  {**right, "archive": right["archive"].replace("-sources/", "-archive/")}):
        r = _dry_run(tmp_path, repo, links)
        assert r.returncode == 1 and "links do not name" in r.stderr, (links, r.stderr)


def test_the_upload_says_it_is_the_deploy_and_the_checkout_does_not(tmp_path):
    repo, head = _checkout(tmp_path)
    links = {"archive": f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/",
             "code": f"https://github.com/nathancrtr/snap-county-panel/blob/{head}/", "archive_note": "x"}
    r = _dry_run(tmp_path, repo, links)
    assert r.returncode == 0, r.stderr
    pub = _upload(r)
    uploaded = json.loads((pub / "data" / "site" / "manifest.json").read_text())
    assert uploaded["links"] == {**links, "deployed": True}
    # The checkout's own manifest is the build's, byte for byte.
    assert (repo / "data" / "site" / "manifest.json").read_text() == json.dumps({"links": links})


def _upload(r) -> Path:
    return Path(r.stdout.split("deploy-site: ", 1)[1].split(",", 1)[0])


def test_the_page_is_served_at_the_root_and_its_old_address_redirects_there(tmp_path):
    repo, head = _checkout(tmp_path)
    links = {"archive": f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/",
             "code": f"https://github.com/nathancrtr/snap-county-panel/blob/{head}/", "archive_note": "x"}
    r = _dry_run(tmp_path, repo, links)
    assert r.returncode == 0, r.stderr
    pub = _upload(r)
    # The build's front page, not site/'s template, is the root's index.html; robots.txt beside it.
    assert (pub / "index.html").read_text() == "<!doctype html>\n<p>front</p>\n"
    assert (pub / "robots.txt").exists() and (pub / "404.html").exists()
    assert (pub / "state" / "oh" / "index.html").read_text() == "<p>ohio</p>\n"
    assert not (pub / "site").exists() and not (pub / "data" / "site" / "html").exists()
    assert (pub / "data" / "site" / "manifest.json").exists()
    assert (pub / "_redirects").read_text().splitlines() == ["/site / 301", "/site/* /:splat 301"]


def test_a_build_without_the_front_page_or_the_shell_is_refused(tmp_path):
    for f in ("index.html", "404.html"):
        root = tmp_path / f
        root.mkdir()
        repo, head = _checkout(root)
        (repo / "data" / "site" / "html" / f).unlink()
        r = _dry_run(root, repo, {"archive": f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/",
                                  "code": f"https://github.com/nathancrtr/snap-county-panel/blob/{head}/", "archive_note": "x"})
        assert r.returncode == 1 and f"no data/site/html/{f}" in r.stderr, r.stderr
