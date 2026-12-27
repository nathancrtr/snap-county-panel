"""The page's addresses (site/route.js), run under Node, since the module is the browser's:
which view an address names, and which state's notes a notes address shows. The notes here
are a hand-made stand-in for notes.json with two states, so the test needs no built panel."""

import json
import shutil
import subprocess

import pytest

from snap_panel.paths import REPO_ROOT

ROUTE_JS = REPO_ROOT / "site" / "route.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run site/route.js")

NOTES = {"general": [{"id": "fna-revisions"}], "states": [{"anchor": "az", "name": "Arizona"}, {"anchor": "ca", "name": "California"}]}


def js(expr: str):
    """The value of a JavaScript expression over the module, imported as `r`; a thrown error is
    {"throws": its message}."""
    script = (f"import * as r from {json.dumps(ROUTE_JS.as_uri())};\n"
              f"let v; try {{ v = {expr}; }} catch (e) {{ v = {{ throws: e.message }}; }}\n"
              "process.stdout.write(JSON.stringify(v ?? null));")
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def shown(hash: str):
    """The state whose notes an address shows ("index" for the page of every state), or what it throws."""
    ctx = js(f"r.parse({json.dumps(hash)})")
    if "throws" in ctx:
        return ctx
    assert ctx["view"] == "notes"
    n = js(f"r.notesState({json.dumps(ctx)}, {json.dumps(NOTES)})")
    return n if n is None or "throws" in n else n["anchor"]


def test_a_state_has_its_notes_at_an_address_of_its_own():
    assert js('r.parse("#/notes/az")') == {"view": "notes", "path": "/notes/az", "state": "az", "anchor": None}
    assert js('r.parse("#/notes")')["path"] == "/notes"
    assert shown("#/notes/az") == "az"
    assert shown("#/notes") is None
    # A chart's note links a paragraph of the state's notes.
    assert shown("#/notes/ca?chart=ca-ca_applications-1") == "ca"


def test_an_unknown_or_malformed_states_notes_are_not_found():
    # A state with no notes (Georgia, Alaska, a code no state has) is Not found once notes.json
    # says so; a code the router does not take is Not found before any file is asked for.
    for st in ("ga", "ak", "zz"):
        assert shown(f"#/notes/{st}") == {"throws": f"no notes for the state {st}"}
        assert shown(f"#/notes/{st}?chart=terms") == {"throws": f"no notes for the state {st}"}
    for bad in ("#/notes/AZ", "#/notes/a1", "#/notes/az/extra", "#/notes/%E0"):
        assert "throws" in js(f"r.parse({json.dumps(bad)})")


def test_the_addresses_of_the_page_that_held_every_state_still_lead_to_the_notes():
    # Every state was once one page: its anchors now open the state's own notes, and the
    # page's own anchors the page of every state.
    assert shown("#/notes?chart=az") == "az"
    assert shown("#/notes?chart=ca-ca_flows-1") == "ca"
    assert shown("#/notes?chart=terms") is None
    assert shown("#/notes?chart=fna-revisions") is None
    assert shown("#/notes/az?chart=every-state") is None
    # The known-issues page leads to a state's notes, and for a state with none to the page of
    # every state, as it did.
    assert shown("#/known-issues?state=az") == "az"
    assert shown("#/known-issues?state=ga") is None
    assert shown("#/known-issues") is None


def view(hash: str):
    """The notes view an address shows: its section's anchor (None for the page of every state),
    its path and the anchor the page scrolls to."""
    ctx = js(f"r.parse({json.dumps(hash)})")
    v = js(f"r.notesView({json.dumps(ctx)}, {json.dumps(NOTES)})")
    return (v["section"]["anchor"] if v["section"] else None, v["path"], v["anchor"])


def test_a_notes_view_has_the_path_of_its_own_address():
    # An older address of a state's notes is that state's view, at its path, so moving to the
    # page of every state is a new view, scrolled to the top; and it opens at its own top, not at
    # the section under the header.
    assert view("#/notes?chart=az") == ("az", "/notes/az", None)
    assert view("#/notes/az") == ("az", "/notes/az", None)
    assert view("#/notes?chart=ca-ca_flows-1") == ("ca", "/notes/ca", "ca-ca_flows-1")
    assert view("#/notes/az?chart=terms") == (None, "/notes", "terms")
    assert view("#/known-issues?state=az") == ("az", "/notes/az", None)
    assert view("#/known-issues?state=ga") == (None, "/notes", None)
    assert view("#/notes") == (None, "/notes", None)


def test_every_page_has_a_path_and_an_address_from_before_moves_to_it():
    # Since 2026-12-18 each page's address is a path with a trailing slash; the query stays.
    for hash_, path in (("#/", "/"), ("#/?chart=states", "/?chart=states"), ("#/state/oh", "/state/oh/"),
                        ("#/state/la/flows?chart=la_closures", "/state/la/flows/?chart=la_closures"),
                        ("#/unit/oh/hamilton?measure=households", "/unit/oh/hamilton/?measure=households"),
                        ("#/notes?chart=terms", "/notes/?chart=terms"), ("#/notes/az", "/notes/az/"),
                        ("#/report?state=il&month=2026-06", "/report/?state=il&month=2026-06")):
        assert js(f"r.pathHref({json.dumps(hash_)})") == path, hash_
        # A path reads back as the address it was written from, with or without its slash.
        loc = {"pathname": path.split("?")[0], "search": path[len(path.split("?")[0]):], "hash": ""}
        assert js(f"r.address({json.dumps(loc)})") == {"address": hash_, "moved": None}, path
        assert js(f"r.address({json.dumps({**loc, 'pathname': loc['pathname'].rstrip('/') or '/'})})")["address"] == hash_
    # An old address, on the root or under the old /site/ (which the server sends to the root),
    # is its hash, and moves to its path.
    for pathname in ("/", "/site/", "/state/ca/"):
        assert js(f"r.address({json.dumps({'pathname': pathname, 'search': '', 'hash': '#/state/oh?measure=households'})})") == \
            {"address": "#/state/oh?measure=households", "moved": "/state/oh/?measure=households"}
    # A fragment that names no page is not an address: the path is.
    assert js('r.address({pathname: "/notes/az/", search: "", hash: "#main"})') == {"address": "#/notes/az", "moved": None}
    # And the router reads the path's address as it read the hash: an unknown page is still Not found.
    assert js('r.parse(r.address({pathname: "/state/OH/", search: "", hash: ""}).address)') == {"throws": "no page at /state/OH"}


def test_a_folders_index_html_is_the_folder():
    # /site/index.html#/state/oh redirects to /index.html#/state/oh; the hash moves it on. Without
    # a hash, /index.html is the home page and /state/oh/index.html Ohio's.
    assert js('r.address({pathname: "/index.html", search: "", hash: ""})') == {"address": "#/", "moved": None}
    assert js('r.address({pathname: "/state/oh/index.html", search: "", hash: ""})')["address"] == "#/state/oh"
    assert js('r.address({pathname: "/index.html", search: "", hash: "#/state/oh"})')["moved"] == "/state/oh/"


def test_a_pages_html_copy_answers_its_own_address_and_no_other():
    # What the page falls back on when it cannot be drawn: its copy, or, without one, Not found.
    def answers(opened: str, now: str) -> bool:
        def at(url: str) -> str:
            path, _, search = url.partition("?")
            return f"r.address({json.dumps({'pathname': path, 'search': search and '?' + search, 'hash': ''})}).address"
        return js(f"r.copyAnswers({at(opened)}, {at(now)})")

    assert answers("/unit/wi/55113/", "/unit/wi/55113/") is True
    assert answers("/", "/") is True and answers("/", "/index.html") is True
    # An anchor moves within the page, whichever of the two addresses has it.
    assert answers("/state/mo/?chart=rows", "/state/mo/?chart=rows") is True
    assert answers("/state/mo/?chart=rows", "/state/mo/") is True
    # Another page reached from this one has no copy here, nor has another measure of this one.
    assert answers("/unit/wi/55113/", "/unit/wi/55035/") is False
    assert answers("/state/wi/", "/unit/wi/55113/") is False and answers("/", "/state/wi/") is False
    assert answers("/state/mo/", "/state/mo/?measure=households") is False
    assert answers("/state/mo/", "/state/mo/?chart=rows&measure=households") is False
