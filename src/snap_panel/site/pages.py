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
from decimal import ROUND_HALF_UP, Decimal
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Collection, Iterable

from snap_panel.crosswalk.states import STATE_FIPS
from snap_panel.panel import BASELINE_MONTH
from snap_panel.periods import BAD_END_FLAGS
from snap_panel.site.dictionary import FLAGS, measure_clause
from snap_panel.site.words import (
    COMPARED_BEFORE, EVENT_ASIDES, GLOSSARY, corrected_names, glossary_term, EVENT_LABELS, EVENT_SENTENCES, EVENT_TERMS_MANY, EVENT_WORDS, FIRST_RELEASE, FNA_BEFORE, FNA_FULL, SAID_ONCE, FNA_NONE, FNA_NOT_YET, MEASURE_WORDS, SERIES_SAID_ONCE, WordsError, add_months,
    JUMP_OR_DIP, MINUS, check_words, count, date_name, directed, flag_phrase, glossary, month_list, month_name, number_word, signed_number,
    Whose, signed_pct, word_count, words_list,
)

EVENT = frozenset(BAD_END_FLAGS)
if EVENT != set(EVENT_WORDS):
    raise RuntimeError("site/words.py EVENT_WORDS and periods.BAD_END_FLAGS name different flags")
FIRST_RELEASE_FLAGS = frozenset({"fns_preliminary", "fns_initial"})
FNS_MEASURES = ("persons", "households")  # the measures FNA publishes by state
TOLERANCE_PCT = 2.0  # the reconciliation tolerance (AGENTS.md, decided 2026-10-02)
OUTSIDE_AS_SENTENCES = 3  # the notes page lists this many months apart from FNA's as sentences; more are a table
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
    unfiled: bool = False  # no count, and no archived file holds the month (`unfiled_months`)


def state_rows(series_months: list[dict], unfiled: Collection[str] = frozenset()) -> dict[str, Row]:
    """unfiled: the state's months no archived file holds (`source_unit_rows_unfiled`)."""
    return {r["month"]: Row(r["state_value"], frozenset(r["flags"]), r["segment"], r["usable"], r["month"] in unfiled) for r in series_months}


def path_rows(path: list[dict], unfiled: Collection[str] = frozenset()) -> dict[str, Row]:
    """unfiled: the row's months no archived file holds (`unfiled_months`)."""
    return {r["month"]: Row(r["value"], frozenset(r["flags"]), r["segment"], r["usable"], r["month"] in unfiled) for r in path}


# A row with no count (`not_reported`) is of one of two kinds, told apart by the file it cites.
# Where it cites one, that archived file does not print the month (Kansas's and Hawaii's reports
# that stop short): no count was published. Where it cites none (`raw_sha256` null), no archived
# file holds the month, and the page says so in these words. The source may have published it and
# overwritten it before a copy was kept (Vermont's August 2025) or never published it (Vermont's
# October and November 2025, Indiana's county reports for April to June 2026); the panel cannot
# tell which.
NO_FILE = "No file in the archive has {whose} count for this month"


def unfiled_months(raw_months: Iterable[dict], measure: str) -> set[str]:
    """The months of a measure in which a row has no count and cites no archived file. raw_months:
    a unit file's `months`, the row's panel rows."""
    return {r["month"] for r in raw_months
            if r["measure"] == measure and r["value"] is None and r["raw_sha256"] is None and "not_reported" in r["flags"]}


def unit_rows_unfiled(raw_by_unit: Iterable[Iterable[dict]]) -> dict[str, set[str]]:
    """Per measure, the months in which no archived file holds any of the state's unit rows: some
    row has no count and cites no file, and no row of the month cites one. It reads the unit rows
    only, not the state's own statewide row, which may be archived for the month (Indiana's is,
    in months no county report is); so a chart says such a month has no archived county report,
    not no archived report. raw_by_unit: each unit row's panel rows."""
    none: dict[str, set[str]] = defaultdict(set)
    cited: dict[str, set[str]] = defaultdict(set)
    for raw in raw_by_unit:
        for r in raw:
            if r["raw_sha256"] is not None:
                cited[r["measure"]].add(r["month"])
            elif r["value"] is None and "not_reported" in r["flags"]:
                none[r["measure"]].add(r["month"])
    return {m: none[m] - cited[m] for m in none}


def source_unit_rows_unfiled(unit_docs: dict[str, dict]) -> dict[str, set[str]]:
    """`unit_rows_unfiled` over a state's unit files."""
    return unit_rows_unfiled(d["months"] for d in unit_docs.values())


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
        lo, hi = min(a, b), max(a, b)
        between = sorted(m for m, r in rows.items() if lo < m <= hi and "series_break" in r.flags)
        return None, ("break", between[0] if between else None)
    for m in (a, b):
        if rows[m].flags & EVENT:
            return None, ("event", m)
        if not rows[m].usable:
            return None, ("incomplete", m)
    if ra.value == 0:
        return None, ("zero", a)
    return 100.0 * (rb.value / ra.value - 1.0), None


# A table's note says `change`'s reasons in this order, a break, then a month with no complete
# count, then a one-month event, as the sentence on what a dash means lists them.
DASH_KINDS = ("break", "missing", "partial", "incomplete", "zero", "event")


def column_reasons(why: list[tuple[str | None, str | None, bool]]) -> list[str] | None:
    """The reasons a table's note gives for a change no row can print, or None where a row
    prints it and the column stays. `why` holds, for each row, the kind of its reason, the
    reason's words (None where the row prints the change) and whether the row has a count in
    the headline month. The reasons are the ones given by the rows with a count in that month,
    since a row with none has no change to print whatever its reason; where no row has one,
    every row's. Each is said once, though two kinds may share words (a partial month and an
    incomplete count), in the order of DASH_KINDS."""
    if not why or any(reason is None for _, reason, _ in why):
        return None
    counted = [(kind, reason) for kind, reason, has in why if has] or [(kind, reason) for kind, reason, _ in why]
    ordered = sorted(set(counted), key=lambda kr: (DASH_KINDS.index(kr[0]), kr[1]))
    return list(dict.fromkeys(reason for _, reason in ordered))


def unprinted_sentence(month: str, reasons: list[str]) -> str:
    """The note's sentence for a change column left out. One reason is every row's. Two or more
    are each some rows', so the sentence says each row has one of them."""
    if len(reasons) == 1:
        return f"No change from {month_name(month)} is printed because {reasons[0]}."
    return f"No change from {month_name(month)} is printed because in each row {words_list(reasons, 'or')}."


def reason_words(reason: tuple[str, str | None], rows: dict[str, Row], direction=None,
                 copied: dict[str, CopiedRow] | None = None) -> str:
    """copied: the row's own months left out as copies (`copied_rows`), which say so."""
    kind, m = reason
    if kind == "partial" and m in (copied or {}):
        return copy_reason(copied[m])
    if kind == "break":
        return f"the two months are on either side of the {month_name(m)} break" if m else "the two months are in different series"
    if kind == "missing":
        if m in rows and rows[m].unfiled:
            return f"no file in the archive has the count for {month_name(m)}"
        return f"there is no count for {month_name(m)}"
    if kind in ("partial", "incomplete"):
        return f"the count for {month_name(m)} is incomplete"
    if kind == "zero":
        return f"the count for {month_name(m)} is zero"
    flag = next(f for f in BAD_END_FLAGS if f in rows[m].flags)
    return directed(EVENT_WORDS[flag].format(month=month_name(m)), [m], direction or {k: r.value for k, r in rows.items()})


NO_BASE = "there is no month to measure the change from"
NO_SHARED_MONTH = "no month has both the state's count and FNA's"


def change_or_reason(rows: dict[str, Row], a: str | None, b: str, direction=None,
                     copied: dict[str, CopiedRow] | None = None) -> tuple[float | None, str | None]:
    """The one rule for every change this site writes, on a page or in a data file
    (`site/data.py` calls it for each change in a state's and a unit's file): the percent
    change from month a to month b, or None and the reason in the words the page prints beside
    a dash. A change is a number only where both months have a complete count in one series
    and neither is a one-month event (`change`). direction: the series that says whether an
    event month is a jump or a dip (`unit_direction`), where it is not rows'."""
    if a is None:
        return None, NO_BASE
    pct, why = change(rows, a, b)
    return pct, reason_words(why, rows, direction, copied) if why else None


def changes(rows: dict[str, Row], hm: str, direction=None, copied: dict[str, CopiedRow] | None = None) -> list[dict]:
    """The changes printed beside a count for month hm: from twelve months earlier and, where
    that is another month and hm is after it, from July 2025. direction: the series that says
    whether an event month is a jump or a dip (`unit_direction`), where it is not rows'.
    copied: a row's own months left out as copies, whose reason says so, as `change_or_reason`'s
    does for the same row in its file."""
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
            "reason": reason_words(why, rows, direction, copied) if why else None,
            "reason_kind": why[0] if why else None,
        })
    return out


def narrow_change(chs: list[dict]) -> dict:
    """The one change the home table's change column prints at phone width, where the column
    from July 2025 is left out: the first of the headline's changes (`changes`) that can be
    printed, as a state's map takes it (`change_key`). The change from twelve months earlier is
    the column's own, so it has no label; the change from July 2025, standing in for it (a
    state whose latest month is November 2026, twelve months after the shutdown month), is
    labeled in its cell with the month it runs from. Where neither can be printed, no change.
    FNA's rows, for the states with no page, take theirs the same way."""
    c = next((c for c in chs if c["pct"] is not None), None)
    if c is None:
        return {"pct": None, "from_month": None, "label": None}
    return {"pct": c["pct"], "from_month": c["from_month"],
            "label": None if c["key"] == "twelve_months" else f"from {month_name(c['from_month'])}"}


def dash_note(chs: list[dict]) -> str | None:
    """Why the headline's dashes are dashes, each reason once, in the order of DASH_KINDS, so a
    one-month event, whose words may carry a clause of their own, is said last."""
    reasons = [r for _, r in sorted({(DASH_KINDS.index(c["reason_kind"]), c["reason"]) for c in chs if c["reason"]})]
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


# The measures a `both` entry of ratio_check speaks of together.
BOTH_MEASURES = ("persons", "households")


def _decimals(x: Any) -> int:
    """The places a figure is printed to: a float's as written in the YAML, or a string's,
    where a trailing zero is printed ("4.10", which YAML would read as 4.1)."""
    text = x if isinstance(x, str) else repr(x)
    return len(text.split(".")[1]) if isinstance(x, (float, str)) and "." in text else 0


def _figure(x: Any) -> Decimal:
    """A figure as written in a check: a string as printed ("4.10"), a number as YAML read it."""
    return Decimal(x) if isinstance(x, str) else Decimal(repr(x))


def _rounded(x: float, places: int) -> Decimal:
    """x as a reader rounds it to `places` decimals: on its decimal value, half away from zero
    (0.25 is 0.3, 0.45 is 0.5, -0.25 is -0.3). A zero compares equal whatever its sign."""
    return Decimal(repr(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _on_side(value: float, lo: Any, hi: Any) -> bool:
    """Whether a difference is on the side of FNA its range names, compared exactly: a range
    that starts at or above 0 holds no month below it, and one that ends at or below 0 none
    above it, however near 0 the month rounds ("0 to 3 percent above" is false of a month 0.4
    below)."""
    return not (_figure(lo) >= 0 and value < 0) and not (_figure(hi) <= 0 and value > 0)


def check_claims(where: str, checks: list[dict], pairs: dict[str, tuple[int, int]] | list[dict[str, tuple[int, int]]]) -> None:
    """Stop the build when a figure in a hand-written sentence no longer matches the series.
    A check is one claim about the percent difference of the state's count from FNA's over
    the months both have, narrowed by `from`, `to` or `months`, less the months in `except`:

    - `same: true`: the two counts are equal;
    - `within: x` or `upto: x`: the difference is x percent or less;
    - `between: [lo, hi]` with `side: above|below`: the difference on that side is from lo
      to hi;
    - `is: x` with `side`: the difference on that side, rounded as x is written, is x (a
      point figure, "7 percent below");
    - `beyond: x`, with or without `side`: the difference is more than x;
    - `outside: [months]`: the months more than 2 percent apart are exactly these.

    A threshold is compared exactly as written: 2.4 percent is not "up to 2", and 2.04 is
    "more than 2 percent" from FNA's though it prints as 2.0. So is the side of FNA a range
    names: a point figure, or a range that starts at 0 or more, holds no month on the other
    side of FNA's from the one it names, and a range that ends at 0 or less holds none on the
    side it names, however near 0 the month rounds. Only sizes are rounded, as a
    reader rounds them (half away from zero, on the decimal value), to the places the
    sentence prints. A point figure (`is`) is the month's difference so rounded. A range's
    two bounds (`between`) are the smallest and largest difference over its months so
    rounded (3.14 is "to 3.1", and neither "to 3.2" nor "to 3.0"; decided 2026-12-04).
    Write a figure with a trailing zero as a string ("4.10"). A range under `share: most`
    says where most months lie, not where the series ends, so it is a threshold and compared
    exactly. `share: most` asks for more than half of the months instead of all of them. A
    month under `except` that satisfies the claim is refused too, so an exception that has
    stopped being one does not stay in a sentence.

    pairs is one measure's month -> (state's count, FNA's), or a list of them, one per
    measure, for a sentence that gives one figure for several measures (`both` under
    `ratio_check`): every claim must hold in each, and a range's bounds are the smallest and
    largest difference over all of them."""
    known = {"same", "within", "upto", "between", "is", "beyond", "outside"}
    for c in checks:
        kinds = sorted(known & set(c))
        extra = sorted(set(c) - known - {"side", "from", "to", "months", "except", "share"})
        if len(kinds) != 1 or extra:
            raise PageError(f"{where}: a check is one of {sorted(known)}: {c}")
        kind = kinds[0]
        ranged = []  # the differences a range's bounds are read from, over every series
        for one in pairs if isinstance(pairs, list) else [pairs]:
            ranged += _check_one(where, c, kind, one)
        if kind == "between" and c.get("share") != "most":
            lo, hi = c["between"]
            ends = (_rounded(min(ranged), _decimals(lo)), _rounded(max(ranged), _decimals(hi)))
            if ends != (_figure(lo), _figure(hi)):
                raise PageError(f"{where}: the sentence's range is {lo} to {hi} ({c}); at the places it prints, the series runs "
                                f"from {ends[0]} to {ends[1]}")


def _check_one(where: str, c: dict, kind: str, pairs: dict[str, tuple[int, int]]) -> list[float]:
    """One check of `check_claims` over one measure's months; for a range, the differences on its
    side in the months it covers, for the caller to read the bounds from."""
    diff = {m: _off(a, b) for m, (a, b) in pairs.items()}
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
        return []
    side = {"above": 1.0, "below": -1.0, None: None}.get(c.get("side"), 0.0)
    if side == 0.0 or (kind in ("between", "is") and side is None):
        raise PageError(f"{where}: the check {c} needs side: above or below")

    def holds(m: str) -> bool:
        if kind == "same":
            return pairs[m][0] == pairs[m][1]
        if kind in ("within", "upto"):
            return abs(diff[m]) <= float(c[kind])
        if kind == "between":
            lo, hi = c["between"]
            if c.get("share") == "most":
                return float(lo) <= side * diff[m] <= float(hi)
            v = side * diff[m]
            return _on_side(v, lo, hi) and _rounded(v, _decimals(lo)) >= _figure(lo) and _rounded(v, _decimals(hi)) <= _figure(hi)
        if kind == "is":
            v = side * diff[m]
            return _on_side(v, c["is"], "inf") and _rounded(v, _decimals(c["is"])) == _figure(c["is"])
        return (abs(diff[m]) if side is None else side * diff[m]) > float(c["beyond"])

    months = [m for m in window if m not in excepted]
    bad = [m for m in months if not holds(m)]
    if (len(bad) * 2 >= len(months)) if c.get("share") == "most" else bad:
        raise PageError(f"{where}: the sentence's figures no longer match the series ({c}); months that differ: {bad[:6]}")
    stale = [m for m in excepted if m in window and holds(m)]
    if stale:
        raise PageError(f"{where}: the sentence excepts {stale}, which no longer differ from the rest ({c})")
    return [side * diff[m] for m in months] if kind == "between" else []


def check_months_held(where: str, check: dict, series_months: list[dict]) -> None:
    """Stop the build when a hand-written sentence's count of the months a state's series holds no
    longer matches it (Vermont's `series`: "25 of the 43 months from April 2023 to October 2026 are
    in no archived copy"). The check names any of `first` and `last`, the first and latest months
    with a state count, `months`, how many months run from the one to the other, `held`, how many
    of them have a state count, and `missing`, how many have none; a new month archived moves
    `last` and `months`, and a month filled or lost moves `held` or `missing`."""
    held = sorted(r["month"] for r in series_months if r["state_value"] is not None)
    if not held:
        raise PageError(f"{where}: the series has no month with a state count")
    span = sum(1 for r in series_months if held[0] <= r["month"] <= held[-1])
    found = {"first": held[0], "last": held[-1], "months": span, "held": len(held), "missing": span - len(held)}
    if not check or set(check) - set(found):
        raise PageError(f"{where}: a check names some of {sorted(found)}: {check}")
    said = {k: str(v) if k in ("first", "last") else v for k, v in check.items()}
    if any(said[k] != found[k] for k in said):
        raise PageError(f"{where}: the sentence says {said}; the series has {({k: found[k] for k in said})}")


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
    where = f"[{st}] state-notes.yaml short.{measure}"
    every_month(where, text, checks)
    figures_said(where, text, checks)
    check_claims(where, checks, pairs)
    return text


def figures_said(where: str, text: str, checks: list[dict]) -> None:
    """Stop the build when a check's range or point figure is not in the sentence it guards: the
    check reads the series, and the sentence must print what the check reads ("0.3 to 2.2"
    checked as `between: [0.3, 2.2]`). A bound of 0 says a side, which a sentence says in words,
    and a threshold (`upto`, `within`, `beyond`) may be looser than the figure a sentence prints
    ("up to 10.1", the largest month 10.13), so neither is read."""
    for c in checks:
        figures = list(c.get("between", [])) + ([c["is"]] if "is" in c else [])
        for f in figures:
            said = str(f).lstrip("-") if isinstance(f, str) else repr(abs(f))
            if _figure(said) != 0 and not re.search(rf"(?<![\d.]){re.escape(said)}(?!\.?\d)", text):
                raise PageError(f"{where}: the check {c} reads {said}, which the sentence does not print")


def every_month(where: str, text: str, checks: list[dict]) -> None:
    """A sentence that says "every month" is checked over every month the two counts share:
    one of its checks has no `share` and no `months`, and every month its `from`, `to` and
    `except` name is named in the sentence too."""
    if not re.search(r"\bevery month\b", text):
        return
    named = set(months_named(text))
    for c in checks:
        bounds = [str(c[k]) for k in ("from", "to") if k in c] + [str(m) for m in c.get("except", [])]
        if "share" not in c and "months" not in c and "outside" not in c and set(bounds) <= named:
            return
    raise PageError(f"{where} says \"every month\", and no check covers every month the two counts share "
                    f"except the months the sentence names")


def comparison(name: str, measure: str, rows: dict[str, Row], series_months: list[dict], direction=None) -> dict:
    """One sentence comparing the state's count with FNA's for the latest month both have a
    count for that is no event in the state's series, to one pattern: the month and why it is
    the month, the two counts, and the difference in percent. FNA's first mention is its whole
    name. Where the difference rounds to 0.0 percent it is given as a count, and where the two
    counts are equal the sentence says so and gives no difference. direction: the series that
    says whether an event month is a jump or a dip (`state_direction`), where it is not rows'."""
    words = MEASURE_WORDS[measure]
    noun = words["noun"]
    fns = {r["month"]: r for r in series_months if r["fns_value"] is not None}
    both = [m for m in fns if point_ok(rows.get(m)) and rows[m].value and fns[m]["fns_value"]]
    if measure not in FNS_MEASURES or not fns:
        return {"month": None, "sentence": f"{FNA_FULL} publishes no monthly count of {noun} by state, so this is {name}'s count alone."}
    if not both:
        return {"month": None, "sentence": f"{FNA_FULL} has published no count of {noun} for a month {name}'s count can be compared with."}
    m = max(both)
    named = False  # whether the aside has given FNA's whole name
    if m == max(fns):
        aside, named = f"the latest month {FNA_FULL} has published", True
    else:
        # The later months both have a count for, each kept out by a one-month event in the state's series.
        later = [k for k in sorted(fns) if k > m and rows.get(k) is not None and rows[k].value is not None]
        kinds = {next((f for f in BAD_END_FLAGS if f in rows[k].flags), None) for k in later}
        if not later:
            aside = "the latest month both have published"
        elif len(later) == 1 and None not in kinds:
            (flag,) = kinds
            event = directed(COMPARED_BEFORE[flag].format(name=name), later, direction or {k: r.value for k, r in rows.items()})
            aside = f"the month before {event}" if later == [add_months(m, 1)] else f"the latest month before {event} in {month_name(later[0])}"
        else:
            aside = "the latest month in which the two can be compared"
    first = bool(set(fns[m]["fns_flags"]) & FIRST_RELEASE_FLAGS)
    a, b = rows[m].value, fns[m]["fns_value"]
    d = _off(a, b)
    fna = "FNA" if named else FNA_FULL
    if a == b:
        versus = f"and {fna} the same" + (", in a first release" if first else "")
    else:
        versus = f"and {fna} {count(b)}" + (" in a first release" if first else "") + f", a difference of {difference_size(a, b, measure)}"
    sentence = f"In {month_name(m)}, {aside}, {name} counted {count(a)} {noun} {versus}."
    return {"month": m, "fns_value": b, "state_value": a, "difference_pct": d, "difference": a - b, "first_release": first,
            "sentence": sentence}


def difference_size(a: int, b: int, measure: str, signed: bool = False) -> str:
    """How far a state's count a is from FNA's b, as the comparison sentence says it and the home
    table prints it: in percent to a tenth ("9.8 percent", or "+9.8%" signed), and as a count
    where the percent rounds to 0.0 ("4 people", or "−4 people" signed)."""
    d = _off(a, b)
    if round(abs(d), 1) > 0:
        return signed_pct(d) if signed else f"{abs(d):.1f} percent"
    apart = abs(a - b)
    size = f"{apart:,} {MEASURE_WORDS[measure]['one'] if apart == 1 else MEASURE_WORDS[measure]['noun']}"
    return f"{'+' if a > b else MINUS}{size}" if signed else size


# --- a state's page -----------------------------------------------------------------------


def row_words(notes: dict) -> dict[str, str]:
    """The state's word for its rows, singular and plural (`rows` in state-notes.yaml)."""
    words = notes.get("rows") or DEFAULT_ROWS
    if set(words) != {"one", "many"} or not all(isinstance(v, str) and v for v in words.values()):
        raise PageError(f"state-notes.yaml rows must give one and many: {words}")
    return dict(words)


def places_text(places: int, single: int, words: dict[str, str], cities: list[str] | tuple[str, ...] = ()) -> str:
    """How many places a state has, in its own word: "67 counties", "54 offices", "83
    counties and 2 combined rows" where some rows of a state of counties cover several, and
    "23 counties and Baltimore City" where some of its rows are independent cities."""
    if words != DEFAULT_ROWS:
        return f"{places:,} {words['one'] if places == 1 else words['many']}"
    counties = single - len(cities)
    parts = [f"{counties:,} {'county' if counties == 1 else 'counties'}", *cities]
    multi = places - single
    if multi:
        parts.append(f"{multi:,} combined row{'s' if multi != 1 else ''}")
    return words_list(parts)


def rows_heading(n_places: int, single: int, words: dict[str, str], cities: list[str] | tuple[str, ...] = (), others: int = 0) -> tuple[str, str]:
    """The heading of a state's table of rows and the noun its "Show all" counts by. The number
    is the table's rows, and the words say what they are: "Counties (15)" over "counties",
    "Counties and Baltimore City (24)", "Offices and one other row (55)", "Counties, combined
    rows and four other rows (88)", each over "rows". `others` is the rows that are no place."""
    parts = [words["many"].capitalize()]
    if words == DEFAULT_ROWS:
        parts += list(cities)
        if single != n_places:
            parts.append("combined rows")
    if others:
        parts.append(f"{number_word(others)} other row{'s' if others != 1 else ''}")
    return f"{words_list(parts)} ({n_places + others:,})", (words["many"] if len(parts) == 1 else "rows")


def files_once(lists: list[list[dict]]) -> dict | None:
    """Where every month of a table was read from the same file or files, the sentence that says
    so once, in the table's note, and the files: the page then prints no column that would repeat
    one link on every row (New York's on 297). Up to three files are named, each a link on the
    page; more are counted ("the same 56 files") and listed behind the count. None where the
    months differ, where one has no file, or where the table has under two months."""
    if len(lists) < 2 or not lists[0] or any(l != lists[0] for l in lists):
        return None
    files = lists[0]
    what = "Every month's counts in this table"
    text = fna_source(files, what) if len(files) <= 3 else f"{what} were read from the same {len(files):,} files."
    return {"text": text, "paths": [f["path"] for f in files]}


def independent_cities(units: list[dict], notes: dict, words: dict[str, str]) -> list[str]:
    """The rows of a state of counties that are independent cities (the Census names a county
    equivalent "... city"), in words: `city_words` in state-notes.yaml where the state's own
    source names it otherwise ("the City of St. Louis"), else the Census name ("Baltimore City")."""
    if words != DEFAULT_ROWS:
        return []
    said = notes.get("city_words") or {}
    out = []
    for u in units:
        name = u.get("county_name") or ""
        if u["is_place"] and u["county_fips"] and name.endswith(" city"):
            out.append(said.get(u["source_unit_id"]) or f"{name[:-5]} City")
    stray = sorted(set(said) - {u["source_unit_id"] for u in units if (u.get("county_name") or "").endswith(" city")})
    if stray:
        raise PageError(f"state-notes.yaml city_words names rows that are not independent cities: {stray}")
    return out


def counties_of(unit: dict) -> list[str]:
    return ([unit["county_fips"]] if unit["county_fips"] else []) + list(unit["member_county_fips"])


def sharing(units: list[dict]) -> dict[str, dict[str, list[str]]]:
    """row -> {county -> the other rows that also cover it}, for the place rows that share a
    county with another row (Illinois's two offices in Kane County and two in Madison)."""
    cover: dict[str, list[str]] = defaultdict(list)
    for u in units:
        if u["is_place"]:
            for c in counties_of(u):
                cover[c].append(u["source_unit_id"])
    out: dict[str, dict[str, list[str]]] = {}
    for u in units:
        if u["is_place"]:
            shared = {c: [o for o in cover[c] if o != u["source_unit_id"]] for c in counties_of(u) if len(cover[c]) > 1}
            if shared:
                out[u["source_unit_id"]] = shared
    return out


# The words the Census puts after a county's own name ("Marion County", "Acadia Parish", "Capitol
# Planning Region"), and the words after a name that make it a county or a city where a row's
# name is compared with another's ("Baltimore Co" and "Baltimore City" are both Baltimore).
COUNTY_SUFFIX = re.compile(r" (County|Parish|Borough|Census Area|City and Borough|Municipality|Planning Region)$")
STEM_SUFFIX = re.compile(r" (County|Co\.?|Parish|Borough|Census Area|City and Borough|Municipality|Planning Region|City|city)$", re.I)


def whole_county(unit: dict, shared: Collection[str]) -> bool:
    """Whether a row is one whole county: a place of one county, which no other row also covers,
    and which the Census does not call a city (Virginia's, Baltimore City, St. Louis city)."""
    name = unit.get("county_name") or ""
    return (unit["is_place"] and bool(unit["county_fips"]) and not unit["member_county_fips"]
            and unit["source_unit_id"] not in shared and not name.endswith(" city"))


# Words that name a kind of municipality a county's row could be read as. A county's bare name
# ending in one would read as that kind of place: Virginia's James City County, bare, would be
# listed as "James City" among its 38 independent cities, so it keeps its word. Words for kinds
# of row that are no municipality (office, branch) are left out: Michigan's Branch County is
# printed "Branch" by its source, in a table of counties with no branch in it.
KIND_WORDS = frozenset({"city", "town", "township", "village"})


# A state whose rows are offices (Illinois, Hawaii) heads its table "Office" or "Branch", under
# which a county's bare name would read as an office's: every row there keeps its name.
OFFICE_WORDS = frozenset({"office", "branch"})


def list_names(st: str, units: list[dict], shared: Collection[str], words: dict[str, str] = DEFAULT_ROWS) -> dict[str, str]:
    """row -> the name a list of the state's rows prints, under a heading that says what the rows
    are ("County", "Parish"). A whole county prints its name without the Census's word for it
    ("Marion County" -> "Marion"), as 21 states' sources already print theirs, unless another row
    of the state has the same name once its own such word is taken off (Virginia's Richmond
    County and Richmond City, Maryland's Baltimore County and Baltimore City, Missouri's St.
    Louis County and St. Louis city), or unless the bare name ends in a word for another kind of
    place (`KIND_WORDS`: Virginia's James City County and Charles City County): that row keeps
    the word, as the source prints it, or as the Census does where the source abbreviates it
    ("Baltimore Co" -> "Baltimore County"). Any
    other row (a city, an office, a combined row, a row that is no place) keeps its name, and so
    does every row of a state whose rows are offices (`OFFICE_WORDS`: Illinois's Cook County
    among its offices). The row's own page, the search and every download keep the full name.
    shared: the rows that share a county with another row (`sharing`); words: the state's word
    for its rows."""
    names = {u["source_unit_id"]: u["name"] for u in units}
    if words["one"] in OFFICE_WORDS:
        return names
    stem = {uid: STEM_SUFFIX.sub("", n or "").casefold() for uid, n in names.items()}
    out = dict(names)
    for u in units:
        uid, name = u["source_unit_id"], u["name"]
        if not name or not whole_county(u, shared):
            continue
        m = COUNTY_SUFFIX.search(u["county_name"] or "")
        if m is None:
            continue
        word = m.group(0)
        bare = name[: -len(word)] if name.casefold().endswith(word.casefold()) else name
        collides = any(stem[o] == STEM_SUFFIX.sub("", bare).casefold() for o in names if o != uid)
        if collides or bare.split()[-1].casefold() in KIND_WORDS:
            out[uid] = name if bare != name else u["county_name"]
        else:
            out[uid] = bare
    seen: dict[str, str] = {}
    for uid, n in out.items():
        if n is not None and n.casefold() in seen:
            raise PageError(f"[{st}] {seen[n.casefold()]} and {uid} would both be listed as \"{n}\"")
        if n is not None:
            seen[n.casefold()] = uid
    return out


def row_label(st: str, unit: dict, notes: dict, words: dict[str, str], shared: dict[str, list[str]] | None = None,
              names: dict[str, str] | None = None) -> str | None:
    """What a row is, in words, where it is not one county: the hand-written words of
    `not_places` for a row that is no place, the counties it covers for one that spans
    several, and the county it shares with another row where it does. None for a row that is
    one county and the only row that covers it."""
    if not unit["is_place"]:
        label = (notes.get("not_places") or {}).get(unit["source_unit_id"])
        if not label:
            raise PageError(f"[{st}] {unit['source_unit_id']} is not a place and has no words in state-notes.yaml not_places")
        return label
    county = {c["fips"]: c["name"] for c in unit["member_counties"]}
    if unit["county_fips"]:
        county[unit["county_fips"]] = unit["county_name"]
    if shared and unit["county_fips"] and not unit["member_counties"]:
        (others,) = shared.values()
        return f"one of {number_word(len(others) + 1)} {words['many']} serving {unit['county_name']}"
    if unit["member_counties"]:
        label = "covers " + words_list([c["name"] for c in unit["member_counties"]])
        for c, others in sorted((shared or {}).items()):
            label += f"; {words_list([(names or {}).get(o, o) for o in others])} also serve{'s' if len(others) == 1 else ''} {county[c]}"
        return label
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


WAYBACK = "web.archive.org/web/"


def fetch_days(rec: dict) -> tuple[str, str | None]:
    """(the day this project fetched a fetch-log line's file, the day the Wayback Machine
    captured it or None). A capture's `fetch_date`, and the date of the directory it is stored
    in, is the capture's; the day it was fetched is `fetched_at`'s. Any other line's
    `fetch_date` is the day of the fetch: it is `fetched_at`'s day on every line but those
    rewritten later in place (North Carolina's redacted workbook of 2026-10-28), whose
    `fetched_at` is the day of the rewrite."""
    if WAYBACK in rec["url"]:
        return rec["fetched_at"][:10], rec["fetch_date"]
    return rec["fetch_date"], None


def file_facts(fetches: list[dict]) -> dict[str, tuple[str, str | None]]:
    """path -> (fetched on, captured on) for each file a source's fetch-log lines stored, from
    the first line that stored it."""
    out: dict[str, tuple[str, str | None]] = {}
    for rec in fetches:
        if rec["stored"] and rec["path"] and rec["path"] not in out:
            out[rec["path"]] = fetch_days(rec)
    return out


def file_entry(where: str, path: str, facts: dict[str, tuple[str, str | None]]) -> dict:
    """An archived file as the pages list it: its path, name, the day it was fetched, the day
    the Wayback Machine captured it where it is a capture, and the two in words."""
    if path not in facts:
        raise PageError(f"{where} no fetch-log line stored {path}")
    fetched, captured = facts[path]
    text = (f"Captured by the Wayback Machine on {date_name(captured)}, fetched on {date_name(fetched)}" if captured
            else f"Fetched on {date_name(fetched)}")
    return {"path": path, "name": path.rsplit("/", 1)[-1], "fetched_on": fetched, "captured_on": captured, "fetched_text": text}


def _files_index(st: str, unit_docs: dict[str, dict], facts: dict[str, tuple[str, str | None]]) -> tuple[list[dict], dict[tuple[str, str], list[int]]]:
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
    files = [file_entry(f"[{st}]", p, facts) for p in paths]
    return files, {cell: sorted(index[p] for p in ps) for cell, ps in by_cell.items()}


# A count read from a later report than the month's own.
LATER_REPORT = frozenset({"from_prior_month_column", "from_year_ago_column"})
# The flags a state's month table says even where one row alone carries them: the state's month
# is then a one-month event or the first of a new series, and its changes are not printed.
ROW_FACTS_KEPT = frozenset({*BAD_END_FLAGS, "series_break"})
# How a month's statewide sum was read, which the month table says however few rows carry it: a
# row's count taken from a later report's column (Indiana, where the incomplete month's words
# count only the reports for the month itself, so without this a cell would say no report is on
# file beside the file it was read from), and a sheet whose own month column names the month
# before (North Carolina). Each says which month a row in the sum holds.
READ_FACTS_KEPT = frozenset({*LATER_REPORT, "reportmonth_mismatch"})
# How a row's figure is built from what the source prints, which some of a state's rows carry and
# others not: each row's page says it, not the state's month table.
ROW_COMPUTATION = frozenset({"derived"})
# Rows that leave out counts the source withheld are the same only in a month where another row
# holds those counts, so that the state's count leaves out none of them: the row state-notes.yaml
# names as `withheld_row` (Massachusetts's Suppressed Counts). Where no row holds them
# (Connecticut), the state's count is short too, and its month table says so.
WITHHELD_FLAG = "omits_withheld"


def _carriers(unit_rows: dict[str, dict[str, Row]]) -> tuple[dict[str, int], dict[str, Counter], dict[str, list[str]], dict[str, int], dict[str, int]]:
    """Per month over a measure's rows: how many rows there are, how many carry each flag,
    which rows have no count after they first reported one, how many have a count, and how
    many have a count read from the month's own report."""
    n: dict[str, int] = Counter()
    flags: dict[str, Counter] = defaultdict(Counter)
    gaps: dict[str, list[str]] = defaultdict(list)
    counted: dict[str, int] = Counter()
    own: dict[str, int] = Counter()
    for uid, rows in unit_rows.items():
        first = min((m for m, r in rows.items() if r.value is not None), default=None)
        for m, r in rows.items():
            if r.value is None and not r.flags:
                continue  # no row of its own this month
            n[m] += 1
            counted[m] += r.value is not None
            own[m] += r.value is not None and not (r.flags & LATER_REPORT)
            flags[m].update(r.flags)
            if r.value is None and "not_reported" in r.flags and first is not None and m > first:
                gaps[m].append(uid)
    return n, flags, gaps, counted, own


# How a state's month table says an incomplete month: how many of its rows have a count, and
# what it says when none has. `partial` in state-notes.yaml replaces these where the state's
# rows are reports on file (Indiana's county reports, overwritten before some were archived);
# its `count: own` counts only the rows read from the month's own report, since a count read
# from a later report's earlier column is said in a note of its own.
PARTIAL_WORDS = {"some": "{n} of {total} {many} have a count this month", "none": "No {one} has a count this month"}


@dataclass(frozen=True)
class CopiedRow:
    """A row the source printed as a copy of another of its rows and the parser left out, null
    with `source_defect` and `partial_month` (California's CF 256, decided 2026-12-08), as
    `copied_rows` in state-notes.yaml names it: the month of the row it repeats and, where its
    benefit issuances excluding replacements (the CF 256's Item 10) were multiplied, by how
    much."""
    unit: str
    name: str
    month: str
    copies: str
    issuances_times: int | None


def copied_rows(st: str, notes: dict, names: dict[str, str]) -> dict[str, list[CopiedRow]]:
    """month -> the rows state-notes.yaml `copied_rows` names in it. names: unit -> the name a
    page prints for it."""
    out: dict[str, list[CopiedRow]] = defaultdict(list)
    for unit, months in (notes.get("copied_rows") or {}).items():
        if unit not in names:
            raise PageError(f"[{st}] state-notes.yaml copied_rows names {unit}, which is no row of the state")
        for m, said in months.items():
            where = f"[{st}] state-notes.yaml copied_rows {unit} {m}"
            if set(said) - {"copies", "issuances_times"} or "copies" not in said:
                raise PageError(f"{where} gives {sorted(said)}; it takes copies and issuances_times")
            times = said.get("issuances_times")
            if not (MONTH_KEY.fullmatch(str(m)) and MONTH_KEY.fullmatch(str(said["copies"])) and str(said["copies"]) != str(m)):
                raise PageError(f"{where}: the month and the month it copies must be two months, YYYY-MM")
            if times is not None and (not isinstance(times, int) or isinstance(times, bool) or times < 2):
                raise PageError(f"{where}: issuances_times must be a whole number above 1")
            out[str(m)].append(CopiedRow(unit, names[unit], str(m), str(said["copies"]), times))
    return dict(out)


def own_copied_rows(st: str, notes: dict, unit: str, name: str) -> dict[str, CopiedRow]:
    """month -> one row's own months that state-notes.yaml `copied_rows` names."""
    said = {unit: (notes.get("copied_rows") or {}).get(unit) or {}}
    return {m: c for m, cs in copied_rows(st, {"copied_rows": said}, {unit: name}).items() for c in cs}


MONTH_KEY = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


def _copy_of(c: CopiedRow) -> str:
    return f"as a copy of its {month_name(c.copies)} row" + (
        f", with its benefit dollars multiplied by {c.issuances_times}" if c.issuances_times else "")


def copies_sentence(copies: dict[str, list[CopiedRow]]) -> str:
    """The notes page's words for a state's rows left out as copies."""
    rows = sorted((c for cs in copies.values() for c in cs), key=lambda c: (c.month, c.name))
    printed = words_list([f"{c.name}'s {month_name(c.month)} row {_copy_of(c)}" for c in rows])
    tail = ("It is left out, so no state total is printed for that month and the month is not compared with FNA's count."
            if len(rows) == 1 else
            "Each is left out, so no state total is printed for those months and they are not compared with FNA's count.")
    return f"The report prints {printed}. {tail}"


def copies_in_glossary(entries: list[dict], state_docs: list[dict], notes: dict[str, dict]) -> list[dict]:
    """The glossary with the incomplete month's other cause said where a state has one: a row
    left out as a copy (`copied_rows`), whose month no row is absent from."""
    said = []
    for doc in state_docs:
        months = sorted(copied_rows(doc["source_id"], notes.get(doc["source_id"]) or {},
                                    {u["source_unit_id"]: u["county_name"] or u["name"] for u in doc["units"]}))
        if months:
            said.append(f"{doc['name']}'s {month_list(months)}")
    if not said:
        return entries
    extra = (f" In {words_list(said)} a county's row printed as a copy of another row is left out instead, and the month is "
             f"incomplete for that reason.")
    return [{**e, "text": e["text"] + extra} if "partial_month" in e["codes"] else e for e in entries]


def copy_phrase(c: CopiedRow) -> str:
    """A month table's note for a month in which the row is left out as a copy."""
    return f"The report prints {c.name}'s row {_copy_of(c)}, and the row is left out"


def copy_reason(c: CopiedRow) -> str:
    """Why no change is printed to or from the row's copied month, after "A dash is printed because"."""
    return f"the report prints {c.name}'s {month_name(c.month)} row {_copy_of(c)}"


COPY_FLAGS = frozenset({"source_defect", "partial_month"})


def check_copied_rows(st: str, measure: str, copies: dict[str, list[CopiedRow]], unit_rows: dict[str, dict[str, Row]]) -> None:
    """Refuses a `copied_rows` entry whose row is not null with `source_defect` and
    `partial_month` that month, and a row that is, unnamed: the page would otherwise say a
    county did not report, or name a copy the panel does not leave out."""
    named = {(c.unit, m) for m, cs in copies.items() for c in cs}
    for unit, m in sorted(named):
        r = unit_rows.get(unit, {}).get(m)
        if r is None or r.value is not None or not COPY_FLAGS <= r.flags:
            raise PageError(f"[{st}] state-notes.yaml copied_rows names {unit} {m}, whose {measure} row is not null with "
                            f"{sorted(COPY_FLAGS)}")
    for unit, rows in unit_rows.items():
        for m, r in rows.items():
            if r.value is None and COPY_FLAGS <= r.flags and "not_reported" not in r.flags and (unit, m) not in named:
                raise PageError(f"[{st}] {unit} {m}: the {measure} row is left out as a source defect in a partial month; "
                                f"name it in state-notes.yaml copied_rows")


def copy_months(copies: dict[str, list[CopiedRow]], rows: dict[str, Row]) -> set[str]:
    """The months of a state's series that are partial only because a row was left out as a
    copy: a named copy in the month and no row of the month absent (`not_reported`)."""
    return {m for m in copies if m in rows and "partial_month" in rows[m].flags and "not_reported" not in rows[m].flags}


def partial_phrase(st: str, notes: dict, words: dict[str, str], counted: int, own: int, total: int) -> str:
    said = {**PARTIAL_WORDS, **(notes.get("partial") or {})}
    how = said.pop("count", "any")
    if set(said) != {"some", "none"} or how not in ("any", "own"):
        raise PageError(f"[{st}] state-notes.yaml partial gives {sorted(said)}, count {how}; it takes some, none and count any or own")
    n = own if how == "own" else counted
    return said["some" if n else "none"].format(n=f"{n:,}", total=f"{total:,}", are="is" if n == 1 else "are", **words)


def _month_table(st: str, name: str, measure: str, words: dict[str, str], series_months: list[dict], unit_rows: dict[str, dict[str, Row]],
                 unit_names: dict[str, str], files_of: dict[tuple[str, str], list[int]], all_places: bool, notes_yaml: dict,
                 fns_files: list[int], unfiled: Collection[str] = frozenset(),
                 copies: dict[str, list[CopiedRow]] | None = None) -> tuple[list[dict], str | None]:
    """The state's series as a table, newest month first: the two counts, the difference in
    percent, the row's notes in words, how many of the state's rows have a count, and the files
    the month was read from. A month with no count on either side has no row. A month partial
    only because a row was left out as a copy (`copied_rows`) says so of the row, where another
    would say how many rows have a count, which reads as rows that did not report.

    A month's notes say only what changes how that month's statewide count reads. A phrase
    that concerns one of the state's rows, or how some of them are computed, is that row's
    page's to say and is not printed here; nor is a row with no count in every month from some
    month to the latest, which the state's notes say once (returned as sentences, third). Each
    month still carries all of it as `notes_csv`, for the table's download.

    Returns the table, the note printed under it, and those sentences."""
    has_fns = measure in FNS_MEASURES and any(r["fns_value"] is not None for r in series_months)
    fns_held = sorted(r["month"] for r in series_months if r["fns_value"] is not None)
    state_held = sorted(r["month"] for r in series_months if r["state_value"] is not None)
    n_rows, carriers, gaps, counted, own = _carriers(unit_rows)
    holder = unit_rows.get(notes_yaml.get("withheld_row") or "", {})
    held = {m for m, r in holder.items() if r.value is not None and WITHHELD_FLAG not in r.flags}  # months the row holds them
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
    gone = [f"From {month_name(since)} the {unit_names[uid]} row has no count." for uid, since in standing.items()]
    note = None
    rows_word = words["many"] if all_places else "rows"

    state_values = {r["month"]: r["state_value"] for r in series_months}
    partly = partly_months(unit_rows)
    table, whole = [], []
    for r in sorted(series_months, key=lambda r: r["month"], reverse=True):
        m = r["month"]
        if r["state_value"] is None and r["fns_value"] is None:
            continue
        notes: list[str] = []
        unprinted: list[str] = []  # true of the month, said elsewhere: in the download only
        if r["state_value"] is None and "partial_month" not in r["flags"]:
            if state_held and m > state_held[-1]:
                notes.append(NO_FILE.format(whose=f"{name}'s"))
            elif not r["flags"]:
                notes.append(f"No count from {name} for this month")
        for f in r["flags"]:
            phrase = flag_phrase(f, **words)
            if f == "partial_month":
                here = (copies or {}).get(m, [])
                if here and "not_reported" not in r["flags"]:
                    notes.extend(p for p in map(copy_phrase, here) if p not in notes)
                    continue
                phrase = partial_phrase(st, notes_yaml, words, counted[m], own[m], n_rows[m])
            elif f == "not_reported":
                if "partial_month" in r["flags"]:
                    continue
                who = [unit_names[u] for u in sorted(gaps.get(m, ())) if not (u in standing and m >= standing[u])]
                since = [unit_names[u] for u in sorted(gaps.get(m, ())) if u in standing and m >= standing[u]]
                if since and r["state_value"] is not None:
                    unprinted.append(f"No count for {words_list(since)}")
                if r["state_value"] is None:
                    phrase = NO_FILE.format(whose=f"{name}'s") if m in unfiled else flag_phrase(f, **words)
                elif not who:
                    continue
                else:
                    phrase = f"No count for {words_list(who)}" if len(who) <= 3 else f"No count for {len(who)} {rows_word}"
            elif f == "fns_missing":
                if not has_fns:
                    continue
                phrase = FNA_NOT_YET if not fns_held or m > fns_held[-1] else FNA_BEFORE if m < fns_held[0] else FNA_NONE
            elif phrase is not None and 0 < carriers[m][f] < n_rows[m]:
                # A jump or dip some rows carry keeps both words: the state's count need not have
                # gone the way the rows that carry it did (`state_direction`).
                phrase = f"{phrase} ({carriers[m][f]:,} of {n_rows[m]:,} {rows_word})"
                # One row's own fact, or how some rows are computed, is no fact about the month's
                # statewide count. A one-month event or a new series on any row is, since the
                # state's month is then treated as one.
                if f not in ROW_FACTS_KEPT | READ_FACTS_KEPT and (carriers[m][f] == 1 or f in ROW_COMPUTATION
                                                                  or (f == WITHHELD_FLAG and m in held)):
                    unprinted.append(phrase)
                    continue
            if phrase is not None:
                phrase = directed(phrase, [m], state_direction(state_values, partly))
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
            "rows_counted": counted.get(m, 0), "rows": n_rows.get(m, 0),
            "fns_files": fns_files if r["fns_value"] is not None else [],
        })
        whole.append([*notes, *unprinted])
    note = said_once([t["notes"] for t in table if t["state_value"] is not None], f"{name}'s",
                     [t["rows_counted"] for t in table if t["state_value"] is not None])
    # What the table's note or another page says is still true of each month, and a reader of the
    # table's CSV has neither: a month whose cell prints less than its notes carries them all for
    # the download.
    for t, notes in zip(table, whole):
        if notes != t["notes"]:
            t["notes_csv"] = notes
    return table, note, gone


EVERY_MONTH_AT_LEAST = 4  # a note in every month of a table this long is said once, above it
# The phrases that read as a sentence after "Each count here is".
ONCE_AFTER_IS = frozenset(flag_phrase(f) for f in ("derived", "pdf_series", "from_prior_month_column", "from_year_ago_column", "suppressed"))


ROWS_SUFFIX = re.compile(r"^(?P<phrase>.+) \((?P<n>[\d,]+) of (?P<total>[\d,]+) (?P<rows>[^()]+)\)$")


def _span(values: list[int]) -> str:
    lo, hi = min(values), max(values)
    return f"{lo:,}" if lo == hi else f"{lo:,} to {hi:,}"


def said_once(notes: list[list[str]], whose: str, counted: list[int] | None = None, of: str | None = None) -> str | None:
    """Where a SAID_ONCE flag's phrase is among the notes of every month that has a count, it is
    taken out of each (the lists are changed in place) and returned as one sentence for the
    table's note: "Each of Suffolk County's counts here leaves out counts the source withheld."
    A state's table says how many of its rows carry the phrase where only some do ("... (8 of 11
    rows)"), a count that changes from month to month; that is said once too, with the rows as
    the verb's subject: "In every month here, 5 to 9 of Connecticut's 10 rows with a count leave
    out counts the source withheld." `counted` is how many of the state's rows have a count in
    each month, and is required for that sentence. `of` names the measures the sentences are
    about where a table prints others beside them ("Each count of adults here is computed ...").
    notes: each counted month's notes. None where no such phrase holds in every month."""
    out = []
    counts, each, every = (f"counts of {of}", f"Each count of {of}", f"In every month's count of {of} here,") if of else (
        "counts", "Each count", "In every month here,")
    for f, plural in SAID_ONCE.items():
        phrase = flag_phrase(f)
        found = [next((p for p in n if p == phrase or ((s := ROWS_SUFFIX.match(p)) and s["phrase"] == phrase)), None) for n in notes]
        if not notes or None in found:
            continue
        for n, p in zip(notes, found):
            n.remove(p)
        if all(p == phrase for p in found):
            out.append(f"Each of {whose} {counts} here {phrase[0].lower()}{phrase[1:]}.")
            continue
        if counted is None or len(counted) != len(notes):
            raise PageError(f"{whose} table: '{phrase}' is carried by some rows; how many rows have a count in each month is needed to say it once")
        # A month whose phrase has no count is one every row with a count carries.
        carriers = [int(s["n"].replace(",", "")) if (s := ROWS_SUFFIX.match(p)) else c for p, c in zip(found, counted)]
        if any(k > c for k, c in zip(carriers, counted)):
            raise PageError(f"{whose} table: more rows leave out withheld counts than have a count in some month: {carriers} of {counted}")
        rows = {s["rows"] for p in found if (s := ROWS_SUFFIX.match(p))}
        if len(rows) != 1:
            raise PageError(f"{whose} table: '{phrase}' counts its rows in more than one word: {sorted(rows)}")
        verb = plural if max(carriers) > 1 else f"{phrase[0].lower()}{phrase[1:]}"
        out.append(f"In every month here, {_span(carriers)} of {whose} {_span(counted)} {rows.pop()} with a count {verb}.")
    # Any other note every one of four or more months carries, word for word, is said once too
    # (Missouri's adults, computed in every month).
    if len(notes) >= EVERY_MONTH_AT_LEAST:
        common = [p for p in notes[0] if all(p in n for n in notes[1:])]
        for n in notes:
            for p in common:
                n.remove(p)
        for p in common:
            lower = p[0].lower() + p[1:]
            out.append(f"{each} here is {lower}." if p in ONCE_AFTER_IS else f"{every} {lower}.")
    return " ".join(out) or None


SCALE_PERCENTILE = 5.0  # the map's color scale ends at the 5th and 95th percentiles of the places' changes
SCALE_MIN_PLACES = 20  # an end is clamped only where its side (falls or rises) has this many places


def _percentile(values: list[float], q: float) -> float:
    """The q-th percentile of values, interpolated between the two nearest (numpy's default)."""
    xs = sorted(values)
    at = (len(xs) - 1) * q / 100.0
    i = int(math.floor(at))
    return xs[i] if i + 1 >= len(xs) else xs[i] + (xs[i + 1] - xs[i]) * (at - i)


def scale_ends(changes_: list[float], state_pct: float) -> tuple[float, float, bool, bool]:
    """The ends of a state map's color scale, (low, high, low clamped, high clamped), in whole
    percents. Each end is the 5th or 95th percentile of the places' changes rounded out, so one
    small place far from the rest (Montana's McCone, 14 people, −65 percent) does not wash out
    the others; a place beyond an end takes the end's color, and the key says "or lower" or "or
    higher" there. An end is never past the true extreme, and it is the true extreme where the
    percentile is on the other side of zero, so a state with any rise has a gold end and one
    with none has none.

    An end is set by its percentile only where its side has SCALE_MIN_PLACES places or more
    (falls for the low end, rises for the high; exactly SCALE_MIN_PLACES is enough): with fewer,
    the percentile lies between the side's two most extreme places and says nothing about
    either (Hawaii's four branches, Connecticut's nine regions). Such a side's end is its true
    extreme, capped at the size of the other end where that end is clamped: one depth scale
    serves both hues, so a lone rise of 49 percent beside falls clamped at 15 (Missouri's
    Jefferson County) would otherwise draw every fall at under a third of the purple. Both ends
    reach the state's own change, which the key marks. Changes are rounded to a millionth
    first, so 8 households against 5 (+60.0 percent, 60.00000000000001 in floating point)
    ends at +60, not +61."""
    vals = [round(v, 6) for v in changes_]
    state = round(state_pct, 6)
    least, most = min(vals), max(vals)
    out_lo = -float(math.ceil(-least)) if least < 0 else 0.0
    out_hi = float(math.ceil(most)) if most > 0 else 0.0
    lo, hi = out_lo, out_hi
    p_lo, p_hi = _percentile(vals, SCALE_PERCENTILE), _percentile(vals, 100.0 - SCALE_PERCENTILE)
    by_lo = p_lo < 0 and sum(1 for v in vals if v < 0) >= SCALE_MIN_PLACES
    by_hi = p_hi > 0 and sum(1 for v in vals if v > 0) >= SCALE_MIN_PLACES
    if by_lo:
        lo = max(out_lo, float(math.floor(p_lo)))
    if by_hi:
        hi = min(out_hi, float(math.ceil(p_hi)))
    if not by_hi and least < lo < 0:
        hi = min(hi, -lo)
    if not by_lo and most > hi > 0:
        lo = max(lo, -hi)
    lo = min(lo, -float(math.ceil(-state))) if state < 0 else lo
    hi = max(hi, float(math.ceil(state))) if state > 0 else hi
    if lo == hi == 0.0:
        lo, hi = -1.0, 1.0
    return lo, hi, least < lo, most > hi


def shade(v: float | None, lo: float, hi: float) -> dict | None:
    """How a change is drawn on a map whose key runs from lo to hi: its `side` ("fall", "rise",
    or "none" at no change) and its `depth`, from 0 at no change to 1 at the deeper of the two
    ends, on one scale for both hues, so a rise and a fall of the same size are equally deep. A
    change beyond an end is drawn at the end. The page maps the two to a color and does no
    arithmetic of its own (`site/app.js`)."""
    if v is None:
        return None
    x = min(max(v, lo), hi)
    most = max(-lo, hi) or 1.0
    return {"side": "fall" if x < 0 else "rise" if x > 0 else "none", "depth": round(abs(x) / most, 4)}


def key_stops(lo: float, hi: float) -> list[dict]:
    """The key's color bar as gradient stops (`offset` from 0 to 1 along it, with `side` and
    `depth` as `shade` gives them): the low end, no change, the high end. A depth is mapped to a
    color in a straight line between the pale end and the deep one, as a gradient draws between
    its stops, so three stops draw every change in between as the map draws it."""
    stops = [{"offset": 0.0, **shade(lo, lo, hi)}] if lo < 0 else []
    stops.append({"offset": round(-lo / (hi - lo), 4), "side": "none", "depth": 0.0})
    if hi > 0:
        stops.append({"offset": 1.0, **shade(hi, lo, hi)})
    return stops


def _map(name: str, words: dict[str, str], measure: str, hm: str, state_change: dict | None, table: list[dict],
         is_place: dict[str, bool], combined: list[dict] | None = None) -> tuple[dict, list[dict] | None]:
    """The map's key and words, and the three places at each end of the change it shades.
    `state_change` is the change the map shades by, the first the state's headline prints (from
    twelve months earlier, or from July 2025 when that one is not printed); each place is shaded
    by its own change over the same months, a fall in the home tile map's purple and a rise in
    one other hue, each deeper the larger the change. The ends of the key are `scale_ends`, and
    the depth is one scale for both hues: a change as large as the larger end is the deepest.
    Each row of `table` gains its `shade` and each feature of `combined` its own. `combined`:
    the map's features that draw several rows as one, each with its `units` and `change_pct`;
    their rows are shaded by the feature's change. Where the state prints no change there is no map and nothing in its
    place: the note of the table of rows has said why no change is printed."""
    if state_change is None:
        for r in [*table, *(combined or [])]:
            r["shade"] = None
        return {"drawn": False, "change_key": None}, None
    key = "change_12_pct" if state_change["key"] == "twelve_months" else "change_july_pct"
    in_feature = {u for c in combined or [] for u in c["units"]}
    shaded = [r[key] for r in table if is_place[r["source_unit_id"]] and r["source_unit_id"] not in in_feature]
    shaded += [c["change_pct"] for c in combined or []]
    changes_ = [v for v in shaded if v is not None]
    if not changes_:
        for r in [*table, *(combined or [])]:
            r["shade"] = None
        return {"drawn": False, "change_key": None}, None
    span = f"{month_name(state_change['from_month'])} to {month_name(hm)}"
    lo, hi, low_clamped, high_clamped = scale_ends(changes_, state_change["pct"])
    kinds = {"fall" if round(v, 1) < 0 else "rise" if round(v, 1) > 0 else "none" for v in changes_}
    one, many = words["one"], words["many"]
    hatched = any(v is None for v in shaded)
    # Each place's color, as `shade` gives it: a row by its own change, a combined feature's rows
    # by the feature's (on the feature, not the rows), and a row that is no place not at all.
    for r in table:
        own = is_place[r["source_unit_id"]] and r["source_unit_id"] not in in_feature
        r["shade"] = shade(r[key], lo, hi) if own else None
    for c in combined or []:
        c["shade"] = shade(c["change_pct"], lo, hi)
    ticks = [{"at": lo, "label": signed_pct(lo, 0) + (" or lower" if low_clamped else "")}] if lo < 0 else []
    ticks.append({"at": 0.0, "label": signed_pct(0.0, 0)})
    if hi > 0:
        ticks.append({"at": hi, "label": signed_pct(hi, 0) + (" or higher" if high_clamped else "")})
    column = f"From {month_name(state_change['from_month'])}"
    if kinds == {"none"}:
        how = ""  # the range says it: every change is 0.0%
    elif kinds == {"fall"}:
        how = f"Every {one} fell, and the stronger the purple, the larger the fall."
    elif "rise" not in kinds:
        how = f"No {one} rose. The stronger the purple, the larger the fall."
    elif "fall" not in kinds:
        how = f"No {one} fell. The stronger the gold, the larger the rise."
    else:
        how = "Purple is a fall and gold a rise, each stronger the larger the change."
    table_words = f"the table of {many}"
    info = {
        "drawn": True, "change_key": key, "from_month": state_change["from_month"], "to_month": hm,
        "title": f"Change in each {one}, {span}",
        # The key: its ends, the state's own change marked on it, and the hatch.
        "low_pct": lo, "high_pct": hi, "low_clamped": low_clamped, "high_clamped": high_clamped, "state_pct": state_change["pct"],
        "ticks": ticks, "key_stops": key_stops(lo, hi),
        "mark": {"at": state_change["pct"], "label": f"{name}, {signed_pct(state_change['pct'])}"},
        "hatch_label": "No change printed" if hatched else None,
        # The same in words, for the map's description and under its key: what is shaded, what
        # the colors mean, the range, the state's own change, and the table that lists them.
        "description": (f"Each {one} is shaded by its change from {span}. " + (f"{how} " if how else "")
                        + (f"The changes run from {signed_pct(min(changes_))} to {signed_pct(max(changes_))}, and "
                           if signed_pct(min(changes_)) != signed_pct(max(changes_)) else
                           f"Every {one}'s change is {signed_pct(min(changes_))}, and ")
                        + f"{name}'s own is {signed_pct(state_change['pct'])}."
                        + (f" A hatched {one} has no change printed." if hatched else "")),
        "table_note": f"Each {one}'s change is in {table_words}, in the column “{column}”.",
        "table_link": table_words,
    }
    noun = MEASURE_WORDS[measure]
    ranked = sorted(((r["source_unit_id"], r[key], r["value"]) for r in table if is_place[r["source_unit_id"]] and r[key] is not None),
                    key=lambda x: (x[1], x[0]))
    extremes = None
    if len(ranked) >= 6:
        def entry(uid, pct, value):
            counted = f"{count(value)} {noun['one'] if value == 1 else noun['noun']}, " if value is not None else ""
            return {"source_unit_id": uid, "pct": pct, "value": value, "text": f"{counted}{signed_pct(pct)}"}
        low, high = ranked[:3], ranked[-3:][::-1]
        extremes = [{"label": extremes_label([v for _, v, _ in low], "low"), "units": [u for u, _, _ in low],
                     "entries": [entry(*x) for x in low]},
                    {"label": extremes_label([v for _, v, _ in high], "high"), "units": [u for u, _, _ in high],
                     "entries": [entry(*x) for x in high]}]
    return info, extremes


def extremes_label(values: list[float], end: str) -> str:
    """The heading of one end of the map's three lowest and highest changes, plain and true of
    every change in it as the page prints it (to a tenth): "Fell most" and "Fell least" where
    every place in it fell, "Rose most" and "Rose least" where every one rose, and where the
    end mixes kinds, the rises or falls it holds unqualified, since it then holds every one the
    state has ("Fell least or rose", "Fell or did not change")."""
    kinds = {"fall" if round(v, 1) < 0 else "rise" if round(v, 1) > 0 else "none" for v in values}
    if end == "low":
        own, said = "fall", {"fall": "fell most", "none": "did not change", "rise": "rose least"}
    else:
        own, said = "rise", {"rise": "rose most", "none": "did not change", "fall": "fell least"}
    if own in kinds and len(kinds) > 1:
        said[own] = "fell" if own == "fall" else "rose"
    text = words_list([said[k] for k in ("fall", "none", "rise") if k in kinds], "or")
    return text[0].upper() + text[1:]


# The one-month events a chart's note names: every event but the shutdown month, which the
# chart's band already labels.
NOTED_EVENTS = tuple(f for f in BAD_END_FLAGS if f != "shutdown_nov2025")
EVENT_NOTE_WORDS = 25  # the longest a chart's sentence about its event months may be


# The event flags whose words say "jump or dip" (unexplained_spike).
DIRECTED = tuple(f for f in BAD_END_FLAGS if JUMP_OR_DIP in EVENT_WORDS[f])


def wide_months(unit_rows: dict[str, dict[str, Row]]) -> set[str]:
    """The months in which every row of the state that has a row of its own carries a DIRECTED
    flag: an event of the source's, not of some rows (Kansas, July 2025). unit_rows: one
    measure's rows, by unit."""
    n, flags, *_ = _carriers(unit_rows)
    return {m for m, c in flags.items() if any(0 < c[f] == n[m] for f in DIRECTED)}


def source_wide(unit_docs: dict[str, dict]) -> dict[str, set[str]]:
    """Per measure, `wide_months` over the state's unit files."""
    return {measure: wide_months({uid: path_rows(d["paths"][measure]) for uid, d in unit_docs.items() if measure in d["paths"]})
            for measure in sorted({m for d in unit_docs.values() for m in d["paths"]})}


def partly_months(unit_rows: dict[str, dict[str, Row]]) -> set[str]:
    """The months in which some rows of the state carry a DIRECTED flag and some do not: an
    event of some rows, which the state's count need not share. unit_rows: one measure's rows,
    by unit."""
    n, flags, *_ = _carriers(unit_rows)
    return {m for m, c in flags.items() if any(0 < c[f] < n[m] for f in DIRECTED)}


def source_partly(unit_docs: dict[str, dict]) -> dict[str, set[str]]:
    """Per measure, `partly_months` over the state's unit files."""
    return {measure: partly_months({uid: path_rows(d["paths"][measure]) for uid, d in unit_docs.items() if measure in d["paths"]})
            for measure in sorted({m for d in unit_docs.values() for m in d["paths"]})}


def unit_direction(own: dict[str, Row], state: dict[str, Row], wide: set[str], name: str | None = None):
    """The series that says whether a row's event month is a jump or a dip: the state's where
    the event is on every row of the state (wide), the row's own where only some rows carry it.
    name: the state's, where the phrase is on the row's own page and says whose count it was
    (`words.Whose`); None on the state's page."""
    own_values = {k: r.value for k, r in own.items()}
    state_values = {k: r.value for k, r in state.items()}
    if name:
        state_values = Whose(state_values, name)
    return lambda m: state_values if m in wide else own_values


def state_direction(values: dict[str, int | None] | dict[str, Row], partly: set[str], name: str | None = None):
    """The series that says whether the state's own event month is a jump or a dip: the state's
    count, except in a month only some rows carry the event (`partly_months`), where no series
    decides and both words stay, since the state's count can have gone the other way from the
    rows that carry it. name: the state's, where the phrase is on a row's page (`words.Whose`)."""
    state_values = {k: (r.value if isinstance(r, Row) else r) for k, r in values.items()}
    if name:
        state_values = Whose(state_values, name)
    return lambda m: {} if m in partly else state_values


def event_months(rows: dict, start: str, end: str) -> dict[str, list[str]]:
    """flag -> the months between start and end a chart draws that carry it, for the one-month
    events a chart says something about (every one but the shutdown month, which is its band)."""
    by_flag: dict[str, list[str]] = {}
    for m, r in sorted(rows.items()):
        if start <= m <= end and r.usable and r.value is not None:
            for f in NOTED_EVENTS:
                if f in r.flags:
                    by_flag.setdefault(f, []).append(m)
    return by_flag


def event_note(rows: dict, start: str, end: str, words: dict, direction=None) -> str | None:
    """What a chart says of the event months it draws between start and end, a sentence for
    each kind ("Benefits for October 2025 were issued late, so that month's count is a fraction
    of a normal month."). The points stay drawn; this says why they look as they do. None where
    the chart draws no such month. direction: as in `changes`."""
    by_flag = event_months(rows, start, end)
    if not by_flag:
        return None
    values = direction or {k: r.value for k, r in rows.items()}
    sentence = " ".join(directed(EVENT_SENTENCES[f][len(by_flag[f]) > 1].format(months=month_list(by_flag[f])), by_flag[f], values)
                        for f in NOTED_EVENTS if f in by_flag)
    if word_count(sentence) > EVENT_NOTE_WORDS:
        raise PageError(f"a chart's event sentence is over {EVENT_NOTE_WORDS} words: {sentence}")
    return sentence


POINT_LABEL_FACTOR = 2.0  # an event month is labeled at its point where its count is under half or over twice the month before


def point_labels(rows: dict, start: str, end: str, direction=None) -> list[dict]:
    """The event months a chart labels at the point itself: the ones whose count is under half
    or over twice the drawn month before, where a reader would otherwise take the point for an
    error (Ohio's October 2025, a tenth of September). direction: as in `changes`."""
    drawn = [m for m, r in sorted(rows.items()) if r.usable and r.value is not None]
    before = dict(zip(drawn[1:], drawn))
    values = direction or {k: r.value for k, r in rows.items()}
    out = []
    for flag, months in event_months(rows, start, end).items():
        for m in months:
            prev = rows[before[m]].value if m in before else None
            if prev and not (prev / POINT_LABEL_FACTOR <= rows[m].value <= prev * POINT_LABEL_FACTOR):
                out.append({"month": m, "label": directed(f"{EVENT_LABELS[flag]}, {month_name(m)}", [m], values)})
    return sorted(out, key=lambda r: r["month"])


def gap_note(name: str, rows: dict, words: dict, start: str | None = None, copies: Collection[str] = (),
             copy_whose: str | None = None) -> str | None:
    """What a chart says of the gaps in its line, in the view that starts at `start` (None: all
    its months): how many months between the first and the last it draws in that view are not
    drawn, and why. A month is of one of four kinds, tested in this order: no archived file
    holds the {one}'s count (`NO_FILE`; a month in which no {one} has an archived report is of
    this kind, whatever else it carries), a row of the month was printed as a copy and left out
    (`copies`, the months `copy_months` gives, or a row's own copied month; `copy_whose` says
    whose row, "its" on the row's own page and a {one}'s by default), not every {one} has a
    count (`partial_month`, Indiana, whose reports come county by county), or the source
    printed no count. None where the view has no such month.

    Without the copy kind the words fit `EVENT_NOTE_WORDS` by construction for a name of up to
    `GAP_NAME_WORDS` words and a row word of up to two ("planning region"): one kind is one
    sentence of at most 17 words after the name; two or three are a sentence of seven words after
    the name, giving the total, and one of at most 24 giving the kinds. With it they fit for one
    or two kinds, and for three with a one-word row word; three kinds with a two-word row word can
    run past the limit, and all four kinds do, and the refusal below then stops the build. No state has a copy
    beside another kind today."""
    view = {m: r for m, r in rows.items() if start is None or m >= start}
    drawn = sorted(m for m, r in view.items() if r.usable and r.value is not None)
    if not drawn:
        return None
    return _gap_sentences(name, view, [m for m, r in view.items() if drawn[0] < m < drawn[-1] and not r.usable], words, copies,
                          copy_whose)


def index_gap_note(state_name: str, index: dict, srows: dict, words: dict, copies: Collection[str] = ()) -> str | None:
    """What the county page's "Compared with <state>" view says where the state's line has no
    point in a month the row's own line has one (California's April and June 2025, where a
    county's row was left out as a copy and the other counties keep the month): the gap note's
    sentence about the state's line, counting every month of the view in which the state's line
    has no point, since a reader counts every break in it (Solano's own copied month among them on
    Solano's page). None where there is no such month."""
    pairs = list(zip(index["months"], index["unit"], index["state"]))
    if not any(u is not None and s is None for _, u, s in pairs):
        return None
    return _gap_sentences(state_name, srows, [m for m, _, s in pairs if s is None], words, copies, None)


def _gap_sentences(name: str, rows: dict, months: list[str], words: dict, copies: Collection[str], copy_whose: str | None) -> str | None:
    one = words["one"]
    whose = copy_whose or f"{'an' if one[0] in 'aeiou' else 'a'} {one}'s"
    unfiled, unpublished, partial, copied = [], [], [], []
    for m in months:
        r = rows.get(m)
        if r is None:
            continue
        if r.value is None and r.unfiled:
            unfiled.append(m)
        elif m in copies:
            copied.append(m)
        elif "partial_month" in r.flags:
            partial.append(m)
        elif r.value is None and "not_reported" in r.flags:
            unpublished.append(m)

    # Each kind as said after "the N months" and after "in N of them".
    kinds = [(n, said, of) for n, said, of in (
        (len(unfiled), f"with no archived {one} report", "{n} {have} no archived %s report" % one),
        (len(unpublished), "with no published count", "{n} {have} no published count"),
        (len(copied), f"in which {whose} row is a copy", "in {n} %s row is a copy" % whose),
        (len(partial), f"in which not every {one} has a count", "in {n} not every %s has a count" % one)) if n]
    if not kinds:
        return None
    if len(kinds) == 1:
        (n, said, _), = kinds
        sentences = [f"{name}'s line is not drawn in " + (f"the {number_word(n)} months {said}." if n > 1 else f"the month {said}.")]
    else:
        total = sum(n for n, _, _ in kinds)
        sentences = [f"{name}'s line is not drawn in {number_word(total)} months.",
                     "Of these, " + words_list([of.format(n=number_word(n), have="has" if n == 1 else "have") for n, _, of in kinds]) + "."]
    for sentence in sentences:
        if word_count(sentence) > EVENT_NOTE_WORDS:
            raise PageError(f"a chart's sentence about its gaps is over {EVENT_NOTE_WORDS} words: {sentence}")
    return " ".join(sentences)


GAP_NAME_WORDS = 8  # the longest name a gap note fits: the longest unit name in the panel is six words (Connecticut's "Lower Connecticut River Valley Planning Region")


def view_notes(gap: Callable[[str | None], str | None], rest: list[str | None], start: str) -> dict:
    """A chart's note for each view it opens in: `note` under all its months and, where the
    chart starts before 2023 and so opens on "Since 2023", `note_since_2023` under that view.
    They differ only in the gap sentence, which counts the months each view draws.
    gap: the gap sentence for a view's first month; rest: the chart's other sentences."""
    def joined(view_start):
        return " ".join(n for n in (gap(view_start), *rest) if n) or None
    out = {"note": joined(None)}
    if start < SINCE:
        out["note_since_2023"] = joined(SINCE)
    return out


def chart_rules(breaks: list[str]) -> list[dict]:
    """The vertical rules a chart of counts draws: July 2025, and each break in the series.
    A break in July 2025 itself is one rule."""
    rules = [] if BASELINE_MONTH in breaks else [{"month": BASELINE_MONTH, "label": month_name(BASELINE_MONTH)}]
    rules += [{"month": b, "label": f"New series, {month_name(b)}"} for b in breaks]
    return sorted(rules, key=lambda r: r["month"])


SUBTITLE_WORDS = 30  # the longest the line under a state's name may be


def row_source(subtitle: str | None) -> str | None:
    """A row's page's sentence about its source, from the line under its state's name: what
    follows its last ", from " or ", summed from ", up to a semicolon, as a sentence ("From the
    Department of Economic Security's monthly statistical bulletin."). None where the line has
    neither, or where another sentence follows; state-notes.yaml's `row_source` then gives the
    sentence by hand."""
    if not subtitle:
        return None
    first = subtitle.strip().split(";")[0].rstrip(".")
    at = max(first.rfind(", summed from "), first.rfind(", from "))
    text = first[at + 2:]
    if at < 0 or re.search(r"\.\s+[A-Z]", text):
        return None
    return text[0].upper() + text[1:] + "."


def opening_measure(measures: list[str]) -> str:
    """The measure a page opens on: the first of the page's measures the state publishes."""
    return measures[0]


@dataclass
class StateFacts:
    """What the notes page says of a state that is not in its state file: per measure, which
    rows carry each flag in each month and how many rows there are, the months any row has a
    count and the fewest and most months a row has one; the break note's text; and the rows
    that stopped having a count."""
    carriers: dict[str, dict[str, dict[str, set[str]]]]  # measure -> flag -> month -> rows
    rows: dict[str, dict[str, int]]  # measure -> month -> rows
    held: dict[str, dict]  # measure -> {"months", "first", "last", "row_min", "row_max"}
    names: dict[str, str]
    break_note: str | None
    gone: list[str]  # a sentence for each row with no count from some month to the latest


def state_population(st: str, units: list[dict], county_population: dict[str, int | None]) -> int | None:
    """The residents of the counties a state's place rows cover, each county once (two
    Illinois offices cover Kane County, and its residents are counted once); None where a
    county has no figure."""
    counties = {c for u in units if u["is_place"] for c in counties_of(u)}
    pops = [county_population.get(c) for c in sorted(counties)]
    return sum(pops) if pops and all(p is not None for p in pops) else None


def build_state_page(doc: dict, unit_docs: dict[str, dict], notes: dict, page_measures: tuple[str, ...], population_year: int,
                     *, county_population: dict[str, int | None], statewide: dict[str, dict[str, int | None]],
                     fetches: list[dict], fna_files: list[dict] | None = None,
                     fna_file_of: dict[str, list[int]] | None = None) -> tuple[dict, StateFacts]:
    """The `page` block of states/<st>.json, from the state file's own series and unit rows,
    and what the notes page needs of the state beside it. `statewide`: measure -> month ->
    the state's own statewide figure (its `state_total` row). `fna_files`: FNA's archived
    files, and `fna_file_of` month -> the indexes of those the state's FNA counts were read
    from."""
    st, name = doc["source_id"], doc["name"]
    words = row_words(notes)
    measures = [m for m in page_measures if m in doc["series"]]
    units = doc["units"]
    is_place = {u["source_unit_id"]: u["is_place"] for u in units}
    unit_names = {u["source_unit_id"]: u["name"] for u in units}
    copies = copied_rows(st, notes, {u["source_unit_id"]: u["county_name"] or u["name"] for u in units})
    copies_of: dict[str, dict[str, CopiedRow]] = defaultdict(dict)  # unit -> its own copied months
    for cs in copies.values():
        for c in cs:
            copies_of[c.unit][c.month] = c
    docs_by_id = {d["source_unit_id"]: d for d in unit_docs.values()}
    files, files_of = _files_index(st, unit_docs, file_facts(fetches))
    population = state_population(st, units, county_population)
    shares = sharing(units)
    try:
        cities = independent_cities(units, notes, words)
    except PageError as e:
        raise PageError(f"[{st}] {e}") from None
    unit_of = {u["source_unit_id"]: u for u in units}
    city_word = {}
    for u in units:
        said = {k: v for k, v in (notes.get("city_words") or {}).items() if k == u["source_unit_id"]}
        for word in independent_cities([u], {"city_words": said}, words):
            city_word[u["source_unit_id"]] = word
    facts = StateFacts(carriers={}, rows={}, held={}, names=unit_names, break_note=None, gone=[])
    stray = sorted(set(notes.get("not_places") or {}) - {u for u, place in is_place.items() if not place})
    if stray:
        raise PageError(f"[{st}] state-notes.yaml not_places names rows that are places or absent: {stray}")
    if notes.get("withheld_row") and is_place.get(notes["withheld_row"]) is not False:
        raise PageError(f"[{st}] state-notes.yaml withheld_row names {notes['withheld_row']}, which is not a row of the state that is no place")
    check_left_out(st, notes, is_place)

    by_measure: dict[str, dict] = {}
    any_break = False
    rows_of: dict[str, dict[str, Row]] = {}
    unit_rows_of: dict[str, dict[str, dict[str, Row]]] = {}
    unfiled_of = source_unit_rows_unfiled(unit_docs)
    for measure in measures:
        mw = MEASURE_WORDS[measure]
        series_months = doc["series"][measure]["months"]
        rows = state_rows(series_months, unfiled_of.get(measure, ()))
        copied = copy_months(copies, rows)
        unit_rows = {uid: path_rows(d["paths"][measure], unfiled_months(d["months"], measure)) for uid, d in docs_by_id.items()
                     if measure in d["paths"]}
        rows_of[measure], unit_rows_of[measure] = rows, unit_rows
        check_copied_rows(st, measure, copies, unit_rows)
        _gather(facts, measure, unit_rows)
        hm = headline_month(rows)
        if hm is None:
            raise PageError(f"[{st}] {measure}: no month a headline can sit on")
        # The state's own jump or dip is said from its count, except in a month only some rows carry it.
        direction = state_direction(rows, partly_months(unit_rows))
        chs = changes(rows, hm, direction)
        c12 = chs[0]
        shade = next((c for c in chs if c["pct"] is not None), None)  # the change the map shades by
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
        # The state's own statewide figure for the month, where it prints one: the headline is
        # the sum of the state's rows, which is what is compared with FNA's.
        own_total = statewide.get(measure, {}).get(hm)
        headline = {
            "month": hm, "value": value, "text": count(value),
            # The month leads: it is the second thing a reader needs, and the page's title says whose count.
            "label": f"{month_name(hm)}, {mw['title'][0].lower()}{mw['title'][1:]}",
            "changes": chs, "share": share, "note": note,
            "statewide_value": own_total, "statewide_text": count(own_total) if own_total is not None else None,
            "sum_less_statewide": value - own_total if own_total is not None else None,
            "sum_vs_statewide_pct": _off(value, own_total) if own_total else None,
        }

        cmp = comparison(name, measure, rows, series_months, direction)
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
        rules = chart_rules([break_month] if break_month else [])
        start, end = drawn[0], max(drawn[-1], *fns_drawn) if fns_drawn else drawn[-1]
        note_bits.insert(0, event_note(rows, start, end, words, direction))
        chart = {
            "title": f"{mw['title']} in {name}, by month",
            **view_notes(lambda view: gap_note(name, rows, words, view, copied), note_bits, start),
            "start": start, "end": end, "since_2023": start < SINCE,
            "lines": ([f"{name}'s count", "FNA's count"] if fns_drawn else [f"{name}'s count"]),
            "rules": [r for r in rules if start <= r["month"] <= end],
            "point_labels": point_labels(rows, start, end, direction),
        }

        months, months_note, gone = _month_table(st, name, measure, words, series_months, unit_rows, unit_names, files_of,
                                                 all(is_place.values()), notes, [], unfiled_of.get(measure, ()),
                                                 {m: c for m, c in copies.items() if m in copied})
        facts.gone += [g for g in gone if g not in facts.gone]
        for r in months:
            r["fns_files"] = (fna_file_of or {}).get(r["month"], []) if r["fns_value"] is not None else []

        # The table of the state's rows, in this measure, at the headline month.
        table, kinds = [], Counter()
        # a change's key -> each row's (kind, reason, whether the row has a count in the headline month)
        why_of: dict[str, list[tuple[str | None, str | None, bool]]] = defaultdict(list)
        # A jump or dip every row carries is said from the state's count on each row, as each
        # row's own page says it (`unit_direction`), so the rows give one reason for it.
        wide = wide_months(unit_rows)
        for u in units:
            uid = u["source_unit_id"]
            own = unit_rows.get(uid)
            if own is None:
                continue
            at = own.get(hm)
            latest = at.value if at else None
            u_chs = changes(own, hm, unit_direction(own, rows, wide), copies_of.get(uid))
            u12 = u_chs[0]["pct"]
            ujul = u_chs[1]["pct"] if len(u_chs) > 1 else (u12 if u_chs[0]["from_month"] == BASELINE_MONTH else None)
            for c in u_chs:
                why_of[c["key"]].append((c["reason_kind"], c["reason"], latest is not None))
            pop = u["population_2025"]
            table.append({
                "source_unit_id": uid, "value": latest, "change_12_pct": u12, "change_july_pct": ujul,
                "share_pct": 100.0 * latest / pop if measure == "persons" and latest is not None and pop and uid not in shares
                              and not names_other_row(notes, uid) else None,
            })
        # The heading counts this measure's table, which has no row for a unit without the measure.
        shown = [unit_of[r["source_unit_id"]] for r in table]
        t_places = sum(1 for u in shown if u["is_place"])
        heading, rows_noun = rows_heading(t_places, sum(1 for u in shown if u["is_place"] and u["county_fips"]), words,
                                          [city_word[u["source_unit_id"]] for u in shown if u["source_unit_id"] in city_word],
                                          len(shown) - t_places)
        # A change no row can print is no column of dashes: the column is left out and the
        # table's note says why, once (Alabama after its break, Oregon's July 2025, Ohio's October
        # 2025, Texas's November 2025). The reason is the one the rows with a count in the
        # headline month give; a row with none has no change to print whatever its reason (Texas's
        # State Office row). Where those rows give more than one, the note says each row has one.
        spans = [("twelve_months", "change_12_pct", c12["from_month"])]
        if len(chs) > 1:
            spans.append(("july_2025", "change_july_pct", BASELINE_MONTH))
        columns, unprinted = [], []
        for key, column, a in spans:
            reasons = column_reasons(why_of[key])
            if reasons:
                unprinted.append(unprinted_sentence(a, reasons))
                continue
            columns.append({"key": column, "label": f"From {month_name(a)}", "from_month": a})
            kinds.update(kind for kind, _, _ in why_of[key] if kind)
        dash_words = []
        if kinds.get("break"):
            dash_words.append(f"the two months are on either side of the {month_name(break_month)} break" if break_month
                              else "the two months are in different series")
        if kinds.get("missing") or kinds.get("partial") or kinds.get("incomplete") or kinds.get("zero"):
            dash_words.append("the row has no complete count, or a count of zero, in one of the two months" if kinds.get("zero")
                              else "the row has no complete count in one of the two months")
        if kinds.get("event"):
            dash_words.append("one of the two months is a one-month event")
        froms = [c["from_month"] for c in columns]
        said = [f"Counts are for {month_name(hm)}."]
        if len(froms) == 2:
            said.append(f"Changes are from {month_name(froms[0])} and from {month_name(froms[1])}.")
        elif froms:
            said.append(f"Changes are from {month_name(froms[0])}"
                        + (", twelve months earlier." if columns[0]["key"] == "change_12_pct" else "."))
        said += unprinted
        if dash_words:
            said.append(f"A dash means {words_list(dash_words, 'or')}.")
        if measure == "persons":
            unshared = [u["county_name"] or u["name"] for u in shown if names_other_row(notes, u["source_unit_id"])]
            if unshared:
                said.append(f"No share of residents is printed for {words_list(unshared)}, because another row holds people who live there.")
        caption = " ".join(said)
        columns = [{"key": c["key"], "label": c["label"]} for c in columns]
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
            # Its name as the page prints it (data.py `_combined`, corrected by DISPLAY_NAMES): the
            # map's tooltip and keyboard words read it, not the boundary file's source spelling.
            combined.append({"units": list(feature["units"]), "name": feature["name"], "value": total, "change_pct": pct})
        map_info, extremes = _map(name, words, measure, hm, shade, table, is_place, combined)

        by_measure[measure] = {
            "headline": headline, "comparison": cmp, "break_month": break_month, "break_sentence": break_text,
            "agreement": agree, "chart": chart,
            "months": months, "months_note": months_note,
            "files_once": files_once([[files[i] for i in r["files"]] for r in months if r["state_value"] is not None]),
            "months_caption": (f"Difference is how far {name}'s count is above or below FNA's." if cmp["month"] else None),
            "rows": table, "rows_caption": caption, "change_columns": columns,
            "rows_heading": heading, "rows_noun": rows_noun,
            "map": map_info, "extremes": extremes, "combined": combined,
        }
    if notes.get("break") and not any_break:
        raise PageError(f"[{st}] state-notes.yaml has a break sentence and the series has no break")
    if notes.get("break_notes"):
        if not any_break:
            raise PageError(f"[{st}] state-notes.yaml has a break note and the series has no break")
        facts.break_note = _break_note(st, notes["break_notes"], rows_of, unit_rows_of)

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
    listed = list_names(st, units, shares, words)
    source = notes.get("source_words") or notes.get("source")
    subtitle = notes.get("subtitle") or source
    if subtitle and word_count(subtitle) > SUBTITLE_WORDS:
        raise PageError(f"[{st}] the line under the state's name runs to {word_count(subtitle)} words, past {SUBTITLE_WORDS}; "
                        f"give state-notes.yaml a shorter subtitle, and the rest stays in the notes")
    page = {
        "opens_on": opening_measure(measures),
        "row_words": words,
        "places": n_places,
        "places_single": n_single,
        "places_text": places_text(n_places, n_single, words, cities),
        "source_sentence": source,
        # The line under the state's name: the source sentence, or a shorter one where the
        # source sentence says more than what the rows are and where they come from.
        "subtitle": subtitle,
        # The sentence a row's own page says of its source.
        "row_source": notes.get("row_source") or row_source(subtitle),
        "measures": [{"key": m, "label": MEASURE_WORDS[m]["label"], "noun": MEASURE_WORDS[m]["noun"], "clause": clauses[m]} for m in measures],
        "rows": [{"source_unit_id": u["source_unit_id"], "name": u["name"], "list_name": listed[u["source_unit_id"]], "is_place": u["is_place"],
                  "label": row_label(st, u, notes, words, shares.get(u["source_unit_id"]), unit_names),
                  "shares": sorted({o for others in shares.get(u["source_unit_id"], {}).values() for o in others})} for u in units],
        "files": files,
        "fna_files": list(fna_files or []),
        # Under the month table: where its FNA column comes from.
        "fna_source": fna_source(list(fna_files or []), "FNA's counts in this table"),
        "by_measure": by_measure,
        "band": dict(SHUTDOWN),
        "notes_link": f"Notes on {name}'s numbers",
        "notes_anchor": st,
    }
    return page, facts


def _gather(facts: StateFacts, measure: str, unit_rows: dict[str, dict[str, Row]]) -> None:
    """Record, for a measure, which rows carry each flag in each month, how many rows each
    month has, and the months the rows have a count."""
    carriers: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    n: dict[str, int] = Counter()
    any_count: set[str] = set()
    per_row = []
    for uid, rows in unit_rows.items():
        mine = 0
        for m, r in rows.items():
            if r.value is None and not r.flags:
                continue
            n[m] += 1
            for f in r.flags:
                carriers[f][m].add(uid)
            if r.value is not None:
                any_count.add(m)
                mine += 1
        per_row.append(mine)
    facts.carriers[measure] = {f: dict(by_m) for f, by_m in carriers.items()}
    facts.rows[measure] = dict(n)
    held = sorted(any_count)
    facts.held[measure] = {"months": len(held), "first": held[0] if held else None, "last": held[-1] if held else None,
                           "row_min": min(per_row, default=0), "row_max": max(per_row, default=0)}


def _break_note(st: str, template: str, rows_of: dict[str, dict[str, Row]], unit_rows_of: dict[str, dict[str, dict[str, Row]]]) -> str:
    """The notes page's sentence on a state's break (`break_notes` in state-notes.yaml), for
    every measure at once: {left:<row>:<measure>} the count a row lost into the break month,
    {fell:<measure>} and {rose:<measure>} the percent the state's total moved, each refused
    where the series moved the other way."""
    def fill(match: re.Match) -> str:
        kind, _, rest = match.group(1).partition(":")
        if kind == "left":
            row, _, measure = rest.rpartition(":")
        else:
            row, measure = None, rest
        rows = rows_of.get(measure)
        if rows is None or kind not in ("left", "fell", "rose"):
            raise PageError(f"[{st}] the break note has an unknown slot {{{match.group(1)}}}")
        breaks = sorted(m for m, r in rows.items() if "series_break" in r.flags)
        if len(breaks) != 1:
            raise PageError(f"[{st}] the break note names {measure}, whose series has {len(breaks)} breaks")
        b = breaks[0]
        prev = add_months(b, -1)
        if month_name(b) not in template:
            raise PageError(f"[{st}] the break note does not name {month_name(b)}, the month of the break")
        if kind == "left":
            own = unit_rows_of[measure].get(row)
            before, after = (own or {}).get(prev), (own or {}).get(b)
            if before is None or after is None or before.value is None or after.value is None or after.value >= before.value:
                raise PageError(f"[{st}] the break note says {row} lost {measure} in {b}, and it did not")
            return count(before.value - after.value)
        d = _pct(rows[b].value if b in rows else None, rows[prev].value if prev in rows else None)
        if d is None or (d >= 0 if kind == "fell" else d <= 0):
            raise PageError(f"[{st}] the break note says the total of {measure} {kind} in {b}, and it did not")
        return f"{abs(d):.1f}"

    return re.sub(r"\{([^{}]+)\}", fill, template)


# --- applications and closures --------------------------------------------------------------

# The page's title for a state's extra panels, and each panel's chart title.
FLOWS_TITLE = {"la": "Applications and closures", "ca": "Applications, cases and renewals", "nc": "Application timeliness"}
PANEL_TITLE = {
    "la_closures": "Cases closed in {name}, by reason and the month the closure took effect",
    "la_applications": "Applications certified and rejected in {name}, by month",
    "ca_applications": "Applications received, approved and denied in {name}, by month",
    "ca_flows": "Cases added and cases discontinued in {name}, by month",
    "ca_renewals": "Renewals not submitted, and submitted renewals found ineligible, in {name}, by the month they fell due",
    "ca_timeliness": "Applications approved on time in {name}, by month",
    "nc_timeliness": "Applications processed on time in {name}, by week",
}
# Each value a panel draws or tabulates, named as the source names it (design.md, *Applications and closures*).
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
    "approved_timely_30d_pct": "Approved without a county delay past 30 days",
    "expedited_issued_1_3d_pct": "Expedited, benefits issued in 1 to 3 days",
    "timely_share_pct": "Processed on time", "apps_timely_all": "On time", "apps_untimely_all": "Not on time",
    "timely_expedited_share_pct": "Expedited on time, share", "timely_not_expedited_share_pct": "Other on time, share",
}
# The flags a panel's chart marks over the months that carry them, each with the label above
# the plot: months drawn as printed that the source itself qualifies (design.md, *Louisiana*).
PANEL_MARKS = {"effective_month_disputed": "Published two ways", "redets_extended_storm": "Renewals extended"}
NOT_DRAWN_ORDER = ("partial_month", "source_defect", "before_series_break", "suppressed")


def panel_marks(panel: dict) -> list[dict]:
    """The spans a panel's chart marks: for each PANEL_MARKS flag, each run of consecutive drawn
    periods that carry it, from its first month to its last, with the flag's label."""
    out = []
    for flag, label in PANEL_MARKS.items():
        months = sorted({_period_month(panel, r) for r in panel["rows"] if r["drawn"] and flag in r["flags"]})
        for m in months:
            if out and out[-1]["flag"] == flag and add_months(out[-1]["to"], 1) == m:
                out[-1]["to"] = m
            else:
                out.append({"flag": flag, "from": m, "to": m, "label": label})
    return [{k: v for k, v in o.items() if k != "flag"} for o in sorted(out, key=lambda o: o["from"])]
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


def explained(texts: list[str]) -> set[str]:
    """The months a hand-written note already says are not drawn: every month a note that
    says "not drawn" names."""
    return {m for t in texts if "not drawn" in t for m in months_named(t)}


def gap_lines(panel: dict, row: dict) -> list[str]:
    """The lines a drawn month leaves out because the source's own figure is wrong
    (`mechanism.build_panel`): the keys of the panel's series that are null in it."""
    if not row["drawn"] or "source_defect" not in row["flags"]:
        return []
    return [k for k in panel["series"] if row["values"][k] is None]


def not_drawn_sentence(panel: dict, unit_names: dict[str, str], said: set[str] = frozenset()) -> str | None:
    """Which of a panel's periods are not drawn and why, from its rows, less a reason whose
    months a note beside it already says are not drawn (`said`), so the reason is given once.
    A drawn month with a source defect in one line has that line named (`mechanism.build_panel`)."""
    by_reason: dict[str, dict] = {}
    gaps: dict[str, list[str]] = {}  # a line's key -> the months only it is not drawn
    for r in panel["rows"]:
        if r["drawn"]:
            for k in gap_lines(panel, r):
                gaps.setdefault(k, []).append(_period_month(panel, r))
            continue
        reason = next((f for f in NOT_DRAWN_ORDER if f in r["flags"]), "no_value")
        entry = by_reason.setdefault(reason, {"months": [], "units": set()})
        entry["months"].append(_period_month(panel, r))
        entry["units"].update(r["missing_units"])
    parts = []
    for reason, e in by_reason.items():
        if set(e["months"]) <= set(said):
            continue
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
    for k, months in gaps.items():
        if not set(months) <= set(said):
            parts.append(f"The line “{PANEL_LABEL[k]}” is not drawn for {month_list(sorted(set(months)))}. The source's own figure is wrong.")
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
                if f == "source_defect" and (lines := gap_lines(p, r)):  # the row's other figures are sound
                    phrase += f" ({words_list([PANEL_LABEL[k] for k in lines])})"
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
        missing = not_drawn_sentence(p, unit_names, explained([note] if note else []))
        if short is not None and short.get("about") == "not_drawn" and missing is None:
            raise PageError(f"[{st}] state-notes.yaml panel_short.{pid} points at the months not drawn, and every month is drawn")
        out.append({
            "id": pid, "title": PANEL_TITLE[pid].format(name=name), "note": note, "note_anchor": anchor,
            "labels": {k: PANEL_LABEL[k] for k in keys}, "row_notes": row_notes, "not_drawn": missing, "marks": panel_marks(p),
        })
    n = len(out)
    title = f"{FLOWS_TITLE[st]} in {name}"
    return {
        "title": title,
        "link": f"{title} ({n} chart{'s' if n != 1 else ''})",
        "intro": (f"{'These charts are' if n != 1 else 'This chart is'} for {name} as a whole, as the state counts "
                  f"{'them' if n != 1 else 'it'}. {FNA_FULL} publishes {'none of these series' if n != 1 else 'no such series'} monthly by state, "
                  f"so {'no chart has an' if n != 1 else 'the chart has no'} FNA line."),
        "waiver_sentence": waiver_sentence(name, doc["waiver"]),
        "panels": out,
    }


# --- a county's page ---------------------------------------------------------------------


def _than(pct: float, month: str, noun_more: str = "more", noun_fewer: str = "fewer") -> str:
    if round(pct, 1) == 0:
        return f"about the same as in {month_name(month)}"
    return f"{abs(pct):.1f} percent {noun_more if pct > 0 else noun_fewer} than in {month_name(month)}"


LEFT_OUT_WORDS = 25  # the longest a sentence on who a county's count leaves out may be (*The rule against regrowth*)


def check_left_out(st: str, notes: dict, is_place: dict[str, bool]) -> None:
    """state-notes.yaml's `left_out` names rows of the state: `rows` that are no place, and
    `except` and `counties` that are places. A name that is neither stops the build, so a row a
    source renames cannot leave a county's page silent about whom its count leaves out."""
    entry = notes.get("left_out")
    if not entry:
        return
    counties = entry.get("counties") or {}
    away = [*entry["rows"], *(r for c in counties.values() for r in c["rows"])]
    stray = sorted({r for r in away if is_place.get(r) is not False} | {c for c in [*(entry.get("except") or ()), *counties] if not is_place.get(c)})
    if stray:
        raise PageError(f"[{st}] state-notes.yaml left_out names rows that are absent, or places where it wants a row that is "
                        f"none, or the reverse: {stray}")


def left_out_of(notes: dict, uid: str, is_place: bool) -> dict | None:
    """Whom a county's count leaves out: the state's `left_out` entry, or the county's own where
    it has one. None for a row that is no place, one the entry excepts, and a state without one."""
    entry = notes.get("left_out")
    if not entry or not is_place or uid in (entry.get("except") or ()):
        return None
    return (entry.get("counties") or {}).get(uid) or entry


def names_other_row(notes: dict, uid: str) -> bool:
    """Whether a county has a `left_out` entry of its own: another row is known to hold people of
    this county, so its count is the row's, not the county's, and no share of residents is given."""
    return uid in ((notes.get("left_out") or {}).get("counties") or {})


def left_out_sentence(uid: str, entry: dict, measure: str, noun: str, hm: str, unit_docs: dict[str, dict]) -> str:
    """The entry's sentence, with the count its rows held in the county's headline month."""
    held = {r: next((x["value"] for x in unit_docs[r]["paths"].get(measure, ()) if x["month"] == hm), None) for r in entry["rows"]}
    absent = sorted(r for r, v in held.items() if v is None)
    if absent:
        raise PageError(f"{uid}: its page says how many {noun} are in the rows its count leaves out, and {absent} have no count for {hm}")
    text = entry["text"].format(count=count(sum(held.values())), noun=noun, month=month_name(hm))
    if word_count(text) > LEFT_OUT_WORDS:
        raise PageError(f"{uid}: the sentence on whom its count leaves out is over {LEFT_OUT_WORDS} words: {text!r}")
    return text


DOUBT_WORDS = 25  # the longest the sentence on a latest count in doubt may be (*The rule against regrowth*)


def doubt_sentence(uid: str, own: dict[str, Row], hm: str, notes: dict) -> str | None:
    """That the count a row's page leads with is in doubt, where its latest month carries
    `doubtful_value`: the state's own words (state-notes.yaml `latest_doubt`), with the first
    month of the run of doubted months that ends there, or the flag's own words. None otherwise."""
    if "doubtful_value" not in own[hm].flags:
        return None
    first = hm
    for m in sorted((m for m in own if m < hm), reverse=True):
        if "doubtful_value" not in own[m].flags:
            break
        first = m
    text = (notes.get("latest_doubt") or f"{flag_phrase("doubtful_value")}.").format(first=month_name(first))
    if word_count(text) > DOUBT_WORDS:
        raise PageError(f"{uid}: the sentence on its latest count's doubt is over {DOUBT_WORDS} words: {text!r}")
    return text


def count_sentence(*, where: str, noun: str, hm: str, value: int, share_pct: float | None, lead: str | None = None) -> str:
    """The first sentence of a row's page, and of its answer in the home page's finder: the
    count, its month and the share of residents where there is one. `lead` as in `opening_sentence`."""
    first = lead or f"{count(value)} {noun} {where} in {month_name(hm)}"
    return first + (f", {share_pct:.1f} percent of residents." if share_pct is not None else ".")


def opening_sentence(*, where: str, noun: str, hm: str, value: int, share_pct: float | None, chs: list[dict],
                     state_name: str, state_chs: list[dict], lead: str | None = None,
                     than: tuple[str, str] = ("more", "fewer"), left_out: str | None = None,
                     doubt: str | None = None, doubted: Collection[str] = ()) -> str:
    """The county page's headline, as sentences: the count and its month, the share of
    residents where there is one, that the count is in doubt where it is (`doubt`), whom it
    leaves out where another row holds them (`left_out`), the changes, which of the months they
    are from is in doubt too (`doubted`, the row's doubted months), and the state's changes over the same months.
    `lead` replaces the first clause and `than` the words of a change, for a row that is no
    count of people (Massachusetts's withheld counts: "summed to", "higher", "lower")."""
    first = count_sentence(where=where, noun=noun, hm=hm, value=value, share_pct=share_pct, lead=lead)
    printed = [c for c in chs if c["pct"] is not None]
    between = [s for s in (doubt, left_out) if s]
    parts = [first, *between]
    if printed:
        # "That" would be what the sentence before is about: the other rows' count, or the doubt.
        than = ("higher", "lower") if between else than
        parts.append(("The count is " if between else "That is ") + " and ".join(_than(c["pct"], c["from_month"], *than) for c in printed) + ".")
    shaky = [month_name(c["from_month"]) for c in printed if c["from_month"] in doubted]
    if shaky:
        parts.append(f"The figure{'s' if len(shaky) > 1 else ''} for {words_list(shaky)} {'are' if len(shaky) > 1 else 'is'} in doubt{' too' if doubt else ''}.")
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


def compared_index(own: dict[str, Row], srows: dict[str, Row], drawn: list[str]) -> dict | None:
    """A row and its state, each 100 at one base month, for the county page's "Compared with
    <state>" view. The index covers the latest series only: the months of the segment the row's
    last drawn month is in, where the state's months are in one segment too. A count after a
    break is not the count before it, so an index carried across the break would draw the
    break's step as a change; one that restarted at 100 would draw the step as no change. The
    base is the first month of that series both are drawn. `drawn`: the row's drawn months in
    order, and the base is the first of them that is no one-month event for the row or the
    state. None where the two share no such month."""
    if not drawn:
        return None
    segment = own[drawn[-1]].segment
    both = [m for m in drawn if own[m].segment == segment and m in srows and srows[m].usable and srows[m].value]
    if both:
        both = [m for m in both if srows[m].segment == srows[both[-1]].segment]
    # Every point of an index is a change from its base, so the base is no one-month event.
    both = both[next((i for i, m in enumerate(both) if point_ok(own[m]) and point_ok(srows[m])), len(both)):]
    if not both or not own[both[0]].value:
        return None
    base, end = both[0], drawn[-1]
    state_segment = srows[base].segment
    months = sorted(m for m in own if base <= m <= end)

    def unit(m: str) -> float | None:
        r = own[m]
        return 100.0 * r.value / own[base].value if r.usable and r.value is not None and r.segment == segment else None

    def state(m: str) -> float | None:
        r = srows.get(m)
        return 100.0 * r.value / srows[base].value if r and r.usable and r.value is not None and r.segment == state_segment else None

    return {"base_month": base, "months": months, "unit": [unit(m) for m in months], "state": [state(m) for m in months]}


def compared_marks(own: dict[str, Row], index: dict, labels: list[dict], words: dict, direction=None) -> dict:
    """How the compared view marks the one-month events it draws. A chart draws what was counted
    and marks it, and the rule against printing a change governs numbers and sentences, so the
    index keeps its event months and says of them what the count chart says: `note`, the chart's
    sentence over the index's own months; `point_labels`, the count chart's labels (`labels`)
    that fall on a month the index draws; and `month_notes`, month to each event of the row's
    in words, the shutdown month included, for the view's table. direction: as in `changes`."""
    drawn = [m for m, v in zip(index["months"], index["unit"]) if v is not None]
    values = direction or {k: r.value for k, r in own.items()}
    notes = {m: [directed(flag_phrase(f, **words), [m], values) for f in BAD_END_FLAGS if f in own[m].flags] for m in drawn}
    return {"note": event_note(own, index["months"][0], index["months"][-1], words, direction),
            "point_labels": [label for label in labels if label["month"] in drawn],
            "month_notes": {m: said for m, said in notes.items() if said}}


def build_unit_page(state_doc: dict, state_page: dict, unit_doc: dict, row: dict, notes: dict, population_year: int,
                    wide: dict[str, set[str]] | None = None, partly: dict[str, set[str]] | None = None,
                    unfiled: dict[str, set[str]] | None = None, unit_docs: dict[str, dict] | None = None) -> dict:
    """The `page` block of units/<st>/<code>.json. wide: per measure, the months whose jump or
    dip every row of the state carries (`source_wide`), which the row's page says of the state's
    count, naming the state; partly: per measure, the months only some rows carry one
    (`source_partly`), in which the state's own changes keep both words; unfiled: per measure,
    the state's months no archived file holds (`source_unit_rows_unfiled`); unit_docs: the
    state's unit files by id, for the counts of the rows a county's count leaves out."""
    st, state_name = state_doc["source_id"], state_doc["name"]
    words = state_page["row_words"]
    # A row that shares its county with another row is titled by its own name, never the
    # county's: its count is not the county's count.
    shared = bool(row["shares"])
    title = unit_doc["name"] if shared else (unit_doc["county_name"] or unit_doc["name"])
    left_out = left_out_of(notes, unit_doc["source_unit_id"], unit_doc["is_place"])
    # A county another row is known to hold people of: its count is said to be its row's.
    row_only = names_other_row(notes, unit_doc["source_unit_id"])
    if not unit_doc["is_place"]:
        where, at = f"were in {state_name}'s {unit_doc['name']} row", f"in {state_name}'s {unit_doc['name']} row"
    elif row_only:
        where, at = f"were in {state_name}'s {title} row", f"in {state_name}'s {title} row"
    elif words["one"] == "office":
        where, at = f"received SNAP through {title}", f"through {title}"
    else:
        where, at = f"in {title} received SNAP", f"in {title}"
    measures = [m["key"] for m in state_page["measures"] if m["key"] in unit_doc["paths"]]
    if not measures:
        raise PageError(f"[{st}] {unit_doc['source_unit_id']} has no measure the page draws")
    # Its residents are no share's denominator where another row serves the same county.
    pop = None if shared else unit_doc["population_2025"]
    withheld = unit_doc["source_unit_id"] == notes.get("withheld_row")
    copies = copied_rows(st, notes, {u["source_unit_id"]: u["county_name"] or u["name"] for u in state_doc["units"]})
    # The row's own months left out as copies: each says so, in place of the flags' words.
    mine = {c.month: c for cs in copies.values() for c in cs if c.unit == unit_doc["source_unit_id"]}
    by_measure = {}
    # For the month table, which prints every measure: each measure's notes before any is said
    # once, its months with a count, its months with a row, and its series flags said once.
    raw: dict[str, dict[str, list[str]]] = {}
    counted_of: dict[str, list[str]] = {}
    held_of: dict[str, set[str]] = {}
    series_once: dict[str, list[str]] = {}
    for measure in measures:
        mw = MEASURE_WORDS[measure]
        own = path_rows(unit_doc["paths"][measure], unfiled_months(unit_doc["months"], measure))
        srows = state_rows(state_doc["series"][measure]["months"], (unfiled or {}).get(measure, ()))
        # The notes of the every-month table, by month: the flags of the row's own rows, in words.
        month_notes: dict[str, list[str]] = {}
        direction = unit_direction(own, srows, (wide or {}).get(measure, set()), state_name)
        for m, r in sorted(own.items()):
            if m in mine and r.value is None:
                month_notes[m] = [copy_phrase(mine[m])]
                continue
            for f in sorted(r.flags):
                phrase = NO_FILE.format(whose=f"{title}'s") if f == "not_reported" and r.unfiled else flag_phrase(f, **words)
                phrase = directed(phrase, [m], direction) if phrase else phrase
                if phrase and phrase not in month_notes.setdefault(m, []):
                    month_notes[m].append(phrase)
        counted = [m for m, r in own.items() if r.value is not None]
        raw[measure], counted_of[measure], held_of[measure] = {m: list(v) for m, v in month_notes.items()}, counted, set(own)
        before = list(month_notes[counted[0]]) if counted and counted[0] in month_notes else []
        months_note = said_once([month_notes[m] for m in counted] if all(m in month_notes for m in counted) else [], f"{title}'s")
        # The phrases the note says once, each true of every month with a count: the table's CSV
        # puts them back on those months.
        months_once = [p for p in before if p not in month_notes[counted[0]]] if months_note else []
        # A flag of the whole series that no cell prints, said once where every counted month carries it.
        series_once[measure] = [f for f in SERIES_SAID_ONCE if counted and all(f in own[m].flags for m in counted)]
        if series_once[measure]:
            months_note = " ".join(filter(None, [months_note, series_sentences(series_once[measure], f"{title}'s")]))
            months_once += [series_phrase(f) for f in series_once[measure]]
        month_notes = {m: v for m, v in month_notes.items() if v}
        hm = headline_month(own)
        if hm is None:
            by_measure[measure] = {"headline": None, "sentence": f"{title} has no month with a complete count of {mw['noun']}.",
                                   "chart": None, "index": None, "month_notes": month_notes, "months_note": months_note,
                                   "months_once": months_once}
            continue
        chs = changes(own, hm, direction, mine)
        s_chs = changes(srows, hm, state_direction(srows, (partly or {}).get(measure, set()), state_name))
        value = own[hm].value
        share = 100.0 * value / pop if measure == "persons" and pop and not row_only else None
        doubt = doubt_sentence(unit_doc["source_unit_id"], own, hm, notes)
        doubted = {m for m, r in own.items() if "doubtful_value" in r.flags}
        away = left_out_sentence(unit_doc["source_unit_id"], left_out, measure, mw["noun"], hm, unit_docs or {}) if left_out else None
        if withheld:
            # The row that holds the counts the source withheld (Massachusetts's Suppressed
            # Counts) sums withheld cells, not people, so its page says withheld counts, and it
            # is compared with no one: the state's changes and the compared view are of people.
            sentence = opening_sentence(where=where, noun=mw["noun"], hm=hm, value=value, share_pct=None, chs=chs,
                                        state_name=state_name, state_chs=[], than=("higher", "lower"), doubt=doubt, doubted=doubted,
                                        lead=f"{state_name}'s withheld counts of {mw['noun']} summed to {count(value)} in {month_name(hm)}")
        else:
            sentence = opening_sentence(where=where, noun=mw["noun"], hm=hm, value=value, share_pct=share, chs=chs,
                                        state_name=state_name, state_chs=s_chs, doubt=doubt, doubted=doubted,
                                        left_out=away)
        drawn = sorted(m for m, r in own.items() if r.usable and r.value is not None)
        start, end = drawn[0], drawn[-1]
        rules = chart_rules(sorted(m for m, r in own.items() if "series_break" in r.flags))
        index = None if withheld else compared_index(own, srows, drawn)
        chart_title = f"{state_name}'s withheld counts of {mw['noun']}, summed, by month" if withheld else f"{mw['title']} {at}, by month"
        if index:
            index["title"] = f"{mw['title']} {at} and across {state_name}, {month_name(index['base_month'])} = 100"
        by_measure[measure] = {
            "headline": {"month": hm, "value": value, "text": count(value), "changes": chs,
                         "share": ({"pct": share, "text": f"{share:.1f}%", "label": f"Share of {count(pop)} residents ({population_year})"}
                                   if share is not None else None),
                         "state_changes": s_chs},
            "sentence": sentence,
            # What the home page's finder says of the row (site/finder.py): a row that is no place is not in it.
            "answer": ({"text": count_sentence(where=where, noun=mw["noun"], hm=hm, value=value, share_pct=share),
                        "doubt": doubt, "left_out": away, "row_only": row_only} if unit_doc["is_place"] else None),
            "chart": {"title": chart_title, "start": start, "end": end, "since_2023": start < SINCE,
                      "rules": [r for r in rules if start <= r["month"] <= end],
                      **view_notes(lambda view: gap_note(title, own, words, view, [m for m in mine if own.get(m) and own[m].value is None], "its"),
                                   [event_note(own, start, end, words, direction)], start),
                      "point_labels": point_labels(own, start, end, direction)},
            "index": index,
            "month_notes": month_notes,
            "months_note": months_note,
            "months_once": months_once,
        }
        if index:
            index.update(compared_marks(own, index, by_measure[measure]["chart"]["point_labels"], words, direction))
            state_gap = index_gap_note(state_name, index, srows, words, copy_months(copies, srows))
            if state_gap:
                index["note"] = " ".join(n for n in (state_gap, index["note"]) if n)

    facts = []
    if unit_doc["county_fips"]:
        facts.append({"label": "County FIPS code", "text": unit_doc["county_fips"]})
    elif unit_doc["member_counties"]:
        facts.append({"label": "Counties", "text": words_list([c["name"] for c in unit_doc["member_counties"]])})
    if shared:
        by_id = {u["source_unit_id"]: u for u in state_doc["units"]}
        county = {c["fips"]: c["name"] for u in state_doc["units"] for c in u["member_counties"]}
        county.update({u["county_fips"]: u["county_name"] for u in state_doc["units"] if u["county_fips"]})
        common = sorted(set(counties_of(by_id[unit_doc["source_unit_id"]])) & {c for o in row["shares"] for c in counties_of(by_id[o])})
        facts.append({"label": f"Also serving {words_list([county[c] for c in common])}",
                      "text": words_list([by_id[o]["name"] for o in row["shares"]])})
    if pop:
        facts.append({"label": f"Population, {population_year}", "text": count(pop)})
    # The files each month of the row's table was read from, for the sentence that names them
    # once where they never change.
    entry = {f["path"]: f for f in state_page["files"]}
    paths_of: dict[str, set[str]] = defaultdict(set)
    counted_months = {r["month"] for r in unit_doc["months"] if r["value"] is not None}
    for r in unit_doc["months"]:
        if r["archive_path"]:
            paths_of[r["month"]].add(r["archive_path"])
    # A row with no count in any month (Connecticut's Unknown) is named once by the files of every month.
    by_month = {m: [entry[p] for p in sorted(paths_of.get(m, ()))] for m in counted_months or paths_of}
    table = every_measure_table(measures, by_measure, raw, counted_of, held_of, series_once, f"{title}'s")
    return {
        "title": title,
        # The subtitle under the page's title: the state table's phrase, opening with a capital.
        "label": row["label"][0].upper() + row["label"][1:] if row["label"] else None,
        "state": state_name,
        "opens_on": measures[0],
        "measures": [m for m in state_page["measures"] if m["key"] in measures],
        "by_measure": by_measure,
        "month_notes": table["month_notes"],
        "month_notes_csv": table["month_notes_csv"],
        "months_note": table["months_note"],
        "facts": facts,
        # A row that is no place (Connecticut's Unknown and Out of State) is no sum of towns.
        "source_sentence": (notes.get("row_source_not_places") if not unit_doc["is_place"] else None) or state_page["row_source"],
        "files_once": files_once([paths for _, paths in sorted(by_month.items())]),
        "band": dict(SHUTDOWN),
        "notes_link": state_page["notes_link"],
        "notes_anchor": state_page["notes_anchor"],
    }


def series_phrase(flag: str) -> str:
    """A SERIES_SAID_ONCE flag as a note of its own, for a table's download: its glossary term."""
    return glossary_term(flag)


def series_sentences(flags: list[str], whose: str, of: str | None = None) -> str:
    """The table's note for the SERIES_SAID_ONCE flags every month of a row carries: "Each of
    Hennepin County's counts here includes people on state-funded food assistance, which FNA
    does not count." `of` names the measures, as in `said_once`."""
    counts = f"counts of {of}" if of else "counts"
    return " ".join(f"Each of {whose} {counts} here {SERIES_SAID_ONCE[f]}." for f in flags)


def notes_by_month(measures: list[str], notes_of: dict[str, dict[str, list[str]]], held_of: dict[str, set[str]]) -> dict[str, list[str]]:
    """One Notes cell per month for a table that prints every measure: a phrase that every
    measure with a row that month carries, as it is, and one that only some carry, followed by
    those measures ("The printed total differs from the sum of its parts (adults and
    children)"). notes_of: measure -> month -> phrases; held_of: measure -> its months."""
    out: dict[str, list[str]] = {}
    for m in sorted({m for n in notes_of.values() for m in n if n[m]}):
        present = [x for x in measures if m in held_of[x]]
        cell: list[str] = []
        for p in dict.fromkeys(p for x in measures for p in notes_of[x].get(m, [])):
            on = [x for x in present if p in notes_of[x].get(m, [])]
            cell.append(p if on == present else f"{p} ({words_list([MEASURE_WORDS[x]['noun'] for x in on])})")
        out[m] = cell
    return out


def every_measure_table(measures: list[str], by_measure: dict[str, dict], raw: dict[str, dict[str, list[str]]],
                        counted_of: dict[str, list[str]], held_of: dict[str, set[str]], series_once: dict[str, list[str]],
                        whose: str) -> dict:
    """A row's month table, which prints every measure in a column of its own, with one Notes
    cell: each month's notes for every measure (`notes_by_month`), what is said once above it,
    and every note again for the download. A note said once of every measure is said as each
    measure's table says it; one said of some measures names them ("Each count of adults here
    is computed from figures the source prints.")."""
    cells = notes_by_month(measures, {x: by_measure[x]["month_notes"] for x in measures}, held_of)
    # What the note says once goes back on each month with a count, for the CSV.
    csv_of = {x: {m: [*(map(series_phrase, series_once[x]) if m in counted_of[x] else ()), *raw[x].get(m, [])]
                  for m in set(raw[x]) | set(counted_of[x])} for x in measures}
    groups: dict[str | None, list[str]] = defaultdict(list)
    for x in measures:
        groups[by_measure[x]["months_note"]].append(x)
    if len(groups) == 1:
        note = next(iter(groups))
    else:
        said = []
        for text, xs in groups.items():
            if text is None:
                continue
            of = words_list([MEASURE_WORDS[x]["noun"] for x in xs])
            first = xs[0]
            notes = [list(raw[first][m]) for m in counted_of[first]] if all(m in raw[first] for m in counted_of[first]) else []
            said.append(" ".join(filter(None, [said_once(notes, whose, of=of), series_sentences(series_once[first], whose, of) if series_once[first] else None])))
        note = " ".join(said) or None
    return {"month_notes": cells, "month_notes_csv": notes_by_month(measures, csv_of, held_of), "months_note": note}


# --- the home page -------------------------------------------------------------------------


# Where the home table's difference from FNA cannot be printed, its cell says why: the row is
# FNA's own count (a state with no page), or the state's count and FNA's share no month that is
# no one-month event in the state's series (the comparison sentence's own reason).
DIFFERENCE_IS_FNA = "FNA's count"


def fna_difference(name: str, measure: str, months: list[dict]) -> dict:
    """A panel state's difference from FNA on the home table: the number and the month the state
    page's comparison sentence gives (`comparison`, over the same series), signed, the state
    against FNA. `text` is the cell, `phrase` the words a phone prints under the state's name,
    and `reason` where no month can be compared."""
    cmp = comparison(name, measure, state_rows(months), months)
    m = cmp["month"]
    if m is None:
        why = NO_SHARED_MONTH[0].upper() + NO_SHARED_MONTH[1:]
        return {"pct": None, "month": None, "difference": None, "text": why, "phrase": f"{why}.", "reason": why, "first_release": False}
    a, b = cmp["state_value"], cmp["fns_value"]
    first = any(bool(set(r["fns_flags"]) & FIRST_RELEASE_FLAGS) for r in months if r["month"] == m)
    if a == b:
        text, phrase = "the same", f"The same as FNA's in {month_name(m)}"
    else:
        size = difference_size(a, b, measure, signed=True)
        text, phrase = size, f"{size[1:]} {'above' if a > b else 'below'} FNA's in {month_name(m)}"
    return {"pct": cmp["difference_pct"], "month": m, "difference": cmp["difference"], "text": text, "phrase": phrase, "reason": None,
            "first_release": first}


def national_rows(national: dict) -> dict[str, Row]:
    """FNA's national count as rows, each month carrying every flag any state's FNA row
    carries that month, so the country's headline and changes obey the one-month events
    (the shutdown month) as every state's do."""
    flags: dict[str, set[str]] = defaultdict(set)
    for j in national["jurisdictions"]:
        for r in j["months"]:
            flags[r["month"]].update(r["flags"])
    return {p["month"]: Row(p["persons"], frozenset(flags[p["month"]]), "series", p["persons"] is not None) for p in national["path"]}


def coverage_runs(whole: Collection[str], some: Collection[str]) -> list[dict]:
    """The months a state has county counts for, as runs of consecutive months for the home
    table's bars: `whole` where every county has one, false where only some do. A gap between
    runs is months with no count on file."""
    runs: list[dict] = []
    for m in sorted(set(whole) | set(some)):
        if runs and add_months(runs[-1]["to"], 1) == m and runs[-1]["whole"] == (m in whole):
            runs[-1]["to"] = m
        else:
            runs.append({"from": m, "to": m, "whole": m in whole})
    return runs


def agreement_sentence(within: int, months: int) -> str:
    """How often the states' own totals and FNA's agree, for the home page."""
    return (f"Of the {months:,} monthly totals of people that both a state here and FNA have published, {within:,} are within "
            f"{TOLERANCE_PCT:.0f} percent of FNA's.")


def label_difference_months(diffs: list[dict]) -> str | None:
    """The month the home table's difference column is headed with, and each cell's
    `month_label`. The difference is for the month the state page compares, the same for most
    states: the heading names the month most of the cells are for (not the latest: one state a
    month ahead of the rest would put the rest under a heading not theirs), and a cell for
    another month names its own, so no column repeats a date. Ties go to the later month."""
    compared = Counter(d["month"] for d in diffs if d["month"])
    month = max(compared, key=lambda m: (compared[m], m)) if compared else None
    for d in diffs:
        d["month_label"] = month_name(d["month"]) if d["month"] and d["month"] != month else None
    return month


def difference_note(rows: list[dict], first_release: bool = True) -> str:
    """The words under the home table's difference column, true of every cell they speak of:
    what the difference is, that one which rounds to 0.0 percent is a count of people, and which
    cells compare with a first release of FNA's count, which FNA will revise (named by state
    where the others are fewer; left out with first_release false, where the page says it
    elsewhere)."""
    said = ["Difference from FNA is the state's count against FNA's in the latest month both have published that is "
            "not a one-month event.",
            f"A difference that rounds to 0.0 percent is given in {MEASURE_WORDS['persons']['noun']}, or as “the same” where "
            "the two counts are equal."]
    if not first_release:
        return " ".join(said)
    compared = [r for r in rows if r["fna_difference"]["month"]]
    first = [r["name"] for r in compared if r["fna_difference"]["first_release"]]
    other = [r["name"] for r in compared if not r["fna_difference"]["first_release"]]
    revised = "a first release of FNA's count, which FNA will revise"
    if first and not other:
        said.append(f"Every difference is against {revised}.")
    elif first and len(other) <= len(first):
        said.append(f"Every difference but {words_list([f"{n}'s" for n in other])} is against {revised}.")
    elif first:
        said.append(f"The difference{'s' if len(first) > 1 else ''} for {words_list(first)} {'are' if len(first) > 1 else 'is'} "
                    f"against {revised}.")
    return " ".join(said)


def fna_source(files: list[dict], what: str) -> str | None:
    """The sentence that names FNA's archived file or files a set of counts was read from, each
    with its fetch date: "FNA's counts in this table were read from snap.zip, fetched on October 9,
    2026." The page links each file's name where it appears. None where no file is known."""
    if not files:
        return None
    named = words_list([f"{f['name']}, {f['fetched_text'][0].lower()}{f['fetched_text'][1:]}" if len(files) == 1
                        else f"{f['name']} ({f['fetched_text'][0].lower()}{f['fetched_text'][1:]})" for f in files])
    return f"{what} were read from {named}."


def build_home(national: dict, panel_states: dict[str, dict], panel_shape: dict, fna_files: list[dict] | None = None,
               fna_file_of: dict[tuple[str, str], list[int]] | None = None, no_page: dict[str, dict] | None = None) -> dict:
    """The `home` block of national.json. panel_states: state FIPS -> what the home table
    needs of a state with county data (source_id, name, measure, series months, places and
    the state's row words), built by `site/data.py` from the same series function the state
    files use. panel_shape: the Parquet's rows, columns and measures, and how many of its rows
    are FNA's, states' own statewide figures and the rest. fna_files: FNA's archived files,
    and fna_file_of (state FIPS, month) -> the indexes of those its count was read from.
    no_page: state FIPS -> a state whose county rows are in the download and which has no page
    (Georgia): its `county_data` words, its `places` (counties), the `first` and `last` months
    it has a count, and `report`, its counties, months and note for the report form. Its row is FNA's count, as for a state with no county data; the coverage
    facts count it among the states with county data and say how many of those have a page."""
    of = fna_file_of or {}
    no_page = no_page or {}
    if set(no_page) & set(panel_states):
        raise PageError(f"states both with and without a page: {sorted(set(no_page) & set(panel_states))}")
    path = national_rows(national)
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
                     "label": month_name(hm) + (", first release" if hm in first_release else ""), "changes": chs, "note": dash_note(chs),
                     "files": sorted({i for j in national["jurisdictions"] for i in of.get((j["state_fips"], hm), [])})},
        "chart": {"note": " ".join(note_bits) or None, "start": held[0], "end": held[-1], "since_2023": held[0] < SINCE,
                  "rules": [{"month": BASELINE_MONTH, "label": month_name(BASELINE_MONTH)}],
                  # Under the chart: the file the country's counts were read from, linked once there.
                  "source": fna_source(list(fna_files or []), "These counts")},
    }

    rows, firsts, places_total = [], {}, 0
    for j in sorted(national["jurisdictions"], key=lambda j: j["name"]):
        fns = fns_rows(j["months"])
        f_hm = headline_month(fns)
        f_chs = changes(fns, f_hm) if f_hm else []
        f_held = sorted(m for m, r in fns.items() if r.value is not None)
        fna = {"measure": "persons", "month": f_hm, "value": fns[f_hm].value if f_hm else None,
               "change_12_pct": f_chs[0]["pct"] if f_chs else None,
               # The change's two months in words, so a tile's label prints no change without them.
               "change_12_label": f_chs[0]["label"] if f_chs else None,
               "change_july_pct": next((c["pct"] for c in f_chs if c["from_month"] == BASELINE_MONTH), None),
               "first_release": bool(f_hm and fns[f_hm].flags & FIRST_RELEASE_FLAGS),
               "files": of.get((j["state_fips"], f_hm), []) if f_hm else []}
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
                "county_data": s["places_text"], "places": s["places"],
                "whose": "state", "measure": s["measure"], "noun": MEASURE_WORDS[s["measure"]]["noun"], "first": o_held[0], "last": o_held[-1],
                "month": o_hm, "month_label": month_name(o_hm), "value": own[o_hm].value,
                "change_12_pct": o_chs[0]["pct"],
                "change_july_pct": next((c["pct"] for c in o_chs if c["from_month"] == BASELINE_MONTH), None),
                "narrow_change": narrow_change(o_chs),
                "fna_difference": fna_difference(j["name"], s["measure"], s["months"]),
            }
        else:
            if f_hm is None:
                raise PageError(f"FNA has no month with a count for {j['name']}")
            row = {
                "county_data": no_page[j["state_fips"]]["county_data"] if j["state_fips"] in no_page else "state total only", "places": 0,
                "whose": "fna", "measure": "persons", "noun": MEASURE_WORDS["persons"]["noun"], "first": f_held[0], "last": f_held[-1],
                "month": f_hm, "month_label": f"{month_name(f_hm)} (FNA)", "value": fna["value"],
                "change_12_pct": fna["change_12_pct"], "change_july_pct": fna["change_july_pct"],
                "narrow_change": narrow_change(f_chs),
                "fna_difference": {"pct": None, "month": None, "difference": None, "text": DIFFERENCE_IS_FNA, "phrase": None,
                                   "reason": DIFFERENCE_IS_FNA, "first_release": False},
            }
            if no_page.get(j["state_fips"], {}).get("report"):
                # The report form's county field: the counties the download holds, with no page to link.
                row["report"] = no_page[j["state_fips"]]["report"]
        row["held"] = f"{month_name(row['first'])} to {month_name(row['last'])}"
        # Where some months of a state's span have no state count, how many have one, printed
        # under the span: "18 of 43 months", or, where some of the months without one have a
        # count for some of the state's units only (Indiana, whose statewide count the download
        # holds in every month), "every county in 16 of 34", which is what the count is; the
        # cell is one line under the span, and "months" would widen the column past the table.
        row["held_count"] = None
        if s is not None:
            y0, m0, y1, m1 = int(row["first"][:4]), int(row["first"][5:]), int(row["last"][:4]), int(row["last"][5:])
            span = 12 * (y1 - y0) + m1 - m0 + 1
            if len(o_held) < span:
                some = any("partial_month" in r.flags for m, r in own.items() if row["first"] <= m <= row["last"])
                row["held_count"] = f"every {words['one']} in {len(o_held)} of {span}" if some else f"{len(o_held)} of {span} months"
        rows.append({"name": j["name"], "state_fips": j["state_fips"], "source_id": s["source_id"] if s else None, **row, "fna": fna})

    diff_month = label_difference_months([r["fna_difference"] for r in rows])

    # The coverage facts count every state with county data in the download, those with a page
    # and those without one (Georgia), and say how many have a page; the share of participants is
    # of the same states. The opening and the table speak of the states with a page.
    names = {j["state_fips"]: j["name"] for j in national["jurisdictions"]}
    unknown = sorted(set(no_page) - set(names))
    if unknown:
        raise PageError(f"states with no page that are not among FNA's jurisdictions: {unknown}")
    lasts = [r["last"] for r in rows if r["whose"] == "state"]
    for fips, n in no_page.items():
        places_total += n["places"]
        firsts[fips] = (n["first"], names[fips])
        lasts.append(n["last"])
    n_paged = len(panel_states)
    n_states = n_paged + len(no_page)
    facts = [{"value": str(n_states), "text": "states with county data" + (f", {n_paged} of them with a page here" if no_page else "")},
             {"value": f"{places_total:,}", "text": "counties and local offices"}]
    if firsts:
        common = Counter(m for m, _ in firsts.values()).most_common(1)[0][0]
        early = sum(1 for m, _ in firsts.values() if m <= common)
        earliest_month, earliest_name = min(firsts.values())
        text = f"of those states have counts from {month_name(common)} or earlier"
        if earliest_month < common:
            text += f", {earliest_name} from {earliest_month[:4]}"
        facts.append({"value": str(early), "text": text})
        facts.append({"value": month_name(max(lasts)), "text": "is the latest month held"})
    base_total = path[BASELINE_MONTH].value if BASELINE_MONTH in path else None
    with_county_data = set(panel_states) | set(no_page)
    base_panel = [fns_rows(j["months"]).get(BASELINE_MONTH) for j in national["jurisdictions"] if j["state_fips"] in with_county_data]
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
            # A state whose counties are only in the download (no_page: Georgia) is not bold.
            "bold": "Bold: states with county data and a page of their own",
            # Each tile's sparkline is FNA's count over these months, the country chart's opening view.
            "title": f"FNA's count in each state since {month_name(SINCE)}",
            "spark_from": SINCE,
        }
    return {
        "heading": "SNAP participation by state and county, month by month",
        "opening": (f"How many people receive SNAP, the federal food assistance program once called food stamps, in every state and, "
                    f"for {f'{n_paged} of the {n_states} states with county data' if no_page else f'{n_states} states'}, in each county or "
                    f"local office. The counts come from the files state agencies publish each "
                    f"month. Each state's and county's month table links the archived files its counts were read from, and every "
                    f"state's total is checked against the count of {FNA_FULL}."),
        "facts": facts,
        "coverage_line": " ".join(f"{f['value']} {f['text']}." for f in facts),
        "country": country,
        "states": rows,
        "states_caption": ("Each row gives a state's latest count, its own where the state has a page here and FNA's otherwise, "
                           "and the change to that month. "
                           # Why a state has no county data, and what the states that do are not (docs/methods.md,
                           # the end of *State by state*; the inventory's annual_only and archived rows).
                           "A state whose row says state total only has no county counts here: most such states publish "
                           "substate figures once a year or less, and a few publish monthly ones that are archived but not yet "
                           "read. The states with county data hold most of the country's participants, but they are not a "
                           "representative sample of states."),
        "dash_note": "A dash means one of the change's two months is missing or a one-month event, or a series break falls between them.",
        "difference_heading": f"Difference from FNA, {month_name(diff_month)}" if diff_month else "Difference from FNA",
        "difference_month": diff_month,
        "difference_note": difference_note(rows),
        "tile_key": tile_key,
        "data": {**panel_shape, "rows_text": f"{panel_shape['rows']:,}",
                 "sentence": (f"The whole dataset is one file, panel.parquet, of {panel_shape['rows']:,} rows in {panel_shape['columns']} "
                              f"columns, each row one month of one of {panel_shape['measures']} measures. Of those rows, "
                              f"{panel_shape['fna_rows']:,} are FNA's figures by state and {panel_shape['statewide_rows']:,} are states' "
                              f"own statewide figures. The other {panel_shape['unit_rows']:,} are what the states publish for their "
                              f"counties, offices and other rows, {panel_shape['unit_rows_empty']:,} of them without a value."),
                 # The rest of "Get the data", each sentence opening with the words that are its
                 # link: `file` is a file beside this one, and "methods" the methods note.
                 "download": "Download panel.parquet",
                 # The same rows for a reader with a spreadsheet (site/csv_zip.py).
                 "csv": {"sentence": (f"For a spreadsheet, the same rows are in a zip of CSV files, one for each of the {n_states} states "
                                      "with county data and one for FNA's figures, with each county's or office's name added."),
                         "download": "Download panel-csv.zip"},
                 "guide": [{"file": "dictionary.json", "link": "The dictionary", "rest": "defines every column, measure and flag."},
                           {"file": "methods", "link": "The methods note", "rest": "says how the dataset is built."},
                           {"file": "fetch_log.jsonl", "link": "The fetch log",
                            "rest": "lists every archived file with its address and SHA-256 hash."}]},
        "fna_files": list(fna_files or []),
        # Under the table: where the FNA counts in it come from, the one link to FNA's file there.
        "fna_source": fna_source(list(fna_files or []), "FNA's counts in this table"),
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


def _side(d: float, of: str) -> str:
    """How far a count is from FNA's, ending in `of` ("FNA's", "it"): "3.0 percent below
    FNA's", "within 0.05 percent of it"."""
    if round(abs(d), 1) == 0:
        return f"within 0.05 percent of {of}"
    return f"{abs(d):.1f} percent {'below' if d < 0 else 'above'}" + (f" {of}" if of == "FNA's" else "")


def _facts_partly(facts: StateFacts | None, measure: str) -> set[str]:
    """`partly_months` from what the build gathered of a state's rows (`StateFacts`)."""
    if facts is None:
        return set()
    carriers, rows = facts.carriers.get(measure, {}), facts.rows.get(measure, {})
    return {m for f in DIRECTED for m, on in carriers.get(f, {}).items() if 0 < len(on) < rows.get(m, 0)}


def _notes_direction(doc: dict, measures: list[str], facts: StateFacts, flag: str):
    """The series that says whether a notes entry's month is a jump or a dip: the state's count
    in a measure that carries the flag on every row that month, where every such measure says
    the same; none (both words stay) where the measures disagree or some carry it on only some
    rows."""
    def values(m: str) -> dict[str, int | None]:
        said, chosen = set(), {}
        for measure in measures:
            on = facts.carriers.get(measure, {}).get(flag, {}).get(m)
            if not on:
                continue
            if m in _facts_partly(facts, measure):
                return {}
            series = {r["month"]: r["state_value"] for r in doc["series"][measure]["months"]}
            said.add(directed(JUMP_OR_DIP, [m], series))
            chosen = series
        return chosen if len(said) == 1 and JUMP_OR_DIP not in said else {}
    return values


def ratio_chart_drawn(diff: dict[str, float], left_out: Collection[str] = frozenset()) -> bool:
    """Whether a state's notes draw its count of a measure as a percent of FNA's (decided
    2026-12-04): only where some month the line draws is more than TOLERANCE_PCT from FNA's,
    outside the 98 to 102 percent band the chart shades. Where every such month is inside the
    band, the lead says what the line would show and the months stay in the table. diff: month
    -> the state's count against FNA's, in percent (`_off`); left_out: the one-month events,
    which the line leaves out."""
    return any(abs(d) > TOLERANCE_PCT for m, d in diff.items() if m not in left_out)


def side_clause(diff: dict[str, float]) -> str:
    """For a measure with no chart and every month inside the band, the side of FNA's count the
    chart would have shown: every month on one side (", and below it in each"), no month on one
    side where others are the same as FNA's (", and never below it"), or, where they are mixed,
    the count on the larger side (", and above it in 40 of them"). Empty where the two counts
    are the same in every month."""
    above, below, n = sum(d > 0 for d in diff.values()), sum(d < 0 for d in diff.values()), len(diff)
    if not above and not below:
        return ""
    if above == n or below == n:
        return f", and {'above' if above else 'below'} it" + (" in each" if n > 1 else "")
    if not above or not below:
        return f", and never {'below' if above else 'above'} it"
    if above == below:
        return f", above it in {number_word(above)} of them and below it in {number_word(below)}"
    return f", and {'above' if above > below else 'below'} it in {number_word(max(above, below))} of them"


def lead_claim(agree: dict, shared: int, out: int, span: str, side: str = "") -> str:
    """What a measure's lead says of the state's count against FNA's, after "is": the same in
    every month, within the largest difference in every month, with `side` (`side_clause`)
    where no chart shows which side of FNA's it is on, or, where some months are more than 2
    percent from FNA's, the side of the band most months are on, with how many of them: "more
    than 2 percent from FNA's in 42 of the 44 months ..." where most are outside, "within 2
    percent of FNA's in 55 of the 75 months ..." where most are inside or half are. shared: the
    months both have published; out: those outside the band; span: those months in words."""
    every = f"in {span}" if shared == 1 else f"in every one of {span}"
    if agree["kind"] == "same":
        return f"the same as FNA's {every}"
    if not out:
        return f"within {agree['pct']:.1f} percent of FNA's {every}{side}"
    if out == shared:
        return f"more than 2 percent from FNA's {every}"
    if 2 * out > shared:
        return f"more than 2 percent from FNA's in {number_word(out)} of {span}"
    return f"within 2 percent of FNA's in {number_word(shared - out)} of {span}"


def leads(name: str, measures: list[str], claims: dict[str, str]) -> list[str]:
    """The comparison's opening sentences: one per measure, or, where every measure's says the
    same, one of them all ("Arizona's counts of people and of households are each ...")."""
    if len(measures) > 1 and len({claims[m] for m in measures}) == 1:
        nouns = " and of ".join(MEASURE_WORDS[m]["noun"] for m in measures)
        return [f"{name}'s counts of {nouns} are each {claims[measures[0]]}."]
    return [f"{name}'s count of {MEASURE_WORDS[m]['noun']} is {claims[m]}." for m in measures]


def _compared(name: str, doc: dict, measures: list[str], facts: StateFacts | None = None,
              ranges_said: Collection[str] = frozenset()) -> dict | None:
    """How the state's count compares with FNA's, measure by measure: the state's count as a
    percent of FNA's by month, a lead sentence, and every month more than 2 percent away,
    each said in a sentence. ranges_said: the measures whose range the state's hand-written
    note, printed above, already gives, which the sentence over a table of months leaves out."""
    fns_measures = [m for m in measures if m in FNS_MEASURES and differences(doc["series"][m]["months"])]
    if not fns_measures:
        return None
    by_measure, outside_months, diffs, claims, every_out = {}, set(), {}, {}, []
    event_months_of: dict[str, set[str]] = {}
    for measure in fns_measures:
        months = doc["series"][measure]["months"]
        flags_of = {r["month"]: set(r.get("flags") or ()) for r in months}
        pairs = differences(months)
        diff = {m: _off(a, b) for m, (a, b) in pairs.items()}
        diffs[measure] = diff
        noun = MEASURE_WORDS[measure]["noun"]
        shared = sorted(pairs)
        out = [m for m in shared if abs(diff[m]) > TOLERANCE_PCT]
        outside_months |= set(out)
        if len(out) == len(shared):
            every_out.append(set(shared))
        agree = agreement(pairs)
        whole = add_months(shared[0], len(shared) - 1) == shared[-1]  # no month between them is missing
        if len(shared) == 1:
            span = f"the one month both have published, {month_name(shared[0])}"
        elif whole:
            span = f"the {number_word(len(shared))} months both have published, {month_name(shared[0])} to {month_name(shared[-1])}"
        else:
            span = (f"the {number_word(len(shared))} months from {month_name(shared[0])} to {month_name(shared[-1])} in which the two can be compared")
        # A one-month event is no measure of how the two counts compare: the line leaves it out,
        # the chart's note says so, and the month keeps its figure in the table under the chart.
        events = {f: [m for m in shared if f in flags_of[m]] for f in NOTED_EVENTS}
        left_out = {m for ms in events.values() for m in ms}
        event_months_of[measure] = left_out
        values = state_direction({r["month"]: r["state_value"] for r in months}, _facts_partly(facts, measure))
        note = "The shaded band is 98 to 102 percent." + "".join(
            f" The line leaves out {month_list(ms)}, {directed(EVENT_ASIDES[f][len(ms) > 1], ms, values)}." for f, ms in events.items() if ms)
        # A chart only where the lead cannot say it; the note is the chart's and goes with it. The
        # lead says the side of FNA's count only where no month is outside the band, so only where
        # no chart shows it.
        drawn = ratio_chart_drawn(diff, left_out)
        claim = lead_claim(agree, len(shared), len(out), span, side_clause(diff))
        claims[measure] = claim
        lead = f"{name}'s count of {noun} is {claim}."
        by_measure[measure] = {
            "lead": lead, "agreement": agree,
            "chart": {"title": f"{name}'s count of {noun} as a percent of FNA's, by month", "drawn": drawn, "note": note if drawn else None,
                      "band": [100.0 - TOLERANCE_PCT, 100.0 + TOLERANCE_PCT], "start": shared[0], "end": shared[-1]},
            "series": [{"month": r["month"], "pct": 100.0 * r["ratio"] if r["ratio"] is not None else None,
                        "drawn": r["ratio"] is not None and r["month"] not in left_out}
                       for r in months if shared[0] <= r["month"] <= shared[-1]],
        }
    outside = []
    for m in sorted(outside_months):
        here = [k for k in fns_measures if m in diffs[k]]
        fna = "FNA's"
        text = f"In {month_name(m)} {name}'s count of {MEASURE_WORDS[here[0]]['noun']} was {_side(diffs[here[0]][m], fna)}"
        for k in here[1:]:
            text += f" and its count of {MEASURE_WORDS[k]['noun']} {_side(diffs[k][m], 'it')}"
        # Each measure's difference from FNA's in percent, for the table that holds a long list.
        outside.append({"month": m, "text": text + ".", "pct": {k: diffs[k].get(m) for k in fns_measures}})
    table = len(outside) > OUTSIDE_AS_SENTENCES
    if not outside:
        lead = None
    elif not table:
        lead = (f"The {number_word(len(outside))} month{'s' if len(outside) != 1 else ''} in which either count is more than "
                f"2 percent from FNA's {'are' if len(outside) != 1 else 'is'} listed here.")
    else:
        # A long list is a table; the sentence gives how many months and how far apart.
        first, last = outside[0]["month"], outside[-1]["month"]
        said = f"Either count is more than 2 percent from FNA's in {number_word(len(outside))} months from {month_name(first)} to {month_name(last)}."
        # The ranges are of ordinary months: a one-month event is named and left out of them.
        events = sorted({r["month"] for r in outside for k in fns_measures if r["month"] in event_months_of[k]})
        ranges = []
        for k in (k for k in fns_measures if k not in ranges_said):
            ds = [r["pct"][k] for r in outside if r["pct"][k] is not None and r["month"] not in event_months_of[k]]
            # Where the note has given the other count's range, a count that stays inside the band
            # has none said alone, which would read as the count outside it (Oregon's households).
            if ds and (not ranges_said or any(abs(d) > TOLERANCE_PCT for d in ds)):
                ranges.append((MEASURE_WORDS[k]["noun"], min(ds), max(ds)))
        parts = []
        for i, (noun, lo, hi) in enumerate(ranges):
            whose, of = (f"{name}'s count", "FNA's") if i == 0 else ("its count", "it")
            parts.append(f"{whose} of {noun} ran from {_side(lo, of)} to {_side(hi, 'it')}")
        # The leads above have said how many months each count has outside the band; this gives
        # how many either has, from when to when, and how far they ran, leaving out a range the
        # hand-written note above gives. With no range to give, it says how many months there are.
        # Where the months apart are every month a lead has called apart, and that lead has said
        # so of every one of them, the count and the span are the lead's own: no sentence repeats
        # them, and the table keeps the months.
        lead = None if any(set(outside_months) == e for e in every_out) else said
        if parts:
            which = "either count is" if len(fns_measures) > 1 else "it is"
            lead = (f"In the {number_word(len(outside))} months {which} more than 2 percent from FNA's, {month_name(first)} to "
                    f"{month_name(last)}," + (f" apart from {month_list(events)}," if events else "")
                    + " " + (", and ".join(parts) if len(parts) == 2 else ", ".join(parts)) + ".")
    n = len(outside)
    return {"measures": fns_measures, "by_measure": by_measure, "leads": leads(name, fns_measures, claims),
            "outside": outside, "outside_lead": lead,
            "outside_table": [{"key": k, "label": f"{MEASURE_WORDS[k]['noun'].capitalize()}, from FNA's"} for k in fns_measures] if table else None,
            # The table's disclosure and its name, which a screen reader reads before its rows.
            "outside_summary": f"Show the {n:,} months" if table else None,
            "outside_caption": f"The {n:,} months in which {name}'s count is more than 2 percent from FNA's" if table else None}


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
    """When the state's files were fetched (the days this project fetched them, first, last
    and how many), and how many of the files are Wayback Machine captures and when those were
    captured."""
    if not fetches:
        return None
    days = sorted({fetch_days(f)[0] for f in fetches})
    total, stored = len(fetches), sum(1 for f in fetches if f["stored"])
    when = (f"on {number_word(len(days))} dates, first on {date_name(days[0])} and last on {date_name(days[-1])}" if len(days) > 1
            else f"on {date_name(days[0])}")
    text = f"{name}'s files were fetched {when}. {total:,} download{'s' if total != 1 else ''} stored {stored:,} file{'s' if stored != 1 else ''}"
    rest = total - stored
    if rest:
        text += f"; {rest:,} found a file unchanged since the last fetch"
    text += "."
    captured = sorted(c for f in fetches if f["stored"] for c in [fetch_days(f)[1]] if c)
    if captured:
        n = len(captured)
        span = (f"on {date_name(captured[0])}" if captured[0] == captured[-1]
                else f"between {date_name(captured[0])} and {date_name(captured[-1])}")
        if n == 1:
            text += f" One of the stored files is a copy of one of the state's files that the Wayback Machine captured {span}."
        else:
            text += f" {n:,} of the stored files are copies of the state's files that the Wayback Machine captured {span}."
    return text


def _scope(flag: str, measures: list[str], facts: StateFacts, words: dict[str, str], all_places: bool, say_months: bool = True) -> str:
    """Which of a state's counts, rows and months a flag is on, as a sentence: empty when it
    is on every row of every month of every measure the page draws. A flag on a few rows names
    them; on more, says how many of the state's rows carry it."""
    on = [m for m in measures if facts.carriers.get(m, {}).get(flag)]
    if not on:
        return ""
    months = sorted({x for m in on for x in facts.carriers[m][flag]})
    who = {x: set().union(*(facts.carriers[m][flag].get(x, set()) for m in on)) for x in months}
    total = {x: max(facts.rows[m].get(x, 0) for m in on) for x in months}
    every_month = all(sorted(facts.carriers[m][flag]) == sorted(facts.rows[m]) for m in on)
    which = (f"the count{'s' if len(on) > 1 else ''} of {words_list([MEASURE_WORDS[m]['noun'] for m in on])}"
             if on != measures else None)
    when = None if every_month or not say_months else month_list(months)
    parts = []
    if any(len(who[x]) < total[x] for x in months):
        rows = sorted(set().union(*who.values()))
        if len(rows) <= 3:
            parts.append(f"the {words_list([facts.names[u] for u in rows])} row{'s' if len(rows) > 1 else ''}")
        else:
            lo, hi = min(len(v) for v in who.values()), max(len(v) for v in who.values())
            many = words["many"] if all_places else "rows"
            parts.append(f"{lo:,}{'' if lo == hi else f' to {hi:,}'} of {max(total.values()):,} {many}"
                         + (" in each month" if when and len(months) > 1 else ""))
        if which:
            parts.append(f"in {which}")
        if when:
            parts.append(f"in {when}")
        return " This applies to " + ", ".join(parts) + "."
    if which:
        parts.append(which)
    if when:
        parts.append(when)
    return f" This applies to {', '.join(parts)}." if parts else ""


def _statewide_sentence(name: str, page: dict, all_places: bool) -> str | None:
    """Where a state prints its own statewide figure and the sum of its rows differs from it
    in the headline month, both figures and how far apart they are, in one sentence."""
    said = []
    for m in page["measures"]:
        h = page["by_measure"][m["key"]]["headline"]
        if h["statewide_value"] is not None and h["sum_less_statewide"]:
            said.append((h, m["noun"]))
    if not said:
        return None
    rows = f"its {page['row_words']['many']}" if all_places else "its rows"

    def pct(h: dict) -> str:
        p = abs(h["sum_vs_statewide_pct"])
        return f"{p:.2f}" if p < 1 else f"{p:.1f}"

    def way(h: dict) -> tuple[str, str]:
        return ("more", "above") if h["sum_less_statewide"] > 0 else ("fewer", "below")

    months = {h["month"] for h, _ in said}
    if len(said) == 1 or len(months) > 1 or len({way(h) for h, _ in said}) > 1:
        return " ".join(
            f"{name}'s own statewide figure for {month_name(h['month'])} is {h['statewide_text']} {noun}, and the sum of {rows}, "
            f"which these pages print as {name}'s count, is {count(abs(h['sum_less_statewide']))} {way(h)[0]}, {pct(h)} percent "
            f"{way(h)[1]} it." for h, noun in said)
    month = month_name(said[0][0]["month"])
    more, above = way(said[0][0])
    return (f"{name}'s own statewide figures for {month} are {words_list([h['statewide_text'] + ' ' + noun for h, noun in said])}, "
            f"and the sums of {rows}, which these pages print as {name}'s counts, are "
            f"{words_list([count(abs(h['sum_less_statewide'])) for h, _ in said])} {more}, "
            + (f"each {pct(said[0][0])} percent {above} them." if len({pct(h) for h, _ in said}) == 1
               else f"{words_list([pct(h) for h, _ in said])} percent {above} them."))


def _held_sentence(name: str, page: dict, doc: dict, facts: StateFacts) -> str:
    """The months the site holds for the state: the months with a state total, or where some
    months have only some rows' counts, the months any row has a count and how many each row has."""
    opens = page["opens_on"]
    nouns = words_list([MEASURE_WORDS[m["key"]]["noun"] for m in page["measures"]])
    held = sorted(r["month"] for r in doc["series"][opens]["months"] if r["state_value"] is not None)
    any_row = facts.held[opens]
    if any_row["months"] == len(held):
        return f"The site holds {nouns} for each, {month_name(held[0])} to {month_name(held[-1])} ({len(held):,} months)."
    one = page["row_words"]["one"] if all(r["is_place"] for r in page["rows"]) else "row"
    lo, hi = any_row["row_min"], any_row["row_max"]
    return (f"The site holds {nouns} for each {one} in {any_row['months']:,} months from {month_name(any_row['first'])} to "
            f"{month_name(any_row['last'])}, and each {one} has a count in {lo:,}{'' if lo == hi else f' to {hi:,}'} of them. "
            f"{len(held):,} of those months have a count from every {one}.")


# Words that carry no fact of their own, left out when an entry's text is set against its heading.
RESTATE_IGNORED = frozenset({"in", "are", "is", "a", "an", "the", "this", "that", "as", "of", "were", "was", "and"})
# A year, with its month where it has one: the only figures a state's `event_words` may print,
# since nothing checks a count or a percent written there against the panel.
_EVENT_DATE = re.compile(r"\b(?:(?:January|February|March|April|May|June|July|August|September|October|November|December) )?(?:19|20)\d{2}\b")


def restates(text: str, heading: str) -> bool:
    """Whether an entry's text says nothing its heading does not: the same words, but for those
    that carry no fact (RESTATE_IGNORED), as "A one-month jump the source does not explain in
    August 2026." under "A one-month jump the source does not explain, August 2026", or "June
    2023, May 2025 and July 2025 are one-month dips the source does not explain." under "One-month
    dips the source does not explain, June 2023, May 2025 and July 2025"."""
    said = lambda t: set(re.findall(r"[a-z0-9]+", t.lower())) - RESTATE_IGNORED
    return said(text) <= said(heading)


def _names_another_state(text: str, name: str) -> bool:
    return any(re.search(rf"\b{re.escape(other)}\b", text) for other in STATE_FIPS if other != name and other not in name)


# Flags the notes page does not list under a state: the break's own entry says what the
# periods around it are, a row with no count is named in the month table, and the shutdown
# month is one of the notes for every state.
NOT_LISTED = frozenset({"after_series_break", "not_reported", "shutdown_nov2025", "state_total"})


def build_notes_state(doc: dict, notes: dict, fetches: list[dict], checked: str, facts: StateFacts) -> dict:
    """One state's section of notes.json: what is counted, how it compares with FNA's count,
    its standing notes and dated events, the months FNA has not published and when its files
    were fetched. Read from the state file `site data` built, its `page` and `flows` blocks
    included, so the notes page says what the state's pages say, and from what the build
    gathered of its rows (`StateFacts`)."""
    st, name = doc["source_id"], doc["name"]
    page = doc["page"]
    measures = [m["key"] for m in page["measures"]]
    opens = page["opens_on"]
    words = page["row_words"]
    all_places = all(r["is_place"] for r in page["rows"])
    counted = f"{page['source_sentence']} {_held_sentence(name, page, doc, facts)}"
    if doc.get("flows"):
        kind = FLOWS_TITLE[st]
        many = len(doc["flows"]["panels"]) > 1
        counted += (f" {name} also publishes {kind[0].lower()}{kind[1:]} for the state as a whole, drawn on a page of "
                    f"{'their' if many else 'its'} own.")

    standing = []
    for key, title in (("ratio", f"How {name}'s count and FNA's differ"), ("series", f"About {name}'s series")):
        text = notes.get(f"{key}_words") or notes.get(key)
        if text:
            standing.append({"id": f"{st}-{key}", "title": title, "text": text})
    for measure, checks in (notes.get("ratio_check") or {}).items():
        where = f"[{st}] state-notes.yaml ratio_check.{measure}"
        # `both`: claims the sentence makes of persons and households together, one range for the two.
        together = BOTH_MEASURES if measure == "both" else (measure,)
        if not set(together) <= set(measures):
            raise PageError(f"{where}: the state's page draws no {' or '.join(m for m in together if m not in measures)}")
        text = notes.get("ratio_words") or notes.get("ratio")
        every_month(where, text, checks)
        figures_said(where, text, checks)
        check_claims(where, checks, [differences(doc["series"][m]["months"]) for m in together])
    if notes.get("series_check") is not None:
        check_months_held(f"[{st}] state-notes.yaml series_check", notes["series_check"], doc["series"][opens]["months"])
    statewide = _statewide_sentence(name, page, all_places)
    if statewide:
        reason = notes.get("statewide_reason")
        standing.append({"id": f"{st}-statewide", "title": f"{name}'s own statewide figure",
                         "text": statewide + (f" {reason}" if reason else "")})
    elif notes.get("statewide_reason"):
        raise PageError(f"[{st}] state-notes.yaml gives a reason the sum of the rows differs from the statewide figure, and it does not")
    seen: dict[str, set[str]] = defaultdict(set)  # flag -> the months of the state's series that carry it
    for m in measures:
        for r in doc["series"][m]["months"]:
            for f in r["flags"]:
                seen[f].add(r["month"])
    by_code = {c: e for e in glossary(sorted(seen)) for c in e["codes"]}
    clauses = {m["key"]: m["clause"] for m in page["measures"]}
    # A flag of the whole series is a standing note, said once in the glossary's words.
    for f in (f for f in FLAGS if f in seen and FLAGS[f][0] == "series" and f not in NOT_LISTED):
        on = [m for m in measures if facts.carriers.get(m, {}).get(f)]
        if f == "derived" and on and all("prints no count of" in (clauses.get(m) or "") for m in on) \
                and not _scope(f, measures, facts, words, all_places).count(" row"):
            continue  # the measure's own clause says the state prints no such count
        e = by_code[f]
        standing.append({"id": f"{st}-{f.replace('_', '-')}", "title": GLOSSARY[f][0],
                         "text": e["text"] + _scope(f, measures, facts, words, all_places)})
    for m in page["measures"]:
        if m["clause"]:
            standing.append({"id": f"{st}-{m['key'].replace('_', '-')}", "title": f"Who is counted as {m['noun']}", "text": m["clause"]})
    if facts.gone:
        standing.append({"id": f"{st}-no-count", "title": "A row with no count" if len(facts.gone) == 1 else "Rows with no count",
                         "text": " ".join(facts.gone)})
    renamed = corrected_names([u["source_unit_id"] for u in doc["units"]])
    if renamed:
        standing.append({"id": f"{st}-names", "title": "How these pages print some names", "text": renamed})
    omit = set(notes.get("notes_omit") or [])
    unknown = sorted(omit - {s["id"][len(st) + 1:] for s in standing})
    if unknown:
        raise PageError(f"[{st}] state-notes.yaml notes_omit names notes the section does not have: {unknown}")
    standing = [s for s in standing if s["id"][len(st) + 1:] not in omit]

    events = []
    hand_events = notes.get("event_words") or {}
    for f, said in hand_events.items():
        if re.search(r"\d", _EVENT_DATE.sub("", said)):
            raise PageError(f"[{st}] state-notes.yaml event_words.{f} prints a figure other than a month or year, which "
                            f"nothing checks against the panel: {said!r}")
    breaks = "series_break" in seen
    copies = copied_rows(st, notes, {u["source_unit_id"]: u["county_name"] or u["name"] for u in doc["units"]})
    for f in (f for f in FLAGS if f in seen and FLAGS[f][0] in ("event", "band", "coverage", "note")):
        if f in NOT_LISTED or (f == "before_series_break" and breaks):
            continue  # the break's own entry says which months are not drawn
        e = by_code[f]
        months = sorted(seen[f])
        if f == "source_defect" and copies and set(months) <= set(copies):
            continue  # every such month is a row left out as a copy, which its own event says
        few = len(months) <= 3
        text = e["text"]
        if f == "series_break":
            said = [page["by_measure"][m]["break_sentence"] for m in measures if page["by_measure"][m]["break_sentence"]]
            text = facts.break_note or " ".join(dict.fromkeys(said)) or text
        elif f == "partial_month" and copies and set(months) & set(copies):
            # California's April and June 2025: a row printed as a copy and left out, which the
            # glossary's words (counties absent) would misdescribe.
            said = copies_sentence(copies)
            rest = [m for m in months if m not in copies]
            # Where other months are partial too, the glossary's words are said of those months only.
            text = f"{text} This applies to {month_list(rest)}. {said}" if rest else said
            if not rest:
                term = "A row printed as a copy" if sum(map(len, copies.values())) == 1 else "Rows printed as copies"
                events.append({"id": f"{st}-{f.replace('_', '-')}", "title": f"{term}, {month_list(months)}" if few else term,
                               "months": months, "text": text})
                continue
        elif f in hand_events:
            # The state's own sentence on the event (state-notes.yaml `event_words`), where the
            # glossary's words would be another state's or say no more than the heading.
            text = hand_events[f] + _scope(f, measures, facts, words, all_places, say_months=False)
        elif _names_another_state(text, name):
            # The glossary's words are another state's facts (Florida's hurricanes); say only
            # what the flag marks.
            # Several months take the chart's plural sentence ("June 2023, May 2025 and July 2025
            # are one-month dips ..."), where the row's phrase would leave a list after a singular.
            said = (EVENT_SENTENCES[f][1].format(months=month_list(months)) if len(months) > 1 and f in EVENT_SENTENCES
                    else f"{flag_phrase(f, **words)} in {month_list(months)}.")
            text = said + _scope(f, measures, facts, words, all_places, say_months=False)
        else:
            text += _scope(f, measures, facts, words, all_places, say_months=not few)
        # Headed by the flag's heading, not the table's phrase the glossary's term is.
        term = EVENT_TERMS_MANY.get(f, GLOSSARY[f][0]) if len(months) > 1 else GLOSSARY[f][0]
        title = f"{term}, {month_list(months)}" if few else term
        if f in DIRECTED:
            # Said from the state's count, as its pages say it: the glossary's term keeps both words.
            direction = _notes_direction(doc, measures, facts, f)
            text, title = directed(text, months, direction), directed(title, months, direction)
        if restates(text, title):
            raise PageError(f"[{st}] the notes' entry {title!r} says no more than its heading ({text!r}); give the state "
                            f"a sentence on it in state-notes.yaml event_words.{f}")
        events.append({"id": f"{st}-{f.replace('_', '-')}", "title": title, "months": months, "text": text})
    events.sort(key=lambda e: (e["months"][0], e["id"]))
    unused = sorted(set(hand_events) - {e["id"][len(st) + 1:].replace("-", "_") for e in events})
    if unused:
        raise PageError(f"[{st}] state-notes.yaml event_words names {unused}, which the state's notes list no event for")

    flows = []
    if doc.get("flows"):
        mech = {p["id"]: p for p in doc["mechanism"]}
        unit_names = {u["source_unit_id"]: (u["county_name"] or u["name"]) for u in doc["units"]}
        for p in doc["flows"]["panels"]:
            hand = mech[p["id"]]["notes"]
            paras = [{"id": f"{st}-{p['id']}-{i}", "text": t} for i, t in enumerate(hand, start=1)]
            missing = not_drawn_sentence(mech[p["id"]], unit_names, explained(hand))
            if missing:
                paras.append({"id": f"{st}-{p['id']}-not-drawn", "text": missing})
            flows.append({"panel": p["id"], "title": p["title"], "paragraphs": paras})
        anchors = {para["id"] for f in flows for para in f["paragraphs"]}
        loose = [p["note_anchor"] for p in doc["flows"]["panels"] if p["note_anchor"] and p["note_anchor"] not in anchors]
        if loose:
            raise PageError(f"[{st}] chart notes link to paragraphs the notes section does not have: {loose}")

    # The hand-written note on why the two counts differ is the answer a reader of the
    # comparison came for: it opens the section, under the comparison's heading, which says
    # what its own title did.
    why = next((s for s in standing if s["id"] == f"{st}-ratio"), None)
    standing = [s for s in standing if s is not why]
    first = why_leads(st, notes, why)
    section = {
        "source_id": st, "name": name, "anchor": st,
        "title": page["notes_link"],
        "opens_on": opens,
        "counted": counted,
        "comparison": _compared(name, doc, measures, facts, ranges_in_note(notes) if first else frozenset()),
        "why": {"id": why["id"], "text": why["text"], "first": first} if why else None,
        "standing": standing,
        "events": events,
        "flows": flows,
        "latest": _latest_sentence(name, doc, opens) if opens in FNS_MEASURES else None,
        "fetched": _fetched_sentence(name, fetches),
        "checked": f"The hand-written notes on this page were last checked on {date_name(checked)}.",
        "links": {"state": f"{name}'s page", "flows": doc["flows"]["title"] if doc.get("flows") else None},
    }
    section["parts"] = section_parts(section)
    return section


def why_leads(st: str, notes: dict, why: dict | None) -> bool:
    """Whether the state's hand-written note on why its count and FNA's differ opens the
    comparison: `ratio_leads` in state-notes.yaml, set by a person who has read the note, true
    where it is about how the two counts compare and false where it is about something else
    (benefit dollars, an agency's move), which then follows the computed sentences. Required
    wherever the note is printed."""
    if why is None:
        return False
    lead = notes.get("ratio_leads")
    if not isinstance(lead, bool):
        raise PageError(f"[{st}] state-notes.yaml needs ratio_leads, true or false: whether its note on why the counts differ "
                        f"is about how they compare, and so opens the comparison")
    return lead


def ranges_in_note(notes: dict) -> set[str]:
    """The measures whose range across every month the hand-written note gives, read from its
    checks: a `between` claim narrowed to no months (`from`, `to`, `months`, `share`) but the
    months it names as exceptions. `both` gives persons and households."""
    said = set()
    for measure, checks in (notes.get("ratio_check") or {}).items():
        if any("between" in c and not {"from", "to", "months", "share"} & set(c) for c in checks):
            said |= set(BOTH_MEASURES if measure == "both" else (measure,))
    return said


# The parts of a state's notes, in the order a reader who followed "Notes on <state>'s numbers"
# needs them (decided 2026-12-04): how the state's count compares with FNA's and why, then
# everything else the notes say, then the months, charted where a sentence cannot say them.
# Within the comparison, the hand-written note comes first where its `ratio_leads` says so.
# key -> its heading; the flows part is headed by the flows page's title.
SECTION_PARTS = (
    ("comparison", "How it compares with FNA's count"),
    ("counted", "What is counted and where it comes from"),
    ("standing", "Standing notes"),
    ("events", "Dated events"),
    ("flows", None),
    ("latest", "The latest months"),
    ("fetched", "When the files were fetched"),
    ("months", "Month by month"),
)


def section_parts(section: dict) -> list[dict]:
    """The parts a state's section prints, in SECTION_PARTS's order, each with its heading;
    a part with nothing to say is left out."""
    has = {
        "comparison": bool(section["comparison"] or section["why"]),
        "counted": True,
        "standing": bool(section["standing"]),
        "events": bool(section["events"]),
        "flows": bool(section["flows"]),
        "latest": bool(section["latest"]),
        "fetched": True,
        "months": bool(section["comparison"]),
    }
    return [{"key": k, "heading": heading if k != "flows" else section["links"]["flows"]} for k, heading in SECTION_PARTS if has[k]]


def notes_index(sections: list[dict], state_docs: list[dict], home: dict) -> dict:
    """The table of states on `/notes/`: each state's name, linking to its notes, beside the
    state page's short comparison sentence and the home table's difference from FNA, each taken
    as those were built (the page's `comparison.short`, the home row's `fna_difference`), so the
    three places cannot disagree."""
    docs = {d["source_id"]: d for d in state_docs}
    home_rows = {r["source_id"]: r for r in home["states"] if r["source_id"]}
    rows = []
    for s in sections:
        st = s["source_id"]
        page = docs[st]["page"]
        if st not in home_rows:
            raise PageError(f"[{st}] has a notes section and no row on the home table")
        rows.append({"source_id": st, "name": s["name"], "anchor": s["anchor"], "opens_on": page["opens_on"],
                     "difference": home_rows[st]["fna_difference"],
                     "short": page["by_measure"][page["opens_on"]]["comparison"]["short"]})
    # The sentences are each about the count a state's page opens on: said once in the note
    # where that is one measure for every row, else named in each cell where it is not the most
    # common one.
    opens = Counter(r["opens_on"] for r in rows)
    common = max(opens, key=lambda m: (opens[m], m)) if opens else None
    for r in rows:
        r["short_measure"] = MEASURE_WORDS[r["opens_on"]]["noun"] if r["opens_on"] != common else None
    about = ((f"Each sentence is the one its state's page prints after comparing the state's count of "
              f"{MEASURE_WORDS[common]['noun']} with FNA's" + ("." if len(opens) == 1 else ", or names the count it is about."))
             if common else None)
    # The first-release point is the general note "FNA revises its latest months", above the
    # table on the same page, and is not said again under it.
    note = difference_note(list(home_rows.values()), first_release=False)
    return {"heading": "Notes by state",
            "difference_heading": home["difference_heading"], "difference_note": " ".join(x for x in (note, about) if x),
            "short_heading": "How the counts compare", "rows": rows}


def build_notes(state_docs: list[dict], notes: dict[str, dict], general: Any, fetches: dict[str, list[dict]],
                dictionary_flags: list[str], built_from: dict, facts: dict[str, StateFacts], home: dict) -> dict:
    """notes.json: the notes that apply to every state, a section per state with county data
    in order of name, each at an address of its own (`/notes/<st>/`), the index of those
    sections (`notes_index`, beside the home block's difference from FNA), and one glossary of
    the terms the tables use."""
    entries = general_notes(general)
    states = [build_notes_state(d, notes[d["source_id"]], fetches.get(d["source_id"], []), str(notes[d["source_id"]]["checked"]),
                                facts[d["source_id"]])
              for d in sorted(state_docs, key=lambda d: d["name"])]
    n = len(entries)
    doc = {
        "title": "Notes on the numbers",
        "intro": ("These notes are the full account of what qualifies the numbers on this site. A state's page says the one thing a "
                  f"reader needs beside its chart and links to its own notes for the rest. {number_word(n).capitalize()} note{'s' if n != 1 else ''} "
                  f"appl{'y' if n != 1 else 'ies'} to every state, and each state with a page here has notes of its own, listed below. "
                  f"Each state's count is compared with the state totals published by {FNA_FULL}."),
        "general": entries,
        "index": notes_index(states, state_docs, home),
        # What a state's own notes say of the page of every state, in one line: its general notes,
        # the index of the states and the glossary (site/app.js buildNotes). The parts with an
        # `anchor` link to that place on it ("" for its top).
        "elsewhere": [{"text": "Notes on the numbers", "anchor": ""},
                      {"text": " has the notes that apply to every state, "},
                      {"text": "a table of the states", "anchor": "notes-index"},
                      {"text": " that links to each one's notes, and "},
                      {"text": "the terms the month tables use", "anchor": "terms"}, {"text": "."}],
        "states": states,
        "glossary": copies_in_glossary(glossary(dictionary_flags), state_docs, notes),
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
