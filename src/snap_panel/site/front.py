"""The page's front door as HTML a reader without JavaScript, a search engine or an agent can
read: `site/index.html` with the home page's first view, its footer and its metadata written in,
and the robots.txt and sitemap.xml served beside it (decided 2026-12-18).

Every sentence and figure printed here is one the page already prints, read from the same
national.json and manifest.json, so the HTML says nothing the drawn page does not. The page's
script replaces <main> and the footer when it draws; until then, and for anything that does not
run it, this is the page. The metadata (the description, the canonical address and the
schema.org Dataset record) comes from CITATION.cff, so a release cannot leave it stale."""
from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from html import escape

# The markers site/index.html holds where the build writes; each must appear exactly once.
MARKERS = ("<!-- static:head -->", "<!-- static:main -->", "<!-- static:footer -->")

# The page's contact address, as site/report.js prints it (tests/test_site_front.py holds the two equal).
CONTACT = "hi@nthncrtr.com"

# Where a download is served, under the page's root.
DATA = "/data/site/"
DOWNLOADS = (  # (file, schema.org encodingFormat)
    ("panel.parquet", "application/vnd.apache.parquet"),
    ("dictionary.json", "application/json"),
    ("fetch_log.jsonl", "application/jsonl"),
)

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


class FrontPageError(ValueError):
    pass


def _e(s: object) -> str:
    return escape(str(s), quote=True)


def fmt_int(v: int | None) -> str:
    return "—" if v is None else f"{v:,}"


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
    """The description, the canonical address and the Dataset record."""
    url = site_url(cff)
    description = " ".join(cff["abstract"].split())
    return "\n  ".join([
        f'<meta name="description" content="{_e(description)}">',
        f'<link rel="canonical" href="{_e(url)}">',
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


def main_html(national: dict, manifest: dict, cff: dict) -> str:
    """The home page's first view: its heading, opening, coverage line, the country's count,
    every state's row and the data's sentences, as the page prints them, less the chart, the
    tile map and search."""
    home = national["home"]
    c = home["country"]
    hl = c["headline"]
    out = [f"<h1>{_e(home['heading'])}</h1>",
           f'<p class="opening">{_e(home["opening"])}</p>',
           f'<p class="facts-line">{_e(home["coverage_line"])}</p>',
           f'<section class="sec" id="country"><h2>{_e(c["title"])}</h2>',
           '<div class="country-head"><div class="figures">',
           f'<dl class="figure figure-fns figure-main"><dt>{_e(hl["label"])}</dt><dd>{_e(hl["text"])}</dd></dl>']
    out += [f'<dl class="figure"><dt>{_e(ch["label"])}</dt><dd>{_e(ch["text"])}</dd></dl>' for ch in hl["changes"]]
    out.append("</div></div>")
    if hl.get("note"):
        out.append(f'<p class="words muted">{_e(hl["note"])}</p>')
    out.append("</section>")

    rows = sorted(home["states"], key=lambda r: (0 if r.get("source_id") else 1, r["name"]))
    nouns = sorted({r["noun"] for r in rows})
    count_label = nouns[0][:1].upper() + nouns[0][1:] if len(nouns) == 1 else "Latest count"
    out += ['<section class="sec" id="states"><h2>Every state</h2>',
            f'<p class="table-note">{_e(home["states_caption"])}</p>',
            '<div class="table-wrap"><table class="states-table"><thead><tr>',
            "".join(f"<th>{_e(h)}</th>" for h in ("State", "County data", "Months held", "Latest month", count_label,
                                                   "From twelve months earlier", "From July 2025", home["difference_heading"])),
            "</tr></thead><tbody>"]
    for r in rows:
        name = f'<a href="#/state/{_e(r["source_id"])}">{_e(r["name"])}</a>' if r.get("source_id") else _e(r["name"])
        held = _e(short_months(r["held"], r.get("first"), r.get("last"))) + (f' <span class="sub">{_e(r["held_count"])}</span>' if r.get("held_count") else "")
        value = fmt_int(r.get("value")) + (f" {r['noun']}" if len(nouns) > 1 else "")
        diff = r["fna_difference"]
        diff_cell = _e(diff.get("text") or "—") + (f' <span class="sub">{_e(short_months(diff["month_label"], diff.get("month")))}</span>'
                                                   if diff.get("month_label") else "")
        cells = [name, _e(r["county_data"]), held, _e(short_months(r["month_label"], r.get("month"))), _e(value),
                 _e(fmt_pct(r.get("change_12_pct"))), _e(fmt_pct(r.get("change_july_pct"))), diff_cell]
        out.append("<tr>" + "".join(f"<td>{x}</td>" for x in cells) + "</tr>")
    out += ["</tbody></table></div>",
            f'<p class="table-note under">{_e(home["dash_note"])} {_e(home["difference_note"])}</p>']
    if home.get("fna_source"):
        out.append(f'<p class="table-note">{_e(home["fna_source"])}</p>')
    out.append("</section>")

    d = home["data"]
    dl = (manifest.get("downloads") or {}).get("panel.parquet")
    size = f" ({fmt_bytes(dl['bytes'])})." if dl else "."
    guide_href = {"dictionary.json": f"{DATA}dictionary.json", "methods": methods_href(manifest, cff),
                  "fetch_log.jsonl": f"{DATA}fetch_log.jsonl"}
    guide = " ".join(f'<a href="{_e(guide_href[g["file"]])}">{_e(g["link"])}</a> {_e(g["rest"])}' for g in d["guide"])
    out += ['<section class="sec getdata" id="data"><h2>Get the data</h2>',
            f'<p>{_e(d["sentence"])} <a href="{DATA}panel.parquet" download>{_e(d["download"])}</a>{size}</p>',
            f"<p>{guide}</p>",
            "</section>"]
    return "\n".join(out)


def footer_html(manifest: dict) -> str:
    """The footer as the page draws it, less the report link and the theme control, which need
    the script: the cite line, the license, the contact and the build."""
    out = []
    cite = manifest.get("citation")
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


def front_page(template: str, national: dict, manifest: dict, cff: dict) -> str:
    """site/index.html with its three markers filled. A marker missing, or there twice, stops
    the build, so the page cannot ship with its front door half written."""
    for m in MARKERS:
        if template.count(m) != 1:
            raise FrontPageError(f"site/index.html holds {template.count(m)} of the marker {m}, not one")
    return (template.replace(MARKERS[0], head(national, manifest, cff))
            .replace(MARKERS[1], main_html(national, manifest, cff))
            .replace(MARKERS[2], footer_html(manifest)))


def robots_txt(cff: dict) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {site_url(cff)}sitemap.xml\n"


def sitemap_xml(cff: dict, paths: list[str]) -> str:
    """The page's addresses under its root ("" for the root itself). No lastmod: the build
    stays the same bytes for the same inputs."""
    base = site_url(cff)
    urls = "".join(f"  <url><loc>{_e(base + p)}</loc></url>\n" for p in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
