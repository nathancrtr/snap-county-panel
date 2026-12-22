"""The home page's finder in the browser (site/finder.js): which places a typed name could be, and
an entry's answers as the page prints them. Run under Node, over an index typed here by hand."""

import json
import shutil
import subprocess

import pytest

from snap_panel.paths import REPO_ROOT

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run site/finder.js")

INDEX = {
    "states": {"27": "Minnesota", "29": "Missouri", "35": "New Mexico", "36": "New York", "37": "North Carolina", "11": "District of Columbia",
               "53": "Washington", "06": "California", "24": "Maryland", "23": "Maine", "41": "Oregon"},
    "postal": {"27": "MN", "29": "MO", "35": "NM", "36": "NY", "37": "NC", "11": "DC", "53": "WA", "06": "CA", "24": "MD", "23": "ME", "41": "OR"},
    "entries": [["Doña Ana County", "35", ["35013"], None], ["New York", "36", ["state"], None], ["New York City", "36", ["ny:66"], None],
                ["Nye County", "35", ["35999"], None], ["Portland", "23", ["me:1"], 0], ["Portland", "41", ["or:1"], 0],
                ["Prince George's County", "24", ["md:1"], None], ["Redwood City", "06", ["ca:1"], 0], ["Redwood County", "27", ["mn:1"], None],
                ["St. Louis County", "29", ["mo:2"], None], ["St. Louis Park", "27", ["mn:2"], 1], ["St. Louis city", "29", ["mo:1"], None],
                ["Wake County", "37", ["nc:1"], None], ["Wake Forest", "37", ["nc:1"], 0], ["Washington", "11", ["state"], None],
                ["Washington", "53", ["state"], None]],
}


def js(expr: str):
    script = (f"import * as f from {json.dumps((REPO_ROOT / 'site' / 'finder.js').as_uri())};\nconst index = {json.dumps(INDEX)};\n"
              f"process.stdout.write(JSON.stringify({expr}));")
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)


def test_a_typed_name_finds_the_place_most_likely_meant_first():
    asked = {
        "wake": ["Wake County, 37", "Wake Forest, 37"], "Wake, NC": ["Wake County, 37", "Wake Forest, 37"],
        "st louis": ["St. Louis city, 29", "St. Louis County, 29", "St. Louis Park, 27"], "Saint Louis County": ["St. Louis County, 29"],
        "redwood": ["Redwood County, 27", "Redwood City, 06"], "redwood city": ["Redwood City, 06"],
        "portland or": ["Portland, 41"], "portland, maine": ["Portland, 23"], "dona ana": ["Doña Ana County, 35"],
        "prince georges": ["Prince George's County, 24"], "ny": ["New York, 36", "Nye County, 35", "New York City, 36"],
        "new york": ["New York, 36", "New York City, 36"], "washington": ["Washington, 53", "Washington, 11"],
        "louis": ["St. Louis city, 29", "St. Louis Park, 27", "St. Louis County, 29"], "orleans": [], "  ": [],
    }
    found = js(f"{json.dumps(list(asked))}.map((t) => f.matches(f.prepare(index), t).map((e) => `${{e[0]}}, ${{e[1]}}`))")
    assert dict(zip(asked, found)) == asked
    assert js("f.matches(f.prepare(index), 'n', 2).length") == 2
    assert js("[f.entryOf(index, 'Portland', '41')[2], f.entryOf(index, 'Portland', '36')]") == [["or:1"], None]


def test_what_two_answers_share_is_said_once_after_them():
    a = {"name": "A", "text": "1", "note": "N", "source": "S", "archived": "D", "path": "p"}
    file = {"leads": ["In both."], "answers": {"a": a, "b": {**a, "name": "B"}, "c": {**a, "name": "C", "note": "M"}, "d": {**a, "path": "q"}}}
    ask = lambda ids, lead: js(f"f.answersOf({json.dumps(file)}, {json.dumps(ids)}, {json.dumps(lead)})")  # noqa: E731
    both = ask(["a", "b"], 0)
    assert (both["lead"], both["note"], both["source"]) == ("In both.", "N", {"source": "S", "archived": "D", "path": "p"})
    assert [(x["name"], x["note"], x["source"]) for x in both["answers"]] == [("A", None, None), ("B", None, None)]
    # Another qualification, or another file, stays with its own place.
    assert [x["note"] for x in ask(["a", "c"], None)["answers"]] == ["N", "M"] and ask(["a", "c"], None)["note"] is None
    assert [x["source"] for x in ask(["a", "d"], None)["answers"]] == ["S", "S"] and ask(["a", "d"], None)["source"] is None
    one = ask(["a"], None)
    assert (one["lead"], one["note"], one["source"], one["answers"][0]["note"], one["answers"][0]["source"]) == (None, None, None, "N", "S")
