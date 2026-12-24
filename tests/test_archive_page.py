"""A page read for its links is stored when they change, and not when only its bytes do."""

import datetime as dt
import io
import itertools
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from snap_panel.fetch import al, ca, co, fl, fns, in_, la, md, ms, nj, ny, oh, or_, pa, sd, va, wi
from snap_panel.fetch.archive import archive_page, documents_and_dates, read_log
from snap_panel.fetch.wayback import RefusedBytes

FIX = Path(__file__).parent / "fixtures"
DAYS = [dt.date(2026, 12, 21) + dt.timedelta(days=7 * n) for n in range(4)]


def client_for(answer) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(answer), follow_redirects=True)


def xlsx() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(zipfile.ZipInfo("xl/workbook.xml"), "<workbook/>")  # a fixed date, so the same bytes every time
    return buf.getvalue()


# ---- the helper

URL = "https://state.example/reports"


def page(tmp_path, text: str, day: int = 0, read=None, status: int = 200):
    raw = tmp_path / "data" / "raw"
    return archive_page("xx", URL, read or (lambda t: t.split("|")[0]), filename="index.html", raw_dir=raw, fetch_date=DAYS[day],
                        client=client_for(lambda req: httpx.Response(status, text=text)), tries=1, wait=0)


def stored(tmp_path) -> list[str]:
    raw = tmp_path / "data" / "raw"
    return sorted(str(p.relative_to(raw)) for p in raw.rglob("*") if p.is_file() and p.name != "fetch_log.jsonl")


def test_a_page_is_stored_when_what_is_read_from_it_changes_and_only_then(tmp_path):
    found, recs = page(tmp_path, "a|token 1")
    assert found == "a" and [r.stored for r in recs] == [True]
    assert page(tmp_path, "a|token 2") == ("a", [])  # the same day, where a second version could not be stored
    assert page(tmp_path, "a|token 3", day=1) == ("a", [])
    found, recs = page(tmp_path, "b|token 4", day=2)
    assert found == "b" and len(recs) == 1
    assert page(tmp_path, "b|token 5", day=3) == ("b", [])  # compared with the newest copy, not the first
    assert stored(tmp_path) == ["xx/2026-12-21/index.html", "xx/2027-01-04/index.html"]
    assert (tmp_path / recs[0].path).read_text() == "b|token 4"


def test_a_document_the_fetcher_passes_over_and_a_new_date_are_changes(tmp_path):
    base = 'a|<a href="/f/report.pdf?rev=1">r</a> Updated: 9/8/2026 <!-- 1/1/2027 --><script src="/x.js?v=1"></script>'
    assert documents_and_dates(base) == (["/f/report.pdf"], ["9/8/2026"])
    assert documents_and_dates(r'{"u":"https:\/\/s.example\/f\/r.pdf"}') == (["https://s.example/f/r.pdf"], [])
    assert documents_and_dates('<a href="https://docs.google.com/spreadsheets/d/1aB_-9/edit?usp=x#gid=0">y</a><a href="/n.pdf#page=2">n</a>') == (
        ["/n.pdf", "https://docs.google.com/spreadsheets/d/1aB_-9"], [])
    page(tmp_path, base)
    assert page(tmp_path, base.replace("?rev=1", "?rev=2").replace("1/1/2027", "1/2/2027").replace("v=1", "v=2"), day=1) == ("a", [])
    odd = base.replace("</a>", '</a><a href="/f/odd-name.xlsx">x</a>')
    assert len(page(tmp_path, odd, day=2)[1]) == 1
    assert len(page(tmp_path, odd.replace("9/8/2026", "12/9/2026"), day=3)[1]) == 1


def test_a_page_that_cannot_be_read_is_kept_and_its_error_raised(tmp_path):
    def read(text):
        if "gone" in text:
            raise RuntimeError("the layout changed")
        return text.split("|")[0]

    page(tmp_path, "a|1", read=read)
    with pytest.raises(RuntimeError, match="layout changed"):
        page(tmp_path, "gone|2", read=read)  # the same day: the error, not the archiver's refusal to overwrite
    assert stored(tmp_path) == ["xx/2026-12-21/index.html"]
    with pytest.raises(RuntimeError, match="layout changed"):
        page(tmp_path, "gone|3", day=1, read=read)
    assert (tmp_path / "data/raw/xx/2026-12-28/index.html").read_text() == "gone|3"
    # The page recovers. The last copy cannot be read, so there is nothing to compare with.
    assert len(page(tmp_path, "a|4", day=2, read=read)[1]) == 1


def test_a_copy_missing_from_disk_is_stored_again(tmp_path):
    _, recs = page(tmp_path, "a|1")
    (tmp_path / recs[0].path).unlink()
    assert len(page(tmp_path, "a|2", day=1)[1]) == 1


def test_a_refused_page_stores_nothing(tmp_path):
    with pytest.raises(httpx.HTTPStatusError):
        page(tmp_path, "a|1", status=500)
    assert stored(tmp_path) == []


def test_a_gateway_error_and_a_dropped_connection_are_retried(tmp_path):
    answers = iter([httpx.Response(503), httpx.ConnectError("dropped"), httpx.Response(200, text="a|1")])

    def answer(req):
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a

    found, recs = archive_page("xx", URL, lambda t: t, filename="p.html", raw_dir=tmp_path / "data" / "raw", fetch_date=DAYS[0], client=client_for(answer), wait=0)
    assert found == "a|1" and len(recs) == 1


# ---- each source: its real page with new noise each week, then with one of its links changed

FNS_PAGE = """<span>Page updated: December 16, 2026</span>
<a href="/sites/default/files/snap-zip-fy69tocurrent-9.zip">z</a><a href="/f/snap-persons-9.xlsx">p</a>
<a href="/f/snap-households-9.xlsx">h</a><a href="/f/snap-benefits-9.xlsx">b</a><a href="/f/snap-zip-fns388a-9.zip">c</a>"""

LA_PAGE = (FIX / "la" / "program-statistics-2025-2026.html").read_text(encoding="utf-8")


def _fix(*parts) -> str:
    return FIX.joinpath(*parts).read_text(encoding="utf-8")


CASES = {
    # source: (fetch, {page URL: text}, page to change, text on it, its replacement)
    "al": (al.fetch_al, {al.INDEX_URL: _fix("al", "index.html")}, al.INDEX_URL, "STAT0525", "STAT0525-2"),
    "ca": (ca.fetch_ca, {ca.CF256_INDEX_URL: _fix("ca", "cf256_index.html"), ca.DASHBOARD_INDEX_URL: _fix("ca", "dashboard_index.html"),
                         ca.CF296_INDEX_URL: _fix("ca", "cf296_index.html"), ca.CF18_INDEX_URL: _fix("ca", "cf18_index.html")},
           ca.CF18_INDEX_URL, "CF18FY25-26", "CF18FY26-27"),
    "co": (co.fetch_co, {co.INDEX_URL: _fix("co", "index.html")}, co.INDEX_URL, "spreadsheets/d/1", "spreadsheets/d/2"),
    "fl": (lambda **k: fl.fetch_fl(pause=0, **k), {fl.INDEX_URL: _fix("fl", "index.html")}, fl.INDEX_URL, "57226.xlsx", "60000.xlsx"),
    "fns": (fns.fetch_fns, {fns.FNS_PAGE_URL: FNS_PAGE}, fns.FNS_PAGE_URL, "snap-persons-9", "snap-persons-10"),
    "in": (lambda **k: in_.fetch_in(pause=0, **k), {in_.INDEX_URL: _fix("in", "index.html")}, in_.INDEX_URL, "en-usAug2025.pdf", "en-usAug25.pdf"),
    "la": (la.fetch_la, {la.index_url(y): LA_PAGE for y in (2025, 2026, 2027)}, la.index_url(2027), "fy2026_FS_Closures", "fy2027_FS_Closures"),
    "md": (md.fetch_md, {md.LISTING_URL: _fix("md", "listing.html")}, md.LISTING_URL, "October-2026.pdf", "November-2026.pdf"),
    "ms": (lambda **k: ms.fetch_ms(pause=0, **k), {ms.API_URL: _fix("ms", "documents.json")}, ms.API_URL, "Aug26_SNAP", "Aug26_v2_SNAP"),
    "nj": (lambda **k: nj.fetch_nj(pause=0, **k), {nj.INDEX_URL: _fix("nj", "cps.shtml")}, nj.INDEX_URL, "CPS_June2026", "CPS_June2026_rev"),
    "oh": (oh.fetch_oh, {oh.INDEX_URL: _fix("oh", "index.html")}, oh.INDEX_URL, "PAMS_6.18.26_7.csv", "PAMS_12.2026.csv"),
    "or": (lambda **k: or_.fetch_or(pause=0, **k), {or_.INDEX_URL: _fix("or", "index.html")}, or_.INDEX_URL, "639,261", "617,136"),
    "va": (lambda **k: va.fetch_va(pause=0, **k), {va.INDEX_URL: _fix("va", "index.html")}, va.INDEX_URL, "July_2026_Participation", "July_2026"),
    "wi": (lambda **k: wi.fetch_wi(pause=0, **k), {wi.INDEX_URL: _fix("wi", "index.html")}, wi.INDEX_URL, "fs-benefits-cy26.xlsx", "fs-benefits-cy26.xls"),
}


@pytest.mark.parametrize("source", CASES)
def test_a_sources_page_is_stored_once_until_a_link_on_it_changes(tmp_path, monkeypatch, source):
    monkeypatch.setattr(in_, "fetch_stats", lambda **k: [])  # Indiana's other site, tests/test_in_stats.py
    fetch, pages, changed, old, new = CASES[source]
    assert old in pages[changed]
    raw, visits, edit = tmp_path / "data" / "raw", itertools.count(), {}

    def answer(req):
        url = str(req.url)
        if url in pages:
            text = pages[url]
            if edit and url == changed:
                text = text.replace(old, new)
            noise = " " * (next(visits) + 1)  # new bytes on every visit, for HTML and JSON alike
            return httpx.Response(200, text=text + noise)
        if "/page/" in url:
            return httpx.Response(404)  # Louisiana's next fiscal year
        name = url.split("?")[0].lower()
        if name.endswith(".csv"):
            return httpx.Response(200, content=(FIX / "oh" / "PAMS_6.18.26_7.csv").read_bytes())
        if name.endswith(".pdf"):
            return httpx.Response(200, content=b"%PDF-1.7 report")
        if name.endswith(".html"):
            return httpx.Response(200, text='<html><script type="application/json" id="snap-data">{}</script></html>')
        return httpx.Response(200, content=xlsx())

    def pages_stored(day):
        recs = fetch(raw_dir=raw, fetch_date=day, client=client_for(answer))
        assert any(r.url not in pages for r in recs)  # the files it links are fetched every time
        return [r.url for r in recs if r.url in pages and r.stored]

    assert pages_stored(DAYS[0]) == list(pages)
    assert pages_stored(DAYS[0]) == []  # a second run on one day, which used to fail
    assert pages_stored(DAYS[1]) == []
    edit["on"] = True
    assert pages_stored(DAYS[2]) == [changed]
    assert pages_stored(DAYS[3]) == []


def test_fna_page_is_stored_when_only_its_date_moves(tmp_path):
    raw = tmp_path / "data" / "raw"

    def fetch(day, text):
        c = client_for(lambda req: httpx.Response(200, **({"text": text} if str(req.url) == fns.FNS_PAGE_URL else {"content": xlsx()})))
        return [r.url for r in fns.fetch_fns(raw_dir=raw, fetch_date=day, client=c) if r.source_id == fns.FNS_PAGE_SOURCE_ID]

    assert fetch(DAYS[0], FNS_PAGE) == [fns.FNS_PAGE_URL]
    assert fetch(DAYS[1], FNS_PAGE.replace("December 16, 2026", "January 15, 2027")) == [fns.FNS_PAGE_URL]


# ---- a dataset's metadata, which counts its own downloads

@pytest.mark.parametrize("module, fetch", [(pa, pa.fetch_pa), (ny, ny.fetch_ny)], ids=["pa", "ny"])
def test_metadata_is_stored_beside_a_new_export_and_made_up_when_it_was_missed(tmp_path, module, fetch):
    raw, visits = tmp_path / "data" / "raw", itertools.count(727)
    header = ",".join(module.FIRST_COLUMNS) + ",Rest\n"  # the fetch refuses an export that does not open with these
    now = {"csv": header + "a", "meta": 200}

    def answer(req):
        if str(req.url).endswith("export.csv"):
            return httpx.Response(200, text=now["csv"])
        return httpx.Response(now["meta"], json={"id": module.DATASET_ID, "downloadCount": next(visits)})

    def run(day):
        return [(Path(r.path).suffix, r.stored) for r in fetch(raw_dir=raw, fetch_date=day, client=client_for(answer))]

    assert run(DAYS[0]) == [(".csv", True), (".json", True)]
    assert run(DAYS[0]) == run(DAYS[1]) == [(".csv", False)]
    now.update(csv=header + "b", meta=500)
    with pytest.raises(httpx.HTTPStatusError):
        run(DAYS[2])
    now["meta"] = 200
    assert run(DAYS[3]) == [(".csv", False), (".json", True)]


# ---- South Dakota's dashboard, whose answers carry new ids on every pull

IDS = itertools.count(1)  # never the same twice, as Power BI's are not


def sd_client(state: dict, county: dict, fail_on: int | None = None) -> httpx.Client:
    posts = itertools.count(1)

    def answer(req):
        if str(req.url) == sd.REPORT_URL:
            return httpx.Response(200, json={"id": next(IDS)})
        n = next(posts)
        if n == fail_on:
            return httpx.Response(500)
        n = next(IDS)
        doc = json.loads(json.dumps(county if b"County Name" in req.content else state))
        doc["jobIds"] = [f"job {n}"]
        doc["results"][0]["jobId"] = f"job {n}"
        doc["results"][0]["result"]["data"].update(timestamp=str(n), rootActivityId=str(n), metrics={"Events": [n]})
        return httpx.Response(200, json=doc)

    return client_for(answer)


@pytest.fixture
def sd_docs():
    return [json.loads((FIX / "sd" / f"querydata_{n}.json").read_text()) for n in ("all", "2025-07")]


def sd_pull(tmp_path, day, client):
    return sd.fetch_dashboard(raw_dir=tmp_path / "data" / "raw", fetch_date=day, client=client, pause=0)


def test_a_dashboard_pull_is_stored_whole_when_a_figure_changes_and_not_otherwise(tmp_path, sd_docs):
    state, county = sd_docs
    first = sd_pull(tmp_path, DAYS[0], sd_client(state, county))
    assert len(first) > 3 and all(r.stored for r in first)
    assert sd_pull(tmp_path, DAYS[0], sd_client(state, county)) == []
    assert sd_pull(tmp_path, DAYS[1], sd_client(state, county)) == []
    rows = county["results"][0]["result"]["data"]["dsr"]["DS"][0]["PH"][0]["DM0"]
    row = next(r for r in rows if len(r.get("C", [])) > 2)
    row["C"][-1] += 1
    again = sd_pull(tmp_path, DAYS[2], sd_client(state, county))
    assert [r.url for r in again] == [r.url for r in first] and all(r.stored for r in again)


def test_a_dashboard_pull_that_fails_partway_stores_nothing(tmp_path, sd_docs):
    with pytest.raises(httpx.HTTPStatusError):
        sd_pull(tmp_path, DAYS[0], sd_client(*sd_docs, fail_on=5))
    assert read_log(tmp_path / "data" / "raw" / "fetch_log.jsonl") == []


def test_an_answer_with_no_figures_is_refused_and_nothing_is_stored(tmp_path, sd_docs):
    good = sd_client(*sd_docs)

    def answer(req):
        if b"2026-01-01T00:00:00" in req.content:  # one month's error, served with status 200
            return httpx.Response(200, json={"error": {"code": "QueryError"}})
        return good.send(httpx.Request(req.method, req.url, content=req.content))

    with pytest.raises(RefusedBytes, match="not a querydata result"):
        sd_pull(tmp_path, DAYS[0], client_for(answer))
    assert read_log(tmp_path / "data" / "raw" / "fetch_log.jsonl") == []


def test_a_pull_cut_short_while_it_was_stored_is_made_again(tmp_path, sd_docs):
    first = sd_pull(tmp_path, DAYS[0], sd_client(*sd_docs))
    log = tmp_path / "data" / "raw" / "fetch_log.jsonl"
    log.write_text("".join(log.read_text().splitlines(keepends=True)[:-1]))  # the last month's line never written
    assert len(sd_pull(tmp_path, DAYS[1], sd_client(*sd_docs))) == len(first)
