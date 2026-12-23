// The home page's map (docs/site/design.md, *The home page*): which parts of the country have
// monthly counts, drawn from data/site/geo/us.json. One blue for every county, region and office
// counted, never a level, a change or a start year; the county lines are a picture, and the
// states are what a reader chooses.
import { hideTip, keyboardReach, showTip } from "./charts.js";

const NS = "http://www.w3.org/2000/svg";
// The states too small for a pointer (Delaware, New Jersey, Rhode Island), which get a wider target
// under every state's own shape, so it takes in the water beside them and nothing of a neighbor.
// D.C. has only neighbors beside it: its target is a little over theirs.
const SMALL = ["10", "34", "44"], DC = "11";

function s(tag, attrs = {}, ...kids) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null) el.setAttribute(k, String(v));
  el.append(...kids);
  return el;
}

/**
 * geo: us.json. kindOf(fips): "counts", "download" or "none". nameOf(fips): the state's name.
 * onPick(fips): a state chosen by pointer or keyboard. label: what the map is, for a screen reader.
 * Returns the svg, with `mark(places, example)`: the places an answer is about, each {fips} for a
 * state or {outline} for a place in one; none clears them.
 */
export function usMap({ geo, kindOf, nameOf, tipOf, onPick, label }) {
  const outlines = new Map(geo.states.map((x) => [x.state_fips, x.outline]));
  const group = (cls, ...kids) => s("g", { class: cls }, ...kids);
  const pick = group("us-pick"), hot = group("us-hot");
  const svg = s("svg", { class: "us-map", viewBox: geo.view_box.join(" ") },
    s("defs", {}, s("pattern", { id: "us-hatch", width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
      s("rect", { class: "us-hatch-ground", width: 5, height: 5 }), s("rect", { class: "us-hatch-line", width: 1.7, height: 5 }))),
    group("us-states", ...geo.states.map((x) => s("path", { d: x.outline, class: kindOf(x.state_fips) }))),
    group("us-lines", ...geo.states.filter((x) => x.lines && kindOf(x.state_fips) === "counts").map((x) => s("path", { d: x.lines }))),
    group("us-edges", ...geo.states.map((x) => s("path", { d: x.outline, class: kindOf(x.state_fips) }))),
    pick, hot);
  const over = new Map(geo.states.map((x) => [x.state_fips, s("path", { d: x.outline })]));
  hot.append(...over.values());
  const light = (fips) => over.forEach((el, f) => el.classList.toggle("on", f === fips));
  const targets = group("us-targets", ...[...SMALL.map((f) => [f, "small"]), ...geo.states.filter((x) => x.state_fips !== DC).map((x) => [x.state_fips, null]), [DC, "dc"]]
    .map(([f, cls]) => s("path", { d: outlines.get(f), class: cls, "data-fips": f })));
  svg.append(targets);
  const at = (e) => e.target.closest?.("[data-fips]")?.dataset.fips ?? null;
  targets.addEventListener("pointermove", (e) => { const f = at(e); light(f); if (f) showTip(tipOf(f), e); });
  targets.addEventListener("pointerleave", () => { light(null); hideTip(); });
  // One state is outlined at a time: the keyboard's, once a key is pressed, not the pointer's too.
  svg.addEventListener("keydown", () => light(null));
  // A click chooses a state and leaves the keyboard where it was: no focus ring round the country.
  targets.addEventListener("pointerdown", (e) => e.preventDefault());
  targets.addEventListener("mousedown", (e) => e.preventDefault());
  targets.addEventListener("click", (e) => { const f = at(e); if (f) { hideTip(); onPick(f); } });
  const items = geo.states.map((x) => x.state_fips).sort((a, b) => nameOf(a).localeCompare(nameOf(b)));
  keyboardReach(svg, { items, label, elementOf: (f) => over.get(f), text: tipOf, open: (f) => { hideTip(); onPick(f); } });

  svg.mark = (places, example = false) => {
    pick.replaceChildren();
    pick.classList.toggle("example", example);
    const drawn = [...new Set(places.filter((p) => p.outline).map((p) => p.outline))];
    pick.append(...places.filter((p) => p.fips).map((p) => s("path", { d: outlines.get(p.fips), class: "state" })), ...drawn.map((d) => s("path", { d })));
    if (!drawn.length) return;
    // A ring round the place, since most counties are a few pixels across.
    const b = pick.getBBox();
    const ring = { cx: b.x + b.width / 2, cy: b.y + b.height / 2, r: Math.max(15, Math.hypot(b.width, b.height) / 2 + 7) };
    pick.append(s("circle", { ...ring, class: "halo" }), s("circle", ring));
  };
  return svg;
}
