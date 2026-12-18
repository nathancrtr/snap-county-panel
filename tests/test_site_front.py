"""The front page as HTML (src/snap_panel/site/front.py): site/index.html with the home page's
first view, its footer and its metadata written in, for whatever runs no script."""
import json
from html.parser import HTMLParser
from pathlib import Path

import pytest

from snap_panel.site import front

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "site" / "index.html").read_text(encoding="utf-8")

CFF = {
    "title": "SNAP County Panel: A Monthly Dataset of Substate SNAP Participation",
    "authors": [{"family-names": "Carter", "given-names": "Nathan"}],
    "repository-code": "https://github.com/nathancrtr/snap-county-panel",
    "url": "https://snapcountypanel.org",
    "version": "2026.12.17",
    "date-released": "2026-12-17",
    "license": ["MIT", "CC-BY-4.0"],
    "abstract": "Monthly substate SNAP participation counts\n compiled from public agency releases.",
    "keywords": ["SNAP", "county data"],
}


def _state(name, sid, value, first="2023-01", last="2026-07", **kw):
    return {"name": name, "source_id": sid, "value": value, "noun": "people", "county_data": "67 counties",
            "held": f"{front.fmt_month(first)} to {front.fmt_month(last)}" if first else "—", "held_count": None, "month_label": "July 2026", "first": first, "last": last,
            "change_12_pct": -11.852188, "change_july_pct": 0.04,
            "fna_difference": {"text": "the same", "month_label": "July 2026"}, **kw}


NATIONAL = {"home": {
    "heading": "SNAP participation by state and county, month by month",
    "opening": "How many people receive SNAP.",
    "coverage_line": "34 states with county data.",
    "country": {"title": "People receiving SNAP in all states and D.C., FNA's count",
                "headline": {"label": "August 2026, first release", "text": "35,812,049",
                             "changes": [{"label": "August 2025 to August 2026", "text": "−13.4%"}], "note": None},
                "chart": {"note": "Hollow points are FNA's first release."}},
    "states": [_state("Alabama", "al", 645376), _state("New York", "ny", 2_900_000, first="2002-01", last="2026-09"),
               _state("Wyoming <b>", None, 26_000, first=None, last=None)],
    "states_caption": "Each row gives a state's latest count.",
    "difference_heading": "Difference from FNA, August 2026",
    "dash_note": "A dash means a missing month.",
    "difference_note": "Difference from FNA is the state's count against FNA's.",
    "fna_source": "FNA's counts were read from snap.zip.",
    "data": {"sentence": "The whole dataset is one file.", "download": "Download panel.parquet",
             "guide": [{"file": "dictionary.json", "link": "The dictionary", "rest": "defines every column."},
                       {"file": "methods", "link": "The methods note", "rest": "says how it is built."},
                       {"file": "fetch_log.jsonl", "link": "The fetch log", "rest": "lists every file."}]},
}}

MANIFEST = {
    "citation": {"text": "Carter, Nathan. 2026. SNAP County Panel. Version 2026.12.17. https://github.com/nathancrtr/snap-county-panel",
                 "url": "https://github.com/nathancrtr/snap-county-panel", "doi": None, "version": "2026.12.17"},
    "license": {"text": "The data are under CC BY 4.0, free to use.", "link": "CC BY 4.0",
                "url": "https://creativecommons.org/licenses/by/4.0/"},
    "built_from": {"panel_sha256": "4554739d1a66eabde2f2f3b59bc0c1b059790d19ca5aa6e33ddae1fe43b85150", "fns_data_as_of": "2026-11-13"},
    "downloads": {"panel.parquet": {"bytes": 31_400_000}},
    "links": {"code": "https://github.com/nathancrtr/snap-county-panel/blob/abc/"},
}


class _Text(HTMLParser):
    """The text a reader without a script sees, and the JSON-LD apart from it."""
    def __init__(self):
        super().__init__()
        self.text, self.ld, self.links, self._in = [], [], [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self._in = "ld" if a.get("type") == "application/ld+json" else "js"
        if tag == "a":
            self.links.append(a.get("href"))

    def handle_endtag(self, tag):
        if tag == "script":
            self._in = None

    def handle_data(self, data):
        if self._in == "ld":
            self.ld.append(data)
        elif self._in is None:
            self.text.append(data)


def _read(page):
    p = _Text()
    p.feed(page)
    return " ".join("".join(p.text).split()), json.loads("".join(p.ld)), p.links


def test_the_template_holds_each_marker_once():
    for m in front.MARKERS:
        assert TEMPLATE.count(m) == 1, m


def test_the_page_prints_the_home_pages_sentences_and_figures_without_a_script():
    page = front.front_page(TEMPLATE, NATIONAL, MANIFEST, CFF)
    assert not any(m in page for m in front.MARKERS)
    text, _, links = _read(page)
    for s in ("SNAP participation by state and county, month by month", "How many people receive SNAP.",
              "34 states with county data.", "35,812,049", "−13.4%", "645,376", "−11.9%", "0.0%",
              "The whole dataset is one file.", "Download panel.parquet (31.4 MB).",
              "Cite as: Carter, Nathan. 2026. SNAP County Panel. Version 2026.12.17.",
              "Questions: hi@nthncrtr.com.", "FNA's counts as of November 13, 2026."):
        assert s in text, s
    # The states with a page first, each linked to it; a name is escaped, never markup.
    assert text.index("Alabama") < text.index("New York") < text.index("Wyoming <b>")
    assert "#/state/al" in links and "#/state/ny" in links
    assert "Wyoming <b>" not in page and "Wyoming &lt;b&gt;" in page
    # The methods go to the code at the build's commit; the downloads to the root's data.
    assert "https://github.com/nathancrtr/snap-county-panel/blob/abc/docs/methods.md" in links
    assert "/data/site/panel.parquet" in links and "/data/site/fetch_log.jsonl" in links


def test_the_dataset_record_comes_from_citation_cff():
    _, ld, _ = _read(front.front_page(TEMPLATE, NATIONAL, MANIFEST, CFF))
    assert ld["@type"] == "Dataset" and ld["name"] == CFF["title"]
    assert ld["description"] == "Monthly substate SNAP participation counts compiled from public agency releases."
    assert 50 <= len(ld["description"]) <= 5000
    assert "\n" not in ld["description"]
    assert ld["version"] == "2026.12.17" and ld["datePublished"] == "2026-12-17"
    assert ld["creator"] == [{"@type": "Person", "givenName": "Nathan", "familyName": "Carter", "name": "Nathan Carter"}]
    assert ld["license"] == "https://creativecommons.org/licenses/by/4.0/"
    assert ld["temporalCoverage"] == "2002-01/2026-09"
    assert ld["url"] == "https://snapcountypanel.org/"
    assert [d["contentUrl"] for d in ld["distribution"]][0] == "https://snapcountypanel.org/data/site/panel.parquet"
    # No DOI in CITATION.cff, no identifier; one there, the record carries it.
    assert "identifier" not in ld
    _, ld, _ = _read(front.front_page(TEMPLATE, NATIONAL, MANIFEST, {**CFF, "doi": "10.5281/zenodo.1"}))
    assert ld["identifier"] == "https://doi.org/10.5281/zenodo.1"


def test_the_head_carries_the_description_and_the_canonical_address():
    page = front.front_page(TEMPLATE, NATIONAL, MANIFEST, CFF)
    head = page.split("</head>", 1)[0]
    assert '<link rel="canonical" href="https://snapcountypanel.org/">' in head
    assert '<meta name="description" content="Monthly substate SNAP participation counts compiled from public agency releases.">' in head


def test_a_template_missing_a_marker_or_holding_one_twice_is_refused():
    for bad in (TEMPLATE.replace(front.MARKERS[1], ""), TEMPLATE.replace(front.MARKERS[2], front.MARKERS[2] * 2)):
        with pytest.raises(front.FrontPageError, match="marker"):
            front.front_page(bad, NATIONAL, MANIFEST, CFF)


def test_the_page_can_be_composed_before_the_manifest_exists():
    # `site data` composes it once with no manifest, before writing anything.
    text, _, _ = _read(front.front_page(TEMPLATE, NATIONAL, {}, CFF))
    assert "35,812,049" in text and "Cite as" not in text


def test_robots_and_sitemap_name_the_pages_address():
    assert front.robots_txt(CFF).endswith("Sitemap: https://snapcountypanel.org/sitemap.xml\n")
    assert "<loc>https://snapcountypanel.org/</loc>" in front.sitemap_xml(CFF, [""])


def test_the_contact_is_the_pages():
    js = (ROOT / "site" / "report.js").read_text(encoding="utf-8")
    assert f'export const CONTACT = "{front.CONTACT}";' in js


def test_sizes_round_as_the_page_does():
    # Number.toFixed and Math.round take a tie up; Python's format and round() take it to even.
    assert [front.fmt_bytes(b) for b in (2_250_000, 31_400_000, 2_500, 400)] == ["2.3 MB", "31.4 MB", "3 KB", "1 KB"]


def test_the_table_names_months_short_as_the_page_does():
    text, _, _ = _read(front.front_page(TEMPLATE, NATIONAL, MANIFEST, CFF))
    assert "Jan 2023 to Jul 2026" in text and "January 2023 to July 2026" not in text
    # The chart is not printed, so neither is its note.
    assert "Hollow points" not in text


def test_percents_round_as_the_page_does():
    assert [front.fmt_pct(v) for v in (-13.404139, 0.04, -0.04, 2.25, -2.25, None)] == ["−13.4%", "0.0%", "0.0%", "+2.3%", "−2.3%", "—"]
