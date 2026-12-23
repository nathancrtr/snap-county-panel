// A table that runs the page's length (docs/site/design.md, *Charts, maps, and tables*): no inner scroll box,
// the first rows and a control that shows the rest in place, sortable columns whose headers
// are buttons with aria-sort, an optional filter, and a CSV of its rows built in the browser.
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { downloadText } from "./charts.js";

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false) e.append(c instanceof Node ? c : String(c));
  return e;
}

/**
 * columns: [{label, num, cls, tdCls, cell(row), sort(row), csv(row), csvLabel, csvOnly, under()}]; the
 * first column heads each row; a `csvOnly` column is in the download and not on the page, and
 * `under` gives what stands below its heading (an axis).
 * rows: the table's rows in their opening order. limit: rows shown before "Show all". noun:
 * what the rows are ("counties", "months"). state: kept across redraws (sort, filter, open).
 * filterOf(row): the text a filter matches. labelledBy and describedBy: the ids of the heading
 * and the note that name the table; `label` names one that has no heading of its own.
 * only(): a test every row shown must pass, or null while none is chosen. idOf(row): the row's
 * `data-id`. apart: {heading, rows} under the others while neither filter nor choice is on.
 */
export function dataTable({ columns: every, rows, limit, noun, state, filterOf, labelledBy, describedBy, label, only, idOf, apart }) {
  const columns = every.filter((c) => !c.csvOnly);
  state.sort ??= null;
  const wrap = el("div", { class: "tbl-wrap" });
  const visible = () => {
    const chosen = only?.();
    let shown = chosen ? rows.filter(chosen) : rows;
    const q = (state.filter ?? "").trim().toLowerCase();
    if (q && filterOf) shown = shown.filter((r) => filterOf(r).toLowerCase().includes(q));
    if (state.sort) {
      const [ci, dir] = state.sort;
      const val = columns[ci].sort;
      shown = [...shown].sort((a, b) => {
        const [x, y] = [val(a), val(b)];
        if (x == null || y == null) return (x == null) - (y == null);
        return (typeof x === "string" ? x.localeCompare(y) : x - y) * dir;
      });
    }
    return { shown, q, chosen: Boolean(chosen) };
  };
  const draw = (focusSort) => {
    let { shown, q, chosen } = visible();
    const total = shown.length;
    const long = limit && total > limit && !q && !chosen;
    const cut = long && !state.open;
    if (cut) shown = shown.slice(0, limit);
    const cls = (c, extra) => [c.num ? "num" : "", c.cls ?? "", extra ?? ""].join(" ").trim() || null;
    const head = el("tr", {}, columns.map((c, i) => {
      const sorted = state.sort?.[0] === i ? (state.sort[1] > 0 ? "ascending" : "descending") : null;
      return el("th", { class: cls(c), scope: "col", "aria-sort": c.sort ? sorted ?? "none" : null },
        c.sort ? el("button", { type: "button", class: "sort", "data-col": String(i), onclick: () => {
          state.sort = state.sort?.[0] === i ? [i, -state.sort[1]] : [i, c.num ? -1 : 1];
          draw(i);
        } }, c.label) : c.label, c.under?.());
    }));
    const row = (r) => el("tr", { "data-id": idOf?.(r) ?? null }, columns.map((c, i) => el(i === 0 ? "th" : "td",
      { class: cls(c, c.tdCls), scope: i === 0 ? "row" : null }, c.cell(r))));
    // What the state counts apart from any place, under its own heading while every place is listed.
    const rest = apart && !q && !chosen ? el("tbody", { class: "apart" }, el("tr", {}, el("th", { colspan: String(columns.length), scope: "rowgroup" }, apart.heading)), apart.rows.map(row)) : null;
    wrap.replaceChildren(...[
      el("div", { class: "tbl" }, el("table", { "aria-labelledby": labelledBy ?? null, "aria-label": labelledBy ? null : label ?? null, "aria-describedby": describedBy ?? null },
        el("thead", {}, head), el("tbody", {}, shown.map(row)), rest)),
      q && !total ? el("p", { class: "more muted" }, chosen ? `None of these ${noun} match “${state.filter}”.` : `No ${noun} match “${state.filter}”.`) : null,
      long ? el("p", { class: "more" }, el("button", { type: "button", class: "linklike", "aria-expanded": String(!!state.open),
        onclick: () => { state.open = !state.open; draw(); } },
      state.open ? `Show the first ${limit}` : `Show all ${total} ${noun}`)) : null,
    ].filter(Boolean));
    if (focusSort != null) wrap.querySelector(`button.sort[data-col="${focusSort}"]`)?.focus();
  };
  draw();
  wrap.redraw = () => draw();
  /** Every row the table holds under its filter and sort, as CSV; with `whole`, every row it has, whatever is chosen. */
  wrap.csv = (whole = false) => {
    const { shown: held, q, chosen } = visible();
    const shown = whole ? [...rows, ...(apart?.rows ?? [])] : apart && !q && !chosen ? [...held, ...apart.rows] : held;
    const text = (c, r) => {
      if (c.csv) return c.csv(r);
      const v = c.cell(r);
      return v instanceof Node ? v.textContent : Array.isArray(v) ? v.map((x) => (x instanceof Node ? x.textContent : x ?? "")).join(" ") : v;
    };
    const cols = every.filter((c) => c.csv !== false);
    return d3.csvFormatRows([cols.map((c) => c.csvLabel ?? c.label), ...shown.map((r) => cols.map((c) => text(c, r) ?? ""))]);
  };
  return wrap;
}

/** "Download this table": the table's rows as a CSV file. `whole`: for a link away from its table, which says nothing of a filter. */
export function downloadLink(table, name, text = "Download this table", whole = false) {
  return el("button", { type: "button", class: "linklike", onclick: () => downloadText(name, table.csv(whole), "text/csv") }, text);
}
