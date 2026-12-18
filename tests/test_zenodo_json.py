"""`.zenodo.json` describes the code's Zenodo record (decided 2026-11-07; docs/BUILD.md, "Zenodo").

Zenodo's GitHub integration reads it at each published release and then ignores CITATION.cff,
so a file that does not parse, or that drifts from the citation, breaks or mislabels the
release's software record with nothing else to say so.
"""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _zenodo() -> dict:
    return json.loads((ROOT / ".zenodo.json").read_text())


def _cff() -> dict:
    return yaml.safe_load((ROOT / "CITATION.cff").read_text())


def test_it_describes_software_under_the_code_license():
    z = _zenodo()
    assert z["upload_type"] == "software"
    assert z["license"] == "MIT" and "MIT" in _cff()["license"]


def test_it_carries_no_version_so_zenodo_takes_the_release_tag():
    assert "version" not in _zenodo()


def test_its_creators_and_keywords_follow_the_citation():
    z, cff = _zenodo(), _cff()
    assert [c["name"] for c in z["creators"]] == [
        f"{a['family-names']}, {a['given-names']}" for a in cff["authors"]
    ]
    assert z["keywords"] == cff["keywords"]


def test_it_links_the_data():
    rel = _zenodo()["related_identifiers"]
    assert rel and all(r["relation"] and r["resource_type"] == "dataset" for r in rel)
