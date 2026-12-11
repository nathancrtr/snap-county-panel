"""Where a time chart's labels go (site/place.js), run under Node, since the module is the
browser's. Labels are measured at 6 pixels a character, so the test needs no font."""

import json
import shutil
import subprocess

import pytest

from snap_panel.paths import REPO_ROOT

PLACE_JS = REPO_ROOT / "site" / "place.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run site/place.js")


def placed(width: int, left: int, rules: list[float], band: tuple[float, float] | None = None) -> dict:
    """The placed labels, keyed by their text, for rules at the x positions given (each labeled
    "July 2025", then "Rule 2" ...) and an optional band labeled "Government shutdown"."""
    script = f"""import {{ placeLabels }} from {json.dumps(PLACE_JS.as_uri())};
const ruleAts = {json.dumps(rules)}.map((x) => ({{ x }}));
const labels = ruleAts.map((r, i) => ({{ text: i ? `Rule ${{i + 1}}` : "July 2025", a: r.x, b: r.x, kind: "rule", rule: r }}));
const band = {json.dumps(band)};
if (band) labels.push({{ text: "Government shutdown", a: band[0], b: band[1], kind: "band" }});
const out = placeLabels({{ labels, ruleAts, width: {width}, left: {left}, textWidth: (t) => 6 * t.length }});
process.stdout.write(JSON.stringify(out));"""
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    result = json.loads(out.stdout)
    return {p["text"]: p for p in result["placed"]}


def test_a_rule_near_the_plots_left_edge_takes_its_label_on_its_right():
    # California's timeliness chart starts at July 2025, so the rule sits about 30 px inside a
    # 46 px axis gutter. Its label would fit to the left, over the y axis's top label ("100%");
    # it goes on the right instead.
    label = placed(width=1000, left=46, rules=[77])["July 2025"]
    assert label["anchor"] == "start" and label["x"] == 81 and label["row"] == 0


def test_a_rule_inside_the_plot_keeps_its_label_on_its_left():
    # The July 2025 rule in the middle of a state's chart: unchanged, the label ends 4 px left of it.
    label = placed(width=1000, left=46, rules=[400], band=(600, 660))["July 2025"]
    assert label["anchor"] == "end" and label["x"] == 396 and label["row"] == 0
    assert placed(width=1000, left=46, rules=[400], band=(600, 660))["Government shutdown"]["row"] == 0


def test_a_label_that_fits_nowhere_goes_a_row_up():
    # Three rules 20 px apart: the middle one's label would lie across a rule on either side.
    out = placed(width=1000, left=46, rules=[400, 420, 440])
    assert out["Rule 2"]["row"] == 1 and out["July 2025"]["row"] == 0 and out["Rule 3"]["row"] == 0


def domain(start: str, end: str, dates: list[str]) -> list[str]:
    """A time chart's x domain (site/place.js timeDomain), as ISO dates, for points at those dates."""
    script = f"""import {{ timeDomain }} from {json.dumps(PLACE_JS.as_uri())};
const out = timeDomain({json.dumps(start)}, {json.dumps(end)}, {json.dumps(dates)}.map((d) => new Date(d + "T00:00Z")));
process.stdout.write(JSON.stringify(out.map((d) => d.toISOString().slice(0, 10))));"""
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_a_weekly_line_reaches_its_newest_week_inside_the_axis():
    # North Carolina's weeks are drawn at their last day: a week ending October 25 is past the
    # middle of October, where a month's axis ends, and its line ran past the plot.
    lo, hi = domain("2025-01", "2026-10", ["2025-01-04", "2026-10-25"])
    assert lo == "2024-12-17" and hi == "2026-10-28"
    # Months drawn at their first day keep the half month either side.
    assert domain("2025-01", "2026-10", ["2025-01-01", "2026-10-01"]) == ["2024-12-17", "2026-10-16"]
