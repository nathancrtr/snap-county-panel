"""docs/literature.md's keys must be the ones the documents and code cite: every key it
lists is cited somewhere else, and every citation names a key it lists. A citation is
a key in backticks, as the list prescribes. A listed key is found by its exact name.
A key with no year is named in YEARLESS and counts as a citation wherever it appears
in backticks, so deleting its entry fails while a document still cites it. Any other
citation is found by its shape (a lowercase name and a year, `pukelis2025`,
`nicely2026-defiance`) or by sitting beside `docs/literature.md` ("`key` in
`docs/literature.md`", "`docs/literature.md`, `key`"). A citation that gives no key at
all, or an unlisted key of another shape cited away from the list's name, goes unseen."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LITERATURE = ROOT / "docs" / "literature.md"

# The listed keys that carry no year: continuing pages and files that give no year of
# publication. Each counts as a citation wherever it appears in backticks.
YEARLESS = {"fns388a", "saipe-snap", "frac-tracker", "kff-snap-indicator", "frac-county-map"}

# Backticked tokens shaped as a name and a year that cite nothing (a fiscal year, a
# vintage label). A token listed here is never read as a citation.
NOT_CITATIONS: set[str] = set()

# Each entry opens a line with its key, bold and in backticks: **`pukelis2025`** Pukelis, ...
ENTRY = re.compile(r"^\*\*`([^`]+)`\*\*", re.M)
KEY = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*"
TOKEN = re.compile(rf"`({KEY})`")
NAME_AND_YEAR = re.compile(r"[a-z]+(?:19|20)\d\d[a-z]?(?:-[a-z0-9]+)*")
BESIDE_LIST = re.compile(rf"`({KEY})`\s+in\s+`docs/literature\.md`|`docs/literature\.md`,\s+`({KEY})`")


def scanned() -> dict[str, str]:
    """The documents and code a citation can sit in, by repository path. The page's
    scripts (site/), the tests and CITATION.cff are left out."""
    paths = [ROOT / n for n in ("README.md", "AGENTS.md", "CONTRIBUTING.md", "CHANGELOG.md")]
    paths += sorted((ROOT / "docs").rglob("*.md")) + sorted((ROOT / "docs").rglob("*.yaml"))
    paths += [ROOT / "docs" / "snap_county_data_inventory.csv"]
    paths += sorted((ROOT / "src").rglob("*.py")) + sorted((ROOT / "scripts").rglob("*.py"))
    paths += sorted((ROOT / "scripts").rglob("*.sh"))
    return {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in paths if p != LITERATURE}


def listed() -> list[str]:
    return ENTRY.findall(LITERATURE.read_text(encoding="utf-8"))


def by_shape(text: str) -> set[str]:
    """The tokens a text cites by their shape: a lowercase name and a year."""
    return {t for t in TOKEN.findall(text) if NAME_AND_YEAR.fullmatch(t)} - NOT_CITATIONS


def citations(text: str) -> set[str]:
    """The keys a text cites: its year-less keys and name-and-year tokens in backticks,
    and whatever it names beside `docs/literature.md`."""
    tokens = set(TOKEN.findall(text))
    return (tokens & YEARLESS) | by_shape(text) | {a or b for a, b in BESIDE_LIST.findall(text)}


def test_the_list_parses_and_the_scan_reaches_the_documents():
    keys = listed()
    assert len(keys) >= 10, keys
    assert len(keys) == len(set(keys)), "a key is listed twice"
    assert len(keys) == LITERATURE.read_text(encoding="utf-8").count("\n**`"), "an entry's key line moved"
    # A listed key either has the name-and-year shape or is named in YEARLESS, never both.
    assert {k for k in keys if not NAME_AND_YEAR.fullmatch(k)} == YEARLESS
    assert not YEARLESS & {k for k in keys if NAME_AND_YEAR.fullmatch(k)}
    files = scanned()
    assert {"README.md", "docs/methods.md", "docs/sources/va.md", "docs/snap_county_data_inventory.csv",
            "src/snap_panel/validate/pukelis.py"} <= files.keys()


def test_every_listed_key_is_cited_outside_the_list():
    # AGENTS.md names `pukelis2025` only as an example of the form, so it is no use of the work.
    uses = {path: set(TOKEN.findall(text)) for path, text in scanned().items() if path != "AGENTS.md"}
    unused = [k for k in listed() if not any(k in tokens for tokens in uses.values())]
    assert not unused, f"listed in docs/literature.md and cited nowhere else: {unused}"


def test_every_citation_names_a_listed_key():
    keys = set(listed())
    unknown = sorted((path, k) for path, text in scanned().items() for k in citations(text) - keys)
    assert not unknown, (
        f"cited but not in docs/literature.md: {unknown}. A token is judged a citation by its shape "
        "(a lowercase name and a year) or by sitting beside docs/literature.md. If one of these cites "
        "a work, give the work an entry; if it cites nothing (a fiscal year, say), add it to "
        "NOT_CITATIONS in tests/test_literature.py.")
