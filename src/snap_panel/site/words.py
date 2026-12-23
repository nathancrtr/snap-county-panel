"""The page's words (docs/site/design.md, *What the pages say*):
how a number, a month and a flag are said, in one place, so every sentence
`site data` builds says them the same way and pytest can read them.

- Counts carry thousands separators, percent changes one decimal and a true
  minus sign, months are "October 2026" and dates "December 2, 2026".
- `FLAG_PHRASES` maps every flag in `site/dictionary.py` to the phrase a
  month table's notes column prints for it, or to None, explicitly, where the
  flag says nothing a reader needs in a row. A flag with no entry stops the
  build (`flag_phrase`), so a new parser flag cannot reach a table as a code
  name or vanish from it unnoticed.
- `GLOSSARY` gives each flag the term and the explanation the notes page's
  glossary prints, the code name beside it in parentheses. An explanation is
  the dictionary's gloss unless that gloss uses a word the pages do not.
- `check_words` is the build's own refusal of a flag code name, "unit",
  "jurisdiction", "funding lapse", "flagged" or a backtick in any sentence
  this module's callers emit.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from snap_panel.crosswalk.oh import SPLIT_FROM as OH_SPLIT_FROM
from snap_panel.site.dictionary import FLAGS

MINUS = "−"
DASH = "—"
MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December")
NUMBER_WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


class WordsError(ValueError):
    pass


# --- numbers, months, lists ---------------------------------------------------------


def month_name(month: str) -> str:
    """2026-10 -> October 2026."""
    return f"{MONTH_NAMES[int(month[5:7]) - 1]} {month[:4]}"


def month_only(month: str) -> str:
    return MONTH_NAMES[int(month[5:7]) - 1]


def date_name(day: str) -> str:
    """2026-12-02 -> December 2, 2026."""
    return f"{MONTH_NAMES[int(day[5:7]) - 1]} {int(day[8:10])}, {day[:4]}"


def add_months(month: str, k: int) -> str:
    i = int(month[:4]) * 12 + int(month[5:7]) - 1 + k
    return f"{i // 12:04d}-{i % 12 + 1:02d}"


def count(value: int | None) -> str:
    return DASH if value is None else f"{value:,}"


def signed_pct(value: float | None, digits: int = 1) -> str:
    """A change as the page prints it beside a count: −33.1%, +2.0%, 0.0%, or a dash for none."""
    if value is None:
        return DASH
    r = round(value, digits)
    if r == 0:
        return f"{0:.{digits}f}%"
    return f"{'+' if r > 0 else MINUS}{abs(r):.{digits}f}%"


def signed_number(value: float, digits: int = 1) -> str:
    """A change inside a sentence that ends in "percent": −33.1."""
    r = round(value, digits)
    if r == 0:
        return f"{0:.{digits}f}"
    return f"{'+' if r > 0 else MINUS}{abs(r):.{digits}f}"


def number_word(n: int) -> str:
    return NUMBER_WORDS[n] if 0 <= n < len(NUMBER_WORDS) else f"{n:,}"


def words_list(items: list[str], conj: str = "and") -> str:
    if len(items) <= 1:
        return "".join(items)
    if len(items) == 2:
        return f"{items[0]} {conj} {items[1]}"
    return ", ".join(items[:-1]) + f" {conj} {items[-1]}"


def month_list(months: list[str], conj: str = "and") -> str:
    """Months in words, a run of consecutive months as a range and a year said once where
    every month shares it: "September and October 2026", "January to June 2025",
    "November 2025 and March 2026"."""
    months = sorted(months)
    if not months:
        return ""
    runs: list[list[str]] = []
    for m in months:
        if runs and add_months(runs[-1][-1], 1) == m:
            runs[-1].append(m)
        else:
            runs.append([m])
    one_year = len({m[:4] for m in months}) == 1
    name = month_only if one_year else month_name
    parts = []
    for run in runs:
        if len(run) >= 3:
            parts.append(f"{name(run[0])} to {name(run[-1])}")
        else:
            parts.extend(name(m) for m in run)
    return words_list(parts, conj) + (f" {months[0][:4]}" if one_year else "")


def word_count(text: str) -> int:
    return len(text.split())


# --- measures -------------------------------------------------------------------------

# The page's measures in words: the control's label, the noun in a sentence, a chart's title.
MEASURE_WORDS: dict[str, dict[str, str]] = {
    "persons": {"label": "People", "noun": "people", "one": "person", "title": "People receiving SNAP"},
    "households": {"label": "Households", "noun": "households", "one": "household", "title": "Households receiving SNAP"},
    "persons_adults": {"label": "Adults", "noun": "adults", "one": "adult", "title": "Adults receiving SNAP"},
    "persons_children": {"label": "Children", "noun": "children", "one": "child", "title": "Children receiving SNAP"},
}
# A one-month event a chart draws, as the chart's sentence about it: for one month and for
# several. {months} is the months in words ("October 2025", "November and December 2024").
EVENT_SENTENCES = {
    "issuance_delayed": ("Benefits for {months} were issued late, so that month's count is a fraction of a normal month.",
                         "Benefits for {months} were issued late, so those months' counts are a fraction of a normal month."),
    "unexplained_spike": ("{months} is a one-month jump or dip the source does not explain.",
                          "{months} are one-month jumps or dips the source does not explain."),
    "disaster_period": ("{months} is marked as a disaster period.", "{months} are marked as a disaster period."),
}
# The same events after a month's name and a comma, where a chart of the state's count against
# FNA's leaves the month out of its line: for one month and for several ("June 2023, May 2025
# and July 2025, one-month dips the source does not explain").
EVENT_ASIDES = {
    "issuance_delayed": ("when benefits were issued late", "when benefits were issued late"),
    "unexplained_spike": ("a one-month jump or dip the source does not explain", "one-month jumps or dips the source does not explain"),
    "disaster_period": ("marked as a disaster period", "marked as a disaster period"),
}
# The notes page's title for an event in several months, where the glossary's term is singular
# ("One-month dips the source does not explain, June 2023, May 2025 and July 2025").
EVENT_TERMS_MANY = {"unexplained_spike": "One-month jumps or dips the source does not explain"}
# And as the label beside the point, where the count is under half or over twice the month before.
EVENT_LABELS = {"issuance_delayed": "Benefits issued late", "unexplained_spike": "One-month jump or dip", "disaster_period": "Disaster period"}
# The federal agency at its first mention on a page; FNA after that (AGENTS.md, decided 2026-10-28).
FNA_FULL = "USDA's Food and Nutrition Administration (FNA)"
FNA_GLOSS = ("USDA's Food and Nutrition Administration, called the Food and Nutrition Service (FNS) until June 1, 2026. It publishes "
             "each state's total for each month, which every state's count here is compared with.")
# A one-month event that keeps a month out of the comparison with FNA, as the words after
# "the month before" or "the latest month before" in the comparison sentence.
COMPARED_BEFORE = {
    "shutdown_nov2025": "the government shutdown month",
    "issuance_delayed": "a month in which {name} issued benefits late",
    "unexplained_spike": "a one-month jump or dip in {name}'s count",
    "disaster_period": "a disaster period in {name}",
}

# --- flags ----------------------------------------------------------------------------

# What the shutdown did to November 2025 that a reader can weigh, as docs/methods.md states it
# (the shutdown of October 1 to November 12, 2025, "which delayed November's benefits in many
# states"), and no more. The reason a change to or from that month is not printed, the
# glossary's entry for the flag and the notes page's note on the shutdown
# (docs/site/known-issues.yaml, `shutdown`) all say it in these words.
SHUTDOWN_DELAY = "November's benefits were delayed in many states"

# The four flags that mark one month as an event: a headline never sits on such a month and
# no change starts or ends on one (`periods.BAD_END_FLAGS`, which `site/pages.py` checks this
# against). Each with its words inside "no change is printed because ...".
EVENT_WORDS: dict[str, str] = {
    "shutdown_nov2025": "{month} is the government shutdown month, when " + SHUTDOWN_DELAY,
    "issuance_delayed": "benefits for {month} were issued late",
    "unexplained_spike": "{month} has a one-month jump or dip the source does not explain",
    "disaster_period": "{month} is marked as a disaster period",
}

# unexplained_spike's words, above (a chart's sentence, aside and point label, the comparison's
# "the month before") and in FLAG_PHRASES, say "jump or dip", as the dictionary and the glossary
# do. A page's sentence about one series says which (`directed`).
JUMP_OR_DIP = "jump or dip"
JUMPS_OR_DIPS = "jumps or dips"


class Whose(dict):
    """A series that says whether an event month is a jump or a dip (month -> count) and is not
    the page's own, with the name of whose count it is: a state's, on the page of one of its
    rows. `directed` names it beside the word, so a row whose own count went the other way is
    not said to have jumped or dipped."""

    def __init__(self, values: dict[str, int | None], name: str):
        super().__init__(values)
        self.name = name


def _whose(phrase: str, word: str, name: str) -> str:
    """The phrase with its jump or dip said as `name`'s: "a one-month dip in Kansas's count
    that the source does not explain", "One-month dip in Kansas's count". A phrase that already
    names whose count it is ("a one-month jump or dip in Kansas's count") takes the word alone."""
    for both, said in ((JUMPS_OR_DIPS, f"{word}s"), (JUMP_OR_DIP, word)):
        if f"{both} in " in phrase:
            return phrase.replace(both, said)
        if both in phrase:
            return phrase.replace(both, f"{said} in {name}'s count").replace("count the source does not explain",
                                                                                "count that the source does not explain")
    return phrase


def directed(phrase: str, months: list[str], values: dict[str, int | None] | Callable[[str], dict[str, int | None]]) -> str:
    """The phrase with "jump or dip" ("jumps or dips") said as "jump" ("jumps") where every
    month it names has a count above both months beside it in the series that decides (values:
    month -> count, or a function giving that series for a month), or "dip" ("dips") where every
    one is below both. Where a month beside one has no count, or the count lies between them, or
    the months differ, both words stay. Where the series that decides is another's (`Whose`),
    the same for every month, the phrase says whose count jumped or dipped; where some months
    are decided by one series and some by another, both words stay."""
    if JUMP_OR_DIP not in phrase and JUMPS_OR_DIPS not in phrase:
        return phrase
    said, names = set(), set()
    for m in months:
        series = values(m) if callable(values) else values
        names.add(series.name if isinstance(series, Whose) else None)
        before, at, after = series.get(add_months(m, -1)), series.get(m), series.get(add_months(m, 1))
        if before is None or at is None or after is None:
            return phrase
        said.add("jump" if at > max(before, after) else "dip" if at < min(before, after) else JUMP_OR_DIP)
    if len(said) != 1 or JUMP_OR_DIP in said or len(names) != 1:
        return phrase
    word, (name,) = said.pop(), names
    if name is not None:
        return _whose(phrase, word, name)
    return phrase.replace(JUMPS_OR_DIPS, f"{word}s").replace(JUMP_OR_DIP, word)


FIRST_RELEASE = "FNA's count is a first release"
FNA_NOT_YET = "FNA has not yet published this month"
FNA_BEFORE = "Earlier than the FNA counts held here"
FNA_NONE = "No FNA count for this month"

# flag -> the phrase a month table's notes column prints, or None where the flag says
# nothing a reader needs in a row. {one} and {many} are the state's word for its rows.
# In a state's table a phrase that holds for only some of its rows is followed by how many.
FLAG_PHRASES: dict[str, str | None] = {
    # coverage
    "partial_month": "Not every {one} has a count this month",  # a state's table says how many have (site/pages.py)
    "not_reported": "No count published",  # a state's table names the rows instead, and a month no archived file holds is said as such (site/pages.py NO_FILE)
    "suppressed": "Withheld by the source",
    "before_series_break": "Not comparable with later months",
    "after_series_break": None,  # the break month's own row says the count shifts
    # event
    "issuance_delayed": "Benefits were issued late, so the count is a fraction of a normal month",
    "unexplained_spike": "A one-month jump or dip the source does not explain",
    "disaster_period": "Marked as a disaster period",
    "source_defect": "The source's own figure is wrong",
    "doubtful_value": "This figure is in doubt: other published figures contradict it",
    "series_break": "The count shifts this month, so earlier months are not comparable",
    "component_mismatch": "The printed total differs from the sum of its parts",
    "state_funds_in_benefits": None,  # benefit dollars, which no page prints
    "redets_extended_storm": "Renewals extended a month for Tropical Storm Arthur",
    "effective_month_disputed": "The state has published this month two ways",
    # pair
    "fns_gap": None,  # the difference column prints the percent
    "fns_partial": None,  # the incomplete month says it
    "fns_missing": FNA_NOT_YET,  # a state's table says which of three it is (site/pages.py)
    "fns_benefits_diverge": None,  # benefit dollars
    # series: true of every row of a series, so said once, in the state's notes
    "includes_state_funded": None,
    "month_end_count": None,
    "issuance_month": None,
    "state_total": None,
    "cohort_month": None,
    "closure_effective_month": None,
    # series, but true of some rows only
    "pdf_series": "From the state's earlier PDF reports",
    "derived": "Computed from figures the source prints",
    "omits_withheld": "Leaves out counts the source withheld",
    "from_prior_month_column": "Read from a later report's prior-month column",
    "from_year_ago_column": "Read from a later report's year-ago column",
    # band
    "shutdown_nov2025": "Government shutdown month",
    # revision
    "fns_preliminary": FIRST_RELEASE,
    "fns_initial": FIRST_RELEASE,
    # note
    "cents_rounded": None,  # benefit dollars
    "reportmonth_mismatch": "The source's own month column names the month before; the sheet's month is kept",
}


# Flags whose phrase, where it holds in every month of a table, is said once in the table's
# note instead of in each row (Massachusetts: every county in every month leaves out the counts
# the source withheld). Each phrase is a verb phrase, so it follows "Each of ...'s counts here";
# the value is the same verb phrase for a plural subject, for a phrase only some rows carry
# ("5 to 9 of Connecticut's 10 rows with a count leave out ..."). A verb phrase not listed here
# would reach the table's note with no subject.
SAID_ONCE = {"omits_withheld": "leave out counts the source withheld"}

# Flags of a whole series that no table cell prints (FLAG_PHRASES gives None), which a row's page
# says once, in its month table's note, where every month the row has a count carries the flag,
# as Massachusetts's rows say what they leave out: each a verb phrase after "Each of Hennepin
# County's counts here". The state's own pages leave these to its notes, which say them once.
SERIES_SAID_ONCE = {
    "includes_state_funded": "includes people on state-funded food assistance, which FNA does not count",
    "month_end_count": "is of the cases and people eligible at the end of the month, where FNA counts participation during it",
    "issuance_month": "is dated by the month benefits were issued, which may be one month before the month they are for",
}


def flag_phrase(flag: str, one: str = "county", many: str = "counties") -> str | None:
    """The flag's phrase for a table row, None where it has none on purpose. A flag with no
    entry is refused."""
    if flag not in FLAG_PHRASES:
        raise WordsError(f"no phrase for the flag {flag} in site/words.py FLAG_PHRASES")
    phrase = FLAG_PHRASES[flag]
    return None if phrase is None else phrase.format(one=one, many=many)


# flag -> (its heading, its explanation or None for the dictionary's gloss). The glossary's term
# for a flag a month table prints is the table's own phrase (FLAG_PHRASES, said of counties), so
# a reader finds in the glossary the words the table used (proposed, 2026-12-11; `glossary`); the
# heading is the term only for a flag no table prints, and heads the flag's dated entries in a
# state's notes ("Disaster period, November and December 2024"). Flags that share a term are one
# entry with both code names.
GLOSSARY: dict[str, tuple[str, str | None]] = {
    "partial_month": ("Incomplete month", "Some of the state's counties or offices are absent this month, so no state total is printed and the month is not compared with FNA's count."),
    "not_reported": ("No count published", "The cell has no figure, so the page shows none, and never a zero. Either the source's file prints none, or, where the page says no file in the archive has the count, no archived file holds the month, which the source may or may not have published."),
    "suppressed": ("Withheld by the source", "The source withheld the cell or left it blank, so the page shows no figure for it."),
    "before_series_break": ("Not comparable with later months", "The count shifts between this month and July 2025, so the month cannot be compared with later ones and is not drawn."),
    "after_series_break": ("After a break in the series", "The month falls after a break in the series that comes after July 2025, so it belongs to a new series and no change is printed from a month before the break."),
    "issuance_delayed": ("Benefits issued late", None),
    "unexplained_spike": ("A one-month jump or dip the source does not explain", None),
    # Names Florida alone, though Georgia's October and November 2024 carry the flag too, because
    # Georgia has no page (site/data.py NO_PAGE). This text is Florida's event note on the notes page,
    # and naming a second state here makes pages._names_another_state true for Florida, whose note
    # would then lose the hurricanes. When Georgia gets a page, change this entry and that handling
    # together. The dictionary's gloss (site/dictionary.py FLAGS) names both states.
    "disaster_period": ("Disaster period", "A month marked as affected by a disaster (Florida, November and December 2024, after Hurricanes Helene and Milton); the state's count sits below FNA's in it; no cause is asserted."),
    "source_defect": ("The source's own figure is wrong", "The source's own figure is wrong (a repeated page, a negative or fractional count, a dollar total far above or below the months beside it), so the value is left empty."),
    "doubtful_value": ("A figure in doubt", "The figure is shown as the source prints it and is in doubt, because other figures in the source or FNA's contradict it and the right figure is not known. The state's notes say why."),
    "series_break": ("The count shifts", None),
    "component_mismatch": ("The printed total differs from the sum of its parts", None),
    "state_funds_in_benefits": ("State money in the benefit dollars", "The state's report says this month's benefit dollars include state money: $2,685,524 statewide in Maryland's November 2025, issued during the government shutdown. The report does not say how much of it is in each county."),
    "redets_extended_storm": ("Renewals extended for a storm", None),
    "effective_month_disputed": ("The state has published this month two ways", None),
    "fns_gap": ("More than 2 percent from FNA", "Persons or households differ from FNA's state figure by more than 2 percent this month."),
    "fns_partial": ("Incomplete, so not compared with FNA", None),
    "fns_missing": ("No FNA count for this month", "The state has reported the month and FNA has no count for it: FNA has not yet published the month, or the month is earlier than the FNA counts held here, which start in October 2019."),
    "fns_benefits_diverge": ("Benefit dollars far from FNA's", None),
    "includes_state_funded": ("Includes state-funded food assistance", None),
    "month_end_count": ("Counted at the end of the month", None),
    "issuance_month": ("Dated by the month benefits were issued", None),
    "pdf_series": ("From the state's earlier PDF reports", None),
    "derived": ("Computed from figures the source prints", "The source does not print this figure; it is computed from figures the source does print (adults as persons less children, a combined row as the sum of its counties' rows, or a Connecticut planning region as the sum of its towns' counts)."),
    "omits_withheld": ("Leaves out counts the source withheld", "The figure is the sum of the counts the source prints for the places within it, and the source withheld some of them as too small to publish (Massachusetts blanks a ZIP code's count under 11, or under 12 before June 2023, and Connecticut prints a town's count under five as 0), so the figure is kept and is short by what the withheld counts hold. Massachusetts prints its withheld counts only as a statewide total, which is a row of its own, Suppressed Counts, so the state's count leaves out none of them."),
    "state_total": ("The state's own statewide row", "The state's own statewide row, kept to check the sum of its counties or offices against; it is not added in. Where no county or office has a measure (Ohio's benefit dollars), it is compared with FNA's figure instead."),
    "from_prior_month_column": ("Read from a later report's prior-month column", None),
    "from_year_ago_column": ("Read from a later report's year-ago column", None),
    "cohort_month": ("Dated by the month a report or renewal fell due", None),
    "closure_effective_month": ("Dated by the month a closure took effect", None),
    "shutdown_nov2025": ("Government shutdown month", f"November 2025. The federal government was shut down from October 1 to November 12, 2025, "
                                                      f"and {SHUTDOWN_DELAY}. No change these pages print starts or ends on the month."),
    "fns_preliminary": ("First release", "FNA calls the month's figure preliminary or initial and will revise it."),
    "fns_initial": ("First release", "FNA calls the month's figure preliminary or initial and will revise it."),
    "cents_rounded": ("Cents rounded", None),
    "reportmonth_mismatch": ("The source's month column names the month before", None),
}


# The other phrases a month table prints, word for word, for a flag whose FLAG_PHRASES phrase is
# its glossary term: the glossary lists each beside the term. fns_missing is said three ways
# (site/pages.py `_month_table`), and a jump or dip as the one it is (`directed`).
GLOSSARY_ALSO: dict[str, tuple[str, ...]] = {
    "fns_missing": (FNA_BEFORE, FNA_NONE),
    "unexplained_spike": tuple(FLAG_PHRASES["unexplained_spike"].replace(JUMP_OR_DIP, w) for w in ("jump", "dip")),
}


def doubted_rows(n: int, words: dict[str, str]) -> str:
    """How a state's table says that `n` of its rows are in doubt. `flag_phrase`'s "This figure"
    would read there as the state's own total. words: the rows' `one` and `many`."""
    if n == 1:
        return f"The figure for one {words['one']} is in doubt: other published figures contradict it"
    return f"The figures for {count(n)} {words['many']} are in doubt: other published figures contradict them"


def glossary_term(flag: str) -> str:
    """The glossary's term for a flag: the phrase a month table prints for it, said of
    counties, or the flag's heading where no table prints it."""
    return flag_phrase(flag) or GLOSSARY[flag][0]


def glossary(flags: list[str]) -> list[dict]:
    """The notes page's glossary for the flags the panel uses, in the dictionary's order, one
    entry per term: the term (`glossary_term`), the other phrases the tables print for it
    (`also`), its explanation in words, and the code names it stands for."""
    # The agency first: a term of every page, with no code name in the download.
    out: list[dict] = [{"term": "FNA", "also": [], "text": FNA_GLOSS, "codes": []}]
    by_term: dict[str, dict] = {}
    for flag in (f for f in FLAGS if f in set(flags)):
        if flag not in GLOSSARY:
            raise WordsError(f"no glossary entry for the flag {flag} in site/words.py GLOSSARY")
        term, text = glossary_term(flag), GLOSSARY[flag][1] or FLAGS[flag][1]
        if term in by_term:
            if by_term[term]["text"] != text:
                raise WordsError(f"the glossary term {term!r} has two explanations")
            by_term[term]["codes"].append(flag)
            continue
        by_term[term] = {"term": term, "also": list(GLOSSARY_ALSO.get(flag, ())), "text": text, "codes": [flag]}
        out.append(by_term[term])
    unknown = sorted(set(flags) - set(FLAGS))
    if unknown:
        raise WordsError(f"flags with no entry in site/dictionary.py: {unknown}")
    return out


# --- the refusal ----------------------------------------------------------------------

# Words no sentence these pages print may carry. Code names are the dictionary's flags that
# cannot be mistaken for a word (those with an underscore).
_CODE_NAMES = sorted(f for f in FLAGS if "_" in f)
BANNED = re.compile(
    r"\bunits?\b|\bjurisdictions?\b|funding lapse|\bflagged\b|`|\b(?:" + "|".join(map(re.escape, _CODE_NAMES)) + r")\b",
    re.IGNORECASE,
)
# The line a page prints beside its first links to archived files while those links go to an
# archive repository, nathancrtr/snap-county-panel-sources, that is still private (decided
# 2026-12-04). It goes into manifest.json as
# `links.archive_note`, and the build refuses it with a banned word as it does any sentence.
# It is None from release 2026.12.17, when the archive opened, and the page prints nothing in
# its place. A note set again must not say "first release", the pages' term for FNA's first
# print of a month.
ARCHIVE_NOTE: str | None = None

# Keys whose strings are identifiers, names as a source prints them, paths or code names kept
# for the download, never sentences.
NOT_SENTENCES = frozenset({
    "id", "key", "anchor", "about", "codes", "code", "source_id", "source_unit_id", "state_fips", "measure", "kind",
    "month", "from_month", "to_month", "base_month", "start", "end", "first", "last", "from", "to", "whose",
    "path", "name", "fetched_on", "captured_on", "panel", "units", "segment", "county_fips", "shares", "strong", "outline", "href",
})


# A figure said to be above or below with nothing between to say what it counts ("December
# 2025, 3 below"), which a reader cannot tell from people or percent. A hand-written sentence
# that names a second month's difference tends to drop the word the first one carried.
BARE_FIGURE = re.compile(r"(?<![\w.,])\d+(?:,\d{3})*(?:\.\d+)? (?:above|below)\b")


def check_words(obj: Any, where: str) -> None:
    """Refuse a banned word in any string of obj, a nest of dicts and lists, except under
    the keys of NOT_SENTENCES, and a figure above or below with no word for what it counts."""
    if isinstance(obj, str):
        hit = BANNED.search(obj)
        if hit:
            raise WordsError(f"{where}: {hit.group(0)!r} in a sentence the page prints: {obj!r}")
        bare = BARE_FIGURE.search(obj)
        if bare:
            raise WordsError(f"{where}: {bare.group(0)!r} says no unit (percent, people) in a sentence the page prints: {obj!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k not in NOT_SENTENCES:
                check_words(v, f"{where}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            check_words(v, f"{where}[{i}]")


# --- row names -----------------------------------------------------------------------------

# Words a name in capitals keeps as printed, being acronyms or a name's own spelling.
NAME_AS_PRINTED = {"AESAP": "AESAP", "WPHS": "WPHS", "DHS": "DHS", "MNPRAIRIE": "MNPrairie"}
NAME_SMALL_WORDS = frozenset({"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to"})
ROMAN = re.compile(r"^(?=[IVXLC]+$)C{0,3}(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")


def _title_word(word: str, first: bool) -> str:
    if word in NAME_AS_PRINTED:
        return NAME_AS_PRINTED[word]
    if ROMAN.match(word):
        return word
    if not first and word.lower() in NAME_SMALL_WORDS:
        return word.lower()
    return "-".join(part[:1].upper() + part[1:].lower() for part in word.split("-"))


# The page's name for a row whose source name is misspelled or opaque (decided 2026-12-11):
# source_unit_id -> (the name the source prints, the name the pages print). The row's id keeps
# the source's spelling and the panel keeps no name; each state's notes say what the page
# corrects (`corrected_names`), and so do docs/sources/il.md, wi.md and oh.md. A source name
# that is no longer the one listed stops the build (`page_name`), so a spelling the source fixes
# or changes is looked at before the notes say something false of it.
DISPLAY_NAMES: dict[str, tuple[str, str]] = {
    "il:111": ("St. Clari County FCRC", "St. Clair County FCRC"),
    "il:065": ("Madions County Granite City FCRC", "Madison County Granite City FCRC"),
    "wi:55109": ("St.Croix", "St. Croix"),
    "oh:def_paulding": ("Def/Paulding", "Defiance and Paulding"),
}

# A corrected row that the source's latest report no longer prints as one row: the notes say what
# the source printed and when, in place of "where the source's latest report prints". From
# September 2026 Ohio prints Defiance and Paulding as two rows, and the parser adds them back into
# one under the old name (parse/oh.py), so the name `page_name` checks is the parser's and not
# the report's. The SNAP table (page 6) spells the row "Def/Paudling" from May 2025 to the month
# before the split, and the Ohio Works First table (page 4) "Def/Paulding" in every month before it;
# January 2025 is the first report the panel reads (read from every archived report, 2026-12-11).
# source_unit_id -> (the first month the parser builds the row from rows printed apart, the words).
# The history is held to the panel (site/data.py `check_name_history`): the row's rows carry
# `derived` in every month from that month to its latest and in no month before, or the build stops.
_OH_SPLIT = OH_SPLIT_FROM["Def/Paulding"]
NAME_HISTORY: dict[str, tuple[str, str]] = {
    "oh:def_paulding": (_OH_SPLIT,
                        "for one row of Ohio's SNAP table. In the reports the panel reads, from January 2025, the "
                        "table printed it as “Def/Paulding” to April 2025 and as “Def/Paudling” from May 2025 to "
                        f"{month_name(add_months(_OH_SPLIT, -1))}, while the reports' Ohio Works First table printed "
                        f"“Def/Paulding” in all those months. Since {month_name(_OH_SPLIT)} both tables print Defiance "
                        "and Paulding as two rows, which the panel adds back into one"),
}


def corrected_names(uids: list[str]) -> str | None:
    """The notes' sentence on the names the pages correct among a state's rows, or None. The
    spelling given is the latest month's (site/geo.py `panel_units`), which `page_name` holds to
    the one listed; earlier months may spell a name otherwise (Illinois's offices). A row in
    NAME_HISTORY, which the latest report does not print as one row, gets its own sentence."""
    fixed = [(u, *DISPLAY_NAMES[u]) for u in uids if u in DISPLAY_NAMES]
    if not fixed:
        return None
    latest = [(source, page) for u, source, page in fixed if u not in NAME_HISTORY]
    whose = ["the source's latest report", *["it"] * (len(latest) - 1)]
    sentences = [f"These pages print {words_list([f'{page} where {w} prints “{source}”' for w, (source, page) in zip(whose, latest)])}."] if latest else []
    sentences += [f"These pages print {page} {NAME_HISTORY[u][1]}." for u, _, page in fixed if u in NAME_HISTORY]
    return " ".join(sentences)


def page_name(source: str | None, county_name: str | None, uid: str | None = None) -> str | None:
    """The name the page prints for a row. A source that spells its rows in capitals (Colorado,
    Minnesota, Missouri, Mississippi, New Jersey) is not printed in capitals: a row that is one
    whole county takes the county's Census name ("ADAMS" -> "Adams County", "HINDS COUNTY DHS
    250+251+252" -> "Hinds County"), and any other row is put in title case, its small words in
    lower case and Roman numerals and acronyms as printed ("MILLE-LACS-BAND TRIBE" ->
    "Mille-Lacs-Band Tribe"). A name the source prints in mixed case is kept as printed. A row
    DISPLAY_NAMES names (uid) takes the name it gives, and the source must print the one listed."""
    if uid in DISPLAY_NAMES:
        printed, name = DISPLAY_NAMES[uid]
        if source != printed:
            raise WordsError(f"site/words.py DISPLAY_NAMES corrects {uid}'s name {printed!r}, and the source now prints {source!r}; "
                             f"update the entry and the state's note")
        return name
    if not source or not any(c.isalpha() for c in source) or source != source.upper():
        return source
    if county_name:
        return county_name
    return " ".join(_title_word(w, i == 0) for i, w in enumerate(source.split()))
