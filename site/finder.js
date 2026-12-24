// The home page's finder (docs/site/design.md, *The finder*): which places a typed name could be.
// The names are data/site/finder/index.json's, `[name, state FIPS, [answer ids], lead]`, and the
// answers themselves finder/<state FIPS>.json's, loaded for the state chosen. No DOM and no
// imports, so Node runs it in the tests.

/** A name as it is compared: no accents, case or points, and "Saint" as its short form. */
export const plain = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
  .replace(/[.'’]/g, "").replace(/[^a-z0-9]+/g, " ").replace(/\bsaint\b/g, "st").trim();

/** The index's entries, each with the words it is searched by: its name, its name without the
 * word for its kind ("Redwood County", and the Census's "St. Louis city"), and its state's. */
export const prepare = (index) => index.entries.map((e) => ({ entry: e, name: plain(e[0]), short: plain(e[0].replace(/ (County|Parish|city)$/, "")),
  state: plain(index.states[e[1]]), postal: plain(index.postal[e[1]]) }));

/** The entries a typed name could be, best first: the name itself, then the name less the word for
 * its kind, then a name that begins with it, then one with a word that does, then one whose words
 * and state's (its name or postal code) hold every word typed. A state comes before the places
 * named like it, and a city before the counties. */
export function matches(prepared, typed, limit = 8) {
  const q = plain(typed);
  if (!q) return [];
  const found = [];
  for (const p of prepared) {
    const [, , ids, lead] = p.entry;
    const isState = ids[0] === "state";
    const whole = `${p.name} ${p.state} ${p.postal}`;
    let rank = p.name === q || (isState && p.postal === q) ? 0 : p.short === q ? 0.2
      : p.name.startsWith(q) || whole.startsWith(q) ? 1 : ` ${p.name}`.includes(` ${q}`) ? 2
        : q.split(" ").every((w) => ` ${whole}`.includes(` ${w}`)) ? 3 : null;
    if (rank == null) continue;
    if (rank < 2 && isState) rank -= p.name === p.state ? 0.7 : 0.6;
    else if (rank < 2 && lead != null) rank -= 0.5;
    found.push([rank, p]);
  }
  found.sort(([a, p], [b, q2]) => a - b || p.name.length - q2.name.length || p.name.localeCompare(q2.name) || p.state.localeCompare(q2.state));
  return found.slice(0, limit).map(([, p]) => p.entry);
}

/** The entry of a name in a state, or null. */
export const entryOf = (index, name, fips) => index.entries.find((e) => e[0] === name && e[1] === fips) ?? null;

/** An entry's answers from its state's file, as the page prints them: the sentence that leads
 * them (a city's, naming its county), each place's own, and, where every one of them has the same
 * qualification and source, those once at the end. */
export function answersOf(file, ids, lead) {
  const answers = ids.map((id) => ({ id, ...file.answers[id] }));
  const [first] = answers;
  const same = (keys) => answers.length > 1 && answers.every((a) => keys.every((k) => a[k] === first[k]));
  const note = same(["note"]) ? first.note : null;
  const source = same(["source", "archived", "path"]) ? { source: first.source, archived: first.archived, path: first.path } : null;
  return {
    lead: lead == null ? null : file.leads[lead],
    answers: answers.map((a) => ({ ...a, note: note ? null : a.note, source: source ? null : a.source })),
    note, source,
  };
}

/** What an answer prints, in order: "For example" over the page's own example, the lead, then each
 * place's name, words, the button to its page and its source, then what they share. */
export function partsOf(file, ids, lead, isExample = false) {
  const a = answersOf(file, ids, lead);
  const source = (x) => (x?.source ? { part: "source", source: x.source, archived: x.archived, path: x.path } : null);
  return [
    isExample ? { part: "lead", text: "For example" } : null,
    a.lead ? { part: "lead", text: a.lead } : null,
    ...a.answers.flatMap((x) => [
      { part: "name", text: x.id === "state" ? x.name : `${x.name}, ${file.name}` },
      { part: "text", text: x.text, strong: x.strong, note: x.note },
      x.href ? { part: "more", href: x.href, text: x.link } : null,
      source(x)]),
    a.note ? { part: "text", text: a.note } : null,
    source(a.source),
  ].filter(Boolean);
}

/** What choosing a state on the home page's map does: open its page (`href`), or, for a state with
 * none, answer it in place as its name typed does (`entry`, an entry of the index). */
export const mapChoice = (index, fips) => (index.map[fips].href ? { href: index.map[fips].href } : { entry: [index.states[fips], fips, ["state"], null] });

/** The one page that answers an entry of the index, from its state's file, and what the page says
 * first to a reader who searched for something else ("Detroit is in Wayne County"): { href, lead }.
 * Null for an entry with more than one page (Albany, Oregon) or with none (a county of a state with
 * no county counts), which the finder answers itself. */
export function pageOf(file, [, , ids, lead]) {
  const [href, ...others] = new Set(ids.map((id) => file.answers[id].href ?? null));
  return href && !others.length ? { href, lead: lead == null ? null : file.leads[lead] } : null;
}
