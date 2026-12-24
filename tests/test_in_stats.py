"""Indiana's persons, households and dollars from STATS Indiana: the parser, the check against
FSSA's reports, and the fetch."""

import datetime as dt
import gzip
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import polars as pl
import pytest

from snap_panel.fetch import in_ as fetch_reports
from snap_panel.fetch import in_stats as fetching
from snap_panel.fetch.archive import read_log
from snap_panel.parse import in_ as reports
from snap_panel.parse import in_stats
from snap_panel.parse.common import ParseError, check_unique, to_dataframe
from snap_panel.parse.in_ import Report, check_against_stats
from snap_panel.parse.in_stats import Page, months_between, parse, read_month, read_table
from snap_panel.validate.reconcile import reconcile

FIX = Path(__file__).parent / "fixtures"
NOV = FIX / "in" / "stats-indiana-fssa_2026-11.html"
COUNTIES = FIX / "census" / "national_county2020_in.txt"
EMPTY = (b'<html><body><table class="formatted_none"><tr><td colspan=10>There is no data available for the selected month.  '
         b"Please try another.</td></tr></table></body></html>")


def _page(data: bytes, month: str = "2026-11") -> Page:
    return Page(month, data, "2026-12-24", f"sha-{month}", f"page of {month}")


def _month(month: str, more: int = 0) -> bytes:
    """The fixture as another month's page, with `more` added to Ohio County's three figures and to the state's."""
    data = NOV.read_bytes().replace(b"Data in November 2026 ", f"Data in {in_stats.MONTHS[int(month[5:]) - 1]} {month[:4]} ".encode())
    for old, state in ((46029, 87173270), (123, 214816), (251, 427806)):  # dollars, households, persons
        for area, n in ((b"Ohio County", old), (b"Indiana", state)):
            data = _edit(data, rb"(<tr><td>" + area + rb"</td><td>[^<]*food stamp[^<]*</td><td class=\"rightAlign\">\$?)" + f"{n:,}".encode() + b"<",
                         rb"\g<1>" + f"{n + more:,}".encode() + b"<")
    return data


def _edit(data: bytes, pattern: bytes, new: bytes) -> bytes:
    out, n = re.subn(pattern, new, data)
    assert n == 1, (pattern, n)
    return out


def test_the_fixture_is_the_one_its_sidecar_names():
    meta = json.loads(NOV.with_suffix(".json").read_text())
    assert hashlib.sha256(NOV.read_bytes()).hexdigest() == meta["fixture_sha256"]


def test_figures_read_by_eye():
    # From the table of the archived page headed "Family and Social Services Data in November 2026".
    got = read_month(_page(NOV.read_bytes()), COUNTIES)
    assert len(got) == 93 * 3
    for area, dollars, households, persons in (
        ("Indiana", 87173270, 214816, 427806),
        ("Marion County", 18634174, 43317, 87320),
        ("Ohio County", 46029, 123, 251),
        ("Shelby County", 464885, 1237, 2340),
        ("St. Joseph County", 4192664, 9621, 20288),
    ):
        assert (got[area, "benefits_usd"], got[area, "households"], got[area, "persons"]) == (dollars, households, persons), area


def test_the_rows_cover_every_county_and_the_state_and_carry_no_flag():
    rows = parse([_page(_month("2023-02", 1), "2023-02"), _page(_month("2023-01"), "2023-01")], county_codes_path=COUNTIES)
    check_unique(rows)
    assert len(rows) == 2 * 93 * 3
    assert {r.flags for r in rows if r.source_unit_id != "in:state"} == {()}
    state = [r for r in rows if r.source_unit_id == "in:state"]
    assert {(r.county_fips, r.source_unit_name, r.flags) for r in state} == {(None, "Statewide", ("state_total",))}
    st_joseph = next(r for r in rows if r.source_unit_id == "in:18141" and r.month == "2023-01" and r.measure == "persons")
    assert (st_joseph.value, st_joseph.source_unit_name, st_joseph.vintage, st_joseph.raw_sha256) == (20288, "St. Joseph County", "2026-12-24", "sha-2023-01")


@pytest.mark.parametrize("pattern, new, message", [
    (rb"Data in November 2026 ", b"Data in October 2026 ", r"asked for 2026-11, and the page's headings name \['2026-10'\]"),
    (rb"<H1 id=l>[^<]*</h1>", b"", "name no month"),
    (rb"<th>Data</th>", b"<th>Data</th><th>Rate</th>", "more than its header and rows of three cells"),
    (rb"<tr><td>Ohio County</td><td>Number of food stamp recipients</td>", b"<tr class=x><td>Ohio County</td><td>Number of food stamp recipients</td>",
     "more than its header and rows of three cells"),
    (rb"<tr><td>Ohio County</td><td>Number of food stamp recipients</td><td class=\"rightAlign\">251</td></tr>", b"",
     "1 figures missing, the first 'Number of food stamp recipients' for Ohio County"),
    (rb"(<tr><td>Ohio County</td><td>Number of food stamp recipients</td><td class=\"rightAlign\">251</td></tr>)", rb"\1\1",
     "Ohio County prints 'Number of food stamp recipients' twice"),
    (rb"(<tr><td>Ohio County</td><td>)Number of food stamp recipients", rb"\1Number of SNAP recipients", "1 figures missing"),
    (rb"(<tr><td>Ohio County</td><td>Number of food stamp recipients</td><td class=\"rightAlign\">)251", rb"\g<1>N/A", "'N/A' is not a whole number"),
    (rb"(<tr><td>Ohio County</td><td>Number of food stamp recipients</td><td class=\"rightAlign\">)251", rb"\g<1>$251", "is not a whole number"),
    (rb"(<tr><td>Ohio County</td><td>Total food stamps issued</td><td class=\"rightAlign\">)\$46,029", rb"\g<1>46,029", "is not a whole number of dollars"),
    (rb"(<tr><td>Ohio County</td><td>Number of food stamp recipients</td><td class=\"rightAlign\">)251", rb"\g<1>252",
     "the counties' persons sum to 427807, and the Indiana row prints 427806"),
])
def test_a_changed_page_is_refused(pattern, new, message):
    with pytest.raises(ParseError, match=message):
        read_month(_page(_edit(NOV.read_bytes(), pattern, new)), COUNTIES)


def test_a_renamed_or_absent_county_is_refused():
    data = NOV.read_bytes()
    with pytest.raises(ParseError, match=r"areas not known \['Ohio Co\.'\], areas missing \['Ohio County'\]"):
        read_month(_page(data.replace(b"<td>Ohio County</td>", b"<td>Ohio Co.</td>")), COUNTIES)
    with pytest.raises(ParseError, match=r"areas not known \[\], areas missing \['Ohio County'\]"):
        read_month(_page(re.sub(rb"<tr><td>Ohio County</td>.*?</tr>", b"", data)), COUNTIES)


def test_a_month_not_fetched_or_with_no_data_is_refused():
    with pytest.raises(ParseError, match="no STATS Indiana page is archived for 2023-02"):
        parse([_page(_month("2023-01"), "2023-01"), _page(_month("2023-03", 1), "2023-03")], county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="two STATS Indiana pages for one month"):
        parse([_page(_month("2023-01"), "2023-01")] * 2, county_codes_path=COUNTIES)
    with pytest.raises(ParseError, match="2 data tables, expected one"):
        read_table(NOV.read_bytes() + b'<table class="formatted"></table>', "2026-11", "x")
    assert read_table(EMPTY, "2026-12", "x") is None
    with pytest.raises(ParseError, match="no data for 2026-12"):
        read_month(_page(EMPTY, "2026-12"), COUNTIES)
    with pytest.raises(ParseError, match="name no month"):  # a block page is not the page that says there is no data
        read_table(b"<html>Access Denied</html>", "2026-12", "x")


def test_a_month_printed_again_as_another_is_refused():
    # As the source prints August 2021's figures under October 2021 (docs/sources/in.md).
    with pytest.raises(ParseError, match="for 2023-03 is its figure for 2023-01, printed again"):
        parse([_page(_month(m, more), m) for m, more in (("2023-01", 0), ("2023-02", 1), ("2023-03", 0))], county_codes_path=COUNTIES)


# --- the check against FSSA's reports ------------------------------------------------------


@pytest.fixture(scope="module")
def two_months():
    return parse([_page(_month("2023-01"), "2023-01"), _page(_month("2023-02", 1), "2023-02")], county_codes_path=COUNTIES)


def _ohio(month="2023-02", columns=("2023-02", "2023-01", "2022-02"), **changed) -> Report:
    # Ohio County's figures in `two_months`; the year-ago column is before the window, so any figure passes.
    values = {"benefits_usd": (46030, 46029, 7), "households": (124, 123, 7), "persons": (252, 251, 7), "applications": (9, 9, 9)}
    return Report("Ohio County", month, columns, {**values, **changed}, "2026-10-24", "sha", "MMR-Ohio-en-us.pdf")


def test_a_report_that_agrees_is_counted(two_months):
    assert check_against_stats([_ohio()], two_months, county_codes_path=COUNTIES) == (6, 0)
    # A report for a month STATS Indiana has not published is compared where it can be.
    ahead = _ohio("2023-03", ("2023-03", "2023-02", "2022-03"), benefits_usd=(1, 46030, 1), households=(1, 124, 1), persons=(1, 252, 1))
    assert check_against_stats([ahead], two_months, county_codes_path=COUNTIES) == (3, 3)


@pytest.mark.parametrize("measure, printed, message", [
    ("persons", (253, 251, 7), r"Ohio County 2023-02 persons: STATS Indiana 252, MMR-Ohio-en-us\.pdf \(report month\) 253"),
    ("households", (124, 122, 7), r"Ohio County 2023-01 households: STATS Indiana 123, MMR-Ohio-en-us\.pdf \(prior month\) 122"),
    ("benefits_usd", (46031, 46029, 7), "1 figures printed by an FSSA report differ"),
])
def test_a_report_that_differs_stops_the_parse_until_a_person_settles_it(two_months, monkeypatch, measure, printed, message):
    report = _ohio(**{measure: printed})
    with pytest.raises(ParseError, match=message):
        check_against_stats([report], two_months, county_codes_path=COUNTIES)
    col = next(i for i in (0, 1) if printed[i] != _ohio().values[measure][i])
    key = ("in:18115", report.column_months[col], measure)
    monkeypatch.setattr(reports, "SETTLED", {key: (_ohio().values[measure][col], printed[col])})
    assert check_against_stats([report], two_months, county_codes_path=COUNTIES) == (6, 0)
    monkeypatch.setattr(reports, "SETTLED", {key: (_ohio().values[measure][col], printed[col] + 1)})  # settled for another figure
    with pytest.raises(ParseError, match=message):
        check_against_stats([report], two_months, county_codes_path=COUNTIES)


def test_applications_can_be_partial_in_a_month_the_other_measures_are_compared(two_months):
    applications, _ = reports.select_rows([_ohio()], county_codes_path=COUNTIES)
    assert {r.measure for r in applications} == {"applications"}
    assert all("partial_month" in r.flags for r in applications if r.month == "2023-02")
    fns = pl.DataFrame({"state_fips": ["18"] * 2, "month": ["2023-01", "2023-02"], "measure": ["persons"] * 2, "value": [427806, 427807]})
    table = reconcile(to_dataframe(two_months + applications), fns, "18").table
    assert "applications" not in table["measure"].to_list() and "fns_partial" not in table["gap_flag"].to_list()
    assert table.filter(pl.col("measure") == "persons")["ratio"].to_list() == [1.0, 1.0]


# --- the fetch ------------------------------------------------------------------------------


class Site:
    """STATS Indiana's form: a page a month to `newest`, with new bytes on every request."""

    def __init__(self, newest: str):
        self.newest, self.asked, self.changed, self.missing, self.answers = newest, [], {}, set(), {}

    def __call__(self, req: httpx.Request) -> httpx.Response:
        assert req.method == "POST" and str(req.url) == fetching.FORM_URL
        form = {k: v[0] for k, v in parse_qs(req.content.decode()).items()}
        assert (form["geo"], form["datacode"], form["geotype"]) == ("S18;CL___", "All", "a")
        month = f"{form['year']}-{form['month']}"
        self.asked.append(month)
        if month in self.answers:
            return httpx.Response(200, content=self.answers[month])
        if month > self.newest or month in self.missing:
            return httpx.Response(200, content=EMPTY)
        return httpx.Response(200, content=_month(month, self.changed.get(month, 0)) + b"<!-- Produced on %d -->" % len(self.asked))

    def fetch(self, raw: Path, day: dt.date, **kwargs):
        client = httpx.Client(transport=httpx.MockTransport(self))
        self.asked.clear()
        return fetching.fetch_stats(raw_dir=raw, fetch_date=day, client=client, pause=0, **kwargs)


def test_a_run_gets_the_months_not_on_file_then_only_the_recent_ones_and_stores_only_changes(tmp_path):
    raw, site = tmp_path / "data" / "raw", Site("2024-05")
    # June 2024 is over and not yet published, which is no fault.
    first = site.fetch(raw, dt.date(2024, 7, 3))
    assert site.asked == months_between("2023-01", "2024-06") and len(first) == 17
    assert first[-1].url == fetching.FORM_URL + "#year=2024&month=05"
    assert first[-1].path == "data/raw/in/2024-07-03/stats-indiana-fssa_2024-05.html.gz"
    assert read_table(gzip.decompress((raw / "in/2024-07-03/stats-indiana-fssa_2024-05.html.gz").read_bytes()), "2024-05", "x")
    assert site.fetch(raw, dt.date(2024, 7, 3)) == [] and site.asked == months_between("2023-07", "2024-06")
    # One month revised and one published. The older copy stays, and the newest is the one read.
    site.changed, site.newest = {"2024-02": 5}, "2024-06"
    assert [r.url[-8:] for r in site.fetch(raw, dt.date(2024, 7, 10))] == ["month=02", "month=06"]
    held = fetching.newest_pages(read_log(raw / "fetch_log.jsonl"))
    assert held["2024-02"].fetch_date == "2024-07-10" and held["2024-01"].fetch_date == "2024-07-03"
    # A revision older than a year is found when every month is asked for.
    site.changed["2023-01"] = 7
    assert site.fetch(raw, dt.date(2024, 7, 17)) == []
    assert [r.url[-8:] for r in site.fetch(raw, dt.date(2024, 7, 17), all_months=True)] == ["month=01"]
    assert len(site.asked) == 18


def test_a_month_that_should_have_data_and_has_none_fails_the_run(tmp_path):
    raw, site = tmp_path / "data" / "raw", Site("2023-03")
    site.missing = {"2023-02"}
    with pytest.raises(ParseError, match="no data for 2023-02, and has published 2023-03"):
        site.fetch(raw, dt.date(2023, 4, 20))
    assert sorted(fetching.newest_pages(read_log(raw / "fetch_log.jsonl"))) == ["2023-01", "2023-03"]
    # The newest month on file, taken down.
    site.missing = {"2023-03"}
    with pytest.raises(ParseError, match="no data for 2023-03, and has published 2023-03"):
        site.fetch(raw, dt.date(2023, 4, 27))


def test_a_refused_page_is_not_stored_and_does_not_cost_the_county_reports(tmp_path):
    raw, site = tmp_path / "data" / "raw", Site("2023-02")
    site.answers = {"2023-02": b"<html>Access Denied</html>"}

    def answer(req):
        if req.method == "POST":
            return site(req)
        if str(req.url) == fetch_reports.INDEX_URL:
            return httpx.Response(200, content=(FIX / "in" / "index.html").read_bytes())
        return httpx.Response(200, content=b"%PDF-1.7\n" + str(req.url).encode())

    with pytest.raises(fetch_reports.FetchIncomplete, match="STATS Indiana: .*month=02 as served: asked for 2023-02"):
        fetch_reports.fetch_in(raw_dir=raw, fetch_date=dt.date(2023, 3, 20), client=httpx.Client(transport=httpx.MockTransport(answer)), pause=0)
    names = {p.name for p in (raw / "in" / "2023-03-20").iterdir()}
    assert "stats-indiana-fssa_2023-01.html.gz" in names and "stats-indiana-fssa_2023-02.html.gz" not in names
    assert sum(n.endswith(".pdf") for n in names) == 92 + 30
