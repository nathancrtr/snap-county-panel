"""The months FNA prints another month's persons and households in: found, set against
KNOWN_REPEATS, and printed by `parse fns` without changing a value."""

import argparse
import json
import re
import zipfile
from pathlib import Path

import polars as pl
import pytest
import yaml

import snap_panel.commands._util as util
import snap_panel.commands.fns as fns_command
from snap_panel.commands.fns import print_repeats
from snap_panel.parse.fns_state_monthly import (
    CORRECTED_REPEATS,
    KNOWN_REPEATS,
    RepeatedMonth,
    compare_repeats,
    known_repeats,
    parse_workbook,
    parse_zip,
    repeated_months,
    to_dataframe,
)

ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "fns"
KNOWN_ISSUES = ROOT / "docs" / "site" / "known-issues.yaml"
RAW = ROOT / "data" / "raw" / "fns_state_monthly"
ZIP_DEC_22 = RAW / "2026-12-22" / "snap-zip-fy69tocurrent-12.zip"
ZIP_DEC = RAW / "2026-12-03" / "snap-zip-fy69tocurrent-11.zip"
ZIP_OCT = RAW / "2026-10-23" / "snap-zip-fy69tocurrent-10.zip"


def _frame(series: dict[tuple[str, str], tuple[int | None, int | None]], *, level: str = "state", benefits: int = 1_000) -> pl.DataFrame:
    """(name, month) -> (persons, households), as long rows; benefits differ every month."""
    rows = []
    for i, ((name, month), (persons, households)) in enumerate(series.items()):
        for measure, value in (("persons", persons), ("households", households), ("benefits_usd", benefits + i)):
            rows.append({"name": name, "level": level, "month": month, "measure": measure, "value": value})
    return pl.DataFrame(rows, schema={"name": pl.Utf8, "level": pl.Utf8, "month": pl.Utf8, "measure": pl.Utf8, "value": pl.Int64})


def test_a_repeat_of_the_month_before_is_found():
    df = _frame({("Wyoming", "2020-11"): (30_100, 13_500), ("Wyoming", "2020-12"): (30_038, 13_414), ("Wyoming", "2021-01"): (30_038, 13_414)})
    assert repeated_months(df) == [RepeatedMonth("Wyoming", "2021-01", "2020-12", 30_038, 13_414)]


def test_a_repeat_of_the_same_month_a_year_earlier_is_found():
    series = {("Hawaii", f"{y}-{m:02d}"): (150_000 + 100 * m + y, 80_000 + 50 * m + y) for y in (2023, 2024) for m in range(1, 13)}
    series[("Hawaii", "2024-07")] = series[("Hawaii", "2023-07")]
    assert repeated_months(_frame(series)) == [RepeatedMonth("Hawaii", "2024-07", "2023-07", *series[("Hawaii", "2023-07")])]


def test_persons_equal_and_households_not_is_no_repeat():
    df = _frame({("Idaho", "2025-12"): (123_859, 63_515), ("Idaho", "2026-01"): (123_859, 63_343)})
    assert repeated_months(df) == []
    df = _frame({("Guam", "2025-12"): (40_585, 14_855), ("Guam", "2026-01"): (40_815, 14_855)}, level="territory")
    assert repeated_months(df) == []


def test_nulls_never_match():
    # Puerto Rico, American Samoa and the Northern Mariana Islands print "--" in every month.
    df = _frame({("Puerto Rico", f"2025-{m:02d}"): (None, None) for m in range(1, 13)}, level="territory")
    assert repeated_months(df) == []
    df = _frame({("Wyoming", "2025-01"): (None, 13_000), ("Wyoming", "2025-02"): (None, 13_000)})
    assert repeated_months(df) == []


def test_the_same_counts_in_another_state_are_no_repeat():
    df = _frame({("Wyoming", "2025-01"): (30_000, 13_000), ("Vermont", "2025-02"): (30_000, 13_000)})
    assert repeated_months(df) == []


def test_three_months_alike_all_repeat_the_earliest():
    df = _frame({("Wyoming", "2025-01"): (30_000, 13_000), ("Wyoming", "2025-02"): (30_000, 13_000), ("Wyoming", "2025-03"): (30_000, 13_000)})
    assert [(r.month, r.repeats) for r in repeated_months(df)] == [("2025-02", "2025-01"), ("2025-03", "2025-01")]


def test_regions_and_the_national_total_take_no_part():
    df = _frame({("MPRO", "2025-01"): (500_000, 250_000), ("MPRO", "2025-02"): (500_000, 250_000)}, level="region")
    assert repeated_months(df) == []


KNOWN = {("Wyoming", "2021-01"): ("2020-12", "2026-10-02"), ("Virginia", "2026-01"): ("2025-12", "2026-12-03")}


def test_compare_sorts_known_new_and_vanished():
    wy = RepeatedMonth("Wyoming", "2021-01", "2020-12", 30_038, 13_414)
    ri = RepeatedMonth("Rhode Island", "2025-02", "2024-12", 147_940, 92_703)
    known, new, vanished = compare_repeats([wy, ri], KNOWN)
    assert known == [wy]
    assert new == [ri]
    assert vanished == [("Virginia", "2026-01", "2025-12")]


def test_a_known_month_repeating_another_month_is_new_and_the_entry_vanished():
    wy = RepeatedMonth("Wyoming", "2021-01", "2020-11", 30_038, 13_414)
    known, new, vanished = compare_repeats([wy], KNOWN)
    assert known == [] and new == [wy]
    assert ("Wyoming", "2021-01", "2020-12") in vanished


def test_an_entry_first_printed_in_a_later_file_is_not_called_vanished():
    wy = RepeatedMonth("Wyoming", "2021-01", "2020-12", 30_038, 13_414)
    assert compare_repeats([wy], KNOWN, vintage="2026-10-23") == ([wy], [], [])
    assert compare_repeats([wy], KNOWN, vintage="2026-12-03")[2] == [("Virginia", "2026-01", "2025-12")]


def test_a_corrected_repeat_is_known_only_to_the_files_that_printed_it():
    virginia = ("Virginia", "2026-01")
    assert virginia not in KNOWN_REPEATS and CORRECTED_REPEATS[virginia] == ("2025-12", "2026-12-03", "2026-12-22")
    assert virginia not in known_repeats("2026-10-23")  # before the first file that prints it
    assert known_repeats("2026-12-03")[virginia] == ("2025-12", "2026-12-03")
    assert virginia not in known_repeats("2026-12-22")  # the file that corrects it
    assert virginia not in known_repeats()
    back = RepeatedMonth("Virginia", "2026-01", "2025-12", 721_486, 376_387)
    assert compare_repeats([back], vintage="2026-12-22")[1] == [back]  # printed again later, it is new


def test_known_repeats_print_quietly_and_new_or_vanished_ones_on_stderr(capsys):
    wy = {("Wyoming", "2020-12"): (30_038, 13_414), ("Wyoming", "2021-01"): (30_038, 13_414)}
    va_same = {("Virginia", "2025-12"): (721_486, 376_387), ("Virginia", "2026-01"): (721_486, 376_387)}
    va_apart = {("Virginia", "2025-12"): (721_486, 376_387), ("Virginia", "2026-01"): (715_674, 373_508)}
    ri = {("Rhode Island", "2024-12"): (147_940, 92_703), ("Rhode Island", "2025-02"): (147_940, 92_703)}

    print_repeats(_frame(wy | va_apart), known=KNOWN)
    out, err = capsys.readouterr()
    assert "Wyoming 2021-01 repeats 2020-12: 30,038 persons, 13,414 households" in out
    assert ("NO LONGER THE SAME: KNOWN_REPEATS names Virginia 2026-01 as repeating 2025-12, and the two months no longer "
            "print the same counts: 2026-01 715,674 persons, 373,508 households; 2025-12 721,486 persons, 376,387 households") in err
    assert "NEW" not in err

    print_repeats(_frame(wy | ri | va_same), known=KNOWN)
    out, err = capsys.readouterr()
    assert "NEW repeated month" in err and "Rhode Island 2025-02 repeats 2024-12: 147,940 persons, 92,703 households" in err
    assert "Rhode Island" not in out
    assert "NO LONGER" not in err

    print_repeats(_frame(wy | va_same), known=KNOWN)
    out, err = capsys.readouterr()
    assert err == ""
    assert out.startswith("repeated months: 2 state-months print the persons and households of another month, 2 of them known")


def test_the_committed_fy26_workbook_holds_arkansas_and_south_dakota():
    # FY26.xlsx from the zip archived 2026-10-02; the cells read by eye: SWRO Arkansas March and
    # April 2026 both 118,566 households and 222,385 persons, MPRO South Dakota November and
    # December 2025 both 35,890 and 70,961.
    meta = json.loads((FIXTURES / "FY26.json").read_text())
    rows = parse_workbook((FIXTURES / "FY26.xlsx").read_bytes(), vintage=meta["fetch_date"], raw_sha256=meta["zip_sha256"])
    assert repeated_months(to_dataframe(rows)) == [
        RepeatedMonth("Arkansas", "2026-04", "2026-03", 222_385, 118_566),
        RepeatedMonth("South Dakota", "2025-12", "2025-11", 70_961, 35_890),
    ]


def _log_line(source_id: str, path: str, fetch_date: str) -> str:
    return json.dumps({"source_id": source_id, "url": f"https://example.org/{Path(path).name}", "fetched_at": f"{fetch_date}T00:00:00+00:00",
                       "fetch_date": fetch_date, "path": path, "sha256": "0" * 64, "bytes": 1, "status": 200, "content_type": None,
                       "etag": None, "last_modified": None, "stored": True, "same_as": None, "user_agent": "test"})


def test_parse_fns_prints_the_repeats_after_its_output(tmp_path, monkeypatch, capsys):
    """`parse fns` on an archive of the committed fixtures: the FY26 workbook in a zip and the
    three latest-month workbooks of 2026-10-23."""
    raw = tmp_path / "data" / "raw"
    zip_rel = "data/raw/fns_state_monthly/2026-10-23/snap-zip-fy69tocurrent-10.zip"
    (tmp_path / zip_rel).parent.mkdir(parents=True)
    with zipfile.ZipFile(tmp_path / zip_rel, "w") as zf:
        zf.write(FIXTURES / "FY26.xlsx", "FY26.xlsx")
    lines = [_log_line("fns_state_monthly", zip_rel, "2026-10-23")]
    for wb in sorted((FIXTURES / "latest-month-2026-10-23").glob("*.xlsx")):
        rel = f"data/raw/fns_state_latest_month/2026-10-23/{wb.name}"
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(wb.read_bytes())
        lines.append(_log_line("fns_state_latest_month", rel, "2026-10-23"))
    (raw / "fetch_log.jsonl").write_text("\n".join(lines) + "\n")
    for module, name, value in ((fns_command, "RAW_DIR", raw), (fns_command, "REPO_ROOT", tmp_path),
                                (fns_command, "INTERIM_DIR", tmp_path / "interim"), (util, "RAW_DIR", raw)):
        monkeypatch.setattr(module, name, value)

    assert fns_command.parse(argparse.Namespace(vintage=None, allow_fewer=False)) == 0
    out, err = capsys.readouterr()
    assert (tmp_path / "interim" / "fns_state_monthly.parquet").exists()
    listed = out[out.index("repeated months: 2 state-months"):]
    assert "  Arkansas 2026-04 repeats 2026-03: 222,385 persons, 118,566 households" in listed
    assert "  South Dakota 2025-12 repeats 2025-11: 70,961 persons, 35,890 households" in listed
    assert "NEW" not in err
    # The workbook holds FY26 alone, so the known repeats of earlier years are printed nowhere in it.
    assert "NO LONGER THE SAME: KNOWN_REPEATS names Wyoming 2021-01 as repeating 2020-12" in err
    assert "Virginia" not in err  # first printed in the file of 2026-12-03


_NUMBER_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                 "seventeen eighteen nineteen twenty").split()
_MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_MENTION = re.compile(r"([A-Z][A-Za-z ]*?)'s ((?:%s)(?: and (?:%s))?) (\d{4})" % ("|".join(_MONTH_NAMES), "|".join(_MONTH_NAMES)))


def _mentions(text: str) -> set[tuple[str, str]]:
    """(state, YYYY-MM) for each "<State>'s <Month> <year>" or "<State>'s <Month> and <Month> <year>"."""
    out = set()
    for state, months, year in _MENTION.findall(text):
        for month in months.split(" and "):
            out.add((state, f"{year}-{_MONTH_NAMES.index(month) + 1:02d}"))
    return out


def _repeat_note_texts(path: Path = KNOWN_ISSUES) -> list[str]:
    doc = yaml.safe_load(path.read_text())
    texts = [e["text"] for entries in doc.values() if isinstance(entries, list)
             for e in entries if isinstance(e, dict) and e.get("id") == "fna-repeated-month"]
    assert texts, f"no fna-repeated-month entry in {path}"
    return texts


def test_the_published_note_names_every_known_repeat():
    """The note `fna-repeated-month` says the count of KNOWN_REPEATS as a word and names each
    entry's state and month, in every place it is printed. The month a repeat copies is said
    in words the check does not read ("its July 2023")."""
    for text in _repeat_note_texts():
        assert f"In {_NUMBER_WORDS[len(KNOWN_REPEATS)]} state-months" in text
        named = _mentions(text)
        assert set(KNOWN_REPEATS) <= named, f"not named: {sorted(set(KNOWN_REPEATS) - named)}"
        assert named <= set(KNOWN_REPEATS), f"named and not in KNOWN_REPEATS: {sorted(named - set(KNOWN_REPEATS))}"


# Read by eye from the FY21, FY22, FY24, FY25 and FY26 workbooks of the zip archived 2026-12-03:
# (state, month) -> (the month it repeats, persons, households). Benefit dollars differ in every pair.
ELEVEN = {
    ("South Carolina", "2021-01"): ("2020-11", 604_551, 288_318),
    ("Wyoming", "2021-01"): ("2020-12", 30_038, 13_414),
    ("Wyoming", "2022-01"): ("2021-11", 30_370, 14_033),
    ("Maine", "2022-07"): ("2022-06", 164_604, 94_820),
    ("Hawaii", "2024-07"): ("2023-07", 156_352, 83_772),
    ("Rhode Island", "2025-02"): ("2024-12", 147_940, 92_703),
    ("Rhode Island", "2025-03"): ("2025-01", 146_390, 91_469),
    ("Wyoming", "2025-10"): ("2025-08", 26_347, 12_693),
    ("South Dakota", "2025-12"): ("2025-11", 70_961, 35_890),
    ("Virginia", "2026-01"): ("2025-12", 721_486, 376_387),
    ("Arkansas", "2026-04"): ("2026-03", 222_385, 118_566),
}


def _first_seen_by(vintage: str) -> set[tuple[str, str]]:
    return {key for key, (_, first, *_gone) in (KNOWN_REPEATS | CORRECTED_REPEATS).items() if first <= vintage}


@pytest.mark.skipif(not ZIP_DEC.exists(), reason="archive submodule not populated")
def test_the_file_archived_2026_12_03_repeats_exactly_the_entries_first_seen_by_then():
    found = repeated_months(to_dataframe(parse_zip(ZIP_DEC, vintage="2026-12-03", raw_sha256="")))
    assert {(r.name, r.month) for r in found} == _first_seen_by("2026-12-03")
    assert {(r.name, r.month): (r.repeats, r.persons, r.households) for r in found if (r.name, r.month) in ELEVEN} == ELEVEN
    assert compare_repeats(found, vintage="2026-12-03") == (found, [], [])


@pytest.mark.skipif(not ZIP_DEC_22.exists(), reason="archive submodule not populated")
def test_the_file_archived_2026_12_22_corrects_virginia_and_repeats_the_rest():
    df = to_dataframe(parse_zip(ZIP_DEC_22, vintage="2026-12-22", raw_sha256=""))
    found = repeated_months(df)
    assert {(r.name, r.month): (r.repeats, r.persons, r.households) for r in found} == {k: v for k, v in ELEVEN.items() if k[0] != "Virginia"}
    assert compare_repeats(found, vintage="2026-12-22") == (found, [], [])
    january = df.filter((pl.col("name") == "Virginia") & (pl.col("month") == "2026-01"))
    # FY26.xlsx, MARO, Virginia, Jan 2026: 419,608 households and 780,193 persons, read by eye.
    assert dict(january.select("measure", "value").iter_rows()) | {"benefits_usd": None} == {"persons": 780_193, "households": 419_608, "benefits_usd": None}


@pytest.mark.skipif(not ZIP_OCT.exists(), reason="archive submodule not populated")
def test_the_file_archived_2026_10_23_repeats_exactly_the_entries_first_seen_by_then():
    found = repeated_months(to_dataframe(parse_zip(ZIP_OCT, vintage="2026-10-23", raw_sha256="")))
    assert {(r.name, r.month) for r in found} == _first_seen_by("2026-10-23")
    assert ("Virginia", "2026-01") not in _first_seen_by("2026-10-23")
    assert compare_repeats(found, vintage="2026-10-23") == (found, [], [])
