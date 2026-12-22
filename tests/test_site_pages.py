"""The restructured pages' data (site/pages.py, site/words.py; docs/site/design.md,
*Decisions (2026-12-03)*): the rules on rows built by hand, then a synthetic panel of
four states whose expected values are worked in the comments, then the hand-written
notes and the real panel, the last skipped when data/panel/panel.parquet is absent."""

from collections import Counter
import itertools
import json
from dataclasses import replace
import re
from datetime import date

import polars as pl
import pytest

from snap_panel.crosswalk.states import STATE_FIPS
from snap_panel.panel import SCHEMA as PANEL_SCHEMA
from snap_panel.paths import PANEL_DIR, REPO_ROOT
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
    # A month before the break measured from one after it, as Illinois's months before July
    # 2025 are from July 2025: the break between them is named whichever month comes first.
    assert change(rows, "2025-10", "2025-07") == (None, ("break", "2025-09"))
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


SHUTDOWN_WHY = "November 2025 is the government shutdown month, when November's benefits were delayed in many states"


def test_a_change_from_the_shutdown_month_gives_what_the_shutdown_did_wherever_it_is_not_printed():
    # A latest month of November 2026 is twelve months after the shutdown month, so its change from
    # twelve months earlier is not printed (decided 2026-12-09: the rule kept and the reason
    # given). The reason says what the shutdown did that methods.md documents, the delay of
    # November's benefits, in the same words on a state's headline, its table's note, a row's
    # page and the files. 800 / 1000 - 1 = -20 from July 2025.
    rows = {"2025-07": _row(1000), "2025-11": _row(900, "shutdown_nov2025"), "2026-11": _row(800)}
    chs = changes(rows, "2026-11")
    assert [(c["key"], c["pct"], c["reason"]) for c in chs] == [
        ("twelve_months", None, SHUTDOWN_WHY), ("july_2025", pytest.approx(-20.0), None)]
    assert pages.change_or_reason(rows, "2025-11", "2026-11") == (None, SHUTDOWN_WHY)
    assert pages.dash_note(chs) == f"A dash is printed because {SHUTDOWN_WHY}."
    assert pages.unprinted_sentence("2025-11", [SHUTDOWN_WHY]) == f"No change from November 2025 is printed because {SHUTDOWN_WHY}."
    opening = pages.opening_sentence(where="in Kane", noun="people", hm="2026-11", value=800, share_pct=None, chs=chs,
                                     state_name="Illinois", state_chs=chs)
    assert f"No change from November 2025 is printed because {SHUTDOWN_WHY}." in opening
    words.check_words([pages.dash_note(chs), opening], "the shutdown's reason")
    # A series that starts after July 2025 has a second reason, and the shutdown's, which
    # carries a clause of its own, is said last so the clause ends the sentence.
    late = {"2025-08": _row(950), "2025-11": _row(900, "shutdown_nov2025"), "2026-11": _row(800)}
    assert pages.dash_note(changes(late, "2026-11")) == (
        f"A dash is printed because there is no count for July 2025 and {SHUTDOWN_WHY}.")
    # The glossary's entry for the flag and the notes page's note on the shutdown say the same.
    assert dict((t, x) for t, x in words.GLOSSARY.values())["Government shutdown month"] == (
        "November 2025. The federal government was shut down from October 1 to November 12, 2025, and November's benefits "
        "were delayed in many states. No change these pages print starts or ends on the month.")
    note = {e["id"]: e for e in _yaml(commands.KNOWN_ISSUES_PATH)["notes"]}["shutdown"]["text"]
    assert note.startswith("The federal government was shut down from October 1 to November 12, 2025, and November's benefits "
                           "were delayed in many states.")
    assert ("No change these pages print starts or ends on that month, so a state whose latest month is November 2026 has no "
            "change from twelve months earlier.") in " ".join(note.split())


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
    {"between": [2.5, "3.0"], "side": "above", "to": "2025-07"},  # 3.0 and 2.5
    {"between": [3, 3], "side": "above", "to": "2025-07"},  # 2.5 is 3 to a reader, who rounds half away from zero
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


def test_a_threshold_is_compared_as_written_and_never_rounded_toward_passing():
    # 10,204 against 10,000 is 2.04 percent: not "up to 2 percent", though it prints as 2.0.
    pairs = {"2025-01": (10204, 10000), "2025-02": (10000, 10000)}
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"upto": 2}], pairs)
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"within": 2}], pairs)
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"beyond": 2.04, "side": "above", "months": ["2025-01"]}], pairs)
    # Nor is a count of months outside 2 percent, though January prints as 2.0.
    with pytest.raises(PageError, match="more than 2 percent"):
        check_claims("xx", [{"outside": []}], pairs)
    # A range that says where most months lie is a threshold too.
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"between": [0, 2], "side": "above", "share": "most", "months": ["2025-01"]}], pairs)
    check_claims("xx", [{"upto": 2.1}], pairs)
    # "is" is a figure the sentence prints, to the places it prints it.
    check_claims("xx", [{"is": 2.0, "side": "above", "months": ["2025-01"]}, {"is": 2, "side": "above", "months": ["2025-01"]}], pairs)
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"is": 2.1, "side": "above", "months": ["2025-01"]}], pairs)
    with pytest.raises(PageError, match="side"):
        check_claims("xx", [{"is": 2.0}], pairs)


def test_a_ranges_bounds_are_checked_at_the_places_the_sentence_prints():
    # Iowa's households (decided 2026-12-04): the largest difference is 3.14 percent above and the
    # smallest 0.4, so the sentence says "0.4 to 3.1". Each bound must equal the series' own,
    # rounded to the places printed: 3.14 is "3.1", and neither "3.2" nor "3.0" (one place off).
    pairs = {"2025-01": (10314, 10000), "2025-02": (10040, 10000), "2025-03": (10200, 10000)}
    check_claims("xx", [{"between": [0.4, 3.1], "side": "above"}], pairs)
    check_claims("xx", [{"between": [0, 3], "side": "above"}], pairs)  # whole percents: 0.4 is 0, 3.14 is 3
    for lo, hi in ((0.4, 3.2), (0.4, 3.0), (0.3, 3.1), (0.5, 3.1), (0, 4)):
        with pytest.raises(PageError, match="no longer match|the sentence's range"):
            check_claims("xx", [{"between": [lo, hi], "side": "above"}], pairs)
    # A bound printed with a trailing zero is written as a string and checked to its two places.
    utah = {"2025-01": (10196, 10000), "2025-02": (10410, 10000)}
    check_claims("xx", [{"between": [1.96, "4.10"], "side": "above"}], utah)
    # 4.14 is "4.1" at one place but not "4.10" at two.
    with pytest.raises(PageError, match="no longer match|the sentence's range"):
        check_claims("xx", [{"between": [1.96, "4.10"], "side": "above"}], {**utah, "2025-02": (10414, 10000)})
    # Below FNA the bounds are distances below: 0.04 below prints as 0.0, so "0.0 to 0.3 below"
    # holds at one place.
    below = {"2025-01": (9996, 10000), "2025-02": (9970, 10000)}
    check_claims("xx", [{"between": [0.0, 0.3], "side": "below"}], below)
    # A range that ends at 0 from the other side: "0.4 below to 0.0 above" over months 0.4 and
    # 0.03 below. The largest, -0.03, rounds to a zero with a minus sign, which is still 0.0.
    crossing = {"2025-01": (9960, 10000), "2025-02": (9997, 10000)}
    check_claims("xx", [{"between": [-0.4, "0.0"], "side": "above"}], crossing)


def test_the_side_of_fna_a_range_names_is_exact_and_only_its_size_is_rounded():
    # "0 to 3 percent above" is false of a month 0.49 below FNA's, though -0.49 rounds to 0.
    above = {"2025-01": (10300, 10000), "2025-02": (10000, 10000)}
    check_claims("xx", [{"between": [0, 3], "side": "above"}], above)
    for lo in (0, "0.0"):
        for under in (9951, 9996):  # 0.49 and 0.04 below
            with pytest.raises(PageError, match="no longer match"):
                check_claims("xx", [{"between": [lo, 3], "side": "above"}], {**above, "2025-02": (under, 10000)})
    # The same below FNA: "0.0 to 0.3 below" is false of a month 0.04 above.
    below = {"2025-01": (9970, 10000), "2025-02": (10000, 10000)}
    check_claims("xx", [{"between": ["0.0", 0.3], "side": "below"}], below)
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"between": ["0.0", 0.3], "side": "below"}], {**below, "2025-02": (10004, 10000)})
    # A range that ends at 0 holds no month on the far side of it either.
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"between": [-0.4, "0.0"], "side": "above"}], {"2025-01": (9960, 10000), "2025-02": (10003, 10000)})
    # So is a point figure: "0.0 percent above" is false of a month 0.03 below.
    check_claims("xx", [{"is": "0.0", "side": "above"}], {"2025-01": (10003, 10000)})
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"is": "0.0", "side": "above"}], {"2025-01": (9997, 10000)})
    # A bound that is not 0 but rounds to it is a size on the named side: 0.3 above prints as
    # "0", so "0 to 3 percent above" holds of it.
    check_claims("xx", [{"between": [0, 3], "side": "above"}], {**above, "2025-02": (10030, 10000)})


def test_a_figure_is_rounded_as_a_reader_rounds_it():
    # Half away from zero on the decimal value: 0.25 is 0.3, 0.45 is 0.5 (where a binary float
    # gives 0.2 and 0.5), 0.35 is 0.4, and 0.25 below FNA is 0.3 below.
    for state, printed in ((10025, 0.3), (10045, 0.5), (10035, 0.4)):
        check_claims("xx", [{"is": printed, "side": "above"}], {"2025-01": (state, 10000)})
        with pytest.raises(PageError, match="no longer match"):
            check_claims("xx", [{"is": round(printed - 0.1, 1), "side": "above"}], {"2025-01": (state, 10000)})
    check_claims("xx", [{"is": 0.3, "side": "below"}], {"2025-01": (9975, 10000)})
    check_claims("xx", [{"between": [-0.3, 1.0], "side": "above"}], {"2025-01": (9975, 10000), "2025-02": (10100, 10000)})
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"between": [-0.2, 1.0], "side": "above"}], {"2025-01": (9975, 10000), "2025-02": (10100, 10000)})


def test_a_ranges_bounds_leave_out_its_excepted_months_and_a_share_of_most_is_no_bound():
    # March is excepted at 9 percent above: the range of the rest is 2 to 3.
    pairs = {"2025-01": (10200, 10000), "2025-02": (10300, 10000), "2025-03": (10900, 10000)}
    check_claims("xx", [{"between": [2, 3], "side": "above", "except": ["2025-03"]}], pairs)
    # "2 to 4 percent above in most months" says where most months lie: three of four are, and
    # the series runs 0 to 3.5, which is no reason to refuse it.
    most = {"2025-01": (10250, 10000), "2025-02": (10300, 10000), "2025-03": (10350, 10000), "2025-04": (10000, 10000)}
    check_claims("xx", [{"between": [2, 4], "side": "above", "share": "most"}], most)


def test_a_sentence_prints_the_range_and_point_its_checks_read():
    # The check reads the series and the sentence is what a reader sees, so a sentence that
    # prints another range than its check's passes the check unless the two are compared.
    pa = [{"between": [0.3, 2.2], "side": "above"}]
    pages.figures_said("xx", "Pennsylvania's count of people runs 0.3 to 2.2 percent above FNA's.", pa)
    with pytest.raises(PageError, match="reads 2.2"):
        pages.figures_said("xx", "Pennsylvania's count of people runs 0.3 to 2.3 percent above FNA's.", pa)
    # A figure inside a longer one is not the figure ("12.2" does not print 2.2).
    with pytest.raises(PageError, match="reads 2.2"):
        pages.figures_said("xx", "It runs 0.3 to 12.2 percent above FNA's.", pa)
    # A bound below FNA's is printed as a size, a trailing zero as written, and a point figure too.
    pages.figures_said("xx", "From 0.4 percent below to 3.1 percent above.", [{"between": [-0.4, 3.1], "side": "above"}])
    pages.figures_said("xx", "It runs 4.7 to 9.0 percent above.", [{"between": [4.7, "9.0"], "side": "above"}])
    with pytest.raises(PageError, match="reads 10.1"):
        pages.figures_said("xx", "Up to 12.9 percent away.", [{"upto": 10.2}, {"is": 10.1, "side": "above", "months": ["2023-07"]}])
    # A 0 bound says a side, and a threshold may be looser than the figure printed: neither is read.
    pages.figures_said("xx", "Above FNA's in every month, by up to 10.1 percent.", [{"beyond": 0, "side": "above"}, {"upto": 10.2}])


def test_one_range_said_of_two_measures_is_read_over_both():
    # Iowa's notes sentence gives one range for both counts: persons run 0.8 to 3.6 percent
    # above FNA's and households 0.4 to 3.1, so the two together run 0.4 to 3.6. Neither
    # measure alone ends at both bounds; together they do, and a claim must hold in each.
    persons = {"2025-01": (10084, 10000), "2025-02": (10360, 10000)}
    households = {"2025-01": (10040, 10000), "2025-02": (10314, 10000)}
    check_claims("xx", [{"between": [0.4, 3.6], "side": "above"}], [persons, households])
    check_claims("xx", [{"upto": 3.6}], [persons, households])
    for one in (persons, households):
        with pytest.raises(PageError, match="the sentence's range"):
            check_claims("xx", [{"between": [0.4, 3.6], "side": "above"}], one)
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"between": [0.4, 3.5], "side": "above"}], [persons, households])  # persons reach 3.6
    with pytest.raises(PageError, match="the sentence's range"):
        check_claims("xx", [{"between": [0.3, 3.6], "side": "above"}], [persons, households])  # the two start at 0.4
    with pytest.raises(PageError, match="no longer match"):
        check_claims("xx", [{"upto": 3.2}], [persons, households])  # households alone hold


def test_a_built_notes_section_reads_a_both_check_over_persons_and_households():
    # Alabama's June 2025: persons equal FNA's and households are 4 percent above (520 against
    # 500). A sentence giving one range for the two, "0 to 4 percent above", is checked over
    # both, and "the same as FNA's" fails on households though persons bear it out.
    def notes(checks):
        return {**P_NOTES, "ya": {**P_NOTES["ya"], "ratio": "Alabama's count runs 0 to 4 percent above FNA's.", "ratio_check": {"both": checks}}}
    _build(_inputs(notes=notes([{"between": [0, 4], "side": "above", "months": ["2025-06"]}])), ALL)
    with pytest.raises(SiteDataError, match="ratio_check.both"):
        _build(_inputs(notes=notes([{"same": True, "months": ["2025-06"]}])), ALL)


def test_a_sentence_on_the_months_held_is_checked_against_the_series():
    # A state count in April, June and July 2025, none in May; FNA alone in August.
    series = [{"month": m, "state_value": v} for m, v in
              [("2025-03", None), ("2025-04", 10), ("2025-05", None), ("2025-06", 11), ("2025-07", 12), ("2025-08", None)]]
    pages.check_months_held("xx", {"first": "2025-04", "last": "2025-07", "months": 4, "held": 3, "missing": 1}, series)
    # A new month archived moves the last month and the span; a month filled moves held and missing.
    later = series + [{"month": "2025-09", "state_value": 13}]
    with pytest.raises(PageError, match=r"the sentence says \{'last': '2025-07', 'months': 4\}; the series has \{'last': '2025-09', 'months': 6\}"):
        pages.check_months_held("xx", {"last": "2025-07", "months": 4}, later)
    filled = [dict(r, state_value=9) if r["month"] == "2025-05" else r for r in series]
    with pytest.raises(PageError, match="the series has {'missing': 0}"):
        pages.check_months_held("xx", {"missing": 1}, filled)
    for bad in ({}, {"gaps": 1}):
        with pytest.raises(PageError, match="a check names some of"):
            pages.check_months_held("xx", bad, series)


def test_a_sentence_that_says_every_month_is_checked_over_every_month():
    checks = [{"between": [2, 3], "side": "above", "to": "2025-07"}]
    with pytest.raises(PageError, match="every month"):
        pages.every_month("xx", "The count runs 2 to 3 percent above FNA's in every month.", checks)
    pages.every_month("xx", "The count runs 2 to 3 percent above FNA's in every month to July 2025.", checks)
    pages.every_month("xx", "Within 4 percent in every month but October 2025.", [{"within": 4, "except": ["2025-10"]}])
    with pytest.raises(PageError, match="every month"):
        pages.every_month("xx", "Within 2 percent in every month.", [{"within": 2, "share": "most"}])
    pages.every_month("xx", "Within 2 percent in most months.", [{"within": 2, "share": "most"}])


def test_the_heading_of_each_end_of_the_map_is_plain_and_true_of_every_change_in_it():
    assert pages.extremes_label([-5.0, -3.2, -1.0], "low") == "Fell most"
    assert pages.extremes_label([-1.0, -2.0, -3.0], "high") == "Fell least"
    assert pages.extremes_label([5.0, 3.0, 1.0], "high") == "Rose most"
    assert pages.extremes_label([1.0, 3.0, 5.0], "low") == "Rose least"
    # An end that mixes kinds holds every rise (or fall) the state has, so it says "rose" plainly,
    # and a state with no rise never says "or rose".
    assert pages.extremes_label([1.0, -0.5, -1.0], "high") == "Fell least or rose"
    assert pages.extremes_label([-2.0, 0.04, 1.0], "low") == "Fell, did not change or rose least"
    assert pages.extremes_label([0.04, -0.5], "high") == "Fell least or did not change"


def _map_rows(*rows):
    return [{"source_unit_id": u, "value": v, "change_12_pct": c, "change_july_pct": None} for u, v, c in rows]


MT_ROWS = _map_rows(("mt:a", 14, -65.0), ("mt:b", 9, -47.1), ("mt:c", 56, -33.3), ("mt:d", 1000, -10.0),
                    ("mt:e", 304, 5.6), ("mt:f", 31, 3.3), ("mt:g", 286, 1.8), ("mt:h", 500, None), ("mt:x", 1, 0.0))
MT_PLACE = {r["source_unit_id"]: r["source_unit_id"] != "mt:x" for r in MT_ROWS}
MT_CHANGE = {"key": "twelve_months", "from_month": "2025-10", "pct": -9.076578}


def test_the_map_shades_each_places_own_change_and_marks_the_states():
    info, ends = pages._map("Montana", pages.DEFAULT_ROWS, "persons", "2026-10", MT_CHANGE, MT_ROWS, MT_PLACE)
    # The key runs over the state's own range, rounded out to a whole percent, with no change
    # between a fall and a rise, and marks the state's own change; a place with none is hatched.
    assert (info["low_pct"], info["high_pct"], info["state_pct"]) == (-65.0, 6.0, -9.076578)
    assert [t["label"] for t in info["ticks"]] == ["−65%", "0%", "+6%"]
    assert info["mark"] == {"at": -9.076578, "label": "Montana, −9.1%"}
    assert info["hatch_label"] == "No change printed"
    # Its words say what the colors do, the range and the table that lists every change.
    assert info["description"] == (
        "Each county is shaded by its change from October 2025 to October 2026. Purple is a fall and gold a rise, each stronger "
        "the larger the change. The changes run from −65.0% to +5.6%, and Montana's own is −9.1%. A hatched county has no change printed.")
    assert info["table_note"] == "Each county's change is in the table of counties, in the column “From October 2025”."
    assert "center_pct" not in info and "extent_pts" not in info
    # Each list prints the count beside the change, and its heading is plain.
    assert [(e["label"], [x["text"] for x in e["entries"]]) for e in ends] == [
        ("Fell most", ["14 people, −65.0%", "9 people, −47.1%", "56 people, −33.3%"]),
        ("Rose most", ["304 people, +5.6%", "31 people, +3.3%", "286 people, +1.8%"])]


def test_the_maps_scale_is_measured_from_places_only():
    # Vermont's Unknown County fell 38.2 percent while its counties fell 14 at most; a row with
    # no county, like Massachusetts's +7.2 against a state that fell 18.5, is no place on the
    # map, so it sets neither end of the key and stays out of the lists.
    rows = MT_ROWS + _map_rows(("mt:unknown", 40, -90.0), ("mt:other", 20, 50.0))
    place = {**MT_PLACE, "mt:unknown": False, "mt:other": False}
    info, ends = pages._map("Montana", pages.DEFAULT_ROWS, "persons", "2026-10", MT_CHANGE, rows, place)
    assert (info["low_pct"], info["high_pct"]) == (-65.0, 6.0)
    assert "from −65.0% to +5.6%" in info["description"]
    assert not {"mt:unknown", "mt:other"} & {x["source_unit_id"] for e in ends for x in e["entries"]}
    # A state whose only change is a row that is no place draws no map.
    assert pages._map("Montana", pages.DEFAULT_ROWS, "persons", "2026-10", MT_CHANGE, _map_rows(("mt:other", 20, 50.0)),
                      {"mt:other": False}) == ({"drawn": False, "change_key": None}, None)


def test_one_small_extreme_place_does_not_wash_out_the_rest_of_the_map():
    # Forty counties fell 5 to 21 percent and one of 14 people fell 65 (Montana's McCone). The
    # low end is the 5th percentile rounded out, so the forty span most of the purple instead
    # of a quarter of it; McCone takes the end's color, and the key says so. Three rises are
    # too few to clamp, so the gold end is the largest of them, and the sentence keeps the
    # true range.
    rows = _map_rows(("mt:mccone", 14, -65.0), *((f"mt:{i}", 500, -5.0 - 0.4 * i) for i in range(40)),
                     ("mt:r1", 300, 2.0), ("mt:r2", 300, 3.0), ("mt:r3", 300, 5.6))
    info, ends = pages._map("Montana", pages.DEFAULT_ROWS, "persons", "2026-10", MT_CHANGE, rows,
                            {r["source_unit_id"]: True for r in rows})
    assert (info["low_pct"], info["high_pct"]) == (-21.0, 6.0)
    assert (info["low_clamped"], info["high_clamped"]) == (True, False)
    assert [t["label"] for t in info["ticks"]] == ["−21% or lower", "0%", "+6%"]
    rest = [-5.0 - 0.4 * i for i in range(40)]
    assert (max(rest) - min(rest)) / -info["low_pct"] > 0.7
    assert "The changes run from −65.0% to +5.6%" in info["description"]
    assert ends[0]["entries"][0]["text"] == "14 people, −65.0%"


def test_a_map_of_few_places_ends_at_its_true_extremes():
    # Connecticut has nine regions: one far from the rest is still a ninth of the map, and a
    # percentile between two places says nothing about either, so nothing is clamped.
    rows = _map_rows(("ct:a", 300, -41.8), *((f"ct:{i}", 1000, -10.0 - i) for i in range(8)))
    info, _ = pages._map("Connecticut", pages.DEFAULT_ROWS, "persons", "2026-10", {"key": "twelve_months", "from_month": "2025-10", "pct": -15.7},
                         rows, {r["source_unit_id"]: True for r in rows})
    assert (info["low_pct"], info["high_pct"], info["low_clamped"]) == (-42.0, 0.0, False)
    assert [t["label"] for t in info["ticks"]] == ["−42%", "0%"]


def _ends(rows, state_pct=-6.3):
    info, _ = pages._map("Missouri", pages.DEFAULT_ROWS, "persons", "2026-10", {"key": "twelve_months", "from_month": "2025-10", "pct": state_pct},
                         rows, {r["source_unit_id"]: True for r in rows})
    return info


def test_a_side_too_small_to_clamp_is_capped_at_the_other_ends_size():
    # Missouri's shape: a hundred falls, the deepest −30, and ten rises, one of them Jefferson's
    # +49.3. The falls are clamped at their 5th percentile; ten rises are too few for a
    # percentile, and their true end, +50, would put every fall at under a third of the purple
    # on the one depth scale both hues share. So the rise end is capped at the fall end's size.
    rows = _map_rows(*((f"mo:f{i}", 500, -(2 + 0.1 * i)) for i in range(100)), ("mo:deep", 50, -30.0),
                     *((f"mo:r{i}", 500, float(i)) for i in range(1, 10)), ("mo:jefferson", 24600, 49.3))
    info = _ends(rows)
    assert (info["low_pct"], info["high_pct"], info["low_clamped"], info["high_clamped"]) == (-12.0, 12.0, True, True)
    assert [t["label"] for t in info["ticks"]] == ["−12% or lower", "0%", "+12% or higher"]
    shades = {r["source_unit_id"]: r["shade"] for r in rows}
    # Jefferson takes the full gold; a fall and a rise of the same size are equally deep.
    assert shades["mo:jefferson"] == {"side": "rise", "depth": 1.0}
    assert shades["mo:deep"] == {"side": "fall", "depth": 1.0}
    assert shades["mo:f40"] == {"side": "fall", "depth": 0.5} and shades["mo:r6"] == {"side": "rise", "depth": 0.5}
    # The key's bar is the same three depths: the fall end, no change, the rise end.
    assert info["key_stops"] == [{"offset": 0.0, "side": "fall", "depth": 1.0}, {"offset": 0.5, "side": "none", "depth": 0.0},
                                 {"offset": 1.0, "side": "rise", "depth": 1.0}]
    # One depth scale, not one per hue: on a key from −20 to +10, a rise of 5 is a quarter deep,
    # as a fall of 5 is, not half.
    assert pages.shade(5.0, -20.0, 10.0) == {"side": "rise", "depth": 0.25} and pages.shade(-5.0, -20.0, 10.0)["depth"] == 0.25
    assert pages.shade(-30.0, -20.0, 10.0) == {"side": "fall", "depth": 1.0} and pages.shade(0.0, -20.0, 10.0)["side"] == "none"
    # Where the other end is not clamped, a small side keeps its true extreme (the fall end here
    # reaches the state's own −6.3).
    few = _map_rows(*((f"mo:f{i}", 500, -(2 + 0.1 * i)) for i in range(5)), ("mo:jefferson", 24600, 49.3))
    assert (_ends(few)["low_pct"], _ends(few)["high_pct"], _ends(few)["high_clamped"]) == (-7.0, 50.0, False)


def test_a_small_fall_side_is_counted_on_its_own_and_capped_at_the_rise_end():
    # Five falls, one of them −40, beside thirty rises: the rises are clamped at their 95th
    # percentile; the falls are counted alone (5, not 35), so take no percentile of their own,
    # and their end is capped at the rise end's size.
    rows = _map_rows(*((f"x:f{i}", 500, -float(i)) for i in range(1, 5)), ("x:deep", 40, -40.0),
                     *((f"x:r{i}", 500, float(i)) for i in range(1, 31)))
    info = _ends(rows, state_pct=8.0)
    assert (info["low_pct"], info["high_pct"]) == (-29.0, 29.0)
    assert [t["label"] for t in info["ticks"]] == ["−29% or lower", "0%", "+29% or higher"]


def test_twenty_places_on_a_side_are_enough_to_clamp_it_and_nineteen_are_not():
    # South Dakota's shape: forty-one falls, the deepest −45, and rises of 1 to 19 percent beside
    # one county of 8 households against 5 the year before (Sully, +60.0). With twenty rises the
    # rise end is their 95th percentile; with nineteen it is capped at the fall end's size.
    sully = (8 / 5 - 1) * 100  # 60.00000000000001
    falls = [*((f"sd:f{i}", 500, -(1 + 0.5 * i)) for i in range(40)), ("sd:deep", 30, -45.0)]
    twenty = _map_rows(*falls, *((f"sd:r{i}", 500, float(i)) for i in range(1, 20)), ("sd:sully", 8, sully))
    info = _ends(twenty, state_pct=-4.9)
    assert (info["low_pct"], info["high_pct"]) == (-20.0, 17.0)
    assert [t["label"] for t in info["ticks"]] == ["−20% or lower", "0%", "+17% or higher"]
    nineteen = _map_rows(*falls, *((f"sd:r{i}", 500, float(i)) for i in range(2, 20)), ("sd:sully", 8, sully))
    info = _ends(nineteen, state_pct=-4.9)
    assert (info["low_pct"], info["high_pct"]) == (-20.0, 20.0)
    assert [t["label"] for t in info["ticks"]] == ["−20% or lower", "0%", "+20% or higher"]
    # +60.0 in floating point is a hair over 60; the end it sets is +60, not +61.
    assert pages.scale_ends([-5.0, sully], -1.0) == (-5.0, 60.0, False, False)


def test_a_map_where_every_place_fell_is_one_hue_and_says_so():
    rows = _map_rows(*((f"tx:{i}", 100 + i, -8.0 - 5 * i) for i in range(7)))
    info, ends = pages._map("Texas", pages.DEFAULT_ROWS, "persons", "2026-10", {"key": "twelve_months", "from_month": "2025-10", "pct": -20.8},
                            rows, {r["source_unit_id"]: True for r in rows})
    # No rise: the key ends at no change, and nothing says "or rose".
    assert (info["low_pct"], info["high_pct"], [t["label"] for t in info["ticks"]]) == (-38.0, 0.0, ["−38%", "0%"])
    assert "Every county fell, and the stronger the purple, the larger the fall." in info["description"]
    assert [e["label"] for e in ends] == ["Fell most", "Fell least"]
    # A combined feature is shaded by its own change, and its rows' changes leave the key's range.
    combined = [{"units": ["mt:a", "mt:b"], "change_pct": -20.0}]
    info, _ = pages._map("Montana", pages.DEFAULT_ROWS, "persons", "2026-10", MT_CHANGE, MT_ROWS, MT_PLACE, combined)
    assert (info["low_pct"], info["high_pct"]) == (-34.0, 6.0)


def test_an_incomplete_month_says_how_many_rows_or_reports_it_has():
    counties = {"one": "county", "many": "counties"}
    assert pages.partial_phrase("xx", {}, counties, 2, 2, 3) == "2 of 3 counties have a count this month"
    assert pages.partial_phrase("xx", {}, counties, 0, 0, 3) == "No county has a count this month"
    # Indiana's: the county reports for the month itself, not counts read from later reports.
    indiana = {"partial": {"some": "{n} of {total} county reports for this month {are} on file",
                           "none": "No county report for this month is on file", "count": "own"}}
    assert pages.partial_phrase("in", indiana, counties, 3, 0, 92) == "No county report for this month is on file"
    assert pages.partial_phrase("in", indiana, counties, 3, 1, 92) == "1 of 92 county reports for this month is on file"
    assert pages.partial_phrase("in", indiana, counties, 90, 88, 92) == "88 of 92 county reports for this month are on file"
    with pytest.raises(PageError, match="partial"):
        pages.partial_phrase("in", {"partial": {"several": "x"}}, counties, 1, 1, 2)
    with pytest.raises(PageError, match="partial"):
        pages.partial_phrase("in", {"partial": {"count": "every"}}, counties, 1, 1, 2)


def test_independent_cities_are_named_in_the_count_of_a_states_rows():
    counties = {"one": "county", "many": "counties"}
    units = [{"source_unit_id": "md:24510", "county_fips": "24510", "county_name": "Baltimore city", "is_place": True},
             {"source_unit_id": "md:24001", "county_fips": "24001", "county_name": "Allegany County", "is_place": True}]
    assert pages.independent_cities(units, {}, counties) == ["Baltimore City"]
    assert pages.places_text(24, 24, counties, ["Baltimore City"]) == "23 counties and Baltimore City"
    # The heading's number is the table's rows and its words say what they are; "Show all" counts
    # counties only where every row is one.
    assert pages.rows_heading(24, 24, counties, ["Baltimore City"]) == ("Counties and Baltimore City (24)", "rows")
    assert pages.rows_heading(15, 15, counties) == ("Counties (15)", "counties")
    assert pages.rows_heading(67, 67, counties, others=1) == ("Counties and one other row (68)", "rows")
    assert pages.rows_heading(84, 80, counties, others=4) == ("Counties, combined rows and four other rows (88)", "rows")
    assert pages.rows_heading(54, 54, {"one": "office", "many": "offices"}, others=1) == ("Offices and one other row (55)", "rows")
    mo = [{**units[0], "source_unit_id": "mo:29510", "county_name": "St. Louis city"}]
    assert pages.independent_cities(mo, {"city_words": {"mo:29510": "the City of St. Louis"}}, counties) == ["the City of St. Louis"]
    with pytest.raises(PageError, match="not independent cities"):
        pages.independent_cities(units, {"city_words": {"md:24001": "x"}}, counties)


def test_the_countrys_headline_obeys_the_one_month_events_as_a_states_does():
    # FNA's November 2025 rows carry the shutdown flag; the national path sums them. The
    # country's headline sits on October, and no change ends on November.
    national = {
        "path": [{"month": m, "persons": 1000} for m in ("2024-10", "2024-11", "2025-07", "2025-10", "2025-11")],
        "jurisdictions": [{"state_fips": "01", "months": [{"month": "2025-11", "flags": ["shutdown_nov2025"]},
                                                          {"month": "2025-10", "flags": []}]}],
    }
    rows = pages.national_rows(national)
    assert rows["2025-11"].flags == {"shutdown_nov2025"} and headline_month(rows) == "2025-10"


def test_every_flag_has_a_phrase_or_an_explicit_none_and_a_glossary_term():
    # By name, so a flag added to the dictionary without a decision here fails.
    assert set(words.FLAG_PHRASES) == set(FLAGS)
    assert set(words.GLOSSARY) == set(FLAGS)
    assert words.FLAG_PHRASES["fns_gap"] is None and words.flag_phrase("fns_gap") is None
    assert words.flag_phrase("partial_month", one="parish", many="parishes") == "Not every parish has a count this month"
    with pytest.raises(words.WordsError, match="no phrase for the flag brand_new_flag"):
        words.flag_phrase("brand_new_flag")
    # The glossary keeps a code name out of its text and in `codes`; two flags can share a term.
    g = {e["term"]: e for e in words.glossary(["fns_initial", "fns_preliminary", "partial_month"])}
    assert g["FNA's count is a first release"]["codes"] == ["fns_preliminary", "fns_initial"]
    for e in g.values():
        words.check_words(e, "glossary")


@pytest.mark.parametrize("text", [
    "The month carries fns_gap.", "Three units are missing.", "24 jurisdictions report.", "During the funding lapse.",
    "The month is flagged.", "It carries `shutdown_nov2025`.", "One Unit reports.",
])
def test_a_word_the_pages_do_not_use_is_refused(text):
    with pytest.raises(words.WordsError):
        words.check_words({"sentence": text}, "x")


@pytest.mark.parametrize("text", ["and December 2025, 3 below.", "and August 2026, 1.5 below.", "were 1,024 above."])
def test_a_figure_above_or_below_with_no_word_for_what_it_counts_is_refused(text):
    with pytest.raises(words.WordsError, match="says no unit"):
        words.check_words({"sentence": text}, "x")
    for fine in ("December 2025, 3 percent below.", "January 2023 to May 2026, above it in one of them", "a difference of 4 people below", "October 2024 and August 2026, 10 and 1.5 percent below."):
        words.check_words({"sentence": fine}, "x")


def test_every_hand_written_sentence_a_page_prints_says_what_its_figures_count():
    # Colorado's households ("December 2025, 3 below") and North Carolina's persons ("August
    # 2026, 1.5 below") dropped "percent" from a second month's difference.
    for st, entry in _yaml(commands.NOTES_PATH).items():
        texts = [v["text"] if isinstance(v, dict) else v for v in (entry.get("short") or {}).values()]
        texts += [entry.get(f"{k}_words") or entry.get(k) for k in ("ratio", "series", "source")]
        texts += [v["text"] for v in (entry.get("panel_short") or {}).values()] + [entry.get("subtitle")]
        for text in filter(None, texts):
            assert not words.BARE_FIGURE.search(text), (st, text)


def test_identifiers_and_ordinary_words_pass_the_refusal():
    words.check_words({"sentence": "The community reported late.", "codes": ["fns_gap"], "source_unit_id": "xa:units",
                       "rows": [{"name": "Unit 4 Office", "label": "not a county; cases with no county"}]}, "x")


def test_the_adults_and_children_clauses_and_the_dictionary_say_the_same():
    # The dictionary's two entries, as ruled on in docs/site/dictionary-review-2026-10.md and with
    # Utah added (its adults are its persons less its children, and its report does not say who
    # is a child: docs/sources/ut.md), Kansas (its report prints adults and children and says
    # neither's age: docs/sources/ks.md) and Vermont (children under 18 and no adults:
    # docs/sources/vt.md), are assembled from the groups the clauses are keyed by.
    assert MEASURES["persons_adults"] == (
        "Recipients the source counts as adults: 18 and over where it says so (Louisiana, South Dakota, and Oregon's persons "
        "less those under 18), over 22 in Ohio, undefined in Arizona, Florida, Kansas, Michigan and New Jersey; Missouri's and Utah's "
        "are persons less children.")
    assert MEASURES["persons_children"] == (
        "Recipients the source counts as children: under 18 where it says so (Louisiana, Oregon, South Dakota, Vermont), under 22 and "
        "living with a parent in Ohio, undefined in Arizona, Florida, Kansas, Michigan, New Jersey and Utah; Missouri's probably excludes "
        "disabled children (docs/sources/mo.md).")
    name = {"az": "Arizona", "fl": "Florida", "ks": "Kansas", "la": "Louisiana", "mi": "Michigan", "mo": "Missouri", "nj": "New Jersey",
            "oh": "Ohio", "or": "Oregon", "sd": "South Dakota", "ut": "Utah", "vt": "Vermont"}
    for measure, groups in DEFINITIONS.items():
        seen = set()
        for said, clauses in groups:
            # A group's words in the dictionary name exactly the states its clauses are for.
            assert {st for st, n in name.items() if n in said} == set(clauses), (measure, said)
            for st, clause in clauses.items():
                assert clause.startswith(name[st]) and len(clause.split()) <= 15, clause
                assert measure_clause(measure, st) == clause
            seen |= set(clauses)
        assert seen == set(name) - ({"vt"} if measure == "persons_adults" else set()), measure  # Vermont prints no adults
    undefined = dict(DEFINITIONS["persons_adults"])["undefined in Arizona, Florida, Kansas, Michigan and New Jersey"]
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
# first release. 02 (Alaska): 1000, and 990 in October 2025, also a first release, a month
# Alaska has not published. 04 (Arizona): 500, then 600 and 540. 08 (Colorado): 10,000. 37
# (North Carolina): 750, and 700 from June 2025. Every other jurisdiction a flat 1000.
# November and December 2025 are not published for any.
FNS_OF = {
    "01": _flat(1000, **{"2024-10": 1300, "2025-08": 940, "2025-09": 880, "2025-10": 840}),
    "02": _flat(1000, **{"2025-10": 990}),
    "04": _flat(500, **{"2025-09": 600, "2025-10": 540}),
    "08": _flat(10000),
    "37": _flat(750, **{m: 700 for m in ("2025-06", "2025-07", "2025-08", "2025-09", "2025-10")}),
}
FIRST_RELEASE = {("01", "2025-10"), ("02", "2025-10")}
# FNA households: Alabama's half its persons; every other jurisdiction 500.
FNS_HOUSEHOLDS_OF = {"01": _flat(500, **{"2024-10": 650, "2025-08": 470, "2025-09": 440, "2025-10": 420})}
# Alabama (ya): two counties and a row that is no place. October 2024 is high (800 + 400 + 100 =
# 1300), July 2025 is 600 + 300 + 100 = 1000, October 2025 is 500 + 250 + 100 = 850. November
# 2025 is the shutdown month (820) and December is incomplete, so October is the headline.
# August 2025's county One count was read from a later report's prior-month column.
YA = {
    "ya:001": ("01001", {**_flat(600, **{"2024-10": 800, "2025-08": (560, ("from_prior_month_column",)), "2025-09": 520, "2025-10": 500}),
                         "2025-11": (480, ("shutdown_nov2025", "fns_missing")), "2025-12": (470, ("partial_month", "fns_partial"))}),
    "ya:003": ("01003", {**_flat(300, **{"2024-10": 400, "2025-08": 280, "2025-09": 260, "2025-10": 250}),
                         "2025-11": (240, ("shutdown_nov2025", "fns_missing")), "2025-12": (None, ("partial_month", "not_reported", "fns_partial"))}),
    "ya:900": (None, {**_flat(100), "2025-11": (100, ("shutdown_nov2025", "fns_missing")), "2025-12": (100, ("partial_month", "fns_partial"))}),
}
# Alabama's households: half its persons, but county One's June 2025 is 320, so the state's
# June is 320 + 150 + 50 = 520, 4 percent above FNA's 500 while its persons equal FNA's.
YA_HOUSEHOLDS = {
    uid: (county, {m: ((v[0] // 2 if v[0] is not None else None, v[1]) if isinstance(v, tuple) else v // 2) for m, v in months.items()})
    for uid, (county, months) in YA.items()
}
YA_HOUSEHOLDS["ya:001"][1]["2025-06"] = 320
# Alabama's own statewide row: the sum of its rows, but 860 in October 2025, 10 more than the sum.
YA_STATE = {"ya:state": (None, {m: (860 if m == "2025-10" else sum(r[1][m] if not isinstance(r[1][m], tuple) else (r[1][m][0] or 0)
                                                                  for r in YA.values()), ("state_total",)) for m in PUBLISHED})}
# Alaska (yb): one county from February 2025, behind FNA: 1000 to July, 950, then 900 in September.
YB = {"yb:013": ("02013", {**{m: 1000 for m in MONTHS[5:11]}, "2025-08": 950, "2025-09": 900})}
# Arizona (yc): equal to FNA in every month, with a break in September 2025.
YC = {"yc:001": ("04001", {**_flat(500), "2025-09": (600, ("series_break", "after_series_break")), "2025-10": (540, ("after_series_break",))})}
# Arkansas (yd): a county and a row of two counties; October 2024 is a disaster month (200 + 500),
# every other month 300 + 600 = 900 until October 2025, 270 + 540 = 810. Adults, which the state
# does not print, are two thirds of each count and children a third.
YD = {
    "yd:001": ("05001", _flat(300, **{"2024-10": (200, ("disaster_period",)), "2025-10": 270})),
    "yd:pair": (None, _flat(600, **{"2024-10": (500, ("disaster_period",)), "2025-10": 540})),
}


def _part(table, share, *extra):
    return {uid: (county, {m: ((v[0] * share // 3, (*v[1], *extra)) if isinstance(v, tuple) else (v * share // 3, extra))
                           for m, v in months.items()}) for uid, (county, months) in table.items()}


YD_ADULTS, YD_CHILDREN = _part(YD, 2, "derived"), _part(YD, 1)
# Colorado (ye): two offices, both serving Mu County, the South office Nu County too. 6,000 +
# 4,000 = 10,000, FNA's count, but 10,113 in September 2025 (1.13 percent above) and October 2025
# an unexplained one-month spike, so September is the headline and the compared month.
YE = {
    "ye:a": ("08001", _flat(6000, **{"2025-09": 6113, "2025-10": (6000, ("unexplained_spike",))})),
    "ye:b": (None, _flat(4000, **{"2025-10": (4000, ("unexplained_spike",))})),
}
# North Carolina (nc): a county, 700, and an Unassigned row, 50, which has no count from June
# 2025. March 2025 is 722 + 50 = 772 against FNA's 750, 2.933333 percent above.
NC = {
    "nc:001": ("37001", _flat(700, **{"2025-03": 722})),
    "nc:900": (None, _flat(50, **{m: (None, ("not_reported",)) for m in ("2025-06", "2025-07", "2025-08", "2025-09", "2025-10")})),
}
P_NOTES = {
    "ya": {"checked": date(2026, 10, 23), "source": "Two counties and a Specialty row, from the department's report.",
           "ratio": "ya ratio sentence", "ratio_leads": True, "series": None, "not_places": {"ya:900": "not a county; cases with no county"},
           "short": {"persons": {"text": "Alabama's count matches FNA's in every month but October 2025.",
                                 "check": [{"same": True, "except": ["2025-10"]}]}}},
    "yb": {"checked": date(2026, 10, 23), "source": "One borough.", "ratio": None, "series": None},
    "yc": {"checked": date(2026, 10, 24), "source": "One county.", "ratio": None, "series": None,
           "break": "In September 2025 Arizona's total rose {rose} percent, so changes across that month are not printed."},
    "yd": {"checked": date(2026, 10, 23), "source": "One county and a row of two.", "ratio": None, "series": None},
    "ye": {"checked": date(2026, 10, 23), "source": "Two offices.", "ratio": None, "series": None,
           "rows": {"one": "office", "many": "offices"},
           "event_words": {"unexplained_spike": "Both offices' counts for October 2025 stand apart from the months beside them, and the source gives no reason."}},
    "nc": {"checked": date(2026, 10, 23), "source": "One county and an Unassigned row.", "ratio": None, "series": None,
           "not_places": {"nc:900": "not a county; cases with no county"},
           "panels": {"nc_timeliness": ["Published each week.", "Each week is placed at its last day."]},
           "panel_short": {"nc_timeliness": {"text": "Each week is placed at its last day.", "about": 2}}},
}
P_POPEST = pl.DataFrame({"county_fips": ["01001", "01003", "02013", "04001", "05001", "05003", "05005", "08001", "08003", "37001"],
                         "year": [2025] * 10, "measure": ["population"] * 10,
                         "value": [10000, 8000, 5000, 6000, 3000, 2000, 4000, 70000, 30000, 9000]})
P_COUNTIES = {"01001": "Alpha County", "01003": "Beta County", "02013": "Gamma Borough", "04001": "Delta County",
              "05001": "Epsilon County", "05003": "Zeta County", "05005": "Eta County", "08001": "Mu County", "08003": "Nu County",
              "37001": "Xi County"}
ZIP = "data/raw/fns_state_monthly/2026-10-09/snap.zip"
CAPTURE = "data/raw/ya/2023-07-27/20230727132616_c.pdf"
# Alabama's files: two fetched on October 1 and 2, 2026, one a Wayback Machine capture of July
# 27, 2023 fetched on October 3, 2026, and a refetch on October 9 that found a.pdf unchanged.
P_FETCHES = {
    "ya": [
        {"url": "https://ya.example/a.pdf", "fetched_at": "2026-10-01T12:00:00+00:00", "fetch_date": "2026-10-01",
         "path": "data/raw/ya/2026-10-01/a.pdf", "stored": True},
        {"url": "https://ya.example/b.pdf", "fetched_at": "2026-10-02T12:00:00+00:00", "fetch_date": "2026-10-02",
         "path": "data/raw/ya/2026-10-02/b.pdf", "stored": True},
        {"url": "https://web.archive.org/web/20230727132616/https://ya.example/c.pdf", "fetched_at": "2026-10-03T20:27:07+00:00",
         "fetch_date": "2023-07-27", "path": CAPTURE, "stored": True},
        {"url": "https://ya.example/a.pdf", "fetched_at": "2026-10-09T12:00:00+00:00", "fetch_date": "2026-10-09",
         "path": "data/raw/ya/2026-10-01/a.pdf", "stored": False},
    ],
    FNS: [{"url": "https://fna.example/snap.zip", "fetched_at": "2026-10-09T08:00:00+00:00", "fetch_date": "2026-10-09",
           "path": ZIP, "stored": True}],
}
P_GENERAL = [{"id": "fna-revisions", "title": "FNA revises its latest months", "text": "The month tables mark the newest months as a first release."}]
# North Carolina's weekly timeliness: three weeks of September 2025, 90 of 100 on time each.
WEEKS = [(date(2025, 9, 1), date(2025, 9, 7)), (date(2025, 9, 8), date(2025, 9, 14)), (date(2025, 9, 15), date(2025, 9, 21))]
NC_TABLE = pl.DataFrame(
    [{"source_unit_id": "nc:state", "measure": m, "period_type": "week", "period_start": a, "period_end": b, "value": float(v), "flags": []}
     for a, b in WEEKS for m, v in (("apps_timely_all", 90), ("apps_untimely_all", 10), ("apps_timely_expedited", 40),
                                     ("apps_untimely_expedited", 5), ("apps_timely_not_expedited", 50), ("apps_untimely_not_expedited", 5))])


def _frame(rows):
    return pl.DataFrame(
        [{"state_fips": s, "county_fips": c, "source_unit_id": u, "month": m, "measure": measure, "value": v,
          "source_id": src, "vintage": "2026-10-09", "raw_sha256": f"sha-{u}-{m}", "flags": list(f)}
         for s, c, u, m, v, src, f, measure in rows], schema=PANEL_SCHEMA)


def _state(src, fips, table, measure="persons"):
    out = []
    for unit, (county, by_month) in table.items():
        for m, v in by_month.items():
            value, flags = v if isinstance(v, tuple) else (v, ())
            out.append((fips, county, unit, m, value, src, flags, measure))
    return out


def _fns():
    out = []
    for measure, of, default in (("persons", FNS_OF, 1000), ("households", FNS_HOUSEHOLDS_OF, 500)):
        for fips in STATE_FIPS.values():
            series = of.get(fips, _flat(default))
            for m in MONTHS:
                v = series.get(m)
                flags = ("not_reported",) if v is None else ("fns_initial",) if (fips, m) in FIRST_RELEASE else ()
                out.append((fips, None, f"fns:{fips}", m, v, FNS, flags, measure))
    return out


FIPS = {"ya": "01", "yb": "02", "yc": "04", "yd": "05", "ye": "08", "nc": "37"}


def _inputs(notes=P_NOTES, ya=YA, **over):
    fns = _frame(_fns())
    states = _frame(_state("ya", "01", ya) + _state("ya", "01", YA_HOUSEHOLDS, "households") + _state("ya", "01", YA_STATE)
                    + _state("yb", "02", YB) + _state("yc", "04", YC) + _state("yd", "05", YD)
                    + _state("yd", "05", YD_ADULTS, "persons_adults") + _state("yd", "05", YD_CHILDREN, "persons_children")
                    + _state("ye", "08", YE) + _state("nc", "37", NC))
    # Every FNA row was read from the one zip; Alabama's October 2025 counties from two files and
    # its July 2025 county One from the Wayback capture; its Specialty row's file is not in the log.
    archive = {f"sha-fns:{f}-{m}": [ZIP] for f in STATE_FIPS.values() for m in MONTHS}
    archive.update({"sha-ya:001-2025-10": ["data/raw/ya/2026-10-01/a.pdf"], "sha-ya:003-2025-10": ["data/raw/ya/2026-10-02/b.pdf"],
                    "sha-ya:001-2025-09": ["data/raw/ya/2026-10-01/a.pdf"], "sha-ya:001-2025-07": [CAPTURE]})
    fields = dict(
        panel=pl.concat([fns, states]),
        reconciliation={st: reconcile(states.filter(pl.col("source_id") == st), fns, f).table for st, f in FIPS.items()},
        state_fips=FIPS,
        unit_names={"ya:001": "One County", "ya:003": "Three County", "ya:900": "Specialty", "ya:state": "Alabama total",
                    "yb:013": "Thirteen", "yc:001": "One", "yd:001": "One", "yd:pair": "Three and Five",
                    "ye:a": "North Office", "ye:b": "South Office", "nc:001": "Xi", "nc:900": "Unassigned"},
        popest=P_POPEST, members={"yd:pair": ("05003", "05005"), "ye:b": ("08001", "08003")}, county_names=P_COUNTIES, combined={},
        notes=notes, archive_paths=archive, built_from={"panel_sha256": "test"}, notes_general=P_GENERAL, fetches=P_FETCHES,
        mechanism_tables={"nc_mechanism": NC_TABLE}, waiver_ends={"37": "2025-08-31"},
    )
    return Inputs(**{**fields, **over})


ALL = ["ya", "yb", "yc", "yd", "ye", "nc"]
# Arkansas's clauses for adults and children, which the dictionary keys by real states only.
YD_CLAUSES = {"persons_adults": "Arkansas prints no count of adults; this is its people less its children.",
              "persons_children": "Arkansas counts people under 18 as children."}


def _with_clauses(mp):
    for measure, clause in YD_CLAUSES.items():
        mp.setitem(DEFINITIONS, measure, (*DEFINITIONS[measure], ("Arkansas", {"yd": clause})))


def _build(inputs, states):
    with pytest.MonkeyPatch.context() as mp:
        _with_clauses(mp)
        return build_site(inputs, states)


_SITE = []


def site_all():
    """The synthetic site, built once: for a test that takes no fixture."""
    if not _SITE:
        _SITE.append(_build(_inputs(), ALL))
    return _SITE[0]


@pytest.fixture(scope="module")
def site():
    return site_all()


def _persons(site, st):
    return site[f"states/{st}.json"]["page"]["by_measure"]["persons"]


def _table_month(block, month):
    return next(r for r in block["months"] if r["month"] == month)


def test_the_state_headline_is_a_count_with_its_month_and_two_changes(site):
    page = site["states/ya.json"]["page"]
    assert page["opens_on"] == "persons" and [m["key"] for m in page["measures"]] == ["persons", "households"]
    h = _persons(site, "ya")["headline"]
    # October 2025, not November (the shutdown month, 820) or December (incomplete).
    assert (h["month"], h["value"], h["text"]) == ("2025-10", 850, "850")
    assert h["label"] == "October 2025, people receiving SNAP"
    twelve, july = h["changes"]
    # 850 / 1300 - 1 = -34.615385 from October 2024; 850 / 1000 - 1 = -15 from July 2025.
    assert (twelve["label"], twelve["text"]) == ("October 2024 to October 2025", "−34.6%")
    assert twelve["pct"] == pytest.approx(-34.615385, abs=1e-6)
    assert (july["label"], july["text"]) == ("July 2025 to October 2025", "−15.0%")
    assert h["note"] is None
    # 850 of the two counties' 10,000 + 8,000 residents: 4.722222 percent.
    assert h["share"] == {"pct": pytest.approx(4.722222, abs=1e-6), "text": "4.7%", "label": "Share of Alabama's 18,000 residents (2025)"}
    # The state's own statewide row says 860 for October 2025; the headline stays the sum of its
    # rows, 850, 10 fewer: 850 / 860 - 1 = -1.162791 percent.
    assert (h["statewide_value"], h["statewide_text"], h["sum_less_statewide"]) == (860, "860", -10)
    assert h["sum_vs_statewide_pct"] == pytest.approx(-1.162791, abs=1e-6)
    # A share of residents is of people only: the households headline has none.
    households = page["by_measure"]["households"]["headline"]
    assert (households["value"], households["share"], households["statewide_value"]) == (425, None, None)


def test_a_county_two_rows_serve_is_counted_once_and_neither_row_has_a_share(site):
    # Colorado's North office serves Mu County and its South office Mu and Nu: the state's
    # residents are 70,000 + 30,000 once each, so September 2025's 10,113 is 10.113 percent of
    # them (counting Mu twice would make it 170,000 and 5.9 percent).
    page = site["states/ye.json"]["page"]
    assert _persons(site, "ye")["headline"]["share"] == {"pct": pytest.approx(10.113), "text": "10.1%",
                                                          "label": "Share of Colorado's 100,000 residents (2025)"}
    assert {r["source_unit_id"]: (r["label"], r["shares"]) for r in page["rows"]} == {
        "ye:a": ("one of two offices serving Mu County", ["ye:b"]),
        "ye:b": ("covers Mu County and Nu County; North Office also serves Mu County", ["ye:a"])}
    assert all(r["share_pct"] is None for r in _persons(site, "ye")["rows"])
    # Each office's page is titled by its own name, says which office shares its county and
    # prints no share of residents.
    north = site["units/ye/a.json"]["page"]
    assert (north["title"], north["by_measure"]["persons"]["headline"]["share"]) == ("North Office", None)
    # Its subtitle is the table's phrase as a sentence's opening, with a capital.
    assert north["label"] == "One of two offices serving Mu County"
    assert north["facts"] == [{"label": "County FIPS code", "text": "08001"}, {"label": "Also serving Mu County", "text": "South Office"}]
    assert north["by_measure"]["persons"]["sentence"].startswith("6,113 people received SNAP through North Office in September 2025.")
    south = site["units/ye/b.json"]["page"]
    assert south["title"] == "South Office" and "residents" not in south["by_measure"]["persons"]["sentence"]


def test_a_chart_names_the_one_month_events_it_draws(site):
    # Colorado's October 2025 is an unexplained spike, drawn: the state chart's note and each
    # office's say so first, in a sentence. Arkansas's October 2024 disaster month is said the
    # same way. A chart with no such month says nothing of the kind.
    spike = "October 2025 is a one-month jump or dip the source does not explain."
    assert _persons(site, "ye")["chart"]["note"].startswith(spike)
    assert _table_month(_persons(site, "ye"), "2025-10")["notes"][0].startswith("A one-month jump or dip the source does not explain")
    assert site["units/ye/a.json"]["page"]["by_measure"]["persons"]["chart"]["note"] == spike
    assert _persons(site, "yd")["chart"]["note"].startswith("October 2024 is marked as a disaster period.")
    assert site["units/yd/001.json"]["page"]["by_measure"]["persons"]["chart"]["note"] == "October 2024 is marked as a disaster period."
    assert site["units/ya/001.json"]["page"]["by_measure"]["persons"]["chart"]["note"] is None
    # The shutdown month is the chart's band, already labeled: no sentence.
    assert "shutdown" not in (_persons(site, "ya")["chart"]["note"] or "")
    # No point is labeled: Colorado's spike month equals the month before, and Arkansas's
    # disaster month is 700 against 900.
    assert all(_persons(site, st)["chart"]["point_labels"] == [] for st in ALL)


def test_a_charts_event_sentence_names_only_the_months_the_chart_draws():
    # A jump in March and another in September; a chart of January to June names March alone, and
    # a chart of October on names neither. An event month with no count, or an incomplete one, is
    # not drawn and not named.
    words = {"one": "county", "many": "counties"}
    rows = {"2025-01": _row(10), "2025-03": _row(30, "unexplained_spike"), "2025-06": _row(10), "2025-09": _row(40, "unexplained_spike"),
            "2025-10": _row(10), "2025-11": _row(None, "unexplained_spike", usable=False), "2025-12": _row(9, "issuance_delayed", usable=False)}
    assert pages.event_note(rows, "2025-01", "2025-06", words) == "March 2025 is a one-month jump or dip the source does not explain."
    assert pages.event_note(rows, "2025-01", "2025-12", words) == "March and September 2025 are one-month jumps or dips the source does not explain."
    assert pages.event_note(rows, "2025-10", "2025-12", words) is None


def test_a_charts_event_sentence_is_refused_past_twenty_five_words():
    # Two kinds of event in one chart come to 30 words: the build stops and prints them.
    words = {"one": "county", "many": "counties"}
    rows = {"2025-01": _row(10, "issuance_delayed"), "2025-03": _row(30, "unexplained_spike"), "2025-05": _row(8, "disaster_period")}
    with pytest.raises(PageError, match="event sentence is over 25 words: Benefits for January 2025 were issued late"):
        pages.event_note(rows, "2025-01", "2025-03", words)
    # One kind, 18 words, passes; two months of it make the count plural.
    assert pages.event_note(rows, "2025-01", "2025-02", words) == (
        "Benefits for January 2025 were issued late, so that month's count is a fraction of a normal month.")
    two = {**rows, "2025-02": _row(11, "issuance_delayed")}
    assert pages.event_note(two, "2025-01", "2025-02", words) == (
        "Benefits for January and February 2025 were issued late, so those months' counts are a fraction of a normal month.")


def test_an_event_month_far_from_the_month_before_is_labeled_at_its_point():
    # October is a tenth of September: labeled. A jump to 1.9 times the month before is not, and
    # one to 2.5 times is, and its label says jump, as the month is above both months beside it.
    # The shutdown month is the band's, never a label. The first drawn month has no month before it.
    rows = {"2025-08": _row(1000, "disaster_period"), "2025-09": _row(1000), "2025-10": _row(100, "issuance_delayed"),
            "2025-11": _row(20, "shutdown_nov2025"), "2025-12": _row(1000), "2026-01": _row(1900, "unexplained_spike"),
            "2026-02": _row(1000), "2026-03": _row(2500, "unexplained_spike"), "2026-04": _row(1000)}
    assert pages.point_labels(rows, "2025-08", "2026-03") == [
        {"month": "2025-10", "label": "Benefits issued late, October 2025"}, {"month": "2026-03", "label": "One-month jump, March 2026"}]
    # With no count for the month after, the direction is not known and the label keeps both words.
    rows["2026-04"] = _row(None)
    assert pages.point_labels(rows, "2025-08", "2026-03")[1]["label"] == "One-month jump or dip, March 2026"
    assert pages.point_labels(rows, "2025-11", "2026-02") == []


def test_jump_or_dip_is_said_from_the_month_against_the_months_beside_it():
    # Wisconsin's persons around August 2026 and Kansas's around July 2025 (docs/sources/wi.md,
    # docs/sources/ks.md): above both months beside it is a jump, below both a dip.
    phrase = words.FLAG_PHRASES["unexplained_spike"]
    wi = {"2026-07": 652_645, "2026-08": 674_442, "2026-09": 647_734}
    ks = {"2025-06": 187_472, "2025-07": 180_687, "2025-08": 189_588}
    assert words.directed(phrase, ["2026-08"], wi) == "A one-month jump the source does not explain"
    assert words.directed(phrase, ["2025-07"], ks) == "A one-month dip the source does not explain"
    said = words.EVENT_WORDS["unexplained_spike"].format(month="July 2025")
    assert words.directed(said, ["2025-07"], ks) == "July 2025 has a one-month dip the source does not explain"
    # A month beside it with no count, a count between the two, or two months that differ: both words.
    assert words.directed(phrase, ["2026-08"], {**wi, "2026-09": None}) == phrase
    assert words.directed(phrase, ["2026-08"], {k: v for k, v in wi.items() if k != "2026-07"}) == phrase
    assert words.directed(phrase, ["2026-08"], {"2026-07": 600_000, "2026-08": 650_000, "2026-09": 700_000}) == phrase
    assert words.directed(phrase, ["2025-07", "2026-08"], {**wi, **ks}) == phrase
    # Another flag's words are left alone.
    assert words.directed("Marked as a disaster period", ["2025-07"], ks) == "Marked as a disaster period"


def _path(values: dict[str, int], flagged: set[str]) -> list[dict]:
    return [{"month": m, "value": v, "flags": ["unexplained_spike"] if m in flagged else [], "segment": "series", "usable": True}
            for m, v in values.items()]


def test_a_rows_jump_or_dip_is_the_states_where_every_row_carries_the_event_and_its_own_where_some_do():
    # The state dips in July 2025; row b rose that month. Where the flag is on every row, the
    # event is the source's, and row b's page says dip, the state's direction. Where only row b
    # carries it, row b's page says what its own count did: a jump.
    a = {"2025-06": 100, "2025-07": 80, "2025-08": 100}
    b = {"2025-06": 10, "2025-07": 12, "2025-08": 10}
    state = pages.state_rows([{"month": m, "state_value": a[m] + b[m], "flags": [], "segment": "series", "usable": True} for m in a])
    phrase = words.FLAG_PHRASES["unexplained_spike"]
    every = {"a": {"paths": {"persons": _path(a, {"2025-07"})}}, "b": {"paths": {"persons": _path(b, {"2025-07"})}}}
    some = {"a": {"paths": {"persons": _path(a, set())}}, "b": {"paths": {"persons": _path(b, {"2025-07"})}}}
    assert pages.source_wide(every) == {"persons": {"2025-07"}} and pages.source_wide(some) == {"persons": set()}
    for docs, said in ((every, "A one-month dip the source does not explain"), (some, "A one-month jump the source does not explain")):
        own = pages.path_rows(docs["b"]["paths"]["persons"])
        direction = pages.unit_direction(own, state, pages.source_wide(docs)["persons"])
        assert words.directed(phrase, ["2025-07"], direction) == said
        assert pages.event_note(own, "2025-06", "2025-08", pages.DEFAULT_ROWS, direction) == f"July 2025 is {said[0].lower()}{said[1:]}."
        assert pages.point_labels({**own, "2025-07": pages.Row(1, own["2025-07"].flags, "series", True)}, "2025-06", "2025-08",
                                  direction)[0]["label"] == f"One-month {said.split()[2]}, July 2025"
        assert pages.change_or_reason(own, "2025-07", "2025-08", direction)[1] == f"July 2025 has {said[0].lower()}{said[1:]}"


def test_jumps_or_dips_in_several_months_are_said_once_for_all_of_them():
    # Two months in one phrase: two jumps are "jumps", two dips "dips", and a jump and a dip keep
    # both words.
    phrase = words.EVENT_SENTENCES["unexplained_spike"][1].format(months="March and September 2025")
    jumps = {"2025-02": 10, "2025-03": 30, "2025-04": 10, "2025-08": 10, "2025-09": 40, "2025-10": 10}
    dips = {m: 50 - v for m, v in jumps.items()}
    mixed = {**jumps, "2025-09": 5}
    assert words.directed(phrase, ["2025-03", "2025-09"], jumps) == "March and September 2025 are one-month jumps the source does not explain."
    assert words.directed(phrase, ["2025-03", "2025-09"], dips) == "March and September 2025 are one-month dips the source does not explain."
    assert words.directed(phrase, ["2025-03", "2025-09"], mixed) == phrase
    # Through a chart's sentence, from the rows themselves.
    rows = {m: _row(v, *(("unexplained_spike",) if m in ("2025-03", "2025-09") else ())) for m, v in jumps.items()}
    assert pages.event_note(rows, "2025-01", "2025-12", pages.DEFAULT_ROWS) == (
        "March and September 2025 are one-month jumps the source does not explain.")
    # Said as another's count, the plural names it once.
    state = words.Whose(dips, "Kansas")
    assert words.directed(phrase, ["2025-03", "2025-09"], state) == (
        "March and September 2025 are one-month dips in Kansas's count that the source does not explain.")


def test_a_jump_or_dip_said_from_the_states_count_on_a_rows_page_names_the_state():
    # Every phrase that says "jump or dip" reads with the state's name: the chart's sentence, the
    # month table's note, the reason for a dash, the point label, and the comparison's "the month
    # before", which already names whose count it is.
    ks = words.Whose({"2025-06": 187_472, "2025-07": 180_687, "2025-08": 189_588}, "Kansas")
    said = {
        words.EVENT_SENTENCES["unexplained_spike"][0].format(months="July 2025"):
            "July 2025 is a one-month dip in Kansas's count that the source does not explain.",
        words.FLAG_PHRASES["unexplained_spike"]: "A one-month dip in Kansas's count that the source does not explain",
        words.EVENT_WORDS["unexplained_spike"].format(month="July 2025"):
            "July 2025 has a one-month dip in Kansas's count that the source does not explain",
        words.EVENT_ASIDES["unexplained_spike"][0]: "a one-month dip in Kansas's count that the source does not explain",
        f"{words.EVENT_LABELS['unexplained_spike']}, July 2025": "One-month dip in Kansas's count, July 2025",
        words.COMPARED_BEFORE["unexplained_spike"].format(name="Kansas"): "a one-month dip in Kansas's count",
    }
    for phrase, expected in said.items():
        assert words.directed(phrase, ["2025-07"], ks) == expected
    # Where the state's count cannot say (no month after), both words stay and no name is added.
    assert words.directed(words.FLAG_PHRASES["unexplained_spike"], ["2025-07"], words.Whose({"2025-06": 1, "2025-07": 0}, "Kansas")) == (
        words.FLAG_PHRASES["unexplained_spike"])


# Alabama (ya) with July 2025 a one-month event: county One falls from 600 to 500 and county
# Three rises from 300 to 330, so the state goes 1,000, 930, 940, a dip, while county Three's own
# count jumps. `every` puts the flag on all three rows of persons; `one` on county Three alone.
def _ya_july(flagged: set[str]) -> dict:
    ya = {uid: (c, dict(ms)) for uid, (c, ms) in YA.items()}
    ya["ya:001"][1]["2025-07"] = 500
    ya["ya:003"][1]["2025-07"] = 330
    for uid in flagged:
        ya[uid][1]["2025-07"] = (ya[uid][1]["2025-07"], ("unexplained_spike",))
    notes = {**P_NOTES, "ya": {k: v for k, v in P_NOTES["ya"].items() if k != "short"}}  # its sentence checks July 2025
    return _build(_inputs(notes=notes, ya=ya), ALL)


_YA_JULY: dict[str, dict] = {}


def _ya_july_site(which: str) -> dict:
    if which not in _YA_JULY:
        _YA_JULY[which] = _ya_july({"ya:001", "ya:003", "ya:900"} if which == "every" else {"ya:003"})
    return _YA_JULY[which]


def test_on_a_rows_page_a_jump_or_dip_every_row_carries_is_the_states_and_names_it():
    # County Three rose in July 2025 and the state dipped. Every phrase on its page that says the
    # month says the state's dip, as Alabama's: its month note, its chart's note and the compared
    # view's, the reasons for a dash beside its headline and the sentence that says them, and
    # every null change in its file, which equals what the page prints.
    built = _ya_july_site("every")
    dip = "a one-month dip in Alabama's count that the source does not explain"
    unit = built["units/ya/003.json"]
    bm = unit["page"]["by_measure"]["persons"]
    assert bm["month_notes"]["2025-07"] == [f"A{dip[1:]}"]
    assert bm["chart"]["note"] == f"July 2025 is {dip}."
    assert bm["index"]["note"] == f"July 2025 is {dip}." and bm["index"]["month_notes"]["2025-07"] == [f"A{dip[1:]}"]
    (july,) = [c for c in bm["headline"]["changes"] if c["from_month"] == "2025-07"]
    assert july["reason"] == f"July 2025 has {dip}"
    # The state's own changes beside the row's say the same of the state's count.
    (state_july,) = [c for c in bm["headline"]["state_changes"] if c["from_month"] == "2025-07"]
    assert state_july["reason"] == f"July 2025 has {dip}"
    assert f"No change from July 2025 is printed because July 2025 has {dip}." in bm["sentence"]
    path = {r["month"]: r for r in unit["paths"]["persons"]}
    assert path["2025-10"]["change_reason"] == july["reason"]
    assert {r["change_reason"] for r in path.values() if "one-month" in (r["change_reason"] or "")} == {july["reason"]}
    # The state's own page says the dip without its name, and so does its table of rows, for
    # county Three as for the others: one reason, said once.
    page = built["states/ya.json"]["page"]["by_measure"]["persons"]
    assert page["chart"]["note"].startswith("July 2025 is a one-month dip the source does not explain.")
    assert _table_month(page, "2025-07")["notes"][0] == "A one-month dip the source does not explain"
    assert "No change from July 2025 is printed because July 2025 has a one-month dip the source does not explain." in page["rows_caption"]
    assert {u["change_reason"] for u in built["states/ya.json"]["units"]} == {"July 2025 has a one-month dip the source does not explain"}
    # The notes page says the state's word.
    (event,) = [e for e in _section(built["notes.json"], "ya")["events"] if e["id"] == "ya-unexplained-spike"]
    assert event["title"] == "A one-month dip the source does not explain, July 2025"
    assert event["text"].startswith("A one-month dip the source does not explain in July 2025.")
    assert _undirected_events(built) == []


def test_three_dips_in_one_state_are_said_in_the_plural_everywhere():
    # Kansas carries the event in June 2023, May 2025 and July 2025 (decided 2026-12-04). Here
    # Alabama dips in March, May and July 2025 on every row: county One falls from 600 to 500 in
    # each, and nothing else moves. Every phrase that names the three months says them as dips,
    # in the plural: the state's chart, a row's chart (naming the state), the notes page's
    # comparison chart and its event entry.
    ya = {uid: (c, dict(ms)) for uid, (c, ms) in YA.items()}
    dips = ("2025-03", "2025-05", "2025-07")
    for m in dips:
        ya["ya:001"][1][m] = 500
        for uid in ya:
            ya[uid][1][m] = (ya[uid][1][m], ("unexplained_spike",))
    notes = {**P_NOTES, "ya": {k: v for k, v in P_NOTES["ya"].items() if k != "short"}}
    built = _build(_inputs(notes=notes, ya=ya), ALL)
    said = "March, May and July 2025 are one-month dips the source does not explain."
    assert said in built["states/ya.json"]["page"]["by_measure"]["persons"]["chart"]["note"]
    assert built["units/ya/003.json"]["page"]["by_measure"]["persons"]["chart"]["note"] == (
        "March, May and July 2025 are one-month dips in Alabama's count that the source does not explain.")
    section = _section(built["notes.json"], "ya")
    # The three dips are the only months of Alabama's people outside the band, and the line leaves
    # them out, so no chart is drawn and the dated events say them.
    assert not section["comparison"]["by_measure"]["persons"]["chart"]["drawn"]
    (event,) = [e for e in section["events"] if e["id"] == "ya-unexplained-spike"]
    assert event["title"] == "One-month dips the source does not explain, March, May and July 2025"
    assert event["text"].startswith(said)
    assert event["months"] == list(dips)
    assert _undirected_events(built) == []


def test_where_only_some_rows_carry_a_jump_or_dip_the_rows_page_says_its_own_and_the_state_keeps_both_words():
    # County Three alone carries July 2025 and jumped; the state's sum dipped. County Three's page
    # says its own jump, naming no state. Everything the state says of the month keeps both words:
    # its month table (with how many rows carry it), its chart, its reasons, its file's records,
    # and the notes page.
    built = _ya_july_site("one")
    bm = built["units/ya/003.json"]["page"]["by_measure"]["persons"]
    assert bm["month_notes"]["2025-07"] == ["A one-month jump the source does not explain"]
    assert bm["chart"]["note"] == "July 2025 is a one-month jump the source does not explain."
    page = built["states/ya.json"]["page"]["by_measure"]["persons"]
    assert _table_month(page, "2025-07")["notes"][0] == "A one-month jump or dip the source does not explain (1 of 3 rows)"
    assert page["chart"]["note"].startswith("July 2025 is a one-month jump or dip the source does not explain.")
    doc = built["states/ya.json"]
    assert doc["headline"]["state_change_reason"] == "July 2025 has a one-month jump or dip the source does not explain"
    july = {r["month"]: r for r in doc["series"]["persons"]["months"]}["2025-10"]
    assert july["state_change_reason"] == "July 2025 has a one-month jump or dip the source does not explain"
    # The file's record for county Three says the state's reason; the two rows without the event keep
    # their own change, as on the page, with no distance from the state's, which is not printed.
    units = {u["source_unit_id"]: u for u in doc["units"]}
    assert (units["ya:003"]["change_pct"], units["ya:003"]["change_reason"]) == (None, "July 2025 has a one-month jump or dip the source does not explain")
    on_page = {r["source_unit_id"]: r["change_july_pct"] for r in page["rows"]}
    assert on_page["ya:003"] is None
    for uid in ("ya:001", "ya:900"):
        assert units[uid]["change_pct"] is not None and units[uid]["change_pct"] == on_page[uid], uid
        assert units[uid]["change_reason"] is None and units[uid]["deviation_pts"] is None, uid
    (event,) = [e for e in _section(built["notes.json"], "ya")["events"] if e["id"] == "ya-unexplained-spike"]
    assert "jump or dip" in event["title"] and "jump or dip" in event["text"]


def test_a_chart_says_why_its_line_has_gaps_where_not_every_row_has_a_count():
    # Indiana's line is drawn in the months every county's report is on file: two gaps inside
    # its span, three months, are said; a partial month after its last drawn month is not.
    rows = {"2025-01": _row(10), "2025-02": _row(None, "partial_month", usable=False), "2025-03": _row(9),
            "2025-04": _row(None, "partial_month", usable=False), "2025-05": _row(None, "partial_month", usable=False),
            "2025-06": _row(8), "2025-07": _row(None, "partial_month", usable=False)}
    words = {"one": "county", "many": "counties"}
    assert pages.gap_note("Indiana", rows, words) == (
        "Indiana's line is not drawn in the three months in which not every county has a count.")
    assert pages.gap_note("Indiana", {m: r for m, r in rows.items() if m != "2025-04" and m != "2025-05" and m != "2025-02"}, words) is None
    one = {"2025-01": _row(10), "2025-02": _row(None, "partial_month", usable=False), "2025-03": _row(9)}
    assert pages.gap_note("Indiana", one, words) == "Indiana's line is not drawn in the month in which not every county has a count."
    # A month not drawn because it is of an earlier series is no such gap; a month with no count
    # at all is, said apart from the incomplete one.
    mixed = {"2025-01": _row(10), "2025-02": _row(None, "partial_month", usable=False), "2025-03": _row(7, "before_series_break", usable=False),
             "2025-04": _row(None, "not_reported", usable=False), "2025-05": _row(9)}
    assert pages.gap_note("Indiana", mixed, words) == (
        "Indiana's line is not drawn in two months. Of these, one has no published count and in one not every county has a count.")
    assert pages.gap_note("Indiana", {m: r for m, r in mixed.items() if m not in ("2025-02", "2025-04")}, words) is None


def test_a_chart_says_which_kind_of_month_with_no_count_its_line_leaves_out():
    # Kansas's reports that stop short: the rows cite the short file, so no count was published.
    # Vermont's months: the rows cite no file, so no archived file holds them, published or not.
    words = {"one": "county", "many": "counties"}
    gap = Row(None, frozenset({"not_reported"}), "series", False)
    rows = {"2024-01": _row(10), "2024-02": gap, "2024-03": gap, "2024-04": _row(9)}
    assert pages.gap_note("Kansas", rows, words) == "Kansas's line is not drawn in the two months with no published count."
    unfiled = {m: replace(r, unfiled=r.value is None) for m, r in rows.items()}
    assert pages.gap_note("Vermont", unfiled, words) == "Vermont's line is not drawn in the two months with no archived county report."
    # Months before the first drawn month or after the last are no gap.
    assert pages.gap_note("Vermont", {"2024-02": gap, "2024-03": _row(10), "2024-04": _row(9), "2024-05": gap}, words) is None
    # A month in which no county's report is on file is incomplete too (Indiana's rows carry
    # partial_month in every month any county is missing); it is said as a month with no archived
    # report, the kind tested first, not as one in which not every county has a count.
    none_on_file = Row(None, frozenset({"partial_month", "not_reported"}), "series", False, unfiled=True)
    some_on_file = Row(None, frozenset({"partial_month"}), "series", False)
    rows = {"2024-01": _row(10), "2024-02": none_on_file, "2024-03": none_on_file, "2024-04": some_on_file, "2024-05": _row(9)}
    assert pages.gap_note("Indiana", rows, words) == (
        "Indiana's line is not drawn in three months. Of these, two have no archived county report and in one not every county has a count.")


def test_a_charts_gap_note_counts_only_the_months_its_view_draws():
    # Kansas opens on "Since 2023": the gaps of 2021 are not in that view, and are not counted.
    words = {"one": "county", "many": "counties"}
    gap = _row(None, "not_reported", usable=False)
    rows = {"2021-03": _row(12), "2021-04": gap, "2021-05": gap, "2021-06": _row(11), "2023-01": _row(10), "2024-02": gap, "2024-03": _row(9)}
    assert pages.gap_note("Kansas", rows, words) == "Kansas's line is not drawn in the three months with no published count."
    assert pages.gap_note("Kansas", rows, words, "2023-01") == "Kansas's line is not drawn in the month with no published count."
    notes = pages.view_notes(lambda view: pages.gap_note("Kansas", rows, words, view), ["July 2025 is a dip."], "2021-03")
    assert notes == {"note": "Kansas's line is not drawn in the three months with no published count. July 2025 is a dip.",
                     "note_since_2023": "Kansas's line is not drawn in the month with no published count. July 2025 is a dip."}
    # A view with no gap in it says nothing of gaps, and nothing at all where it has nothing else to say.
    early = {m: r for m, r in rows.items() if m != "2024-02"}
    assert pages.view_notes(lambda view: pages.gap_note("Kansas", early, words, view), [None], "2021-03") == {
        "note": "Kansas's line is not drawn in the two months with no published count.", "note_since_2023": None}
    # A chart that starts in 2023 or later has one view, and one note.
    assert pages.view_notes(lambda view: pages.gap_note("Kansas", rows, words, view), [], "2023-01") == {
        "note": "Kansas's line is not drawn in the three months with no published count."}


def test_a_charts_gap_note_fits_the_word_limit_for_any_kinds_and_the_longest_name():
    # The longest name it is built to fit, with the longest word for a row any state uses, in
    # every combination of the three kinds, one month or many of each.
    name = " ".join(["Lower", "Connecticut", "River", "Valley", "Planning", "Region", "Long", "Name"][:pages.GAP_NAME_WORDS])
    assert len(name.split()) == pages.GAP_NAME_WORDS
    words = {"one": "planning region", "many": "planning regions"}
    kinds = {"unfiled": Row(None, frozenset({"not_reported"}), "series", False, unfiled=True),
             "unpublished": Row(None, frozenset({"not_reported"}), "series", False),
             "partial": Row(None, frozenset({"partial_month"}), "series", False)}
    for chosen in itertools.chain.from_iterable(itertools.combinations(kinds, k) for k in (1, 2, 3)):
        for n in (1, 2, 13):
            rows, month = {"2024-01": _row(10)}, 2
            for kind in chosen:
                for _ in range(n):
                    rows[f"{2024 + (month - 1) // 12}-{(month - 1) % 12 + 1:02d}"] = kinds[kind]
                    month += 1
            rows[f"{2024 + (month - 1) // 12}-{(month - 1) % 12 + 1:02d}"] = _row(9)
            note = pages.gap_note(name, rows, words)
            sentences = [s + "." for s in note.removesuffix(".").split(". ")]
            assert all(pages.word_count(s) <= pages.EVENT_NOTE_WORDS for s in sentences), note
    # And a name past it is refused rather than printed over the limit.
    with pytest.raises(pages.PageError, match="gaps is over 25 words"):
        pages.gap_note(" ".join(["Name"] * 12), {"2024-01": _row(10), "2024-02": kinds["partial"], "2024-03": _row(9)}, words)


def test_no_states_word_for_its_rows_is_longer_than_a_gap_note_fits():
    notes = _yaml(commands.NOTES_PATH)
    assert all(len(w.split()) <= 2 for n in notes.values() if isinstance(n, dict) and n.get("rows") for w in n["rows"].values())


def test_the_reason_beside_a_dash_says_which_kind_of_month_has_no_count():
    rows = {"2024-10": _row(None, "not_reported", usable=False), "2025-07": _row(100), "2025-10": _row(90)}
    assert pages.change_or_reason(rows, "2024-10", "2025-10") == (None, "there is no count for October 2024")
    rows["2024-10"] = replace(rows["2024-10"], unfiled=True)
    assert pages.change_or_reason(rows, "2024-10", "2025-10") == (None, "no file in the archive has the count for October 2024")


def test_a_month_no_archived_file_holds_is_one_whose_rows_cite_no_file():
    # Two rows. March: both null, neither cites a file (Vermont's months). April: both null and
    # each cites the file that stops short (Kansas's). May: one null citing nothing, the other
    # counted from a file (an Indiana county with no report in a month others have).
    def raw(month, value, sha, *flags):
        return {"month": month, "measure": "persons", "value": value, "raw_sha256": sha, "flags": list(flags)}

    a = [raw("2025-03", None, None, "not_reported"), raw("2025-04", None, "f", "not_reported"), raw("2025-05", None, None, "not_reported", "partial_month")]
    b = [raw("2025-03", None, None, "not_reported"), raw("2025-04", None, "f", "not_reported"), raw("2025-05", 7, "g", "partial_month")]
    assert pages.unfiled_months(a, "persons") == {"2025-03", "2025-05"} and pages.unfiled_months(a, "households") == set()
    assert pages.unfiled_months(b, "persons") == {"2025-03"}
    assert pages.unit_rows_unfiled([a, b]) == {"persons": {"2025-03"}}


def test_a_phrase_that_holds_in_every_month_is_said_once():
    withheld = "Leaves out counts the source withheld"
    notes = [[withheld, "FNA's count is a first release"], [withheld]]
    assert pages.said_once(notes, "Massachusetts's") == "Each of Massachusetts's counts here leaves out counts the source withheld."
    assert notes == [["FNA's count is a first release"], []]
    # Where one month lacks it, every month keeps it.
    some = [[withheld], []]
    assert pages.said_once(some, "Massachusetts's") is None and some == [[withheld], []]
    assert pages.said_once([], "Massachusetts's") is None
    # Any other note in every one of four or more months is said once, as a sentence.
    derived = "Computed from figures the source prints"
    mo = [[derived, "FNA has not yet published this month"], [derived], [derived], [derived, "Government shutdown month"]]
    assert pages.said_once(mo, "Missouri's") == "Each count here is computed from figures the source prints."
    assert mo == [["FNA has not yet published this month"], [], [], ["Government shutdown month"]]
    three = [[derived], [derived], [derived]]
    assert pages.said_once(three, "Missouri's") is None and three == [[derived]] * 3
    # A phrase that is no complement of "is" follows "In every month here," with no colon.
    parts = "The printed total differs from the sum of its parts (2 of 36 counties)"
    assert pages.said_once([[parts] for _ in range(4)], "Oregon's") == (
        "In every month here, the printed total differs from the sum of its parts (2 of 36 counties).")


def test_a_withheld_note_some_rows_carry_is_said_once_with_the_rows_as_its_subject():
    # Connecticut's shape: in every month some of the rows with a count leave out what the source
    # withheld, how many changing from month to month, so no two months' notes are the same words.
    some = [[f"{WITHHELD} (5 of 11 rows)", "FNA's count is a first release"], [f"{WITHHELD} (9 of 11 rows)"],
            [f"{WITHHELD} (8 of 11 rows)", "Government shutdown month"]]
    assert pages.said_once(some, "Connecticut's", [10, 10, 10]) == (
        "In every month here, 5 to 9 of Connecticut's 10 rows with a count leave out counts the source withheld.")
    assert some == [["FNA's count is a first release"], [], ["Government shutdown month"]]
    # One row only: the verb agrees. A month with the bare phrase is one every row with a count carries.
    one = [[f"{WITHHELD} (1 of 3 rows)"], [f"{WITHHELD} (1 of 3 rows)"]]
    assert pages.said_once(one, "Oregon's", [2, 2]) == (
        "In every month here, 1 of Oregon's 2 rows with a count leaves out counts the source withheld.")
    assert pages.said_once([[f"{WITHHELD} (2 of 4 counties)"], [WITHHELD]], "Iowa's", [3, 3]) == (
        "In every month here, 2 to 3 of Iowa's 3 counties with a count leave out counts the source withheld.")
    # Where one month lacks it, every month keeps it.
    gap = [[f"{WITHHELD} (5 of 11 rows)"], []]
    assert pages.said_once(gap, "Connecticut's", [10, 10]) is None and gap == [[f"{WITHHELD} (5 of 11 rows)"], []]
    # More rows carrying it than have a count, or no count of the rows with one, is refused.
    with pytest.raises(pages.PageError, match="more rows"):
        pages.said_once([[f"{WITHHELD} (11 of 11 rows)"]], "Connecticut's", [10])
    with pytest.raises(pages.PageError, match="how many rows have a count"):
        pages.said_once([[f"{WITHHELD} (5 of 11 rows)"]], "Connecticut's")


def _withheld_table(county_flags, other_flags, notes_yaml, other_value=2):
    """A state of two counties and one row that is no place, over four months."""
    months = ["2025-07", "2025-08", "2025-09", "2025-10"]
    unit_rows = {"xx:1": {m: _row(100, *county_flags) for m in months}, "xx:2": {m: _row(50, *county_flags) for m in months},
                 "xx:other": {m: _row(other_value, *other_flags) for m in months}}
    flags = sorted(set(county_flags) | set(other_flags))
    series = [{"month": m, "state_value": 152, "fns_value": 150, "ratio": 152 / 150, "flags": flags, "fns_flags": [],
               "segment": "series", "usable": True} for m in months]
    return pages._month_table("xx", "Massachusetts", "persons", {"one": "county", "many": "counties"}, series, unit_rows,
                              {"xx:1": "One", "xx:2": "Two", "xx:other": "Other"}, {}, False, notes_yaml, [])


WITHHELD = "Leaves out counts the source withheld"


def test_a_months_column_one_row_got_wrong_is_said_on_the_states_table():
    # North Carolina's shape: in one month one county's sheet names the month before in its own
    # month column. The cell says so, as it does where two counties' sheets do.
    months = ["2025-07", "2025-08", "2025-09", "2025-10"]
    unit_rows = {"xx:1": {m: _row(100, *(("reportmonth_mismatch",) if m == "2025-08" else ())) for m in months},
                 "xx:2": {m: _row(50) for m in months}}
    series = [{"month": m, "state_value": 150, "fns_value": 150, "ratio": 1.0, "flags": ["reportmonth_mismatch"] if m == "2025-08" else [],
               "fns_flags": [], "segment": "series", "usable": True} for m in months]
    table, _, _ = pages._month_table("xx", "North Carolina", "persons", {"one": "county", "many": "counties"}, series, unit_rows,
                                     {"xx:1": "One", "xx:2": "Two"}, {}, True, {}, [])
    august = next(r for r in table if r["month"] == "2025-08")
    assert august["notes"] == ["The source's own month column names the month before; the sheet's month is kept (1 of 2 counties)"]
    assert "notes_csv" not in august


def test_rows_that_leave_out_withheld_counts_beside_a_row_that_holds_them_say_so_on_their_own_pages():
    # Massachusetts's shape: two counties that leave out what the source withheld, and the row
    # state-notes.yaml names as holding those counts, with no flag, so the state's count leaves
    # out nothing.
    rows, note, _ = _withheld_table(("omits_withheld",), (), {"withheld_row": "xx:other"})
    assert note is None and all(r["notes"] == [] for r in rows)
    # The table's download keeps it, with how many rows carry it.
    assert all(r["notes_csv"] == [f"{WITHHELD} (2 of 3 rows)"] for r in rows)
    # Where every row leaves them out, the state's count does too, and the table says so once.
    rows, note, _ = _withheld_table(("omits_withheld",), ("omits_withheld",), {"withheld_row": "xx:other"})
    assert note == "Each of Massachusetts's counts here leaves out counts the source withheld." and all(r["notes"] == [] for r in rows)


def test_rows_that_leave_out_withheld_counts_with_no_row_that_holds_them_keep_the_note_on_the_state_table():
    # Connecticut's shape: regions that leave out towns' withheld counts and an Out of State row,
    # and no row that holds the withheld counts, so the state's count is short too.
    # The table prints it: here, in all four months alike, said once in the table's note, as a
    # sentence whose subject is the rows that carry it.
    rows, note, _ = _withheld_table(("omits_withheld",), (), {})
    assert note == "In every month here, 2 of Massachusetts's 3 rows with a count leave out counts the source withheld."
    assert all(r["notes"] == [] and r["notes_csv"] == [f"{WITHHELD} (2 of 3 rows)"] for r in rows)
    # A named row with no count in the month holds nothing that month, and every row there is leaves them out.
    _, note, _ = _withheld_table(("omits_withheld",), (), {"withheld_row": "xx:other"}, other_value=None)
    assert note == "Each of Massachusetts's counts here leaves out counts the source withheld."
    # How some rows are computed is the rows' pages' to say, with or without a named row.
    rows, _, _ = _withheld_table(("derived",), (), {})
    assert all(r["notes"] == [] and r["notes_csv"] == ["Computed from figures the source prints (2 of 3 rows)"] for r in rows)


def test_what_a_tables_note_says_once_stays_on_each_month_for_the_csv(site):
    # Every one of Arkansas's 14 months of adults is computed (two thirds of each count), so the
    # table's note says so once and no cell does; each month still carries the phrase for the
    # table's CSV, which has no note. A month whose cell prints all its notes carries no copy.
    adults = site["states/yd.json"]["page"]["by_measure"]["persons_adults"]
    phrase = "Computed from figures the source prints"
    assert adults["months_note"] == "Each count here is computed from figures the source prints."
    assert len(adults["months"]) == 14 and all(phrase not in r["notes"] and r["notes_csv"][0] == phrase for r in adults["months"])
    assert _table_month(adults, "2024-10") == {**_table_month(adults, "2024-10"), "notes": ["Marked as a disaster period"],
                                               "notes_csv": [phrase, "Marked as a disaster period"]}
    assert all("notes_csv" not in r for r in _persons(site, "yd")["months"])
    # The county's own table: the phrase the note says once, for every month the county has a count.
    county = site["units/yd/001.json"]["page"]["by_measure"]
    assert county["persons_adults"]["months_once"] == [phrase] and phrase not in str(county["persons_adults"]["month_notes"])
    assert county["persons"]["months_once"] == [] and county["persons"]["months_note"] is None


def test_a_rows_month_table_notes_every_measure_and_names_the_measures_a_note_is_about():
    # Missouri's county of April 2025: adults and children, not people or households, print a
    # total that differs from its parts. The table prints every measure, so its one Notes cell
    # says the note and which measures it is about; a note every measure carries is said bare.
    mismatch = "The printed total differs from the sum of its parts"
    measures = ["persons", "households", "persons_adults", "persons_children"]
    notes = {"persons": {"2025-11": ["Government shutdown month"]}, "households": {"2025-11": ["Government shutdown month"]},
             "persons_adults": {"2025-04": [mismatch], "2025-11": ["Government shutdown month"]},
             "persons_children": {"2025-04": [mismatch], "2025-11": ["Government shutdown month"]}}
    held = {m: {"2025-04", "2025-11"} for m in measures}
    assert pages.notes_by_month(measures, notes, held) == {"2025-04": [f"{mismatch} (adults and children)"],
                                                           "2025-11": ["Government shutdown month"]}
    # A month only some measures have a row in: a note all of those carry is said bare.
    held["persons_children"] = {"2025-11"}
    notes["persons_children"] = {"2025-11": ["Government shutdown month"]}
    assert pages.notes_by_month(measures, notes, held)["2025-04"] == [f"{mismatch} (adults)"]


def test_a_rows_month_table_says_once_what_one_measure_carries_in_every_month_and_names_the_measure(site):
    # Arkansas's county One: its adults are computed in every month, its people and children
    # not. The page's table, of every measure, says so once of adults, and its download puts
    # the note back on every month, naming adults.
    page = site["units/yd/001.json"]["page"]
    phrase = "Computed from figures the source prints"
    assert page["months_note"] == "Each count of adults here is computed from figures the source prints."
    assert page["month_notes"] == {"2024-10": ["Marked as a disaster period"]}
    assert page["month_notes_csv"]["2024-10"] == ["Marked as a disaster period", f"{phrase} (adults)"]
    counted = [r["month"] for r in site["units/yd/001.json"]["months"] if r["measure"] == "persons_adults" and r["value"] is not None]
    assert counted and all(f"{phrase} (adults)" in page["month_notes_csv"][m] for m in counted)
    # A row of one measure keeps its table's note as it was (Alabama's county One, people and households).
    assert site["units/ya/001.json"]["page"]["months_note"] is None


def test_a_flag_of_the_whole_series_no_cell_prints_is_said_once_on_a_rows_page():
    # Minnesota's shape: every row of the state includes state-funded food assistance in every
    # month. The flag prints in no cell; each row's page says it once, above its month table,
    # as a Massachusetts county says what it leaves out, and the download puts it on every month.
    ya = {uid: (c, {m: (v[0], (*v[1], "includes_state_funded")) if isinstance(v, tuple) else (v, ("includes_state_funded",))
                    for m, v in ms.items()}) for uid, (c, ms) in YA.items()}
    built = _build(_inputs(ya=ya), ["ya"])
    page = built["units/ya/003.json"]["page"]
    said = "Each of Beta County's counts here includes people on state-funded food assistance, which FNA does not count."
    assert page["by_measure"]["persons"]["months_note"] == said
    assert not any("state-funded" in p for ps in page["month_notes"].values() for p in ps)
    # Its households here carry no such flag, so the table of both measures names the one it is about.
    assert page["by_measure"]["households"]["months_note"] is None and page["months_note"] == (
        "Each of Beta County's counts of people here includes people on state-funded food assistance, which FNA does not count.")
    counted = {r["month"] for r in built["units/ya/003.json"]["months"] if r["measure"] == "persons" and r["value"] is not None}
    assert all("Includes state-funded food assistance (people)" in page["month_notes_csv"][m]
               for m in counted)
    # A flag some counted month lacks is not the whole series's, and is not said once.
    ya_gap = {**ya, "ya:003": (ya["ya:003"][0], {**ya["ya:003"][1], "2025-09": (260, ())})}
    page = _build(_inputs(ya=ya_gap), ["ya"])["units/ya/003.json"]["page"]
    assert "state-funded" not in (page["by_measure"]["persons"]["months_note"] or "") and "state-funded" not in (page["months_note"] or "")


def test_the_row_of_withheld_counts_is_said_as_withheld_counts_and_compared_with_no_one():
    # Massachusetts's Suppressed Counts: the row adds up the cells the source withheld, not people.
    # Here Alabama's Specialty row, 100 in every month, named as the row that holds them.
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "withheld_row": "ya:900"}}
    page = _build(_inputs(notes=notes), ["ya"])["units/ya/900.json"]["page"]
    bm = page["by_measure"]["persons"]
    assert bm["sentence"] == ("Alabama's withheld counts of people summed to 100 in October 2025. That is about the same as in "
                              "October 2024 and about the same as in July 2025.")
    assert bm["chart"]["title"] == "Alabama's withheld counts of people, summed, by month"
    assert bm["index"] is None and "Across Alabama" not in bm["sentence"] and "receiving SNAP" not in json.dumps(page)
    # Any other row keeps its count of people and its compared view.
    other = site_all()["units/ya/900.json"]["page"]["by_measure"]["persons"]
    assert other["sentence"].startswith("100 people were in Alabama's Specialty row") and other["index"] is not None


def test_a_name_the_pages_correct_is_corrected_everywhere_the_pages_print_it_and_said_in_the_notes(monkeypatch):
    # Illinois's "St. Clari County FCRC": the source's misspelling, kept in the row's id, printed
    # corrected on every page, in the search and in the other office's label, and said in the notes.
    monkeypatch.setitem(words.DISPLAY_NAMES, "ye:a", ("North Office", "Nord Office"))
    built = _build(_inputs(), ALL)
    names = {u["source_unit_id"]: u["name"] for u in built["states/ye.json"]["units"]}
    assert names == {"ye:a": "Nord Office", "ye:b": "South Office"}
    assert "North Office" not in json.dumps(built["states/ye.json"]["page"]) and "North Office" not in json.dumps(built["units/ye/b.json"])
    assert built["units/ye/a.json"]["page"]["title"] == "Nord Office"
    assert {e["name"] for e in built["search.json"]["entries"] if e.get("source_unit_id", "").startswith("ye:")} == {"Nord Office", "South Office"}
    notes = {e["id"]: e for e in _section(built["notes.json"], "ye")["standing"]}
    assert notes["ye-names"]["text"] == "These pages print Nord Office where the source's latest report prints “North Office”."
    # A source that no longer prints the name listed stops the build, so the note is never false.
    monkeypatch.setitem(words.DISPLAY_NAMES, "ye:a", ("Nrth Office", "Nord Office"))
    with pytest.raises(words.WordsError, match="DISPLAY_NAMES corrects ye:a's name 'Nrth Office', and the source now prints 'North Office'"):
        _build(_inputs(), ["ye"])
    # A combined map feature's name corrects the part that is the row's, in the `combined` the
    # map reads (site/app.js mapSection `nameOf`: a combined feature's tooltip and keyboard words
    # are `bm.combined[].name`), not only the state file's own list.
    monkeypatch.setitem(words.DISPLAY_NAMES, "ye:a", ("North Office", "Nord Office"))
    feature = {"units": ["ye:a", "ye:b"], "name": "North Office / South Office", "county_fips": None,
               "member_county_fips": ["08001", "08003"], "combined": True}
    built = _build(_inputs(combined={"ye": [feature]}), ["ye"])
    for bm in built["states/ye.json"]["page"]["by_measure"].values():
        assert [c["name"] for c in bm["combined"]] == ["Nord Office / South Office"]
    assert [c["name"] for c in built["states/ye.json"]["combined"]] == ["Nord Office / South Office"]


OHIO_NAMES = ("These pages print Defiance and Paulding for one row of Ohio's SNAP table. In the reports the panel reads, "
              "from January 2025, the table printed it as “Def/Paulding” to April 2025 and as “Def/Paudling” from May 2025 "
              "to August 2026, while the reports' Ohio Works First table printed “Def/Paulding” in all those months. Since "
              "September 2026 both tables print Defiance and Paulding as two rows, which the panel adds back into one.")


def test_a_corrected_row_the_latest_report_no_longer_prints_says_what_was_printed_and_when():
    # Ohio's reports print Defiance and Paulding apart from September 2026 and the parser adds them
    # back into oh:def_paulding (parse/oh.py), so no report the parser reads last prints "Def/Paulding";
    # the August 2026 report, the last with one row, spells it "Def/Paudling" (read from the PDFs).
    text = words.corrected_names(["oh:adams", "oh:def_paulding"])
    assert text == OHIO_NAMES
    assert "latest report" not in text
    # Illinois's and Wisconsin's misspellings are the latest report's (October 2026's page and workbook).
    assert words.corrected_names(["il:065", "il:111"]) == (
        "These pages print Madison County Granite City FCRC where the source's latest report prints “Madions County "
        "Granite City FCRC” and St. Clair County FCRC where it prints “St. Clari County FCRC”.")
    assert words.corrected_names(["wi:55109"]) == "These pages print St. Croix where the source's latest report prints “St.Croix”."
    # A state with both kinds says each in its own sentence.
    assert words.corrected_names(["wi:55109", "oh:def_paulding"]) == (
        "These pages print St. Croix where the source's latest report prints “St.Croix”. " + OHIO_NAMES)


# The phrases a month table fills in with a state's own words, rows or numbers, each with the flag
# whose glossary entry explains it (site/pages.py `_month_table`, `partial_phrase`, `NO_FILE`,
# `copy_phrase`; Indiana's `partial` in state-notes.yaml).
FILLED_IN = [
    (re.compile(r"^(Not every|No) [a-z ]+ has a count this month$"), "partial_month"),
    (re.compile(r"^[\d,]+ of [\d,]+ [a-z ]+ ha(?:ve|s) a count this month$"), "partial_month"),
    (re.compile(r"^(?:[\d,]+ of [\d,]+ county reports for this month (?:is|are)|No county report for this month is) on file$"), "partial_month"),
    (re.compile(r"^The report prints .+'s row as a copy of its \w+ \d{4} row(?:, with .+)?, and the row is left out$"), "partial_month"),
    (re.compile(r"^No file in the archive has .+'s count for this month$"), "not_reported"),
    (re.compile(r"^No count (?:for .+|from .+ for this month)$"), "not_reported"),
]
MEASURE_SUFFIX = re.compile(r" \((?:people|households|adults|children)(?:,? (?:and )?(?:people|households|adults|children))*\)$")


def _printed_phrases(built: dict) -> set[str]:
    """Every phrase a month table of the built site prints or downloads: the states' month
    tables, the rows' tables and compared views, and the applications and closures tables."""
    out: set[str] = set()
    for rel, doc in built.items():
        page = doc.get("page") if isinstance(doc, dict) else None
        if not page:
            continue
        if rel.startswith("states/"):
            for bm in page["by_measure"].values():
                out.update(n for r in bm["months"] for n in [*r["notes"], *r.get("notes_csv", [])])
            for p in (doc.get("flows") or {}).get("panels", []):
                out.update(n for ns in p["row_notes"].values() for n in ns)
        elif rel.startswith("units/"):
            for key in ("month_notes", "month_notes_csv"):
                out.update(n for ns in page[key].values() for n in ns)
            for bm in page["by_measure"].values():
                out.update(n for ns in bm["month_notes"].values() for n in ns)
                out.update(n for ns in ((bm["index"] or {}).get("month_notes") or {}).values() for n in ns)
    return out


def _unglossed(built: dict) -> list[str]:
    """The phrases a month table prints that the glossary has no entry for: each, less how many
    rows or which measures carry it and with a jump or dip said of whose count, must be a term
    of the glossary or a filled-in form of a flag the glossary has."""
    entries = built["notes.json"]["glossary"]
    terms = {t for e in entries for t in [e["term"], *e["also"]]}
    codes = {c for e in entries for c in e["codes"]}
    missing = []
    for phrase in sorted(_printed_phrases(built)):
        p = MEASURE_SUFFIX.sub("", phrase)
        p = pages.ROWS_SUFFIX.match(p)["phrase"] if pages.ROWS_SUFFIX.match(p) else p
        p = re.sub(rf"^(The source's own figure is wrong) \((?:{'|'.join(map(re.escape, pages.PANEL_LABEL.values()))})\)$", r"\1", p)  # the line of a panel it is said of
        p = re.sub(r"^A one-month (jump|dip) in .+'s count that the source", r"A one-month \1 the source", p)
        if p in terms or any(rx.match(p) and flag in codes for rx, flag in FILLED_IN):
            continue
        missing.append(phrase)
    return missing


def test_every_phrase_a_month_table_prints_has_a_glossary_entry(site):
    # The glossary's terms are the tables' own phrases: "FNA has not yet published this month",
    # not "No FNA count for this month" for all three things a table says of a month FNA lacks.
    assert _printed_phrases(site) and _unglossed(site) == []
    terms = {t for e in site["notes.json"]["glossary"] for t in [e["term"], *e["also"]]}
    assert {words.FNA_NOT_YET, words.FNA_BEFORE, words.FNA_NONE, words.FIRST_RELEASE, "Marked as a disaster period",
            "A new series begins this month"} <= terms
    # A term that is not the table's phrase is caught.
    renamed = json.loads(json.dumps(site))
    for e in renamed["notes.json"]["glossary"]:
        if e["term"] == words.FNA_NOT_YET:
            e["term"] = "No FNA count yet"
    assert _unglossed(renamed) == [words.FNA_NOT_YET]


def test_a_dated_entry_in_a_states_notes_says_more_than_its_heading():
    # Wisconsin's August 2026 had read "A one-month jump the source does not explain in August
    # 2026." under "A one-month jump the source does not explain, August 2026": the glossary's
    # words name other states, and the fallback said the heading again.
    assert pages.restates("A one-month jump the source does not explain in August 2026.",
                          "A one-month jump the source does not explain, August 2026")
    assert not pages.restates("Marked as a disaster period in October 2024.", "Disaster period, October 2024")
    # Colorado's offices (ye) have a sentence of their own, which the entry prints.
    events = {e["id"]: e for e in _section(site_all()["notes.json"], "ye")["events"]}
    assert events["ye-unexplained-spike"]["text"].startswith("Both offices' counts for October 2025 stand apart")
    for section in site_all()["notes.json"]["states"]:
        assert not [e for e in section["events"] if pages.restates(e["text"], e["title"])], section["source_id"]
    # Without it, the entry would say no more than its heading, and the build stops.
    notes = {**P_NOTES, "ye": {k: v for k, v in P_NOTES["ye"].items() if k != "event_words"}}
    with pytest.raises(SiteDataError, match=r"\[ye\] the notes' entry .* says no more than its heading"):
        _build(_inputs(notes=notes), ALL)
    # Words that carry no fact do not make a sentence say more: Kansas's plural sentence had
    # added only "are" to its heading.
    assert pages.restates("June 2023, May 2025 and July 2025 are one-month dips the source does not explain.",
                          "One-month dips the source does not explain, June 2023, May 2025 and July 2025")
    # A figure other than a month or a year is refused, since nothing checks it against the panel.
    for said in ("Both offices rose 4.5 percent.", "Both offices counted 1,200 more people in October 2025."):
        notes = {**P_NOTES, "ye": {**P_NOTES["ye"], "event_words": {"unexplained_spike": said}}}
        with pytest.raises(SiteDataError, match=r"event_words.unexplained_spike prints a figure other than a month or year"):
            _build(_inputs(notes=notes), ALL)
    # A sentence for an event the state's notes do not list is refused.
    notes = {**P_NOTES, "ye": {**P_NOTES["ye"], "event_words": {**P_NOTES["ye"]["event_words"], "disaster_period": "No such month."}}}
    with pytest.raises(SiteDataError, match=r"event_words names \['disaster_period'\]"):
        _build(_inputs(notes=notes), ALL)


def test_a_panels_chart_marks_the_months_the_source_qualifies():
    # Louisiana's closures: September to November 2025, published two ways, and September 2026,
    # renewals extended for a storm, are drawn and marked; December 2025, not drawn, is not,
    # though it carries the flag too.
    flags = {"2025-09": ["effective_month_disputed"], "2025-10": ["effective_month_disputed"],
             "2025-11": ["effective_month_disputed", "shutdown_nov2025"], "2025-12": ["source_defect", "effective_month_disputed"],
             "2026-08": [], "2026-09": ["redets_extended_storm"]}
    panel = {"period": "month", "rows": [{"period": m, "period_end": None, "drawn": m != "2025-12", "flags": f} for m, f in flags.items()]}
    assert pages.panel_marks(panel) == [{"from": "2025-09", "to": "2025-11", "label": "Published two ways"},
                                        {"from": "2026-09", "to": "2026-09", "label": "Renewals extended"}]


def test_a_line_not_drawn_for_a_month_is_named_and_the_month_is_not():
    def row(month, drawn, flags, a, b):
        return {"period": month, "period_end": None, "drawn": drawn, "flags": flags, "missing_units": [], "values": {"applications": a, "denials": b}}
    panel = {"period": "month", "series": ["applications", "denials"], "rows": [
        row("2026-06", True, [], 5, 2), row("2026-07", True, ["source_defect"], 6, None), row("2026-08", False, ["source_defect"], None, None)]}
    line = "The line “Denied” is not drawn for July 2026. The source's own figure is wrong."
    assert pages.not_drawn_sentence(panel, {}) == f"August 2026 is not drawn. The source's own figure is wrong. {line}"
    assert [pages.gap_lines(panel, r) for r in panel["rows"]] == [[], ["denials"], []]
    # A note beside it that says so already is not repeated.
    said = pages.explained(["Imperial County's are on the wrong lines, so the state's denials are not drawn for July 2026."])
    assert pages.not_drawn_sentence(panel, {}, said) == "August 2026 is not drawn. The source's own figure is wrong."


FNA_FULL = "USDA's Food and Nutrition Administration (FNA)"


def test_the_comparison_sentence_when_the_state_is_ahead_of_fna_behind_it_and_level(site):
    # Ahead: Alabama has a count for November 2025 and FNA stops at October, a first release.
    # 850 / 840 - 1 = 1.190476 percent. FNA's first mention is its whole name.
    ya = _persons(site, "ya")["comparison"]
    assert ya["sentence"] == (f"In October 2025, the latest month {FNA_FULL} has published, Alabama counted 850 people and FNA 840 "
                              "in a first release, a difference of 1.2 percent.")
    assert (ya["month"], ya["first_release"], ya["difference"]) == ("2025-10", True, 10) and ya["difference_pct"] == pytest.approx(1.190476, abs=1e-6)
    assert ya["text"] == ya["sentence"] + " Alabama's count matches FNA's in every month but October 2025."
    # Behind: Alaska stops at September and FNA has October. 900 / 1000 - 1 = -10. September is
    # no first release, so the sentence does not call it one.
    yb = _persons(site, "yb")["comparison"]
    assert yb["sentence"] == (f"In September 2025, the latest month both have published, Alaska counted 900 people and {FNA_FULL} 1,000, "
                              "a difference of 10.0 percent.")
    assert yb["first_release"] is False and yb["short"] is None and yb["text"] == yb["sentence"]
    # Level: Arizona and FNA both end in October, equal: said once, with no difference.
    yc = _persons(site, "yc")["comparison"]
    assert yc["sentence"] == f"In October 2025, the latest month {FNA_FULL} has published, Arizona counted 540 people and FNA the same."
    # Colorado's October 2025 is a one-month event, so the compared month is September, 10,113
    # against 10,000, though October is equal, and the sentence says why it is September.
    ye = _persons(site, "ye")["comparison"]
    assert (ye["month"], ye["state_value"], ye["fns_value"]) == ("2025-09", 10113, 10000)
    assert ye["difference_pct"] == pytest.approx(1.13)
    assert ye["sentence"] == (f"In September 2025, the month before a one-month jump or dip in Colorado's count, Colorado counted 10,113 people and "
                              f"{FNA_FULL} 10,000, a difference of 1.1 percent.")
    # A measure FNA does not publish by state.
    assert site["states/yd.json"]["page"]["by_measure"]["persons_adults"]["comparison"]["sentence"] == (
        f"{FNA_FULL} publishes no monthly count of adults by state, so this is Arkansas's count alone.")


def _compare(state, fna, measure="persons", first=()):
    rows = {m: v if isinstance(v, Row) else _row(v) for m, v in state.items()}
    series = [{"month": m, "fns_value": v, "fns_flags": ["fns_initial"] if m in first else []} for m, v in fna.items()]
    return pages.comparison("Alabama", measure, rows, series)["sentence"]


def test_the_comparison_sentence_gives_a_difference_that_rounds_to_zero_as_a_count():
    # 100,004 against 100,000 is 0.004 percent, which would print as 0.0: the sentence gives the
    # four people. One household is one household. 0.05 percent and over is a percent.
    lead = f"In March 2025, the latest month {FNA_FULL} has published, Alabama counted"
    assert _compare({"2025-03": 100004}, {"2025-03": 100000}) == f"{lead} 100,004 people and FNA 100,000, a difference of 4 people."
    assert _compare({"2025-03": 99999}, {"2025-03": 100000}, "households", first=("2025-03",)) == (
        f"{lead} 99,999 households and FNA 100,000 in a first release, a difference of 1 household.")
    assert _compare({"2025-03": 100050}, {"2025-03": 100000}) == f"{lead} 100,050 people and FNA 100,000, a difference of 0.1 percent."
    # 100,030 is 0.03 percent, under the 0.05 that prints as 0.1, so it is 30 people and never "0.0 percent".
    assert _compare({"2025-03": 100030}, {"2025-03": 100000}) == f"{lead} 100,030 people and FNA 100,000, a difference of 30 people."
    # Equal in a first release: said once.
    assert _compare({"2025-03": 500}, {"2025-03": 500}, first=("2025-03",)) == f"{lead} 500 people and FNA the same, in a first release."


def test_a_month_fna_calls_preliminary_is_a_first_release():
    # FNA heads its newest months "Preliminary" and the ones before them "Initial". Either mark
    # alone makes the month a first release.
    for flag in ("fns_preliminary", "fns_initial"):
        series = [{"month": "2025-03", "fns_value": 1000, "fns_flags": [flag]}]
        sentence = pages.comparison("Alabama", "persons", {"2025-03": _row(990)}, series)["sentence"]
        assert sentence.endswith("Alabama counted 990 people and FNA 1,000 in a first release, a difference of 1.0 percent."), flag


def test_the_comparison_sentence_says_which_event_keeps_later_months_out():
    # One later month both have, a month of late benefits: "the month before" it where it is the
    # next month, and named with its month where FNA has no count for the month between. More
    # than one later month, or one that is no such event, gets the general words.
    late = _row(50, "issuance_delayed")
    fna = {"2025-03": 1000, "2025-04": 1000, "2025-05": 1000}
    assert _compare({"2025-03": 990, "2025-04": late}, {"2025-03": 1000, "2025-04": 1000}) == (
        "In March 2025, the month before a month in which Alabama issued benefits late, Alabama counted "
        f"990 people and {FNA_FULL} 1,000, a difference of 1.0 percent.")
    assert _compare({"2025-03": 990, "2025-05": late}, {"2025-03": 1000, "2025-05": 1000}).startswith(
        "In March 2025, the latest month before a month in which Alabama issued benefits late in May 2025, Alabama counted 990 people")
    general = "In March 2025, the latest month in which the two can be compared, Alabama counted"
    assert _compare({"2025-03": 990, "2025-04": late, "2025-05": late}, fna).startswith(general)
    assert _compare({"2025-03": 990, "2025-04": _row(70, usable=False)}, fna).startswith(general)


def test_a_first_release_is_said_only_of_a_month_that_is_one(site):
    # Alaska's FNA October is a first release too, and Alaska is compared in September, which is not.
    said = {st: "first release" in _persons(site, st)["comparison"]["sentence"] for st in ALL}
    assert said == {"ya": True, "yb": False, "yc": False, "yd": False, "ye": False, "nc": False}
    ya, yd = _persons(site, "ya"), _persons(site, "yd")
    assert _table_month(ya, "2025-10")["notes"] == ["FNA's count is a first release"]
    assert _table_month(ya, "2025-09")["notes"] == [] and _table_month(yd, "2025-10")["notes"] == []
    assert ya["chart"]["note"] == "Hollow points are FNA's first release and will be revised."
    # Arkansas's chart says only why its disaster month looks as it does: nothing of first releases.
    assert yd["chart"]["note"] == "October 2024 is marked as a disaster period."


def test_agreement_with_fna_is_computed_for_each_state(site):
    # Arizona equals FNA in all 14 published months; Alabama in 13, with October 2025 1.19 percent off.
    yc, ya = _persons(site, "yc"), _persons(site, "ya")
    assert yc["agreement"] == {"kind": "same", "pct": 0.0, "months": 14, "first": "2024-09", "last": "2025-10"}
    # The chart draws FNA's line under the state's, so its note says nothing of two lines that overlap.
    assert yc["chart"]["note"] is None
    assert (ya["agreement"]["kind"], ya["agreement"]["pct"], ya["agreement"]["months"]) == ("within", 1.2, 14)
    # Colorado's widest month is 1.13 percent, so the counts are within 1.2 percent: rounded up,
    # never to the nearest tenth, which would claim 1.1.
    assert _persons(site, "ye")["agreement"] == {"kind": "within", "pct": 1.2, "months": 14, "first": "2024-09", "last": "2025-10"}


def test_the_home_tables_difference_from_fna_is_the_state_pages_comparison(site):
    # Each state's cell is the number its page's comparison sentence gives, for the same month,
    # signed, the state against FNA: Alabama 850 against 840 in October 2025 (+1.2%), Alaska 900
    # against 1,000 in September 2025, Arizona and North Carolina the same, Arkansas 810 against
    # 1,000, and Colorado 10,113 against 10,000 in September, the month before its jump or dip.
    home = site["national.json"]["home"]
    by = {r["name"]: r["fna_difference"] for r in home["states"]}
    assert [(n, by[n]["text"], by[n]["month"]) for n in ("Alabama", "Alaska", "Arizona", "Arkansas", "Colorado", "North Carolina")] == [
        ("Alabama", "+1.2%", "2025-10"), ("Alaska", "−10.0%", "2025-09"), ("Arizona", "the same", "2025-10"),
        ("Arkansas", "−19.0%", "2025-10"), ("Colorado", "+1.1%", "2025-09"), ("North Carolina", "the same", "2025-10")]
    for r in home["states"]:
        d = r["fna_difference"]
        if r["source_id"] is None:
            # A state with no page: its row is FNA's own count, and the cell says so.
            assert (d["pct"], d["month"], d["text"], d["phrase"]) == (None, None, "FNA's count", None)
            continue
        page = site[f"states/{r['source_id']}.json"]["page"]
        cmp = page["by_measure"][page["opens_on"]]["comparison"]
        assert (d["month"], d["pct"], d["difference"]) == (cmp["month"], cmp["difference_pct"], cmp["difference"]), r["name"]
        _the_sentence_says_the_cell(d, cmp)
    # The heading names the month most cells are for; a cell for another month names its own.
    assert (home["difference_heading"], home["difference_month"]) == ("Difference from FNA, October 2025", "2025-10")
    assert [(n, by[n]["month_label"]) for n in ("Alabama", "Alaska", "Colorado")] == [
        ("Alabama", None), ("Alaska", "September 2025"), ("Colorado", "September 2025")]
    # A phone has no column for it, so the words under the state's name say it whole.
    assert [by[n]["phrase"] for n in ("Alaska", "Arizona")] == ["10.0% below FNA's in September 2025", "The same as FNA's in October 2025"]
    # The note says what the cells do not: the count where the percent rounds to 0.0, and which
    # cells compare with a first release (Alabama's October 2025 alone here).
    assert home["difference_note"] == (
        "Difference from FNA is the state's count against FNA's in the latest month both have published that is not a "
        "one-month event. A difference that rounds to 0.0 percent is given in people, or as “the same” where the two counts "
        "are equal. The difference for Alabama is against a first release of FNA's count, which FNA will revise.")


def _the_sentence_says_the_cell(d: dict, cmp: dict) -> None:
    """The comparison sentence prints the size the home cell prints, and the cell's sign is the
    state's count against FNA's."""
    if d["text"] == "the same":
        assert cmp["difference"] == 0 and "the same" in cmp["sentence"]
        return
    sign, size = d["text"][0], d["text"][1:]
    assert sign == ("+" if cmp["difference"] > 0 else "−")
    said = size.replace("%", " percent") if size.endswith("%") else size
    assert f"a difference of {said}." in cmp["sentence"], (d, cmp["sentence"])


def test_a_difference_that_rounds_to_zero_is_a_count_on_the_home_table_as_in_the_sentence():
    assert pages.difference_size(100_004, 100_000, "persons", signed=True) == "+4 people"
    assert pages.difference_size(99_999, 100_000, "households", signed=True) == "−1 household"
    assert pages.difference_size(99_999, 100_000, "households") == "1 household"
    assert pages.difference_size(1098, 1000, "persons", signed=True) == "+9.8%"
    assert pages.difference_size(902, 1000, "persons") == "9.8 percent"
    # With no month both have a count for, the cell gives the reason the page already gives.
    months = [{"month": "2025-10", "state_value": 900, "fns_value": None, "flags": [], "fns_flags": [], "segment": "series",
               "usable": True, "ratio": None}]
    d = pages.fna_difference("Alaska", "persons", months)
    assert (d["pct"], d["month"], d["text"]) == (None, None, "No month has both the state's count and FNA's")


def _diff_months(state, fna, flags=()):
    return [{"month": "2026-08", "state_value": state, "fns_value": fna, "flags": [], "fns_flags": list(flags), "segment": "series",
             "usable": True, "ratio": None}]


def test_the_home_table_says_the_same_only_where_the_counts_are_equal():
    # One person in a million rounds to 0.0 percent, and is printed as a count, not as "the same".
    d = pages.fna_difference("Maryland", "persons", _diff_months(1_000_001, 1_000_000, ["fns_initial"]))
    assert (d["text"], d["phrase"], d["first_release"]) == ("+1 person", "1 person above FNA's in August 2026", True)
    d = pages.fna_difference("Maryland", "persons", _diff_months(1_000_000, 1_000_000))
    assert (d["text"], d["phrase"], d["first_release"]) == ("the same", "The same as FNA's in August 2026", False)


def test_the_home_tables_heading_names_the_month_most_cells_are_for_not_the_latest():
    # Two states compare in July and one in August: the heading is July's, and August's cell names its month.
    diffs = [{"month": "2026-07"}, {"month": "2026-08"}, {"month": "2026-07"}, {"month": None}]
    assert pages.label_difference_months(diffs) == "2026-07"
    assert [d["month_label"] for d in diffs] == [None, "August 2026", None, None]
    # A tie goes to the later month.
    assert pages.label_difference_months([{"month": "2026-07"}, {"month": "2026-08"}]) == "2026-08"


def test_the_home_tables_note_names_the_first_releases_only_where_they_are():
    def row(name, first, month="2026-08"):
        return {"name": name, "fna_difference": {"month": month, "first_release": first}}
    tail = "against a first release of FNA's count, which FNA will revise."
    every = pages.difference_note([row("Iowa", True), row("Ohio", True), row("Georgia", False, None)])
    assert every.endswith(f" Every difference is {tail}")
    most = pages.difference_note([row("Iowa", True), row("Ohio", True), row("Utah", True), row("Minnesota", False), row("Missouri", False)])
    assert most.endswith(f" Every difference but Minnesota's and Missouri's is {tail}")
    few = pages.difference_note([row("Iowa", True), row("Ohio", False), row("Utah", False)])
    assert few.endswith(f" The difference for Iowa is {tail}")
    assert "first release" not in pages.difference_note([row("Iowa", False)])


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


def _changes_from(obj, month):
    """Every change either builder's page block states from `month`: the dicts that name it as their from_month."""
    if isinstance(obj, dict):
        if obj.get("from_month") == month:
            yield obj
        for v in obj.values():
            yield from _changes_from(v, month)
    elif isinstance(obj, list):
        for v in obj:
            yield from _changes_from(v, month)


def test_no_file_prints_a_change_from_a_baseline_month_that_is_a_one_month_event():
    # Alabama's July 2025 is a one-month jump on every row. The page prints a dash for a change
    # from it, and so does every file: the headline, each month of the state's series, each row
    # and each month of each row's path carry no number measured from July 2025, and say why.
    jump = {uid: (county, {**months, "2025-07": (months["2025-07"], ("unexplained_spike",))}) for uid, (county, months) in YA.items()}
    site = _build(_inputs(ya=jump), ["ya"])
    why = "July 2025 has a one-month jump or dip the source does not explain"
    doc = site["states/ya.json"]
    # The data builder (site/data.py).
    h = doc["headline"]
    assert (h["baseline_month"], h["latest_month"]) == ("2025-07", "2025-10")
    assert (h["state_change_pct"], h["state_change_reason"], h["fns_change_pct"]) == (None, why, None)
    persons = doc["series"]["persons"]["months"]
    assert len(persons) == 16 and all(r["state_change_pct"] is None for r in persons)
    assert {r["state_change_reason"] for r in persons if r["state_value"] is not None and r["month"] not in ("2025-11", "2025-12")} == {why}
    assert all((u["change_pct"], u["change_reason"], u["deviation_pts"]) == (None, why, None) for u in doc["units"]) and len(doc["units"]) == 3
    for key in ("001", "003", "900"):
        path = site[f"units/ya/{key}.json"]["paths"]["persons"]
        assert all(r["change_pct"] is None and r["state_change_pct"] is None for r in path), key
        assert {r["change_reason"] for r in path if r["month"] <= "2025-10"} == {why}, key
    # Households carry no such flag in July 2025, so theirs are numbers: 250 / 300 - 1 in October for county One.
    assert doc["series"]["households"]["months"][13]["state_change_pct"] == pytest.approx(-15.0)
    assert site["units/ya/001.json"]["paths"]["households"][13]["change_pct"] == pytest.approx(-16.666667, abs=1e-6)
    # The page builder (site/pages.py): every change it states from July 2025, on the state's
    # page, the three rows' pages and the home table.
    stated = [c for rel in site if rel.startswith(("states/", "units/")) for c in _changes_from(site[rel]["page"]["by_measure"]["persons"], "2025-07")]
    # Once on the state's page and twice on each of three rows' pages (the row's and the state's beside it).
    assert len(stated) == 7 and all((c["pct"], c["text"], c["reason"]) == (None, "—", why) for c in stated)
    assert all(r["change_july_pct"] is None for r in doc["page"]["by_measure"]["persons"]["rows"])
    assert "than in July 2025" not in site["units/ya/001.json"]["page"]["by_measure"]["persons"]["sentence"]
    home = {r["name"]: r for r in site["national.json"]["home"]["states"]}["Alabama"]
    assert home["change_july_pct"] is None and home["change_12_pct"] == pytest.approx(-34.615385, abs=1e-6)
    # A row's index against its state takes no one-month event as its 100: with September 2024
    # such a month for the row, the index starts in October.
    own = {"2024-09": _row(10, "unexplained_spike"), "2024-10": _row(20), "2024-11": _row(30)}
    state = {m: _row(100) for m in own}
    ix = pages.compared_index(own, state, sorted(own))
    assert (ix["base_month"], ix["unit"]) == ("2024-10", [100.0, pytest.approx(150.0)])


def test_no_file_prints_a_change_that_starts_on_a_flagged_month(site):
    # Arkansas's October 2024 is a disaster month and its headline month is October 2025, so the
    # twelve-month change starts on it: a dash on the pages, and in the files no number for
    # October 2024 itself, whose change from July 2025 has the flagged month at one end.
    why = "October 2024 is marked as a disaster period"
    doc = site["states/yd.json"]
    for measure in ("persons", "persons_adults", "persons_children"):
        by_month = {r["month"]: r for r in doc["series"][measure]["months"]}
        assert (by_month["2024-10"]["state_change_pct"], by_month["2024-10"]["state_change_reason"]) == (None, why), measure
        assert all(r["state_change_pct"] is not None and r["state_change_reason"] is None for m, r in by_month.items() if m not in ("2024-10", "2025-11", "2025-12")), measure
        for key in ("001", "pair"):
            path = {r["month"]: r for r in site[f"units/yd/{key}.json"]["paths"][measure]}
            assert (path["2024-10"]["change_pct"], path["2024-10"]["change_reason"], path["2024-10"]["state_change_pct"]) == (None, why, None), (measure, key)
            assert path["2024-09"]["change_pct"] == 0.0 and path["2024-09"]["change_reason"] is None
    # 810 / 900 - 1 = -10 from July 2025 to October 2025, both clean: still a number in the headline and each row.
    assert (doc["headline"]["state_change_pct"], doc["headline"]["state_change_reason"]) == (pytest.approx(-10.0), None)
    assert [(u["change_pct"], u["change_reason"]) for u in doc["units"]] == [(pytest.approx(-10.0), None)] * 2
    stated = [c for rel in site if rel.startswith(("states/yd", "units/yd/")) for measure in site[rel]["page"]["by_measure"].values()
              for c in _changes_from(measure, "2024-10")]
    # Three measures, each stated once on the state's page and twice on each of two rows' pages (the row's and the state's).
    assert len(stated) == 15 and all((c["pct"], c["reason"]) == (None, why) for c in stated)
    assert all(r["change_12_pct"] is None for r in doc["page"]["by_measure"]["persons"]["rows"])
    assert {r["name"]: r for r in site["national.json"]["home"]["states"]}["Arkansas"]["change_12_pct"] is None
    # The shutdown month is such a month for every state: no file measures a change to November 2025.
    ya = {r["month"]: r for r in site["states/ya.json"]["series"]["persons"]["months"]}
    assert (ya["2025-11"]["state_value"], ya["2025-11"]["state_change_pct"], ya["2025-11"]["state_change_reason"]) == (
        820, None, "November 2025 is the government shutdown month, when November's benefits were delayed in many states")
    # A month after a break is measured from its own series' first month: 540 / 600 - 1 = -10.
    yc = {r["month"]: r for r in site["states/yc.json"]["series"]["persons"]["months"]}
    assert (yc["2025-10"]["state_change_pct"], yc["2025-10"]["state_change_reason"]) == (pytest.approx(-10.0), None)


def test_fnas_own_changes_obey_the_rule_in_every_file():
    # FNA's rows carry the shutdown flag in the real panel. Here every FNA row for October 2025
    # carries it: the country's change to that month is not printed, nor any jurisdiction's, nor
    # FNA's and the country's beside a state's own, and September's are (59,180 / 59,200 - 1 for
    # the country, 880 / 1000 - 1 for Alabama).
    inp = _inputs()
    flagged = inp.panel.with_columns(flags=pl.when((pl.col("source_id") == FNS) & (pl.col("month") == "2025-10"))
                                     .then(pl.col("flags").list.concat(pl.lit(["shutdown_nov2025"]))).otherwise(pl.col("flags")))
    site = _build(replace(inp, panel=flagged), ["ya"])
    why = "October 2025 is the government shutdown month, when November's benefits were delayed in many states"
    path = {r["month"]: r for r in site["national.json"]["path"]}
    assert (path["2025-10"]["persons"], path["2025-10"]["change_pct"], path["2025-10"]["change_reason"]) == (59070, None, why)
    assert (path["2025-09"]["change_pct"], path["2025-09"]["change_reason"]) == (pytest.approx(-0.033784, abs=1e-6), None)
    for j in site["national.json"]["jurisdictions"]:
        months = {r["month"]: r for r in j["months"]}
        assert (months["2025-10"]["change_pct"], months["2025-10"]["change_reason"]) == (None, why), j["name"]
        assert months["2025-09"]["change_pct"] is not None and months["2025-11"]["change_reason"] == "there is no count for November 2025"
    ya = {r["month"]: r for r in site["states/ya.json"]["series"]["persons"]["months"]}
    assert (ya["2025-10"]["fns_value"], ya["2025-10"]["fns_change_pct"], ya["2025-10"]["national_change_pct"]) == (840, None, None)
    assert ya["2025-09"]["fns_change_pct"] == pytest.approx(-12.0)
    unit = {r["month"]: r for r in site["units/ya/001.json"]["paths"]["persons"]}
    assert unit["2025-10"]["national_change_pct"] is None and unit["2025-09"]["national_change_pct"] is not None


def test_the_month_table_says_flags_in_words_and_lists_each_months_files(site):
    ya = _persons(site, "ya")
    files = site["states/ya.json"]["page"]["files"]
    # A file is dated by the day this project fetched it; a Wayback Machine capture says the day
    # it was captured as well (from the fetch log's fetched_at and fetch_date).
    assert files == [
        {"path": CAPTURE, "name": "20230727132616_c.pdf", "fetched_on": "2026-10-03", "captured_on": "2023-07-27",
         "fetched_text": "Captured by the Wayback Machine on July 27, 2023, fetched on October 3, 2026"},
        {"path": "data/raw/ya/2026-10-01/a.pdf", "name": "a.pdf", "fetched_on": "2026-10-01", "captured_on": None,
         "fetched_text": "Fetched on October 1, 2026"},
        {"path": "data/raw/ya/2026-10-02/b.pdf", "name": "b.pdf", "fetched_on": "2026-10-02", "captured_on": None,
         "fetched_text": "Fetched on October 2, 2026"},
    ]
    # October's two counties were read from two files, September's from one, August's from none
    # on file, July's from the capture. FNA's count for each month it has is from its one zip.
    october = _table_month(ya, "2025-10")
    assert october["files"] == [1, 2] and _table_month(ya, "2025-09")["files"] == [1] and _table_month(ya, "2025-08")["files"] == []
    assert _table_month(ya, "2025-07")["files"] == [0]
    assert (october["state_value"], october["fns_value"]) == (850, 840) and october["difference_pct"] == pytest.approx(1.190476, abs=1e-6)
    assert october["fns_files"] == [0] and site["states/ya.json"]["page"]["fna_files"] == [
        {"path": ZIP, "name": "snap.zip", "fetched_on": "2026-10-09", "captured_on": None, "fetched_text": "Fetched on October 9, 2026"}]
    assert (october["rows_counted"], october["rows"]) == (3, 3)
    # Newest first. December has no count on either side, so no row. November is the shutdown
    # month, which FNA has not published.
    assert [r["month"] for r in ya["months"]][:2] == ["2025-11", "2025-10"] and "2025-12" not in {r["month"] for r in ya["months"]}
    november = _table_month(ya, "2025-11")
    assert november["state_value"] == 820 and november["fns_value"] is None and november["difference_pct"] is None
    assert november["notes"] == ["FNA has not yet published this month", "Government shutdown month"] and november["fns_files"] == []
    # How the month's sum was read is said however few rows carry it: August's cell says county
    # One's count was read from a later report, as the table's download does (Indiana's December
    # 2025 cell had said no county report was on file beside the file it was read from).
    august = _table_month(ya, "2025-08")
    assert august["notes"] == ["Read from a later report's prior-month column (1 of 3 rows)"] and "notes_csv" not in august
    # Alaska's months after September: FNA has October and the archive has no count of Alaska's.
    assert _table_month(_persons(site, "yb"), "2025-10")["notes"] == [
        "No file in the archive has Alaska's count for this month", "FNA's count is a first release"]
    # A flag on some rows only says how many: Arkansas's disaster month is on both of its rows,
    # so it carries no count.
    assert _table_month(_persons(site, "yd"), "2024-10")["notes"] == ["Marked as a disaster period"]


def test_the_table_of_rows_carries_each_rows_count_changes_and_what_it_is(site):
    page = site["states/ya.json"]["page"]
    ya = _persons(site, "ya")
    rows = {r["source_unit_id"]: r for r in ya["rows"]}
    # ya:001: 500 in October 2025; 500 / 800 - 1 = -37.5; 500 / 600 - 1 = -16.666667; 500 of 10,000
    # residents.
    # Its map shade: Alabama's map runs from −38 percent, so a fall of 37.5 is 37.5 / 38 deep.
    assert rows["ya:001"] == {"source_unit_id": "ya:001", "value": 500, "change_12_pct": pytest.approx(-37.5),
                              "change_july_pct": pytest.approx(-16.666667, abs=1e-6), "share_pct": pytest.approx(5.0),
                              "shade": {"side": "fall", "depth": 0.9868}}
    assert rows["ya:900"]["shade"] is None  # no place, not on the map
    # The Specialty row is flat at 100 and is no place: no share, and words for its name cell.
    assert (rows["ya:900"]["change_12_pct"], rows["ya:900"]["share_pct"]) == (0.0, None)
    named = {r["source_unit_id"]: r for r in page["rows"]}
    assert named["ya:900"] == {"source_unit_id": "ya:900", "name": "Specialty", "list_name": "Specialty", "is_place": False, "label": "not a county; cases with no county",
                               "shares": []}
    assert named["ya:001"]["label"] is None
    assert ya["rows_caption"] == "Counts are for October 2025. Changes are from October 2024 and from July 2025."
    assert ya["change_columns"] == [{"key": "change_12_pct", "label": "From October 2024"}, {"key": "change_july_pct", "label": "From July 2025"}]
    assert (page["places"], page["places_text"], page["row_words"]) == (2, "2 counties", {"one": "county", "many": "counties"})
    # The heading counts the table's three rows, as its "Show all" does, and says what they are.
    assert (ya["rows_heading"], ya["rows_noun"], len(ya["rows"])) == ("Counties and one other row (3)", "rows", 3)
    yb = _persons(site, "yb")
    assert (yb["rows_heading"], yb["rows_noun"], len(yb["rows"])) == ("Counties (1)", "counties", 1)
    assert "sparkline" not in json.dumps(page)
    # A row that covers two counties says which; Arkansas has one county and one such row.
    yd = site["states/yd.json"]["page"]
    assert {r["source_unit_id"]: r["label"] for r in yd["rows"]} == {"yd:001": None, "yd:pair": "covers Zeta County and Eta County"}
    assert (_persons(site, "yd")["rows_heading"], yd["places_text"]) == ("Counties and combined rows (2)", "1 county and 1 combined row")


def test_a_change_no_row_can_print_for_one_reason_is_no_column():
    # Alaska's series starts in February 2025, so no row has a change from September 2024: the
    # column is left out and the note says why. Arkansas's October 2024 is a disaster month on
    # both rows. Alabama prints both changes in every row and keeps both columns.
    yb, yd, ya = _persons(site_all(), "yb"), _persons(site_all(), "yd"), _persons(site_all(), "ya")
    assert yb["change_columns"] == [{"key": "change_july_pct", "label": "From July 2025"}]
    assert yb["rows_caption"] == ("Counts are for September 2025. Changes are from July 2025. "
                                  "No change from September 2024 is printed because there is no count for September 2024.")
    assert yd["change_columns"] == [{"key": "change_july_pct", "label": "From July 2025"}]
    assert yd["rows_caption"] == ("Counts are for October 2025. Changes are from July 2025. "
                                  "No change from October 2024 is printed because October 2024 is marked as a disaster period.")
    assert [c["key"] for c in ya["change_columns"]] == ["change_12_pct", "change_july_pct"]
    # North Carolina's county has both changes and its Unassigned row neither: a dash in a column
    # some rows fill stays a dash, and the note says what it means.
    nc = _persons(site_all(), "nc")
    assert [c["key"] for c in nc["change_columns"]] == ["change_12_pct", "change_july_pct"]
    assert nc["rows_caption"] == ("Counts are for October 2025. Changes are from October 2024 and from July 2025. "
                                  "A dash means the row has no complete count in one of the two months.")
    assert [r["change_12_pct"] for r in nc["rows"]] == [0.0, None]
    # The state's own headline keeps both changes, each with its months, a dash and its reason.
    assert [c["text"] for c in yb["headline"]["changes"]] == ["—", "−10.0%"]


def _yd_nc_with_no_october_2024_change():
    """Arkansas's pair row with no count in October 2024 beside county One's disaster month, and
    North Carolina's county with a disaster month in October 2024 beside its Unassigned row, which
    has no count in October 2025."""
    inp = _inputs()
    pair = (pl.col("source_unit_id") == "yd:pair") & (pl.col("month") == "2024-10") & (pl.col("measure") == "persons")
    xi = (pl.col("source_unit_id") == "nc:001") & (pl.col("month") == "2024-10")
    panel = inp.panel.with_columns(
        value=pl.when(pair).then(None).otherwise(pl.col("value")),
        flags=pl.when(pair).then(pl.lit(["not_reported"])).when(xi).then(pl.lit(["disaster_period"])).otherwise(pl.col("flags")))
    fns, states = panel.filter(pl.col("source_id") == FNS), panel.filter(pl.col("source_id") != FNS)
    recon = {st: reconcile(states.filter(pl.col("source_id") == st), fns, f).table for st, f in FIPS.items()}
    return _build(replace(inp, panel=panel, reconciliation=recon), ["yd", "nc"])


def test_a_change_no_row_can_print_is_no_column_whatever_the_rows_reasons():
    # Arkansas: no row has a change from October 2024, one because the pair row has no count then
    # and one because county One's is a disaster month. The column is left out and the note gives
    # both reasons in one sentence, a missing count before an event, as each row's and not the table's.
    site = _yd_nc_with_no_october_2024_change()
    yd, nc = _persons(site, "yd"), _persons(site, "nc")
    assert [r["change_12_pct"] for r in yd["rows"]] == [None, None]
    assert yd["change_columns"] == [{"key": "change_july_pct", "label": "From July 2025"}]
    assert yd["rows_caption"] == ("Counts are for October 2025. Changes are from July 2025. No change from October 2024 is printed "
                                  "because in each row there is no count for October 2024 or October 2024 is marked as a disaster period.")
    # North Carolina: the county's October 2024 is a disaster month and the Unassigned row has no
    # count in October 2025, so it has no change to print for any reason and the note gives the
    # county's alone. The Unassigned row's dash from July 2025 keeps that column's sentence.
    assert [r["change_12_pct"] for r in nc["rows"]] == [None, None] and nc["rows"][1]["value"] is None
    assert nc["change_columns"] == [{"key": "change_july_pct", "label": "From July 2025"}]
    assert nc["rows_caption"] == ("Counts are for October 2025. Changes are from July 2025. No change from October 2024 is printed "
                                  "because October 2024 is marked as a disaster period. "
                                  "A dash means the row has no complete count in one of the two months.")


def test_the_reasons_for_a_column_left_out_are_said_once_each_a_break_first():
    gap, part, event = "there is no count for May 2024", "the count for May 2024 is incomplete", "May 2024 is marked as a disaster period"
    brk = "the two months are on either side of the May 2026 break"
    # A row that prints the change keeps the column, and so does a table with no row.
    assert pages.column_reasons([("missing", gap, True), (None, None, True)]) is None
    assert pages.column_reasons([]) is None
    # A break is said first, then a month with no complete count, then an event, whatever the rows' order.
    assert pages.column_reasons([("event", event, True), ("missing", gap, True), ("break", brk, True)]) == [brk, gap, event]
    # A partial month and an incomplete count print the same words, said once.
    assert pages.column_reasons([("partial", part, True), ("incomplete", part, True)]) == [part]
    # A row with no count in the headline month gives no reason, unless no row has one.
    assert pages.column_reasons([("event", event, True), ("missing", gap, False)]) == [event]
    assert pages.column_reasons([("event", event, False), ("missing", gap, False)]) == [gap, event]
    assert pages.unprinted_sentence("2024-05", [gap]) == "No change from May 2024 is printed because there is no count for May 2024."
    assert pages.unprinted_sentence("2024-05", [brk, gap, event]) == (
        "No change from May 2024 is printed because in each row the two months are on either side of the May 2026 break, "
        "there is no count for May 2024 or May 2024 is marked as a disaster period.")


def test_the_line_under_a_states_name_is_short_and_a_rows_page_names_its_source():
    # Alabama's source sentence serves as the line under its name, and a row's page says the
    # part after ", from". A subtitle replaces a source sentence that says more, which the notes keep.
    page = site_all()["states/ya.json"]["page"]
    assert page["subtitle"] == page["source_sentence"] == "Two counties and a Specialty row, from the department's report."
    assert page["row_source"] == "From the department's report."
    assert site_all()["units/ya/001.json"]["page"]["source_sentence"] == "From the department's report."
    long = ("Two counties and a Specialty row, from the department's report. A third code, which the report does not explain, holds "
            "a few applications and no count, so it is in the download and not on this page.")
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "source": long}}
    with pytest.raises(SiteDataError, match=r"\[ya\] the line under the state's name runs to 37 words, past 30"):
        _build(_inputs(notes=notes), ["ya"])
    notes["ya"]["subtitle"] = "Two counties and a Specialty row, from the department's report."
    built = _build(_inputs(notes=notes), ALL)
    assert built["states/ya.json"]["page"]["subtitle"] == "Two counties and a Specialty row, from the department's report."
    assert _section(built["notes.json"], "ya")["counted"].startswith(long)
    # The sentence is read off the line's first sentence: after ", summed from" too, and by hand where it has neither.
    assert pages.row_source("14 counties, summed from the ZIP-code rows of the department's report.") == (
        "Summed from the ZIP-code rows of the department's report.")
    assert pages.row_source("132 localities, from the department's workbooks; one county's count includes a city.") == "From the department's workbooks."
    assert pages.row_source("114 counties and the City of St. Louis, plus one more row, from the division's report.") == "From the division's report."
    assert pages.row_source("67 counties, from the department's workbook. A 68th code holds a few applications.") is None
    assert pages.row_source("One borough.") is None and site_all()["states/yb.json"]["page"]["row_source"] is None
    notes = {**P_NOTES, "yb": {**P_NOTES["yb"], "row_source": "From the borough's report."}}
    assert _build(_inputs(notes=notes), ["yb"])["units/yb/013.json"]["page"]["source_sentence"] == "From the borough's report."
    # A row that is no place takes the sentence given for such rows where there is one
    # (Connecticut's Unknown row is the dataset's own, not a sum of towns); the counties keep theirs.
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "row_source": "Summed from the department's town counts.",
                               "row_source_not_places": "From the department's report, which prints this row as its own."}}
    built = _build(_inputs(notes=notes), ["ya"])
    assert built["units/ya/900.json"]["page"]["source_sentence"] == "From the department's report, which prints this row as its own."
    assert built["units/ya/001.json"]["page"]["source_sentence"] == "Summed from the department's town counts."


LEFT_OUT = {"rows": ["ya:900"], "text": "This count leaves out the {count} {noun} in the Specialty row in {month}."}


def _left_out(**changed):
    return _inputs(notes={**P_NOTES, "ya": {**P_NOTES["ya"], "left_out": {**LEFT_OUT, **changed}}})


def test_a_county_page_says_whom_its_count_leaves_out():
    # The Specialty row holds 100 people and 50 households in October 2025, the headline month.
    built = _build(_left_out(), ["ya"])
    one = built["units/ya/001.json"]["page"]["by_measure"]
    assert one["persons"]["sentence"] == (
        "500 people in Alpha County received SNAP in October 2025, 5.0 percent of residents. This count leaves out the 100 people in "
        "the Specialty row in October 2025. The count is 37.5 percent lower than in October 2024 and 16.7 percent lower than in July "
        "2025. Across Alabama the changes over the same months were −34.6 and −15.0 percent.")
    assert "leaves out the 50 households in the Specialty row" in one["households"]["sentence"]
    # The row itself leaves no one out, and an excepted county says nothing.
    assert "leaves out" not in built["units/ya/900.json"]["page"]["by_measure"]["persons"]["sentence"]
    built = _build(_left_out(**{"except": ["ya:003"]}), ["ya"])
    assert "leaves out" in built["units/ya/001.json"]["page"]["by_measure"]["persons"]["sentence"]
    assert "leaves out" not in built["units/ya/003.json"]["page"]["by_measure"]["persons"]["sentence"]


def test_a_county_whose_people_another_row_holds_is_counted_as_a_row_and_given_no_share():
    own = {"ya:003": {"rows": ["ya:900"], "text": "This count leaves out {count} {noun} of the county."}}
    built = _build(_left_out(counties=own), ["ya"])
    three = built["units/ya/003.json"]["page"]
    assert three["by_measure"]["persons"]["sentence"].startswith(
        "250 people were in Alabama's Beta County row in October 2025. This count leaves out 100 people of the county. ")
    assert three["by_measure"]["persons"]["headline"]["share"] is None
    assert three["by_measure"]["persons"]["chart"]["title"] == "People receiving SNAP in Alabama's Beta County row, by month"
    table = built["states/ya.json"]["page"]["by_measure"]
    share = {r["source_unit_id"]: r["share_pct"] for r in table["persons"]["rows"]}
    assert share == {"ya:001": 5.0, "ya:003": None, "ya:900": None}
    rate = {u["source_unit_id"]: u["rate_base"] for u in built["states/ya.json"]["units"]}
    assert rate == {"ya:001": pytest.approx(0.06), "ya:003": None, "ya:900": None}  # 600 of 10,000 in July 2025
    assert built["units/ya/003.json"]["rate_base"] is None
    said = "No share of residents is printed for Beta County, because another row holds people who live there."
    assert said in table["persons"]["rows_caption"] and said not in table["households"]["rows_caption"]


@pytest.mark.parametrize("changed, match", [
    ({"rows": ["ya:gone"]}, "ya:gone"),
    ({"rows": ["ya:001"]}, "ya:001"),  # a place holds its own people
    ({"except": ["ya:900"]}, "ya:900"),
    ({"counties": {"ya:004": {"rows": ["ya:900"], "text": "x"}}}, "ya:004"),
    ({"text": "word " * 26}, "over 25 words"),
])
def test_a_left_out_entry_that_does_not_fit_the_state_stops_the_build(changed, match):
    with pytest.raises(SiteDataError, match=match):
        _build(_left_out(**changed), ["ya"])


def test_the_left_out_count_is_the_sum_of_its_rows_in_the_countys_month():
    docs = {uid: {"paths": {"persons": [{"month": "2026-02", "value": 1}, {"month": "2026-03", "value": v}]}}
            for uid, v in {"mn:88": 78, "mn:92": 2192, "mn:93": 3053}.items()}
    entry = {"rows": list(docs), "text": "{count} {noun} in {month}."}
    assert pages.left_out_sentence("mn:3", entry, "persons", "people", "2026-03", docs) == "5,323 people in March 2026."


def test_a_left_out_row_with_no_count_in_the_month_stops_the_build():
    ya = {**YA, "ya:900": (None, {**YA["ya:900"][1], "2025-10": (None, ("suppressed",))})}
    notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "short": None, "left_out": LEFT_OUT}}
    with pytest.raises(SiteDataError, match=r"\['ya:900'\] have no count for 2025-10"):
        _build(_inputs(notes=notes, ya=ya), ["ya"])


def _doubted(months, **notes):
    """Alpha County's people in doubt in `months`."""
    county, path = YA["ya:001"]
    path = {m: v if isinstance(v, tuple) else (v, ()) for m, v in path.items()}
    path = {m: (v, (*flags, "doubtful_value") if m in months else flags) for m, (v, flags) in path.items()}
    return _inputs(notes={**P_NOTES, "ya": {**P_NOTES["ya"], **notes}}, ya={**YA, "ya:001": (county, path)})


def _opening(built, unit="001"):
    return built[f"units/ya/{unit}.json"]["page"]["by_measure"]["persons"]["sentence"]


def test_a_county_page_says_its_latest_count_is_in_doubt():
    said = _opening(_build(_doubted({"2025-10"}), ["ya"]))
    assert said.startswith("500 people in Alpha County received SNAP in October 2025, 5.0 percent of residents. This figure is in doubt: "
                           "other published figures contradict it. The count is 37.5 percent lower than in October 2024")
    # The state's own words come before whom the count leaves out.
    built = _build(_doubted({"2025-10"}, latest_doubt="In doubt since {first}.", left_out=LEFT_OUT), ["ya"])
    assert "residents. In doubt since October 2025. This count leaves out" in _opening(built)
    # The other county's figure is not in doubt, and neither is one whose doubted month is not the latest.
    assert "doubt" not in _opening(built, "003")
    assert "doubt" not in _opening(_build(_doubted({"2025-08"}), ["ya"]))
    # A change from a doubted month says that month is in doubt, "too" only where the latest is.
    both = _opening(_build(_doubted({"2025-10", "2024-10"}), ["ya"]))
    assert "16.7 percent lower than in July 2025. The figure for October 2024 is in doubt too. Across Alabama" in both
    ends = _opening(_build(_doubted({"2024-10", "2025-07"}), ["ya"]))
    assert "That is 37.5 percent fewer" in ends and "The figures for October 2024 and July 2025 are in doubt. Across Alabama" in ends
    with pytest.raises(SiteDataError, match="doubt is over 25 words"):
        _build(_doubted({"2025-10"}, latest_doubt="word " * 26), ["ya"])


def test_the_doubt_is_dated_from_the_first_month_of_the_run_that_ends_at_the_latest():
    d = "doubtful_value"
    own = {"2025-04": _row(1, d), "2025-05": _row(1), "2025-06": _row(1, d), "2025-07": _row(1, d), "2025-08": _row(1)}
    notes = {"latest_doubt": "Since {first}."}
    assert pages.doubt_sentence("ya:001", own, "2025-07", notes) == "Since June 2025."
    assert pages.doubt_sentence("ya:001", own, "2025-08", notes) is None


def _unit(uid, name, county=None, county_name=None, members=(), place=True):
    return {"source_unit_id": uid, "name": name, "county_fips": county, "county_name": county_name,
            "member_county_fips": list(members), "is_place": place}


def test_a_whole_county_is_listed_by_its_bare_name_unless_another_row_would_share_it():
    units = [
        _unit("va:1", "Accomack County", "51001", "Accomack County"),
        _unit("va:2", "Richmond County", "51159", "Richmond County"),
        _unit("va:3", "Richmond City", "51760", "Richmond city"),
        _unit("va:4", "Roanoke County", None, None, ("51161", "51775")),  # combined: keeps its name
        _unit("va:5", "Roanoke City", "51770", "Roanoke city"),
        _unit("va:6", "Baltimore Co", "24005", "Baltimore County"),  # the source's abbreviation
        _unit("va:7", "Baltimore City", "24510", "Baltimore city"),
        _unit("va:8", "Acadia", "22001", "Acadia Parish"),  # already bare
        _unit("va:9", "Unknown County", place=False),  # no place: keeps its name
        _unit("va:10", "Kane County", "17089", "Kane County"),  # shares its county: keeps its name
        _unit("va:11", "Capitol Planning Region", "09110", "Capitol Planning Region"),
        # Bare, these would read as two of Virginia's independent cities: they keep their word,
        # the source's or, where the source prints the name bare, the Census's.
        _unit("va:12", "James City County", "51095", "James City County"),
        _unit("va:13", "Charles City", "51036", "Charles City County"),
    ]
    assert pages.list_names("va", units, {"va:10"}) == {
        "va:1": "Accomack", "va:2": "Richmond County", "va:3": "Richmond City", "va:4": "Roanoke County", "va:5": "Roanoke City",
        "va:6": "Baltimore County", "va:7": "Baltimore City", "va:8": "Acadia", "va:9": "Unknown County", "va:10": "Kane County",
        "va:11": "Capitol", "va:12": "James City County", "va:13": "Charles City County"}
    # A state of offices heads its table "Office", so a county's row there keeps its name.
    assert pages.list_names("il", [_unit("il:cook", "Cook County", "17031", "Cook County")], set(),
                            {"one": "office", "many": "offices"}) == {"il:cook": "Cook County"}
    # A row that is no place can keep a county's word too: "Adams" beside Adams County.
    assert pages.list_names("co", [_unit("co:1", "Adams County", "08001", "Adams County"), _unit("co:2", "Adams", place=False)], set()) == {
        "co:1": "Adams County", "co:2": "Adams"}
    # Two rows that would be listed under one name stop the build.
    with pytest.raises(PageError, match="both be listed as \"Other\""):
        pages.list_names("co", [_unit("co:1", "Other", place=False), _unit("co:2", "Other", place=False)], set())


def _listed_names_are_one_each_and_bare(site: dict) -> int:
    """Every built state: no two of its rows are listed under one name, and a whole county is
    listed without the Census's word for it unless another row's name, less its own such word,
    is the same, or its bare name ends in a word for another kind of place ("James City").
    Returns how many rows kept the word."""
    kept = 0
    for rel, doc in site.items():
        if not rel.startswith("states/"):
            continue
        page = doc["page"]
        listed = [r["list_name"] for r in page["rows"]]
        assert len({n.casefold() for n in listed}) == len(listed), rel
        units = {u["source_unit_id"]: u for u in doc["units"]}
        shared = {r["source_unit_id"] for r in page["rows"] if r["shares"]}
        stems = {r["source_unit_id"]: pages.STEM_SUFFIX.sub("", r["name"]).casefold() for r in page["rows"]}
        for r in page["rows"]:
            u = units[r["source_unit_id"]]
            if not pages.whole_county(u, shared) or page["row_words"]["one"] in pages.OFFICE_WORDS:
                assert r["list_name"] == r["name"], (rel, r)
                continue
            bare_end = pages.COUNTY_SUFFIX.sub("", r["list_name"]).split()[-1].casefold()
            if pages.COUNTY_SUFFIX.search(r["list_name"]):
                kept += 1
                assert (bare_end in pages.KIND_WORDS
                        or any(stems[o] == stems[r["source_unit_id"]] for o in stems if o != r["source_unit_id"])), (rel, r)
            else:
                assert bare_end not in pages.KIND_WORDS, (rel, r)
    return kept


def test_every_states_rows_are_listed_under_one_name_each_and_bare(site):
    assert _listed_names_are_one_each_and_bare(site) == 0
    # Alabama's "One County" is listed as "One"; its row page keeps a full name, the county's.
    ya = {r["source_unit_id"]: r for r in site["states/ya.json"]["page"]["rows"]}
    assert (ya["ya:001"]["name"], ya["ya:001"]["list_name"]) == ("One County", "One")
    assert site["units/ya/001.json"]["page"]["title"] == "Alpha County"


def test_a_row_that_is_no_place_needs_its_words():
    notes = {**P_NOTES, "ya": {k: v for k, v in P_NOTES["ya"].items() if k != "not_places"}}
    with pytest.raises(SiteDataError, match=r"\[ya\] ya:900 is not a place and has no words"):
        build_site(_inputs(notes=notes), ["ya"])
    notes = {**P_NOTES, "yb": {**P_NOTES["yb"], "not_places": {"yb:013": "not a county"}}}
    with pytest.raises(SiteDataError, match=r"\[yb\].*places or absent"):
        build_site(_inputs(notes=notes), ["yb"])
    # The row named as holding the withheld counts must be one of the state's rows that are no place.
    for named in ("ya:001", "ya:999"):
        notes = {**P_NOTES, "ya": {**P_NOTES["ya"], "withheld_row": named}}
        with pytest.raises(SiteDataError, match=rf"\[ya\] state-notes.yaml withheld_row names {named}, which is not"):
            build_site(_inputs(notes=notes), ["ya"])
    assert build_site(_inputs(notes={**P_NOTES, "ya": {**P_NOTES["ya"], "withheld_row": "ya:900"}}), ["ya"])


def test_the_map_is_shaded_by_the_first_change_the_state_prints(site):
    # Alabama: the twelve-month change. Its two counties fell 37.5 percent, and the state 34.6.
    m = _persons(site, "ya")["map"]
    assert (m["drawn"], m["change_key"], m["title"]) == (True, "change_12_pct", "Change in each county, October 2024 to October 2025")
    assert (m["low_pct"], m["high_pct"], m["mark"]["label"]) == (-38.0, 0.0, "Alabama, −34.6%")
    # Alaska prints no twelve-month change, so its map is of the change from July 2025.
    m = _persons(site, "yb")["map"]
    assert (m["change_key"], m["title"], m["low_pct"]) == ("change_july_pct", "Change in each county, July 2025 to September 2025", -10.0)
    # North Carolina's one county did not change while the state fell 6.7 percent with its
    # Unassigned row: the key reaches the state's own change, which it marks.
    m = _persons(site, "nc")["map"]
    assert (m["low_pct"], m["high_pct"]) == (-7.0, 0.0)
    assert m["description"] == ("Each county is shaded by its change from October 2024 to October 2025. Every county's change is 0.0%, "
                                "and North Carolina's own is −6.7%.")
    # Arizona prints neither: no map and nothing in its place. The note of its table of rows has
    # said why, once, and the table has no column of dashes.
    yc = _persons(site, "yc")
    assert yc["map"] == {"drawn": False, "change_key": None}
    assert yc["change_columns"] == [] and yc["rows_caption"] == (
        "Counts are for October 2025. No change from October 2024 is printed because the two months are on either side of the "
        "September 2025 break. No change from July 2025 is printed because the two months are on either side of the September 2025 break.")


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
    assert b["month_notes"] == {"2025-08": ["Read from a later report's prior-month column"], "2025-11": ["Government shutdown month"],
                                "2025-12": ["Not every county has a count this month"]}
    assert one["facts"] == [{"label": "County FIPS code", "text": "01001"}, {"label": "Population, 2025", "text": "10,000"}]
    # Households have no share of residents: 250 households in October 2025.
    households = one["by_measure"]["households"]
    assert households["headline"]["share"] is None and households["sentence"].startswith("250 households in Alpha County received SNAP in October 2025. ")
    # A row that is no place has no share and says what it is.
    off = site["units/ya/900.json"]["page"]
    assert off["label"] == "Not a county; cases with no county" and off["facts"] == []
    assert off["by_measure"]["persons"]["sentence"].startswith("100 people were in Alabama's Specialty row in October 2025. ")
    assert off["by_measure"]["persons"]["headline"]["share"] is None
    assert off["by_measure"]["persons"]["chart"]["title"] == "People receiving SNAP in Alabama's Specialty row, by month"
    # Arkansas's county: 270 / 300 - 1 = -10 from July, and no change from the disaster month.
    s = site["units/yd/001.json"]["page"]["by_measure"]["persons"]["sentence"]
    assert s == ("270 people in Epsilon County received SNAP in October 2025, 9.0 percent of residents. "
                 "That is 10.0 percent fewer than in July 2025. "
                 "No change from October 2024 is printed because October 2024 is marked as a disaster period. "
                 "Across Arkansas the change from July 2025 was −10.0 percent.")


def test_the_compared_view_never_joins_a_count_to_one_across_a_break(site):
    # Arizona's county One is 500 to August 2025, then a new series: 600 in September, 540 in
    # October. Its index covers the new series only, 100 at September and 540 / 600 = 90 in
    # October; from September 2024 = 100 it would run 100, ..., 100, 120, 108, a 20 percent rise
    # that is the break and no change in who was counted.
    ix = site["units/yc/001.json"]["page"]["by_measure"]["persons"]["index"]
    assert (ix["base_month"], ix["months"]) == ("2025-09", ["2025-09", "2025-10"])
    assert ix["unit"] == [100.0, pytest.approx(90.0)] and ix["state"] == [100.0, pytest.approx(90.0)]
    assert ix["title"] == "People receiving SNAP in Delta County and across Arizona, September 2025 = 100"
    # On rows built by hand: the row breaks in March and the state does not. The index starts at
    # the break, and no month before it has a value on either line.
    own = {"2025-01": _row(100), "2025-02": _row(110), "2025-03": _row(50, "series_break", segment="after_series_break"),
           "2025-04": _row(55, segment="after_series_break")}
    state = {m: _row(v) for m, v in (("2025-01", 1000), ("2025-02", 1000), ("2025-03", 900), ("2025-04", 990))}
    ix = pages.compared_index(own, state, sorted(own))
    assert (ix["base_month"], ix["months"]) == ("2025-03", ["2025-03", "2025-04"])
    assert ix["unit"] == [100.0, pytest.approx(110.0)] and ix["state"] == [100.0, pytest.approx(110.0)]
    # The state breaks in April and the row does not: the index is of the state's new series.
    state["2025-04"] = _row(990, "series_break", segment="after_series_break")
    flat = {m: _row(100) for m in state}
    ix = pages.compared_index(flat, state, sorted(flat))
    assert (ix["base_month"], ix["months"], ix["state"]) == ("2025-04", ["2025-04"], [100.0])
    # A row with no month its state is drawn in has no index.
    assert pages.compared_index({"2024-01": _row(5)}, state, ["2024-01"]) is None


def test_the_compared_view_marks_the_event_months_it_draws(site):
    # Arkansas's county is indexed from September 2024 and draws October 2024, its disaster
    # month: the view has the count chart's sentence, and the month's row of its table says so.
    yd = site["units/yd/001.json"]["page"]["by_measure"]["persons"]
    assert yd["index"]["months"][:2] == ["2024-09", "2024-10"] and yd["index"]["unit"][1] is not None
    assert yd["index"]["note"] is not None and yd["index"]["note"] == yd["chart"]["note"]
    assert (yd["index"]["month_notes"], yd["index"]["point_labels"]) == ({"2024-10": ["Marked as a disaster period"]}, [])
    # The shutdown month is the chart's band, so it has no sentence; the table names it.
    ya = site["units/ya/001.json"]["page"]["by_measure"]["persons"]["index"]
    assert (ya["note"], ya["point_labels"], ya["month_notes"]) == (None, [], {"2025-11": ["Government shutdown month"]})
    # On rows built by hand. August is a disaster month, so the index starts in September and
    # leaves August out: the view's sentence and labels are of the months it draws, October's
    # late benefits (a tenth of September, labeled at the point) and not August. December has
    # no count, so its flag is on no row of the table.
    words = {"one": "county", "many": "counties"}
    own = {"2025-08": _row(1000, "disaster_period"), "2025-09": _row(1000), "2025-10": _row(100, "issuance_delayed"),
           "2025-11": _row(900, "shutdown_nov2025"), "2025-12": _row(None, "unexplained_spike", usable=False), "2026-01": _row(1000)}
    drawn = [m for m, r in sorted(own.items()) if r.usable]
    ix = pages.compared_index(own, own, drawn)
    assert (ix["months"][0], ix["unit"][1], ix["unit"][3]) == ("2025-09", pytest.approx(10.0), None)
    labels = [{"month": "2025-08", "label": "Disaster period, August 2025"}, {"month": "2025-10", "label": "Benefits issued late, October 2025"}]
    marks = pages.compared_marks(own, ix, labels, words)
    assert "October 2025" in marks["note"] and "August" not in marks["note"]
    assert marks["point_labels"] == [{"month": "2025-10", "label": "Benefits issued late, October 2025"}]
    assert marks["month_notes"] == {"2025-10": ["Benefits were issued late, so the count is a fraction of a normal month"],
                                    "2025-11": ["Government shutdown month"]}


def test_the_home_table_has_all_51_and_the_country_as_a_count(site):
    home = site["national.json"]["home"]
    rows = home["states"]
    assert len(rows) == 51 and [r["name"] for r in rows] == sorted(r["name"] for r in rows)
    by = {r["name"]: r for r in rows}
    assert sum(1 for r in rows if r["whose"] == "state") == 6
    al = by["Alabama"]
    assert (al["whose"], al["source_id"], al["county_data"], al["measure"], al["month"], al["month_label"], al["value"]) == (
        "state", "ya", "2 counties", "persons", "2025-10", "October 2025", 850)
    assert al["change_12_pct"] == pytest.approx(-34.615385, abs=1e-6) and al["change_july_pct"] == pytest.approx(-15.0)
    assert al["held"] == "September 2024 to November 2025"
    # FNA's own count beside it, for the tile map: 840 / 1300 - 1 = -35.384615.
    assert (al["fna"]["month"], al["fna"]["value"], al["fna"]["first_release"], al["fna"]["files"]) == ("2025-10", 840, True, [0])
    assert al["fna"]["change_12_pct"] == pytest.approx(-35.384615, abs=1e-6)
    # A state with no county data: FNA's count, its months and its two changes.
    wy = by["Wyoming"]
    assert (wy["whose"], wy["source_id"], wy["county_data"], wy["month_label"], wy["value"], wy["fna_difference"]["text"]) == (
        "fna", None, "state total only", "October 2025 (FNA)", 1000, "FNA's count")
    assert (wy["change_12_pct"], wy["change_july_pct"], wy["held"]) == (0.0, 0.0, "September 2024 to October 2025")
    assert (by["Alaska"]["change_12_pct"], by["Alaska"]["change_july_pct"]) == (None, pytest.approx(-10.0))
    # The country: 46 x 1000 + 840 + 990 + 540 + 10,000 + 700 = 59,070 in October 2025, a first
    # release; 59,550 in October 2024 (-0.806045) and 59,200 in July 2025 (-0.219595). It was
    # read from FNA's one zip.
    c = home["country"]["headline"]
    assert (c["month"], c["value"], c["text"], c["label"], c["files"]) == ("2025-10", 59070, "59,070", "October 2025, first release", [0])
    assert [(x["label"], x["text"]) for x in c["changes"]] == [("October 2024 to October 2025", "−0.8%"), ("July 2025 to October 2025", "−0.2%")]
    assert home["fna_files"] == [{"path": ZIP, "name": "snap.zip", "fetched_on": "2026-10-09", "captured_on": None,
                                  "fetched_text": "Fetched on October 9, 2026"}]
    # The one place each view links FNA's file: under the country's chart and under the table.
    assert home["country"]["chart"]["source"] == "These counts were read from snap.zip, fetched on October 9, 2026."
    assert home["fna_source"] == "FNA's counts in this table were read from snap.zip, fetched on October 9, 2026."
    assert site["states/ya.json"]["page"]["fna_source"] == home["fna_source"]
    two = [{"name": "a.zip", "fetched_text": "Fetched on October 2, 2026"}, {"name": "b.zip", "fetched_text": "Fetched on October 5, 2026"}]
    assert pages.fna_source(two, "These counts") == (
        "These counts were read from a.zip (fetched on October 2, 2026) and b.zip (fetched on October 5, 2026).")
    assert pages.fna_source([], "These counts") is None
    # Coverage: six states; 2 + 1 + 1 + 2 + 2 + 1 places; five series start in September 2024; the
    # latest count is Alabama's November; the six states' FNA counts in July 2025 are 1,000 +
    # 1,000 + 500 + 1,000 + 10,000 + 700 = 14,200 of 59,200, 24 percent.
    assert home["coverage_line"] == ("6 states with county data. 9 counties and local offices. "
                                     "5 of those states have counts from September 2024 or earlier. November 2025 is the latest month held. "
                                     "24 percent of the country's SNAP participants live in those states (FNA, July 2025).")
    # FNA 51 x 16 months x 2 measures = 1,632. Alabama 3 rows x 16 in two measures and its
    # statewide row in 14; Alaska 8; Arizona 14; Arkansas 2 x 14 in three measures; Colorado 2 x
    # 14; North Carolina 2 x 14, 5 of them empty, as is Alabama's December county Three in two measures.
    assert (home["data"]["rows"], home["data"]["columns"]) == (1632 + 96 + 14 + 8 + 14 + 84 + 28 + 28, 10)
    assert (home["data"]["fna_rows"], home["data"]["statewide_rows"], home["data"]["unit_rows"], home["data"]["unit_rows_empty"]) == (
        1632, 14, 258, 7)
    assert home["data"]["sentence"] == (
        "The whole dataset is one file, panel.parquet, of 1,904 rows in 10 columns, each row one month of one of 4 measures. "
        "Of those rows, 1,632 are FNA's figures by state and 14 are states' own statewide figures. The other 258 are what the "
        "states publish for their counties, offices and other rows, 7 of them without a value.")
    # The rest of "Get the data" is the data's too: the download's words and three sentences,
    # each opening with its link.
    assert home["data"]["download"] == "Download panel.parquet"
    assert home["data"]["csv"] == {
        "sentence": "For a spreadsheet, the same rows are in a zip of CSV files, one for each of the 6 states with county data and "
                    "one for FNA's figures, with each county's or office's name added.",
        "download": "Download panel-csv.zip"}
    assert [(g["file"], g["link"], g["rest"]) for g in home["data"]["guide"]] == [
        ("dictionary.json", "The dictionary", "defines every column, measure and flag."),
        ("methods", "The methods note", "says how the dataset is built."),
        ("fetch_log.jsonl", "The fetch log", "lists every archived file with its address and SHA-256 hash.")]
    # A tile's label prints its change with the change's months.
    assert (al["fna"]["change_12_label"], wy["fna"]["change_12_label"]) == ("October 2024 to October 2025",) * 2
    # The opening names the agency in full before any "FNA", and claims a link only where one is.
    assert home["opening"].endswith("Each state's and county's month table links the archived files its counts were read from, and every "
                                    f"state's total is checked against the count of {FNA_FULL}.")
    assert home["states_caption"] == ("Each row gives a state's latest count, its own where the state has a page here and FNA's otherwise, "
                                      "and the change to that month. A state whose row says state total only has no county counts "
                                      "here: most such states publish substate figures once a year or less, and a few publish monthly "
                                      "ones that are archived but not yet read. The states with county data hold most of the country's "
                                      "participants, but they are not a representative sample of states.")
    # The tile map's key names its heading and the month its sparklines start.
    assert (home["tile_key"]["title"], home["tile_key"]["spark_from"]) == ("FNA's count in each state since January 2023", "2023-01")
    # Bold marks the tiles that open a state's page, so the key says so: a state whose counties are
    # only in the download has county data and no bold tile.
    assert home["tile_key"]["bold"] == "Bold: states with county data and a page of their own"


def test_the_home_tables_one_change_at_phone_width_is_the_first_that_can_be_printed_and_says_which(site):
    # At phone width the home table keeps one change column, "From twelve months earlier", and
    # leaves out the one from July 2025 (docs/site/design.md, *Tables*). A state whose change
    # from twelve months earlier is a dash (every state in the month its latest is November
    # 2026) prints there its change from July 2025, labeled in the cell; a dash only where
    # neither can be printed. Alabama has both (850 / 1300 - 1 = -34.6 from October 2024),
    # Alaska only the change from July 2025 (900 / 1000 - 1 = -10; no count for September
    # 2024), Arizona neither, and Wyoming, FNA's count, both.
    by = {r["name"]: r for r in site["national.json"]["home"]["states"]}
    assert by["Alabama"]["narrow_change"] == {"pct": pytest.approx(-34.615385, abs=1e-6), "from_month": "2024-10", "label": None}
    assert (by["Alaska"]["change_12_pct"], by["Alaska"]["narrow_change"]) == (
        None, {"pct": pytest.approx(-10.0), "from_month": "2025-07", "label": "from July 2025"})
    assert (by["Arizona"]["change_12_pct"], by["Arizona"]["change_july_pct"], by["Arizona"]["narrow_change"]) == (
        None, None, {"pct": None, "from_month": None, "label": None})
    assert by["Wyoming"]["narrow_change"] == {"pct": 0.0, "from_month": "2024-10", "label": None}
    # A latest month of July 2026 has one change, from July 2025, twelve months earlier: the
    # column's own, so no label, and a dash where it cannot be printed (Alabama's real one).
    one = changes({"2025-07": _row(1000), "2026-07": _row(900)}, "2026-07")
    assert pages.narrow_change(one) == {"pct": pytest.approx(-10.0), "from_month": "2025-07", "label": None}
    broken = {"2025-07": _row(1000), "2026-05": _row(950, "series_break", segment="after_series_break"),
              "2026-07": _row(900, segment="after_series_break")}
    assert pages.narrow_change(changes(broken, "2026-07"))["pct"] is None
    # The page prints the twelve-month change at desktop width, as it did, and the narrow change
    # with its label at phone width, in the same column (site/app.js buildHome). The page needs a
    # browser to run, so its cell is read here and checked by rendering.
    app = (REPO_ROOT / "site" / "app.js").read_text(encoding="utf-8")
    home = app.split("function buildHome(")[1].split("\nfunction ")[0]
    column = home.split('label: "From twelve months earlier"')[1].split("\n    {")[0]
    assert 'h("span", { class: "wide-only" }, fmtPct(r.change_12_pct))' in column
    assert 'h("span", { class: "narrow-only" }, fmtPct(r.narrow_change.pct)' in column
    assert 'r.narrow_change.label ? h("span", { class: "sub" }, shortMonths(r.narrow_change.label, r.narrow_change.from_month))' in column
    assert 'sort: (r) => r.change_12_pct' in column and 'csv: (r) => r.change_12_pct ?? ""' in column
    july = home.split('label: "From July 2025"')[1].split("\n")[0]
    assert 'cls: "wide-only"' in july


def test_the_home_block_is_the_same_whichever_states_a_build_names(site):
    one = _build(_inputs(), ["yb"])
    assert one["national.json"]["home"] == site["national.json"]["home"]
    assert "notes.json" not in one and "notes.json" in site


def test_the_notes_page_has_a_section_for_every_state(site):
    notes = site["notes.json"]
    assert notes["general"] == P_GENERAL
    assert [s["name"] for s in notes["states"]] == ["Alabama", "Alaska", "Arizona", "Arkansas", "Colorado", "North Carolina"]
    al, ak, az, ar, co, nc = notes["states"]
    # Alabama's state total runs September 2024 to November 2025, and county One's count goes on
    # into December, an incomplete month: the sentence says both.
    assert al["anchor"] == "ya" and al["counted"] == (
        "Two counties and a Specialty row, from the department's report. The site holds people and households for each row "
        "in 16 months from September 2024 to December 2025, and each row has a count in 15 to 16 of them. 15 of those months "
        "have a count from every row.")
    cmp = al["comparison"]["by_measure"]["persons"]
    # No chart is drawn for it, so the lead says the side: equal but in October, when it is above.
    assert cmp["lead"] == ("Alabama's count of people is within 1.2 percent of FNA's in every one of the 14 months both have published, "
                           "September 2024 to October 2025, and never below it.")
    # The state's count as a percent of FNA's: 100 where equal, 850 / 840 = 101.190476 in October.
    assert [r["pct"] for r in cmp["series"]][-2:] == [100.0, pytest.approx(101.190476, abs=1e-6)]
    # June 2025 is listed for its households (520 against 500), though its persons are equal.
    assert [{k: r[k] for k in ("month", "text")} for r in al["comparison"]["outside"]] == [{"month": "2025-06", "text": (
        "In June 2025 Alabama's count of people was within 0.05 percent of FNA's and its count of households 4.0 percent above.")}]
    assert al["latest"] == ("FNA's latest month for Alabama is October 2025. It has not yet published November 2025, "
                            "so that month has Alabama's count and nothing to compare it with.")
    # Fetched on four days, the capture's among them; the capture's own day is said apart.
    assert al["fetched"] == ("Alabama's files were fetched on four dates, first on October 1, 2026 and last on October 9, 2026. "
                             "4 downloads stored 3 files; 1 found a file unchanged since the last fetch. One of the stored files is a "
                             "copy of one of the state's files that the Wayback Machine captured on July 27, 2023.")
    assert al["checked"] == "The hand-written notes on this page were last checked on October 23, 2026."
    # The shutdown month is one of the general notes, said once there, not under each state.
    assert [(e["title"], e["months"]) for e in al["events"]] == [("Incomplete month, December 2025", ["2025-12"])]
    standing = {e["id"]: e["text"] for e in al["standing"]}
    assert standing["ya-statewide"] == (
        "Alabama's own statewide figure for October 2025 is 860 people, and the sum of its rows, which these pages print as "
        "Alabama's count, is 10 fewer, 1.2 percent below it.")
    # A flag on one row names the row and its month.
    assert standing["ya-from-prior-month-column"].endswith(" This applies to the One County row, in August 2025.")
    assert ak["latest"] == "Alaska's latest month here is September 2025. FNA has published through October 2025."
    assert ak["fetched"] is None
    # Arkansas is 10 percent under FNA in 12 months, 30 under in October 2024 and 19 under in
    # October 2025: every one of the 14 is named, in words.
    assert ar["comparison"]["by_measure"]["persons"]["lead"] == (
        "Arkansas's count of people is more than 2 percent from FNA's in every one of the 14 months both have published, September 2024 to October 2025.")
    assert len(ar["comparison"]["outside"]) == 14
    assert ar["comparison"]["outside"][1]["text"] == "In October 2024 Arkansas's count of people was 30.0 percent below FNA's."
    # Arkansas's adults are derived, and the measure's clause says so: no second note. The
    # disaster gloss is Florida's, so Arkansas's month says only what the flag marks.
    assert [e["id"] for e in ar["standing"]] == ["yd-persons-adults", "yd-persons-children"]
    assert [e["text"] for e in ar["events"]] == ["Marked as a disaster period in October 2024."]
    # Colorado's offices give their own sentence (event_words): the glossary's words name other
    # states, and the flag's phrase would say only the heading again.
    assert [e["text"] for e in co["events"]] == [
        "Both offices' counts for October 2025 stand apart from the months beside them, and the source gives no reason."]
    # Arizona's break is a dated event, in the break sentence's words.
    assert [e["text"] for e in az["events"] if e["months"] == ["2025-09"]] == [
        "In September 2025 Arizona's total rose 20.0 percent, so changes across that month are not printed."]
    # North Carolina's extra panel: its two hand-written paragraphs, every week drawn.
    assert nc["counted"].endswith("North Carolina also publishes application timeliness for the state as a whole, drawn on a page of its own.")
    assert nc["flows"] == [{"panel": "nc_timeliness", "title": "Applications processed on time in North Carolina, by week", "paragraphs": [
        {"id": "nc-nc_timeliness-1", "text": "Published each week."}, {"id": "nc-nc_timeliness-2", "text": "Each week is placed at its last day."}]}]
    # The page's first mention of the agency is its whole name, and the glossary's first entry says
    # what it is and what it was called, with no code name.
    assert notes["intro"].endswith(f"Each state's count is compared with the state totals published by {FNA_FULL}.")
    assert notes["intro"].index("FNA") == notes["intro"].index(FNA_FULL) + len(FNA_FULL) - 4
    assert notes["glossary"][0] == {"term": "FNA", "also": [], "codes": [], "text": (
        "USDA's Food and Nutrition Administration, called the Food and Nutrition Service (FNS) until June 1, 2026. It publishes "
        "each state's total for each month, which every state's count here is compared with.")}
    # One glossary, in words, the code names beside each term and nowhere else.
    terms = {e["term"]: e["codes"] for e in notes["glossary"]}
    assert terms["FNA's count is a first release"] == ["fns_initial"] and terms["Government shutdown month"] == ["shutdown_nov2025"]
    assert set(c for codes in terms.values() for c in codes) == {
        "partial_month", "not_reported", "after_series_break", "disaster_period", "series_break", "fns_partial", "fns_missing",
        "shutdown_nov2025", "fns_initial", "from_prior_month_column", "derived", "unexplained_spike"}


def test_the_notes_page_lists_a_month_over_2_percent_in_either_measure():
    # People 3 percent above FNA's in January, households 6 percent above in February: both months
    # are listed, each with the measures it has.
    def series(*rows):
        return {"months": [{"month": m, "state_value": a, "fns_value": b, "ratio": a / b} for m, a, b in rows]}

    doc = {"series": {"persons": series(("2025-01", 1030, 1000), ("2025-02", 1000, 1000)),
                      "households": series(("2025-01", 500, 500), ("2025-02", 530, 500))}}
    out = [{k: r[k] for k in ("month", "text")} for r in pages._compared("Alabama", doc, ["persons", "households"])["outside"]]
    assert out == [
        {"month": "2025-01", "text": "In January 2025 Alabama's count of people was 3.0 percent above FNA's and its count of households within 0.05 percent of it."},
        {"month": "2025-02", "text": "In February 2025 Alabama's count of people was within 0.05 percent of FNA's and its count of households 6.0 percent above."}]


def test_the_notes_page_puts_more_than_three_months_apart_in_a_table():
    # Four months apart from FNA's: the sentence says how many and how far, and each month
    # carries both measures' differences for the table.
    def series(*rows):
        return {"months": [{"month": m, "state_value": a, "fns_value": b, "ratio": a / b} for m, a, b in rows]}

    doc = {"series": {"persons": series(("2025-01", 1030, 1000), ("2025-02", 1000, 1000), ("2025-03", 1050, 1000), ("2025-04", 960, 1000)),
                      "households": series(("2025-01", 500, 500), ("2025-02", 530, 500), ("2025-03", 500, 500), ("2025-04", 500, 500))}}
    c = pages._compared("Alabama", doc, ["persons", "households"])
    # The leads have said how many months are apart; the sentence over the table says how far.
    assert c["outside_lead"] == (
        "In the four months either count is more than 2 percent from FNA's, January 2025 to April 2025, Alabama's "
        "count of people ran from 4.0 percent below FNA's to 5.0 percent above, and its count of households ran from within "
        "0.05 percent of it to 6.0 percent above.")
    assert c["outside_table"] == [{"key": "persons", "label": "People, from FNA's"}, {"key": "households", "label": "Households, from FNA's"}]
    assert (c["outside_summary"], c["outside_caption"]) == (
        "Show the 4 months", "The 4 months in which Alabama's count is more than 2 percent from FNA's")
    assert [(r["month"], r["pct"]) for r in c["outside"]] == [
        ("2025-01", {"persons": 3.0, "households": 0.0}), ("2025-02", {"persons": 0.0, "households": 6.0}),
        ("2025-03", {"persons": 5.0, "households": 0.0}), ("2025-04", {"persons": -4.0, "households": 0.0})]
    # Three months stay sentences, with no table.
    three = {"series": {"persons": series(("2025-01", 1030, 1000), ("2025-02", 1030, 1000), ("2025-03", 1030, 1000))}}
    c = pages._compared("Alabama", three, ["persons"])
    assert c["outside_table"] is None and c["outside_lead"].startswith("The three months")
    assert c["outside_summary"] is None and c["outside_caption"] is None


def test_the_notes_pages_ratio_line_leaves_out_a_one_month_event():
    # March is a month of late benefits, 90 percent below FNA's, among five months apart: the
    # line leaves it out and the chart's note says so, the table keeps it, and the range of the
    # other four months (3 to 5 percent above) does not run to 90 below. The shutdown month,
    # which every chart bands, stays on the line.
    months = [("2025-01", 1030, []), ("2025-02", 1040, []), ("2025-03", 100, ["issuance_delayed"]), ("2025-04", 1050, []),
              ("2025-05", 1030, ["shutdown_nov2025"]), ("2025-06", 1000, [])]
    doc = {"series": {"persons": {"months": [{"month": m, "state_value": a, "fns_value": 1000, "ratio": a / 1000, "flags": f} for m, a, f in months]}}}
    c = pages._compared("Alabama", doc, ["persons"])
    chart = c["by_measure"]["persons"]
    assert chart["chart"]["note"] == "The shaded band is 98 to 102 percent. The line leaves out March 2025, when benefits were issued late."
    assert [(r["month"], r["drawn"]) for r in chart["series"]] == [
        ("2025-01", True), ("2025-02", True), ("2025-03", False), ("2025-04", True), ("2025-05", True), ("2025-06", True)]
    assert chart["series"][2]["pct"] == pytest.approx(10.0)
    assert c["outside_lead"] == (
        "In the five months it is more than 2 percent from FNA's, January 2025 to May 2025, apart from "
        "March 2025, Alabama's count of people ran from 3.0 percent above FNA's to 5.0 percent above.")
    # Five of six months are apart: the lead says so, where it had said one was within 2 percent.
    assert c["leads"] == ["Alabama's count of people is more than 2 percent from FNA's in five of the six months both have published, "
                          "January 2025 to June 2025."]
    # Every month apart an event, there is no range, and the sentence says how many months there are.
    lone = {"series": {"persons": {"months": [dict(r, flags=["issuance_delayed"]) if r["month"] < "2025-06" else r
                                              for r in doc["series"]["persons"]["months"]]}}}
    assert pages._compared("Alabama", lone, ["persons"])["outside_lead"] == (
        "Either count is more than 2 percent from FNA's in five months from January 2025 to May 2025.")
    assert [r["month"] for r in c["outside"]] == ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05"]
    # With no such month the note is the band's alone.
    plain = {"series": {"persons": {"months": [r for r in doc["series"]["persons"]["months"] if r["month"] != "2025-03"]}}}
    assert pages._compared("Alabama", plain, ["persons"])["by_measure"]["persons"]["chart"]["note"] == "The shaded band is 98 to 102 percent."


def test_the_comparison_leads_say_the_side_of_the_band_most_months_are_on():
    # Where most months are outside the band the lead says how many are, where most are inside
    # (or half are) how many are inside, and where the two measures come out the same it is said
    # once of both.
    def compared(people, households):
        def months(values):
            return {"months": [{"month": f"2025-{i:02d}", "state_value": v, "fns_value": 1000, "ratio": v / 1000, "flags": []}
                               for i, v in enumerate(values, start=1)]}
        return pages._compared("Arizona", {"series": {"persons": months(people), "households": months(households)}},
                               ["persons", "households"])

    span = "the four months both have published, January 2025 to April 2025"
    mostly_out = compared([1050, 1060, 1070, 1000], [1050, 1060, 1070, 1000])
    assert mostly_out["leads"] == [f"Arizona's counts of people and of households are each more than 2 percent from FNA's in three of {span}."]
    mostly_in = compared([1050, 1000, 1000, 1000], [1050, 1000, 1000, 1000])
    assert mostly_in["leads"] == [f"Arizona's counts of people and of households are each within 2 percent of FNA's in three of {span}."]
    # Half and half is said from inside the band, as before.
    half = compared([1050, 1050, 1000, 1000], [1000, 1000, 1000, 1000])
    assert half["leads"][0] == f"Arizona's count of people is within 2 percent of FNA's in two of {span}."
    # Inside the band in every month there is no chart, so the side is said: above in one month
    # and the same in the rest is never below.
    every_in = compared([1010, 1000, 1000, 1000], [1010, 1000, 1000, 1000])
    assert every_in["leads"] == [f"Arizona's counts of people and of households are each within 1.0 percent of FNA's in every one of {span}, "
                                 "and never below it."]
    every_out = compared([1050, 1050, 1050, 1050], [1000, 1000, 1000, 1000])
    # The two measures differ: a sentence for each, people mostly outside, households the same.
    differ = compared([1050, 1060, 1070, 1000], [1000, 1000, 1000, 1000])
    assert differ["leads"] == [f"Arizona's count of people is more than 2 percent from FNA's in three of {span}.",
                               f"Arizona's count of households is the same as FNA's in every one of {span}."]
    assert every_out["leads"] == [f"Arizona's count of people is more than 2 percent from FNA's in every one of {span}.",
                                  f"Arizona's count of households is the same as FNA's in every one of {span}."]
    # Each measure keeps its own sentence beside the shared one.
    assert mostly_out["by_measure"]["households"]["lead"] == (
        f"Arizona's count of households is more than 2 percent from FNA's in three of {span}.")
    # The figures are the comparison's own: 3 months outside of 4, the largest difference 7 percent.
    assert (len(mostly_out["outside"]), mostly_out["by_measure"]["persons"]["agreement"]["pct"]) == (3, 7.0)


def _measure_months(*values, flags=None):
    return {"months": [{"month": f"2025-{i:02d}", "state_value": v, "fns_value": 1000, "ratio": v / 1000, "flags": (flags or {}).get(i, [])}
                       for i, v in enumerate(values, start=1)]}


def test_a_lead_with_no_chart_says_which_side_of_fnas_count_the_state_is_on():
    # The chart a lead stands in for showed the side; the lead says it: every month on one side,
    # no month on one side, or the count on the larger side where they are mixed.
    def lead(*values):
        return pages._compared("Indiana", {"series": {"persons": _measure_months(*values)}}, ["persons"])["leads"][0]

    span = "the four months both have published, January 2025 to April 2025"
    assert lead(995, 996, 997, 999) == f"Indiana's count of people is within 0.5 percent of FNA's in every one of {span}, and below it in each."
    assert lead(1005, 1001, 1002, 1003) == f"Indiana's count of people is within 0.5 percent of FNA's in every one of {span}, and above it in each."
    assert lead(1005, 1000, 1000, 1003) == f"Indiana's count of people is within 0.5 percent of FNA's in every one of {span}, and never below it."
    assert lead(1005, 999, 1002, 1003) == f"Indiana's count of people is within 0.5 percent of FNA's in every one of {span}, and above it in three of them."
    assert lead(1005, 999, 998, 1003) == (f"Indiana's count of people is within 0.5 percent of FNA's in every one of {span}, above it in two of them "
                                          "and below it in two.")
    # The same in every month needs no side, and a chart, which shows it, takes none.
    assert lead(1000, 1000, 1000, 1000) == f"Indiana's count of people is the same as FNA's in every one of {span}."
    assert lead(1050, 1000, 1000, 1000) == f"Indiana's count of people is within 2 percent of FNA's in three of {span}."
    # One month: "in each" would be wrong.
    assert lead(995) == "Indiana's count of people is within 0.5 percent of FNA's in the one month both have published, January 2025, and below it."
    assert pages.side_clause({"2025-01": -0.3}) == ", and below it"


def test_a_lead_over_one_month_names_it_and_says_no_every():
    claim = pages.lead_claim({"kind": "within", "pct": 0.5}, 1, 0, "the one month both have published, January 2025")
    assert claim == "within 0.5 percent of FNA's in the one month both have published, January 2025"
    same = pages.lead_claim({"kind": "same", "pct": 0.0}, 1, 0, "the one month both have published, January 2025")
    assert same == "the same as FNA's in the one month both have published, January 2025"


def test_the_sentence_over_a_table_of_months_leaves_out_a_range_the_hand_written_note_gives():
    # Michigan's note gives each count's range over every month: the sentence over the table says
    # how many months and when, and no range the note has given.
    doc = {"series": {"persons": _measure_months(970, 960, 950, 940), "households": _measure_months(990, 960, 950, 940)}}
    both = pages._compared("Michigan", doc, ["persons", "households"])
    assert both["outside_lead"].startswith("In the four months either count is more than 2 percent from FNA's, January 2025 to April 2025, "
                                           "Michigan's count of people ran from 6.0 percent below FNA's to 3.0 percent below")
    one = pages._compared("Michigan", doc, ["persons", "households"], ranges_said={"persons"})
    assert one["outside_lead"] == ("In the four months either count is more than 2 percent from FNA's, January 2025 to April 2025, "
                                   "Michigan's count of households ran from 6.0 percent below FNA's to 1.0 percent below.")
    # Where the note gives the people's range and the households never leave the band, the
    # households' range alone would read as the count outside it, and is not said.
    # (May is inside the band, so the months apart are not every month and the sentence stays.)
    inside = {"series": {"persons": _measure_months(970, 960, 950, 940, 1000), "households": _measure_months(990, 995, 1005, 1010, 1000)}}
    assert pages._compared("Oregon", inside, ["persons", "households"], ranges_said={"persons"})["outside_lead"] == (
        "Either count is more than 2 percent from FNA's in four months from January 2025 to April 2025.")
    assert "households ran from 1.0 percent below" in pages._compared("Oregon", inside, ["persons", "households"])["outside_lead"]
    none = pages._compared("Oregon", inside, ["persons", "households"], ranges_said={"persons", "households"})
    assert none["outside_lead"] == "Either count is more than 2 percent from FNA's in four months from January 2025 to April 2025."
    assert none["outside_summary"] == "Show the 4 months"


def test_no_sentence_over_the_months_apart_repeats_the_lead():
    # Every month compared is apart, and the lead says so of every one: the count and the span are
    # the lead's, so the sentence over the table is left out and the table keeps the months.
    every = {"series": {"persons": _measure_months(970, 960, 950, 940), "households": _measure_months(990, 995, 1005, 1010)}}
    c = pages._compared("Michigan", every, ["persons", "households"], ranges_said={"persons"})
    assert c["leads"][0] == ("Michigan's count of people is more than 2 percent from FNA's in every one of the four months both have "
                             "published, January 2025 to April 2025.")
    assert c["outside_lead"] is None and c["outside_summary"] == "Show the 4 months" and len(c["outside"]) == 4
    # A month inside the band, or months apart that no lead calls every month, keep the sentence:
    # its count or its span is not the lead's.
    some = {"series": {"persons": _measure_months(970, 960, 950, 940, 1000)}}
    assert pages._compared("Iowa", some, ["persons"], ranges_said={"persons"})["outside_lead"] == (
        "Either count is more than 2 percent from FNA's in four months from January 2025 to April 2025.")
    split = {"series": {"persons": _measure_months(970, 960, 1000, 1000), "households": _measure_months(1000, 1000, 950, 940)}}
    assert pages._compared("Ohio", split, ["persons", "households"], ranges_said={"persons", "households"})["outside_lead"] == (
        "Either count is more than 2 percent from FNA's in four months from January 2025 to April 2025.")
    # A range is more than the lead says, and stays.
    assert pages._compared("Michigan", every, ["persons", "households"])["outside_lead"].startswith("In the four months")


def test_the_comparison_writes_counts_up_to_twelve_in_words_as_the_other_sentences_do():
    assert pages.side_clause({"2025-01": 0.5, "2025-02": -0.5}) == ", above it in one of them and below it in one"
    assert pages.side_clause({f"2025-{i:02d}": 0.1 for i in range(1, 13)} | {"2026-01": -0.1}) == ", and above it in twelve of them"
    assert pages.side_clause({f"2025-{i:02d}": 0.1 for i in range(1, 14)} | {"2026-01": -0.1}) == ", and above it in 13 of them"
    assert pages.lead_claim({"kind": "within", "pct": 3.0}, 9, 5, "SPAN") == "more than 2 percent from FNA's in five of SPAN"
    assert pages.lead_claim({"kind": "within", "pct": 3.0}, 20, 7, "SPAN") == "within 2 percent of FNA's in 13 of SPAN"
    # Which ranges a note gives is read from its checks: a range over every month, but the months
    # it names as exceptions, and "both" for the two counts at once.
    assert pages.ranges_in_note({"ratio_check": {"persons": [{"between": [2.6, 8.1], "side": "below"}],
                                                 "households": [{"upto": 1.5}]}}) == {"persons"}
    assert pages.ranges_in_note({"ratio_check": {"both": [{"between": [0.4, 3.6], "side": "above", "except": ["2020-09"]}]}}) == {
        "persons", "households"}
    for narrowed in ("from", "to", "months", "share"):
        assert pages.ranges_in_note({"ratio_check": {"persons": [{"between": [1, 2], "side": "above", narrowed: "2025-01"}]}}) == set()
    assert pages.ranges_in_note({}) == set()


def test_the_hand_written_note_opens_the_comparison_only_where_it_is_about_the_counts():
    # `ratio_leads` says so, from a person's reading of the note; the build refuses a printed
    # note without it, and a note set to follow keeps its ranges in the sentence over the table.
    no_key = {k: v for k, v in P_NOTES["ya"].items() if k != "ratio_leads"}
    with pytest.raises(SiteDataError, match=r"\[ya\] state-notes.yaml needs ratio_leads"):
        _build(_inputs(notes={**P_NOTES, "ya": no_key}), ALL)
    follows = _notes_with("ya", ratio="Alabama's households run 0 to 4 percent above FNA's.", ratio_leads=False, ratio_check={"households": [{"between": [0, 4], "side": "above"}]})
    assert _section(follows, "ya")["why"]["first"] is False
    leads = _notes_with("ya", ratio="Alabama's households run 0 to 4 percent above FNA's.", ratio_leads=True, ratio_check={"households": [{"between": [0, 4], "side": "above"}]})
    assert _section(leads, "ya")["why"]["first"] is True


def test_a_range_is_left_out_only_for_a_note_that_opens_the_comparison(monkeypatch):
    # A note that follows the computed sentences has not yet been read where the range would be
    # said, so the sentence over the table keeps it.
    seen = {}
    compared = pages._compared

    def spy(name, doc, measures, facts=None, ranges_said=frozenset()):
        seen[name] = set(ranges_said)
        return compared(name, doc, measures, facts, ranges_said)

    monkeypatch.setattr(pages, "_compared", spy)
    check = {"households": [{"between": [0, 4], "side": "above"}]}
    _notes_with("ya", ratio="Alabama's households run 0 to 4 percent above FNA's.", ratio_leads=True, ratio_check=check)
    assert seen["Alabama"] == {"households"}
    _notes_with("ya", ratio="Alabama's households run 0 to 4 percent above FNA's.", ratio_leads=False, ratio_check=check)
    assert seen["Alabama"] == set()
    # Left out of the section, the note needs no key.
    omitted = {k: v for k, v in P_NOTES["ya"].items() if k != "ratio_leads"}
    assert _section(_build(_inputs(notes={**P_NOTES, "ya": {**omitted, "notes_omit": ["ratio"]}}), ALL)["notes.json"], "ya")["why"] is None


def test_a_why_note_with_no_comparison_still_has_its_part():
    section = {"comparison": None, "why": {"id": "xx-ratio", "text": "t", "first": True}, "standing": [], "events": [], "flows": [],
               "latest": None, "links": {"flows": None}}
    assert [p["key"] for p in pages.section_parts(section)] == ["comparison", "counted", "fetched"]


def test_the_index_takes_the_sentence_for_the_measure_a_state_page_opens_on():
    def doc(st, opens):
        by = {m: {"comparison": {"short": f"{st} {m} sentence"}} for m in ("persons", "households")}
        return {"source_id": st, "page": {"opens_on": opens, "by_measure": by}}

    home = {"states": [{"source_id": st, "name": st, "fna_difference": {"month": None, "first_release": False}} for st in ("xa", "xb", "xc")],
            "difference_heading": "Difference from FNA"}
    sections = [{"source_id": st, "name": st, "anchor": st} for st in ("xa", "xb", "xc")]
    ix = pages.notes_index(sections, [doc("xa", "persons"), doc("xb", "households"), doc("xc", "persons")], home)
    assert [(r["short"], r["short_measure"]) for r in ix["rows"]] == [
        ("xa persons sentence", None), ("xb households sentence", "households"), ("xc persons sentence", None)]
    assert ix["difference_note"].endswith("comparing the state's count of people with FNA's, or names the count it is about.")


def test_a_ratio_chart_is_drawn_only_where_some_month_is_outside_the_band():
    # Decided 2026-12-04: where the state's count is the same as FNA's in every month, or inside
    # the 98 to 102 percent band in every month the line draws, the lead says it all and no chart
    # is drawn; one month the line draws outside the band keeps the chart.
    def compared(*values, flags=None):
        months = [{"month": f"2025-{i:02d}", "state_value": v, "fns_value": 1000, "ratio": v / 1000, "flags": (flags or {}).get(i, [])}
                  for i, v in enumerate(values, start=1)]
        return pages._compared("Alabama", {"series": {"persons": {"months": months}}}, ["persons"])["by_measure"]["persons"]

    same = compared(1000, 1000, 1000)
    assert same["lead"].startswith("Alabama's count of people is the same as FNA's in every one")
    assert (same["chart"]["drawn"], same["chart"]["note"]) == (False, None)
    # 98.0 and 102.0 percent are on the band's edges, inside it.
    inside = compared(1000, 980, 1020)
    assert inside["lead"].startswith("Alabama's count of people is within 2.0 percent of FNA's in every one")
    assert (inside["chart"]["drawn"], inside["chart"]["note"]) == (False, None)
    outside = compared(1000, 1021, 1000)
    assert (outside["chart"]["drawn"], outside["chart"]["note"]) == (True, "The shaded band is 98 to 102 percent.")
    # A one-month event outside the band is left out of the line, which then lies inside the band:
    # no chart. Beside a month the line draws outside the band, the chart stays, its note naming it.
    event = compared(1000, 100, 1000, flags={2: ["issuance_delayed"]})
    assert (event["chart"]["drawn"], event["chart"]["note"]) == (False, None)
    both = compared(1000, 100, 1030, flags={2: ["issuance_delayed"]})
    assert both["chart"]["drawn"] and both["chart"]["note"].endswith("The line leaves out February 2025, when benefits were issued late.")
    assert pages.ratio_chart_drawn({"2025-01": 0.0, "2025-02": -90.0}, {"2025-02"}) is False
    # The months stay whether or not the chart is drawn: every month both have, for the table.
    assert [r["pct"] for r in same["series"]] == [100.0, 100.0, 100.0]
    assert [r["pct"] for r in inside["series"]] == [100.0, 98.0, 102.0]
    assert pages.ratio_chart_drawn({"2025-01": 0.0, "2025-02": -2.0, "2025-03": 2.0}) is False
    assert pages.ratio_chart_drawn({"2025-01": 0.0, "2025-02": -2.04}) is True
    # In a built section: Alabama's people are within 1.2 percent in every month, its households 4
    # percent above in June 2025.
    charts = _section(site_all()["notes.json"], "ya")["comparison"]["by_measure"]
    assert {m: charts[m]["chart"]["drawn"] for m in charts} == {"persons": False, "households": True}


def test_a_states_notes_answer_the_comparison_first_and_end_on_the_months():
    # Decided 2026-12-04: how the count compares with FNA's, then the rest of the notes, then the
    # months, charted or not. A part with nothing to say is left out.
    notes = site_all()["notes.json"]
    ya, nc = _section(notes, "ya"), _section(notes, "nc")
    assert [(p["key"], p["heading"]) for p in ya["parts"]] == [
        ("comparison", "How it compares with FNA's count"), ("counted", "What is counted and where it comes from"),
        ("standing", "Standing notes"), ("events", "Dated events"), ("latest", "The latest months"),
        ("fetched", "When the files were fetched"), ("months", "Month by month")]
    # The why is printed with the comparison, and is no longer a standing note.
    assert ya["why"] == {"id": "ya-ratio", "text": "ya ratio sentence", "first": True}
    assert "ya-ratio" not in {e["id"] for e in ya["standing"]}
    # North Carolina's applications and closures notes come before the latest months, under the
    # title of their page.
    assert [p["key"] for p in nc["parts"]] == ["comparison", "counted", "standing", "flows", "latest", "fetched", "months"]
    assert nc["parts"][3]["heading"] == nc["links"]["flows"]
    assert ya["title"] == "Notes on Alabama's numbers" == site_all()["states/ya.json"]["page"]["notes_link"]


def test_the_index_of_states_prints_the_state_pages_short_sentence_and_the_home_tables_difference():
    # Decided 2026-12-04: each state's name links to its notes, beside the sentence its page
    # prints after the comparison and the difference the home table prints, the same objects.
    site = site_all()
    ix = site["notes.json"]["index"]
    home = site["national.json"]["home"]
    rows = {r["source_id"]: r for r in home["states"] if r["source_id"]}
    assert [r["anchor"] for r in ix["rows"]] == [s["anchor"] for s in site["notes.json"]["states"]]
    for r in ix["rows"]:
        page = site[f"states/{r['source_id']}.json"]["page"]
        assert r["name"] == page["notes_link"].removeprefix("Notes on ").removesuffix("'s numbers")
        assert r["short"] == page["by_measure"][page["opens_on"]]["comparison"]["short"]
        assert r["difference"] == rows[r["source_id"]]["fna_difference"]
    alabama = ix["rows"][0]
    assert (alabama["difference"]["text"], alabama["short"]) == ("+1.2%", "Alabama's count matches FNA's in every month but October 2025.")
    # Alaska is compared in September 2025, and its cell names its month as the home table's does.
    assert ix["rows"][1]["difference"]["month_label"] == "September 2025"
    # The note under the table is the home table's, but for the first-release point, which the
    # general note above it makes, and says which count the sentences are about.
    assert ix["difference_heading"] == home["difference_heading"]
    assert home["difference_note"].startswith(ix["difference_note"][:200]) and "first release" in home["difference_note"]
    assert "first release" not in ix["difference_note"]
    assert ix["difference_note"].endswith(
        "Each sentence is the one its state's page prints after comparing the state's count of people with FNA's.")
    assert all(r["short_measure"] is None for r in ix["rows"])
    # A state with no section has no row: Georgia's notes would be its page's, and it has none.
    with pytest.raises(PageError, match="no row on the home table"):
        pages.notes_index(site["notes.json"]["states"], [site[f"states/{st}.json"] for st in ALL],
                          {**home, "states": [r for r in home["states"] if r["source_id"] != "yb"]})


def _notes_with(st, **fields):
    notes = {**P_NOTES, st: {**P_NOTES[st], **fields}}
    return _build(_inputs(notes=notes), ALL)["notes.json"]


def _section(notes, st):
    return next(s for s in notes["states"] if s["source_id"] == st)


def test_the_notes_pages_hand_written_figures_are_checked_against_the_series():
    # Alabama is 1.19 percent off FNA in October 2025, so "within 1 percent in every month" stops
    # the build, and "within 1.2 percent" passes.
    with pytest.raises(SiteDataError, match=r"\[ya\] state-notes.yaml ratio_check.persons.*no longer match"):
        _notes_with("ya", ratio_words="Alabama's count is within 1 percent of FNA's in every month.",
                    ratio_check={"persons": [{"upto": 1}]})
    with pytest.raises(SiteDataError, match="every month"):
        _notes_with("ya", ratio_words="Alabama's count is within 2 percent of FNA's in every month.",
                    ratio_check={"persons": [{"within": 2, "share": "most"}]})
    notes = _notes_with("ya", ratio_words="Alabama's count is within 1.2 percent of FNA's in every month.",
                        ratio_check={"persons": [{"upto": 1.2}]})
    # The note on why the counts differ is printed with the comparison, not among the standing notes.
    assert _section(notes, "ya")["why"] == {"id": "ya-ratio", "first": True,
                                            "text": "Alabama's count is within 1.2 percent of FNA's in every month."}
    assert "ya-ratio" not in {e["id"] for e in _section(notes, "ya")["standing"]}
    with pytest.raises(SiteDataError, match="draws no persons_adults"):
        _notes_with("ya", ratio_check={"persons_adults": [{"upto": 1}]})


def test_a_note_another_part_of_the_section_says_can_be_left_out_and_only_one_it_has():
    left_out = _section(_notes_with("ya", notes_omit=["ratio"]), "ya")
    assert left_out["why"] is None and "ya-ratio" not in {e["id"] for e in left_out["standing"]}
    with pytest.raises(SiteDataError, match="notes_omit names notes the section does not have"):
        _notes_with("ya", notes_omit=["series"])


def test_the_break_note_fills_its_figures_from_the_series_and_refuses_a_wrong_direction():
    # One rose 500 to 600 into the break: it lost nothing, so "lost" is refused.
    with pytest.raises(SiteDataError, match="lost persons"):
        _notes_with("yc", break_notes="In September 2025 One lost {left:yc:001:persons} people.")
    with pytest.raises(SiteDataError, match="fell in 2025-09, and it did not"):
        _notes_with("yc", break_notes="In September 2025 the total fell {fell:persons} percent.")
    notes = _notes_with("yc", break_notes="In September 2025 Arizona's total rose {rose:persons} percent, so no change across it is printed.")
    assert [e["text"] for e in _section(notes, "yc")["events"]] == [
        "In September 2025 Arizona's total rose 20.0 percent, so no change across it is printed."]


def test_a_reason_for_the_statewide_figure_needs_a_difference_to_explain():
    notes = _notes_with("ya", statewide_reason="The state's file says why.")
    assert {e["id"]: e["text"] for e in _section(notes, "ya")["standing"]}["ya-statewide"].endswith(" The state's file says why.")
    with pytest.raises(SiteDataError, match="gives a reason"):
        _notes_with("yb", statewide_reason="The state's file says why.")


def test_the_flows_block_links_the_chart_note_to_its_paragraph_and_says_the_waiver(site):
    flows = site["states/nc.json"]["flows"]
    (panel,) = flows["panels"]
    assert (panel["note"], panel["note_anchor"], panel["not_drawn"]) == ("Each week is placed at its last day.", "nc-nc_timeliness-2", None)
    # The waiver ended August 31, 2025; September, October and December count, November does
    # not, so January 2026 is the first month a case could close.
    # The page's first mention of the agency gives its name in full.
    assert flows["intro"] == ("This chart is for North Carolina as a whole, as the state counts it. USDA's Food and Nutrition Administration (FNA) "
                              "publishes no such series monthly by state, so the chart has no FNA line.")
    assert flows["waiver_sentence"] == ("A waiver of SNAP's three-month time limit ended in North Carolina counties on August 31, 2025. "
                                        "Under that limit's clock, January 2026 is the first month a case could close.")
    # A row with no count from June 2025 to the latest month is said once, in the state's notes,
    # not under its month table; each of those months carries it for the table's download.
    nc = _persons(site, "nc")
    assert nc["months_note"] is None and _table_month(nc, "2025-07")["notes"] == []
    assert _table_month(nc, "2025-07")["notes_csv"] == ["No count for Unassigned"]
    standing = {e["id"]: e for e in _section(site["notes.json"], "nc")["standing"]}
    assert (standing["nc-no-count"]["title"], standing["nc-no-count"]["text"]) == (
        "A row with no count", "From June 2025 the Unassigned row has no count.")


CODE_NAMES = sorted(f for f in FLAGS if "_" in f)
NOT_SAID = re.compile(r"\bunits?\b|\bjurisdictions?\b|funding lapse|\bflagged\b|\bnull\b|`|" + "|".join(CODE_NAMES), re.IGNORECASE)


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


def test_adding_the_pages_changes_no_key_the_state_and_unit_files_already_had():
    # build_state's files, copied before add_pages runs on them: add_pages may add `page` and
    # `flows` and must leave every other key as it was. (The files site data wrote before these
    # pages are compared with a build of main by hand; see the PR.)
    import copy

    from snap_panel.site.data import add_pages

    inp = _inputs()
    national = build_national(inp)
    with pytest.MonkeyPatch.context() as mp:
        _with_clauses(mp)
        for st in ALL:
            doc, units = build_state(inp, st, national)
            before, units_before = copy.deepcopy(doc), copy.deepcopy(units)
            add_pages(inp, st, doc, units)
            assert set(doc) - set(before) == {"page", "flows"} and {k: doc[k] for k in before} == before, st
            assert (doc["flows"] is not None) == (st == "nc")
            for key, u in units.items():
                assert set(u) - set(units_before[key]) == {"page"} and {k: u[k] for k in units_before[key]} == units_before[key]


# --- the hand-written notes -------------------------------------------------------------


def _yaml(path):
    import yaml

    return yaml.safe_load(path.read_text())


def test_every_panel_state_has_a_short_sentence_within_its_limits():
    notes = _yaml(commands.NOTES_PATH)
    assert len(notes) == 34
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
        # A sentence rewritten in the new pages' words keeps the figures of the state's hand-written
        # sentences, except a comparison with FNA re-read from the series, which the build checks
        # against it (`ratio_check`).
        figures = set(re.findall(r"\d+(?:\.\d+)?", " ".join(n.get(f) or "" for f in ("source", "ratio", "series"))))
        for field in ("source", "ratio", "series"):
            if n.get(f"{field}_words") and not (field == "ratio" and n.get("ratio_check")):
                assert set(re.findall(r"\d+(?:\.\d+)?", n[f"{field}_words"])) <= figures, (st, field)
        # The line under the state's name, where it is shorter than the source sentence, opens with
        # the same count, has no figure the source sentence lacks, and keeps the pages' words; so
        # does the sentence a row's page says of its source.
        if n.get("subtitle"):
            assert n["subtitle"].split()[0] == n["source"].split()[0] and len(n["subtitle"].split()) <= 30, st
            assert set(re.findall(r"\d+(?:\.\d+)?", n["subtitle"])) <= figures, st
        for field in ("subtitle", "row_source", "row_source_not_places"):
            if n.get(field):
                words.check_words(n[field], f"{st}.{field}")
                assert n[field].endswith(".") and ";" not in n[field], (st, field)
    # The new pages print these in place of a sentence that uses a word they do not.
    for st, n in notes.items():
        for field in ("source", "ratio", "series"):
            text = n.get(f"{field}_words") or n.get(field)
            if text:
                words.check_words(text, f"{st}.{field}")


def test_a_states_word_for_its_rows_is_the_registrys():
    # docs/snap_county_data_inventory.csv's `geography` begins with the word. Maryland's is
    # "jurisdiction", a word the pages do not use; its 24 are county equivalents. Connecticut's
    # is two words, "planning region".
    from snap_panel.registry import load_registry

    geography = {source_id: s.geography for source_id, s in load_registry().items()}
    for st, n in _yaml(commands.NOTES_PATH).items():
        one = pages.row_words(n)["one"]
        first = geography[st].split()[0]
        expected = {"service": "office", "jurisdiction": "county", "planning": "planning region"}.get(first, first)
        assert one == expected, (st, geography[st])


def test_a_states_notes_end_on_what_the_page_of_every_state_holds(site):
    # `/notes/` holds the general notes, a table of the states linking to each one's notes, and
    # the glossary (site/app.js buildNotes, sections every-state, notes-index and terms). The line
    # that closes a state's notes says so, and links the table and the glossary to their places.
    bits = site["notes.json"]["elsewhere"]
    assert "".join(b["text"] for b in bits) == (
        "Notes on the numbers has the notes that apply to every state, a table of the states that links to each one's "
        "notes, and the terms the month tables use.")
    anchors = [b["anchor"] for b in bits if b.get("anchor")]
    assert anchors == ["notes-index", "terms"]
    app = (REPO_ROOT / "site" / "app.js").read_text()
    for a in anchors:
        assert f'{{ id: "{a}" }}' in app, a


def test_the_notes_pages_general_notes_keep_the_rules_of_the_old_ones():
    doc = _yaml(commands.KNOWN_ISSUES_PATH)
    entries = pages.general_notes(doc["notes"])
    assert [e["id"] for e in entries] == ["fna-revisions", "shutdown", "changes", "definitions", "fna-defects", "fna-repeated-month", "dated-month"]
    words.check_words(entries, "known-issues.yaml notes")
    with pytest.raises(PageError, match="exactly"):
        pages.general_notes([{"id": "abc", "title": "T", "text": "Text.", "link": "#"}])
    with pytest.raises(PageError, match="slug"):
        pages.general_notes(entries + entries[:1])


# --- the real panel -----------------------------------------------------------------------

real = pytest.mark.skipif(not (PANEL_DIR / "panel.parquet").exists(), reason="data/panel/panel.parquet not built")


@real
def test_every_real_county_a_tribes_or_aesaps_row_leaves_short_says_so(real_site):
    # Read by eye in the sources: Minnesota's March 2026 sheet prints Mahnomen 242, White Earth
    # Nation 2,192, Mille Lacs Band 78 and Red Lake 3,053.
    minnesota = {r["month"]: r["value"] for r in real_site["units/mn/44.json"]["paths"]["persons"]}
    assert minnesota["2026-03"] == 242
    mahnomen = real_site["units/mn/44.json"]["page"]["by_measure"]["persons"]
    assert mahnomen["headline"]["share"] is None
    assert "Mahnomen County received" not in mahnomen["sentence"] and "White Earth Nation" in mahnomen["sentence"]
    if mahnomen["headline"]["month"] == "2026-03":
        assert "leaves out the 2,192 people" in mahnomen["sentence"]
        assert "three tribes' rows, 5,323 people in March 2026" in real_site["units/mn/3.json"]["page"]["by_measure"]["persons"]["sentence"]
    said = Counter()
    for rel, u in real_site.items():
        if rel.startswith("units/"):
            for bm in u["page"]["by_measure"].values():
                if "This count leaves out" in bm["sentence"]:
                    said[u["source_id"]] += 1
                    assert u["is_place"], rel
    # Persons and households: 67 Alabama counties, 84 Minnesota county rows, 71 Wisconsin counties
    # (Menominee's row is a tribe's own).
    assert said == {"al": 134, "mn": 168, "wi": 142}


@real
def test_the_real_build_covers_every_state_and_unit(real_site):
    states = {rel[7:9]: d for rel, d in real_site.items() if rel.startswith("states/")}
    assert len(states) == 34 and all(d["page"]["opens_on"] == "persons" for d in states.values())
    assert sorted(st for st, d in states.items() if d["flows"]) == ["ca", "la", "nc"]
    assert [len(states[st]["flows"]["panels"]) for st in ("ca", "la", "nc")] == [4, 2, 1]
    for d in states.values():
        for p in (d["flows"] or {"panels": []})["panels"]:
            assert p["note"] and len(p["note"].split()) <= 25 and p["note_anchor"]
    assert all("page" in d for rel, d in real_site.items() if rel.startswith("units/"))
    home = real_site["national.json"]["home"]
    assert len(home["states"]) == 51 and sum(1 for r in home["states"] if r["whose"] == "state") == 34
    # A state with no county data has FNA's count; so has Georgia, whose counties are in the download
    # and which has no page.
    fna = {r["name"]: r for r in home["states"] if r["whose"] == "fna"}
    assert all(r["county_data"] == "state total only" and r["value"] is not None for n, r in fna.items() if n != "Georgia")
    assert fna["Georgia"]["county_data"] == "159 counties' households in the download; no page yet" and fna["Georgia"]["value"]
    # The coverage line counts the 35 states in the download, says 34 have a page, and gives the 35's
    # share of FNA's July 2025 persons, recomputed here from the panel's FNA rows (89.1 percent with
    # Georgia, 85.5 without).
    panel = pl.read_parquet(PANEL_DIR / "panel.parquet")
    fips = set(panel.filter((pl.col("source_id") != FNS) & pl.col("county_fips").is_not_null())["state_fips"].unique().to_list())
    july = panel.filter((pl.col("source_id") == FNS) & (pl.col("measure") == "persons") & (pl.col("month") == "2025-07"))
    share = 100.0 * july.filter(pl.col("state_fips").is_in(list(fips)))["value"].sum() / july["value"].sum()
    paged = 100.0 * july.filter(pl.col("state_fips").is_in(list(fips - {"13"})))["value"].sum() / july["value"].sum()
    assert len(fips) == 35 and f"{share:.0f}" != f"{paged:.0f}"
    assert home["facts"][0] == {"value": "35", "text": "states with county data, 34 of them with a page here"}
    assert home["facts"][-1]["value"] == f"{share:.0f} percent"
    assert "for 34 of the 35 states with county data, in each county or local office" in home["opening"]
    notes = real_site["notes.json"]
    assert len(notes["states"]) == 34 and all(s["counted"] and s["fetched"] and s["comparison"] for s in notes["states"])
    # Every chart note links to a paragraph its state's notes section has.
    for s in notes["states"]:
        anchors = {p["id"] for f in s["flows"] for p in f["paragraphs"]}
        linked = {p["note_anchor"] for p in (states[s["source_id"]]["flows"] or {"panels": []})["panels"]}
        assert linked <= anchors, s["source_id"]
    # Facts from the source notes, not from a build. The rows that are no place, by state:
    off = {st: sorted(r["name"] for r in d["page"]["rows"] if not r["is_place"]) for st, d in states.items()}
    assert off["tx"] == ["Call Center", "State Office"] and off["al"] == ["AESAP"] and off["la"] == ["Other/Virtual Totals"]
    assert off["ia"] == ["DHS"] and off["ct"] == ["Out of State", "Unknown"] and off["vt"] == ["Unknown County"]
    assert off["me"] == ["County Unknown"]
    assert off["ma"] == ["Suppressed Counts"]
    assert len(off["wi"]) == 8 and len(off["mn"]) == 4 and sum(1 for v in off.values() if v) == 14
    assert all(r["label"] for d in states.values() for r in d["page"]["rows"] if not r["is_place"])
    nyc = next(r for r in states["ny"]["page"]["rows"] if r["name"] == "New York City")
    assert nyc["label"] == "covers Bronx County, Kings County, New York County, Queens County and Richmond County"
    maui = next(r for r in states["hi"]["page"]["rows"] if r["name"] == "Maui Branch")
    assert maui["label"] == "covers Kalawao County and Maui County" and maui["is_place"]
    # Alabama breaks in May 2026 and Illinois in July 2025; Montana reads a file per county.
    assert states["al"]["page"]["by_measure"]["households"]["break_month"] == "2026-05"
    assert states["il"]["page"]["by_measure"]["persons"]["break_month"] == "2025-07"
    assert max(len(r["files"]) for r in states["mt"]["page"]["by_measure"]["persons"]["months"]) == 56
    # New York and FNA print the same persons in every month both have; Alabama's households differ once.
    assert states["ny"]["page"]["by_measure"]["persons"]["agreement"]["kind"] == "same"
    assert states["al"]["page"]["by_measure"]["persons"]["agreement"]["kind"] == "same"
    assert states["al"]["page"]["by_measure"]["households"]["agreement"]["kind"] == "within"


@real
def test_every_real_page_that_leads_with_a_doubted_count_says_so_and_no_other_does(real_site):
    # Read in the state's March 2026 sheet: Redwood prints 885 people, against 1,045 in July 2025.
    redwood = real_site["units/mn/64.json"]["page"]["by_measure"]["persons"]
    lincoln = real_site["units/mn/41.json"]["page"]["by_measure"]["persons"]
    if redwood["headline"]["month"] == "2026-03":
        assert redwood["sentence"].startswith(
            "885 people in Redwood County received SNAP in March 2026, 5.8 percent of residents. This figure is in doubt: since September "
            "2025 cases have moved between this county and its neighbors, and the state does not say why. This count leaves out")
        # Lincoln's March 2025 is in the stretch before; Redwood's is in none.
        assert "The figure for March 2025 is in doubt too." in lincoln["sentence"] and "in doubt too" not in redwood["sentence"]
    for name, doc in real_site.items():
        if not name.startswith("units/"):
            continue
        for measure, block in doc["page"]["by_measure"].items():
            if block["headline"]:
                hm = block["headline"]["month"]
                flags = next(r["flags"] for r in doc["paths"][measure] if r["month"] == hm)
                assert ("in doubt:" in block["sentence"]) == ("doubtful_value" in flags), (name, measure)


@real
def test_every_real_states_home_difference_is_its_pages_comparison(real_site):
    home = real_site["national.json"]["home"]
    paged = [r for r in home["states"] if r["source_id"]]
    assert len(paged) == 34
    for r in paged:
        page = real_site[f"states/{r['source_id']}.json"]["page"]
        cmp = page["by_measure"][page["opens_on"]]["comparison"]
        d = r["fna_difference"]
        assert (d["month"], d["pct"], d["difference"]) == (cmp["month"], cmp["difference_pct"], cmp["difference"]), r["name"]
        _the_sentence_says_the_cell(d, cmp)


@real
def test_every_real_states_rows_are_listed_under_one_name_each_and_bare(real_site):
    # Kept: Virginia's Fairfax, Franklin and Richmond counties, Maryland's Baltimore County and
    # Missouri's St. Louis County, each beside a city of the same name, and Virginia's James City
    # and Charles City counties, whose bare names would read as cities.
    assert _listed_names_are_one_each_and_bare(real_site) == 7
    # Search still finds a county by its full name.
    entries = {(e.get("state"), e["name"]) for e in real_site["search.json"]["entries"] if e["kind"] == "unit"}
    assert ("Indiana", "Marion County") in entries


@real
def test_no_compared_view_of_the_real_build_spans_a_break(real_site):
    # Alabama breaks in May 2026 and Illinois in July 2025: every one of their rows is indexed
    # from the break month, and no index anywhere holds a value from two series.
    spans = 0
    for rel, d in real_site.items():
        if not rel.startswith("units/"):
            continue
        for measure, bm in d["page"]["by_measure"].items():
            ix = bm["index"]
            if not ix:
                continue
            segment = {p["month"]: p["segment"] for p in d["paths"][measure]}
            assert len({segment[m] for m, v in zip(ix["months"], ix["unit"]) if v is not None}) == 1, (rel, measure)
            if rel[6:8] in ("al", "il"):
                assert ix["base_month"] == {"al": "2026-05", "il": "2025-07"}[rel[6:8]], (rel, measure)
                spans += 1
    assert spans == 68 * 2 + 55 * 2  # Alabama's 68 rows and Illinois's 55, people and households


@real
def test_every_event_month_a_real_compared_view_draws_is_marked(real_site):
    # Ohio's 344 views draw October 2025 at about a tenth of the base, Florida's 268 draw
    # November and December 2024, Wisconsin's 160 draw August 2026 and Kansas's 420 (105 rows,
    # four measures) draw June 2023, May 2025 and July 2025, twenty of Tennessee's 95 counties draw
    # June 2023 in two measures, and eight of New Jersey's 21 draw July 2025 in four. Each has the count chart's sentence over its own months,
    # each event month is named on its row of the view's table, the shutdown month included,
    # and a point the count chart labels is labeled here.
    # California's 116 views (58 counties, two measures) also say where the state's line has no
    # point in a month the county's has (April and June 2025, a county's row left out as a copy),
    # and no other state's view does.
    noted, labeled, gapped = {}, {}, {}
    for rel, d in real_site.items():
        if not rel.startswith("units/"):
            continue
        for measure, bm in d["page"]["by_measure"].items():
            ix = bm["index"]
            if not ix:
                continue
            events = {p["month"]: set(p["flags"]) & set(pages.BAD_END_FLAGS) for p in d["paths"][measure]}
            drawn = [m for m, v in zip(ix["months"], ix["unit"]) if v is not None]
            assert sorted(ix["month_notes"]) == [m for m in drawn if events[m]], (rel, measure)
            said = [m for m in drawn if events[m] - {"shutdown_nov2025"}]
            gap = [m for m, u, v in zip(ix["months"], ix["unit"], ix["state"]) if u is not None and v is None]
            assert bool(ix["note"]) == bool(said or gap), (rel, measure)
            assert ("line is not drawn" in (ix["note"] or "")) == bool(gap), (rel, measure)
            gapped[rel[6:8]] = gapped.get(rel[6:8], 0) + bool(gap)
            assert ix["point_labels"] == [label for label in bm["chart"]["point_labels"] if label["month"] in drawn], (rel, measure)
            noted[rel[6:8]] = noted.get(rel[6:8], 0) + len(said)
            labeled[rel[6:8]] = labeled.get(rel[6:8], 0) + len(ix["point_labels"])
    assert {st: n for st, n in noted.items() if n} == {"fl": 268 * 2, "oh": 344, "wi": 160, "ks": 105 * 4 * 3, "tn": 20 * 2, "nj": 8 * 4}
    assert {st: n for st, n in labeled.items() if n} == {"oh": 344}
    assert {st: n for st, n in gapped.items() if n} == {"ca": 116}
    cuyahoga = real_site["units/oh/cuyahoga.json"]["page"]["by_measure"]["persons"]["index"]
    at = cuyahoga["months"].index("2025-10")
    assert cuyahoga["unit"][at] == pytest.approx(11.6, abs=0.05) and cuyahoga["point_labels"][0]["month"] == "2025-10"


@real
def test_no_change_in_the_real_files_is_null_without_a_stated_reason(real_site):
    # A row's own change, the state's and FNA's each have a reason field beside them. A unit
    # file's copy of its state's change has its reason on that month of the state's file, and
    # the country's change, in a state's or a unit's file, on that month of national.json's
    # path, as dictionary.json says of each.
    fields = real_site["dictionary.json"]["fields"]
    assert "`series.<measure>.months`" in fields["state_change_reason"] and "national.json's `path`" in fields["national_change_pct"]
    assert {"fns_change_pct", "fns_change_reason"} <= set(fields)
    country = {r["month"]: r for r in real_site["national.json"]["path"]}
    assert all((r["change_pct"] is None) == (r["change_reason"] is not None) for r in country.values())
    nulls = dict.fromkeys(("state", "fns", "fns_unpublished", "own", "state_copy", "national"), 0)

    def national(row, where, unit_measure=None):
        # The country's change in persons: null in a unit file's other measures, and where the
        # country's path has no such month or gives a reason for it.
        if unit_measure not in (None, "persons"):
            assert row["national_change_pct"] is None, where
        elif row["national_change_pct"] is None:
            assert row["month"] not in country or country[row["month"]]["change_reason"], where
            nulls["national"] += 1

    for rel, d in real_site.items():
        if rel.startswith("states/"):
            h = d["headline"]
            assert (h["state_change_pct"] is None) == (h["state_change_reason"] is not None), rel
            assert (h["fns_change_pct"] is None) == (h["fns_change_reason"] is not None), rel
            for measure, series in d["series"].items():
                for r in series["months"]:
                    where = (rel, measure, r["month"])
                    assert (r["state_change_pct"] is None) == (r["state_change_reason"] is not None), where
                    assert (r["fns_change_pct"] is None) == (r["fns_change_reason"] is not None), where
                    nulls["state"] += r["state_change_pct"] is None
                    nulls["fns"] += r["fns_change_pct"] is None
                    nulls["fns_unpublished"] += r["fns_change_reason"] == f"FNA publishes no monthly count of {words.MEASURE_WORDS[measure]['noun']} by state"
                    national(r, where)
        elif rel.startswith("units/"):
            series = real_site[f"states/{rel[6:8]}.json"]["series"]
            for measure, path in d["paths"].items():
                state = {r["month"]: r for r in series[measure]["months"]}
                for p in path:
                    where = (rel, measure, p["month"])
                    assert (p["change_pct"] is None) == (p["change_reason"] is not None), where
                    if p["state_change_pct"] is None:
                        assert state[p["month"]]["state_change_reason"], where
                        nulls["state_copy"] += 1
                    nulls["own"] += p["change_pct"] is None
                    national(p, where, measure)
    # Illinois's 30 months before July 2025 are measured from July 2025, the later month, and
    # the reason names the break between them.
    earlier = [r for r in real_site["states/il.json"]["series"]["persons"]["months"] if r["month"] < "2025-07"]
    assert len(earlier) == 30 and all("July 2025" in r["state_change_reason"] for r in earlier)
    # Every kind is met in the build, and a measure FNA does not publish says so in every month.
    assert all(nulls.values()), nulls
    assert nulls["fns_unpublished"] == sum(len(d["series"][m]["months"]) for rel, d in real_site.items() if rel.startswith("states/")
                                          for m in d["series"] if m not in ("persons", "households"))


@real
def test_the_real_state_pages_keep_one_rows_facts_and_whole_state_dashes_off_the_first_view(real_site):
    states = {rel[7:9]: d["page"] for rel, d in real_site.items() if rel.startswith("states/")}
    # No month's cell says a thing about one row of several, but for how a row in the sum was read
    # (pages.READ_FACTS_KEPT), and none says how some rows are computed.
    read = tuple(words.flag_phrase(f) for f in pages.READ_FACTS_KEPT)
    for st, page in states.items():
        for measure, bm in page["by_measure"].items():
            said = [n for r in bm["months"] for n in r["notes"] if not n.startswith(read)] + [bm["months_note"] or ""]
            assert not [n for n in said if re.search(r"\(1 of \d", n) or ("Computed" in n and " of " in n)], (st, measure)
    # North Carolina marks each of the nine months a county's sheet names the month before, and
    # Indiana says a month was read from a later report beside the file it was read from.
    mislabeled = words.flag_phrase("reportmonth_mismatch")
    assert sum(1 for r in states["nc"]["by_measure"]["persons"]["months"] if any(n.startswith(mislabeled) for n in r["notes"])) == 9
    december = next(r for r in states["in"]["by_measure"]["persons"]["months"] if r["month"] == "2025-12")
    assert december["notes"] == ["Read from a later report's prior-month column (1 of 92 counties)", "No county report for this month is on file"]
    # Ohio's rebuilt Defiance and Paulding row and Connecticut's Unknown row: each kept for the
    # table's download.
    oh = next(r for r in states["oh"]["by_measure"]["persons"]["months"] if r["month"] == "2026-09")
    assert "Computed from figures the source prints (1 of 86 rows)" in oh["notes_csv"] and not [n for n in oh["notes"] if "Computed" in n]
    # Connecticut's Unknown row is withheld in 30 months: one row's fact, in no cell and not in the
    # table's note. The note under the month table says only what most rows share in every month.
    ct = states["ct"]["by_measure"]["persons"]
    assert sum(1 for r in ct["months"] if "Withheld by the source (1 of 11 rows)" in r.get("notes_csv", [])) == 30
    assert not [n for r in ct["months"] for n in r["notes"] if n.startswith("Withheld by the source")]
    assert ct["months_note"] == "In every month here, 5 to 9 of Connecticut's 10 rows with a count leave out counts the source withheld."
    # Texas's State Office row is said in its notes section, not under its month table.
    assert states["tx"]["by_measure"]["persons"]["months_note"] is None
    tx = next(s for s in real_site["notes.json"]["states"] if s["source_id"] == "tx")
    assert {e["id"]: e["text"] for e in tx["standing"]}["tx-no-count"] == "From September 2025 the State Office row has no count."
    # A change no row can print is no column. Alabama: every row's July 2025 is on the far side of
    # its May 2026 break. Oregon's series starts in August 2025, and its count and Ohio's are for
    # November 2026, a year after the shutdown month. No map stands in for Alabama's, and no sentence.
    al, orr, oh = (states[st]["by_measure"]["persons"] for st in ("al", "or", "oh"))
    assert al["change_columns"] == [] and al["map"] == {"drawn": False, "change_key": None}
    assert al["rows_caption"] == ("Counts are for July 2026. No change from July 2025 is printed because the two months are on either "
                                  "side of the May 2026 break.")
    shutdown = ("No change from November 2025 is printed because November 2025 is the government shutdown month, "
                "when November's benefits were delayed in many states.")
    assert orr["change_columns"] == []
    assert orr["rows_caption"] == (f"Counts are for November 2026. {shutdown} "
                                   "No change from July 2025 is printed because there is no count for July 2025.")
    assert oh["change_columns"] == [{"key": "change_july_pct", "label": "From July 2025"}]
    assert oh["rows_caption"] == f"Counts are for November 2026. Changes are from July 2025. {shutdown}"
    # Texas's November 2025 is the shutdown month in every row with a count in November 2026; the
    # State Office row, with no count since September 2025, has no change to print either way.
    tx = states["tx"]["by_measure"]["persons"]
    if tx["headline"]["month"] == "2026-11":
        assert tx["change_columns"] == [{"key": "change_july_pct", "label": "From July 2025"}]
        assert tx["rows_caption"] == ("Counts are for November 2026. Changes are from July 2025. No change from November 2025 is "
                                      "printed because November 2025 is the government shutdown month, when November's benefits were delayed "
                                      "in many states. "
                                      "A dash means the row has no complete count in one of the two months.")
    # No table of rows in any state has a column in which every cell is a dash.
    for st, page in states.items():
        for measure, bm in page["by_measure"].items():
            for c in bm["change_columns"]:
                assert any(r[c["key"]] is not None for r in bm["rows"]), (st, measure, c)
    # The line under a state's name is 30 words at most and says nothing of a map; six states' is
    # shorter than their source sentence, which the notes keep.
    assert all(len(p["subtitle"].split()) <= 30 and "map" not in p["subtitle"] for p in states.values())
    assert sorted(st for st, p in states.items() if p["subtitle"] != p["source_sentence"]) == ["ct", "fl", "il", "mn", "va", "wi"]
    assert states["fl"]["subtitle"] == "67 counties, from the Department of Children and Families' monthly caseload workbook."
    assert states["wi"]["subtitle"] == "72 counties and eight tribes, from the Department of Health Services' FoodShare workbooks."
    fl = next(s for s in real_site["notes.json"]["states"] if s["source_id"] == "fl")
    assert "A 68th code, 99, which the source does not explain" in fl["counted"]
    # Every row's page says its source in one sentence, read here from four states' pages.
    assert all(p["row_source"] for p in states.values())
    assert states["az"]["row_source"] == "From the Department of Economic Security's monthly statistical bulletin."
    # Massachusetts's is true of its counties and of its Suppressed Counts row, which is no sum of ZIP-code rows.
    assert states["ma"]["row_source"] == "From the Department of Transitional Assistance's monthly caseload report."
    assert states["il"]["row_source"] == "From the Department of Human Services' monthly pages by servicing office."
    assert states["tx"]["row_source"] == "From the Health and Human Services Commission's workbooks to August 2025 and its dashboard since."
    assert states["mo"]["row_source"] == "From the Family Support Division's monthly management report."
    assert real_site["units/az/04013.json"]["page"]["source_sentence"] == states["az"]["row_source"]
    # Connecticut's Unknown and Out of State rows are the dataset's own rows, not sums of towns,
    # and the Unknown row, with no count in any month, names its one file once as the others do.
    for uid in ("unknown", "out_of_state"):
        assert "towns" not in real_site[f"units/ct/{uid}.json"]["page"]["source_sentence"], uid
    assert real_site["units/ct/unknown.json"]["page"]["files_once"]["paths"] == real_site["units/ct/09110.json"]["page"]["files_once"]["paths"]


def _undirected_events(built: dict) -> list[tuple[str, str]]:
    """The notes page's event entries that say "jump or dip" in a month the state's series
    decides: the flag is on every row of the state that month in each measure that carries it,
    and each such measure's state count is above both months beside it, or each below both."""
    out = []
    for section in built["notes.json"]["states"]:
        st = section["source_id"]
        units = [d for rel, d in built.items() if rel.startswith(f"units/{st}/")]
        series = built[f"states/{st}.json"]["series"]
        for e in section["events"]:
            if "jump or dip" not in e["title"] + e["text"]:
                continue
            for m in e["months"]:
                said = set()
                for measure, ser in series.items():
                    rows = [r for d in units for r in d["paths"].get(measure, []) if r["month"] == m and (r["value"] is not None or r["flags"])]
                    carry = [r for r in rows if "unexplained_spike" in r["flags"]]
                    if not carry:
                        continue
                    if len(carry) < len(rows):
                        said.add(words.JUMP_OR_DIP)
                        continue
                    said.add(words.directed(words.JUMP_OR_DIP, [m], {r["month"]: r["state_value"] for r in ser["months"]}))
                if len(said) == 1 and words.JUMP_OR_DIP not in said:
                    out.append((st, e["id"]))
    return out


@real
def test_a_states_page_says_whether_its_unexplained_month_is_a_jump_or_a_dip(real_site):
    # Wisconsin's August 2026 is above the months beside it in every measure and Kansas's June
    # 2023, May 2025 and July 2025 below them: each state's chart note, month table and reasons
    # for a dash say which, the chart note in the plural for Kansas's three.
    # The dictionary and the glossary keep both words.
    for st, month, word, other in (("wi", "2026-08", "jump", "dip"), ("ks", "2025-07", "dip", "jump")):
        for measure, bm in real_site[f"states/{st}.json"]["page"]["by_measure"].items():
            said = [bm["chart"]["note"] or "", *_table_month(bm, month)["notes"], *(c["reason"] or "" for c in bm["headline"]["changes"])]
            spike = [s for s in said if "one-month" in s]
            assert spike and all(re.search(f"one-month {word}s? the source", s) for s in spike), (st, measure, said)
            assert not any(other in s for s in spike), (st, measure, spike)
    # Both months are on every row of their state, so every county's page says the state's word
    # and names the state, since some counties went the other way (Lane County, Kansas rose in
    # July 2025): the chart notes, the compared view's, the month notes, the reasons for a dash.
    for st, name, month, word, other in (("wi", "Wisconsin", "2026-08", "jump", "dip"), ("ks", "Kansas", "2025-07", "dip", "jump")):
        units = [d["page"] for rel, d in real_site.items() if rel.startswith(f"units/{st}/")]
        said = [s for u in units for bm in u["by_measure"].values()
                for s in [(bm["chart"] or {}).get("note") or "", (bm["index"] or {}).get("note") or "",
                          *bm["month_notes"].get(month, []), *(bm["index"] or {}).get("month_notes", {}).get(month, []),
                          *(c["reason"] or "" for c in (bm["headline"] or {}).get("changes", [])),
                          *(c["reason"] or "" for c in (bm["headline"] or {}).get("state_changes", []))] if "one-month" in s]
        assert len(units) > 70 and said and all(re.search(f"one-month {word}s? in {name}'s count that the source", s) for s in said), st
        assert not any(other in s for s in said), st
        # And each row's file gives the same reason beside a null change (site/data.py).
        reasons = {r["change_reason"] for rel, d in real_site.items() if rel.startswith(f"units/{st}/")
                   for path in d["paths"].values() for r in path if "one-month" in (r["change_reason"] or "")}
        assert reasons and all(f"one-month {word} in {name}'s count that the source" in r for r in reasons), (st, reasons)
    # Kansas's three months, June 2023, May 2025 and July 2025 (decided 2026-12-04), are said
    # together, in the plural, in both of a chart's views.
    dips = "June 2023, May 2025 and July 2025 are one-month dips in Kansas's count that the source does not explain."
    lane = real_site["units/ks/20101.json"]["page"]["by_measure"]["persons"]
    assert lane["chart"]["note"] == f"Lane County's line is not drawn in the eight months with no published count. {dips}"
    assert lane["chart"]["note_since_2023"] == f"Lane County's line is not drawn in the five months with no published count. {dips}"
    # The notes page says each state's word too, in the entry's text and its title.
    notes = {s["source_id"]: s for s in real_site["notes.json"]["states"]}
    (event,) = [e for e in notes["wi"]["events"] if e["id"] == "wi-unexplained-spike"]
    # The title says the word; Wisconsin's text is its own sentence (event_words), which rose and fell back.
    assert "rose in August 2026" in event["text"] and "dip" not in event["text"], event
    assert event["title"].startswith("A one-month jump the source does not explain, "), event
    (event,) = [e for e in notes["ks"]["events"] if e["id"] == "ks-unexplained-spike"]
    assert event["text"].startswith("In each of the three, all or nearly all of the counties with a thousand or more people fell into the month and rose out of it."), event
    assert event["title"] == "One-month dips the source does not explain, June 2023, May 2025 and July 2025", event
    assert notes["ks"]["comparison"]["by_measure"]["persons"]["chart"]["note"] == (
        "The shaded band is 98 to 102 percent. The line leaves out June 2023, May 2025 and July 2025, one-month dips the "
        "source does not explain.")
    assert _undirected_events(real_site) == []
    assert real_site["dictionary.json"]["flags"]["unexplained_spike"]["gloss"].startswith("A one-month jump or dip")


@real
def test_a_month_no_archived_file_holds_is_said_apart_from_one_the_source_did_not_print(real_site):
    # Vermont's 25 months and Indiana's missing county reports cite no file: no archived file holds
    # them, whether or not the source published them. Kansas's eight months cite the reports that stop short.
    vt, ks = real_site["states/vt.json"], real_site["states/ks.json"]
    no_file = "No file in the archive has Vermont's count for this month"
    vt_months = {r["month"]: r for r in vt["page"]["by_measure"]["persons"]["months"]}
    assert vt_months["2025-10"]["notes"] == [no_file] and no_file in vt_months["2023-05"]["notes"]
    assert not any("No count published" in n for r in vt_months.values() for n in r["notes"])
    assert vt["page"]["by_measure"]["persons"]["headline"]["note"] == "A dash is printed because no file in the archive has the count for October 2025."
    assert {r["month"]: r["state_change_reason"] for r in vt["series"]["persons"]["months"]}["2025-10"] == (
        "no file in the archive has the count for October 2025")
    assert vt["page"]["by_measure"]["persons"]["chart"]["note"].startswith("Vermont's line is not drawn in the 25 months with no archived county report.")
    assert "note_since_2023" not in vt["page"]["by_measure"]["persons"]["chart"]
    ks_months = {r["month"]: r for r in ks["page"]["by_measure"]["persons"]["months"]}
    assert ks_months["2021-04"]["notes"] == ["No count published"]
    # Each of Kansas's two views counts its own gaps: all eight, or the five from 2023.
    ks_chart = ks["page"]["by_measure"]["persons"]["chart"]
    assert ks_chart["note"].startswith("Kansas's line is not drawn in the eight months with no published count.")
    assert ks_chart["note_since_2023"].startswith("Kansas's line is not drawn in the five months with no published count.")
    hi_chart = real_site["states/hi.json"]["page"]["by_measure"]["persons"]["chart"]
    assert hi_chart["note"].startswith("Hawaii's line is not drawn in the three months with no published count.")
    assert hi_chart["note_since_2023"].startswith("Hawaii's line is not drawn in the month with no published count.")
    # Indiana's statewide report is archived in every month; what is missing is county reports.
    in_note = real_site["states/in.json"]["page"]["by_measure"]["persons"]["chart"]["note"]
    assert in_note.startswith("Indiana's line is not drawn in 18 months. Of these, eight have no archived county report and in ten not every county has a count.")
    # A row's page and its file say the same.
    chittenden = real_site["units/vt/50007.json"]
    bm = chittenden["page"]["by_measure"]["persons"]
    assert bm["month_notes"]["2025-10"] == ["No file in the archive has Chittenden County's count for this month"]
    assert bm["chart"]["note"] == "Chittenden County's line is not drawn in the 25 months with no archived county report."
    reason = "no file in the archive has the count for October 2025"
    assert [c["reason"] for c in bm["headline"]["changes"]][0] == reason
    assert {r["month"]: r["change_reason"] for r in chittenden["paths"]["persons"]}["2025-10"] == reason
    assert real_site["units/ks/20101.json"]["page"]["by_measure"]["persons"]["month_notes"]["2021-04"] == ["No count published"]
    indiana = [d["page"]["by_measure"]["persons"]["month_notes"] for rel, d in real_site.items() if rel.startswith("units/in/")]
    said = [n for notes in indiana for ns in notes.values() for n in ns]
    assert any(n.startswith("No file in the archive has ") for n in said) and "No count published" not in said
    # The home table says how many months of the span have a state count where some have none.
    home = {r["name"]: (r["held"], r["held_count"]) for r in real_site["national.json"]["home"]["states"]}
    assert home["Vermont"] == ("April 2023 to October 2026", "18 of 43 months")
    assert home["Kansas"][1] == "78 of 86 months" and home["Hawaii"][1] == "81 of 84 months"
    assert home["Indiana"] == ("November 2023 to August 2026", "every county in 16 of 34")
    assert home["Ohio"][1] is None and home["Texas"][1] is None
    # Every unit's name fits the gap note.
    assert max(len(d["page"]["title"].split()) for rel, d in real_site.items() if rel.startswith("units/")) <= pages.GAP_NAME_WORDS


@real
def test_massachusetts_counties_say_once_that_they_leave_out_what_the_source_withheld(real_site):
    # Each county leaves out the counts the source withheld; the Suppressed Counts row holds them,
    # so the state's count leaves out none and its table says nothing of them.
    for measure, bm in real_site["states/ma.json"]["page"]["by_measure"].items():
        assert "withheld" not in (bm["months_note"] or ""), measure
        assert not any("withheld" in n for r in bm["months"] for n in r["notes"]), measure
        # The table's CSV keeps it for every month with a count, with how many rows carry it.
        assert all("Leaves out counts the source withheld (14 of 15 rows)" in r["notes_csv"] for r in bm["months"] if r["state_value"] is not None), measure
    suffolk = real_site["units/ma/25025.json"]["page"]["by_measure"]["persons"]
    assert suffolk["months_note"] == "Each of Suffolk County's counts here leaves out counts the source withheld."
    assert suffolk["months_once"] == ["Leaves out counts the source withheld"]
    assert not any("withheld" in n for ns in suffolk["month_notes"].values() for n in ns)
    row = real_site["units/ma/suppressed.json"]["page"]
    assert row["label"].startswith("Not a county; the report's statewide total of the ZIP-code counts it withholds, which it does not give by county.")
    assert "more households than people" in row["label"] and "how many cells are withheld" in row["label"]
    assert row["by_measure"]["persons"]["months_note"] is None


@real
def test_no_row_of_the_real_build_is_named_in_capitals(real_site):
    # Five sources spell their rows in capitals. A row that is one whole county is named by the
    # Census; any other is put in title case. The search entry and the row's own page agree.
    named = {(st, r["source_unit_id"]): r["name"] for rel, d in real_site.items() if rel.startswith("states/")
             for st in [rel[7:9]] for r in d["page"]["rows"]}
    assert {k: named[k] for k in [("co", "co:08001"), ("mn", "mn:37"), ("mn", "mn:88"), ("mn", "mn:74"), ("mo", "mo:29001"),
                                  ("mo", "mo:not_available"), ("nj", "nj:34003"), ("ms", "ms:10"), ("il", "il:cook")]} == {
        ("co", "co:08001"): "Adams County",          # ADAMS
        ("mn", "mn:37"): "Lac qui Parle County",     # LAC QUI PARLE
        ("mn", "mn:88"): "Mille-Lacs-Band Tribe",    # MILLE-LACS-BAND TRIBE, no county
        ("mn", "mn:74"): "MNPrairie",                # MNPRAIRIE, three counties
        ("mo", "mo:29001"): "Adair County",          # ADAIR
        ("mo", "mo:not_available"): "Not Available",  # NOT AVAILABLE
        ("nj", "nj:34003"): "Bergen County",         # BERGEN
        ("ms", "ms:10"): "Adams County",             # ADAMS COUNTY DHS
        ("il", "il:cook"): "Cook County",            # COOK COUNTY
    }
    caps = sorted(n for n in named.values() if n and re.search(r"[A-Z]{2,}[a-z]*\s+[A-Z]{2,}|^[A-Z]{3,}$", n))
    assert caps == ["AESAP", "DHS", "WPHS"]  # acronyms: Alabama's project, Iowa's department row, Minnesota's agency
    search = {e["source_unit_id"]: e["name"] for e in real_site["search.json"]["entries"] if e["kind"] == "unit"}
    assert search["co:08001"] == "Adams County" and search["mn:88"] == "Mille-Lacs-Band Tribe"
    assert real_site["units/co/08001.json"]["page"]["title"] == "Adams County"


def test_a_row_in_capitals_that_shares_its_county_keeps_its_own_name():
    # Colorado's NORTH OFFICE has Mu County as its county, and the South office serves Mu County
    # too: the county's name is not the North office's, whose count is part of the county's. Alpha
    # County's one row, printed ONE COUNTY, takes the county's name.
    names = {"ye:a": "NORTH OFFICE", "ye:b": "SOUTH OFFICE", "ya:001": "ONE COUNTY", "ya:003": "Three County", "ya:900": "SPECIALTY",
             "ya:state": "Alabama total"}
    inp = _inputs()
    site = _build(_inputs(unit_names={**inp.unit_names, **names}), ["ya", "ye"])
    assert {r["source_unit_id"]: r["name"] for r in site["states/ye.json"]["page"]["rows"]} == {"ye:a": "North Office", "ye:b": "South Office"}
    assert {r["source_unit_id"]: r["name"] for r in site["states/ya.json"]["page"]["rows"]} == {
        "ya:001": "Alpha County", "ya:003": "Three County", "ya:900": "Specialty"}


def test_a_name_in_capitals_is_put_in_title_case_or_named_by_its_county():
    from snap_panel.site.words import page_name
    assert page_name("ADAMS", "Adams County") == "Adams County"
    assert page_name("HINDS COUNTY DHS 250+251+252", "Hinds County") == "Hinds County"
    assert page_name("LAKE OF THE WOODS", None) == "Lake of the Woods"
    assert page_name("DISTRICT II OFFICE", None) == "District II Office"
    assert page_name("MILLE-LACS-BAND TRIBE", None) == "Mille-Lacs-Band Tribe"
    assert page_name("AESAP", None) == "AESAP"
    # A name the source prints in mixed case is its own, whatever the county is called.
    assert page_name("New York City", None) == "New York City" and page_name("St. Louis City", "St. Louis city") == "St. Louis City"
    assert page_name(None, "Adams County") is None and page_name("061", None) == "061"


def _oh_combined(derived_months: list[str], months: list[str]) -> pl.DataFrame:
    return pl.DataFrame({"source_unit_id": "oh:def_paulding", "source_id": "oh", "month": [m for m in months for _ in (0, 1)],
                         "measure": ["persons", "households"] * len(months),
                         "flags": [["derived", "issuance_month"] if m in derived_months else ["issuance_month"] for m in months for _ in (0, 1)]})


def test_a_name_history_the_panel_no_longer_bears_out_stops_the_build():
    # Ohio's note says Defiance and Paulding are printed apart and added back from September 2026; the
    # build holds that to the panel's `derived` flags on oh:def_paulding, month by month.
    from snap_panel.site.data import SiteDataError, check_name_history
    months = ["2026-07", "2026-08", "2026-09", "2026-10"]
    check_name_history(_oh_combined(["2026-09", "2026-10"], months), "oh")
    check_name_history(_oh_combined(["2026-09", "2026-10"], months), "il")  # another state's build does not look
    # Ohio prints one row again in October: the latest month is not derived.
    with pytest.raises(SiteDataError, match=r"NAME_HISTORY says oh:def_paulding .* months that differ: \['2026-10'\]"):
        check_name_history(_oh_combined(["2026-09"], months), "oh")
    # The split came a month earlier than the note says.
    with pytest.raises(SiteDataError, match=r"months that differ: \['2026-08'\]"):
        check_name_history(_oh_combined(["2026-08", "2026-09", "2026-10"], months), "oh")
    # Only one of a month's rows is derived.
    half = _oh_combined(["2026-09", "2026-10"], months).with_row_index().with_columns(
        pl.when(pl.col("index") == 7).then(pl.lit(["issuance_month"])).otherwise(pl.col("flags")).alias("flags")).drop("index")
    with pytest.raises(SiteDataError, match=r"months that differ: \['2026-10'\]"):
        check_name_history(half, "oh")
    # A panel that ends before the split.
    with pytest.raises(SiteDataError, match="latest month 2026-08"):
        check_name_history(_oh_combined([], months[:2]), "oh")


def test_a_build_whose_panel_does_not_bear_out_a_name_history_stops(monkeypatch):
    # build_state holds words.NAME_HISTORY to the panel (data.check_name_history), as it does Ohio's
    # oh:def_paulding in the real build. Here the fixture's ye:a stands in for it: a history saying
    # the row is built from rows printed apart from June 2025 stops the build while its rows carry
    # no `derived`, and passes once every row from June 2025 on carries it and none before.
    import dataclasses
    monkeypatch.setitem(words.NAME_HISTORY, "ye:a", ("2025-06", "for a row printed apart since June 2025"))
    with pytest.raises(SiteDataError, match=r"\[ye\] site/words.py NAME_HISTORY says ye:a .* months that differ: \['2025-06'"):
        _build(_inputs(), ["ye"])
    inp = _inputs()
    since = (pl.col("source_unit_id") == "ye:a") & (pl.col("month") >= "2025-06")
    derived = inp.panel.with_columns(pl.when(since).then(pl.col("flags").list.concat(pl.lit(["derived"]))).otherwise(pl.col("flags")).alias("flags"))
    _build(dataclasses.replace(inp, panel=derived), ["ye"])
    early = inp.panel.with_columns(pl.when((pl.col("source_unit_id") == "ye:a") & (pl.col("month") >= "2025-05"))
                                   .then(pl.col("flags").list.concat(pl.lit(["derived"]))).otherwise(pl.col("flags")).alias("flags"))
    with pytest.raises(SiteDataError, match=r"months that differ: \['2025-05'\]"):
        _build(dataclasses.replace(inp, panel=early), ["ye"])


@real
def test_ohios_notes_say_what_its_reports_printed_for_defiance_and_paulding(real_site):
    notes = {e["id"]: e for e in _section(real_site["notes.json"], "oh")["standing"]}
    assert notes["oh-names"]["text"] == OHIO_NAMES


@real
def test_no_sentence_of_the_real_build_carries_a_code_name_or_a_banned_word(real_site):
    bad = [(where + path, text) for where, block in _new_blocks(real_site) for path, text in _strings(block) if NOT_SAID.search(text)]
    assert bad == []


@real
def test_a_states_residents_count_each_county_once_and_match_the_census_where_its_rows_cover_it(real_site):
    # The share's denominator against the Census's own county figures: never more than the
    # state's counties hold, and equal to them where the state's rows cover every county.
    inp = commands.load_inputs()
    pop = inp.popest.filter((pl.col("year") == 2025) & (pl.col("measure") == "population"))
    whole = 0
    for rel, d in real_site.items():
        if not rel.startswith("states/"):
            continue
        share = d["page"]["by_measure"]["persons"]["headline"]["share"]
        if share is None:
            continue
        said = int(re.search(r"([\d,]+) residents", share["label"]).group(1).replace(",", ""))
        counties = pop.filter(pl.col("county_fips").str.starts_with(d["state_fips"]))
        covered = {c for u in d["units"] if u["is_place"] for c in pages.counties_of(u)}
        assert said <= counties["value"].sum(), d["source_id"]
        assert said == counties.filter(pl.col("county_fips").is_in(list(covered)))["value"].sum(), d["source_id"]
        if covered == set(counties["county_fips"]):
            assert said == counties["value"].sum(), d["source_id"]
            whole += 1
    assert whole >= 20
    # Illinois's offices share Kane and Madison counties: each is counted once.
    il = real_site["states/il.json"]["page"]
    assert {r["source_unit_id"] for r in il["rows"] if r["shares"]} == {"il:053", "il:114", "il:065", "il:115"}


def test_a_table_read_from_the_same_file_in_every_month_says_so_once():
    # Colorado's two offices are read from one file in every month: the table's note names it once,
    # with its fetch date, on the state's page and on each office's, and the page prints no column
    # that would repeat the link on every row.
    one = "data/raw/ye/2026-10-05/all.csv"
    base = _inputs()
    fetches = {**P_FETCHES, "ye": [{"url": "https://ye.example/all.csv", "fetched_at": "2026-10-05T12:00:00+00:00",
                                    "fetch_date": "2026-10-05", "path": one, "stored": True}]}
    archive = {**base.archive_paths, **{f"sha-{u}-{m}": [one] for u in ("ye:a", "ye:b") for m in MONTHS}}
    built = _build(_inputs(archive_paths=archive, fetches=fetches), ["ye"])
    said = {"text": "Every month's counts in this table were read from all.csv, fetched on October 5, 2026.", "paths": [one]}
    assert built["states/ye.json"]["page"]["by_measure"]["persons"]["files_once"] == said
    assert built["units/ye/a.json"]["page"]["files_once"] == said
    # One month of the South Office with no file in the archive: its own table cannot say "every
    # month", and keeps its column.
    del archive["sha-ye:b-2025-08"]
    built = _build(_inputs(archive_paths=archive, fetches=fetches), ["ye"])
    assert built["units/ye/b.json"]["page"]["files_once"] is None and built["units/ye/a.json"]["page"]["files_once"] == said
    # Alabama's months come from different files, and some from none.
    assert _persons(site_all(), "ya")["files_once"] is None and site_all()["units/ya/001.json"]["page"]["files_once"] is None
    # Up to three files are named; more are counted, and the page lists them behind the count.
    f = [{"path": f"data/raw/mt/2026-12-03/{i}.json", "name": f"{i}.json", "fetched_text": "Fetched on December 3, 2026"} for i in range(4)]
    assert pages.files_once([f[:2], f[:2]])["text"] == ("Every month's counts in this table were read from 0.json (fetched on December 3, 2026) "
                                                       "and 1.json (fetched on December 3, 2026).")
    assert pages.files_once([f, f, f]) == {"text": "Every month's counts in this table were read from the same 4 files.", "paths": [x["path"] for x in f]}
    assert pages.files_once([f[:1], f[:2]]) is None and pages.files_once([f[:1], []]) is None and pages.files_once([f[:1]]) is None


@real
def test_the_states_of_one_file_say_so_once_and_the_headings_count_their_tables(real_site):
    states = {rel[7:9]: d["page"] for rel, d in real_site.items() if rel.startswith("states/")}
    once = sorted(st for st, p in states.items() if p["by_measure"][p["opens_on"]]["files_once"])
    assert once == ["ca", "ct", "fl", "ia", "mt", "nc", "ny", "or", "pa", "ut"]
    ny = states["ny"]["by_measure"]["persons"]
    assert ny["files_once"]["text"].startswith("Every month's counts in this table were read from dq6j-8u8z.csv, fetched on ")
    assert states["mt"]["by_measure"]["persons"]["files_once"]["text"] == "Every month's counts in this table were read from the same 56 files."
    # What the sentence says is true of the table: every month with a count lists exactly those files.
    for st in once:
        for measure, bm in states[st]["by_measure"].items():
            listed = [states[st]["files"][i]["path"] for i in next(r["files"] for r in bm["months"] if r["state_value"] is not None)]
            assert bm["files_once"]["paths"] == listed, (st, measure)
            assert all([states[st]["files"][i]["path"] for i in r["files"]] == listed for r in bm["months"] if r["state_value"] is not None), (st, measure)
    # The heading's number is the number of rows under it, in every state and measure.
    for st, page in states.items():
        for measure, bm in page["by_measure"].items():
            assert bm["rows_heading"].endswith(f"({len(bm['rows']):,})"), (st, measure)
            assert bm["rows_noun"] == (page["row_words"]["many"] if bm["rows_heading"].split(" (")[0].lower() == page["row_words"]["many"] else "rows")
    got = {st: states[st]["by_measure"][states[st]["opens_on"]]["rows_heading"] for st in ("al", "az", "il", "mn", "wi", "tx", "md")}
    assert got == {"al": "Counties and one other row (68)", "az": "Counties (15)", "il": "Offices and one other row (55)",
                   "mn": "Counties, combined rows and four other rows (88)", "wi": "Counties and eight other rows (80)",
                   "tx": "Counties and two other rows (256)", "md": "Counties and Baltimore City (24)"}
    # The headline's label opens with its month.
    assert states["mn"]["by_measure"]["persons"]["headline"]["label"] == "March 2026, people receiving SNAP"
    assert states["ut"]["by_measure"]["persons_adults"]["headline"]["label"].startswith("October 2026, adults")


@real
def test_every_count_the_pages_print_names_the_archived_file_it_was_read_from(real_site):
    # A state's count names its rows' files, FNA's count FNA's zip; a month with no count of the
    # state's (Indiana's placeholders among them) names none.
    for rel, d in real_site.items():
        if not rel.startswith("states/"):
            continue
        page = d["page"]
        for measure, b in page["by_measure"].items():
            for r in b["months"]:
                if r["state_value"] is not None:
                    assert r["files"], (rel, measure, r["month"])
                if r["fns_value"] is not None:
                    assert r["fns_files"] and all(page["fna_files"][i]["name"].endswith(".zip") for i in r["fns_files"]), (rel, r["month"])
    home = real_site["national.json"]["home"]
    assert home["country"]["headline"]["files"] and home["fna_files"]
    assert all(r["fna"]["files"] for r in home["states"] if r["fna"]["value"] is not None)


def test_a_county_page_with_no_complete_month_is_drawn_without_a_chart():
    # A row whose every month is null (Connecticut's Unknown, the one such file in the build)
    # gets its sentence, `chart` and `headline` null. The state's table and the search link it,
    # so the page must draw it: the chart section only where there is a chart, and the report
    # link with no month. app.js needs a browser to run, so its guards are read here and the
    # page is checked by rendering.
    app = (REPO_ROOT / "site" / "app.js").read_text(encoding="utf-8")
    unit = app.split("function buildUnit(")[1].split("\nfunction ")[0]
    assert "headline?.month ?? null" in unit
    assert "const count = bm.chart && {" in unit and "count && { ...count" in unit
    assert 'spec ? h("section", { class: "sec", id: "chart" }' in unit
    built = commands.SITE_DIR / "units" / "ct" / "unknown.json"
    if built.exists():
        bm = json.loads(built.read_text())["page"]["by_measure"]["persons"]
        assert bm["chart"] is None and bm["headline"] is None and bm["index"] is None
        assert bm["sentence"] == "Unknown has no month with a complete count of people."


# A county row printed as a copy and left out (California's April and June 2025, decided
# 2026-12-08): county Three's June 2025 is null with source_defect and partial_month, on both
# measures, and the state's month is partial while county One and the Specialty row keep theirs.
def _copied_site(name_it=True, mp=None, whole_december=False, second=False):
    ya = {uid: (c, dict(ms)) for uid, (c, ms) in YA.items()}
    if second:  # county One's October 2024 printed as a copy too, twelve months before its headline month
        ya["ya:001"][1]["2024-10"] = (None, ("source_defect", "partial_month"))
        mp.setitem(YA_HOUSEHOLDS["ya:001"][1], "2024-10", (None, ("source_defect", "partial_month")))
    if whole_december:  # December 2025 as a whole month, so June is the state's one partial month
        for uid, v in (("ya:001", 470), ("ya:003", 230), ("ya:900", 100)):
            ya[uid][1]["2025-12"] = v
            mp.setitem(YA_HOUSEHOLDS[uid][1], "2025-12", v // 2)
    ya["ya:003"][1]["2025-06"] = (None, ("source_defect", "partial_month"))
    mp.setitem(YA_HOUSEHOLDS["ya:003"][1], "2025-06", (None, ("source_defect", "partial_month")))
    said = {"copied_rows": {"ya:003": {"2025-06": {"copies": "2025-07"}},
                            **({"ya:001": {"2024-10": {"copies": "2024-11"}}} if second else {})}} if name_it else {}
    notes = {**P_NOTES, "ya": {**{k: v for k, v in P_NOTES["ya"].items() if k != "short"}, **said}}
    return _build(_inputs(notes=notes, ya=ya), ALL if name_it else ["ya"])


def test_a_row_left_out_as_a_copy_is_said_as_a_copy_on_every_page(monkeypatch):
    site = _copied_site(mp=monkeypatch)
    page = site["states/ya.json"]["page"]["by_measure"]["persons"]
    june = next(r for r in page["months"] if r["month"] == "2025-06")
    phrase = "The report prints Beta County's row as a copy of its July 2025 row, and the row is left out"
    assert june["state_value"] is None and june["notes"] == [phrase]
    assert page["chart"]["note"].startswith("Alabama's line is not drawn in the month in which a county's row is a copy.")
    # The copied row's own page says it of its month, in its notes, its chart and its dash.
    three = site["units/ya/003.json"]
    p3 = three["page"]["by_measure"]["persons"]
    assert p3["month_notes"]["2025-06"] == [phrase]
    assert p3["chart"]["note"].startswith("Beta County's line is not drawn in the month in which its row is a copy.")
    assert next(r for r in three["paths"]["persons"] if r["month"] == "2025-06")["change_reason"] == (
        "the report prints Beta County's June 2025 row as a copy of its July 2025 row")
    # County One keeps June (600, no change from July's 600), and its comparison with the state
    # says why the state's line stops there.
    one = site["units/ya/001.json"]
    june1 = next(r for r in one["paths"]["persons"] if r["month"] == "2025-06")
    assert (june1["usable"], june1["value"], june1["change_pct"], june1["change_reason"]) == (True, 600, 0.0, None)
    index = one["page"]["by_measure"]["persons"]["index"]
    assert index["unit"][index["months"].index("2025-06")] is not None and index["state"][index["months"].index("2025-06")] is None
    assert index["note"].startswith("Alabama's line is not drawn in the month in which a county's row is a copy.")
    event = next(e for e in _section(site["notes.json"], "ya")["events"] if e["id"] == "ya-partial-month")
    # December 2025 is partial too, with county Three absent: the glossary's words are said of it alone.
    assert event == {"id": "ya-partial-month", "title": "Incomplete month, June and December 2025", "months": ["2025-06", "2025-12"],
                     "text": "Some of the state's counties or offices are absent this month, so no state total is printed and the month "
                             "is not compared with FNA's count. This applies to December 2025. The report prints Beta County's June "
                             "2025 row as a copy of its July 2025 row. It is left out, so no state total is printed for that month and "
                             "the month is not compared with FNA's count."}


def test_a_state_whose_only_partial_month_is_a_copy_titles_it_so(monkeypatch):
    site = _copied_site(mp=monkeypatch, whole_december=True)
    event = next(e for e in _section(site["notes.json"], "ya")["events"] if e["id"] == "ya-partial-month")
    assert event == {"id": "ya-partial-month", "title": "A row printed as a copy, June 2025", "months": ["2025-06"],
                     "text": "The report prints Beta County's June 2025 row as a copy of its July 2025 row. It is left out, so no state "
                             "total is printed for that month and the month is not compared with FNA's count."}
    # The copy is the month's one event: no source-defect event repeats it, and the glossary's
    # incomplete month names the copy as its other cause.
    assert not [e for e in _section(site["notes.json"], "ya")["events"] if e["id"] == "ya-source-defect"]
    (gloss,) = [e for e in site["notes.json"]["glossary"] if "partial_month" in e["codes"]]
    assert gloss["text"].endswith("In Alabama's June 2025 a county's row printed as a copy of another row is left out instead, "
                                  "and the month is incomplete for that reason.")


def test_a_state_whose_only_partial_months_are_copies_says_only_the_copies():
    copies = {"2025-06": [pages.CopiedRow("ca:52", "Tehama County", "2025-06", "2025-07", 100)],
              "2025-04": [pages.CopiedRow("ca:48", "Solano County", "2025-04", "2026-04", None)]}
    assert pages.copies_sentence(copies) == (
        "The report prints Solano County's April 2025 row as a copy of its April 2026 row and Tehama County's June 2025 row as a "
        "copy of its July 2025 row, with its benefit dollars multiplied by 100. Each is left out, so no state total is printed for those "
        "months and they are not compared with FNA's count.")


def test_an_unnamed_copy_and_a_named_row_that_is_no_copy_refuse(monkeypatch):
    with pytest.raises(SiteDataError, match="name it in state-notes.yaml copied_rows"):
        _copied_site(name_it=False, mp=monkeypatch)
    notes = {**P_NOTES, "ya": {**{k: v for k, v in P_NOTES["ya"].items() if k != "short"},
                               "copied_rows": {"ya:001": {"2025-06": {"copies": "2025-07"}}}}}
    with pytest.raises(SiteDataError, match="copied_rows names ya:001 2025-06"):
        _build(_inputs(notes=notes), ["ya"])
    for said, match in (({"copies": "2026-3"}, "must be two months, YYYY-MM"), ({"copies": "2025-07", "issuances_times": 1}, "a whole number above 1"),
                        ({"copies": "2025-07", "dollars_times": 100}, "it takes copies and issuances_times")):
        with pytest.raises(pages.PageError, match=match):
            pages.copied_rows("ya", {"copied_rows": {"ya:003": {"2025-06": said}}}, {"ya:003": "Beta County"})


def test_a_gap_note_with_copies_fits_for_up_to_two_kinds_and_refuses_four():
    # The longest name and row word the docstring allows (GAP_NAME_WORDS, "planning region").
    name = " ".join(["Word"] * pages.GAP_NAME_WORDS)
    kinds = {"unfiled": Row(None, frozenset({"not_reported"}), "series", False, True),
             "unpublished": Row(None, frozenset({"not_reported"}), "series", False, False),
             "copy": Row(None, frozenset({"partial_month", "source_defect"}), "series", False, False),
             "partial": Row(None, frozenset({"partial_month"}), "series", False, False)}

    def note(ks, whose=None):
        rows = {f"2025-{2 * i + j + 1:02d}": kinds[k] for i, k in enumerate(ks) for j in range(2)}
        copies = [m for m, r in rows.items() if r is kinds["copy"]]
        return pages._gap_sentences(name, rows, list(rows), {"one": "planning region"}, copies, whose)

    for whose in (None, "its"):
        for other in ("unfiled", "unpublished", "partial"):
            assert note(["copy"], whose) and note(["copy", other], whose)
        with pytest.raises(pages.PageError, match="over 25 words"):
            note(list(kinds), whose)


def test_two_copies_are_two_breaks_in_the_states_line_on_every_view_and_a_change_from_one_says_so(monkeypatch):
    site = _copied_site(mp=monkeypatch, second=True)
    two = "Alabama's line is not drawn in the two months in which a county's row is a copy."
    # County One's view draws June 2025 and County Three's draws October 2024, where the state's
    # line breaks too; each view's note counts both of the state's breaks.
    for code in ("001", "003"):
        assert site[f"units/ya/{code}.json"]["page"]["by_measure"]["persons"]["index"]["note"].startswith(two), code
    # County One's headline is October 2025, and twelve months before it is its copied October
    # 2024: the page's dash, its file and the state's file give the one reason, the copy.
    one = site["units/ya/001.json"]
    (twelve,) = [c for c in one["page"]["by_measure"]["persons"]["headline"]["changes"] if c["key"] == "twelve_months"]
    why = "the report prints Alpha County's October 2024 row as a copy of its November 2024 row"
    assert (twelve["from_month"], twelve["pct"], twelve["reason"]) == ("2024-10", None, why)
    assert one["page"]["by_measure"]["persons"]["sentence"].count(f"No change from October 2024 is printed because {why}.") == 1
    # The file's change between that month and July 2025 gives the same reason.
    (path,) = [r for r in one["paths"]["persons"] if r["month"] == "2024-10"]
    assert (path["change_pct"], path["change_reason"]) == (None, why)


def test_a_copy_with_its_dollars_multiplied_says_so():
    c = pages.CopiedRow("ca:52", "Tehama County", "2025-06", "2025-07", 100)
    assert pages.copy_phrase(c) == ("The report prints Tehama County's row as a copy of its July 2025 row, with its benefit "
                                    "dollars multiplied by 100, and the row is left out")


def test_the_compared_view_says_nothing_where_the_state_drawn_wherever_the_row_is():
    # Every month the row draws, the state draws too: no note of the state's line.
    one = site_all()["units/ya/001.json"]["page"]["by_measure"]["persons"]["index"]
    assert "Alabama's line is not drawn" not in (one["note"] or "")


def test_a_month_with_a_copy_and_an_absent_row_is_no_copy_month():
    # A copy in a month some other row did not report: the month is said as incomplete, as before.
    copies = {"2025-06": [pages.CopiedRow("ya:003", "Beta County", "2025-06", "2025-07", None)]}
    rows = {"2025-06": Row(None, frozenset({"partial_month", "source_defect", "not_reported"}), "series", False),
            "2025-07": Row(None, frozenset({"partial_month", "source_defect"}), "series", False)}
    assert pages.copy_months(copies, rows) == set()
    rows["2025-06"] = Row(None, frozenset({"partial_month", "source_defect"}), "series", False)
    assert pages.copy_months(copies, rows) == {"2025-06"}


@real
def test_every_phrase_the_real_month_tables_print_has_a_glossary_entry(real_site):
    # Every state, row and applications table on file, Indiana's report counts, California's
    # copied rows and North Carolina's month columns among them.
    assert _unglossed(real_site) == []


@real
def test_no_real_notes_entry_says_only_its_heading(real_site):
    for section in real_site["notes.json"]["states"]:
        assert not [e["title"] for e in section["events"] if pages.restates(e["text"], e["title"])], section["source_id"]
    wi = {e["id"]: e for e in next(s for s in real_site["notes.json"]["states"] if s["source_id"] == "wi")["events"]}
    assert wi["wi-unexplained-spike"]["text"].startswith("Wisconsin's counts of people, households and benefit dollars all rose")


@real
def test_louisianas_closures_chart_marks_the_months_published_two_ways_and_its_note_says_so(real_site):
    panel = next(p for p in real_site["states/la.json"]["flows"]["panels"] if p["id"] == "la_closures")
    assert {"from": "2025-09", "to": "2025-11", "label": "Published two ways"} in panel["marks"]
    assert "September to November 2025, published two ways" in panel["note"]


def test_a_mistyped_row_address_is_not_found_without_asking_for_its_file():
    # `#/unit/oh/nonexistent` asked the server for units/oh/nonexistent.json and logged a 404
    # before saying Not found. app.js needs a browser to run, so its guard is read here and the
    # page is checked by rendering.
    app = (REPO_ROOT / "site" / "app.js").read_text(encoding="utf-8")
    load_unit = app.split("async function loadUnit(")[1].split("\n}\n")[0]
    check = load_unit.index("s.units.some((x) => x.source_unit_id === `${ctx.st}:${ctx.id}`)")
    assert check < load_unit.index("load(`units/${ctx.st}/${ctx.id}.json`)")


def test_going_back_returns_to_where_the_reader_was():
    # Back from a row's page had opened the state's page at its top. app.js keeps each entry's
    # place under a key in its history state and puts it back on a return; read here, checked by
    # rendering (design.md, *The pages*).
    app = (REPO_ROOT / "site" / "app.js").read_text(encoding="utf-8")
    assert 'history.scrollRestoration = "manual"' in app
    render = app.split("async function render(")[1].split("\n}\n")[0]
    assert "if (!keepScroll) {\n    keepSpot();\n    spot = enterEntry();\n  }" in render
    assert render.index("spot = enterEntry();") < render.index("else if (spot)")
    # The measure control's replaceState keeps the entry's key.
    assert 'history.replaceState(history.state, "", `${ctx.path}/${q}`)' in app
    assert "history.replaceState(null" not in app


@real
def test_a_figure_in_doubt_is_kept_and_said_on_its_row_and_in_the_states_notes(real_site):
    # Every state whose rows carry `doubtful_value`: the state's notes have their own sentence on it,
    # the row's month table says so, and the count is still printed.
    notes = {s["source_id"]: s for s in real_site["notes.json"]["states"]}
    said = {st: e for st, s in notes.items() for e in s["events"] if e["id"] == f"{st}-doubtful-value"}
    assert {st: len(e["months"]) for st, e in said.items()} == {"hi": 1, "md": 2, "mn": 18, "nj": 1, "tn": 1}
    lincoln = real_site["units/mn/41.json"]
    row = {r["month"]: r for r in lincoln["paths"]["persons"]}["2025-10"]
    assert row["value"] == 99 and row["usable"] and row["change_pct"] is not None
    assert lincoln["page"]["by_measure"]["persons"]["month_notes"]["2025-10"][0] == "This figure is in doubt: other published figures contradict it"


@real
def test_new_jerseys_july_2025_is_no_base_for_the_state_or_the_eight_counties_that_dip(real_site):
    doc = real_site["states/nj.json"]
    assert doc["headline"]["state_change_pct"] is None
    dash = {u["county_name"] for u in doc["units"] if u["change_pct"] is None}
    assert dash == {f"{n} County" for n in ("Burlington", "Camden", "Cumberland", "Mercer", "Middlesex", "Monmouth", "Morris", "Passaic")}
    rows = {r["source_unit_id"]: r for r in doc["page"]["by_measure"]["persons"]["rows"]}
    assert all(rows[u["source_unit_id"]]["change_july_pct"] == u["change_pct"] for u in doc["units"])
    assert all(r["change_12_pct"] is not None for r in rows.values())
