// Chart builders: data in, SVG out. Positions are the only thing computed here.
import * as Plot from "https://cdn.jsdelivr.net/npm/@observablehq/plot@0.6.17/+esm";
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { fmtMonth, fmtTick, monthDate } from "./format.js";

const SVGNS = "http://www.w3.org/2000/svg";
const HALF_MONTH = 15 * 864e5;

function plotStyle(tokens) {
  return { background: tokens.bg, color: tokens.fg, fontFamily: tokens.font, fontSize: "12px", overflow: "visible" };
}

/** A y domain over every value given, always holding zero, padded and rounded outward. */
export function niceDomain(values, pad = 0.06, withZero = true) {
  const v = values.filter((x) => x != null && Number.isFinite(x));
  let [lo, hi] = d3.extent(withZero ? [0, ...v] : v);
  const span = hi - lo || 1;
  return d3.scaleLinear().domain([lo - span * pad, hi + span * pad]).nice().domain();
}

/**
 * A path chart: one or more lines over months on the shared axis.
 * lines: [{label, color, width, opacity, points: [{month, y, z, event, revision}]}]
 * A month with an event flag is drawn as a dotted segment to its neighbors and a
 * month FNA marks preliminary or initial as a hollow point (design, *Encodings*);
 * a null y is a gap, never interpolated (design, *Null is empty*).
 */
export function pathChart({ axis, lines, rules = [], width, height = 300, yDomain, yFormat = fmtTick,
  zeroRule = true, tokens, annotation, tipText }) {
  const marks = [];
  const band = axis.band;
  marks.push(Plot.rect([band], {
    x1: (b) => new Date(+monthDate(b.from) - HALF_MONTH),
    x2: (b) => new Date(+monthDate(b.to) + HALF_MONTH),
    fill: tokens.band,
  }));
  if (zeroRule) marks.push(Plot.ruleY([0], { stroke: tokens.rule }));

  const x0 = monthDate(axis.start), x1 = monthDate(axis.end);
  const allRules = [{ month: axis.baseline, label: `${fmtMonth(axis.baseline)} baseline`, color: tokens.fg }, ...rules];
  const marginLeft = 48, marginRight = 14;
  marks.push(...ruleMarks({ rules: allRules, x0, x1, width, marginLeft, marginRight, tokens }));

  for (const line of lines) marks.push(...lineMarks(line, tokens));

  if (annotation) {
    marks.push(Plot.text([annotation], {
      x: (a) => monthDate(a.month), y: "y", text: "text", dy: 18, textAnchor: "end",
      fill: annotation.color ?? tokens.fg, fontWeight: 600, stroke: tokens.bg, strokeWidth: 4, paintOrder: "stroke",
    }));
  }

  if (tipText) {
    const months = d3.utcMonth.range(x0, d3.utcMonth.offset(x1, 1)).map((d) => d.toISOString().slice(0, 7));
    const rows = months.map((m) => {
      const ys = lines.map((l) => l.points.find((p) => p.month === m)?.y).filter((y) => y != null);
      return { date: monthDate(m), y: ys.length ? d3.max(ys) : yDomain[1], text: tipText(m) };
    });
    marks.push(Plot.ruleX(rows, Plot.pointerX({ x: "date", stroke: tokens.muted, strokeOpacity: 0.6 })));
    marks.push(Plot.tip(rows, Plot.pointerX({ x: "date", y: "y", title: "text", fill: tokens.bg, stroke: tokens.rule })));
  }

  return Plot.plot({
    width, height, marginTop: 18 + allRules.length * 13, marginLeft, marginRight, marginBottom: 30,
    style: plotStyle(tokens),
    x: { type: "utc", domain: [new Date(+x0 - HALF_MONTH), new Date(+x1 + HALF_MONTH)],
      ticks: width < 560 ? "6 months" : "3 months", tickFormat: "%b %Y", label: null },
    y: { domain: yDomain, tickFormat: yFormat, grid: true, label: null, ticks: Math.max(3, Math.round(height / 55)) },
    marks,
  });
}

/**
 * Vertical rules at months, each labeled. A rule's label sits to the right of its rule
 * unless the label would run past the plot's right edge at this width (6.4 px a
 * character at 12 px), in which case it sits to the left: the test is in pixels, so a
 * phone-width chart keeps every label inside the frame.
 */
function ruleMarks({ rules, x0, x1, width, marginLeft, marginRight, tokens }) {
  const plotW = width - marginLeft - marginRight;
  return rules.flatMap((r, i) => {
    const at = monthDate(r.month);
    const px = marginLeft + plotW * ((at - x0) / (x1 - x0));
    const right = px + 3 + r.label.length * 6.4 > width - 2;
    return [
      Plot.ruleX([at], { stroke: r.color ?? tokens.muted, strokeWidth: 1, strokeDasharray: r.dash }),
      Plot.text([r.label], {
        x: () => at, text: (d) => d, frameAnchor: "top", lineAnchor: "bottom",
        textAnchor: right ? "end" : "start", dx: right ? -3 : 3, dy: -4 - i * 13, fill: r.color ?? tokens.muted,
      }),
    ];
  });
}

function lineMarks(line, tokens) {
  // A point is placed at its month, or at its own date (a week's last day) when it has one.
  const pts = line.points.map((p) => ({ ...p, date: p.date ?? monthDate(p.month) }));
  const stroke = line.color;
  const strokeWidth = line.width ?? 2;
  const strokeOpacity = line.opacity ?? 1;
  const solid = pts.map((p) => ({ ...p, ys: p.event ? null : p.y }));
  const bridges = [];
  pts.forEach((p, i) => {
    if (!p.event || p.y == null) return;
    for (const j of [i - 1, i, i + 1]) {
      const q = pts[j];
      if (q && q.y != null && q.z === p.z) bridges.push({ ...q, b: i });
    }
  });
  const isolated = solid.filter((p, i) => p.ys != null
    && !(solid[i - 1]?.ys != null && solid[i - 1].z === p.z)
    && !(solid[i + 1]?.ys != null && solid[i + 1].z === p.z)
    && !bridges.some((b) => b.month === p.month));
  return [
    Plot.line(solid, { x: "date", y: "ys", z: "z", stroke, strokeWidth, strokeOpacity, curve: "linear" }),
    Plot.line(bridges, { x: "date", y: "y", z: "b", stroke, strokeWidth, strokeOpacity, strokeDasharray: "1.5,3.5", strokeLinecap: "round" }),
    Plot.dot(isolated, { x: "date", y: "ys", r: 2.5, fill: stroke, fillOpacity: strokeOpacity }),
    Plot.dot(pts.filter((p) => p.revision && p.y != null), {
      x: "date", y: "y", r: 3.5, fill: tokens.bg, stroke, strokeWidth: 1.6, strokeOpacity,
    }),
  ];
}

/**
 * The units' strip: one mark per unit at its change, sized by persons at the base,
 * colored by its deviation from the state on the diverging scale; units under 500
 * persons hollow (design, *Level 1*, item 2).
 */
export function stripChart({ units, rDomain, stateChange, color, xDomain, width, tokens, tipText, onOpen }) {
  const data = [...units].sort((a, b) => b.persons_base - a.persons_base);
  // The swarm stacks wherever units crowd, and a narrow strip crowds them: the same units get a
  // third of the room at 390 px. So the largest mark shrinks with the width (15 px from 640 px,
  // 9 at 390), and the height, set by the count of units, grows to what the swarm needs: drawn
  // once, measured, and drawn again taller if any mark leaves the plot area (dodgeY's spacing
  // does not depend on the height). It never shrinks below the count's height.
  const rMax = Math.max(8, Math.min(15, (15 * width) / 640));
  const [marginTop, marginBottom] = [22, 30];
  const draw = (height) => Plot.plot({
    width, height, marginTop, marginBottom, marginLeft: 14, marginRight: 14,
    style: plotStyle(tokens),
    x: { domain: xDomain, tickFormat: fmtTick, grid: true, label: null },
    r: { domain: rDomain, range: [0, rMax] },
    color: { type: "identity" },
    marks: [
      Plot.ruleX([stateChange], { stroke: tokens.fg, strokeWidth: 1.5 }),
      Plot.text([stateChange], { x: (d) => d, text: () => "State", frameAnchor: "top", lineAnchor: "bottom", dy: -6, fill: tokens.fg }),
      Plot.dot(data, Plot.dodgeY({
        anchor: "middle", padding: 1, x: "change_pct", r: "persons_base",
        fill: (d) => (d.small ? tokens.bg : color(d.deviation_pts)),
        stroke: (d) => (d.small ? color(d.deviation_pts) : tokens.muted),
        strokeWidth: (d) => (d.small ? 1.5 : 0.5),
        title: tipText, tip: { fill: tokens.bg, stroke: tokens.rule },
      })),
    ],
  });
  const base = Math.round(Math.max(150, Math.min(360, 110 + data.length * 1.8)));
  let svg = draw(base);
  const marks = [...svg.querySelectorAll('g[aria-label="dot"] circle')].map((c) => {
    const [cy, r] = [+c.getAttribute("cy"), +c.getAttribute("r")];
    return [cy - r, cy + r];
  });
  if (marks.length) {
    const over = Math.max(marginTop - Math.min(...marks.map((m) => m[0])), Math.max(...marks.map((m) => m[1])) - (base - marginBottom), 0);
    if (over > 0) svg = draw(base + 2 * Math.ceil(over) + 4);
  }
  if (onOpen) svg.addEventListener("click", () => { if (svg.value) onOpen(svg.value); });
  // Plot binds each circle to its index in `data`; the keyboard steps through the units
  // from the deepest decline to the least, the strip's own left-to-right order.
  const circleOf = new Map([...svg.querySelectorAll('g[aria-label="dot"] circle')].map((c) => [data[c.__data__], c]));
  keyboardReach(svg, {
    items: [...data].sort((a, b) => a.change_pct - b.change_pct || b.persons_base - a.persons_base),
    label: `The units on the strip, ${data.length}, from the deepest decline to the least.`,
    elementOf: (u) => circleOf.get(u),
    html: (u) => escText(tipText(u)).replace(/\n/g, "<br>"),
    open: (u) => onOpen?.(u),
  });
  return svg;
}

/**
 * The within-state map, Albers (conic equal-area) fitted to the state. A feature is
 * filled by `fillOf`, hatched where `hatchOf` says its unit's latest month carries a
 * coverage flag (design, *Encodings*), and left empty where neither has a value.
 */
export function mapChart({ geo, id, width, tokens, fillOf, hatchOf, tipOf, onOpen, keyLabel = "The units on the map" }) {
  const [[lo0, la0], [lo1, la1]] = d3.geoBounds(geo);
  const proj = d3.geoConicEqualArea()
    .parallels([la0 + (la1 - la0) / 6, la1 - (la1 - la0) / 6])
    .rotate([-(lo0 + lo1) / 2, 0]);
  const maxH = Math.min(560, Math.round(width * 1.3));
  proj.fitExtent([[2, 2], [width - 2, maxH - 2]], geo);
  const path = d3.geoPath(proj);
  const height = Math.ceil(path.bounds(geo)[1][1]) + 2;
  const svg = d3.create("svg").attr("xmlns", SVGNS).attr("width", width).attr("height", height)
    .attr("viewBox", [0, 0, width, height]).attr("font-family", tokens.font)
    .style("background", tokens.bg).style("max-width", "100%").style("height", "auto");
  const pattern = svg.append("defs").append("pattern").attr("id", `hatch-${id}`)
    .attr("patternUnits", "userSpaceOnUse").attr("width", 6).attr("height", 6).attr("patternTransform", "rotate(45)");
  pattern.append("rect").attr("width", 6).attr("height", 6).attr("fill", tokens.bg);
  pattern.append("line").attr("x1", 0).attr("y1", 0).attr("x2", 0).attr("y2", 6).attr("stroke", tokens.hatch).attr("stroke-width", 1.6);
  const paths = svg.append("g").selectAll("path").data(geo.features).join("path")
    .attr("d", path)
    .attr("fill", (f) => (hatchOf(f) ? `url(#hatch-${id})` : fillOf(f) ?? tokens.bg))
    .attr("stroke", (f) => (hatchOf(f) || fillOf(f) == null ? tokens.muted : tokens.rule))
    .attr("stroke-width", 0.7)
    .style("cursor", (f) => (onOpen && f.properties.units.length === 1 ? "pointer" : null))
    .on("pointermove", (event, f) => showTip(tipOf(f), event))
    .on("pointerleave", hideTip)
    .on("click", (event, f) => { if (onOpen && f.properties.units.length === 1) { hideTip(); onOpen(f.properties.units[0]); } });
  // The keyboard steps through the features from west to east by their centers.
  const pathOf = new Map(paths.nodes().map((el, i) => [geo.features[i], el]));
  const items = geo.features.map((f) => [f, path.centroid(f)]).sort((a, b) => a[1][0] - b[1][0] || a[1][1] - b[1][1]).map(([f]) => f);
  keyboardReach(svg.node(), {
    items,
    label: `${keyLabel}, ${items.length}, from west to east.`,
    elementOf: (f) => pathOf.get(f),
    html: tipOf,
    open: (f) => {
      if (!onOpen || f.properties.units.length !== 1) return false;
      hideTip();
      onOpen(f.properties.units[0]);
    },
    noOpen: "Two offices share this area; each opens from the units table.",
  });
  return svg.node();
}

/**
 * A mechanism panel (design, *Mechanism panels (v1.1)*): levels from zero, on the
 * shared month axis from the panel's own start, with the lapse band and the page's
 * rules. rows: [{date, period, drawn, segment, event, incomplete, values}].
 * series: [{key, label, color}]. Lines are gaps where a row is not drawn or a value is
 * null, joined only within a segment, dotted into an event month and hollow at an
 * incomplete one; stacked bars put series[0] at the base, a 2 px surface gap between
 * segments and between bars, an event month's bar lighter.
 */
export function panelChart({ axis, start, kind, unit, rows, series, rules = [], width, height = 250, tokens, tipText }) {
  const marks = [];
  const x0 = monthDate(start), x1 = monthDate(axis.end);
  const marginLeft = 48, marginRight = 14;
  const band = axis.band;
  marks.push(Plot.rect([band], {
    x1: (b) => new Date(+monthDate(b.from) - HALF_MONTH), x2: (b) => new Date(+monthDate(b.to) + HALF_MONTH), fill: tokens.band,
  }));
  const allRules = [{ month: axis.baseline, label: `${fmtMonth(axis.baseline)} baseline`, color: tokens.fg }, ...rules]
    .filter((r) => r.month >= start && r.month <= axis.end);
  const value = (r, k) => (r.drawn ? r.values[k] : null);
  let top;
  if (kind === "stacked") {
    // Each segment's edges are the running sum of the series below it, so the stack's
    // order is the series order; that sum is pixel geometry, not a number the page prints.
    const segs = rows.filter((r) => r.drawn).flatMap((r) => {
      let y = 0;
      return series.map((s) => {
        const v = value(r, s.key) ?? 0;
        const seg = { x1: new Date(+r.date - HALF_MONTH + 864e5), x2: new Date(+r.date + HALF_MONTH - 864e5), y1: y, y2: y + v, color: s.color, event: r.event };
        y += v;
        return seg;
      });
    });
    top = d3.max(segs, (d) => d.y2);
    for (const event of [false, true]) {
      marks.push(Plot.rect(segs.filter((d) => d.event === event && d.y2 > d.y1), {
        x1: "x1", x2: "x2", y1: "y1", y2: "y2", fill: (d) => d.color, fillOpacity: event ? 0.5 : 1,
        insetTop: 1, insetBottom: 1, insetLeft: 1, insetRight: 1,
      }));
    }
  } else {
    top = d3.max(rows, (r) => d3.max(series, (s) => value(r, s.key)));
    for (const s of series) {
      marks.push(...lineMarks({
        color: s.color, width: 2,
        points: rows.map((r) => ({ month: r.period, date: r.date, y: value(r, s.key), z: r.segment, event: r.event, revision: r.incomplete })),
      }, tokens));
    }
  }
  marks.push(Plot.ruleY([0], { stroke: tokens.rule }));
  marks.push(...ruleMarks({ rules: allRules, x0, x1, width, marginLeft, marginRight, tokens }));
  // Never cut off at the bottom: from zero to a round number above the highest value.
  const yDomain = d3.scaleLinear().domain([0, (top || 1) * 1.04]).nice().domain();
  if (tipText) {
    const tips = rows.map((r) => ({ date: r.date, y: yDomain[1], text: tipText(r) }));
    marks.push(Plot.ruleX(tips, Plot.pointerX({ x: "date", stroke: tokens.muted, strokeOpacity: 0.6 })));
    marks.push(Plot.tip(tips, Plot.pointerX({ x: "date", y: "y", title: "text", fill: tokens.bg, stroke: tokens.rule, anchor: "top" })));
  }
  const yFormat = unit === "percent" ? (v) => `${v}%` : d3.format("~s");
  return Plot.plot({
    width, height, marginTop: 18 + allRules.length * 13, marginLeft, marginRight, marginBottom: 30,
    style: plotStyle(tokens),
    color: { type: "identity" },
    x: { type: "utc", domain: [new Date(+x0 - HALF_MONTH), new Date(+x1 + HALF_MONTH)],
      ticks: width < 560 ? "6 months" : "3 months", tickFormat: "%b %Y", label: null },
    y: { domain: yDomain, tickFormat: yFormat, grid: true, label: null, ticks: Math.max(3, Math.round(height / 55)) },
    marks,
  });
}

/** A color ramp with ticks: `color` maps a value to a color over `domain`, left to right. */
export function rampLegend({ color, domain, ticks, tickFormat = fmtTick, width = 300, label, tokens, endLabels }) {
  const h = endLabels ? 62 : 48;
  // Room at each end for half of a centered tick label ("+10"), which a tick at the end of the
  // domain would otherwise lose to the edge of the SVG.
  const pad = 16;
  const x = d3.scaleLinear(domain, [pad, width - pad]);
  const svg = d3.create("svg").attr("xmlns", SVGNS).attr("width", width).attr("height", h)
    .attr("viewBox", [0, 0, width, h]).attr("font-family", tokens.font).attr("font-size", 11).attr("fill", tokens.fg);
  const gid = `ramp-${Math.random().toString(36).slice(2, 8)}`;
  const grad = svg.append("defs").append("linearGradient").attr("id", gid);
  d3.range(0, 1.0001, 0.05).forEach((t) => grad.append("stop").attr("offset", t)
    .attr("stop-color", color(domain[0] + t * (domain[1] - domain[0]))));
  svg.append("text").attr("x", pad).attr("y", 11).text(label);
  svg.append("rect").attr("x", pad).attr("y", 17).attr("width", width - 2 * pad).attr("height", 10).attr("fill", `url(#${gid})`);
  const g = svg.append("g").attr("transform", "translate(0,27)");
  for (const t of ticks) {
    g.append("line").attr("x1", x(t)).attr("x2", x(t)).attr("y1", 0).attr("y2", 4).attr("stroke", tokens.fg);
    g.append("text").attr("x", x(t)).attr("y", 15).attr("text-anchor", "middle").text(tickFormat(t));
  }
  if (endLabels) {
    g.append("text").attr("x", pad).attr("y", 30).attr("fill", tokens.muted).text(endLabels[0]);
    g.append("text").attr("x", width - pad).attr("y", 30).attr("text-anchor", "end").attr("fill", tokens.muted).text(endLabels[1]);
  }
  return svg.node();
}

let measurer;
/** The drawn width of a string in a CSS font, or an estimate where there is no canvas. */
function textWidth(text, font) {
  try {
    measurer ??= document.createElement("canvas").getContext("2d");
    measurer.font = font;
    return measurer.measureText(text).width;
  } catch {
    return String(text).length * 6.4;
  }
}

/**
 * A key for marks: items [{kind, label, color}], kind one of line, dotted, hollow,
 * square, band, rule, hatch, outline, disc, ring. Wraps to the width given.
 */
export function markLegend({ items, width, tokens }) {
  const charW = 6.4, rowH = 20, lineH = 14, gap = 18, sw = 26;
  // A label wider than the key is broken at spaces into lines, so a phone shows all of it. The
  // label is measured, since charW (which only spaces the items along a row) runs wide.
  const room = (width - sw - 6) * 0.97;
  const fits = (text) => textWidth(text, `11px ${tokens.font}`) <= room;
  const wrap = (label) => {
    if (fits(label)) return [label];
    const lines = [];
    for (const word of String(label).split(" ")) {
      const last = lines[lines.length - 1];
      if (last !== undefined && fits(`${last} ${word}`)) lines[lines.length - 1] = `${last} ${word}`;
      else lines.push(word);
    }
    return lines;
  };
  let x = 0, y = 0, extra = 0;
  const placed = items.map((it) => {
    const lines = wrap(it.label);
    const w = lines.length > 1 ? width : sw + 6 + it.label.length * charW;
    if (x > 0 && x + w > width) { x = 0; y += rowH + extra; extra = 0; }
    const at = { ...it, lines, x, y };
    extra = Math.max(extra, (lines.length - 1) * lineH);
    x += w + gap;
    return at;
  });
  const height = y + rowH + extra;
  const svg = d3.create("svg").attr("xmlns", SVGNS).attr("width", width).attr("height", height)
    .attr("viewBox", [0, 0, width, height]).attr("font-family", tokens.font).attr("font-size", 11);
  const pid = `lhatch-${Math.random().toString(36).slice(2, 8)}`;
  const pat = svg.append("defs").append("pattern").attr("id", pid).attr("patternUnits", "userSpaceOnUse")
    .attr("width", 6).attr("height", 6).attr("patternTransform", "rotate(45)");
  pat.append("rect").attr("width", 6).attr("height", 6).attr("fill", tokens.bg);
  pat.append("line").attr("x1", 0).attr("y1", 0).attr("x2", 0).attr("y2", 6).attr("stroke", tokens.hatch).attr("stroke-width", 1.6);
  for (const it of placed) {
    const g = svg.append("g").attr("transform", `translate(${it.x},${it.y + rowH / 2})`);
    const c = it.color ?? tokens.fg;
    if (it.kind === "line" || it.kind === "dotted") {
      g.append("line").attr("x1", 0).attr("x2", sw).attr("stroke", c).attr("stroke-width", 2)
        .attr("stroke-dasharray", it.kind === "dotted" ? "1.5,3.5" : null).attr("stroke-linecap", "round");
    } else if (it.kind === "hollow" || it.kind === "ring") {
      g.append("circle").attr("cx", sw / 2).attr("r", 4).attr("fill", tokens.bg).attr("stroke", c).attr("stroke-width", 1.6);
    } else if (it.kind === "disc") {
      g.append("circle").attr("cx", sw / 2).attr("r", 4.5).attr("fill", c).attr("stroke", tokens.muted).attr("stroke-width", 0.5);
    } else if (it.kind === "block") {
      g.append("rect").attr("x", 4).attr("y", -6).attr("width", sw - 8).attr("height", 12).attr("fill", c)
        .attr("fill-opacity", it.opacity ?? 1);
    } else if (it.kind === "square") {
      g.append("rect").attr("x", sw / 2 - 3.5).attr("y", -3.5).attr("width", 7).attr("height", 7).attr("fill", c);
    } else if (it.kind === "band") {
      g.append("rect").attr("x", 0).attr("y", -7).attr("width", sw).attr("height", 14).attr("fill", tokens.band);
    } else if (it.kind === "rule") {
      g.append("line").attr("x1", sw / 2).attr("x2", sw / 2).attr("y1", -8).attr("y2", 8).attr("stroke", c);
    } else if (it.kind === "hatch" || it.kind === "outline") {
      g.append("rect").attr("x", 2).attr("y", -7).attr("width", sw - 4).attr("height", 14)
        .attr("fill", it.kind === "hatch" ? `url(#${pid})` : tokens.bg).attr("stroke", tokens.muted).attr("stroke-width", 0.7);
    }
    const text = g.append("text").attr("x", sw + 6).attr("dy", "0.35em").attr("fill", tokens.fg);
    it.lines.forEach((line, i) => text.append("tspan").attr("x", sw + 6).attr("dy", i ? lineH : null).text(line));
  }
  return svg.node();
}

/** One standalone SVG of a chart's title, the chart and its key, for the download button. */
export function bundleSVG({ title, note, parts, tokens }) {
  const pad = 12, titleH = 22, noteH = note ? 18 : 0;
  const sizes = parts.map((s) => [+s.getAttribute("width") || s.getBoundingClientRect().width,
    +s.getAttribute("height") || s.getBoundingClientRect().height]);
  const width = Math.ceil(d3.max(sizes, (d) => d[0]) + 2 * pad);
  let y = pad + titleH + noteH;
  const out = document.createElementNS(SVGNS, "svg");
  out.setAttribute("xmlns", SVGNS);
  out.setAttribute("font-family", tokens.font);
  const bg = document.createElementNS(SVGNS, "rect");
  bg.setAttribute("width", "100%"); bg.setAttribute("height", "100%"); bg.setAttribute("fill", tokens.bg);
  out.append(bg);
  const t = document.createElementNS(SVGNS, "text");
  t.setAttribute("x", pad); t.setAttribute("y", pad + 14); t.setAttribute("font-size", 15);
  t.setAttribute("font-weight", 600); t.setAttribute("fill", tokens.fg); t.textContent = title;
  out.append(t);
  if (note) {
    const n = document.createElementNS(SVGNS, "text");
    n.setAttribute("x", pad); n.setAttribute("y", pad + titleH + 12); n.setAttribute("font-size", 11);
    n.setAttribute("fill", tokens.muted); n.textContent = note;
    out.append(n);
  }
  parts.forEach((s, i) => {
    const c = s.cloneNode(true);
    c.setAttribute("x", pad); c.setAttribute("y", y);
    c.setAttribute("width", sizes[i][0]); c.setAttribute("height", sizes[i][1]);
    c.querySelectorAll("[aria-label=tip]").forEach((e) => e.remove());
    out.append(c);
    y += sizes[i][1] + 8;
  });
  out.setAttribute("width", width); out.setAttribute("height", Math.ceil(y + pad));
  out.setAttribute("viewBox", `0 0 ${width} ${Math.ceil(y + pad)}`);
  return new XMLSerializer().serializeToString(out);
}

export function downloadText(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = name;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// --- keyboard reach for a chart's marks ---------------------------------

let announcer;
/** Say `text` to a screen reader through one polite live region for the page. */
function announce(text) {
  if (!announcer) {
    announcer = document.createElement("div");
    announcer.className = "visually-hidden";
    announcer.setAttribute("aria-live", "polite");
    document.body.append(announcer);
  }
  announcer.textContent = text;
}

/**
 * One tab stop for a chart's marks: the SVG takes focus, the arrow keys step through
 * `items` in the order given, Home and End go to either end, Enter opens the current
 * item as a click would, and Escape lets go. The current mark is ringed and raised,
 * the shared tooltip shows at it, and the live region reads it. `elementOf(item)` is
 * the mark's SVG element; `html(item)` the tooltip's HTML; `open(item)` returns false
 * when the item cannot be opened, and the region says so with `noOpen`.
 */
function keyboardReach(svg, { items, label, elementOf, html, open, noOpen }) {
  if (!items.length) return;
  svg.setAttribute("tabindex", "0");
  svg.setAttribute("role", "group");
  svg.setAttribute("aria-label", `${label} Use the arrow keys to move from one to the next and Enter to open it.`);
  svg.setAttribute("aria-keyshortcuts", "ArrowLeft ArrowRight Home End Enter Escape");
  let at = -1;
  const text = (item) => {
    const div = document.createElement("div");
    div.innerHTML = html(item).replace(/<br\s*\/?>|<hr\s*\/?>/g, ". ");
    return div.textContent;
  };
  const clear = () => {
    svg.querySelectorAll(".kbd-current").forEach((el) => el.classList.remove("kbd-current"));
    hideTip();
  };
  const show = (i) => {
    clear();
    at = Math.max(0, Math.min(items.length - 1, i));
    const el = elementOf(items[at]);
    el.classList.add("kbd-current");
    el.parentNode.append(el);  // drawn last, so its ring is not under a neighbor
    const r = el.getBoundingClientRect();
    showTip(html(items[at]), { clientX: r.x + r.width / 2, clientY: r.y + r.height / 2 });
    announce(`${text(items[at])}. ${at + 1} of ${items.length}.`);
  };
  svg.addEventListener("focus", () => { if (svg.matches(":focus-visible")) show(at < 0 ? 0 : at); });
  svg.addEventListener("blur", clear);
  svg.addEventListener("keydown", (e) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (step) show(at < 0 ? 0 : at + step);
    else if (e.key === "Home") show(0);
    else if (e.key === "End") show(items.length - 1);
    else if ((e.key === "Enter" || e.key === " ") && at >= 0) {
      if (open(items[at]) === false) announce(noOpen ?? "This one does not open a page.");
    } else if (e.key === "Escape") { clear(); return; }
    else return;
    e.preventDefault();
  });
}

const escText = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// --- the shared tooltip for D3-drawn marks (Plot draws its own) --------------------

let tipEl;
export function showTip(html, event) {
  if (!tipEl) {
    tipEl = document.createElement("div");
    tipEl.className = "tip";
    tipEl.setAttribute("role", "tooltip");
    document.body.append(tipEl);
  }
  tipEl.innerHTML = html;
  tipEl.hidden = false;
  const { innerWidth: W } = window;
  const r = tipEl.getBoundingClientRect();
  const left = Math.min(event.clientX + 14, W - r.width - 8);
  tipEl.style.left = `${Math.max(8, left)}px`;
  tipEl.style.top = `${event.clientY + 16}px`;
}
export function hideTip() { if (tipEl) tipEl.hidden = true; }

