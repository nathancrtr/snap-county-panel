"""Where the page's links to files of the checkout go (site/links.js), run under Node, since
the module is the browser's. The expected addresses are written by hand, and each escaped
path is read back with the standard library, so a test passes only when the address names
the file as stored (docs/site/design.md, *Links out of the page*)."""

import json
import re
import shutil
import subprocess
from urllib.parse import unquote

import pytest

from snap_panel.paths import REPO_ROOT

LINKS_JS = REPO_ROOT / "site" / "links.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run site/links.js")

ARCHIVE = "https://github.com/nathancrtr/snap-county-panel-archive/blob/bc0f5ea6a52e4ce3b0873c4fce49b7eef9e649fb/"
CODE = "https://github.com/nathancrtr/snap-county-panel/blob/3547cb3d1e0f8a9b2c4d6e8f0a1b3c5d7e9f1a2b/"
LINKS = {"archive": ARCHIVE, "code": CODE, "archive_note": "The archive opens with the first release."}
DEPLOYED = {"archive": False, "code": False}
CHECKOUT = {"archive": True, "code": True}


def js(expr: str):
    """The value of a JavaScript expression over the module, imported as `l`."""
    script = (f"import * as l from {json.dumps(LINKS_JS.as_uri())};\n"
              f"process.stdout.write(JSON.stringify(await ({expr})));")
    # A probe that never gives up would hang the suite; 30 seconds is far past any limit here.
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def href(path: str, links=LINKS, local=DEPLOYED):
    return js(f"l.repoHref({json.dumps(path)}, {json.dumps(links)}, {json.dumps(local)})")


def test_a_deployed_page_links_the_archive_and_the_methods_at_the_build_s_commits():
    assert href("data/raw/ny/2026-12-03/dq6j-8u8z.csv") == ARCHIVE + "ny/2026-12-03/dq6j-8u8z.csv"
    assert href("docs/methods.md") == CODE + "docs/methods.md"
    # The commit is the manifest's: another build's links name its own.
    other = {**LINKS, "archive": ARCHIVE.replace("bc0f5ea6", "0123abcd")}
    assert href("data/raw/sc/2026-12-03/a.pdf", other) == ARCHIVE.replace("bc0f5ea6", "0123abcd") + "sc/2026-12-03/a.pdf"


def test_a_deployed_page_renders_no_link_into_the_checkout():
    paths = ["data/raw/ca/2026-12-03/CF256 May 2024 and Ongoing.xlsx", "data/raw/fns/2026-12-03/snap-zip-fy69tocurrent-11.zip",
             "docs/methods.md"]
    for p in paths:
        h = href(p)
        assert h.startswith("https://github.com/") and not h.startswith("../"), h
    # With no GitHub address in the build (a build outside git, or an archive commit that does not
    # hold the files), there is no link at all rather than one to nowhere.
    for p in paths:
        assert href(p, {"archive": None, "code": None, "archive_note": None}) is None


def test_served_from_a_checkout_the_page_links_the_local_copy():
    assert href("data/raw/ny/2026-12-03/dq6j-8u8z.csv", local=CHECKOUT) == "../data/raw/ny/2026-12-03/dq6j-8u8z.csv"
    assert href("docs/methods.md", local=CHECKOUT) == "../docs/methods.md"
    # Each answers for itself: a clone without the archive links the archive on GitHub.
    assert href("data/raw/ny/2026-12-03/dq6j-8u8z.csv", local={"archive": False, "code": True}) == ARCHIVE + "ny/2026-12-03/dq6j-8u8z.csv"
    assert href("docs/methods.md", local={"archive": False, "code": True}) == "../docs/methods.md"


@pytest.mark.parametrize("name, escaped", [
    # The two kinds of odd name the fetch log holds: spaces (California's workbooks) and "=" (one Texas workbook).
    ("CF256 May 2024 and Ongoing.xlsx", "CF256%20May%202024%20and%20Ongoing.xlsx"),
    ("20250901213146_snap-cases-eligible-ind-by=county-june-2025.xls", "20250901213146_snap-cases-eligible-ind-by%3Dcounty-june-2025.xls"),
    # And what a name could hold that would cut or change the address unescaped.
    ("a #1 ?b&c=100% +d.pdf", "a%20%231%20%3Fb%26c%3D100%25%20%2Bd.pdf"),
    ("Año fiscal.xlsx", "A%C3%B1o%20fiscal.xlsx"),
])
def test_an_odd_file_name_is_escaped_part_by_part(name, escaped):
    for local, base in ((DEPLOYED, ARCHIVE), (CHECKOUT, "../data/raw/")):
        h = href(f"data/raw/tx/2025-09-01/{name}", local=local)
        assert h == f"{base}tx/2025-09-01/{escaped}"
        # The slashes stay; read back, the address names the stored file.
        assert unquote(h.removeprefix(base)) == f"tx/2025-09-01/{name}"


def test_the_archive_line_is_printed_only_where_archive_links_go_to_github():
    note = LINKS["archive_note"]
    assert js(f"l.archiveNote({json.dumps(LINKS)}, {json.dumps(DEPLOYED)})") == note
    assert js(f"l.archiveNote({json.dumps(LINKS)}, {json.dumps(CHECKOUT)})") is None
    assert js(f"l.archiveNote({json.dumps({**LINKS, 'archive': None})}, {json.dumps(DEPLOYED)})") is None
    # At the release the build gives no line, and the page prints none.
    assert js(f"l.archiveNote({json.dumps({**LINKS, 'archive_note': None})}, {json.dumps(DEPLOYED)})") is None


# A fake fetch: each address answers as `answers` says, a status with a content type, "throw"
# (a network error) or "hang" (never answers, whatever the signal says). It refuses anything
# but the request the probe should make.
FAKE = """(answers, asked) => async (url, init) => {
  asked.push(url);
  if (init.method !== "HEAD") throw new Error("not a HEAD request");
  if (init.cache !== "no-store") throw new Error("a cached answer would do");
  if (!(init.signal instanceof AbortSignal)) throw new Error("no time limit");
  const a = answers[url];
  if (a === "throw") throw new TypeError("network");
  if (a === "hang") return new Promise(() => {});
  return { ok: a[0] >= 200 && a[0] < 300, status: a[0], headers: new Headers({ "content-type": a[1] }) };
}"""
OCTET, MD, HTML = "application/octet-stream", "text/markdown", "text/html; charset=utf-8"


def probe(answers, ms=None):
    """localCopies' answer over the fake, with how long it took in milliseconds."""
    arg = "" if ms is None else f", {ms}"
    return js(f"""(async () => {{ const asked = []; const t = performance.now();
      const got = await l.localCopies(({FAKE})({json.dumps(answers)}, asked){arg});
      return {{ got, ms: performance.now() - t, asked }}; }})()""")


def both(a, c):
    return {"../data/raw/fetch_log.jsonl": a, "../docs/methods.md": c}


def test_the_local_copies_are_those_that_answer_200_with_a_file():
    # Python's server, serving a checkout, answers with the files' own types.
    assert probe(both([200, OCTET], [200, MD]))["got"] == CHECKOUT
    # The deploy, or a checkout served without its archive.
    assert probe(both([404, "text/plain"], [404, "text/plain"]))["got"] == DEPLOYED
    assert probe(both("throw", [200, MD]))["got"] == {"archive": False, "code": True}
    # A server that refuses HEAD, or forbids the address, has no copy to offer.
    assert probe(both([405, "text/plain"], [403, "text/plain"]))["got"] == DEPLOYED
    # Another success than 200 (a 204 with nothing in it) is no copy either.
    assert probe(both([204, OCTET], [204, MD]))["got"] == DEPLOYED


def test_a_server_that_answers_every_address_with_the_page_has_no_local_copy():
    # A single-page fallback answers 200 with index.html for an address it does not hold; every
    # source link would then lead back to the page.
    assert probe(both([200, HTML], [200, "TEXT/HTML"]))["got"] == DEPLOYED


def test_a_probe_that_never_answers_gives_up_and_links_github():
    r = probe(both("hang", "hang"), ms=200)
    assert r["got"] == DEPLOYED
    assert 150 < r["ms"] < 1500, r["ms"]
    # The default limit is a second and a half.
    assert js("l.PROBE_MS") == 1500


def plan(links, answers=None):
    """linkPlan's choice for a page with `links` from its manifest, and the addresses asked."""
    return js(f"""(async () => {{ const asked = [];
      const probe = l.once(() => l.localCopies(({FAKE})({json.dumps(answers or {})}, asked)));
      const p = await l.linkPlan({json.dumps(links)}, probe);
      return {{ local: p.local, archive: p.href("data/raw/ny/2026-12-03/dq6j-8u8z.csv"), methods: p.href("docs/methods.md"),
               note: p.note(), asked }}; }})()""")


def test_the_deploy_asks_for_nothing_and_links_github():
    # The deploy's copy of the manifest says so; the fake would answer "here" if it were asked.
    p = plan({**LINKS, "deployed": True}, both([200, OCTET], [200, MD]))
    assert p == {"local": DEPLOYED, "archive": ARCHIVE + "ny/2026-12-03/dq6j-8u8z.csv", "methods": CODE + "docs/methods.md",
                 "note": LINKS["archive_note"], "asked": []}


def test_a_checkout_asks_once_and_links_what_answers():
    p = plan(LINKS, both([200, OCTET], [200, MD]))
    assert p == {"local": CHECKOUT, "archive": "../data/raw/ny/2026-12-03/dq6j-8u8z.csv", "methods": "../docs/methods.md",
                 "note": None, "asked": ["../data/raw/fetch_log.jsonl", "../docs/methods.md"]}
    # Served by a fallback that answers everything with the page, it links GitHub and says so.
    p = plan(LINKS, both([200, HTML], [200, HTML]))
    assert (p["archive"], p["methods"], p["note"]) == (ARCHIVE + "ny/2026-12-03/dq6j-8u8z.csv", CODE + "docs/methods.md", LINKS["archive_note"])
    # No manifest at all: the probe still decides, and nothing links where nothing answers.
    p = plan(None, both([404, "text/plain"], [404, "text/plain"]))
    assert (p["archive"], p["methods"], p["note"]) == (None, None, None)


def test_the_probe_runs_once_however_often_it_is_asked_for():
    assert js("""(async () => { let n = 0; const f = l.once(async () => ++n);
      await f(); await f(); await l.linkPlan(null, f); return n; })()""") == 1


def test_no_module_links_into_the_checkout_but_through_links_js():
    # The deploy holds site/ and data/site/ only, so any other path up out of site/ is dead there.
    for f in sorted((REPO_ROOT / "site").glob("*.js")) + [REPO_ROOT / "site" / "index.html"]:
        if f.name == "links.js":
            continue
        ups = re.findall(r"""["'`]\.\./([^"'`$]*)""", f.read_text(encoding="utf-8"))
        assert all(u.startswith("data/site/") for u in ups), (f.name, ups)


def test_app_js_takes_every_link_out_of_the_checkout_from_the_plan():
    # app.js needs a browser to run, so its part is read here and checked by rendering
    # (docs/site/design.md, *Checking a render*). It hands the manifest's links to linkPlan
    # before each view is built, links an archived file and the methods only through the plan,
    # and prints the archive's line in the three places a source link first appears.
    app = (REPO_ROOT / "site" / "app.js").read_text(encoding="utf-8")
    assert re.search(r"const plan = await linkPlan\(manifest\?\.links \?\? null, probe\);", app)
    assert re.search(r"\blinking = plan;", app)
    assert re.search(r"const archived = \(path\) => linking\.href\(path\);", app)
    assert re.search(r"methods: linking\.href\(METHODS\)", app)
    assert "repoHref" not in app and "localCopies()" in app.split("const probe = once(")[1].split("\n")[0]
    # The country chart on the home page, a state's month table and a county's.
    for fn in ("function buildHome(", "function monthsSection(", "function buildUnit("):
        body = app.split(fn)[1].split("\nfunction ")[0]
        assert "archiveLine()" in body, fn
