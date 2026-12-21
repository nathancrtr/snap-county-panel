"""The pages as HTML (src/snap_panel/site/front.py): site/index.html with a page's first view,
its footer and its metadata written in, for whatever runs no script, at the home page, each
state's page, the notes and each state's notes; and 404.html, the template with nothing in."""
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
    """The text a reader without a script sees, a block's text apart from the next, and the
    JSON-LD apart from it."""
    BLOCKS = {"p", "h1", "h2", "h3", "dl", "dt", "dd", "table", "tr", "th", "td", "li", "div", "section", "nav", "summary", "details"}

    def __init__(self):
        super().__init__()
        self.text, self.ld, self.links, self._in = [], [], [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self._in = "ld" if a.get("type") == "application/ld+json" else "js"
        if tag == "a":
            self.links.append(a.get("href"))
        if tag in self.BLOCKS:
            self.text.append(" ")

    def handle_endtag(self, tag):
        if tag == "script":
            self._in = None
        if tag in self.BLOCKS:
            self.text.append(" ")

    def handle_data(self, data):
        if self._in == "ld":
            self.ld.append(data)
        elif self._in is None:
            self.text.append(data)


def _read(page):
    p = _Text()
    p.feed(page)
    return " ".join("".join(p.text).split()), json.loads("".join(p.ld)) if p.ld else None, p.links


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
              "Questions: nathan@snapcountypanel.org.", "FNA's counts as of November 13, 2026."):
        assert s in text, s
    # The states with a page first, each linked to it; a name is escaped, never markup.
    assert text.index("Alabama") < text.index("New York") < text.index("Wyoming <b>")
    assert "/state/al/" in links and "/state/ny/" in links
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


# A state's file, as much of it as its page's first view reads. Every value is typed here by
# hand; the rows are out of order, so the table's order is the page's (largest count first).
def _unit(uid, name, value, c12, cj, share, label=None):
    return ({"source_unit_id": uid, "list_name": name, "name": name, "label": label},
            {"source_unit_id": uid, "value": value, "change_12_pct": c12, "change_july_pct": cj, "share_pct": share})


UNITS = [_unit("oh:hamilton", "Hamilton", 83_364, -12.04, -13.0, 10.25),
         _unit("oh:cuyahoga", "Cuyahoga <b>", 162_208, None, -11.0, 13.2),
         _unit("oh:no caseworker", "No Caseworker Assigned", 20, 0.04, -2.25, None, label="not a county")]
STATE = {
    "source_id": "oh", "name": "Ohio",
    "flows": {"link": "Applications and closures in Ohio"},
    "page": {
        "subtitle": "88 counties, from the monthly caseload summary.",
        "opens_on": "persons", "notes_anchor": "oh", "notes_link": "Notes on Ohio's numbers",
        "measures": [{"key": "persons", "label": "People", "clause": None}, {"key": "households", "label": "Households", "clause": None}],
        "row_words": {"one": "county", "many": "counties"},
        "rows": [u[0] for u in UNITS],
        "by_measure": {"persons": {
            "headline": {"label": "October 2026, people receiving SNAP", "text": "1,222,425", "month": "2026-10",
                         "changes": [{"label": "October 2025 to October 2026", "text": "—"},
                                     {"label": "July 2025 to October 2026", "text": "−12.0%"}],
                         "share": {"label": "Share of Ohio's 11,900,510 residents (2025)", "text": "10.3%"},
                         "note": "A dash is printed because benefits for October 2025 were issued late."},
            "comparison": {"sentence": "In August 2026 Ohio counted 1,240,288 people and FNA 1,307,951.",
                           "short": "Ohio's count runs below FNA's & the cause is unconfirmed.",
                           "text": "In August 2026 Ohio counted 1,240,288 people and FNA 1,307,951. Ohio's count runs below FNA's & the cause is unconfirmed."},
            "break_sentence": None,
            "rows_heading": "Counties and one other row (3)",
            "rows_caption": "Counts are for October 2026.",
            "change_columns": [{"key": "change_12_pct", "label": "From October 2025"}, {"key": "change_july_pct", "label": "From July 2025"}],
            "rows": [u[1] for u in UNITS],
        }},
    },
}

OH_NOTES = {
    "anchor": "oh", "source_id": "oh", "name": "Ohio", "title": "Notes on Ohio's numbers",
    "links": {"state": "Ohio's page", "flows": None},
    "parts": [{"key": "comparison", "heading": "How it compares with FNA's count"},
              {"key": "counted", "heading": "What is counted"},
              {"key": "events", "heading": "Dated events"},
              {"key": "fetched", "heading": "When the files were fetched"},
              {"key": "months", "heading": "Month by month"}],
    "why": {"first": False, "id": "oh-ratio", "text": "Ohio counts active members at issuance."},
    "comparison": {
        "leads": ["Ohio's count is more than 2 percent from FNA's in both months."],
        "outside_lead": None, "outside_summary": "Show the 2 months", "outside_caption": "The 2 months outside 2 percent",
        "outside_table": [{"key": "persons", "label": "People, from FNA's"}],
        "outside": [{"month": "2025-01", "pct": {"persons": -3.931437}, "text": "In January 2025 Ohio's count was 3.9 percent below."},
                    {"month": "2025-02", "pct": {"persons": 2.25}, "text": "In February 2025 Ohio's count was 2.3 percent above."}],
        "measures": ["persons"],
        "by_measure": {"persons": {"chart": {"title": "Ohio's count of people as a percent of FNA's, by month", "drawn": True,
                                             "note": "The shaded band is 98 to 102 percent."},
                                   "series": [{"month": "2025-01", "pct": 96.25}, {"month": "2025-02", "pct": None}]}},
    },
    "counted": "88 counties, from the monthly caseload summary.",
    "events": [{"id": "oh-late", "title": "Benefits issued late, October 2025", "text": "The count is a fraction of a normal month."}],
    "fetched": "Ohio's files were fetched on three dates.", "checked": None,
    "standing": [], "flows": [], "latest": None,
}
NOTES = {
    "title": "Notes on the numbers",
    "intro": "These notes are the full account of the numbers. A state's page says one thing.",
    "elsewhere": [{"anchor": "", "text": "Notes on the numbers"}, {"text": " has the notes for every state and "},
                  {"anchor": "terms", "text": "the terms"}, {"text": "."}],
    "general": [{"id": "shutdown", "title": "November 2025 and the shutdown", "text": "The government was shut down."}],
    "index": {"heading": "Notes by state", "difference_heading": "Difference from FNA, August 2026", "short_heading": "How the counts compare",
              "difference_note": "Difference from FNA is the state's count against FNA's.",
              "rows": [{"anchor": "oh", "name": "Ohio", "short": "Ohio's count runs below FNA's & the cause is unconfirmed.", "short_measure": "households",
                        "difference": {"text": "−5.2%", "month_label": "July 2026", "month": "2026-07"}}]},
    "glossary_intro": "The terms the month tables use.",
    "glossary": [{"term": "Not every county has a count this month", "codes": ["partial_month"], "also": ["Partial month"],
                  "text": "Some counties are absent."}],
    "states": [OH_NOTES],
}


def _head(page):
    return page.split("</head>", 1)[0]


def test_a_states_page_prints_its_count_its_comparison_and_every_row_linked():
    page = front.state_page(TEMPLATE, STATE, MANIFEST, CFF)
    assert not any(m in page for m in front.MARKERS)
    head = _head(page)
    assert "<title>Ohio · SNAP County Panel</title>" in head and head.count("<title>") == 1
    assert '<link rel="canonical" href="https://snapcountypanel.org/state/oh/">' in head
    assert '<meta name="description" content="Ohio&#x27;s count runs below FNA&#x27;s &amp; the cause is unconfirmed.">' in head
    assert "application/ld+json" not in head
    # The copy is shown at its own address only.
    assert 'if (path === "/state/oh/" && !oldHash' in page
    text, _, links = _read(page)
    for s in ("All states / Ohio", "88 counties, from the monthly caseload summary.",
              "October 2026, people receiving SNAP 1,222,425", "July 2025 to October 2026 −12.0%",
              "Share of Ohio's 11,900,510 residents (2025) 10.3%", "A dash is printed because",
              "Ohio counted 1,240,288 people and FNA 1,307,951. Ohio's count runs below FNA's & the cause is unconfirmed. Notes on Ohio's numbers.",
              "Counties and one other row (3)", "Counts are for October 2026.",
              "County October 2026 From October 2025 From July 2025 Share of residents",
              # Largest first; a change rounds as toFixed does, a tie away from zero; no share is a dash.
              "Cuyahoga <b> 162,208 — −11.0% 13.2%", "Hamilton 83,364 −12.0% −13.0% 10.3%",
              "No Caseworker Assigned not a county 20 0.0% −2.3% —",
              "Cite as: Carter, Nathan."):
        assert s in text, s
    assert text.index("Cuyahoga") < text.index("Hamilton") < text.index("No Caseworker")
    # A name is escaped, never markup.
    assert "Cuyahoga <b>" not in page and "Cuyahoga &lt;b&gt;" in page
    # Every link is a path with its trailing slash; a row's id percent-encoded.
    for href in ("/", "/notes/oh/", "/unit/oh/cuyahoga/", "/unit/oh/hamilton/", "/unit/oh/no%20caseworker/",
                 "/state/oh/?chart=rows", "/state/oh/flows/"):
        assert href in links, href
    assert not any(h and h.startswith("#/") for h in links)


def test_a_states_page_without_a_short_sentence_is_described_by_its_comparison():
    s = json.loads(json.dumps(STATE))
    s["page"]["by_measure"]["persons"]["comparison"]["short"] = None
    assert ('<meta name="description" content="In August 2026 Ohio counted 1,240,288 people and FNA 1,307,951.">'
            in _head(front.state_page(TEMPLATE, s, MANIFEST, CFF)))


def test_the_notes_of_every_state_print_the_opening_the_index_and_the_glossary():
    page = front.notes_page(TEMPLATE, NOTES, MANIFEST, CFF)
    head = _head(page)
    assert "<title>Notes on the numbers · SNAP County Panel</title>" in head
    assert '<link rel="canonical" href="https://snapcountypanel.org/notes/">' in head
    assert '<meta name="description" content="These notes are the full account of the numbers.">' in head
    assert 'if (path === "/notes/" && !oldHash' in page
    text, _, links = _read(page)
    for s in ("All states / Notes on the numbers", "These notes are the full account of the numbers. A state's page says one thing.",
              "November 2025 and the shutdown The government was shut down.",
              "State Difference from FNA, August 2026 How the counts compare",
              "Ohio −5.2% Jul 2026 Households: Ohio's count runs below FNA's & the cause is unconfirmed.",
              "Difference from FNA is the state's count against FNA's.",
              "Not every county has a count this month (partial_month) Partial month Some counties are absent."):
        assert s in text, s
    for href in ("/notes/oh/", "/notes/?chart=every-state", "/notes/?chart=notes-index", "/notes/?chart=terms"):
        assert href in links, href


def test_a_states_notes_print_each_part_in_order():
    page = front.notes_page(TEMPLATE, NOTES, MANIFEST, CFF, OH_NOTES)
    head = _head(page)
    assert "<title>Notes on Ohio&#x27;s numbers · SNAP County Panel</title>" in head
    assert '<link rel="canonical" href="https://snapcountypanel.org/notes/oh/">' in head
    assert '<meta name="description" content="Ohio&#x27;s count runs below FNA&#x27;s &amp; the cause is unconfirmed.">' in head
    assert 'if (path === "/notes/oh/" && !oldHash' in page
    text, _, links = _read(page)
    for s in ("All states / Notes on the numbers / Ohio", "Notes on Ohio's numbers Ohio's page How it compares with FNA's count",
              # The leads, the months outside as a table, then the hand-written note, which the data puts last.
              "Ohio's count is more than 2 percent from FNA's in both months. Show the 2 months Month People, from FNA's "
              "January 2025 −3.9% February 2025 +2.3% Ohio counts active members at issuance.",
              "What is counted 88 counties, from the monthly caseload summary.",
              "Dated events Benefits issued late, October 2025 The count is a fraction of a normal month.",
              "When the files were fetched Ohio's files were fetched on three dates.",
              # The chart is not drawn, so neither is its note; its months are its table, newest first.
              "Month by month Ohio's count of people as a percent of FNA's, by month Show the months as a table "
              "Month Ohio's count of people as a percent of FNA's, by month February 2025 — January 2025 96.3%",
              "Notes on the numbers has the notes for every state and the terms."):
        assert s in text, s
    assert "shaded band" not in text and "In January 2025 Ohio's count was" not in text
    for href in ("/", "/notes/", "/state/oh/", "/notes/?chart=terms"):
        assert href in links, href
    assert "/state/oh/flows/" not in links


def test_404_is_the_template_with_nothing_written_in():
    page = front.not_found_page(TEMPLATE)
    assert not any(m in page for m in front.MARKERS)
    assert 'if (path === "" && !oldHash' in page
    assert "<title>SNAP County Panel</title>" in page
    assert "canonical" not in page and 'name="description"' not in page
    assert '<div class="prerendered"></div>' in page and '<footer id="footer" class="site-footer"></footer>' in page


def test_every_page_has_a_file_and_the_sitemap_names_all_but_404():
    files = {"national.json": NATIONAL, "notes.json": NOTES, "states/al.json": {**STATE, "source_id": "al", "name": "Alabama"},
             "states/ny.json": {**STATE, "source_id": "ny", "name": "New York"}}
    pages = front.site_pages(TEMPLATE, files, MANIFEST, CFF)
    assert sorted(pages) == ["404.html", "index.html", "notes/index.html", "notes/oh/index.html",
                             "state/al/index.html", "state/ny/index.html"]
    assert "<title>New York · SNAP County Panel</title>" in pages["state/ny/index.html"]
    xml = front.sitemap_xml(CFF, front.sitemap_paths(pages))
    locs = [line.strip() for line in xml.splitlines() if "<loc>" in line]
    assert locs == [f"<url><loc>https://snapcountypanel.org/{p}</loc></url>" for p in ("", "state/al/", "state/ny/", "notes/", "notes/oh/")]
    # A state the home table gives a page and the build has no file for stops the build.
    with pytest.raises(front.FrontPageError, match="states/ny.json"):
        front.site_pages(TEMPLATE, {k: v for k, v in files.items() if k != "states/ny.json"}, MANIFEST, CFF)


def test_a_template_whose_title_is_not_the_pages_is_refused():
    for bad in (TEMPLATE.replace(front.TITLE, "<title>Snap</title>"), TEMPLATE.replace(front.MARKERS[3], "/")):
        with pytest.raises(front.FrontPageError, match="title|marker"):
            front.state_page(bad, STATE, MANIFEST, CFF)


def test_shares_round_as_the_page_does():
    # toFixed rounds the float's exact value: 9.95 is stored a little under, 10.25 exactly.
    assert [front.fmt_share(v) for v in (9.95, 10.25, 0.04, None)] == ["9.9%", "10.3%", "0.0%", "—"]


def test_a_path_that_is_not_a_pages_is_refused():
    # The path is written into the inline script's string and names the file written: a quote,
    # a slash pair, a dot or a capital in a state's code or a notes anchor stops the build.
    for bad in ('/state/oh"/', "/state/../", "/state/OH/", "state/oh/", "/state//", "/notes/a b/"):
        with pytest.raises(front.FrontPageError, match="is not a page's path"):
            front.compose(TEMPLATE, path=bad, title=None, head="", main="", footer="")
    for good in ("/", "/state/oh/", "/notes/ca_flows/"):
        assert f'path === "{good}"' in front.compose(TEMPLATE, path=good, title=None, head="", main="", footer="")
