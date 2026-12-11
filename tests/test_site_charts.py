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


CHARTS_JS = REPO_ROOT / "site" / "charts.js"
# charts.js imports Plot and D3 from the CDN, which a test does not reach. These stand-ins give
# each Plot mark back as {mark, options} and Plot.plot its options, and D3 the few functions a
# time chart's frame calls, so the marks a chart would draw can be read under Node.
STUB_PLOT = """
const mark = (name) => (data, options) => ({ mark: name, data, options });
export const rect = mark("rect"), ruleX = mark("ruleX"), ruleY = mark("ruleY"), text = mark("text"), tip = mark("tip");
export const pointerX = (o) => o;
export const plot = (o) => o;
"""
STUB_D3 = """
export const format = () => (v) => String(v);
export const max = (xs, f = (x) => x) => xs.length ? Math.max(...xs.map(f)) : undefined;
export const scaleLinear = () => { let d; const s = { domain: (x) => (x === undefined ? d : ((d = x), s)), nice: () => s }; return s; };
export const utcFormat = () => (d) => d.toISOString();
export const utcMonth = { range: (a, b) => { const out = []; for (let d = new Date(a); d < b; d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1))) out.push(d); return out; } };
"""


def bar_marks(spec: dict, width: int) -> list[dict]:
    """The marks site/charts.js barChart would hand Plot, each {mark, options} with dates as ISO
    strings and a rect's x1 and x2 functions called, for a chart `width` wide."""
    script = f"""import {{ registerHooks }} from "node:module";
const stubs = {{ "https://cdn.jsdelivr.net/npm/@observablehq/plot@0.6.17/+esm": {json.dumps(STUB_PLOT)},
                 "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm": {json.dumps(STUB_D3)} }};
registerHooks({{
  resolve: (spec, ctx, next) => (stubs[spec] ? {{ url: spec, shortCircuit: true }} : next(spec, ctx)),
  load: (url, ctx, next) => (stubs[url] ? {{ format: "module", source: stubs[url], shortCircuit: true }} : next(url, ctx)),
}});
globalThis.getComputedStyle = () => ({{ getPropertyValue: () => "" }});
globalThis.document = {{ documentElement: {{}}, createElement: () => ({{ getContext: () => ({{ measureText: (t) => ({{ width: 6 * t.length }}) }}) }}) }};
const {{ barChart }} = await import({json.dumps(CHARTS_JS.as_uri())});
const out = barChart({json.dumps(spec)}, {{ width: {width} }});
const iso = (v) => (v instanceof Date ? v.toISOString().slice(0, 10) : v);
process.stdout.write(JSON.stringify(out.marks.map((m) => ({{ mark: m.mark, data: m.mark === "text" ? m.data : null,
  options: Object.fromEntries(Object.entries(m.options ?? {{}}).map(([k, v]) => [k, iso(typeof v === "function" ? v() : v)])) }}))));"""
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


LA_SPEC = {"title": "Cases closed", "start": "2025-01", "end": "2026-10", "labels": ["Closed"], "colors": ["blue"],
           "rows": [{"m": "2025-01", "parts": [10], "tip": "x"}],
           "rules": [{"month": "2025-07", "label": "July 2025"}],
           "marks": [{"from": "2025-09", "to": "2025-11", "label": "Published two ways"},
                     {"from": "2026-09", "to": "2026-09", "label": "Renewals extended"}]}


def test_a_panels_marked_months_are_outlined_and_labeled():
    # Louisiana's closures: September to November 2025 and September 2026, each a dashed outline
    # over its months with its label above the plot.
    marks = bar_marks(LA_SPEC, 1000)
    outlines = [m["options"] for m in marks if m["mark"] == "rect" and m["options"].get("strokeDasharray")]
    assert [(o["x1"], o["x2"]) for o in outlines] == [("2025-08-18", "2025-11-15"), ("2026-08-18", "2026-09-15")]
    assert {"Published two ways", "Renewals extended"} <= {t for m in marks if m["mark"] == "text" for t in m["data"]}


def test_a_marks_label_lifted_above_the_first_row_has_its_outline_drawn_up_to_it():
    # At phone width the labels do not all fit in the row above the plot. A label that goes up a
    # row has its outline drawn up to just under it, as a lifted rule is drawn up to its label,
    # so it does not float free of its months.
    marks = bar_marks(LA_SPEC, 358)
    texts = {m["data"][0]: m["options"] for m in marks if m["mark"] == "text"}
    outlines = {o["x1"]: o for o in (m["options"] for m in marks if m["mark"] == "rect" and m["options"].get("strokeDasharray"))}
    for label, start in (("Published two ways", "2025-08-18"), ("Renewals extended", "2026-08-18")):
        row = round((-texts[label]["dy"] - 5) / 18)
        assert outlines[start]["insetTop"] == (-(row * 18 + 1) if row else 0), (label, row)
    assert any(o["insetTop"] < 0 for o in outlines.values())
