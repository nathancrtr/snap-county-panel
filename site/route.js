// The page's addresses (docs/site/design.md, *Addresses*): which view an
// address names, and on the notes page which state's notes. These functions read no page and
// no file, so tests/test_site_route.py runs them under Node.
import { reportPrefill } from "./report.js";

// Old addresses keep working: a section of the old state page leads to its place on the new
// one, an extra panel to the page that now holds it, and the known-issues page to the notes.
const OLD_STATE_SECTIONS = { path: "chart", ages: "chart", units: "rows", table: "rows", map: "map", downloads: "months", flags: "months" };
const OLD_UNIT_SECTIONS = { path: "chart", downloads: "use", flags: "months" };
const PANEL_IDS = /^(la|ca|nc)_[a-z_]+$/;
const STATE = /^[a-z]{2}$/;

/** The view an address names: `hash` is the address's part from "#" (location.hash). Throws
 * for an address that names no view, and for a malformed escape in it (#/state/%E0); the page
 * draws Not found for either. */
export function parse(hash) {
  const raw = decodeURIComponent(hash.slice(1)) || "/";
  const [path, q = ""] = raw.split("?");
  const parts = path.split("/").filter(Boolean);
  const params = new URLSearchParams(q);
  const chart = params.get("chart");
  const measure = /^[a-z_]+$/.test(params.get("measure") ?? "") ? params.get("measure") : null;
  const st = STATE.test(parts[1] ?? "") ? parts[1] : null;
  // A state's notes have an address of their own; the page of every state is #/notes.
  if (parts[0] === "notes" && (parts.length === 1 || (parts.length === 2 && st))) {
    return { view: "notes", path: st ? `/notes/${st}` : "/notes", state: st, anchor: chart };
  }
  // The known-issues page's address leads to the state's notes, or, for a state with none, to
  // the page of every state, as it did when every state was on one page.
  if (parts[0] === "known-issues" && parts.length === 1) {
    const s = params.get("state");
    const known = STATE.test(s ?? "") ? s : null;
    return { view: "notes", path: known ? `/notes/${known}` : "/notes", state: known, lenient: true, anchor: null };
  }
  if (parts[0] === "report" && parts.length === 1) return { view: "report", path: "/report", prefill: reportPrefill(params) };
  if (parts[0] === "state" && st && parts[2] === "flows" && parts.length === 3) return { view: "flows", st, path: `/state/${st}/flows`, anchor: chart };
  // The old router opened a state's page whatever followed its code, and a row's page whatever
  // followed its id (#/state/oh/extra, #/unit/oh/hamilton/extra); those keep opening.
  if (parts[0] === "state" && st) {
    if (chart && (PANEL_IDS.test(chart) || chart === "mechanism")) {
      return { view: "flows", st, path: `/state/${st}/flows`, anchor: chart === "mechanism" ? null : chart };
    }
    return { view: "state", st, path: `/state/${st}`, measure, anchor: chart ? OLD_STATE_SECTIONS[chart] ?? chart : null };
  }
  if (parts[0] === "unit" && st && /^[A-Za-z0-9_.-]+$/.test(parts[2] ?? "") && !/^\.+$/.test(parts[2])) {
    return { view: "unit", st, id: parts[2], path: `/unit/${st}/${parts[2]}`, measure, anchor: chart ? OLD_UNIT_SECTIONS[chart] ?? chart : null };
  }
  if (!parts.length) return { view: "home", path: "/", anchor: chart };
  // Any other address (#/garbage, #/state/OH, #/report/x) names no page. The old router showed
  // the home page for these, under an address that was not the home page's.
  throw new Error(`no page at ${path}`);
}

/** A link's address from the hash form `parse` reads: "#/state/oh?chart=map" -> "/state/oh/?chart=map",
 * "#/" -> "/". Every page has a path of its own, with a trailing slash, since 2026-12-18. */
export function pathHref(hash) {
  const raw = hash.replace(/^#/, "") || "/";
  const i = raw.indexOf("?");
  const [p, q] = i < 0 ? [raw, ""] : [raw.slice(0, i), raw.slice(i)];
  const trimmed = p.replace(/\/+$/, "");
  return (trimmed ? `${trimmed}/` : "/") + q;
}

/** The address a location names, in the hash form `parse` reads, and where it moves to: an
 * address from before 2026-12-18 (#/state/oh, on any path) is its hash, `moved` the path it now
 * has; any other is the path and query (/state/oh/?chart=map -> #/state/oh?chart=map), `moved`
 * null. A fragment that names no page (#main) is not an address. */
export function address({ pathname, search, hash }) {
  if (/^#\//.test(hash ?? "")) return { address: hash, moved: pathHref(hash) };
  // A folder's index.html is the folder (/index.html, as /site/index.html redirects to, is /).
  return { address: `#${pathname.replace(/\/index\.html$/, "/").replace(/\/+$/, "") || "/"}${search ?? ""}`, moved: null };
}

/** Whether the HTML copy a document was served with answers the address now shown, both in the
 * form `address` gives: the same path, and no measure asked for, since the copy's figures are the
 * first measure's (index.html leaves the copy hidden for such an address too). */
export function copyAnswers(own, shown) {
  const [path, q = ""] = shown.split("?");
  return path === own.split("?")[0] && !new URLSearchParams(q).has("measure");
}

/** Which state's notes a notes address shows, from notes.json: the section of the state its
 * path names (`#/notes/az`), or, on an address of the page that once held every state's notes,
 * the section its anchor names or holds (`#/notes?chart=az`, `#/notes?chart=ca-ca_flows-1`,
 * `#/known-issues?state=az`). Null for the page of every state, which is also what a state's
 * address shows when its anchor is on that page (`#/notes/az?chart=terms`). A path naming a
 * state with no notes (`#/notes/ga`, `#/notes/zz`) throws: Not found. The known-issues address
 * (`lenient`) never did, and shows the page of every state. */
export function notesState(ctx, notes) {
  const sections = new Map(notes.states.map((n) => [n.anchor, n]));
  const onIndex = new Set(["every-state", "notes-index", "terms", ...notes.general.map((e) => e.id)]);
  const named = ctx.state ? sections.get(ctx.state) : null;
  if (ctx.state && !named && !ctx.lenient) throw new Error(`no notes for the state ${ctx.state}`);
  if (ctx.anchor && onIndex.has(ctx.anchor)) return null;
  if (ctx.state) return named ?? null;
  return ctx.anchor ? sections.get(ctx.anchor) ?? sections.get(ctx.anchor.split("-")[0]) ?? null : null;
}

/** The notes view an address shows, from notes.json: its `section` (as `notesState`, null for
 * the page of every state), the `path` that view has, which is the one its own address gives
 * (`/notes/az` for Arizona's notes reached at `#/notes?chart=az`), so moving between the page of
 * every state and a state's notes always counts as a new view, and the `anchor` to scroll to:
 * none where the anchor names the view itself (`#/notes?chart=az`), which opens at its top. */
export function notesView(ctx, notes) {
  const section = notesState(ctx, notes);
  return { section, path: section ? `/notes/${section.anchor}` : "/notes",
    anchor: section && ctx.anchor === section.anchor ? null : ctx.anchor };
}
