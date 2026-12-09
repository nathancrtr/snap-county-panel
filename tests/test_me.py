"""Maine's hand import: the index page gives each report its month and address, a name it does
not link stops the import before anything moves, and the import says which months are missing."""

import datetime as dt
from pathlib import Path

import pytest

from snap_panel import cli
from snap_panel.fetch import importer
from snap_panel.fetch.archive import IMPORT_AGENT, read_log
from snap_panel.fetch.me import PartialImport, import_me, missing_message, missing_months, read_index

FIX = Path(__file__).parent / "fixtures" / "me"
INDEX = (FIX / "data-reports.html").read_bytes()  # the Wayback Machine's copy of 2026-10-09
INDEX_ADDRESS = "https://www.maine.gov/dhhs/ofi/about-us/data-reports"
FILES = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/"
HREF = "/dhhs/sites/maine.gov.dhhs/files/inline-files/"
DAY = dt.date(2026, 12, 8)
SAVED_PAGE = "Data & Reports _ Department of Health and Human Services.html"

# Read off the fixture page by eye: each row's Year cell and Month link, the link's file name decoded.
# These are also the names the 45 files were saved under by hand.
NAMES = {
    "2023-01": "January (PDF) 1.pdf",  # no year in the name
    "2023-02": "Feb 2023 Geo report.pdf",
    "2023-03": "March Geographic Distribution.pdf",  # no year
    "2023-04": "April 2023 Geographic Distribution.pdf",
    "2023-05": "May 2023 Geographical Report.pdf",
    "2023-06": "Geo Dist June 2023.pdf",
    "2023-07": "July 2023 Geographical Distribution Report.pdf",
    "2023-08": "Aug GEO Report.pdf",  # no year, the month abbreviated
    "2023-09": "Geographical Report Sept 2023.pdf",
    "2023-10": "Geographic Report October 2023.pdf",
    "2023-11": "Nov 2023 Geographic Distribution Report.pdf",
    "2023-12": "Dec2023GeoReport.pdf",
    "2024-01": "JanGEOReport2024.pdf",
    "2024-02": "Feb Geographic Report 2024.2.pdf",
    "2024-03": "March Geographic Report 2024.2.pdf",
    "2024-04": "April Geographic Report 2024.2.pdf",
    "2024-05": "May 2024 Geographic Distribution.pdf",
    "2024-06": "June 2024 Geographic Distribution Report.pdf",
    "2024-07": "July 2024 Geographic Distribution Report.pdf",
    "2024-08": "August 2024 Geographic Distribution Report.pdf",
    "2024-09": "Sept 2024 Geographic Report.pdf",
    "2024-10": "Oct 2024 Geographic Distribution Report.pdf",
    "2024-11": "Nov 2024 Geographic Distribution Report.pdf",
    "2024-12": "December 2024 Geographic Report.pdf",
    "2025-01": "January 2025 Geographic Distristibution Report.pdf",
    "2025-02": "Feb 2025 Geographic Distribution Report.pdf",
    "2025-03": "March 2025 Geographic Distribution Report.pdf",
    "2025-04": "April 2025 Geographic Distribution.pdf",
    "2025-05": "May 2025 Geographic Distribution Report.pdf",
    "2025-06": "June 2025 Geographic Distribution Report.pdf",
    "2025-07": "July 2025 Geographic Distribution Report.pdf",
    "2025-08": "August Geographic Distribution Report 2025.pdf",
    "2025-09": "Sept 2025 Geographic Distribution Report.pdf",
    "2025-10": "October 2025 Geographic Distribution Report.pdf",
    "2025-11": "Nov 2025 Geographic Distribution Report.pdf",
    "2025-12": "December 2025 Geographic Distribution Report.pdf",
    "2026-01": "January 2026 Geographic Distribution Report.pdf",
    "2026-02": "Feburary 2026 Geographic Distribution Report.pdf",
    "2026-03": "March 2026 Geographic Distribution Report.pdf",
    "2026-04": "April 2026 Geographic Report.pdf",
    "2026-05": "MayGEORevisedReport2026 (002).pdf",
    "2026-06": "JunGEOReport2026.pdf",
    "2026-07": "JulGEOReport2026.pdf",
    "2026-08": "August 2026 Geographic Report.pdf",
    "2026-09": "SepGEOReport2026.pdf",  # link text "September (2026)"
}


def _page(rows, *, canonical: str = INDEX_ADDRESS, header=("Year", "Month", "Overflow A"), heading="Geographic Distribution of Programs and Benefits") -> bytes:
    """A Data & Reports page in the markup of the real one: rows of (year, link text, report href, overflow href or "")."""
    head = "".join(f"<th>{h}</th>" for h in header)
    body = "".join(
        f'<tr><td>{y}</td><td><a href="{href}" title="t">{text}</a></td><td>{f'<a href="{over}">{text}</a>' if over else ''}</td></tr>'
        for y, text, href, over in rows
    )
    link = f'<link rel="canonical" href="{canonical}" />' if canonical else ""
    return (f"<html><head>{link}</head><body><h2>Summary Count</h2><table><tr><td>2026</td></tr></table>"
            f"<h2>{heading}</h2><table><thead><tr>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table></body></html>").encode()


def _row(year: str, word: str, name: str, *, text: str | None = None) -> tuple[str, str, str, str]:
    href = HREF + name.replace(" ", "%20")
    return (year, text or f"{word} (PDF)", href, href.replace(".pdf", "%20Overflow.pdf"))


def _table(table_html: str) -> bytes:
    """A page whose Geographic Distribution table is exactly `table_html`."""
    return (f'<html><head><link rel="canonical" href="{INDEX_ADDRESS}" /></head><body>'
            f"<h2>Geographic Distribution of Programs and Benefits</h2>{table_html}</body></html>").encode()


HEAD_ROW = "<tr><th>Year</th><th>Month</th><th>Overflow A</th></tr>"


def _drop(tmp_path: Path, files: dict[str, bytes]) -> tuple[Path, Path]:
    raw = tmp_path / "data" / "raw"
    drop = tmp_path / "data" / "import" / "me"
    drop.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (drop / name).write_bytes(data)
    return drop, raw


def _log_lines(raw: Path) -> list[str]:
    log = raw / "fetch_log.jsonl"
    return log.read_text().splitlines() if log.exists() else []


# The index page.


def test_the_index_gives_each_report_its_month_and_address():
    index = read_index(INDEX.decode("utf-8"))
    assert {r.month: r.name for r in index.reports.values()} == NAMES
    assert index.reports["January (PDF) 1.pdf"].url == FILES + "January%20%28PDF%29%201.pdf"
    assert index.reports["MayGEORevisedReport2026 (002).pdf"].url == FILES + "MayGEORevisedReport2026%20%28002%29.pdf"
    assert index.reports["Aug GEO Report.pdf"].url == FILES + "Aug%20GEO%20Report.pdf"
    assert index.reports["SepGEOReport2026.pdf"].url == FILES + "SepGEOReport2026.pdf"
    assert index.overflow["September 2026 Geographic Overflow Report.pdf"] == "2026-09"
    assert index.overflow["January (PDF).pdf"] == "2023-01"


def test_the_address_is_kept_as_linked():
    # Literal parentheses in an href stay literal; the name is the decoded segment.
    [rep] = read_index(_page([("2026", "May (PDF)", HREF + "May%20Report%20(002).pdf", "")]).decode()).reports.values()
    assert (rep.url, rep.name, rep.month) == (FILES + "May%20Report%20(002).pdf", "May Report (002).pdf", "2026-05")


def test_whitespace_in_the_heading_header_and_link_text_is_normalized():
    page = _page([("2025", "July\n      (PDF)", HREF + "July.pdf", "")], header=(" Year\n", "Month", "Overflow\n  A"),
                 heading="Geographic  Distribution\n of Programs and Benefits")
    assert {r.month for r in read_index(page.decode()).reports.values()} == {"2025-07"}


def test_a_year_is_a_whole_word():
    page = _page([("2026", "May (PDF, 1024 KB)", HREF + "May.pdf", "")])
    assert [r.month for r in read_index(page.decode()).reports.values()] == ["2026-05"]


@pytest.mark.parametrize("page, match", [
    (b"<html><head><title>Request blocked</title></head><body>Generated by cloudfront (CloudFront)</body></html>", "canonical"),
    (_page([_row("2025", "July", "July 2025 Report.pdf")], canonical="https://www.maine.gov/dhhs/ofi/about-us/data-reports/archive"), "canonical"),
    (_page([_row("2025", "July", "July 2025 Report.pdf")], canonical=f"http://web.archive.org/web/2026/{INDEX_ADDRESS}"), "canonical"),
    (_page([_row("2025", "July", "July 2025 Report.pdf")], header=("Year", "Month")), "header"),
    (_page([_row("2025", "Sept", "Sept 2025 Report.pdf")]), "does not start with a month"),
    (_page([_row("2025", "September", "a.pdf", text="September (2026)")]), "year other than"),
    (_page([], heading="Geographic Distribution Of Programs and Benefits"), "no Geographic Distribution"),
    (_table("<table></table>"), "no Geographic Distribution"),
    (_table(f"<table>{HEAD_ROW}<tr><td>2025<table><tr><td>x</td></tr></table></td></tr></table>"), "a table inside"),
    # One row rule each.
    (_table(f'<table>{HEAD_ROW}<tr><td>2025</td><td><a href="{HREF}a.pdf">July (PDF)</a></td></tr></table>'), "has 2 cells, expected 3"),
    (_table(f'<table>{HEAD_ROW}<tr><td>FY25</td><td><a href="{HREF}a.pdf">July (PDF)</a></td><td></td></tr></table>'), "Year cell 'FY25'"),
    (_table(f'<table>{HEAD_ROW}<tr><td>2025</td><td>July (PDF)</td><td></td></tr></table>'), "0 links in the Month cell"),
    (_table(f'<table>{HEAD_ROW}<tr><td>2025</td><td><a href="{HREF}a.pdf">July</a> <a href="{HREF}b.pdf">(PDF)</a></td><td></td></tr></table>'), "2 links in the Month cell"),
    (_page([_row("2025", "July", "July 2025 Report.pdf"), _row("2025", "July", "July 2025 Report Revised.pdf")]), "2025-07 is linked twice"),
    (_page([_row("2025", "July", "Report.pdf"), _row("2025", "June", "Report.pdf")]), "Report.pdf is linked twice"),
    # One link-check guard each.
    (_page([("2025", "July (PDF)", "/dhhs/sites/maine.gov.dhhs/files/other/a.pdf", "")]), "not a PDF under"),
    (_page([("2025", "July (PDF)", HREF + "July.xlsx", "")]), "not a PDF under"),
    (_page([("2025", "July (PDF)", HREF + "a.pdf?v=b.pdf", "")]), "not a PDF under"),
    (_page([("2025", "July (PDF)", HREF + "a.pdf#b.pdf", "")]), "not a PDF under"),
    (_page([("2025", "July (PDF)", HREF + "sub/a.pdf", "")]), "not a PDF under"),
])
def test_a_page_that_is_not_the_index_or_has_changed_is_refused(page, match):
    with pytest.raises(ValueError, match=match):
        read_index(page.decode())


# The import.


def test_import_archives_the_page_first_then_the_reports_against_their_addresses(tmp_path):
    drop, raw = _drop(tmp_path, {SAVED_PAGE: INDEX, "Aug GEO Report.pdf": b"%PDF-1.7 aug 2023", "MayGEORevisedReport2026 (002).pdf": b"%PDF-1.7 may 2026"})
    recs = import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert [(r.path, r.url) for r in recs] == [
        ("data/raw/me/2026-12-08/data-reports.html", "https://www.maine.gov/dhhs/ofi/about-us/data-reports"),
        ("data/raw/me/2026-12-08/Aug GEO Report.pdf", FILES + "Aug%20GEO%20Report.pdf"),
        ("data/raw/me/2026-12-08/MayGEORevisedReport2026 (002).pdf", FILES + "MayGEORevisedReport2026%20%28002%29.pdf"),
    ]
    assert all(r.user_agent == IMPORT_AGENT and r.status == 0 and r.stored for r in recs)
    assert (tmp_path / "data/raw/me/2026-12-08/Aug GEO Report.pdf").read_bytes() == b"%PDF-1.7 aug 2023"
    assert list(drop.iterdir()) == []
    # A later import of a report alone reads the index archived the first time.
    (drop / "SepGEOReport2026.pdf").write_bytes(b"%PDF-1.7 sep 2026")
    [rec] = import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 9))
    assert rec.url == FILES + "SepGEOReport2026.pdf" and rec.path == "data/raw/me/2026-12-09/SepGEOReport2026.pdf"


def test_the_set_saved_by_hand_is_accepted_whole(tmp_path):
    # The page saved as data-reports.html and the 45 reports under their decoded link names.
    drop, raw = _drop(tmp_path, {"data-reports.html": INDEX, **{name: f"%PDF {m}".encode() for m, name in NAMES.items()}})
    recs = import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert len(recs) == 46 and list(drop.iterdir()) == []
    assert missing_message(raw) == "me: every month from 2023-01 to 2026-09 has an archived report (45)"


@pytest.mark.parametrize("name, data, match", [
    ("SepGEOReport2026 (1).pdf", b"%PDF", "not the name of a report the index page links"),
    ("September 2026 Geographic Overflow Report.pdf", b"%PDF", "Overflow A companion of 2026-09"),
    ("SummaryCountsByCounty_26.xlsx", b"PK\x03\x04", "not the name of a report"),
    ("SepGEOReport2026.pdf", b"<html>Request blocked</html>", "not a PDF"),
    ("Data & Reports Archive.html", INDEX, "2 saved pages"),
])
def test_a_name_or_file_it_does_not_recognize_stops_the_import_before_anything_moves(tmp_path, name, data, match):
    files = {SAVED_PAGE: INDEX, "Aug GEO Report.pdf": b"%PDF-1.7 aug 2023", name: data}
    drop, raw = _drop(tmp_path, files)
    with pytest.raises(ValueError, match=match):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert sorted(p.name for p in drop.iterdir()) == sorted(files)
    assert not (raw / "fetch_log.jsonl").exists()


def test_a_report_with_no_index_anywhere_is_refused(tmp_path):
    drop, raw = _drop(tmp_path, {"SepGEOReport2026.pdf": b"%PDF"})
    with pytest.raises(ValueError, match="save the Data & Reports page"):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert [p.name for p in drop.iterdir()] == ["SepGEOReport2026.pdf"]


@pytest.mark.parametrize("page, match", [
    (b"<html>Request blocked</html>", "not the Data & Reports page"),
    (_table(f"<table>{HEAD_ROW}</table>"), "the Geographic Distribution of Programs and Benefits table links no report"),
])
def test_a_saved_page_that_is_not_the_index_or_links_nothing_is_refused(tmp_path, page, match):
    drop, raw = _drop(tmp_path, {SAVED_PAGE: page, "Aug GEO Report.pdf": b"%PDF"})
    with pytest.raises(ValueError, match=f"{SAVED_PAGE}: {match}"):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert len(list(drop.iterdir())) == 2


def test_a_file_archived_today_with_other_bytes_is_refused_before_anything_moves(tmp_path):
    drop, raw = _drop(tmp_path, {SAVED_PAGE: INDEX, "Aug GEO Report.pdf": b"%PDF first"})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    lines = _log_lines(raw)
    _drop(tmp_path, {"Aug GEO Report.pdf": b"%PDF second", "SepGEOReport2026.pdf": b"%PDF sep"})
    with pytest.raises(ValueError, match="Aug GEO Report.pdf: Aug GEO Report.pdf was archived today with other bytes; import it tomorrow"):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert sorted(p.name for p in drop.iterdir()) == ["Aug GEO Report.pdf", "SepGEOReport2026.pdf"]
    assert _log_lines(raw) == lines


def _archive_pages(tmp_path: Path, *pages: bytes) -> tuple[Path, Path]:
    """Archive each page on its own day, the first oldest; returns the empty drop folder and the archive."""
    drop = raw = None
    for i, page in enumerate(pages):
        drop, raw = _drop(tmp_path, {SAVED_PAGE: page})
        import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 1 + i))
    return drop, raw


def test_every_archived_copy_of_the_index_is_read(tmp_path):
    old = _page([_row("2023", "January", "Jan 2023.pdf")])
    new = _page([_row("2023", "February", "Feb 2023.pdf")])
    drop, raw = _archive_pages(tmp_path, old, new)
    _drop(tmp_path, {"Jan 2023.pdf": b"%PDF jan", "Feb 2023.pdf": b"%PDF feb"})
    recs = import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert sorted(r.url for r in recs) == [FILES + "Feb%202023.pdf", FILES + "Jan%202023.pdf"]


def test_copies_of_the_index_that_disagree_on_a_month_stop_the_import(tmp_path):
    drop, raw = _archive_pages(tmp_path, _page([_row("2023", "January", "Report.pdf")]))
    lines = _log_lines(raw)
    _drop(tmp_path, {SAVED_PAGE: _page([_row("2023", "March", "Report.pdf")]), "Report.pdf": b"%PDF"})
    with pytest.raises(ValueError, match="Report.pdf: one copy of the index links it as 2023-01 at .*, another as 2023-03"):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert sorted(p.name for p in drop.iterdir()) == sorted([SAVED_PAGE, "Report.pdf"]) and _log_lines(raw) == lines


def test_an_address_spelled_another_way_on_a_later_copy_keeps_its_first_spelling(tmp_path):
    # The Wayback Machine holds the January 2023 report under both %28PDF%29 and (PDF).
    first = _page([("2023", "January (PDF)", HREF + "January%20%28PDF%29%201.pdf", "")])
    later = _page([("2023", "January (PDF)", HREF + "January%20(PDF)%201.pdf", "")])
    drop, raw = _drop(tmp_path, {SAVED_PAGE: first, "January (PDF) 1.pdf": b"%PDF jan"})
    [_, rec] = import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 1))
    _drop(tmp_path, {SAVED_PAGE: later, "January (PDF) 1.pdf": b"%PDF jan"})
    [page, again] = import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert page.stored and again.url == rec.url == FILES + "January%20%28PDF%29%201.pdf"
    assert not again.stored and again.same_as == rec.path
    assert missing_message(raw) == "me: 2023-01 has an archived report"


def test_an_archived_index_missing_from_disk_is_refused(tmp_path):
    drop, raw = _archive_pages(tmp_path, INDEX)
    (raw / "me" / "2026-12-01" / "data-reports.html").unlink()
    _drop(tmp_path, {"Aug GEO Report.pdf": b"%PDF"})
    with pytest.raises(ValueError, match="not on disk .*data/raw/me/2026-12-01/data-reports.html"):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)


def test_a_fault_after_the_first_file_says_the_import_stopped_partway(tmp_path, monkeypatch):
    real = importer.archive_bytes
    calls = []

    def flaky(*a, **kw):
        calls.append(a[1])
        if len(calls) == 2:
            raise OSError("disk full")
        return real(*a, **kw)

    monkeypatch.setattr(importer, "archive_bytes", flaky)
    drop, raw = _drop(tmp_path, {SAVED_PAGE: INDEX, "Aug GEO Report.pdf": b"%PDF aug"})
    with pytest.raises(PartialImport, match="disk full; the import stopped after archiving 1 of 2 files"):
        import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert calls[0] == "https://www.maine.gov/dhhs/ofi/about-us/data-reports"
    assert [p.name for p in drop.iterdir()] == ["Aug GEO Report.pdf"]


# The missing months.


def test_missing_months_run_to_the_newest_month_listed(tmp_path):
    page = _page([_row("2023", m, f"{m} 2023.pdf") for m in ("May", "April", "March", "February", "January")])
    drop, raw = _drop(tmp_path, {"index.htm": page, "January 2023.pdf": b"%PDF-1", "March 2023.pdf": b"%PDF-3"})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert missing_months(raw) == (["2023-01", "2023-02", "2023-03", "2023-04", "2023-05"], ["2023-02", "2023-04", "2023-05"], {})
    assert missing_message(raw) == "me: 3 of the 5 months from 2023-01 to 2023-05 have no archived report: 2023-02, 2023-04, 2023-05"
    for m in ("February", "April"):
        (drop / f"{m} 2023.pdf").write_bytes(f"%PDF-{m}".encode())
    import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert missing_message(raw) == "me: 1 of the 5 months from 2023-01 to 2023-05 has no archived report: 2023-05"
    (drop / "May 2023.pdf").write_bytes(b"%PDF-May")
    import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert missing_message(raw) == "me: every month from 2023-01 to 2023-05 has an archived report (5)"
    assert missing_message(tmp_path / "empty" / "data" / "raw") == "me: no report archived and no index page to list them"


def test_one_month_reads_in_the_singular(tmp_path):
    drop, raw = _archive_pages(tmp_path, _page([_row("2023", "January", "Jan 2023.pdf")]))
    assert missing_message(raw) == "me: 2023-01 has no archived report"


def test_a_report_replaced_under_a_new_name_is_named_until_it_is_imported(tmp_path):
    old = _page([_row("2023", "January", "Jan 2023.pdf"), _row("2023", "February", "Feb 2023.pdf")])
    new = _page([_row("2023", "January", "Jan 2023 Revised.pdf"), _row("2023", "February", "Feb 2023.pdf")])
    drop, raw = _drop(tmp_path, {SAVED_PAGE: old, "Jan 2023.pdf": b"%PDF jan", "Feb 2023.pdf": b"%PDF feb"})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 1))
    _drop(tmp_path, {SAVED_PAGE: new})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert missing_message(raw) == ("me: every month from 2023-01 to 2023-02 has an archived report (2); "
                                    "the newest index page links a file not yet archived for 2023-01 (Jan 2023 Revised.pdf)")
    _drop(tmp_path, {"Jan 2023 Revised.pdf": b"%PDF jan revised"})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert missing_message(raw) == "me: every month from 2023-01 to 2023-02 has an archived report (2)"


# The command.


def test_the_command_imports_and_prints_the_missing_months(tmp_path, monkeypatch, capsys):
    from snap_panel import paths

    drop, raw = _drop(tmp_path, {SAVED_PAGE: INDEX, "SepGEOReport2026.pdf": b"%PDF-1.7 sep 2026"})
    monkeypatch.setattr(paths, "RAW_DIR", raw)
    monkeypatch.setattr(paths, "IMPORT_DIR", drop.parent)
    assert cli.main(["import", "me"]) == 0
    out = capsys.readouterr().out
    assert "me: 44 of the 45 months from 2023-01 to 2026-09 have no archived report: 2023-01, " in out
    assert "2026-08\n" in out and "2026-09" not in out.split("no archived report:")[1]
    assert len(read_log(raw / "fetch_log.jsonl")) == 2
    (drop / "stray.pdf").write_bytes(b"%PDF")
    assert cli.main(["import", "me"]) == 1
    err = capsys.readouterr().err
    # The index archived by the first run is read, so the name is checked against it.
    assert "stray.pdf: not the name of a report the index page links" in err and "nothing was archived" in err
    assert (drop / "stray.pdf").exists()


def test_the_command_reports_a_partial_import_and_a_collision_without_a_traceback(tmp_path, monkeypatch, capsys):
    from snap_panel import paths

    drop, raw = _drop(tmp_path, {SAVED_PAGE: INDEX, "Aug GEO Report.pdf": b"%PDF aug"})
    monkeypatch.setattr(paths, "RAW_DIR", raw)
    monkeypatch.setattr(paths, "IMPORT_DIR", drop.parent)
    real = importer.archive_bytes
    calls = []

    def flaky(*a, **kw):
        calls.append(a[1])
        if len(calls) == 2:
            raise FileExistsError("Aug GEO Report.pdf exists with different content")
        return real(*a, **kw)

    monkeypatch.setattr(importer, "archive_bytes", flaky)
    assert cli.main(["import", "me"]) == 1
    err = capsys.readouterr().err
    assert "stopped after archiving 1 of 2 files" in err and "fetch_log.jsonl" in err and "nothing was archived" not in err
    calls.clear()
    monkeypatch.setattr(importer, "archive_bytes", lambda *a, **kw: (_ for _ in ()).throw(FileExistsError("exists with different content")))
    assert cli.main(["import", "me"]) == 1
    assert "import me: exists with different content; nothing was archived" in capsys.readouterr().err


def test_the_newest_index_is_the_one_archived_last_even_when_its_bytes_repeat_an_older_copy(tmp_path):
    first = _page([_row("2023", "January", "Jan 2023.pdf")])
    second = _page([_row("2023", "January", "Jan 2023 Revised.pdf")])
    drop, raw = _drop(tmp_path, {SAVED_PAGE: first, "Jan 2023.pdf": b"%PDF jan"})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 1))
    _drop(tmp_path, {SAVED_PAGE: second})
    import_me(import_dir=drop, raw_dir=raw, fetch_date=dt.date(2026, 12, 2))
    _drop(tmp_path, {SAVED_PAGE: first})  # the page put back as it first was, stored again because it differs from the newest
    [rec] = import_me(import_dir=drop, raw_dir=raw, fetch_date=DAY)
    assert rec.stored and rec.path == "data/raw/me/2026-12-08/data-reports.html"
    assert missing_message(raw) == "me: 2023-01 has an archived report"
