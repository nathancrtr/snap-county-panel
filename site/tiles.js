// The home page's tile map of the 51 (docs/site/design.md, *The home page*): each state a
// tile in the familiar grid, carrying its abbreviation and a sparkline of FNA's count,
// filled by the change in FNA's count over twelve months; a state with county data is in
// bold and opens its page.
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";
import { sparkline } from "./charts.js";
import { fmtPct } from "./format.js";

export const POSTAL = {
  "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
  "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
  "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
  "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
  "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
  "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY",
};

// [row, column] in the familiar state grid.
const TILE = {
  AK: [0, 0], ME: [0, 10],
  VT: [1, 9], NH: [1, 10],
  WA: [2, 0], ID: [2, 1], MT: [2, 2], ND: [2, 3], MN: [2, 4], IL: [2, 5], WI: [2, 6], MI: [2, 7], NY: [2, 8], RI: [2, 9], MA: [2, 10],
  OR: [3, 0], NV: [3, 1], WY: [3, 2], SD: [3, 3], IA: [3, 4], IN: [3, 5], OH: [3, 6], PA: [3, 7], NJ: [3, 8], CT: [3, 9],
  CA: [4, 0], UT: [4, 1], CO: [4, 2], NE: [4, 3], MO: [4, 4], KY: [4, 5], WV: [4, 6], VA: [4, 7], MD: [4, 8], DE: [4, 9],
  AZ: [5, 1], NM: [5, 2], KS: [5, 3], AR: [5, 4], TN: [5, 5], NC: [5, 6], SC: [5, 7], DC: [5, 8],
  OK: [6, 3], LA: [6, 4], MS: [6, 5], AL: [6, 6], GA: [6, 7],
  HI: [7, 0], TX: [7, 3], FL: [7, 8],
};

/** Ink that reads on a fill: white or black, whichever has the higher contrast with it (WCAG's
 * ratio), which is 4.58 to 1 or more on any fill. */
function textOn(fill) {
  const { r, g, b } = d3.rgb(fill);
  const lin = (v) => { const c = v / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const lum = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  return 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.05 ? "#ffffff" : "#000000";
}

/**
 * states: the home table's rows. sparks: state FIPS -> FNA's counts over the sparkline's months.
 * fill: the change's color scale. hrefOf(row): the state's page, or null for a state with no page.
 */
export function tileGrid({ states, sparks, fill, tokens, hrefOf }) {
  const grid = document.createElement("div");
  grid.className = "tiles";
  for (const s of states) {
    const abbr = POSTAL[s.state_fips];
    const [row, col] = TILE[abbr];
    const href = hrefOf(s);
    const el = document.createElement(href ? "a" : "div");
    if (href) el.href = href;
    el.className = `tile${s.source_id ? " has-county" : ""}`;
    const c12 = s.fna.change_12_pct;
    const bg = c12 == null ? tokens.surface : fill(c12);
    el.style.gridRow = String(row + 1);
    el.style.gridColumn = String(col + 1);
    el.style.background = bg;
    el.style.color = textOn(bg);
    // The change and the months it runs between, as the data labels them.
    const said = [fmtPct(c12), c12 == null ? null : s.fna.change_12_label].filter(Boolean).join(", ");
    el.setAttribute("aria-label", `${s.name}, ${said}`);
    el.title = `${s.name}: ${said}`;
    const head = document.createElement("span");
    head.className = "tile-head";
    const name = document.createElement("strong");
    name.textContent = abbr;
    head.append(name);
    const spark = document.createElement("span");
    spark.className = "tile-spark";
    spark.append(sparkline(sparks.get(s.state_fips) ?? [], { width: 64, height: 26, color: tokens.orange }));
    el.append(head, spark);
    grid.append(el);
  }
  return grid;
}
