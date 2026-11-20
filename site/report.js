// The report form's link and its email (docs/site/design.md, *Reporting a number*): the
// page has no server, so a report is an email the reader's own mail app sends. These
// functions only build strings, so they import nothing and tests/test_site_report.py runs
// them under Node.

export const CONTACT = "hi@nthncrtr.com";

// The router's own patterns for a state and a unit id (app.js, parse).
const STATE = /^[a-z]{2}$/;
const UNIT = /^[A-Za-z0-9_.-]+$/;
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;
const MEASURE = /^[a-z_]+$/;

/** The form's address with the view's choices: {state: "il", unit: "010", month: "2026-06",
 * measure: "persons"} -> "#/report?state=il&unit=010&month=2026-06&measure=persons". A
 * unit is the part of its id after the colon, as in the unit page's address. */
export function reportHash({ state, unit, month, measure } = {}) {
  const q = [["state", state], ["unit", state ? unit : null], ["month", month], ["measure", measure]]
    .filter(([, v]) => v != null && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`);
  return `#/report${q.length ? `?${q.join("&")}` : ""}`;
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
  const subject = `SNAP county panel, possible error${picked.length ? `: ${picked.join(", ")}` : ""}`;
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
