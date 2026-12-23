"""The home page's finder: what a reader who types a place is told, before opening its page.

Two kinds of file (docs/site/design.md, *The finder*):

- `finder/index.json`, every name a reader can type: `states`, FIPS code to name, and
  `entries`, each `[name, state FIPS, [answer ids], lead]`. `lead` is null, or the number of the
  sentence in the state's file that says how what was typed relates to what is answered. `map` has
  each state's words on the home page's map, and the page a click on it opens.
- `finder/<state FIPS>.json`, a state's answers by id, its leads, and each answer's outline on
  the map. The page reads the one state it needs.

An answer is a count and its month, one qualification at most, and the source. The count's
sentence, the doubt and the people left out are the place's own page's (`pages.build_unit_page`,
`answer`), so the two cannot differ. Where several qualifications are true the first of these is
printed: the figure is in doubt; people of this county are in another row; the count covers more
than one county, or one of two offices serving it; the state counts some people in no county. The place's page has the rest.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

import polars as pl

from snap_panel.crosswalk.cities import City
from snap_panel.crosswalk.states import POSTAL_FIPS
from snap_panel.site.pages import PageError, checked
from snap_panel.site.words import count, date_name, flag_phrase, month_name

DC = "11"
STATE = "state"  # the id of a state's own answer in its file
MAJOR_PART = 0.05  # a county with less than this share of a city's people is not named; the city is "mostly in" the rest
NOTE_WORDS = 40  # the longest a qualification may be
FNA_SOURCE = "From the state tables of USDA's Food and Nutrition Administration (FNA)."


def _series(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else f"{xs[0]} and {xs[1]}" if len(xs) == 2 else f"{', '.join(xs[:-1])}, and {xs[-1]}"


def county_series(names: list[str]) -> str:
    """"Wayne County"; "Jackson, Clay, and Platte Counties"; names of other kinds in full."""
    if len(names) > 1:
        for kind, many in ((" County", "Counties"), (" Parish", "Parishes")):
            if all(n.endswith(kind) for n in names):
                return f"{_series([n[: -len(kind)] for n in names])} {many}"
    return _series(names)


def _answer(name: str, text: str, strong: list[str], note: str | None, source: str | None, *, href: str | None = None,
            link: str | None = None, path: str | None = None) -> dict:
    """One answer. `strong`: the figures in `text` the page sets in bold, each where it first stands.
    `link`: what the button to its page (`href`) says, which names the page it opens."""
    lost = [s for s in strong if s not in text]
    if lost:
        raise PageError(f"{name}: {lost} is not in {text!r}")
    if note and len(note.split()) > NOTE_WORDS:
        raise PageError(f"{name}: a finder's qualification is over {NOTE_WORDS} words: {note!r}")
    return {"name": name, "text": text, "strong": strong, "note": note, "source": source,
            "archived": f"Archived {date_name(path.split('/')[3])}." if path else None, "path": path, "href": href,
            "link": (link or f"Open {name}'s page") if href else None}


def place_answer(unit: dict, key: str) -> dict:
    """A place with a page: its page's own first sentence and one qualification."""
    page = unit["page"]
    block = page["by_measure"][page["opens_on"]]
    if block["headline"] is None:
        return _answer(page["title"], block["count_sentence"], [], None, page["source_sentence"], href=f"/unit/{unit['source_id']}/{key}/")
    a, h = block["answer"], block["headline"]
    note = a["doubt"] or (a["left_out"] if a["row_only"] else None) or (f"{page['label']}." if page["label"] else None) or a["left_out"]
    row = next(r for r in unit["months"] if r["month"] == h["month"] and r["measure"] == page["opens_on"])
    strong = [h["text"]] + ([f"{h['share']['pct']:.1f} percent"] if h["share"] else [])
    return _answer(page["title"], a["text"], strong, note, page["source_sentence"], href=f"/unit/{unit['source_id']}/{key}/", path=row["archive_path"])


def _by_fna(row: dict) -> str:
    """Whose count a state's FNA figure is, and that FNA will revise it where it will."""
    return "by FNA's first release for the month" if row["fna"]["first_release"] else "by FNA's count"


def state_answer(row: dict, doc: dict | None, doubt: bool) -> dict:
    """A state's own answer, from its row of the home table: its count, and what the site has below it."""
    value, name = count(row["value"]), row["name"]
    text = f"{value} {row['noun']} in {'the ' if row['state_fips'] == DC else ''}{name} received SNAP in {month_name(row['month'])}"
    if doc is not None:
        note = f"{flag_phrase('doubtful_value')}." if doubt else f"This site has counts for its {row['county_data']}."
        return _answer(name, f"{text}.", [value], note, doc["page"]["row_source"], href=f"/state/{row['source_id']}/",
                       link=f"See {name}'s {row['county_data']}")
    text += f", {_by_fna(row)}."
    note = ("It has no counties." if row["state_fips"] == DC else f"The download has counts of households for its {len(row['report']['units'])} counties, which have no pages yet." if row.get("report")
            else "This site has no county counts for it.")
    return _answer(name, text, [value], note, FNA_SOURCE)


def on_the_map(a: dict) -> dict:
    """What the home page's map says over a state (the finder's own answer for it) and the page a
    click opens, null where the state has none and the click answers on the home page."""
    return {"text": f"{a['text']} {a['note']}", "href": a["href"]}


def download_answers(panel: pl.DataFrame, st: str, state: str, county_names: dict[str, str], archive_paths: dict[str, list[str]],
                     source: str) -> dict[str, tuple[str, dict]]:
    """county FIPS -> (id, answer) for a state in the download with no page (Georgia, households
    only), each county's latest count: the state's report counts no people."""
    rows = panel.filter((pl.col("source_id") == st) & pl.col("county_fips").is_not_null() & (pl.col("measure") == "households")
                        & pl.col("value").is_not_null()).sort("month").group_by("county_fips").last().sort("county_fips")
    out = {}
    for r in rows.iter_rows(named=True):
        name, value = county_names[r["county_fips"]], count(r["value"])
        path = next((p for p in archive_paths.get(r["raw_sha256"], ()) if p.startswith(f"data/raw/{st}/{r['vintage']}/")), None)
        doubt = "doubtful_value" in r["flags"]
        out[r["county_fips"]] = r["source_unit_id"], _answer(name, f"{value} households in {name} received SNAP in {month_name(r['month'])}.", [value],
                                        f"{flag_phrase('doubtful_value')}." if doubt else f"{state}'s report counts households and not people.",
                                        source, path=path)
    return out


def no_count_answer(county: str, why: str, state_row: dict) -> dict:
    """A county the site has no count for: that, why, and the state's count."""
    value = count(state_row["value"])
    return _answer(county, f"This site has no monthly count for {county}. {why}", [],
                   f"Statewide, {value} people received SNAP in {month_name(state_row['month'])}, {_by_fna(state_row)}.", FNA_SOURCE)


class _State:
    """One state's answers and leads as they are gathered."""

    def __init__(self, fips: str, name: str):
        self.fips, self.name = fips, name
        self.answers: dict[str, dict] = {}
        self.leads: list[str] = []
        self.covers: dict[str, list[str]] = defaultdict(list)  # county FIPS -> the ids that answer for it
        self.county_name: dict[str, str] = {}
        self.whole: set[str] = set()  # the ids that are one whole county's count
        self.offices = False
        self.entries: list[list] = []

    def answer_county(self, fips: str, uid: str, answer: dict) -> None:
        """One county's own answer, in a state with no page."""
        self.answers[uid], self.covers[fips], self.county_name[fips] = answer, [uid], answer["name"]
        self.enter(answer["name"], [uid])

    def enter(self, name: str, ids: list[str], lead: str | None = None) -> None:
        number = None
        if lead:
            if lead not in self.leads:
                self.leads.append(lead)
            number = self.leads.index(lead)
        self.entries.append([name, self.fips, ids, number])


def _kind_word(names: list[str]) -> str:
    """What the places a city is in are called: "county", "parish", "region"."""
    word = names[0].rsplit(" ", 1)[-1].lower()
    return word if word in ("county", "parish", "region", "borough") else "place"


def city_lead(s: _State, name: str, city: City, names: list[str], ids: list[str], mostly: bool) -> str:
    where = county_series([f"the {n}" if n.endswith(" Region") else n for n in names])
    if city.whole_county:
        return f"{name} covers all of {where}, {s.name}."
    lead = f"{name} is {'mostly ' if mostly else ''}in {where}, {s.name}."
    if not all(i in s.whole for i in ids):
        if s.offices:
            lead += f" {s.name} counts by office, and {'this office serves' if len(ids) == 1 else 'these offices serve'} {'it' if len(names) == 1 else 'them'}."
        return lead
    kind = _kind_word(names)
    return lead + (f" This count is for the whole {kind}." if len(ids) == 1 else f" Each count is for a whole {kind}.")


def _add_cities(s: _State, cities: list[City], short: dict[str, str]) -> None:
    mine = [c for c in cities if c.state_fips == s.fips]
    twice = {n for n, k in Counter(c.name for c in mine).items() if k > 1}
    for c in mine:
        name = short.get(c.name, c.name)
        kept = [f for f, n in c.parts if n / c.population >= MAJOR_PART]
        absent = [f for f in kept if not s.covers.get(f)]
        if absent:
            raise PageError(f"{name}, {s.name}: no answer covers its counties {absent}")
        ids = list(dict.fromkeys(i for f in kept for i in s.covers[f]))
        names = [s.county_name[f] for f in kept]
        # An independent city is a county to the Census, and is found by that name: Salem city, Virginia.
        if c.whole_county and s.county_name[c.whole_county].casefold() == f"{name} city".casefold():
            continue
        # A place that is the city by another name answers for itself: Baltimore city, New York City.
        if len(ids) == 1 and s.answers[ids[0]]["name"].casefold() in {name.casefold(), f"{name} city".casefold(), f"city of {name}".casefold()}:
            continue
        s.enter(f"{name} ({names[0]})" if c.name in twice else name, ids, city_lead(s, name, c, names, ids, len(kept) < len(c.parts)))


def _add_members(s: _State, units: list[dict]) -> None:
    """The counties that have no count of their own, by name: one an office serves or a row combines with others."""
    for fips, ids in sorted(s.covers.items()):
        if any(i in s.whole for i in ids):
            continue
        name = s.county_name[fips]
        if s.offices:
            titles = [s.answers[i]["name"] for i in ids]
            lead = f"{name} is served by {_series(titles)}." + (" Neither count is the county's alone." if len(ids) == 2 else "")
        else:
            others = [m["name"] for u in units if u["source_unit_id"] == ids[0] for m in u["member_counties"] if m["fips"] != fips]
            lead = f"{name} is counted together with {county_series(others)}."
        if s.answers[ids[0]]["name"] != name:
            s.enter(name, ids, lead)


def build_finder(*, home: dict, state_docs: dict[str, dict], unit_docs: dict[str, dict], state_fips: dict[str, str], no_page: dict[str, str],
                 panel: pl.DataFrame, county_names: dict[str, str], archive_paths: dict[str, list[str]], cities: list[City],
                 config: dict[str, Any], outlines: dict[str, dict], built_from: dict) -> dict[str, dict]:
    """Every file of the finder, by its path. home: national.json's home block. unit_docs:
    `units/<st>/<key>.json` -> the file. state_fips: source -> FIPS of the states with a page;
    no_page: FIPS -> source of those in the download alone. config: docs/site/finder.yaml.
    outlines: us-places.json (site/us_map.py)."""
    rows = {r["state_fips"]: r for r in home["states"]}
    source_of = {f: st for st, f in state_fips.items()}
    reasons = config["no_counts"]
    bare = set(rows) - set(source_of) - set(no_page) - {DC}
    if set(reasons) != bare:
        raise PageError(f"finder.yaml no_counts: no reason for {sorted(bare - set(reasons))}, and one for {sorted(set(reasons) - bare)}, "
                        "which have county rows or are no state")
    # Rows that are no place and are found by name all the same (a tribe's caseload).
    apart = set(config["counted_apart"])
    if wrong := sorted(apart - {u["source_unit_id"] for u in unit_docs.values() if not u["is_place"]}):
        raise PageError(f"finder.yaml counted_apart: {wrong} are not rows counted apart from any place")
    units: dict[str, list[tuple[str, dict]]] = defaultdict(list)
    for rel, u in unit_docs.items():
        if u["is_place"] or u["source_unit_id"] in apart:
            units[u["source_id"]].append((rel.rsplit("/", 1)[-1].removesuffix(".json"), u))
    by_state: dict[str, list[str]] = defaultdict(list)
    for f in county_names:
        by_state[f[:2]].append(f)

    # A state's flags on its page are all its counties'. Its total is in doubt only where the state's
    # own total says so: Minnesota's cases moved between five counties, and its total is sound.
    totals_in_doubt = set(panel.filter(pl.col("flags").list.contains("state_total") & pl.col("flags").list.contains("doubtful_value"))
                          .select("source_id", "month", "measure").iter_rows())

    files, entries, used = {}, [], set()
    for fips, row in sorted(rows.items()):
        s = _State(fips, row["name"])
        st = source_of.get(fips)
        doc = state_docs.get(st) if st else None
        doubt = (st, row["month"], row["measure"]) in totals_in_doubt
        s.answers[STATE] = state_answer(row, doc, doubt)
        s.enter(row["name"], [STATE])
        if st:
            s.offices = doc["page"]["row_words"]["one"] == "office"
            for key, u in sorted(units[st], key=lambda x: x[1]["page"]["title"]):
                uid = u["source_unit_id"]
                s.answers[uid] = place_answer(u, key)
                s.enter(s.answers[uid]["name"], [uid])
                if uid in apart:
                    continue
                members = u["member_counties"] or [{"fips": u["county_fips"], "name": u["county_name"]}]
                for m in members:
                    s.covers[m["fips"]].append(uid)
                    s.county_name[m["fips"]] = m["name"]
                if len(members) == 1:
                    s.whole.add(uid)
            shared = {i for ids in s.covers.values() if len(ids) > 1 for i in ids}
            s.whole -= shared
            _add_members(s, [u for _, u in units[st] if u["is_place"]])
        elif fips in no_page:
            for f, (i, a) in download_answers(panel, no_page[fips], row["name"], county_names, archive_paths,
                                                   config["download_sources"][no_page[fips]]).items():
                s.answer_county(f, i, a)
                s.whole.add(i)
        elif fips in reasons:
            for f in sorted(by_state[fips]):
                s.answer_county(f, f, no_count_answer(county_names[f], reasons[fips], row))
        else:  # the District of Columbia, a state and a city at once
            s.covers["11001"], s.county_name["11001"] = [STATE], row["name"]
        if fips == DC:
            s.enter("Washington", [STATE])
        else:
            _add_cities(s, cities, config["short_names"])
        used |= {c.name for c in cities if c.state_fips == fips}
        for p in config["places"]:
            if p["county"][:2] == fips:
                if p["county"] not in s.covers:
                    raise PageError(f"finder.yaml places: no answer covers {p['name']}'s county {p['county']}")
                ids = s.covers[p["county"]]
                s.enter(p["name"], ids, p.get("text") or f"{p['name']} is in {s.answers[ids[0]]['name'] if len(ids) == 1 else s.county_name[p['county']]}, {s.name}.")
        doc_out = checked({"name": s.name, "answers": s.answers, "leads": s.leads}, f"finder/{fips}.json")
        absent = [i for i in s.answers if i != STATE and i not in apart and i not in outlines]
        if absent:
            raise PageError(f"finder/{fips}.json: no outline on the home page's map for {absent[:5]}; run `snap-panel site geo`")
        for i, a in s.answers.items():
            if i != STATE and i not in apart:
                a.update(outlines[i])
        files[f"finder/{fips}.json"] = doc_out
        entries += s.entries
    unused = sorted(set(config["short_names"]) - used)
    if unused:
        raise PageError(f"finder.yaml short_names: no city of the Census file is named {unused}")
    entries.sort(key=lambda e: (re.sub(r"^(The|City of) ", "", e[0]), e[1]))
    example, tries = config.get("example"), config.get("tries") or []
    if example and example["id"] not in files[f"finder/{example['state']}.json"]["answers"]:
        raise PageError(f"finder.yaml example: no answer {example['id']} in finder/{example['state']}.json")
    found = {(e[0], e[1]) for e in entries}
    for t in tries:
        if (t["name"], t["state"]) not in found:
            raise PageError(f"finder.yaml tries: the finder has no {t['name']} in state {t['state']}")
    files["finder/index.json"] = {"states": {f: r["name"] for f, r in sorted(rows.items())}, "entries": entries,
                                  "map": {f: on_the_map(files[f"finder/{f}.json"]["answers"]["state"]) for f in sorted(rows)},
                                  "postal": {f: p for p, f in POSTAL_FIPS.items() if f in rows}, "example": example,
                                  "tries": [[t["name"], t["state"]] for t in tries],
                                  "none": f"No place by that name. A town of fewer than {config['min_population']:,} people is found by its county.",
                                  "built_from": built_from}
    return files
