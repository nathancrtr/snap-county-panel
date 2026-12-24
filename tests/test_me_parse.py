"""Maine's county summary: values read by eye from renderings of the fixture pages (2026-12-22),
the refusals, and which archived copy of a month the parse command reads."""

import datetime as dt
from dataclasses import replace
from pathlib import Path

import pytest

from snap_panel import cli, paths
from snap_panel.commands import _util, me as me_command  # imported before a test patches paths.RAW_DIR, or they would keep the patched one
from snap_panel.fetch.archive import archive_bytes
from snap_panel.fetch.me import FILES_BASE, INDEX_FILENAME, INDEX_URL, WORKBOOK_NAME, WORKBOOK_URL, reports_by_month
from snap_panel.parse import me
from snap_panel.parse.common import ParseError
from snap_panel.parse.me import Cell, parse_lines, parse_pdf, read_summary

FIX = Path(__file__).parent / "fixtures"
CODES = FIX / "census" / "national_county2020_me.txt"
FILES = {p.name[:7]: p for p in (FIX / "me").glob("20*.pdf")}
COUNTIES = {"Androscoggin": "23001", "Aroostook": "23003", "Cumberland": "23005", "Franklin": "23007", "Hancock": "23009",
            "Kennebec": "23011", "Knox": "23013", "Lincoln": "23015", "Oxford": "23017", "Penobscot": "23019",
            "Piscataquis": "23021", "Sagadahoc": "23023", "Somerset": "23025", "Waldo": "23027", "Washington": "23029", "York": "23031"}


def _parse(month, data=None):
    return parse_pdf(data or FILES[month].read_bytes(), expected_month=month, vintage="2026-12-09", raw_sha256="sha", county_codes_path=CODES)


@pytest.fixture(scope="module")
def parsed():
    return {m: {(r.source_unit_id, r.measure): r for r in _parse(m)} for m in FILES}


@pytest.fixture(scope="module")
def summaries():
    return {m: read_summary(p.read_bytes(), CODES) for m, p in FILES.items()}


# month -> unit -> (cases, individuals, issuance in whole dollars), as printed
READ = {
    # FS, last page of 31. Every issuance has cents: Androscoggin $4,007,995.91, County Unknown
    # $10,553.48, Cumberland $5,341,349.42, Franklin $845,822.01, York $3,497,405.87. Final
    # Totals: cases "102,77" over "0", $33,794,388.42.
    "2023-08": {"23001": (11138, 20659, 4007996), "unknown": (38, 67, 10553), "23005": (16163, 26780, 5341349),
                "23007": (2666, 4687, 845822), "23031": (10908, 18646, 3497406), "state": (102770, 178981, 33794388)},
    # FS, "County" and "Grand Total"
    "2024-03": {"23001": (11810, 21408, 3727119), "unknown": (53, 85, 14112), "23019": (14122, 23961, 4033179),
                "23031": (11379, 19399, 3265383), "state": (106925, 184339, 31271078)},
    # FS, last page of 31. Final Totals: cases "106,36" over "7".
    "2024-12": {"23003": (8127, 13964, 2295533), "unknown": (21, 29, 5715), "23021": (1803, 3279, 560801),
                "23031": (11237, 19015, 3256124), "state": (106367, 182369, 31668618)},
    # FS, no month on the page
    "2025-07": {"23001": (11119, 20409, 3563996), "unknown": (25, 32, 6476), "23005": (15526, 25056, 4453346),
                "23023": (1751, 2973, 501711), "23029": (3672, 6538, 1091811), "state": (101229, 173157, 29693798)},
    # SNAP, dollars as "$ 3,750,280.00"
    "2026-06": {"23001": (9957, 18191, 3750280), "unknown": (50, 63, 15732), "23005": (13578, 21538, 4415088),
                "23021": (1567, 2795, 546799), "23031": (9478, 15842, 3118862), "state": (91371, 154629, 30898358)},
    # SNAP, dollars as "3184332"
    "2026-09": {"23001": (9552, 17229, 3184332), "unknown": (46, 52, 12862), "23005": (13171, 20634, 4040119),
                "23019": (12053, 19881, 3737632), "23027": (2886, 4931, 889527), "state": (88650, 148810, 27546882)},
}


@pytest.mark.parametrize("month", sorted(READ))
def test_values_read_by_eye(parsed, month):
    for unit, want in READ[month].items():
        got = tuple(parsed[month][f"me:{unit}", m].value for m in ("households", "persons", "benefits_usd"))
        assert got == want, unit


def test_every_fixture_has_values_read_by_eye():
    assert set(FILES) == set(READ)


def test_units_flags_and_provenance(parsed):
    for month, rows in parsed.items():
        assert len(rows) == 18 * 3
        assert {r.source_unit_name: r.county_fips for r in rows.values()} == {**COUNTIES, "County Unknown": None, "Maine": None}
        assert all(r.source_unit_id == f"me:{r.county_fips}" for r in rows.values() if r.county_fips)
        assert {r.source_unit_id for r in rows.values() if not r.county_fips} == {"me:unknown", "me:state"}
        assert all((r.month, r.state_fips, r.source_id, r.vintage, r.raw_sha256) == (month, "23", "me", "2026-12-09", "sha") for r in rows.values())
        assert all(("state_total" in r.flags) == (r.source_unit_id == "me:state") for r in rows.values())
        rounded = {r.source_unit_id for r in rows.values() if "cents_rounded" in r.flags}
        # August 2023 prints cents in all 17 rows and the total; the other five fixtures in none.
        assert len(rounded) == (18 if month == "2023-08" else 0)
        assert all(r.measure == "benefits_usd" for r in rows.values() if "cents_rounded" in r.flags)


# --- refusals ----------------------------------------------------------------------------------


def _lines(summaries, month, edits=(), drop=(), insert=()):
    """The page's lines with cells replaced ((row, column, text), ...), rows dropped, or lines inserted ((index, texts), ...)."""
    page, lines = summaries[month]
    out = []
    for line in lines:
        if line[0].text in drop:
            continue
        cells = list(line)
        for row, col, text in edits:
            if line[0].text == row:
                cells[col] = replace(cells[col], text=text)
        out.append(tuple(cells))
    for i, texts in insert:
        out.insert(i % (len(out) + 1), tuple(Cell(t, 14.0 + 60 * k, 20.0 + 60 * k) for k, t in enumerate(texts)))
    return page, out


def _refuses(summaries, month, match, expected_month=None, page=None, **edit):
    where, lines = _lines(summaries, month, **edit)
    with pytest.raises(ParseError, match=match):
        parse_lines(page or where, lines, expected_month=expected_month or month, vintage="v", raw_sha256="s", county_codes_path=CODES)


def test_the_unedited_lines_parse(summaries):
    for month in FILES:
        page, lines = _lines(summaries, month)
        assert len(parse_lines(page, lines, expected_month=month, vintage="v", raw_sha256="s", county_codes_path=CODES)) == 54
    assert {m: summaries[m][0] for m in FILES} == {"2023-08": "last", "2024-03": "first", "2024-12": "last",
                                                   "2025-07": "first", "2026-06": "first", "2026-09": "first"}


def test_rows_that_do_not_sum_to_the_total_are_refused(summaries):
    # July 2025, Knox: cases 2,444, individuals 4,111, issuance $729,351.00
    _refuses(summaries, "2025-07", "sum to 101230 households, 'Final Totals' prints 101229", edits=[("Knox", 7, "2,445")])
    _refuses(summaries, "2025-07", "sum to 173156 persons", edits=[("Knox", 8, "4,110")])
    _refuses(summaries, "2025-07", r"sum to 2969379801 benefits_usd \(cents\)", edits=[("Knox", 9, "$729,351.01")])


def test_a_state_row_unlike_the_total_is_refused(summaries):
    _refuses(summaries, "2025-07", "the Maine row .* is not 'Final Totals'", edits=[("Maine", 8, "173,158")])
    _refuses(summaries, "2025-07", "not followed by the State header and the Maine row", drop=["Maine"])


def test_a_row_missing_twice_or_unknown_is_refused(summaries):
    _refuses(summaries, "2025-07", r"no row for \['Waldo'\]", drop=["Waldo"])
    _refuses(summaries, "2025-07", r"no row for \['County Unknown'\]", drop=["County Unknown"])
    _refuses(summaries, "2025-07", "'Waldo' appears twice", edits=[("Washington", 0, "Waldo")])
    _refuses(summaries, "2025-07", "'Wald' is not a Maine county", edits=[("Waldo", 0, "Wald")])
    _refuses(summaries, "2024-12", "no 'Final Totals' row", drop=["Final Totals", "7", "Report run on: Jan 01, 2025"])


def test_a_cell_that_is_no_figure_is_refused(summaries):
    _refuses(summaries, "2025-07", "'Knox': not a figure: '-'", edits=[("Knox", 7, "-")])
    _refuses(summaries, "2025-07", "'Knox': not a count: '24,44'", edits=[("Knox", 7, "24,44")])
    _refuses(summaries, "2025-07", r"'Knox': not a count: '\$2,444'", edits=[("Knox", 7, "$2,444")])
    _refuses(summaries, "2025-07", r"not an amount in dollars: '\$72,9351.00'", edits=[("Knox", 9, "$72,9351.00")])
    page, lines = _lines(summaries, "2025-07")
    lines = [line[:-1] if line[0].text == "Knox" else line for line in lines]
    with pytest.raises(ParseError, match="'Knox' has 12 cells .*, expected 13"):
        parse_lines(page, lines, expected_month="2025-07", vintage="v", raw_sha256="s", county_codes_path=CODES)


def test_the_wrapped_digit_belongs_under_the_total_cases(summaries):
    # December 2024: without the "7" on its own line the total's cases are "106,36".
    _refuses(summaries, "2024-12", "'Final Totals': not a count: '106,36'", drop=["7"])
    page, lines = _lines(summaries, "2024-12")
    moved = [(Cell("7", 500.0, 505.0),) if line[0].text == "7" else line for line in lines]
    with pytest.raises(ParseError, match="'7' printed alone under 'Final Totals' is not under its cases"):
        parse_lines(page, moved, expected_month="2024-12", vintage="v", raw_sha256="s", county_codes_path=CODES)


def test_a_changed_header_title_or_unknown_line_is_refused(summaries):
    _refuses(summaries, "2025-07", "not a county summary header on the first page", edits=[("County Name", 1, "RCA Case")])
    _refuses(summaries, "2025-07", "not a county summary header on the last page", page="last")
    _refuses(summaries, "2025-07", "first line is", insert=[(0, ["Overflow A"])])
    _refuses(summaries, "2025-07", "not a line of the county summary: 'Preliminary'", insert=[(-1, ["Preliminary"])])


def test_the_month_is_the_indexs_and_the_page_must_not_contradict_it(summaries):
    _refuses(summaries, "2026-09", "the page is for 2026-09, and the index links it as 2026-08", expected_month="2026-08")
    # July 2025's page prints no month; it was run on August 4, 2025.
    _refuses(summaries, "2025-07", "prints no month and was run in 2025-08, not in the month after 2025-06", expected_month="2025-06")
    _refuses(summaries, "2025-07", "no 'Report run on:' date", drop=["Report run on:"])


def test_a_run_date_is_checked_only_where_the_page_prints_no_month(summaries):
    page, lines = _lines(summaries, "2026-09")
    late = [tuple(Cell(c.text.replace("Oct 02", "Dec 02"), c.x0, c.x1) for c in line) for line in lines]
    assert late != lines
    assert len(parse_lines(page, late, expected_month="2026-09", vintage="v", raw_sha256="s", county_codes_path=CODES)) == 54


def test_a_file_without_the_summary_is_refused():
    other = (FIX / "al" / "2026-05_STAT0526.pdf").read_bytes()
    with pytest.raises(ParseError, match="neither the first page nor the last"):
        _parse("2026-05", other)


def test_a_december_run_dates_the_year_before():
    assert me._next_month("2024-12") == "2025-01" and me._next_month("2025-07") == "2025-08"


# --- which copy of a month is read ---------------------------------------------------------------


def _index(*rows) -> bytes:
    body = "".join(f'<tr><td>{y}</td><td><a href="/dhhs/sites/maine.gov.dhhs/files/inline-files/{name}">{m} (PDF)</a></td><td></td></tr>' for y, m, name in rows)
    return (f'<html><head><link rel="canonical" href="{INDEX_URL}"></head><body><h2>Geographic Distribution of Programs and Benefits</h2>'
            f"<table><tr><th>Year</th><th>Month</th><th>Overflow A</th></tr>{body}</table></body></html>").encode()


def _store(raw, day, name, data, url=None):
    return archive_bytes("me", url or FILES_BASE + name, data, raw_dir=raw, fetch_date=dt.date(2026, 12, day), filename=name, status=0)


def test_the_file_the_newest_index_links_is_read(tmp_path):
    raw = tmp_path / "data" / "raw"
    _store(raw, 1, INDEX_FILENAME, _index(("2023", "January", "jan.pdf"), ("2023", "February", "feb.pdf")), INDEX_URL)
    _store(raw, 1, "jan.pdf", b"%PDF jan")
    _store(raw, 1, "feb.pdf", b"%PDF feb")
    got = reports_by_month(raw)
    assert {m: r.path for m, r in got.items()} == {"2023-01": "data/raw/me/2026-12-01/jan.pdf", "2023-02": "data/raw/me/2026-12-01/feb.pdf"}
    # January is replaced under a new name. Until it is imported the old copy stands.
    _store(raw, 2, INDEX_FILENAME, _index(("2023", "January", "jan2.pdf"), ("2023", "February", "feb.pdf")), INDEX_URL)
    assert reports_by_month(raw)["2023-01"].path.endswith("2026-12-01/jan.pdf")
    _store(raw, 2, "jan2.pdf", b"%PDF jan revised")
    assert reports_by_month(raw)["2023-01"].path.endswith("2026-12-02/jan2.pdf")
    # A later save of the old address does not displace the file the index links now, and a new
    # copy at the current address does.
    _store(raw, 3, "jan.pdf", b"%PDF jan again")
    assert reports_by_month(raw)["2023-01"].path.endswith("2026-12-02/jan2.pdf")
    _store(raw, 4, "jan2.pdf", b"%PDF jan revised twice")
    assert reports_by_month(raw)["2023-01"].path.endswith("2026-12-04/jan2.pdf")


def test_a_month_nobody_saved_is_refused(tmp_path):
    raw = tmp_path / "data" / "raw"
    assert reports_by_month(raw) == {}
    names = [("2023", m, f"{m}.pdf") for m in ("January", "February", "March", "April")]
    _store(raw, 1, INDEX_FILENAME, _index(*names), INDEX_URL)
    _store(raw, 1, "January.pdf", b"%PDF 1")
    _store(raw, 1, "March.pdf", b"%PDF 3")
    with pytest.raises(ValueError, match="no archived report for 2023-02; save it"):
        reports_by_month(raw)
    _store(raw, 1, "February.pdf", b"%PDF 2")
    assert list(reports_by_month(raw)) == ["2023-01", "2023-02", "2023-03"]  # April is listed and is the newest, so not a gap
    _store(raw, 1, "stray.pdf", b"%PDF ?")
    with pytest.raises(ValueError, match="stray.pdf: no archived copy of the index links its address"):
        reports_by_month(raw)


def test_parse_me_checks_the_reports_it_compares_with(tmp_path, monkeypatch, capsys):
    from snap_panel.parse import common

    raw = tmp_path / "data" / "raw"
    for mod in (paths, me_command, _util):
        monkeypatch.setattr(mod, "RAW_DIR", raw, raising=False)
        monkeypatch.setattr(mod, "REPO_ROOT", tmp_path, raising=False)
    monkeypatch.setattr("snap_panel.fetch.me.FIRST_MONTH", "2026-09")
    written = {}
    monkeypatch.setattr(common, "write_interim", lambda source_id, rows: written.setdefault(source_id, rows) and tmp_path / "me.parquet")
    monkeypatch.setattr(me, "counties_for_state", lambda st, path=None: _codes(st))
    assert cli.main(["parse", "me"]) == 1
    assert "no archived me report" in capsys.readouterr().err
    _store(raw, 5, INDEX_FILENAME, _index(("2026", "September", "Sep.pdf")), INDEX_URL)
    _store(raw, 5, "Sep.pdf", FILES["2026-09"].read_bytes())
    _store(raw, 6, INDEX_FILENAME, _index(("2026", "September", "SepRevised.pdf")), INDEX_URL)
    _store(raw, 6, WORKBOOK_NAME, (FIX / "me" / WORKBOOK_NAME).read_bytes(), WORKBOOK_URL)
    assert cli.main(["parse", "me"]) == 0
    out = capsys.readouterr()
    assert "links another file for 2026-09 (SepRevised.pdf)" in out.err
    assert {r.vintage for r in written["me"]} == {"2026-12-06"}
    # A report whose page contradicts the index stops the parse, and the file is named.
    _store(raw, 7, INDEX_FILENAME, _index(("2026", "September", "June.pdf")), INDEX_URL)
    _store(raw, 7, "June.pdf", FILES["2026-06"].read_bytes())
    with pytest.raises(ParseError, match="2026-12-07/June.pdf: .*the page is for 2026-06, and the index links it as 2026-09"):
        cli.main(["parse", "me"])


def _codes(st):
    from snap_panel.crosswalk.counties import counties_for_state

    return counties_for_state(st, CODES)
