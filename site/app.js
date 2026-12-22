// The page: a router over each page's path (since 2026-12-18) and one builder per view (docs/site/design.md, *The pages*).
// Every number and sentence printed is a field of a file under data/site/; this module
// chooses which, formats it and lays it out, and computes nothing a reader could quote.
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { feature } from "https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/+esm";
import { barChart, hideTip, key, lineChart, ramp, stateMap, tokens } from "./charts.js";
import { dataTable, downloadLink } from "./table.js";
import { tileGrid } from "./tiles.js";
import { fmtBytes, fmtDate, fmtInt, fmtMonth, fmtMonthShort, fmtPct, fmtShare } from "./format.js";
import { CONTACT, mailtoURL, reportChoices, reportHash, reportMessage } from "./report.js";
import { address, notesView, parse } from "./route.js";
import { METHODS, linkPlan, localCopies, once } from "./links.js";

const DATA = "/data/site/";
// The report form's labels for the page's measures, as the measure control names them.
const MEASURE_LABEL = { persons: "People", households: "Households", persons_adults: "Adults", persons_children: "Children" };
const FIRST_RELEASE = ["fns_preliminary", "fns_initial"];

// --- data ---------------------------------------------------------------------------

const cache = new Map();
/** Move to another view's address, as following a link to it does. */
function navigate(href) {
  const url = new URL(href, location.href);
  if (url.pathname + url.search + url.hash === location.pathname + location.search + location.hash) return;
  history.pushState(null, "", url.pathname + url.search + url.hash);
  render();
}

function load(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(DATA + path).then((r) => {
      if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
      return r.json();
    }));
  }
  return cache.get(path);
}

// --- DOM ----------------------------------------------------------------------------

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

/** Append what is there, skipping the parts a page leaves out (null, false). */
const put = (el, ...kids) => el.append(...kids.flat(Infinity).filter((k) => k != null && k !== false));
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
/** A row's page; `measure` where the page it is reached from shows a measure other than its first. */
const unitHash = (uid, measure) => `/unit/${uid.split(":")[0]}/${uid.split(":").slice(1).join(":")}/${measure ? `?measure=${measure}` : ""}`;
/** Where links to files of the checkout go (site/links.js): set from the manifest before each
 * view is built. The deploy's manifest says it is the deploy, and there nothing is asked; elsewhere
 * the local copies are asked for once per load, and only once the manifest has said otherwise. */
const probe = once(() => localCopies());
let linking = { href: () => null, note: () => null };
/** An archived file's address: the local copy, the file on GitHub, or null for no link. */
const archived = (path) => linking.href(path);
/** The archive's line, as a note, where this page's archive links go to GitHub. */
const archiveLine = () => {
  const note = linking.note();
  return note ? h("p", { class: "table-note" }, note) : null;
};
const widthOf = (el) => Math.max(280, Math.floor(el.getBoundingClientRect().width || el.clientWidth || 640));

function crumbs(...parts) {
  return h("nav", { class: "crumbs", "aria-label": "Breadcrumb" },
    parts.flatMap((p, i) => [i ? " / " : null, Array.isArray(p) ? h("a", { href: p[0] }, p[1]) : h("span", { "aria-current": "page" }, p)]));
}

/** A control of two or more buttons, the chosen one pressed. */
function toggle(options, current, onPick, label) {
  return h("span", { class: "toggle", role: "group", "aria-label": label },
    options.map(([value, text]) => h("button", { type: "button", class: value === current ? "on" : null,
      "aria-pressed": String(value === current), onclick: () => onPick(value) }, text)));
}

/** A heading's id, for a table to name itself by. */
let idSeq = 0;
const nextId = (stem) => `${stem}-${++idSeq}`;

/** Charts and maps drawn at their container's width, drawn again when it changes. */
const redraws = new Set();
function drawn(slot, draw) {
  const run = () => draw(slot);
  queueMicrotask(run);
  redraws.add(run);
  return slot;
}

/** "Since 2023 / All months", only where the series starts before 2023. */
/** A chart's note under the months it shows: "Since 2023" has its own, which counts only the
 * gaps in its line that view draws. */
function chartNote(chart, ui) {
  return chart.since_2023 && ui.range === "since2023" ? chart.note_since_2023 : chart.note;
}

function rangeToggle(show, ui, redraw) {
  return show ? toggle([["since2023", "Since 2023"], ["all", "All months"]], ui.range, (v) => { ui.range = v; redraw(); }, "Months shown") : null;
}

/** The month cell: the month in full, or short at phone width with the notes and the
 * source file under it, since those columns are dropped there. */
function monthCell(m, notes, files) {
  return [h("span", { class: "wide-only" }, fmtMonth(m)), h("span", { class: "narrow-only" }, fmtMonthShort(m)),
    notes?.length ? h("span", { class: "sub narrow-only" }, notes.join(". ")) : null,
    files?.length ? h("span", { class: "sub narrow-only" }, fileCell(files, true)) : null];
}

/** One archived file as a link, or several behind "N files", listed in place when opened. The
 * link's text is the file's name, cut to its cell's width by the stylesheet; `short`, under a
 * month at phone width, makes it "file". Either way the title gives the whole name and the fetch date. */
function fileCell(files, short = false) {
  if (!files.length) return "";
  const a = (f, brief) => h("a", { href: archived(f.path), title: [f.name, f.fetched_text].filter(Boolean).join(". "),
    "aria-label": brief ? `file ${f.name}` : null }, brief ? "file" : f.name);
  if (files.length === 1) return a(files[0], short);
  return h("details", { class: "files" }, h("summary", {}, `${files.length} files`), h("ul", {}, files.map((f) => h("li", {}, a(f, false)))));
}

/** The sentence that names, once, the file or files every month of a table was read from
 * (`files_once` in the data), as a note under the table's heading; more than three files are
 * listed behind their count. Null where the months differ and the table keeps its column. */
function filesOnce(once, fileOf) {
  if (!once) return null;
  const files = once.paths.map(fileOf).filter(Boolean);
  return [h("p", { class: "table-note" }, namingFiles(once.text, files)),
    files.length > 3 ? h("div", { class: "table-note" }, fileCell(files)) : null];
}

/** Move to a section of the page and put the keyboard at its heading. */
function jumpTo(id) {
  const sec = document.getElementById(id);
  if (!sec) return;
  sec.scrollIntoView();
  const hd = sec.querySelector("h2");
  if (hd) { hd.setAttribute("tabindex", "-1"); hd.focus({ preventScroll: true }); }
}

/** A sentence from the data that names archived files: each file's name, where it appears, is
 * the link to the file, with its fetch date as the link's title. */
function namingFiles(text, files) {
  const out = [];
  let rest = text;
  for (const f of files) {
    const i = rest.indexOf(f.name);
    if (i < 0) continue;
    out.push(rest.slice(0, i), h("a", { href: archived(f.path), title: f.fetched_text ?? null }, f.name));
    rest = rest.slice(i + f.name.length);
  }
  out.push(rest);
  return out;
}

/** A month named in a label from the data, given short ("Oct 2026") for a table cell. */
const shortMonths = (text, ...months) => months.reduce((t, m) => (m ? t.replace(fmtMonth(m), fmtMonthShort(m)) : t), text ?? "");

/** A section's heading row: the heading and the controls beside it. */
function secHead(heading, ...tools) {
  return h("div", { class: "sec-head" }, heading, tools.some(Boolean) ? h("div", { class: "tools" }, tools) : null);
}

/** A table section's parts: its heading, its note and the table, the table named by both. */
function tableBits(title, note) {
  const hid = nextId("t"), nid = note ? nextId("n") : null;
  return { heading: h("h2", { id: hid }, title), note: note ? h("p", { class: "table-note", id: nid }, note) : null, labelledBy: hid, describedBy: nid };
}

/** A chart's months as a table, behind a disclosure under it: named by the chart's title, with its CSV. */
function chartTable(columns, rows, { label, file, noun = "months", summary = null }) {
  const t = dataTable({ columns, rows, limit: 24, noun, state: {}, label });
  return h("details", { class: "panel-table" }, h("summary", {}, summary ?? "Show the months as a table"),
    h("p", { class: "more" }, downloadLink(t, file)), t);
}

// --- the home page -------------------------------------------------------------------

function buildHome(ctx, { nat, manifest }, main) {
  const home = nat.home;
  const ui = ctx.ui;
  const t = tokens();
  const c = home.country;
  const fnaFiles = home.fna_files ?? [];
  ctx.report = () => ({ month: c.headline.month, measure: c.measure });

  // The country's chart: FNA's count for all 51, with its first-release months hollow.
  const path = nat.path.filter((p) => p.month >= c.chart.start && p.month <= c.chart.end);
  const spec = { title: c.title, start: c.chart.start, end: c.chart.end, rules: c.chart.rules,
    lines: [{ label: c.title, color: "orange", points: path.map((p) => ({ m: p.month, v: p.persons, first: p.preliminary || p.initial })) }] };
  const redraw = () => rebuild(ctx, () => buildHome(ctx, { nat, manifest }, main));
  const country = h("section", { class: "sec", id: "country" },
    h("h2", {}, c.title),
    h("div", { class: "country-head" },
      h("div", { class: "figures" },
        h("dl", { class: "figure figure-fns figure-main" }, h("dt", {}, c.headline.label), h("dd", {}, c.headline.text)),
        c.headline.changes.map((ch) => h("dl", { class: "figure" },
          h("dt", {}, ch.label),
          h("dd", {}, ch.text)))),
      h("div", { class: "tools" }, rangeToggle(c.chart.since_2023, ui, redraw))),
    c.headline.note ? h("p", { class: "words muted" }, c.headline.note) : null,
    drawn(h("div", { class: "chart" }), (slot) => slot.replaceChildren(lineChart(spec, { width: widthOf(slot), height: window.innerWidth > 700 ? 200 : 220, band: home.band, range: ui.range }))),
    c.chart.note || c.chart.source ? h("p", { class: "chart-note" }, c.chart.note, c.chart.note && c.chart.source ? " " : null,
      c.chart.source ? namingFiles(c.chart.source, fnaFiles) : null) : null,
    c.chart.source && fnaFiles.length ? archiveLine() : null,
    chartTable([
      { label: "Month", cls: "month", cell: (r) => fmtMonth(r.month), csv: (r) => r.month },
      { label: c.title, num: true, cell: (r) => fmtInt(r.persons), csv: (r) => r.persons ?? "" },
    ], [...path].reverse(), { label: c.title, file: "snap-country-months.csv" }));

  // Every state: the coverage table.
  const nouns = [...new Set(home.states.map((s) => s.noun))];
  const countLabel = nouns.length === 1 ? cap(nouns[0]) : "Latest count";
  const rows = [...home.states].sort((a, b) => (b.source_id ? 1 : 0) - (a.source_id ? 1 : 0) || a.name.localeCompare(b.name));
  const columns = [
    { label: "State", cls: "name", sort: (r) => r.name, csv: (r) => r.name,
      cell: (r) => [r.source_id ? h("a", { href: `/state/${r.source_id}/` }, r.name) : r.name,
        h("span", { class: "sub narrow-only" }, `${r.county_data}, ${shortMonths(r.month_label, r.month)}`),
        // A phone has no column for the difference from FNA, so it rides under the name in words.
        r.fna_difference.phrase ? h("span", { class: "sub narrow-only" }, shortMonths(r.fna_difference.phrase, r.fna_difference.month)) : null] },
    { label: "County data", cls: "wide-only", tdCls: "county-data", sort: (r) => r.places, cell: (r) => r.county_data },
    { label: "Months held", cls: "wide-only", tdCls: "nowrap", sort: (r) => r.first, csv: (r) => (r.held_count ? `${r.held}, ${r.held_count}` : r.held),
      cell: (r) => [shortMonths(r.held, r.first, r.last), r.held_count ? h("span", { class: "sub" }, r.held_count) : null] },
    { label: "Latest month", cls: "wide-only", tdCls: "nowrap", sort: (r) => r.month, cell: (r) => shortMonths(r.month_label, r.month), csv: (r) => r.month_label },
    { label: countLabel, num: true, sort: (r) => r.value, csv: (r) => r.value ?? "",
      cell: (r) => [fmtInt(r.value), nouns.length > 1 ? ` ${r.noun}` : null] },
    // A phone has no column from July 2025, so this one prints the row's first change that can
    // be printed (`narrow_change`): from July 2025, labeled in the cell, where the change from
    // twelve months earlier is a dash (a latest month of November 2026, a year after the shutdown).
    { label: "From twelve months earlier", num: true, sort: (r) => r.change_12_pct, csv: (r) => r.change_12_pct ?? "",
      cell: (r) => [h("span", { class: "wide-only" }, fmtPct(r.change_12_pct)),
        h("span", { class: "narrow-only" }, fmtPct(r.narrow_change.pct),
          r.narrow_change.label ? h("span", { class: "sub" }, shortMonths(r.narrow_change.label, r.narrow_change.from_month)) : null)] },
    { label: "From July 2025", num: true, cls: "wide-only", sort: (r) => r.change_july_pct, cell: (r) => fmtPct(r.change_july_pct), csv: (r) => r.change_july_pct ?? "" },
    // The month most cells are for is in the heading; a cell for another month names its own.
    { label: home.difference_heading, num: true, cls: "wide-only", sort: (r) => r.fna_difference.pct,
      csvLabel: "Difference from FNA (percent)", csv: (r) => r.fna_difference.pct ?? "",
      cell: (r) => [r.fna_difference.text, r.fna_difference.month_label ? h("span", { class: "sub" }, shortMonths(r.fna_difference.month_label, r.fna_difference.month)) : null] },
    { label: "Difference from FNA, month", csvOnly: true, csv: (r) => r.fna_difference.month ?? "" },
    // Where no difference is printed, the reason the cell gives ("FNA's count").
    { label: "Difference from FNA, why none", csvOnly: true, csv: (r) => r.fna_difference.reason ?? "" },
  ];
  ui.states ??= {};
  const tb = tableBits("Every state", home.states_caption);
  const table = dataTable({ columns, rows, noun: "states and D.C.", state: ui.states, labelledBy: tb.labelledBy, describedBy: tb.describedBy });
  table.classList.add("states-table");
  const states = h("section", { class: "sec", id: "states" },
    secHead(tb.heading, downloadLink(table, "snap-states.csv")), tb.note, table,
    // The difference's note at every width: a phone prints the difference under each name.
    h("p", { class: "table-note under" }, home.dash_note, ` ${home.difference_note}`),
    home.fna_source ? h("p", { class: "table-note" }, namingFiles(home.fna_source, fnaFiles)) : null);

  // The tile map, below the table at desktop width and absent on a phone.
  const tk = home.tile_key;
  const fill = d3.scaleLinear(tk.domain, [t.seqHi, t.seqLo]).clamp(true);
  const sparks = new Map(nat.jurisdictions.map((j) => [j.state_fips, j.months.filter((r) => r.month >= tk.spark_from).map((r) => r.persons)]));
  const tiles = h("section", { class: "sec wide-only", id: "map" },
    h("h2", {}, tk.title),
    h("div", { class: "tiles-wrap" }, tileGrid({ states: home.states, sparks, fill, tokens: t, hrefOf: (s) => (s.source_id ? `/state/${s.source_id}/` : null) })),
    h("div", { class: "keyline" }, h("span", {}, tk.label), ramp({ color: fill, domain: tk.domain, ticks: tk.ticks, width: 220, label: tk.label }), h("span", {}, tk.bold)));

  // Getting the data.
  // The sentences are the data's (`home.data`); the citation and the license are the footer's.
  const dl = manifest?.downloads ?? {};
  const size = (file) => (dl[file] ? ` (${fmtBytes(dl[file].bytes)}).` : ".");
  const guideHref = { "dictionary.json": `${DATA}dictionary.json`, methods: linking.href(METHODS), "fetch_log.jsonl": `${DATA}fetch_log.jsonl` };
  const data = h("section", { class: "sec getdata", id: "data" },
    h("h2", {}, "Get the data"),
    h("p", {}, home.data.sentence, " ",
      h("a", { href: `${DATA}panel.parquet`, download: "" }, home.data.download), size("panel.parquet")),
    h("pre", {}, h("code", {}, ["import polars as pl", "panel = pl.read_parquet(\"panel.parquet\")", "panel.filter(pl.col(\"measure\") == \"persons\")"].join("\n"))),
    h("p", {}, home.data.csv.sentence, " ", h("a", { href: `${DATA}panel-csv.zip`, download: "" }, home.data.csv.download), size("panel-csv.zip")),
    h("p", {}, home.data.guide.map((g, i) => [i ? " " : null, h("a", { href: guideHref[g.file] }, g.link), ` ${g.rest}`])));

  put(main, 
    h("h1", {}, home.heading),
    // The opening paragraph is the maintainer's to edit, in src/snap_panel/site/pages.py, build_home.
    h("p", { class: "opening" }, home.opening),
    h("p", { class: "facts-line" }, boldFigures(home.coverage_line, home.facts.map((f) => f.value))),
    h("div", { class: "big-search search", role: "search" },
      h("label", { for: "find", class: "visually-hidden" }, "Find a state, county or office"),
      h("input", { id: "find", type: "search", placeholder: "Find a state, county or office", autocomplete: "off", spellcheck: "false",
        role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": "find-results" }),
      h("ul", { id: "find-results", role: "listbox", "aria-label": "Matches", hidden: true })),
    country, states, tiles, data);
  initSearch(document.getElementById("find"), document.getElementById("find-results"));
  return home.heading;
}

/** A sentence as written, its figures (found in order) in bold. */
function boldFigures(text, figures) {
  const out = [];
  let at = 0;
  for (const f of figures) {
    const i = text.indexOf(f, at);
    if (i < 0) continue;
    out.push(text.slice(at, i), h("b", {}, f));
    at = i + f.length;
  }
  out.push(text.slice(at));
  return out;
}

/** The manifest's license sentence, the license's name in it a link. */
function licenseSentence(license) {
  if (!license) return null;
  const [before, after] = license.text.split(license.link);
  return [before, h("a", { href: license.url }, license.link), after, " "];
}

// --- a state -----------------------------------------------------------------------------

/** A state the data has a page for; any other (Georgia, Wyoming) is Not found without asking
 * the server for a file it does not have. */
async function hasPage(st) {
  const nat = await load("national.json");
  if (!nat.jurisdictions.some((j) => j.panel_source_id === st)) throw new Error(`no page for the state ${st}`);
}

async function loadState(ctx) {
  await hasPage(ctx.st);
  const s = await load(`states/${ctx.st}.json`);
  const topo = await load(`geo/${ctx.st}.topojson`).catch(() => null);
  const geo = topo ? feature(topo, topo.objects[ctx.st]) : null;
  return { s, geo };
}

/** The measure control, with the clause the data carries for a measure whose definition the source leaves open. */
function measureControl(page, ui, redraw) {
  const m = page.measures.find((x) => x.key === ui.measure);
  return h("div", { class: "measure" },
    page.measures.length > 1 ? toggle(page.measures.map((x) => [x.key, x.label]), ui.measure, (v) => {
      ui.measure = v;
      measureInHash(ui.ctx, v, page.opens_on);
      redraw();
    }, "Measure") : null,
    m?.clause ? h("p", { class: "clause" }, m.clause) : null);
}

/** Put the measure in the address, so a link to the page opens on it. */
function measureInHash(ctx, measure, opensOn) {
  const q = measure && measure !== opensOn ? `?measure=${measure}` : "";
  // The entry keeps its state, which holds the key its scroll position is kept under (render).
  history.replaceState(history.state, "", `${ctx.path}/${q}`);
  // The view drawn is now this address's, so a later move to another entry with the address
  // this one had (back two, to the same page on its first measure) is a move and redraws.
  lastAddress = address(location).address;
}

function leadBlock(hl) {
  return h("div", { class: "lead" },
    h("dl", { class: "main" }, h("dt", {}, hl.label), h("dd", {}, hl.text)),
    h("div", { class: "side" },
      hl.changes.map((c) => h("dl", { class: "figure" },
        h("dt", {}, c.label),
        h("dd", {}, c.text))),
      hl.share ? h("dl", { class: "figure" }, h("dt", {}, hl.share.label), h("dd", {}, hl.share.text)) : null));
}

function buildState(ctx, { s, geo }, main) {
  const page = s.page;
  const ui = ctx.ui;
  if (!page.measures.some((m) => m.key === ui.measure)) ui.measure = page.opens_on;
  const bm = page.by_measure[ui.measure];
  const st = s.source_id;
  const redraw = () => rebuild(ctx, () => buildState(ctx, { s, geo }, main));
  ctx.report = () => ({ state: st, month: page.by_measure[ui.measure].headline.month, measure: ui.measure });
  const hl = bm.headline;

  // The chart: the state's count and FNA's, from the series the state file carries.
  const series = s.series[ui.measure].months.filter((r) => r.month >= bm.chart.start && r.month <= bm.chart.end);
  const withFna = bm.chart.lines.length > 1;
  const lines = [{ label: bm.chart.lines[0], color: "blue", weight: withFna ? "over" : null, labeled: true,
    points: series.map((r) => ({ m: r.month, v: r.usable ? r.state_value : null, z: r.segment })) }];
  if (withFna) {
    lines.push({ label: bm.chart.lines[1], color: "orange", weight: "under",
      points: series.map((r) => ({ m: r.month, v: r.fns_usable ? r.fns_value : null, z: "fna", first: FIRST_RELEASE.some((f) => r.fns_flags.includes(f)) })) });
  }
  // Drawn in reverse: FNA's line first, wide and light, and the state's thin over it, so both
  // show where they are the same. The key keeps the state's first.
  const spec = { title: bm.chart.title, start: bm.chart.start, end: bm.chart.end, rules: bm.chart.rules, lines: [...lines].reverse(),
    pointLabels: bm.chart.point_labels };
  const chartSec = h("section", { class: "sec", id: "chart" },
    secHead(h("h2", { class: "chart-title" }, bm.chart.title), rangeToggle(bm.chart.since_2023, ui, redraw)),
    drawn(h("div", { class: "chart" }), (slot) => slot.replaceChildren(lineChart(spec, { width: widthOf(slot), band: page.band, range: ui.range }))),
    lines.length > 1 ? key(lines.map((l) => ({ color: l.color, label: l.label, weight: l.weight }))) : null,
    chartNote(bm.chart, ui) ? h("p", { class: "chart-note" }, chartNote(bm.chart, ui)) : null);

  // The line under the chart: the way to each part of the page below it, and to the state's other page.
  const carry = ui.measure !== page.opens_on ? ui.measure : null;
  const jump = (id, text) => h("a", { href: `${ctx.path}/?${carry ? `measure=${carry}&` : ""}chart=${id}`,
    onclick: (e) => { e.preventDefault(); jumpTo(id); } }, text);
  const others = h("nav", { class: "other-pages", "aria-label": "On this page" },
    jump("rows", cap(page.row_words.many)), jump("months", "Month by month"),
    s.flows ? h("a", { href: `/state/${st}/flows/` }, s.flows.link) : null);

  put(main, 
    crumbs(["/", "All states"], s.name),
    h("h1", {}, s.name),
    h("p", { class: "source-line" }, page.subtitle),
    measureControl(page, ui, redraw),
    leadBlock(hl),
    hl.note ? h("p", { class: "words muted" }, hl.note) : null,
    h("p", { class: "words" }, bm.comparison.text, " ", h("a", { href: `/notes/${page.notes_anchor}/` }, page.notes_link), "."),
    bm.break_sentence ? h("p", { class: "words" }, bm.break_sentence) : null,
    chartSec, others,
    rowsSection(ctx, s, bm, ui, carry), mapSection(s, bm, geo, carry, jump), monthsSection(s, bm, ui));
  return s.name;
}

function rowsSection(ctx, s, bm, ui, carry) {
  const page = s.page;
  const info = new Map(page.rows.map((r) => [r.source_unit_id, r]));
  const rows = bm.rows.map((r) => ({ ...info.get(r.source_unit_id), ...r })).sort((a, b) => (b.value ?? -1) - (a.value ?? -1));
  const hasShare = rows.some((r) => r.share_pct != null);
  const columns = [
    // A county's bare name under a heading that says what the rows are (the data's `list_name`);
    // the CSV, which outlives the heading, keeps the full name.
    { label: cap(page.row_words.one), cls: "name", sort: (r) => r.list_name, csv: (r) => r.name,
      cell: (r) => [h("a", { href: unitHash(r.source_unit_id, carry) }, r.list_name), r.label ? h("span", { class: "mark" }, r.label) : null] },
    { label: fmtMonth(bm.headline.month), num: true, sort: (r) => r.value, cell: (r) => fmtInt(r.value), csv: (r) => r.value ?? "" },
    ...bm.change_columns.map((c, i) => ({ label: c.label, num: true, cls: i ? "wide-only" : null, sort: (r) => r[c.key], cell: (r) => fmtPct(r[c.key]), csv: (r) => r[c.key] ?? "" })),
    hasShare ? { label: "Share of residents", num: true, cls: "wide-only", sort: (r) => r.share_pct, cell: (r) => fmtShare(r.share_pct), csv: (r) => r.share_pct ?? "" } : null,
  ].filter(Boolean);
  ui.rows ??= {};
  // The heading's number and the "Show all" count are the same rows, named by the data.
  const tb = tableBits(bm.rows_heading, bm.rows_caption);
  const table = dataTable({ columns, rows, limit: 20, noun: bm.rows_noun, state: ui.rows, filterOf: (r) => `${r.list_name} ${r.name}`, labelledBy: tb.labelledBy, describedBy: tb.describedBy });
  const filter = h("input", { class: "filter", type: "search", placeholder: `Filter ${page.row_words.many}`, "aria-label": `Filter ${page.row_words.many}`,
    value: ui.rows.filter ?? "", oninput: (e) => { ui.rows.filter = e.target.value; table.redraw(); } });
  return h("section", { class: "sec", id: "rows" },
    secHead(tb.heading, filter, downloadLink(table, `snap-${s.source_id}-${ui.measure}-${page.row_words.many}.csv`)),
    tb.note, table);
}

function mapSection(s, bm, geo, carry, jump) {
  const info = bm.map;
  // No map where no change can shade it: the table's note has said why, and that is enough.
  if (!info.drawn || !geo) return null;
  const names = new Map(s.page.rows.map((r) => [r.source_unit_id, r.list_name]));
  const byId = new Map(bm.rows.map((r) => [r.source_unit_id, r]));
  const combinedOf = (f) => (f.properties.combined
    ? bm.combined.find((c) => c.units.length === f.properties.units.length && c.units.every((u) => f.properties.units.includes(u))) : null);
  const changeOf = (f) => {
    const c = combinedOf(f);
    return c ? c.change_pct : byId.get(f.properties.units[0])?.[info.change_key];
  };
  const shadeOf = (f) => { const c = combinedOf(f); return c ? c.shade : byId.get(f.properties.units[0])?.shade; };
  const nameOf = (f) => (f.properties.units.length === 1 ? names.get(f.properties.units[0]) ?? f.properties.name : combinedOf(f)?.name ?? f.properties.name);
  // Each end's places with their counts and changes, as the data says them.
  const lists = (bm.extremes ?? []).map((e) => h("div", { class: "extreme" },
    h("h3", {}, e.label),
    h("ul", { class: "find-list" }, e.entries.map((x) => h("li", {}, h("a", { href: unitHash(x.source_unit_id, carry) }, names.get(x.source_unit_id)),
      h("span", {}, x.text))))));
  const keySlot = h("div", { class: "keyline" });
  const slot = h("div", { class: "map-wrap" });
  drawn(slot, (el) => {
    const t = tokens();
    const color = shadeColor(t);
    el.replaceChildren(stateMap({ geo, width: Math.min(560, widthOf(el)), label: `${info.title}. ${info.description}`,
      fillOf: (f) => { const sh = shadeOf(f); return sh == null ? null : color(sh); },
      tipOf: (f) => { const v = changeOf(f); return `${nameOf(f)}: ${v == null ? info.hatch_label : fmtPct(v)}`; },
      hrefOf: (f) => (f.properties.units.length === 1 ? unitHash(f.properties.units[0], carry) : null) }));
    keySlot.replaceChildren(ramp({ stops: info.key_stops.map((k) => ({ offset: k.offset, color: color(k) })), domain: [info.low_pct, info.high_pct], ticks: info.ticks, mark: info.mark,
      width: Math.min(340, widthOf(keySlot)), hatchLabel: info.hatch_label, label: info.description }));
  });
  const [before, after] = info.table_note.split(info.table_link);
  return h("section", { class: "sec", id: "map" },
    h("h2", {}, info.title),
    h("div", { class: "map-row" }, slot, h("div", { class: "map-aside" }, keySlot,
      h("p", { class: "chart-note" }, info.description, " ", before,
        jump("rows", info.table_link), after),
      lists)));
}

/**
 * The map's colors: a place's `shade`, which the data gives (its side and its depth from 0 to 1,
 * `pages.shade`), as a color, a fall in the home tile map's purple and a rise in gold from the
 * pale end at no change (docs/site/design.md, *Encodings*). No arithmetic on the change is done here.
 */
function shadeColor(t) {
  // Interpolated as the tile map's scale is (d3's default, in RGB), so one depth is one color on both.
  const fall = d3.interpolateRgb(t.seqLo, t.seqHi), rise = d3.interpolateRgb(t.seqLo, t.riseHi);
  return (sh) => (sh.side === "fall" ? fall(sh.depth) : sh.side === "rise" ? rise(sh.depth) : t.seqLo);
}

function monthsSection(s, bm, ui) {
  const page = s.page;
  const withFna = bm.comparison.month != null;
  const filesOf = (r) => r.files.map((i) => page.files[i]);
  // Where one file holds every month the note names it once and the table has no column for it;
  // the CSV keeps the path on every row, and every note the page says once (`notes_csv`).
  const once = bm.files_once;
  const columns = [
    { label: "Month", cls: "month", cell: (r) => monthCell(r.month, r.notes, once ? [] : filesOf(r)), csv: (r) => r.month },
    { label: bm.chart.lines[0], num: true, cell: (r) => fmtInt(r.state_value), csv: (r) => r.state_value ?? "" },
    withFna ? { label: bm.chart.lines[1], num: true, cell: (r) => fmtInt(r.fns_value), csv: (r) => r.fns_value ?? "" } : null,
    withFna ? { label: "Difference", num: true, cell: (r) => fmtPct(r.difference_pct), csv: (r) => r.difference_pct ?? "" } : null,
    { label: "Notes", cls: "wide-only", tdCls: "notes", cell: (r) => r.notes.join(". "), csv: (r) => (r.notes_csv ?? r.notes).join("; ") },
    { label: "Source file", cls: "wide-only", tdCls: "file", csvOnly: Boolean(once), cell: (r) => fileCell(filesOf(r)), csv: (r) => filesOf(r).map((f) => f.path).join("; ") },
  ].filter(Boolean);
  ui.months ??= {};
  const tb = tableBits("Month by month", [bm.months_caption, bm.months_note].filter(Boolean).join(" ") || null);
  const table = dataTable({ columns, rows: bm.months, limit: 18, noun: "months", state: ui.months, labelledBy: tb.labelledBy, describedBy: tb.describedBy });
  return h("section", { class: "sec", id: "months" },
    secHead(tb.heading, downloadLink(table, `snap-${s.source_id}-${ui.measure}-months.csv`),
      h("a", { href: `${DATA}states/${s.source_id}.json`, download: `snap-${s.source_id}.json` }, "Download this state's data (JSON)")),
    tb.note, filesOnce(once, (p) => page.files.find((f) => f.path === p)), page.files.length || page.fna_files?.length ? archiveLine() : null, table,
    withFna && page.fna_source ? h("p", { class: "table-note under" }, namingFiles(page.fna_source, page.fna_files)) : null);
}

// --- applications and closures -------------------------------------------------------------

/** A panel's colors: a total in gray and its parts in the blues; otherwise blue, then gray. */
function panelColors(keys) {
  if (keys.includes("applications")) {
    const blues = ["blue", "blueAlt"];
    let i = 0;
    return keys.map((k) => (k === "applications" ? "gray" : blues[i++ % 2]));
  }
  return keys.map((_, i) => ["blue", "gray", "blueAlt"][i % 3]);
}

function buildFlows(ctx, { s }, main) {
  const f = s.flows;
  if (!f) throw new Error(`states/${s.source_id}.json has no applications or closures`);
  const page = s.page;
  const st = s.source_id;
  const t = tokens();
  ctx.report = () => ({ state: st });
  const july = page.by_measure[page.opens_on].chart.rules.filter((r) => r.month === "2025-07");
  const notesHref = (anchor) => `/notes/${page.notes_anchor}/?chart=${anchor}`;
  const sections = f.panels.map((p) => {
    const m = s.mechanism.find((x) => x.id === p.id);
    const weekly = m.period === "week";
    const monthOf = (r) => (weekly ? r.period_end.slice(0, 7) : r.period);
    const rows = m.rows;
    const start = m.axis_start, end = d3.max(rows, monthOf);
    const notesOf = (r) => p.row_notes[weekly ? r.period_end : r.period] ?? p.row_notes[monthOf(r)] ?? [];
    const colors = m.kind === "stacked" ? ["blue", ...t.stack] : panelColors(m.series);
    const percent = m.unit === "percent";
    const fmtV = (k, v) => (v == null ? "—" : k.endsWith("_pct") ? `${v.toFixed(1)}%` : fmtInt(v));
    let chart;
    if (m.kind === "stacked") {
      const data = rows.map((r) => ({ m: monthOf(r), parts: r.drawn ? m.series.map((k) => r.values[k]) : null,
        tip: [fmtMonth(monthOf(r)), ...(r.drawn ? m.series.map((k) => `${p.labels[k]}: ${fmtV(k, r.values[k])}`) : notesOf(r))].join("\n") }));
      chart = drawn(h("div", { class: "chart" }), (slot) => slot.replaceChildren(barChart({ title: p.title, start, end, rows: data, colors: colors.map((c) => t[c] ?? c), rules: july, marks: p.marks ?? [] },
        { width: widthOf(slot), band: page.band })));
    } else {
      const spec = { title: p.title, start, end, rules: july, marks: p.marks ?? [], percent,
        lines: m.series.map((k, i) => ({ label: p.labels[k], color: colors[i],
          points: rows.map((r) => ({ m: monthOf(r), date: weekly ? new Date(`${r.period_end}T00:00Z`) : null, when: weekly ? fmtDate(r.period_end) : null,
            v: r.drawn ? r.values[k] : null, z: r.segment })) })).reverse() };
      const yd = percent ? [0, Math.min(100, d3.scaleLinear().domain([0, (d3.max(rows, (r) => d3.max(m.series, (k) => r.values[k])) ?? 100) * 1.06]).nice().domain()[1])] : null;
      chart = drawn(h("div", { class: "chart" }), (slot) => slot.replaceChildren(lineChart(spec, { width: widthOf(slot), height: 280, band: page.band,
        yDomain: yd, yFormat: percent ? (v) => `${v}%` : null })));
    }
    const keys = [...m.series, ...m.table];
    const columns = [
      { label: weekly ? "Week ending" : "Month", cls: "month", csv: (r) => (weekly ? r.period_end : r.period),
        cell: (r) => (weekly ? [fmtDate(r.period_end), notesOf(r).length ? h("span", { class: "sub narrow-only" }, notesOf(r).join(". ")) : null] : monthCell(r.period, notesOf(r))) },
      ...keys.map((k, i) => ({ label: p.labels[k], num: true, cls: i < 3 ? null : "wide-only", cell: (r) => fmtV(k, r.values[k]), csv: (r) => r.values[k] ?? "" })),
      { label: "Notes", cls: "wide-only notes-col", tdCls: "notes", cell: (r) => notesOf(r).join(". "), csv: (r) => notesOf(r).join("; ") },
    ];
    const table = dataTable({ columns, rows: [...rows].reverse(), limit: 24, noun: weekly ? "weeks" : "months", state: {}, label: p.title });
    if (columns.length > 10) table.classList.add("dense");
    return h("section", { class: "sec", id: p.id },
      secHead(h("h2", { class: "chart-title" }, p.title)),
      chart,
      key(m.series.map((k, i) => ({ kind: m.kind === "stacked" ? "block" : "line", color: colors[i], label: p.labels[k] }))),
      h("p", { class: "chart-note" }, p.note, " ", h("a", { href: notesHref(p.note_anchor) }, page.notes_link), "."),
      h("details", { class: "panel-table" }, h("summary", {}, weekly ? "Show the weeks as a table" : "Show the months as a table"),
        p.not_drawn ? h("p", { class: "table-note" }, p.not_drawn) : null,
        h("p", { class: "more" }, downloadLink(table, `snap-${p.id}.csv`)), table));
  });
  put(main, 
    crumbs(["/", "All states"], [`/state/${st}/`, s.name], f.title),
    h("h1", {}, f.title),
    h("p", { class: "words" }, f.intro),
    f.waiver_sentence ? h("p", { class: "words" }, f.waiver_sentence) : null,
    sections,
    h("p", { class: "other-pages" }, h("a", { href: `/state/${st}/` }, s.name), h("a", { href: `/notes/${page.notes_anchor}/` }, page.notes_link)));
  return f.title;
}

// --- a county or office --------------------------------------------------------------------

/** A row the state's file lists; any other id (`/unit/oh/nonexistent/`) is Not found without
 * asking the server for a file it does not have, as an unknown state is. */
async function loadUnit(ctx) {
  await hasPage(ctx.st);
  const s = await load(`states/${ctx.st}.json`);
  if (!s.units.some((x) => x.source_unit_id === `${ctx.st}:${ctx.id}`)) throw new Error(`no row ${ctx.id} in ${ctx.st}`);
  return { s, u: await load(`units/${ctx.st}/${ctx.id}.json`) };
}

// A count or a percent in a sentence, not a year.
const FIGURE = /(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)? percent|\d+(?= (?:people|households|adults|children)\b))/;

/** The opening sentences, their figures in bold except the state's, which are for comparison. */
function answer(text, state) {
  return text.split(/(?<=\.) /).map((sentence, i) => {
    const plain = sentence.startsWith(`Across ${state}`);
    const parts = plain ? [sentence] : sentence.split(FIGURE).map((x, k) => (k % 2 ? h("b", {}, x) : x));
    return [i ? " " : null, parts];
  });
}

function buildUnit(ctx, { s, u }, main) {
  const page = u.page;
  const ui = ctx.ui;
  if (!page.measures.some((m) => m.key === ui.measure)) ui.measure = page.opens_on;
  ui.view ??= "count";
  const bm = page.by_measure[ui.measure];
  if (!bm.index) ui.view = "count";
  const redraw = () => rebuild(ctx, () => buildUnit(ctx, { s, u }, main));
  const unitKey = u.source_unit_id.split(":").slice(1).join(":");
  ctx.report = () => ({ state: s.source_id, unit: unitKey, month: page.by_measure[ui.measure].headline?.month ?? null, measure: ui.measure });

  // A row with no month that has a complete count (Connecticut's Unknown) has no chart, only
  // its sentence and its month table.
  const pts = bm.chart ? (u.paths[ui.measure] ?? []).filter((p) => p.month >= bm.chart.start && p.month <= bm.chart.end) : [];
  const count = bm.chart && { title: bm.chart.title, start: bm.chart.start, end: bm.chart.end, rules: bm.chart.rules, pointLabels: bm.chart.point_labels,
    lines: [{ label: page.title, color: "blue", labeled: true, points: pts.map((p) => ({ m: p.month, v: p.usable ? p.value : null, z: p.segment })) }] };
  // Compared with the state: the data's index holds one series only, the latest, so no line here
  // crosses a break. The chart runs over the index's own months, so a series that began at a
  // break opens on the break's rule, labeled as the count chart labels it. A one-month event
  // is drawn and marked as the count chart marks it: the data's label at the point, its note
  // under the chart, and the event in words on that month's row of the view's table.
  const ix = bm.index;
  const compared = ix && { title: ix.title, start: ix.months[0], end: ix.months[ix.months.length - 1], rules: bm.chart.rules, index: true,
    pointLabels: ix.point_labels, note: ix.note,
    lines: [{ label: page.state, color: "gray", points: ix.months.map((m, i) => ({ m, v: ix.state[i], z: ix.base_month })) },
      { label: page.title, color: "blue", labeled: true, points: ix.months.map((m, i) => ({ m, v: ix.unit[i], z: ix.base_month })) }] };
  const spec = ui.view === "index" ? compared : count && { ...count, note: chartNote(bm.chart, ui) };
  const fmtIndex = (v) => (v == null ? "—" : v.toFixed(1));
  const comparedTable = () => chartTable([
    { label: "Month", cls: "month", cell: (r) => monthCell(r.month, r.notes, []), csv: (r) => r.month },
    { label: page.title, num: true, cell: (r) => fmtIndex(r.unit), csv: (r) => r.unit ?? "" },
    { label: page.state, num: true, cell: (r) => fmtIndex(r.state), csv: (r) => r.state ?? "" },
    { label: "Notes", cls: "wide-only", tdCls: "notes", cell: (r) => r.notes.join(". "), csv: (r) => r.notes.join("; ") },
  ], ix.months.map((m, i) => ({ month: m, unit: ix.unit[i], state: ix.state[i], notes: ix.month_notes[m] ?? [] })).reverse(),
  { label: ix.title, file: `snap-${s.source_id}-${unitKey}-${ui.measure}-compared.csv` });

  // Every month: one row per month, a column per measure, every measure's notes (a note on some
  // measures only names them), the files. The CSV's notes add back what the table's note says once.
  const fetched = new Map(s.page.files.map((f) => [f.path, f]));
  const byMonth = d3.group(u.months, (r) => r.month);
  const months = [...byMonth.keys()].sort().reverse().map((m) => {
    const rs = byMonth.get(m);
    const paths = [...new Set(rs.map((r) => r.archive_path).filter(Boolean))].sort();
    return { month: m, values: Object.fromEntries(rs.map((r) => [r.measure, r.value])), notes: page.month_notes[m] ?? [],
      notesCsv: page.month_notes_csv[m] ?? [],
      files: paths.map((p) => fetched.get(p) ?? { path: p, name: p.split("/").pop() }) };
  });
  const once = page.files_once;
  const columns = [
    { label: "Month", cls: "month", cell: (r) => monthCell(r.month, r.notes, once ? [] : r.files), csv: (r) => r.month },
    ...page.measures.map((m) => ({ label: m.label, num: true, cell: (r) => fmtInt(r.values[m.key]), csv: (r) => r.values[m.key] ?? "" })),
    { label: "Notes", cls: "wide-only", tdCls: "notes", cell: (r) => r.notes.join(". "), csv: (r) => r.notesCsv.join("; ") },
    { label: "Source file", cls: "wide-only", tdCls: "file", csvOnly: Boolean(once), cell: (r) => fileCell(r.files), csv: (r) => r.files.map((f) => f.path).join("; ") },
  ];
  ui.months ??= {};
  // The same table as a state's, under the same name.
  const tb = tableBits("Month by month", page.months_note ?? null);
  const table = dataTable({ columns, rows: months, limit: 24, noun: "months", state: ui.months, labelledBy: tb.labelledBy, describedBy: tb.describedBy });
  // Back to the state on the measure this page shows, where the state has it and opens on another.
  const back = ui.measure !== s.page.opens_on && s.page.measures.some((m) => m.key === ui.measure) ? `?measure=${ui.measure}` : "";

  put(main, 
    crumbs(["/", "All states"], [`/state/${s.source_id}/${back}`, page.state], page.title),
    h("h1", {}, page.title),
    page.label ? h("p", { class: "source-line" }, page.label) : null,
    measureControl(page, ui, redraw),
    h("p", { class: "answer" }, answer(bm.sentence, page.state)),
    // Where the number comes from, in one sentence, and the way to the notes.
    h("p", { class: "words muted" }, page.source_sentence ? [page.source_sentence, " "] : null,
      h("a", { href: `/notes/${page.notes_anchor}/` }, page.notes_link), "."),
    spec ? h("section", { class: "sec", id: "chart" },
      secHead(h("h2", { class: "chart-title" }, spec.title),
        ix ? h("span", { class: "view" }, toggle([["count", "Count"], ["index", `Compared with ${page.state}`]], ui.view, (v) => { ui.view = v; redraw(); }, "View")) : null,
        rangeToggle(bm.chart.since_2023, ui, redraw)),
      drawn(h("div", { class: "chart" }), (slot) => slot.replaceChildren(lineChart(spec, { width: widthOf(slot), band: page.band, range: ui.range }))),
      spec.lines.length > 1 ? key([...spec.lines].reverse().map((l) => ({ color: l.color, label: l.label }))) : null,
      spec.note ? h("p", { class: "chart-note" }, spec.note) : null,
      ui.view === "index" ? comparedTable() : null) : null,
    h("section", { class: "sec", id: "months" }, secHead(tb.heading, downloadLink(table, `snap-${s.source_id}-${unitKey}.csv`)), tb.note,
      filesOnce(once, (p) => fetched.get(p)), months.some((r) => r.files.length) ? archiveLine() : null, table),
    page.facts.length ? h("section", { class: "sec", id: "facts" },
      h("dl", { class: "facts-row" }, page.facts.map((f) => h("div", {}, h("dt", {}, f.label), h("dd", {}, f.text))))) : null);
  // The row's name and its state, as many counties share a name (site/front.py unit_title).
  return `${page.title}, ${page.state}`;
}

// --- notes on the numbers -------------------------------------------------------------------

/** The notes page has two charts for each state: those near the screen are drawn first, the
 * rest one at a time while the browser is idle, so the page answers at once and every chart is
 * there for a reader who prints it or jumps down. */
const pending = [];
const lazy = typeof IntersectionObserver === "function"
  ? new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) drawPending(e.target); }), { rootMargin: "600px 0px" })
  : null;
function drawPending(slot) {
  const i = pending.indexOf(slot);
  if (i < 0) return;
  pending.splice(i, 1);
  lazy?.unobserve(slot);
  if (slot.isConnected) slot.draw();
}
const idle = window.requestIdleCallback ?? ((f) => setTimeout(f, 30));
function drainPending() {
  if (!pending.length) return;
  idle(() => { drawPending(pending[0]); drainPending(); });
}
function later(slot) {
  pending.push(slot);
  lazy?.observe(slot);
  if (pending.length === 1) queueMicrotask(drainPending);
}

/** The months a state's count is more than 2 percent from FNA's, as a table behind a disclosure. */
function outsideTable(cmp, st) {
  const columns = [{ label: "Month", cls: "month", cell: (r) => fmtMonth(r.month), csv: (r) => r.month },
    ...cmp.outside_table.map((c) => ({ label: c.label, num: true, cell: (r) => fmtPct(r.pct[c.key]), csv: (r) => r.pct[c.key] ?? "" }))];
  const t = dataTable({ columns, rows: cmp.outside, limit: 1000, noun: "months", state: {}, label: cmp.outside_caption });
  return h("details", { class: "panel-table outside" }, h("summary", {}, cmp.outside_summary),
    h("p", { class: "more" }, downloadLink(t, `snap-${st}-months-outside-2-percent.csv`)), t);
}

function buildNotes(ctx, { notes }, main) {
  ctx.report = () => ({});
  // The view's own path and anchor, which render reads after this, for the scroll and the focus.
  const view = notesView(ctx, notes);
  const n = view.section;
  ctx.path = view.path;
  ctx.anchor = view.anchor;
  // The known-issues address leads to these notes, and the address bar then gives theirs.
  if (ctx.lenient) {
    history.replaceState(history.state, "", `${view.path}/`);
    lastAddress = address(location).address;
  }
  const entry = (level) => (e) => h("div", { class: "ki-entry", id: e.id }, h(level, {}, e.title), h("p", {}, e.text));
  const ratioChart = (st, m, c) => {
    const table = chartTable([
      { label: "Month", cls: "month", cell: (r) => fmtMonth(r.month), csv: (r) => r.month },
      { label: c.chart.title, num: true, cell: (r) => (r.pct == null ? "—" : `${r.pct.toFixed(1)}%`), csv: (r) => r.pct ?? "" },
    ], [...c.series].reverse(), { label: c.chart.title, file: `snap-${st}-${m}-percent-of-fna.csv`, summary: c.chart.drawn ? null : c.chart.title });
    // Where every month is the same as FNA's or inside the band, the lead says so and no chart
    // is drawn; the months are the table, named by what the chart's title would have said.
    if (!c.chart.drawn) return h("div", { class: "ratio-block" }, table);
    // A month the data marks as not drawn (a one-month event, said in the chart's note) is a gap
    // in the line and sets no axis; the table under the chart keeps it.
    const vals = c.series.filter((p) => p.drawn).map((p) => p.pct);
    const spec = { title: c.chart.title, start: c.chart.start, end: c.chart.end, rules: [], percent: true,
      lines: [{ label: c.chart.title, color: "blue", points: c.series.map((p) => ({ m: p.month, v: p.drawn ? p.pct : null })) }] };
    const yDomain = [Math.min(c.chart.band[0] - 2, Math.floor(d3.min(vals)) - 1), Math.max(c.chart.band[1] + 2, Math.ceil(d3.max(vals)) + 1)];
    const slot = h("div", { class: "chart ratio" });
    slot.draw = () => slot.replaceChildren(lineChart(spec, { width: widthOf(slot), height: 200, yDomain, shade: c.chart.band, yFormat: (v) => `${v}%` }));
    later(slot);
    redraws.add(() => { if (slot.firstChild) slot.draw(); });
    return h("div", { class: "ratio-block" },
      h("p", { class: "chart-title" }, c.chart.title), slot,
      c.chart.note ? h("p", { class: "chart-note" }, c.chart.note) : null, table);
  };
  // The parts of a state's notes, in the order and under the headings the data gives.
  const parts = (n) => {
    const cmp = n.comparison;
    const body = {
      // The hand-written note opens the comparison where the data says it is about the counts.
      comparison: () => {
        const why = n.why ? h("p", { id: n.why.id }, n.why.text) : null;
        return [n.why?.first ? why : null,
          cmp ? cmp.leads.map((t) => h("p", {}, t)) : null,
          cmp?.outside_lead ? h("p", {}, cmp.outside_lead) : null,
          cmp?.outside.length && !cmp.outside_table ? h("ul", {}, cmp.outside.map((o) => h("li", {}, o.text))) : null,
          cmp?.outside_table ? outsideTable(cmp, n.source_id) : null,
          n.why && !n.why.first ? why : null];
      },
      counted: () => h("p", {}, n.counted),
      standing: () => n.standing.map(entry("h3")),
      events: () => n.events.map(entry("h3")),
      flows: () => n.flows.map((fl) => [h("h3", {}, fl.title), fl.paragraphs.map((p) => h("p", { id: p.id }, p.text))]),
      latest: () => h("p", {}, n.latest),
      fetched: () => h("p", {}, n.fetched, n.fetched ? " " : null, n.checked),
      months: () => cmp.measures.map((m) => ratioChart(n.source_id, m, cmp.by_measure[m])),
    };
    return n.parts.map((p) => h("section", { class: "notes-part", id: `${n.anchor}-part-${p.key}` }, h("h2", {}, p.heading), body[p.key]()));
  };
  const toPage = (bits) => bits.map((b) => (b.anchor == null ? b.text : h("a", { href: b.anchor ? `/notes/?chart=${b.anchor}` : "/notes/" }, b.text)));

  if (n) {
    // One state's notes at its own address: the answer to the link that led here comes first.
    put(main, h("div", { class: "notes-page notes-one", id: n.anchor },
      crumbs(["/", "All states"], ["/notes/", notes.title], n.name),
      h("h1", {}, n.title),
      h("p", { class: "other-pages" }, h("a", { href: `/state/${n.source_id}/` }, n.links.state),
        n.links.flows ? h("a", { href: `/state/${n.source_id}/flows/` }, n.links.flows) : null),
      parts(n),
      h("p", { class: "elsewhere" }, toPage(notes.elsewhere))));
    return n.title;
  }

  // The page of every state: the opening, the notes for every state, the index of the states'
  // notes and the glossary.
  const ix = notes.index;
  // A sentence about a count other than the one the table's note names says which.
  const shortCell = (r) => (r.short_measure ? [h("span", { class: "muted" }, `${cap(r.short_measure)}: `), r.short] : r.short);
  const columns = [
    { label: "State", cls: "name", sort: (r) => r.name, csv: (r) => r.name,
      cell: (r) => [h("a", { href: `/notes/${r.anchor}/` }, r.name),
        // A phone has no column for the sentence or the difference, so they ride under the name.
        r.short ? h("span", { class: "sub narrow-only" }, shortCell(r)) : null,
        r.difference.phrase ? h("span", { class: "sub narrow-only" }, shortMonths(r.difference.phrase, r.difference.month)) : null] },
    { label: ix.difference_heading, num: true, cls: "wide-only", tdCls: "nowrap", sort: (r) => r.difference.pct,
      csvLabel: "Difference from FNA (percent)", csv: (r) => r.difference.pct ?? "",
      cell: (r) => [r.difference.text, r.difference.month_label ? h("span", { class: "sub" }, shortMonths(r.difference.month_label, r.difference.month)) : null] },
    { label: "Difference from FNA, month", csvOnly: true, csv: (r) => r.difference.month ?? "" },
    { label: ix.short_heading, cls: "wide-only", tdCls: "short", cell: shortCell, csv: (r) => (r.short_measure ? `${cap(r.short_measure)}: ${r.short}` : r.short ?? "") },
  ];
  ctx.ui.index ??= {};
  // The table is named by its heading and described by the note under it, which says what the difference is.
  const tb = tableBits(ix.heading, null);
  const noteId = nextId("n");
  const table = dataTable({ columns, rows: ix.rows, noun: "states", state: ctx.ui.index, labelledBy: tb.labelledBy, describedBy: noteId });
  table.classList.add("notes-index");
  put(main, h("div", { class: "notes-page" },
    crumbs(["/", "All states"], notes.title),
    h("h1", {}, notes.title),
    h("p", { class: "opening" }, notes.intro),
    h("nav", { class: "other-pages", "aria-label": "On this page" },
      h("a", { href: "/notes/?chart=every-state" }, "Every state"), h("a", { href: "/notes/?chart=notes-index" }, ix.heading),
      h("a", { href: "/notes/?chart=terms" }, "Terms used in the month tables")),
    h("section", { id: "every-state" }, h("h2", {}, "Every state"), notes.general.map(entry("h3"))),
    h("section", { id: "notes-index" }, secHead(tb.heading, downloadLink(table, "snap-notes-by-state.csv")), table,
      h("p", { class: "table-note under", id: noteId }, ix.difference_note)),
    h("section", { id: "terms" },
      h("h2", {}, "Terms used in the month tables"),
      h("p", { class: "muted" }, notes.glossary_intro),
      // Each term is the phrase a month table prints, and its other wordings are terms beside it.
      h("dl", { class: "glossary" }, notes.glossary.flatMap((g) => [
        h("dt", {}, g.term, g.codes.length ? h("code", {}, `(${g.codes.join(", ")})`) : null),
        (g.also ?? []).map((t) => h("dt", {}, t)), h("dd", {}, g.text)])))));
  return notes.title;
}

// --- the report form ------------------------------------------------------------------------
// `/report/`: a reader names a number that looks wrong and their own mail app sends it, since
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
  // The page redraws on a theme change or a turned phone, so the reader's choices and words
  // are kept for the form's address and put back.
  const draft = ctx.ui;
  const startFips = draft.fips ?? startJur?.state_fips ?? "";
  const wantMeasure = draft.measure ?? pre.measure;

  const stateSel = h("select", { id: "report-state" },
    option("", "Choose a state", !startFips), js.map((j) => option(j.state_fips, j.name, j.state_fips === startFips)));
  const unitSel = h("select", { id: "report-unit" });
  const unitHint = h("p", { class: "hint muted" });
  const monthSel = h("select", { id: "report-month" });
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

  // The county field and months for the chosen state (report.js `reportChoices`): a state with
  // no page whose counties are in the download (Georgia) has its list on the home table's row.
  let s = first?.state_fips === startFips ? first : null;
  const listed = new Map(nat.home.states.filter((r) => r.report).map((r) => [r.state_fips, r.report]));
  const fill = (wantUnit, wantMonth) => {
    const j = byFips.get(stateSel.value);
    const { units, hint, months: held } = j ? reportChoices(s, { ...j, report: listed.get(j.state_fips) })
      : { units: [], hint: "", months: nat.path.map((p) => p.month) };
    unitSel.replaceChildren(
      option("", j ? "The state as a whole" : "Choose a state first", !wantUnit),
      ...units.map((x) => option(x.source_unit_id, x.name ?? x.source_unit_id, x.source_unit_id === wantUnit)));
    unitSel.disabled = !units.length;
    unitHint.textContent = hint;
    const months = [...new Set(held)].sort().reverse();
    monthSel.replaceChildren(option("", "Not one month, or not sure", !months.includes(wantMonth)),
      ...months.map((m) => option(m, fmtMonth(m), m === wantMonth)));
  };
  const save = () => Object.assign(draft, { fips: stateSel.value, unit: unitSel.value, month: monthSel.value, measure: measureSel.value, text: text.value });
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
    // A county of a state with no page has no page of its own to name: the view is the home table's row.
    const x = s?.units.find((v) => v.source_unit_id === unitSel.value) ?? listed.get(j?.state_fips)?.units.find((v) => v.source_unit_id === unitSel.value);
    const st = j?.panel_source_id;
    const view = x && s ? unitHash(x.source_unit_id) : st ? `/state/${st}/` : "/";
    return {
      state: j ? { label: j.name, id: st } : null,
      unit: x ? { label: x.name ?? x.source_unit_id, id: x.source_unit_id } : null,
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

  put(main, crumbs(["/", "All states"], "Report a number"),
    h("h1", {}, "Report a number that looks wrong"),
    h("p", { class: "words" }, "Tell us which number and what looks wrong with it. The button opens your email app with a message to ",
      CONTACT, ", filled in from this form, with the address of the page the number is on and the build the page came from. Nothing is sent until you send it from there."),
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
  return "Report a number that looks wrong";
}

// --- search ----------------------------------------------------------------------------------
// search.json, a build output of `site data`, lists every state, county and office with the
// names a reader might type; this filters it as they type, in the header and on the home page.

const fold = (s) => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const words = (s) => fold(s).split(/[^a-z0-9]+/).filter(Boolean);

/** Entries whose words start with every typed word, best first: the name beginning with what
 * was typed, then every typed word in the name, then a match through a county or the state's
 * name; states before counties and offices, then by name. */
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
  if (e.kind === "state") return e.source_id ? `/state/${e.source_id}/` : null;
  return unitHash(e.source_unit_id);
}

function initSearch(input, list) {
  if (!input || input.dataset.ready) return;
  input.dataset.ready = "1";
  const prefix = list.id;
  let entries = null, options = [], at = -1;
  // A state with no page is described in the home table's words for it ("state total only", or
  // Georgia's "159 counties' households in the download; no page yet").
  let coverage = new Map();
  const ensure = () => {
    if (entries) return;
    Promise.all([load("search.json"), load("national.json").catch(() => null)]).then(([d, nat]) => {
      coverage = new Map((nat?.home?.states ?? []).map((r) => [r.name, r.county_data]));
      entries = d.entries;
      if (input.value) draw();
    }).catch(() => { entries = []; });
  };
  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); at = -1; };
  const go = (o) => {
    const href = searchHref(o.e);
    if (!href) return;
    input.value = "";
    close();
    input.blur();
    navigate(href);
  };
  const mark = (i) => {
    at = i;
    [...list.children].forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
    if (i >= 0) {
      input.setAttribute("aria-activedescendant", `${prefix}-opt-${i}`);
      list.children[i].scrollIntoView({ block: "nearest" });
    } else input.removeAttribute("aria-activedescendant");
  };
  const draw = () => {
    if (!entries) return;
    const { shown, more } = searchMatches(entries, input.value);
    options = shown;
    const detail = ({ e, viaCounty }) => {
      if (e.kind === "state") return e.source_id ? "State page" : cap(coverage.get(e.name) ?? "state total only");
      const hit = viaCounty && e.counties.find((c) => words(input.value).every((t) => words(c).some((w) => w.startsWith(t))));
      // A row that is one county is that county; one of several serves them.
      return hit ? `${e.state}; ${e.counties.length > 1 ? "serves " : ""}${hit}` : e.state;
    };
    list.replaceChildren(...shown.map((o, i) => h("li", {
      id: `${prefix}-opt-${i}`, role: "option", "aria-selected": "false", "aria-disabled": searchHref(o.e) ? null : "true",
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

// --- footer, router, theme -------------------------------------------------------------------

const THEME_KEY = "snap-panel-theme";
function applyTheme(choice) {
  if (choice === "light" || choice === "dark") document.documentElement.dataset.theme = choice;
  else delete document.documentElement.dataset.theme;
}

function themeControl() {
  let stored = "system";
  try { stored = localStorage.getItem(THEME_KEY) ?? "system"; } catch { /* private mode */ }
  const select = h("select", { id: "theme", onchange: (e) => {
    try { localStorage.setItem(THEME_KEY, e.target.value); } catch { /* private mode */ }
    applyTheme(e.target.value);
    render({ keepScroll: true });
  } }, ["system", "light", "dark"].map((v) => h("option", { value: v, selected: v === stored }, cap(v))));
  return h("label", { class: "theme" }, "Theme ", select);
}

/** The footer, once per page: the cite line, the license, the report link filled from the
 * view as it stands when followed, the build, and the theme. */
function footer(ctx, manifest) {
  const built = manifest?.built_from;
  const report = h("a", { href: reportHash(ctx.report?.() ?? {}) }, "Report a number that looks wrong");
  report.addEventListener("click", () => { report.href = reportHash(ctx.report?.() ?? {}); });
  return [
    manifest?.citation ? h("p", { class: "cite" }, "Cite as: ", manifest.citation.text.slice(0, -manifest.citation.url.length),
      h("a", { href: manifest.citation.url }, manifest.citation.url)) : null,
    h("p", {}, licenseSentence(manifest?.license), ctx.view === "report" ? null : [report, ". "], "Questions: ", h("a", { href: `mailto:${CONTACT}` }, CONTACT), "."),
    built ? h("p", {}, "Built from ", h("a", { href: `${DATA}panel.parquet`, title: built.panel_sha256 }, `panel.parquet ${built.panel_sha256.slice(0, 12)}`),
      `; FNA's counts as of ${fmtDate(built.fns_data_as_of)}.`) : null,
    themeControl(),
  ];
}

const VIEWS = {
  home: [async () => {
    const [nat, manifest] = await Promise.all([load("national.json"), load("manifest.json").catch(() => null)]);
    return { nat, manifest };
  }, buildHome],
  state: [loadState, buildState],
  flows: [async (ctx) => { await hasPage(ctx.st); return { s: await load(`states/${ctx.st}.json`) }; }, buildFlows],
  unit: [loadUnit, buildUnit],
  notes: [async () => ({ notes: await load("notes.json") }), buildNotes],
  report: [loadReport, buildReport],
};

// Each view's choices (measure, months shown, sorts, filters, a report's draft), kept for its
// address while the page is open, so a redraw puts them back.
const UI = new Map();
function uiFor(ctx) {
  const id = ctx.view === "report" ? reportHash(ctx.prefill) : ctx.path;
  if (!UI.has(id)) UI.set(id, { range: "since2023" });
  const ui = UI.get(id);
  ui.ctx = ctx;
  // The address names the measure; without one the page opens on its first.
  if (ctx.view === "state" || ctx.view === "unit") ui.measure = ctx.measure;
  return ui;
}

let current = null;

/** Draw the view again in place, keeping the scroll and the focus on the control just used. */
function rebuild(ctx, build) {
  const main = document.getElementById("main");
  const y = window.scrollY;
  const was = document.activeElement?.closest?.(".toggle");
  const focusKey = was ? [was.getAttribute("aria-label"), document.activeElement.textContent] : null;
  redraws.clear();
  hideTip();
  main.replaceChildren();
  build();
  document.getElementById("footer").replaceChildren(...footer(ctx, current?.manifest).filter(Boolean));
  window.scrollTo(0, y);
  if (focusKey) {
    const group = [...main.querySelectorAll(".toggle")].find((g) => g.getAttribute("aria-label") === focusKey[0]);
    [...(group?.querySelectorAll("button") ?? [])].find((b) => b.textContent === focusKey[1])?.focus({ preventScroll: true });
  }
}

// Where the reader was in each entry of the tab's history (design.md, *The pages*): render keeps
// the scroll position and the focused link of the view it leaves, under a key it puts in that
// entry's state, so going back or forward to the entry returns there. An entry with no key is a
// new address, which opens at its top (or its anchor) with the keyboard at its heading.
const SPOTS = new Map();
let entryKey = null;
const entryKeyOf = () => history.state?.view ?? null;

/** Leave the view: remember where the reader is in it, before anything is redrawn. */
function keepSpot() {
  if (entryKey) SPOTS.set(entryKey, { y: window.scrollY, href: document.activeElement?.closest?.("#main a")?.getAttribute("href") ?? null });
}

/** The entry being shown: its kept spot where it has one, and a key for it where it has none. */
function enterEntry() {
  let key = entryKeyOf();
  const spot = key ? SPOTS.get(key) ?? null : null;
  if (!key) {
    key = `v${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
    history.replaceState({ ...(history.state ?? {}), view: key }, "");
  }
  entryKey = key;
  return spot;
}

let renderSeq = 0;
let lastPath = null;
let lastAddress = null;
async function render({ keepScroll = false } = {}) {
  const seq = ++renderSeq;
  // An address from before 2026-12-18 (#/state/oh) moves to its path, in the same history entry.
  const { address: shown, moved } = address(location);
  if (moved) history.replaceState(history.state, "", moved);
  lastAddress = shown;
  const main = document.getElementById("main");
  const foot = document.getElementById("footer");
  const y = window.scrollY;
  // A redraw in place keeps everything; a move to another entry keeps where the reader was in
  // the one it leaves, and finds where they were in the one it enters, if they have been there.
  let spot = null;
  if (!keepScroll) {
    keepSpot();
    spot = enterEntry();
  }
  hideTip();
  let ctx = { view: "home", path: "/" };
  let title = null;
  try {
    // A malformed escape in the address (/state/%E0/) throws in parse; render draws Not found for it.
    ctx = parse(shown);
    // The header's search box is left off the home page, which has its own (style.css).
    document.documentElement.dataset.view = ctx.view;
    ctx.ui = uiFor(ctx);
    const [loadFn, build] = VIEWS[ctx.view];
    const [data, manifest] = await Promise.all([loadFn(ctx), load("manifest.json").catch(() => null)]);
    const plan = await linkPlan(manifest?.links ?? null, probe);
    if (seq !== renderSeq) return;
    current = { ctx, manifest };
    linking = plan;
    redraws.clear();
    pending.forEach((slot) => lazy?.unobserve(slot));
    pending.length = 0;
    main.replaceChildren();
    title = build(ctx, data, main);
    foot.replaceChildren(...footer(ctx, manifest).filter(Boolean));
  } catch (e) {
    if (seq !== renderSeq) return;
    redraws.clear();
    document.documentElement.dataset.view = "missing";
    console.warn(e);
    main.replaceChildren(h("h1", {}, "Not found"), h("p", {}, "There is no page at this address, or its data could not be loaded. ",
      h("a", { href: "/" }, "Back to all states"), "."));
    // The footer keeps its citation and license where the manifest loads.
    const manifest = await load("manifest.json").catch(() => null);
    if (seq !== renderSeq) return;
    foot.replaceChildren(...footer(ctx, manifest).filter(Boolean));
    title = "Not found";
  }
  document.title = `${title ?? "SNAP"} · SNAP County Panel`;
  const target = ctx.anchor && document.getElementById(ctx.anchor);
  if (keepScroll) window.scrollTo(0, y);
  else if (spot) {
    // Back or forward to a view the reader has been in: where they were, once the charts above
    // it have drawn, and the keyboard on the link they followed from it, or else its heading.
    requestAnimationFrame(() => window.scrollTo(0, spot.y));
    const link = spot.href && [...main.querySelectorAll("a")].find((a) => a.getAttribute("href") === spot.href);
    const to = link || main.querySelector("h1");
    if (to) {
      if (!link) to.setAttribute("tabindex", "-1");
      to.focus({ preventScroll: true });
    }
    lastPath = ctx.path;
    return;
  } else if (target) {
    // A chart above the target draws after this, so the scroll waits for the layout to settle.
    requestAnimationFrame(() => target.scrollIntoView());
  } else if (lastPath !== ctx.path) window.scrollTo(0, 0);
  if (!keepScroll && lastPath !== null && lastPath !== ctx.path) {
    // A new view: move focus to its heading, so a screen reader starts there.
    const h1 = main.querySelector("h1");
    if (h1) { h1.setAttribute("tabindex", "-1"); h1.focus({ preventScroll: true }); }
  }
  lastPath = ctx.path;
}

function init() {
  // The page puts each view back where the reader left it on going back or forward (render), so
  // the browser's own restoring, made for whole documents, does not move it first.
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  try { applyTheme(localStorage.getItem(THEME_KEY) ?? "system"); } catch { /* private mode */ }
  initSearch(document.getElementById("search"), document.getElementById("search-results"));
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => render({ keepScroll: true }));
  // A link to another view of the page moves to its address without loading the document again;
  // a download, a file of the checkout, another site, a new tab and a fragment (#main) do not.
  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest?.("a[href]");
    if (!a || a.target || a.hasAttribute("download")) return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin || /^\/(data|docs)\//.test(url.pathname) || /\.[A-Za-z0-9]+$/.test(url.pathname)) return;
    if (url.pathname === location.pathname && url.search === location.search && url.hash && !url.hash.startsWith("#/")) return;
    e.preventDefault();
    navigate(url.pathname + url.search + url.hash);
  });
  // Back and forward; a fragment of the same view (#main) is the browser's to scroll to.
  window.addEventListener("popstate", () => {
    const { address: a, moved } = address(location);
    if (!moved && a === lastAddress) return;
    render();
  });
  // An address from before 2026-12-18 typed or followed on a page already open.
  window.addEventListener("hashchange", () => { if (location.hash.startsWith("#/")) render(); });
  let last = window.innerWidth, timer;
  window.addEventListener("resize", () => {
    if (window.innerWidth === last) return;
    last = window.innerWidth;
    clearTimeout(timer);
    timer = setTimeout(() => redraws.forEach((f) => f()), 150);
  });
  render();
}

init();
