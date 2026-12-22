"""scripts/hosted_fetch.py against real git repositories in a scratch directory: a bare archive,
clones of it, and a panel that pins it. The stand-in CLI stores its files through the real
archiver, so a change to the log's format shows here. `gh` is a stand-in that records its calls."""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import hosted_fetch as hf  # noqa: E402

FAKE_CLI = r'''
import datetime as dt, os, sys, time
from pathlib import Path
from snap_panel.fetch.archive import archive_bytes
from snap_panel.fetch.wayback import Capture
root = Path(os.environ["SNAP_PANEL_ROOT"]); raw = root / "data" / "raw"
cmd, src = sys.argv[1], sys.argv[2]
def store(url, data, name): archive_bytes(src, url, data, raw_dir=raw, filename=name, status=200, user_agent="test")
if cmd == "fetch":
    if src == "id":
        store("https://id.example/county", b"new month", "County (1).pdf")
        store("https://id.example/page", b"page", "page.html")
    elif src == "ok":
        store("https://ok.example/book", b"the old book", "book.xlsx")  # unchanged from the archive's
    elif src == "tx":
        store("https://tx.example/a", b"kept before the failure", "a.csv")
        print("```\n@someone the layout changed", file=sys.stderr); sys.exit(1)
    elif src == "in":
        # A new Wayback capture, stored as fetch/wayback.py stores one: dated by its capture.
        c = Capture("20251206101112", "https://in.example/MMR.pdf", "X")
        archive_bytes(src, c.url, b"%PDF captured", raw_dir=raw, fetch_date=c.date, filename=c.filename, status=200, user_agent="test")
    elif src == "va":
        d = raw / "va" / dt.datetime.now(dt.timezone.utc).date().isoformat(); d.mkdir(parents=True)
        (d / "half.xlsx").write_bytes(b"hal")
        with (raw / "fetch_log.jsonl").open("a") as f: f.write('{"source_id": "va", "ur')
        time.sleep(30)
elif cmd == "parse" and src == "bb" and (root / "bb-refuses").exists():
    print("ParseError: a moved header", file=sys.stderr); sys.exit(1)
elif cmd == "freshness":
    assert src == "--markdown"
    from snap_panel.freshness import PANEL_NOTE
    print("| Source | Overdue |", PANEL_NOTE); sys.exit(int((root / "freshness-exit").read_text()))
'''

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
d = Path(os.environ["FAKE_GH"]); args = sys.argv[1:]
body = sys.stdin.read() if "--body-file" in args else None
with (d / "calls.jsonl").open("a") as f: f.write(json.dumps({"args": args, "body": body}) + "\n")
if args[:2] == ["pr", "list"]: print((d / "prs.json").read_text())
elif args[0] == "api": print((d / "issues.json").read_text())
'''


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture(autouse=True)
def environment(tmp_path, monkeypatch):
    for k in list(os.environ):
        if k.startswith(("GIT_", "GITHUB_")):
            monkeypatch.delenv(k)
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@invalid")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    bin_, state = tmp_path / "bin", tmp_path / "gh"
    bin_.mkdir(), state.mkdir()
    (bin_ / "gh").write_text(FAKE_GH)
    (bin_ / "gh").chmod(0o755)
    (state / "prs.json").write_text("[]")
    (state / "issues.json").write_text("[[]]")
    monkeypatch.setenv("PATH", f"{bin_}:{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH", str(state))


def calls(tmp_path):
    p = tmp_path / "gh" / "calls.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


@pytest.fixture
def w(tmp_path):
    """The archive's bare repository, and a panel checkout with a clone of it at data/raw."""
    bare, seed, panel = tmp_path / "archive.git", tmp_path / "seed", tmp_path / "panel"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    subprocess.run(["git", "clone", "-q", str(bare), str(seed)], check=True, capture_output=True)
    git(seed, "checkout", "-q", "-b", "main")
    (seed / "ok" / "2026-01-05").mkdir(parents=True)
    (seed / "ok" / "2026-01-05" / "book.xlsx").write_bytes(b"the old book")
    old = {"source_id": "ok", "url": "https://ok.example/book", "fetched_at": "2026-01-05T12:00:00+00:00",
           "fetch_date": "2026-01-05", "path": "data/raw/ok/2026-01-05/book.xlsx",
           "sha256": hashlib.sha256(b"the old book").hexdigest(), "bytes": 12, "status": 200, "content_type": None,
           "etag": None, "last_modified": None, "stored": True, "same_as": None, "user_agent": "test", "note": None}
    (seed / hf.LOG).write_text(json.dumps(old) + "\n")
    (seed / ".gitignore").write_text("/fns_qc/\n")
    git(seed, "add", "-A"), git(seed, "commit", "-qm", "seed"), git(seed, "push", "-q", "origin", "main")
    (panel / "data").mkdir(parents=True)
    subprocess.run(["git", "clone", "-q", str(bare), str(panel / "data" / "raw")], check=True)
    (tmp_path / "cli.py").write_text(FAKE_CLI)
    return tmp_path


def run_and_pack(w, sources, timeout="20"):
    (w / "sources.txt").write_text(sources)
    assert hf.main(["run", "--root", str(w / "panel"), "--out", str(w / "bundle"), "--sources", str(w / "sources.txt"),
                    "--command", f"{sys.executable} {w / 'cli.py'}", "--timeout", timeout]) == 0
    assert hf.main(["pack", "--root", str(w / "panel"), "--out", str(w / "bundle")]) == 0
    return json.loads((w / "bundle" / "run.json").read_text())


def clone(w, name="job"):
    subprocess.run(["git", "clone", "-q", str(w / "archive.git"), str(w / name)], check=True)
    return w / name


def append(w, archive, *extra):
    return hf.main(["append", "--bundle", str(w / "bundle"), "--archive", str(archive),
                    "--registry", str(ROOT / "docs" / "snap_county_data_inventory.csv"), *extra])


def main_of(w):
    return git(w / "archive.git", "rev-parse", "main")


def push_from_elsewhere(w, path="ky/2026-01-06/x.html"):
    other = clone(w, "other")
    (other / path).parent.mkdir(parents=True)
    (other / path).write_bytes(b"x")
    with (other / hf.LOG).open("a") as f:
        f.write('{"source_id": "ky"}\n')
    git(other, "add", "-A"), git(other, "commit", "-qm", "someone else"), git(other, "push", "-q", "origin", "main")


def test_a_failed_source_stops_nothing_and_what_it_stored_is_archived(w, monkeypatch):
    monkeypatch.setenv("GITHUB_OUTPUT", str(w / "output"))
    doc = run_and_pack(w, "tx\nid\nok\n")
    assert [r["exit"] for r in doc["results"]] == [1, 0, 0] and doc["finished"]
    date = doc["started"][:10]
    files = [f"id/{date}/County (1).pdf", f"id/{date}/page.html", f"tx/{date}/a.csv"]
    assert doc["files"] == files and doc["left_out"] == []
    before = main_of(w)
    assert append(w, clone(w), "--push") == 0
    after = main_of(w)
    assert (w / "output").read_text().splitlines() == ["new_files=3", f"commit={after}"]
    assert git(w / "archive.git", "rev-parse", "main~1") == before
    assert git(w / "archive.git", "diff", "--name-status", before, after).splitlines() == [
        "M\tfetch_log.jsonl", *[f"A\t{f}" for f in files]]
    assert git(w / "archive.git", "log", "-1", "--format=%s", "main") == f"Scheduled fetch {date}: 2 id, 1 tx files"
    log = [json.loads(x) for x in git(w / "archive.git", "show", f"main:{hf.LOG}").splitlines()]
    assert [(r["source_id"], r["stored"]) for r in log] == [("ok", True), ("tx", True), ("id", True), ("id", True), ("ok", False)]
    assert git(w / "archive.git", "show", f"main:id/{date}/County (1).pdf") == "new month"


def test_a_run_out_of_time_stops_itself_and_is_packed(w, monkeypatch):
    given = []

    def slow(root, args, command, timeout):
        given.append(timeout)
        time.sleep(0.3)
        return {"source": args[0], "args": args, "exit": 0, "timed_out": False, "seconds": 0.3, "entries": [], "stdout_tail": [], "stderr_tail": []}

    monkeypatch.setattr(hf.sf, "fetch_one", slow)
    (w / "sources.txt").write_text("tx\nid\nok\n")
    assert hf.main(["run", "--root", str(w / "panel"), "--out", str(w / "bundle"), "--sources", str(w / "sources.txt"),
                    "--timeout", "20", "--budget", "0.2"]) == 0
    assert hf.main(["pack", "--root", str(w / "panel"), "--out", str(w / "bundle")]) == 0
    doc = json.loads((w / "bundle" / "run.json").read_text())
    assert len(given) == 1 and given[0] <= 0.2  # a source gets no more than what is left
    assert doc["finished"] is None and doc["packed"]
    assert any("stopped partway: 1 of 3 sources were tried (tx)" in x for x in hf.failures({}, doc, None))


def test_a_wayback_capture_keeps_its_own_date(w):
    assert run_and_pack(w, "in --wayback\nid\n")["files"][-1] == "in/2025-12-06/20251206101112_MMR.pdf"
    assert append(w, clone(w), "--push") == 0
    assert git(w / "archive.git", "show", "main:in/2025-12-06/20251206101112_MMR.pdf") == "%PDF captured"


def test_a_stopped_fetch_leaves_out_what_no_log_line_vouches_for(w):
    """And the torn line it leaves does not stop the sources after it."""
    doc = run_and_pack(w, "va\nid\n", timeout="3")
    assert doc["results"][0]["timed_out"] and doc["results"][1]["exit"] == 0 and len(doc["files"]) == 2
    with tarfile.open(w / "bundle" / "left-out.tar") as tar:
        assert [(m.name.split("/")[-1], tar.extractfile(m).read()) for m in tar] == [("half.xlsx", b"hal")]
    assert [x.split(":")[0] for x in doc["left_out"]] == ["unreadable log line", "file with no log line"]
    assert append(w, clone(w), "--push") == 0
    assert "half.xlsx" not in git(w / "archive.git", "ls-tree", "-r", "--name-only", "main")
    assert [json.loads(x)["source_id"] for x in git(w / "archive.git", "show", f"main:{hf.LOG}").splitlines()] == ["ok", "id", "id"]


def test_a_run_that_stored_nothing_commits_nothing(w):
    doc = run_and_pack(w, "ok\n")
    before = main_of(w)
    assert doc["files"] == [] and append(w, clone(w), "--push") == 0
    assert main_of(w) == before


def test_without_push_the_commit_stays_in_the_copy(w):
    run_and_pack(w, "id\n")
    before, job = main_of(w), clone(w)
    assert append(w, job) == 0
    assert main_of(w) == before and git(job, "rev-parse", "HEAD~1") == before


def test_a_push_goes_on_top_of_what_landed_since_the_fetch(w):
    run_and_pack(w, "id\n")
    job = clone(w)
    push_from_elsewhere(w)
    theirs = main_of(w)
    assert append(w, job, "--push") == 0
    assert git(w / "archive.git", "rev-parse", "main~1") == theirs


def test_a_push_that_loses_a_race_is_made_again(w):
    """The other push lands between this job's fetch of main and its push."""
    run_and_pack(w, "id\n")
    job = clone(w)
    hook = job / ".git" / "hooks" / "pre-push"
    hook.parent.mkdir(exist_ok=True)
    other = clone(w, "racer")
    git(other, "commit", "-q", "--allow-empty", "-m", "racer")
    hook.write_text(f"#!/bin/sh\nunset GIT_DIR\n[ -e {w}/raced ] || {{ touch {w}/raced; git -C {other} push -q origin main; }}\n")
    hook.chmod(0o755)
    assert append(w, job, "--push") == 0
    assert (w / "raced").exists()
    assert git(w / "archive.git", "log", "--format=%s", "main").splitlines()[1:] == ["racer", "seed"]


def test_a_rerun_after_the_push_went_through_adds_nothing(w):
    run_and_pack(w, "id\n")
    assert append(w, clone(w), "--push") == 0
    once = main_of(w)
    assert append(w, clone(w, "again"), "--push") == 0
    assert main_of(w) == once


def test_an_archive_that_will_not_take_the_push_fails_the_job(w):
    run_and_pack(w, "id\n")
    hook = w / "archive.git" / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    with pytest.raises(RuntimeError, match="refused the push 3 times"):
        append(w, clone(w), "--push")


# What a bundle may not do. Each starts from a good bundle and changes one thing.


def rebuild(w, files=None, lines=None):
    b = w / "bundle"
    if lines is not None:
        (b / "log.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    if files is not None:
        with tarfile.open(b / "files.tar", "w") as tar:
            for name, data in files:
                info = tarfile.TarInfo(name)
                if data is None:
                    info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
                info.size = len(data or b"")
                tar.addfile(info, io.BytesIO(data or b""))


def contents(w):
    with tarfile.open(w / "bundle" / "files.tar") as tar:
        files = [(m.name, tar.extractfile(m).read()) for m in tar]
    return files, [json.loads(x) for x in (w / "bundle" / "log.jsonl").read_text().splitlines()]


def with_first(lines, **change):
    return [{**lines[0], **change}, *lines[1:]]


BAD = {
    "another file's bytes": (lambda f, l: ([(f[0][0], b"tampered!"), *f[1:]], l), "not the file its log line"),
    "a file with no line": (lambda f, l: (f + [("id/2026-01-01/x", b"x")], l), "no log line"),
    "a line with no file": (lambda f, l: (f[1:], l), "not in the bundle"),
    "the archive's README": (lambda f, l: (f + [("README.md", b"x")], l), "not a stored file's path"),
    "a path that climbs out": (lambda f, l: (f + [("id/2026-01-01/../../x", b"x")], l), "not a stored file's path"),
    "a symlink": (lambda f, l: (f + [("id/2026-01-01/x", None)], l), "not a stored file's path"),
    "an unknown source": (lambda f, l: (f, with_first(l, source_id="zz")), "unknown source"),
    "the private QC files": (lambda f, l: (f, with_first(l, source_id="fns_qc")), "unknown source"),
    "an old date": (lambda f, l: (f, with_first(l, fetch_date="2026-01-05")), "is not the run's"),
    "a capture dated another day": (lambda f, l: (f, with_first(l, url="http://web.archive.org/web/20251206101112id_/https://x",
                                                              fetch_date="2025-12-07")), "is not the run's"),
    "another source's directory": (lambda f, l: (f, with_first(l, source_id="ok")), "the log stores ok"),
    "a copy the archive lacks": (lambda f, l: (f, l + [{**l[0], "stored": False, "same_as": "data/raw/id/2026-01-01/no.pdf"}]),
                                 "is not in the archive"),
}


@pytest.mark.parametrize("name", BAD)
def test_a_bundle_that_does_anything_but_add_its_files_is_refused_whole(w, name, capsys):
    run_and_pack(w, "id\n")
    change, message = BAD[name]
    files, lines = change(*contents(w))
    rebuild(w, files, lines)
    before = main_of(w)
    assert append(w, clone(w), "--push") == 2
    assert message in capsys.readouterr().err
    assert main_of(w) == before


def test_a_file_another_run_stored_is_never_overwritten(w, capsys):
    date = run_and_pack(w, "id\n")["started"][:10]
    push_from_elsewhere(w, f"id/{date}/page.html")
    before = main_of(w)
    assert append(w, clone(w), "--push") == 2
    assert "never overwritten" in capsys.readouterr().err and main_of(w) == before


def test_the_commit_is_read_back_and_refused_when_it_changes_anything_else(w):
    job = clone(w)
    (job / "id" / "2026-01-07").mkdir(parents=True)
    (job / "id" / "2026-01-07" / "f").write_text("f")
    (job / hf.LOG).write_text("rewritten\n")
    git(job, "add", "-A"), git(job, "commit", "-qm", "x")
    with pytest.raises(hf.Refused, match="changes lines already in the log"):
        hf.check_append_only(job, {"id/2026-01-07/f"})
    git(job, "rm", "-q", "ok/2026-01-05/book.xlsx"), git(job, "commit", "-q", "--amend", "-m", "x")
    with pytest.raises(hf.Refused, match="does more than add"):
        hf.check_append_only(job, {"id/2026-01-07/f"})


def test_a_fetch_that_edits_the_archive_is_not_packed(w, capsys):
    run_and_pack(w, "id\n")
    args = ["pack", "--root", str(w / "panel"), "--out", str(w / "bundle")]
    book = w / "panel" / "data" / "raw" / "ok" / "2026-01-05" / "book.xlsx"
    book.write_bytes(b"edited")
    assert hf.main(args) == 2 and "changed files already in the archive" in capsys.readouterr().err
    with tarfile.open(w / "bundle" / "left-out.tar") as tar:  # refused, and still not lost
        assert {hf.LOG, "ok/2026-01-05/book.xlsx"} < set(tar.getnames()) and len(tar.getnames()) == 4
    git(w / "panel" / "data" / "raw", "checkout", "ok")
    log = w / "panel" / "data" / "raw" / hf.LOG
    log.write_text(log.read_text()[1:])
    assert hf.main(args) == 2 and "changed lines already in the log" in capsys.readouterr().err


# build


PACKED = "2026-12-28T12:20:00+00:00"


def build(w, freshness_exit):
    panel = w / "panel"
    (panel / "docs" / "site").mkdir(parents=True, exist_ok=True)
    (panel / "docs" / "site" / "state-notes.yaml").write_text("aa: x\nbb: x\ncc: x\n")
    (panel / "freshness-exit").write_text(str(freshness_exit))
    (w / "bundle").mkdir()
    (w / "bundle" / "run.json").write_text(json.dumps({"packed": PACKED}))
    assert hf.main(["build", "--root", str(panel), "--bundle", str(w / "bundle"),
                    "--out", str(w / "build.json"), "--command", f"{sys.executable} {w / 'cli.py'}"]) == 0
    return json.loads((w / "build.json").read_text())


def test_a_parser_that_refuses_is_named_and_the_build_after_it_is_not_run(w):
    (w / "panel" / "bb-refuses").touch()
    doc = build(w, 0)
    assert [s["step"] for s in doc["failed"]] == ["parse bb"] and doc["fetched"] == PACKED
    assert doc["failed"][0]["output_tail"][-1:] == ["ParseError: a moved header"]
    assert doc["skipped"] == ["parse popest", "parse abawd", "build", "site geo", "site data"]
    assert doc["freshness"] is None and doc["overdue"] is None


@pytest.mark.parametrize("exit_, overdue, failed", [(0, False, []), (3, True, []), (1, None, ["freshness"])])
def test_freshness_says_overdue_or_not_and_any_other_exit_is_a_failure(w, exit_, overdue, failed, monkeypatch):
    # `build` is a one-word command; the stand-in reads a second.
    monkeypatch.setattr(hf.sf, "LATER_STEPS", [["parse", "popest"]])
    doc = build(w, exit_)
    assert doc["overdue"] is overdue and [s["step"] for s in doc["failed"]] == failed
    if not failed:
        assert doc["freshness"] == f"| Source | Overdue | {hf.FRESHNESS_NOTE}\n"


# pull-request


@pytest.fixture
def panel_repo(w):
    bare, repo = w / "panel.git", w / "code"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    subprocess.run(["git", "clone", "-q", str(bare), str(repo)], check=True, capture_output=True)
    git(repo, "checkout", "-q", "-b", "main")
    (repo / "data" / "raw").mkdir(parents=True)
    (repo / "README").write_text("panel\n")
    git(repo, "add", "README"), git(repo, "update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},data/raw")
    git(repo, "commit", "-qm", "main"), git(repo, "push", "-q", "origin", "main")
    (w / "bundle").mkdir()
    (w / "bundle" / "run.json").write_text(json.dumps({"started": "2026-12-28T12:00:00+00:00", "packed": PACKED, "files": ["id/2026-12-28/a.pdf"]}))
    return repo


def pull_request(w, commit="b" * 40):
    return hf.main(["pull-request", "--root", str(w / "code"), "--bundle", str(w / "bundle"), "--commit", commit,
                    "--repo", "o/panel", "--archive-repo", "o/sources", "--build", str(w / "build.json")])


def built(w, failed=(), fetched=PACKED):
    (w / "build.json").write_text(json.dumps({"fetched": fetched, "finished": "x", "failed": list(failed), "skipped": [], "overdue": False, "freshness": "t"}))


def pin(w, branch):
    return git(w / "panel.git", "rev-parse", f"{branch}:data/raw")


def test_a_pull_request_moves_the_pin_and_nothing_else(w, panel_repo):
    built(w)
    assert pull_request(w) == 0
    assert pin(w, "scheduled-fetch/2026-12-28") == "b" * 40 and pin(w, "main") == "a" * 40
    assert git(w / "panel.git", "diff", "--name-only", "main", "scheduled-fetch/2026-12-28") == "data/raw"
    made = calls(w)[-1]
    assert made["args"][:2] == ["pr", "create"] and "scheduled-fetch/2026-12-28" in made["args"]
    assert "build from these files" in made["body"] and "`id/2026-12-28/a.pdf`" in made["body"]


def test_the_pull_request_warns_when_the_panel_does_not_build(w, panel_repo):
    built(w, [{"step": "parse id", "exit": 1, "output_tail": []}])
    assert pull_request(w) == 0
    assert "does not build" in calls(w)[-1]["body"] and "`parse id`" in calls(w)[-1]["body"]


def test_the_build_of_an_earlier_fetch_vouches_for_nothing(w, panel_repo):
    built(w, fetched="2026-12-28T09:00:00+00:00")
    assert pull_request(w) == 0
    assert "was not built" in calls(w)[-1]["body"]
    (w / "gh" / "calls.jsonl").unlink()
    assert report(w, overdue=True, fetched="2026-12-28T09:00:00+00:00") == 1
    assert writes(w) == [["issue", "create", "--repo"]] and hf.FAILING_TITLE in calls(w)[-1]["args"]


def test_an_open_pull_request_takes_the_commit_and_a_forks_does_not(w, panel_repo):
    git(panel_repo, "push", "-q", "origin", "main:refs/heads/scheduled-fetch/2026-12-21")
    (w / "gh" / "prs.json").write_text(json.dumps([
        {"number": 3, "headRefName": "scheduled-fetch/evil", "isCrossRepository": True},
        {"number": 7, "headRefName": "scheduled-fetch/2026-12-21", "isCrossRepository": False}]))
    built(w)
    assert pull_request(w) == 0
    assert pin(w, "scheduled-fetch/2026-12-21") == "b" * 40
    assert calls(w)[-1]["args"][:3] == ["pr", "comment", "7"]


def test_a_merged_runs_branch_of_the_same_day_is_left_alone(w, panel_repo, monkeypatch):
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/panel")
    git(panel_repo, "push", "-q", "origin", "main:refs/heads/scheduled-fetch/2026-12-28")
    built(w)
    assert pull_request(w) == 0
    assert pin(w, "scheduled-fetch/2026-12-28") == "a" * 40 and pin(w, "scheduled-fetch/2026-12-28-42-1") == "b" * 40


def test_a_pin_already_there_opens_nothing(w, panel_repo):
    built(w)
    assert pull_request(w, "a" * 40) == 0
    assert [c["args"][:2] for c in calls(w)] == [["pr", "list"]]


def test_only_a_commit_id_is_pinned(w, panel_repo):
    assert pull_request(w, "main") == 2


# report

ALL_OK = {j: {"result": "success"} for j in ("fetch", "build", "archive", "pull-request")}
GOOD = {"source": "id", "args": ["id"], "exit": 0, "timed_out": False, "seconds": 1, "entries": [], "stdout_tail": [], "stderr_tail": []}
BAD_FETCH = {**GOOD, "source": "tx", "args": ["tx"], "exit": 1, "stderr_tail": ["```", "@someone the layout changed"]}


def report(w, needs=ALL_OK, results=(GOOD,), overdue=False, dry=False, finished="x", files=(), fetched=PACKED):
    (w / "bundle").mkdir(exist_ok=True)
    (w / "bundle" / "run.json").write_text(json.dumps({"started": "2026-12-28T12:00:00+00:00", "packed": PACKED, "finished": finished,
        "sources": ["id", "tx"], "results": list(results), "files": list(files), "left_out": []}))
    (w / "build.json").write_text(json.dumps({"fetched": fetched, "finished": "x", "failed": [], "skipped": [], "overdue": overdue, "freshness": "the table"}))
    return hf.main(["report", "--bundle", str(w / "bundle"), "--build", str(w / "build.json"), "--repo", "o/panel",
                    "--needs", json.dumps(needs), *(["--dry-run"] if dry else [])])


def issue(n, title, who="nathancrtr", assoc="OWNER"):
    return {"number": n, "title": title, "user": {"login": who}, "author_association": assoc}


def writes(w):
    return [c["args"][:3] for c in calls(w) if c["args"][0] != "api"]


def test_a_clean_run_with_nothing_overdue_touches_no_issue(w):
    assert report(w) == 0 and writes(w) == []


def test_a_failed_fetch_fails_the_run_and_opens_one_issue(w):
    assert report(w, results=(GOOD, BAD_FETCH)) == 1
    made = calls(w)[1]
    assert made["args"][:2] == ["issue", "create"] and hf.FAILING_TITLE in made["args"]
    assert "`fetch tx` exited 1" in made["body"]
    assert "````\n```\n@someone the layout changed\n````" in made["body"]  # a site's text cannot leave its block


def test_a_second_failure_comments_on_the_open_issue(w):
    (w / "gh" / "issues.json").write_text(json.dumps([[issue(5, hf.FAILING_TITLE)]]))
    assert report(w, needs={**ALL_OK, "archive": {"result": "failure"}}) == 1
    assert writes(w) == [["issue", "comment", "5"]] and "`archive` job ended `failure`" in calls(w)[1]["body"]


@pytest.mark.parametrize("change, said", [
    ({"finished": None}, "stopped partway: 1 of 2"),
    ({"needs": {**ALL_OK, "archive": {"result": "skipped"}}, "files": ["id/2026-12-28/a"]}, "did not run"),
])
def test_what_no_job_reports_as_failed_still_fails_the_run(w, change, said):
    assert report(w, **change) == 1 and said in calls(w)[1]["body"]


def test_a_run_that_left_no_record_is_a_failure(w):
    assert hf.main(["report", "--bundle", str(w / "none"), "--build", str(w / "none.json"), "--repo", "o/panel",
                    "--needs", json.dumps({**ALL_OK, "fetch": {"result": "failure"}})]) == 1
    assert writes(w) == [["issue", "create", "--repo"]]  # and "Sources overdue" is left as it was


def test_a_dry_run_reports_and_writes_nothing(w, capsys):
    assert report(w, results=(BAD_FETCH,), overdue=True, dry=True, needs={**ALL_OK, "archive": {"result": "skipped"}}, files=["id/x/a"]) == 1
    assert calls(w) == [] and "did not run" not in capsys.readouterr().out


def test_the_overdue_issue_is_opened_kept_and_closed(w):
    assert report(w, overdue=True) == 0
    assert writes(w) == [["issue", "create", "--repo"]] and calls(w)[-1]["body"] == "the table"
    (w / "gh" / "issues.json").write_text(json.dumps([[issue(4, hf.OVERDUE_TITLE)], [issue(9, hf.OVERDUE_TITLE, "github-actions[bot]", "NONE")]]))
    (w / "gh" / "calls.jsonl").unlink()
    assert report(w, overdue=True) == 0
    assert writes(w) == [["issue", "edit", "9"], ["issue", "close", "4"]]
    (w / "gh" / "calls.jsonl").unlink()
    assert report(w, overdue=False) == 0
    assert writes(w) == [["issue", "close", "9"], ["issue", "close", "4"]]


def test_a_strangers_issue_of_the_same_title_is_not_ours(w):
    (w / "gh" / "issues.json").write_text(json.dumps([[issue(8, hf.OVERDUE_TITLE, "someone", "NONE"),
                                                       {**issue(6, hf.OVERDUE_TITLE), "pull_request": {}}]]))
    assert report(w, overdue=False) == 0 and writes(w) == []


def test_the_alarm_hears_of_every_real_run_that_reported_and_no_other(w, tmp_path, monkeypatch):
    def reported(**kw):
        out = tmp_path / "output"
        out.write_text("")
        monkeypatch.setenv("GITHUB_OUTPUT", str(out))
        try:
            report(w, **kw)
        finally:
            said.append("reported=true" in out.read_text())

    said = []
    reported()
    reported(results=(BAD_FETCH,))
    reported(dry=True)

    gh = hf.gh
    for title in (hf.FAILING_TITLE, hf.OVERDUE_TITLE):
        def broken(*args, title=title, **kw):
            if title in args:
                raise RuntimeError("GitHub would not take the issue")
            return gh(*args, **kw)

        monkeypatch.setattr(hf, "gh", broken)
        with pytest.raises(RuntimeError):
            reported(results=(BAD_FETCH,), overdue=True)
    assert said == [True, True, False, False, False]


# The workflow


@pytest.mark.parametrize("url, curl, exit_, says", [
    ("https://ping.example/u-u-i-d", "echo OK", 0, ""),
    ("https://ping.example/u-u-i-d", "echo 'OK (not found)'", 1, "::error::Healthchecks.io did not take the ping (OK (not found))"),
    ("https://ping.example/u-u-i-d", "exit 22", 1, "::error::Healthchecks.io did not take the ping (no answer)"),
    ("", "echo OK", 0, "::warning::"),
])
def test_only_a_ping_that_was_taken_passes(tmp_path, url, curl, exit_, says):
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "scheduled-fetch.yml").read_text())
    step = wf["jobs"]["report"]["steps"][-1]
    assert step["if"] == "always() && steps.report.outputs.reported == 'true' && github.ref == 'refs/heads/main'"  # a failed run's too
    assert wf["jobs"]["report"]["steps"][-2]["id"] == "report"
    fake = tmp_path / "curl"
    fake.write_text(f'#!/bin/sh\necho "$@" > {tmp_path}/asked\n{curl}\n')
    fake.chmod(0o755)
    p = subprocess.run(["bash", "-e", "-c", step["run"]], env={"PATH": f"{tmp_path}:/usr/bin:/bin", "PING_URL": url}, capture_output=True, text=True)
    assert p.returncode == exit_ and p.stdout.startswith(says) and bool(p.stdout) == bool(says)
    assert "u-u-i-d" not in p.stdout + p.stderr
    assert (tmp_path / "asked").exists() == bool(url)
    if url:
        assert (tmp_path / "asked").read_text().split()[-1] == url


def test_a_job_with_the_apps_key_runs_nothing_but_this_script():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "scheduled-fetch.yml").read_text())
    secrets = {n: set(re.findall(r"secrets\.(\w+)", json.dumps(j))) for n, j in wf["jobs"].items()}
    keyed = {"archive", "pull-request"}
    assert secrets == {"fetch": set(), "build": set(), "report": {"FETCH_PING_URL"}, **{n: {"FETCH_APP_PRIVATE_KEY"} for n in keyed}}
    for name, job in wf["jobs"].items():
        text = json.dumps(job)
        assert (job.get("environment") == "fetch-archive") == (name in keyed)
        assert ("write" in (job.get("permissions") or {}).values()) == (name == "report")
        if name in keyed or name == "report":
            assert "uv " not in text and "setup-uv" not in text and "pip" not in text
            assert all(re.search(r"^actions/[a-z-]+@[0-9a-f]{40}$", s["uses"]) for s in job["steps"] if "uses" in s)
    assert wf["permissions"] == {"contents": "read"}


def test_every_hosted_source_is_in_the_shadow_run():
    hosted, shadow = (hf.sf.read_sources(ROOT / "scripts" / f"{n}-fetch-sources.txt") for n in ("scheduled", "shadow"))
    # The shadow run forces Kentucky's session, so that one is made on every run.
    shadow = [[a for a in s if a != "--force"] for s in shadow]
    assert [s for s in hosted if s not in shadow] == []
    assert len({s[0] for s in hosted}) == len(hosted)


def test_the_hosted_sources_can_be_fetched(capsys):
    from snap_panel.cli import main

    for source, *flags in hf.sf.read_sources(ROOT / "scripts" / "scheduled-fetch-sources.txt"):
        with pytest.raises(SystemExit) as e:
            main(["fetch", source, "-h"])
        assert e.value.code == 0 and all(f in capsys.readouterr().out for f in flags)
