// The report form's link, its email and its choices (docs/site/design.md, *Reporting a
// number*): the page has no server, so a report is an email the reader's own mail app sends.
// These functions only build strings and lists, so they import nothing and
// tests/test_site_report.py runs them under Node.

export const CONTACT = "nathan@snapcountypanel.org";

// The router's own patterns for a state and a unit id (app.js, parse).
const STATE = /^[a-z]{2}$/;
const UNIT = /^[A-Za-z0-9_.-]+$/;
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;
const MEASURE = /^[a-z_]+$/;

/** The form's county field and months for the chosen state. s: the state's own file, or null
 * where it has none; row: its row of the home table (national.json `home.states`). A state with
 * a page offers its file's rows, by name, and its file's months with FNA's; a state whose
 * counties are in the download with no page (Georgia) the row's `report` list, months and note;
 * a state with FNA's totals only no rows, FNA's months, and says so. -> {units, hint, months} */
export function reportChoices(s, row) {
  const fna = row.months.map((r) => r.month);
  if (s) {
    const units = [...s.units].sort((a, b) => (a.name ?? a.source_unit_id).localeCompare(b.name ?? b.source_unit_id));
    return { units, hint: "", months: [...Object.values(s.series).flatMap((x) => x.months.map((r) => r.month)), ...fna] };
  }
  if (row.report) return { units: row.report.units, hint: row.report.note, months: [...fna, ...row.report.months] };
  return { units: [], hint: `The site has FNA's statewide count for ${row.name} only, with no county or office counts.`, months: fna };
}

/** The form's address with the view's choices: {state: "il", unit: "010", month: "2026-06",
 * measure: "persons"} -> "/report/?state=il&unit=010&month=2026-06&measure=persons". A
 * unit is the part of its id after the colon, as in the unit page's address. */
export function reportHash({ state, unit, month, measure } = {}) {
  const q = [["state", state], ["unit", state ? unit : null], ["month", month], ["measure", measure]]
    .filter(([, v]) => v != null && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`);
  return `/report/${q.length ? `?${q.join("&")}` : ""}`;
}

/** reportHash's inverse, from the query's URLSearchParams; a value that does not have
 * the shape of its kind is dropped, so a hand-edited address prefills nothing wrong. */
export function reportPrefill(params) {
  const pick = (k, re) => {
    const v = params.get(k);
    return v != null && re.test(v) && !/^\.+$/.test(v) ? v : null;
  };
  const state = pick("state", STATE);
  return { state, unit: state ? pick("unit", UNIT) : null, month: pick("month", MONTH), measure: pick("measure", MEASURE) };
}

/** The email's subject and body. state, unit, month and measure are each {label, id} or
 * null: the label as the page prints it, the id as the panel keys it, so the reader reads
 * the one and the reply can look up the other. page is the address of the view the
 * report is about and build the panel's hash the reader's page was built from. */
export function reportMessage({ state, unit, month, measure, text, page, build }) {
  const picked = [state, unit, measure, month].filter(Boolean).map((x) => x.label);
  const subject = `SNAP County Panel, possible error${picked.length ? `: ${picked.join(", ")}` : ""}`;
  const line = (name, x, otherwise) => `${name}: ${x ? (x.id && x.id !== x.label ? `${x.label} (${x.id})` : x.label) : otherwise}`;
  const where = [page ? `Page: ${page}` : null, build ? `Build: ${build}` : null].filter(Boolean);
  const body = [
    line("State", state, "not chosen"),
    line("County or office", unit, state ? "the state as a whole" : "not chosen"),
    line("Month", month, "not one month, or not sure"),
    line("Measure", measure, "something else, or not sure"),
    "",
    "What looks wrong:",
    (text ?? "").trim(),
    ...(where.length ? ["", ...where] : []),
  ].join("\n");
  return { subject, body };
}

// encodeURIComponent throws on a lone surrogate, which a paste can carry.
const wellFormed = (s) => (typeof s.toWellFormed === "function" ? s.toWellFormed() : s);
const enc = (s) => encodeURIComponent(wellFormed(String(s)));

/** A mailto URL as RFC 6068 has it: every field percent-encoded (a space is %20, never +)
 * and every line break CRLF, %0D%0A. */
export function mailtoURL(to, { subject, body }) {
  return `mailto:${to}?subject=${enc(subject)}&body=${enc(String(body).replace(/\r?\n/g, "\r\n"))}`;
}
