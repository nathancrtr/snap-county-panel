"""What the redesigned county and state pages say (docs/site/design.md, *A state* and *A county or
office*): the `screen` block of a county's or state's `page`. The page lays it out and writes
nothing. The count's own sentence, the change and its reasons, and the comparison with FNA come
from site/pages.py, so a figure is computed once and the finder and the page say the same.

- **A change** is a sentence where a place has one, and a table where it has two, July 2025 first.
  One that cannot be given is left out, and only where there is none does the page say why.
- **How a count was checked** is a table where there are two figures to compare, and a sentence
  where there is one.
- **The map's steps** (SHARE_EDGES) are the same on every state's page, and are defined here
  alone: a step is assigned from the share as the page prints it, to a tenth of a percent. A
  place with no share, or a count in doubt, has no step, and `unshaded` says why.

`strong` lists the figures in a sentence that the page sets in bold, as the finder's answers do.
"""

from __future__ import annotations

import re
from bisect import bisect_right

from snap_panel.panel import BASELINE_MONTH
from snap_panel.site.fna_county import difference, state_summary
from snap_panel.site.words import MEASURE_WORDS, WordsError, count, date_name, month_list, month_name, number_word, words_list

SHARE_EDGES = (5, 10, 15, 20)  # percent of residents
WHY_JULY = "This site compares every place with July 2025, the month a federal law tightened SNAP's work requirement."
FNA_NOTE = ("FNA is the Food and Nutrition Administration, the federal agency that oversees SNAP. It publishes state totals for every month, "
            "and county counts for January and July only.")
FNA_NAMED = "the federal Food and Nutrition Administration (FNA)"
PERCENTS = re.compile(r"\d[\d.,]*(?: to \d[\d.,]*)?(?: and \d[\d.,]*)? percent")
ONE_MONTH = re.compile(r"^(?P<month>\w+ \d{4}) has a one-month (?P<way>jump|dip)(?: in (?P<whose>.+)'s count that)? the source does not explain$")


def _people(n: int, measure: str) -> str:
    return f"{count(n)} {MEASURE_WORDS[measure]['one' if n == 1 else 'noun']}"


def _size(c: dict) -> str | None:
    """A change's size in words, or None where it rounds to nothing."""
    size = f"{abs(c['pct']):.1f}"
    return None if size == "0.0" else f"{size} percent"


def _by_july(chs: list[dict]) -> list[dict]:
    return sorted((c for c in chs if c["pct"] is not None), key=lambda c: c["from_month"] != BASELINE_MONTH)


def _from(c: dict, value: int, measure: str, noun: bool, doubted: str | None) -> str:
    said = _people(value, measure) if noun else count(value)
    return (f"from {said} in {month_name(c['from_month'])}" + ("" if c["from_month"] == BASELINE_MONTH else ", a year earlier")
            + (f", {doubted}" if doubted else ""))


def _moved(c: dict, value: int, measure: str, noun: bool, doubted: str | None = None) -> tuple[str, list[str]]:
    size = _size(c)
    way = f"{'up' if c['pct'] > 0 else 'down'} {size}" if size else "almost unchanged"
    return f"{way} {_from(c, value, measure, noun, doubted)}", [size] if size else []


def no_change(chs: list[dict], whose: str, state_name: str, one: str, first: str, shift: str | None) -> str:
    """Why no change is given, where none can be. `first`: the state's first month with a count.
    `shift`: what the state's notes say of a shift in its count (`no_change`, state-notes.yaml)."""
    c = next((c for c in chs if c["from_month"] == BASELINE_MONTH), chs[-1])
    kind, reason = c["reason_kind"], c["reason"]
    if kind == "break" and shift:
        return f"No change is given because {shift}"
    if kind == "missing" and first > c["from_month"] == BASELINE_MONTH:
        return f"No change is given yet because {state_name}'s first counts by {one} are for {month_name(first)}."
    if kind == "zero":
        return f"No change is given because the count was zero in {month_name(c['from_month'])}."
    m = ONE_MONTH.match(reason) if kind == "event" else None
    if m and m["month"] == month_name(BASELINE_MONTH):
        way = {"jump": "jumped", "dip": "dipped"}[m["way"]]
        return (f"No change is given because {m['whose'] or whose}'s count {way} for one month in {m['month']}, the month this site compares with, "
                f"and the state's report does not say why.")
    return f"No change is given because {words_list(list(dict.fromkeys(c['reason'] for c in chs)))}."


def _archived(path: str | None, day: str | None = None) -> dict | None:
    return {"text": f"Archived {date_name(day or path.split('/')[3])}", "path": path} if path else None


def _place_map(name: str, title: str, is_place: bool, one: str, many: str) -> dict:
    """The words of the small map that marks the place, and of the link under it to the state's page."""
    county = "county" if one == "office" else one
    return {"label": f"{name}'s {many}, with {title} marked." if is_place else f"{name}'s {many}.",
            "off": None if is_place else f"{title} is counted apart from any {county}, so it is not on the map.",
            "all": f"All of {name}'s {many}"}


def _against(name: str, measure: str, cmp: dict) -> dict:
    """The state's count and FNA's for the latest month both have, where no table gives them."""
    a, b = cmp["state_value"], cmp["fns_value"]
    noun = MEASURE_WORDS[measure]["noun"]
    if a == b:
        return {"text": f"In {month_name(cmp['month'])}, {name} and {FNA_NAMED} counted the same number of {noun}, {count(a)}.", "strong": ["the same number"]}
    off = f"{abs(100.0 * (a / b - 1.0)):.1f}"
    size = "less than 0.1 percent" if off == "0.0" else f"{off} percent"
    return {"text": f"In {month_name(cmp['month'])}, {name} counted {count(a)} {noun}, {size} {'above' if a > b else 'below'} the {count(b)} that "
                    f"{FNA_NAMED} gave{' in its first release' if cmp['first_release'] else ''}.", "strong": [size]}


def _short(cmp: dict) -> dict | None:
    return {"text": cmp["short"], "strong": PERCENTS.findall(cmp["short"])} if cmp.get("short") else None


def unit_screen(state_doc: dict, unit: dict, page: dict, check: dict, notes: dict, words: dict[str, str]) -> dict:
    """A county's, office's or tribe's `screen`. page: its `page` block as site/pages.py built it.
    check: its entry of `county_checks`. words: the state's words for its rows, `one` and `many`."""
    measure, name = page["opens_on"], page["state"]
    block = page["by_measure"][measure]
    head, answer = block["headline"], block["answer"] or {}
    own = {r["month"]: r for r in unit["months"] if r["measure"] == measure}
    out = {"text": block["count_sentence"], "strong": [], "qualification": answer.get("doubt") or answer.get("left_out"),
           "changes": None, "changes_table": None, "no_change": None, "why_july": None, "source": page["source_sentence"], "archived": None,
           # What the first view leaves out: whom the count leaves out, where the doubt took its place.
           "includes": " ".join(filter(None, [answer.get("left_out") if answer.get("doubt") else None, page["months_note"]])) or None}
    if head:
        out["strong"] = [head["text"]] + ([f"{head['share']['pct']:.1f} percent"] if head["share"] else [])
        last = own[head["month"]]
        out["archived"] = _archived(last["archive_path"])
        if out["archived"]:
            out["archived"] |= {"name": last["archive_path"].rsplit("/", 1)[-1], "sha256": last["raw_sha256"]}
        given = _by_july(head["changes"])
        state = {c["from_month"]: c for c in head["state_changes"]}
        doubted = {m for m, r in own.items() if "doubtful_value" in r["flags"]}
        if len(given) == 1:
            c = given[0]
            said, strong = _moved(c, own[c["from_month"]]["value"], measure, True,
                                  None if c["from_month"] not in doubted else "a figure also in doubt" if answer.get("doubt") else "a figure in doubt")
            text = f"{said[0].upper()}{said[1:]}."
            s = state.get(c["from_month"])
            if s and s["pct"] is not None:
                size = _size(s)
                text += f" Across {name}, the count " + (f"{'rose' if s['pct'] > 0 else 'fell'} {size}." if size else "was almost unchanged.")
            out["changes"] = {"text": text, "strong": strong}
        elif given:
            out["changes_table"] = {
                "caption": f"Change to {month_name(head['month'])}", "columns": [page["title"], name],
                "rows": [{"label": f"Since {month_name(c['from_month'])}",
                          "note": ("" if c["from_month"] == BASELINE_MONTH else "a year earlier, ") + _people(own[c["from_month"]]["value"], measure)
                                  + (", in doubt" if c["from_month"] in doubted else ""),
                          "text": c["text"], "state_text": (state.get(c["from_month"]) or {}).get("text")} for c in given],
                # A state's own change can be missing where its place's is not (New Jersey's July 2025).
                "note": " ".join(f"No change from {month_name(c['from_month'])} is given for {name}: {state[c['from_month']]['reason']}."
                                 for c in given if (state.get(c["from_month"]) or {}).get("reason")) or None}
        elif head["changes"]:
            first = min(r["month"] for r in state_doc["series"][measure]["months"] if r["state_value"] is not None)
            out["no_change"] = no_change(head["changes"], page["title"], name, words["one"], first, notes.get("no_change"))
        if any(c["from_month"] == BASELINE_MONTH for c in given):
            out["why_july"] = WHY_JULY
    out["map"] = _place_map(name, page["title"], unit["is_place"], words["one"], words["many"])
    # Less what the line under the title already says: the counties an office serves, and another
    # office where it names that too.
    out["facts"] = [f for f in page["facts"] if not (page["label"] and (f["label"] == "Counties" or f["text"] in page["label"]))]
    out["check"] = _unit_check(state_doc, page["title"], measure, check)
    return out


def _unit_check(state_doc: dict, title: str, measure: str, check: dict) -> dict:
    name = state_doc["name"]
    cmp = state_doc["page"]["by_measure"][measure]["comparison"] if measure in state_doc["page"]["by_measure"] else {"month": None}
    line = lambda label, note, a, b: {"label": label, "note": note, "state_value": a, "fna_value": b, "difference": difference(a, b)}  # noqa: E731
    rows = []
    if "fna_value" in check:
        m = check["month"]
        rows.append(line(f"{check['name'] or title}, {month_name(m)}", "FNA's latest usable count here", check["value"], check["fna_value"]))
        s = next((r for r in state_doc["series"]["persons"]["months"] if r["month"] == m), None)
        if s and s["state_value"] and s["fns_value"] and m != cmp["month"]:
            rows.append(line(f"All of {name}, {month_name(m)}", "the whole state in the same month", s["state_value"], s["fns_value"]))
    if cmp["month"]:
        rows.append(line(f"All of {name}, {month_name(cmp['month'])}", "FNA's latest state total" + (", to be revised" if cmp["first_release"] else ""),
                         cmp["state_value"], cmp["fns_value"]))
    table = len(rows) > 1
    return {
        "columns": [MEASURE_WORDS[measure]["label"], f"{name}'s count", "Federal count (FNA)", "Difference"] if table else None,
        "rows": rows if table else None,
        "sentence": _against(name, measure, cmp) if cmp["month"] and not table else None,
        # Of a figure in the table, what is known of a difference; without a table, why there is none.
        "note": check.get("note") if table else check.get("why"),
        "short": _short(cmp),
        "about_fna": FNA_NOTE if table else None,
    }


# --- the state's page --------------------------------------------------------------------------


def share_steps() -> list[dict]:
    """The map's steps, lightest first: the key's `label` and the `phrase` a sentence uses."""
    first, *rest = SHARE_EDGES
    return ([{"label": f"Under {first}%", "phrase": f"under {first} percent"}]
            + [{"label": f"{a} to {b}%", "phrase": f"{a} to {b} percent"} for a, b in zip(SHARE_EDGES, rest)]
            + [{"label": f"{SHARE_EDGES[-1]}% or more", "phrase": f"{SHARE_EDGES[-1]} percent or more"}])


def step_of(share_pct: float) -> int:
    return bisect_right(SHARE_EDGES, round(share_pct, 1))


def _unshared(rows: list[dict], info: dict[str, dict], month: str) -> list[str]:
    """Why some of `rows` have no share of residents, each reason once."""
    why, left = [], list(rows)
    for said, test in (("two offices serve the county", lambda r: bool(info[r["source_unit_id"]]["shares"])),
                       (f"there is no count for {month_name(month)}", lambda r: r["value"] is None),
                       ("another caseload holds many of the county's people", lambda r: True)):
        mine = [r for r in left if test(r)]
        left = [r for r in left if r not in mine]
        if mine:
            why.append(said)
    return why


def _table_note(places: list[dict], info: dict[str, dict], key: str | None, since: str, month: str, one: str, has_share: bool, apart: bool = False) -> str | None:
    """What the dashes in the county table mean, where it has any. `apart`: something is listed as counted apart, and has no share."""
    said = []
    if has_share and (bare := [r for r in places if r["share_pct"] is None]):
        said.append(f"No share is given where {words_list(_unshared(bare, info, month), 'or')}.")
    if key and any(r[key] is None for r in places):
        said.append(f"No change is given where the {one} has no complete count for {month_name(since)} or {month_name(month)}, or the two cannot be compared.")
    if has_share and apart:
        said.append(f"What is counted apart has no share, because it covers no one {'county' if one == 'office' else one}.")
    return " ".join(said) or None


def _share_map(state_name: str, page: dict, rows: list[dict], info: dict[str, dict], doubted: set[str], month: str, shapes: list[dict]) -> dict:
    """`shapes`: the state file's `combined`, the shapes several places share, which open no one page."""
    one, many = page["row_words"]["one"], page["row_words"]["many"]
    places = [r for r in rows if info[r["source_unit_id"]]["is_place"]]
    of = {r["source_unit_id"]: step_of(r["share_pct"]) for r in places if r["share_pct"] is not None and r["source_unit_id"] not in doubted}
    steps = []
    for i, s in enumerate(share_steps()):
        n = sum(1 for v in of.values() if v == i)
        word = one if n == 1 else many
        steps.append({**s, "count": n, "text": f"{n} {word.split(' ')[-1]}" if n else "none",
                      "showing": f"Showing the {f'one {one}' if n == 1 else f'{n} {many}'} where {s['phrase']} of residents receive SNAP." if n else None})
    left = [r for r in places if r["source_unit_id"] not in of]
    why = ["the count is in doubt"] if any(r["source_unit_id"] in doubted for r in left) else []
    why += _unshared([r for r in left if r["source_unit_id"] not in doubted], info, month)
    county = "county" if one == "office" else one
    return {
        "title": f"Share of residents receiving SNAP, {month_name(month)}",
        "label": f"{state_name}'s {many}, shaded by share of residents receiving SNAP. The same figures are in the table.",
        "steps": steps, "step_of": of, "unshaded": f"Not shaded: {words_list(why, 'or')}." if why else None,
        "shared": [{"units": c["units"], "showing": f"Showing the {number_word(len(c['units']))} {many} that serve this part of the map."} for c in shapes],
        "caption": f"Choose a {county} to open its {'office\'s ' if one == 'office' else ''}page, or a step above to list its {many}.",
    }


def _apart(st: str, page: dict, values: dict[str, int | None], notes: dict) -> dict | None:
    """The rows that are no place, under their own heading in the table, each with what it is. One
    with no one in it in the headline month is left out."""
    stray = sorted(set((notes.get("apart") or {}).get("rows") or {}) - {r["source_unit_id"] for r in page["rows"] if not r["is_place"]})
    if stray:
        raise WordsError(f"[{st}] state-notes.yaml apart names rows that are places or absent: {stray}")
    rows = [r for r in page["rows"] if not r["is_place"] and values.get(r["source_unit_id"])]
    if not rows:
        return None
    entry = notes.get("apart") or {}
    county = "county" if page["row_words"]["one"] == "office" else page["row_words"]["one"]
    said = {}
    for r in rows:
        text = (entry.get("rows") or {}).get(r["source_unit_id"]) or re.sub(r"^not an? [\w ]+; ", "", r["label"] or "").split(". ")[0]
        said[r["source_unit_id"]] = f"{text[0].upper()}{text[1:]}" if text else None
    if entry.get("heading"):
        said = dict.fromkeys(said)  # the heading says what every one of them is
    return {"heading": entry.get("heading") or f"Counted apart from any {county}", "rows": said}


def _held(months: list[dict], one: str) -> str:
    """Which months the state's count is held for: "Monthly since January 2023.", or how many
    of them where some have no count, or none for every county, as the home table says it."""
    own = {m["month"]: m for m in months if m["state_value"] is not None or m["rows"]}
    held = sorted(m for m, r in own.items() if r["state_value"] is not None)
    first, last = held[0], held[-1]
    span = 12 * (int(last[:4]) - int(first[:4])) + int(last[5:]) - int(first[5:]) + 1
    if len(held) == span:
        return f"Monthly since {month_name(first)}."
    some = any(first <= m <= last and r["state_value"] is None and r["rows_counted"] for m, r in own.items())
    return f"{f'Every {one} in ' if some else ''}{len(held)} of the {span} months since {month_name(first)}."


def state_screen(doc: dict, unit_docs: dict[str, dict], checks: dict[str, dict], notes: dict) -> dict:
    """A state's `screen`. unit_docs: its unit files by id, for the hash of a source file."""
    st, name, page = doc["source_id"], doc["name"], doc["page"]
    measure = page["opens_on"]
    block, words = page["by_measure"][measure], page["row_words"]
    head, noun = block["headline"], MEASURE_WORDS[measure]["noun"]
    hm = head["month"]
    values = {r["month"]: r["state_value"] for r in doc["series"][measure]["months"]}
    first = min(m for m, v in values.items() if v is not None)
    info = {r["source_unit_id"]: r for r in page["rows"]}
    doubted = {u["source_unit_id"] for u in doc["units"] if "doubtful_value" in u["flags_latest"]}
    given = _by_july(head["changes"])
    changes = None
    if given:
        said = [_moved(c, values[c["from_month"]], measure, False) for c in given]
        text = ", and ".join(t for t, _ in said)
        changes = {"text": f"{text[0].upper()}{text[1:]}.", "strong": list(dict.fromkeys(s for _, ss in said for s in ss))}
    latest = next(m for m in block["months"] if m["month"] == hm)
    hashes = {r["archive_path"]: r["raw_sha256"] for u in unit_docs.values() for r in u["months"] if r["month"] == hm and r["archive_path"]}
    files = [{**page["files"][i], "sha256": hashes.get(page["files"][i]["path"])} for i in latest["files"]]
    share = f"{head['share']['pct']:.1f} percent" if head["share"] else None
    # The one change the county table has: from July 2025, unless more of the places have the other.
    places = [r for r in block["rows"] if info[r["source_unit_id"]]["is_place"]]
    held = {k: sum(1 for r in places if r[k] is not None) for k in ("change_july_pct", "change_12_pct")}
    key = "change_july_pct" if held["change_july_pct"] >= held["change_12_pct"] else "change_12_pct"
    since = BASELINE_MONTH if key == "change_july_pct" else next(c["from_month"] for c in head["changes"] if c["key"] == "twelve_months")
    apart = _apart(st, page, {r["source_unit_id"]: r["value"] for r in block["rows"]}, notes)
    own_total = head["statewide_value"]
    later = sorted(m["month"] for m in block["months"] if m["month"] > hm and m["fns_value"] is not None and m["state_value"] is None)
    cmp = block["comparison"]
    full = {u["source_unit_id"]: u["county_name"] if u["county_name"] and not info[u["source_unit_id"]]["shares"] else u["name"] for u in doc["units"]}
    return {
        "text": f"{head['text']} {noun} in {name} received SNAP in {month_name(hm)}" + (f", {share} of residents." if share else "."),
        "strong": [head["text"], *([share] if share else [])],
        "changes": changes,
        "no_change": None if changes else no_change(head["changes"], name, name, words["one"], first, notes.get("no_change")),
        "why_july": WHY_JULY if any(c["from_month"] == BASELINE_MONTH for c in given) else None,
        "source": " ".join(filter(None, [page["row_source"], _held(block["months"], words["one"])])),
        "archived": {"text": f"Archived {date_name(files[0]['fetched_on'])}", "path": files[0]["path"] if len(files) == 1 else None} if files else None,
        "files": files,
        "map": _share_map(name, page, block["rows"], info, doubted, hm, doc["combined"]) if any(r["share_pct"] is not None for r in places) else None,
        "table": {
            "heading": page["places_text"],
            "caption": f"Counts are for {month_name(hm)}. Shares can be compared within {name}, but not with other states, which count differently.",
            "change": {"key": key, "from_month": since, "label": f"Since {month_name(since)[:3]} {since[:4]}"} if held[key] else None,
            "doubted": sorted(doubted), "apart": apart,
            "note": _table_note(places, info, key if held[key] else None, since, hm, words["one"], any(r["share_pct"] is not None for r in places), apart is not None),
        },
        "months_later": (f"FNA has published {month_list(later)} too, but no file in the archive has {name}'s counts by {words['one']} for "
                         f"{'that month' if len(later) == 1 else 'those months'}.") if later else None,
        "check": {
            "sentence": _against(name, measure, cmp) if cmp["month"] else None, "short": _short(cmp),
            "statewide": (f"{name} also prints a statewide figure of {count(own_total)} for {month_name(hm)}. This page uses the sum of its {words['many']}"
                          f"{' and the cases counted apart' if apart else ''}, {head['text']}, so that every total matches the table.")
                         if own_total is not None and own_total != head["value"] else None,
            "counties": state_summary({u: c for u, c in checks.items() if info[u]["is_place"]}, full, words, name),
        },
    }
