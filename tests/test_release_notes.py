"""The release notes scripts/release.sh writes from the build: its Python block, run on a small
data/site, counts and names the panel states that have no page (manifest.json `no_page`)."""

import json
import re
import subprocess
import sys
from pathlib import Path

RELEASE = Path(__file__).resolve().parents[1] / "scripts" / "release.sh"


def _notes_block() -> str:
    text = RELEASE.read_text()
    found = re.search(r"""uv run --quiet python - "\$stage" "\$version" "\$head" <<'EOF'\n(.*?)\nEOF\n""", text, re.S)
    assert found, "release.sh's notes block moved"
    return found.group(1)


def _site(root: Path, no_page: dict | None) -> None:
    site = root / "data" / "site"
    (site / "states").mkdir(parents=True)
    manifest = {"built_from": {"fns_data_as_of": "2026-11-13", "panel_sha256": "ab" * 32},
                "downloads": {"panel.parquet": {"bytes": 2_700_000}, "panel-csv.zip": {"bytes": 7_300_000}, "fetch_log.jsonl": {"bytes": 3_400_000}}, "unit_rows": 1234}
    if no_page is not None:
        manifest["no_page"] = no_page
    (site / "manifest.json").write_text(json.dumps(manifest))
    (site / "national.json").write_text(json.dumps({"jurisdictions": []}))
    for st, name, units, latest in (("al", "Alabama", 68, "2026-07"), ("ia", "Iowa", 100, "2026-08")):
        (site / "states" / f"{st}.json").write_text(json.dumps({"name": name, "units": [{}] * units, "headline": {"latest_month": latest}}))


def _run(tmp_path: Path, no_page: dict | None) -> tuple[str, str]:
    _site(tmp_path, no_page)
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "changes.md").write_text("- Georgia is in the panel.\n")
    script = tmp_path / "notes.py"
    script.write_text(_notes_block())
    out = subprocess.run([sys.executable, str(script), str(stage), "2026.12.04", "0123456789abcdef"], cwd=tmp_path,
                         capture_output=True, text=True, check=True)
    return (stage / "notes.md").read_text(), out.stdout


GEORGIA = {"ga": {"state_fips": "13", "name": "Georgia", "reason": "its source has no count of persons", "counties": 159,
                  "measures": ["benefits_usd", "households"], "first_month": "2019-10", "latest_month": "2026-06",
                  "county_data": "159 counties' households in the download; no page yet"}}


def test_the_notes_count_and_name_a_panel_state_with_no_page(tmp_path):
    notes, out = _run(tmp_path, GEORGIA)
    # Two state files and Georgia: three states with county data, two of them on the page.
    assert ("A dated snapshot of the SNAP County Panel: 3 states with county data, and FNA's state totals for all 51 "
            "jurisdictions (data as of 2026-11-13). The page has 2 of the states, 168 units and 1,234 unit-month rows on its "
            "measures; Georgia (159 counties, households and benefit dollars) is in `panel.parquet` and has no page, because "
            "its source has no count of persons.") in notes
    table = [line for line in notes.splitlines() if line.startswith("| ") and "`" in line]
    assert table == ["| Alabama | `al` | 68 | 2026-07 |", "| Georgia | `ga` | 159 | 2026-06 (in `panel.parquet` only; no page) |",
                     "| Iowa | `ia` | 100 | 2026-08 |"]
    assert "- `panel-csv.zip` (7.3 MB): the same rows as CSV for a spreadsheet" in notes
    assert out.startswith("notes: 2 states with a page and 1 without (ga), 168 units")


def test_without_a_state_off_the_page_the_notes_count_the_state_files(tmp_path):
    notes, _ = _run(tmp_path, {})
    assert "SNAP County Panel: 2 states with county data" in notes and "The page has 2 of the states, 168 units" in notes
    assert "no page" not in notes
