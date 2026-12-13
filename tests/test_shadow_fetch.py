"""scripts/shadow_fetch.py with a stand-in CLI: a script that, asked to fetch a made-up source,
appends lines to a scratch archive's fetch log, fails, hangs or uses memory as the source's name
says. The comparison is checked on hand-written runs."""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "shadow_fetch.py"
_spec = importlib.util.spec_from_file_location("shadow_fetch", SCRIPT)
sf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sf)

FAKE = r'''
import json, os, sys, time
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
    elif src == "flags":
        print(" ".join(sys.argv[2:]))
elif cmd == "parse" and src == "hungry":
    block = bytearray(80 * 1024 * 1024)
    block[::4096] = b"x" * len(block[::4096])
elif cmd == "parse" and src == "broken":
    print("ParseError: a moved header", file=sys.stderr)
    sys.exit(1)
elif cmd == "freshness":
    print("| Source | Due |")
    sys.exit(3)
'''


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


def test_flags_reach_the_fetch(root):
    r = sf.fetch_one(root, ["flags", "--wayback"], cmd(root), timeout=20)
    assert r["source"] == "flags" and r["stdout_tail"] == ["flags --wayback"]


def test_run_goes_on_past_a_failure_and_writes_every_source(root, tmp_path):
    sources = tmp_path / "sources.txt"
    sources.write_text("# comment\ngood\n\nbad  # trailing comment\nflags --wayback\n")
    out = tmp_path / "out" / "mac.json"
    assert sf.main(["run", "--root", str(root), "--sources", str(sources), "--out", str(out), "--label", "mac",
                    "--command", root.joinpath(".cmd").read_text()]) == 0
    doc = json.loads(out.read_text())
    assert doc["label"] == "mac"
    assert [(r["source"], r["exit"]) for r in doc["results"]] == [("good", 0), ("bad", 1), ("flags", 0)]


def test_build_steps_follow_the_refresh_script(root):
    steps = sf.build_steps(root)
    assert steps[0] == ["parse", "fns"]
    assert steps[1:4] == [["parse", "aa"], ["parse", "bb"], ["parse", "ga"]]  # Georgia has no note (NO_PAGE)
    assert steps[4:] == [["parse", "popest"], ["parse", "abawd"], ["build"], ["site", "geo"], ["site", "data"],
                         ["freshness", "--markdown"]]


def test_build_steps_match_the_refresh_script_text():
    script = (ROOT / "scripts" / "refresh-site-data.sh").read_text()
    order = [script.index(f"uv run snap-panel {s}") for s in ("parse fns", "parse {}", "parse popest",
                                                                "parse abawd", "build", "site geo", "site data")]
    assert order == sorted(order), "refresh-site-data.sh changed its order; change build_steps with it"
    assert "state-notes.yaml" in script and "NO_PAGE" in script


def test_a_step_reports_its_peak_memory(root):
    r = sf.measure_one(root, ["parse", "hungry"], cmd(root))
    assert r["ok"] and r["exit"] == 0
    assert 70 <= r["peak_rss_mb"] < 1000


def test_a_failed_step_is_not_ok_and_keeps_its_error(root):
    r = sf.measure_one(root, ["parse", "broken"], cmd(root))
    assert not r["ok"] and r["exit"] == 1
    assert "ParseError: a moved header" in r["output_tail"]


def test_freshness_finding_a_source_overdue_is_ok(root, tmp_path, monkeypatch):
    monkeypatch.setattr(sf, "build_steps", lambda root: [["parse", "broken"], ["freshness", "--markdown"]])
    out = tmp_path / "build.json"
    assert sf.main(["measure", "--root", str(root), "--out", str(out), "--label", "runner",
                    "--command", root.joinpath(".cmd").read_text()]) == 0
    steps = json.loads(out.read_text())["steps"]
    assert [(s["step"], s["exit"], s["ok"]) for s in steps] == [("parse broken", 1, False),
                                                              ("freshness --markdown", 3, True)]


# The comparison


def side(label, *results):
    return {"label": label, "started": "2026-12-17T15:00:00+00:00", "results": list(results)}


def res(source, exit=0, entries=(), timed_out=False):
    return {"source": source, "args": [source], "exit": exit, "timed_out": timed_out, "seconds": 3.0,
            "entries": [{"url": u, "sha256": s, "stored": True} for u, s in entries],
            "stdout_tail": [f"{source} out"], "stderr_tail": [f"{source} err"]}


def test_session_ids_do_not_make_requests_differ():
    a = "https://dashboard.example/vizql/w/W/v/V/sessions/B43CAC5DBADB4A6DA/commands/x"
    b = "https://dashboard.example/vizql/w/W/v/V/sessions/0000FFFF/commands/x"
    assert sf.normalize(a) == sf.normalize(b)
    assert sf.normalize("https://x.example/f?sSessionID=abc&aid=1") == sf.normalize("https://x.example/f?sSessionID=&aid=1")
    assert sf.normalize("https://x.example/q#table=T") == "https://x.example/q"
    assert sf.normalize("https://x.example/a") != sf.normalize("https://x.example/b")


@pytest.mark.parametrize("mac, runner, expected", [
    (res("s", entries=[("u", "1")]), res("s", entries=[("u", "1")]), "same"),
    (res("s"), res("s", exit=1), "RUNNER ONLY FAILED"),
    (res("s"), res("s", timed_out=True, exit=None), "RUNNER ONLY FAILED"),
    (res("s", exit=1), res("s"), "Mac only failed"),
    (res("s", exit=1), res("s", exit=2), "both failed"),
    (res("s", entries=[("u", "1")]), res("s", entries=[("u", "1"), ("v", "2")]), "different requests"),
    (res("s", entries=[("u", "1"), ("u", "1")]), res("s", entries=[("u", "1")]), "different requests"),
    (res("s", entries=[("u", "1")]), res("s", entries=[("u", "2")]), "different bytes"),
])
def test_verdicts(mac, runner, expected):
    assert sf.verdict(mac, runner) == expected


def test_compare_lists_what_differs_and_keeps_sources_only_one_side_ran():
    mac = side("mac", res("a", entries=[("u", "1"), ("v", "1")]), res("b"))
    runner = side("runner", res("a", entries=[("u", "1"), ("v", "2"), ("w", "3")]), res("c"))
    rows = sf.compare(mac, runner)
    assert [(r["source"], r["verdict"]) for r in rows] == [("a", "different requests"), ("b", "only on one side"),
                                                           ("c", "only on one side")]
    assert rows[0]["only_runner"] == ["w"] and rows[0]["only_mac"] == [] and rows[0]["bytes_differ"] == ["v"]


def test_compare_exits_1_on_a_runner_only_failure_and_shows_its_output(tmp_path, capsys):
    (tmp_path / "m.json").write_text(json.dumps(side("mac", res("a"), res("b"))))
    (tmp_path / "r.json").write_text(json.dumps(side("runner", res("a"), res("b", exit=1))))
    assert sf.main(["compare", str(tmp_path / "m.json"), str(tmp_path / "r.json")]) == 1
    out = capsys.readouterr().out
    assert "| b | RUNNER ONLY FAILED |" in out
    assert "runner output, last lines:" in out and "b err" in out
    assert "## a" not in out


def test_compare_exits_0_when_the_runner_failed_nowhere_the_mac_did_not(tmp_path, capsys):
    (tmp_path / "m.json").write_text(json.dumps(side("mac", res("a", exit=1))))
    (tmp_path / "r.json").write_text(json.dumps(side("runner", res("a", exit=1))))
    assert sf.main(["compare", str(tmp_path / "m.json"), str(tmp_path / "r.json")]) == 0


def build_doc(*steps):
    return {"label": "runner", "machine": {"cpus": 4, "mem_total_mb": 16000},
            "steps": [{"step": s, "exit": e, "ok": ok, "seconds": 60.0, "peak_rss_mb": mb, "output_tail": [f"{s} said"]}
                      for s, e, ok, mb in steps]}


def test_compare_reports_the_build_and_its_largest_step(tmp_path, capsys):
    (tmp_path / "m.json").write_text(json.dumps(side("mac", res("a"))))
    (tmp_path / "r.json").write_text(json.dumps(side("runner", res("a"))))
    (tmp_path / "b.json").write_text(json.dumps(build_doc(("parse ca", 0, True, 900.5), ("build", 0, True, 2100.0),
                                                          ("freshness --markdown", 3, True, 300.0))))
    assert sf.main(["compare", str(tmp_path / "m.json"), str(tmp_path / "r.json"), "--build", str(tmp_path / "b.json")]) == 0
    out = capsys.readouterr().out
    assert "4 CPUs, 16000 MB" in out and "3.0 minutes" in out
    assert "2100.0 MB (`build`)" in out and "None failed." in out
    assert "| freshness --markdown | 3 | 60 | 300.0 |" in out


def test_a_failed_build_step_fails_the_compare_and_shows_its_output(tmp_path, capsys):
    (tmp_path / "m.json").write_text(json.dumps(side("mac", res("a"))))
    (tmp_path / "r.json").write_text(json.dumps(side("runner", res("a"))))
    (tmp_path / "b.json").write_text(json.dumps(build_doc(("parse ut", 1, False, 500.0), ("build", 0, True, 100.0))))
    assert sf.main(["compare", str(tmp_path / "m.json"), str(tmp_path / "r.json"), "--build", str(tmp_path / "b.json")]) == 1
    out = capsys.readouterr().out
    assert "1 failed: `parse ut`." in out and "| parse ut | 1 FAILED |" in out and "parse ut said" in out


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


def test_the_list_leaves_out_hand_imports_and_hand_fetches():
    sources = {args[0] for args in sf.read_sources(ROOT / "scripts" / "shadow-fetch-sources.txt")}
    assert not sources & {"az", "mn", "me", "mi", "hi", "tn", "sc"}
    assert {"in", "tx", "ky", "id", "va", "ok", "fns"} <= sources
