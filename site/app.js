// The page: hash router, data loading and the three levels (docs/site/design.md,
// *The three levels*). Every number printed is a field of a file under data/site/;
// this module filters, sorts and formats them and leaves the arithmetic to the
// pipeline (*Data contract*).
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { feature } from "https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/+esm";
import { bundleSVG, downloadText, hideTip, mapChart, markLegend, niceDomain, panelChart, pathChart, rampLegend, showTip, stripChart } from "./charts.js";
import { rankedList, tileGrid } from "./tiles.js";
import { fmtDate, fmtInt, fmtMonth, fmtMonthShort, fmtPct, fmtPts, fmtRatio, fmtRuns, fmtShare, inAxis, monthDate } from "./format.js";
import { CONTACT, mailtoURL, reportHash, reportMessage, reportPrefill } from "./report.js";

const DATA = "../data/site/";
const MEASURE_LABEL = { persons: "Persons", households: "Households", persons_adults: "Adults", persons_children: "Children" };
const PAGE_ORDER = ["persons", "households", "persons_adults", "persons_children"];
const CHANNEL_WORDS = {
  coverage: "drawn as a gap in a line, a hollow mark on the strip or hatching on the map",
  event: "drawn as a dotted segment",
  pair: "said in the headline block",
  series: "said in the note under the chart",
  band: "drawn as the shaded band",
  revision: "drawn as a hollow point",
  note: "in the tables only",
};

// --- data ----------------------------------------------------------------------

const cache = new Map();
function load(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(DATA + path).then((r) => {
      if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
      return r.json();
    }));
  }
  return cache.get(path);
}

// --- DOM helpers ------------------------------------------------------------------

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs ?? {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false) el.append(c instanceof Node ? c : String(c));
  return el;
}

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function tokens() {
  const cs = getComputedStyle(document.documentElement);
  const v = (n) => cs.getPropertyValue(`--${n}`).trim();
  return {
    bg: v("bg"), fg: v("fg"), muted: v("muted"), rule: v("rule"), surface: v("surface"),
    blue: v("blue"), blueAlt: v("blue-alt"), orange: v("orange"), gray: v("gray"), band: v("band"),
    seqLo: v("seq-lo"), seqHi: v("seq-hi"), divNeg: v("div-neg"), divMid: v("div-mid"), divPos: v("div-pos"),
    hatch: v("hatch"), font: v("font"),
    stack: [1, 2, 3, 4, 5].map((i) => v(`stack-${i}`)),
  };
}

function axisMonths(axis) {
  return d3.utcMonth.range(new Date(`${axis.start}-01T00:00Z`), d3.utcMonth.offset(new Date(`${axis.end}-01T00:00Z`), 1))
    .map((d) => d.toISOString().slice(0, 7));
}

/** "Kane County and Kendall County", each name carrying its FIPS code on hover. */
function countyList(counties) {
  const n = counties.length;
  return counties.flatMap((c, i) => [
    i === 0 ? "" : i === n - 1 ? (n > 2 ? ", and " : " and ") : ", ",
    h("span", { title: c.fips }, c.name ?? c.fips),
  ]);
}

const unitHash = (uid) => `#/unit/${uid.split(":")[0]}/${uid.split(":").slice(1).join(":")}`;

// Flags in their own channel (design, *Encodings*): each page collects the flags it
// shows and glosses every one of them in its legend from dictionary.json.
class Flags {
  constructor(dict, words = {}) { this.dict = dict; this.seen = new Set(); this.words_ = { ...CHANNEL_WORDS, ...words }; }
  channel(f) { return this.dict.flags[f]?.channel; }
  gloss(f) { return this.dict.flags[f]?.gloss ?? ""; }
  add(...fs) { for (const f of fs.flat()) if (f && this.dict.flags[f]) this.seen.add(f); }
  has(flags, channel) { return (flags ?? []).some((f) => this.channel(f) === channel); }
  word(f) { this.add(f); return h("span", { class: "flag", title: this.gloss(f) }, f); }
  words(fs) { return (fs ?? []).flatMap((f, i) => (i ? [" ", this.word(f)] : [this.word(f)])); }
  legend() {
    const fs = [...this.seen].sort();
    if (!fs.length) return null;
    return h("section", { class: "legend", id: "chart-flags" },
      h("h2", {}, "Flags on this page"),
      h("p", { class: "muted" }, "Words the panel attaches to a month or a cell, in the glosses of the data dictionary."),
      h("dl", {}, fs.flatMap((f) => [
        h("dt", {}, h("span", { class: "flag" }, f)),
        h("dd", {}, this.gloss(f), " ", h("span", { class: "muted" }, `(${this.words_[this.channel(f)] ?? this.channel(f)})`)),
      ])));
  }
}

// A state's caveats in words, shared by its own page and the known-issues page so the
// two say the same thing in the same way.

/** Pair flags, each with the months it marks as runs: runs is [[flag, months], ...]. */
function pairFlagList(flags, runs) {
  return runs.length ? h("ul", { class: "pair-flags" }, runs.map(([f, months]) => h("li", {}, flags.word(f), ": ", fmtRuns(months)))) : null;
}

/** Flags that describe the whole series, each with its gloss. */
function seriesFlagList(flags, fs) {
  return fs.length ? [h("p", {}, "Throughout the series:"),
    h("ul", { class: "flag-list" }, [...fs].sort().map((f) => h("li", {}, flags.word(f), flags.gloss(f))))] : null;
}

/** Why no change from July 2025 is printed, from the headline's segment fields, and the
 * month the state's chart starts from (null where nothing more needs saying). */
function noChangeWords(name, { segment, baseline_month: base, baseline_is_2025_07: fixed }) {
  if (segment === "after_series_break") {
    return [`${name}'s current series begins in ${fmtMonth(base)}, after a change in the count's definition, and has no July 2025 value, so no change from July 2025 is printed.`,
      `The chart draws that series from ${fmtMonth(base)}.`];
  }
  if (fixed) return ["No month after July 2025 is held by both series without a flag that rules it out as an end month, so no change is printed.", null];
  return [`${name}'s series begins in ${fmtMonth(base)} and has no July 2025 value, so no change from July 2025 is printed.`, `The chart draws it from ${fmtMonth(base)}.`];
}

/** Hand-written text in which a backticked word is a flag (docs/site/known-issues.yaml). */
function flagText(flags, text) {
  return text.split("`").map((part, i) => (i % 2 ? flags.word(part) : part));
}

/** A chart's frame: title, permalink, SVG download, the chart slot and its key. */
function chartSection(ctx, { id, title, provenance, level = "h2" }) {
  const titleEl = h(level, {}, title);
  const slot = h("div", { class: "chart" });
  const key = h("div", { class: "key" });
  const notes = h("div", { class: "notes" });
  const download = () => {
    const parts = [...slot.querySelectorAll(":scope > svg"), ...key.querySelectorAll(":scope > svg")];
    if (!parts.length) return;
    downloadText(`${ctx.slug}-${id}.svg`, bundleSVG({ title: titleEl.textContent, note: provenance, parts, tokens: tokens() }), "image/svg+xml");
  };
  const tools = h("div", { class: "chart-tools" }, h("span", { class: "quiet" },
    h("a", { href: `#${ctx.path}?chart=${id}`, class: "permalink" }, "Permalink"),
    h("button", { type: "button", onclick: download }, "Download SVG")));
  const section = h("section", { class: "chart-section", id: `chart-${id}` },
    h("div", { class: "chart-head" }, titleEl, tools), slot, key, notes);
  return { section, slot, key, notes, titleEl, tools };
}

function width(el) { return Math.max(260, Math.floor(el.clientWidth || 640)); }

function provenanceLine(built) {
  return `SNAP county panel, build ${built.panel_sha256.slice(0, 12)}; FNA data as of ${built.fns_data_as_of}.`;
}

function toggle(name, options, value, onChange) {
  return h("div", { class: "toggle", role: "radiogroup", "aria-label": name },
    options.map(([v, label]) => h("button", {
      type: "button", role: "radio", "aria-checked": String(v === value), class: v === value ? "on" : null,
      onclick: () => onChange(v),
    }, label)));
}

const UI = new Map();
function uiFor(path, defaults) {
  if (!UI.has(path)) UI.set(path, { ...defaults });
  return UI.get(path);
}

/** The download block and the flag legend, one reference region at the foot of a page. */
function endmatter(...sections) {
  const kids = sections.filter(Boolean);
  return h("div", { class: `endmatter${kids.length > 1 ? " two" : ""}` }, kids);
}

const METHODS = "../docs/methods.md";
const CC_BY = "https://creativecommons.org/licenses/by/4.0/";

function downloads(items, foot) {
  return h("section", { class: "downloads", id: "chart-downloads" },
    h("h2", {}, "Data"),
    h("ul", {}, items.map(([label, href, extra]) => h("li", {},
      typeof href === "function" ? h("button", { type: "button", class: "linklike", onclick: href }, label) : h("a", { href, download: "" }, label),
      extra ? [" ", h("span", { class: "muted" }, extra)] : null))),
    foot ? h("p", { class: "muted" }, foot) : null);
}

/** The Data block's last line: the methods note and the licenses (README.md, "License"). */
function dataFoot() {
  return [h("a", { href: METHODS }, "How the panel is built"), ", the methods note. Code is under the MIT License; the panel, this page's data and the documentation are under ",
    h("a", { href: CC_BY }, "CC BY 4.0"), ": use them for anything, with attribution. The archived state files are redistributed as the agencies published them; rights in them stay with the agencies."];
}

/** A link to the report form, filled from the view as it stands when the reader follows
 * it (a measure toggled after the page drew is the one sent): ctx.report, which each
 * level's build sets, gives the view's state, unit, month and measure; over replaces
 * any of them for a link beside one particular number. */
function reportLink(ctx, text = "Report a number that looks wrong", over = {}) {
  const href = () => reportHash({ ...ctx.report?.(), ...over });
  const a = h("a", { href: href(), class: "report-link" }, text);
  a.addEventListener("click", () => { a.href = href(); });
  return a;
}

/** Points for one line over the axis: every axis month present, null where the field is null. */
function points(axis, byMonth, pick) {
  return axisMonths(axis).map((m) => {
    const r = byMonth.get(m);
    return { month: m, ...(r ? pick(r) : { y: null, z: "none" }) };
  });
}

// --- level 0: the country ----------------------------------------------------------

async function loadCountry() {
  const [nat, dict] = await Promise.all([load("national.json"), load("dictionary.json")]);
  return { nat, dict };
}

function buildCountry(ctx, { nat, dict }, main) {
  const t = tokens();
  const axis = nat.axis;
  const flags = new Flags(dict);
  const ui = uiFor(ctx.path, { layout: "grid" });
  const natRows = new Map(nat.path.map((p) => [p.month, p]));

  main.append(h("header", { class: "intro" },
    h("h1", {}, "SNAP participation by state and county, month by month"),
    h("p", {}, "SNAP, the Supplemental Nutrition Assistance Program, is the federal program that pays for food for people with low incomes. ",
      "FNA, the US Department of Agriculture's Food and Nutrition Administration (the Food and Nutrition Service until June 2026), runs SNAP and publishes every state's monthly count."),
    h("p", {}, "Every chart shows the number of people receiving SNAP as a change from July 2025, the fixed baseline. ",
      "A state with a county or office series opens to its own page; from there each county or office has a page of its own."),
    h("p", {}, "The counts are each state's own, and their definitions differ, so a level in one state is not comparable with a level in another. Changes within a state are. ",
      h("a", { href: METHODS }, "How the panel is built"), " says what each series is and what it can and cannot compare.")));

  // 1. The national path.
  const sec = chartSection(ctx, { id: "national", title: "Persons in all 51 jurisdictions, change from July 2025 (FNA)", provenance: provenanceLine(nat.built_from) });
  main.append(sec.section);
  const pts = points(axis, natRows, (p) => ({ y: p.change_pct, z: "n", event: false, revision: p.preliminary || p.initial }));
  const latest = [...pts].reverse().find((p) => p.y != null);
  const latestRow = natRows.get(latest.month);
  const status = latestRow.preliminary ? "preliminary" : latestRow.initial ? "initial" : null;
  ctx.report = () => ({ month: latest.month, measure: "persons" });
  flags.add(axis.band.flag);
  if (pts.some((p) => natRows.get(p.month)?.preliminary)) flags.add("fns_preliminary");
  if (pts.some((p) => natRows.get(p.month)?.initial)) flags.add("fns_initial");
  sec.slot.append(pathChart({
    axis, width: width(sec.slot), height: 280, tokens: t, yDomain: niceDomain(pts.map((p) => p.y)),
    lines: [{ label: "All 51 jurisdictions", color: t.orange, width: 2.2, points: pts }],
    annotation: { month: latest.month, y: latest.y, color: t.fg, text: `${fmtPct(latest.y)}, ${fmtMonth(latest.month)}${status ? ` (${status})` : ""}` },
    tipText: (m) => {
      const r = natRows.get(m);
      return `${fmtMonth(m)}\nAll 51 jurisdictions: ${r?.change_pct == null ? "no figure yet" : fmtPct(r.change_pct)}${r?.preliminary ? "\nfns_preliminary" : ""}${r?.initial ? "\nfns_initial" : ""}`;
    },
  }));
  sec.key.append(markLegend({ width: width(sec.slot), tokens: t, items: [
    { kind: "line", color: t.orange, label: "All 51 jurisdictions, FNA persons" },
    { kind: "hollow", color: t.orange, label: "FNA figure preliminary or initial" },
    { kind: "band", label: "Funding lapse, October 1 to November 12, 2025 (shaded October to December)" },
    { kind: "rule", label: "July 2025 baseline" },
  ] }));

  // 2. The tile grid.
  const js = nat.jurisdictions;
  const deepest = d3.min(js, (j) => j.change_pct);
  const fill = d3.scaleSequential([0, deepest], d3.interpolateLab(t.seqLo, t.seqHi)).clamp(true);
  const natPts = pts.map((p) => ({ month: p.month, y: p.y }));
  const yDomain = niceDomain([...natPts.map((p) => p.y), ...js.flatMap((j) => j.months.filter((r) => inAxis(r.month, axis)).map((r) => r.change_pct))], 0.02);
  const natAt = (m) => natRows.get(m)?.change_pct;
  const latestMonths = [...new Set(js.map((j) => j.latest_month))].sort();
  // When every jurisdiction's latest figure has the same status, a mark on every
  // tile distinguishes nothing; the key says it once (tiles.js, marks).
  const statuses = [...new Set(js.map((j) => j.latest_status ?? "final"))];
  const uniformStatus = statuses.length === 1 && latestMonths.length === 1 && js[0].latest_status != null;
  const tipHtml = (j) => `<strong>${esc(j.name)}</strong><br>FNA persons, ${fmtMonth(axis.baseline)} to ${fmtMonth(j.latest_month)}: <b>${fmtPct(j.change_pct)}</b>${j.latest_status ? ` (${j.latest_status})` : ""}`
    + `<br>All 51 jurisdictions, same months: <b>${fmtPct(natAt(j.latest_month))}</b>`
    + `<br><span class="muted">${j.has_panel_series ? "County or office series on this page" : "FNA state totals only"}</span>`;
  const note = h("p", { class: "pick-note", "aria-live": "polite" });
  const onPick = (j) => { note.textContent = `${j.name}: the panel holds FNA state totals only, so it has no state page.`; };
  const grid = chartSection(ctx, { id: "states", title: "Persons in each jurisdiction, change from July 2025 (FNA)", provenance: provenanceLine(nat.built_from) });
  main.append(grid.section);
  const opts = { jurisdictions: js, national: natPts, axis, yDomain, fill, tokens: t, onPick, tipHtml, onTip: showTip, offTip: hideTip, uniformStatus };
  const drawTiles = () => {
    grid.slot.replaceChildren(
      h("div", { class: `layout layout-${ui.layout}` }, tileGrid(opts), rankedList(opts)));
  };
  const layoutToggle = toggle("Layout", [["grid", "Map grid"], ["list", "Ranked list"]], ui.layout, (v) => {
    ui.layout = v;
    grid.tools.querySelectorAll(".toggle button").forEach((b, i) => {
      const on = ["grid", "list"][i] === v;
      b.classList.toggle("on", on); b.setAttribute("aria-checked", String(on));
    });
    drawTiles();
  });
  layoutToggle.classList.add("layout-toggle");
  grid.tools.prepend(layoutToggle);
  drawTiles();
  if (js.some((j) => j.latest_status === "preliminary")) flags.add("fns_preliminary");
  if (js.some((j) => j.latest_status === "initial")) flags.add("fns_initial");
  const kw = Math.min(width(grid.slot), 620);
  grid.key.append(
    rampLegend({ color: fill, domain: [Math.floor(deepest), 0], ticks: d3.ticks(deepest, 0, 5), width: Math.min(kw, 360), tokens: t,
      label: `Tile fill: FNA persons, change from July 2025 to ${latestMonths.map(fmtMonth).join(" or ")}` }),
    markLegend({ width: kw, tokens: t, items: [
      { kind: "line", color: t.orange, label: "The jurisdiction, FNA persons" },
      { kind: "line", color: t.gray, label: "All 51 jurisdictions" },
      ...(uniformStatus ? [] : [{ kind: "ring", label: "Latest FNA figure preliminary or initial" }]),
      { kind: "square", label: "County or office series on this page (bold, opens the state)" },
    ] }));
  if (uniformStatus) {
    grid.notes.append(h("p", { class: "muted" }, `Every jurisdiction's latest figure, ${fmtMonth(latestMonths[0])}, is ${js[0].latest_status}: FNA will revise it.`));
  }
  // 3. Coverage, said plainly.
  const withSeries = js.filter((j) => j.has_panel_series).length;
  grid.notes.append(note,
    h("p", { class: "coverage" }, `${withSeries} of the ${js.length} jurisdictions have a county or local-office series on this page; the other ${js.length - withSeries} have FNA state totals only.`));
  main.append(endmatter(downloads([
    ["The panel (Parquet)", `${DATA}panel.parquet`, "every source, unit, month and measure"],
    ["The national path and the 51 jurisdictions (JSON)", `${DATA}national.json`],
    ["The data dictionary (JSON)", `${DATA}dictionary.json`],
    ["The fetch log (JSON lines)", `${DATA}fetch_log.jsonl`, "every archived file with its URL and SHA-256"],
  ], dataFoot()), flags.legend()));
  return nat.built_from;
}

// --- level 1: a state ---------------------------------------------------------------

async function loadState(ctx) {
  const [nat, dict, s] = await Promise.all([load("national.json"), load("dictionary.json"), load(`states/${ctx.st}.json`)]);
  // The map's units as TopoJSON (`site geo`), one object named for the state; feature()
  // gives back the GeoJSON FeatureCollection, each feature with its properties.
  const topo = await load(`geo/${ctx.st}.topojson`).catch(() => null);
  const geo = topo ? feature(topo, topo.objects[ctx.st]) : null;
  return { nat, dict, s, geo };
}

function baseWords(bases, axis) {
  const series = bases.series === axis.baseline ? fmtMonth(axis.baseline) : `${fmtMonth(bases.series)}, the series' first month`;
  return bases.after_series_break ? `${series} (FNA); the state's own line is the series after the break, from zero at ${fmtMonth(bases.after_series_break)}` : series;
}

function buildState(ctx, { nat, dict, s, geo }, main) {
  const t = tokens();
  const axis = s.axis, hl = s.headline, name = s.name;
  const flags = new Flags(dict);
  const ui = uiFor(ctx.path, { measure: "persons", small: false, sort: ["name", 1] });
  const jur = nat.jurisdictions.find((j) => j.state_fips === s.state_fips);
  const fnsRows = new Map(jur.months.map((r) => [r.month, r]));
  const natRows = new Map(nat.path.map((p) => [p.month, p]));
  const prov = provenanceLine(s.built_from);
  const monthsOf = (m) => new Map((s.series[m]?.months ?? []).map((r) => [r.month, r]));
  const stateLine = (measure, color, label) => ({
    label, color, width: 2.2,
    points: points(axis, monthsOf(measure), (r) => ({ y: r.usable ? r.state_change_pct : null, z: r.segment ?? "none", event: flags.has(r.flags, "event") })),
  });
  const fnsLine = (measure) => ({
    label: "FNA", color: t.orange, width: 2,
    points: measure === "persons"
      ? points(axis, fnsRows, (r) => ({ y: r.usable ? r.change_pct : null, z: "fns", revision: flags.has(r.flags, "revision") }))
      : points(axis, monthsOf(measure), (r) => ({ y: r.fns_usable ? r.fns_change_pct : null, z: "fns", revision: flags.has(r.fns_flags ?? [], "revision") })),
  });
  const natLine = { label: "All 51 jurisdictions", color: t.gray, width: 1.5,
    points: points(axis, natRows, (p) => ({ y: p.change_pct, z: "nat", revision: p.preliminary || p.initial })) };
  const yDomain = niceDomain(PAGE_ORDER.filter((m) => s.series[m]).flatMap((m) => [
    ...stateLine(m).points.map((p) => p.y), ...(m === "persons" || m === "households" ? fnsLine(m).points.map((p) => p.y) : []),
  ]).concat(natLine.points.map((p) => p.y)));

  // Flags shown on this page: the drawn months of every series, FNA's, the band, the units'.
  for (const m of Object.keys(s.series)) for (const r of s.series[m].months) if (inAxis(r.month, axis)) flags.add(r.flags);
  for (const r of jur.months) if (inAxis(r.month, axis)) flags.add(r.flags.filter((f) => flags.channel(f) === "revision" || flags.channel(f) === "band"));
  flags.add(axis.band.flag);

  main.append(h("nav", { class: "crumbs" }, h("a", { href: "#/" }, "All jurisdictions"), " / ", name),
    h("h1", {}, name),
    // What the units are and where they come from, written by a person.
    hl.source_sentence ? h("p", { class: "source-line" }, hl.source_sentence) : null);

  // 1. The state's path, both ways.
  const sec = chartSection(ctx, { id: "path", title: "", provenance: prov });
  main.append(sec.section);
  const measures = ["persons", "households"].filter((m) => s.series[m]);
  if (!measures.includes(ui.measure)) ui.measure = "persons";
  const rules = [];
  if (s.waiver.end_month) rules.push({ month: s.waiver.end_month, label: `Waiver end, ${fmtMonthShort(s.waiver.end_month)}`, dash: "4,3" });
  if (s.waiver.clock_month) rules.push({ month: s.waiver.clock_month, label: `Time-limit clock, ${fmtMonthShort(s.waiver.clock_month)}`, dash: "2,2" });
  const drawPath = () => {
    const m = ui.measure;
    sec.titleEl.textContent = `${MEASURE_LABEL[m]}, change from ${baseWords(s.series[m].bases, axis)}`;
    const after = s.series[m].bases.after_series_break;
    const ownLabel = after ? `${name}'s own count, change from ${fmtMonth(after)}` : `${name}'s own count`;
    const own = stateLine(m, t.blue, ownLabel);
    const fns = fnsLine(m);
    const lines = [natLine, fns, own];
    const rows = monthsOf(m);
    const allRules = after ? [...rules, { month: after, label: `New series, ${fmtMonthShort(after)}`, color: t.blue, dash: "1,2" }] : rules;
    sec.slot.replaceChildren(pathChart({
      axis, lines, rules: allRules, width: width(sec.slot), height: 320, yDomain, tokens: t,
      tipText: (mo) => {
        const r = rows.get(mo);
        const at = (l) => l.points.find((p) => p.month === mo)?.y;
        return [fmtMonth(mo),
          `${name}: ${at(own) == null ? "not drawn" : fmtPct(at(own))}`,
          `FNA: ${at(fns) == null ? "no figure" : fmtPct(at(fns))}`,
          `All 51: ${at(natLine) == null ? "no figure" : fmtPct(at(natLine))}`,
          r?.ratio != null ? `Ratio to FNA: ${fmtRatio(r.ratio)}` : null,
          r?.flags?.length ? r.flags.join(", ") : null].filter(Boolean).join("\n");
      },
    }));
    const items = [
      { kind: "line", color: t.blue, label: ownLabel },
      { kind: "line", color: t.orange, label: after ? `FNA, change from ${fmtMonth(axis.baseline)}` : "FNA" },
      { kind: "line", color: t.gray, label: "All 51 jurisdictions, FNA persons" },
    ];
    if (lines.some((l) => l.points.some((p) => p.event))) items.push({ kind: "dotted", color: t.blue, label: "Month with an event flag" });
    if (lines.some((l) => l.points.some((p) => p.revision))) items.push({ kind: "hollow", color: t.orange, label: "FNA figure preliminary or initial" });
    items.push({ kind: "band", label: "Funding lapse, Oct 1 to Nov 12, 2025 (shaded Oct to Dec)" }, { kind: "rule", label: "July 2025 baseline" });
    if (s.waiver.end_month) items.push({ kind: "rule", color: t.muted, label: "Waiver end" });
    if (s.waiver.clock_month) items.push({ kind: "rule", color: t.muted, label: "Time-limit clock" });
    if (after) items.push({ kind: "rule", color: t.blue, label: `First month of the new series, ${fmtMonthShort(after)}: the state's line starts at zero here, so its gap from FNA's line means nothing` });
    sec.key.replaceChildren(markLegend({ items, width: width(sec.slot), tokens: t }));
  };
  if (measures.length > 1) {
    sec.tools.prepend(toggle("Measure", measures.map((m) => [m, MEASURE_LABEL[m]]), ui.measure, (v) => {
      ui.measure = v;
      sec.tools.querySelectorAll(".toggle button").forEach((b, i) => {
        const on = measures[i] === v;
        b.classList.toggle("on", on); b.setAttribute("aria-checked", String(on));
      });
      drawPath();
    }));
  }
  drawPath();
  ctx.report = () => ({ state: s.source_id, month: hl.latest_month, measure: ui.measure });

  // The headline block (design, Level 1, item 1): both series, both months, the
  // ratio, before any note, since it is the one thing a journalist came for.
  const pairRows = [...monthsOf("persons").values()].filter((r) => inAxis(r.month, axis));
  const pairFlags = [...new Set(pairRows.flatMap((r) => r.flags.filter((f) => flags.channel(f) === "pair")))].sort();
  const printed = hl.baseline_is_2025_07 && hl.state_change_pct != null;
  const noChange = noChangeWords(name, hl).filter(Boolean).join(" ");
  const figure = (cls, label, value) => h("div", { class: `figure ${cls}` }, h("dt", {}, label), h("dd", {}, value));
  // FNA's revision status of the headline month itself (the state file's headline block), said beside
  // its figure; national.json's jurisdiction row names FNA's latest month, which moves past the headline
  // once FNA publishes a month the state has not.
  const fnsStatus = hl.latest_status ?? null;
  sec.notes.append(h("div", { class: "headline" },
    h("h3", {}, printed ? `Persons, ${fmtMonth(hl.baseline_month)} to ${fmtMonth(hl.latest_month)}` : "Persons"),
    printed ? null : h("p", {}, noChange),
    (printed || hl.latest_month) ? h("dl", { class: "figures" },
      printed ? figure("figure-state", `${name}'s own count`, fmtPct(hl.state_change_pct)) : null,
      printed ? figure("figure-fns", `FNA, the same months${fnsStatus ? ` (its ${fmtMonthShort(hl.latest_month)} figure is ${fnsStatus}; FNA will revise it)` : ""}`, fmtPct(hl.fns_change_pct)) : null,
      hl.latest_month ? figure("figure-ratio", `Ratio of ${name}'s count to FNA's, ${fmtMonth(hl.latest_month)}${fnsStatus ? ` (FNA's figure ${fnsStatus})` : ""}`, fmtRatio(hl.ratio_at_latest)) : null) : null,
    hl.ratio_sentence ? h("p", { class: "sentence" }, hl.ratio_sentence) : null,
    pairFlagList(flags, pairFlags.map((f) => [f, pairRows.filter((r) => r.flags.includes(f)).map((r) => r.month)])),
    h("p", { class: "report" }, reportLink(ctx, undefined, { measure: "persons" }))));

  // Standing note: the series sentence, whole-series flags, and vintages (design, *Vintages*).
  const seriesFlags = [...flags.seen].filter((f) => flags.channel(f) === "series");
  for (const u of s.units) for (const f of u.flags_latest ?? []) if (flags.channel(f) === "series" && !seriesFlags.includes(f)) seriesFlags.push(f);
  const vintages = s.built_from.sources[s.source_id] ?? [];
  sec.notes.append(h("div", { class: "standing" },
    hl.series_sentence ? h("p", {}, hl.series_sentence) : null,
    s.waiver.end_month ? h("p", {}, `Waiver end (${fmtMonth(s.waiver.end_month)}): the last month of the waiver ${name} held in July 2025, from the time limit on SNAP for adults able to work (since OBBBA, ages 18 to 64 with no child under 14 at home). A newer waiver may cover some of its areas after it.`,
      s.waiver.clock_month ? ` Time-limit clock (${fmtMonth(s.waiver.clock_month)}): the first month that time limit can close a case in the areas that lost the waiver.` : "") : null,
    seriesFlagList(flags, seriesFlags),
    vintages.length > 1 ? h("p", {}, `${name}'s rows come from files fetched on more than one date, ${vintages[0]} to ${vintages[vintages.length - 1]}, drawn together in these charts; the footer lists every date.`) : null,
    h("p", {}, h("a", { href: `#/known-issues?state=${s.source_id}` }, `Known issues for ${name}`))));

  // 2 and 3. The units' strip at full width, then the within-state map beneath it (design, Level 1).
  const pair = h("div", { class: "pair" });
  main.append(pair);
  const drawable = hl.state_change_pct != null;
  const byId = new Map(s.units.map((u) => [u.source_unit_id, u]));
  const withChange = s.units.filter((u) => u.change_pct != null);
  const big = withChange.filter((u) => !u.small);
  const M = d3.nice(0, d3.max(big.length ? big : withChange, (u) => Math.abs(u.deviation_pts)) || 1, 4)[1];
  const divInterp = d3.piecewise(d3.interpolateLab, [t.divNeg, t.divMid, t.divPos]);
  const div = (v) => divInterp((Math.max(-M, Math.min(M, v)) + M) / (2 * M));
  const divLegend = (w) => rampLegend({ color: div, domain: [-M, M], ticks: d3.ticks(-M, M, 4), tickFormat: (v) => (v === 0 ? "0" : d3.format("+")(v)),
    width: Math.min(w, 340), tokens: t, label: "Deviation from the state's change, percentage points",
    endLabels: ["More decline than the state", "Less decline"] });
  const coverage = (u) => flags.has(u?.flags_latest, "coverage");
  for (const u of s.units) flags.add(u.flags_latest ?? []);
  for (const c of s.combined ?? []) flags.add(c.flags_latest ?? []);

  const strip = chartSection(ctx, { id: "units", provenance: prov,
    title: drawable ? `Units, persons, change from ${fmtMonth(hl.baseline_month)} to ${fmtMonth(hl.latest_month)}` : "Units" });
  pair.append(strip.section);
  // A skip link under the strip, shown when it takes focus: past the map and
  // its list to the table, where every unit is a link. It moves focus itself, since a
  // fragment in the hash would be read by the router.
  strip.slot.after(h("a", { class: "skip", href: `#${ctx.path}?chart=table`, onclick: (e) => {
    e.preventDefault();
    const target = document.getElementById("chart-table");
    target.setAttribute("tabindex", "-1");
    target.focus();
  } }, "Skip to the units table"));
  if (drawable) {
    const hasSmall = withChange.some((u) => u.small);
    const drawStrip = () => {
      const shown = ui.small ? withChange : big;
      strip.slot.replaceChildren(stripChart({
        units: shown, rDomain: [0, d3.max(withChange, (u) => u.persons_base)], stateChange: hl.state_change_pct, color: div,
        xDomain: niceDomain([...withChange.map((u) => u.change_pct), hl.state_change_pct], 0.04, false), width: width(strip.slot), tokens: t,
        tipText: (u) => `${u.name ?? u.source_unit_id}\nChange: ${fmtPct(u.change_pct)}\nFrom the state: ${fmtPts(u.deviation_pts)}\nPersons, ${fmtMonthShort(u.base_month)}: ${fmtInt(u.persons_base)}${u.small ? "\nUnder 500 persons at the base" : ""}`,
        onOpen: (u) => { location.hash = unitHash(u.source_unit_id); },
      }));
    };
    if (hasSmall) {
      strip.tools.prepend(h("label", { class: "check" },
        h("input", { type: "checkbox", checked: ui.small, onchange: (e) => { ui.small = e.target.checked; drawStrip(); } }),
        " Units under 500 persons"));
    }
    drawStrip();
    strip.key.append(divLegend(width(strip.slot)), markLegend({ width: width(strip.slot), tokens: t, items: [
      { kind: "disc", color: div(0), label: `Unit, area by persons in ${fmtMonth(hl.baseline_month)}` },
      ...(hasSmall ? [{ kind: "ring", color: t.muted, label: "Under 500 persons (off unless ticked)" }] : []),
      { kind: "rule", label: `The state's change, ${fmtPct(hl.state_change_pct)}` },
    ] }));
    const missing = s.units.filter((u) => u.change_pct == null);
    if (missing.length) {
      strip.notes.append(h("p", { class: "muted" }, "No change at the latest month, not drawn: ",
        missing.map((u, i) => [i ? "; " : "", u.name ?? u.source_unit_id, u.flags_latest?.length ? [" (", flags.words(u.flags_latest), ")"] : ""])));
    }
  } else {
    strip.tools.remove();
    strip.slot.append(h("p", { class: "note" }, `No strip: ${name}'s units carry no change from July 2025, since its current series has none (see the headline above). The units table below lists each unit's persons.`));
  }

  const map = chartSection(ctx, { id: "map", provenance: prov, title: drawable ? "Units on the map, deviation from the state's change" : "Units on the map" });
  pair.append(map.section);
  if (geo) {
    const combinedOf = (f) => (f.properties.combined
      ? (s.combined ?? []).find((c) => c.units.length === f.properties.units.length && c.units.every((id) => f.properties.units.includes(id))) : null);
    map.slot.append(mapChart({
      geo, id: s.source_id, width: width(map.slot), tokens: t,
      fillOf: (f) => {
        if (!drawable) return t.surface;
        const c = combinedOf(f);
        if (c) return c.deviation_pts == null ? null : div(c.deviation_pts);
        const u = byId.get(f.properties.units[0]);
        return u?.deviation_pts == null ? null : div(u.deviation_pts);
      },
      hatchOf: (f) => {
        if (!drawable) return false;
        const c = combinedOf(f);
        return c ? flags.has(c.flags_latest, "coverage") : f.properties.units.some((id) => coverage(byId.get(id)));
      },
      tipOf: (f) => {
        const c = combinedOf(f);
        if (c) {
          return `<strong>${esc(c.name)}</strong><br><span class="muted">${esc(c.member_counties.map((m) => m.name).join(", "))}</span>`
            + (drawable ? `<br>Change ${fmtPct(c.change_pct) || "none"}, from the state ${fmtPts(c.deviation_pts) || "none"}` : "")
            + `<br>Persons, ${fmtMonthShort(c.base_month)}: ${fmtInt(c.persons_base)}`
            + `<br>Persons, ${fmtMonthShort(hl.latest_month)}: ${fmtInt(c.persons_latest)}`
            + `<br><span class="muted">Offices: ${esc(c.units.map((id) => byId.get(id)?.name ?? id).join("; "))}</span>`
            + (c.flags_latest?.length ? `<br><span class="muted">${esc(c.flags_latest.join(", "))}</span>` : "");
        }
        return f.properties.units.map((id) => byId.get(id)).filter(Boolean).map((u) => `<strong>${esc(u.name ?? u.source_unit_id)}</strong>`
          + (u.county_name ? `<br><span class="muted">${esc(u.county_name)}</span>` : "")
          + (drawable ? `<br>Change ${fmtPct(u.change_pct) || "none"}, from the state ${fmtPts(u.deviation_pts) || "none"}` : "")
          + `<br>Persons, ${fmtMonthShort(u.base_month)}: ${fmtInt(u.persons_base)}`
          + (u.flags_latest?.length ? `<br><span class="muted">${esc(u.flags_latest.join(", "))}</span>` : "")).join("<hr>");
      },
      onOpen: (id) => { location.hash = unitHash(id); },
    }));
    if (drawable) {
      // The key is sized to its own column, which on a wide screen is beside the map.
      map.key.append(divLegend(width(map.key)), markLegend({ width: width(map.key), tokens: t, items: [
        { kind: "hatch", label: "Latest month carries a coverage flag" },
        { kind: "outline", label: "No change for this unit" },
      ] }));
      if (s.combined?.length) {
        map.notes.append(h("p", { class: "muted" }, "Where two offices serve the same county, the map draws them as one area over their counties and shades it by their combined change; the strip and the table keep them apart."));
      }
    } else {
      map.notes.append(h("p", { class: "note" }, "Not shaded: the units have no change from July 2025 to color by."));
    }
  } else {
    map.tools.remove();
    map.slot.append(h("p", { class: "note" }, "No map file for this state."));
  }
  if (s.off_map.length) {
    map.notes.append(h("div", { class: "offmap" }, h("h3", {}, "Not on the map"),
      h("ul", {}, s.off_map.map((o) => h("li", {}, h("a", { href: unitHash(o.source_unit_id) }, o.name ?? o.source_unit_id),
        ` (${o.source_unit_id}), `, o.persons_base == null ? `no persons value in ${fmtMonth(hl.baseline_month)}` : `${fmtInt(o.persons_base)} persons in ${fmtMonth(hl.baseline_month)}`)))));
  }

  // 4. Adults and children, on the same axes as the path.
  if (s.series.persons_adults && s.series.persons_children) {
    const ages = chartSection(ctx, { id: "ages", provenance: prov,
      title: `Adults and children, change from ${baseWords(s.series.persons_adults.bases, axis)}` });
    main.append(ages.section);
    const lines = [stateLine("persons_adults", t.blue, "Adults"), stateLine("persons_children", t.blueAlt, "Children")];
    ages.slot.append(pathChart({ axis, lines, rules, width: width(ages.slot), height: 260, yDomain, tokens: t,
      tipText: (mo) => [fmtMonth(mo), ...lines.map((l) => `${l.label}: ${fmtPct(l.points.find((p) => p.month === mo)?.y) || "not drawn"}`)].join("\n") }));
    const items = [{ kind: "line", color: t.blue, label: "Adults" }, { kind: "line", color: t.blueAlt, label: "Children" }];
    if (lines.some((l) => l.points.some((p) => p.event))) items.push({ kind: "dotted", color: t.blue, label: "Month with an event flag" });
    items.push({ kind: "band", label: "Funding lapse, Oct 1 to Nov 12, 2025 (shaded Oct to Dec)" });
    ages.key.append(markLegend({ items, width: width(ages.slot), tokens: t }));
  }

  // 6. The mechanism panels (design, *Mechanism panels (v1.1)*), before the table.
  if (s.mechanism?.length) mechanismPanels(ctx, s, flags, t, rules, prov, main);

  // 5. The units table.
  const tbl = chartSection(ctx, { id: "table", title: "Every unit", provenance: prov });
  tbl.tools.querySelector("button").remove();
  tbl.tools.querySelector(".quiet").append(reportLink(ctx, "Report an error", { measure: "persons" }));
  main.append(tbl.section);
  const allCols = [
    ["name", "Unit", "text"],
    ["persons_base", `Persons, ${fmtMonthShort(hl.baseline_month)}`, "num"],
    ["persons_latest", `Persons, ${fmtMonthShort(hl.latest_month)}`, "num"],
    ["change_pct", "Change", "num"],
    ["deviation_pts", "From the state (pts)", "num"],
    ["flags_latest", `Flags, ${fmtMonthShort(hl.latest_month)}`, "text"],
  ];
  // A column that is null in every row (the change and deviation, where the state's
  // current series has no July 2025 base) is not a column of empty cells; it is dropped
  // and said once.
  const emptyCols = allCols.filter(([k]) => k !== "name" && k !== "flags_latest" && s.units.every((u) => u[k] == null)).map(([, label]) => label);
  // A Flags column with no flag in any row is dropped too, silently: there is nothing to say.
  const noFlags = s.units.every((u) => !(u.flags_latest ?? []).length);
  const cols = allCols.filter(([k, label]) => !emptyCols.includes(label) && !(k === "flags_latest" && noFlags));
  if (emptyCols.length) {
    tbl.slot.append(h("p", { class: "table-note" }, `No ${emptyCols.join(" or ")} column: no unit has a value, since ${name}'s current series has no July 2025 base (see the headline).`));
  }
  const cell = (u, k) => {
    const nullWord = () => h("span", { class: "nullcell" }, flags.words((u.flags_latest ?? []).filter((f) => flags.channel(f) === "coverage")));
    if (k === "name") return [h("a", { href: unitHash(u.source_unit_id) }, u.name ?? u.source_unit_id), u.is_place ? null : h("span", { class: "muted" }, " (not on the map)")];
    if (k === "flags_latest") return flags.words(u.flags_latest);
    const v = u[k];
    if (v == null) return nullWord();
    return k === "change_pct" ? fmtPct(v) : k === "deviation_pts" ? fmtPts(v) : fmtInt(v);
  };
  const tbody = h("tbody");
  const drawRows = () => {
    const [k, dir] = ui.sort;
    const val = (u) => (k === "flags_latest" ? (u.flags_latest ?? []).join(" ") : k === "name" ? (u.name ?? u.source_unit_id) : u[k]);
    const rows = [...s.units].sort((a, b) => {
      const x = val(a), y = val(b);
      if (x == null || y == null) return (x == null) - (y == null);
      return dir * (typeof x === "string" ? x.localeCompare(y) : x - y);
    });
    tbody.replaceChildren(...rows.map((u) => h("tr", {}, cols.map(([key, , type]) => h("td", { class: type }, cell(u, key))))));
  };
  const thead = h("thead", {}, h("tr", {}, cols.map(([key, label, type]) => h("th", { class: type, scope: "col",
    "aria-sort": ui.sort[0] === key ? (ui.sort[1] > 0 ? "ascending" : "descending") : null },
  h("button", { type: "button", class: "sort", onclick: () => {
    ui.sort = [key, ui.sort[0] === key ? -ui.sort[1] : 1];
    thead.querySelectorAll("th").forEach((th, i) => th.setAttribute("aria-sort", cols[i][0] === key ? (ui.sort[1] > 0 ? "ascending" : "descending") : "none"));
    drawRows();
  } }, label)))));
  drawRows();
  tbl.slot.append(h("div", { class: "table-wrap" }, h("table", {}, thead, tbody)));
  const after = (hl.after_latest ?? []).filter((x) => inAxis(x.month, axis));
  if (hl.latest_month && after.length) {
    // Each later month's own reason: FNA has no figure yet, or a flag that keeps it out of the headline.
    const ownLast = after[after.length - 1].month;
    const unpublished = after.filter((x) => x.why.length === 1 && x.why[0] === "fns_missing").map((x) => x.month);
    const skipped = after.filter((x) => !(x.why.length === 1 && x.why[0] === "fns_missing"));
    // Months are named one by one: a skip-flagged month can sit between two unpublished ones,
    // so "first to last" would call it unpublished.
    const listed = (ms) => ms.map(fmtMonth).join(ms.length > 2 ? ", " : " and ");
    const parts = [];
    if (unpublished.length) parts.push(`${listed(unpublished)} ${unpublished.length === 1 ? "is a month" : "are months"} FNA has not yet published (flagged fns_missing)`);
    for (const x of skipped) parts.push(`${fmtMonth(x.month)} is left out of the headline because it carries ${x.why.join(", ")}`);
    tbl.slot.append(h("p", { class: "table-note" }, `The table ends at ${fmtMonth(hl.latest_month)}, the latest month both series hold for ${name}; the state's own line in the chart above runs to ${fmtMonth(ownLast)}: ${parts.join("; ")}.`));
  }

  // 6. The download block.
  const csv = () => downloadText(`${s.source_id}-units.csv`, d3.csvFormat(s.units.map((u) => ({
    source_unit_id: u.source_unit_id, name: u.name, county_fips: u.county_fips, member_county_fips: u.member_county_fips.join(";"),
    base_month: u.base_month, persons_base: u.persons_base, latest_month: hl.latest_month, persons_latest: u.persons_latest,
    change_pct: u.change_pct, deviation_pts: u.deviation_pts, small: u.small, flags_latest: (u.flags_latest ?? []).join(";"),
  }))), "text/csv");
  main.append(endmatter(downloads([
    ["The units table as CSV", csv, "the fields of this page's table, as the state file holds them"],
    [`${name}'s page data (JSON)`, `${DATA}states/${s.source_id}.json`],
    ["The panel (Parquet)", `${DATA}panel.parquet`, "every source, unit, month and measure"],
    ["The data dictionary (JSON)", `${DATA}dictionary.json`],
    ["The fetch log (JSON lines)", `${DATA}fetch_log.jsonl`, "every archived file with its URL and SHA-256"],
  ]), flags.legend()));
  return s.built_from;
}

// --- level 1, item 6: the mechanism panels ---------------------------------------------------
// Each panel's rows, values and flags are site/mechanism.py's; this draws them and words
// them. Categories and reasons are named as the source names them.

const PANEL_TITLE = {
  la_closures: "Closures by category",
  la_applications: "Applications certified and rejected",
  ca_applications: "Applications received, approved and denied",
  ca_flows: "Cases added and cases discontinued",
  ca_renewals: "Renewals not submitted, and submitted renewals found ineligible",
  ca_timeliness: "Applications decided on time",
  nc_timeliness: "Applications processed on time, by week",
};
const PANEL_WHEN = { effective: ", by the month they took effect", report: "", cohort: ", by the month they fell due" };
const PANEL_LABEL = {
  closures_procedural_total: "Procedural Reasons", closures_earned_income_total: "Earned Income",
  closures_unearned_income_total: "Unearned Income", closures_other_eligibility_total: "Other Eligibility",
  closures_sanction_total: "Sanction Reasons", closures_other_reasons_total: "Other Reasons",
  closures_total: "State Total", procedural_share_pct: "Procedural share",
  closures_failed_to_provide_information: "Failed to Provide required information within specific timeframe",
  closures_failed_redetermination: "Failure to complete redet", closures_failed_semiannual_report: "Failure to complete SR",
  closures_failed_interview: "Failed to complete interview",
  closures_abawd_work_requirement: "ABAWD Individual Failed to Meet Requirements to Work 20 Hrs/Week",
  applications_certified: "Certified", applications_rejected: "Rejected", certification_rate_pct: "Certification rate",
  applications: "Applications received", applications_approved: "Approved", denials: "Denied",
  denials_procedural: "Denied for procedural reasons", approval_rate_pct: "Approval rate",
  procedural_denial_share_pct: "Procedural share of denials",
  cases_added: "Cases added", closures: "Cases discontinued", net_flow: "Added less discontinued",
  not_submitted_share_pct: "Not submitted, share of households due", ineligible_share_pct: "Found ineligible, share of those submitted",
  renewals_due: "Households due", renewals_not_submitted: "Not submitted", renewals_ineligible: "Found ineligible",
  sar7_not_submitted_share_pct: "SAR 7 not submitted, share", rrr_not_submitted_share_pct: "RRR not submitted, share",
  apps_timely_30d_pct: "Decided within 30 days", apps_timely_expedited_pct: "Expedited, decided within 7 days",
  timely_share_pct: "Processed on time", apps_timely_all: "On time", apps_untimely_all: "Not on time",
  timely_expedited_share_pct: "Expedited on time, share", timely_not_expedited_share_pct: "Other on time, share",
};
// The level above the parts it holds is gray, as everywhere on the page; the parts take the blues.
const PANEL_COLOR = { applications: "gray" };
const NOT_DRAWN_ORDER = ["partial_month", "source_defect", "before_series_break", "suppressed"];

const fmtPanelValue = (k, v) => (v == null ? "" : k.endsWith("_pct") ? `${v.toFixed(1)}%` : fmtInt(v));
const fmtPeriod = (p, r) => (p.period === "week" ? `Week to ${r.period_end}` : fmtMonthShort(r.period));

function mechanismPanels(ctx, s, flags, t, pageRules, prov, main) {
  const group = h("section", { class: "mechanism", id: "chart-mechanism" },
    h("h2", {}, "Applications, closures and renewals"),
    h("p", { class: "muted" }, "Statewide, as the state counts them. FNA publishes none of these series, so no panel has an FNA line."));
  main.append(group);
  const unitName = (id) => s.units.find((u) => u.source_unit_id === id)?.name ?? id;
  for (const p of s.mechanism) {
    const drawn = p.rows.filter((r) => r.drawn);
    if (!drawn.length) continue;
    for (const r of p.rows) flags.add(r.flags);
    const monthOf = (r) => (p.period === "week" ? r.period_end.slice(0, 7) : r.period);
    const title = `${PANEL_TITLE[p.id] ?? p.id}, ${fmtMonth(monthOf(drawn[0]))} to ${fmtMonth(monthOf(drawn[drawn.length - 1]))}${PANEL_WHEN[p.month_meaning] ?? ""}`;
    const sec = chartSection(ctx, { id: p.id, title, provenance: prov, level: "h3" });
    group.append(sec.section);
    const blues = [t.blue, t.blueAlt];
    let b = 0;
    const series = p.series.map((k, i) => ({
      key: k, label: PANEL_LABEL[k] ?? k,
      color: p.kind === "stacked" ? (i === 0 ? t.blue : t.stack[(i - 1) % t.stack.length]) : PANEL_COLOR[k] ? t[PANEL_COLOR[k]] : blues[b++ % 2],
    }));
    // An event month is marked as on the path, except a series break, which has its own rule.
    const isEvent = (r) => r.flags.some((f) => f !== "series_break" && flags.channel(f) === "event");
    const rows = p.rows.map((r) => ({
      ...r, date: p.period === "week" ? new Date(`${r.period_end}T00:00Z`) : monthDate(r.period), event: isEvent(r),
    }));
    const rules = [...pageRules, ...p.breaks.map((m) => ({ month: m, label: `New series, ${fmtMonthShort(m)}`, color: t.blue, dash: "1,2" }))];
    const tipKeys = [...p.series, ...p.table.filter((k) => k.endsWith("_pct") || ["closures_total", "applications", "net_flow", "renewals_due"].includes(k))];
    const draw = () => sec.slot.replaceChildren(panelChart({
      axis: s.axis, start: p.axis_start, kind: p.kind, unit: p.unit, rows, series, rules, width: width(sec.slot), tokens: t,
      tipText: (r) => [fmtPeriod(p, r), ...(r.drawn
        ? tipKeys.map((k) => `${PANEL_LABEL[k] ?? k}: ${fmtPanelValue(k, r.values[k]) || "no figure"}`)
        : ["Not drawn"]), r.flags.length ? r.flags.join(", ") : null].filter(Boolean).join("\n"),
    }));
    draw();
    const items = p.kind === "stacked"
      ? series.map((x) => ({ kind: "block", color: x.color, label: x.label }))
      : series.map((x) => ({ kind: "line", color: x.color, label: x.label }));
    if (drawn.some(isEvent)) {
      items.push(p.kind === "stacked" ? { kind: "block", color: t.blue, opacity: 0.5, label: "Month with an event flag (lighter)" } : { kind: "dotted", color: t.blue, label: "Month with an event flag" });
    }
    if (drawn.some((r) => r.incomplete)) items.push({ kind: "hollow", color: t.blue, label: "Cohort still incomplete" });
    // The key lists only the rules that fall on this panel's chart.
    const onChart = (m) => m && m >= p.axis_start && m <= s.axis.end;
    items.push({ kind: "band", label: "Funding lapse, Oct 1 to Nov 12, 2025 (shaded Oct to Dec)" });
    if (onChart(s.axis.baseline)) items.push({ kind: "rule", label: "July 2025 baseline" });
    if (onChart(s.waiver.end_month)) items.push({ kind: "rule", color: t.muted, label: "Waiver end" });
    if (onChart(s.waiver.clock_month)) items.push({ kind: "rule", color: t.muted, label: "Time-limit clock" });
    if (p.breaks.length) items.push({ kind: "rule", color: t.blue, label: "First month of a new series" });
    sec.key.append(markLegend({ items, width: width(sec.slot), tokens: t }));

    // Notes: the months not drawn and why, from the rows; then the state's notes on the panel.
    const byReason = new Map();
    for (const r of p.rows.filter((x) => !x.drawn)) {
      const reason = NOT_DRAWN_ORDER.find((f) => r.flags.includes(f)) ?? "no_value";
      if (!byReason.has(reason)) byReason.set(reason, { months: [], units: new Set() });
      byReason.get(reason).months.push(r.period);
      r.missing_units.forEach((u) => byReason.get(reason).units.add(u));
    }
    for (const [reason, { months, units }] of byReason) {
      const missing = [...units].map(unitName);
      sec.notes.append(h("p", { class: "muted" }, `Not drawn: ${fmtRuns(months)} `,
        reason === "no_value" ? "(no figure)" : ["(", flags.word(reason), ")"],
        missing.length ? `; ${missing.join(" and ")} did not report, so the Statewide figure lacks ${missing.length > 1 ? "them" : "it"}.` : "."));
    }
    for (const n of p.notes ?? []) sec.notes.append(h("p", {}, n));

    // The table of its months, newest first, and its CSV.
    const keys = [...p.series, ...p.table];
    const csv = () => downloadText(`${s.source_id}-${p.id}.csv`, d3.csvFormat(p.rows.map((r) => ({
      period: r.period, period_end: r.period_end ?? "", drawn: r.drawn, segment: r.segment, incomplete: r.incomplete,
      ...Object.fromEntries(keys.map((k) => [k, r.values[k]])), flags: r.flags.join(";"),
      missing_units: r.missing_units.join(";"),
    }))), "text/csv");
    sec.tools.querySelector(".quiet").append(h("button", { type: "button", onclick: csv }, "Download CSV"));
    sec.notes.append(h("details", { class: "panel-table" },
      h("summary", {}, `The ${p.period === "week" ? "weeks" : "months"} as a table`),
      h("div", { class: "table-wrap tall" }, h("table", {},
        h("thead", {}, h("tr", {}, h("th", { scope: "col", class: "text" }, p.period === "week" ? "Week" : "Month"),
          keys.map((k) => h("th", { scope: "col", class: "num", title: k }, PANEL_LABEL[k] ?? k)),
          h("th", { scope: "col", class: "text" }, "Flags"))),
        h("tbody", {}, [...p.rows].reverse().map((r) => h("tr", { class: r.drawn ? null : "not-drawn" },
          h("td", { class: "month" }, fmtPeriod(p, r), r.incomplete ? h("span", { class: "muted" }, " (incomplete)") : null),
          keys.map((k) => h("td", { class: "num" }, fmtPanelValue(k, r.values[k]))),
          h("td", {}, flags.words(r.flags)))))))));
  }
}

// --- level 2: a unit ----------------------------------------------------------------------

async function loadUnit(ctx) {
  const [nat, dict, s, u] = await Promise.all([load("national.json"), load("dictionary.json"),
    load(`states/${ctx.st}.json`), load(`units/${ctx.st}/${ctx.id}.json`)]);
  return { nat, dict, s, u };
}

function buildUnit(ctx, { nat, dict, s, u }, main) {
  const t = tokens();
  const axis = s.axis;
  const flags = new Flags(dict, {
    coverage: "drawn as a gap in the line; the value cell is empty",
  });
  const prov = provenanceLine(u.built_from);
  const ui = uiFor(ctx.path, { view: "persons" });
  const label = u.name ?? u.source_unit_id;
  const natRows = new Map(nat.path.map((p) => [p.month, p]));

  main.append(h("nav", { class: "crumbs" }, h("a", { href: "#/" }, "All jurisdictions"), " / ",
    h("a", { href: `#/state/${s.source_id}` }, s.name), " / ", label),
  h("h1", {}, label), h("p", { class: "muted sub" }, `${u.source_unit_id}, ${s.name}`));

  // 1. The unit's path against its state and the nation.
  const sec = chartSection(ctx, { id: "path", title: "", provenance: prov });
  main.append(sec.section);
  const pathsOf = u.paths ?? {};
  const views = [["persons", "Persons"]];
  if (pathsOf.households) views.push(["households", "Households"]);
  if (pathsOf.persons_adults && pathsOf.persons_children) views.push(["ages", "Adults and children"]);
  if (!views.some(([v]) => v === ui.view)) ui.view = "persons";
  flags.add(axis.band.flag);
  const unitLine = (measure, color, text) => ({
    label: text, color, width: 2.4,
    points: points(axis, new Map(pathsOf[measure].map((p) => [p.month, p])),
      (p) => ({ y: p.usable ? p.change_pct : null, z: p.segment ?? "none", event: flags.has(p.flags, "event") })),
  });
  const stateLine = (measure) => {
    const rows = new Map((s.series[measure]?.months ?? []).map((r) => [r.month, r]));
    return { label: s.name, color: t.gray, width: 2,
      points: points(axis, new Map(pathsOf[measure].map((p) => [p.month, p])),
        (p) => ({ y: p.state_change_pct, z: p.segment ?? "none", event: flags.has(rows.get(p.month)?.flags, "event") })) };
  };
  const drawPath = () => {
    const ages = ui.view === "ages";
    const ms = ages ? [["persons_adults", t.blue, "Adults"], ["persons_children", t.blueAlt, "Children"]] : [[ui.view, t.blue, label]];
    const base = ages ? "persons" : ui.view;
    const after = (s.series[base] ?? s.series.persons).bases.after_series_break;
    const since = after ? `, change from ${fmtMonth(after)}` : "";
    const withNation = !ages && ui.view === "persons";
    sec.titleEl.textContent = `${ages ? "Adults and children" : MEASURE_LABEL[ui.view]}, change from ${baseWords((s.series[base] ?? s.series.persons).bases, axis)}`;
    const lines = [];
    if (withNation) {
      lines.push({ label: "All 51 jurisdictions", color: t.gray, width: 1.2, opacity: 0.55,
        points: points(axis, new Map(pathsOf.persons.map((p) => [p.month, p])), (p) => ({ y: p.national_change_pct, z: "nat", revision: natRows.get(p.month)?.preliminary || natRows.get(p.month)?.initial })) });
    }
    lines.push(stateLine(base));
    for (const [m, color, text] of ms) lines.push(unitLine(m, color, text));
    const items = ms.map(([, color, text]) => ({ kind: "line", color, label: `${text}${since}` }));
    items.push({ kind: "line", color: t.gray, label: `${s.name}, the state's own count${since}` });
    items.push(withNation
      ? { kind: "line", color: t.gray, label: `All 51 jurisdictions, FNA persons (lighter)${after ? `, change from ${fmtMonth(axis.baseline)}` : ""}` }
      : { kind: "none", label: `No national line: the nation is drawn for persons only` });
    if (lines.some((l) => l.points.some((p) => p.event))) items.push({ kind: "dotted", color: t.blue, label: "Month with an event flag" });
    if (lines.some((l) => l.points.some((p) => p.revision))) items.push({ kind: "hollow", color: t.gray, label: "FNA figure preliminary or initial" });
    items.push({ kind: "band", label: "Funding lapse, Oct 1 to Nov 12, 2025 (shaded Oct to Dec)" }, { kind: "rule", label: "July 2025 baseline" });
    sec.slot.replaceChildren(pathChart({
      axis, lines, width: width(sec.slot), height: 300, tokens: t,
      yDomain: niceDomain(lines.flatMap((l) => l.points.map((p) => p.y))),
      tipText: (mo) => [fmtMonth(mo), ...lines.map((l) => {
        const y = l.points.find((p) => p.month === mo)?.y;
        return `${l.label}: ${y == null ? "not drawn" : fmtPct(y)}`;
      })].join("\n"),
    }));
    sec.key.replaceChildren(markLegend({ items, width: width(sec.slot), tokens: t }));
  };
  if (views.length > 1) {
    sec.tools.prepend(toggle("Measure", views, ui.view, (v) => {
      ui.view = v;
      sec.tools.querySelectorAll(".toggle button").forEach((b, i) => {
        const on = views[i][0] === v;
        b.classList.toggle("on", on); b.setAttribute("aria-checked", String(on));
      });
      drawPath();
    }));
  }
  drawPath();

  // 2. The monthly table: every month, every page measure, the file behind each value.
  const order = (m) => PAGE_ORDER.indexOf(m);
  const rows = [...u.months].sort((a, b) => d3.descending(a.month, b.month) || order(a.measure) - order(b.measure));
  for (const r of rows) flags.add(r.flags);
  // The report form opens on the table's newest month and the measure the chart shows;
  // "Adults and children" is two measures, so it names none.
  const unitKey = u.source_unit_id.split(":").slice(1).join(":");
  ctx.report = () => ({ state: s.source_id, unit: unitKey, month: rows[0]?.month, measure: ui.view === "ages" ? null : ui.view });
  sec.tools.querySelector(".quiet").append(reportLink(ctx, "Report an error"));
  const tbl = chartSection(ctx, { id: "months", title: "Every month the panel holds for this unit", provenance: prov });
  tbl.tools.querySelector("button").remove();
  tbl.tools.querySelector(".quiet").append(reportLink(ctx, "Report an error"));
  main.append(tbl.section);
  // One month, several measures: the month cell spans its rows and a rule
  // separates one month's group from the next, so the eye reads months first.
  const groupSize = new Map();
  for (const r of rows) groupSize.set(r.month, (groupSize.get(r.month) ?? 0) + 1);
  const started = new Set();
  tbl.slot.append(h("div", { class: "table-wrap tall" }, h("table", {},
    h("thead", {}, h("tr", {}, ["Month", "Measure", "Value", "Flags", "Vintage", "Source file"].map((c, i) => h("th", { scope: "col", class: i === 2 ? "num" : "text" }, c)))),
    h("tbody", {}, rows.map((r) => {
      const first = !started.has(r.month);
      started.add(r.month);
      return h("tr", { class: first ? "group-start" : null },
      first ? h("td", { class: "month", rowspan: String(groupSize.get(r.month)) }, fmtMonthShort(r.month)) : null,
      h("td", {}, MEASURE_LABEL[r.measure] ?? r.measure),
      h("td", { class: "num" }, r.value == null ? h("span", { class: "nullcell" }, flags.words(r.flags.filter((f) => flags.channel(f) === "coverage"))) : fmtInt(r.value)),
      h("td", {}, flags.words(r.flags)),
      h("td", {}, r.vintage ?? ""),
      h("td", {}, r.archive_path
        ? h("a", { href: `../${r.archive_path}`, title: `SHA-256 ${r.raw_sha256}` }, r.archive_path.split("/").pop())
        : h("span", { class: "muted", title: "The fetch log names no file for this row" }, "no file")));
    })))));

  // 3. The unit's facts.
  const facts = [
    ["Unit id", u.source_unit_id],
    ["Name", label],
    ["State", `${s.name} (${s.source_id})`],
    u.county_fips ? ["County", u.county_name ? `${u.county_name} (${u.county_fips})` : u.county_fips] : null,
    u.member_counties.length ? [u.member_counties.length === 1 ? "County served" : "Counties served", countyList(u.member_counties)] : null,
    u.is_place ? null : ["On the map", "No: the unit is not a place"],
    ["Population, 2025", fmtInt(u.population_2025)],
    [`Persons as a share of the 2025 population, ${fmtMonth(u.base_month)}`, fmtShare(u.rate_base)],
    ["Base month", fmtMonth(u.base_month)],
  ].filter(Boolean);
  main.append(h("section", { class: "facts", id: "chart-facts" }, h("h2", {}, "The unit"),
    h("dl", {}, facts.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v || "")]))));

  main.append(endmatter(downloads([
    ["This unit's page data (JSON)", `${DATA}units/${s.source_id}/${unitKey}.json`],
    ["The panel (Parquet)", `${DATA}panel.parquet`, "every source, unit, month and measure"],
    ["The data dictionary (JSON)", `${DATA}dictionary.json`],
    ["The fetch log (JSON lines)", `${DATA}fetch_log.jsonl`, "every archived file with its URL and SHA-256"],
  ]), flags.legend()));
  return u.built_from;
}

// --- known issues ---------------------------------------------------------------------------
// Every standing caveat on one page (`#/known-issues`): the hand-written general entries,
// then each panel state's section as known-issues.json gives it, which `site data` reads from
// the state files, so a section says what the state's own page says beside its numbers.

const KI_MEASURE = { persons: "Persons against FNA's count", households: "Households against FNA's count" };

async function loadKnownIssues() {
  const [ki, dict] = await Promise.all([load("known-issues.json"), load("dictionary.json")]);
  return { ki, dict };
}

function buildKnownIssues(ctx, { ki, dict }, main) {
  const flags = new Flags(dict, {
    coverage: "marked on the state's charts, map and tables",
    event: "marked on the state's charts",
    pair: "listed under the state with its months",
    series: "listed under the state",
    band: "drawn as the shaded band on every chart",
    revision: "drawn as a hollow point on the charts",
  });
  main.append(h("header", { class: "intro" },
    h("h1", {}, "Known issues"),
    h("p", {}, "The caveats that apply to the numbers on this site. The first notes apply to every state. ",
      "After them, each state with a county or office series has a section that repeats what its own page says beside its numbers. ",
      "FNA, the US Department of Agriculture's Food and Nutrition Administration, publishes every state's monthly count. ",
      "A flag is a word the panel attaches to a month, and the list at the foot of the page explains each one. ",
      h("a", { href: METHODS }, "How the panel is built"), " says what each series is and what it can and cannot compare.")));

  main.append(h("section", { class: "ki-group", id: "ki-general" }, h("h2", {}, "Every state"),
    ki.general.map((g) => h("section", { class: "ki-entry", id: `ki-${g.id}` }, h("h3", {}, g.title), h("p", {}, flagText(flags, g.text))))));

  main.append(h("section", { class: "ki-group", id: "ki-states" }, h("h2", {}, "State by state"),
    ki.states.map((s) => {
      const seg = s.segment;
      const [noChange] = seg.change_printed ? [null] : noChangeWords(s.name, seg);
      const measures = PAGE_ORDER.filter((m) => s.pair_flags[m]);
      return h("section", { class: "ki-entry ki-state", id: `ki-${s.source_id}` },
        h("h3", {}, h("a", { href: `#/state/${s.source_id}` }, s.name)),
        s.source_sentence ? h("p", { class: "source-line" }, s.source_sentence) : null,
        s.ratio_sentence ? h("p", {}, s.ratio_sentence) : null,
        noChange ? h("p", {}, noChange) : null,
        seg.breaks.length ? h("ul", { class: "pair-flags" }, seg.breaks.map((b) => h("li", {}, flags.word("series_break"), ": ", fmtMonth(b.month),
          b.segment === "after_series_break" ? ". The months from it are a new series, drawn from that month and starting at zero there, so the state's line is not a change from July 2025." : ". The months before it are a different series, kept in the data and not drawn."))) : null,
        measures.map((m) => h("div", { class: "ki-pair" }, h("p", { class: "ki-measure" }, KI_MEASURE[m] ?? MEASURE_LABEL[m] ?? m),
          pairFlagList(flags, Object.entries(s.pair_flags[m])))),
        s.series_sentence ? h("p", {}, s.series_sentence) : null,
        seriesFlagList(flags, s.series_flags),
        h("p", { class: "muted ki-checked" }, `These notes were last checked on ${fmtDate(s.checked)}.`));
    })));

  main.append(endmatter(downloads([
    ["The known issues (JSON)", `${DATA}known-issues.json`],
    ["The data dictionary (JSON)", `${DATA}dictionary.json`],
  ]), flags.legend()));
  return ki.built_from;
}

// --- the report form ------------------------------------------------------------------------
// `#/report`: a reader names a number that looks wrong and their own mail app sends it, since
// the page has no server (design, *Reporting a number*). The address's query prefills the
// form from the view the reader came from (reportLink); report.js writes the email.

async function loadReport(ctx) {
  const [nat, dict] = await Promise.all([load("national.json"), load("dictionary.json")]);
  const st = ctx.prefill.state;
  const s = nat.jurisdictions.some((j) => st && j.panel_source_id === st) ? await load(`states/${st}.json`) : null;
  return { nat, dict, s };
}

function buildReport(ctx, { nat, dict, s: first }, main) {
  const pre = ctx.prefill;
  const js = [...nat.jurisdictions].sort((a, b) => a.name.localeCompare(b.name));
  const byFips = new Map(js.map((j) => [j.state_fips, j]));
  const startJur = js.find((j) => pre.state && j.panel_source_id === pre.state) ?? null;
  const option = (value, label, selected) => h("option", { value, selected }, label);
  const field = (control, label, hint) => {
    if (hint) { hint.id = `${control.id}-hint`; control.setAttribute("aria-describedby", hint.id); }
    return h("div", { class: "field" }, h("label", { for: control.id }, label), control, hint);
  };

  // The page redraws on a theme change or a turned phone (render), so the reader's choices
  // and words are kept for the form's address and put back.
  const draft = uiFor(reportHash(pre), {});
  const startFips = draft.fips ?? startJur?.state_fips ?? "";
  const wantMeasure = draft.measure ?? pre.measure;

  const stateSel = h("select", { id: "report-state" },
    option("", "Choose a state", !startFips), js.map((j) => option(j.state_fips, j.name, j.state_fips === startFips)));
  const unitSel = h("select", { id: "report-unit" });
  const unitHint = h("p", { class: "hint muted" });
  const monthSel = h("select", { id: "report-month" });
  // The measures the page draws, in the dictionary's order and glossed in its words.
  const measures = dict.page_measures;
  const measureSel = h("select", { id: "report-measure" },
    measures.map((m) => option(m, MEASURE_LABEL[m] ?? m, m === wantMeasure)),
    option("", "Something else, or not sure", !measures.includes(wantMeasure)));
  const measureHint = h("p", { class: "hint muted" });
  const showGloss = () => { measureHint.textContent = dict.measures[measureSel.value] ?? "Say which number in the box below."; };
  measureSel.addEventListener("change", showGloss);
  const text = h("textarea", { id: "report-text", rows: "6", required: true });
  text.value = draft.text ?? "";
  const status = h("p", { class: "report-status", "aria-live": "polite" });

  // The state's own file gives its units and months; a state with FNA's totals only has neither.
  let s = first?.state_fips === startFips ? first : null;
  const fill = (wantUnit, wantMonth) => {
    const j = byFips.get(stateSel.value);
    const units = s ? [...s.units].sort((a, b) => (a.name ?? a.source_unit_id).localeCompare(b.name ?? b.source_unit_id)) : [];
    unitSel.replaceChildren(
      option("", j ? "The state as a whole" : "Choose a state first", !wantUnit),
      ...units.map((u) => option(u.source_unit_id, u.name ?? u.source_unit_id, u.source_unit_id === wantUnit)));
    unitSel.disabled = !units.length;
    unitHint.textContent = j && !s ? `The panel has FNA's statewide count for ${j.name} only, no county or office series.` : "";
    const held = s ? [...Object.values(s.series).flatMap((x) => x.months.map((r) => r.month)), ...j.months.map((r) => r.month)]
      : j ? j.months.map((r) => r.month) : nat.path.map((p) => p.month);
    const months = [...new Set(held)].sort().reverse();
    monthSel.replaceChildren(option("", "Not one month, or not sure", !months.includes(wantMonth)),
      ...months.map((m) => option(m, fmtMonth(m), m === wantMonth)));
  };
  const save = () => Object.assign(draft, {
    fips: stateSel.value, unit: unitSel.value, month: monthSel.value, measure: measureSel.value, text: text.value });
  let seq = 0;
  const pickState = async (wantUnit, wantMonth) => {
    const mine = ++seq;
    const st = byFips.get(stateSel.value)?.panel_source_id;
    s = null;
    fill(null, wantMonth);
    if (!st) return;
    const loaded = await load(`states/${st}.json`).catch(() => null);
    if (mine !== seq) return;
    s = loaded;
    fill(wantUnit, monthSel.value);
    save();
  };
  stateSel.addEventListener("change", () => pickState(null, monthSel.value));
  if (s || !byFips.get(startFips)?.panel_source_id) {
    fill(draft.unit ?? (pre.unit && s ? `${s.source_id}:${pre.unit}` : null), draft.month ?? pre.month);
  } else pickState(draft.unit, draft.month);
  showGloss();

  const current = () => {
    const j = byFips.get(stateSel.value);
    const u = s?.units.find((x) => x.source_unit_id === unitSel.value);
    const st = j?.panel_source_id;
    const view = u ? unitHash(u.source_unit_id) : st ? `#/state/${st}` : "#/";
    return {
      state: j ? { label: j.name, id: st } : null,
      unit: u ? { label: u.name ?? u.source_unit_id, id: u.source_unit_id } : null,
      month: monthSel.value ? { label: fmtMonth(monthSel.value), id: monthSel.value } : null,
      measure: measureSel.value ? { label: MEASURE_LABEL[measureSel.value] ?? measureSel.value, id: measureSel.value } : null,
      text: text.value,
      page: new URL(view, location.href).href,
      build: nat.built_from.panel_sha256.slice(0, 12),
    };
  };
  const send = (e) => {
    e.preventDefault();
    status.textContent = `Your email app should open with the message to ${CONTACT}. If it does not, copy what you wrote and send it to that address.`;
    location.href = mailtoURL(CONTACT, reportMessage(current()));
  };

  main.append(h("nav", { class: "crumbs" }, h("a", { href: "#/" }, "All jurisdictions"), " / Report a number"),
    h("header", { class: "intro" },
      h("h1", {}, "Report a number that looks wrong"),
      h("p", {}, "Tell us which number and what looks wrong with it. The button opens your email app with a message to ",
        CONTACT, ", filled in from this form, with the address of the page the number is on and the build the page came from. Nothing is sent until you send it from there.")),
    h("form", { class: "report-form", onsubmit: send, oninput: save, onchange: save },
      field(stateSel, "State"),
      field(unitSel, "County or office", unitHint),
      field(monthSel, "Month"),
      field(measureSel, "Measure", measureHint),
      field(text, "What looks wrong", h("p", { class: "hint muted" }, "The number you see, the one you expected and where it comes from, if you know.")),
      h("div", { class: "report-send" },
        h("button", { type: "submit" }, "Write the email"),
        h("p", {}, "No email app? Write to ", h("span", { class: "address" }, CONTACT), ".")),
      status));
  return nat.built_from;
}

// --- search ---------------------------------------------------------------------------------
// The header's search: search.json, a build output of `site data`, lists every
// jurisdiction and unit with the names a reader might type; this filters it as they type.

const fold = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const words = (s) => fold(s).split(/[^a-z0-9]+/).filter(Boolean);

/** Entries whose words start with every typed word, best first: the name beginning with
 * what was typed, then every typed word in the name, then a match through a county or
 * the state's name; states before units, then by name. */
function searchMatches(entries, query, limit = 10) {
  const q = words(query);
  if (!q.length) return { shown: [], more: 0 };
  const scored = [];
  for (const e of entries) {
    const name = words(e.name ?? e.source_unit_id);
    const counties = (e.counties ?? []).flatMap(words);
    const all = [...name, ...counties, ...words(e.state)];
    if (!q.every((t) => all.some((w) => w.startsWith(t)))) continue;
    const viaName = q.every((t) => name.some((w) => w.startsWith(t)));
    const score = fold(e.name ?? e.source_unit_id).startsWith(fold(query).trim()) ? 0 : viaName ? 1 : 2;
    scored.push([score, e.kind === "state" ? 0 : 1, e]);
  }
  scored.sort((a, b) => a[0] - b[0] || a[1] - b[1] || (a[2].name ?? "").localeCompare(b[2].name ?? ""));
  return { shown: scored.slice(0, limit).map(([score, , e]) => ({ e, viaCounty: score === 2 })), more: Math.max(0, scored.length - limit) };
}

function searchHref(e) {
  if (e.kind === "state") return e.source_id ? `#/state/${e.source_id}` : null;
  return unitHash(e.source_unit_id);
}

function initSearch() {
  const input = document.getElementById("search");
  const list = document.getElementById("search-results");
  let entries = null, options = [], at = -1;
  const ensure = () => { if (!entries) load("search.json").then((d) => { entries = d.entries; if (input.value) draw(); }).catch(() => { entries = []; }); };
  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); at = -1; };
  const go = (o) => {
    const href = searchHref(o.e);
    if (!href) return;
    input.value = "";
    close();
    input.blur();
    location.hash = href;
  };
  const mark = (i) => {
    at = i;
    [...list.children].forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
    if (i >= 0) {
      input.setAttribute("aria-activedescendant", `search-opt-${i}`);
      list.children[i].scrollIntoView({ block: "nearest" });
    } else input.removeAttribute("aria-activedescendant");
  };
  const draw = () => {
    if (!entries) return;
    const { shown, more } = searchMatches(entries, input.value);
    options = shown;
    const detail = ({ e, viaCounty }) => {
      if (e.kind === "state") return e.source_id ? "State page" : "FNA state totals only; no state page";
      const hit = viaCounty && e.counties.find((c) => words(input.value).every((t) => words(c).some((w) => w.startsWith(t))));
      // A unit that is one county is that county; one of several serves them.
      return hit ? `${e.state}; ${e.counties.length > 1 ? "serves " : ""}${hit}` : e.state;
    };
    list.replaceChildren(...shown.map((o, i) => h("li", {
      id: `search-opt-${i}`, role: "option", "aria-selected": "false", "aria-disabled": searchHref(o.e) ? null : "true",
      class: searchHref(o.e) ? null : "no-page",
      onmousedown: (ev) => { ev.preventDefault(); go(o); },
    }, h("span", { class: "opt-name" }, o.e.name ?? o.e.source_unit_id), h("span", { class: "opt-detail" }, detail(o)))));
    if (!shown.length && input.value.trim()) list.append(h("li", { class: "none", role: "presentation" }, "No state, county or office by that name."));
    if (more) list.append(h("li", { class: "none", role: "presentation" }, `${more} more; keep typing to narrow them.`));
    const open = Boolean(input.value.trim());
    list.hidden = !open;
    input.setAttribute("aria-expanded", String(open && shown.length > 0));
    mark(shown.length ? 0 : -1);
  };
  input.addEventListener("focus", ensure);
  input.addEventListener("input", () => { ensure(); draw(); });
  input.addEventListener("blur", close);
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" && options.length) { if (list.hidden) draw(); else mark((at + 1) % options.length); }
    else if (e.key === "ArrowUp" && options.length) mark((at - 1 + options.length) % options.length);
    else if (e.key === "Enter" && at >= 0) go(options[at]);
    else if (e.key === "Escape") { if (!list.hidden) close(); else input.value = ""; }
    else return;
    e.preventDefault();
  });
}

// --- footer, router, theme ------------------------------------------------------------------

// citation: manifest.json's block from CITATION.cff, so the DOI shows once it is added there.
// ctx carries the view's choices for the report form's link (reportLink).
function footer(ctx, built, st, citation) {
  const sources = Object.entries(built.sources);
  const here = st && built.sources[st];
  const vintageWords = (sid, vs) => (vs.length <= 4
    ? `${sid} ${vs.length === 1 ? "vintage" : "vintages"}: ${vs.join(", ")}.`
    : `${sid}: ${vs.length} vintages, from ${vs[0]} to ${vs[vs.length - 1]}; every date is below.`);
  return h("div", {},
    citation ? h("p", { class: "cite" }, "Cite as: ", citation.text.slice(0, -citation.url.length),
      h("a", { href: citation.url }, citation.url)) : null,
    h("p", {}, h("a", { href: "#/known-issues" }, "Known issues"), " with the numbers, state by state."),
    h("p", {}, "Questions and corrections: ", h("a", { href: `mailto:${CONTACT}` }, CONTACT), ". ",
      ctx.level === "report" ? null : [reportLink(ctx), "."]),
    h("p", {}, h("a", { href: METHODS }, "How the panel is built"), ", the methods note. Code is under the MIT License; the panel, this page's data and the documentation are under ",
      h("a", { href: CC_BY }, "CC BY 4.0"), ": use them for anything, with attribution. The archived state files are redistributed as the agencies published them; the federal files are public domain, and rights in the state files stay with the agencies that published them."),
    h("p", {}, "Built from ", h("a", { href: `${DATA}panel.parquet` }, "panel.parquet"), ` ${built.panel_sha256.slice(0, 12)} `,
      h("span", { title: built.panel_sha256 }, "(SHA-256, first 12 characters)"),
      `. FNA data as of ${built.fns_data_as_of}.`,
      here ? ` ${vintageWords(st, here)}` : ""),
    h("details", {}, h("summary", {}, "Every source's vintages"),
      h("ul", { class: "vintages" }, sources.map(([sid, vs]) => h("li", {}, h("code", {}, sid), `: ${vs.join(", ")}`)))));
}

const LEVELS = {
  0: [loadCountry, buildCountry],
  1: [loadState, buildState],
  2: [loadUnit, buildUnit],
  "known-issues": [loadKnownIssues, buildKnownIssues],
  report: [loadReport, buildReport],
};

// `anchor` is the id of the element to scroll to: `?chart=<id>` names a chart section on
// any page, and `?state=<st>` a state's section of the known-issues page.
function parse() {
  // A malformed escape in the hash (#/state/%E0) throws here; render draws Not found for it.
  const raw = decodeURIComponent(location.hash.slice(1)) || "/";
  const [path, q = ""] = raw.split("?");
  const parts = path.split("/").filter(Boolean);
  const params = new URLSearchParams(q);
  const chart = params.get("chart");
  if (parts[0] === "known-issues" && parts.length === 1) {
    const st = params.get("state");
    return { level: "known-issues", path: "/known-issues", slug: "snap-known-issues", chart,
      anchor: /^[a-z]{2}$/.test(st ?? "") ? `ki-${st}` : chart ? `chart-${chart}` : null };
  }
  if (parts[0] === "report" && parts.length === 1) {
    return { level: "report", path: "/report", slug: "snap-report", chart, prefill: reportPrefill(params) };
  }
  if (parts[0] === "state" && /^[a-z]{2}$/.test(parts[1] ?? "")) {
    return { level: 1, st: parts[1], path: `/state/${parts[1]}`, slug: `snap-${parts[1]}`, chart };
  }
  if (parts[0] === "unit" && /^[a-z]{2}$/.test(parts[1] ?? "") && /^[A-Za-z0-9_.-]+$/.test(parts[2] ?? "") && !/^\.+$/.test(parts[2])) {
    return { level: 2, st: parts[1], id: parts[2], path: `/unit/${parts[1]}/${parts[2]}`, slug: `snap-${parts[1]}-${parts[2]}`, chart };
  }
  return { level: 0, path: "/", slug: "snap-national", chart };
}

let renderSeq = 0;
let lastPath = null;
async function render({ keepScroll = false } = {}) {
  const seq = ++renderSeq;
  const main = document.getElementById("main");
  const foot = document.getElementById("footer");
  const y = window.scrollY;
  hideTip();
  let ctx = { level: 0, path: "/", slug: "snap-national", chart: null };
  try {
    ctx = parse();
    const [loadFn, build] = LEVELS[ctx.level];
    const data = await loadFn(ctx);
    if (seq !== renderSeq) return;
    main.replaceChildren();
    const built = build(ctx, data, main);
    const manifest = await load("manifest.json").catch(() => null);
    if (seq !== renderSeq) return;
    foot.replaceChildren(footer(ctx, manifest?.built_from ?? built, ctx.st, manifest?.citation));
    document.title = `${document.querySelector("#main h1")?.textContent ?? "SNAP"} · SNAP county panel`;
  } catch (e) {
    if (seq !== renderSeq) return;
    main.replaceChildren(h("h1", {}, "Not found"), h("p", {}, `This page could not load its data (${e.message}). `,
      h("a", { href: "#/" }, "Back to all jurisdictions"), "."));
  }
  const anchor = ctx.anchor ?? (ctx.chart ? `chart-${ctx.chart}` : null);
  const target = anchor && document.getElementById(anchor);
  if (target && !keepScroll) target.scrollIntoView();
  else if (keepScroll) window.scrollTo(0, y);
  else if (lastPath !== ctx.path) window.scrollTo(0, 0);
  lastPath = ctx.path;
}

const THEME_KEY = "snap-panel-theme";
function applyTheme(choice) {
  if (choice === "light" || choice === "dark") document.documentElement.dataset.theme = choice;
  else delete document.documentElement.dataset.theme;
}

function init() {
  const select = document.getElementById("theme");
  select.value = localStorage.getItem(THEME_KEY) ?? "system";
  applyTheme(select.value);
  select.addEventListener("change", () => {
    localStorage.setItem(THEME_KEY, select.value);
    applyTheme(select.value);
    render({ keepScroll: true });
  });
  initSearch();
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => render({ keepScroll: true }));
  window.addEventListener("hashchange", () => render());
  let lastW = document.getElementById("main").clientWidth;
  let timer;
  window.addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const w = document.getElementById("main").clientWidth;
      if (Math.abs(w - lastW) > 24) { lastW = w; render({ keepScroll: true }); }
    }, 200);
  });
  render();
}

init();
