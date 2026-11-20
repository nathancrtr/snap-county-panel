// The level 0 tile cartogram and its ranked-list alternative (docs/site/design.md,
// *Level 0*, item 2): one sparkline per jurisdiction on shared axes, FNA's series
// with the national path in gray behind it, the tile filled by the change to the
// latest FNA month on the sequential scale.
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { fmtMonth, fmtPct, inAxis, monthDate } from "./format.js";

export const POSTAL = {
  "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
  "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
  "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
  "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
  "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
  "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY",
};

// [row, column] in the familiar state grid.
export const TILE = {
  AK: [0, 0], ME: [0, 10],
  VT: [1, 9], NH: [1, 10],
  WA: [2, 0], ID: [2, 1], MT: [2, 2], ND: [2, 3], MN: [2, 4], IL: [2, 5], WI: [2, 6], MI: [2, 7], NY: [2, 8], RI: [2, 9], MA: [2, 10],
  OR: [3, 0], NV: [3, 1], WY: [3, 2], SD: [3, 3], IA: [3, 4], IN: [3, 5], OH: [3, 6], PA: [3, 7], NJ: [3, 8], CT: [3, 9],
  CA: [4, 0], UT: [4, 1], CO: [4, 2], NE: [4, 3], MO: [4, 4], KY: [4, 5], WV: [4, 6], VA: [4, 7], MD: [4, 8], DE: [4, 9],
  AZ: [5, 1], NM: [5, 2], KS: [5, 3], AR: [5, 4], TN: [5, 5], NC: [5, 6], SC: [5, 7], DC: [5, 8],
  OK: [6, 3], LA: [6, 4], MS: [6, 5], AL: [6, 6], GA: [6, 7],
  HI: [7, 0], TX: [7, 3], FL: [7, 8],
};

/**
 * A sparkline: the jurisdiction's FNA path over the national path, on the shared
 * scales. On a tile it is drawn straight onto the tile's fill, so the national
 * line and the two rules take the tile's text color at reduced opacity (the
 * neutral the fill allows) rather than a fixed gray that the deepest fills
 * would swallow; the jurisdiction's line keeps FNA's orange on every fill.
 */
export function sparkline({ j, national, axis, yDomain, width, height, tokens, onFill = false }) {
  const x = d3.scaleUtc([monthDate(axis.start), monthDate(axis.end)], [1, width - 1]);
  const y = d3.scaleLinear(yDomain, [height - 1, 1]);
  const line = d3.line().defined((d) => d.y != null).x((d) => x(monthDate(d.month))).y((d) => y(d.y));
  const svg = d3.create("svg").attr("width", width).attr("height", height).attr("viewBox", [0, 0, width, height])
    .attr("aria-hidden", "true");
  const ruleStroke = onFill ? "currentColor" : tokens.rule;
  const ruleOpacity = onFill ? 0.3 : 1;
  svg.append("line").attr("x1", x(monthDate(axis.baseline))).attr("x2", x(monthDate(axis.baseline)))
    .attr("y1", 0).attr("y2", height).attr("stroke", ruleStroke).attr("stroke-opacity", ruleOpacity);
  svg.append("line").attr("x1", 0).attr("x2", width).attr("y1", y(0)).attr("y2", y(0)).attr("stroke", ruleStroke).attr("stroke-opacity", ruleOpacity);
  svg.append("path").attr("d", line(national)).attr("fill", "none")
    .attr("stroke", onFill ? "currentColor" : tokens.gray).attr("stroke-opacity", onFill ? 0.55 : 1).attr("stroke-width", 1.2);
  const own = j.months.filter((r) => inAxis(r.month, axis)).map((r) => ({ month: r.month, y: r.usable ? r.change_pct : null }));
  svg.append("path").attr("d", line(own)).attr("fill", "none").attr("stroke", tokens.orange).attr("stroke-width", 1.6)
    .attr("stroke-linejoin", "round").attr("stroke-linecap", "round");
  return svg.node();
}

/**
 * The tile's marks (design, *Level 0*): one for a preliminary or initial latest
 * figure, one for a panel series. When every jurisdiction's latest figure carries
 * the same status the first mark says nothing tile by tile, so the legend says it
 * once instead and no tile carries it (`uniformStatus`).
 */
function marks(j, uniformStatus) {
  const span = document.createElement("span");
  span.className = "tile-marks";
  if (j.latest_status && !uniformStatus) {
    const m = document.createElement("span");
    m.className = "mark-status";
    m.title = `Latest FNA figure ${j.latest_status}`;
    m.style.borderColor = "currentColor";
    span.append(m);
  }
  if (j.has_panel_series) {
    const m = document.createElement("span");
    m.className = "mark-panel";
    m.title = "County or office series on this page";
    span.append(m);
  }
  return span;
}

function textOn(fill) {
  return d3.lab(fill).l < 58 ? "#ffffff" : "#111111";
}

function tileElement(j, axis, { onPick, tipHtml, onTip, offTip }) {
  const isLink = j.has_panel_series;
  const el = document.createElement(isLink ? "a" : "button");
  if (isLink) el.href = `#/state/${j.panel_source_id}`;
  else el.type = "button";
  el.className = isLink ? "tile" : "tile no-page";
  el.addEventListener("click", (e) => { if (!isLink) { e.preventDefault(); onPick(j); } });
  el.addEventListener("pointermove", (e) => onTip(tipHtml(j), e));
  el.addEventListener("pointerleave", offTip);
  el.setAttribute("aria-label", `${j.name}, FNA persons ${fmtPct(j.change_pct)} from ${fmtMonth(axis.baseline)} to ${fmtMonth(j.latest_month)}`
    + (isLink ? "; opens the state's page" : "; FNA state totals only"));
  return el;
}

export function tileGrid({ jurisdictions, national, axis, yDomain, fill, tokens, onPick, tipHtml, onTip, offTip, uniformStatus }) {
  const grid = document.createElement("div");
  grid.className = "tiles";
  for (const j of jurisdictions) {
    const abbr = POSTAL[j.state_fips];
    const [row, col] = TILE[abbr];
    const el = tileElement(j, axis, { onPick, tipHtml, onTip, offTip });
    const bg = fill(j.change_pct);
    el.style.gridRow = String(row + 1);
    el.style.gridColumn = String(col + 1);
    el.style.background = bg;
    el.style.color = textOn(bg);
    const head = document.createElement("span");
    head.className = "tile-head";
    const name = document.createElement("strong");
    name.textContent = abbr;
    head.append(name, marks(j, uniformStatus));
    const val = document.createElement("span");
    val.className = "tile-value";
    val.textContent = fmtPct(j.change_pct);
    const spark = document.createElement("span");
    spark.className = "tile-spark";
    spark.append(sparkline({ j, national, axis, yDomain, width: 64, height: 26, tokens, onFill: true }));
    el.append(head, val, spark);
    grid.append(el);
  }
  return grid;
}

/** The same sparklines as a list, sorted by the change to the latest month. */
export function rankedList({ jurisdictions, national, axis, yDomain, fill, tokens, onPick, tipHtml, onTip, offTip, uniformStatus }) {
  const list = document.createElement("ol");
  list.className = "ranked";
  const sorted = [...jurisdictions].sort((a, b) => d3.ascending(a.change_pct, b.change_pct));
  for (const j of sorted) {
    const li = document.createElement("li");
    const el = tileElement(j, axis, { onPick, tipHtml, onTip, offTip });
    el.className = j.has_panel_series ? "rank-row" : "rank-row no-page";
    const sw = document.createElement("span");
    sw.className = "rank-swatch";
    sw.style.background = fill(j.change_pct);
    const name = document.createElement("span");
    name.className = "rank-name";
    name.textContent = j.name;
    const spark = document.createElement("span");
    spark.className = "rank-spark";
    spark.append(sparkline({ j, national, axis, yDomain, width: 120, height: 24, tokens }));
    const val = document.createElement("span");
    val.className = "rank-value";
    val.textContent = fmtPct(j.change_pct);
    const m = marks(j, uniformStatus);
    el.append(sw, name, spark, val, m);
    li.append(el);
    list.append(li);
  }
  return list;
}
