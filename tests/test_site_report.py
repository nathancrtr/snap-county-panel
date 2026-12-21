"""The report form's email and address (site/report.js), run under Node, since the module is
the browser's. Expected strings are written by hand, and each mailto URL is decoded here
with the standard library, not with the module's own code, so a test passes only when a
mail app would read back what the reader wrote."""

import json
import shutil
import subprocess
from urllib.parse import unquote

import pytest

from snap_panel.paths import REPO_ROOT

REPORT_JS = REPO_ROOT / "site" / "report.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run site/report.js")


def js(expr: str):
    """The value of a JavaScript expression over the module, imported as `r`."""
    script = (f"import * as r from {json.dumps(REPORT_JS.as_uri())};\n"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def decode(url: str) -> tuple[str, dict[str, str]]:
    """A mailto URL's address and its fields, each percent-decoded once; a + stays a +."""
    assert url.startswith("mailto:")
    to, _, query = url[len("mailto:"):].partition("?")
    fields = dict(pair.split("=", 1) for pair in query.split("&"))
    return to, {k: unquote(v) for k, v in fields.items()}


ADAMS = {
    "state": {"label": "Illinois", "id": "il"},
    "unit": {"label": "Adams County FCRC", "id": "il:010"},
    "month": {"label": "June 2026", "id": "2026-06"},
    "measure": {"label": "Persons", "id": "persons"},
    "text": "  The June count is 11,970 but the county's report says 11,907.\n",
    "page": "https://example.org/unit/il/010/",
    "build": "a737b19004be",
}


def test_the_message_names_each_choice_both_ways():
    m = js(f"r.reportMessage({json.dumps(ADAMS)})")
    assert m["subject"] == "SNAP County Panel, possible error: Illinois, Adams County FCRC, Persons, June 2026"
    assert m["body"] == (
        "State: Illinois (il)\n"
        "County or office: Adams County FCRC (il:010)\n"
        "Month: June 2026 (2026-06)\n"
        "Measure: Persons (persons)\n"
        "\n"
        "What looks wrong:\n"
        "The June count is 11,970 but the county's report says 11,907.\n"
        "\n"
        "Page: https://example.org/unit/il/010/\n"
        "Build: a737b19004be"
    )


def test_a_message_with_nothing_chosen_says_so_and_a_state_without_an_id_prints_its_name():
    m = js('r.reportMessage({text: "x"})')
    assert m["subject"] == "SNAP County Panel, possible error"
    assert m["body"] == ("State: not chosen\nCounty or office: not chosen\nMonth: not one month, or not sure\n"
                         "Measure: something else, or not sure\n\nWhat looks wrong:\nx")
    m = js('r.reportMessage({state: {label: "Alabama", id: null}, text: "x"})')
    assert m["subject"] == "SNAP County Panel, possible error: Alabama"
    assert m["body"].startswith("State: Alabama\nCounty or office: the state as a whole\n")


def test_the_mailto_url_is_percent_encoded_with_crlf_line_breaks():
    url = js('r.mailtoURL("nathan@snapcountypanel.org", {subject: "a b&c", body: "one\\ntwo"})')
    assert url == "mailto:nathan@snapcountypanel.org?subject=a%20b%26c&body=one%0D%0Atwo"


def test_what_the_reader_typed_survives_the_round_trip():
    text = "Doña Ana: 1+1=3? 50% #wrong & more\r\nsecond line\nthird"
    url = js(f'r.mailtoURL("nathan@snapcountypanel.org", {{subject: "Doña Ana & Cook", body: {json.dumps(text)}}})')
    to, fields = decode(url)
    assert to == "nathan@snapcountypanel.org"
    assert set(fields) == {"subject", "body"}
    assert fields["subject"] == "Doña Ana & Cook"
    assert fields["body"] == "Doña Ana: 1+1=3? 50% #wrong & more\r\nsecond line\r\nthird"
    # Nothing a mail app or a browser would read as structure is left bare.
    assert not any(c in url.split("?", 1)[1].replace("&body=", "") for c in " #+&\n")


def test_a_lone_surrogate_from_a_paste_does_not_stop_the_email():
    url = js(r'r.mailtoURL("nathan@snapcountypanel.org", {subject: "s", body: "a\ud800b"})')
    assert decode(url)[1]["body"] == "a�b"


def test_the_form_address_carries_the_view_and_reads_back():
    assert js("r.reportHash({})") == "/report/"
    assert js('r.reportHash({state: "il", unit: "010", month: "2026-06", measure: "persons"})') == \
        "/report/?state=il&unit=010&month=2026-06&measure=persons"
    # A unit means nothing without its state, and a missing choice is left out.
    assert js('r.reportHash({unit: "010", month: "2026-06", measure: null})') == "/report/?month=2026-06"
    assert js('r.reportPrefill(new URLSearchParams("state=il&unit=010&month=2026-06&measure=persons"))') == \
        {"state": "il", "unit": "010", "month": "2026-06", "measure": "persons"}


@pytest.mark.parametrize("query", [
    "state=ILL&unit=010&month=2026-13&measure=Persons",
    "unit=010&month=June&measure=persons;drop",
    "state=il&unit=..&month=2026-6",
])
def test_a_hand_edited_address_prefills_nothing_out_of_shape(query):
    got = js(f"r.reportPrefill(new URLSearchParams({json.dumps(query)}))")
    assert got == {"state": "il" if query.startswith("state=il") else None, "unit": None, "month": None, "measure": None}


def test_the_county_field_offers_the_counties_of_a_state_with_no_page_and_says_why():
    # Georgia: its counties are in the download and it has no page, so the home table's row
    # lists them (national.json home.states[].report). The form had said FNA's statewide count
    # only and offered no county.
    georgia = {"name": "Georgia", "months": [{"month": "2026-08"}],
               "report": {"units": [{"source_unit_id": "ga:13001", "name": "Appling County"}], "months": ["2019-10"],
                          "note": "The site has no page for Georgia yet; its 159 counties' households are in the download."}}
    got = js(f"r.reportChoices(null, {json.dumps(georgia)})")
    assert got == {"units": [{"source_unit_id": "ga:13001", "name": "Appling County"}],
                   "hint": "The site has no page for Georgia yet; its 159 counties' households are in the download.",
                   "months": ["2026-08", "2019-10"]}
    # A state with FNA's totals only offers no county, and says so.
    wyoming = {"name": "Wyoming", "months": [{"month": "2026-08"}]}
    assert js(f"r.reportChoices(null, {json.dumps(wyoming)})") == {
        "units": [], "hint": "The site has FNA's statewide count for Wyoming only, with no county or office counts.", "months": ["2026-08"]}
    # A state with a page offers its own file's rows by name, and its months with FNA's.
    state = {"units": [{"source_unit_id": "ma:b", "name": "Boston"}, {"source_unit_id": "ma:a", "name": "Amherst"}],
             "series": {"persons": {"months": [{"month": "2026-09"}]}}}
    got = js(f"r.reportChoices({json.dumps(state)}, {json.dumps(wyoming)})")
    assert [u["name"] for u in got["units"]] == ["Amherst", "Boston"] and got["hint"] == "" and got["months"] == ["2026-09", "2026-08"]
