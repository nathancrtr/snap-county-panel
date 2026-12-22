"""The weekly fetch on a GitHub-hosted runner (issue #7; .github/workflows/scheduled-fetch.yml).

The jobs are separate machines, so that the one that talks to the states' sites holds no
credential, and the ones that hold a credential run nothing but this file, on Python's standard
library. Each command is one job's work:

    run            fetch each line of a sources file into ROOT's archive; a source that fails
                   does not stop the next. Writes OUT/run.json after every source, and stops
                   itself after --budget seconds, so that nothing is writing when `pack` runs
    pack           put what the fetches added into OUT: the new files (files.tar) and their log
                   lines (log.jsonl). Runs even when `run` was stopped, so nothing stored is lost
    append         check a bundle, and commit it on top of the archive's main; --push sends it
    build          parse and build the panel from ROOT's archive, then run `freshness` on it
    pull-request   open or update the scheduled-fetch PR that moves data/raw to a commit
    report         keep the "Scheduled fetch failing" and "Sources overdue" issues; exits 1 when
                   anything in the run failed

The archive is append-only, and `append` is what holds a run to that: a bundle is refused whole
unless every file is new, sits at <source_id>/<date>/<name>, and matches the hash and size of a
log line that says it was stored. The date is the run's, or a Wayback Machine capture's own. The commit may add those files and lengthen the log,
and nothing else. A push that loses a race is made again from the archive's new main; because a
bundle only adds, there is nothing to merge.

Recovery: the bundle is a workflow artifact, kept 90 days, with anything `pack` would not vouch for
beside it in left-out.tar. docs/hosted-fetch.md, "When a run fails", says how to send it again.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadow_fetch as sf  # noqa: E402  (its fetch runner and build steps; standard library only)

LOG = "fetch_log.jsonl"
LOG_PREFIX = "data/raw/"  # the log's paths are written from the panel's root
STORED_PATH = re.compile(r"([a-z0-9_]+)/(\d{4}-\d{2}-\d{2})/([^/\x00-\x1f\x7f]+)")
WAYBACK = re.compile(r"https?://web\.archive\.org/web/(\d{4})(\d{2})(\d{2})\d{6}id_/")
COMMIT = re.compile(r"[0-9a-f]{40}")
MAX_FILE = 100 * 1024 * 1024  # GitHub refuses a push holding a larger file
NEVER = ("fns_qc",)  # in the registry, and kept out of the public archive
PUSH_TRIES = 3
RUN_BUDGET = 3 * 3600  # seconds for every source together; the shadow run of 2026-12-21 tried 32 in 32 minutes
BRANCH_PREFIX = "scheduled-fetch/"
FAILING_TITLE = "Scheduled fetch failing"
OVERDUE_TITLE = "Sources overdue"
FRESHNESS_NOTE = "This is read from a panel built with this run's files, so a month counts once it is fetched and parsed, merged or not."
BODY_LIMIT = 60_000  # GitHub's limit on an issue's body is 65,536 characters


class Refused(Exception):
    """The bundle or the checkout is not one this job may act on."""


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip() or p.stdout.strip()}")
    return p


def gh(*args: str, stdin: str | None = None) -> str:
    p = subprocess.run(["gh", *args], capture_output=True, text=True, input=stdin)
    if p.returncode:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {p.stderr.strip()}")
    return p.stdout


def set_output(name: str, value: str) -> None:
    """A step output in a workflow, and a line on stdout anywhere."""
    print(f"{name}={value}")
    if path := os.environ.get("GITHUB_OUTPUT"):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{name}={value}\n")


def run_url() -> str | None:
    e = os.environ
    if "GITHUB_RUN_ID" not in e:
        return None
    return f"{e['GITHUB_SERVER_URL']}/{e['GITHUB_REPOSITORY']}/actions/runs/{e['GITHUB_RUN_ID']}"


# run and pack: the machine that fetches, with no credential


def cut_torn_tail(log: Path) -> str | None:
    """Drop a last line a stopped fetch left half-written, which would otherwise stop every fetch
    after it, since the archiver reads the whole log. Returns what was dropped."""
    data = log.read_bytes()
    if not data or data.endswith(b"\n"):
        return None
    keep = data.rfind(b"\n") + 1
    log.write_bytes(data[:keep])
    return data[keep:].decode("utf-8", "replace")


def cmd_run(a: argparse.Namespace) -> int:
    root, out = Path(a.root).resolve(), Path(a.out)
    archive = root / "data" / "raw"
    if git(archive, "status", "--porcelain", "--untracked-files=all").stdout:
        raise Refused(f"{archive} has uncommitted changes; the run's files could not be told from them")
    sources = sf.read_sources(Path(a.sources))
    doc = {"started": sf.now(), "finished": None, "base": git(archive, "rev-parse", "HEAD").stdout.strip(),
           "sources": [" ".join(s) for s in sources], "results": [], "torn": []}
    sf.write_json(str(out / "run.json"), doc)
    stop = time.monotonic() + a.budget
    for args in sources:
        if (left := stop - time.monotonic()) <= 0:
            print(f"out of time: {len(doc['results'])} of {len(sources)} sources were tried", flush=True)
            return 0  # with no `finished`, which `report` calls a run that stopped partway
        r = sf.fetch_one(root, args, shlex.split(a.command), min(a.timeout, left))
        doc["results"].append(r)
        if torn := cut_torn_tail(archive / LOG):
            doc["torn"].append(torn[:200])
        sf.write_json(str(out / "run.json"), doc)
        state = "timeout" if r["timed_out"] else f"exit {r['exit']}"
        stored = sum(1 for e in r["entries"] if e.get("stored"))
        print(f"{' '.join(args):14} {state:9} {r['seconds']:7.1f}s  {len(r['entries'])} logged, {stored} stored", flush=True)
        if not sf.ok_run(r):
            print("\n".join(r["stdout_tail"] + r["stderr_tail"]), flush=True)
    doc["finished"] = sf.now()
    sf.write_json(str(out / "run.json"), doc)
    return 0  # a failed source is in run.json; the bundle goes on, and `report` fails the run


def write_tar(path: Path, archive: Path, names: list[str]) -> None:
    with tarfile.open(path, "w") as tar:
        for n in names:
            tar.add(archive / n, arcname=n, recursive=False)


def cmd_pack(a: argparse.Namespace) -> int:
    """A fetch stopped partway can leave a torn log line, or a file with no line. Neither can be
    vouched for, so both are left out and named in run.json, which makes the run a failure. The
    file may be the only copy of what a state has since overwritten, so it is kept in
    left-out.tar for a person; so is everything the run wrote, when the whole of it is refused."""
    archive, out = Path(a.root).resolve() / "data" / "raw", Path(a.out)
    doc = json.loads((out / "run.json").read_text(encoding="utf-8"))
    before = subprocess.run(["git", "-C", str(archive), "show", f"{doc['base']}:{LOG}"], capture_output=True, check=True).stdout
    now = (archive / LOG).read_bytes()
    new = [p for p in git(archive, "ls-files", "-z", "--others", "--exclude-standard").stdout.split("\0") if p]
    changed = [p for p in git(archive, "diff", "-z", "--name-only", doc["base"]).stdout.split("\0") if p and p != LOG]
    if changed or not now.startswith(before):
        write_tar(out / "left-out.tar", archive, [LOG, *new, *(p for p in changed if (archive / p).is_file())])
        raise Refused(f"a fetch changed files already in the archive: {', '.join(changed)}" if changed
                      else "a fetch changed lines already in the log")
    lines, left_out = [], [f"unreadable log line: {x}" for x in doc["torn"]]
    for raw in now[len(before):].decode("utf-8", "replace").split("\n"):
        if not raw:
            continue
        try:
            lines.append((raw, json.loads(raw)))
        except json.JSONDecodeError:
            left_out.append(f"unreadable log line: {raw[:200]}")
    logged = {rec["path"].removeprefix(LOG_PREFIX) for _, rec in lines if rec.get("stored")}
    files, unlogged = sorted(p for p in new if p in logged), sorted(p for p in new if p not in logged)
    left_out += [f"file with no log line: {p}" for p in unlogged]
    write_tar(out / "files.tar", archive, files)
    if unlogged:
        write_tar(out / "left-out.tar", archive, unlogged)
    (out / "log.jsonl").write_text("".join(raw + "\n" for raw, _ in lines), encoding="utf-8")
    doc.update(packed=sf.now(), files=files, left_out=left_out)
    sf.write_json(str(out / "run.json"), doc)
    set_output("new_files", str(len(files)))
    for x in left_out:
        print(f"left out: {x}")
    return 0


# append: the only command that writes to the archive


def known_sources(registry: Path) -> set[str]:
    with registry.open(newline="", encoding="utf-8") as fh:
        return {row["source_id"] for row in csv.DictReader(fh)} - set(NEVER)


def read_bundle(bundle: Path, known: set[str]) -> tuple[list[str], dict[str, bytes], dict]:
    """The bundle's log lines, files and run record, or Refused. The machine that wrote it read
    whatever the sites sent, so nothing in it is taken on trust: the tar is never unpacked, and
    every path, date, hash and size is checked here."""
    doc = json.loads((bundle / "run.json").read_text(encoding="utf-8"))
    first, last = (dt.datetime.fromisoformat(doc[k]).date().isoformat() for k in ("started", "packed"))
    files: dict[str, bytes] = {}
    with tarfile.open(bundle / "files.tar") as tar:
        for m in tar:
            if not m.isreg() or not STORED_PATH.fullmatch(m.name):
                raise Refused(f"not a stored file's path: {m.name!r}")
            if m.name in files:
                raise Refused(f"{m.name} is in the bundle twice")
            if m.size > MAX_FILE:
                raise Refused(f"{m.name} is {m.size} bytes, more than GitHub takes")
            files[m.name] = tar.extractfile(m).read()
    raw_lines = [x for x in (bundle / "log.jsonl").read_text(encoding="utf-8").split("\n") if x]
    stored = set()
    for raw in raw_lines:
        rec = json.loads(raw)
        path = (rec.get("path") or "").removeprefix(LOG_PREFIX)
        if rec.get("source_id") not in known:
            raise Refused(f"unknown source in the log: {rec.get('source_id')!r}")
        # The archiver dates a Wayback Machine capture by its capture (fetch/wayback.py).
        capture = WAYBACK.match(rec["url"])
        if not (first <= str(rec.get("fetch_date")) <= last or capture and rec["fetch_date"] == "-".join(capture.groups())):
            raise Refused(f"{rec['source_id']}: fetch date {rec.get('fetch_date')!r} is not the run's ({first} to {last})")
        if not rec.get("stored"):
            continue
        m = STORED_PATH.fullmatch(path)
        if not m or m.group(1) != rec["source_id"] or m.group(2) != rec["fetch_date"]:
            raise Refused(f"the log stores {rec['source_id']} of {rec['fetch_date']} at {path!r}")
        if path in stored:
            raise Refused(f"the log stores {path} twice")
        if path not in files:
            raise Refused(f"the log stores {path}, which is not in the bundle")
        if len(files[path]) != rec.get("bytes") or hashlib.sha256(files[path]).hexdigest() != rec.get("sha256"):
            raise Refused(f"{path} is not the file its log line describes")
        stored.add(path)
    if extra := sorted(set(files) - stored):
        raise Refused(f"files with no log line: {', '.join(extra)}")
    return raw_lines, files, doc


def summary(files: list[str]) -> str:
    counts = Counter(p.split("/")[0] for p in files)
    return ", ".join(f"{n} {s}" for s, n in ((s, counts[s]) for s in sorted(counts))) + " files"


def apply_bundle(archive: Path, raw_lines: list[str], files: dict[str, bytes], date: str) -> bool:
    """One commit on top of the archive's HEAD. False when the log already holds these lines, as
    on a re-run after the push went through."""
    log = archive / LOG
    held = log.read_bytes()
    if not held.endswith(b"\n"):
        raise Refused("the archive's log does not end with a newline")
    tail = "".join(x + "\n" for x in raw_lines).encode("utf-8")
    if tail in held:
        return False
    for path in files:
        if os.path.lexists(archive / path):
            raise Refused(f"{path} is already in the archive, stored by another run; a vintage is never overwritten")
    for rec in map(json.loads, raw_lines):
        same_as = (rec.get("same_as") or "").removeprefix(LOG_PREFIX)
        if not rec.get("stored") and same_as not in files and not (
                STORED_PATH.fullmatch(same_as) and (archive / same_as).is_file()):
            raise Refused(f"a log line says {rec['url']} was unchanged from {same_as!r}, which is not in the archive")
    for path, data in files.items():
        (archive / path).parent.mkdir(parents=True, exist_ok=True)
        (archive / path).write_bytes(data)
    with log.open("ab") as fh:
        fh.write(tail)
    git(archive, "add", "--", LOG, *files)  # fails on a path the archive ignores
    message = f"Scheduled fetch {date}: {summary(list(files))}"
    if url := run_url():
        message += f"\n\nFetched by {url}"
    git(archive, "commit", "--quiet", "-m", message)
    check_append_only(archive, set(files))
    return True


def check_append_only(archive: Path, files: set[str]) -> None:
    """The commit itself, read back from git: the files added, the log longer, nothing else."""
    fields = git(archive, "diff", "-z", "--no-renames", "--name-status", "HEAD~1", "HEAD").stdout.split("\0")
    changes = set(zip(fields[::2], fields[1::2]))
    if changes != {("A", p) for p in files} | {("M", LOG)}:
        raise Refused(f"the commit does more than add the run's files: {sorted(changes)[:10]}")
    old, new = (subprocess.run(["git", "-C", str(archive), "show", f"{r}:{LOG}"], capture_output=True, check=True).stdout
                for r in ("HEAD~1", "HEAD"))
    if not new.startswith(old):
        raise Refused("the commit changes lines already in the log")


def cmd_append(a: argparse.Namespace) -> int:
    archive = Path(a.archive).resolve()
    raw_lines, files, doc = read_bundle(Path(a.bundle), known_sources(Path(a.registry)))
    if not files:
        print("nothing new was stored; the unchanged log lines stay in the run's artifact")
        return 0
    if git(archive, "status", "--porcelain", "--untracked-files=all").stdout:
        raise Refused(f"{archive} has uncommitted changes")
    date = doc["started"][:10]
    for attempt in range(1, PUSH_TRIES + 1):
        if a.push:
            git(archive, "fetch", "--quiet", "origin", "+refs/heads/main:refs/remotes/origin/main")
            git(archive, "checkout", "--quiet", "--detach", "origin/main")
        done = apply_bundle(archive, raw_lines, files, date)
        commit = git(archive, "rev-parse", "HEAD").stdout.strip()
        if not a.push or not done:
            break
        p = git(archive, "push", "--quiet", "origin", "HEAD:refs/heads/main", check=False)
        if p.returncode == 0:
            break
        print(f"push {attempt} of {PUSH_TRIES} refused: {p.stderr.strip()}", flush=True)
    else:
        raise RuntimeError(f"the archive's main refused the push {PUSH_TRIES} times")
    print(f"{summary(list(files))}{'' if done else ' (already in the archive)'}")
    set_output("commit", commit)
    return 0


# build: does what was fetched parse, and what is overdue


def cmd_build(a: argparse.Namespace) -> int:
    """Every parser runs, so one refusal does not hide another; the steps that read all of them
    run only when none refused. Exits 0 with the outcome in OUT, for `report` to judge."""
    root, command = Path(a.root).resolve(), shlex.split(a.command)
    steps = [s for s in sf.build_steps(root) if s[0] != "freshness"]
    doc = {"fetched": load(f"{a.bundle}/run.json")["packed"], "finished": None, "failed": [], "skipped": [], "overdue": None, "freshness": None}
    for args in steps:
        if doc["failed"] and args in sf.LATER_STEPS:
            doc["skipped"].append(" ".join(args))
            continue
        r = sf.measure_one(root, args, command)
        print(f"{r['step']:14} {'ok' if r['ok'] else 'FAILED'} {r['seconds']:.0f}s", flush=True)
        if not r["ok"]:
            print("\n".join(r["output_tail"]), flush=True)
            doc["failed"].append(r)
        sf.write_json(a.out, doc)
    if not doc["failed"]:
        p = subprocess.run([*command, "freshness", "--markdown"], cwd=root, capture_output=True, text=True,
                           env={**os.environ, "SNAP_PANEL_ROOT": str(root)})
        if p.returncode in sf.FRESHNESS_OK:
            from snap_panel.freshness import PANEL_NOTE  # says an unmerged month is not counted

            doc.update(overdue=p.returncode == 3, freshness=p.stdout.replace(PANEL_NOTE, FRESHNESS_NOTE))
        else:
            doc["failed"].append({"step": "freshness", "exit": p.returncode, "output_tail": sf.tail(p.stdout + p.stderr)})
    doc["finished"] = sf.now()
    sf.write_json(a.out, doc)
    return 0


# pull-request and report: what a person sees


def load(path: str | None) -> dict | None:
    return json.loads(Path(path).read_text(encoding="utf-8")) if path and Path(path).exists() else None


def load_build(path: str | None, run: dict | None) -> dict | None:
    """The build's record, if it was built from this fetch. When a run is started again and its
    second build dies, the first one's record is still among the artifacts."""
    build = load(path)
    return build if build and run and build["fetched"] == run.get("packed") else None


def build_verdict(build: dict | None) -> str:
    if build is None or not build.get("finished"):
        return "**The panel was not built from these files:** the build did not finish."
    if build["failed"]:
        return ("**The panel does not build from these files:** "
                + ", ".join(f"`{s['step']}`" for s in build["failed"]) + " failed. Merging this would break the build on `main`.")
    return "The panel and the page's data build from these files."


def code(text: str) -> str:
    """Inline code that text from a site cannot close."""
    return "`" + text.replace("`", "'").replace("\n", " ") + "`"


def block(lines: list[str]) -> str:
    text = "\n".join(line[:400] for line in lines)
    fence = "`" * max(3, 1 + max((len(m) for m in re.findall(r"`+", text)), default=0))
    return f"{fence}\n{text}\n{fence}"


def cmd_pull_request(a: argparse.Namespace) -> int:
    """data/raw moved to a commit already on the archive's main. An open scheduled-fetch PR takes
    the new commit; otherwise a branch starts from main. A fork's branch of the same name does
    not count as ours."""
    root = Path(a.root).resolve()
    if not COMMIT.fullmatch(a.commit):
        raise Refused(f"not a commit: {a.commit!r}")
    doc = load(f"{a.bundle}/run.json")
    date, files = doc["started"][:10], doc["files"]
    prs = json.loads(gh("pr", "list", "--repo", a.repo, "--state", "open", "--limit", "200",
                        "--json", "number,headRefName,isCrossRepository"))
    ours = [p for p in prs if p["headRefName"].startswith(BRANCH_PREFIX) and not p["isCrossRepository"]]
    pr = min(ours, key=lambda p: p["number"]) if ours else None
    if pr:
        branch, start = pr["headRefName"], pr["headRefName"]
    else:
        branch, start = f"{BRANCH_PREFIX}{date}", "main"
        if git(root, "ls-remote", "--heads", "origin", f"refs/heads/{branch}").stdout:
            # An earlier run's, already merged, or an earlier attempt's that opened no pull request.
            branch += f"-{os.environ.get('GITHUB_RUN_ID', 'rerun')}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
    git(root, "fetch", "--quiet", "origin", f"+refs/heads/{start}:refs/remotes/origin/{start}")
    git(root, "checkout", "--quiet", "-B", branch, f"origin/{start}")
    if git(root, "rev-parse", "HEAD:data/raw").stdout.strip() == a.commit:
        print(f"{start} already pins {a.commit[:12]}")
        return 0
    git(root, "update-index", "--cacheinfo", f"160000,{a.commit},data/raw")
    git(root, "commit", "--quiet", "-m", f"Scheduled fetch {date}: {summary(files)} (archive {a.commit[:12]})")
    git(root, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch}")
    text = (f"New raw files stored by the hosted fetch ({run_url() or 'run by hand'}), committed to the archive as "
            f"{a.archive_repo}@{a.commit}; this PR moves `data/raw` to that commit.\n\n{build_verdict(load_build(a.build, doc))}\n\n"
            + "\n".join(f"- {code(p)}" for p in files))[:BODY_LIMIT]
    if pr:
        gh("pr", "comment", str(pr["number"]), "--repo", a.repo, "--body-file", "-", stdin=text)
    else:
        gh("pr", "create", "--repo", a.repo, "--base", "main", "--head", branch, "--title", f"Scheduled fetch {date}",
           "--body-file", "-", stdin=text + "\n\nLater scheduled runs add commits here until it merges.")
    return 0


def failures(needs: dict, run: dict | None, build: dict | None, dry_run: bool = False) -> list[str]:
    """Every way the run fell short, each a Markdown paragraph. A job that was skipped is one that
    had nothing to do, or one whose upstream failure is listed itself."""
    out = [f"The `{job}` job ended `{n['result']}`." for job, n in needs.items() if n["result"] not in ("success", "skipped")]
    if run is None:
        out.append("The fetch left no record of what it did.")
    else:
        if not run.get("finished"):
            got = [r["source"] for r in run["results"]]
            out.append(f"The fetch stopped partway: {len(got)} of {len(run['sources'])} sources were tried ({', '.join(got) or 'none'}).")
        for r in run["results"]:
            if not sf.ok_run(r):
                state = f"was stopped after {r['seconds']:.0f} seconds" if r["timed_out"] else f"exited {r['exit']}"
                out.append(f"`fetch {' '.join(r['args'])}` {state}:\n\n" + block((r["stdout_tail"] + r["stderr_tail"])[-20:]))
        out += [f"Left out of the archive: {code(x)}" for x in run.get("left_out", [])]
        if run.get("files") and not dry_run and needs.get("archive", {}).get("result") == "skipped":
            out.append("New files were fetched and the job that archives them did not run (it runs only from `main`). They are in the run's `bundle` artifact.")
    if build is None or not build.get("finished"):
        out.append("The panel was not built, so nothing says whether the new files parse or which sources are overdue.")
    else:
        out += [f"`{s['step']}` exited {s['exit']}:\n\n" + block(s["output_tail"][-20:]) for s in build["failed"]]
        if build["skipped"]:
            out.append("Not run after that: " + ", ".join(f"`{s}`" for s in build["skipped"]) + ".")
    return out


def standing_issues(repo: str, title: str) -> list[int]:
    """Open issues with this title that the project opened, newest first. Anyone can open an
    issue here, so one from anyone else is not the job's to rewrite or close."""
    found = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repo}/issues?state=open&per_page=100"))
    return sorted((i["number"] for page in found for i in page
                   if i["title"] == title and "pull_request" not in i
                   and (i["author_association"] == "OWNER" or i["user"]["login"] == "github-actions[bot]")), reverse=True)


def cmd_report(a: argparse.Namespace) -> int:
    run = load(f"{a.bundle}/run.json")
    build = load_build(a.build, run)
    failed = failures(json.loads(a.needs), run, build, a.dry_run)
    date = (run or {}).get("started", sf.now())[:10]
    files = (run or {}).get("files", [])
    text = f"# Fetch of {date}{' (dry run: nothing was pushed)' if a.dry_run else ''}\n\n"
    text += f"New files: {len(files)}\n\n" + "".join(f"- {code(p)}\n" for p in files) + "\n"
    text += "\n\n".join(["**Failed:**", *failed] if failed else ["Nothing failed."])
    if build and build.get("freshness"):
        text += "\n\n" + build["freshness"]
    print(text)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    if a.dry_run:
        return 1 if failed else 0
    if failed:
        body = f"The hosted fetch of {date} failed: {run_url() or 'run by hand'}\n\n" + "\n\n".join(failed)
        if len(body) > BODY_LIMIT:
            body = body[:BODY_LIMIT] + "\n````````\n(cut; the run's page has the rest)"
        if open_ := standing_issues(a.repo, FAILING_TITLE):
            gh("issue", "comment", str(open_[0]), "--repo", a.repo, "--body-file", "-", stdin=body)
        else:
            gh("issue", "create", "--repo", a.repo, "--title", FAILING_TITLE, "--body-file", "-", stdin=body)
    if build and build.get("freshness"):  # no build, no word on what is overdue: the issue stays as it is
        update_overdue(a.repo, build, date)
    set_output("reported", "true")  # what the missed-run alarm waits for: a real run, and its issues written
    return 1 if failed else 0


def update_overdue(repo: str, build: dict, date: str) -> None:
    """One standing issue, its body rewritten each run while a source is overdue and closed when
    none is (decided 2026-12-12). Older issues of the same title are duplicates."""
    open_ = standing_issues(repo, OVERDUE_TITLE)
    if build["overdue"]:
        if open_:
            gh("issue", "edit", str(open_[0]), "--repo", repo, "--body-file", "-", stdin=build["freshness"])
        else:
            gh("issue", "create", "--repo", repo, "--title", OVERDUE_TITLE, "--body-file", "-", stdin=build["freshness"])
    elif open_:
        gh("issue", "close", str(open_[0]), "--repo", repo, "--comment", f"No source is overdue as of {date}.")
    for n in open_[1:]:
        gh("issue", "close", str(n), "--repo", repo, "--comment", f"Duplicate of #{open_[0]}.")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name: str, func, *required: str, **optional) -> argparse.ArgumentParser:
        s = sub.add_parser(name)
        for r in required:
            s.add_argument(f"--{r}", required=True)
        for k, v in optional.items():
            s.add_argument(f"--{k.replace('_', '-')}", default=v)
        s.set_defaults(func=func)
        return s

    cli = "uv run --no-sync snap-panel"
    s = add("run", cmd_run, "out", root=".", sources="scripts/scheduled-fetch-sources.txt", command=cli)
    s.add_argument("--timeout", type=float, default=sf.DEFAULT_TIMEOUT, help="seconds one source may take")
    s.add_argument("--budget", type=float, default=RUN_BUDGET, help="seconds they may take together")
    add("pack", cmd_pack, "out", root=".")
    s = add("append", cmd_append, "bundle", "archive", registry="docs/snap_county_data_inventory.csv")
    s.add_argument("--push", action="store_true")
    add("build", cmd_build, "out", "bundle", root=".", command=cli)
    add("pull-request", cmd_pull_request, "bundle", "commit", "repo", "archive-repo", build=None, root=".")
    s = add("report", cmd_report, "bundle", "needs", "repo", build=None)
    s.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    try:
        return a.func(a)
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
