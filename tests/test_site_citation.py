"""The how-to-cite line in every page's footer, built from CITATION.cff. Expected strings are written by hand."""

import datetime

import pytest
import yaml

from snap_panel.paths import REPO_ROOT
from snap_panel.site.data import SiteDataError, citation_block, license_block

ONE = {
    "authors": [{"family-names": "Carter", "given-names": "Nathan"}],
    "title": "SNAP County Panel: monthly SNAP counts below the state level, from the files states publish",
    "version": "2026.10.29",
    "date-released": datetime.date(2026, 10, 29),
    "repository-code": "https://github.com/nathancrtr/snap-county-panel",
}


def test_without_a_doi_the_line_points_to_the_repository():
    c = citation_block(ONE)
    assert c["text"] == ("Carter, Nathan. 2026. SNAP County Panel: monthly SNAP counts below the state level, "
                         "from the files states publish. Version 2026.10.29. https://github.com/nathancrtr/snap-county-panel")
    assert c["url"] == "https://github.com/nathancrtr/snap-county-panel"
    assert c["doi"] is None


def test_a_doi_replaces_the_repository_and_a_second_author_is_given_name_first():
    cff = dict(ONE, doi="10.5281/zenodo.1234567",
               authors=ONE["authors"] + [{"family-names": "Doe", "given-names": "Jane"}])
    c = citation_block(cff)
    assert c["text"] == ("Carter, Nathan and Jane Doe. 2026. SNAP County Panel: monthly SNAP counts below the state level, "
                         "from the files states publish. Version 2026.10.29. https://doi.org/10.5281/zenodo.1234567")
    assert c["url"] == "https://doi.org/10.5281/zenodo.1234567"


def test_without_a_version_the_line_says_unreleased_with_the_build_hash():
    cff = {k: v for k, v in ONE.items() if k not in ("version", "date-released")}
    c = citation_block(cff, {"panel_sha256": "a737b19004bec4ba0123456789abcdef"}, today=datetime.date(2026, 11, 3))
    assert c["text"] == ("Carter, Nathan. 2026. SNAP County Panel: monthly SNAP counts below the state level, "
                         "from the files states publish. Unreleased, build a737b19004be. https://github.com/nathancrtr/snap-county-panel")
    assert c["version"] is None
    assert citation_block(cff, today=datetime.date(2026, 11, 3))["text"].endswith(
        "from the files states publish. Unreleased. https://github.com/nathancrtr/snap-county-panel")


def test_the_repository_file_parses():
    cff = yaml.safe_load((REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    c = citation_block(cff, {"panel_sha256": "0" * 64})
    assert c["text"].startswith("Carter, Nathan. 20")
    assert c["url"].startswith("https://")
    # Before the first release the file has no version; the release PR adds it with the date.
    assert ("version" in cff) == ("date-released" in cff)


def test_the_footers_license_sentence_names_the_licenses_citation_cff_lists():
    # The sentence is the footer's, with the one link in it; the page prints it as it is.
    block = license_block({"license": ["MIT", "CC-BY-4.0"]})
    assert block == {
        "text": ("The data and the documentation are under CC BY 4.0, free to use for anything with attribution. "
                 "The code is under the MIT License, and the archived state files are as the agencies published them."),
        "link": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/"}
    assert block["text"].count(block["link"]) == 1
    # A license added to CITATION.cff, or dropped from it, stops the build until the sentence says so.
    for listed in (["MIT"], ["MIT", "CC-BY-4.0", "ODbL-1.0"], None):
        with pytest.raises(SiteDataError, match="CITATION.cff lists the licenses"):
            license_block({"license": listed})
    # The repository's own file passes.
    cff = yaml.safe_load((REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert license_block(cff) == block
