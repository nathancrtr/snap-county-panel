"""The shadow run: the weekly fetches on a GitHub-hosted runner, beside the same fetches on the Mac.

Written 2026-12-13 to learn, before the weekly job moves to GitHub Actions (issue #7), whether
the state sites serve a runner's full fetch as they serve the Mac's: every request a fetcher
makes, the dashboards' sessions, the Wayback Machine's listings, the re-downloads a fetcher
makes to see whether a file changed. A probe of one request per source found Tennessee and
South Carolina refusing a runner; this measures the rest at real volume. Nothing here pushes:
each side fetches into its own clone of the archive at the pinned commit, which is thrown away.

    run      fetch each line of a sources file into ROOT's data/raw; write what each did as JSON,
             after every source, with the interpreter, TLS library and address it fetched from
    measure  parse and build from ROOT's archive, one step at a time; write each step's time and
             peak memory as JSON (does the build fit on a runner?)
    compare  set the Mac's run and the runner's run side by side, as Markdown, with the runner's
             build after them; exits 1 when the runner was treated differently anywhere (a fetch
             it failed, a request it did not make, a status or an agent at a URL that differs),
             when the two sides fetched with different interpreters or TLS libraries, when either
             side stopped partway, or when a build step failed

Both sides must fetch with the same client, or a difference could be the client's and not the
address's: `run` refuses an interpreter other than PYTHON, and records ssl's and httpx's versions.
The workflow `.github/workflows/shadow-fetch.yml` runs `run` and `measure` on the runner; the
research repository's `scripts/shadow-fetch.sh` starts it and runs `run` on the Mac at the same
time, then `compare`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import resource
import shlex
import signal
import ssl
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

PYTHON = "3.12.12"  # uv's managed CPython, on both sides (UV_PYTHON in the workflow and the driver)
TAIL_LINES = 40
DEFAULT_TIMEOUT = 1800  # seconds a single fetch may take before it is stopped
# A session id in a dashboard's URL differs on every visit; the rest of the URL, its fragment
# included, is the request (Montana's and South Dakota's fragments name each filter).
_SESSION = re.compile(r"(/sessions/)[^/?#]+|(sessionId=)[^&#]+|(sSessionID=)[^&#]*", re.IGNORECASE)
# The log fields kept and compared between the two sides.
ENTRY_FIELDS = ("url", "status", "sha256", "stored", "same_as", "user_agent", "bytes")
FRESHNESS_OK = (0, 3)  # `freshness` exits 3 when a source is overdue, which is a result, not a failure
# The verdicts that make `compare` exit 1: the runner was treated differently.
FINDINGS = ("RUNNER ONLY FAILED", "RUNNER MISSED REQUESTS", "TREATED DIFFERENTLY")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_sources(path: Path) -> list[list[str]]:
    """Each non-blank, non-comment line of the sources file, split as a shell would."""
    out = []
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(shlex.split(line))
    return out


def log_lines(root: Path) -> list[str]:
    log = root / "data" / "raw" / "fetch_log.jsonl"
    return log.read_text().splitlines() if log.exists() else []


def tail(text: str, n: int = TAIL_LINES) -> list[str]:
    return text.splitlines()[-n:]


def _text(b) -> str:
    return b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")


def fetch_one(root: Path, args: list[str], command: list[str], timeout: float) -> dict:
    """Run one fetch; what it exited with, how long it took and the log lines it added.

    The fetch runs in a process group of its own, and a fetch past its time is stopped with
    its whole group: `uv run` stopped alone leaves the fetch it started running, writing log
    lines the next source would be charged with."""
    before = len(log_lines(root))
    env = {**os.environ, "SNAP_PANEL_ROOT": str(root)}
    started = time.monotonic()
    timed_out = False
    proc = subprocess.Popen([*command, "fetch", *args], cwd=root, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        rc = None
        out, err = "", ""
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            try:
                out, err = proc.communicate(timeout=10)
                break
            except subprocess.TimeoutExpired:
                continue
    entries, unreadable = [], []
    for line in log_lines(root)[before:]:
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            unreadable.append(line[:200])
    return {
        "source": args[0],
        "args": args,
        "exit": rc,
        "timed_out": timed_out,
        "seconds": round(time.monotonic() - started, 1),
        "entries": [{k: e.get(k) for k in ENTRY_FIELDS} for e in entries],
        "unreadable_log_lines": unreadable,
        "stdout_tail": tail(_text(out)),
        "stderr_tail": tail(_text(err)),
    }


def client() -> dict:
    """What fetched: the interpreter, its TLS library and httpx, and the address it went out from."""
    import httpx

    info = {"python": sys.version.split()[0], "openssl": ssl.OPENSSL_VERSION, "httpx": httpx.__version__}
    try:
        info["egress"] = httpx.get("https://checkip.amazonaws.com", timeout=10).text.strip()
    except httpx.HTTPError as exc:
        info["egress"] = f"unknown ({type(exc).__name__})"
    return info


def cmd_run(a: argparse.Namespace) -> int:
    if sys.version.split()[0] != PYTHON and not a.any_python:
        print(f"shadow_fetch: this is Python {sys.version.split()[0]}; both sides must fetch with {PYTHON} "
              f"(set UV_PYTHON={PYTHON} and UV_PYTHON_PREFERENCE=only-managed)", file=sys.stderr)
        return 2
    root = Path(a.root).resolve()
    command = shlex.split(a.command)
    doc = {"label": a.label, "started": now(), "finished": None, "client": client(), "results": []}
    write_json(a.out, doc)
    for args in read_sources(Path(a.sources)):
        r = fetch_one(root, args, command, a.timeout)
        doc["results"].append(r)
        write_json(a.out, doc)  # after every source, so a run stopped partway leaves what it did
        state = "timeout" if r["timed_out"] else f"exit {r['exit']}"
        print(f"{' '.join(args):18} {state:9} {r['seconds']:7.1f}s  {len(r['entries'])} logged", flush=True)
    doc["finished"] = now()
    write_json(a.out, doc)
    return 0


def peak_rss_mb(usage: resource.struct_rusage) -> float:
    # ru_maxrss is kilobytes on Linux and bytes on macOS.
    kb = usage.ru_maxrss / 1024 if sys.platform == "darwin" else usage.ru_maxrss
    return round(kb / 1024, 1)


def measure_one(root: Path, args: list[str], command: list[str], ok: tuple[int, ...] = (0,)) -> dict:
    """Run one build step in a process of its own and read its peak memory from the child's usage.

    The peak is the largest single process's, not the sum of processes running at once (Utah's
    parse starts a Hyper server beside itself)."""
    env = {**os.environ, "SNAP_PANEL_ROOT": str(root)}
    probe = (
        "import json, resource, subprocess, sys;"
        "rc = subprocess.run(sys.argv[1:]).returncode;"
        "print(json.dumps({'rc': rc, 'usage': list(resource.getrusage(resource.RUSAGE_CHILDREN))}))"
    )
    started = time.monotonic()
    proc = subprocess.run([sys.executable, "-c", probe, *command, *args], cwd=root, env=env,
                          capture_output=True, text=True)
    seconds = round(time.monotonic() - started, 1)
    lines = proc.stdout.splitlines()
    report = json.loads(lines[-1]) if lines else {"rc": proc.returncode, "usage": None}
    usage = resource.struct_rusage(report["usage"]) if report["usage"] else None
    return {
        "step": " ".join(args),
        "exit": report["rc"],
        "ok": report["rc"] in ok,
        "seconds": seconds,
        "peak_rss_mb": peak_rss_mb(usage) if usage else None,
        "output_tail": tail("\n".join(lines[:-1]) + "\n" + proc.stderr),
    }


# The steps after the state parses, as scripts/refresh-site-data.sh runs them.
LATER_STEPS = [["parse", "popest"], ["parse", "fns-county"], ["parse", "abawd"], ["build"], ["site", "geo"], ["site", "data"]]


def build_steps(root: Path) -> list[list[str]]:
    """The steps scripts/refresh-site-data.sh runs, in its order but one at a time: FNA, each
    state, then LATER_STEPS. Freshness is added last, since it is what a hosted job would run."""
    notes = (root / "docs" / "site" / "state-notes.yaml").read_text()
    states = re.findall(r"^([a-z][a-z]):", notes, flags=re.MULTILINE)
    from snap_panel.site.data import NO_PAGE  # the panel states with no page, which have no note

    states += [s for s in NO_PAGE if s not in states]
    return [["parse", "fns"]] + [["parse", s] for s in states] + LATER_STEPS + [["freshness", "--markdown"]]


def machine() -> dict:
    info = {"cpus": os.cpu_count(), "platform": sys.platform}
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        info["mem_total_mb"] = round(int(meminfo.read_text().split()[1]) / 1024)
    return info


def cmd_measure(a: argparse.Namespace) -> int:
    root = Path(a.root).resolve()
    command = shlex.split(a.command)
    doc = {"label": a.label, "started": now(), "finished": None, "machine": machine(), "steps": []}
    for args in build_steps(root):
        ok = FRESHNESS_OK if args[0] == "freshness" else (0,)
        r = measure_one(root, args, command, ok)
        doc["steps"].append(r)
        write_json(a.out, doc)
        print(f"{r['step']:22} {'ok' if r['ok'] else 'FAILED':6} exit {r['exit']} {r['seconds']:7.1f}s "
              f"{r['peak_rss_mb']} MB", flush=True)
    doc["finished"] = now()
    write_json(a.out, doc)
    return 0


def normalize(url: str) -> str:
    return _SESSION.sub(lambda m: (m.group(1) or m.group(2) or m.group(3)) + "*", url)


def by_url(r: dict) -> dict[str, list[tuple]]:
    """Each request a fetch logged, by URL: how it was answered (status, agent) and what came back."""
    out: dict[str, list[tuple]] = defaultdict(list)
    for e in r["entries"]:
        out[normalize(e["url"])].append((e.get("status"), e.get("user_agent"), e.get("sha256"), e.get("bytes")))
    return {k: sorted(v, key=str) for k, v in out.items()}


def ok_run(r: dict) -> bool:
    return r["exit"] == 0 and not r["timed_out"]


def verdict(mac: dict | None, runner: dict | None) -> str:
    """One phrase for a source. The first three (FINDINGS) say the runner was treated differently:
    it failed, it made fewer requests (a fetcher that skips what it was refused, such as a
    Wayback capture, still exits 0), or a URL answered it with another status or only to another
    agent (the archiver's browser-agent retry after a 403 or 404 gets the same bytes)."""
    if mac is None or runner is None:
        return "only on one side"
    if ok_run(mac) and not ok_run(runner):
        return "RUNNER ONLY FAILED"
    if ok_run(runner) and not ok_run(mac):
        return "Mac only failed"
    if not ok_run(mac):
        return "both failed"
    m, r = by_url(mac), by_url(runner)
    m_count = Counter({u: len(v) for u, v in m.items()})
    r_count = Counter({u: len(v) for u, v in r.items()})
    if m_count - r_count:
        return "RUNNER MISSED REQUESTS"
    if any([x[:2] for x in m[u]] != [x[:2] for x in r[u]] for u in m):
        return "TREATED DIFFERENTLY"
    if r_count - m_count:
        return "extra requests on the runner"
    if any([x[2] for x in m[u]] != [x[2] for x in r[u]] for u in m):
        return "different bytes"
    return "same"


def compare(mac: dict, runner: dict) -> list[dict]:
    """A row per source, in the Mac's order, then any the runner alone has."""
    m = {r["source"]: r for r in mac["results"]}
    r = {x["source"]: x for x in runner["results"]}
    rows = []
    for src in list(m) + [s for s in r if s not in m]:
        a, b = m.get(src), r.get(src)
        row = {"source": src, "verdict": verdict(a, b), "mac": a, "runner": b}
        if a and b:
            ma, rb = by_url(a), by_url(b)
            row["only_mac"] = sorted(set(ma) - set(rb))
            row["only_runner"] = sorted(set(rb) - set(ma))
            row["differ"] = {u: (ma[u], rb[u]) for u in sorted(set(ma) & set(rb)) if ma[u] != rb[u]}
        rows.append(row)
    return rows


def _side(r: dict | None) -> str:
    if r is None:
        return "—"
    state = "timeout" if r["timed_out"] else f"exit {r['exit']}"
    stored = sum(1 for e in r["entries"] if e.get("stored"))
    return f"{state}, {r['seconds']:.0f}s, {len(r['entries'])} logged, {stored} stored"


def _answers(answers: list[tuple]) -> str:
    return "; ".join(f"{s} {'browser' if (a or '').startswith('Mozilla/') else 'project'} agent, "
                     f"{b} bytes, {(h or '')[:12]}" for s, a, h, b in answers)


def stacks_differ(mac: dict, runner: dict) -> list[str]:
    a, b = mac.get("client", {}), runner.get("client", {})
    return [k for k in ("python", "openssl", "httpx") if a.get(k) != b.get(k)]


def render(mac: dict, runner: dict, rows: list[dict]) -> str:
    counts = Counter(row["verdict"] for row in rows)
    out = [f"# Shadow run: {mac['label']} {mac['started']} and {runner['label']} {runner['started']}", ""]
    for side in (mac, runner):
        c = side.get("client", {})
        out.append(f"- {side['label']}: Python {c.get('python')}, {c.get('openssl')}, httpx {c.get('httpx')}, "
                   f"from {c.get('egress')}; finished {side.get('finished') or 'NOT (stopped partway)'}")
    differ = stacks_differ(mac, runner)
    if differ:
        out += ["", f"**THE TWO SIDES FETCHED WITH DIFFERENT CLIENTS ({', '.join(differ)}):** a difference "
                    "below may be the client's, not the address's."]
    out += ["", ", ".join(f"{v}: {n}" for v, n in counts.most_common()), "",
            f"| Source | Verdict | {mac['label']} | {runner['label']} |", "|---|---|---|---|"]
    for row in rows:
        out.append(f"| {row['source']} | {row['verdict']} | {_side(row['mac'])} | {_side(row['runner'])} |")
    for row in rows:
        if row["verdict"] == "same":
            continue
        out += ["", f"## {row['source']}: {row['verdict']}"]
        for key, title in (("only_mac", "Logged only on the Mac"), ("only_runner", "Logged only on the runner")):
            if row.get(key):
                out += [f"{title}:", *[f"- `{u}`" for u in row[key]]]
        if row.get("differ"):
            out.append("Answered differently at the same URL (status, agent, bytes, sha256):")
            for u, (m, r) in row["differ"].items():
                out += [f"- `{u}`", f"  - Mac: {_answers(m)}", f"  - runner: {_answers(r)}"]
        for side in ("mac", "runner"):
            r = row[side]
            if r and (not ok_run(r) or r.get("unreadable_log_lines")):
                out += [f"{side} output, last lines:", "```", *(r["stdout_tail"] + r["stderr_tail"])[-TAIL_LINES:],
                        *[f"(unreadable log line) {x}" for x in r.get("unreadable_log_lines", [])], "```"]
    return "\n".join(out) + "\n"


def render_build(build: dict) -> str:
    """The runner's build, step by step: whether it fits, and which step needs the most."""
    steps = build["steps"]
    m = build.get("machine", {})
    out = ["", f"# The build on the {build['label']}", ""]
    if not steps:
        return "\n".join(out + ["No step ran.", ""])
    failed = [s for s in steps if not s["ok"]]
    peak = max(steps, key=lambda s: s["peak_rss_mb"] or 0)
    out += [f"{m.get('cpus')} CPUs, {m.get('mem_total_mb')} MB. {len(steps)} steps, "
            f"{sum(s['seconds'] for s in steps) / 60:.1f} minutes in all, one at a time (the refresh script "
            f"runs six parsers at once); the most memory any one process took was {peak['peak_rss_mb']} MB "
            f"(`{peak['step']}`). "
            + (f"{len(failed)} failed: " + ", ".join(f"`{s['step']}`" for s in failed) + "." if failed else "None failed.")
            + ("" if build.get("finished") else " The build stopped partway."),
            "", "| Step | Exit | Seconds | Peak MB |", "|---|---|---|---|"]
    out += [f"| {s['step']} | {s['exit']}{'' if s['ok'] else ' FAILED'} | {s['seconds']:.0f} | {s['peak_rss_mb']} |"
            for s in steps]
    for s in failed:
        out += ["", f"`{s['step']}`, last lines:", "```", *s["output_tail"], "```"]
    return "\n".join(out) + "\n"


def cmd_compare(a: argparse.Namespace) -> int:
    mac, runner = json.loads(Path(a.mac).read_text()), json.loads(Path(a.runner).read_text())
    rows = compare(mac, runner)
    sys.stdout.write(render(mac, runner, rows))
    build_failed = False
    if a.build:
        build = json.loads(Path(a.build).read_text())
        sys.stdout.write(render_build(build))
        build_failed = not build["steps"] or not build.get("finished") or not all(s["ok"] for s in build["steps"])
    incomplete = not mac.get("finished") or not runner.get("finished")
    found = any(row["verdict"] in FINDINGS for row in rows)
    return 1 if found or build_failed or incomplete or stacks_differ(mac, runner) else 0


def write_json(path: str, doc: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1) + "\n")
    tmp.replace(p)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, func in (("run", cmd_run), ("measure", cmd_measure)):
        s = sub.add_parser(name)
        s.add_argument("--root", default=".", help="a panel checkout with data/raw populated")
        s.add_argument("--out", required=True)
        s.add_argument("--label", required=True)
        s.add_argument("--command", default="uv run --no-sync snap-panel", help="how to call the CLI")
        s.set_defaults(func=func)
        if name == "run":
            s.add_argument("--sources", default="scripts/shadow-fetch-sources.txt")
            s.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
            s.add_argument("--any-python", action="store_true", help="fetch with this interpreter (tests)")
    c = sub.add_parser("compare")
    c.add_argument("mac")
    c.add_argument("runner")
    c.add_argument("--build", help="the runner's `measure` output, reported after the fetches")
    c.set_defaults(func=cmd_compare)
    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
