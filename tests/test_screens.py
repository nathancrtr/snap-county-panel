"""The redesigned pages' sentences (site/screens.py): on the synthetic states of test_site_pages,
whose figures are worked out by hand there, and on every page of the real build."""

import re
from dataclasses import replace

import polars as pl
import pytest
from test_fna_county import SCHEMA
from test_site_pages import ALL, LEFT_OUT, P_NOTES, YA, _build, _doubted, _inputs, real

from snap_panel.site import fna_county, screens
from snap_panel.site.data import SiteDataError

FNA = pl.DataFrame([dict(zip(SCHEMA, (code, "01", fips, "2025-07", "persons", v))) for code, fips, v in (("0100101", "01001", 590), ("0100301", "01003", 150))],
                   schema=SCHEMA)


@pytest.fixture(autouse=True)
def no_named_rows(request, monkeypatch):
    if "real_site" not in request.fixturenames:
        monkeypatch.setattr(fna_county, "UNIT_ROWS", {})


def _screens(states=("ya",), inputs=None, notes=None, **over):
    inp = inputs or _inputs(**({"notes": {**P_NOTES, "ya": {**P_NOTES["ya"], **notes}}} if notes else {}), **over)
    built = _build(replace(inp, fna_county=FNA), list(states))
    return {rel: d["page"]["screen"] for rel, d in built.items() if rel.startswith(("units/", "states/"))}


def test_a_build_without_fnas_county_counts_has_no_screen():
    assert "screen" not in _build(_inputs(), ["ya"])["states/ya.json"]["page"]


def test_two_changes_are_a_table_with_july_first():
    s = _screens()["units/ya/001.json"]
    assert (s["text"], s["strong"]) == ("500 people in Alpha County received SNAP in October 2025, 5.0 percent of residents.", ["500", "5.0 percent"])
    assert s["changes"] is None and s["no_change"] is None and s["why_july"] == screens.WHY_JULY
    # 600 to 500 and 800 to 500; the state 1,000 to 850 and 1,300 to 850.
    assert s["changes_table"]["rows"] == [
        {"label": "Since July 2025", "note": "600 people", "text": "−16.7%", "state_text": "−15.0%"},
        {"label": "Since October 2024", "note": "a year earlier, 800 people", "text": "−37.5%", "state_text": "−34.6%"}]


def test_a_page_names_its_map_its_facts_and_the_file_its_count_was_read_from():
    got = _screens(["ya"])
    s = got["units/ya/001.json"]
    assert s["map"] == {"label": "Alabama's counties, with Alpha County marked.", "off": None, "all": "All of Alabama's counties"}
    assert s["archived"]["name"] == s["archived"]["path"].rsplit("/", 1)[-1] and s["archived"]["sha256"]
    assert got["units/ya/900.json"]["map"]["label"] == "Alabama's counties."
    assert got["units/ya/900.json"]["map"]["off"].endswith(" is counted apart from any county, so it is not on the map.")


def test_one_change_is_a_sentence_and_so_is_a_states():
    got = _screens(["yb", "nc", "ya"])
    assert got["units/yb/013.json"]["changes"] == {"text": "Down 10.0 percent from 1,000 people in July 2025. Across Alaska, the count fell 10.0 percent.",
                                                   "strong": ["10.0 percent"]}
    assert got["units/yb/013.json"]["changes_table"] is None
    assert got["states/ya.json"]["changes"]["text"] == "Down 15.0 percent from 1,000 in July 2025, and down 34.6 percent from 1,300 in October 2024, a year earlier."
    # A change that rounds to nothing is said in words, with no "0.0 percent".
    assert got["states/nc.json"]["changes"]["text"] == "Almost unchanged from 700 in July 2025, and down 6.7 percent from 750 in October 2024, a year earlier."


def test_a_doubted_count_says_so_first_and_keeps_whom_it_leaves_out_for_below():
    s = _screens(inputs=_doubted({"2025-10", "2025-07"}, left_out=LEFT_OUT))["units/ya/001.json"]
    assert s["qualification"].startswith("This figure is in doubt") and s["includes"].startswith("This count leaves out the 100 people")
    assert [r["note"] for r in s["changes_table"]["rows"]] == ["600 people, in doubt", "a year earlier, 800 people"]
    s = _screens(notes={"left_out": LEFT_OUT})["units/ya/001.json"]
    assert s["qualification"].startswith("This count leaves out the 100 people") and s["includes"] is None


@pytest.mark.parametrize("doubted, said", [({"2025-07"}, "a figure in doubt."), ({"2025-07", "2025-10"}, "a figure also in doubt.")])
def test_a_single_change_says_also_only_where_the_latest_count_is_in_doubt_too(doubted, said):
    # October 2024 has no count, so July 2025 is the one change.
    county, path = YA["ya:001"]
    path = {**path, "2024-10": (None, ("not_reported",)), **{m: (path[m], ("doubtful_value",)) for m in doubted}}
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "short": None}}
    s = _screens(inputs=_inputs(notes=notes, ya={**YA, "ya:001": (county, path)}))["units/ya/001.json"]
    assert s["changes"]["text"].startswith(f"Down 16.7 percent from 600 people in July 2025, {said}")


def test_a_row_that_is_no_place_is_not_among_the_counties_compared(monkeypatch):
    # The Specialty row matches FNA's exactly and would make the typical county's difference smaller.
    monkeypatch.setattr(fna_county, "UNIT_ROWS", {"ya:900": ("0199001",)})
    frame = pl.concat([FNA, pl.DataFrame([("0199001", "01", None, "2025-07", "persons", 400)], schema=SCHEMA, orient="row")])
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "short": None}}
    ya = {**YA, "ya:900": (None, {m: 400 if not isinstance(v, tuple) else (400, v[1]) for m, v in YA["ya:900"][1].items()})}
    inp = replace(_inputs(notes=notes, ya=ya), fna_county=frame)
    s = _build(inp, ["ya"])
    assert s["units/ya/900.json"]["page"]["screen"]["check"]["rows"][0]["difference"] == "the same"
    # Alpha is 600 against 590; Beta, 300 against 150, is under 200 people.
    assert "was 1.7 percent from FNA's, and all 1 compared with at least 200 people" in s["states/ya.json"]["page"]["screen"]["check"]["counties"]["text"]


def _why(kind, reason, month="2025-07", first="2024-01", shift=None):
    c = {"from_month": month, "to_month": "2026-07", "key": "k", "pct": None, "reason_kind": kind, "reason": reason}
    return screens.no_change([c], "Wake County", "Oregon", "county", first, shift)


def test_why_no_change_is_given():
    assert _why("break", "the two months are on either side of the May 2026 break", shift="Oregon's counts shifted in May 2026.") == (
        "No change is given because Oregon's counts shifted in May 2026.")
    assert _why("missing", "there is no count for July 2025", first="2025-08") == "No change is given yet because Oregon's first counts by county are for August 2025."
    # The state has counts from before July 2025: it is the place that lacks the month.
    assert _why("missing", "there is no count for July 2025") == "No change is given because there is no count for July 2025."
    assert _why("zero", "the count for July 2025 is zero") == "No change is given because the count was zero in July 2025."
    dip = "July 2025 has a one-month dip {}the source does not explain"
    tail = "for one month in July 2025, the month this site compares with, and the state's report does not say why."
    assert _why("event", dip.format("in Kansas's count that ")) == f"No change is given because Kansas's count dipped {tail}"
    assert _why("event", dip.format("").replace("dip", "jump")) == f"No change is given because Wake County's count jumped {tail}"


def test_how_a_count_was_checked_is_a_table_only_where_there_are_two_figures():
    got = _screens(["ya", "yb"])
    check = got["units/ya/001.json"]["check"]
    assert [(r["label"], r["state_value"], r["fna_value"], r["difference"]) for r in check["rows"]] == [
        ("Alpha County, July 2025", 600, 590, "+1.7%"), ("All of Alabama, July 2025", 1000, 1000, "the same"),
        ("All of Alabama, October 2025", 850, 840, "+1.2%")]
    assert check["sentence"] is None and check["about_fna"] == screens.FNA_NOTE
    check = got["units/yb/013.json"]["check"]
    assert check["rows"] is None and check["columns"] is None and check["about_fna"] is None
    assert check["sentence"] == {"text": "In September 2025, Alaska counted 900 people, 10.0 percent below the 1,000 that the federal Food and "
                                         "Nutrition Administration (FNA) gave.", "strong": ["10.0 percent"]}


@pytest.mark.parametrize("share, step", [(0, 0), (4.94, 0), (4.95, 1), (5.0, 1), (9.94, 1), (14.96, 3), (19.94, 3), (19.96, 4), (60, 4)])
def test_a_step_is_of_the_share_as_printed(share, step):
    assert screens.step_of(share) == step


def test_the_steps_words_come_from_the_edges_alone(monkeypatch):
    assert [s["label"] for s in screens.share_steps()] == ["Under 5%", "5 to 10%", "10 to 15%", "15 to 20%", "20% or more"]
    monkeypatch.setattr(screens, "SHARE_EDGES", (10, 30))
    assert [s["phrase"] for s in screens.share_steps()] == ["under 10 percent", "10 to 30 percent", "30 percent or more"]
    assert [screens.step_of(v) for v in (9, 10, 30)] == [0, 1, 2]


def test_a_doubted_county_is_not_shaded_and_the_map_says_why():
    m = _screens()["states/ya.json"]["map"]
    assert m["step_of"] == {"ya:001": 1, "ya:003": 0} and m["unshaded"] is None  # 5.0 and 3.1 percent
    assert [s["text"] for s in m["steps"]] == ["1 county", "1 county", "none", "none", "none"]
    assert m["steps"][0]["showing"] == "Showing the one county where under 5 percent of residents receive SNAP." and m["steps"][2]["showing"] is None
    s = _screens(inputs=_doubted({"2025-10"}))["states/ya.json"]
    assert s["map"]["step_of"] == {"ya:003": 0} and s["map"]["unshaded"] == "Not shaded: the count is in doubt." and s["table"]["doubted"] == ["ya:001"]


def test_the_tables_dashes_are_explained_and_no_column_is_all_dashes():
    got = _screens(ALL)
    # Each of Colorado's two offices shares a county, so none has a share and the column is not drawn.
    assert all(got[f"states/{st}.json"]["table"]["note"] is None for st in ("yb", "ye"))
    # Alabama's one dash is of what it counts apart.
    assert got["states/ya.json"]["table"]["note"] == "What is counted apart has no share, because it covers no one county."
    # Arizona's counts shifted between July 2025 and its latest month: no place has a change.
    assert got["states/yc.json"]["table"]["change"] is None
    assert got["states/yb.json"]["table"]["change"] == {"key": "change_july_pct", "label": "Since Jul 2025", "from_month": "2025-07"}
    # Beta County's people are held by another row, and both months a change could start from are one-month jumps.
    own = {**LEFT_OUT, "counties": {"ya:003": {"rows": ["ya:900"], "text": "This count leaves out {count} {noun} of the county."}}}
    county, path = YA["ya:003"]
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "short": None, "left_out": own}}
    s = _screens(inputs=_inputs(notes=notes, ya={**YA, "ya:003": (county, {**path, **{m: (path[m], ("unexplained_spike",)) for m in ("2025-07", "2024-10")}})}))["states/ya.json"]
    assert s["table"]["note"] == ("No share is given where another caseload holds many of the county's people. No change is given where the county has no "
                                  "complete count for July 2025 or October 2025, or the two cannot be compared. What is counted apart has no share, because it "
                                  "covers no one county.")
    assert s["map"]["unshaded"] == "Not shaded: another caseload holds many of the county's people."


def test_a_shape_two_places_share_lists_both():
    feature = {"units": ["ya:001", "ya:003"], "name": "Alpha / Beta", "county_fips": None, "member_county_fips": ["01001", "01003"], "combined": True}
    assert _screens(inputs=_inputs(combined={"ya": [feature]}))["states/ya.json"]["map"]["shared"] == [
        {"units": ["ya:001", "ya:003"], "showing": "Showing the two counties that serve this part of the map."}]
    assert _screens()["states/ya.json"]["map"]["shared"] == []
    # Where no place has a share, as with Colorado's two offices, there is no map.
    assert _screens(["ye"])["states/ye.json"]["map"] is None


def test_what_the_state_counts_apart_is_named_in_its_table():
    assert _screens()["states/ya.json"]["table"]["apart"] == {"heading": "Counted apart from any county", "rows": {"ya:900": "Cases with no county"}}
    said = _screens(notes={"apart": {"heading": "Offices apart"}})["states/ya.json"]["table"]["apart"]
    assert said == {"heading": "Offices apart", "rows": {"ya:900": None}}
    empty = {**YA, "ya:900": (None, {**YA["ya:900"][1], "2025-10": 0})}
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "short": None}}
    assert _screens(inputs=_inputs(ya=empty, notes=notes))["states/ya.json"]["table"]["apart"] is None
    with pytest.raises(SiteDataError, match="ya:001"):
        _screens(notes={"apart": {"rows": {"ya:001": "x"}}})


def test_a_state_says_where_its_own_total_is_not_the_sum_and_what_fna_has_later():
    got = _screens(ALL)
    # Alabama prints 860 for October 2025, 10 more than its rows.
    assert got["states/ya.json"]["check"]["statewide"] == (
        "Alabama also prints a statewide figure of 860 for October 2025. This page uses the sum of its counties and the cases counted apart, 850, "
        "so that every total matches the table.")
    assert got["states/yc.json"]["check"]["statewide"] is None
    assert got["states/yb.json"]["months_later"] == "FNA has published October 2025 too, but no file in the archive has Alaska's counts by county for that month."


# --- every real page -----------------------------------------------------------------------------


@real
def test_every_real_page_says_what_its_figures_say(real_site):
    states = {d["source_id"]: d for rel, d in real_site.items() if rel.startswith("states/")}
    for rel, d in real_site.items():
        if not rel.startswith("units/"):
            continue
        s, page = d["page"]["screen"], d["page"]
        head = page["by_measure"][page["opens_on"]]["headline"]
        # One way of saying the change and no other, and no table of one row.
        assert sum(s[k] is not None for k in ("changes", "changes_table", "no_change")) == (head is not None), rel
        for t in (s["changes_table"], s["check"] if s["check"]["rows"] else None):
            assert t is None or len(t["rows"]) >= 2, rel
        assert (s["check"]["rows"] is None) == (s["check"]["sentence"] is not None), rel
        for x in (s, s["changes"], s["check"]["sentence"], s["check"]["short"]):
            assert x is None or all(f in x["text"] for f in x["strong"]), rel
        # A dash in the state's column has its reason under the table, and nothing else has one.
        if s["changes_table"]:
            assert any(r["state_text"] == "—" for r in s["changes_table"]["rows"]) == (s["changes_table"]["note"] is not None), rel
        # The map says why a row is not on it; the file named is the latest count's, and a served file's name is its path's end.
        assert (s["map"]["off"] is None) == d["is_place"], rel
        assert (s["archived"] is not None) == (head is not None), rel
        if s["archived"]:
            last = next(r for r in d["months"] if r["month"] == head["month"] and r["measure"] == page["opens_on"])
            assert (s["archived"]["path"], s["archived"]["sha256"]) == (last["archive_path"], last["raw_sha256"]), rel
        assert not (page["label"] and any(f["label"].startswith("Counties") for f in s["facts"])), rel
        if head:
            assert head["text"] in s["text"], rel
            doubt = states[d["source_id"]]["page"]["screen"]["table"]["doubted"]
            assert ("in doubt" in (s["qualification"] or "")) == (d["source_unit_id"] in doubt), rel


@real
def test_a_month_with_a_statewide_report_alone_is_not_said_to_have_no_file(real_site):
    # Indiana's September 2026 statewide report is archived (Sept2026MMR-STATEWIDE-en-us.pdf) and its county reports are not.
    s = real_site["states/in.json"]["page"]
    if s["screen"]["months_later"]:
        assert "Indiana's counts by county for" in s["screen"]["months_later"]
    for rel, d in real_site.items():
        if rel.startswith("states/"):
            said = {n for m in d["page"]["by_measure"][d["page"]["opens_on"]]["months"] for n in m["notes"] if n.startswith("No file")}
            assert all("s counts by " in n for n in said), rel


@real
def test_every_real_states_steps_list_the_counties_they_say(real_site):
    for rel, d in real_site.items():
        if not rel.startswith("states/"):
            continue
        s, page = d["page"]["screen"], d["page"]
        block = page["by_measure"][page["opens_on"]]
        share = {r["source_unit_id"]: r["share_pct"] for r in block["rows"]}
        assert sum(r["value"] or 0 for r in block["rows"]) == block["headline"]["value"], rel
        for i, step in enumerate(s["map"]["steps"]):
            mine = [u for u, k in s["map"]["step_of"].items() if k == i]
            assert len(mine) == step["count"] == int(re.sub(r"\D", "", step["text"]) or 0), (rel, i)
            low = 0 if i == 0 else screens.SHARE_EDGES[i - 1]
            assert all(round(share[u], 1) >= low and (i == len(screens.SHARE_EDGES) or round(share[u], 1) < screens.SHARE_EDGES[i]) for u in mine), (rel, i)
        own_total = block["headline"]["statewide_value"]
        assert (s["check"]["statewide"] is not None) == (own_total not in (None, block["headline"]["value"])), rel
        places = {r["source_unit_id"] for r in page["rows"] if r["is_place"]}
        assert (places == set(s["map"]["step_of"])) == (s["map"]["unshaded"] is None), rel
        for x in (s, s["changes"], s["check"]["sentence"], s["check"]["short"], s["check"]["counties"]):
            assert x is None or all(f in x["text"] for f in x["strong"]), rel
        assert all(x["text"] in s["check"]["counties"]["text"] for x in s["check"]["counties"]["links"]), rel


def test_a_state_with_months_missing_does_not_say_monthly():
    def month(m, value, counted=3):
        return {"month": m, "state_value": value, "rows": 3 if counted else 0, "rows_counted": counted}

    whole = [month("2025-11", 5), month("2025-12", 6), month("2026-01", 7)]
    assert screens._held(whole, "county") == "Monthly since November 2025."
    # A month FNA alone has, after the state's last, is no gap in the state's.
    assert screens._held([*whole, month("2026-02", None, 0)], "county") == "Monthly since November 2025."
    assert screens._held([whole[0], month("2025-12", None, 0), whole[2]], "county") == "2 of the 3 months since November 2025."
    assert screens._held([whole[0], month("2025-12", None, 2), whole[2]], "parish") == "Every parish in 2 of the 3 months since November 2025."


@real
def test_the_home_table_and_each_states_page_say_the_same_months(real_site):
    home = {r["source_id"]: r for r in real_site["national.json"]["home"]["table"]["rows"] if r.get("source_id")}
    seen = 0
    for rel, d in real_site.items():
        if not rel.startswith("states/"):
            continue
        said, held = d["page"]["screen"]["source"], home[d["source_id"]]["held_count"]
        first = home[d["source_id"]]["held"].split(" to ")[0]
        seen += 1
        if held is None:
            assert said.endswith(f"Monthly since {first}."), rel
        else:
            n, span = re.search(r"(\d+) of (\d+)", held).groups()
            assert said.endswith(f"{n} of the {span} months since {first}.") and "Monthly since" not in said, rel
            assert held.startswith("every ") == ("Every " in said), rel
    assert seen == 34


@real
def test_every_applications_figure_leads_to_its_file(real_site):
    for st in ("ca", "la", "nc"):
        d = real_site[f"states/{st}.json"]
        for panel, words in zip(d["mechanism"], d["flows"]["panels"]):
            assert words["files_text"] and words["files"], panel["id"]
            listed = {f["path"] for f in words["files"]}
            assert all(r["archive_paths"] and set(r["archive_paths"]) <= listed for r in panel["rows"]), panel["id"]
