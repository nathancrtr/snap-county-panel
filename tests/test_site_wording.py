"""Hand-written sentences in docs/site/state-notes.yaml held to the built series they
describe, for the misreadings a reading of the built page found (2026-12-11). The build's
own checks (site/pages.py `check_claims`) hold a sentence's figures; these hold what a
figure-free claim says."""

import calendar
import json

import pytest
import yaml

from snap_panel.paths import PANEL_DIR
from snap_panel.site.commands import NOTES_PATH

real = pytest.mark.skipif(not (PANEL_DIR / "panel.parquet").exists(), reason="data/panel/panel.parquet not built")
MEASURES = ("persons", "households")


@pytest.fixture
def site(real_site):
    return real_site


def _months(doc: dict, measure: str) -> dict[str, dict]:
    return {r["month"]: r for r in doc["series"][measure]["months"]}


def _short(doc: dict, measure: str) -> str:
    return doc["page"]["by_measure"][measure]["comparison"]["short"]


def _pct(row: dict) -> float:
    return (row["state_value"] / row["fns_value"] - 1) * 100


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
