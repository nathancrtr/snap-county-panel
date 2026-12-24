"""The home page's finder (site/finder.py): on the synthetic states of test_site_pages, and on
the real build the ten places the design was tried on, with figures read by eye in the sources.

The made-up states: Alabama (ya) has two counties; Arkansas (yd) a county and a row of Zeta and
Eta Counties; Colorado (ye) two offices, South serving Mu and Nu Counties and North Mu alone;
Georgia (yg, here) households and no page. Every other state has no county rows.
"""

import copy
import json
import re
from dataclasses import replace

import polars as pl
import pytest
from test_site_pages import ALL, FIPS, LEFT_OUT, P_COUNTIES, P_NOTES, _build, _doubted, _frame, _inputs, _state, real

from snap_panel.crosswalk.cities import City
from snap_panel.crosswalk.states import STATE_FIPS
from snap_panel.paths import PANEL_DIR
from snap_panel.site import words
from snap_panel.site.data import SiteDataError
from snap_panel.site.finder import place_answer

YG = {"yg:001": ("13001", {"2025-08": 70, "2025-09": 80}), "yg:003": ("13003", {"2025-08": (60, ("doubtful_value",)), "2025-09": (None, ("not_reported",))})}
COUNTIES = {**P_COUNTIES, "13001": "Rho County", "13003": "Sigma County", "53033": "King County"}
WHY = "This state publishes county figures once a year."


def _city(name, fips, *parts, whole=None):
    return City(name, fips, sum(n for _, n in parts), parts, whole)


CITIES = [
    _city("Onetown", "01", ("01001", 900), ("01003", 40)),  # 4 percent of it in Beta County
    _city("Bothtown", "01", ("01001", 600), ("01003", 400)),
    _city("Wholetown", "01", ("01003", 8000), whole="01003"),
    _city("Beta", "01", ("01001", 30000)), _city("Twin", "01", ("01001", 30000)), _city("Twin", "01", ("01003", 30000)),
    _city("Zetaville", "05", ("05003", 30000)),
    _city("Muville", "08", ("08001", 30000)), _city("Nuville", "08", ("08003", 30000)),
    _city("Seattle", "53", ("53033", 700000)), _city("Long-Census Name", "13", ("13001", 50000)),
]
CONFIG = {
    "example": {"state": "01", "id": "ya:001"}, "tries": [{"name": "Onetown", "state": "01"}],
    "min_population": 25000, "short_names": {"Long-Census Name": "Longname"},
    "places": [{"name": "Zetaborough", "county": "05003", "text": "Zetaborough is counted with Eta."}],
    "download_sources": {"yg": "From the report."}, "counted_apart": [],
    "no_counts": {f: WHY for f in STATE_FIPS.values() if f not in {*FIPS.values(), "13", "11"}},
}


class _Outlines(dict):
    """An outline for every id asked for but those in `without`."""

    def __init__(self, *without):
        super().__init__()
        self.without = without

    def __contains__(self, k):
        return k not in self.without

    def __getitem__(self, k):
        return {"outline": f"M{k}", "at": [1.0, 2.0]}


def _finder(inputs=None, states=ALL, **over):
    base = inputs or _inputs()
    fields = {"panel": pl.concat([base.panel, _frame(_state("yg", "13", YG, "households"))]), "no_page": {"yg": "households only"},
              "county_names": COUNTIES, "cities": CITIES, "finder": CONFIG, "outlines": _Outlines(), **over}
    return _build(replace(base, **fields), states)


@pytest.fixture(scope="module")
def built():
    return _finder()


def _say(built, name):
    """[(lead, [answers])] for every entry of this name, as the page would show them."""
    out = []
    for n, fips, ids, lead in built["finder/index.json"]["entries"]:
        if n == name:
            f = built[f"finder/{fips}.json"]
            out.append((f["leads"][lead] if lead is not None else None, [f["answers"][i] for i in ids]))
    return out


def _one(built, name):
    (only,) = _say(built, name)
    return only


def test_a_place_answers_with_its_own_pages_first_sentence(built):
    lead, (a,) = _one(built, "Alpha County")
    page = built["units/ya/001.json"]["page"]["by_measure"]["persons"]["count_sentence"]
    assert lead is None and a["text"] == "500 people in Alpha County received SNAP in October 2025, 5.0 percent of residents."
    assert page == a["text"]
    assert a["strong"] == ["500", "5.0 percent"] and a["note"] is None and a["href"] == "/unit/ya/001/"
    assert a["source"] == "From the department's report." and a["outline"] == "Mya:001"
    # The file the figure was read from, and the day it was archived.
    assert a["path"].startswith("data/raw/ya/2026-10-") and re.fullmatch(r"Archived October \d, 2026\.", a["archived"])


def test_a_city_says_whose_count_it_is_given(built):
    lead, answers = _one(built, "Onetown")
    assert lead == "Onetown is mostly in Alpha County, Alabama. This count is for the whole county." and len(answers) == 1
    lead, answers = _one(built, "Bothtown")
    assert lead == "Bothtown is in Alpha and Beta Counties, Alabama. Each count is for a whole county."
    assert [a["name"] for a in answers] == ["Alpha County", "Beta County"]
    assert _one(built, "Wholetown")[0] == "Wholetown covers all of Beta County, Alabama."
    # Two cities of one name are told apart by their county, and a short name is the one typed.
    assert _one(built, "Twin (Alpha County)")[0].startswith("Twin is in Alpha County") and _one(built, "Twin (Beta County)")
    assert _one(built, "Longname")[0].startswith("Longname is in Rho County, Georgia.") and not _say(built, "Long-Census Name")


def test_a_city_of_a_combined_row_or_an_office_is_not_told_the_count_is_its_countys(built):
    lead, (a,) = _one(built, "Zetaville")
    assert lead == "Zetaville is in Zeta County, Arkansas." and a["name"] == "Three and Five"
    assert a["note"] == "Covers Zeta County and Eta County."
    lead, (a,) = _one(built, "Nuville")
    assert lead == "Nuville is in Nu County, Colorado. Colorado counts by office, and this office serves it."
    assert a["note"] == "Covers Mu County and Nu County; North Office also serves Mu County."
    lead, answers = _one(built, "Muville")
    assert lead.endswith("and these offices serve it.") and {a["name"] for a in answers} == {"North Office", "South Office"}
    assert next(a for a in answers if a["name"] == "North Office")["note"] == "One of two offices serving Mu County."


def test_a_county_with_no_count_of_its_own_is_found_by_name(built):
    assert _one(built, "Zeta County")[0] == "Zeta County is counted together with Eta County."
    lead, answers = _one(built, "Mu County")
    assert lead == "Mu County is served by North Office and South Office. Neither count is the county's alone." and len(answers) == 2
    assert _one(built, "Nu County")[0] == "Nu County is served by South Office."
    lead, (a,) = _one(built, "Zetaborough")
    assert lead == "Zetaborough is counted with Eta." and a["name"] == "Three and Five"


def test_a_county_of_a_state_without_counts_says_why_and_gives_the_states(built):
    lead, (a,) = _one(built, "Seattle")
    assert lead == "Seattle is in King County, Washington."
    assert a["text"] == f"This site has no monthly count for King County. {WHY}"
    assert re.fullmatch(r"Statewide, [\d,]+ people received SNAP in \w+ 2025, by FNA's (count|first release for the month)\.", a["note"])
    assert a["href"] is None and a["strong"] == []


def test_a_state_with_households_and_no_page_answers_with_households(built):
    _, (a,) = _one(built, "Rho County")
    assert a["text"] == "80 households in Rho County received SNAP in September 2025."
    assert a["note"] == "Georgia's report counts households and not people." and a["href"] is None and a["source"] == "From the report."
    # Its latest count is August's, and the doubt goes before the measure.
    _, (a,) = _one(built, "Sigma County")
    assert a["text"].startswith("60 households in Sigma County received SNAP in August 2025") and "doubt" in a["note"]


def test_every_state_answers_and_says_what_the_site_has_below_it(built):
    index = built["finder/index.json"]
    assert len(index["states"]) == 51 and {f"finder/{f}.json" for f in index["states"]} <= set(built)
    a = _one(built, "Alabama")[1][0]
    assert a["note"] == "This site has counts for its 2 counties." and a["href"] == "/state/ya/"
    a = _one(built, "Nevada")[1][0]
    assert ", by FNA's" in a["text"] and a["note"] == "This site has no county counts for it."
    assert {x[0]["name"] for _, x in _say(built, "Washington")} == {"Washington", "District of Columbia"}
    assert _one(built, "District of Columbia")[1][0]["note"] == "It has no counties."
    assert "households for its 2 counties" in _one(built, "Georgia")[1][0]["note"]


def test_a_partial_build_writes_no_finder_so_a_stale_one_is_never_half_a_list(built):
    assert "finder/index.json" in built and not any(rel.startswith("finder/") for rel in _finder(states=["ya"]))


def test_a_row_counted_apart_is_found_only_where_it_is_listed_and_has_no_outline():
    built = _finder(finder={**CONFIG, "counted_apart": ["ya:900"]})
    (entry,) = [e for e in built["finder/index.json"]["entries"] if e[2] == ["ya:900"]]
    a = built["finder/01.json"]["answers"]["ya:900"]
    assert entry[3] is None and a["href"] == "/unit/ya/900/" and "outline" not in a and a["note"].startswith("Not a")
    with pytest.raises(SiteDataError, match="counted_apart: .'ya:001'. are not rows counted apart"):
        _finder(finder={**CONFIG, "counted_apart": ["ya:001"]})


@real
def test_every_tribes_caseload_is_found_by_name(real_site):
    tribes = {d["source_unit_id"] for rel, d in real_site.items() if rel.startswith("units/") and not d["is_place"] and "tribe" in d["page"]["label"]}
    found = {i for _, _, ids, _ in real_site["finder/index.json"]["entries"] for i in ids}
    assert len(tribes) == 11 and tribes <= found and "al:aesap" in found and "mn:other" not in found


def test_a_corrected_name_is_the_one_found(monkeypatch):
    monkeypatch.setitem(words.DISPLAY_NAMES, "ye:a", ("North Office", "Nord Office"))
    built = _finder()
    names = {n for n, _, ids, _ in built["finder/index.json"]["entries"] if "ye:a" in ids}
    assert "Nord Office" in names and not any("North Office" in json.dumps(d) for rel, d in built.items() if rel.startswith("finder/"))


def test_a_row_that_is_no_place_is_not_found(built):
    assert not _say(built, "Specialty") and "ya:900" not in built["finder/01.json"]["answers"]


def test_one_qualification_the_doubt_before_the_people_left_out():
    left = {"ya": {**P_NOTES["ya"], "left_out": LEFT_OUT}}
    note = _one(_finder(_inputs(notes={**P_NOTES, **left})), "Alpha County")[1][0]["note"]
    assert note.startswith("This count leaves out")
    note = _one(_finder(_doubted({"2025-10"}, left_out=LEFT_OUT)), "Alpha County")[1][0]["note"]
    assert "doubt" in note and "leaves out" not in note


def test_a_state_is_in_doubt_when_its_total_is_and_not_when_a_countys_count_is():
    sites = "This site has counts for its 2 counties."
    assert _one(_finder(_doubted({"2025-10"})), "Alabama")[1][0]["note"] == sites
    base = _inputs()
    month = base.panel.filter((pl.col("source_id") == "ya") & (pl.col("measure") == "persons"))["month"].max()
    shown = _one(_finder(base), "Alabama")[1][0]["text"]
    total = pl.col("flags").list.contains("state_total") & (pl.col("source_id") == "ya")
    doubted = base.panel.with_columns(flags=pl.when(total).then(pl.concat_list("flags", pl.lit(["doubtful_value"]))).otherwise("flags"))
    a = _one(_finder(replace(base, panel=doubted)), "Alabama")[1][0]
    assert month and a["text"] == shown and "in doubt" in a["note"]


def test_a_row_of_its_own_goes_before_the_label_and_the_label_before_the_states_rows(built):
    unit = copy.deepcopy(built["units/yd/pair.json"])
    answer = unit["page"]["by_measure"]["persons"]["answer"]
    answer["left_out"] = "This count leaves out 5 people."
    assert place_answer(unit, "pair")["note"] == "Covers Zeta County and Eta County."
    answer["row_only"] = True
    assert place_answer(unit, "pair")["note"] == "This count leaves out 5 people."
    answer["doubt"] = "This figure is in doubt."
    assert place_answer(unit, "pair")["note"] == "This figure is in doubt."


def test_the_agreement_tally_is_of_people_and_leaves_out_a_month_that_is_not_compared(built):
    # Five states with 14 months both have published and Alaska with eight; Alabama's and Georgia's
    # households are not in it.
    tally = built["national.json"]["home"]["agreement"]
    assert tally["months"] == 5 * 14 + 8
    base = _inputs()
    table = base.reconciliation["yc"]
    partial = table.with_columns(gap_flag=pl.when((pl.col("measure") == "persons") & (pl.col("month") == "2025-02"))
                                 .then(pl.lit("fns_partial")).otherwise("gap_flag"))
    fewer = _finder(replace(base, reconciliation={**base.reconciliation, "yc": partial}))["national.json"]["home"]["agreement"]
    assert (fewer["within"], fewer["months"]) == (tally["within"] - 1, tally["months"] - 1)
    assert fewer["text"].startswith(f"Of the {fewer['months']} monthly totals")


@pytest.mark.parametrize("over, message", [
    ({"finder": {**CONFIG, "no_counts": {k: v for k, v in CONFIG["no_counts"].items() if k != "53"}}}, "no reason for .*53"),
    ({"finder": {**CONFIG, "no_counts": {**CONFIG["no_counts"], "01": WHY}}}, "one for .*01"),
    ({"finder": {**CONFIG, "example": {"state": "01", "id": "ya:999"}}}, "example: no answer ya:999 in finder/01.json"),
    ({"finder": {**CONFIG, "tries": [{"name": "Onetown", "state": "05"}]}}, "tries: the finder has no Onetown in state 05"),
    ({"finder": {**CONFIG, "short_names": {"Gone": "G"}}}, "no city of the Census file is named .*Gone"),
    ({"finder": {**CONFIG, "places": [{"name": "Nowhere", "county": "05999"}]}}, "no answer covers Nowhere's county 05999"),
    ({"cities": [*CITIES, _city("Lost", "01", ("01999", 30000))]}, "Lost, Alabama: no answer covers its counties .*01999"),
    ({"outlines": _Outlines("ya:003")}, "finder/01.json: no outline .*ya:003"),
])
def test_what_does_not_fit_the_panel_stops_the_build(over, message):
    with pytest.raises(SiteDataError, match=message):
        _finder(**over)


def test_the_index_has_what_the_page_opens_on_and_offers(built):
    ix = built["finder/index.json"]
    assert (ix["example"], ix["tries"]) == ({"state": "01", "id": "ya:001"}, [["Onetown", "01"]])
    assert ix["none"] == "No place by that name. A town of fewer than 25,000 people is found by its county."
    assert (ix["postal"]["01"], ix["postal"]["11"], ix["postal"]["37"]) == ("AL", "DC", "NC") and set(ix["postal"]) == set(ix["states"])


def test_the_map_says_what_the_finder_answers_and_opens_the_page_a_state_has(built):
    ix = built["finder/index.json"]
    assert set(ix["map"]) == set(ix["states"])
    for f, m in ix["map"].items():
        a = built[f"finder/{f}.json"]["answers"]["state"]
        assert m == {"text": f"{a['text']} {a['note']}", "href": a["href"]}, f
    # A state with counts below it has a page. One in the download alone, or with a total, has none.
    assert ix["map"]["01"]["href"] == "/state/ya/" and ix["map"]["13"]["href"] is ix["map"]["53"]["href"] is None


def test_the_button_names_the_page_it_opens(built):
    answers = built["finder/01.json"]["answers"]
    assert answers["ya:001"]["link"] == "Open Alpha County's page" and answers["state"]["link"].startswith("See Alabama's ")
    for rel, d in built.items():
        for a in d["answers"].values() if rel.startswith("finder/") and rel != "finder/index.json" else ():
            assert (a["link"] is None) == (a["href"] is None), (rel, a["name"])


def test_the_home_table_has_each_states_runs_of_months(built):
    rows = {r["state_fips"]: r for r in built["national.json"]["home"]["states"]}
    assert rows["04"]["coverage"] == [{"from": "2024-09", "to": "2025-10", "whole": True}]
    assert rows["53"]["coverage"] == [] and rows["13"]["own"]["coverage"][-1]["to"] == "2025-09"


def test_a_gap_ends_a_run_and_so_does_a_month_only_some_counties_have():
    from snap_panel.site.pages import coverage_runs
    assert coverage_runs({"2024-11", "2024-12", "2025-01", "2025-04", "2025-06"}, {"2025-02"}) == [
        {"from": "2024-11", "to": "2025-01", "whole": True}, {"from": "2025-02", "to": "2025-02", "whole": False},
        {"from": "2025-04", "to": "2025-04", "whole": True}, {"from": "2025-06", "to": "2025-06", "whole": True}]


@real
def test_the_ten_places_the_design_was_tried_on(real_site):
    if real_site["units/mn/44.json"]["page"]["by_measure"]["persons"]["headline"]["month"] != "2026-03":
        pytest.skip("Minnesota has a later month than the one read by eye")
    said = lambda name, state: next(  # noqa: E731
        (real_site[f"finder/{f}.json"]["leads"][lead] if lead is not None else None, [real_site[f"finder/{f}.json"]["answers"][i] for i in ids])
        for n, f, ids, lead in real_site["finder/index.json"]["entries"] if n == name and real_site["finder/index.json"]["states"][f] == state)
    assert said("Wake County", "North Carolina")[1][0]["href"] == "/unit/nc/wake/"
    assert said("Detroit", "Michigan")[0] == "Detroit is in Wayne County, Michigan. This count is for the whole county."
    assert said("Brooklyn", "New York")[1][0]["name"] == "New York City"
    assert said("Hartford", "Connecticut")[0].startswith("Hartford is in the Capitol Planning Region, Connecticut.")
    assert said("Kendall County", "Illinois")[1][0]["note"] == "Covers Kane County and Kendall County; Kane County Elgin FCRC also serves Kane County."
    mahnomen = said("Mahnomen County", "Minnesota")[1][0]
    assert mahnomen["text"] == "Minnesota counted 242 people under Mahnomen County in March 2026." and "2,192 people counted under White Earth Nation" in mahnomen["note"]
    redwood = said("Redwood County", "Minnesota")[1][0]
    assert redwood["text"].startswith("885 people") and redwood["note"].startswith("This figure is in doubt: since September 2025")
    assert "Elderly Simplified Application Project" in said("Birmingham", "Alabama")[1][0]["note"]
    lead, answers = said("Atlanta", "Georgia")
    assert "Fulton and DeKalb Counties" in lead and all("households" in a["text"] for a in answers)
    assert said("Honolulu", "Hawaii")[0] == "Honolulu is in Honolulu County, Hawaii. This count is for the whole county."
    assert said("Minnesota", "Minnesota")[1][0]["note"] == "This site has counts for its 82 counties and 2 groups of counties."
    assert "Washington publishes county figures once a year." in said("Seattle", "Washington")[1][0]["text"]


@real
def test_the_real_coverage_and_agreement(real_site):
    home = real_site["national.json"]["home"]
    # California's April, June and November 2025 each have a county row nulled as a copy (docs/sources/ca.md).
    runs = next(r["coverage"] for r in home["states"] if r["name"] == "California")
    assert [r["from"] for r in runs if not r["whole"]] == ["2025-04", "2025-06", "2025-11"] and runs[0]["from"] == "2024-05"
    # Indiana's counties have persons in every month, whatever months their applications have.
    indiana = next(r["coverage"] for r in home["states"] if r["name"] == "Indiana")
    assert [(r["from"], r["whole"]) for r in indiana] == [("2023-01", True)]
    # Every month compared is flagged fns_gap or within tolerance.
    panel = pl.read_parquet(PANEL_DIR / "panel.parquet", columns=["source_id", "month", "measure", "flags"])
    states = [r["source_id"] for r in home["states"] if r["source_id"]]
    gaps = panel.filter(pl.col("source_id").is_in(states) & (pl.col("measure") == "persons") & pl.col("flags").list.contains("fns_gap"))
    assert home["agreement"]["months"] - home["agreement"]["within"] == gaps.select("source_id", "month").unique().height


@real
def test_every_real_place_with_a_page_is_found_and_no_answer_has_two_qualifications(real_site):
    pages = {f"/unit/{d['source_id']}/{rel.split('/')[-1][:-5]}/" for rel, d in real_site.items() if rel.startswith("units/") and d["is_place"]}
    index = real_site["finder/index.json"]
    found = {real_site[f"finder/{f}.json"]["answers"][i]["href"] for _, f, ids, _ in index["entries"] for i in ids}
    assert pages <= found
    for f in index["states"]:
        for a in real_site[f"finder/{f}.json"]["answers"].values():
            assert not (a["note"] and "in doubt" in a["note"] and "leaves out" in a["note"]), a
    names = [(n, f, tuple(ids)) for n, f, ids, _ in index["entries"]]
    assert len(names) == len(set(names))
