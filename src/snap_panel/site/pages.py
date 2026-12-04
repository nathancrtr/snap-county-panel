"""What the restructured pages show (docs/site/design.md, *Decisions
(2026-12-03)* and the `page`, `flows`, `home` and `notes.json` entries of
*Data contract*): every count, change and sentence of the state page, the
county page, the home page's table, the notes page and the page of
applications and closures. `site/data.py` calls this with the series and
unit rows it has just built, so a count is summed in one place and said
here; `site/words.py` holds how a number, a month and a flag are said.

The rules, each with a test in tests/test_site_pages.py:

- **The headline month** of a series is its latest month that has a count,
  is complete (`usable`) and carries no one-month event flag (`EVENT`).
- **A change** is printed from twelve months before the headline month
  (the same calendar month a year earlier) and from July 2025. It is not
  printed when either month has no count or an incomplete one, the two
  months are on either side of a series break, or either month is a
  one-month event; `change` returns the reason, and the reason is said in
  words once. When the headline month is July 2026 the two are one change.
- **The comparison** with FNA is one sentence, about the latest month both
  have a count for that is no event in the state's series, saying whether
  that month is FNA's latest, whether it is a first release, and how far
  the state's count is from FNA's. A second, short sentence is
  hand-written (`short` in docs/site/state-notes.yaml), 20 words at most,
  and its figures are checked against the series (`check_claims`).
- **Agreement** with FNA is computed per measure over the months both
  have: the same in every one, or within the largest difference rounded
  up to a tenth of a percent.
- **Nothing here is persons by assumption.** Every block is keyed by
  measure and `opens_on` names the measure a page opens on; the share of
  residents, which exists for persons alone, is null elsewhere.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from snap_panel.panel import BASELINE_MONTH
from snap_panel.periods import BAD_END_FLAGS
from snap_panel.site.dictionary import FLAGS, measure_clause
from snap_panel.site.words import (
    EVENT_WORDS, FIRST_RELEASE, FNA_BEFORE, FNA_NONE, FNA_NOT_YET, MEASURE_WORDS, WordsError, add_months,
    check_words, count, date_name, flag_phrase, glossary, month_list, month_name, number_word, signed_number,
    signed_pct, word_count, words_list,
)

EVENT = frozenset(BAD_END_FLAGS)
if EVENT != set(EVENT_WORDS):
    raise RuntimeError("site/words.py EVENT_WORDS and periods.BAD_END_FLAGS name different flags")
FIRST_RELEASE_FLAGS = frozenset({"fns_preliminary", "fns_initial"})
FNS_MEASURES = ("persons", "households")  # the measures FNA publishes by state
TOLERANCE_PCT = 2.0  # the reconciliation tolerance (AGENTS.md, decided 2026-10-02)
SHORT_WORDS, BREAK_WORDS, CLAUSE_WORDS, PANEL_NOTE_WORDS = 20, 25, 15, 25
SINCE = "2023-01"  # a chart opens on the months since January 2023 where its series starts earlier
# The federal government shutdown, drawn as one band on every chart.
SHUTDOWN = {"from": "2025-10-01", "to": "2025-11-12", "label": "Government shutdown"}
DEFAULT_ROWS = {"one": "county", "many": "counties"}


class PageError(ValueError):
    pass


@dataclass(frozen=True)
class Row:
    """One month of one series: a state's sum, a county's own count or FNA's count."""
    value: int | None
    flags: frozenset[str]
    segment: str | None
    usable: bool


def state_rows(series_months: list[dict]) -> dict[str, Row]:
    return {r["month"]: Row(r["state_value"], frozenset(r["flags"]), r["segment"], r["usable"]) for r in series_months}


def path_rows(path: list[dict]) -> dict[str, Row]:
    return {r["month"]: Row(r["value"], frozenset(r["flags"]), r["segment"], r["usable"]) for r in path}


def fns_rows(months: list[dict]) -> dict[str, Row]:
    """A jurisdiction's FNA persons series (national.json) as rows: one series, never broken."""
    return {r["month"]: Row(r["persons"], frozenset(r["flags"]), "series", r["usable"]) for r in months}


# --- the headline month and the two changes ---------------------------------------------


def point_ok(row: Row | None) -> bool:
    """A month a headline may sit on and a change may start or end on."""
    return row is not None and row.value is not None and row.usable and not (row.flags & EVENT)


def headline_month(rows: dict[str, Row]) -> str | None:
    return max((m for m, r in rows.items() if point_ok(r)), default=None)


def change(rows: dict[str, Row], a: str, b: str) -> tuple[float | None, tuple[str, str | None] | None]:
    """The percent change from month a to month b, or (None, reason) where it is not printed.
    Reasons: ("partial", month), ("missing", month), ("break", the break's month or None),
    ("event", month), ("incomplete", month), ("zero", month)."""
    for m in (a, b):
        r = rows.get(m)
        if r is not None and "partial_month" in r.flags:
            return None, ("partial", m)
        if r is None or r.value is None:
            return None, ("missing", m)
    ra, rb = rows[a], rows[b]
    if ra.segment != rb.segment:
        between = sorted(m for m, r in rows.items() if a < m <= b and "series_break" in r.flags)
        return None, ("break", between[0] if between else None)
    for m in (a, b):
        if rows[m].flags & EVENT:
            return None, ("event", m)
        if not rows[m].usable:
            return None, ("incomplete", m)
    if ra.value == 0:
        return None, ("zero", a)
    return 100.0 * (rb.value / ra.value - 1.0), None


def reason_words(reason: tuple[str, str | None], rows: dict[str, Row]) -> str:
    kind, m = reason
    if kind == "break":
        return f"the two months are on either side of the {month_name(m)} break" if m else "the two months are in different series"
    if kind == "missing":
        return f"there is no count for {month_name(m)}"
    if kind in ("partial", "incomplete"):
        return f"the count for {month_name(m)} is incomplete"
    if kind == "zero":
        return f"the count for {month_name(m)} is zero"
    flag = next(f for f in BAD_END_FLAGS if f in rows[m].flags)
    return EVENT_WORDS[flag].format(month=month_name(m))


def changes(rows: dict[str, Row], hm: str) -> list[dict]:
    """The changes printed beside a count for month hm: from twelve months earlier and, where
    that is another month and hm is after it, from July 2025."""
    y12 = add_months(hm, -12)
    spans = [("twelve_months", y12)]
    if y12 != BASELINE_MONTH and hm > BASELINE_MONTH:
        spans.append(("july_2025", BASELINE_MONTH))
    out = []
    for key, a in spans:
        pct, why = change(rows, a, hm)
        out.append({
            "key": key, "from_month": a, "to_month": hm, "pct": pct, "text": signed_pct(pct),
            "label": f"{month_name(a)} to {month_name(hm)}",
            "reason": reason_words(why, rows) if why else None,
            "reason_kind": why[0] if why else None,
        })
    return out


def dash_note(chs: list[dict]) -> str | None:
    reasons = sorted({c["reason"] for c in chs if c["reason"]})
    return f"A dash is printed because {words_list(reasons)}." if reasons else None


def _pct(value: int | None, base: int | None) -> float | None:
    if value is None or base is None or base == 0:
        return None
    return 100.0 * (value / base - 1.0)


# --- agreement with FNA -------------------------------------------------------------------


def _off(a: int, b: int) -> float:
    """How far a is from b in percent, to nine places, so 960 against 1000 is 4 percent below
    and not a float's hair more."""
    return round(100.0 * (a / b - 1.0), 9)


def differences(series_months: list[dict]) -> dict[str, tuple[int, int]]:
    """month -> (the state's count, FNA's) for the months the builder gave a ratio: the state's
    month is complete and FNA has a count."""
    return {r["month"]: (r["state_value"], r["fns_value"]) for r in series_months if r["ratio"] is not None}


def agreement(pairs: dict[str, tuple[int, int]]) -> dict | None:
    """How a state's count agrees with FNA's over the months both have: the same in every one
    (`kind` "same"), or within `pct` percent, the largest difference rounded up to a tenth."""
    if not pairs:
        return None
    span = {"months": len(pairs), "first": min(pairs), "last": max(pairs)}
    if all(a == b for a, b in pairs.values()):
        return {"kind": "same", "pct": 0.0, **span}
    worst = max(abs(_off(a, b)) for a, b in pairs.values())
    return {"kind": "within", "pct": max(0.1, math.ceil(worst * 10 - 1e-9) / 10), **span}


def agreement_words(agree: dict, since: str | None = None) -> str:
    """`since` names the month the agreement starts at, where that is later than the first
    month both have published (a chart that draws only the series after a break)."""
    span = "in every month both have published" + (f" since {month_name(since)}" if since else "")
    if agree["kind"] == "same":
        return f"the same {span}"
    return f"within {agree['pct']:.1f} percent of each other {span}"


def _decimals(x: Any) -> int:
    text = repr(x)
    return len(text.split(".")[1]) if isinstance(x, float) and "." in text else 0


def check_claims(where: str, checks: list[dict], pairs: dict[str, tuple[int, int]]) -> None:
    """Stop the build when a figure in a hand-written sentence no longer matches the series.
    A check is one claim about the percent difference of the state's count from FNA's over
    the months both have, narrowed by `from`, `to` or `months`, less the months in `except`:

    - `same: true`: the two counts are equal;
    - `within: x`: the difference is x percent or less;
    - `upto: x`: the difference, rounded as x is written, is x or less;
    - `between: [lo, hi]` with `side: above|below`: the difference on that side, rounded as
      the bounds are written, is from lo to hi;
    - `beyond: x`, with or without `side`: the difference is more than x;
    - `outside: [months]`: the months more than 2 percent apart are exactly these.

    `share: most` asks for more than half of the months instead of all of them. A month
    under `except` that satisfies the claim is refused too, so an exception that has stopped
    being one does not stay in a sentence."""
    diff = {m: _off(a, b) for m, (a, b) in pairs.items()}
    known = {"same", "within", "upto", "between", "beyond", "outside"}
    for c in checks:
        kinds = sorted(known & set(c))
        extra = sorted(set(c) - known - {"side", "from", "to", "months", "except", "share"})
        if len(kinds) != 1 or extra:
            raise PageError(f"{where}: a check is one of {sorted(known)}: {c}")
        kind = kinds[0]
        named = [str(m) for m in c.get("months", [])]
        excepted = [str(m) for m in c.get("except", [])]
        window = [m for m in sorted(diff) if (not named or m in named) and str(c.get("from", "0")) <= m <= str(c.get("to", "9"))]
        absent = sorted(set(named + excepted) - set(diff))
        if absent or not window:
            raise PageError(f"{where}: the check {c} names months the two counts do not share: {absent or 'none in its window'}")
        if kind == "outside":
            listed = {str(m) for m in c["outside"]}
            found = {m for m in window if abs(diff[m]) > TOLERANCE_PCT}
            if listed != found:
                raise PageError(f"{where}: the sentence names {sorted(listed)} as the months more than 2 percent from FNA; "
                                f"the series has {sorted(found)}")
            continue
        side = {"above": 1.0, "below": -1.0, None: None}.get(c.get("side"), 0.0)
        if side == 0.0 or (kind == "between" and side is None):
            raise PageError(f"{where}: the check {c} needs side: above or below")

        def holds(m: str) -> bool:
            if kind == "same":
                return pairs[m][0] == pairs[m][1]
            if kind == "within":
                return abs(diff[m]) <= float(c["within"])
            if kind == "upto":
                return round(abs(diff[m]), _decimals(c["upto"])) <= float(c["upto"])
            if kind == "between":
                lo, hi = c["between"]
                return float(lo) <= round(side * diff[m], max(_decimals(lo), _decimals(hi))) <= float(hi)
            return (abs(diff[m]) if side is None else side * diff[m]) > float(c["beyond"])

        months = [m for m in window if m not in excepted]
        bad = [m for m in months if not holds(m)]
        if (len(bad) * 2 >= len(months)) if c.get("share") == "most" else bad:
            raise PageError(f"{where}: the sentence's figures no longer match the series ({c}); months that differ: {bad[:6]}")
        stale = [m for m in excepted if m in window and holds(m)]
        if stale:
            raise PageError(f"{where}: the sentence excepts {stale}, which no longer differ from the rest ({c})")


def short_sentence(st: str, measure: str, notes: dict, pairs: dict[str, tuple[int, int]]) -> str | None:
    """The state's short second sentence for a measure, checked: 20 words at most, and its
    figures hold in the series. None where the state has none for the measure."""
    entry = (notes.get("short") or {}).get(measure)
    if entry is None:
        return None
    text, checks = (entry, []) if isinstance(entry, str) else (entry.get("text"), entry.get("check") or [])
    if not isinstance(text, str) or not text.strip():
        raise PageError(f"[{st}] state-notes.yaml short.{measure} has no text")
    if word_count(text) > SHORT_WORDS:
        raise PageError(f"[{st}] state-notes.yaml short.{measure} runs to {word_count(text)} words, past {SHORT_WORDS}")
    check_claims(f"[{st}] state-notes.yaml short.{measure}", checks, pairs)
    return text


def comparison(name: str, measure: str, rows: dict[str, Row], series_months: list[dict]) -> dict:
    """One sentence comparing the state's count with FNA's for the latest month both have a
    count for that is no event in the state's series."""
    noun = MEASURE_WORDS[measure]["noun"]
    fns = {r["month"]: r for r in series_months if r["fns_value"] is not None}
    both = [m for m in fns if point_ok(rows.get(m)) and rows[m].value and fns[m]["fns_value"]]
    if measure not in FNS_MEASURES or not fns:
        return {"month": None, "sentence": f"FNA's monthly file has no count of {noun} by state, so this is {name}'s count alone."}
    if not both:
        return {"month": None, "sentence": f"FNA has published no count of {noun} for a month {name}'s count can be compared with."}
    m = max(both)
    fns_latest = max(fns)
    state_latest = max(k for k, r in rows.items() if r.value is not None)
    asides = []
    if m == fns_latest:
        if state_latest > m:
            asides.append("its latest month")
    elif all(rows.get(k) is None or rows[k].value is None for k in fns if k > m):
        asides.append("the latest month both have published")
    else:
        asides.append("the latest month in which the two can be compared")
    first = bool(set(fns[m]["fns_flags"]) & FIRST_RELEASE_FLAGS)
    if first:
        asides.append("a first release")
    a, b = rows[m].value, fns[m]["fns_value"]
    d = _off(a, b)
    if a == b:
        versus = "the same"
    elif round(d, 1) == 0:
        versus = "within 0.05 percent of it"
    else:
        versus = f"{abs(d):.1f} percent {'higher' if d > 0 else 'lower'}"
    sentence = (f"FNA counted {count(b)} {noun} for {month_name(m)}" + (f", {' and '.join(asides)}" if asides else "")
                + f". {name}'s count for that month was {versus}.")
    return {"month": m, "fns_value": b, "state_value": a, "difference_pct": d, "first_release": first, "sentence": sentence}


# --- a state's page -----------------------------------------------------------------------


def row_words(notes: dict) -> dict[str, str]:
    """The state's word for its rows, singular and plural (`rows` in state-notes.yaml)."""
    words = notes.get("rows") or DEFAULT_ROWS
    if set(words) != {"one", "many"} or not all(isinstance(v, str) and v for v in words.values()):
        raise PageError(f"state-notes.yaml rows must give one and many: {words}")
    return dict(words)


def places_text(places: int, single: int, words: dict[str, str]) -> str:
    """How many places a state has, in its own word: "67 counties", "54 offices", and "83
    counties and 2 combined rows" where some rows of a state of counties cover several."""
    if words != DEFAULT_ROWS or single == places:
        return f"{places:,} {words['one'] if places == 1 else words['many']}"
    multi = places - single
    return f"{single:,} {'county' if single == 1 else 'counties'} and {multi:,} combined row{'s' if multi != 1 else ''}"


def row_label(st: str, unit: dict, notes: dict, words: dict[str, str]) -> str | None:
    """What a row is, in words, where it is not one county: the hand-written words of
    `not_places` for a row that is no place, and the counties it covers for one that spans
    several. None for a row that is one county."""
    if not unit["is_place"]:
        label = (notes.get("not_places") or {}).get(unit["source_unit_id"])
        if not label:
            raise PageError(f"[{st}] {unit['source_unit_id']} is not a place and has no words in state-notes.yaml not_places")
        return label
    if unit["member_counties"]:
        return "covers " + words_list([c["name"] for c in unit["member_counties"]])
    return None


def _break_sentence(st: str, name: str, measure: str, notes: dict, rows: dict[str, Row], unit_rows: dict[str, dict[str, Row]]) -> tuple[str | None, str | None]:
    """(the break's month, its sentence) for a measure whose series has a break: `break` in
    state-notes.yaml with its slots filled. {noun} is the measure's noun; {fell} and {rose}
    the percent the state's total moved from the month before to the break month, refused if
    it moved the other way; {left:<row>} the count a row lost over the same step."""
    breaks = sorted(m for m, r in rows.items() if "series_break" in r.flags)
    template = notes.get("break")
    if not breaks:
        return None, None
    if len(breaks) > 1:
        raise PageError(f"[{st}] {measure}: more than one series break {breaks}")
    if not template:
        raise PageError(f"[{st}] {measure} has a series break in {breaks[0]} and state-notes.yaml has no break sentence")
    b = breaks[0]
    prev = add_months(b, -1)
    if month_name(b) not in template:
        raise PageError(f"[{st}] the break sentence does not name {month_name(b)}, the month of the break")

    def step(kind: str) -> str:
        before, after = rows.get(prev), rows.get(b)
        d = _pct(after.value if after else None, before.value if before else None)
        if d is None or (d >= 0 if kind == "fell" else d <= 0):
            raise PageError(f"[{st}] {measure}: the break sentence says the total {kind} in {b}, and it did not")
        return f"{abs(d):.1f}"

    def fill(match: re.Match) -> str:
        slot = match.group(1)
        if slot == "noun":
            return MEASURE_WORDS[measure]["noun"]
        if slot in ("fell", "rose"):
            return step(slot)
        if slot.startswith("left:"):
            own = unit_rows.get(slot[5:])
            if own is None:
                raise PageError(f"[{st}] the break sentence names a row the state does not have: {slot[5:]}")
            before, after = own.get(prev), own.get(b)
            if before is None or after is None or before.value is None or after.value is None or after.value >= before.value:
                raise PageError(f"[{st}] {measure}: the break sentence says {slot[5:]} lost {MEASURE_WORDS[measure]['noun']} in {b}, and it did not")
            return count(before.value - after.value)
        raise PageError(f"[{st}] the break sentence has an unknown slot {{{slot}}}")

    text = re.sub(r"\{([^{}]+)\}", fill, template)
    if word_count(text) > BREAK_WORDS:
        raise PageError(f"[{st}] {measure}: the break sentence runs to {word_count(text)} words, past {BREAK_WORDS}")
    return b, text


def _files_index(st: str, unit_docs: dict[str, dict]) -> tuple[list[dict], dict[tuple[str, str], list[int]]]:
    """The state's distinct archived files, and for each measure and month the indexes of the
    files its rows were read from."""
    seen: dict[str, str] = {}
    by_cell: dict[tuple[str, str], set[str]] = defaultdict(set)
    for doc in unit_docs.values():
        for r in doc["months"]:
            if r["archive_path"]:
                if seen.setdefault(r["archive_path"], r["vintage"]) != r["vintage"]:
                    raise PageError(f"[{st}] {r['archive_path']} carries two fetch dates")
                by_cell[(r["measure"], r["month"])].add(r["archive_path"])
    paths = sorted(seen)
    index = {p: i for i, p in enumerate(paths)}
    files = [{"path": p, "name": p.rsplit("/", 1)[-1], "fetched_on": seen[p], "fetched_text": f"Fetched on {date_name(seen[p])}"}
             for p in paths]
    return files, {cell: sorted(index[p] for p in ps) for cell, ps in by_cell.items()}


def _carriers(unit_rows: dict[str, dict[str, Row]]) -> tuple[dict[str, int], dict[str, Counter], dict[str, list[str]]]:
    """Per month over a measure's rows: how many rows there are, how many carry each flag, and
    which rows have no count after they first reported one."""
    n: dict[str, int] = Counter()
    flags: dict[str, Counter] = defaultdict(Counter)
    gaps: dict[str, list[str]] = defaultdict(list)
    for uid, rows in unit_rows.items():
        first = min((m for m, r in rows.items() if r.value is not None), default=None)
        for m, r in rows.items():
            if r.value is None and not r.flags:
                continue  # no row of its own this month
            n[m] += 1
            flags[m].update(r.flags)
            if r.value is None and "not_reported" in r.flags and first is not None and m > first:
                gaps[m].append(uid)
    return n, flags, gaps


def _month_table(st: str, name: str, measure: str, words: dict[str, str], series_months: list[dict], unit_rows: dict[str, dict[str, Row]],
                 unit_names: dict[str, str], files_of: dict[tuple[str, str], list[int]], all_places: bool) -> tuple[list[dict], str | None]:
    """The state's series as a table, newest month first: the two counts, the difference in
    percent, the row's notes in words and the files the month was read from. A row with no
    count in every month from some month to the latest is said once, in the returned note."""
    has_fns = measure in FNS_MEASURES and any(r["fns_value"] is not None for r in series_months)
    fns_held = sorted(r["month"] for r in series_months if r["fns_value"] is not None)
    state_held = sorted(r["month"] for r in series_months if r["state_value"] is not None)
    n_rows, carriers, gaps = _carriers(unit_rows)
    standing: dict[str, str] = {}
    for uid in sorted({u for us in gaps.values() for u in us}):
        run = []
        for m in reversed(state_held):
            if uid in gaps.get(m, ()):
                run.append(m)
            else:
                break
        if len(run) > 3:
            standing[uid] = run[-1]
    note = " ".join(f"From {month_name(since)} the {unit_names[uid]} row has no count." for uid, since in standing.items()) or None

    table = []
    for r in sorted(series_months, key=lambda r: r["month"], reverse=True):
        m = r["month"]
        notes: list[str] = []
        if r["state_value"] is None and "partial_month" not in r["flags"]:
            if state_held and m > state_held[-1]:
                notes.append(f"{name} has not yet published this month")
            elif not r["flags"]:
                notes.append(f"No count from {name} for this month")
        for f in r["flags"]:
            phrase = flag_phrase(f, **words)
            if f == "not_reported":
                if "partial_month" in r["flags"]:
                    continue
                who = [unit_names[u] for u in sorted(gaps.get(m, ())) if not (u in standing and m >= standing[u])]
                if r["state_value"] is None:
                    phrase = flag_phrase(f, **words)
                elif not who:
                    continue
                else:
                    phrase = (f"No count for {words_list(who)}" if len(who) <= 3
                              else f"No count for {len(who)} {words['many'] if all_places else 'rows'}")
            elif f == "fns_missing":
                if not has_fns:
                    continue
                phrase = FNA_NOT_YET if not fns_held or m > fns_held[-1] else FNA_BEFORE if m < fns_held[0] else FNA_NONE
            elif phrase is not None and 0 < carriers[m][f] < n_rows[m]:
                phrase = f"{phrase} ({carriers[m][f]:,} of {n_rows[m]:,} {words['many'] if all_places else 'rows'})"
            if phrase is not None and phrase not in notes:
                notes.append(phrase)
        if set(r["fns_flags"]) & FIRST_RELEASE_FLAGS and r["fns_value"] is not None:
            notes.append(FIRST_RELEASE)
        unknown = sorted(set(r["fns_flags"]) - FIRST_RELEASE_FLAGS)
        if unknown:
            raise PageError(f"[{st}] {measure} {m}: no words for FNA's flags {unknown}")
        table.append({
            "month": m, "state_value": r["state_value"], "fns_value": r["fns_value"],
            "difference_pct": 100.0 * (r["ratio"] - 1.0) if r["ratio"] is not None else None,
            "notes": notes, "files": files_of.get((measure, m), []),
        })
    return table, note


def _map(name: str, words: dict[str, str], hm: str, state_change: dict | None, why_none: str | None, table: list[dict],
         is_place: dict[str, bool]) -> tuple[dict, list[dict] | None]:
    """The map's key, centered on the state's own change, and the three largest falls and
    rises; or the sentence saying why no map is drawn. `state_change` is the change the map
    shades by, the first the state's headline prints (from twelve months earlier, or from
    July 2025 when that one is not printed); the table's `deviation_pts` are from it."""
    devs = sorted(abs(r["deviation_pts"]) for r in table if r["deviation_pts"] is not None)
    if state_change is None or not devs:
        why = why_none or f"no {words['one']} has a change to print"
        return {"drawn": False, "change_key": None,
                "sentence": f"No map is drawn. It would shade each {words['one']} by its change to {month_name(hm)}, and {why}."}, None
    key = "change_12_pct" if state_change["key"] == "twelve_months" else "change_july_pct"
    span = f"{month_name(state_change['from_month'])} to {month_name(hm)}"
    # The key's half-width: the 90th percentile of the rows' distance from the state's change,
    # so one small county does not flatten the rest; colors beyond it are clamped.
    q = devs[min(len(devs) - 1, int(round(0.9 * (len(devs) - 1))))]
    extent = max(1.0, float(math.ceil(q)))
    center = state_change["pct"]
    info = {
        "drawn": True, "change_key": key, "from_month": state_change["from_month"], "to_month": hm,
        "title": f"Change in each {words['one']}, {span}",
        "center_pct": center, "extent_pts": extent,
        "ticks": [{"at": -extent, "label": f"{signed_pct(center - extent, 0)} or lower"},
                  {"at": 0.0, "label": f"{signed_pct(center)}, {name}"},
                  {"at": extent, "label": f"{signed_pct(center + extent, 0)} or higher"}],
        "hatch_label": "No change printed" if any(r["deviation_pts"] is None for r in table if is_place[r["source_unit_id"]]) else None,
    }
    ranked = sorted(((r["source_unit_id"], r[key]) for r in table if is_place[r["source_unit_id"]] and r[key] is not None),
                    key=lambda x: (x[1], x[0]))
    extremes = None
    if len(ranked) >= 6:
        low, high = ranked[:3], ranked[-3:][::-1]
        extremes = [
            {"label": "Largest falls" if all(v < 0 for _, v in low) else "Largest falls and smallest rises", "units": [u for u, _ in low]},
            {"label": ("Largest rises" if all(v > 0 for _, v in high) else "Smallest falls" if all(v < 0 for _, v in high)
                       else "Largest rises and smallest falls"), "units": [u for u, _ in high]},
        ]
    return info, extremes


def chart_rules(breaks: list[str]) -> list[dict]:
    """The vertical rules a chart of counts draws: July 2025, and each break in the series.
    A break in July 2025 itself is one rule."""
    rules = [] if BASELINE_MONTH in breaks else [{"month": BASELINE_MONTH, "label": month_name(BASELINE_MONTH)}]
    rules += [{"month": b, "label": f"New series, {month_name(b)}"} for b in breaks]
    return sorted(rules, key=lambda r: r["month"])


def opening_measure(measures: list[str]) -> str:
    """The measure a page opens on: the first of the page's measures the state publishes."""
    return measures[0]


def build_state_page(doc: dict, unit_docs: dict[str, dict], notes: dict, page_measures: tuple[str, ...], population_year: int) -> dict:
    """The `page` block of states/<st>.json, from the state file's own series and unit rows."""
    st, name = doc["source_id"], doc["name"]
    words = row_words(notes)
    measures = [m for m in page_measures if m in doc["series"]]
    units = doc["units"]
    is_place = {u["source_unit_id"]: u["is_place"] for u in units}
    unit_names = {u["source_unit_id"]: u["name"] for u in units}
    docs_by_id = {d["source_unit_id"]: d for d in unit_docs.values()}
    files, files_of = _files_index(st, unit_docs)
    place_pops = [u["population_2025"] for u in units if u["is_place"]]
    population = sum(place_pops) if place_pops and all(p is not None for p in place_pops) else None
    stray = sorted(set(notes.get("not_places") or {}) - {u for u, place in is_place.items() if not place})
    if stray:
        raise PageError(f"[{st}] state-notes.yaml not_places names rows that are places or absent: {stray}")

    by_measure: dict[str, dict] = {}
    any_break = False
    for measure in measures:
        mw = MEASURE_WORDS[measure]
        series_months = doc["series"][measure]["months"]
        rows = state_rows(series_months)
        unit_rows = {uid: path_rows(d["paths"][measure]) for uid, d in docs_by_id.items() if measure in d["paths"]}
        hm = headline_month(rows)
        if hm is None:
            raise PageError(f"[{st}] {measure}: no month a headline can sit on")
        chs = changes(rows, hm)
        c12 = chs[0]
        shade = next((c for c in chs if c["pct"] is not None), None)  # the change the map shades by
        shade_key = None if shade is None else "change_12_pct" if shade["key"] == "twelve_months" else "change_july_pct"
        value = rows[hm].value
        pairs = differences(series_months)
        break_month, break_text = _break_sentence(st, name, measure, notes, rows, unit_rows)
        any_break = any_break or break_month is not None

        share = None
        if measure == "persons" and population:
            share = {"pct": 100.0 * value / population, "text": f"{100.0 * value / population:.1f}%",
                     "label": f"Share of {name}'s {count(population)} residents ({population_year})"}
        note = dash_note(chs)
        if break_text and all(c["reason_kind"] in (None, "break") for c in chs):
            note = None  # the break sentence says it
        headline = {
            "month": hm, "value": value, "text": count(value),
            "label": f"{mw['title']}, {month_name(hm)}, {name}'s count",
            "changes": chs, "share": share, "note": note,
        }

        cmp = comparison(name, measure, rows, series_months)
        short = short_sentence(st, measure, notes, pairs)
        cmp["short"] = short
        cmp["text"] = cmp["sentence"] + (f" {short}" if short else "")

        # The chart: the state's line over its usable months and FNA's beside it, as counts.
        drawn = sorted(m for m, r in rows.items() if r.usable and r.value is not None)
        fns_drawn = [r["month"] for r in series_months if r["fns_value"] is not None and drawn and r["month"] >= drawn[0]]
        # Agreement is over the months the chart draws: the series the headline belongs to.
        agree = agreement({m: v for m, v in pairs.items() if rows[m].usable})
        note_bits = []
        if any(set(r["fns_flags"]) & FIRST_RELEASE_FLAGS for r in series_months if r["fns_value"] is not None and r["month"] in fns_drawn):
            note_bits.append("Hollow points are FNA's first release and will be revised.")
        if agree and agree["pct"] < 0.5:
            since = agree["first"] if agree["first"] > min(pairs) else None
            note_bits.append(f"The two lines overlap. The counts are {agreement_words(agree, since)}.")
        rules = chart_rules([break_month] if break_month else [])
        start, end = drawn[0], max(drawn[-1], *fns_drawn) if fns_drawn else drawn[-1]
        chart = {
            "title": f"{mw['title']} in {name}, by month", "note": " ".join(note_bits) or None,
            "start": start, "end": end, "since_2023": start < SINCE,
            "lines": ([f"{name}'s count", "FNA's count"] if fns_drawn else [f"{name}'s count"]),
            "rules": [r for r in rules if start <= r["month"] <= end],
        }

        months, months_note = _month_table(st, name, measure, words, series_months, unit_rows, unit_names, files_of,
                                           all(is_place.values()))

        # The table of the state's rows, in this measure, at the headline month.
        table, kinds = [], Counter()
        for u in units:
            uid = u["source_unit_id"]
            own = unit_rows.get(uid)
            if own is None:
                continue
            at = own.get(hm)
            latest = at.value if at else None
            u_chs = changes(own, hm)
            u12 = u_chs[0]["pct"]
            ujul = u_chs[1]["pct"] if len(u_chs) > 1 else (u12 if u_chs[0]["from_month"] == BASELINE_MONTH else None)
            for c in u_chs:
                if c["reason_kind"]:
                    kinds[c["reason_kind"]] += 1
            pop = u["population_2025"]
            shaded = {"change_12_pct": u12, "change_july_pct": ujul}.get(shade_key)
            table.append({
                "source_unit_id": uid, "value": latest, "change_12_pct": u12, "change_july_pct": ujul,
                "share_pct": 100.0 * latest / pop if measure == "persons" and latest is not None and pop else None,
                "deviation_pts": shaded - shade["pct"] if shaded is not None else None,
            })
        dash_words = []
        if kinds.get("break"):
            dash_words.append(f"the two months are on either side of the {month_name(break_month)} break" if break_month
                              else "the two months are in different series")
        if kinds.get("missing") or kinds.get("partial") or kinds.get("incomplete") or kinds.get("zero"):
            dash_words.append("the row has no complete count, or a count of zero, in one of the two months" if kinds.get("zero")
                              else "the row has no complete count in one of the two months")
        if kinds.get("event"):
            dash_words.append("one of the two months is a one-month event")
        two = len(chs) > 1
        caption = (f"Counts are for {month_name(hm)}. "
                   + (f"Changes are from {month_name(c12['from_month'])} and from {month_name(BASELINE_MONTH)}." if two
                      else f"Changes are from {month_name(c12['from_month'])}, twelve months earlier.")
                   + (f" A dash means {words_list(dash_words, 'or')}." if dash_words else ""))
        columns = [{"key": "change_12_pct", "label": f"From {month_name(c12['from_month'])}"}]
        if two:
            columns.append({"key": "change_july_pct", "label": f"From {month_name(BASELINE_MONTH)}"})
        map_info, extremes = _map(name, words, hm, shade, chs[0]["reason"], table, is_place)

        # A map feature that draws several rows as one area: the rows' counts summed, and the
        # change the map shades by from the sums.
        combined = []
        for feature in doc["combined"]:
            at = [unit_rows.get(uid, {}).get(hm) for uid in feature["units"]]
            total = sum(b.value for b in at) if all(b is not None and b.value is not None for b in at) else None
            pct = None
            if shade is not None:
                ends = [(unit_rows.get(uid, {}).get(shade["from_month"]), b) for uid, b in zip(feature["units"], at)]
                if all(point_ok(a) and point_ok(b) and a.segment == b.segment for a, b in ends):
                    pct = _pct(total, sum(a.value for a, _ in ends))
            combined.append({"units": list(feature["units"]), "value": total, "change_pct": pct,
                             "deviation_pts": pct - shade["pct"] if pct is not None else None})

        by_measure[measure] = {
            "headline": headline, "comparison": cmp, "break_month": break_month, "break_sentence": break_text,
            "agreement": agree, "chart": chart,
            "months": months, "months_note": months_note,
            "months_caption": (f"Difference is how far {name}'s count is above or below FNA's." if cmp["month"] else None),
            "rows": table, "rows_caption": caption, "change_columns": columns,
            "map": map_info, "extremes": extremes, "combined": combined,
        }
    if notes.get("break") and not any_break:
        raise PageError(f"[{st}] state-notes.yaml has a break sentence and the series has no break")

    clauses = {}
    for measure in measures:
        try:
            clause = measure_clause(measure, st)
        except KeyError as e:
            raise PageError(f"[{st}] {e.args[0]}") from None
        if clause is not None and word_count(clause) > CLAUSE_WORDS:
            raise PageError(f"[{st}] the clause for {measure} runs past {CLAUSE_WORDS} words")
        clauses[measure] = clause
    n_places = sum(1 for u in units if u["is_place"])
    n_single = sum(1 for u in units if u["is_place"] and u["county_fips"])
    whole = words != DEFAULT_ROWS or n_single == n_places
    source = notes.get("source_words") or notes.get("source")
    page = {
        "opens_on": opening_measure(measures),
        "row_words": words,
        "rows_heading": f"{words['many'].capitalize()}{'' if whole else ' and combined rows'} ({n_places:,})",
        "places": n_places,
        "places_single": n_single,
        "places_text": places_text(n_places, n_single, words),
        "source_sentence": source,
        "measures": [{"key": m, "label": MEASURE_WORDS[m]["label"], "noun": MEASURE_WORDS[m]["noun"], "clause": clauses[m]} for m in measures],
        "rows": [{"source_unit_id": u["source_unit_id"], "name": u["name"], "is_place": u["is_place"],
                  "label": row_label(st, u, notes, words)} for u in units],
        "files": files,
        "by_measure": by_measure,
        "band": dict(SHUTDOWN),
        "notes_link": f"Notes on {name}'s numbers",
        "notes_anchor": st,
    }
    return page


# --- applications and closures --------------------------------------------------------------

# The page's title for a state's extra panels, and each panel's chart title.
FLOWS_TITLE = {"la": "Applications and closures", "ca": "Applications, cases and renewals", "nc": "Application timeliness"}
PANEL_TITLE = {
    "la_closures": "Cases closed in {name}, by reason and the month the closure took effect",
    "la_applications": "Applications certified and rejected in {name}, by month",
    "ca_applications": "Applications received, approved and denied in {name}, by month",
    "ca_flows": "Cases added and cases discontinued in {name}, by month",
    "ca_renewals": "Renewals not submitted, and submitted renewals found ineligible, in {name}, by the month they fell due",
    "ca_timeliness": "Applications decided on time in {name}, by month",
    "nc_timeliness": "Applications processed on time in {name}, by week",
}
# Each value a panel draws or tabulates, named as the source names it (design.md, *Mechanism panels*).
PANEL_LABEL = {
    "closures_procedural_total": "Procedural Reasons", "closures_earned_income_total": "Earned Income",
    "closures_unearned_income_total": "Unearned Income", "closures_other_eligibility_total": "Other Eligibility",
    "closures_sanction_total": "Sanction Reasons", "closures_other_reasons_total": "Other Reasons",
    "closures_total": "State Total", "procedural_share_pct": "Procedural share",
    "closures_failed_to_provide_information": "Failed to Provide required information within specific timeframe",
    "closures_failed_redetermination": "Failure to complete redet", "closures_failed_simplified_report": "Failure to complete SR",
    "closures_failed_interview": "Failed to complete interview",
    "closures_abawd_work_requirement": "ABAWD Individual Failed to Meet Requirements to Work 20 Hrs/Week",
    "applications_certified": "Certified", "applications_rejected": "Rejected", "certification_rate_pct": "Certification rate",
    "applications": "Applications received", "applications_approved": "Approved", "denials": "Denied",
    "denials_procedural": "Denied for procedural reasons", "approval_rate_pct": "Approval rate",
    "procedural_denial_share_pct": "Procedural share of denials",
    "cases_added": "Cases added", "closures": "Cases discontinued", "net_flow": "Added less discontinued",
    "not_submitted_share_pct": "Not submitted, share of households due", "ineligible_share_pct": "Found ineligible, share of those submitted",
    "renewals_due": "Households due", "renewals_not_submitted": "Not submitted", "renewals_ineligible": "Found ineligible",
    "sar7_not_submitted_share_pct": "SAR 7 not submitted, share", "rrr_not_submitted_share_pct": "RRR not submitted, share",
    "apps_timely_30d_pct": "Decided within 30 days", "apps_timely_expedited_pct": "Expedited, decided within 7 days",
    "timely_share_pct": "Processed on time", "apps_timely_all": "On time", "apps_untimely_all": "Not on time",
    "timely_expedited_share_pct": "Expedited on time, share", "timely_not_expedited_share_pct": "Other on time, share",
}
NOT_DRAWN_ORDER = ("partial_month", "source_defect", "before_series_break", "suppressed")
_MONTH_IN_TEXT = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)(?: and (January|February|March|April|May|June|July|August|September|October|November|December))? (\d{4})\b")
_MONTH_NUMBER = {n: i + 1 for i, n in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September",
                                                 "October", "November", "December"))}


def months_named(text: str) -> list[str]:
    """The months a sentence names as "Month YYYY" or "Month and Month YYYY", as YYYY-MM."""
    out = []
    for a, b, year in _MONTH_IN_TEXT.findall(text):
        out += [f"{year}-{_MONTH_NUMBER[n]:02d}" for n in (a, b) if n]
    return out


def _period_month(panel: dict, row: dict) -> str:
    return (row["period_end"] or row["period"])[:7] if panel["period"] == "week" else row["period"]


def not_drawn_sentence(panel: dict, unit_names: dict[str, str]) -> str | None:
    """Which of a panel's periods are not drawn and why, from its rows."""
    by_reason: dict[str, dict] = {}
    for r in panel["rows"]:
        if r["drawn"]:
            continue
        reason = next((f for f in NOT_DRAWN_ORDER if f in r["flags"]), "no_value")
        entry = by_reason.setdefault(reason, {"months": [], "units": set()})
        entry["months"].append(_period_month(panel, r))
        entry["units"].update(r["missing_units"])
    parts = []
    for reason, e in by_reason.items():
        months = month_list(sorted(set(e["months"])))
        plural = len(set(e["months"])) > 1
        if reason == "partial_month":
            who = words_list(sorted(unit_names.get(u, u) for u in e["units"]))
            parts.append(f"{months} {'are' if plural else 'is'} not drawn. {who or 'Part of the state'} did not report, so the state's figure is incomplete.")
        elif reason == "source_defect":
            parts.append(f"{months} {'are' if plural else 'is'} not drawn. The source's own figure is wrong.")
        elif reason == "before_series_break":
            parts.append(f"{months} {'are' if plural else 'is'} not drawn. {'They belong' if plural else 'It belongs'} to an earlier series.")
        elif reason == "suppressed":
            parts.append(f"{months} {'are' if plural else 'is'} not drawn. The source withheld the figure.")
        else:
            parts.append(f"{months} {'are' if plural else 'is'} not drawn. The source has no figure.")
    return " ".join(parts) or None


def waiver_sentence(name: str, waiver: dict) -> str | None:
    """The waiver's end and the first month a case could close, in one sentence; never drawn."""
    if not waiver.get("end_date"):
        return None
    text = f"A waiver of SNAP's three-month time limit ended in {name} counties on {date_name(waiver['end_date'])}."
    if waiver.get("clock_month"):
        text += f" Under that limit's clock, {month_name(waiver['clock_month'])} is the first month a case could close."
    return text


def build_flows(doc: dict, notes: dict, words: dict[str, str]) -> dict | None:
    """The `flows` block of states/<st>.json: the words of the page that draws the state's
    extra panels (the rows stay in `mechanism`). None for a state with no panel."""
    st, name = doc["source_id"], doc["name"]
    panels = doc["mechanism"]
    shorts = notes.get("panel_short") or {}
    unknown = sorted(set(shorts) - {p["id"] for p in panels})
    if unknown:
        raise PageError(f"[{st}] state-notes.yaml panel_short names panels the state does not have: {unknown}")
    if not panels:
        return None
    if st not in FLOWS_TITLE:
        raise PageError(f"[{st}] has panels and no title in site/pages.py FLOWS_TITLE")
    unit_names = {u["source_unit_id"]: (u["county_name"] or u["name"]) for u in doc["units"]}
    out = []
    for p in panels:
        pid = p["id"]
        if pid not in PANEL_TITLE:
            raise PageError(f"[{st}] {pid} has no title in site/pages.py PANEL_TITLE")
        keys = [*p["series"], *p["table"]]
        unlabeled = [k for k in keys if k not in PANEL_LABEL]
        if unlabeled:
            raise PageError(f"[{st}] {pid}: values with no label in site/pages.py PANEL_LABEL: {unlabeled}")
        row_notes = {}
        for r in p["rows"]:
            phrases = []
            for f in r["flags"]:
                phrase = flag_phrase(f, **words)
                if phrase and phrase not in phrases:
                    phrases.append(phrase)
            if phrases:
                row_notes[r["period"]] = phrases
        hand = p["notes"]
        note = anchor = None
        short = shorts.get(pid)
        if short is not None:
            note, about = short.get("text"), short.get("about")
            if not isinstance(note, str) or word_count(note) > PANEL_NOTE_WORDS:
                raise PageError(f"[{st}] state-notes.yaml panel_short.{pid} needs a text of {PANEL_NOTE_WORDS} words or fewer")
            if about == "not_drawn":
                anchor = f"{st}-{pid}-not-drawn"
            elif isinstance(about, int) and 1 <= about <= len(hand):
                anchor = f"{st}-{pid}-{about}"
            else:
                raise PageError(f"[{st}] state-notes.yaml panel_short.{pid}.about must be not_drawn or the number of one of the panel's {len(hand)} notes")
            marked = {_period_month(p, r) for r in p["rows"] if not r["drawn"] or r["flags"]} | set(p["breaks"]) | {p["axis_start"]}
            stray = sorted(set(months_named(note)) - marked)
            if stray:
                raise PageError(f"[{st}] state-notes.yaml panel_short.{pid} names {stray}, which the panel's rows do not mark")
        missing = not_drawn_sentence(p, unit_names)
        if short is not None and short.get("about") == "not_drawn" and missing is None:
            raise PageError(f"[{st}] state-notes.yaml panel_short.{pid} points at the months not drawn, and every month is drawn")
        out.append({
            "id": pid, "title": PANEL_TITLE[pid].format(name=name), "note": note, "note_anchor": anchor,
            "labels": {k: PANEL_LABEL[k] for k in keys}, "row_notes": row_notes, "not_drawn": missing,
        })
    n = len(out)
    title = f"{FLOWS_TITLE[st]} in {name}"
    return {
        "title": title,
        "link": f"{title} ({n} chart{'s' if n != 1 else ''})",
        "intro": (f"{'These charts are' if n != 1 else 'This chart is'} for {name} as a whole, as the state counts "
                  f"{'them' if n != 1 else 'it'}. FNA publishes {'none of these series' if n != 1 else 'no such series'}, "
                  f"so {'no chart has an' if n != 1 else 'the chart has no'} FNA line."),
        "waiver_sentence": waiver_sentence(name, doc["waiver"]),
        "panels": out,
    }


# --- a county's page ---------------------------------------------------------------------


def _than(pct: float, month: str, noun_more: str = "more", noun_fewer: str = "fewer") -> str:
    if round(pct, 1) == 0:
        return f"about the same as in {month_name(month)}"
    return f"{abs(pct):.1f} percent {noun_more if pct > 0 else noun_fewer} than in {month_name(month)}"


def opening_sentence(*, where: str, noun: str, hm: str, value: int, share_pct: float | None, chs: list[dict],
                     state_name: str, state_chs: list[dict]) -> str:
    """The county page's headline, as sentences: the count and its month, the share of
    residents where there is one, the changes, and the state's changes over the same months."""
    first = f"{count(value)} {noun} {where} in {month_name(hm)}"
    if share_pct is not None:
        first += f", {share_pct:.1f} percent of residents"
    printed = [c for c in chs if c["pct"] is not None]
    parts = [first + "."]
    if printed:
        parts.append("That is " + " and ".join(_than(c["pct"], c["from_month"]) for c in printed) + ".")
    for c in chs:
        if c["pct"] is None:
            parts.append(f"No change from {month_name(c['from_month'])} is printed because {c['reason']}.")
    s_printed = [c for c in state_chs if c["pct"] is not None]
    if len(s_printed) == 2:
        parts.append(f"Across {state_name} the changes over the same months were {signed_number(s_printed[0]['pct'])} and "
                     f"{signed_number(s_printed[1]['pct'])} percent.")
    elif len(s_printed) == 1:
        parts.append(f"Across {state_name} the change from {month_name(s_printed[0]['from_month'])} was {signed_number(s_printed[0]['pct'])} percent.")
    return " ".join(parts)


def build_unit_page(state_doc: dict, state_page: dict, unit_doc: dict, row: dict, notes: dict, population_year: int) -> dict:
    """The `page` block of units/<st>/<code>.json."""
    st, state_name = state_doc["source_id"], state_doc["name"]
    words = state_page["row_words"]
    title = unit_doc["county_name"] or unit_doc["name"]
    if not unit_doc["is_place"]:
        where, at = f"were in {state_name}'s {unit_doc['name']} row", f"in {state_name}'s {unit_doc['name']} row"
    elif words["one"] == "office":
        where, at = f"received SNAP through {title}", f"through {title}"
    else:
        where, at = f"in {title} received SNAP", f"in {title}"
    measures = [m["key"] for m in state_page["measures"] if m["key"] in unit_doc["paths"]]
    if not measures:
        raise PageError(f"[{st}] {unit_doc['source_unit_id']} has no measure the page draws")
    pop = unit_doc["population_2025"]
    by_measure = {}
    for measure in measures:
        mw = MEASURE_WORDS[measure]
        own = path_rows(unit_doc["paths"][measure])
        srows = state_rows(state_doc["series"][measure]["months"])
        # The notes of the every-month table, by month: the flags of the row's own rows, in words.
        month_notes: dict[str, list[str]] = {}
        for m, r in sorted(own.items()):
            for f in sorted(r.flags):
                phrase = flag_phrase(f, **words)
                if phrase and phrase not in month_notes.setdefault(m, []):
                    month_notes[m].append(phrase)
        month_notes = {m: v for m, v in month_notes.items() if v}
        hm = headline_month(own)
        if hm is None:
            by_measure[measure] = {"headline": None, "sentence": f"{title} has no month with a complete count of {mw['noun']}.",
                                   "chart": None, "index": None, "month_notes": month_notes}
            continue
        chs = changes(own, hm)
        s_chs = changes(srows, hm)
        value = own[hm].value
        share = 100.0 * value / pop if measure == "persons" and pop else None
        sentence = opening_sentence(where=where, noun=mw["noun"], hm=hm, value=value, share_pct=share, chs=chs,
                                    state_name=state_name, state_chs=s_chs)
        drawn = sorted(m for m, r in own.items() if r.usable and r.value is not None)
        start, end = drawn[0], drawn[-1]
        rules = chart_rules(sorted(m for m, r in own.items() if "series_break" in r.flags))
        # Indexed to 100 at the first month both the row and its state are drawn.
        both = [m for m in drawn if m in srows and srows[m].usable and srows[m].value]
        index = None
        if both and own[both[0]].value:
            base = both[0]
            months = sorted(m for m in own if base <= m <= end)
            index = {
                "base_month": base,
                "title": f"{mw['title']} {at} and across {state_name}, {month_name(base)} = 100",
                "months": months,
                "unit": [100.0 * own[m].value / own[base].value if own[m].usable and own[m].value is not None else None for m in months],
                "state": [100.0 * srows[m].value / srows[base].value if m in srows and srows[m].usable and srows[m].value is not None else None
                          for m in months],
            }
        by_measure[measure] = {
            "headline": {"month": hm, "value": value, "text": count(value), "changes": chs,
                         "share": ({"pct": share, "text": f"{share:.1f}%", "label": f"Share of {count(pop)} residents ({population_year})"}
                                   if share is not None else None),
                         "state_changes": s_chs},
            "sentence": sentence,
            "chart": {"title": f"{mw['title']} {at}, by month", "start": start, "end": end, "since_2023": start < SINCE,
                      "rules": [r for r in rules if start <= r["month"] <= end]},
            "index": index,
            "month_notes": month_notes,
        }

    facts = []
    if unit_doc["county_fips"]:
        facts.append({"label": "County FIPS code", "text": unit_doc["county_fips"]})
    elif unit_doc["member_counties"]:
        facts.append({"label": "Counties", "text": words_list([c["name"] for c in unit_doc["member_counties"]])})
    if pop:
        facts.append({"label": f"Population, {population_year}", "text": count(pop)})
    return {
        "title": title,
        "label": row["label"],
        "state": state_name,
        "opens_on": measures[0],
        "measures": [m for m in state_page["measures"] if m["key"] in measures],
        "by_measure": by_measure,
        "facts": facts,
        "source_sentence": state_page["source_sentence"],
        "band": dict(SHUTDOWN),
        "notes_link": state_page["notes_link"],
        "notes_anchor": state_page["notes_anchor"],
    }


# --- the home page -------------------------------------------------------------------------


def against_fna(pairs: dict[str, tuple[int, int]], last: int = 12) -> str | None:
    """How a state's count has compared with FNA's over the last twelve months both have."""
    recent = dict(sorted(pairs.items())[-last:])
    if not recent:
        return None
    if all(a == b for a, b in recent.values()):
        return "the same"
    worst = max(abs(_off(a, b)) for a, b in recent.values())
    if worst <= 0.1:
        return "within 0.1 percent"
    if worst <= TOLERANCE_PCT:
        return "within 2 percent"
    return "differs, see notes"


def build_home(national: dict, panel_states: dict[str, dict], panel_shape: dict) -> dict:
    """The `home` block of national.json. panel_states: state FIPS -> what the home table
    needs of a state with county data (source_id, name, measure, series months, places and
    the state's row words), built by `site/data.py` from the same series function the state
    files use. panel_shape: the Parquet's rows, columns and measures."""
    path = {p["month"]: Row(p["persons"], frozenset(), "series", p["persons"] is not None) for p in national["path"]}
    first_release = {p["month"] for p in national["path"] if p["preliminary"] or p["initial"]}
    hm = headline_month(path)
    if hm is None:
        raise PageError("the national path has no month with a count")
    chs = changes(path, hm)
    held = sorted(m for m, r in path.items() if r.value is not None)
    gaps = [m for m in sorted(path) if held[0] < m < held[-1] and path[m].value is None]
    note_bits = []
    for g in gaps:
        who = [j["name"] for j in national["jurisdictions"] if any(r["month"] == g and r["persons"] is None for r in j["months"])]
        note_bits.append(f"No point for {month_name(g)}, when FNA's file has no usable count for {words_list(who)}.")
    if first_release & set(held):
        note_bits.append("Hollow points are FNA's first release and will be revised.")
    country = {
        "title": "People receiving SNAP in all states and D.C., FNA's count",
        "measure": "persons",
        "headline": {"month": hm, "value": path[hm].value, "text": count(path[hm].value),
                     "label": month_name(hm) + (", first release" if hm in first_release else ""), "changes": chs, "note": dash_note(chs)},
        "chart": {"note": " ".join(note_bits) or None, "start": held[0], "end": held[-1], "since_2023": held[0] < SINCE,
                  "rules": [{"month": BASELINE_MONTH, "label": month_name(BASELINE_MONTH)}]},
    }

    rows, firsts, places_total = [], {}, 0
    for j in sorted(national["jurisdictions"], key=lambda j: j["name"]):
        fns = fns_rows(j["months"])
        f_hm = headline_month(fns)
        f_chs = changes(fns, f_hm) if f_hm else []
        f_held = sorted(m for m, r in fns.items() if r.value is not None)
        fna = {"measure": "persons", "month": f_hm, "value": fns[f_hm].value if f_hm else None,
               "change_12_pct": f_chs[0]["pct"] if f_chs else None,
               "change_july_pct": next((c["pct"] for c in f_chs if c["from_month"] == BASELINE_MONTH), None),
               "first_release": bool(f_hm and fns[f_hm].flags & FIRST_RELEASE_FLAGS)}
        s = panel_states.get(j["state_fips"])
        if s is not None:
            own = state_rows(s["months"])
            o_hm = headline_month(own)
            if o_hm is None:
                raise PageError(f"[{s['source_id']}] {s['measure']}: no month a headline can sit on")
            o_chs = changes(own, o_hm)
            o_held = sorted(m for m, r in own.items() if r.value is not None)
            words = s["row_words"]
            places_total += s["places"]
            firsts[s["source_id"]] = (o_held[0], j["name"])
            row = {
                "county_data": places_text(s["places"], s["places_single"], words), "places": s["places"],
                "whose": "state", "measure": s["measure"], "noun": MEASURE_WORDS[s["measure"]]["noun"], "first": o_held[0], "last": o_held[-1],
                "month": o_hm, "month_label": month_name(o_hm), "value": own[o_hm].value,
                "change_12_pct": o_chs[0]["pct"],
                "change_july_pct": next((c["pct"] for c in o_chs if c["from_month"] == BASELINE_MONTH), None),
                "against_fna": against_fna(differences(s["months"])),
            }
        else:
            if f_hm is None:
                raise PageError(f"FNA has no month with a count for {j['name']}")
            row = {
                "county_data": "state total only", "places": 0,
                "whose": "fna", "measure": "persons", "noun": MEASURE_WORDS["persons"]["noun"], "first": f_held[0], "last": f_held[-1],
                "month": f_hm, "month_label": f"{month_name(f_hm)} (FNA)", "value": fna["value"],
                "change_12_pct": fna["change_12_pct"], "change_july_pct": fna["change_july_pct"], "against_fna": None,
            }
        row["held"] = f"{month_name(row['first'])} to {month_name(row['last'])}"
        rows.append({"name": j["name"], "state_fips": j["state_fips"], "source_id": s["source_id"] if s else None, **row, "fna": fna})

    n_states = len(panel_states)
    facts = [{"value": str(n_states), "text": "states with county data"},
             {"value": f"{places_total:,}", "text": "counties and local offices"}]
    if firsts:
        common = Counter(m for m, _ in firsts.values()).most_common(1)[0][0]
        early = sum(1 for m, _ in firsts.values() if m <= common)
        earliest_month, earliest_name = min(firsts.values())
        text = f"of those states have counts from {month_name(common)} or earlier"
        if earliest_month < common:
            text += f", {earliest_name} from {earliest_month[:4]}"
        facts.append({"value": str(early), "text": text})
        latest = max(r["last"] for r in rows if r["whose"] == "state")
        facts.append({"value": month_name(latest), "text": "is the latest month held"})
    base_total = path[BASELINE_MONTH].value if BASELINE_MONTH in path else None
    base_panel = [fns_rows(j["months"]).get(BASELINE_MONTH) for j in national["jurisdictions"] if j["state_fips"] in panel_states]
    if base_total and base_panel and all(r is not None and r.value is not None for r in base_panel):
        share = 100.0 * sum(r.value for r in base_panel) / base_total
        facts.append({"value": f"{share:.0f} percent", "text": f"of the country's SNAP participants live in those states (FNA, {month_name(BASELINE_MONTH)})"})

    # The tile map's key: each state's change in FNA's count over the twelve months to its latest month.
    tile_months = {r["fna"]["month"] for r in rows if r["fna"]["month"]}
    c12s = [r["fna"]["change_12_pct"] for r in rows if r["fna"]["change_12_pct"] is not None]
    tile_key = None
    if c12s:
        lo = -5.0 * math.ceil(abs(min(min(c12s), 0.0)) / 5.0)
        hi = max(0.0, float(math.ceil(max(c12s))))
        tm = next(iter(tile_months)) if len(tile_months) == 1 else None
        tile_key = {
            "label": (f"Change in FNA's count, {month_name(add_months(tm, -12))} to {month_name(tm)}" if tm
                      else "Change in FNA's count over the twelve months to each state's latest month"),
            "domain": [lo, hi],
            "ticks": [{"at": v, "label": signed_pct(v, 0)} for v in sorted({lo, lo / 2, 0.0})],
            "bold": "Bold: states with county data",
        }
    return {
        "heading": "SNAP participation by state and county, month by month",
        "opening": (f"How many people receive SNAP, the federal food assistance program once called food stamps, in every state and, "
                    f"for {n_states} states, in each county or local office. The counts come from the files state agencies publish each "
                    f"month. Every number links to the archived file it was read from, and every state's total is checked against the "
                    f"federal government's count."),
        "facts": facts,
        "coverage_line": " ".join(f"{f['value']} {f['text']}." for f in facts),
        "country": country,
        "states": rows,
        "states_caption": ("Each row gives a state's latest count, its own where the site has county data and FNA's otherwise, "
                           "and the change to that month."),
        "dash_note": "A dash means one of the change's two months is missing or a one-month event, or a series break falls between them.",
        "against_note": ("Against FNA covers the last twelve months both have published. The same means equal in each of them, "
                         "and within 0.1 or 2 percent means in each of them."),
        "tile_key": tile_key,
        "data": {**panel_shape, "rows_text": f"{panel_shape['rows']:,}",
                 "sentence": (f"The whole dataset is one file, panel.parquet: {panel_shape['rows']:,} rows, one for each county or office, "
                              f"month and measure, in {panel_shape['columns']} columns and {panel_shape['measures']} measures.")},
        "band": dict(SHUTDOWN),
    }


# --- notes on the numbers ------------------------------------------------------------------

NOTE_FIELDS = ("id", "title", "text")


def general_notes(entries: Any) -> list[dict]:
    """docs/site/known-issues.yaml's `notes`: the notes that apply to every state, in the new
    pages' words. Each has exactly id, title and text."""
    if not isinstance(entries, list):
        raise PageError("known-issues.yaml: `notes` is not a list")
    seen: set[str] = set()
    for i, e in enumerate(entries):
        where = f"known-issues.yaml notes[{i}]"
        if not isinstance(e, dict) or set(e) != set(NOTE_FIELDS) or not all(isinstance(e[k], str) and e[k].strip() for k in NOTE_FIELDS):
            raise PageError(f"{where}: needs exactly {list(NOTE_FIELDS)}, each some text")
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,}", e["id"]) or e["id"] in seen:
            raise PageError(f"{where}: id {e['id']!r} is not a unique lower-case slug of three or more characters")
        seen.add(e["id"])
    return [{k: e[k] for k in NOTE_FIELDS} for e in entries]


def _side(d: float) -> str:
    return f"{abs(d):.1f} percent {'below' if d < 0 else 'above'}"


def _compared(name: str, doc: dict, measures: list[str]) -> dict | None:
    """How the state's count compares with FNA's, measure by measure: the state's count as a
    percent of FNA's by month, a lead sentence, and every month more than 2 percent away,
    each said in a sentence."""
    fns_measures = [m for m in measures if m in FNS_MEASURES and differences(doc["series"][m]["months"])]
    if not fns_measures:
        return None
    by_measure, outside_months, diffs = {}, set(), {}
    for measure in fns_measures:
        months = doc["series"][measure]["months"]
        pairs = differences(months)
        diff = {m: _off(a, b) for m, (a, b) in pairs.items()}
        diffs[measure] = diff
        noun = MEASURE_WORDS[measure]["noun"]
        shared = sorted(pairs)
        out = [m for m in shared if abs(diff[m]) > TOLERANCE_PCT]
        outside_months |= set(out)
        agree = agreement(pairs)
        whole = add_months(shared[0], len(shared) - 1) == shared[-1]  # no month between them is missing
        if len(shared) == 1:
            span = f"the one month both have published, {month_name(shared[0])}"
        elif whole:
            span = f"the {len(shared):,} months both have published, {month_name(shared[0])} to {month_name(shared[-1])}"
        else:
            span = (f"the {len(shared):,} months from {month_name(shared[0])} to {month_name(shared[-1])} in which the two can be compared")
        every = "in that month" if len(shared) == 1 else f"in every one of {span}"
        if agree["kind"] == "same":
            lead = f"{name}'s count of {noun} is the same as FNA's {every}."
        elif not out:
            lead = f"{name}'s count of {noun} is within {agree['pct']:.1f} percent of FNA's {every}."
        elif len(out) == len(shared):
            lead = f"{name}'s count of {noun} is more than 2 percent from FNA's {every}."
        else:
            lead = f"{name}'s count of {noun} is within 2 percent of FNA's in {len(shared) - len(out):,} of {span}."
        if len(shared) == 1:
            lead = lead.replace("in that month", f"in {span}")
        by_measure[measure] = {
            "lead": lead, "agreement": agree,
            "chart": {"title": f"{name}'s count of {noun} as a percent of FNA's, by month", "note": "The shaded band is 98 to 102 percent.",
                      "band": [100.0 - TOLERANCE_PCT, 100.0 + TOLERANCE_PCT], "start": shared[0], "end": shared[-1]},
            "series": [{"month": r["month"], "pct": 100.0 * r["ratio"] if r["ratio"] is not None else None}
                       for r in months if shared[0] <= r["month"] <= shared[-1]],
        }
    outside = []
    for m in sorted(outside_months):
        here = [k for k in fns_measures if m in diffs[k]]
        text = f"In {month_name(m)} {name}'s count of {MEASURE_WORDS[here[0]]['noun']} was {_side(diffs[here[0]][m])} FNA's"
        for k in here[1:]:
            text += f" and its count of {MEASURE_WORDS[k]['noun']} {_side(diffs[k][m])}"
        outside.append({"month": m, "text": text + "."})
    return {"measures": fns_measures, "by_measure": by_measure, "outside": outside,
            "outside_lead": (f"The {number_word(len(outside))} month{'s' if len(outside) != 1 else ''} in which either count is more than "
                             f"2 percent from FNA's {'are' if len(outside) != 1 else 'is'} listed here.") if outside else None}


def _latest_sentence(name: str, doc: dict, measure: str) -> str | None:
    """The months FNA has not yet published, and the months before its counts begin."""
    months = doc["series"][measure]["months"]
    state = sorted(r["month"] for r in months if r["state_value"] is not None)
    fns = sorted(r["month"] for r in months if r["fns_value"] is not None)
    if not state or not fns:
        return None
    parts = []
    ahead = [m for m in state if m > fns[-1]]
    if ahead:
        parts.append(f"FNA's latest month for {name} is {month_name(fns[-1])}. It has not yet published {month_list(ahead)}, "
                     f"so {'those months have' if len(ahead) > 1 else 'that month has'} {name}'s count and nothing to compare it with.")
    elif fns[-1] > state[-1]:
        parts.append(f"{name}'s latest month here is {month_name(state[-1])}. FNA has published through {month_name(fns[-1])}.")
    else:
        parts.append(f"Both counts run through {month_name(state[-1])}.")
    early = [m for m in state if m < fns[0]]
    if early:
        parts.append(f"The FNA counts held here start in {month_name(fns[0])}, so {name}'s earlier months, from {month_name(early[0])}, "
                     f"have nothing to compare with.")
    return " ".join(parts)


def _fetched_sentence(name: str, fetches: list[dict]) -> str | None:
    """When the state's files were fetched: the first and last dates and how many."""
    if not fetches:
        return None
    dates = sorted({f["date"] for f in fetches})
    total, stored = len(fetches), sum(1 for f in fetches if f["stored"])
    when = (f"on {number_word(len(dates))} dates, first on {date_name(dates[0])} and last on {date_name(dates[-1])}" if len(dates) > 1
            else f"on {date_name(dates[0])}")
    text = f"{name}'s files were fetched {when}. {total:,} download{'s' if total != 1 else ''} stored {stored:,} file{'s' if stored != 1 else ''}"
    rest = total - stored
    if rest:
        text += f"; {rest:,} found a file unchanged since the last fetch"
    return text + "."


def _applies_to(doc: dict, measures: list[str], flag: str) -> str:
    """Which of a state's counts and months a flag is on, as a sentence; empty when it is on
    every month of every measure the page draws."""
    carried = {m: sorted(r["month"] for r in doc["series"][m]["months"] if flag in r["flags"]) for m in measures}
    held = {m: sorted(r["month"] for r in doc["series"][m]["months"] if r["state_value"] is not None or r["flags"]) for m in measures}
    on = [m for m in measures if carried[m]]
    every_month = all(carried[m] == held[m] for m in on)
    if every_month and on == measures:
        return ""
    months = sorted({x for m in on for x in carried[m]})
    which = (f"the count{'s' if len(on) > 1 else ''} of {words_list([MEASURE_WORDS[m]['noun'] for m in on])}" if on != measures else None)
    if every_month:
        return f" This applies to {which}."
    return f" This applies to {which + ', ' if which else ''}{month_list(months)}."


def build_notes_state(doc: dict, notes: dict, fetches: list[dict], checked: str) -> dict:
    """One state's section of notes.json: what is counted, how it compares with FNA's count,
    its standing notes and dated events, the months FNA has not published and when its files
    were fetched. Read from the state file `site data` built, its `page` and `flows` blocks
    included, so the notes page says what the state's pages say."""
    st, name = doc["source_id"], doc["name"]
    page = doc["page"]
    measures = [m["key"] for m in page["measures"]]
    opens = page["opens_on"]
    held = sorted(r["month"] for r in doc["series"][opens]["months"] if r["state_value"] is not None)
    nouns = words_list([MEASURE_WORDS[m]["noun"] for m in measures])
    counted = (f"{page['source_sentence']} The site holds {nouns} for each, {month_name(held[0])} to {month_name(held[-1])} "
               f"({len(held):,} months).")
    if doc.get("flows"):
        counted += f" {doc['flows']['title']} are published for the state as a whole and are on a page of their own."

    standing = []
    for key, title in (("ratio", f"How {name}'s count and FNA's differ"), ("series", f"About {name}'s series")):
        text = notes.get(f"{key}_words") or notes.get(key)
        if text:
            standing.append({"id": f"{st}-{key}", "title": title, "text": text})
    seen: dict[str, set[str]] = defaultdict(set)  # flag -> the months of the state's series that carry it
    for m in measures:
        for r in doc["series"][m]["months"]:
            for f in r["flags"]:
                seen[f].add(r["month"])
    by_code = {c: e for e in glossary(sorted(seen)) for c in e["codes"]}
    # A flag of the whole series is a standing note, said once in the glossary's words.
    for f in (f for f in FLAGS if f in seen and FLAGS[f][0] == "series" and f != "state_total"):
        e = by_code[f]
        standing.append({"id": f"{st}-{f.replace('_', '-')}", "title": e["term"], "text": e["text"] + _applies_to(doc, measures, f)})
    for m in page["measures"]:
        if m["clause"]:
            standing.append({"id": f"{st}-{m['key'].replace('_', '-')}", "title": f"Who is counted as {m['noun']}", "text": m["clause"]})

    events = []
    for f in (f for f in FLAGS if f in seen and FLAGS[f][0] in ("event", "band", "coverage", "note")):
        if f in ("after_series_break", "not_reported"):
            continue  # the break's own entry says it; a row with no count is named in the month table
        e = by_code[f]
        months = sorted(seen[f])
        few = len(months) <= 3
        text = e["text"]
        if f == "series_break":
            said = [page["by_measure"][m]["break_sentence"] for m in measures if page["by_measure"][m]["break_sentence"]]
            text = " ".join(dict.fromkeys(said)) or text
        elif f == "shutdown_nov2025":
            text = f"{text} No change on these pages starts or ends on that month."
        elif not few:
            text = f"{text} This applies to {month_list(months)}."
        events.append({"id": f"{st}-{f.replace('_', '-')}", "title": f"{e['term']}, {month_list(months)}" if few else e["term"],
                       "months": months, "text": text})
    events.sort(key=lambda e: (e["months"][0], e["id"]))

    flows = []
    if doc.get("flows"):
        mech = {p["id"]: p for p in doc["mechanism"]}
        for p in doc["flows"]["panels"]:
            paras = [{"id": f"{st}-{p['id']}-{i}", "text": t} for i, t in enumerate(mech[p["id"]]["notes"], start=1)]
            if p["not_drawn"]:
                paras.append({"id": f"{st}-{p['id']}-not-drawn", "text": p["not_drawn"]})
            flows.append({"panel": p["id"], "title": p["title"], "paragraphs": paras})
        anchors = {para["id"] for f in flows for para in f["paragraphs"]}
        loose = [p["note_anchor"] for p in doc["flows"]["panels"] if p["note_anchor"] and p["note_anchor"] not in anchors]
        if loose:
            raise PageError(f"[{st}] chart notes link to paragraphs the notes section does not have: {loose}")

    return {
        "source_id": st, "name": name, "anchor": st,
        "opens_on": opens,
        "counted": counted,
        "comparison": _compared(name, doc, measures),
        "standing": standing,
        "events": events,
        "flows": flows,
        "latest": _latest_sentence(name, doc, opens) if opens in FNS_MEASURES else None,
        "fetched": _fetched_sentence(name, fetches),
        "checked": f"The hand-written notes in this section were last checked on {date_name(checked)}.",
        "links": {"state": f"{name}'s page", "flows": doc["flows"]["title"] if doc.get("flows") else None},
    }


def build_notes(state_docs: list[dict], notes: dict[str, dict], general: Any, fetches: dict[str, list[dict]],
                dictionary_flags: list[str], built_from: dict) -> dict:
    """notes.json: the notes that apply to every state, a section per state with county data
    in order of name, and one glossary of the terms the tables use."""
    entries = general_notes(general)
    states = [build_notes_state(d, notes[d["source_id"]], fetches.get(d["source_id"], []), str(notes[d["source_id"]]["checked"]))
              for d in sorted(state_docs, key=lambda d: d["name"])]
    n = len(entries)
    doc = {
        "title": "Notes on the numbers",
        "intro": ("This page is the full account of what qualifies the numbers on this site. A state's page says the one thing a "
                  f"reader needs beside its chart and links here for the rest. {number_word(n).capitalize()} note{'s' if n != 1 else ''} "
                  f"appl{'y' if n != 1 else 'ies'} to every state, and each state with county data has a section."),
        "general": entries,
        "states": states,
        "glossary": glossary(dictionary_flags),
        "glossary_intro": "The terms the month tables use, with the name each has in the download in parentheses.",
        "band": dict(SHUTDOWN),
    }
    check_words({k: v for k, v in doc.items()}, "notes.json")
    return {**doc, "built_from": built_from}


def checked(block: Any, where: str) -> Any:
    """The block, after the build's refusal of a word the pages do not use."""
    try:
        check_words(block, where)
    except WordsError as e:
        raise PageError(str(e)) from None
    return block
