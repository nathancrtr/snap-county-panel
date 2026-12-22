"""An independent double read of the county-table pages of the archived PDFs the state parsers use.

The panel's other checks are fixture tests on a few cells and reconciliation
of state sums against FNA. Neither catches a row shift that gives county A
county B's value while the sum still matches. This harness has a language
model read every candidate page afresh and compares its read with the
parser's, county-month by county-month, so the panel can state how often the
two agree.

Four principles:

1. Independence. The model is given a page and a schema, never a parser
   value and never a unit list from the parser. The pre-filter that picks
   the pages uses the Census county names, not parser output.
2. The parser stays the primary reader. The double read measures it and
   never replaces it. A disagreement becomes a fixture and a parser fix, by
   hand, later.
3. Money. Nothing that bills the API runs without an explicit `--confirm`,
   and `plan` prints an estimate first. `count_tokens` is free and may run
   without it.
4. Everything the run produced is kept: the manifest, the batch ids, the
   raw results, so a claim about the parsers can be traced to a page.

The steps (docs/validation/double-read.md is the manual):

    plan                 every page of every PDF a parser used -> manifest.jsonl,
                         with each page's candidate decision; prints the estimate
    submit --confirm     one Haiku request per candidate page, in Message Batches
    collect              raw results -> results/<batch_id>.jsonl -> reads.parquet
    diff                 reads against data/interim -> diff.parquet, summary.md
    adjudicate submit|collect --confirm
                         Opus rereads each disagreement -> adjudications.parquet,
                         hand_check.md

Everything here is pure or touches only local files; every call to the API is
in `double_read_api.py`.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator

import polars as pl
import pypdfium2 as pdfium

from snap_panel.crosswalk.oh import COMBINED_UNITS as OH_COMBINED_UNITS, SPLIT_FROM as OH_SPLIT_FROM
from snap_panel.fetch.archive import read_log
from snap_panel.paths import INTERIM_DIR, RAW_DIR, REPO_ROOT

OUT_DIR = REPO_ROOT / "data" / "validate" / "double_read"
MANIFEST = "manifest.jsonl"
BATCHES = "batches.jsonl"
RESULTS = "results"  # results/<batch_id>.jsonl, the raw lines as the API sent them
READS = "reads.parquet"
DIFF = "diff.parquet"
SUMMARY = "summary.md"
ADJUDICATION_MANIFEST = "adjudication_manifest.jsonl"
ADJUDICATIONS = "adjudications.parquet"
HAND_CHECK = "hand_check.md"

READ_MODEL = "claude-haiku-5-5"
ADJUDICATE_MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000

# USD per million tokens at standard rates, as of 2026-10-14. The Batch API
# halves both. Haiku 5.5's rate is for prompts up to 100,000 tokens (a page is
# a few thousand); above that it is five times higher. Source: the batch
# processing page of the API docs, read 2026-10-14; the model's capabilities
# (PDF input, structured outputs, batch) from the Models API the same day.
PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "claude-haiku-4-5": {"input": 1.00, "output": 5.00},
    "claude-opus-5-5": {"input": 4.00, "output": 20.00},
}
BATCH_DISCOUNT = 0.5
ASSUMED_INPUT_TOKENS = 2400  # a page, when count_tokens cannot be called
# Output per page: the South Carolina batch of 2026-10-15 (21 full county
# tables of 47 rows by 3 measures) averaged 5,733 output tokens a page on
# Haiku 5.5, so 6,000 is the figure; a page with no table returns far less.
ASSUMED_OUTPUT_TOKENS = {
    "claude-haiku-5-5": 6000,
    "claude-haiku-4-5": 6000,
    # Opus 5.5 always thinks before it answers, so one cell costs more output
    # than a page's rows from Haiku.
    ADJUDICATE_MODEL: 4000,
}
TOKEN_SAMPLE_PAGES = 3  # candidate pages per source sent to count_tokens

# The Batch API takes up to 256 MB or 100,000 requests a batch; these leave room.
MAX_BATCH_BYTES = 200_000_000
MAX_BATCH_REQUESTS = 10_000

MIN_COUNTY_NAMES = 5
# A county SNAP table names the program somewhere on it, or on the page it
# continues from: a report's other county tables (cash assistance, Medicaid)
# name five counties too, and reading them buys nothing. The name test is
# world knowledge, not the parser's; the parser's own test is the table
# heading, which stays out of here. A page that names only counties keeps its
# candidacy for CARRY_PAGES pages after one that named the program, which is
# how a table's continuation pages (South Carolina's second page, Missouri's
# and Michigan's two- and three-page tables) stay in without the heading.
PROGRAM = re.compile(r"SNAP|Food Assistance|\bFAP\b|Food Stamp|Supplemental Nutrition|Nutrition Assistance", re.I)
CARRY_PAGES = 2
MEASURES = ("households", "persons", "benefits_usd", "persons_adults", "persons_children", "applications")
BENEFITS_TOLERANCE = 1  # dollars; each side rounds cents on its own
RESULT_TYPES = ("succeeded", "errored", "unparsed", "expired", "canceled")
CLASSES = ("agree", "disagree", "parser_null", "model_null", "parser_only", "model_only", "model_conflict")
VERDICTS = ("parser_confirmed", "model_confirmed", "unresolved")

# A parser measure that is one of the schema's under another name. Missouri's
# Table 8 prints RECEIVED, APPROVED, REJECTED ...; the read's `applications`
# is applications received.
MEASURE_ALIASES = {"mo": {"applications_received": "applications"}}


class DoubleReadError(ValueError):
    pass


@dataclass(frozen=True)
class Hint:
    """What the model is told about one source, pages the county-name test misses, and a word
    for the program that PROGRAM does not know.

    `text` is about which table and which columns are wanted, never about values."""

    text: str
    page: re.Pattern | None = None
    program: re.Pattern | None = None


PAGE_HINTS: dict[str, Hint] = {
    "mo": Hint(
        "In Missouri's Monthly Management Report, Table 9, SNAP Participation, is the one wanted (households, "
        "persons, total benefits issued); Table 8, SNAP Applications, holds applications (its RECEIVED column); "
        "Table 10, SNAP Persons, holds the children column; the Temporary Assistance and MO HealthNet tables are not SNAP."
    ),
    "mi": Hint(
        "Michigan's Green Book calls SNAP the Food Assistance Program (FAP), and only Table 24, Food Assistance "
        "Program (FAP): Cases, Recipients and Payments, is wanted (Cases are households, Recipients persons, Adult "
        "and Child Recipients persons_adults and persons_children, Payments benefits_usd); every other table, "
        "including those that combine FAP with other programs, is table_found false."
    ),
    # A county report names one county, so its SNAP page never has five county
    # names. The label is the SNAP table's own row (parse/in_.py, ROWS);
    # "Number of recipients" alone also begins two TANF rows.
    "in": Hint(
        "Indiana's report covers one county or the whole state, named after Location at the top of the page; its "
        "SNAP table has one row per measure and one column per month (the report month, the prior month and the "
        "same month a year earlier), so unit is the Location as printed and each measure in each month column is "
        "one row: Total issuance is benefits_usd, Number of households receiving SNAP benefits households, Number "
        "of recipients persons and Number of Applications applications.",
        re.compile(r"Number of households receiving SNAP benefits"),
    ),
    "nj": Hint(
        "New Jersey's Table 7, SNAP participating households, persons, adults and children by county, is the one "
        "wanted: its TOTAL households column is households (not the WFNJ/TANF or other low income columns), its "
        "TOTAL persons column persons, and Adults and Children persons_adults and persons_children; the Age 60+ "
        "and disability columns are not rows."
    ),
    "az": Hint(
        "In Arizona's bulletin the page titled '<Month> <Year> SNAP Detail' is the one wanted, with Households, "
        "Persons, Adults, Children and $Issuance as its measures; the region label printed before some county "
        "names is not part of the county's name."
    ),
    "oh": Hint(
        "In Ohio's Caseload Summary the SNAP county table (first column Issuance County) is the one wanted, with "
        "Households as households, Active Members as persons, Adults as persons_adults and Children as "
        "persons_children; the Ohio Works First (OWF) table is cash assistance, not SNAP."
    ),
    "sc": Hint(
        "In South Carolina's table the first three columns (households, persons, benefits) are the month named in "
        "the title, and the fiscal-year-to-date columns after them are not rows."
    ),
    "ms": Hint(
        "In Mississippi's FS300A report CASES are households, INDIVIDUALS persons and ISSUANCES dollars, and each "
        "office line begins with its office code, which is part of the printed label."
    ),
    # Hawaii has five counties and a branch row names none, so the page hint finds the month
    # pages: the month in brackets with no year, under the fiscal year's title. Only a page
    # titled "SFY nnnn SUMMARY" is admitted, since the read needs the year and SFY 2020's
    # file prints a temporary file name in its place (parse/hi.py takes the year from the
    # file's name). The pages name the program only as "FSP MONTHLY SUMMARY".
    "hi": Hint(
        "Hawaii's summary prints three tables for the month in brackets under the title: NUMBER OF PERSONS is "
        "persons, NUMBER OF HOUSEHOLDS households and COUPON ISSUANCE benefits_usd, each in its TOTAL column (the "
        "TANF, TAONF, GA, SSI, ABD and NPA columns are categories and are not rows). The title names the state "
        "fiscal year, which runs July to June: SFY 2023's July is 2022-07 and its June 2023-06. Write each unit's "
        "name out: OB is Oahu Branch, HB Hawaii Branch, KB Kauai Branch, MB Maui Branch and STATE is STATE; the "
        "Maui, Molokai and Lanai rows are islands within MB and are not rows.",
        re.compile(r"^SFY \d{4} SUMMARY\s*\n\((?:JUL|AUG|SEP|OCT|NOV|DEC|JAN|FEB|MAR|APR|MAY|JUN)\)\s*\nNUMBER OF PERSONS", re.M),
        re.compile(r"\bFSP\b"),
    ),
    "ks": Hint(
        "In Kansas's Caseload Detail Report each month's county table prints three column groups, Temporary "
        "Assistance for Needy Families (TANF), Food Assistance (SNAP) and Child Care Assistance (CC); only the Food "
        "Assistance (SNAP) group is wanted, its Households, Adults, Children and Total Persons as households, "
        "persons_adults, persons_children and persons. The DCF Mgmt Region printed after each county name is not "
        "part of the name. Of the region table after it, only the STATE TOTALS row is a row; the region charts' "
        "tables and the Monthly Averages tables are not rows."
    ),
    "la": Hint(
        "In Louisiana's reports, where SNAP, LACAP and TOTAL columns are printed the TOTAL is the measure (TOTAL HH "
        "is households, total applications received is applications); RECIPIENTS is persons, BENEFITS is "
        "benefits_usd (not BENEFITS-REINSTATED or BENEFITS-MINUS-REINSTATED), CHILDREN (UNDER AGE 18) is "
        "persons_children and ADULTS persons_adults; certifications and rejections are not rows."
    ),
    # Vermont's page names its 14 counties, so the county-name test admits it, and calls the
    # program only by the state's own name for it, 3SquaresVT, never SNAP or Food Assistance.
    "vt": Hint(
        "Vermont's report is titled 3SquaresVT, Vermont's name for SNAP. Its one table prints Households as "
        "households, Recipients as persons, Children Under 18 as persons_children and Monthly Allotments as "
        "benefits_usd; the Allotments Percentage column is not a measure. UNKNOWN COUNTY and State Total are rows.",
        program=re.compile(r"3SquaresVT"),
    ),
}

READ_SYSTEM = (
    "You transcribe statistical tables from US government PDF reports into JSON, exactly as printed. "
    "You never compute, infer, correct or sum a number."
)

READ_INSTRUCTION = """\
This is one page of a US state's monthly report on SNAP, the Supplemental Nutrition Assistance Program (food assistance; some states call it the Food Assistance Program or food stamps).

Decide whether the page holds a SNAP table with one row per county, parish, office or district whose columns give, for one or more months, any of these measures:
- households: SNAP cases or households
- persons: SNAP recipients, persons, individuals or participants, all ages together
- persons_adults: adult recipients
- persons_children: child recipients
- applications: SNAP applications received in the month (not approvals, rejections or applications processed)
- benefits_usd: SNAP benefit dollars issued or paid (issuance, payments, benefits)

A page that covers a single unit, one county or office or the whole state, counts too when its SNAP table gives these measures as rows rather than columns: the unit is then the one the page names, and every measure in every month column is one row of your answer.

If it does, set table_found to true and emit one row for every row of the table and every one of those measures the table prints, including any statewide or total row under the name printed.
- unit is the row label exactly as printed, codes and all.
- month is the benefit month (YYYY-MM) that the column heading or the page heading names. If the table prints several month columns, each month's value is its own row.
- value is the printed number as an integer, without thousands separators or a dollar sign. Dollars printed with cents are rounded half up to whole dollars (1,234.50 becomes 1235).
- A blank, suppressed, asterisk or dash cell is null.
- Never compute, infer, correct or sum a value; emit only what is printed.
- Averages, per-case or per-person figures, ratios, percentages, year-over-year or month-over-month changes and fiscal-year-to-date figures are not rows.
- Columns for other programs (cash assistance, TANF, Medicaid, child care) are not rows, even when the same table prints SNAP columns beside them.

If the page holds no such table, set table_found to false and leave rows empty.

notes: one short sentence naming the table (its number or title) and anything that made the page hard to read, or an empty string."""

READ_SCHEMA = {
    "type": "object",
    "properties": {
        "table_found": {"type": "boolean"},
        "rows": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "unit": {"type": "string"},
                    "month": {"type": "string"},
                    "measure": {"type": "string", "enum": list(MEASURES)},
                    "value": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
                },
                "required": ["unit", "month", "measure", "value"],
                "additionalProperties": False,
            },
        },
        "notes": {"type": "string"},
    },
    "required": ["table_found", "rows", "notes"],
    "additionalProperties": False,
}

MEASURE_WORDS = {
    "households": "SNAP cases or households",
    "persons": "SNAP recipients or persons (all ages together)",
    "benefits_usd": "SNAP benefit dollars issued (issuance, payments or benefits)",
    "persons_adults": "adult SNAP recipients",
    "persons_children": "child SNAP recipients",
    "applications": "SNAP applications received",
}

ADJUDICATE_INSTRUCTION = """\
This is one page of a US state's monthly report on SNAP, the Supplemental Nutrition Assistance Program (food assistance).

Read one cell, fresh: the row labeled "{unit}" (printed that way or very nearly so), the column giving {measure_words}, for the benefit month {month_words}.
- value is the printed number as an integer, without thousands separators or a dollar sign. Dollars printed with cents are rounded half up to whole dollars (1,234.50 becomes 1235).
- A blank, suppressed, asterisk or dash cell is null.
- Never compute, infer, correct or sum a value; report only what is printed.
- If the page has no such row, no such column or no such month, set found to false and value to null.

notes: one short sentence saying where on the page the cell is (table, row, column), or why it is not there."""

ADJUDICATE_SCHEMA = {
    "type": "object",
    "properties": {
        "found": {"type": "boolean"},
        "value": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "notes": {"type": "string"},
    },
    "required": ["found", "value", "notes"],
    "additionalProperties": False,
}

MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


# ---------------------------------------------------------------- sources


@dataclass(frozen=True)
class SourceFile:
    source_id: str
    raw_sha256: str
    path: str  # repo-relative, from the fetch log


def pdf_files(source_ids: Iterable[str], *, interim_dir: Path = INTERIM_DIR, raw_dir: Path = RAW_DIR) -> tuple[list[SourceFile], list[str]]:
    """The archived PDFs each source's interim rows came from, and the sources with no interim file.

    The files are found from data, not listed: every distinct raw_sha256 in
    data/interim/<source_id>.parquet, looked up in the fetch log. A source whose
    rows come from spreadsheets yields no PDFs and drops out."""
    log = read_log(raw_dir / "fetch_log.jsonl")
    path_of: dict[str, str] = {}
    for rec in log:
        if rec.path and rec.sha256 not in path_of:
            path_of[rec.sha256] = rec.path
    files, missing = [], []
    for sid in source_ids:
        p = interim_dir / f"{sid}.parquet"
        if not p.exists():
            missing.append(sid)
            continue
        shas = pl.read_parquet(p, columns=["raw_sha256"])["raw_sha256"].drop_nulls().unique().sort().to_list()
        for sha in shas:
            if sha not in path_of:
                raise DoubleReadError(f"{sid}: raw_sha256 {sha} is in {p.name} but not in the fetch log")
            if path_of[sha].lower().endswith(".pdf"):
                files.append(SourceFile(sid, sha, path_of[sha]))
    return files, missing


# ---------------------------------------------------------------- pages


def iter_pages(data: bytes) -> Iterator[tuple[int, bytes, str]]:
    """(1-based page number, the page as a one-page PDF, its text) for every page.

    pypdfium2 reads the text layer in milliseconds; pdfplumber takes about 19
    seconds to lay out a Green Book."""
    doc = pdfium.PdfDocument(data)
    try:
        n = len(doc)
        for i in range(n):
            page = doc[i]
            textpage = page.get_textpage()
            try:
                text = textpage.get_text_range()
            finally:
                textpage.close()
                page.close()
            one = pdfium.PdfDocument.new()
            try:
                one.import_pages(doc, [i])
                buf = io.BytesIO()
                one.save(buf)
            finally:
                one.close()
            yield i + 1, buf.getvalue(), text
    finally:
        doc.close()


def page_count(data: bytes) -> int:
    doc = pdfium.PdfDocument(data)
    try:
        return len(doc)
    finally:
        doc.close()


def page_pdf(data: bytes, page: int) -> bytes:
    """One page (1-based) of a PDF as a PDF of its own."""
    doc = pdfium.PdfDocument(data)
    try:
        if not 1 <= page <= len(doc):
            raise DoubleReadError(f"page {page} of a {len(doc)}-page PDF")
        one = pdfium.PdfDocument.new()
        try:
            one.import_pages(doc, [page - 1])
            buf = io.BytesIO()
            one.save(buf)
        finally:
            one.close()
        return buf.getvalue()
    finally:
        doc.close()


# Census COUNTYNAME suffixes: "Adair County", "Acadia Parish", "St. Louis city".
_COUNTY_SUFFIX = re.compile(r"\s+(County|Parish|city|City and Borough|Borough|Census Area|Municipality|Planning Region)$")


def _plain(text: str) -> str:
    """Upper case, every run of non-alphanumerics one space: the form names are matched in."""
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", text.upper()).split())


def county_names(state_fips: str, path: Path | None = None) -> frozenset[str]:
    """The state's Census county names without their suffix, in matching form ("ST LOUIS", "LA PAZ")."""
    from snap_panel.crosswalk.counties import load_counties

    names = frozenset(_plain(_COUNTY_SUFFIX.sub("", c.name)) for c in load_counties(path) if c.state_fips == state_fips)
    if not names:
        raise DoubleReadError(f"no Census counties for state {state_fips}")
    return names


def county_pattern(names: Iterable[str]) -> re.Pattern:
    alternatives = sorted(names, key=lambda n: (-len(n), n))  # longest first, so "ST LOUIS CITY" is not read as "ST LOUIS"
    return re.compile(r"\b(?:" + "|".join(re.escape(n) for n in alternatives) + r")\b")


def classify_page(text: str, counties: re.Pattern, hint: Hint | None = None) -> tuple[bool, str]:
    """(county page, reason). A county page names at least MIN_COUNTY_NAMES distinct counties, or matches the source's page hint.

    A county page is a candidate only when it, or a page it continues, names the program: `carry_candidacy`."""
    found = len(set(counties.findall(_plain(text))))
    if found >= MIN_COUNTY_NAMES:
        return True, f"{found} county names"
    if hint is not None and hint.page is not None and hint.page.search(text):
        return True, f"page hint /{hint.page.pattern}/"
    return False, f"{found} county names"


def carry_candidacy(pages: list[tuple[bool, bool]], carry: int = CARRY_PAGES) -> list[tuple[bool, str]]:
    """(candidate, why) for each (county page, names the program) in file order.

    A county page that names the program is a candidate, and so are the next
    `carry` county pages after it in an unbroken run; a page that is not a
    county page ends the run. A county page that names no program and
    continues none is not a candidate."""
    out, left = [], 0
    for county, program in pages:
        if not county:
            left = 0
            out.append((False, ""))
        elif program:
            left = carry
            out.append((True, "names the program"))
        elif left > 0:
            left -= 1
            out.append((True, "continues a page that names it"))
        else:
            out.append((False, "no program name"))
    return out


# ---------------------------------------------------------------- manifest


@dataclass(frozen=True)
class ManifestEntry:
    source_id: str
    raw_sha256: str
    path: str
    page: int  # 1-based
    n_pages: int
    candidate: bool
    reason: str
    page_bytes: int
    custom_id: str


def custom_id(source_id: str, raw_sha256: str, page: int) -> str:
    """`<source_id>-<sha256[:16]>-p<page>`.

    Hyphens rather than colons: the Batch API's custom_id takes letters,
    digits, `_` and `-`, at most 64 of them."""
    return f"{source_id}-{raw_sha256[:16]}-p{page}"


def manifest_entries(f: SourceFile, data: bytes, counties: re.Pattern, hint: Hint | None) -> Iterator[tuple[ManifestEntry, bytes]]:
    n = page_count(data)
    pages = list(iter_pages(data))
    classes = [classify_page(text, counties, hint) for _, _, text in pages]
    def names_program(text: str) -> bool:
        return PROGRAM.search(text) is not None or (hint is not None and hint.program is not None and hint.program.search(text) is not None)

    carried = carry_candidacy([(county, names_program(text)) for (county, _), (_, _, text) in zip(classes, pages)])
    for (page, one, _), (county, reason), (candidate, why) in zip(pages, classes, carried):
        if county:
            reason = f"{reason}, {why}"
        yield ManifestEntry(f.source_id, f.raw_sha256, f.path, page, n, candidate, reason, len(one), custom_id(f.source_id, f.raw_sha256, page)), one


def write_jsonl(path: Path, records: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, sort_keys=False) + "\n")
    tmp.replace(path)


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_manifest(path: Path, entries: Iterable[ManifestEntry], *, replacing: Iterable[str] = ()) -> list[ManifestEntry]:
    """Write the manifest: these entries, plus any already there for sources not in `replacing`."""
    replacing = set(replacing)
    kept = [e for e in load_manifest(path) if e.source_id not in replacing]
    out = sorted([*kept, *entries], key=lambda e: (e.source_id, e.path, e.page))
    ids = [e.custom_id for e in out]
    if len(ids) != len(set(ids)):
        raise DoubleReadError("two manifest pages share a custom_id")
    write_jsonl(path, (asdict(e) for e in out))
    return out


def load_manifest(path: Path) -> list[ManifestEntry]:
    return [ManifestEntry(**r) for r in read_jsonl(path)]


# ---------------------------------------------------------------- requests


def _document(page_bytes: bytes) -> dict:
    return {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(page_bytes).decode("ascii")}}


def read_params(source_id: str, page_bytes: bytes) -> dict:
    """Messages API parameters for one page's read: the page, the instruction, the source's hint. No parser value."""
    hint = PAGE_HINTS.get(source_id)
    text = READ_INSTRUCTION + (f"\n\nAbout this source: {hint.text}" if hint else "")
    return {
        "model": READ_MODEL,
        "max_tokens": MAX_TOKENS,
        "system": READ_SYSTEM,
        "messages": [{"role": "user", "content": [_document(page_bytes), {"type": "text", "text": text}]}],
        "output_config": {"format": {"type": "json_schema", "schema": READ_SCHEMA}},
    }


def read_request(entry: ManifestEntry, page_bytes: bytes, request_id: str | None = None) -> dict:
    """`request_id` is the id a retry is sent under (`retry_ids`); a first read goes under the page's own."""
    return {"custom_id": request_id or entry.custom_id, "params": read_params(entry.source_id, page_bytes)}


def month_words(month: str) -> str:
    y, m = month.split("-")
    return f"{MONTH_NAMES[int(m) - 1]} {y}"


def adjudicate_params(source_id: str, page_bytes: bytes, *, unit: str, month: str, measure: str) -> dict:
    """One cell to read fresh: the unit, month and measure are named, neither earlier reading is shown."""
    hint = PAGE_HINTS.get(source_id)
    text = ADJUDICATE_INSTRUCTION.format(unit=unit, measure_words=MEASURE_WORDS[measure], month_words=month_words(month))
    if hint:
        text += f"\n\nAbout this source: {hint.text}"
    return {
        "model": ADJUDICATE_MODEL,
        "max_tokens": MAX_TOKENS,
        "system": READ_SYSTEM,
        "messages": [{"role": "user", "content": [_document(page_bytes), {"type": "text", "text": text}]}],
        "output_config": {"format": {"type": "json_schema", "schema": ADJUDICATE_SCHEMA}},
    }


def request_bytes(request: dict) -> int:
    return len(json.dumps(request).encode("utf-8"))


def chunk_requests(requests: Iterable[dict], *, max_bytes: int = MAX_BATCH_BYTES, max_count: int = MAX_BATCH_REQUESTS) -> Iterator[list[dict]]:
    """Group requests, in order, into batches under both limits. Lazy, so only one batch is in memory."""
    chunk: list[dict] = []
    size = 0
    for r in requests:
        n = request_bytes(r)
        if n > max_bytes:
            raise DoubleReadError(f"{r['custom_id']}: one request is {n} bytes, over the {max_bytes}-byte batch limit")
        if chunk and (size + n > max_bytes or len(chunk) >= max_count):
            yield chunk
            chunk, size = [], 0
        chunk.append(r)
        size += n
    if chunk:
        yield chunk


def batch_record(batch_id: str, created_at: str, model: str, custom_ids: list[str], purpose: str) -> dict:
    """One line of batches.jsonl. `custom_ids` lists every request, so a later submit can skip what was sent."""
    if purpose not in ("read", "adjudicate"):
        raise DoubleReadError(f"unknown batch purpose {purpose!r}")
    return {
        "batch_id": batch_id,
        "created_at": created_at,
        "model": model,
        "n_requests": len(custom_ids),
        "custom_ids_first": custom_ids[0],
        "custom_ids_last": custom_ids[-1],
        "purpose": purpose,
        "custom_ids": custom_ids,
    }


def submitted_ids(batches: list[dict], purpose: str) -> set[str]:
    return {cid for b in batches if b["purpose"] == purpose for cid in b["custom_ids"]}


# A request that came back this way was never answered and is not billed, so its page is unread.
# `unparsed` is left out: the model did answer, and the answer was billed.
RETRY_TYPES = ("errored", "expired", "canceled")
_RETRY = re.compile(r"-r(\d+)$")


def page_id(custom_id: str) -> str:
    """The manifest's id for the page a read request was about: a retry's id without its `-r<n>`."""
    return _RETRY.sub("", custom_id)


def retry_ids(batches: list[dict], results: dict[str, str]) -> dict[str, str]:
    """Page id -> the id to resend it under, for each page whose newest read request came back unanswered.

    `results` is request id -> result type, for the batches whose results are on disk. A page whose
    newest request has no result yet is not a failure. The first request counts as attempt 1, so the
    first retry is `-r2`; every id in batches.jsonl stays unique."""
    newest: dict[str, str] = {}
    for b in batches:  # in the order they were sent
        if b["purpose"] == "read":
            newest.update({page_id(cid): cid for cid in b["custom_ids"]})
    out = {}
    for page, cid in newest.items():
        if results.get(cid) in RETRY_TYPES:
            m = _RETRY.search(cid)
            out[page] = f"{page}-r{int(m.group(1)) + 1 if m else 2}"
    return out


# ---------------------------------------------------------------- estimate


def batch_cost(model: str, input_tokens: float, output_tokens: float) -> float:
    p = PRICES[model]
    return BATCH_DISCOUNT * (input_tokens * p["input"] + output_tokens * p["output"]) / 1_000_000


@dataclass(frozen=True)
class EstimateRow:
    source_id: str
    requests: int
    input_per_request: float
    counted: bool  # input_per_request came from count_tokens, not ASSUMED_INPUT_TOKENS
    input_tokens: float
    output_tokens: float
    usd: float


def estimate(requests_by_source: dict[str, int], model: str, counted_input: dict[str, float] | None = None) -> list[EstimateRow]:
    """Batch-price estimate per source: requests x (counted or assumed input) and x assumed output."""
    counted_input = counted_input or {}
    out = []
    for sid, n in sorted(requests_by_source.items()):
        per = counted_input.get(sid)
        counted = per is not None
        per = per if counted else ASSUMED_INPUT_TOKENS
        tin, tout = n * per, n * ASSUMED_OUTPUT_TOKENS[model]
        out.append(EstimateRow(sid, n, per, counted, tin, tout, batch_cost(model, tin, tout)))
    return out


def format_estimate(rows: list[EstimateRow], model: str) -> str:
    lines = [f"estimate at batch prices for {model} (PRICES dated 2026-10-14; output assumed {ASSUMED_OUTPUT_TOKENS[model]:,} tokens a request):"]
    lines.append(f"  {'source':8} {'requests':>9} {'in/request':>11} {'input tok':>12} {'output tok':>12} {'USD':>9}")
    for r in rows:
        mark = "" if r.counted else " (assumed)"
        lines.append(f"  {r.source_id:8} {r.requests:>9,} {r.input_per_request:>11,.0f} {r.input_tokens:>12,.0f} {r.output_tokens:>12,.0f} {r.usd:>9.2f}{mark}")
    tin = sum(r.input_tokens for r in rows)
    tout = sum(r.output_tokens for r in rows)
    lines.append(f"  {'total':8} {sum(r.requests for r in rows):>9,} {'':>11} {tin:>12,.0f} {tout:>12,.0f} {sum(r.usd for r in rows):>9.2f}")
    if any(not r.counted for r in rows):
        lines.append(f"  (assumed) = no count_tokens: {ASSUMED_INPUT_TOKENS:,} input tokens a page assumed")
    return "\n".join(lines)


# ---------------------------------------------------------------- results


READS_SCHEMA = {
    "custom_id": pl.Utf8,
    "source_id": pl.Utf8,
    "raw_sha256": pl.Utf8,
    "page": pl.Int64,
    "unit": pl.Utf8,
    "unit_norm": pl.Utf8,
    "month": pl.Utf8,
    "measure": pl.Utf8,
    "value": pl.Int64,
    "model": pl.Utf8,
    "result_type": pl.Utf8,
    "notes": pl.Utf8,
}


def message_text(message: dict) -> str:
    """The text of a message's text blocks; thinking blocks are skipped."""
    return "".join(b.get("text", "") for b in message.get("content", []) if b.get("type") == "text")


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def parse_read_text(text: str) -> dict:
    """The model's JSON, checked against READ_SCHEMA by hand. Anything off raises; nothing is repaired."""
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        raise DoubleReadError(f"not JSON: {e}") from None
    if not isinstance(obj, dict) or set(obj) != {"table_found", "rows", "notes"}:
        raise DoubleReadError(f"keys {sorted(obj) if isinstance(obj, dict) else type(obj).__name__}")
    if not isinstance(obj["table_found"], bool) or not isinstance(obj["rows"], list) or not isinstance(obj["notes"], str):
        raise DoubleReadError("table_found, rows or notes has the wrong type")
    if not obj["table_found"] and obj["rows"]:
        raise DoubleReadError("rows with table_found false")
    for i, r in enumerate(obj["rows"]):
        if not isinstance(r, dict) or set(r) != {"unit", "month", "measure", "value"}:
            raise DoubleReadError(f"row {i}: keys")
        if not isinstance(r["unit"], str) or not r["unit"].strip():
            raise DoubleReadError(f"row {i}: unit")
        if not isinstance(r["month"], str) or not _MONTH.match(r["month"]):
            raise DoubleReadError(f"row {i}: month {r['month']!r}")
        if r["measure"] not in MEASURES:
            raise DoubleReadError(f"row {i}: measure {r['measure']!r}")
        if r["value"] is not None and not _is_int(r["value"]):
            raise DoubleReadError(f"row {i}: value {r['value']!r}")
    return obj


def read_rows(line: dict, entry: ManifestEntry, model: str) -> list[dict]:
    """reads.parquet rows for one raw batch result line.

    A page with no table, and any result that is not a usable read, is one row
    with no unit, so every page sent has a row and its result type is counted."""
    base = {"custom_id": entry.custom_id, "source_id": entry.source_id, "raw_sha256": entry.raw_sha256, "page": entry.page, "model": model}
    empty = {"unit": None, "unit_norm": None, "month": None, "measure": None, "value": None}
    result = line.get("result", {})
    rtype = result.get("type")
    if rtype == "errored":
        err = result.get("error", {})
        err = err.get("error", err)  # the error object nests its own {type, message}
        return [{**base, **empty, "result_type": "errored", "notes": f"{err.get('type')}: {err.get('message')}"}]
    if rtype in ("expired", "canceled"):
        return [{**base, **empty, "result_type": rtype, "notes": ""}]
    if rtype != "succeeded":
        raise DoubleReadError(f"{entry.custom_id}: unknown result type {rtype!r}")
    msg = result.get("message", {})
    stop = msg.get("stop_reason")
    if stop not in ("end_turn", "stop_sequence"):
        return [{**base, **empty, "result_type": "unparsed", "notes": f"stop_reason {stop}"}]
    try:
        obj = parse_read_text(message_text(msg))
    except DoubleReadError as e:
        return [{**base, **empty, "result_type": "unparsed", "notes": str(e)}]
    if not obj["rows"]:
        return [{**base, **empty, "result_type": "succeeded", "notes": obj["notes"]}]
    return [
        {**base, "unit": r["unit"], "unit_norm": unit_norm(r["unit"]), "month": r["month"], "measure": r["measure"], "value": r["value"], "result_type": "succeeded", "notes": obj["notes"]}
        for r in obj["rows"]
    ]


def reads_frame(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=READS_SCHEMA)


# ---------------------------------------------------------------- unit names

_UNIT_DROP = frozenset({"COUNTY", "PARISH", "DHS"})


def unit_norm(name: str) -> str:
    """The comparison key for a unit name, the same function for the parser's name and the model's.

    Upper case; anything after a `+` dropped (Mississippi's sub-office codes,
    "HINDS COUNTY DHS 250+251+252"); split into letters-and-digits runs, so
    punctuation goes ("St. Clair", "x-Unassigned"); leading and trailing
    numeric runs dropped (Mississippi's office codes, "10 ADAMS COUNTY DHS");
    SAINT as ST; the words COUNTY, PARISH and DHS dropped; the rest joined
    with no space, so "Grand Total" meets Arizona's "GrandTotal" and "DE
    KALB" meets "DeKalb". CITY is kept: "ST LOUIS CITY" and "ST LOUIS
    COUNTY" are two units, and stay two keys."""
    tokens = re.findall(r"[A-Z0-9]+", name.upper().split("+")[0])
    while tokens and tokens[0].isdigit():
        tokens.pop(0)
    while tokens and tokens[-1].isdigit():
        tokens.pop()
    tokens = ["ST" if t == "SAINT" else t for t in tokens]
    return "".join(t for t in tokens if t not in _UNIT_DROP)


# ---------------------------------------------------------------- diff

KEY = ["source_id", "raw_sha256", "month", "measure", "unit_norm"]

# source -> unit name -> the rows the page prints that the parser adds into that unit, flagged
# `derived` (Ohio's Def/Paulding from September 2026, parse/oh.py). The reads' member rows are
# added the same way before the comparison, so the sum is checked like any printed cell.
SUMMED_UNITS: dict[str, dict[str, tuple[str, ...]]] = {"oh": {u: OH_COMBINED_UNITS[u] for u in OH_SPLIT_FROM}}


def parser_cells(interim: pl.DataFrame, source_id: str, shas: Iterable[str]) -> pl.DataFrame:
    """The parser's rows for these files, in the schema's measures, keyed like the reads.

    State-total rows stay in: the model reads the total row too. A measure the parser
    built from others (flag `derived`, Missouri's persons_adults) is left out: no
    page prints it, so there is nothing for the model to have read. A unit built by
    adding rows the page does print (SUMMED_UNITS) stays in, and `sum_member_reads`
    builds the model's side of it."""
    aliases = MEASURE_ALIASES.get(source_id, {})
    summed = list(SUMMED_UNITS.get(source_id, {}))
    df = (
        interim.filter(pl.col("raw_sha256").is_in(list(shas)))
        .filter((~pl.col("flags").list.contains("derived") | pl.col("source_unit_name").is_in(summed)) if "flags" in interim.columns else pl.lit(True))
        .with_columns(pl.col("measure").replace(aliases))
        .filter(pl.col("measure").is_in(MEASURES))
        .select(
            pl.lit(source_id).alias("source_id"),
            "raw_sha256",
            "month",
            "measure",
            pl.col("source_unit_name").map_elements(unit_norm, return_dtype=pl.Utf8).alias("unit_norm"),
            pl.col("source_unit_name").alias("parser_unit"),
            pl.col("value").alias("parser_value"),
        )
    )
    dup = df.filter(df.select(KEY).is_duplicated())
    if dup.height:
        raise DoubleReadError(f"{source_id}: two parser rows share a key, e.g. {dup.select('parser_unit', *KEY).head(2).rows()}")
    return df


def values_agree(measure: str, a: int, b: int) -> bool:
    if measure == "benefits_usd":
        return abs(a - b) <= BENEFITS_TOLERANCE
    return a == b


def sum_member_reads(reads: pl.DataFrame) -> pl.DataFrame:
    """The reads, with the member rows of a summed unit (SUMMED_UNITS) turned into reads of that unit.

    In a file, month and measure where the model read every member once, or more than once with
    one value, and did not read the unit itself, each member row becomes a row of the unit holding
    the members' sum (null when a member is null), on the page it was read from. Anywhere else the
    rows are left as read, so a missing or conflicting member shows as parser_only and model_only."""
    group = ["source_id", "raw_sha256", "month", "measure"]
    for sid, units in SUMMED_UNITS.items():
        for unit, members in units.items():
            norm, member_norms = unit_norm(unit), [unit_norm(m) for m in members]
            ok = reads.filter((pl.col("source_id") == sid) & (pl.col("result_type") == "succeeded"))
            unit_read = ok.filter(pl.col("unit_norm") == norm).select(group).unique()
            per_member = ok.filter(pl.col("unit_norm").is_in(member_norms)).group_by(*group, "unit_norm").agg(
                pl.col("value").n_unique().alias("n"), pl.col("value").first().alias("v")
            )
            sums = (
                per_member.group_by(group)
                .agg(
                    pl.len().alias("members"),
                    pl.col("n").max().alias("n"),
                    pl.when(pl.col("v").null_count() > 0).then(None).otherwise(pl.col("v").sum()).alias("_sum"),
                )
                .filter((pl.col("members") == len(members)) & (pl.col("n") == 1))
                .join(unit_read, on=group, how="anti")
                .select(*group, "_sum", pl.lit(True).alias("_summed"))
            )
            if sums.is_empty():
                continue
            is_member = pl.col("_summed").fill_null(False) & pl.col("unit_norm").is_in(member_norms) & (pl.col("result_type") == "succeeded")
            reads = (
                reads.join(sums, on=group, how="left")
                .with_columns(
                    pl.when(is_member).then(pl.lit(" + ".join(members))).otherwise(pl.col("unit")).alias("unit"),
                    pl.when(is_member).then(pl.col("_sum")).otherwise(pl.col("value")).alias("value"),
                    pl.when(is_member).then(pl.lit(norm)).otherwise(pl.col("unit_norm")).alias("unit_norm"),
                )
                .drop("_sum", "_summed")
            )
    return reads


def model_cells(reads: pl.DataFrame) -> pl.DataFrame:
    """One row per key from the reads. A key read more than once (Michigan prints Entire State twice) keeps
    its value when every read agrees, and is model_conflict when they do not."""
    ok = reads.filter((pl.col("result_type") == "succeeded") & pl.col("unit").is_not_null())
    return ok.group_by(KEY).agg(
        pl.col("unit").first().alias("model_unit"),
        pl.col("value").unique(maintain_order=True).alias("model_values"),
        pl.col("custom_id").unique(maintain_order=True).alias("custom_ids"),
    ).with_columns(
        pl.when(pl.col("model_values").list.len() == 1).then(pl.col("model_values").list.first()).otherwise(None).alias("model_value"),
        (pl.col("model_values").list.len() > 1).alias("conflict"),
    )


def classify(measure: str, parser_side: bool, model_side: bool, conflict: bool, p: int | None, m: int | None) -> str:
    """A key the parser does not have is model_only however often the model read it: Arizona prints a `Total`
    under each region, four values under one label, and there is no parser value for them to contradict."""
    if not model_side:
        return "parser_only"
    if not parser_side:
        return "model_only"
    if conflict:
        return "model_conflict"
    if p is None and m is None:
        return "agree"
    if p is None:
        return "parser_null"
    if m is None:
        return "model_null"
    return "agree" if values_agree(measure, p, m) else "disagree"


def diff(reads: pl.DataFrame, parser: pl.DataFrame) -> pl.DataFrame:
    """Every key either side has, which sides have it, and its class (CLASSES)."""
    model = model_cells(sum_member_reads(reads)).with_columns(pl.lit(True).alias("in_model"))
    parser = parser.with_columns(pl.lit(True).alias("in_parser"))
    j = parser.join(model, on=KEY, how="full", coalesce=True).with_columns(
        pl.col("in_parser").fill_null(False), pl.col("in_model").fill_null(False), pl.col("conflict").fill_null(False)
    )
    classes = [
        classify(r["measure"], r["in_parser"], r["in_model"], r["conflict"], r["parser_value"], r["model_value"])
        for r in j.select("measure", "in_parser", "in_model", "conflict", "parser_value", "model_value").iter_rows(named=True)
    ]
    return (
        j.with_columns(pl.Series("class", classes, dtype=pl.Utf8))
        .select(*KEY, "parser_unit", "model_unit", "parser_value", "model_value", "model_values", "custom_ids", "in_parser", "in_model", "class")
        .sort(KEY)
    )


def summarize(d: pl.DataFrame) -> pl.DataFrame:
    """Per source and measure: parser cells, matched (keys both sides have), a count per class, and agree / (agree + disagree)."""
    counts = d.group_by("source_id", "measure").agg(
        pl.col("in_parser").sum().alias("parser_cells"),
        (pl.col("in_parser") & pl.col("in_model")).sum().alias("matched"),
        *[(pl.col("class") == c).sum().alias(c) for c in CLASSES],
    )
    counts = counts.with_columns(
        pl.when((pl.col("agree") + pl.col("disagree")) > 0)
        .then(pl.col("agree") / (pl.col("agree") + pl.col("disagree")))
        .otherwise(None)
        .alias("agreement_rate")
    )
    order = {m: i for i, m in enumerate(MEASURES)}
    return counts.with_columns(pl.col("measure").replace_strict(order, return_dtype=pl.Int64).alias("_o")).sort("source_id", "_o").drop("_o")


def _rate(r: float | None) -> str:
    return "-" if r is None else f"{100 * r:.2f}%"


def summary_markdown(s: pl.DataFrame, reads: pl.DataFrame) -> str:
    cols = ["measure", "parser cells", "matched", *CLASSES, "agreement"]
    lines = [
        "# Double read: parser against an independent model read",
        "",
        "Generated by `snap-panel validate double-read diff`; `docs/validation/double-read.md` says how to read it.",
        "Agreement is agree / (agree + disagree): cells both sides read with a value.",
    ]
    for sid in s["source_id"].unique().sort().to_list():
        part = s.filter(pl.col("source_id") == sid)
        rr = reads.filter(pl.col("source_id") == sid)
        by_type = rr.group_by("custom_id").agg(pl.col("result_type").first()).group_by("result_type").len()
        pages = ", ".join(f"{n} {t}" for t, n in sorted(by_type.iter_rows()))
        lines += ["", f"## {sid}", "", f"Pages read: {pages}.", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for r in part.iter_rows(named=True):
            vals = [r["measure"], r["parser_cells"], r["matched"], *[r[c] for c in CLASSES], _rate(r["agreement_rate"])]
            lines.append("| " + " | ".join(str(v) for v in vals) + " |")
        agree, disagree = part["agree"].sum(), part["disagree"].sum()
        total = [*[part[c].sum() for c in ("parser_cells", "matched")], *[part[c].sum() for c in CLASSES]]
        lines.append("| **all** | " + " | ".join(str(v) for v in total) + f" | {_rate(agree / (agree + disagree) if agree + disagree else None)} |")
    return "\n".join(lines) + "\n"


def run_diff(out_dir: Path = OUT_DIR, interim_dir: Path = INTERIM_DIR) -> str:
    """reads.parquet against data/interim -> diff.parquet and summary.md; returns the summary."""
    if not (out_dir / READS).exists():
        raise DoubleReadError(f"no {out_dir / READS}: run `snap-panel validate double-read collect` first")
    reads = pl.read_parquet(out_dir / READS)
    manifest = load_manifest(out_dir / MANIFEST)
    parts = []
    for sid in reads["source_id"].unique().sort().to_list():
        p = interim_dir / f"{sid}.parquet"
        if not p.exists():
            raise DoubleReadError(f"no {p}: run `snap-panel parse {sid}` first")
        # Every file the plan found for the source, so a file none of whose pages
        # was a candidate still shows its cells, as parser_only.
        shas = {e.raw_sha256 for e in manifest if e.source_id == sid}
        parts.append(parser_cells(pl.read_parquet(p), sid, shas))
    d = diff(reads, pl.concat(parts))
    d.write_parquet(out_dir / DIFF)
    md = summary_markdown(summarize(d), reads)
    (out_dir / SUMMARY).write_text(md, encoding="utf-8")
    return md


# ---------------------------------------------------------------- adjudication


@dataclass(frozen=True)
class Target:
    """One page to reread for one key. The parser and Haiku values stay here and are never sent."""

    custom_id: str  # the adjudication request's own id
    read_custom_id: str  # the page, as the read named it
    source_id: str
    raw_sha256: str
    path: str
    page: int
    month: str
    measure: str
    unit_norm: str
    unit: str  # the label asked for: the parser's printed name, or the model's
    klass: str  # disagree or parser_only
    parser_value: int | None
    haiku_value: int | None


def adjudication_targets(d: pl.DataFrame, reads: pl.DataFrame, manifest: dict[str, ManifestEntry]) -> list[Target]:
    """A disagreement is reread on the page Haiku read it from. A parser_only cell is reread on every page
    where Haiku read the same file, month and measure for another unit: the page its table is on, if the
    model saw the table at all. With no such page, a cell of a file in which the parser has one unit (Indiana's
    county and statewide reports) is reread on every page of that file that was read, since no other unit
    could have shown which page is its own. Any other cell without a page is a filtered page, a missed table
    or a table read under another month, and is not sent: rereading a whole table one cell at a time costs
    many times what reading the page did."""
    ok = reads.filter((pl.col("result_type") == "succeeded") & pl.col("unit").is_not_null())
    table_pages = ok.group_by("raw_sha256", "month", "measure").agg(pl.col("custom_id").unique().sort())
    pages_for = {(r[0], r[1], r[2]): r[3] for r in table_pages.iter_rows()}
    parser_units = d.filter(pl.col("in_parser")).group_by("raw_sha256").agg(pl.col("unit_norm").n_unique())
    one_unit = {sha for sha, n in parser_units.iter_rows() if n == 1}
    read_pages = reads.filter((pl.col("result_type") == "succeeded") & pl.col("raw_sha256").is_in(list(one_unit)))
    file_pages = dict(read_pages.group_by("raw_sha256").agg(pl.col("custom_id").unique().sort()).iter_rows())
    out: list[Target] = []
    for r in d.filter(pl.col("class").is_in(["disagree", "parser_only"])).iter_rows(named=True):
        if r["class"] == "disagree":
            pages = r["custom_ids"]
        else:
            pages = pages_for.get((r["raw_sha256"], r["month"], r["measure"])) or file_pages.get(r["raw_sha256"], [])
        key = "|".join(str(r[k]) for k in KEY)
        for cid in pages:
            e = manifest[cid]
            out.append(
                Target(
                    # The same key on the same page always gets the same id, so a second
                    # `adjudicate submit` after a fresh diff skips what was already sent.
                    custom_id=f"{cid}-a{hashlib.sha256(key.encode()).hexdigest()[:12]}",
                    read_custom_id=cid,
                    source_id=r["source_id"],
                    raw_sha256=r["raw_sha256"],
                    path=e.path,
                    page=e.page,
                    month=r["month"],
                    measure=r["measure"],
                    unit_norm=r["unit_norm"],
                    unit=r["parser_unit"] or r["model_unit"],
                    klass=r["class"],
                    parser_value=r["parser_value"],
                    haiku_value=r["model_value"],
                )
            )
    return out


def parse_adjudication(line: dict) -> tuple[str, bool | None, int | None, str]:
    """(result_type, found, value, notes) for one raw adjudication result line."""
    result = line.get("result", {})
    rtype = result.get("type")
    if rtype == "errored":
        err = result.get("error", {})
        err = err.get("error", err)
        return "errored", None, None, f"{err.get('type')}: {err.get('message')}"
    if rtype in ("expired", "canceled"):
        return rtype, None, None, ""
    if rtype != "succeeded":
        raise DoubleReadError(f"{line.get('custom_id')}: unknown result type {rtype!r}")
    msg = result.get("message", {})
    if msg.get("stop_reason") not in ("end_turn", "stop_sequence"):
        return "unparsed", None, None, f"stop_reason {msg.get('stop_reason')}"
    try:
        obj = json.loads(message_text(msg))
    except json.JSONDecodeError as e:
        return "unparsed", None, None, f"not JSON: {e}"
    if (
        not isinstance(obj, dict)
        or set(obj) != {"found", "value", "notes"}
        or not isinstance(obj["found"], bool)
        or not (obj["value"] is None or _is_int(obj["value"]))
        or not isinstance(obj["notes"], str)
    ):
        return "unparsed", None, None, "does not match the schema"
    return "succeeded", obj["found"], obj["value"] if obj["found"] else None, obj["notes"]


def verdict(measure: str, parser_value: int | None, haiku_value: int | None, opus_values: list[int]) -> str:
    """parser_confirmed when Opus reads the parser's value, model_confirmed when it reads Haiku's and not
    the parser's; anything else (nothing found, two different values across pages) is unresolved."""
    if len(set(opus_values)) != 1:
        return "unresolved"
    v = opus_values[0]
    if parser_value is not None and values_agree(measure, v, parser_value):
        return "parser_confirmed"
    if haiku_value is not None and values_agree(measure, v, haiku_value):
        return "model_confirmed"
    return "unresolved"


ADJUDICATIONS_SCHEMA = {
    "source_id": pl.Utf8,
    "raw_sha256": pl.Utf8,
    "month": pl.Utf8,
    "measure": pl.Utf8,
    "unit_norm": pl.Utf8,
    "unit": pl.Utf8,
    "class": pl.Utf8,
    "pages": pl.List(pl.Int64),
    "parser_value": pl.Int64,
    "haiku_value": pl.Int64,
    "opus_value": pl.Int64,
    "verdict": pl.Utf8,
    "notes": pl.Utf8,
}


def adjudications(targets: list[Target], results: dict[str, tuple[str, bool | None, int | None, str]]) -> pl.DataFrame:
    """One row per key: the pages reread, Opus's value when the pages agree on one, and the verdict.
    A key with a page still unanswered (no result line yet) is unresolved."""
    by_key: dict[tuple, list[Target]] = {}
    for t in targets:
        by_key.setdefault((t.source_id, t.raw_sha256, t.month, t.measure, t.unit_norm), []).append(t)
    rows = []
    for key, ts in by_key.items():
        got = [results.get(t.custom_id) for t in ts]
        found = [g[2] for g in got if g and g[0] == "succeeded" and g[1] and g[2] is not None]
        complete = all(g is not None and g[0] == "succeeded" for g in got)
        t0 = ts[0]
        v = verdict(t0.measure, t0.parser_value, t0.haiku_value, found) if complete else "unresolved"
        rows.append(
            {
                **dict(zip(("source_id", "raw_sha256", "month", "measure", "unit_norm"), key)),
                "unit": t0.unit,
                "class": t0.klass,
                "pages": [t.page for t in ts],
                "parser_value": t0.parser_value,
                "haiku_value": t0.haiku_value,
                "opus_value": found[0] if len(set(found)) == 1 else None,
                "verdict": v,
                "notes": " | ".join(g[3] for g in got if g),
            }
        )
    return pl.DataFrame(rows, schema=ADJUDICATIONS_SCHEMA).sort("source_id", "raw_sha256", "month", "measure", "unit_norm")


def hand_check_markdown(adj: pl.DataFrame, path_of: dict[str, str]) -> str:
    """The cells a person should open: model_confirmed and unresolved, with the file and page."""
    todo = adj.filter(pl.col("verdict").is_in(["model_confirmed", "unresolved"]))
    counts = ", ".join(f"{adj.filter(pl.col('verdict') == v).height} {v}" for v in VERDICTS)
    cols = ["verdict", "source", "file", "page", "unit", "month", "measure", "parser", "haiku", "opus"]
    lines = [
        "# Double read: cells to check by hand",
        "",
        f"Generated by `snap-panel validate double-read adjudicate collect`: {counts}.",
        "Open the file at the page and read the cell; a parser misread becomes a fixture and a parser fix.",
        "",
        "| " + " | ".join(cols) + " |",
        "|" + "---|" * len(cols),
    ]

    def cell(v):
        return "" if v is None else f"{v:,}"

    for r in todo.iter_rows(named=True):
        pages = ", ".join(str(p) for p in r["pages"])
        lines.append(
            f"| {r['verdict']} | {r['source_id']} | `{path_of[r['raw_sha256']]}` | {pages} | {r['unit']} | {r['month']} | {r['measure']} "
            f"| {cell(r['parser_value'])} | {cell(r['haiku_value'])} | {cell(r['opus_value'])} |"
        )
    return "\n".join(lines) + "\n"
