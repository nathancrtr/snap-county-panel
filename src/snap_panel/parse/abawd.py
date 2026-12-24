"""Expand the hand-built ABAWD waiver facts to a county-by-quarter table.

docs/abawd/waiver_facts.yaml holds the judgment: what each quarterly FNA
status PDF says about every state, what each FNA approval letter says about
areas and dates, and the places where the two disagree. This module is the
deterministic part. For every fiscal quarter in the window and every state
and county in the archived Census county file it decides:

    statewide            the state had a statewide waiver on the quarter's
                         first day
    partial_covered      the county is wholly inside an approved partial waiver
    partial_not_covered  the state had a partial waiver but this county is not
                         wholly inside it (a city, town or reservation inside
                         the county may be; see `note`)
    none                 the state had no waiver
    unknown              not a SNAP jurisdiction (NAP block-grant territories)

One extra row per state and quarter has county_fips null and carries the
state-level reading. The parser refuses to guess: an unknown county name, a
county count that does not match the letter, a status list that does not
partition the SNAP jurisdictions, a status PDF reading that no letter
supports (and no override explains), or a cited file missing from the archive
all raise FactsError.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import polars as pl
import yaml

from snap_panel.crosswalk.counties import County, load_counties
from snap_panel.crosswalk.states import POSTAL_FIPS
from snap_panel.paths import INTERIM_DIR, REPO_ROOT

SOURCE_ID = "fns_abawd_waivers"
FACTS_PATH = REPO_ROOT / "docs" / "abawd" / "waiver_facts.yaml"

STATUSES = ("statewide", "partial_covered", "partial_not_covered", "none", "unknown")
CONFIDENCE_RANK = {"high": 0, "medium": 1, "low": 2}

# FIPS of jurisdictions the FNA status PDFs list: 50 states, DC, Guam, USVI.
SNAP_JURISDICTIONS = frozenset({v for k, v in POSTAL_FIPS.items() if k not in ("AS", "MP", "PR", "UM")})

SCHEMA = {
    "state_fips": pl.Utf8,
    "county_fips": pl.Utf8,
    "fiscal_year": pl.Int32,
    "quarter": pl.Int8,
    "quarter_start": pl.Utf8,
    "waiver_status": pl.Utf8,
    "waiver_start": pl.Date,
    "waiver_end": pl.Date,
    "source_file": pl.Utf8,
    "confidence": pl.Utf8,
    "note": pl.Utf8,
}


class FactsError(ValueError):
    pass


@dataclass(frozen=True)
class Quarter:
    fiscal_year: int
    quarter: int
    quarter_start: str
    as_of: dt.date
    status_pdf: str
    note: str = ""
    raw_dir: str = ""  # the archive vintage directory holding status_pdf; the file-level raw_dir unless the quarter names its own

    @property
    def key(self) -> str:
        return f"{self.fiscal_year}Q{self.quarter}"

    @property
    def path(self) -> str:
        return f"{self.raw_dir}/{self.status_pdf}"


@dataclass(frozen=True)
class Waiver:
    id: str
    state: str  # postal
    kind: str  # statewide | partial | denied
    start: dt.date
    end: dt.date
    source_file: str
    areas_as_written: str
    confidence: str
    counties: tuple[str, ...]  # whole county-equivalents, Census names, after expansion
    balance_counties: dict[str, str]  # county -> what is excluded
    subcounty: dict[str, tuple[str, ...]]  # county -> areas inside it
    unmapped_areas: tuple[str, ...]
    not_covered_confidence: str
    old_criterion: bool
    note: str
    signed: dt.date | None = None  # the date printed on the letter; None where the letter prints none (a comment in the facts file says why)
    first_approved: dt.date | None = None  # an earlier letter's date that approved the same areas from `start` up to `signed`
    whole_by_towns: dict[str, int] = field(default_factory=dict)  # county -> its town count, for a county covered because the letter names every town

    def covers(self, name: str) -> bool:
        return name in self.counties or name in self.balance_counties

    def unsigned_on(self, as_of: dt.date) -> bool:
        """In effect on `as_of` by its own dates, but no letter approving it existed yet."""
        approved = self.first_approved or self.signed
        return approved is not None and self.start <= as_of < approved


@dataclass(frozen=True)
class Override:
    state: str
    fiscal_year: int
    quarter: int
    status: str  # statewide | partial | none
    resolution: str  # letters | status_pdf_only | unresolved
    confidence: str
    note: str


@dataclass
class Facts:
    raw_dir: str
    quarters: list[Quarter]
    status_pdf: dict[str, dict[str, list[str]]]
    waivers: list[Waiver]
    overrides: dict[tuple[str, int, int], Override]
    notice_gap: tuple[dt.date, dt.date] | None
    events: list[dict[str, Any]] = field(default_factory=list)


def _date(v: Any, where: str) -> dt.date:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError as e:
        raise FactsError(f"{where}: bad date {v!r}") from e


def _conf(v: Any, where: str) -> str:
    if v not in CONFIDENCE_RANK:
        raise FactsError(f"{where}: confidence must be high, medium or low, got {v!r}")
    return v


def _min_conf(*values: str) -> str:
    return max(values, key=lambda c: CONFIDENCE_RANK[c])


def load_facts(path: Path = FACTS_PATH, counties_by_state: dict[str, dict[str, County]] | None = None) -> Facts:
    """Parse and validate the facts file. County names are checked against
    `counties_by_state` (postal -> {Census name -> County}) when given."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw_dir = str(raw["raw_dir"]).rstrip("/")

    quarters = []
    for q in raw["quarters"]:
        quarters.append(Quarter(int(q["fiscal_year"]), int(q["quarter"]), str(q["quarter_start"]), _date(q["as_of"], "quarters"), str(q["status_pdf"]), str(q.get("note", "")), str(q.get("raw_dir", raw_dir)).rstrip("/")))
    if not quarters:
        raise FactsError("no quarters")

    status_pdf: dict[str, dict[str, list[str]]] = {}
    for key, lists in raw["status_pdf"].items():
        lists = {k: list(v or []) for k, v in lists.items()}
        if set(lists) != {"statewide", "partial", "none"}:
            raise FactsError(f"status_pdf {key}: need statewide, partial and none lists")
        seen: list[str] = []
        for cat in ("statewide", "partial", "none"):
            for st in lists[cat]:
                if st not in POSTAL_FIPS:
                    raise FactsError(f"status_pdf {key}: unknown state {st!r}")
                seen.append(POSTAL_FIPS[st])
        if sorted(seen) != sorted(SNAP_JURISDICTIONS):
            missing = sorted(SNAP_JURISDICTIONS - set(seen))
            extra = sorted(f for f in seen if seen.count(f) > 1 or f not in SNAP_JURISDICTIONS)
            raise FactsError(f"status_pdf {key}: lists do not partition the SNAP jurisdictions (missing {missing}, duplicated or extra {extra})")
        status_pdf[str(key)] = lists
    for q in quarters:
        if q.key not in status_pdf:
            raise FactsError(f"no status_pdf entry for {q.key}")

    waivers: list[Waiver] = []
    ids = set()
    for w in raw["waivers"]:
        wid = str(w["id"])
        where = f"waiver {wid}"
        if wid in ids:
            raise FactsError(f"{where}: duplicate id")
        ids.add(wid)
        state = str(w["state"])
        if state not in POSTAL_FIPS:
            raise FactsError(f"{where}: unknown state {state!r}")
        kind = str(w["kind"])
        if kind not in ("statewide", "partial", "denied"):
            raise FactsError(f"{where}: kind must be statewide, partial or denied")
        start, end = _date(w["start"], where), _date(w["end"], where)
        if end < start:
            raise FactsError(f"{where}: end before start")
        names: dict[str, County] | None = counties_by_state.get(state) if counties_by_state is not None else None

        def check(name: str) -> str:
            if names is not None and name not in names:
                raise FactsError(f"{where}: {name!r} is not a county in the Census file for {state}")
            return name

        listed = [check(str(c)) for c in (w.get("counties") or [])]
        if "all_except" in w:
            if listed:
                raise FactsError(f"{where}: give counties or all_except, not both")
            if names is None:
                raise FactsError(f"{where}: all_except needs the Census county list")
            excluded = {check(str(c)) for c in w["all_except"]}
            listed = [n for n in names if n not in excluded]
        balance = {check(str(k)): str(v) for k, v in (w.get("balance_counties") or {}).items()}
        if kind == "partial":
            if "count" not in w:
                raise FactsError(f"{where}: partial waivers need count")
            if len(listed) != int(w["count"]):
                raise FactsError(f"{where}: count {w['count']} but {len(listed)} whole counties expanded")
            if len(set(listed)) != len(listed):
                raise FactsError(f"{where}: duplicate county")
            overlap = set(listed) & set(balance)
            if overlap:
                raise FactsError(f"{where}: {sorted(overlap)} both whole and balance")
        subcounty = {check(str(k)): tuple(str(a) for a in v) for k, v in (w.get("subcounty") or {}).items()}
        whole_by_towns = {check(str(k)): int(v) for k, v in (w.get("whole_by_towns") or {}).items()}
        if set(whole_by_towns) - set(listed):
            raise FactsError(f"{where}: whole_by_towns names {sorted(set(whole_by_towns) - set(listed))}, which are not among its whole counties")
        signed = _date(w["signed"], where) if w.get("signed") is not None else None
        first_approved = _date(w["first_approved"], where) if w.get("first_approved") is not None else None
        if first_approved is not None and (signed is None or first_approved >= signed):
            raise FactsError(f"{where}: first_approved must be earlier than signed")
        for c in subcounty:
            if c in listed or c in balance:
                raise FactsError(f"{where}: {c!r} is both wholly covered and listed under subcounty")
        waivers.append(
            Waiver(
                id=wid,
                state=state,
                kind=kind,
                start=start,
                end=end,
                source_file=f"{str(w.get('raw_dir', raw_dir)).rstrip('/')}/{w['source_file']}",
                areas_as_written=str(w.get("areas_as_written", "")),
                confidence=_conf(w.get("confidence", "high"), where),
                counties=tuple(listed),
                balance_counties=balance,
                subcounty=subcounty,
                unmapped_areas=tuple(str(a) for a in (w.get("unmapped_areas") or [])),
                not_covered_confidence=_conf(w.get("not_covered_confidence", "high"), where),
                old_criterion=bool(w.get("old_criterion", False)),
                note=str(w.get("note", "")),
                signed=signed,
                first_approved=first_approved,
                whole_by_towns=whole_by_towns,
            )
        )

    overrides: dict[tuple[str, int, int], Override] = {}
    for o in raw.get("overrides") or []:
        state = str(o["state"])
        if state not in POSTAL_FIPS:
            raise FactsError(f"override: unknown state {state!r}")
        status = str(o["status"])
        if status not in ("statewide", "partial", "none"):
            raise FactsError(f"override {state}: status must be statewide, partial or none")
        resolution = str(o["resolution"])
        if resolution not in ("letters", "status_pdf_only", "unresolved"):
            raise FactsError(f"override {state}: resolution must be letters, status_pdf_only or unresolved")
        key = (state, int(o["fiscal_year"]), int(o["quarter"]))
        if key in overrides:
            raise FactsError(f"override {key}: duplicate")
        overrides[key] = Override(state, key[1], key[2], status, resolution, _conf(o.get("confidence", "medium"), f"override {state}"), str(o.get("note", "")))

    tw = raw.get("notice_gap")
    window = (_date(tw["start"], "notice_gap"), _date(tw["end"], "notice_gap")) if tw else None

    events = list(raw.get("events") or [])
    for e in events:
        if ("source_file" in e) == ("source" in e):
            raise FactsError(f"event {e.get('date')}: give either source_file (a file under raw_dir) or source (one outside the archive)")
    return Facts(raw_dir=raw_dir, quarters=quarters, status_pdf=status_pdf, waivers=waivers, overrides=overrides, notice_gap=window, events=events)


def counties_by_state(counties: list[County]) -> dict[str, dict[str, County]]:
    """postal -> {Census county name -> County}, in file order."""
    fips_to_postal = {v: k for k, v in POSTAL_FIPS.items()}
    out: dict[str, dict[str, County]] = defaultdict(dict)
    for c in counties:
        postal = fips_to_postal.get(c.state_fips)
        if postal is None:
            raise FactsError(f"Census file has state FIPS {c.state_fips} with no postal code")
        if c.name in out[postal]:
            raise FactsError(f"duplicate county name {c.name!r} in {postal}")
        out[postal][c.name] = c
    return dict(out)


def _category(facts: Facts, q: Quarter, state: str) -> str:
    lists = facts.status_pdf[q.key]
    for cat in ("statewide", "partial", "none"):
        if state in lists[cat]:
            return cat
    raise FactsError(f"{state} missing from status_pdf {q.key}")


def _in_notice_gap(facts: Facts, as_of: dt.date) -> bool:
    return facts.notice_gap is not None and facts.notice_gap[0] <= as_of <= facts.notice_gap[1]


NOTICE_GAP_NOTE = (
    "approved under the pre-OBBBA 'lack of sufficient jobs' criterion, which FNA's 2025-10-03 letter would have ended on "
    "2025-11-02; the waiver was in force under the Rhode Island court's order (oral 2025-10-31, written 2025-11-01) to its "
    "own expiration date, and FNA told states so on 2026-02-26; how the state applied the time limit in these months is "
    "not known"
)


def _join(notes: list[str]) -> str:
    """The non-empty notes, each but the last without its closing period, joined by '; '."""
    kept = [n for n in notes if n]
    return "; ".join([n.rstrip(".") for n in kept[:-1]] + kept[-1:])


def _unsigned_note(w: Waiver, as_of: dt.date) -> str:
    """For a row read on `as_of` from a waiver whose letter is dated later (decided 2026-12-08)."""
    return f"{w.id}: the first letter approving it is dated {w.first_approved or w.signed}, after this quarter's first day ({as_of}); the row counts the waiver from its {w.start} implementation date, but on {as_of} the approval did not yet exist"


def expand(facts: Facts, counties: list[County]) -> list[dict[str, Any]]:
    by_state = counties_by_state(counties)
    status_pdf_path = {q.key: q.path for q in facts.quarters}
    rows: list[dict[str, Any]] = []
    fips_to_postal = {v: k for k, v in POSTAL_FIPS.items()}

    def row(state_fips: str, county_fips: str | None, q: Quarter, status: str, start: dt.date | None, end: dt.date | None, source: str, conf: str, note: str) -> dict[str, Any]:
        assert status in STATUSES
        return {
            "state_fips": state_fips,
            "county_fips": county_fips,
            "fiscal_year": q.fiscal_year,
            "quarter": q.quarter,
            "quarter_start": q.quarter_start,
            "waiver_status": status,
            "waiver_start": start,
            "waiver_end": end,
            "source_file": source,
            "confidence": conf,
            "note": note,
        }

    for q in facts.quarters:
        for state_fips in sorted(POSTAL_FIPS[p] for p in by_state):
            postal = fips_to_postal[state_fips]
            names = by_state[postal]
            if state_fips not in SNAP_JURISDICTIONS:
                note = "not a SNAP jurisdiction (Nutrition Assistance Program block grant); not listed in FNA waiver status PDFs"
                rows.append(row(state_fips, None, q, "unknown", None, None, status_pdf_path[q.key], "high", note))
                for c in names.values():
                    rows.append(row(state_fips, c.county_fips, q, "unknown", None, None, status_pdf_path[q.key], "high", note))
                continue

            category = _category(facts, q, postal)
            override = facts.overrides.get((postal, q.fiscal_year, q.quarter))
            resolution = "letters"
            base_conf = "high"
            base_note = ""
            if override is not None:
                category = override.status
                resolution = override.resolution
                base_conf = override.confidence
                base_note = override.note

            in_effect = [w for w in facts.waivers if w.state == postal and w.kind != "denied" and w.start <= q.as_of <= w.end]
            statewide = [w for w in in_effect if w.kind == "statewide"]
            partial = [w for w in in_effect if w.kind == "partial"]
            pdf = status_pdf_path[q.key]

            if category == "statewide":
                if not statewide and resolution != "status_pdf_only":
                    raise FactsError(f"{postal} {q.key}: status PDF says statewide but no statewide letter is in effect on {q.as_of}; add an override")
                if statewide:
                    start = min(w.start for w in statewide)
                    end = max(w.end for w in statewide)
                    source = "; ".join(w.source_file for w in statewide)
                    conf = _min_conf(base_conf, *(w.confidence for w in statewide))
                    notes = [base_note] + [w.note for w in statewide if w.note]
                    if partial:
                        notes.append("a partial waiver (" + ", ".join(w.id for w in partial) + ") was also in effect; statewide governs")
                    if _in_notice_gap(facts, q.as_of) and any(w.old_criterion for w in statewide):
                        conf = _min_conf(conf, "medium")
                        notes.append(NOTICE_GAP_NOTE)
                    # Lowered only when no approval the row rests on existed that day (decided 2026-12-08).
                    if all(w.unsigned_on(q.as_of) for w in statewide):
                        conf = _min_conf(conf, "medium")
                        notes.extend(_unsigned_note(w, q.as_of) for w in statewide)
                else:
                    start = end = None
                    source = pdf
                    conf = base_conf
                    notes = [base_note]
                note = _join(notes)
                rows.append(row(state_fips, None, q, "statewide", start, end, source, conf, note))
                for c in names.values():
                    rows.append(row(state_fips, c.county_fips, q, "statewide", start, end, source, conf, note))
                continue

            if category == "none":
                if in_effect:
                    raise FactsError(f"{postal} {q.key}: status PDF says none but {[w.id for w in in_effect]} in effect on {q.as_of}; add an override")
                rows.append(row(state_fips, None, q, "none", None, None, pdf, base_conf, base_note))
                for c in names.values():
                    rows.append(row(state_fips, c.county_fips, q, "none", None, None, pdf, base_conf, base_note))
                continue

            # partial
            if statewide:
                raise FactsError(f"{postal} {q.key}: status PDF says partial but statewide letter {[w.id for w in statewide]} in effect; add an override")
            if resolution == "unresolved":
                if partial:
                    raise FactsError(f"{postal} {q.key}: override says unresolved but {[w.id for w in partial]} in effect")
                note = base_note or "status PDF lists the state as partial but no approval letter resolves the areas"
                rows.append(row(state_fips, None, q, "unknown", None, None, pdf, "low", note))
                for c in names.values():
                    rows.append(row(state_fips, c.county_fips, q, "partial_not_covered", None, None, pdf, "low", note))
                continue
            if not partial:
                raise FactsError(f"{postal} {q.key}: status PDF says partial but no partial letter is in effect on {q.as_of}; add an override")

            in_gap = _in_notice_gap(facts, q.as_of) and any(w.old_criterion for w in partial)
            nc_conf = _min_conf(base_conf, *(w.not_covered_confidence for w in partial))
            sources_all = "; ".join(w.source_file for w in partial)
            unmapped_total = sum(len(w.unmapped_areas) for w in partial)
            state_notes = [base_note]
            whole = {c for w in partial for c in w.counties} | {c for w in partial for c in w.balance_counties}
            state_notes.append(f"{len(whole)} of {len(names)} county-equivalents wholly waived; waivers in effect: " + ", ".join(w.id for w in partial))
            for w in partial:
                state_notes.append(f"{w.id}: {w.areas_as_written}")
                if w.unmapped_areas:
                    state_notes.append(f"{w.id} not mapped to counties: {', '.join(w.unmapped_areas)}")
                if w.note:
                    state_notes.append(w.note)
            if in_gap:
                state_notes.append(NOTICE_GAP_NOTE)
            unsigned = partial if all(w.unsigned_on(q.as_of) for w in partial) else []
            state_notes.extend(_unsigned_note(w, q.as_of) for w in unsigned)
            rows.append(
                row(
                    state_fips,
                    None,
                    q,
                    "partial_covered",
                    min(w.start for w in partial),
                    max(w.end for w in partial),
                    sources_all,
                    _min_conf(base_conf, *(w.confidence for w in partial), "medium" if in_gap or unsigned else "high"),
                    _join(state_notes),
                )
            )
            for c in names.values():
                covering = [w for w in partial if w.covers(c.name)]
                if covering:
                    conf = _min_conf(base_conf, *(w.confidence for w in covering))
                    notes = [base_note]
                    for w in covering:
                        if c.name in w.balance_counties:
                            conf = _min_conf(conf, "medium")
                            notes.append(f"{w.id}: county waived {w.balance_counties[c.name]}")
                        if c.name in w.whole_by_towns:
                            notes.append(f"{w.id}: covered because the letter names every one of the county's {w.whole_by_towns[c.name]} towns")
                    if in_gap and any(w.old_criterion for w in covering):
                        conf = _min_conf(conf, "medium")
                        notes.append(NOTICE_GAP_NOTE)
                    # Lowered only when no approval the row rests on existed that day (decided 2026-12-08).
                    if all(w.unsigned_on(q.as_of) for w in covering):
                        conf = _min_conf(conf, "medium")
                        notes.extend(_unsigned_note(w, q.as_of) for w in covering)
                    rows.append(row(state_fips, c.county_fips, q, "partial_covered", min(w.start for w in covering), max(w.end for w in covering), "; ".join(w.source_file for w in covering), conf, _join(notes)))
                else:
                    notes = [base_note]
                    conf = nc_conf
                    sub = [f"{w.id}: {', '.join(w.subcounty[c.name])}" for w in partial if c.name in w.subcounty]
                    if sub:
                        notes.append("waived areas inside this county (county not wholly waived): " + "; ".join(sub))
                    if unmapped_total:
                        notes.append(f"state waiver also names {unmapped_total} area(s) not mapped to counties (reservations, towns); see the state-level row")
                    # A place inside the county waived under an old-criterion waiver stood in the
                    # notice gap only by the court's order, as a covered county does (decided 2026-12-08).
                    if in_gap and any(w.old_criterion and c.name in w.subcounty for w in partial):
                        conf = _min_conf(conf, "medium")
                        notes.append(NOTICE_GAP_NOTE)
                    rows.append(row(state_fips, c.county_fips, q, "partial_not_covered", None, None, sources_all, conf, _join(notes)))
    return rows


def to_dataframe(rows: list[dict[str, Any]]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=SCHEMA)


def cited_files(facts: Facts) -> list[str]:
    """Every archived file the facts cite, repo-relative: each quarter's status PDF,
    each waiver's letter and each event's source_file, under the raw_dir the record
    names or else the file-level one."""
    events = [f"{str(e.get('raw_dir', facts.raw_dir)).rstrip('/')}/{e['source_file']}" for e in facts.events if "source_file" in e]
    return sorted({q.path for q in facts.quarters} | {w.source_file for w in facts.waivers} | set(events))


def missing_sources(facts: Facts, root: Path = REPO_ROOT) -> list[str]:
    return [p for p in cited_files(facts) if not (root / p).exists()]


def build_waivers(facts_path: Path = FACTS_PATH, counties: list[County] | None = None, check_sources: bool = True) -> pl.DataFrame:
    counties = counties if counties is not None else load_counties()
    facts = load_facts(facts_path, counties_by_state(counties))
    if check_sources:
        missing = missing_sources(facts)
        if missing:
            raise FactsError(f"archived source files missing: {missing}")
    df = to_dataframe(expand(facts, counties))
    dup = df.group_by(["state_fips", "county_fips", "fiscal_year", "quarter"]).len().filter(pl.col("len") > 1)
    if dup.height:
        raise FactsError(f"duplicate rows: {dup.head(5).to_dicts()}")
    return df


def write_waivers(df: pl.DataFrame, interim_dir: Path | None = None) -> Path:
    interim_dir = interim_dir or INTERIM_DIR
    interim_dir.mkdir(parents=True, exist_ok=True)
    out = interim_dir / "abawd_waivers.parquet"
    df.write_parquet(out)
    return out


__all__ = ["FACTS_PATH", "FactsError", "Facts", "Waiver", "Quarter", "Override", "load_facts", "cited_files", "missing_sources", "counties_by_state", "expand", "build_waivers", "write_waivers", "to_dataframe", "STATUSES"]
