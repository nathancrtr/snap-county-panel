"""docs/literature.md's keys must be the ones the documents and code cite: every key it
lists is cited somewhere else, and every citation names a key it lists. A citation is
a key in backticks, as the list prescribes. A listed key is found by its exact name; a
citation of an unlisted work is found by its shape (a name and a year, `pukelis2025`,
`gray2023-package`) or by sitting beside `docs/literature.md` ("`key` in
`docs/literature.md`", "`docs/literature.md`, `key`"), so an unlisted key with no year
cited without the list beside it goes unseen."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LITERATURE = ROOT / "docs" / "literature.md"

# Each entry opens a line with its key, bold and in backticks: **`pukelis2025`** Pukelis, ...
ENTRY = re.compile(r"^\*\*`([^`]+)`\*\*", re.M)
KEY = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*"
TOKEN = re.compile(rf"`({KEY})`")
NAME_AND_YEAR = re.compile(r"[a-z]+(?:19|20)\d\d[a-z]?(?:-[a-z0-9]+)*")
BESIDE_LIST = re.compile(rf"`({KEY})` in `docs/literature\.md`|`docs/literature\.md`, `({KEY})`")


def scanned() -> dict[str, str]:
    """The documents and code a citation can sit in, by repository path."""
    paths = [ROOT / n for n in ("README.md", "AGENTS.md", "CONTRIBUTING.md", "CHANGELOG.md")]
    paths += sorted((ROOT / "docs").rglob("*.md")) + sorted((ROOT / "docs").rglob("*.yaml"))
    paths += sorted((ROOT / "src").rglob("*.py")) + sorted((ROOT / "scripts").rglob("*.py"))
    paths += sorted((ROOT / "scripts").rglob("*.sh"))
    return {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in paths if p != LITERATURE}


def listed() -> list[str]:
    return ENTRY.findall(LITERATURE.read_text(encoding="utf-8"))


def citations(text: str) -> set[str]:
    """The keys a text cites: its backticked tokens shaped as a name and a year, and
    whatever it names beside `docs/literature.md`."""
    cited = {t for t in TOKEN.findall(text) if NAME_AND_YEAR.fullmatch(t)}
    return cited | {a or b for a, b in BESIDE_LIST.findall(text)}


def test_the_list_parses_and_the_scan_reaches_the_documents():
    keys = listed()
    assert len(keys) >= 10, keys
    assert len(keys) == len(set(keys)), "a key is listed twice"
    assert len(keys) == LITERATURE.read_text(encoding="utf-8").count("\n**`"), "an entry's key line moved"
    # The shape rule must see the listed keys that carry a year, or it would see no citation at all.
    assert {k for k in keys if re.search(r"(?:19|20)\d\d", k)} == {k for k in keys if NAME_AND_YEAR.fullmatch(k)}
    files = scanned()
    assert {"README.md", "docs/methods.md", "docs/sources/va.md", "src/snap_panel/validate/pukelis.py"} <= files.keys()


def test_every_listed_key_is_cited_outside_the_list():
    # AGENTS.md names `pukelis2025` only as an example of the form, so it is no use of the work.
    uses = {path: set(TOKEN.findall(text)) for path, text in scanned().items() if path != "AGENTS.md"}
    unused = [k for k in listed() if not any(k in tokens for tokens in uses.values())]
    assert not unused, f"listed in docs/literature.md and cited nowhere else: {unused}"


def test_every_citation_names_a_listed_key():
    keys = set(listed())
    unknown = sorted((path, k) for path, text in scanned().items() for k in citations(text) - keys)
    assert not unknown, f"cited but not in docs/literature.md: {unknown}"
