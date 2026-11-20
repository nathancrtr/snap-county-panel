"""The command layer's file selection: which archived copy a parser reads, the vintage it
stamps, and the refusal of a fetch that stopped partway."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from snap_panel.commands._util import IncompleteVintageError, files_in_vintage, stored_date


def _line(source_id, url, fetch_date, path, sha, stored=True):
    return {"source_id": source_id, "url": url, "fetched_at": f"{fetch_date}T07:00:00+00:00", "fetch_date": fetch_date,
            "path": path, "sha256": sha, "bytes": 10, "status": 200, "content_type": "application/pdf", "etag": None,
            "last_modified": None, "stored": stored, "same_as": None if stored else path, "user_agent": "t"}


def _log(tmp_path, lines):
    p = tmp_path / "fetch_log.jsonl"
    p.write_text("".join(json.dumps(x) + "\n" for x in lines))
    return p


def test_stored_date_is_the_archived_copys_directory_not_the_refetch_date():
    # A refetch that found the same bytes logs today's date with stored: false and points at the
    # earlier copy; the row's vintage is the copy's directory, as the dictionary defines it.
    later = SimpleNamespace(path="data/raw/mo/2026-10-13/2026-05_FSD_MMR_May_2026.pdf", fetch_date="2026-10-24")
    assert stored_date(later) == "2026-10-13"
    same_day = SimpleNamespace(path="data/raw/mo/2026-10-13/2026-05_FSD_MMR_May_2026.pdf", fetch_date="2026-10-13")
    assert stored_date(same_day) == "2026-10-13"
    odd = SimpleNamespace(path="elsewhere/file.pdf", fetch_date="2026-10-24")
    assert stored_date(odd) == "2026-10-24"


def test_a_vintage_whose_files_are_partly_unstored_keeps_each_copys_own_date(tmp_path):
    log = _log(tmp_path, [
        _line("sc", "https://x/2025-01.pdf", "2026-10-03", "data/raw/sc/2026-10-03/2025-01.pdf", "a1"),
        _line("sc", "https://x/2025-02.pdf", "2026-10-03", "data/raw/sc/2026-10-03/2025-02.pdf", "a2"),
        _line("sc", "https://x/2025-01.pdf", "2026-10-24", "data/raw/sc/2026-10-03/2025-01.pdf", "a1", stored=False),
        _line("sc", "https://x/2025-02.pdf", "2026-10-24", "data/raw/sc/2026-10-24/2025-02.pdf", "b2"),
        _line("sc", "https://x/2025-03.pdf", "2026-10-24", "data/raw/sc/2026-10-24/2025-03.pdf", "a3"),
    ])
    chosen = files_in_vintage("sc", "2026-10-24", ".pdf", log_path=log)
    assert sorted(chosen) == ["https://x/2025-01.pdf", "https://x/2025-02.pdf", "https://x/2025-03.pdf"]
    assert {u: stored_date(r) for u, r in chosen.items()} == {
        "https://x/2025-01.pdf": "2026-10-03", "https://x/2025-02.pdf": "2026-10-24", "https://x/2025-03.pdf": "2026-10-24"}


def test_a_fetch_that_stopped_partway_is_refused_unless_allowed(tmp_path):
    complete = [_line("sc", f"https://x/2025-0{i}.pdf", "2026-10-03", f"data/raw/sc/2026-10-03/2025-0{i}.pdf", f"a{i}") for i in (1, 2, 3)]
    short = [_line("sc", f"https://x/2025-0{i}.pdf", "2026-10-24", f"data/raw/sc/2026-10-24/2025-0{i}.pdf", f"b{i}") for i in (1, 2)]
    log = _log(tmp_path, complete + short)
    with pytest.raises(IncompleteVintageError, match=r"sc: the fetch of 2026-10-24 logged 2 file\(s\) where 2026-10-03 logged 3.*2025-03.pdf"):
        files_in_vintage("sc", "2026-10-24", ".pdf", log_path=log)
    assert len(files_in_vintage("sc", "2026-10-24", ".pdf", allow_fewer=True, log_path=log)) == 2
    # The complete vintage passes against its own predecessor, and a first vintage has nothing to compare with.
    assert len(files_in_vintage("sc", "2026-10-03", ".pdf", log_path=log)) == 3
    # A vintage with one more file passes, and so does one with as many files under new URLs
    # (FNA names its latest-month workbooks anew each month): the rule is on counts.
    more = short + [_line("sc", f"https://x/2025-0{i}.pdf", "2026-10-24", f"data/raw/sc/2026-10-24/2025-0{i}.pdf", f"b{i}") for i in (3, 4)]
    assert len(files_in_vintage("sc", "2026-10-24", ".pdf", log_path=_log(tmp_path, complete + more))) == 4
    renamed = [_line("fns", f"https://x/snap-{k}-10.xlsx", "2026-10-24", f"data/raw/fns/2026-10-24/snap-{k}-10.xlsx", f"c{k}") for k in ("p", "h", "b")]
    older = [_line("fns", f"https://x/snap-{k}-9.xlsx", "2026-10-03", f"data/raw/fns/2026-10-03/snap-{k}-9.xlsx", f"d{k}") for k in ("p", "h", "b")]
    assert len(files_in_vintage("fns", "2026-10-24", ".xlsx", log_path=_log(tmp_path, older + renamed))) == 3


def test_a_refused_vintage_does_not_become_the_baseline_for_the_next_short_one(tmp_path):
    # 45 files on 10-03, 3 on 10-10 (refused, never rerun), 10 on 10-17: the 10-17 vintage is
    # compared with the largest earlier one, not the last, and refused too.
    full = [_line("sc", f"https://x/m{i:02d}.pdf", "2026-10-03", f"data/raw/sc/2026-10-03/m{i:02d}.pdf", f"a{i}") for i in range(45)]
    three = [_line("sc", f"https://x/m{i:02d}.pdf", "2026-10-10", f"data/raw/sc/2026-10-10/m{i:02d}.pdf", f"b{i}") for i in range(3)]
    ten = [_line("sc", f"https://x/m{i:02d}.pdf", "2026-10-17", f"data/raw/sc/2026-10-17/m{i:02d}.pdf", f"c{i}") for i in range(10)]
    log = _log(tmp_path, full + three + ten)
    with pytest.raises(IncompleteVintageError, match=r"2026-10-10 logged 3 file\(s\) where 2026-10-03 logged 45"):
        files_in_vintage("sc", "2026-10-10", ".pdf", log_path=log)
    with pytest.raises(IncompleteVintageError, match=r"2026-10-17 logged 10 file\(s\) where 2026-10-03 logged 45"):
        files_in_vintage("sc", "2026-10-17", ".pdf", log_path=log)
    assert len(files_in_vintage("sc", "2026-10-17", ".pdf", allow_fewer=True, log_path=log)) == 10


def test_keep_narrows_both_vintages_to_the_files_the_parser_reads(tmp_path):
    # Illinois's --offices fetch archived a locator page per county one week and not the next;
    # with `keep` on the month pages the next week is not "fewer".
    week1 = [_line("il", "https://il/item=1", "2026-10-07", "data/raw/il/2026-10-07/2025-01_item-1.html", "m1"),
             _line("il", "https://il/county=Adams", "2026-10-07", "data/raw/il/2026-10-07/office_Adams.html", "o1")]
    week2 = [_line("il", "https://il/item=1", "2026-10-24", "data/raw/il/2026-10-07/2025-01_item-1.html", "m1", stored=False)]
    log = _log(tmp_path, week1 + week2)
    with pytest.raises(IncompleteVintageError):
        files_in_vintage("il", "2026-10-24", ".html", log_path=log)
    kept = files_in_vintage("il", "2026-10-24", ".html", keep=lambda r: "_item-" in r.path, log_path=log)
    assert list(kept) == ["https://il/item=1"]


def test_north_carolinas_weekly_reports_are_refused_when_a_fetch_logged_fewer_weeks(tmp_path):
    # The weekly timeliness files are selected by the caseload's fetch date; a fetch that died
    # after two of them is refused like any other short vintage, and --allow-fewer admits it.
    from snap_panel.commands.nc import weekly_records

    def week(end, date, stored=True, path_date=None):
        return _line("nc", f"https://nc/{end}.pdf", date, f"data/raw/nc/{path_date or date}/{end}_timeliness.pdf", f"w{end}", stored=stored)
    full = [week(f"2026-09-{d:02d}", "2026-10-07") for d in (5, 12, 19)] + [_line("nc", "https://nc/caseload.xlsx", "2026-10-07", "data/raw/nc/2026-10-07/caseload.xlsx", "c1")]
    short = [week("2026-09-05", "2026-10-24", stored=False, path_date="2026-10-07"), week("2026-09-12", "2026-10-24", stored=False, path_date="2026-10-07"),
             _line("nc", "https://nc/caseload.xlsx", "2026-10-24", "data/raw/nc/2026-10-24/caseload.xlsx", "c2")]
    log = _log(tmp_path, full + short)
    assert len(weekly_records("2026-10-07", log_path=log)) == 3  # the caseload workbook is not a week
    with pytest.raises(IncompleteVintageError, match=r"nc: the fetch of 2026-10-24 logged 2 file\(s\) where 2026-10-07 logged 3"):
        weekly_records("2026-10-24", log_path=log)
    kept = weekly_records("2026-10-24", allow_fewer=True, log_path=log)
    assert sorted(kept) == ["https://nc/2026-09-05.pdf", "https://nc/2026-09-12.pdf"]
