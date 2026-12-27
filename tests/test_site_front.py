"""The pages as HTML (src/snap_panel/site/front.py): site/index.html with a page's first view,
its footer and its metadata written in, for whatever runs no script, at the home page, each
state's page, the notes and each state's notes; and 404.html, the template with nothing in."""
import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pytest
import yaml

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


def _table_row(name, sid, value, *runs, **kw):
    return {"name": name, "source_id": sid, "county_data": "67 counties", "noun": "people", "month": "2026-07", "month_label": "July 2026", "value": value,
            "change_july_pct": -11.852188, "july_reason": None, "held": f"{front.fmt_month(runs[0][0])} to {front.fmt_month(runs[-1][1])}",
            "held_count": None, "from_before": None, "coverage": [{"from": a, "to": b, "whole": w} for a, b, w in runs], **kw}


NATIONAL = {"home": {
    "heading": "How many people receive SNAP where you live", "tab_title": "SNAP recipients by county",
    "description": "See how many people <receive> SNAP in your county.",
    "opening": "SNAP is the federal food assistance program.",
    "national": {"text": "Nationwide, 35,812,049 people received SNAP.", "strong": ["35,812,049"]},
    "states": [_state("Alabama", "al", 645376), _state("New York", "ny", 2_900_000, first="2002-01", last="2026-09"),
               _state("Wyoming <b>", None, 26_000, first=None, last=None)],
    "table": {"title": "What each state's counts cover",
              "columns": {"state": "Head S", "places": "Head P", "value": "Head V", "month": "Head M", "change": "Head C", "coverage": "Head B"}, "note": "A gap in a bar is a month with no counts on file.", "compares": "Counts are each state's own.",
              "axis": {"start": "2017-01", "end": "2026-12", "years": [2017, 2019]},
              "rows": [_table_row("Alabama", "al", 645376, ("2023-01", "2026-07", True), held_count="18 of 43 months"),
                       _table_row("Georgia", None, 651309, ("2019-10", "2023-03", True), ("2023-05", "2026-06", False), noun="households", change_july_pct=None),
                       _table_row("New York", "ny", 2_900_000, ("2002-01", "2026-09", True), from_before="from 2002")]},
    "rest": {"title": "States with a total only", "text": "These publish no monthly county counts.", "rows": [{"name": "Wyoming <b>", "text": "26,000"}]},
    "fna_source": "FNA's counts were read from snap.zip.",
    "source_example": {"title": "Where the numbers come from", "path": "data/raw/sc/2026-12-03/a b.pdf", "caption": "The top of the report.", "link": "Open the report",
                       "image": {"src": "/source-example.png", "alt": "The top of a report", "width": 1379, "height": 901,
                                 "marks": [{"kind": "place", "left": 1.5, "top": 2, "width": 3, "height": 4}]},
                       "steps": [{"head": "Archived", "text": "Saved."},
                                 {"head": "Checked", "text": "Compared.", "link": {"text": "The notes", "href": "/notes/", "rest": "say the rest."}}]},
    "data": {"title": "Get the data", "about": "This is an independent project.", "items": [
        {"links": [{"text": "CSV files", "to": "panel-csv.zip"}], "text": "One file for each state."},
        {"links": [{"text": "Dictionary", "to": "dictionary.json"}, {"text": "methods", "to": "methods"}], "text": "What it means."},
        {"links": [{"text": "Code", "to": "code"}, {"text": "archive", "to": "archive"}], "text": "On GitHub."}]},
}}

MANIFEST = {
    "citation": {"text": "Carter, Nathan. 2026. SNAP County Panel. Version 2026.12.17. https://github.com/nathancrtr/snap-county-panel",
                 "url": "https://github.com/nathancrtr/snap-county-panel", "doi": None, "version": "2026.12.17"},
    "license": {"text": "The data are under CC BY 4.0, free to use.", "link": "CC BY 4.0",
                "url": "https://creativecommons.org/licenses/by/4.0/"},
    "built_from": {"panel_sha256": "4554739d1a66eabde2f2f3b59bc0c1b059790d19ca5aa6e33ddae1fe43b85150", "fns_data_as_of": "2026-11-13"},
    "downloads": {"panel.parquet": {"bytes": 31_400_000}, "panel-csv.zip": {"bytes": 7_300_000}},
    "links": {"code": "https://github.com/nathancrtr/snap-county-panel/blob/abc/",
              "archive": "https://github.com/nathancrtr/snap-county-panel-sources/blob/def/"},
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
    for s in ("How many people receive SNAP where you live", "SNAP is the federal food assistance program.", "35,812,049",
              "645,376 Jul 2026 July 2026 −11.9%", "Head S Head P Head V Head M Head C Head B", "651,309 households", "2,900,000", "Wyoming <b> 26,000", "Counts are each state's own.",
              "FNA's counts were read from snap.zip.", "The top of the report. Open the report.", "Compared. The notes say the rest.",
              "CSV files, 7.3 MB One file for each state.", "Dictionary and methods What it means.", "This is an independent project.",
              "Cite it Carter, Nathan. 2026. SNAP County Panel. Version 2026.12.17.",
              "Questions: nathan@snapcountypanel.org.", "FNA's counts as of November 13, 2026."):
        assert s in text, s
    # The citation is under "Get the data" here, and in the footer of every other page.
    assert "Cite as" not in text and "Cite as: Carter" in _read(front.footer_html(MANIFEST))[0]
    # Each state with a page linked to it, Georgia with none; a name is escaped, never markup.
    assert "/state/al/" in links and "/state/ny/" in links and "/state/None/" not in links and links.count("/state/al/") == 1
    assert "Wyoming <b>" not in page and "Wyoming &lt;b&gt;" in page
    # The methods and the archived report go to the commits the build names; the repositories to their roots.
    assert "https://github.com/nathancrtr/snap-county-panel/blob/abc/docs/methods.md" in links
    assert "https://github.com/nathancrtr/snap-county-panel-sources/blob/def/sc/2026-12-03/a%20b.pdf" in links
    assert {"https://github.com/nathancrtr/snap-county-panel", "https://github.com/nathancrtr/snap-county-panel-sources"} <= set(links)
    assert "/data/site/panel-csv.zip" in links and "/data/site/dictionary.json" in links
    # It is laid out as the home page without a script, and no other page is.
    assert '<html lang="en" data-view="home">' in page
    assert '<html lang="en" data-view="unit">' in front.unit_page(TEMPLATE, HAMILTON, OH_STATE, MANIFEST, CFF)
    assert '<html lang="en" data-view="state">' in front.state_page(TEMPLATE, STATE, MANIFEST, CFF)
    assert "data-view=" not in front.notes_page(TEMPLATE, NOTES, MANIFEST, CFF).split("<head>")[0]
    # Without a script there is no finder and no map, and the page says where the places are.
    assert "<noscript>" in page and "Finding a place by name and the map need JavaScript." in text


def test_a_bar_covers_its_months_and_says_them():
    page = front.front_page(TEMPLATE, NATIONAL, MANIFEST, CFF)
    # Ten years, 120 months. Alabama: January 2023 is month 72 and it holds 43 months.
    assert '<div class="cover" role="img" aria-label="January 2023 to July 2026, 18 of 43 months" title="January 2023 to July 2026, 18 of 43 months"><i style="left:60.00%;width:35.83%"></i></div>' in page
    # Georgia: October 2019 is month 33, 42 months; May 2023 is month 76, 38 months, some counties only.
    assert '<i style="left:27.50%;width:35.00%"></i><i class="some" style="left:63.33%;width:31.67%"></i>' in page and 'class="cover download"' in page
    # New York is cut at the axis's start, and says when it began.
    assert '<i style="left:0.00%;width:97.50%"></i><em>◂ from 2002</em>' in page


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run site/place.js")
def test_the_drawn_bars_are_the_copys():
    t = NATIONAL["home"]["table"]
    rows = [r["coverage"] for r in t["rows"]] + [[{"from": "2015-01", "to": "2016-12", "whole": True}, {"from": "2016-11", "to": "2017-02", "whole": False}]]
    script = (f"import {{ coverRuns }} from {json.dumps((ROOT / 'site' / 'place.js').as_uri())};\n"
              f"process.stdout.write(JSON.stringify({json.dumps(rows)}.map((c) => coverRuns(c, {json.dumps(t['axis'])}))));")
    drawn = json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)
    for coverage, runs in zip(rows, drawn):
        copy = front._cover({**t["rows"][0], "coverage": coverage}, t["axis"])
        assert "".join(f'<i{"" if r["whole"] else " class=" + chr(34) + "some" + chr(34)} style="left:{r["left"]:.2f}%;width:{r["width"]:.2f}%"></i>' for r in runs) in copy
    assert len(drawn[-1]) == 1  # the run that ends before the axis starts is not drawn


def test_the_drawn_pages_code_link_without_a_build_commit_is_the_repository():
    cff = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert f'const REPOSITORY = "{cff["repository-code"]}";' in (ROOT / "site" / "app.js").read_text(encoding="utf-8")


def test_the_months_the_dataset_covers_need_a_state_with_counts():
    # Wyoming, which has FNA's count alone, gives no months; Alabama and New York do.
    states = NATIONAL["home"]["states"]
    assert front.coverage(NATIONAL) == "2002-01/2026-09"
    with pytest.raises(front.FrontPageError, match="names no state with months held"):
        front.coverage({"home": {"states": [s for s in states if s["source_id"] is None]}})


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
    # The search result speaks to a reader looking for a place; the Dataset record keeps the abstract.
    assert "<title>SNAP recipients by county · SNAP County Panel</title>" in head
    assert '<meta name="description" content="See how many people &lt;receive&gt; SNAP in your county.">' in head


def test_a_shared_link_shows_the_pages_own_title_sentence_and_address_and_the_sites_picture():
    for page, title, said, path in (
            (front.front_page(TEMPLATE, NATIONAL, MANIFEST, CFF), "SNAP recipients by county", "See how many people &lt;receive&gt; SNAP in your county.", ""),
            (front.unit_page(TEMPLATE, HAMILTON, OH_STATE, MANIFEST, CFF), "SNAP recipients in Hamilton County, Ohio", "83,364 people in Hamilton County", "unit/oh/hamilton/")):
        og = dict(re.findall(r'<meta property="og:([a-z_:]+)" content="([^"]*)">', _head(page)))
        assert (og["title"], og["url"], og["site_name"], og["type"]) == (title, f"https://snapcountypanel.org/{path}", "SNAP County Panel", "website")
        assert og["description"].startswith(said)
        assert og["image"] == "https://snapcountypanel.org/share.png"
        assert '<meta name="twitter:card" content="summary_large_image">' in _head(page)
        # The picture is where the tags say it is, at the size they give (a PNG's IHDR).
        png = (ROOT / "site" / "share.png").read_bytes()
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert (int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")) == (int(og["image:width"]), int(og["image:height"])) == (1200, 630)


def test_a_template_missing_a_marker_or_holding_one_twice_is_refused():
    for bad in (TEMPLATE.replace(front.MARKERS[1], ""), TEMPLATE.replace(front.MARKERS[2], front.MARKERS[2] * 2)):
        with pytest.raises(front.FrontPageError, match="marker"):
            front.front_page(bad, NATIONAL, MANIFEST, CFF)


def test_the_page_can_be_composed_before_the_manifest_exists():
    # `site data` composes it once with no manifest, before writing anything.
    text, _, _ = _read(front.front_page(TEMPLATE, NATIONAL, {}, CFF))
    assert "35,812,049" in text and "Cite it" not in text


def test_robots_and_sitemap_name_the_pages_address():
    assert front.robots_txt(CFF).endswith("Sitemap: https://snapcountypanel.org/sitemap.xml\n")
    assert "<loc>https://snapcountypanel.org/</loc>" in front.sitemap_xml(CFF, {"": "2026-12-23"})


def test_robots_keeps_crawlers_off_the_report_form_and_nothing_else():
    # The standard library's parser takes the first rule that matches, so this holds the order too.
    robots = RobotFileParser()
    robots.parse(front.robots_txt(CFF).splitlines())
    may = lambda path: robots.can_fetch("Googlebot", f"https://snapcountypanel.org{path}")  # noqa: E731
    assert not may("/report/") and not may("/report/?state=wi&unit=55113&month=2026-11&measure=persons")
    for path in ("/", "/state/ca/", "/state/ca/flows/", "/unit/wi/55113/", "/notes/", "/app.js", "/data/site/national.json", "/sitemap.xml"):
        assert may(path), path


def test_the_sitemap_dates_a_page_by_its_newest_archived_file(monkeypatch):
    monkeypatch.setattr(front, "PAGES_CHANGED", "2026-10-01")
    paths = ["", "state/oh/", "unit/oh/hamilton/", "state/oh/flows/", "notes/", "notes/oh/", "state/al/"]
    raw = lambda day, st="oh": [{"path": f"data/raw/{st}/{day}/a 2027-01-01.pdf"}]  # noqa: E731 - a date in a file's name is no archive date
    page = lambda st, day, fna: {"source_id": st, "page": {"files": raw("2026-09-01", st) + raw(day, st), "fna_files": raw(fna, "fns")}, "flows": None}  # noqa: E731
    files = {"states/oh.json": {**page("oh", "2026-11-02", "2026-10-05"), "flows": {"panels": [{"files": raw("2026-11-20")}]}},
             "states/al.json": page("al", "2026-08-03", "2026-09-09")}
    assert front.sitemap_dates(files, paths) == {
        "": "2026-11-20", "state/oh/": "2026-11-02", "unit/oh/hamilton/": "2026-11-02", "state/oh/flows/": "2026-11-20",
        "notes/": "2026-11-20", "notes/oh/": "2026-11-02",
        # A state whose files are older than the pages' last change has the pages' day.
        "state/al/": "2026-10-01"}
    # FNA's newer file changes the state's comparison, so it dates the page too.
    files["states/al.json"] = page("al", "2026-08-03", "2026-12-22")
    assert front.sitemap_dates(files, ["state/al/"]) == {"state/al/": "2026-12-22"}


def test_the_contact_is_the_pages():
    js = (ROOT / "site" / "report.js").read_text(encoding="utf-8")
    assert f'export const CONTACT = "{front.CONTACT}";' in js


def test_sizes_round_as_the_page_does():
    # Number.toFixed and Math.round take a tie up; Python's format and round() take it to even.
    assert [front.fmt_bytes(b) for b in (2_250_000, 31_400_000, 2_500, 400)] == ["2.3 MB", "31.4 MB", "3 KB", "1 KB"]


def test_the_table_names_months_short_as_the_page_does():
    text, _, _ = _read(front.front_page(TEMPLATE, NATIONAL, MANIFEST, CFF))
    assert "Jan 2023 to Jul 2026" in text and "January 2023 to July 2026" not in text


def test_percents_round_as_the_page_does():
    assert [front.fmt_pct(v) for v in (-13.404139, 0.04, -0.04, 2.25, -2.25, None)] == ["−13.4%", "0.0%", "0.0%", "+2.3%", "−2.3%", "—"]


# A state's file, as much of it as its page's first view reads. Every value is typed here by
# hand; the rows are out of order, so the table's order is the page's (largest count first).
def _unit(uid, name, value, cj, share, label=None, place=True):
    return ({"source_unit_id": uid, "list_name": name, "name": name, "label": label, "is_place": place, "shares": []},
            {"source_unit_id": uid, "value": value, "change_12_pct": None, "change_july_pct": cj, "share_pct": share})


UNITS = [_unit("oh:hamilton", "Hamilton", 83_364, -13.0, 10.25),
         _unit("oh:cuyahoga", "Cuyahoga <b>", 162_208, -11.0, 13.2, label="covers <i> two"),
         _unit("oh:no caseworker", "No Caseworker Assigned", 20, -2.25, None, label="not a county", place=False)]
OH_FILE = {"path": "data/raw/oh/2026-11-02/PAMS October 2026.pdf", "name": "PAMS October 2026.pdf", "text": "Archived November 2, 2026", "sha256": "ab12"}


def _oh_month(month, value, fna, notes=(), file=0):
    return {"month": month, "state_value": value, "fns_value": fna, "difference_pct": None if fna is None or value is None else (value / fna - 1) * 100,
            "notes": list(notes), "files": [file]}


STATE = {
    "source_id": "oh", "name": "Ohio",
    "flows": {"link": "Applications and closures in Ohio (1 chart)", "heading": "Applications and closures", "about": "One chart for Ohio as a whole.",
              "panels": [{"id": "oh_flows", "title": "Applications in Ohio, by month"}]},
    "page": {
        "subtitle": "88 counties, from the monthly caseload summary <b>.",
        "source_sentence": "88 counties and a row, for the notes page alone.",
        "opens_on": "persons", "notes_anchor": "oh", "notes_link": "Notes on Ohio's numbers", "tab_title": "SNAP recipients in Ohio by county",
        "measures": [{"key": "persons", "label": "People", "clause": None}, {"key": "households", "label": "Households", "clause": None}],
        "row_words": {"one": "county", "many": "counties"},
        "rows": [u[0] for u in UNITS],
        "files": [{"path": OH_FILE["path"], "name": OH_FILE["name"]}],
        "fna_source": "FNA's counts in this table were read from snap.zip.", "fna_files": [{"path": "data/raw/fns/2026-11-13/snap.zip", "name": "snap.zip"}],
        "by_measure": {
            "persons": {"headline": {"month": "2026-10"}, "rows": [u[1] for u in UNITS], "files_once": None, "break_sentence": "The count shifted <i> in May.",
                        "months_caption": "Difference is how far Ohio's count is from FNA's.", "months_note": None,
                        "months": [_oh_month("2026-11", None, 1_200_000), _oh_month("2026-10", 1_222_425, 1_250_000, ["Issued late"]), _oh_month("2026-09", 1_230_000, None)]},
            "households": {"headline": {"month": "2026-10"}, "rows": [{"source_unit_id": "oh:hamilton", "value": 41_207}],
                           "months": [_oh_month("2026-10", 640_000, None)]}},
        "screen": {
            "text": "1,222,425 people in Ohio received SNAP in October 2026, 10.3 percent of residents.", "strong": ["1,222,425", "10.3 percent"],
            "changes": {"text": "Down 12.0 percent from 1,389,119 in July 2025.", "strong": ["12.0 percent"]}, "no_change": None, "why_july": "Why July 2025.",
            "source": "From the monthly caseload summary.", "archived": OH_FILE, "files": [OH_FILE],
            "months_later": "FNA has published November 2026 too.",
            "map": {"title": "Share", "steps": [], "step_of": {}, "unshaded": None, "shared": []},
            "table": {"heading": "88 counties", "caption": "Counts are for October 2026.", "doubted": ["oh:hamilton"], "note": "No share is given where X.",
                      "change": {"key": "change_july_pct", "label": "Since Jul 2025", "from_month": "2025-07"},
                      "apart": {"heading": "Counted apart from any county", "rows": {"oh:no caseworker": "cases with no caseworker"}}},
            "check": {"sentence": {"text": "In October 2026, Ohio counted 1,222,425 people, 2.2 percent below FNA's.", "strong": ["2.2 percent"]},
                      "short": {"text": "Ohio's count runs below FNA's & the cause is unconfirmed.", "strong": []},
                      "statewide": "Ohio also prints a statewide figure.",
                      "counties": {"text": "The typical county was 1.0 percent from FNA's. The widest gap is in Hamilton County (9 percent).", "strong": ["1.0 percent"],
                                   "links": [{"text": "Hamilton County", "source_unit_id": "oh:hamilton"}]}}},
    },
}

OH_NOTES = {
    "anchor": "oh", "source_id": "oh", "name": "Ohio", "title": "Notes on Ohio's numbers", "tab_title": "Notes on Ohio's SNAP counts",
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
    "title": "Notes on the numbers", "tab_title": "Notes on the SNAP counts", "description": "What to know before using the counts.",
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


def test_a_states_notes_quote_its_disclaimer_under_the_sentence_that_introduces_it():
    n = {**OH_NOTES, "parts": [*OH_NOTES["parts"], {"key": "disclaimer", "heading": "The state's disclaimer"}],
         "disclaimer": {"says": "The state asks for this.", "text": "NO WARRANTY & no other."}}
    page = front.notes_state_main(NOTES, n)
    assert "<h2>The state&#x27;s disclaimer</h2><p>The state asks for this.</p><blockquote>NO WARRANTY &amp; no other.</blockquote>" in page
    assert "<blockquote>" not in front.notes_state_main(NOTES, OH_NOTES)


def test_a_states_page_prints_its_count_every_place_every_month_and_how_it_was_checked():
    page = front.state_page(TEMPLATE, STATE, MANIFEST_ARCHIVE, CFF)
    assert not any(m in page for m in front.MARKERS)
    head = _head(page)
    assert "<title>SNAP recipients in Ohio by county · SNAP County Panel</title>" in head and head.count("<title>") == 1
    assert '<link rel="canonical" href="https://snapcountypanel.org/state/oh/">' in head
    assert ('<meta name="description" content="1,222,425 people in Ohio received SNAP in October 2026, 10.3 percent of residents. '
            'Monthly counts for 88 counties, each with the state file it was read from.">') in head
    assert "application/ld+json" not in head and '<html lang="en" data-view="state">' in page
    # The copy is shown at its own address only.
    assert 'if (path === "/state/oh/" && !oldHash' in page
    text, _, links = _read(page)
    for s in ("All states / Ohio Ohio 1,222,425 people in Ohio received SNAP in October 2026, 10.3 percent of residents. "
              "Down 12.0 percent from 1,389,119 in July 2025. Why July 2025. "
              "From the monthly caseload summary. Archived November 2, 2026. How it was checked. "
              "Applications and closures in Ohio (1 chart)",
              "88 counties Counts are for October 2026. County People Households Share of residents Since Jul 2025",
              # Largest first; a change rounds as toFixed does, a tie away from zero; no share is a dash.
              "Cuyahoga <b> Covers <i> two 162,208 — 13.2% −11.0% Hamilton in doubt 83,364 41,207 10.3% −13.0%",
              # What the state counts apart, under a heading of its own and in words of its own.
              "Counted apart from any county People Households Share of residents Since Jul 2025 "
              "No Caseworker Assigned Cases with no caseworker 20 — — −2.3% No share is given where X.",
              # What the script prints under its chart, which this copy has none of.
              "No share is given where X. The count shifted <i> in May. "
              # The charts of applications have a section of their own, each a link to its chart.
              "Applications and closures One chart for Ohio as a whole. Applications in Ohio, by month",
              # November is FNA's alone: said above the table, and no row of dashes in it.
              "Difference is how far Ohio's count is from FNA's. FNA has published November 2026 too. "
              "Month People Households Federal count (FNA) Difference Notes Source file October 2026 1,222,425 640,000 1,250,000 −2.2% Issued late PAMS October 2026.pdf",
              "September 2026 1,230,000 — — —", "FNA's counts in this table were read from snap.zip.",
              "How these counts were checked In October 2026, Ohio counted 1,222,425 people, 2.2 percent below FNA's. "
              "Ohio's count runs below FNA's & the cause is unconfirmed. Ohio also prints a statewide figure. The typical county was 1.0 percent from FNA's.",
              "What is counted 88 counties, from the monthly caseload summary <b>. Source file PAMS October 2026.pdf. Archived November 2, 2026.SHA-256 ab12",
              "Use this data", "Carter, Nathan. 2026. SNAP County Panel."):
        assert s in text, s
    # The citation is in the box, so the footer does not say it again.
    assert text.count("Carter, Nathan. 2026.") == 1 and "Cite as" not in text
    # A name is escaped, never markup.
    for raw in ("Cuyahoga <b>", "Covers <i>", "shifted <i>", "summary <b>"):
        assert raw not in page, raw
    assert "Cuyahoga &lt;b&gt;" in page
    # Every link is a path with its trailing slash; a row's id percent-encoded; a file is on GitHub.
    for href in ("/", "#checked", "/notes/oh/", "/unit/oh/cuyahoga/", "/unit/oh/hamilton/", "/unit/oh/no%20caseworker/", "/state/oh/flows/", "/state/oh/flows/#oh_flows", "/unit/oh/hamilton/?chart=checked",
                 "https://github.com/nathancrtr/snap-county-panel-sources/blob/8e9e51c/oh/2026-11-02/PAMS%20October%202026.pdf"):
        assert href in links, href
    assert not any(h and h.startswith("#/") for h in links)


def test_a_states_page_leaves_out_what_the_state_has_none_of():
    s = json.loads(json.dumps(STATE))
    x, first = s["page"]["screen"], s["page"]["by_measure"]["persons"]
    x.update(changes=None, no_change="No change is given because X.", why_july=None, months_later=None)
    x["table"].update(change=None, apart=None, note=None)
    x["check"].update(statewide=None, counties=None)
    s["flows"] = None
    del s["page"]["by_measure"]["households"]
    first["break_sentence"] = None
    first["months"] = [{**m, "fns_value": None, "difference_pct": None} for m in first["months"][1:]]
    first["files_once"] = {"text": "Every month's counts in this table were read from PAMS October 2026.pdf.", "paths": [OH_FILE["path"]]}
    text, _, links = _read(front.state_page(TEMPLATE, s, MANIFEST_ARCHIVE, CFF))
    assert "No change is given because X. From the monthly" in text and "Down 12.0" not in text
    assert "County People Share of residents Cuyahoga" in text and "Counted apart" not in text and "No Caseworker" not in text
    assert "Every month's counts in this table were read from PAMS October 2026.pdf. Month People Notes October 2026 1,222,425 Issued late" in text
    assert "snap.zip" not in text and "/state/oh/flows/" not in links


def test_a_sentence_links_the_places_it_names_and_bolds_its_figures_in_order():
    c = {"text": "Of <5, 5 are near. Ada & Co (5) is not.", "strong": ["5", "5 are"], "links": [{"text": "Ada & Co", "source_unit_id": "oh:ada"}]}
    assert front._linked_figures(c) == 'Of &lt;<b>5</b>, <b>5 are</b> near. <a href="/unit/oh/ada/?chart=checked">Ada &amp; Co</a> (5) is not.'


def test_the_notes_of_every_state_print_the_opening_the_index_and_the_glossary():
    page = front.notes_page(TEMPLATE, NOTES, MANIFEST, CFF)
    head = _head(page)
    assert "<title>Notes on the SNAP counts · SNAP County Panel</title>" in head
    assert '<link rel="canonical" href="https://snapcountypanel.org/notes/">' in head
    assert '<meta name="description" content="What to know before using the counts.">' in head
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
    assert "<title>Notes on Ohio&#x27;s SNAP counts · SNAP County Panel</title>" in head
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


def _files():
    al = {**STATE, "source_id": "al", "name": "Alabama", "flows": None, "units": []}
    ny = {**OH_STATE, "source_id": "ny", "name": "New York", "flows": None,
          "units": [{"source_unit_id": "ny:nyc"}, {"source_unit_id": "ny:albany"}]}
    oh = {**OH_STATE}
    return {"national.json": {"home": {**NATIONAL["home"], "states": [*NATIONAL["home"]["states"], _state("Ohio", "oh", 1_222_425)]}},
            "notes.json": NOTES, "states/al.json": al, "states/ny.json": ny, "states/oh.json": oh,
            "units/ny/nyc.json": {**HAMILTON, "source_unit_id": "ny:nyc"}, "units/ny/albany.json": {**HAMILTON, "source_unit_id": "ny:albany"},
            "units/oh/hamilton.json": HAMILTON}


def test_every_page_has_a_file_and_the_sitemap_names_all_but_404():
    files = _files()
    pages = front.site_pages(TEMPLATE, files, MANIFEST, CFF)
    assert sorted(pages) == ["404.html", "index.html", "notes/index.html", "notes/oh/index.html",
                             "state/al/index.html", "state/ny/index.html", "state/oh/flows/index.html", "state/oh/index.html",
                             "unit/ny/albany/index.html", "unit/ny/nyc/index.html", "unit/oh/hamilton/index.html"]
    assert "<title>SNAP recipients in Ohio by county · SNAP County Panel</title>" in pages["state/oh/index.html"]
    assert 'if (path === "/unit/ny/albany/" && !oldHash' in pages["unit/ny/albany/index.html"]
    xml = front.sitemap_xml(CFF, front.sitemap_dates(files, front.sitemap_paths(pages)))
    locs = [line.strip() for line in xml.splitlines() if "<loc>" in line]
    assert locs == [f"<url><loc>https://snapcountypanel.org/{p}</loc><lastmod>{front.PAGES_CHANGED}</lastmod></url>" for p in
                    ("", "state/al/", "state/ny/", "unit/ny/nyc/", "unit/ny/albany/", "state/oh/", "state/oh/flows/",
                     "unit/oh/hamilton/", "notes/", "notes/oh/")]
    # A state the home table gives a page and the build has no file for stops the build.
    with pytest.raises(front.FrontPageError, match="states/ny.json"):
        front.site_pages(TEMPLATE, {k: v for k, v in files.items() if k != "states/ny.json"}, MANIFEST, CFF)
    # So does a row the state lists with no file of its own.
    with pytest.raises(front.FrontPageError, match="units/ny/albany.json"):
        front.site_pages(TEMPLATE, {k: v for k, v in files.items() if k != "units/ny/albany.json"}, MANIFEST, CFF)
    # And a row whose id would need escaping in its address.
    odd = {**files, "states/ny.json": {**files["states/ny.json"], "units": [{"source_unit_id": "ny:no caseworker"}]},
           "units/ny/no caseworker.json": HAMILTON}
    with pytest.raises(front.FrontPageError, match="ny:no caseworker"):
        front.site_pages(TEMPLATE, odd, MANIFEST, CFF)


# A county's page: Ohio's state file gives the fetched files the row's months name, and the
# row's own file its months and sentences. One month has no households, one a note, one two files.
OH_FILES = [{"path": "data/raw/oh/2026-11-02/PAMS October 2026.pdf", "name": "PAMS October 2026.pdf",
             "fetched_text": "Archived November 2, 2026"},
            {"path": "data/raw/oh/2026-10-05/PAMS September 2026.pdf", "name": "PAMS September 2026.pdf",
             "fetched_text": "Archived October 5, 2026"}]
OH_STATE = {**STATE,
            "page": {**STATE["page"], "files": OH_FILES},
            "units": [{"source_unit_id": "oh:hamilton"}],
            "flows": {"title": "Applications and closures in Ohio", "tab_title": "SNAP applications and closures in Ohio", "link": "Applications and closures in Ohio (2 charts)",
                      "heading": "Applications and closures", "about": "Two charts for Ohio as a whole.",
                      "intro": "These charts are for Ohio as a whole.", "waiver_sentence": None,
                      "panels": [{"id": "oh_flows", "title": "Applications in Ohio, by month", "labels": {"applications": "Applications", "approval_rate_pct": "Approved, share"},
                                  "note": "From the state's monthly report.", "note_anchor": "oh-flows", "not_drawn": None,
                                  "files": OH_FILES, "files_text": "These figures were read from PAMS October 2026.pdf (a) and PAMS September 2026.pdf (b).",
                                  "row_notes": {"2026-09": ["Two offices did not report"]}, "marks": []},
                                 {"id": "oh_weeks", "title": "Timeliness in Ohio, by week", "labels": {"on_time_pct": "On time"},
                                  "note": "Each week is placed at its last day.", "note_anchor": "oh-weeks", "files": OH_FILES * 2, "files_text": "These figures were read from 4 archived files, listed here.", "not_drawn": "Weeks before July are not drawn.",
                                  "row_notes": {}, "marks": []}]},
            "mechanism": [{"id": "oh_flows", "period": "month", "series": ["applications"], "table": ["approval_rate_pct"],
                           "rows": [{"period": "2026-09", "period_end": None, "values": {"applications": 41_022, "approval_rate_pct": 62.25}},
                                    {"period": "2026-10", "period_end": None, "values": {"applications": None, "approval_rate_pct": 60.0}}]},
                          {"id": "oh_weeks", "period": "week", "series": ["on_time_pct"], "table": [],
                           "rows": [{"period": "2026-W45", "period_end": "2026-11-08", "values": {"on_time_pct": 96.95}}]}]}
HAMILTON = {
    "source_unit_id": "oh:hamilton",
    "is_place": True,
    "months": [{"month": "2026-09", "measure": "persons", "value": 83_000, "archive_path": "data/raw/oh/2026-10-05/PAMS September 2026.pdf"},
               {"month": "2026-09", "measure": "households", "value": None, "archive_path": "data/raw/oh/2026-10-05/PAMS September 2026.pdf"},
               {"month": "2026-10", "measure": "persons", "value": 83_364, "archive_path": "data/raw/oh/2026-11-02/PAMS October 2026.pdf"},
               {"month": "2026-10", "measure": "households", "value": 41_207, "archive_path": "data/raw/oh/2026-10-05/PAMS September 2026.pdf"}],
    "page": {"title": "Hamilton County", "state": "Ohio", "tab_title": "SNAP recipients in Hamilton County, Ohio", "label": "Includes Cincinnati <b>", "opens_on": "persons",
             "measures": [{"key": "persons", "label": "People"}, {"key": "households", "label": "Households"}],
             "notes_anchor": "oh", "notes_link": "Notes on Ohio's numbers",
             "month_notes": {"2026-09": ["Issued late"]},
             "files_once": None,
             "screen": {
                 "text": "83,364 people in Hamilton County received SNAP in October 2026, 10.3 percent of residents.", "strong": ["83,364", "10.3 percent"],
                 "qualification": "This count leaves out <b> 12 people.", "changes": None, "no_change": None, "why_july": "Why July 2025.",
                 "changes_table": {"caption": "Change to October 2026", "columns": ["Hamilton County", "Ohio"], "note": "No change is given for Ohio.",
                                   "rows": [{"label": "Since July 2025", "note": "90,000 people", "text": "−7.4%", "state_text": "−12.0%"},
                                            {"label": "Since October 2025", "note": "a year earlier, 89,000 people", "text": "−6.3%", "state_text": None}]},
                 "source": "From the county caseload summary.",
                 "archived": {"path": "data/raw/oh/2026-11-02/PAMS October 2026.pdf", "text": "Archived November 2, 2026", "name": "PAMS October 2026.pdf", "sha256": "ab12"},
                 "includes": "Counts are for the month benefits were issued.",
                 "map": {"label": "Ohio's counties, with Hamilton County marked.", "off": None, "all": "All of Ohio's counties"},
                 "facts": [{"label": "County FIPS code", "text": "39061"}],
                 "check": {"columns": ["People", "Ohio's count", "Federal count (FNA)", "Difference"], "sentence": None, "note": "One note.", "about_fna": "FNA is an agency.",
                           "rows": [{"label": "Hamilton County, July 2025", "note": "FNA's latest", "state_value": 90_000, "fna_value": 90_100, "difference": "−0.1%"},
                                    {"label": "All of Ohio, July 2025", "note": "the same month", "state_value": 1_300_000, "fna_value": 1_300_000, "difference": "the same"}],
                           "short": {"text": "Ohio's counts are within 1.2 percent of FNA's.", "strong": ["1.2 percent"]}}}},
}
MANIFEST_ARCHIVE = {**MANIFEST, "links": {**MANIFEST["links"], "archive": "https://github.com/nathancrtr/snap-county-panel-sources/blob/8e9e51c/"}}


def test_a_units_page_prints_its_answer_every_month_and_the_file_each_was_read_from():
    page = front.unit_page(TEMPLATE, HAMILTON, OH_STATE, MANIFEST_ARCHIVE, CFF)
    assert not any(m in page for m in front.MARKERS)
    head = _head(page)
    # Many counties share a name, so the title gives the state.
    assert "<title>SNAP recipients in Hamilton County, Ohio · SNAP County Panel</title>" in head
    assert '<link rel="canonical" href="https://snapcountypanel.org/unit/oh/hamilton/">' in head
    assert ('<meta name="description" content="83,364 people in Hamilton County received SNAP in October 2026, '
            '10.3 percent of residents. Monthly counts since September 2026, each with the state file it was read from.">') in head
    assert 'if (path === "/unit/oh/hamilton/" && !oldHash' in page
    text, _, links = _read(page)
    for s in ("All states / Ohio Hamilton County, Ohio Includes Cincinnati <b>.",
              "83,364 people in Hamilton County received SNAP in October 2026, 10.3 percent of residents. This count leaves out <b> 12 people.",
              # A dash where the state has no change, and the reason under the table.
              "Change to October 2026 Hamilton County Ohio Since July 2025 90,000 people −7.4% −12.0% "
              "Since October 2025 a year earlier, 89,000 people −6.3% — No change is given for Ohio. Why July 2025.",
              "From the county caseload summary. Archived November 2, 2026. How it was checked.", "All of Ohio's counties County FIPS code 39061",
              "Every month, with its source Month People Households Notes Source file",
              # Newest first; a month with two files lists both behind their count, in path order as
              # the script sorts them; no count is a dash.
              "October 2026 83,364 41,207 2 files PAMS September 2026.pdf PAMS October 2026.pdf",
              "September 2026 83,000 — Issued late PAMS September 2026.pdf",
              "How this count was checked People Ohio's count Federal count (FNA) Difference Hamilton County, July 2025 FNA's latest 90,000 90,100 −0.1%",
              "1,300,000 the same One note. Ohio's counts are within 1.2 percent of FNA's. FNA is an agency.",
              "Source file PAMS October 2026.pdf. Archived November 2, 2026.SHA-256 ab12",
              "About these counts Counts are for the month benefits were issued. More detail Notes on Ohio's numbers",
              "Use this data Download Every state, a CSV file for each, 7.3 MB · The whole panel (Parquet), 31.4 MB Cite Carter, Nathan. 2026."):
        assert s in text, s
    assert text.index("October 2026 83,364") < text.index("September 2026 83,000")
    assert "Includes Cincinnati &lt;b&gt;" in page
    assert "<b>83,364</b> people" in page and "<b>10.3 percent</b>" in page and "within <b>1.2 percent</b>" in page
    assert "leaves out &lt;b&gt; 12" in page
    # The citation is in the box and not again in the footer.
    assert text.count("Carter, Nathan") == 1
    # Each file links the archive on GitHub at the build's commit, its name escaped, its fetch date its title.
    href = "https://github.com/nathancrtr/snap-county-panel-sources/blob/8e9e51c/oh/2026-11-02/PAMS%20October%202026.pdf"
    assert href in links
    assert 'title="PAMS October 2026.pdf. Archived November 2, 2026"' in page
    for h in ("/", "/state/oh/", "/state/oh/?chart=rows", "#checked", "/notes/oh/"):
        assert h in links, h
    assert all(f'id="{i}"' in page for i in ("facts", "months", "checked", "use"))


def test_a_units_page_whose_months_share_one_file_names_it_once_and_without_an_archive_address_unlinked():
    u = json.loads(json.dumps(HAMILTON))
    u["page"]["files_once"] = {"paths": ["data/raw/oh/2026-11-02/PAMS October 2026.pdf"],
                               "text": "Every month's counts in this table were read from PAMS October 2026.pdf, archived November 2, 2026."}
    page = front.unit_page(TEMPLATE, u, OH_STATE, {**MANIFEST, "links": {"code": MANIFEST["links"]["code"]}}, CFF)
    text, _, links = _read(page)
    assert "Every month's counts in this table were read from PAMS October 2026.pdf, archived November 2, 2026." in text
    assert "Month People Households Notes October 2026" in text and "Notes Source file" not in text
    # With no archive address in the manifest the name is printed and links nowhere.
    assert not any(h and "PAMS" in h for h in links)


def test_a_states_applications_and_closures_print_every_panels_table():
    page = front.flows_page(TEMPLATE, OH_STATE, MANIFEST, CFF)
    # Every figure leads to its file: each panel names its files, or lists them where there are many.
    assert re.search(r'These figures were read from <a href="[^"]*PAMS%20October%202026\.pdf"[^>]*>PAMS October 2026\.pdf</a> \(a\)', page)
    assert "read from 4 archived files, listed here.</p>" in page and "<summary>4 files</summary>" in page
    head = _head(page)
    assert "<title>SNAP applications and closures in Ohio · SNAP County Panel</title>" in head
    assert '<link rel="canonical" href="https://snapcountypanel.org/state/oh/flows/">' in head
    assert ('<meta name="description" content="SNAP applications and closures in Ohio: Applications in Ohio, by month; '
            'Timeliness in Ohio, by week.">') in head
    assert 'if (path === "/state/oh/flows/" && !oldHash' in page
    text, _, links = _read(page)
    for s in ("All states / Ohio / Applications and closures in Ohio", "These charts are for Ohio as a whole.",
              "Applications in Ohio, by month From the state's monthly report. Notes on Ohio's numbers.",
              # Newest first; a share to one decimal as toFixed rounds it; no count is a dash.
              "Month Applications Approved, share Notes October 2026 — 60.0% September 2026 41,022 62.3% Two offices did not report",
              "Week ending On time Notes November 8, 2026 97.0%", "Weeks before July are not drawn.",
              "Ohio Notes on Ohio's numbers"):
        assert s in text, s
    for h in ("/state/oh/", "/notes/oh/", "/notes/oh/?chart=oh-flows", "/notes/oh/?chart=oh-weeks"):
        assert h in links, h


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


def _months_back(n, end=(2026, 10)):
    y, m = end
    out = []
    for _ in range(n):
        out.append(f"{y}-{m:02d}")
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out


def test_a_units_description_says_its_first_month_and_how_many_it_has_where_some_are_missing():
    row = lambda month, value, measure="persons": {"month": month, "measure": measure, "value": value}  # noqa: E731
    says = lambda months, **over: front.unit_description({**HAMILTON, "months": months, **over}).split("residents.")[1].strip()  # noqa: E731
    # A month with no count, or with a count of households alone, is not the first with a count of people.
    before = [row("2026-07", None), row("2026-07", 41_000, "households"), row("2026-08", None)]
    whole = [*before, row("2026-09", 1), row("2026-10", 2)]
    assert says(whole) == "Monthly counts since September 2026, each with the state file it was read from."
    # A gap: the count of months is said, and nothing claims an unbroken series.
    gap = [row("2025-11", 1), row("2025-12", None), row("2026-02", 0), row("2026-03", 3)]
    assert says(gap) == "Counts for 3 of the 5 months since November 2025, each with the state file it was read from."
    assert says(whole, is_place=False) == "" and says(before) == ""


def test_a_states_description_never_cuts_a_list_of_places_short():
    says = lambda subtitle: front.state_description({**STATE, "page": {**STATE["page"], "subtitle": subtitle}})  # noqa: E731
    assert says("72 counties and eight tribes, plus others, from the agency.").endswith("Monthly counts for 72 counties and eight tribes, each with the state file it was read from.")
    for bad in ("55 counties, two tribes, and one city, from the agency.", "114 counties, the City of St. Louis, and two tribes, from the agency.", "The agency's 55 counties, from its report.", None):
        with pytest.raises(front.FrontPageError, match=r"\[oh\] the subtitle"):
            says(bad)


def test_a_units_page_prints_every_month_not_the_scripts_first_24():
    # The drawn table shows 24 months and a button for the rest; the copy holds every one.
    months = _months_back(30)
    u = json.loads(json.dumps(HAMILTON))
    u["months"] = [{"month": m, "measure": "persons", "value": 80_000 + i, "archive_path": OH_FILES[0]["path"]} for i, m in enumerate(months)]
    page = front.unit_page(TEMPLATE, u, OH_STATE, MANIFEST_ARCHIVE, CFF)
    section = page.split('id="months"', 1)[1].split("</section>", 1)[0]
    assert section.count("<tr>") == 1 + 30
    text, _, _ = _read(page)
    assert "May 2024 80,029" in text and text.index("October 2026 80,000") < text.index("May 2024 80,029")


def test_a_units_page_says_one_change_or_why_there_is_none_and_one_check_in_a_sentence():
    u = json.loads(json.dumps(HAMILTON))
    x = u["page"]["screen"]
    x |= {"changes_table": None, "changes": {"text": "Down 7.4 percent from 90,000 people in July 2025.", "strong": ["7.4 percent"]}, "qualification": None}
    x["map"]["off"] = "Hamilton is not on the map."
    u["page"]["label"] = "Two sentences. The last has its period."
    x["check"] |= {"rows": None, "note": None, "sentence": {"text": "Ohio counted 5 and FNA 6.", "strong": ["5", "6"]}}
    page = front.unit_page(TEMPLATE, u, OH_STATE, MANIFEST_ARCHIVE, CFF)
    assert '<p class="change-line">Down <b>7.4 percent</b> from 90,000' in page and "Ohio counted <b>5</b> and FNA <b>6</b>." in page
    assert "Hamilton is not on the map. <a " in page and "its period.</p>" in page
    assert not any(c in page for c in ("<table class=\"change-table", "<table class=\"check-table", 'class="qualify"', "None"))
    # A row with no count in any month says so, and has no file to link and nothing to compare.
    x |= {"changes": None, "why_july": None, "archived": None, "source": None, "includes": None, "facts": [], "no_change": "No change is given."}
    page = front.unit_page(TEMPLATE, u, OH_STATE, MANIFEST_ARCHIVE, CFF)
    text, _, _ = _read(page)
    assert "No change is given." in text and "Archived" not in text and "SHA-256" not in text and "None" not in page and "place-facts" not in page


def test_the_files_once_sentence_links_its_file_on_github():
    u = json.loads(json.dumps(HAMILTON))
    u["page"]["files_once"] = {"paths": [OH_FILES[0]["path"]],
                               "text": "Every month's counts in this table were read from PAMS October 2026.pdf, archived November 2, 2026."}
    _, _, links = _read(front.unit_page(TEMPLATE, u, OH_STATE, MANIFEST_ARCHIVE, CFF))
    assert "https://github.com/nathancrtr/snap-county-panel-sources/blob/8e9e51c/oh/2026-11-02/PAMS%20October%202026.pdf" in links


def test_a_flows_panel_prints_every_month_and_a_negative_count_with_a_true_minus():
    s = json.loads(json.dumps(OH_STATE))
    months = _months_back(30)
    s["mechanism"][0]["rows"] = [{"period": m, "period_end": None, "values": {"applications": -40_312 if i == 0 else 1_000 + i, "approval_rate_pct": None}}
                                 for i, m in enumerate(reversed(months))]
    page = front.flows_page(TEMPLATE, s, MANIFEST, CFF)
    section = page.split('id="oh_flows"', 1)[1].split("</section>", 1)[0]
    assert section.count("<tr>") == 1 + 30
    text, _, _ = _read(page)
    # The oldest month is there, its negative count printed as d3's ",d" prints it.
    assert "May 2024 −40,312" in text and "-40,312" not in text


def test_the_script_titles_a_page_and_its_sections_as_the_copy_does():
    # The drawn page replaces the copy's title and headings, so the two must agree or they
    # change under the reader when the script runs.
    app = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    # Each view's title is the build's, the one the copy has; only the report form's is its own.
    titles = {name: re.findall(r"\n(?:  |    )return (\w+\.\w+);", app.split(f"function build{name}(", 1)[1].split("\n}\n", 1)[0] + "\n")
              for name in ("Home", "State", "Unit", "Flows", "Notes")}
    assert titles == {"Home": ["home.tab_title"], "State": ["page.tab_title"], "Unit": ["page.tab_title"], "Flows": ["f.tab_title"],
                      "Notes": ["n.tab_title", "notes.tab_title"]}
    assert "document.title = `${title ?? \"SNAP\"} · SNAP County Panel`;" in app
    assert f'tableBits("{front.MONTHS_HEADING}"' in app and f'h("h2", {{}}, "{front.CHECKED_HEADING}")' in app
    state = app.split("function buildState", 1)[1].split("\nfunction ", 1)[0]
    assert f'h("h2", {{}}, "{front.STATE_CHECKED_HEADING}")' in state
    for label in ("People", "Households", "Share of residents", "What is counted", "More detail"):
        assert f'"{label}"' in state and label in _read(front.state_page(TEMPLATE, STATE, MANIFEST, CFF))[0], label
    assert "const USE_DOWNLOADS = [" + ", ".join(f'["{f}", "{t}"]' for f, t in front.USE_DOWNLOADS) + "];" in app


def test_the_state_pages_styles_are_its_own_and_not_the_home_pages():
    # The map's key once took the class of the home page's three steps, and set their paragraphs in five narrow columns.
    app = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    state = app.split("function buildState", 1)[1].split("\nfunction ", 1)[0]
    used = {c for names in re.findall(r'class: "([^"]+)"', state) for c in names.split()}
    home = {c for names in re.findall(r'class="([^"]+)"', front.main_html(NATIONAL, MANIFEST, CFF)) for c in names.split()}
    assert "map-key" in used and "steps" in home
    assert used & home <= {"sec", "small-print", "table-note", "chart-note", "count-line", "wide-only", "name", "mark", "num"}, used & home
    assert css.count("{") == css.count("}")


def test_the_download_at_the_foot_of_a_states_page_is_every_place():
    # It is far from the table, and would otherwise hold only what a step or a filter had left in it.
    app = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    assert re.search(r"useBox\(manifest, \[downloadLink\(table, rowsCsv, [^\n]*?\(CSV\)`, true\)", app)
    table = (ROOT / "site" / "table.js").read_text(encoding="utf-8")
    assert "const shown = whole ? [...rows, ...(apart?.rows ?? [])]" in table and "table.csv(whole)" in table


def test_the_glossary_keeps_each_definition_beside_its_terms():
    # A definition with several terms beside it once pushed the next term into the definitions' column.
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    assert ".glossary dt { grid-column: 1;" in css and ".glossary dd { grid-column: 2;" in css
    phone = css.split(".glossary { grid-template-columns: 1fr;", 1)[1]
    assert ".glossary dd { grid-column: 1;" in phone[:120]
