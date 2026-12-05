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
CODE = "https://github.com/nathancrtr/snap-county-panel/blob/1ab7181c79f00bbbdb23b78e10419adb838c3f1b/"
LINKS = {"archive": ARCHIVE, "code": CODE, "archive_note": "The archive opens with the first release."}
DEPLOYED = {"archive": False, "code": False}
CHECKOUT = {"archive": True, "code": True}


def js(expr: str):
    """The value of a JavaScript expression over the module, imported as `l`."""
    script = (f"import * as l from {json.dumps(LINKS_JS.as_uri())};\n"
              f"process.stdout.write(JSON.stringify(await ({expr})));")
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def href(path: str, links=LINKS, local=DEPLOYED):
    return js(f"l.repoHref({json.dumps(path)}, {json.dumps(links)}, {json.dumps(local)})")


def test_a_deployed_page_links_the_archive_on_github_at_the_build_s_commit():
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


def test_the_local_copies_are_those_that_answer_a_head_request():
    fake = """(answers) => async (url, init) => {
      if (init.method !== "HEAD") throw new Error("not a HEAD request");
      const a = answers[url];
      if (a === "throw") throw new TypeError("network");
      return { ok: a === 200, status: a };
    }"""
    probe = lambda answers: js(f"l.localCopies(({fake})({json.dumps(answers)}))")
    assert probe({"../data/raw/fetch_log.jsonl": 200, "../docs/methods.md": 200}) == CHECKOUT
    assert probe({"../data/raw/fetch_log.jsonl": 404, "../docs/methods.md": 404}) == DEPLOYED
    assert probe({"../data/raw/fetch_log.jsonl": "throw", "../docs/methods.md": 200}) == {"archive": False, "code": True}


def test_no_module_links_into_the_checkout_but_through_links_js():
    # The deploy holds site/ and data/site/ only, so any other path up out of site/ is dead there.
    for f in sorted((REPO_ROOT / "site").glob("*.js")) + [REPO_ROOT / "site" / "index.html"]:
        if f.name == "links.js":
            continue
        ups = re.findall(r"""["'`]\.\./([^"'`$]*)""", f.read_text(encoding="utf-8"))
        assert all(u.startswith("data/site/") for u in ups), (f.name, ups)
