// The charts (docs/site/design.md, *Charts*): counts over months on a y axis from zero,
// the shutdown as one shaded band and July 2025 (and any series break) as a rule, each
// labeled on the chart; the within-state map; the home page's tiles. Every value drawn
// is a field of the page's JSON; this module only places it.
import * as Plot from "https://cdn.jsdelivr.net/npm/@observablehq/plot@0.6.17/+esm";
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { fmtInt, fmtMonth, monthDate, monthIndex } from "./format.js";

const SVGNS = "http://www.w3.org/2000/svg";
const HALF_MONTH = 15 * 864e5;

/** The theme's colors and font, read from the stylesheet's custom properties. */
export function tokens() {
  const cs = getComputedStyle(document.documentElement);
  const v = (n) => cs.getPropertyValue(`--${n}`).trim();
  return {
    bg: v("bg"), fg: v("fg"), muted: v("muted"), rule: v("rule"), surface: v("surface"),
    blue: v("blue"), blueAlt: v("blue-alt"), orange: v("orange"), gray: v("gray"), band: v("band"),
    seqLo: v("seq-lo"), seqHi: v("seq-hi"), riseHi: v("rise-hi"),
    hatch: v("hatch"), font: v("font"), stack: [1, 2, 3, 4, 5].map((i) => v(`stack-${i}`)), under: parseFloat(v("under")) || 0.42,
  };
}

let measurer;
function textWidth(text, px = 12) {
  measurer ??= document.createElement("canvas").getContext("2d");
  measurer.font = `${px}px ${tokens().font}`;
  return measurer.measureText(text).width;
}

function plotStyle(t) {
  return { background: t.bg, color: t.fg, fontFamily: t.font, fontSize: "12px", overflow: "visible" };
}

/**
 * What every time chart shares: the x scale over [start, end], the shutdown band and the
 * rules, each labeled above the plot. Labels go in the row just above the plot where they
 * fit without meeting another label, leaving the frame or lying across another rule; one
 * that fits nowhere goes a row up and its rule is drawn up to it, so the two read as one.
 * This placement is the only arithmetic here.
 */
function timeFrame({ start, end, width, band, rules = [], t, marginLeft = 46, marginRight = 16 }) {
  const x0 = new Date(+monthDate(start) - HALF_MONTH), x1 = new Date(+monthDate(end) + HALF_MONTH);
  const plotW = width - marginLeft - marginRight;
  const px = (d) => marginLeft + plotW * ((d - x0) / (x1 - x0));
  const before = [], labels = [];
  if (band) {
    const b0 = new Date(`${band.from}T00:00Z`), b1 = new Date(`${band.to}T00:00Z`);
    if (b1 > x0 && b0 < x1) {
      before.push(Plot.rect([0], { x1: () => b0, x2: () => b1, fill: t.band }));
      labels.push({ text: band.label, a: px(b0), b: px(b1), kind: "band" });
    }
  }
  const ruleAts = [];
  for (const r of rules) {
    const at = monthDate(r.month);
    if (at < x0 || at > x1) continue;
    const rule = { at, x: px(at) };
    ruleAts.push(rule);
    labels.push({ text: r.label, a: rule.x, b: rule.x, kind: "rule", rule });
  }
  const GAP = 8;
  const spanOf = (o) => (o.anchor === "end" ? [o.x - o.w, o.x] : o.anchor === "middle" ? [o.x - o.w / 2, o.x + o.w / 2] : [o.x, o.x + o.w]);
  const optionsOf = (l) => {
    const w = textWidth(l.text) + 2;
    return l.kind === "rule"
      ? [{ x: l.a - 4, anchor: "end", text: l.text, w }, { x: l.a + 4, anchor: "start", text: l.text, w }]
      : [{ x: l.a, anchor: "start", text: l.text, w }, { x: (l.a + l.b) / 2, anchor: "middle", text: l.text, w }, { x: l.b, anchor: "end", text: l.text, w }];
  };
  const ordered = [...labels].sort((p, q) => p.a - q.a);
  const layout = (raised) => {
    const row0 = [], out = [], failed = [];
    const lines = (l) => ruleAts.filter((r) => r !== l.rule).map((r) => r.x);
    const clear = (l, a, b) => a >= 2 && b <= width - 2 && row0.every(([c, d]) => b + GAP <= c || a - GAP >= d)
      && lines(l).every((x) => b < x - 3 || a > x + 3);
    for (const l of ordered) {
      if (raised.has(l)) continue;
      let pick = optionsOf(l).find((o) => clear(l, ...spanOf(o)));
      if (!pick && l.kind === "band") {
        // Slide the band's label into the free stretch around the band, if one is wide enough.
        const walls = [2, width - 2, ...lines(l).flatMap((x) => [x - 4, x + 4]), ...row0.flatMap(([c, d]) => [c - GAP, d + GAP])];
        const mid = (l.a + l.b) / 2;
        const lo = Math.max(...walls.filter((x) => x <= mid)), hi = Math.min(...walls.filter((x) => x >= mid));
        const w = textWidth(l.text) + 2;
        const slid = { x: Math.min(Math.max(mid - w / 2, lo), hi - w), anchor: "start", text: l.text, w };
        if (hi - lo >= w && clear(l, ...spanOf(slid))) pick = slid;
      }
      if (pick) { row0.push(spanOf(pick)); out.push({ ...pick, row: 0 }); } else failed.push(l);
    }
    return { out, failed };
  };
  const raised = new Set();
  let placed = [];
  for (let pass = 0; pass < labels.length + 1; pass++) {
    const { out, failed } = layout(raised);
    placed = out;
    if (!failed.length) break;
    raised.add(failed[failed.length - 1]);
  }
  let topRow = 0;
  const upper = [];
  for (const l of [...raised].sort((p, q) => p.a - q.a)) {
    const o = optionsOf(l).find((c) => spanOf(c)[0] >= 2 && spanOf(c)[1] <= width - 2) ?? optionsOf(l)[0];
    let row = 1;
    while (upper.some((u) => u.row === row && !(spanOf(o)[1] + GAP <= u.span[0] || spanOf(o)[0] - GAP >= u.span[1]))) row++;
    upper.push({ row, span: spanOf(o) });
    placed.push({ ...o, row });
    if (l.rule) l.rule.lift = Math.max(l.rule.lift ?? 0, row);
    topRow = Math.max(topRow, row);
  }
  const ROW = 18;
  const ruleMarks = ruleAts.map((r) => Plot.ruleX([r.at], { stroke: t.muted, strokeWidth: 1, insetTop: r.lift ? -(r.lift * ROW + 13) : 0 }));
  const marginTop = 10 + (topRow + 1) * ROW;
  const labelMarks = placed.map((l) => Plot.text([l.text], {
    frameAnchor: "top-left", dx: l.x - marginLeft, dy: -5 - l.row * ROW, lineAnchor: "bottom", textAnchor: l.anchor, fill: t.muted,
  }));
  // Ticks: as many as fit without their labels meeting.
  const n = monthIndex(end) - monthIndex(start) + 1;
  const perMonth = plotW / n;
  // A tick a month where a year or less is drawn (a series that began at a recent break).
  const step = [1, 3, 6, 12, 24, 48].find((s) => perMonth * s >= (s >= 12 ? 40 : 72)) ?? 48;
  const ticks = d3.utcMonth.range(monthDate(start), new Date(+monthDate(end) + 864e5))
    .filter((d) => (step >= 12 ? d.getUTCMonth() === 0 && d.getUTCFullYear() % (step / 12) === 0 : d.getUTCMonth() % step === 0));
  const x = { type: "utc", domain: [x0, x1], ticks, tickFormat: d3.utcFormat(step >= 12 ? "%Y" : "%b %Y"), label: null };
  return { x, before, after: [...ruleMarks, ...labelMarks], marginTop, marginLeft, marginRight };
}

/** A line's width and opacity by its weight: "under" is the wide, light line a thin "over" line
 * is drawn on, so both show where the two counts are the same (FNA's under the state's). */
const weightOf = (l, t) => (l.weight === "under" ? { width: 6, opacity: t.under } : l.weight === "over" ? { width: 1.6, opacity: 1 }
  : { width: l.color === "blue" ? 2.2 : 2, opacity: 1 });

/**
 * Lines over months. spec: {title, start, end, lines: [{label, color, weight, labeled, points: [{m, v, z, first, date, when}]}],
 * rules, percent, index, pointLabels: [{month, label}]}. A null v is a gap; a line never runs
 * from one z to another; a point marked first is hollow. A point may carry its own date (a
 * week's last day) and `when`, the words its tooltip names it by; otherwise it is drawn at its
 * month. A point label is written beside its month's point on the line marked `labeled`.
 */
export function lineChart(spec, { width, height = 320, band, range = "all", yFormat, yDomain, shade }) {
  const t = tokens();
  const start = range === "since2023" && spec.start < "2023-01" ? "2023-01" : spec.start;
  const end = spec.end;
  const frame = timeFrame({ start, end, width, band, rules: spec.rules, t });
  const lines = spec.lines.map((l) => ({ ...l, stroke: t[l.color] ?? l.color,
    pts: l.points.filter((p) => p.m >= start && p.m <= end).map((p) => ({ ...p, date: p.date ?? monthDate(p.m), z: p.z ?? "one" })) }));
  const top = d3.max(lines, (l) => d3.max(l.pts, (p) => p.v)) ?? 1;
  // A count's axis reaches at least 10, so a row of zeros or a handful of people has whole-number ticks.
  const floor = spec.percent || spec.index ? 1 : 10;
  const y = yDomain ?? d3.scaleLinear().domain([0, Math.max(top * 1.06, floor)]).nice().domain();
  const marks = [...frame.before];
  if (shade) marks.push(Plot.rect([0], { y1: () => shade[0], y2: () => shade[1], fill: t.band }));
  marks.push(Plot.ruleY([y[0]], { stroke: t.rule }));
  for (const l of lines) {
    // A point with no neighbor in its own series would draw no line; it is a dot instead.
    const isolated = l.pts.filter((p, i) => p.v != null
      && !(l.pts[i - 1]?.v != null && l.pts[i - 1].z === p.z) && !(l.pts[i + 1]?.v != null && l.pts[i + 1].z === p.z));
    const w = weightOf(l, t);
    marks.push(Plot.line(l.pts, { x: "date", y: "v", z: "z", stroke: l.stroke, strokeWidth: w.width, strokeOpacity: w.opacity, curve: "linear",
      strokeLinecap: "round", strokeLinejoin: "round" }));
    marks.push(Plot.dot(isolated.filter((p) => !p.first), { x: "date", y: "v", r: Math.max(3.5, w.width / 2 + 1), fill: l.stroke, fillOpacity: w.opacity }));
  }
  for (const l of lines) {
    marks.push(Plot.dot(l.pts.filter((p) => p.first && p.v != null), { x: "date", y: "v", r: 3.5, fill: t.bg, stroke: l.stroke, strokeWidth: 1.6 }));
  }
  // A month the data labels at its point: a dot there and the label beside it, toward the
  // wider side of the chart, at the point's own height (the line leaves a dip or a jump steeply).
  const named = lines.find((l) => l.labeled);
  const [d0, d1] = frame.x.domain;
  for (const pl of (named ? spec.pointLabels ?? [] : [])) {
    const p = named.pts.find((q) => q.m === pl.month && q.v != null);
    if (!p) continue;
    const at = (p.date - d0) / (d1 - d0);
    const left = at > 0.55;
    // The room on that side of the point, in ems of the chart's 12px text: a label longer than
    // it breaks onto a second line and stays inside the plot (a phone's width).
    const room = (width - frame.marginLeft - frame.marginRight) * (left ? at : 1 - at) - 8;
    marks.push(Plot.dot([p], { x: "date", y: "v", r: 3.2, fill: named.stroke }));
    marks.push(Plot.text([p], { x: "date", y: "v", text: () => pl.label, textAnchor: left ? "end" : "start", dx: left ? -8 : 8,
      lineWidth: Math.max(8, room / 12), fill: t.fg, stroke: t.bg, strokeWidth: 4 }));
  }
  marks.push(...frame.after);
  const fmtV = spec.percent ? (v) => `${v.toFixed(1)}%` : spec.index ? (v) => v.toFixed(1) : fmtInt;
  const at = new Map();
  for (const l of lines) for (const p of l.pts) if (!at.has(+p.date)) at.set(+p.date, { date: p.date, when: p.when ?? fmtMonth(p.m) });
  const tips = [...at.values()].sort((a, b) => a.date - b.date).map(({ date, when }) => {
    const vals = lines.map((l) => [l, l.pts.find((p) => +p.date === +date)]).filter(([, p]) => p?.v != null);
    return { date, y: vals.length ? d3.max(vals, ([, p]) => p.v) : y[1],
      text: [when, ...[...vals].reverse().map(([l, p]) => `${l.label}: ${fmtV(p.v)}`)].join("\n") };
  });
  marks.push(Plot.ruleX(tips, Plot.pointerX({ x: "date", stroke: t.muted, strokeOpacity: 0.6 })));
  marks.push(Plot.tip(tips, Plot.pointerX({ x: "date", y: "y", title: "text", fill: t.bg, stroke: t.rule })));
  return Plot.plot({
    width, height, marginTop: frame.marginTop, marginLeft: frame.marginLeft, marginRight: frame.marginRight, marginBottom: 28,
    style: plotStyle(t), x: frame.x, ariaLabel: spec.title ?? null,
    y: { domain: y, grid: true, label: null, ticks: Math.max(3, Math.round(height / 60)), tickFormat: yFormat ?? (spec.index ? (v) => v : (v) => (Number.isInteger(v) ? d3.format("~s")(v) : "")) },
    marks,
  });
}

/** Stacked bars over months, the first part at the base. rows: [{m, total, parts, tip}]; a row with no parts is not drawn. */
export function barChart({ title, start, end, rows, labels, colors, rules }, { width, height = 300, band }) {
  const t = tokens();
  const frame = timeFrame({ start, end, width, band, rules, t });
  const segs = rows.filter((r) => r.parts && r.m >= start && r.m <= end).flatMap((r) => {
    const at = +monthDate(r.m);
    let y = 0;
    return r.parts.map((v, i) => {
      const seg = { x1: new Date(at - HALF_MONTH + 2 * 864e5), x2: new Date(at + HALF_MONTH - 2 * 864e5), y1: y, y2: y + (v ?? 0), color: colors[i] };
      y += v ?? 0;
      return seg;
    });
  });
  const y = d3.scaleLinear().domain([0, (d3.max(segs, (d) => d.y2) || 1) * 1.04]).nice().domain();
  const tips = rows.filter((r) => r.m >= start && r.m <= end).map((r) => ({ date: monthDate(r.m), y: y[1], text: r.tip }));
  return Plot.plot({
    width, height, marginTop: frame.marginTop, marginLeft: frame.marginLeft, marginRight: frame.marginRight, marginBottom: 28,
    style: plotStyle(t), x: frame.x, color: { type: "identity" }, ariaLabel: title ?? null,
    y: { domain: y, grid: true, label: null, ticks: Math.max(3, Math.round(height / 60)), tickFormat: d3.format("~s") },
    marks: [...frame.before,
      Plot.rect(segs.filter((d) => d.y2 > d.y1), { x1: "x1", x2: "x2", y1: "y1", y2: "y2", fill: "color", insetTop: 0.5, insetBottom: 0.5 }),
      Plot.ruleY([0], { stroke: t.rule }), ...frame.after,
      Plot.ruleX(tips, Plot.pointerX({ x: "date", stroke: t.muted, strokeOpacity: 0.6 })),
      Plot.tip(tips, Plot.pointerX({ x: "date", y: "y", title: "text", fill: t.bg, stroke: t.rule, anchor: "top" }))],
  });
}

/** The key: lines, each at its chart weight, or blocks for bars. items: [{label, color, kind, weight}]. */
export function key(items) {
  const t = tokens();
  const el = document.createElement("div");
  el.className = "keyline";
  for (const it of items) {
    const svg = d3.create("svg").attr("width", 26).attr("height", 12).attr("aria-hidden", "true");
    if (it.kind === "block") svg.append("rect").attr("x", 4).attr("y", 0).attr("width", 18).attr("height", 12).attr("fill", t[it.color] ?? it.color);
    else {
      const w = weightOf(it, t);
      svg.append("line").attr("x1", 3).attr("x2", 23).attr("y1", 6).attr("y2", 6).attr("stroke", t[it.color] ?? it.color)
        .attr("stroke-width", w.width).attr("stroke-opacity", w.opacity).attr("stroke-linecap", "round");
    }
    const span = document.createElement("span");
    span.append(svg.node(), it.label);
    el.append(span);
  }
  return el;
}

function hatchPattern(defs, id, t) {
  const p = defs.append("pattern").attr("id", id).attr("patternUnits", "userSpaceOnUse").attr("width", 6).attr("height", 6).attr("patternTransform", "rotate(45)");
  p.append("rect").attr("width", 6).attr("height", 6).attr("fill", t.bg);
  p.append("line").attr("x1", 0).attr("y1", 0).attr("x2", 0).attr("y2", 6).attr("stroke", t.hatch).attr("stroke-width", 1.6);
}

/**
 * A color ramp on one line with the ticks the data names, and the hatch's meaning beside it. Its
 * colors are `color(v)` sampled along the domain, or the gradient `stops` given ({offset, color}).
 */
export function ramp({ color, stops, domain, ticks, mark, width = 300, hatchLabel, label }) {
  const t = tokens();
  const pad = 4, hw = hatchLabel ? textWidth(hatchLabel, 11) + 60 : 0;
  const total = width + hw;
  // A mark above the bar (the state's own change) takes a row of its own, so it meets no tick label.
  const top = mark ? 16 : 0, height = 34 + top;
  const x = d3.scaleLinear(domain, [pad, width - pad]);
  const svg = d3.create("svg").attr("xmlns", SVGNS).attr("width", total).attr("height", height).attr("viewBox", [0, 0, total, height])
    .attr("font-family", t.font).attr("font-size", 11).attr("fill", t.fg).attr("role", "img").attr("aria-label", label ?? null)
    .style("max-width", "100%").style("height", "auto");
  const gid = `ramp-${Math.random().toString(36).slice(2, 8)}`;
  const defs = svg.append("defs");
  const grad = defs.append("linearGradient").attr("id", gid);
  (stops ?? d3.range(0, 1.0001, 0.02).map((s) => ({ offset: s, color: color(domain[0] + s * (domain[1] - domain[0])) })))
    .forEach((s) => grad.append("stop").attr("offset", s.offset).attr("stop-color", s.color));
  svg.append("rect").attr("x", pad).attr("y", top + 2).attr("width", width - 2 * pad).attr("height", 10).attr("fill", `url(#${gid})`).attr("stroke", t.rule).attr("stroke-width", 0.5);
  // The ends' labels are placed first. A label between them is centered on its tick, or, where
  // that would meet a label already placed, set to one side of it ("0%" beside "−15% or lower"),
  // and is left out, its tick kept, only where neither side fits; the key's words (`label`) say every one.
  const placed = [];
  const order = ticks.map((k, i) => i).sort((a, b) => (a === 0 || a === ticks.length - 1 ? 0 : 1) - (b === 0 || b === ticks.length - 1 ? 0 : 1));
  order.forEach((i) => {
    const k = ticks[i];
    const w = textWidth(k.label, 11), at = x(k.at);
    const spanOf = (anchor) => (anchor === "start" ? [at, at + w] : anchor === "end" ? [at - w, at] : [at - w / 2, at + w / 2]);
    const tries = i === 0 ? ["start"] : i === ticks.length - 1 ? ["end"] : ["middle", "start", "end"];
    svg.append("line").attr("x1", at).attr("x2", at).attr("y1", top + 12).attr("y2", top + 16).attr("stroke", t.fg);
    const anchor = tries.find((a) => {
      const [l, r] = spanOf(a);
      return l >= 0 && r <= width && !placed.some(([p, q]) => l < q + 6 && r > p - 6);
    });
    if (!anchor) return;
    placed.push(spanOf(anchor));
    svg.append("text").attr("x", at).attr("y", top + 28).attr("text-anchor", anchor).text(k.label);
  });
  if (mark) {
    const at = x(mark.at), w = textWidth(mark.label, 11);
    const left = Math.max(0, Math.min(width - w, at - w / 2));
    svg.append("path").attr("d", `M${at - 4},${top - 3}L${at + 4},${top - 3}L${at},${top + 2}Z`).attr("fill", t.fg);
    svg.append("text").attr("x", left).attr("y", top - 5).text(mark.label);
  }
  if (hatchLabel) {
    const pid = `${gid}-h`;
    hatchPattern(defs, pid, t);
    svg.append("rect").attr("x", width + 22).attr("y", top + 1).attr("width", 22).attr("height", 12).attr("fill", `url(#${pid})`).attr("stroke", t.muted).attr("stroke-width", 0.7);
    svg.append("text").attr("x", width + 50).attr("y", top + 11).text(hatchLabel);
  }
  return svg.node();
}

/**
 * The within-state map, Albers (conic equal-area) fitted to the state: a fill per feature, or
 * the hatch where `fillOf` gives none. One tab stop: the arrow keys step through the features
 * from west to east, Enter opens one, and the tooltip and a live region say each.
 */
export function stateMap({ geo, width, fillOf, tipOf, hrefOf, label }) {
  const t = tokens();
  const [[lo0, la0], [lo1, la1]] = d3.geoBounds(geo);
  const proj = d3.geoConicEqualArea().parallels([la0 + (la1 - la0) / 6, la1 - (la1 - la0) / 6]).rotate([-(lo0 + lo1) / 2, 0]);
  proj.fitExtent([[2, 2], [width - 2, Math.min(520, Math.round(width * 1.2)) - 2]], geo);
  const path = d3.geoPath(proj);
  const height = Math.ceil(path.bounds(geo)[1][1]) + 2;
  const svg = d3.create("svg").attr("xmlns", SVGNS).attr("width", width).attr("height", height).attr("viewBox", [0, 0, width, height]);
  const hid = `map-hatch-${Math.random().toString(36).slice(2, 8)}`;
  hatchPattern(svg.append("defs"), hid, t);
  const paths = svg.append("g").selectAll("path").data(geo.features).join("path").attr("d", path)
    .attr("fill", (f) => fillOf(f) ?? `url(#${hid})`)
    .attr("stroke", (f) => (fillOf(f) == null ? t.muted : t.rule)).attr("stroke-width", 0.6)
    .style("cursor", (f) => (hrefOf(f) ? "pointer" : null))
    .on("pointermove", (event, f) => showTip(tipOf(f), event))
    .on("pointerleave", hideTip)
    .on("click", (event, f) => { const href = hrefOf(f); if (href) { hideTip(); location.hash = href; } });
  const pathOf = new Map(paths.nodes().map((el, i) => [geo.features[i], el]));
  const items = geo.features.map((f) => [f, path.centroid(f)]).sort((a, b) => a[1][0] - b[1][0] || a[1][1] - b[1][1]).map(([f]) => f);
  keyboardReach(svg.node(), {
    items, label, elementOf: (f) => pathOf.get(f), text: tipOf,
    open: (f) => { const href = hrefOf(f); if (!href) return false; hideTip(); location.hash = href; return true; },
  });
  return svg.node();
}

/** A tile's sparkline: values over its months, from zero, in FNA's orange. */
export function sparkline(values, { width = 64, height = 26, color }) {
  const x = d3.scaleLinear([0, Math.max(1, values.length - 1)], [1, width - 1]);
  const y = d3.scaleLinear([0, d3.max(values) || 1], [height - 1.5, 2]);
  const line = d3.line().defined((d) => d != null).x((d, i) => x(i)).y((d) => y(d));
  const svg = d3.create("svg").attr("width", width).attr("height", height).attr("viewBox", [0, 0, width, height]).attr("aria-hidden", "true");
  svg.append("line").attr("x1", 0).attr("x2", width).attr("y1", height - 0.5).attr("y2", height - 0.5).attr("stroke", "currentColor").attr("stroke-opacity", 0.3);
  svg.append("path").attr("d", line(values)).attr("fill", "none").attr("stroke", color).attr("stroke-width", 1.4)
    .attr("stroke-linejoin", "round").attr("stroke-linecap", "round");
  return svg.node();
}

// --- keyboard reach and the tooltip ----------------------------------------------------

let announcer;
function announce(text) {
  if (!announcer) {
    announcer = document.createElement("div");
    announcer.className = "visually-hidden";
    announcer.setAttribute("aria-live", "polite");
    document.body.append(announcer);
  }
  announcer.textContent = text;
}

function keyboardReach(svg, { items, label, elementOf, text, open }) {
  if (!items.length) return;
  svg.setAttribute("tabindex", "0");
  svg.setAttribute("role", "group");
  svg.setAttribute("aria-label", label);
  let at = -1;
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
    showTip(text(items[at]), { clientX: r.x + r.width / 2, clientY: r.y + r.height / 2 });
    announce(`${text(items[at])}. ${at + 1} of ${items.length}.`);
  };
  svg.addEventListener("focus", () => { if (svg.matches(":focus-visible")) show(at < 0 ? 0 : at); });
  svg.addEventListener("blur", clear);
  svg.addEventListener("keydown", (e) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (step) show(at < 0 ? 0 : at + step);
    else if (e.key === "Home") show(0);
    else if (e.key === "End") show(items.length - 1);
    else if ((e.key === "Enter" || e.key === " ") && at >= 0) open(items[at]);
    else if (e.key === "Escape") { clear(); return; }
    else return;
    e.preventDefault();
  });
}

let tipEl;
/** The shared tooltip for the map's features (Plot draws its own for the charts). */
export function showTip(text, event) {
  if (!tipEl) {
    tipEl = document.createElement("div");
    tipEl.className = "tip";
    tipEl.setAttribute("role", "tooltip");
    document.body.append(tipEl);
  }
  tipEl.textContent = text;
  tipEl.hidden = false;
  const r = tipEl.getBoundingClientRect();
  tipEl.style.left = `${Math.max(8, Math.min(event.clientX + 14, window.innerWidth - r.width - 8))}px`;
  tipEl.style.top = `${event.clientY + 16}px`;
}
export function hideTip() { if (tipEl) tipEl.hidden = true; }

/** Save text as a file the reader downloads. */
export function downloadText(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = name;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
