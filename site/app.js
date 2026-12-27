// The page: a router over each page's path (since 2026-12-18) and one builder per view (docs/site/design.md, *The pages*).
// Every number and sentence printed is a field of a file under data/site/; this module
// chooses which, formats it and lays it out, and computes nothing a reader could quote.
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { feature } from "https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/+esm";
import { barChart, hideTip, key, lineChart, placeMap, stateMap, tokens } from "./charts.js";
import { dataTable, downloadLink } from "./table.js";
import { entryOf, mapChoice, matches, pageOf, partsOf, prepare } from "./finder.js";
import { coverRuns } from "./place.js";
import { usMap } from "./usmap.js";
import { fmtBytes, fmtDate, fmtInt, fmtMonth, fmtMonthShort, fmtPct, fmtShare, monthIndex } from "./format.js";
import { CONTACT, mailtoURL, reportChoices, reportHash, reportMessage } from "./report.js";
import { address, copyAnswers, notesView, parse } from "./route.js";
import { METHODS, linkPlan, localCopies, once } from "./links.js";

const DATA = "/data/site/";
// The report form's labels for the page's measures, as the measure control names them.
const MEASURE_LABEL = { persons: "People", households: "Households", persons_adults: "Adults", persons_children: "Children" };
// The code's repository, for a build whose manifest names no commit of it (CITATION.cff repository-code).
const REPOSITORY = "https://github.com/nathancrtr/snap-county-panel";
const FIRST_RELEASE = ["fns_preliminary", "fns_initial"];

// --- data ---------------------------------------------------------------------------

const cache = new Map();
/** Move to another view's address, as following a link to it does. `lead` is what the page says
 * first to a reader who searched for something other than its place ("Detroit is in Wayne County"),
 * kept in the history entry, so it is there on a reload and on going back, and nowhere else. */
function navigate(href, lead = null) {
  const url = new URL(href, location.href);
  if (url.pathname + url.search + url.hash === location.pathname + location.search + location.hash) {
    if (lead === (history.state?.lead ?? null)) return;
    history.replaceState({ ...(history.state ?? {}), lead }, "");
    render({ keepScroll: true }).then(() => { window.scrollTo(0, 0); focusHeading(document.getElementById("main")); });
    return;
  }
  history.pushState(lead ? { lead } : null, "", url.pathname + url.search + url.hash);
  render();
}

function load(path) {
  if (!cache.has(path)) {
    // A request that failed is not kept, so what asks for the file again can have it.
    cache.set(path, fetch(DATA + path).then((r) => {
      if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
      return r.json();
    }).catch((e) => { cache.delete(path); throw e; }));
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

/** A home table's bar: the months a state has counts for, against the years in the heading. A
 * lighter stretch is months some of its counties have one for. */
function coverageBar(r, axis) {
  const said = [r.held, r.held_count].filter(Boolean).join(", ");
  return h("div", { class: `cover${r.source_id ? "" : " download"}`, role: "img", "aria-label": said, title: said },
    coverRuns(r.coverage, axis).map((run) => h("i", { class: run.whole ? null : "some", style: `left:${run.left.toFixed(2)}%;width:${run.width.toFixed(2)}%` })),
    r.from_before ? h("em", {}, `◂ ${r.from_before}`) : null);
}

/** The years a home table's bars are drawn against. */
function coverageYears(axis) {
  const start = monthIndex(axis.start), span = monthIndex(axis.end) + 1 - start;
  return h("span", { class: "cover-years", "aria-hidden": "true" },
    axis.years.map((y) => h("span", { style: `left:${(100 * (monthIndex(`${y}-01`) - start) / span).toFixed(2)}%` }, String(y))));
}

/** A box that names places as they are typed: the home page's finder and the header's search, over
 * one index (finder/index.json, matched by finder.js). `index()` gives it, or null while it loads;
 * `onPick(entry)` is what choosing a name does. Returns `close` and `draw`. */
function placeBox(input, list, { index, onPick }) {
  let names = null, options = [], at = -1;
  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); at = -1; };
  const pick = (e) => { close(); onPick(e); };
  const point = (i) => {
    at = i;
    [...list.children].forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
    input.setAttribute("aria-activedescendant", `${list.id}-${i}`);
    list.children[i].scrollIntoView({ block: "nearest" });
  };
  const draw = () => {
    const ix = index();
    if (!ix || !input.value.trim()) { close(); return; }
    names ??= prepare(ix);
    options = matches(names, input.value);
    list.replaceChildren(...options.map((e, i) => h("li", { id: `${list.id}-${i}`, role: "option", "aria-selected": "false",
      onmousedown: (ev) => { ev.preventDefault(); pick(e); } }, h("span", { class: "opt-name" }, e[0]),
    e[2][0] === "state" ? null : h("span", { class: "opt-detail" }, ix.states[e[1]]))));
    list.hidden = false;
    input.setAttribute("aria-expanded", String(options.length > 0));
    if (options.length) point(0);
    else { list.append(h("li", { class: "none", role: "presentation" }, ix.none)); input.removeAttribute("aria-activedescendant"); at = -1; }
  };
  input.addEventListener("input", draw);
  input.addEventListener("blur", close);
  input.addEventListener("keydown", (e) => {
    const n = options.length;
    if (e.key === "ArrowDown" && list.hidden) draw();
    else if (e.key === "ArrowDown" && n) point((at + 1) % n);
    else if (e.key === "ArrowUp" && !list.hidden && n) point((at - 1 + n) % n);
    else if (e.key === "Enter" && at >= 0) pick(options[at]);
    else if (e.key === "Escape") { if (list.hidden) input.value = ""; else close(); }
    else return;
    e.preventDefault();
  });
  return { close, draw };
}

/** The home page's finder and map. A name typed prints its answer (finder/<state>.json) under the
 * box and marks it on the map. A state chosen on the map opens its page, and one with no page
 * answers in place, as a name does. The answer is kept in
 * `ui.picked`, so coming back to the page finds it. */
function placeFinder(ui, { home, index, example }) {
  const input = h("input", { id: "find", type: "text", autocomplete: "off", spellcheck: "false", role: "combobox",
    "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": "find-results" });
  const list = h("ul", { id: "find-results", role: "listbox", "aria-label": "Matches", hidden: true });
  const answer = h("div", { class: "place-answer", "aria-live": "polite" });
  const tries = h("p", { class: "tries" }, "Try ", index.tries.map(([name, fips], i) => [
    i ? (i === index.tries.length - 1 ? ", or " : ", ") : null,
    h("button", { type: "button", class: "linklike", onclick: () => choose(entryOf(index, name, fips)) }, name)]),
    h("span", { class: "tries-map" }, ", or choose a state on the map"), ".");
  let map = null, marked = null, seq = 0;

  const mark = (places, isExample) => { marked = [places, isExample]; map?.mark(...marked); };
  // How each part of an answer is set; which parts there are, and in what order, is finder.js's.
  const PARTS = {
    lead: (x) => h("p", { class: "place-lead" }, x.text),
    name: (x) => h("h2", {}, x.text),
    text: (x) => h("p", { class: "place-text" }, boldFigures(x.text, x.strong ?? []), x.note ? ` ${x.note}` : null),
    source: (x) => h("p", { class: "place-source" }, x.source, x.archived
      ? [" ", x.path ? h("a", { href: archived(x.path) }, x.archived.replace(/\.$/, "")) : x.archived, x.path ? "." : null] : null),
    more: (x) => h("p", { class: "place-more" }, h("a", { class: "button", href: x.href }, x.text)),
  };
  const show = (file, [, fips, ids, lead], isExample) => {
    answer.classList.toggle("example", isExample);
    answer.replaceChildren(...partsOf(file, ids, lead, isExample).map((x) => PARTS[x.part](x)));
    // A tribe's caseload has an answer and no outline.
    mark(ids.filter((id) => id === "state" || file.answers[id].outline).map((id) => (id === "state" ? { fips } : { outline: file.answers[id].outline })), isExample);
  };
  /** Print an entry's answer; a later choice made while its file loads wins. `again` prints the one
   * the reader had, as on a redraw or a return to the page, and leaves the page where it is. */
  const choose = async (entry, again = false) => {
    if (!entry) return;
    const mine = ++seq;
    input.value = entry[0];
    close();
    let file;
    try { file = await load(`finder/${entry[1]}.json`); } catch {
      if (mine === seq) { answer.classList.remove("example"); answer.replaceChildren(h("p", { class: "place-text" }, "The answer could not be loaded. Try again.")); mark([], false); }
      return;
    }
    if (mine !== seq) return;
    ui.picked = entry;
    tries.hidden = true;
    show(file, entry, false);
    // On a phone the map is under the answer, which may have opened above the screen.
    if (!again && answer.getBoundingClientRect().top < 0) answer.scrollIntoView({ block: "start" });
  };

  const { close } = placeBox(input, list, { index: () => index, onPick: (e) => choose(e) });
  input.addEventListener("focus", () => input.select());

  if (ui.picked) choose(ui.picked, true);
  else if (example) show(example, [null, index.example.state, [index.example.id], null], true);

  const room = h("div", { class: "map-room" });
  const kinds = new Map(home.table.rows.map((r) => [r.state_fips, r.source_id ? "counts" : "download"]));
  load("geo/us.json").then((geo) => {
    map = usMap({ geo, label: home.map.label, kindOf: (f) => kinds.get(f) ?? "none", nameOf: (f) => index.states[f],
      tipOf: (f) => index.map[f].text,
      onPick: (f) => { const { href, entry } = mapChoice(index, f); if (href) navigate(href); else choose(entry); } });
    room.replaceChildren(map);
    if (marked) map.mark(...marked);
  }).catch((e) => { console.warn(e); room.closest("figure")?.remove(); tries.querySelector(".tries-map").remove(); });
  return {
    box: h("div", { class: "find", role: "search" }, h("label", { for: "find" }, "Find a county, city, or state"), input, list),
    tries, answer,
    figure: h("figure", { class: "us", id: "map" }, room, h("p", { class: "map-hint" }, home.map.hint),
      h("figcaption", { class: "keyline" }, home.map.key.map((k) => h("span", {}, h("i", { class: `swatch ${k.kind}` }), k.text)))),
  };
}

function buildHome(ctx, { nat, manifest, index, example }, main) {
  const home = nat.home;
  const ui = ctx.ui;
  const fnaFiles = home.fna_files ?? [];
  ctx.report = () => ({ month: home.national.month, measure: home.national.measure });

  // The first view: what this is, the finder and the map. The heading and the opening are the
  // maintainer's to edit, in src/snap_panel/site/pages.py, build_home.
  const f = index ? placeFinder(ui, { home, index, example }) : null;
  const first = h("div", { class: "first" },
    h("div", { class: "first-text" }, h("h1", {}, home.heading), h("p", { class: "opening" }, home.opening), f?.box, f?.tries, f?.answer),
    f?.figure);

  // What each state's counts cover.
  const t = home.table;
  const columns = [
    { label: t.columns.state, cls: "name", sort: (r) => r.name, csv: (r) => r.name,
      cell: (r) => [r.source_id ? h("a", { href: `/state/${r.source_id}/` }, r.name) : r.name,
        h("span", { class: "sub mid-only" }, r.county_data),
        h("span", { class: "sub narrow-only" }, [shortMonths(r.held, r.coverage[0].from, r.coverage.at(-1).to), r.held_count].filter(Boolean).join(", "))] },
    { label: t.columns.places, cls: "full-only", sort: (r) => r.county_data, cell: (r) => r.county_data },
    { label: t.columns.value, num: true, sort: (r) => r.value, csvLabel: "Latest count", csv: (r) => r.value,
      cell: (r) => [fmtInt(r.value), r.noun === "people" ? null : h("span", { class: "sub" }, r.noun),
        h("span", { class: "sub narrow-only" }, shortMonths(r.month_label, r.month))] },
    { label: "Count of", csvOnly: true, csv: (r) => r.noun },
    { label: t.columns.month, cls: "wide-only", tdCls: "nowrap", sort: (r) => r.month, cell: (r) => fmtMonth(r.month), csv: (r) => r.month },
    { label: t.columns.change, num: true, cls: "wide-only", sort: (r) => r.change_july_pct, cell: (r) => fmtPct(r.change_july_pct),
      csvLabel: "Change since July 2025 (percent)", csv: (r) => r.change_july_pct ?? "" },
    { label: t.columns.coverage, cls: "wide-only cover-col", sort: (r) => r.coverage[0].from, under: () => coverageYears(t.axis),
      cell: (r) => coverageBar(r, t.axis), csv: (r) => [r.held, r.held_count].filter(Boolean).join(", ") },
  ];
  ui.states ??= {};
  const tb = tableBits(t.title, null);
  const lead = h("p", { class: "lede", id: nextId("n") }, boldFigures(home.national.text, home.national.strong));
  // A phone opens on the first few: the finder is the way to a place there.
  const table = dataTable({ columns, rows: t.rows, limit: window.innerWidth > 700 ? null : 6, noun: "states", state: ui.states, labelledBy: tb.labelledBy, describedBy: lead.id });
  table.classList.add("states-table");
  const states = h("section", { class: "sec", id: "states" },
    secHead(tb.heading, downloadLink(table, "snap-states.csv")), lead, table,
    h("p", { class: "table-note under" }, h("span", { class: "wide-only" }, t.note, " "), t.compares),
    home.rest ? h("div", { class: "rest" }, h("h3", {}, home.rest.title), h("p", { class: "lede" }, home.rest.text),
      h("ul", {}, home.rest.rows.map((r) => h("li", {}, h("span", {}, r.name), h("span", {}, r.text))))) : null,
    home.fna_source ? h("p", { class: "table-note under" }, namingFiles(home.fna_source, fnaFiles)) : null,
    fnaFiles.length ? archiveLine() : null);

  // Where the numbers come from: one report's own page, its figures marked.
  const ex = home.source_example;
  const source = ex ? h("section", { class: "sec", id: "source" }, h("h2", {}, ex.title),
    h("div", { class: "source-row" },
      h("figure", {},
        h("div", { class: "sheet" }, h("img", { src: ex.image.src, alt: ex.image.alt, width: ex.image.width, height: ex.image.height, loading: "lazy" }),
          ex.image.marks.map((m) => h("i", { class: m.kind, style: `left:${m.left}%;top:${m.top}%;width:${m.width}%;height:${m.height}%` }))),
        h("figcaption", {}, ex.caption, " ", h("a", { href: archived(ex.path) }, ex.link), ".")),
      h("ol", { class: "steps" }, ex.steps.map((x) => h("li", {}, h("h3", {}, x.head),
        h("p", {}, x.text, x.link ? [" ", h("a", { href: x.link.href }, x.link.text), ` ${x.link.rest}`] : null)))))) : null;

  // Getting the data, and how to cite it; the license is the footer's.
  const dl = manifest?.downloads ?? {};
  const repo = (url) => url?.split("/blob/")[0] ?? null;
  const to = { methods: linking.href(METHODS), code: repo(manifest?.links?.code) ?? REPOSITORY, archive: repo(manifest?.links?.archive) };
  const cite = manifest?.citation;
  const data = h("section", { class: "sec", id: "data" }, h("h2", {}, home.data.title),
    h("dl", { class: "get" }, home.data.items.map((x) => [
      h("dt", {}, x.links.map((l, i) => [i ? " and " : null,
        h("a", { href: l.to in to ? to[l.to] : DATA + l.to, download: l.to in dl ? "" : null }, l.text), l.to in dl ? `, ${fmtBytes(dl[l.to].bytes)}` : null])),
      h("dd", {}, x.text)]),
    cite ? [h("dt", {}, "Cite it"), h("dd", {}, cite.text.slice(0, -cite.url.length), h("a", { href: cite.url }, cite.url))] : null),
    h("p", { class: "table-note under" }, home.data.about));

  put(main, first, states, source, data);
  return home.tab_title;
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
  const [s, geo, manifest] = await Promise.all([load(`states/${ctx.st}.json`), loadGeo(ctx.st), load("manifest.json").catch(() => null)]);
  return { s, geo, manifest };
}

/** A state's places as shapes, or null: a page whose map does not load is the rest of the page. */
async function loadGeo(st) {
  const topo = await load(`geo/${st}.topojson`).catch(() => null);
  return topo ? feature(topo, topo.objects[st]) : null;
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

/** A state's page: its count, the map and table of its places, then the chart, the months and the checks. */
function buildState(ctx, { s, geo, manifest }, main) {
  const page = s.page, x = page.screen;
  const ui = ctx.ui;
  const st = s.source_id;
  const redraw = () => rebuild(ctx, () => buildState(ctx, { s, geo, manifest }, main));
  if (!page.measures.some((m) => m.key === ui.measure)) ui.measure = page.opens_on;
  const first = page.by_measure[page.opens_on], hm = first.headline.month;
  ctx.report = () => ({ state: st, month: page.by_measure[ui.measure].headline.month, measure: ui.measure });

  // The places, and what the state counts apart from any of them.
  const info = new Map(page.rows.map((r) => [r.source_unit_id, r]));
  const households = new Map((page.by_measure.households?.headline.month === hm ? page.by_measure.households.rows : []).map((r) => [r.source_unit_id, r.value]));
  const rows = first.rows.map((r) => ({ ...info.get(r.source_unit_id), ...r, households: households.get(r.source_unit_id) }))
    .sort((a, b) => (b.value ?? -1) - (a.value ?? -1));
  const byId = new Map(rows.map((r) => [r.source_unit_id, r]));
  const places = rows.filter((r) => r.is_place);
  const apart = x.table.apart ? rows.filter((r) => r.source_unit_id in x.table.apart.rows) : [];
  const doubted = new Set(x.table.doubted);
  const { one, many } = page.row_words;

  // A step of the map's key, or a shape two offices share, lists its places in the table and
  // outlines them on the map. Choosing it again, or "Show all", puts every place back.
  const picks = x.map ? [...x.map.steps.map((k, i) => ({ showing: k.showing, has: (id) => x.map.step_of[id] === i })),
    ...x.map.shared.map((k) => ({ showing: k.showing, has: (id) => k.units.includes(id) }))] : [];
  const steps = [];
  let map = null;
  const only = h("div", { role: "status" });
  const showPick = () => {
    const p = picks[ui.pick] ?? null;
    steps.forEach((b, i) => b?.setAttribute("aria-pressed", String(i === ui.pick)));
    map?.outline(p ? p.has : null);
    only.replaceChildren(...(p ? [h("p", { class: "only" }, p.showing, " ", h("button", { type: "button", class: "linklike", onclick: () => {
      const was = ui.pick;
      choose(null);
      (steps[was] ?? rowsHeading).focus({ preventScroll: true });
    } }, `Show all ${many}`))] : []));
  };
  const choose = (i) => {
    ui.pick = ui.pick === i ? null : i;
    showPick();
    table.redraw();
    const top = section.getBoundingClientRect().top;
    if (ui.pick != null && (top < 0 || top > window.innerHeight * 0.75)) {
      section.scrollIntoView({ block: "start", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }
  };

  // The table of places. A county's bare name under a heading that says what the rows are (the
  // data's `list_name`); the CSV, which outlives the heading, keeps the full name.
  const change = x.table.change, changeCsv = (key) => first.rows.some((r) => r[key] != null);
  const columns = [
    { label: cap(one), cls: "name", sort: (r) => r.list_name, csv: (r) => r.name,
      cell: (r) => {
        const label = r.is_place ? r.label : x.table.apart.rows[r.source_unit_id];
        return [h("a", { href: unitHash(r.source_unit_id) }, r.list_name), doubted.has(r.source_unit_id) ? h("span", { class: "sub-inline" }, " in doubt") : null,
          label ? h("span", { class: "mark" }, cap(label)) : null];
      } },
    { label: "People", num: true, sort: (r) => r.value, cell: (r) => fmtInt(r.value), csv: (r) => r.value ?? "" },
    households.size ? { label: "Households", num: true, cls: "wide-only", sort: (r) => r.households, cell: (r) => fmtInt(r.households), csv: (r) => r.households ?? "" } : null,
    places.some((r) => r.share_pct != null) ? { label: "Share of residents", num: true, sort: (r) => r.share_pct, cell: (r) => fmtShare(r.share_pct), csv: (r) => r.share_pct ?? "" } : null,
    change ? { label: change.label, num: true, sort: (r) => r[change.key], cell: (r) => fmtPct(r[change.key]), csvLabel: `Percent change since ${fmtMonth(change.from_month)}`, csv: (r) => r[change.key] ?? "" } : null,
    { label: "Month", csvOnly: true, cell: () => hm },
    { label: "In doubt", csvOnly: true, cell: (r) => (doubted.has(r.source_unit_id) ? "yes" : "") },
  ].filter(Boolean);
  ui.rows ??= {};
  const mark = (ids) => {
    map?.mark(ids);
    table.querySelectorAll("tr.on").forEach((tr) => tr.classList.remove("on"));
    ids.forEach((id) => table.querySelector(`tr[data-id="${CSS.escape(id)}"]`)?.classList.add("on"));
  };
  const table = dataTable({ columns, rows: places, limit: window.innerWidth > 900 ? 15 : 10, noun: x.table.heading === `${fmtInt(places.length)} ${many}` ? many : "places", state: ui.rows, label: x.table.heading,
    filterOf: (r) => `${r.list_name} ${r.name} ${r.label ?? ""}`, only: () => picks[ui.pick] && ((r) => picks[ui.pick].has(r.source_unit_id)),
    idOf: (r) => r.source_unit_id, apart: apart.length ? { heading: x.table.apart.heading, rows: apart } : null });
  table.addEventListener("pointerover", (e) => { const tr = e.target.closest?.("tr[data-id]"); mark(tr ? [tr.dataset.id] : []); });
  table.addEventListener("pointerleave", () => mark([]));
  const filter = places.length < 15 ? null : h("input", { class: "filter", type: "search", placeholder: `Filter ${many}`, "aria-label": `Filter ${many}`,
    value: ui.rows.filter ?? "", oninput: (e) => { ui.rows.filter = e.target.value; table.redraw(); } });
  const rowsHeading = h("h2", { tabindex: "-1" }, x.table.heading);
  const rowsCsv = `snap-${st}-${many.replaceAll(" ", "-")}-${hm}.csv`;
  const section = h("section", { class: "state-rows", id: "rows" }, secHead(rowsHeading, filter),
    h("p", { class: "small-print" }, x.table.caption), only, table, small(x.table.note));

  // The map: each place shaded by its step, and its key, whose steps choose what the table lists.
  const tipOf = (f) => f.properties.units.map((id) => byId.get(id)).filter(Boolean).map((r) => [`${r.name}: ${r.value == null ? "no count" : `${fmtInt(r.value)} people`}`,
    r.share_pct == null ? null : `${fmtShare(r.share_pct)} of residents`, r[change?.key] == null ? null : `${fmtPct(r[change.key])} since ${fmtMonth(change.from_month)}`,
    doubted.has(r.source_unit_id) ? "in doubt" : null].filter(Boolean).join(", ")).join("; ") || f.properties.name;
  const figure = geo && x.map ? h("figure", { class: "state-map", id: "map" },
    drawn(h("div", {}), (slot) => {
      map = stateMap({ geo, label: x.map.label, tipOf, width: widthOf(slot), maxHeight: window.innerWidth > 900 ? Math.max(280, Math.min(520, window.innerHeight - 250)) : 380,
        stepOf: (f) => (f.properties.units.length === 1 ? x.map.step_of[f.properties.units[0]] ?? null : null), onPoint: mark,
        hrefOf: (f) => (f.properties.units.length === 1 ? unitHash(f.properties.units[0]) : null),
        choose: (f) => { const i = x.map.shared.findIndex((k) => k.units.every((id) => f.properties.units.includes(id))); if (i >= 0) choose(x.map.steps.length + i); } });
      slot.replaceChildren(map.node);
      showPick();
    }),
    h("figcaption", {}, h("p", {}, x.map.title),
      h("div", { class: "map-key", role: "group", "aria-label": x.map.title }, x.map.steps.map((k, i) => {
        const inside = [h("i", { class: `step-${i}` }), h("span", {}, k.label), h("small", {}, k.text)];
        if (!k.count) return h("div", {}, inside);
        steps[i] = h("button", { type: "button", "aria-pressed": "false", onclick: () => choose(i) }, inside);
        return steps[i];
      })),
      x.map.unshaded ? h("p", { class: "unshaded" }, h("i", {}), x.map.unshaded) : null,
      h("p", { class: "small-print" }, x.map.caption))) : null;
  showPick();

  // One chart, of any of the page's measures, or of people beside FNA's count of them.
  const bm = page.by_measure[ui.measure];
  if (ui.measure !== page.opens_on || first.chart.lines.length < 2) ui.view = null;
  const withFna = ui.view === "fna";
  const series = s.series[ui.measure].months.filter((r) => r.month >= bm.chart.start && r.month <= bm.chart.end);
  const lines = [{ label: bm.chart.lines[0], color: "blue", weight: withFna ? "over" : null, labeled: true,
    points: series.map((r) => ({ m: r.month, v: r.usable ? r.state_value : null, z: r.segment })) }];
  if (withFna) {
    // Drawn first, wide and light, with the state's thin over it, so both show where they are the same.
    lines.unshift({ label: bm.chart.lines[1], color: "orange", weight: "under",
      points: series.map((r) => ({ m: r.month, v: r.fns_usable ? r.fns_value : null, z: "fna", first: FIRST_RELEASE.some((f) => r.fns_flags.includes(f)) })) });
  }
  const spec = { title: bm.chart.title, start: bm.chart.start, end: bm.chart.end, rules: bm.chart.rules, lines, pointLabels: bm.chart.point_labels };
  const views = [...page.measures.map((m) => [m.key, m.label]), first.chart.lines.length > 1 ? ["fna", "With the federal count"] : null].filter(Boolean);
  const pickView = (v) => {
    ui.view = v === "fna" ? v : null;
    ui.measure = v === "fna" ? page.opens_on : v;
    measureInHash(ctx, ui.measure, page.opens_on);
    redraw();
  };
  const clause = page.measures.find((m) => m.key === ui.measure)?.clause;
  const since = bm.chart.since_2023 && ui.range === "since2023" ? "2023" : spec.start.slice(0, 4);
  const chartNotes = [chartNote(bm.chart, ui), bm.break_sentence, withFna ? bm.chart.fna_note : null].filter(Boolean).join(" ");

  const file = (f, text = f.name) => h("a", { href: archived(f.path) }, text);
  const [months, monthsTable] = monthsSection(s, ui);
  const check = x.check, counties = check.counties;
  put(main,
    h("div", { class: "state-first" },
      h("div", { class: "state-said" },
        crumbs(["/?chart=states", "All states"], s.name),
        h("h1", {}, s.name),
        said(x, "count-line"), said(x.changes, "change-line"), small(x.why_july), small(x.no_change),
        h("p", { class: "small-print source" }, x.source, " ", x.archived ? [x.archived.path ? file(x.archived, x.archived.text) : x.archived.text, ". "] : null,
          h("a", { href: `${ctx.path}/?chart=checked`, onclick: (e) => { e.preventDefault(); jumpTo("checked"); } }, "How it was checked"), "."),
        s.flows ? h("p", { class: "also" }, h("a", { href: `/state/${st}/flows/` }, s.flows.link)) : null),
      figure, section),
    h("section", { class: "sec", id: "chart" },
      secHead(h("h2", {}, `Month by month since ${since}`),
        views.length > 1 ? toggle(views, withFna ? "fna" : ui.measure, pickView, "Shown in the chart") : null, rangeToggle(bm.chart.since_2023, ui, redraw)),
      h("p", { class: "chart-title" }, `${spec.title}.`), clause ? h("p", { class: "chart-note" }, clause) : null,
      drawn(h("div", { class: "chart" }), (slot) => slot.replaceChildren(lineChart(spec, { width: widthOf(slot), height: 300, band: page.band, range: ui.range }))),
      withFna ? key([...lines].reverse().map((l) => ({ color: l.color, label: l.label, weight: l.weight }))) : null,
      chartNotes ? h("p", { class: "chart-note" }, chartNotes) : null),
    s.flows ? h("section", { class: "sec", id: "flows" }, h("h2", {}, s.flows.heading), h("p", {}, s.flows.about),
      h("ul", { class: "chart-list" }, s.flows.panels.map((p) => h("li", {}, h("a", { href: `/state/${st}/flows/?chart=${p.id}` }, p.title))))) : null,
    months,
    h("section", { class: "sec", id: "checked" }, h("h2", {}, "How these counts were checked"),
      said(check.sentence), said(check.short), check.statewide ? h("p", {}, check.statewide) : null,
      counties ? h("p", {}, linkedFigures(counties)) : null,
      h("dl", { class: "check-detail" },
        h("dt", {}, "What is counted"), h("dd", {}, page.subtitle),
        x.files.length ? [h("dt", {}, x.files.length > 1 ? "Source files" : "Source file"), h("dd", {}, x.files.length > 3
          ? [`${x.files.length} files for ${fmtMonth(hm)}. ${x.archived.text}.`]
          : x.files.map((f) => h("div", {}, file(f), `. ${x.archived.text}.`, f.sha256 ? h("code", {}, `SHA-256 ${f.sha256}`) : null)))] : null,
        h("dt", {}, "More detail"), h("dd", {}, h("a", { href: `/notes/${page.notes_anchor}/` }, page.notes_link)))),
    useBox(manifest, [downloadLink(table, rowsCsv, `${cap(many)}, ${fmtMonth(hm)} (CSV)`, true), " · ", downloadLink(monthsTable, `snap-${st}-months.csv`, "Every month (CSV)"),
      " · ", h("a", { href: `${DATA}states/${st}.json`, download: `snap-${st}.json` }, `All of ${s.name}'s page data (JSON)`)]));
  return page.tab_title;
}

/** A sentence with its figures in bold and the places it names linked to how each was checked. */
function linkedFigures({ text, strong, links }) {
  let at = 0;
  const bold = strong.map((f) => { const i = text.indexOf(f, at); at = i + f.length; return { i, t: f, el: () => h("b", {}, f) }; });
  const named = links.map((l) => ({ i: text.indexOf(l.text), t: l.text, el: () => h("a", { href: `${unitHash(l.source_unit_id)}?chart=checked` }, l.text) }));
  const out = [];
  let from = 0;
  [...bold, ...named].sort((a, b) => a.i - b.i).forEach((m) => {
    out.push(text.slice(from, m.i), m.el());
    from = m.i + m.t.length;
  });
  return [...out, text.slice(from)];
}

/** Every month of the state's count beside FNA's, and the table itself for its download. */
function monthsSection(s, ui) {
  const page = s.page, x = page.screen, first = page.by_measure[page.opens_on];
  const withFna = first.months.some((r) => r.fns_value != null);
  const filesOf = (r) => r.files.map((i) => page.files[i]);
  // Where one file holds every month the note names it once and the table has no column for it;
  // the CSV keeps the path on every row, and every note the page says once (`notes_csv`).
  const once = first.files_once;
  const others = page.measures.filter((m) => m.key !== page.opens_on).map((m) => ({ ...m, at: new Map(page.by_measure[m.key].months.map((r) => [r.month, r])) }));
  // The CSV holds every measure, so a note another measure's month has and this one's lacks is in it, with whose it is.
  const saidOf = (r) => r?.notes_csv ?? r?.notes ?? [];
  const notesCsv = (r) => [...saidOf(r), ...others.flatMap((m) => saidOf(m.at.get(r.month)).filter((n) => !saidOf(r).includes(n)).map((n) => `${m.label}: ${n}`))];
  // `months_later` names the months FNA has and the archive does not, so they are no rows of dashes.
  const rows = first.months.filter((r) => !(x.months_later && r.month > first.headline.month && r.state_value == null));
  const columns = [
    { label: "Month", cls: "month", cell: (r) => monthCell(r.month, r.notes, once ? [] : filesOf(r)), csv: (r) => r.month },
    { label: "People", num: true, cell: (r) => fmtInt(r.state_value), csv: (r) => r.state_value ?? "" },
    ...others.map((m) => ({ label: m.label, num: true, cls: "wide-only", csvOnly: m.key !== "households",
      cell: (r) => fmtInt(m.at.get(r.month)?.state_value), csv: (r) => m.at.get(r.month)?.state_value ?? "" })),
    withFna ? { label: "Federal count (FNA)", num: true, cell: (r) => fmtInt(r.fns_value), csv: (r) => r.fns_value ?? "" } : null,
    withFna ? { label: "Difference", num: true, cell: (r) => fmtPct(r.difference_pct), csv: (r) => r.difference_pct ?? "" } : null,
    { label: "Notes", cls: "wide-only", tdCls: "notes", cell: (r) => r.notes.join(". "), csv: (r) => notesCsv(r).join("; ") },
    { label: "Source file", cls: "wide-only", tdCls: "file", csvOnly: Boolean(once), cell: (r) => fileCell(filesOf(r)), csv: (r) => filesOf(r).map((f) => f.path).join("; ") },
  ].filter(Boolean);
  ui.months ??= {};
  const tb = tableBits("Every month, with its source", [first.months_caption, first.months_note, x.months_later].filter(Boolean).join(" ") || null);
  const table = dataTable({ columns, rows, limit: 13, noun: "months", state: ui.months, labelledBy: tb.labelledBy, describedBy: tb.describedBy });
  return [h("section", { class: "sec", id: "months" },
    secHead(tb.heading, downloadLink(table, `snap-${s.source_id}-months.csv`)),
    tb.note, filesOnce(once, (p) => page.files.find((f) => f.path === p)), page.files.length || page.fna_files?.length ? archiveLine() : null, table,
    withFna && page.fna_source ? h("p", { class: "table-note under" }, namingFiles(page.fna_source, page.fna_files)) : null), table];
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
      { label: "Source file", csvOnly: true, cell: () => "", csv: (r) => r.archive_paths.join("; ") },
    ];
    const table = dataTable({ columns, rows: [...rows].reverse(), limit: 24, noun: weekly ? "weeks" : "months", state: {}, label: p.title });
    if (columns.filter((c) => !c.csvOnly).length > 10) table.classList.add("dense");
    return h("section", { class: "sec", id: p.id },
      secHead(h("h2", { class: "chart-title" }, p.title)),
      chart,
      key(m.series.map((k, i) => ({ kind: m.kind === "stacked" ? "block" : "line", color: colors[i], label: p.labels[k] }))),
      h("p", { class: "chart-note" }, p.note, " ", h("a", { href: notesHref(p.note_anchor) }, page.notes_link), "."),
      p.files.length ? h("p", { class: "chart-note" }, namingFiles(p.files_text, p.files)) : null,
      p.files.length > 3 ? h("div", { class: "chart-note" }, fileCell(p.files)) : null,
      h("details", { class: "panel-table" }, h("summary", {}, weekly ? "Show the weeks as a table" : "Show the months as a table"),
        p.not_drawn ? h("p", { class: "table-note" }, p.not_drawn) : null,
        h("p", { class: "more" }, downloadLink(table, `snap-${p.id}.csv`)), table));
  });
  put(main, 
    crumbs(["/?chart=states", "All states"], [`/state/${st}/`, s.name], f.title),
    h("h1", {}, f.title),
    h("p", { class: "words" }, f.intro),
    f.waiver_sentence ? h("p", { class: "words" }, f.waiver_sentence) : null,
    sections,
    h("p", { class: "other-pages" }, h("a", { href: `/state/${st}/` }, s.name), h("a", { href: `/notes/${page.notes_anchor}/` }, page.notes_link)));
  return f.tab_title;
}

// --- a county or office --------------------------------------------------------------------

/** A row the state's file lists; any other id (`/unit/oh/nonexistent/`) is Not found without
 * asking the server for a file it does not have, as an unknown state is. */
async function loadUnit(ctx) {
  await hasPage(ctx.st);
  const s = await load(`states/${ctx.st}.json`);
  if (!s.units.some((x) => x.source_unit_id === `${ctx.st}:${ctx.id}`)) throw new Error(`no row ${ctx.id} in ${ctx.st}`);
  const [u, geo, manifest] = await Promise.all([load(`units/${ctx.st}/${ctx.id}.json`), loadGeo(ctx.st), load("manifest.json").catch(() => null)]);
  return { s, u, geo, manifest };
}

/** A sentence of the page's `screen`, {text, strong}, its figures in bold. */
const said = (x, cls = null) => (x ? h("p", { class: cls }, boldFigures(x.text, x.strong)) : null);
const small = (text) => (text ? h("p", { class: "small-print" }, text) : null);

/** A place's two changes, each beside its state's. */
function changeTable(t) {
  return t && [h("table", { class: "change-table" },
    h("thead", {}, h("tr", {}, [t.caption, ...t.columns].map((x, i) => h("th", { scope: "col", class: i ? "num" : null }, x)))),
    h("tbody", {}, t.rows.map((r) => h("tr", {}, h("th", { scope: "row" }, r.label, " ", h("span", { class: "sub" }, r.note)),
      h("td", { class: "num own" }, r.text), h("td", { class: "num" }, r.state_text ?? "—"))))), small(t.note)];
}

/** Each count beside FNA's. */
function checkTable(c) {
  return c.rows && h("div", { class: "table-wrap" }, h("table", { class: "check-table" },
    h("thead", {}, h("tr", {}, c.columns.map((x, i) => h("th", { scope: "col", class: i ? "num" : null }, x)))),
    h("tbody", {}, c.rows.map((r) => h("tr", {}, h("th", { scope: "row" }, r.label, " ", h("span", { class: "sub" }, r.note)),
      h("td", { class: "num" }, fmtInt(r.state_value)), h("td", { class: "num" }, fmtInt(r.fna_value)), h("td", { class: "num own" }, r.difference))))));
}

const USE_DOWNLOADS = [["panel-csv.zip", "Every state, a CSV file for each"], ["panel.parquet", "The whole panel (Parquet)"]];
/** The downloads and the citation: the same on every page but for `own`, the place's own file, and
 * so set apart from its figures and smaller. */
function useBox(manifest, own) {
  const dl = manifest?.downloads ?? {}, cite = manifest?.citation;
  return h("section", { class: "use", id: "use" }, h("h2", {}, "Use this data"), h("dl", {},
    h("dt", {}, "Download"), h("dd", {}, own, USE_DOWNLOADS.filter(([f]) => f in dl).map(([f, text]) => [" · ", h("a", { href: DATA + f, download: "" }, text), `, ${fmtBytes(dl[f].bytes)}`])),
    cite ? [h("dt", {}, "Cite"), h("dd", {}, cite.text.slice(0, -cite.url.length), h("a", { href: cite.url }, cite.url))] : null));
}

function buildUnit(ctx, { s, u, geo, manifest }, main) {
  const page = u.page, x = page.screen;
  const ui = ctx.ui;
  const st = s.source_id;
  const redraw = () => rebuild(ctx, () => buildUnit(ctx, { s, u, geo, manifest }, main));
  const unitKey = u.source_unit_id.split(":").slice(1).join(":");

  // One chart, of any of the page's measures or of the first compared with the state. A row with
  // no month that has a complete count (Connecticut's Unknown) has none. The address names the
  // measure charted; the figures above the chart are always the first measure's.
  const charted = page.measures.filter((m) => page.by_measure[m.key].chart);
  if (!charted.some((m) => m.key === ui.measure)) ui.measure = page.opens_on;
  if (ui.measure !== page.opens_on || !page.by_measure[page.opens_on].index) ui.view = null;
  const bm = page.by_measure[ui.measure];
  ctx.report = () => ({ state: st, unit: unitKey, month: bm.headline?.month ?? null, measure: ui.measure });
  const pts = bm.chart ? (u.paths[ui.measure] ?? []).filter((p) => p.month >= bm.chart.start && p.month <= bm.chart.end) : [];
  const count = bm.chart && { title: bm.chart.title, start: bm.chart.start, end: bm.chart.end, rules: bm.chart.rules, pointLabels: bm.chart.point_labels,
    lines: [{ label: page.title, color: "blue", labeled: true, points: pts.map((p) => ({ m: p.month, v: p.usable ? p.value : null, z: p.segment })) }] };
  // Compared with the state: the data's index holds one series only, the latest, so no line here
  // crosses a break. The chart runs over all the index's own months, since the first of them is the
  // 100 its title names, and a series that began at a break opens on the break's rule. A one-month event
  // is drawn and marked as the count chart marks it: the data's label at the point, its note
  // under the chart, and the event in words on that month's row of the view's table.
  const ix = ui.view === "index" ? bm.index : null;
  const compared = ix && { title: ix.title, start: ix.months[0], end: ix.months[ix.months.length - 1], rules: ix.rules, index: true,
    pointLabels: ix.point_labels, note: ix.note,
    lines: [{ label: page.state, color: "gray", points: ix.months.map((m, i) => ({ m, v: ix.state[i], z: ix.base_month })) },
      { label: page.title, color: "blue", labeled: true, points: ix.months.map((m, i) => ({ m, v: ix.unit[i], z: ix.base_month })) }] };
  const spec = compared ?? (count && { ...count, note: chartNote(bm.chart, ui) });
  const fmtIndex = (v) => (v == null ? "—" : v.toFixed(1));
  const comparedTable = () => chartTable([
    { label: "Month", cls: "month", cell: (r) => monthCell(r.month, r.notes, []), csv: (r) => r.month },
    { label: page.title, num: true, cell: (r) => fmtIndex(r.unit), csv: (r) => r.unit ?? "" },
    { label: page.state, num: true, cell: (r) => fmtIndex(r.state), csv: (r) => r.state ?? "" },
    { label: "Notes", cls: "wide-only", tdCls: "notes", cell: (r) => r.notes.join(". "), csv: (r) => r.notes.join("; ") },
  ], ix.months.map((m, i) => ({ month: m, unit: ix.unit[i], state: ix.state[i], notes: ix.month_notes[m] ?? [] })).reverse(),
  { label: ix.title, file: `snap-${st}-${unitKey}-${ui.measure}-compared.csv` });
  const views = [...charted.map((m) => [m.key, m.label]), page.by_measure[page.opens_on].index ? ["index", `Compared with ${page.state}`] : null].filter(Boolean);
  const pickView = (v) => {
    ui.view = v === "index" ? v : null;
    ui.measure = v === "index" ? page.opens_on : v;
    measureInHash(ctx, ui.measure, page.opens_on);
    redraw();
  };
  const clause = page.measures.find((m) => m.key === ui.measure)?.clause;
  const since = spec && (bm.chart.since_2023 && ui.range === "since2023" && !ix ? "2023" : spec.start.slice(0, 4));

  // Every month: one row per month, a column per measure, every measure's notes (a note on some
  // measures only names them), the files. The CSV's notes add back what the page says once.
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
  const tb = tableBits("Every month, with its source", null);
  const table = dataTable({ columns, rows: months, limit: 13, noun: "months", state: ui.months, labelledBy: tb.labelledBy });
  const csv = `snap-${st}-${unitKey}.csv`;

  // The map: this place among its state's, each of which opens its own page.
  const names = new Map(s.page.rows.map((r) => [r.source_unit_id, r.list_name]));
  const nameOf = (f) => f.properties.units.map((id) => names.get(id) ?? f.properties.name).join(" and ") || f.properties.name;
  const map = geo && drawn(h("div", { class: "place-map" }), (slot) => slot.replaceChildren(placeMap({ geo, label: x.map.label, nameOf,
    width: Math.min(320, widthOf(slot)), maxHeight: window.innerWidth > 900 ? 250 : 190, isPlace: (f) => f.properties.units.includes(u.source_unit_id),
    hrefOf: (f) => { const other = f.properties.units.find((id) => id !== u.source_unit_id); return other ? unitHash(other) : null; } })));
  const file = x.archived ? (text) => h("a", { href: archived(x.archived.path) }, text) : null;

  put(main,
    crumbs(["/?chart=states", "All states"], [`/state/${st}/`, page.state]),
    h("div", { class: "place-first" },
      h("div", { class: "place-said" },
        h("h1", {}, `${page.title}, ${page.state}`),
        history.state?.lead ? h("p", { class: "source-line" }, history.state.lead) : null,
        page.label ? h("p", { class: "source-line" }, page.label.replace(/\.?$/, ".")) : null,
        said(x, "count-line"),
        x.qualification ? h("p", { class: "qualify" }, x.qualification) : null,
        said(x.changes, "change-line"), changeTable(x.changes_table), small(x.why_july), small(x.no_change),
        h("p", { class: "small-print source" }, x.source, " ", file ? [file(x.archived.text), ". "] : null,
          h("a", { href: `${ctx.path}/?chart=checked`, onclick: (e) => { e.preventDefault(); jumpTo("checked"); } }, "How it was checked"), ".")),
      h("div", { class: "place-side" }, map,
        h("p", { class: "small-print" }, x.map.off, " ", h("a", { href: `/state/${st}/?chart=rows` }, x.map.all)),
        x.facts.length ? h("dl", { class: "place-facts", id: "facts" }, x.facts.map((f) => h("div", {}, h("dt", {}, f.label), h("dd", {}, f.text)))) : null)),
    spec ? h("section", { class: "sec", id: "chart" },
      secHead(h("h2", {}, `Month by month since ${since}`),
        views.length > 1 ? toggle(views, ix ? "index" : ui.measure, pickView, "Shown in the chart") : null,
        ix ? null : rangeToggle(bm.chart.since_2023, ui, redraw)),
      h("p", { class: "chart-title" }, `${spec.title}.`), clause ? h("p", { class: "chart-note" }, clause) : null,
      drawn(h("div", { class: "chart" }), (slot) => slot.replaceChildren(lineChart(spec, { width: widthOf(slot), height: 300, band: page.band, range: ix ? "all" : ui.range }))),
      spec.lines.length > 1 ? key([...spec.lines].reverse().map((l) => ({ color: l.color, label: l.label }))) : null,
      spec.note ? h("p", { class: "chart-note" }, spec.note) : null,
      ix ? comparedTable() : null) : null,
    h("section", { class: "sec", id: "months" }, secHead(tb.heading, downloadLink(table, csv)),
      filesOnce(once, (p) => fetched.get(p)), months.some((r) => r.files.length) ? archiveLine() : null, table),
    h("section", { class: "sec", id: "checked" }, h("h2", {}, "How this count was checked"),
      checkTable(x.check), said(x.check.sentence), x.check.note ? h("p", {}, x.check.note) : null, said(x.check.short), small(x.check.about_fna),
      h("dl", { class: "check-detail" },
        file ? [h("dt", {}, "Source file"), h("dd", {}, file(x.archived.name), `. ${x.archived.text}.`, h("code", {}, `SHA-256 ${x.archived.sha256}`))] : null,
        x.includes ? [h("dt", {}, "About these counts"), h("dd", {}, x.includes)] : null,
        h("dt", {}, "More detail"), h("dd", {}, h("a", { href: `/notes/${page.notes_anchor}/` }, page.notes_link)))),
    useBox(manifest, downloadLink(table, csv, `${page.title} (CSV)`)));
  // The row's name and its state, as many counties share a name (site/front.py unit_title).
  return page.tab_title;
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
      disclaimer: () => [h("p", {}, n.disclaimer.says), h("blockquote", {}, n.disclaimer.text)],
    };
    return n.parts.map((p) => h("section", { class: "notes-part", id: `${n.anchor}-part-${p.key}` }, h("h2", {}, p.heading), body[p.key]()));
  };
  const toPage = (bits) => bits.map((b) => (b.anchor == null ? b.text : h("a", { href: b.anchor ? `/notes/?chart=${b.anchor}` : "/notes/" }, b.text)));

  if (n) {
    // One state's notes at its own address: the answer to the link that led here comes first.
    put(main, h("div", { class: "notes-page notes-one", id: n.anchor },
      crumbs(["/?chart=states", "All states"], ["/notes/", notes.title], n.name),
      h("h1", {}, n.title),
      h("p", { class: "other-pages" }, h("a", { href: `/state/${n.source_id}/` }, n.links.state),
        n.links.flows ? h("a", { href: `/state/${n.source_id}/flows/` }, n.links.flows) : null),
      parts(n),
      h("p", { class: "elsewhere" }, toPage(notes.elsewhere))));
    return n.tab_title;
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
    crumbs(["/?chart=states", "All states"], notes.title),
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
  return notes.tab_title;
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

  put(main, crumbs(["/?chart=states", "All states"], "Report a number"),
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
// The header's box, on every page but the home page, over the home page's finder's names: a city or
// a county opens the page of the place that counts it. What has more than one such page (Albany,
// Oregon) or none (a county of a state with no county counts) is answered by the finder itself.

let opening = 0;
/** Open what an entry of the finder's index names, unless the reader has since chosen another or
 * gone to another page. */
async function openPlace(entry) {
  const mine = ++opening, from = location.href;
  const file = await load(`finder/${entry[1]}.json`).catch(() => null);
  if (mine !== opening || from !== location.href) return;
  const page = file && pageOf(file, entry);
  if (page) navigate(page.href, page.lead);
  else {
    uiFor({ view: "home", path: "/" }).picked = entry;
    navigate("/");
  }
}

function initSearch(input, list) {
  let index = null;
  const box = placeBox(input, list, { index: () => index, onPick: (e) => { input.value = ""; input.blur(); openPlace(e); } });
  const ensure = () => {
    if (index) return;
    load("finder/index.json").then((ix) => { index = ix; if (document.activeElement === input) box.draw(); })
      .catch((e) => {
        console.warn(e);
        if (document.activeElement !== input || !input.value.trim()) return;
        list.replaceChildren(h("li", { class: "none", role: "presentation" }, "The list of places could not be loaded. Type again to retry."));
        list.hidden = false;
      });
  };
  input.addEventListener("focus", ensure);
  input.addEventListener("input", ensure);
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
    // The home page gives the citation under "Get the data", and a state's or county's under "Use this data".
    manifest?.citation && !["home", "state", "unit"].includes(ctx.view) ? h("p", { class: "cite" }, "Cite as: ", manifest.citation.text.slice(0, -manifest.citation.url.length),
      h("a", { href: manifest.citation.url }, manifest.citation.url)) : null,
    h("p", {}, licenseSentence(manifest?.license), ctx.view === "report" ? null : [report, ". "], "Questions: ", h("a", { href: `mailto:${CONTACT}` }, CONTACT), "."),
    built ? h("p", {}, "Built from ", h("a", { href: `${DATA}panel.parquet`, title: built.panel_sha256 }, `panel.parquet ${built.panel_sha256.slice(0, 12)}`),
      `; FNA's counts as of ${fmtDate(built.fns_data_as_of)}.`) : null,
    themeControl(),
  ];
}

const VIEWS = {
  home: [async () => {
    // The finder's names, and the state whose answer the page opens on. Without them (a build of
    // some states only) the page is the rest.
    const index = load("finder/index.json").catch(() => null);
    const [nat, manifest, names, example] = await Promise.all([load("national.json"), load("manifest.json").catch(() => null), index,
      index.then((x) => (x?.example ? load(`finder/${x.example.state}.json`) : null)).catch(() => null)]);
    return { nat, manifest, index: names, example };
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

// Where the reader was in each entry of the tab's history (design.md, *Built, not yet ruled on*): render keeps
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
/** The page's HTML copy, as the document was served with it (init), or null where the address has
 * none: {address, nodes, foot, title, view}. */
let copy = null;
/** Move focus to a view's heading, so a screen reader starts there. */
function focusHeading(main) {
  const h1 = main.querySelector("h1");
  if (h1) { h1.setAttribute("tabindex", "-1"); h1.focus({ preventScroll: true }); }
}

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
  let title = null, kept = false;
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
    // Again: a map still on the page while the data loaded may have shown its box, and goes without a pointerleave.
    hideTip();
    main.replaceChildren();
    title = build(ctx, data, main);
    foot.replaceChildren(...footer(ctx, manifest).filter(Boolean));
  } catch (e) {
    if (seq !== renderSeq) return;
    redraws.clear();
    console.warn(e);
    hideTip();
    // An address with a copy is a page, whatever failed: its copy stays, or comes back. Replacing it
    // with Not found told a reader on a poor connection, and a search engine whose request for the
    // data was dropped, that the page does not exist.
    kept = copy !== null && copyAnswers(copy.address, shown);
    document.documentElement.dataset.view = kept ? copy.view ?? ctx.view : "missing";
    if (!kept) {
      main.replaceChildren(h("h1", {}, "Not found"), h("p", {}, "There is no page at this address, or its data could not be loaded. ",
        h("a", { href: "/?chart=states" }, "Back to all states"), "."));
    } else if (!copy.nodes[0].isConnected) main.replaceChildren(...copy.nodes);
    // The footer keeps its citation and license where the manifest loads; the copy's own has them written in.
    const manifest = await load("manifest.json").catch(() => null);
    if (seq !== renderSeq) return;
    foot.replaceChildren(...(kept && !manifest ? copy.foot : footer(ctx, manifest).filter(Boolean)));
    title = "Not found";
  }
  document.title = `${title ?? "SNAP"} · SNAP County Panel`;
  if (kept) document.title = copy.title;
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
    focusHeading(main);
  }
  lastPath = ctx.path;
}

function init() {
  // The page puts each view back where the reader left it on going back or forward (render), so
  // the browser's own restoring, made for whole documents, does not move it first.
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  try { applyTheme(localStorage.getItem(THEME_KEY) ?? "system"); } catch { /* private mode */ }
  // index.html marks the document where the copy in it is its path's. The path alone is the copy's
  // address: a hash can name another page (/state/oh/#/ is the home page).
  const root = document.documentElement;
  if ("copy" in root.dataset) {
    copy = { address: address({ pathname: location.pathname }).address, nodes: [...document.getElementById("main").childNodes],
      foot: [...document.getElementById("footer").childNodes], title: document.title, view: root.dataset.view };
  }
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
