"""scripts/shadow_fetch.py with a stand-in CLI: a script that, asked to fetch a made-up source,
appends lines to a scratch archive's fetch log, fails, hangs, leaves a child running or uses
memory as the source's name says. The comparison is checked on hand-written runs."""

import argparse
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "shadow_fetch.py"
_spec = importlib.util.spec_from_file_location("shadow_fetch", SCRIPT)
sf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sf)

FAKE = r'''
import json, os, subprocess, sys, time
from pathlib import Path
root = Path(os.environ["SNAP_PANEL_ROOT"])
assert Path.cwd().resolve() == root.resolve(), "run from the root it fetches into"
cmd, src = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
log = root / "data" / "raw" / "fetch_log.jsonl"
def entry(url, sha, stored=True):
    with log.open("a") as f:
        f.write(json.dumps({"source_id": src, "url": url, "status": 200, "sha256": sha, "stored": stored,
                            "same_as": None, "user_agent": "snap-county-panel/0.1", "bytes": 3,
                            "headers": {"x": "dropped"}}) + "\n")
if cmd == "fetch":
    if src == "good":
        entry("https://good.example/page", "aaa", stored=False)
        entry("https://good.example/file.pdf", "bbb")
        print("stored 1 of 2")
    elif src == "bad":
        entry("https://bad.example/page", "ccc")
        print("fetching bad")
        print("RuntimeError: the page layout changed", file=sys.stderr)
        sys.exit(1)
    elif src == "slow":
        print("waiting", flush=True)
        time.sleep(30)
    elif src == "orphan":
        # A child of the fetch, as `uv run` starts the real one, that writes after the fetch is stopped.
        subprocess.Popen([sys.executable, "-c",
            "import time, sys; time.sleep(2); open(sys.argv[1], 'a').write('{\"url\": \"late\"}\\n')", str(log)])
        time.sleep(30)
    elif src == "torn":
        entry("https://torn.example/a", "ddd")
        with log.open("a") as f:
            f.write('{"url": "https://torn.example/b", "sta\n')
    elif src == "flags":
        print(" ".join(sys.argv[2:]))
elif cmd == "parse" and src == "hungry":
    block = bytearray(80 * 1024 * 1024)
    block[::4096] = b"x" * len(block[::4096])
elif cmd == "parse" and src == "broken":
    print("ParseError: a moved header", file=sys.stderr)
    sys.exit(1)
elif cmd == "parse" and src == "three":
    sys.exit(3)
elif cmd == "freshness":
    print("| Source | Due |")
    sys.exit(3)
'''

CLIENT = {"python": "3.12.12", "openssl": "OpenSSL 3.5.5 27 Jan 2026", "httpx": "0.28.1", "egress": "192.0.2.1"}


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "panel"
    (r / "data" / "raw").mkdir(parents=True)
    (r / "data" / "raw" / "fetch_log.jsonl").write_text(json.dumps({"url": "https://old.example", "sha256": "old"}) + "\n")
    (r / "docs" / "site").mkdir(parents=True)
    (r / "docs" / "site" / "state-notes.yaml").write_text("# notes\naa: >\n  one\nbb: >\n  two\n")
    fake = tmp_path / "fake_cli.py"
    fake.write_text(FAKE)
    r.joinpath(".cmd").write_text(f"{sys.executable} {fake}")
    return r


@pytest.fixture(autouse=True)
def no_egress_lookup(monkeypatch):
    monkeypatch.setattr(sf, "client", lambda: dict(CLIENT))


def cmd(root):
    return root.joinpath(".cmd").read_text().split()


def test_a_fetch_reports_its_exit_time_and_only_the_log_lines_it_added(root):
    r = sf.fetch_one(root, ["good"], cmd(root), timeout=20)
    assert r["exit"] == 0 and r["timed_out"] is False
    assert [e["url"] for e in r["entries"]] == ["https://good.example/page", "https://good.example/file.pdf"]
    assert [e["stored"] for e in r["entries"]] == [False, True]
    assert "headers" not in r["entries"][0]
    assert r["stdout_tail"] == ["stored 1 of 2"]


def test_a_failed_fetch_keeps_its_lines_and_its_error(root):
    r = sf.fetch_one(root, ["bad"], cmd(root), timeout=20)
    assert r["exit"] == 1
    assert [e["url"] for e in r["entries"]] == ["https://bad.example/page"]
    assert r["stderr_tail"] == ["RuntimeError: the page layout changed"]


def test_a_fetch_that_runs_past_its_time_is_stopped_and_said_to(root):
    r = sf.fetch_one(root, ["slow"], cmd(root), timeout=1)
    assert r["timed_out"] is True and r["exit"] is None
    assert r["seconds"] < 10
    assert r["stdout_tail"] == ["waiting"]


def test_a_stopped_fetch_takes_its_children_with_it(root):
    r = sf.fetch_one(root, ["orphan"], cmd(root), timeout=1)
    assert r["timed_out"] is True
    time.sleep(3)  # the child would have written by now
    assert sf.log_lines(root)[-1] != '{"url": "late"}'


def test_a_torn_log_line_is_kept_aside_not_fatal(root):
    r = sf.fetch_one(root, ["torn"], cmd(root), timeout=20)
    assert [e["url"] for e in r["entries"]] == ["https://torn.example/a"]
    assert r["unreadable_log_lines"] == ['{"url": "https://torn.example/b", "sta']


def test_flags_reach_the_fetch(root):
    r = sf.fetch_one(root, ["flags", "--wayback"], cmd(root), timeout=20)
    assert r["source"] == "flags" and r["stdout_tail"] == ["flags --wayback"]


def run_main(root, tmp_path, lines, *extra):
    sources = tmp_path / "sources.txt"
    sources.write_text(lines)
    out = tmp_path / "out" / "mac.json"
    rc = sf.main(["run", "--root", str(root), "--sources", str(sources), "--out", str(out), "--label", "mac",
                  "--command", root.joinpath(".cmd").read_text(), *extra])
    return rc, out


def test_run_goes_on_past_a_failure_and_writes_every_source_and_its_client(root, tmp_path, monkeypatch):
    monkeypatch.setattr(sf, "PYTHON", sys.version.split()[0])
    rc, out = run_main(root, tmp_path, "# comment\ngood\n\nbad  # trailing comment\nflags --wayback\n")
    assert rc == 0
    doc = json.loads(out.read_text())
    assert doc["label"] == "mac" and doc["finished"] and doc["client"] == CLIENT
    assert [(r["source"], r["exit"]) for r in doc["results"]] == [("good", 0), ("bad", 1), ("flags", 0)]


def test_run_refuses_another_interpreter(root, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sf, "PYTHON", "0.0.0")
    rc, out = run_main(root, tmp_path, "good\n")
    assert rc == 2 and not out.exists()
    assert "must fetch with 0.0.0" in capsys.readouterr().err
    rc, out = run_main(root, tmp_path, "good\n", "--any-python")
    assert rc == 0


def test_run_writes_after_every_source_so_a_stopped_run_leaves_its_results(root, tmp_path, monkeypatch):
    monkeypatch.setattr(sf, "PYTHON", sys.version.split()[0])
    real = sf.fetch_one

    def stop_on_bad(root_, args, command, timeout):
        if args[0] == "bad":
            raise KeyboardInterrupt
        return real(root_, args, command, timeout)

    monkeypatch.setattr(sf, "fetch_one", stop_on_bad)
    with pytest.raises(KeyboardInterrupt):
        run_main(root, tmp_path, "good\nbad\n")
    doc = json.loads((tmp_path / "out" / "mac.json").read_text())
    assert [r["source"] for r in doc["results"]] == ["good"] and doc["finished"] is None


def test_build_steps_follow_the_refresh_script(root):
    steps = sf.build_steps(root)
    assert steps[0] == ["parse", "fns"]
    assert steps[1:4] == [["parse", "aa"], ["parse", "bb"], ["parse", "ga"]]  # Georgia has no note (NO_PAGE)
    assert steps[4:] == [["parse", "popest"], ["parse", "fns-county"], ["parse", "abawd"], ["build"], ["site", "geo"], ["site", "data"],
                         ["freshness", "--markdown"]]


def test_the_later_steps_are_the_refresh_scripts():
    script = (ROOT / "scripts" / "refresh-site-data.sh").read_text()
    after_states = script[script.index("uv run snap-panel parse {}"):]
    commands = re.findall(r"^\s*uv run snap-panel ([a-z -]+?)\s*(?:#.*)?$", after_states, flags=re.MULTILINE)
    assert [c.split() for c in commands] == sf.LATER_STEPS, "refresh-site-data.sh changed; change LATER_STEPS with it"


def test_a_step_reports_its_peak_memory(root):
    r = sf.measure_one(root, ["parse", "hungry"], cmd(root))
    assert r["ok"] and r["exit"] == 0
    assert 70 <= r["peak_rss_mb"] < 1000


def test_a_failed_step_is_not_ok_and_keeps_its_error(root):
    r = sf.measure_one(root, ["parse", "broken"], cmd(root))
    assert not r["ok"] and r["exit"] == 1
    assert "ParseError: a moved header" in r["output_tail"]


def test_only_freshness_may_exit_3(root, tmp_path, monkeypatch):
    monkeypatch.setattr(sf, "build_steps", lambda root: [["parse", "three"], ["parse", "broken"], ["freshness", "--markdown"]])
    out = tmp_path / "build.json"
    assert sf.main(["measure", "--root", str(root), "--out", str(out), "--label", "runner",
                    "--command", root.joinpath(".cmd").read_text()]) == 0
    doc = json.loads(out.read_text())
    assert [(s["step"], s["exit"], s["ok"]) for s in doc["steps"]] == [
        ("parse three", 3, False), ("parse broken", 1, False), ("freshness --markdown", 3, True)]
    assert doc["finished"]


# The comparison

AGENT = "snap-county-panel/0.1 (research archive; github.com/nathancrtr/snap-county-panel)"
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"


def side(label, *results, finished="2026-12-17T16:00:00+00:00", client=None):
    return {"label": label, "started": "2026-12-17T15:00:00+00:00", "finished": finished,
            "client": client or dict(CLIENT), "results": list(results)}


def res(source, exit=0, entries=(), timed_out=False):
    """entries: (url, sha) or (url, sha, status, agent)."""
    def entry(e):
        url, sha, status, agent = (*e, 200, AGENT) if len(e) == 2 else e
        return {"url": url, "sha256": sha, "status": status, "user_agent": agent, "bytes": 3, "stored": True}
    return {"source": source, "args": [source], "exit": exit, "timed_out": timed_out, "seconds": 3.0,
            "entries": [entry(e) for e in entries], "unreadable_log_lines": [],
            "stdout_tail": [f"{source} out"], "stderr_tail": [f"{source} err"]}


def test_session_ids_alone_are_ignored_and_fragments_are_kept():
    a = "https://dashboard.example/vizql/w/W/v/V/sessions/B43CAC5DBADB4A6DA/commands/x"
    b = "https://dashboard.example/vizql/w/W/v/V/sessions/0000FFFF/commands/x"
    assert sf.normalize(a) == sf.normalize(b)
    assert sf.normalize("https://x.example/f?sSessionID=abc&aid=1") == sf.normalize("https://x.example/f?sSessionID=&aid=1")
    assert sf.normalize("https://x.example/q#step=1&type=Benefits") != sf.normalize("https://x.example/q#step=2&type=Benefits")
    assert sf.normalize("https://x.example/a") != sf.normalize("https://x.example/b")


def test_two_sessions_of_the_same_requests_are_the_same():
    mac = res("mt", entries=[("https://t.example/vizql/sessions/AAA/commands/x#step=1", "1")])
    runner = res("mt", entries=[("https://t.example/vizql/sessions/BBB/commands/x#step=1", "1")])
    assert sf.verdict(mac, runner) == "same"


@pytest.mark.parametrize("mac, runner, expected", [
    (res("s", entries=[("u", "1")]), res("s", entries=[("u", "1")]), "same"),
    (res("s"), res("s", exit=1), "RUNNER ONLY FAILED"),
    (res("s"), res("s", timed_out=True, exit=None), "RUNNER ONLY FAILED"),
    (res("s", exit=1), res("s"), "Mac only failed"),
    (res("s", exit=1), res("s", exit=2), "both failed"),
    # A fetcher that skips what it was refused still exits 0: the runner made fewer requests.
    (res("s", entries=[("u", "1"), ("v", "2")]), res("s", entries=[("u", "1")]), "RUNNER MISSED REQUESTS"),
    (res("s", entries=[("u", "1"), ("u", "1")]), res("s", entries=[("u", "1")]), "RUNNER MISSED REQUESTS"),
    # The archiver's retry with the browser agent after a 403 or 404 gets the same bytes.
    (res("s", entries=[("u", "1", 200, AGENT)]), res("s", entries=[("u", "1", 200, BROWSER)]), "TREATED DIFFERENTLY"),
    (res("s", entries=[("u", "1", 200, AGENT)]), res("s", entries=[("u", "1", 206, AGENT)]), "TREATED DIFFERENTLY"),
    (res("s", entries=[("u", "1")]), res("s", entries=[("u", "1"), ("v", "2")]), "extra requests on the runner"),
    (res("s", entries=[("u", "1")]), res("s", entries=[("u", "2")]), "different bytes"),
])
def test_verdicts(mac, runner, expected):
    assert sf.verdict(mac, runner) == expected


def write(tmp_path, mac, runner, build=None):
    (tmp_path / "m.json").write_text(json.dumps(mac))
    (tmp_path / "r.json").write_text(json.dumps(runner))
    args = ["compare", str(tmp_path / "m.json"), str(tmp_path / "r.json")]
    if build is not None:
        (tmp_path / "b.json").write_text(json.dumps(build))
        args += ["--build", str(tmp_path / "b.json")]
    return args


def test_compare_lists_what_differs_and_keeps_sources_only_one_side_ran():
    mac = side("mac", res("a", entries=[("u", "1"), ("v", "1"), ("x", "1")]), res("b"))
    runner = side("runner", res("a", entries=[("u", "1"), ("v", "2"), ("w", "3")]), res("c"))
    rows = sf.compare(mac, runner)
    assert [(r["source"], r["verdict"]) for r in rows] == [("a", "RUNNER MISSED REQUESTS"), ("b", "only on one side"),
                                                           ("c", "only on one side")]
    assert rows[0]["only_runner"] == ["w"] and rows[0]["only_mac"] == ["x"] and list(rows[0]["differ"]) == ["v"]


@pytest.mark.parametrize("mac, runner, rc", [
    (res("a"), res("a", exit=1), 1),
    (res("a", entries=[("u", "1"), ("v", "1")]), res("a", entries=[("u", "1")]), 1),
    (res("a", entries=[("u", "1", 200, AGENT)]), res("a", entries=[("u", "1", 200, BROWSER)]), 1),
    (res("a", entries=[("u", "1")]), res("a", entries=[("u", "1"), ("v", "1")]), 0),
    (res("a", entries=[("u", "1")]), res("a", entries=[("u", "2")]), 0),
    (res("a", exit=1), res("a", exit=1), 0),
])
def test_compare_exits_1_only_where_the_runner_was_treated_differently(tmp_path, capsys, mac, runner, rc):
    assert sf.main(write(tmp_path, side("mac", mac), side("runner", runner))) == rc


def test_compare_shows_how_each_side_was_answered(tmp_path, capsys):
    sf.main(write(tmp_path, side("mac", res("a", entries=[("u", "1abc", 200, AGENT)])),
                  side("runner", res("a", entries=[("u", "1abc", 200, BROWSER)]))))
    out = capsys.readouterr().out
    assert "| a | TREATED DIFFERENTLY |" in out
    assert "Mac: 200 project agent, 3 bytes, 1abc" in out and "runner: 200 browser agent, 3 bytes, 1abc" in out


def test_compare_shows_a_failed_sides_output_and_skips_same_rows(tmp_path, capsys):
    assert sf.main(write(tmp_path, side("mac", res("a"), res("b")), side("runner", res("a"), res("b", exit=1)))) == 1
    out = capsys.readouterr().out
    assert "| Source | Verdict | mac | runner |" in out and "| b | RUNNER ONLY FAILED |" in out
    assert "runner output, last lines:" in out and "b err" in out
    assert "## a" not in out


def test_different_clients_fail_the_compare_and_say_so(tmp_path, capsys):
    other = {**CLIENT, "python": "3.14.4", "openssl": "OpenSSL 3.0.13 30 Jan 2024"}
    assert sf.main(write(tmp_path, side("mac", res("a")), side("runner", res("a"), client=other))) == 1
    out = capsys.readouterr().out
    assert "DIFFERENT CLIENTS (python, openssl)" in out and "from 192.0.2.1" in out


def test_a_side_that_stopped_partway_fails_the_compare(tmp_path, capsys):
    assert sf.main(write(tmp_path, side("mac", res("a")), side("runner", res("a"), finished=None))) == 1
    assert "NOT (stopped partway)" in capsys.readouterr().out


def build_doc(*steps, finished="2026-12-17T16:10:00+00:00"):
    return {"label": "runner", "finished": finished, "machine": {"cpus": 4, "mem_total_mb": 16000},
            "steps": [{"step": s, "exit": e, "ok": ok, "seconds": 60.0, "peak_rss_mb": mb, "output_tail": [f"{s} said"]}
                      for s, e, ok, mb in steps]}


def test_compare_reports_the_build_and_its_largest_step(tmp_path, capsys):
    b = build_doc(("parse ca", 0, True, 900.5), ("build", 0, True, 2100.0), ("freshness --markdown", 3, True, 300.0))
    assert sf.main(write(tmp_path, side("mac", res("a")), side("runner", res("a")), b)) == 0
    out = capsys.readouterr().out
    assert "4 CPUs, 16000 MB" in out and "3.0 minutes" in out
    assert "2100.0 MB (`build`)" in out and "None failed." in out
    assert "| freshness --markdown | 3 | 60 | 300.0 |" in out


def test_a_failed_build_step_fails_the_compare_and_shows_its_output(tmp_path, capsys):
    b = build_doc(("parse ut", 1, False, 500.0), ("build", 0, True, 100.0))
    assert sf.main(write(tmp_path, side("mac", res("a")), side("runner", res("a")), b)) == 1
    out = capsys.readouterr().out
    assert "1 failed: `parse ut`." in out and "| parse ut | 1 FAILED |" in out and "parse ut said" in out


@pytest.mark.parametrize("build", [build_doc(), build_doc(("parse fns", 0, True, 100.0), finished=None)])
def test_an_empty_or_stopped_build_fails_the_compare(tmp_path, capsys, build):
    assert sf.main(write(tmp_path, side("mac", res("a")), side("runner", res("a")), build)) == 1


# The list of fetches


def test_every_listed_fetch_is_a_command_the_cli_accepts(monkeypatch):
    from snap_panel import cli

    real = argparse.ArgumentParser.parse_args

    def parse_only(self, args=None, namespace=None):
        ns = real(self, args, namespace)
        ns.func = lambda a: 0
        return ns

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", parse_only)
    lines = sf.read_sources(ROOT / "scripts" / "shadow-fetch-sources.txt")
    assert len(lines) == 32
    for args in lines:
        assert cli.main(["fetch", *args]) == 0, args


def test_the_list_leaves_out_hand_imports_and_hand_fetches_and_forces_kentucky():
    lines = sf.read_sources(ROOT / "scripts" / "shadow-fetch-sources.txt")
    sources = {args[0] for args in lines}
    assert not sources & {"az", "mn", "me", "mi", "hi", "tn", "sc"}
    assert {"in", "tx", "ky", "id", "va", "ok", "fns"} <= sources
    assert ["ky", "--force"] in lines


def test_the_workflow_pins_the_interpreter_run_checks():
    wf = (ROOT / ".github" / "workflows" / "shadow-fetch.yml").read_text()
    assert f'UV_PYTHON: "{sf.PYTHON}"' in wf and "UV_PYTHON_PREFERENCE: only-managed" in wf
    assert "run-name: shadow-fetch ${{ inputs.label }} ${{ inputs.ref }}" in wf
