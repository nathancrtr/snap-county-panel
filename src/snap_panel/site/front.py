"""The page as HTML a reader without JavaScript, a search engine or an agent can read: for each
address with a file of its own (decided 2026-12-18), `site/index.html` with that page's first
view, its footer and its metadata written in, and the robots.txt, sitemap.xml and 404.html served
beside them. The addresses are the home page (`/`), each state's page (`/state/<st>/`), its
applications and closures (`/state/<st>/flows/`) where it has them, each county's or office's page
(`/unit/<st>/<id>/`), the notes on the numbers (`/notes/`) and each state's notes
(`/notes/<st>/`); every other address is served 404.html, the template with nothing written in,
and the script draws it (Not found, or the report form).

Every sentence and figure printed here is one the page already prints, read from the same
national.json, states/<st>.json, notes.json and manifest.json and formatted as site/format.js
formats it, so the HTML says nothing the drawn page does not. The page's script replaces <main>
and the footer when it draws; until then, and for anything that does not run it, this is the
page. The home page's metadata (the description, the canonical address and the schema.org
Dataset record) comes from CITATION.cff, so a release cannot leave it stale."""
from __future__ import annotations

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from urllib.parse import quote

# The markers site/index.html holds where the build writes; each must appear exactly once. The
# last sits in the template's inline script, which shows the copy only at the address written there.
MARKERS = ("<!-- static:head -->", "<!-- static:main -->", "<!-- static:footer -->", "<!-- static:path -->")
# The page's name, and the template's title, which each page but the home page replaces with its
# own as site/app.js render sets document.title: the view's title, then this.
SITE_NAME = "SNAP County Panel"
TITLE = f"<title>{SITE_NAME}</title>"

# The picture a shared link shows, drawn by scripts/share_image.py, and its size and words.
SHARE_IMAGE = ("share.png", 1200, 630, "SNAP County Panel: how many people receive SNAP, by county, over a map of the states and counties it covers")
# The day the pages themselves last changed enough to be read again (their layout, titles or
# wording): changed by hand with them, since the sitemap's dates otherwise follow the archive's.
PAGES_CHANGED = "2026-12-23"

# The template's opening tag, which the home page's copy adds its view to.
HTML_TAG = '<html lang="en">'

# The page's contact address, as site/report.js prints it (tests/test_site_front.py holds the two equal).
CONTACT = "nathan@snapcountypanel.org"

# Where a download is served, under the page's root.
DATA = "/data/site/"
DOWNLOADS = (  # (file, schema.org encodingFormat)
    ("panel.parquet", "application/vnd.apache.parquet"),
    ("panel-csv.zip", "application/zip"),
    ("dictionary.json", "application/json"),
    ("fetch_log.jsonl", "application/jsonl"),
)

# Where the page sets two elements apart by layout alone (a block label under a name, flex links,
# a glossary code on its own line), the HTML puts a space between them, which the layout does not
# draw, so a reader of the text without the styles (a search engine, an agent) gets two words.
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


class FrontPageError(ValueError):
    pass


def _e(s: object) -> str:
    return escape(str(s), quote=True)


def fmt_int(v: int | None) -> str:
    """As site/format.js fmtInt (d3's ",d"): thousands separators, a true minus sign."""
    return "—" if v is None else f"{v:,}".replace("-", "−")


def fmt_pct(v: float | None) -> str:
    """As site/format.js fmtPct: a signed percent to one decimal with a true minus sign."""
    if v is None:
        return "—"
    # Number.toFixed rounds the float's exact value half away from zero; Python's round() is half to even.
    r = Decimal(v).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if r == 0:
        return "0.0%"
    return f"{'+' if r > 0 else '−'}{abs(r)}%"


def fmt_month(m: str | None) -> str:
    return f"{MONTHS[int(m[5:7]) - 1]} {m[:4]}" if m else ""


def fmt_date(d: str | None) -> str:
    return f"{MONTHS[int(d[5:7]) - 1]} {int(d[8:10])}, {d[:4]}" if d else ""


def fmt_bytes(b: int) -> str:
    """As site/format.js fmtBytes, rounding as toFixed and Math.round do: a tie goes up."""
    if b >= 1e6:
        return f"{Decimal(b / 1e6).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)} MB"
    return f"{max(1, int(Decimal(b / 1e3).quantize(Decimal('1'), rounding=ROUND_HALF_UP)))} KB"


def fmt_fixed(v: float, digits: int = 1) -> str:
    """As Number.toFixed: the float's exact value rounded half away from zero."""
    return str(Decimal(v).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def fmt_share(v: float | None) -> str:
    """As site/format.js fmtShare: a share already in percent, to one decimal."""
    return "—" if v is None else f"{fmt_fixed(v)}%"


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def fmt_month_short(m: str | None) -> str:
    return f"{MONTHS[int(m[5:7]) - 1][:3]} {m[:4]}" if m else ""


def short_months(text: str | None, *months: str | None) -> str:
    """As site/app.js shortMonths: each month named in full in the text, named short."""
    text = text or ""
    for m in months:
        if m:
            text = text.replace(fmt_month(m), fmt_month_short(m))
    return text


def site_url(cff: dict) -> str:
    url = cff.get("url")
    if not url:
        raise FrontPageError("CITATION.cff has no url, the page's address")
    return url.rstrip("/") + "/"


def methods_href(manifest: dict, cff: dict) -> str:
    code = (manifest.get("links") or {}).get("code")
    return f"{code}docs/methods.md" if code else f"{cff['repository-code'].rstrip('/')}/blob/main/docs/methods.md"


def head(national: dict, manifest: dict, cff: dict) -> str:
    """The description, the canonical address, what a shared link shows, and the Dataset record."""
    home = national["home"]
    return "\n  ".join([
        page_head(cff, "/", home["tab_title"], home["description"]),
        '<script type="application/ld+json">',
        json.dumps(dataset_record(national, manifest, cff), ensure_ascii=False, indent=1).replace("</", "<\\/"),
        "</script>",
    ])


def coverage(national: dict) -> str:
    """The months the panel's state series span, first to last, as ISO 8601."""
    held = [s for s in national["home"]["states"] if s.get("source_id") and s.get("first") and s.get("last")]
    if not held:
        raise FrontPageError("national.json names no state with months held")
    return f"{min(s['first'] for s in held)}/{max(s['last'] for s in held)}"


def dataset_record(national: dict, manifest: dict, cff: dict) -> dict:
    """The schema.org Dataset record Google's Dataset Search reads (developers.google.com,
    "Dataset structured data", read 2026-12-18): name and description required; the rest
    recommended. The DOI is given only where CITATION.cff has one."""
    from snap_panel.site.data import LICENSE_NAMES

    url = site_url(cff)
    record = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": cff["title"],
        "alternateName": "SNAP County Panel",
        "description": " ".join(cff["abstract"].split()),
        "url": url,
        "creator": [{"@type": "Person", "givenName": a["given-names"], "familyName": a["family-names"],
                     "name": f"{a['given-names']} {a['family-names']}"} for a in cff.get("authors") or []],
        "license": LICENSE_NAMES["CC-BY-4.0"][1],
        "isAccessibleForFree": True,
        "keywords": list(cff.get("keywords") or []),
        "temporalCoverage": coverage(national),
        "spatialCoverage": {"@type": "Place", "name": "United States"},
        "distribution": [{"@type": "DataDownload", "name": f, "encodingFormat": fmt, "contentUrl": f"{url.rstrip('/')}{DATA}{f}"}
                         for f, fmt in DOWNLOADS],
    }
    if cff.get("version") is not None:
        record["version"] = str(cff["version"])
        record["datePublished"] = str(cff["date-released"])
    if cff.get("doi"):
        record["identifier"] = f"https://doi.org/{cff['doi']}"
    return record


def _bold(text: str, figures: list[str]) -> str:
    """As site/app.js boldFigures: a sentence, its figures (found in order) in bold."""
    out, at = [], 0
    for f in figures:
        i = text.find(f, at)
        if i >= 0:
            out.append(f"{_e(text[at:i])}<b>{_e(f)}</b>")
            at = i + len(f)
    return "".join(out) + _e(text[at:])


def _index(m: str) -> int:
    return int(m[:4]) * 12 + int(m[5:7]) - 1


def _cover(r: dict, axis: dict) -> str:
    """A home table's bar, as site/app.js coverageBar draws it."""
    start = _index(axis["start"])
    span = _index(axis["end"]) + 1 - start
    at = lambda i: max(0.0, 100 * (i - start) / span)
    said = _e(", ".join(x for x in (r["held"], r.get("held_count")) if x))
    runs = "".join(f'<i{"" if run["whole"] else " class=\"some\""} style="left:{at(_index(run["from"])):.2f}%;'
                   f'width:{at(_index(run["to"]) + 1) - at(_index(run["from"])):.2f}%"></i>'
                   for run in r["coverage"] if _index(run["to"]) >= start)
    before = f"<em>◂ {_e(r['from_before'])}</em>" if r.get("from_before") else ""
    return f'<div class="cover{"" if r.get("source_id") else " download"}" role="img" aria-label="{said}" title="{said}">{runs}{before}</div>'


def _repo(url: str | None) -> str | None:
    return url.split("/blob/")[0] if url else None


def main_html(national: dict, manifest: dict, cff: dict) -> str:
    """The home page as site/app.js buildHome prints it, less the finder and the map, which need
    the script; the room the two take is kept where a script will draw them (style.css)."""
    home = national["home"]
    out = ['<div class="first"><div class="first-text">',
           f"<h1>{_e(home['heading'])}</h1>",
           f'<p class="opening">{_e(home["opening"])}</p>',
           '<noscript><p class="tries">Finding a place by name and the map need JavaScript. Each state below links to a page that '
           "lists its counties, regions, or offices.</p></noscript>",
           '</div><div class="map-room"></div></div>']

    t = home["table"]
    axis, c = t["axis"], t["columns"]
    start, span = _index(axis["start"]), _index(axis["end"]) + 1 - _index(axis["start"])
    years = "".join(f'<span style="left:{100 * (_index(f"{y}-01") - start) / span:.2f}%">{y}</span>' for y in axis["years"])
    nat = home["national"]
    out += [f'<section class="sec" id="states"><h2>{_e(t["title"])}</h2>',
            f'<p class="lede">{_bold(nat["text"], nat["strong"])}</p>',
            '<div class="states-table"><div class="tbl"><table><thead><tr><th scope="col" class="name">'
            f'{_e(c["state"])}</th><th scope="col" class="full-only">{_e(c["places"])}</th>',
            f'<th scope="col" class="num">{_e(c["value"])}</th><th scope="col" class="wide-only">{_e(c["month"])}</th>',
            f'<th scope="col" class="num wide-only">{_e(c["change"])}</th>',
            f'<th scope="col" class="wide-only cover-col">{_e(c["coverage"])}<span class="cover-years" aria-hidden="true">{years}</span></th></tr></thead><tbody>']
    for r in t["rows"]:
        name = f'<a href="{_e(state_path(r["source_id"]))}">{_e(r["name"])}</a>' if r.get("source_id") else _e(r["name"])
        held = ", ".join(x for x in (short_months(r["held"], r["coverage"][0]["from"], r["coverage"][-1]["to"]), r.get("held_count")) if x)
        noun = "" if r["noun"] == "people" else f' <span class="sub">{_e(r["noun"])}</span>'
        out.append(f'<tr><th scope="row" class="name">{name} <span class="sub mid-only">{_e(r["county_data"])}</span> '
                   f'<span class="sub narrow-only">{_e(held)}</span></th>'
                   f'<td class="full-only">{_e(r["county_data"])}</td>'
                   f'<td class="num">{_e(fmt_int(r["value"]))}{noun} <span class="sub narrow-only">{_e(short_months(r["month_label"], r["month"]))}</span></td>'
                   f'<td class="wide-only nowrap">{_e(fmt_month(r["month"]))}</td>'
                   f'<td class="num wide-only">{_e(fmt_pct(r["change_july_pct"]))}</td>'
                   f'<td class="wide-only cover-col">{_cover(r, axis)}</td></tr>')
    out += ["</tbody></table></div></div>", f'<p class="table-note under"><span class="wide-only">{_e(t["note"])} </span>{_e(t["compares"])}</p>']
    rest = home.get("rest")
    if rest:
        out += [f'<div class="rest"><h3>{_e(rest["title"])}</h3><p class="lede">{_e(rest["text"])}</p><ul>',
                "".join(f'<li><span>{_e(r["name"])}</span> <span>{_e(r["text"])}</span></li>' for r in rest["rows"]), "</ul></div>"]
    if home.get("fna_source"):
        out.append(f'<p class="table-note under">{_e(home["fna_source"])}</p>')
    out.append("</section>")

    ex = home.get("source_example")
    if ex:
        im = ex["image"]
        marks = "".join(f'<i class="{_e(m["kind"])}" style="left:{m["left"]}%;top:{m["top"]}%;width:{m["width"]}%;height:{m["height"]}%"></i>' for m in im["marks"])
        href = archive_href(ex["path"], manifest)
        opened = f'<a href="{_e(href)}">{_e(ex["link"])}</a>.' if href else ""
        out += [f'<section class="sec" id="source"><h2>{_e(ex["title"])}</h2><div class="source-row"><figure><div class="sheet">',
                f'<img src="{_e(im["src"])}" alt="{_e(im["alt"])}" width="{im["width"]}" height="{im["height"]}" loading="lazy">{marks}</div>',
                f'<figcaption>{_e(ex["caption"])} {opened}</figcaption></figure><ol class="steps">']
        for x in ex["steps"]:
            link = f' <a href="{_e(x["link"]["href"])}">{_e(x["link"]["text"])}</a> {_e(x["link"]["rest"])}' if x.get("link") else ""
            out.append(f'<li><h3>{_e(x["head"])}</h3><p>{_e(x["text"])}{link}</p></li>')
        out.append("</ol></div></section>")

    d = home["data"]
    held = manifest.get("downloads") or {}
    links = manifest.get("links") or {}
    to = {"methods": methods_href(manifest, cff), "code": _repo(links.get("code")) or cff["repository-code"], "archive": _repo(links.get("archive"))}

    def link(x: dict) -> str:
        href = to[x["to"]] if x["to"] in to else DATA + x["to"]
        a = f'<a href="{_e(href)}"{" download" if x["to"] in held else ""}>{_e(x["text"])}</a>' if href else _e(x["text"])
        return a + (f", {fmt_bytes(held[x['to']]['bytes'])}" if x["to"] in held else "")

    out.append(f'<section class="sec" id="data"><h2>{_e(d["title"])}</h2><dl class="get">')
    out += [f"<dt>{' and '.join(link(x) for x in i['links'])}</dt><dd>{_e(i['text'])}</dd>" for i in d["items"]]
    cite = manifest.get("citation")
    if cite:
        out.append(f'<dt>Cite it</dt><dd>{_e(cite["text"][: -len(cite["url"])])}<a href="{_e(cite["url"])}">{_e(cite["url"])}</a></dd>')
    out.append(f'</dl><p class="table-note under">{_e(d["about"])}</p></section>')
    return "\n".join(out)


def footer_html(manifest: dict, cited: bool = False) -> str:
    """The footer as the page draws it, less the report link and the theme control, which need
    the script: the cite line (unless the page has `cited` it already, as the home page and a county's do), the
    license, the contact and the build."""
    out = []
    cite = None if cited else manifest.get("citation")
    if cite:
        lead = cite["text"][: -len(cite["url"])]
        out.append(f'<p class="cite">Cite as: {_e(lead)}<a href="{_e(cite["url"])}">{_e(cite["url"])}</a></p>')
    lic = manifest.get("license")
    if lic:
        before, after = lic["text"].split(lic["link"], 1)
        out.append(f'<p>{_e(before)}<a href="{_e(lic["url"])}">{_e(lic["link"])}</a>{_e(after)} '
                   f'Questions: <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>')
    built = manifest.get("built_from")
    if built:
        out.append(f'<p>Built from <a href="{DATA}panel.parquet" title="{_e(built["panel_sha256"])}">panel.parquet '
                   f'{_e(built["panel_sha256"][:12])}</a>; FNA\'s counts as of {_e(fmt_date(built["fns_data_as_of"]))}.</p>')
    return "\n".join(out)


# A path written into the template's inline script, inside a string: only these characters.
PATH = re.compile(r"/(?:[a-z0-9_-]+/)*")


def state_path(st: str) -> str:
    return f"/state/{st}/"


def unit_path(uid: str) -> str:
    """A row's page, as site/app.js unitHash names it: the state, then the id after the first
    colon, percent-encoded as encodeURIComponent would."""
    st, _, rest = uid.partition(":")
    return f"/unit/{st}/{quote(rest, safe="-_.!~*'()")}/"


def notes_path(anchor: str | None = None, chart: str | None = None) -> str:
    return f"/notes/{anchor}/" if anchor else f"/notes/?chart={quote(chart, safe='-_')}" if chart else "/notes/"


def page_head(cff: dict, path: str, title: str, description: str) -> str:
    """A page's description, its canonical address, and what a link to it shows where it is shared
    (the Open Graph properties, ogp.me, and the one X reads for the picture's size)."""
    said, url = _e(" ".join(description.split())), _e(site_url(cff) + path[1:])
    file, width, height, alt = SHARE_IMAGE
    shared = (("type", "website"), ("site_name", SITE_NAME), ("title", _e(title)), ("description", said), ("url", url),
              ("image", _e(site_url(cff) + file)), ("image:width", width), ("image:height", height), ("image:alt", _e(alt)))
    return "\n  ".join([
        f'<meta name="description" content="{said}">',
        f'<link rel="canonical" href="{url}">',
        *(f'<meta property="og:{k}" content="{v}">' for k, v in shared),
        '<meta name="twitter:card" content="summary_large_image">',
    ])


def crumbs(*parts: tuple[str, str] | str) -> str:
    """As site/app.js crumbs: each part a link but the last, which is the page."""
    bits = [f'<a href="{_e(p[0])}">{_e(p[1])}</a>' if isinstance(p, tuple) else f'<span aria-current="page">{_e(p)}</span>'
            for p in parts]
    return f'<nav class="crumbs" aria-label="Breadcrumb">{" / ".join(bits)}</nav>'


def _table(head: list[tuple], rows: list[list[str]], label: str | None = None, cls: str | None = None,
           first: str | None = None) -> str:
    """A table of every row, the first cell heading its row, a number's cells marked as
    site/table.js marks them, inside the `tbl` the page's styles read, the first column of the
    class `first` the drawn table gives it (`name`, `month`). A heading is its text, whether its
    column holds numbers and, where a phone leaves the column out, `wide-only`. The cells are HTML already escaped."""
    named = [" ".join(filter(None, ["num" if n else first if i == 0 else None, *more])) for i, (_, n, *more) in enumerate(head)]
    num = [f' class="{c}"' if c else "" for c in named]
    th = "".join(f'<th scope="col"{num[i]}>{_e(h)}</th>' for i, (h, *_) in enumerate(head))
    body = "".join("<tr>" + "".join(f'<th scope="row"{num[i]}>{c}</th>' if i == 0 else f"<td{num[i]}>{c}</td>"
                                    for i, c in enumerate(r)) + "</tr>"
                   for r in rows)
    attrs = (f' class="{cls}"' if cls else "") + (f' aria-label="{_e(label)}"' if label else "")
    return f'<div class="table-wrap tbl"><table{attrs}><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


# --- a state ------------------------------------------------------------------------------


def state_main(s: dict, manifest: dict) -> str:
    """A state's page as site/app.js buildState draws it: the count, the change and the source; every
    place in the table, with what the state counts apart from any of them under its own heading; every
    month beside FNA's count; how the counts were checked; and the downloads and citation. Less the
    map, the chart and the controls. A file links to the archive on GitHub, as in `unit_main`."""
    page = s["page"]
    x, first = page["screen"], page["by_measure"][page["opens_on"]]
    hm = first["headline"]["month"]
    small = lambda t: f'<p class="small-print">{_e(t)}</p>' if t else ""  # noqa: E731
    flows, flows_href = s.get("flows"), f'{state_path(s["source_id"])}flows/'

    def linked(f: dict, text: str) -> str:
        href = archive_href(f["path"], manifest) if f["path"] else None
        return f'<a href="{_e(href)}">{_e(text)}</a>' if href else _e(text)

    source = [_e(x["source"]) if x["source"] else "", f'{linked(x["archived"], x["archived"]["text"])}.' if x["archived"] else "",
              '<a href="#checked">How it was checked</a>.']
    out = ['<div class="state-first"><div class="state-said">', crumbs(("/?chart=states", "All states"), s["name"]), f"<h1>{_e(s['name'])}</h1>",
           _said(x, "count-line"), _said(x["changes"], "change-line"), small(x["why_july"]), small(x["no_change"]),
           f'<p class="small-print source">{" ".join(p for p in source if p)}</p>',
           f'<p class="also"><a href="{_e(flows_href)}">{_e(flows["link"])}</a></p>' if flows else "", "</div>"]

    info = {r["source_unit_id"]: r for r in page["rows"]}
    table, apart = x["table"], x["table"]["apart"]
    also = page["by_measure"].get("households")
    households = {r["source_unit_id"]: r["value"] for r in also["rows"]} if also and also["headline"]["month"] == hm else {}
    rows = sorted(({**info[r["source_unit_id"]], **r} for r in first["rows"]), key=lambda r: -(r["value"] if r["value"] is not None else -1))
    has_share = any(r["share_pct"] is not None for r in rows if r["is_place"])
    head = [(cap(page["row_words"]["one"]), False), ("People", True), *([("Households", True, "wide-only")] if households else []),
            *([("Share of residents", True)] if has_share else []), *([(table["change"]["label"], True)] if table["change"] else [])]

    def cells(r: dict, label: str | None) -> list[str]:
        name = (f'<a href="{_e(unit_path(r["source_unit_id"]))}">{_e(r["list_name"])}</a>'
                + (' <span class="sub-inline">in doubt</span>' if r["source_unit_id"] in table["doubted"] else "")
                + (f' <span class="mark">{_e(cap(label))}</span>' if label else ""))
        return [name, _e(fmt_int(r["value"])), *([_e(fmt_int(households.get(r["source_unit_id"])))] if households else []),
                *([_e(fmt_share(r["share_pct"]))] if has_share else []), *([_e(fmt_pct(r[table["change"]["key"]]))] if table["change"] else [])]

    out += [f'<section class="state-rows" id="rows"><h2>{_e(table["heading"])}</h2>', small(table["caption"]),
            _table(head, [cells(r, r["label"]) for r in rows if r["is_place"]], label=table["heading"], first="name")]
    if apart:
        out.append(_table([(apart["heading"], False), *head[1:]],
                          [cells(r, apart["rows"][r["source_unit_id"]]) for r in rows if r["source_unit_id"] in apart["rows"]], label=apart["heading"], first="name"))
    out += [small(table["note"]), "</section></div>"]
    if first["break_sentence"]:
        out.append(f'<p class="chart-note">{_e(first["break_sentence"])}</p>')
    if flows:
        out.append(f'<section class="sec" id="flows"><h2>{_e(flows["heading"])}</h2><p>{_e(flows["about"])}</p><ul class="chart-list">'
                   + "".join(f'<li><a href="{_e(flows_href)}#{_e(p["id"])}">{_e(p["title"])}</a></li>' for p in flows["panels"]) + "</ul></section>")

    once, with_fna = first["files_once"], any(m["fns_value"] is not None for m in first["months"])
    their = {m["month"]: m["state_value"] for m in also["months"]} if also else {}
    head = [("Month", False), ("People", True), *([("Households", True, "wide-only")] if also else []),
            *([("Federal count (FNA)", True), ("Difference", True)] if with_fna else []), ("Notes", False), *([] if once else [("Source file", False)])]
    body = [[_e(fmt_month(m["month"])), _e(fmt_int(m["state_value"])), *([_e(fmt_int(their.get(m["month"])))] if also else []),
             *([_e(fmt_int(m["fns_value"])), _e(fmt_pct(m["difference_pct"]))] if with_fna else []), _e(". ".join(m["notes"])),
             *([] if once else [_file_cell([page["files"][i] for i in m["files"]], manifest)])]
            for m in first["months"] if not (x["months_later"] and m["month"] > hm and m["state_value"] is None)]
    said = " ".join(t for t in (first["months_caption"], first["months_note"], x["months_later"]) if t)
    out.append(f'<section class="sec" id="months"><h2>{MONTHS_HEADING}</h2>' + (f'<p class="table-note">{_e(said)}</p>' if said else ""))
    if once:
        files = [next(f for f in page["files"] if f["path"] == p) for p in once["paths"]]
        out.append(f'<p class="table-note">{_naming_files(once["text"], files, manifest)}</p>')
        if len(files) > 3:
            out.append(f'<div class="table-note">{_file_cell(files, manifest)}</div>')
    out.append(_table(head, body, label=MONTHS_HEADING, first="month"))
    if with_fna and page["fna_source"]:
        out.append(f'<p class="table-note under">{_naming_files(page["fna_source"], page["fna_files"], manifest)}</p>')

    c, files = x["check"], x["files"]
    detail = [f'<dt>What is counted</dt><dd>{_e(page["subtitle"])}</dd>']
    if len(files) > 3:
        detail.append(f'<dt>Source files</dt><dd>{len(files)} files for {_e(fmt_month(hm))}. {_e(x["archived"]["text"])}.</dd>')
    elif files:
        detail.append(f'<dt>Source file{"s" if len(files) > 1 else ""}</dt><dd>' + "".join(
            f'<div>{linked(f, f["name"])}. {_e(x["archived"]["text"])}.' + (f'<code>SHA-256 {_e(f["sha256"])}</code>' if f["sha256"] else "") + "</div>" for f in files) + "</dd>")
    detail.append(f'<dt>More detail</dt><dd><a href="{_e(notes_path(page["notes_anchor"]))}">{_e(page["notes_link"])}</a></dd>')
    out += ["</section>", f'<section class="sec" id="checked"><h2>{STATE_CHECKED_HEADING}</h2>', _said(c["sentence"]), _said(c["short"]),
            f'<p>{_e(c["statewide"])}</p>' if c["statewide"] else "", f'<p>{_linked_figures(c["counties"])}</p>' if c["counties"] else "",
            f'<dl class="check-detail">{"".join(detail)}</dl></section>', _use_box(manifest)]
    return "\n".join(b for b in out if b)


def _linked_figures(c: dict) -> str:
    """A sentence with its figures in bold and the places it names linked, as site/app.js linkedFigures."""
    text, at, marks = c["text"], 0, []
    for f in c["strong"]:
        i = text.index(f, at)
        at = i + len(f)
        marks.append((i, f, f"<b>{_e(f)}</b>"))
    marks += [(text.index(k["text"]), k["text"], f'<a href="{_e(unit_path(k["source_unit_id"]))}?chart=checked">{_e(k["text"])}</a>') for k in c["links"]]
    out, start = [], 0
    for i, t, html in sorted(marks):
        out += [_e(text[start:i]), html]
        start = i + len(t)
    return "".join(out) + _e(text[start:])


def state_description(s: dict) -> str:
    """The count, its month and the state, and the places the page has counts for: the subtitle's
    opening, up to the clause on whom else the state counts or where the counts come from. A
    subtitle that opens another way stops the build, so a list of places is never cut short."""
    places = re.match(r"(\d[^,]*), (?:from|plus|each|which|the Census Bureau's) ", s["page"]["subtitle"] or "")
    if not places:
        raise FrontPageError(f"[{s['source_id']}] the subtitle does not open with how many places there are, then a clause "
                             f"state_description knows: {s['page']['subtitle']!r}")
    return f"{s['page']['screen']['text']} Monthly counts for {places[1]}, each with the state file it was read from."


# --- a county or office ---------------------------------------------------------------------

# The headings and downloads site/app.js gives the page, in its words (tests/test_site_front.py).
MONTHS_HEADING, CHECKED_HEADING = "Every month, with its source", "How this count was checked"
STATE_CHECKED_HEADING = "How these counts were checked"
USE_DOWNLOADS = (("panel-csv.zip", "Every state, a CSV file for each"), ("panel.parquet", "The whole panel (Parquet)"))
ARCHIVE_ROOT = "data/raw/"


def archive_href(path: str | None, manifest: dict) -> str | None:
    """An archived file on GitHub at the archive commit the build pins (manifest.json `links`),
    as site/links.js repoHref gives it on the deploy; None where the build gives no address."""
    base = (manifest.get("links") or {}).get("archive")
    if not path or not base or not path.startswith(ARCHIVE_ROOT):
        return None
    return base + "/".join(quote(p, safe="-_.!~*'()") for p in path[len(ARCHIVE_ROOT):].split("/"))


def _file_link(f: dict, manifest: dict) -> str:
    """One archived file as site/app.js fileCell links it: its name, the title its fetch date;
    the name alone where the build gives no address."""
    href = archive_href(f["path"], manifest)
    title = ". ".join(x for x in (f.get("name"), f.get("fetched_text")) if x)
    return f'<a href="{_e(href)}" title="{_e(title)}">{_e(f["name"])}</a>' if href else _e(f["name"])


def _file_cell(files: list[dict], manifest: dict) -> str:
    if not files:
        return ""
    if len(files) == 1:
        return _file_link(files[0], manifest)
    items = "".join(f"<li>{_file_link(f, manifest)}</li>" for f in files)
    return f'<details class="files"><summary>{len(files)} files</summary><ul>{items}</ul></details>'


def _naming_files(text: str, files: list[dict], manifest: dict) -> str:
    """As site/app.js namingFiles: each file's name in the sentence, where it appears, a link."""
    out, rest = [], text
    for f in files:
        i = rest.find(f["name"])
        if i < 0:
            continue
        out.append(_e(rest[:i]) + _file_link(f, manifest))
        rest = rest[i + len(f["name"]):]
    return "".join(out) + _e(rest)


def unit_title(u: dict) -> str:
    """The page's heading: the row's name and its state, as many counties share a name."""
    return f"{u['page']['title']}, {u['page']['state']}"


def _said(x: dict | None, cls: str | None = None) -> str:
    """A sentence of the page's `screen`, {text, strong}, as a paragraph with its figures in bold."""
    return f'<p{f' class="{cls}"' if cls else ""}>{_bold(x["text"], x["strong"])}</p>' if x else ""


def _change_table(t: dict) -> str:
    """As site/app.js changeTable: a place's two changes, each beside its state's."""
    head = "".join(f'<th scope="col"{" class=\"num\"" if i else ""}>{_e(x)}</th>' for i, x in enumerate([t["caption"], *t["columns"]]))
    rows = "".join(f'<tr><th scope="row">{_e(r["label"])} <span class="sub">{_e(r["note"])}</span></th>'
                   f'<td class="num own">{_e(r["text"])}</td><td class="num">{_e(r["state_text"] or "—")}</td></tr>' for r in t["rows"])
    note = f'<p class="small-print">{_e(t["note"])}</p>' if t["note"] else ""
    return f'<table class="change-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>{note}'


def _check_table(c: dict) -> str:
    """As site/app.js checkTable: each count beside FNA's."""
    head = "".join(f'<th scope="col"{" class=\"num\"" if i else ""}>{_e(x)}</th>' for i, x in enumerate(c["columns"]))
    rows = "".join(f'<tr><th scope="row">{_e(r["label"])} <span class="sub">{_e(r["note"])}</span></th><td class="num">{_e(fmt_int(r["state_value"]))}</td>'
                   f'<td class="num">{_e(fmt_int(r["fna_value"]))}</td><td class="num own">{_e(r["difference"])}</td></tr>' for r in c["rows"])
    return f'<div class="table-wrap"><table class="check-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def _use_box(manifest: dict) -> str:
    """As site/app.js useBox, less the place's own CSV, which the script makes: the downloads and
    the citation, the same on every page and set apart from the place's own figures."""
    dl, cite = manifest.get("downloads") or {}, manifest.get("citation")
    links = " · ".join(f'<a href="{DATA}{f}" download>{_e(text)}</a>, {fmt_bytes(dl[f]["bytes"])}' for f, text in USE_DOWNLOADS if f in dl)
    out = [f"<dt>Download</dt><dd>{links}</dd>" if links else "",
           f'<dt>Cite</dt><dd>{_e(cite["text"][: -len(cite["url"])])}<a href="{_e(cite["url"])}">{_e(cite["url"])}</a></dd>' if cite else ""]
    return f'<section class="use" id="use"><h2>Use this data</h2><dl>{"".join(out)}</dl></section>' if any(out) else ""


def unit_main(u: dict, s: dict, manifest: dict) -> str:
    """A county's or office's page as site/app.js buildUnit draws it: the count, the change and the
    source; every month with its source files; how the count was checked; and the downloads and
    citation. Less the map, the chart and the controls. A file links to the archive on GitHub, as
    on the deploy; served from a checkout, the script draws the links to the local copy."""
    page, st = u["page"], s["source_id"]
    x = page["screen"]
    fetched = {f["path"]: f for f in s["page"]["files"]}

    def file_of(p: str) -> dict:
        return fetched.get(p) or {"path": p, "name": p.rsplit("/", 1)[-1]}

    def linked(text: str) -> str:
        href = archive_href(x["archived"]["path"], manifest)
        return f'<a href="{_e(href)}">{_e(text)}</a>' if href else _e(text)

    by_month: dict[str, list[dict]] = {}
    for r in u["months"]:
        by_month.setdefault(r["month"], []).append(r)
    once = page.get("files_once")
    head = [("Month", False), *((m["label"], True) for m in page["measures"]), ("Notes", False)]
    if not once:
        head.append(("Source file", False))
    body = []
    for m in sorted(by_month, reverse=True):
        rs = by_month[m]
        values = {r["measure"]: r["value"] for r in rs}
        row = [_e(fmt_month(m)), *(_e(fmt_int(values.get(k["key"]))) for k in page["measures"]),
               _e(". ".join(page["month_notes"].get(m) or []))]
        if not once:
            paths = sorted({r["archive_path"] for r in rs if r.get("archive_path")})
            row.append(_file_cell([file_of(p) for p in paths], manifest))
        body.append(row)

    small = lambda t: f'<p class="small-print">{_e(t)}</p>' if t else ""  # noqa: E731
    source = [_e(x["source"]) if x["source"] else "", f'{linked(x["archived"]["text"])}.' if x["archived"] else "", '<a href="#checked">How it was checked</a>.']
    facts = "".join(f'<div><dt>{_e(f["label"])}</dt><dd>{_e(f["text"])}</dd></div>' for f in x["facts"])
    out = [crumbs(("/?chart=states", "All states"), (state_path(st), page["state"])),
           '<div class="place-first"><div class="place-said">',
           f"<h1>{_e(unit_title(u))}</h1>",
           f'<p class="source-line">{_e(page["label"].removesuffix("."))}.</p>' if page.get("label") else "",
           _said(x, "count-line"),
           f'<p class="qualify">{_e(x["qualification"])}</p>' if x["qualification"] else "",
           _said(x["changes"], "change-line"), _change_table(x["changes_table"]) if x["changes_table"] else "",
           small(x["why_july"]), small(x["no_change"]),
           f'<p class="small-print source">{" ".join(p for p in source if p)}</p>',
           '</div><div class="place-side">',
           f'<p class="small-print">{_e(x["map"]["off"]) + " " if x["map"]["off"] else ""}<a href="{state_path(st)}?chart=rows">{_e(x["map"]["all"])}</a></p>',
           f'<dl class="place-facts" id="facts">{facts}</dl>' if facts else "",
           "</div></div>",
           f'<section class="sec" id="months"><h2>{MONTHS_HEADING}</h2>']
    if once:
        files = [file_of(p) for p in once["paths"]]
        out.append(f'<p class="table-note">{_naming_files(once["text"], files, manifest)}</p>')
        if len(files) > 3:
            out.append(f'<div class="table-note">{_file_cell(files, manifest)}</div>')
    c = x["check"]
    detail = []
    if x["archived"]:
        detail.append(f'<dt>Source file</dt><dd>{linked(x["archived"]["name"])}. {_e(x["archived"]["text"])}.<code>SHA-256 {_e(x["archived"]["sha256"])}</code></dd>')
    if x["includes"]:
        detail.append(f"<dt>About these counts</dt><dd>{_e(x['includes'])}</dd>")
    detail.append(f'<dt>More detail</dt><dd><a href="{_e(notes_path(page["notes_anchor"]))}">{_e(page["notes_link"])}</a></dd>')
    out += [_table(head, body, label=MONTHS_HEADING, first="month"), "</section>",
            f'<section class="sec" id="checked"><h2>{CHECKED_HEADING}</h2>',
            _check_table(c) if c["rows"] else "", _said(c["sentence"]), f"<p>{_e(c['note'])}</p>" if c["note"] else "", _said(c["short"]),
            small(c["about_fna"]), f'<dl class="check-detail">{"".join(detail)}</dl></section>',
            _use_box(manifest)]
    return "\n".join(b for b in out if b)


def unit_description(u: dict) -> str:
    """The count, its month and the place, and for a place the first month it has one, with how
    many months it has where some since then are missing (as the state's page says it)."""
    page = u["page"]
    held = sorted({r["month"] for r in u["months"] if r["measure"] == page["opens_on"] and r["value"] is not None})
    if not u["is_place"] or not held:
        return page["screen"]["text"]
    span = _index(held[-1]) - _index(held[0]) + 1
    counts = "Monthly counts" if len(held) == span else f"Counts for {len(held)} of the {span} months"
    return f"{page['screen']['text']} {counts} since {fmt_month(held[0])}, each with the state file it was read from."


# --- applications and closures ------------------------------------------------------------


def _flows_value(key: str, v: float | None) -> str:
    """As site/app.js buildFlows fmtV: a share to one decimal with its percent sign, else a count."""
    if v is None:
        return "—"
    return f"{fmt_fixed(v, 1)}%" if key.endswith("_pct") else fmt_int(v)


def _panel_files(p: dict, manifest: dict) -> str:
    if not p["files"]:
        return ""
    return (f'<p class="chart-note">{_naming_files(p["files_text"], p["files"], manifest)}</p>'
            + (f'<div class="chart-note">{_file_cell(p["files"], manifest)}</div>' if len(p["files"]) > 3 else ""))


def flows_main(s: dict, manifest: dict) -> str:
    """A state's applications and closures as site/app.js buildFlows draws them: the heading,
    the opening, and for each panel its title, its note and its table of every month or week.
    Less the charts and their keys."""
    f = s["flows"]
    page = s["page"]
    st = s["source_id"]
    mech = {m["id"]: m for m in s["mechanism"]}
    out = [crumbs(("/?chart=states", "All states"), (state_path(st), s["name"]), f["title"]),
           f"<h1>{_e(f['title'])}</h1>",
           f'<p class="words">{_e(f["intro"])}</p>',
           f'<p class="words">{_e(f["waiver_sentence"])}</p>' if f.get("waiver_sentence") else ""]
    for p in f["panels"]:
        m = mech[p["id"]]
        weekly = m["period"] == "week"
        keys = [*m["series"], *m["table"]]

        def notes_of(r: dict) -> list[str]:
            month = r["period_end"][:7] if weekly else r["period"]
            return p["row_notes"].get(r["period_end"] if weekly else r["period"]) or p["row_notes"].get(month) or []

        head = [("Week ending" if weekly else "Month", False), *((p["labels"][k], True) for k in keys), ("Notes", False)]
        body = [[_e(fmt_date(r["period_end"]) if weekly else fmt_month(r["period"])),
                 *(_e(_flows_value(k, r["values"].get(k))) for k in keys),
                 _e(". ".join(notes_of(r)))] for r in reversed(m["rows"])]
        href = f"{notes_path(page['notes_anchor'])}?chart={quote(p['note_anchor'], safe='-_')}"
        summary = "Show the weeks as a table" if weekly else "Show the months as a table"
        out.append(f'<section class="sec" id="{_e(p["id"])}"><h2 class="chart-title">{_e(p["title"])}</h2>'
                   f'<p class="chart-note">{_e(p["note"])} <a href="{_e(href)}">{_e(page["notes_link"])}</a>.</p>' + _panel_files(p, manifest)
                   + f'<details class="panel-table" open><summary>{summary}</summary>'
                   + (f'<p class="table-note">{_e(p["not_drawn"])}</p>' if p.get("not_drawn") else "")
                   + _table(head, body, label=p["title"], first="month") + "</details></section>")
    out.append(f'<p class="other-pages"><a href="{_e(state_path(st))}">{_e(s["name"])}</a> '
               f'<a href="{_e(notes_path(page["notes_anchor"]))}">{_e(page["notes_link"])}</a></p>')
    return "\n".join(x for x in out if x)


def flows_description(s: dict) -> str:
    """The page's tab title and what its panels count (its opening is about the charts, not the counts)."""
    f = s["flows"]
    return f"{f['tab_title']}: " + "; ".join(p["title"] for p in f["panels"]) + "."


# --- notes on the numbers -------------------------------------------------------------------


def _entry(e: dict) -> str:
    return f'<div class="ki-entry" id="{_e(e["id"])}"><h3>{_e(e["title"])}</h3><p>{_e(e["text"])}</p></div>'


def _pct_cell(v: float | None) -> str:
    """A percent of FNA's count, as the notes' month tables print it: toFixed(1) and a percent sign."""
    return "—" if v is None else f"{fmt_fixed(v)}%"


def _notes_parts(n: dict) -> str:
    """A state's notes in the order and under the headings notes.json gives, as site/app.js
    buildNotes draws them, each chart left out and its months given as the table beside it."""
    cmp = n.get("comparison")
    why = n.get("why")

    def comparison() -> list[str]:
        w = f'<p id="{_e(why["id"])}">{_e(why["text"])}</p>' if why else ""
        out = [w if why and why.get("first") else ""]
        if cmp:
            out += [f"<p>{_e(t)}</p>" for t in cmp["leads"]]
            if cmp.get("outside_lead"):
                out.append(f"<p>{_e(cmp['outside_lead'])}</p>")
            if cmp["outside"] and not cmp.get("outside_table"):
                out.append("<ul>" + "".join(f"<li>{_e(o['text'])}</li>" for o in cmp["outside"]) + "</ul>")
            if cmp.get("outside_table"):
                head = [("Month", False), *((c["label"], True) for c in cmp["outside_table"])]
                rows = [[_e(fmt_month(o["month"])), *(_e(fmt_pct(o["pct"].get(c["key"]))) for c in cmp["outside_table"])]
                        for o in cmp["outside"]]
                out.append(f'<details class="panel-table outside"><summary>{_e(cmp["outside_summary"])}</summary>'
                           f'{_table(head, rows, label=cmp.get("outside_caption"), first="name")}</details>')
        out.append(w if why and not why.get("first") else "")
        return out

    def months() -> list[str]:
        out = []
        for m in cmp["measures"]:
            c = cmp["by_measure"][m]
            ch = c["chart"]
            table = _table([("Month", False), (ch["title"], True)],
                           [[_e(fmt_month(r["month"])), _e(_pct_cell(r.get("pct")))] for r in reversed(c["series"])], label=ch["title"],
                           first="month")
            if ch["drawn"]:
                out.append(f'<div class="ratio-block"><p class="chart-title">{_e(ch["title"])}</p>'
                           f'<details class="panel-table"><summary>Show the months as a table</summary>{table}</details></div>')
            else:
                out.append(f'<div class="ratio-block"><details class="panel-table"><summary>{_e(ch["title"])}</summary>{table}</details></div>')
        return out

    body = {
        "comparison": comparison,
        "counted": lambda: [f"<p>{_e(n['counted'])}</p>"],
        "standing": lambda: [_entry(e) for e in n["standing"]],
        "events": lambda: [_entry(e) for e in n["events"]],
        "flows": lambda: [f"<h3>{_e(fl['title'])}</h3>" + "".join(f'<p id="{_e(p["id"])}">{_e(p["text"])}</p>' for p in fl["paragraphs"])
                          for fl in n["flows"]],
        "latest": lambda: [f"<p>{_e(n['latest'])}</p>"],
        "fetched": lambda: ["<p>" + " ".join(_e(t) for t in (n.get("fetched"), n.get("checked")) if t) + "</p>"],
        "months": months,
        "disclaimer": lambda: [f"<p>{_e(n['disclaimer']['says'])}</p>", f"<blockquote>{_e(n['disclaimer']['text'])}</blockquote>"],
    }
    return "\n".join(f'<section class="notes-part" id="{_e(n["anchor"])}-part-{_e(p["key"])}"><h2>{_e(p["heading"])}</h2>'
                     + "".join(x for x in body[p["key"]]() if x) + "</section>" for p in n["parts"])


def _to_notes_page(bits: list[dict]) -> str:
    """As site/app.js buildNotes toPage: a sentence whose parts with an anchor link the notes page."""
    return "".join(_e(b["text"]) if b.get("anchor") is None else
                   f'<a href="{_e(notes_path(chart=b["anchor"]) if b["anchor"] else notes_path())}">{_e(b["text"])}</a>' for b in bits)


def notes_state_main(notes: dict, n: dict) -> str:
    """One state's notes at its own address."""
    st = n["source_id"]
    links = [f'<a href="{_e(state_path(st))}">{_e(n["links"]["state"])}</a>']
    if n["links"].get("flows"):
        links.append(f'<a href="{_e(state_path(st))}flows/">{_e(n["links"]["flows"])}</a>')
    return "\n".join([f'<div class="notes-page notes-one" id="{_e(n["anchor"])}">',
                      crumbs(("/?chart=states", "All states"), (notes_path(), notes["title"]), n["name"]),
                      f"<h1>{_e(n['title'])}</h1>",
                      f'<p class="other-pages">{" ".join(links)}</p>',
                      _notes_parts(n),
                      f'<p class="elsewhere">{_to_notes_page(notes["elsewhere"])}</p>',
                      "</div>"])


def notes_main(notes: dict) -> str:
    """The page of every state: the opening, the notes for every state, the index of the states'
    notes and the glossary, less the index's sorting and its download."""
    ix = notes["index"]

    def short(r: dict) -> str:
        if not r.get("short"):
            return ""
        return (f'<span class="muted">{_e(cap(r["short_measure"]))}: </span>' if r.get("short_measure") else "") + _e(r["short"])

    rows = []
    for r in ix["rows"]:
        d = r["difference"]
        diff = _e(d.get("text") or "") + (f' <span class="sub">{_e(short_months(d["month_label"], d.get("month")))}</span>'
                                          if d.get("month_label") else "")
        rows.append([f'<a href="{_e(notes_path(r["anchor"]))}">{_e(r["name"])}</a>', diff, short(r)])
    glossary = []
    for g in notes["glossary"]:
        codes = f' <code>({_e(", ".join(g["codes"]))})</code>' if g["codes"] else ""
        glossary.append(f"<dt>{_e(g['term'])}{codes}</dt>" + "".join(f"<dt>{_e(t)}</dt>" for t in g.get("also") or [])
                        + f"<dd>{_e(g['text'])}</dd>")
    return "\n".join([
        '<div class="notes-page">',
        crumbs(("/?chart=states", "All states"), notes["title"]),
        f"<h1>{_e(notes['title'])}</h1>",
        f'<p class="opening">{_e(notes["intro"])}</p>',
        '<nav class="other-pages" aria-label="On this page">'
        f'<a href="{_e(notes_path(chart="every-state"))}">Every state</a> '
        f'<a href="{_e(notes_path(chart="notes-index"))}">{_e(ix["heading"])}</a> '
        f'<a href="{_e(notes_path(chart="terms"))}">Terms used in the month tables</a></nav>',
        '<section id="every-state"><h2>Every state</h2>' + "".join(_entry(e) for e in notes["general"]) + "</section>",
        f'<section id="notes-index"><h2>{_e(ix["heading"])}</h2>'
        + _table([("State", False), (ix["difference_heading"], True), (ix["short_heading"], False)], rows, first="name",
                 label=ix["heading"], cls="notes-index")
        + f'<p class="table-note under">{_e(ix["difference_note"])}</p></section>',
        '<section id="terms"><h2>Terms used in the month tables</h2>'
        f'<p class="muted">{_e(notes["glossary_intro"])}</p><dl class="glossary">{"".join(glossary)}</dl></section>',
        "</div>"])


def notes_description(notes: dict, n: dict | None = None) -> str:
    """The notes' own; for one state's notes, the sentence its row of the notes index prints
    (its page's `comparison.short`), or the notes' own where it has none."""
    row = next((r for r in notes["index"]["rows"] if n and r["anchor"] == n["anchor"]), None)
    return (row or {}).get("short") or notes["description"]


# --- the pages ----------------------------------------------------------------------------


def check_template(template: str) -> None:
    """A marker missing, or there twice, or the title not the template's, stops the build, so
    the page cannot ship with a copy half written."""
    for m in MARKERS:
        if template.count(m) != 1:
            raise FrontPageError(f"site/index.html holds {template.count(m)} of the marker {m}, not one")
    if template.count(TITLE) != 1:
        raise FrontPageError(f"site/index.html holds {template.count(TITLE)} of the title {TITLE}, not one")


def compose(template: str, *, path: str, title: str | None, head: str, main: str, footer: str, view: str | None = None) -> str:
    """The template with its markers filled in one pass, so nothing written in is read as a
    marker, and its title the page's (None, for 404.html, keeps the template's). `view` tells style.css which page
    it is without the template's script, for the three laid out wider than the rest."""
    check_template(template)
    if path and not PATH.fullmatch(path):
        raise FrontPageError(f"{path!r} is not a page's path")
    if title is not None:
        template = template.replace(TITLE, f"<title>{_e(title)} · {SITE_NAME}</title>")
    if view:
        if template.count(HTML_TAG) != 1:
            raise FrontPageError(f"site/index.html holds {template.count(HTML_TAG)} of the tag {HTML_TAG}, not one")
        template = template.replace(HTML_TAG, f'{HTML_TAG[:-1]} data-view="{view}">')
    fill = dict(zip(MARKERS, (head, main, footer, path)))
    return re.sub("|".join(map(re.escape, MARKERS)), lambda m: fill[m.group(0)], template)


def front_page(template: str, national: dict, manifest: dict, cff: dict) -> str:
    return compose(template, path="/", title=national["home"]["tab_title"], head=head(national, manifest, cff),
                   main=main_html(national, manifest, cff), footer=footer_html(manifest, cited=True), view="home")


def state_page(template: str, s: dict, manifest: dict, cff: dict) -> str:
    path = state_path(s["source_id"])
    return compose(template, path=path, title=s["page"]["tab_title"], head=page_head(cff, path, s["page"]["tab_title"], state_description(s)),
                   main=state_main(s, manifest), footer=footer_html(manifest, cited=True), view="state")


def unit_page(template: str, u: dict, s: dict, manifest: dict, cff: dict) -> str:
    path = unit_path(u["source_unit_id"])
    return compose(template, path=path, title=u["page"]["tab_title"], head=page_head(cff, path, u["page"]["tab_title"], unit_description(u)),
                   main=unit_main(u, s, manifest), footer=footer_html(manifest, cited=True), view="unit")


def flows_page(template: str, s: dict, manifest: dict, cff: dict) -> str:
    path = f"{state_path(s['source_id'])}flows/"
    return compose(template, path=path, title=s["flows"]["tab_title"], head=page_head(cff, path, s["flows"]["tab_title"], flows_description(s)),
                   main=flows_main(s, manifest), footer=footer_html(manifest))


def notes_page(template: str, notes: dict, manifest: dict, cff: dict, n: dict | None = None) -> str:
    """The notes of every state, or of the state `n`, a section of notes.json."""
    path = notes_path(n["anchor"]) if n else notes_path()
    title = (n or notes)["tab_title"]
    return compose(template, path=path, title=title, head=page_head(cff, path, title, notes_description(notes, n)),
                   main=notes_state_main(notes, n) if n else notes_main(notes), footer=footer_html(manifest))


def not_found_page(template: str) -> str:
    """404.html: the template with nothing written in, served for an address with no file of its
    own; the script draws the page the address names, or Not found."""
    return compose(template, path="", title=None, head="", main="", footer="")


def site_pages(template: str, files: dict, manifest: dict, cff: dict) -> dict[str, str]:
    """Every page with a file of its own, by its file under the root, and 404.html. `files` is
    the build's documents by name (national.json, states/<st>.json, units/<st>/<id>.json,
    notes.json)."""
    national, notes = files["national.json"], files["notes.json"]
    pages = {"index.html": front_page(template, national, manifest, cff)}
    for r in national["home"]["states"]:
        st = r.get("source_id")
        if not st:
            continue
        s = files.get(f"states/{st}.json")
        if s is None:
            raise FrontPageError(f"national.json gives {st} a page and the build has no states/{st}.json")
        pages[f"state/{st}/index.html"] = state_page(template, s, manifest, cff)
        if s.get("flows"):
            pages[f"state/{st}/flows/index.html"] = flows_page(template, s, manifest, cff)
        for x in s["units"]:
            uid = x["source_unit_id"]
            # The path names the file written and goes into the template's script: an id that
            # would need escaping stops the build here rather than ship a page at a broken address.
            if not PATH.fullmatch(unit_path(uid)):
                raise FrontPageError(f"{uid}: a row's id must be lower-case letters, digits, - and _ to have a page")
            u = files.get(f"units/{st}/{uid.partition(':')[2]}.json")
            if u is None:
                raise FrontPageError(f"states/{st}.json lists {uid} and the build has no units/{st}/{uid.partition(':')[2]}.json")
            pages[unit_path(uid)[1:] + "index.html"] = unit_page(template, u, s, manifest, cff)
    pages["notes/index.html"] = notes_page(template, notes, manifest, cff)
    for n in notes["states"]:
        pages[f"notes/{n['anchor']}/index.html"] = notes_page(template, notes, manifest, cff, n)
    pages["404.html"] = not_found_page(template)
    return pages


def sitemap_paths(pages: dict[str, str]) -> list[str]:
    """The addresses of the pages, under the root ("" for the root itself), 404.html left out."""
    return [k.removesuffix("index.html") for k in pages if k.endswith("index.html")]


def _archived(*blocks) -> str:
    """The newest day a file these blocks name was archived, from the files' paths, or the day the
    pages themselves changed where that is later."""
    return max([PAGES_CHANGED, *re.findall(r"data/raw/[^/\"]+/(\d{4}-\d{2}-\d{2})/", json.dumps(blocks))])


def sitemap_dates(files: dict, paths: list[str]) -> dict[str, str]:
    """The day each page last changed, by its address under the root: its state's newest archived
    file or FNA's (a place's page gives its state's change too), its charts' own for the
    applications and closures, and the newest of all for the home page and the notes' first page."""
    of = {}
    for name, s in files.items():
        if name.startswith("states/"):
            of[s["source_id"]] = _archived(s["page"]["files"], s["page"]["fna_files"])
            if s.get("flows"):
                of[f"{s['source_id']}/flows"] = _archived(s["flows"])
    newest = max(of.values(), default=PAGES_CHANGED)
    out = {}
    for p in paths:
        rest = p.strip("/").partition("/")[2]
        key = rest if rest.endswith("/flows") else rest.partition("/")[0]
        out[p] = of[key] if key else newest
    return out


def robots_txt(cff: dict) -> str:
    """Every page may be crawled but the report form, which has an address for each place and month
    (the footer's link) and no file of its own. Its line comes first, for a crawler that takes the
    first rule that matches."""
    return f"User-agent: *\nDisallow: /report/\nAllow: /\n\nSitemap: {site_url(cff)}sitemap.xml\n"


def sitemap_xml(cff: dict, dates: dict[str, str]) -> str:
    """The pages' addresses under the root ("" for the root itself), each with the day it last
    changed (`sitemap_dates`), never the day of the build, which changes nothing by itself."""
    base = site_url(cff)
    urls = "".join(f"  <url><loc>{_e(base + p)}</loc><lastmod>{day}</lastmod></url>\n" for p, day in dates.items())
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
