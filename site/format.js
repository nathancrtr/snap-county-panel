// Formatting only. Every number and sentence the page prints is a field of a file under
// data/site/ (docs/site/design.md, *Data contract*); these functions turn a value into
// text, rounding for display and nothing more.
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7.9.0/+esm";

const int = d3.format(",d");
const MONTHS = ["January", "February", "March", "April", "May", "June", "July",
  "August", "September", "October", "November", "December"];

/** A count with thousands separators; a dash for no count. */
export const fmtInt = (v) => (v == null ? "—" : int(v));

/** A change as a signed percent to one decimal, with a true minus sign; a dash for none. */
export function fmtPct(v, digits = 1) {
  if (v == null) return "—";
  const r = +v.toFixed(digits);
  if (r === 0) return `${(0).toFixed(digits)}%`;
  return `${r > 0 ? "+" : "−"}${Math.abs(r).toFixed(digits)}%`;
}

/** A share of residents, already in percent. */
export const fmtShare = (v) => (v == null ? "—" : `${v.toFixed(1)}%`);

/** "2025-07" -> "July 2025". */
export const fmtMonth = (m) => (m ? `${MONTHS[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}` : "");
/** "2025-07" -> "Jul 2025". */
export const fmtMonthShort = (m) => (m ? `${MONTHS[+m.slice(5, 7) - 1].slice(0, 3)} ${m.slice(0, 4)}` : "");
/** "2026-10-23" -> "October 23, 2026". */
export const fmtDate = (d) => (d ? `${MONTHS[+d.slice(5, 7) - 1]} ${+d.slice(8, 10)}, ${d.slice(0, 4)}` : "");
/** A file size in bytes, as "2.3 MB". */
export const fmtBytes = (b) => (b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`);

/** "2025-07" -> the first instant of the month, UTC, for a time scale. */
export const monthDate = (m) => new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7) - 1, 1));
/** Months counted from year zero, so two months can be compared or stepped. */
export const monthIndex = (m) => +m.slice(0, 4) * 12 + +m.slice(5, 7) - 1;
