"""The restructured pages' data (site/pages.py, site/words.py; docs/site/design.md,
*Decisions (2026-12-03)*): the rules on rows built by hand, then a synthetic panel of
four states whose expected values are worked in the comments, then the hand-written
notes and the real panel, the last skipped when data/panel/panel.parquet is absent."""

import json
import re
from datetime import date

import polars as pl
import pytest

from snap_panel.crosswalk.states import STATE_FIPS
from snap_panel.panel import SCHEMA as PANEL_SCHEMA
from snap_panel.paths import PANEL_DIR
from snap_panel.site import commands, pages, words
from snap_panel.site.data import Inputs, SiteDataError, build_national, build_site, build_state
from snap_panel.site.dictionary import DEFINITIONS, FLAGS, MEASURES, measure_clause
from snap_panel.site.pages import PageError, Row, agreement, change, changes, check_claims, headline_month
from snap_panel.validate.reconcile import reconcile

FNS = "fns_state_monthly"


def _row(value, *flags, segment="series", usable=True):
    return Row(value, frozenset(flags), segment, usable)


# --- the rules, on rows built by hand -------------------------------------------------


def test_the_headline_month_skips_a_one_month_event_and_an_incomplete_month():
    # December has no complete count and November is the shutdown month, so the headline
    # sits on October, the latest month with neither.
    rows = {"2025-09": _row(900), "2025-10": _row(850), "2025-11": _row(820, "shutdown_nov2025"),
            "2025-12": _row(None, "partial_month", usable=False)}
    assert headline_month(rows) == "2025-10"
    # Each of the four event flags is skipped, and a month with a count that is not usable is too.
    for flag in ("shutdown_nov2025", "issuance_delayed", "unexplained_spike", "disaster_period"):
        assert headline_month({"2025-09": _row(900), "2025-10": _row(850, flag)}) == "2025-09", flag
    assert headline_month({"2025-09": _row(900), "2025-10": _row(850, usable=False)}) == "2025-09"
    assert headline_month({"2025-10": _row(None)}) is None


def test_a_change_is_not_printed_across_a_break_from_a_missing_month_or_at_an_event():
    rows = {
        "2024-10": _row(1000), "2024-11": _row(800, "disaster_period"), "2025-07": _row(1000),
        "2025-09": _row(600, "series_break", "after_series_break", segment="after_series_break"),
        "2025-10": _row(540, "after_series_break", segment="after_series_break"),
        "2025-11": _row(500, "shutdown_nov2025", "after_series_break", segment="after_series_break"),
        "2025-12": _row(None, "not_reported", "after_series_break", segment="after_series_break", usable=False),
    }
    # 540 / 600 - 1 = -10 inside the new series.
    assert change(rows, "2025-09", "2025-10") == (pytest.approx(-10.0), None)
    # July 2025 and October 2025 are on either side of the September break.
    assert change(rows, "2025-07", "2025-10") == (None, ("break", "2025-09"))
    # No row at all, and a row with no count.
    assert change(rows, "2024-09", "2025-07") == (None, ("missing", "2024-09"))
    assert change(rows, "2025-09", "2025-12") == (None, ("missing", "2025-12"))
    # From an event month, and to one.
    assert change(rows, "2024-11", "2025-07") == (None, ("event", "2024-11"))
    assert change(rows, "2025-09", "2025-11") == (None, ("event", "2025-11"))
    assert pages.reason_words(("event", "2024-11"), rows) == "November 2024 is marked as a disaster period"
    assert pages.reason_words(("break", "2025-09"), rows) == "the two months are on either side of the September 2025 break"
    # A count of zero is a base no percent can be taken from, and it is not called missing.
    assert change({"2025-07": _row(0), "2025-10": _row(5)}, "2025-07", "2025-10") == (None, ("zero", "2025-07"))


def test_the_twelve_month_base_is_the_same_calendar_month_a_year_earlier():
    # October 2025 against October 2024 (1300), not September (1000) or November (1100):
    # 850 / 1300 - 1 = -34.615385. From July 2025: 850 / 1000 - 1 = -15.
    rows = {"2024-09": _row(1000), "2024-10": _row(1300), "2024-11": _row(1100), "2025-07": _row(1000), "2025-10": _row(850)}
    twelve, july = changes(rows, "2025-10")
    assert (twelve["key"], twelve["from_month"], twelve["to_month"]) == ("twelve_months", "2024-10", "2025-10")
    assert twelve["pct"] == pytest.approx(-34.615385, abs=1e-6) and twelve["text"] == "−34.6%"
    assert twelve["label"] == "October 2024 to October 2025"
    assert (july["key"], july["from_month"], july["text"], july["label"]) == ("july_2025", "2025-07", "−15.0%", "July 2025 to October 2025")
    # In July 2026 the two are one change, and at or before July 2025 there is none from it.
    rows = {"2025-07": _row(1000), "2026-07": _row(1100)}
    (only,) = changes(rows, "2026-07")
    assert (only["from_month"], only["text"]) == ("2025-07", "+10.0%")
    assert [c["key"] for c in changes({"2024-07": _row(900), "2025-07": _row(1000)}, "2025-07")] == ["twelve_months"]


def test_numbers_and_months_are_said_one_way():
    assert words.signed_pct(-33.14) == "−33.1%" and words.signed_pct(2.0) == "+2.0%" and words.signed_pct(0.04) == "0.0%"
    assert words.signed_pct(None) == "—" and words.count(1234567) == "1,234,567" and words.count(None) == "—"
    assert words.month_name("2026-10") == "October 2026" and words.date_name("2026-12-02") == "December 2, 2026"
    assert words.month_list(["2026-10", "2026-09"]) == "September and October 2026"
    assert words.month_list(["2025-01", "2025-02", "2025-03", "2025-06"]) == "January to March and June 2025"
    assert words.month_list(["2025-11", "2026-03"]) == "November 2025 and March 2026"
    assert words.add_months("2026-01", -12) == "2025-01" and words.add_months("2025-12", 1) == "2026-01"


def test_agreement_is_the_same_or_within_the_largest_difference_rounded_up():
    assert agreement({"2025-07": (1000, 1000), "2025-08": (940, 940)}) == {"kind": "same", "pct": 0.0, "months": 2, "first": "2025-07", "last": "2025-08"}
    # 1011 / 1000 - 1 = 1.1 percent and 850 / 840 - 1 = 1.190476: within 1.2, never 1.1.
    a = agreement({"2025-07": (1000, 1000), "2025-08": (1011, 1000), "2025-10": (850, 840)})
    assert (a["kind"], a["pct"], a["months"]) == ("within", 1.2, 3)
    # One household in 10,000 is not "the same": within 0.1.
    assert agreement({"2025-02": (10001, 10000), "2025-03": (500, 500)})["kind"] == "within"
    assert agreement({"2025-02": (10001, 10000)})["pct"] == 0.1
    assert agreement({}) is None
    assert pages.agreement_words({"kind": "same", "pct": 0.0}) == "the same in every month both have published"
    assert pages.agreement_words({"kind": "within", "pct": 0.2}, "2025-07") == "within 0.2 percent of each other in every month both have published since July 2025"


PAIRS = {"2025-06": (1030, 1000), "2025-07": (1025, 1000), "2025-08": (1000, 1000), "2025-09": (960, 1000), "2025-10": (1100, 1000)}
# percent differences: June +3.0, July +2.5, August 0, September -4.0, October +10.0


@pytest.mark.parametrize("check", [
    {"same": True, "months": ["2025-08"]},
    {"same": True, "except": ["2025-06", "2025-07", "2025-09", "2025-10"]},
    {"within": 4, "except": ["2025-10"]},
    {"upto": 10},
    {"between": [2, 3], "side": "above", "to": "2025-07"},  # 3.0 and 2.5, which rounds to 2
    {"between": [4, 4], "side": "below", "months": ["2025-09"]},
    {"beyond": 9, "side": "above", "from": "2025-10"},
    {"beyond": 2, "except": ["2025-08"]},
    {"outside": ["2025-06", "2025-07", "2025-09", "2025-10"]},
    {"within": 3, "share": "most"},  # three of five
])
def test_a_claim_the_series_bears_out_passes(check):
    check_claims("xx", [check], PAIRS)


@pytest.mark.parametrize(("check", "match"), [
    ({"same": True}, "no longer match"),
    ({"within": 2.9, "except": ["2025-10"]}, "no longer match"),
    ({"between": [2, 3], "side": "above", "to": "2025-08"}, "no longer match"),  # August is 0
    ({"between": [2, 3], "side": "below", "to": "2025-07"}, "no longer match"),
    ({"outside": ["2025-09", "2025-10"]}, "more than 2 percent"),
    ({"within": 2, "share": "most"}, "no longer match"),  # one of five
    ({"within": 4, "except": ["2025-10", "2025-08"]}, "excepts"),  # August is within 4: no exception
    ({"within": 4, "except": ["2024-01"]}, "do not share"),
    ({"between": [2, 3]}, "side"),
    ({"roughly": 3}, "a check is one of"),
])
def test_a_claim_the_series_contradicts_stops_the_build(check, match):
    with pytest.raises(PageError, match=match):
        check_claims("xx", [check], PAIRS)


def test_every_flag_has_a_phrase_or_an_explicit_none_and_a_glossary_term():
    # By name, so a flag added to the dictionary without a decision here fails.
    assert set(words.FLAG_PHRASES) == set(FLAGS)
    assert set(words.GLOSSARY) == set(FLAGS)
    assert words.FLAG_PHRASES["fns_gap"] is None and words.flag_phrase("fns_gap") is None
    assert words.flag_phrase("partial_month", one="parish", many="parishes") == "Not every parish reported"
    with pytest.raises(words.WordsError, match="no phrase for the flag brand_new_flag"):
        words.flag_phrase("brand_new_flag")
    # The glossary keeps a code name out of its text and in `codes`; two flags can share a term.
    g = {e["term"]: e for e in words.glossary(["fns_initial", "fns_preliminary", "partial_month"])}
    assert g["First release"]["codes"] == ["fns_preliminary", "fns_initial"]
    for e in g.values():
        words.check_words(e, "glossary")


@pytest.mark.parametrize("text", [
    "The month carries fns_gap.", "Three units are missing.", "24 jurisdictions report.", "During the funding lapse.",
    "The month is flagged.", "It carries `shutdown_nov2025`.", "One Unit reports.",
])
def test_a_word_the_pages_do_not_use_is_refused(text):
    with pytest.raises(words.WordsError):
        words.check_words({"sentence": text}, "x")


def test_identifiers_and_ordinary_words_pass_the_refusal():
    words.check_words({"sentence": "The community reported late.", "codes": ["fns_gap"], "source_unit_id": "xa:units",
                       "rows": [{"name": "Unit 4 Office", "label": "not a county; cases with no county"}]}, "x")


def test_the_adults_and_children_clauses_and_the_dictionary_say_the_same():
    # The dictionary's two entries, as ruled on in docs/site/dictionary-review-2026-10.md, are
    # assembled from the groups the clauses are keyed by.
    assert MEASURES["persons_adults"] == (
        "Recipients the source counts as adults: 18 and over where it says so (Louisiana, South Dakota, and Oregon's persons "
        "less those under 18), over 22 in Ohio, undefined in Arizona, Florida, Michigan and New Jersey; Missouri's is persons less children.")
    assert MEASURES["persons_children"] == (
        "Recipients the source counts as children: under 18 where it says so (Louisiana, Oregon, South Dakota), under 22 and "
        "living with a parent in Ohio, undefined in Arizona, Florida, Michigan and New Jersey; Missouri's probably excludes "
        "disabled children (docs/sources/mo.md).")
    name = {"az": "Arizona", "fl": "Florida", "la": "Louisiana", "mi": "Michigan", "mo": "Missouri", "nj": "New Jersey",
            "oh": "Ohio", "or": "Oregon", "sd": "South Dakota"}
    for measure, groups in DEFINITIONS.items():
        seen = set()
        for said, clauses in groups:
            # A group's words in the dictionary name exactly the states its clauses are for.
            assert {st for st, n in name.items() if n in said} == set(clauses), (measure, said)
            for st, clause in clauses.items():
                assert clause.startswith(name[st]) and len(clause.split()) <= 15, clause
                assert measure_clause(measure, st) == clause
            seen |= set(clauses)
        assert seen == set(name), measure
    undefined = dict(DEFINITIONS["persons_adults"])["undefined in Arizona, Florida, Michigan and New Jersey"]
    assert undefined["az"] == "Arizona's report does not say who it counts as an adult."
    assert measure_clause("persons", "az") is None
    with pytest.raises(KeyError):
        measure_clause("persons_adults", "tx")


# --- a synthetic panel -------------------------------------------------------------------

MONTHS = [f"{y}-{m:02d}" for y, m in [(2024, 9), (2024, 10), (2024, 11), (2024, 12)] + [(2025, m) for m in range(1, 13)]]
PUBLISHED = MONTHS[:-2]  # FNA has published through October 2025


def _flat(value, **changes_):
    return {**dict.fromkeys(PUBLISHED, value), **changes_}


# FNA persons. 01 (Alabama): 1000, but 1300 in October 2024, then 940, 880 and 840, the last a
# first release. 02 (Alaska): 1000, and 990 in October 2025. 04 (Arizona): 500, then 600 and 540.
# Every other jurisdiction a flat 1000. November and December 2025 are not published for any.
FNS_OF = {
    "01": _flat(1000, **{"2024-10": 1300, "2025-08": 940, "2025-09": 880, "2025-10": 840}),
    "02": _flat(1000, **{"2025-10": 990}),
    "04": _flat(500, **{"2025-09": 600, "2025-10": 540}),
}
# Alabama (ya): two counties and a row that is no place. October 2024 is high (800 + 400 + 100 =
# 1300), July 2025 is 600 + 300 + 100 = 1000, October 2025 is 500 + 250 + 100 = 850. November
# 2025 is the shutdown month (820) and December is incomplete, so October is the headline.
YA = {
    "ya:001": ("01001", {**_flat(600, **{"2024-10": 800, "2025-08": 560, "2025-09": 520, "2025-10": 500}),
                         "2025-11": (480, ("shutdown_nov2025", "fns_missing")), "2025-12": (470, ("partial_month", "fns_partial"))}),
    "ya:003": ("01003", {**_flat(300, **{"2024-10": 400, "2025-08": 280, "2025-09": 260, "2025-10": 250}),
                         "2025-11": (240, ("shutdown_nov2025", "fns_missing")), "2025-12": (None, ("partial_month", "not_reported", "fns_partial"))}),
    "ya:900": (None, {**_flat(100), "2025-11": (100, ("shutdown_nov2025", "fns_missing")), "2025-12": (100, ("partial_month", "fns_partial"))}),
}
# Alaska (yb): one county from February 2025, behind FNA: 1000 to July, 950, then 900 in September.
YB = {"yb:013": ("02013", {**{m: 1000 for m in MONTHS[5:11]}, "2025-08": 950, "2025-09": 900})}
# Arizona (yc): equal to FNA in every month, with a break in September 2025.
YC = {"yc:001": ("04001", {**_flat(500), "2025-09": (600, ("series_break", "after_series_break")), "2025-10": (540, ("after_series_break",))})}
# Arkansas (yd): a county and a row of two counties; October 2024 is a disaster month (200 + 500),
# every other month 300 + 600 = 900 until October 2025, 270 + 540 = 810.
YD = {
    "yd:001": ("05001", _flat(300, **{"2024-10": (200, ("disaster_period",)), "2025-10": 270})),
    "yd:pair": (None, _flat(600, **{"2024-10": (500, ("disaster_period",)), "2025-10": 540})),
}
P_NOTES = {
    "ya": {"checked": date(2026, 10, 23), "source": "Two counties and a Specialty row, from the department's report.",
           "ratio": "ya ratio sentence", "series": None, "not_places": {"ya:900": "not a county; cases with no county"},
           "short": {"persons": {"text": "Alabama's count matches FNA's in every month but October 2025.",
                                 "check": [{"same": True, "except": ["2025-10"]}]}}},
    "yb": {"checked": date(2026, 10, 23), "source": "One borough.", "ratio": None, "series": None},
    "yc": {"checked": date(2026, 10, 24), "source": "One county.", "ratio": None, "series": None,
           "break": "In September 2025 Arizona's total rose {rose} percent, so changes across that month are not printed."},
    "yd": {"checked": date(2026, 10, 23), "source": "One county and a row of two.", "ratio": None, "series": None},
}
P_POPEST = pl.DataFrame({"county_fips": ["01001", "01003", "02013", "04001", "05001", "05003", "05005"], "year": [2025] * 7,
                         "measure": ["population"] * 7, "value": [10000, 8000, 5000, 6000, 3000, 2000, 4000]})
P_COUNTIES = {"01001": "Alpha County", "01003": "Beta County", "02013": "Gamma Borough", "04001": "Delta County",
              "05001": "Epsilon County", "05003": "Zeta County", "05005": "Eta County"}
P_FETCHES = {"ya": [{"date": "2026-10-01", "stored": True}, {"date": "2026-10-02", "stored": True}, {"date": "2026-10-09", "stored": False}]}
P_GENERAL = [{"id": "fna-revisions", "title": "FNA revises its latest months", "text": "The month tables mark the newest months as a first release."}]


def _frame(rows):
    return pl.DataFrame(
        [{"state_fips": s, "county_fips": c, "source_unit_id": u, "month": m, "measure": "persons", "value": v,
          "source_id": src, "vintage": "2026-10-09", "raw_sha256": f"sha-{u}-{m}", "flags": list(f)}
         for s, c, u, m, v, src, f in rows], schema=PANEL_SCHEMA)


def _state(src, fips, table):
    out = []
    for unit, (county, by_month) in table.items():
        for m, v in by_month.items():
            value, flags = v if isinstance(v, tuple) else (v, ())
            out.append((fips, county, unit, m, value, src, flags))
    return out


def _fns():
    out = []
    for fips in STATE_FIPS.values():
        series = FNS_OF.get(fips, _flat(1000))
        for m in MONTHS:
            v = series.get(m)
            flags = ("not_reported",) if v is None else ("fns_initial",) if m == "2025-10" and fips == "01" else ()
            out.append((fips, None, f"fns:{fips}", m, v, FNS, flags))
    return out


def _inputs(notes=P_NOTES, ya=YA, **over):
    fips = {"ya": "01", "yb": "02", "yc": "04", "yd": "05"}
    fns = _frame(_fns())
    states = _frame(_state("ya", "01", ya) + _state("yb", "02", YB) + _state("yc", "04", YC) + _state("yd", "05", YD))
    fields = dict(
        panel=pl.concat([fns, states]),
        reconciliation={st: reconcile(states.filter(pl.col("source_id") == st), fns, f).table for st, f in fips.items()},
        state_fips=fips,
        unit_names={"ya:001": "One County", "ya:003": "Three County", "ya:900": "Specialty", "yb:013": "Thirteen", "yc:001": "One",
                    "yd:001": "One", "yd:pair": "Three and Five"},
        popest=P_POPEST, members={"yd:pair": ("05003", "05005")}, county_names=P_COUNTIES, combined={}, notes=notes,
        # October 2025: Alabama's two counties were read from two files; its Specialty row's file is not in the log.
        archive_paths={"sha-ya:001-2025-10": ["data/raw/ya/2026-10-01/a.pdf"], "sha-ya:003-2025-10": ["data/raw/ya/2026-10-02/b.pdf"],
                       "sha-ya:001-2025-09": ["data/raw/ya/2026-10-01/a.pdf"]},
        built_from={"panel_sha256": "test"}, notes_general=P_GENERAL, fetches=P_FETCHES,
    )
    return Inputs(**{**fields, **over})


ALL = ["ya", "yb", "yc", "yd"]


@pytest.fixture(scope="module")
def site():
    return build_site(_inputs(), ALL)


def _persons(site, st):
    return site[f"states/{st}.json"]["page"]["by_measure"]["persons"]


def _table_month(block, month):
    return next(r for r in block["months"] if r["month"] == month)


def test_the_state_headline_is_a_count_with_its_month_and_two_changes(site):
    page = site["states/ya.json"]["page"]
    assert page["opens_on"] == "persons" and [m["key"] for m in page["measures"]] == ["persons"]
    h = _persons(site, "ya")["headline"]
    # October 2025, not November (the shutdown month, 820) or December (incomplete).
    assert (h["month"], h["value"], h["text"]) == ("2025-10", 850, "850")
    assert h["label"] == "People receiving SNAP, October 2025, Alabama's count"
    twelve, july = h["changes"]
    # 850 / 1300 - 1 = -34.615385 from October 2024; 850 / 1000 - 1 = -15 from July 2025.
    assert (twelve["label"], twelve["text"]) == ("October 2024 to October 2025", "−34.6%")
    assert twelve["pct"] == pytest.approx(-34.615385, abs=1e-6)
    assert (july["label"], july["text"]) == ("July 2025 to October 2025", "−15.0%")
    assert h["note"] is None
    # 850 of the two counties' 10,000 + 8,000 residents: 4.722222 percent.
    assert h["share"] == {"pct": pytest.approx(4.722222, abs=1e-6), "text": "4.7%", "label": "Share of Alabama's 18,000 residents (2025)"}


def test_the_comparison_sentence_when_the_state_is_ahead_of_fna_behind_it_and_level(site):
    # Ahead: Alabama has a count for November 2025 and FNA stops at October, a first release.
    # 850 / 840 - 1 = 1.190476 percent.
    ya = _persons(site, "ya")["comparison"]
    assert ya["sentence"] == ("FNA counted 840 people for October 2025, its latest month and a first release. "
                              "Alabama's count for that month was 1.2 percent higher.")
    assert (ya["month"], ya["first_release"]) == ("2025-10", True) and ya["difference_pct"] == pytest.approx(1.190476, abs=1e-6)
    assert ya["text"] == ya["sentence"] + " Alabama's count matches FNA's in every month but October 2025."
    # Behind: Alaska stops at September and FNA has October. 900 / 1000 - 1 = -10. September is
    # no first release, so the sentence does not call it one.
    yb = _persons(site, "yb")["comparison"]
    assert yb["sentence"] == ("FNA counted 1,000 people for September 2025, the latest month both have published. "
                              "Alaska's count for that month was 10.0 percent lower.")
    assert yb["first_release"] is False and yb["short"] is None and yb["text"] == yb["sentence"]
    # Level: Arizona and FNA both end in October, equal.
    yc = _persons(site, "yc")["comparison"]
    assert yc["sentence"] == "FNA counted 540 people for October 2025. Arizona's count for that month was the same."


def test_a_first_release_is_said_only_of_a_month_that_is_one(site):
    said = {st: "first release" in _persons(site, st)["comparison"]["sentence"] for st in ALL}
    assert said == {"ya": True, "yb": False, "yc": False, "yd": False}
    ya, yd = _persons(site, "ya"), _persons(site, "yd")
    assert _table_month(ya, "2025-10")["notes"] == ["FNA's count is a first release"]
    assert _table_month(ya, "2025-09")["notes"] == [] and _table_month(yd, "2025-10")["notes"] == []
    assert ya["chart"]["note"] == "Hollow points are FNA's first release and will be revised."
    assert yd["chart"]["note"] is None


def test_agreement_with_fna_is_computed_for_each_state(site):
    # Arizona equals FNA in all 14 published months; Alabama in 13, with October 2025 1.19 percent off.
    yc, ya = _persons(site, "yc"), _persons(site, "ya")
    assert yc["agreement"] == {"kind": "same", "pct": 0.0, "months": 14, "first": "2024-09", "last": "2025-10"}
    assert yc["chart"]["note"] == "The two lines overlap. The counts are the same in every month both have published."
    assert (ya["agreement"]["kind"], ya["agreement"]["pct"], ya["agreement"]["months"]) == ("within", 1.2, 14)
    assert "overlap" not in ya["chart"]["note"]
    home = {r["name"]: r for r in site["national.json"]["home"]["states"]}
    # Over the last twelve shared months: Arizona the same; Alabama within 2 percent; Alaska 5
    # percent off in August; Arkansas 10 percent off throughout.
    assert [home[n]["against_fna"] for n in ("Arizona", "Alabama", "Alaska", "Arkansas")] == [
        "the same", "within 2 percent", "differs, see notes", "differs, see notes"]


def test_a_change_that_is_not_printed_says_why_once(site):
    # Alaska's series starts in February 2025: nothing for September 2024. 900 / 1000 - 1 = -10 from July.
    h = _persons(site, "yb")["headline"]
    assert [(c["text"], c["reason"]) for c in h["changes"]] == [("—", "there is no count for September 2024"), ("−10.0%", None)]
    assert h["note"] == "A dash is printed because there is no count for September 2024."
    # Arkansas: October 2024 is a disaster month. 810 / 900 - 1 = -10 from July 2025.
    h = _persons(site, "yd")["headline"]
    assert [(c["text"], c["reason"]) for c in h["changes"]] == [("—", "October 2024 is marked as a disaster period"), ("−10.0%", None)]
    # Arizona: both changes cross the September 2025 break, and the break sentence says so in
    # place of the note. 600 / 500 - 1 = 20.
    yc = _persons(site, "yc")
    assert [c["text"] for c in yc["headline"]["changes"]] == ["—", "—"]
    assert {c["reason"] for c in yc["headline"]["changes"]} == {"the two months are on either side of the September 2025 break"}
    assert yc["headline"]["note"] is None and yc["break_month"] == "2025-09"
    assert yc["break_sentence"] == "In September 2025 Arizona's total rose 20.0 percent, so changes across that month are not printed."
    assert yc["chart"]["rules"] == [{"month": "2025-07", "label": "July 2025"}, {"month": "2025-09", "label": "New series, September 2025"}]


def test_the_month_table_says_flags_in_words_and_lists_each_months_files(site):
    ya = _persons(site, "ya")
    files = site["states/ya.json"]["page"]["files"]
    assert files == [
        {"path": "data/raw/ya/2026-10-01/a.pdf", "name": "a.pdf", "fetched_on": "2026-10-01", "fetched_text": "Fetched on October 1, 2026"},
        {"path": "data/raw/ya/2026-10-02/b.pdf", "name": "b.pdf", "fetched_on": "2026-10-02", "fetched_text": "Fetched on October 2, 2026"},
    ]
    # October's two counties were read from two files, September's from one, August's from none on file.
    october = _table_month(ya, "2025-10")
    assert october["files"] == [0, 1] and _table_month(ya, "2025-09")["files"] == [0] and _table_month(ya, "2025-08")["files"] == []
    assert (october["state_value"], october["fns_value"]) == (850, 840) and october["difference_pct"] == pytest.approx(1.190476, abs=1e-6)
    # Newest first. December is incomplete: no state count, and its words. November is the
    # shutdown month, which FNA has not published.
    assert [r["month"] for r in ya["months"]][:3] == ["2025-12", "2025-11", "2025-10"]
    december, november = _table_month(ya, "2025-12"), _table_month(ya, "2025-11")
    assert december["state_value"] is None and december["notes"] == ["Not every county reported"]
    assert november["state_value"] == 820 and november["fns_value"] is None and november["difference_pct"] is None
    assert november["notes"] == ["FNA has not yet published this month", "Government shutdown month"]
    # Alaska's months after September: FNA has October and the state does not.
    assert _table_month(_persons(site, "yb"), "2025-10")["notes"] == ["Alaska has not yet published this month"]
    # A flag on some rows only says how many: Arkansas's disaster month is on both of its rows,
    # so it carries no count.
    assert _table_month(_persons(site, "yd"), "2024-10")["notes"] == ["Marked as a disaster period"]


def test_the_table_of_rows_carries_each_rows_count_changes_and_what_it_is(site):
    page = site["states/ya.json"]["page"]
    ya = _persons(site, "ya")
    rows = {r["source_unit_id"]: r for r in ya["rows"]}
    # ya:001: 500 in October 2025; 500 / 800 - 1 = -37.5; 500 / 600 - 1 = -16.666667; 500 of 10,000
    # residents; -37.5 - (-34.615385) = -2.884615 points from the state.
    assert rows["ya:001"] == {"source_unit_id": "ya:001", "value": 500, "change_12_pct": pytest.approx(-37.5),
                              "change_july_pct": pytest.approx(-16.666667, abs=1e-6), "share_pct": pytest.approx(5.0),
                              "deviation_pts": pytest.approx(-2.884615, abs=1e-6)}
    # The Specialty row is flat at 100 and is no place: no share, and words for its name cell.
    assert (rows["ya:900"]["change_12_pct"], rows["ya:900"]["share_pct"]) == (0.0, None)
    named = {r["source_unit_id"]: r for r in page["rows"]}
    assert named["ya:900"] == {"source_unit_id": "ya:900", "name": "Specialty", "is_place": False, "label": "not a county; cases with no county"}
    assert named["ya:001"]["label"] is None
    assert ya["rows_caption"] == "Counts are for October 2025. Changes are from October 2024 and from July 2025."
    assert ya["change_columns"] == [{"key": "change_12_pct", "label": "From October 2024"}, {"key": "change_july_pct", "label": "From July 2025"}]
    assert (page["rows_heading"], page["places"], page["places_text"], page["row_words"]) == ("Counties (2)", 2, "2 counties", {"one": "county", "many": "counties"})
    assert "sparkline" not in json.dumps(page)
    # A row that covers two counties says which; Arkansas has one county and one such row.
    yd = site["states/yd.json"]["page"]
    assert {r["source_unit_id"]: r["label"] for r in yd["rows"]} == {"yd:001": None, "yd:pair": "covers Zeta County and Eta County"}
    assert (yd["rows_heading"], yd["places_text"]) == ("Counties and combined rows (2)", "1 county and 1 combined row")


def test_a_row_that_is_no_place_needs_its_words():
    notes = {**P_NOTES, "ya": {k: v for k, v in P_NOTES["ya"].items() if k != "not_places"}}
    with pytest.raises(SiteDataError, match=r"\[ya\] ya:900 is not a place and has no words"):
        build_site(_inputs(notes=notes), ["ya"])
    notes = {**P_NOTES, "yb": {**P_NOTES["yb"], "not_places": {"yb:013": "not a county"}}}
    with pytest.raises(SiteDataError, match=r"\[yb\].*places or absent"):
        build_site(_inputs(notes=notes), ["yb"])


def test_the_map_is_shaded_by_the_first_change_the_state_prints(site):
    # Alabama: the twelve-month change, centered on the state's -34.6. The rows sit 2.884615 and
    # 34.615385 points from it; the key's half-width is the 90th percentile rounded up, at least 1.
    m = _persons(site, "ya")["map"]
    assert (m["drawn"], m["change_key"], m["title"]) == (True, "change_12_pct", "Change in each county, October 2024 to October 2025")
    assert m["center_pct"] == pytest.approx(-34.615385, abs=1e-6) and m["ticks"][1]["label"] == "−34.6%, Alabama"
    # Alaska prints no twelve-month change, so its map is of the change from July 2025.
    m = _persons(site, "yb")["map"]
    assert (m["change_key"], m["title"], m["extent_pts"]) == ("change_july_pct", "Change in each county, July 2025 to September 2025", 1.0)
    # Arizona prints neither: no map, and a sentence saying why.
    assert _persons(site, "yc")["map"] == {
        "drawn": False, "change_key": None,
        "sentence": "No map is drawn. It would shade each county by its change to October 2025, and the two months are on either side of the September 2025 break."}


def test_the_county_page_opens_with_sentences(site):
    one = site["units/ya/001.json"]["page"]
    assert (one["title"], one["label"], one["state"], one["opens_on"]) == ("Alpha County", None, "Alabama", "persons")
    b = one["by_measure"]["persons"]
    # 500 of 10,000 residents; -37.5 from October 2024 and 500 / 600 - 1 = -16.666667 from July 2025.
    assert b["sentence"] == ("500 people in Alpha County received SNAP in October 2025, 5.0 percent of residents. "
                             "That is 37.5 percent fewer than in October 2024 and 16.7 percent fewer than in July 2025. "
                             "Across Alabama the changes over the same months were −34.6 and −15.0 percent.")
    assert b["chart"]["title"] == "People receiving SNAP in Alpha County, by month"
    # Indexed to September 2024, the first month both are drawn: 600 and 1000. October 2024 is 800 and 1300.
    assert (b["index"]["base_month"], b["index"]["months"][:2]) == ("2024-09", ["2024-09", "2024-10"])
    assert b["index"]["unit"][:2] == [100.0, pytest.approx(133.333333, abs=1e-6)] and b["index"]["state"][:2] == [100.0, pytest.approx(130.0)]
    # The index stops at November 2025 (480 of 600), the last month drawn; December is incomplete.
    assert b["index"]["months"][-1] == "2025-11" and b["index"]["unit"][-1] == pytest.approx(80.0)
    assert b["month_notes"] == {"2025-11": ["Government shutdown month"], "2025-12": ["Not every county reported"]}
    assert one["facts"] == [{"label": "County FIPS code", "text": "01001"}, {"label": "Population, 2025", "text": "10,000"}]
    # A row that is no place has no share and says what it is.
    off = site["units/ya/900.json"]["page"]
    assert off["label"] == "not a county; cases with no county" and off["facts"] == []
    assert off["by_measure"]["persons"]["sentence"].startswith("100 people were in Alabama's Specialty row in October 2025. ")
    assert off["by_measure"]["persons"]["headline"]["share"] is None
    assert off["by_measure"]["persons"]["chart"]["title"] == "People receiving SNAP in Alabama's Specialty row, by month"
    # Arkansas's county: 270 / 300 - 1 = -10 from July, and no change from the disaster month.
    s = site["units/yd/001.json"]["page"]["by_measure"]["persons"]["sentence"]
    assert s == ("270 people in Epsilon County received SNAP in October 2025, 9.0 percent of residents. "
                 "That is 10.0 percent fewer than in July 2025. "
                 "No change from October 2024 is printed because October 2024 is marked as a disaster period. "
                 "Across Arkansas the change from July 2025 was −10.0 percent.")


def test_the_home_table_has_all_51_and_the_country_as_a_count(site):
    home = site["national.json"]["home"]
    rows = home["states"]
    assert len(rows) == 51 and [r["name"] for r in rows] == sorted(r["name"] for r in rows)
    by = {r["name"]: r for r in rows}
    assert sum(1 for r in rows if r["whose"] == "state") == 4
    al = by["Alabama"]
    assert (al["whose"], al["source_id"], al["county_data"], al["measure"], al["month"], al["month_label"], al["value"]) == (
        "state", "ya", "2 counties", "persons", "2025-10", "October 2025", 850)
    assert al["change_12_pct"] == pytest.approx(-34.615385, abs=1e-6) and al["change_july_pct"] == pytest.approx(-15.0)
    assert al["held"] == "September 2024 to November 2025"
    # FNA's own count beside it, for the tile map: 840 / 1300 - 1 = -35.384615.
    assert (al["fna"]["month"], al["fna"]["value"], al["fna"]["first_release"]) == ("2025-10", 840, True)
    assert al["fna"]["change_12_pct"] == pytest.approx(-35.384615, abs=1e-6)
    # A state with no county data: FNA's count, its months and its two changes.
    wy = by["Wyoming"]
    assert (wy["whose"], wy["source_id"], wy["county_data"], wy["month_label"], wy["value"], wy["against_fna"]) == (
        "fna", None, "state total only", "October 2025 (FNA)", 1000, None)
    assert (wy["change_12_pct"], wy["change_july_pct"], wy["held"]) == (0.0, 0.0, "September 2024 to October 2025")
    assert (by["Alaska"]["change_12_pct"], by["Alaska"]["change_july_pct"]) == (None, pytest.approx(-10.0))
    # The country: 47 x 1000 + 840 + 990 + 540 + 1000 = 50,370 in October 2025, a first release;
    # 50,800 in October 2024 (-0.846457) and 50,500 in July 2025 (-0.257426).
    c = home["country"]["headline"]
    assert (c["month"], c["value"], c["text"], c["label"]) == ("2025-10", 50370, "50,370", "October 2025, first release")
    assert [(x["label"], x["text"]) for x in c["changes"]] == [("October 2024 to October 2025", "−0.8%"), ("July 2025 to October 2025", "−0.3%")]
    # Coverage: four states; 2 + 1 + 1 + 2 places; three series start in September 2024; the latest
    # count is Alabama's November; the four states' FNA counts in July 2025 are 3,500 of 50,500.
    assert home["coverage_line"] == ("4 states with county data. 6 counties and local offices. "
                                     "3 of those states have counts from September 2024 or earlier. November 2025 is the latest month held. "
                                     "7 percent of the country's SNAP participants live in those states (FNA, July 2025).")
    # FNA 51 x 16 months; Alabama 3 rows x 16; Alaska 8; Arizona 14; Arkansas 2 x 14.
    assert home["data"]["rows"] == 816 + 48 + 8 + 14 + 28 and home["data"]["columns"] == 10


def test_the_home_block_is_the_same_whichever_states_a_build_names(site):
    one = build_site(_inputs(), ["yb"])
    assert one["national.json"]["home"] == site["national.json"]["home"]
    assert "notes.json" not in one and "notes.json" in site


def test_the_notes_page_has_a_section_for_every_state(site):
    notes = site["notes.json"]
    assert notes["general"] == P_GENERAL
    assert [s["name"] for s in notes["states"]] == ["Alabama", "Alaska", "Arizona", "Arkansas"]
    al, ak, az, ar = notes["states"]
    assert al["anchor"] == "ya" and al["counted"] == (
        "Two counties and a Specialty row, from the department's report. The site holds people for each, "
        "September 2024 to November 2025 (15 months).")
    cmp = al["comparison"]["by_measure"]["persons"]
    assert cmp["lead"] == "Alabama's count of people is within 1.2 percent of FNA's in every one of the 14 months both have published, September 2024 to October 2025."
    assert al["comparison"]["outside"] == [] and al["comparison"]["outside_lead"] is None
    # The state's count as a percent of FNA's: 100 where equal, 850 / 840 = 101.190476 in October.
    assert [r["pct"] for r in cmp["series"]][-2:] == [100.0, pytest.approx(101.190476, abs=1e-6)]
    assert al["latest"] == ("FNA's latest month for Alabama is October 2025. It has not yet published November 2025, "
                            "so that month has Alabama's count and nothing to compare it with.")
    assert al["fetched"] == ("Alabama's files were fetched on three dates, first on October 1, 2026 and last on October 9, 2026. "
                             "3 downloads stored 2 files; 1 found a file unchanged since the last fetch.")
    assert al["checked"] == "The hand-written notes in this section were last checked on October 23, 2026."
    assert [(e["title"], e["months"]) for e in al["events"]] == [
        ("Government shutdown month, November 2025", ["2025-11"]), ("Incomplete month, December 2025", ["2025-12"])]
    assert ak["latest"] == "Alaska's latest month here is September 2025. FNA has published through October 2025."
    assert ak["fetched"] is None
    # Arkansas is 10 percent under FNA in 12 months, 30 under in October 2024 and 19 under in
    # October 2025: every one of the 14 is named, in words.
    assert ar["comparison"]["by_measure"]["persons"]["lead"] == (
        "Arkansas's count of people is more than 2 percent from FNA's in every one of the 14 months both have published, September 2024 to October 2025.")
    assert len(ar["comparison"]["outside"]) == 14
    assert ar["comparison"]["outside"][1] == {"month": "2024-10", "text": "In October 2024 Arkansas's count of people was 30.0 percent below FNA's."}
    # Arizona's break is a dated event, in the break sentence's words.
    assert [e["text"] for e in az["events"] if e["months"] == ["2025-09"]] == [
        "In September 2025 Arizona's total rose 20.0 percent, so changes across that month are not printed."]
    # One glossary, in words, the code names beside each term and nowhere else.
    terms = {e["term"]: e["codes"] for e in notes["glossary"]}
    assert terms["First release"] == ["fns_initial"] and terms["Government shutdown month"] == ["shutdown_nov2025"]
    assert set(c for codes in terms.values() for c in codes) == {
        "partial_month", "not_reported", "after_series_break", "disaster_period", "series_break", "fns_partial", "fns_missing",
        "shutdown_nov2025", "fns_initial"}


CODE_NAMES = sorted(f for f in FLAGS if "_" in f)
NOT_SAID = re.compile(r"\bunits?\b|\bjurisdictions?\b|funding lapse|\bflagged\b|`|" + "|".join(CODE_NAMES), re.IGNORECASE)


def _strings(obj, path=""):
    """Every string in a nest of dicts and lists with its path, less the glossary's code names
    and the ids of rows, which are not sentences."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k not in ("codes", "source_unit_id", "units"):
                yield from _strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _strings(v, f"{path}[{i}]")


def _new_blocks(files):
    for rel, doc in files.items():
        if rel.startswith("states/"):
            yield f"{rel} page", doc["page"]
            yield f"{rel} flows", doc["flows"]
        elif rel.startswith("units/"):
            yield f"{rel} page", doc["page"]
    yield "national.json home", files["national.json"]["home"]
    if "notes.json" in files:
        yield "notes.json", {k: v for k, v in files["notes.json"].items() if k != "built_from"}


def test_no_sentence_this_change_adds_carries_a_code_name_or_a_banned_word(site):
    said = [(where + path, text) for where, block in _new_blocks(site) for path, text in _strings(block)]
    assert len(said) > 300
    assert [(p, t) for p, t in said if NOT_SAID.search(t)] == []
    # The fixture's flags do reach the page, as words: this is not a check of an empty set.
    flags = {f for st in ALL for r in site[f"states/{st}.json"]["series"]["persons"]["months"] for f in r["flags"]}
    assert {"partial_month", "shutdown_nov2025", "disaster_period", "series_break", "fns_missing"} <= flags


@pytest.mark.parametrize(("field", "text"), [
    ("short", {"persons": "The month carries fns_gap and is within 2 percent."}),
    ("short", {"persons": "Alabama's three units match FNA's count."}),
    ("source_words", "Two jurisdictions and a Specialty row."),
    ("not_places", {"ya:900": "not a county; a unit with no county"}),
])
def test_the_build_refuses_a_code_name_or_a_banned_word_in_a_sentence(field, text):
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], field: text}}
    with pytest.raises(SiteDataError, match=r"\[ya\].*in a sentence the page prints"):
        build_site(_inputs(notes=notes), ["ya"])


def test_the_build_refuses_a_flag_with_no_phrase(monkeypatch):
    # disaster_period is on Arkansas's October 2024 rows. Without its entry the build stops,
    # whether or not the state is one the build names.
    monkeypatch.delitem(words.FLAG_PHRASES, "disaster_period")
    for states in (ALL, ["ya"]):
        with pytest.raises(SiteDataError, match="no phrase for the flag disaster_period"):
            build_site(_inputs(), states)


def test_a_short_sentence_is_held_to_twenty_words_and_to_the_series():
    def build(short):
        return build_site(_inputs(notes={**P_NOTES, "ya": {**P_NOTES["ya"], "short": {"persons": short}}}), ["ya"])

    long = " ".join(["word"] * 21)
    with pytest.raises(SiteDataError, match=r"\[ya\].*short.persons runs to 21 words"):
        build({"text": long, "check": []})
    assert build({"text": " ".join(["word"] * 20), "check": []})
    # Alabama differs from FNA in October 2025 (850 against 840), so "every month" is refused,
    # and so is an exception for a month that matches.
    with pytest.raises(SiteDataError, match=r"\[ya\].*no longer match.*2025-10"):
        build({"text": "Alabama's count matches FNA's in every month.", "check": [{"same": True}]})
    with pytest.raises(SiteDataError, match=r"\[ya\].*excepts \['2025-09'\]"):
        build({"text": "Alabama matches FNA's count but in two months.", "check": [{"same": True, "except": ["2025-09", "2025-10"]}]})


def test_a_break_needs_its_sentence_and_the_sentence_must_be_true():
    def build(text):
        notes = {**P_NOTES, "yc": {k: v for k, v in {**P_NOTES["yc"], "break": text}.items() if v is not None}}
        return build_site(_inputs(notes=notes), ["yc"])

    with pytest.raises(SiteDataError, match=r"\[yc\] persons has a series break in 2025-09"):
        build(None)
    with pytest.raises(SiteDataError, match="says the total fell in 2025-09, and it did not"):
        build("In September 2025 Arizona's total fell {fell} percent.")
    with pytest.raises(SiteDataError, match="does not name September 2025"):
        build("In August 2025 Arizona's total rose {rose} percent.")
    with pytest.raises(SiteDataError, match=r"\[yb\].*has a break sentence and the series has no break"):
        build_site(_inputs(notes={**P_NOTES, "yb": {**P_NOTES["yb"], "break": "In May 2025 nothing happened."}}), ["yb"])


def test_what_site_data_wrote_before_is_still_written(site):
    # Every key of a state and unit file as build_state makes them, unchanged beside the new ones.
    inp = _inputs()
    for st in ALL:
        doc, units = build_state(inp, st, build_national(inp))
        built = site[f"states/{st}.json"]
        assert set(built) - set(doc) == {"page", "flows"}
        assert {k: built[k] for k in doc} == doc
        assert built["flows"] is None  # no state of the fixture has an extra panel
        for key, u in units.items():
            new = site[f"units/{st}/{key}.json"]
            assert set(new) - set(u) == {"page"} and {k: new[k] for k in u} == u
    assert set(site["national.json"]) - set(build_national(inp)) == {"home"}


# --- the hand-written notes -------------------------------------------------------------


def _yaml(path):
    import yaml

    return yaml.safe_load(path.read_text())


def test_every_panel_state_has_a_short_sentence_within_its_limits():
    notes = _yaml(commands.NOTES_PATH)
    assert len(notes) == 26
    for st, n in notes.items():
        short = n.get("short") or {}
        assert "persons" in short and set(short) <= {"persons", "households"}, st
        for measure, entry in short.items():
            assert len(entry["text"].split()) <= 20 and entry["check"], (st, measure)
        for field in ("short", "break", "source_words", "ratio_words", "series_words", "not_places", "panel_short"):
            if n.get(field):
                words.check_words(n[field], f"{st}.{field}")
        if n.get("break"):
            assert len(re.sub(r"\{[^}]+\}", "1", n["break"]).split()) <= 25, st
        for pid, entry in (n.get("panel_short") or {}).items():
            assert len(entry["text"].split()) <= 25 and pid in n["panels"], (st, pid)
        # A sentence rewritten in the new pages' words keeps the figures of the one it rewrites.
        for field in ("source", "ratio", "series"):
            if n.get(f"{field}_words"):
                assert set(re.findall(r"\d+(?:\.\d+)?", n[f"{field}_words"])) <= set(re.findall(r"\d+(?:\.\d+)?", n[field])), (st, field)
    # The new pages print these in place of a sentence that uses a word they do not.
    for st, n in notes.items():
        for field in ("source", "ratio", "series"):
            text = n.get(f"{field}_words") or n.get(field)
            if text:
                words.check_words(text, f"{st}.{field}")


def test_a_states_word_for_its_rows_is_the_registrys():
    # docs/snap_county_data_inventory.csv's `geography` begins with the word. Maryland's is
    # "jurisdiction", a word the pages do not use; its 24 are county equivalents.
    from snap_panel.registry import load_registry

    geography = {source_id: s.geography for source_id, s in load_registry().items()}
    for st, n in _yaml(commands.NOTES_PATH).items():
        one = pages.row_words(n)["one"]
        first = geography[st].split()[0]
        expected = {"service": "office", "jurisdiction": "county"}.get(first, first)
        assert one == expected, (st, geography[st])


def test_the_notes_pages_general_notes_keep_the_rules_of_the_old_ones():
    doc = _yaml(commands.KNOWN_ISSUES_PATH)
    entries = pages.general_notes(doc["notes"])
    assert [e["id"] for e in entries] == ["fna-revisions", "shutdown", "changes", "definitions", "fna-defects"]
    words.check_words(entries, "known-issues.yaml notes")
    with pytest.raises(PageError, match="exactly"):
        pages.general_notes([{"id": "abc", "title": "T", "text": "Text.", "link": "#"}])
    with pytest.raises(PageError, match="slug"):
        pages.general_notes(entries + entries[:1])


# --- the real panel -----------------------------------------------------------------------

real = pytest.mark.skipif(not (PANEL_DIR / "panel.parquet").exists(), reason="data/panel/panel.parquet not built")


@pytest.fixture(scope="module")
def real_site():
    inp = commands.load_inputs()
    return build_site(inp, sorted(inp.state_fips))


@real
def test_the_real_build_covers_every_state_and_unit(real_site):
    states = {rel[7:9]: d for rel, d in real_site.items() if rel.startswith("states/")}
    assert len(states) == 26 and all(d["page"]["opens_on"] == "persons" for d in states.values())
    assert sorted(st for st, d in states.items() if d["flows"]) == ["ca", "la", "nc"]
    assert [len(states[st]["flows"]["panels"]) for st in ("ca", "la", "nc")] == [4, 2, 1]
    for d in states.values():
        for p in (d["flows"] or {"panels": []})["panels"]:
            assert p["note"] and len(p["note"].split()) <= 25 and p["note_anchor"]
    assert all("page" in d for rel, d in real_site.items() if rel.startswith("units/"))
    home = real_site["national.json"]["home"]
    assert len(home["states"]) == 51 and sum(1 for r in home["states"] if r["whose"] == "state") == 26
    assert all(r["county_data"] == "state total only" and r["value"] is not None for r in home["states"] if r["whose"] == "fna")
    notes = real_site["notes.json"]
    assert len(notes["states"]) == 26 and all(s["counted"] and s["fetched"] and s["comparison"] for s in notes["states"])
    # Every chart note links to a paragraph its state's notes section has.
    for s in notes["states"]:
        anchors = {p["id"] for f in s["flows"] for p in f["paragraphs"]}
        linked = {p["note_anchor"] for p in (states[s["source_id"]]["flows"] or {"panels": []})["panels"]}
        assert linked <= anchors, s["source_id"]
    # Facts from the source notes, not from a build. The rows that are no place, by state:
    off = {st: sorted(r["name"] for r in d["page"]["rows"] if not r["is_place"]) for st, d in states.items()}
    assert off["tx"] == ["CALL CENTER", "State Office"] and off["al"] == ["AESAP"] and off["la"] == ["Other/Virtual Totals"]
    assert len(off["wi"]) == 8 and len(off["mn"]) == 4 and sum(1 for v in off.values() if v) == 9
    assert all(r["label"] for d in states.values() for r in d["page"]["rows"] if not r["is_place"])
    nyc = next(r for r in states["ny"]["page"]["rows"] if r["name"] == "New York City")
    assert nyc["label"] == "covers Bronx County, Kings County, New York County, Queens County and Richmond County"
    # Alabama breaks in May 2026 and Illinois in July 2025; Montana reads a file per county.
    assert states["al"]["page"]["by_measure"]["households"]["break_month"] == "2026-05"
    assert states["il"]["page"]["by_measure"]["persons"]["break_month"] == "2025-07"
    assert max(len(r["files"]) for r in states["mt"]["page"]["by_measure"]["persons"]["months"]) == 56
    # New York and FNA print the same persons in every month both have; Alabama's households differ once.
    assert states["ny"]["page"]["by_measure"]["persons"]["agreement"]["kind"] == "same"
    assert states["al"]["page"]["by_measure"]["persons"]["agreement"]["kind"] == "same"
    assert states["al"]["page"]["by_measure"]["households"]["agreement"]["kind"] == "within"


@real
def test_no_sentence_of_the_real_build_carries_a_code_name_or_a_banned_word(real_site):
    bad = [(where + path, text) for where, block in _new_blocks(real_site) for path, text in _strings(block) if NOT_SAID.search(text)]
    assert bad == []
