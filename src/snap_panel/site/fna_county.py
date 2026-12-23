"""FNA's own count of a county, office or tribe, beside the state's (docs/site/data.md).

FNA publishes county counts for January and July only, in its FNS-388A file
(parse/fns_county_biannual.py). A row of the panel is set beside FNA's figure only where the
two cover the same places:

- a row with a county of its own, FNA's rows on that county;
- a row of several counties FNA lists one by one, their sum;
- an office, a tribe or a joint agency, the project areas crosswalk/fna_rows.py names;
- two counties FNA gives one figure for, their two rows added (`together`).

It is read at the latest month both have a count of people for, from January 2023. A state FNA
gives no county figures for, and a row nothing above matches, has a reason in place of figures.
`fna_county` in docs/site/state-notes.yaml holds what a person found by looking: a state or a
county not compared and why, and what is known of a difference. Those are about the month
`about` names. In a later month they say nothing, so they are not printed with one, and the
build names them until someone has looked again. Two things hold in every month: a pair FNA gives
one figure for (`together`), and a state's reason (`none`) that has no `about`.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Iterable

import polars as pl

from snap_panel.crosswalk.fna_rows import UNIT_ROWS
from snap_panel.site.words import MINUS, count, month_name, signed_pct, words_list

FIRST_MONTH = "2023-01"
# Under this many people a percentage would make much of a few, so a difference is a number of people.
SMALL = 200
CLOSE_PCT, WIDE_PCT = 5.0, 10.0
WIDEST_NAMED = 4
FIELDS = {"about", "none", "not_compared", "notes", "together"}


class FnaCountyError(ValueError):
    pass


class FnaCounties:
    """FNA's figures for people, by project area and by county, from January 2023."""

    def __init__(self, frame: pl.DataFrame):
        rows = frame.filter((pl.col("measure") == "persons") & (pl.col("month") >= FIRST_MONTH))
        self.by_code: dict[tuple[str, str], list[int | None]] = defaultdict(list)
        self.by_county: dict[tuple[str, str], list[int | None]] = defaultdict(list)
        self.states: set[str] = set()  # those with a figure for some county
        for r in rows.iter_rows(named=True):
            self.by_code[r["fns_code"], r["month"]].append(r["value"])
            if r["county_fips"] is not None:
                self.by_county[r["county_fips"], r["month"]].append(r["value"])
                self.states.add(r["state_fips"])
        self.months = sorted({m for _, m in self.by_code}, reverse=True)
        # A file can lack a whole state (Virginia, July 2025), so each code is looked for in its state's own newest month.
        newest: dict[str, str] = {}
        for code, m in self.by_code:
            newest[code[:2]] = max(m, newest.get(code[:2], m))
        gone = sorted(c for codes in UNIT_ROWS.values() for c in codes if (c, newest.get(c[:2])) not in self.by_code)
        if gone:
            raise FnaCountyError(f"crosswalk/fna_rows.py names project areas FNA's county file does not have in the newest month of their state: {gone}")

    @staticmethod
    def _sum(groups: Iterable[list[int | None] | None]) -> int | None:
        """The sum of every row, or None where a row or a whole group has no figure."""
        out = 0
        for g in groups:
            if not g or None in g:
                return None
            out += sum(g)
        return out

    def figure(self, uid: str, counties: Iterable[str], month: str) -> int | None:
        if uid in UNIT_ROWS:
            return self._sum(self.by_code.get((c, month)) for c in UNIT_ROWS[uid])
        counties = list(counties)
        return self._sum(self.by_county.get((c, month)) for c in counties) if counties else None


def _own(unit: dict, month: str) -> int | None:
    r = next((r for r in unit["paths"].get("persons", ()) if r["month"] == month), None)
    return r["value"] if r and r["usable"] else None


def difference(state: int, fna: int) -> str:
    """The table's cell: a percent, or a number of people where FNA counts under SMALL."""
    if state == fna:
        return "the same"
    if fna >= SMALL and round(abs(100.0 * (state / fna - 1.0)), 1) > 0:
        return signed_pct(100.0 * (state / fna - 1.0))
    n = state - fna
    return f"{'+' if n > 0 else MINUS}{count(abs(n))} {'person' if abs(n) == 1 else 'people'}"


def county_checks(st: str, state_name: str, state_fips: str, units: dict[str, dict], shared: Iterable[str], notes: dict,
                  fna: FnaCounties) -> dict[str, dict]:
    """source_unit_id -> `month`, `value`, `fna_value`, `text` (the difference), `name` (where the
    figure is of two counties) and `note`; or `why`, a sentence, where nothing is compared.
    units: the state's unit files by id. shared: the rows that serve a county another also serves."""
    entry = notes.get("fna_county") or {}
    stray = sorted(set(entry) - FIELDS)
    named = {*(entry.get("not_compared") or {}), *(entry.get("notes") or {}), *(u for t in entry.get("together") or () for u in t["units"])}
    if stray or (named and "about" not in entry) or named - set(units):
        raise FnaCountyError(f"[{st}] state-notes.yaml fna_county: fields {stray}, rows the state does not have {sorted(named - set(units))}, "
                             f"or no `about`, the month its entries are about")
    about = entry.get("about")
    together = {u: t for t in entry.get("together") or () for u in t["units"]}
    shared = set(shared)
    out = {}
    for uid, unit in units.items():
        if entry.get("none") and about is None:  # how the state counts, in every month
            out[uid] = {"why": entry["none"]}
            continue
        group = together.get(uid)
        rows = [units[u] for u in group["units"]] if group else [unit]
        if uid not in UNIT_ROWS and (uid in shared or not unit["is_place"]):
            places = []
        else:
            places = [c for u in rows for c in ([u["county_fips"]] if u["county_fips"] else [m["fips"] for m in u["member_counties"]])]
        found = None
        for month in fna.months:
            own = [_own(u, month) for u in rows]
            # Two counties FNA gives one figure for: it is on one of them, and the other has none.
            theirs = fna.figure(uid, places, month) if not group else fna.figure("", [group["county"]], month)
            if None not in own and theirs:
                found = {"month": month, "value": sum(own), "fna_value": theirs, "text": difference(sum(own), theirs),
                         "name": group["name"] if group else None, "note": None}
                break
        # A reason about one month holds until the place has a later figure of FNA's to compare.
        if entry.get("none") and (found is None or found["month"] <= about):
            out[uid] = {"why": entry["none"]}
            continue
        if found is None:
            out[uid] = {"why": (f"FNA's county file gives only statewide figures for {state_name}, so the check is on the state's total."
                                if state_fips not in fna.states else "The check here is on the state's total.")}
            continue
        if found["month"] == about:
            if uid in (entry.get("not_compared") or {}):
                out[uid] = {"why": entry["not_compared"][uid], "doubted": True}
                continue
            found["note"] = group["note"] if group else (entry.get("notes") or {}).get(uid)
        out[uid] = found
    return out


def out_of_date(st: str, notes: dict, fna: FnaCounties) -> str | None:
    """The build's line where a person's findings are about a month FNA has since followed."""
    about = (notes.get("fna_county") or {}).get("about")
    if about and fna.months and fna.months[0] > about:
        return (f"[{st}] state-notes.yaml fna_county is about {month_name(about)} and FNA's county file now has {month_name(fna.months[0])}: "
                f"its notes are not printed beside the later month; look again")
    return None


def state_summary(checks: dict[str, dict], names: dict[str, str], words: dict[str, str], state_name: str) -> dict | None:
    """The state page's sentence on its places (checks: theirs alone) against FNA's: `text`, `strong` (the figures it sets
    in bold) and `links` (the rows it names, by id). Or the state's own reason, where none of its rows is compared."""
    compared = {u: c for u, c in checks.items() if "fna_value" in c}
    if not compared:
        why = {c["why"] for c in checks.values()}
        if len(why) != 1:
            return None
        return {"text": next(iter(why)).replace(", so the check is on the state's total.", "."), "strong": [], "links": []}
    # A row FNA counts few people in would lend its percentage more weight than it has.
    apart = {u: 100.0 * abs(c["value"] - c["fna_value"]) / c["fna_value"] for u, c in compared.items() if c["fna_value"] >= SMALL}
    if not apart:
        return None
    months = sorted({compared[u]["month"] for u in apart})
    near = sum(1 for d in apart.values() if d <= CLOSE_PCT)
    typical = statistics.median(apart.values())
    many, one = words["many"], words["one"]
    when = (f"In {month_name(months[0])}, its latest usable month here," if len(months) == 1
            else f"In its latest usable month for each ({' or '.join(map(month_name, months))}),")
    said = "the same as FNA's" if round(typical, 1) == 0 else f"{typical:.1f} percent from FNA's"
    held = f"all {len(apart)}" if near == len(apart) else f"{near} of {len(apart)}"
    few = f" with at least {SMALL} people" if len(apart) < len(compared) else ""
    text = [f"FNA also publishes counts by county, for January and July only. {when} the typical {one}'s count was {said}, and {held} "
            f"compared{few} were within {CLOSE_PCT:.0f} percent."]
    strong, links = [said.removesuffix(" as FNA's").removesuffix(" from FNA's"), held], []
    wide = sorted((u for u, d in apart.items() if d > WIDE_PCT), key=lambda u: (-apart[u], names[u]))[:WIDEST_NAMED]
    if wide:
        said_of = [f"{names[u]} ({apart[u]:.0f} percent)" for u in wide]
        text.append(f"The widest {'gap is' if len(wide) == 1 else 'gaps are'} in {words_list(said_of)}.")
        links += [{"text": names[u], "source_unit_id": u} for u in wide]
    doubted = sorted((u for u, c in checks.items() if c.get("doubted")), key=lambda u: names[u])
    if doubted:
        text.append(f"FNA's own figure appears to be wrong for {words_list([names[u] for u in doubted])}.")
        links += [{"text": names[u], "source_unit_id": u} for u in doubted]
    return {"text": " ".join(text), "strong": strong, "links": links}

