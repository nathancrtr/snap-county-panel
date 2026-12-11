"""Hand-written sentences in docs/site/state-notes.yaml held to the built series they
describe, for the misreadings a reading of the built page found (2026-12-11). The build's
own checks (site/pages.py `check_claims`) hold a sentence's figures; these hold what a
figure-free claim says, and that a check refuses a figure its sentence would print otherwise."""

import calendar
import json

import pytest
import yaml

from snap_panel.paths import PANEL_DIR
from snap_panel.site import commands
from snap_panel.site.commands import NOTES_PATH
from snap_panel.site.data import build_site
from snap_panel.site.pages import PageError, check_claims

real = pytest.mark.skipif(not (PANEL_DIR / "panel.parquet").exists(), reason="data/panel/panel.parquet not built")
MEASURES = ("persons", "households")


@pytest.fixture(scope="module")
def site():
    inp = commands.load_inputs()
    return build_site(inp, sorted(inp.state_fips))


def _months(doc: dict, measure: str) -> dict[str, dict]:
    return {r["month"]: r for r in doc["series"][measure]["months"]}


def _short(doc: dict, measure: str) -> str:
    return doc["page"]["by_measure"][measure]["comparison"]["short"]


def _pct(row: dict) -> float:
    return (row["state_value"] / row["fns_value"] - 1) * 100


@real
def test_new_jersey_says_which_side_of_fna_its_baseline_month_is(site):
    # July 2025, the month every change is measured from, is more than 2 percent below FNA's on
    # both measures; a sentence that names only the months above FNA misreads the headline.
    doc = site["states/nj.json"]
    since = {m: [_pct(r) for k, r in _months(doc, m).items() if k >= "2025-01" and r["fns_value"]] for m in MEASURES}
    for m in MEASURES:
        assert _pct(_months(doc, m)["2025-07"]) < -2, m
    # People: "3.2 percent below since", true only while every month from January 2025 is below FNA's.
    assert all(p < 0 for p in since["persons"])
    assert "3.2 percent below since" in _short(doc, "persons")
    # Households: some months since 2025 are a little above FNA's, so the sentence gives a bound
    # either way and names July 2025's side, not "below since".
    assert any(p > 0 for p in since["households"]) and all(abs(p) <= 2.5 for p in since["households"])
    short = _short(doc, "households")
    assert "within 2.5 percent since, 2.5 percent below in July 2025" in short and "below since" not in short


@real
def test_new_jersey_checks_pin_the_largest_figure_they_print(site):
    # "up to 7.9 percent above" and "up to 6.1 percent above" before 2025: a month before 2025 that
    # would print 8.0 or 6.2 is refused, wherever in those two years it falls.
    notes = yaml.safe_load(NOTES_PATH.read_text())["nj"]["short"]
    doc = site["states/nj.json"]
    for m, top in (("persons", 7.96), ("households", 6.16)):
        pairs = {k: (r["state_value"], r["fns_value"]) for k, r in _months(doc, m).items()
                 if r["state_value"] is not None and r["fns_value"]}
        check_claims("nj", notes[m]["check"], pairs)
        fns = pairs["2023-03"][1]
        with pytest.raises(PageError):
            check_claims("nj", notes[m]["check"], {**pairs, "2023-03": (round(fns * (1 + top / 100)), fns)})


@real
def test_wisconsin_august_2026_jumps_in_fna_count_too(site):
    # FNA's count rises with the state's in August 2026, so the page says both jump and does not
    # call the month unexplained on the strength of the state's count alone.
    doc = site["states/wi.json"]
    for m in MEASURES:
        months = _months(doc, m)
        assert months["2026-08"]["fns_value"] > 1.02 * months["2026-07"]["fns_value"], m
        assert abs(_pct(months["2026-08"])) < 1, m
        short = _short(doc, m)
        assert "unexplained" not in short and "both jump in August 2026" in short, short
    (wi,) = [s for s in site["notes.json"]["states"] if s["anchor"] == "wi"]
    assert "In August 2026 FNA's counts of people and households jump with the state's" in wi["why"]["text"]


def test_montana_names_the_months_its_sentence_excepts():
    # The notes list the four months more than 2 percent from FNA's (August to December 2020);
    # the short sentence's exceptions are other months (March 2021 among them), so it names
    # them rather than counting them, and the two cannot be read as one claim.
    notes = yaml.safe_load(NOTES_PATH.read_text())["mt"]["short"]
    for m in MEASURES:
        text = notes[m]["text"]
        excepted = [k for c in notes[m]["check"] for k in c.get("except", [])]
        assert excepted, m
        for k in excepted:
            year, month = k.split("-")
            assert calendar.month_name[int(month)] in text and year in text, (m, k, text)


@real
def test_the_notes_name_the_july_2025_law(site):
    assert "the federal law" not in json.dumps(site["notes.json"])
    (nc,) = [s for s in site["notes.json"]["states"] if s["anchor"] == "nc"]
    # FNA's fall sits beside the state's, so "changed SNAP's rules" is the law's and not FNA's.
    assert "between January and July 2025, and FNA's about 10 percent, before the One Big Beautiful Bill Act" in nc["why"]["text"]


@real
def test_applications_and_closures_say_fna_publishes_no_monthly_state_series(site):
    # FNA's program data holds monthly state series of persons, households and benefits only;
    # the page says no more than that.
    intro = site["states/la.json"]["flows"]["intro"]
    assert intro.endswith("publishes none of these series monthly by state, so no chart has an FNA line."), intro


@real
def test_a_short_sentence_says_the_side_of_fna_its_baseline_month_is_on(site):
    # Every change on the page is measured from July 2025. Where the state's count that month is
    # more than 2 percent from FNA's, the measure has a short sentence and it says on which side
    # (Arizona's said "the gap" and had none for households; New Jersey's named only the months
    # above).
    missing = []
    for rel, doc in site.items():
        if not rel.startswith("states/"):
            continue
        for m in MEASURES:
            if m not in doc["series"] or m not in doc["page"]["by_measure"]:
                continue
            july = _months(doc, m).get("2025-07")
            if not july or not july["fns_value"] or july["state_value"] is None:
                continue
            pct, short = _pct(july), _short(doc, m) or ""
            if abs(pct) > 2 and ("above" if pct > 0 else "below") not in short:
                missing.append((rel, m, round(pct, 1), short))
    assert missing == []
    az = {m: {k: _pct(r) for k, r in _months(site["states/az.json"], m).items() if r["fns_value"] and r["state_value"] is not None}
          for m in MEASURES}
    assert all(p > 0 for p in az["persons"].values())
    assert [k for k, p in az["households"].items() if p <= 0] == ["2026-03"]
