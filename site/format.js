// Formatting only. Every number the page prints is a field from data/site/;
// these functions turn it into text and do no arithmetic on it beyond rounding
// for display (docs/site/design.md, *Data contract*: the page computes nothing
// but pixel positions).
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";

const signed1 = d3.format("+.1f");
const int = d3.format(",d");
const ratio3 = d3.format(".3f");
const share1 = d3.format(".1%");
const MONTHS = ["January", "February", "March", "April", "May", "June", "July",
  "August", "September", "October", "November", "December"];

export const fmtPct = (v) => (v == null ? "" : `${signed1(v)}%`);
export const fmtPts = (v) => (v == null ? "" : `${signed1(v)} pts`);
export const fmtInt = (v) => (v == null ? "" : int(v));
export const fmtRatio = (v) => (v == null ? "" : ratio3(v));
export const fmtShare = (v) => (v == null ? "" : share1(v));
export const fmtTick = (v) => (v === 0 ? "0%" : `${d3.format("+")(v)}%`);

/** "2025-07" -> "July 2025". */
export const fmtMonth = (m) => (m ? `${MONTHS[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}` : "");
/** "2025-07" -> "Jul 2025". */
export const fmtMonthShort = (m) => (m ? `${MONTHS[+m.slice(5, 7) - 1].slice(0, 3)} ${m.slice(0, 4)}` : "");
/** "2026-10-23" -> "October 23, 2026". */
export const fmtDate = (d) => (d ? `${MONTHS[+d.slice(5, 7) - 1]} ${+d.slice(8, 10)}, ${d.slice(0, 4)}` : "");
/** "2025-07" -> the first instant of the month, UTC, for a time scale. */
export const monthDate = (m) => new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7) - 1, 1));
export const inAxis = (m, axis) => m >= axis.start && m <= axis.end;

const index = (m) => +m.slice(0, 4) * 12 + +m.slice(5, 7);

/** Months as runs: ["2025-01","2025-02","2025-04"] -> "Jan 2025 to Feb 2025, Apr 2025". */
export function fmtRuns(months) {
  const sorted = [...new Set(months)].sort();
  const runs = [];
  for (const m of sorted) {
    const last = runs[runs.length - 1];
    if (last && index(m) === index(last[1]) + 1) last[1] = m;
    else runs.push([m, m]);
  }
  return runs.map(([a, b]) => (a === b ? fmtMonthShort(a) : `${fmtMonthShort(a)} to ${fmtMonthShort(b)}`)).join(", ");
}
