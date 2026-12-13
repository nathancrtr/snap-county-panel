"""The shadow run: the weekly fetches on a GitHub-hosted runner, beside the same fetches on the Mac.

Written 2026-12-13 to learn, before the weekly job moves to GitHub Actions (issue #7), whether
the state sites serve a runner's full fetch as they serve the Mac's: every request a fetcher
makes, the dashboards' sessions, the Wayback Machine's listings, the re-downloads a fetcher
makes to see whether a file changed. A probe of one request per source found Tennessee and
South Carolina refusing a runner; this measures the rest at real volume. Nothing here pushes:
each side fetches into its own clone of the archive at the pinned commit, which is thrown away.

    run      fetch each line of a sources file into ROOT's data/raw; write what each did as JSON
    measure  parse and build from ROOT's archive, one step at a time; write each step's time and
             peak memory as JSON (does the build fit on a runner?)
    compare  set the Mac's run and the runner's run side by side, as Markdown, with the runner's
             build after them; exits 1 when the runner failed a fetch the Mac did not, or a
             build step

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
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

TAIL_LINES = 40
DEFAULT_TIMEOUT = 1800  # seconds a single fetch may take before it is stopped
# A session id in a dashboard's URL differs on every visit; the rest of the URL is the request.
_SESSION = re.compile(r"(/sessions/)[^/?#]+|(sessionId=)[^&#]+|(sSessionID=)[^&#]*", re.IGNORECASE)
# The log fields compared between the two sides.
ENTRY_FIELDS = ("url", "status", "sha256", "stored", "same_as", "user_agent", "bytes")
FRESHNESS_OK = (0, 3)  # `freshness` exits 3 when a source is overdue, which is a result, not a failure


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


def fetch_one(root: Path, args: list[str], command: list[str], timeout: float) -> dict:
    """Run one fetch; what it exited with, how long it took and the log lines it added."""
    before = len(log_lines(root))
    env = {**os.environ, "SNAP_PANEL_ROOT": str(root)}
    started = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.run([*command, "fetch", *args], cwd=root, env=env, capture_output=True,
                              text=True, timeout=timeout)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = None
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    entries = [json.loads(line) for line in log_lines(root)[before:]]
    return {
        "source": args[0],
        "args": args,
        "exit": rc,
        "timed_out": timed_out,
        "seconds": round(time.monotonic() - started, 1),
        "entries": [{k: e.get(k) for k in ENTRY_FIELDS} for e in entries],
        "stdout_tail": tail(out),
        "stderr_tail": tail(err),
    }


def cmd_run(a: argparse.Namespace) -> int:
    root = Path(a.root).resolve()
    command = shlex.split(a.command)
    results = []
    started = now()
    for args in read_sources(Path(a.sources)):
        r = fetch_one(root, args, command, a.timeout)
        results.append(r)
        state = "timeout" if r["timed_out"] else f"exit {r['exit']}"
        print(f"{' '.join(args):18} {state:9} {r['seconds']:7.1f}s  {len(r['entries'])} logged", flush=True)
    write_json(a.out, {"label": a.label, "started": started, "finished": now(), "results": results})
    return 0


def peak_rss_mb(usage: resource.struct_rusage) -> float:
    # ru_maxrss is kilobytes on Linux and bytes on macOS.
    kb = usage.ru_maxrss / 1024 if sys.platform == "darwin" else usage.ru_maxrss
    return round(kb / 1024, 1)


def measure_one(root: Path, args: list[str], command: list[str], ok: tuple[int, ...] = (0,)) -> dict:
    """Run one build step in a process of its own and read its peak memory from the child's usage."""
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


def build_steps(root: Path) -> list[list[str]]:
    """The steps scripts/refresh-site-data.sh runs, in its order: FNA, each state, population,
    the waivers, the panel, then the page's data. Freshness is added last, since it is what a
    hosted job would run on the build."""
    notes = (root / "docs" / "site" / "state-notes.yaml").read_text()
    states = re.findall(r"^([a-z][a-z]):", notes, flags=re.MULTILINE)
    from snap_panel.site.data import NO_PAGE  # the panel states with no page, which have no note

    states += [s for s in NO_PAGE if s not in states]
    return ([["parse", "fns"]] + [["parse", s] for s in states]
            + [["parse", "popest"], ["parse", "abawd"], ["build"], ["site", "geo"], ["site", "data"],
               ["freshness", "--markdown"]])


def machine() -> dict:
    info = {"cpus": os.cpu_count(), "platform": sys.platform}
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        info["mem_total_mb"] = round(int(meminfo.read_text().split()[1]) / 1024)
    return info


def cmd_measure(a: argparse.Namespace) -> int:
    root = Path(a.root).resolve()
    command = shlex.split(a.command)
    steps = []
    started = now()
    for args in build_steps(root):
        ok = FRESHNESS_OK if args[0] == "freshness" else (0,)
        r = measure_one(root, args, command, ok)
        steps.append(r)
        print(f"{r['step']:22} {'ok' if r['ok'] else 'FAILED':6} exit {r['exit']} {r['seconds']:7.1f}s "
              f"{r['peak_rss_mb']} MB", flush=True)
    write_json(a.out, {"label": a.label, "started": started, "finished": now(), "machine": machine(),
                       "steps": steps})
    return 0


def normalize(url: str) -> str:
    return _SESSION.sub(lambda m: (m.group(1) or m.group(2) or m.group(3)) + "*", url.split("#", 1)[0])


def verdict(mac: dict | None, runner: dict | None) -> str:
    """One phrase for a source: the runner failing where the Mac did not is the finding that counts."""
    if mac is None or runner is None:
        return "only on one side"
    mac_ok = mac["exit"] == 0 and not mac["timed_out"]
    run_ok = runner["exit"] == 0 and not runner["timed_out"]
    if mac_ok and not run_ok:
        return "RUNNER ONLY FAILED"
    if run_ok and not mac_ok:
        return "Mac only failed"
    if not mac_ok:
        return "both failed"
    m = Counter(normalize(e["url"]) for e in mac["entries"])
    r = Counter(normalize(e["url"]) for e in runner["entries"])
    if m != r:
        return "different requests"
    if url_bytes(mac) != url_bytes(runner):
        return "different bytes"
    return "same"


def url_bytes(r: dict) -> dict[str, list]:
    out: dict[str, list] = defaultdict(list)
    for e in r["entries"]:
        out[normalize(e["url"])].append(e["sha256"])
    return {k: sorted(v, key=str) for k, v in out.items()}


def compare(mac: dict, runner: dict) -> list[dict]:
    """A row per source, in the Mac's order, then any the runner alone has."""
    m = {r["source"]: r for r in mac["results"]}
    r = {x["source"]: x for x in runner["results"]}
    rows = []
    for src in list(m) + [s for s in r if s not in m]:
        a, b = m.get(src), r.get(src)
        row = {"source": src, "verdict": verdict(a, b), "mac": a, "runner": b}
        if a and b:
            ma, rb = url_bytes(a), url_bytes(b)
            row["only_mac"] = sorted(set(ma) - set(rb))
            row["only_runner"] = sorted(set(rb) - set(ma))
            row["bytes_differ"] = sorted(u for u in set(ma) & set(rb) if ma[u] != rb[u])
        rows.append(row)
    return rows


def _side(r: dict | None) -> str:
    if r is None:
        return "—"
    state = "timeout" if r["timed_out"] else f"exit {r['exit']}"
    stored = sum(1 for e in r["entries"] if e.get("stored"))
    return f"{state}, {r['seconds']:.0f}s, {len(r['entries'])} logged, {stored} stored"


def render(mac: dict, runner: dict, rows: list[dict]) -> str:
    counts = Counter(row["verdict"] for row in rows)
    out = [f"# Shadow run: {mac['label']} {mac['started']} and {runner['label']} {runner['started']}", "",
           ", ".join(f"{v}: {n}" for v, n in counts.most_common()), "",
           "| Source | Verdict | Mac | Runner |", "|---|---|---|---|"]
    for row in rows:
        out.append(f"| {row['source']} | {row['verdict']} | {_side(row['mac'])} | {_side(row['runner'])} |")
    for row in rows:
        if row["verdict"] == "same":
            continue
        out += ["", f"## {row['source']}: {row['verdict']}"]
        for key, title in (("only_mac", "Logged only on the Mac"), ("only_runner", "Logged only on the runner"),
                           ("bytes_differ", "Different bytes at the same URL")):
            if row.get(key):
                out += [f"{title}:", *[f"- `{u}`" for u in row[key]]]
        for side in ("mac", "runner"):
            r = row[side]
            if r and (r["exit"] != 0 or r["timed_out"]):
                out += [f"{side} output, last lines:", "```", *(r["stdout_tail"] + r["stderr_tail"])[-TAIL_LINES:], "```"]
    return "\n".join(out) + "\n"


def render_build(build: dict) -> str:
    """The runner's build, step by step: whether it fits, and which step needs the most."""
    steps = build["steps"]
    failed = [s for s in steps if not s["ok"]]
    peak = max(steps, key=lambda s: s["peak_rss_mb"] or 0)
    m = build.get("machine", {})
    out = ["", f"# The build on the {build['label']}", "",
           f"{m.get('cpus')} CPUs, {m.get('mem_total_mb')} MB. {len(steps)} steps, "
           f"{sum(s['seconds'] for s in steps) / 60:.1f} minutes in all, one at a time; "
           f"the most memory any step took was {peak['peak_rss_mb']} MB (`{peak['step']}`). "
           + (f"{len(failed)} failed: " + ", ".join(f"`{s['step']}`" for s in failed) + "." if failed else "None failed."),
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
        build_failed = not all(s["ok"] for s in build["steps"])
    return 1 if build_failed or any(row["verdict"] == "RUNNER ONLY FAILED" for row in rows) else 0


def write_json(path: str, doc: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, indent=1) + "\n")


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
    c = sub.add_parser("compare")
    c.add_argument("mac")
    c.add_argument("runner")
    c.add_argument("--build", help="the runner's `measure` output, reported after the fetches")
    c.set_defaults(func=cmd_compare)
    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
