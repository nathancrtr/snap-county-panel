"""Iowa: the data hub's Food Assistance table, parsed from the zip as archived, and its fetcher against a mocked hub."""

import datetime as dt
import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from snap_panel.commands.ia import metadata_for
from snap_panel.crosswalk.ia import DHS_UNIT_ID, CrosswalkError, build_ia_crosswalk
from snap_panel.fetch.archive import USER_AGENT, read_log
from snap_panel.fetch.ia import METADATA_URL, ROWS_URL, ZIP_FILENAME, fetch_ia
from snap_panel.fetch.wayback import RefusedBytes
from snap_panel.parse.common import ParseError, check_unique
from snap_panel.parse.ia import check_metadata, parse_zip, read_export

FIX = Path(__file__).parent / "fixtures"
IA_ZIP = FIX / "ia" / "956_rows.zip"
IA_META = FIX / "ia" / "956.meta.json"
COUNTIES = FIX / "census" / "national_county2020_ia.txt"
MEMBER = "iowa_food_assistance_program_statistics_by_month_and_county_956_rows.csv"

# Column positions in the CSV (no field is quoted in this file).
RECORD, FILTERING, LABEL, MONTH, FIPS, NAME, HOUSEHOLDS, RECIPIENTS, ALLOTMENTS = range(9)


def _parse(data: bytes, meta: bytes | None = None):
    return parse_zip(data, vintage="x", raw_sha256="x", meta=meta, county_codes_path=COUNTIES)


def _lines() -> list[list[str]]:
    with zipfile.ZipFile(IA_ZIP) as zf:
        return [ln.split(",") for ln in zf.read(MEMBER).decode().splitlines()]


def _zip(members: dict[str, bytes], when=(2026, 12, 3, 20, 29, 0)) -> bytes:
    """A zip as the hub packs one: entries stored uncompressed, stamped with the time of the export."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, date_time=when), data)
    return buf.getvalue()


def _join(lines: list[list[str]], when=(2026, 12, 3, 20, 29, 0)) -> bytes:
    return _zip({MEMBER: ("\n".join(",".join(p) for p in lines) + "\n").encode()}, when=when)


def _edit(record_id: str, col: int, value: str) -> bytes:
    lines = _lines()
    hits = [p for p in lines if p[RECORD] == record_id]
    assert len(hits) == 1, record_id
    hits[0][col] = value
    return _join(lines)


def _meta(**changes) -> bytes:
    doc = json.loads(IA_META.read_bytes())
    doc["data"].update(changes)
    return json.dumps(doc).encode()


@pytest.fixture(scope="module")
def rows():
    side = json.loads(IA_ZIP.with_suffix(".json").read_text())
    return parse_zip(IA_ZIP.read_bytes(), vintage=side["fetch_date"], raw_sha256=side["raw_sha256"], meta=IA_META.read_bytes(), county_codes_path=COUNTIES)


def _one(rows, unit, month, measure):
    hits = [r for r in rows if r.source_unit_id == unit and r.month == month and r.measure == measure]
    assert len(hits) == 1, hits
    return hits[0]


def _values(rows, unit, month):
    return tuple(_one(rows, unit, month, m).value for m in ("households", "persons", "benefits_usd"))


def test_known_cells(rows):
    # Read by eye from the CSV inside the archived zip, not from the parser. The lines:
    #   19001202507,2025-07 (July),July 2025,2025-07-01,19001,Adair,238,478,76345
    #   19153202507,2025-07 (July),July 2025,2025-07-01,19153,Polk,25117,52358,9097945
    #   19141202507,2025-07 (July),July 2025,2025-07-01,19141,O Brien,357,726,115293
    #   19000202507,2025-07 (July),July 2025,2025-07-01,,DHS,14,31,4988
    #   19001201910,2019-10 (October),October 2019,2019-10-01,19001,Adair,269,565,57542
    #   19000201910,2019-10 (October),October 2019,2019-10-01,,DHS,11,21,2907
    #   19003202501,2025-01 (January),January 2025,2025-01-01,19003,Adams,128,247,38643
    #   19197202610,2026-10 (October),October 2026,2026-10-01,19197,Wright,363,723,125045
    assert _values(rows, "ia:19001", "2025-07") == (238, 478, 76345)
    assert _values(rows, "ia:19153", "2025-07") == (25117, 52358, 9097945)
    assert _values(rows, "ia:19141", "2025-07") == (357, 726, 115293)
    assert _values(rows, DHS_UNIT_ID, "2025-07") == (14, 31, 4988)
    assert _values(rows, "ia:19001", "2019-10") == (269, 565, 57542)
    assert _values(rows, DHS_UNIT_ID, "2019-10") == (11, 21, 2907)
    assert _values(rows, "ia:19003", "2025-01") == (128, 247, 38643)
    assert _values(rows, "ia:19197", "2026-10") == (363, 723, 125045)


def test_july_2025_units_sum_to_the_f1_reports_state_totals(rows):
    # The table has no statewide row. HHS's F-1 report for July 2025 prints, on page 9,
    # "State Totals ... 132,786 271,708 $45,467,068" (docs/sources/ia.md, section 7), and its
    # total includes the DHS row.
    july = [r for r in rows if r.month == "2025-07"]
    sums = {m: sum(r.value for r in july if r.measure == m) for m in ("households", "persons", "benefits_usd")}
    assert sums == {"households": 132786, "persons": 271708, "benefits_usd": 45467068}


def test_geography(rows):
    adair = _one(rows, "ia:19001", "2025-07", "persons")
    assert adair.county_fips == "19001" and adair.source_unit_name == "Adair" and adair.state_fips == "19"
    # The table prints O'Brien with a space; the unit joins on the code and takes the Census name.
    obrien = _one(rows, "ia:19141", "2025-07", "persons")
    assert obrien.county_fips == "19141" and obrien.source_unit_name == "O'Brien"
    dhs = _one(rows, DHS_UNIT_ID, "2025-07", "persons")
    assert dhs.county_fips is None and dhs.source_unit_name == "DHS"
    assert len({r.county_fips for r in rows if r.county_fips}) == 99
    assert len({r.source_unit_id for r in rows}) == 100
    assert {r.source_unit_id for r in rows if r.county_fips is None} == {DHS_UNIT_ID}


def test_window_and_shape(rows):
    # The file starts in January 2011; the panel's window for Iowa starts in October 2019.
    months = sorted({r.month for r in rows})
    assert months[0] == "2019-10" and months[-1] == "2026-10" and len(months) == 85
    assert len(rows) == 85 * 100 * 3
    assert {r.measure for r in rows} == {"households", "persons", "benefits_usd"}
    assert all(r.flags == () and r.value is not None for r in rows)
    assert all(r.vintage == "2026-12-04" and r.raw_sha256.startswith("507720327304") and r.source_id == "ia" for r in rows)
    check_unique(rows)


def test_export_is_described(rows):
    export = read_export(IA_ZIP.read_bytes())
    assert export.member == MEMBER
    assert (len(export.rows), export.first_month, export.last_month) == (18928, "2011-01", "2026-10")
    # The CSV's own hash, which the fetcher compares: `unzip -p 956_rows.zip | shasum -a 256`.
    assert export.csv_sha256 == "69dc605967dabe2fadb1e4f29503bdc7939ae686bbc150bae8726ec3f56b2c31"


# ---- Refusals: the zip


def test_bare_csv_is_not_parsed_as_a_zip():
    with zipfile.ZipFile(IA_ZIP) as zf:
        bare = zf.read(MEMBER)
    with pytest.raises(ParseError, match="not a zip"):
        _parse(bare)


def test_zip_with_two_members_rejected():
    with zipfile.ZipFile(IA_ZIP) as zf:
        data = zf.read(MEMBER)
    with pytest.raises(ParseError, match="expected one .csv"):
        _parse(_zip({MEMBER: data, "readme.csv": b"x"}))


def test_zip_holding_something_other_than_a_csv_rejected():
    with zipfile.ZipFile(IA_ZIP) as zf:
        data = zf.read(MEMBER)
    with pytest.raises(ParseError, match="expected one .csv"):
        _parse(_zip({MEMBER.replace(".csv", ".json"): data}))


# ---- Refusals: the rows


def test_header_drift_rejected():
    lines = _lines()
    lines[0][RECIPIENTS] = "persons"
    with pytest.raises(ParseError, match="header changed"):
        _parse(_join(lines))


def test_row_with_a_field_missing_rejected():
    lines = _lines()
    row = next(p for p in lines if p[RECORD] == "19001202507")
    del row[ALLOTMENTS]
    with pytest.raises(ParseError, match="8 fields, expected 9"):
        _parse(_join(lines))


@pytest.mark.parametrize("value", ["2025-07-02", "2025-13-01", "07/01/2025", ""])
def test_report_month_that_is_not_the_first_of_a_month_rejected(value):
    with pytest.raises(ParseError, match="report_month"):
        _parse(_edit("19001202507", MONTH, value))


@pytest.mark.parametrize("col, value", [(LABEL, "June 2025"), (FILTERING, "2025-06 (June)"), (FILTERING, "2025-07 (Jul)")])
def test_period_label_disagreeing_with_the_month_rejected(col, value):
    with pytest.raises(ParseError, match="period labels"):
        _parse(_edit("19001202507", col, value))


@pytest.mark.parametrize("record, wrong, prefix", [("19001202507", "19001202506", "19001"), ("19000202507", "19000202506", "19000")])
def test_record_id_disagreeing_with_code_and_month_rejected(record, wrong, prefix):
    # The second case is the DHS row, which has no code and whose record_id starts 19000.
    lines = _lines()
    row = next(p for p in lines if p[RECORD] == record)
    row[RECORD] = wrong
    with pytest.raises(ParseError, match=f"record_id '{wrong}' is not {prefix} followed by 202507"):
        _parse(_join(lines))


def test_county_without_a_code_rejected():
    with pytest.raises(ParseError, match="'Adair' has no fips_county_code"):
        _parse(_edit("19001202507", FIPS, ""))


@pytest.mark.parametrize("code", ["19001", "1900", "20001", "19"])
def test_dhs_row_with_a_code_or_a_malformed_code_rejected(code):
    record = "19000202507" if code == "19001" else "19001202507"  # the DHS row given Adair's code; Adair given a malformed one
    with pytest.raises(ParseError, match="is not an Iowa county's code"):
        _parse(_edit(record, FIPS, code))


@pytest.mark.parametrize("col, name", [(HOUSEHOLDS, "households"), (RECIPIENTS, "recipients"), (ALLOTMENTS, "allotments")])
@pytest.mark.parametrize("cell", ["", "238.0", "n/a", "-3", "$76345", " 238"])
def test_non_integer_count_rejected(col, name, cell):
    with pytest.raises(ParseError, match=f"2025-07 Adair {name}: not a non-negative integer"):
        _parse(_edit("19001202507", col, cell))


def test_grouped_digits_rejected():
    # The table prints bare digits; a count grouped in threes would arrive quoted and is not read.
    lines = _lines()
    row = next(p for p in lines if p[RECORD] == "19153202507")
    assert row[HOUSEHOLDS] == "25117"
    row[HOUSEHOLDS] = '"25,117"'
    with pytest.raises(ParseError, match="2025-07 Polk households: not a non-negative integer: '25,117'"):
        _parse(_join(lines))


def test_duplicate_county_month_rejected():
    lines = _lines()
    dup = next(p for p in lines if p[RECORD] == "19153202507")
    with pytest.raises(ParseError, match="duplicate county-month"):
        _parse(_join(lines + [list(dup)]))


def test_month_short_a_county_rejected():
    lines = [p for p in _lines() if p[RECORD] != "19001202507"]
    with pytest.raises(ParseError, match="2025-07: 99 rows, expected 100"):
        _parse(_join(lines))


def test_month_without_its_dhs_row_rejected():
    lines = [p for p in _lines() if p[RECORD] != "19000202507"]
    with pytest.raises(ParseError, match="2025-07: 99 rows, expected 100"):
        _parse(_join(lines))


def test_missing_month_inside_the_window_rejected():
    lines = [p for p in _lines() if p[MONTH] != "2021-03-01"]
    with pytest.raises(ParseError, match="no rows for 2021-03"):
        _parse(_join(lines))


def test_months_before_the_window_are_read_past_and_not_held_to_100_rows(rows):
    # December 2016 has 99 rows (the DHS row starts in January 2017). It is before the window:
    # the fixture parses with it there, and no row comes from it or from September 2019.
    assert sum(1 for p in _lines() if p[MONTH] == "2016-12-01") == 99
    assert sum(1 for p in _lines() if p[MONTH] == "2019-09-01") == 100
    assert min(r.month for r in rows) == "2019-10"


def test_file_ending_before_the_window_rejected():
    lines = [p for p in _lines() if p[MONTH] < "2019-10-01" or p[MONTH] == "report_month"]
    with pytest.raises(ParseError, match="no rows from 2019-10"):
        _parse(_join(lines))


def test_code_that_is_not_an_iowa_county_rejected():
    lines = _lines()
    row = next(p for p in lines if p[RECORD] == "19001202507")
    row[RECORD], row[FIPS] = "19002202507", "19002"
    with pytest.raises(ParseError, match="'19002' .* is not an Iowa county"):
        _parse(_join(lines))


def test_name_changing_between_months_rejected():
    with pytest.raises(ParseError, match="fips_county_code 19001 is 'Adiar', elsewhere 'Adair'"):
        _parse(_edit("19001202507", NAME, "Adiar"))


def test_county_name_checked_against_census():
    lines = [[*p[:NAME], "Adiar", *p[NAME + 1:]] if p[NAME] == "Adair" else p for p in _lines()]
    with pytest.raises(ParseError, match="'Adair' in the Census file, printed 'Adiar'"):
        _parse(_join(lines))


def test_crosswalk_takes_the_printed_and_the_census_spelling_of_obrien_and_refuses_gaps():
    census = {ln.split("|")[1] + ln.split("|")[2]: ln.split("|")[4].removesuffix(" County") for ln in COUNTIES.read_text().splitlines()[1:]}
    assert len(census) == 99 and census["19141"] == "O'Brien"
    printed = build_ia_crosswalk({**census, "19141": "O Brien"}, COUNTIES)["19141"]
    assert (printed.unit_id, printed.name) == ("ia:19141", "O'Brien")
    assert build_ia_crosswalk(census, COUNTIES)["19141"].name == "O'Brien"
    # The table's spelling is accepted for O'Brien's code only.
    with pytest.raises(CrosswalkError, match="19001 is 'Adair' in the Census file, printed 'O Brien'"):
        build_ia_crosswalk({**census, "19001": "O Brien"}, COUNTIES)
    with pytest.raises(CrosswalkError, match="printed 'OBrien'"):
        build_ia_crosswalk({**census, "19141": "OBrien"}, COUNTIES)
    with pytest.raises(CrosswalkError, match=r"no row: \['19197'\]"):
        build_ia_crosswalk({k: v for k, v in census.items() if k != "19197"}, COUNTIES)


def test_census_spelling_of_obrien_in_the_table_is_read_too():
    # Should the hub print the apostrophe, the unit and its name are the same.
    lines = [[*p[:NAME], "O'Brien", *p[NAME + 1:]] if p[NAME] == "O Brien" else p for p in _lines()]
    obrien = [r for r in _parse(_join(lines)) if r.source_unit_id == "ia:19141"]
    assert len(obrien) == 85 * 3 and {(r.county_fips, r.source_unit_name) for r in obrien} == {("19141", "O'Brien")}


# ---- Refusals: the export against the hub's metadata


def test_export_agrees_with_the_archived_metadata():
    # Read from the metadata by eye: "numRows": 18928, "earliestDataCoverageDate": "2011-01-01T00:00:00-06:00",
    # "latestDataCoverageDate": "2026-10-01T00:00:00-05:00".
    check_metadata(read_export(IA_ZIP.read_bytes()), IA_META.read_bytes())


def test_export_short_of_the_metadatas_row_count_rejected():
    # What a cached export looks like after an update: the metadata already counts the new month.
    with pytest.raises(ParseError, match="18928 rows and the metadata says numRows 19028"):
        _parse(IA_ZIP.read_bytes(), _meta(numRows=19028))


@pytest.mark.parametrize("key, value, said", [
    ("latestDataCoverageDate", "2026-11-01T00:00:00-06:00", "2011-01 to 2026-11"),
    ("earliestDataCoverageDate", "2011-02-01T00:00:00-06:00", "2011-02 to 2026-10"),
])
def test_export_covering_other_months_than_the_metadata_rejected(key, value, said):
    with pytest.raises(ParseError, match=f"runs 2011-01 to 2026-10 and the metadata says {said}"):
        _parse(IA_ZIP.read_bytes(), _meta(**{key: value}))


def test_metadata_for_another_dataset_rejected():
    with pytest.raises(ParseError, match="dataset 957, expected 956"):
        _parse(IA_ZIP.read_bytes(), _meta(id=957))


@pytest.mark.parametrize("value", ["2026-10-15T00:00:00-05:00", "2026-10-01", None])
def test_coverage_date_of_another_shape_rejected(value):
    with pytest.raises(ParseError, match="latestDataCoverageDate"):
        _parse(IA_ZIP.read_bytes(), _meta(latestDataCoverageDate=value))


@pytest.mark.parametrize("meta", [b"<html>Just a moment...</html>", b'{"detail": "Not found."}', b"[]"])
def test_bytes_that_are_not_the_metadata_rejected(meta):
    with pytest.raises(ParseError, match="not the hub's dataset metadata"):
        _parse(IA_ZIP.read_bytes(), meta)


# ---- The fetcher, against a mocked hub


class Hub:
    def __init__(self, zip_bytes: bytes | None = None, meta: bytes | None = None, rows_status: int = 200):
        self.zip_bytes = zip_bytes if zip_bytes is not None else IA_ZIP.read_bytes()
        self.meta = meta if meta is not None else IA_META.read_bytes()
        self.rows_status = rows_status
        self.requested: list[tuple[str, str]] = []

    def client(self) -> httpx.Client:
        def handler(req: httpx.Request) -> httpx.Response:
            self.requested.append((str(req.url), req.headers["user-agent"]))
            if str(req.url) == METADATA_URL:
                return httpx.Response(200, content=self.meta, headers={"content-type": "application/json"})
            if str(req.url) == ROWS_URL:
                return httpx.Response(self.rows_status, content=self.zip_bytes, headers={"content-type": "application/zip"})
            return httpx.Response(404)

        return httpx.Client(transport=httpx.MockTransport(handler))


def _repacked(when) -> bytes:
    """The same CSV in a zip packed at another time, as the hub's next export is."""
    with zipfile.ZipFile(IA_ZIP) as zf:
        return _zip({MEMBER: zf.read(MEMBER)}, when=when)


def _with_november() -> tuple[bytes, bytes]:
    """A table one month longer, and the metadata that goes with it."""
    lines = _lines()
    october = [p for p in lines if p[MONTH] == "2026-10-01"]
    november = [[p[RECORD][:5] + "202611", "2026-11 (November)", "November 2026", "2026-11-01", *p[FIPS:]] for p in october]
    return _join(lines + november), _meta(numRows=19028, latestDataCoverageDate="2026-11-01T00:00:00-06:00")


def test_fetch_archives_the_metadata_and_the_zip_with_the_project_agent(tmp_path):
    raw = tmp_path / "data" / "raw"
    hub = Hub()
    recs = fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=hub.client())
    assert hub.requested == [(METADATA_URL, USER_AGENT), (ROWS_URL, USER_AGENT)]
    assert [(r.path, r.stored) for r in recs] == [("data/raw/ia/2026-12-04/956.meta.json", True), (f"data/raw/ia/2026-12-04/{ZIP_FILENAME}", True)]
    assert (raw / "ia" / "2026-12-04" / ZIP_FILENAME).read_bytes() == IA_ZIP.read_bytes()  # the zip as served
    assert (raw / "ia" / "2026-12-04" / "956.meta.json").read_bytes() == IA_META.read_bytes()


def test_refetch_of_an_unchanged_table_stores_nothing_though_the_zip_differs(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=Hub().client())
    again = _repacked((2026, 12, 7, 7, 0, 2))
    assert again != IA_ZIP.read_bytes()
    said: list[str] = []
    recs = fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 7), client=Hub(zip_bytes=again).client(), log=said.append)
    assert recs == [] and not (raw / "ia" / "2026-12-07").exists()
    assert [(r.fetch_date, r.url) for r in read_log(raw / "fetch_log.jsonl")] == [("2026-12-04", METADATA_URL), ("2026-12-04", ROWS_URL)]
    assert said == ["ia: the table is unchanged since the last zip archived (18928 rows, 2011-01 to 2026-10); nothing stored"]


def test_changed_metadata_with_an_unchanged_table_stores_nothing(tmp_path):
    # An edit to the dataset's record moves `modifiedAt`; the parse would never read that copy.
    raw = tmp_path / "data" / "raw"
    fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=Hub().client())
    edited = _meta(modifiedAt="2026-12-05T10:00:00.000000-06:00")
    assert edited != IA_META.read_bytes()
    recs = fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 7), client=Hub(zip_bytes=_repacked((2026, 12, 7, 7, 0, 2)), meta=edited).client())
    assert recs == [] and not (raw / "ia" / "2026-12-07").exists()
    assert len(read_log(raw / "fetch_log.jsonl")) == 2


def test_changed_table_is_stored_as_a_new_vintage(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=Hub().client())
    new_zip, new_meta = _with_november()
    recs = fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 21), client=Hub(zip_bytes=new_zip, meta=new_meta).client())
    assert [(r.path, r.stored) for r in recs] == [("data/raw/ia/2026-12-21/956.meta.json", True), (f"data/raw/ia/2026-12-21/{ZIP_FILENAME}", True)]
    assert (raw / "ia" / "2026-12-04" / ZIP_FILENAME).read_bytes() == IA_ZIP.read_bytes()  # the earlier vintage is untouched
    # The November table again, packed later: compared with the newest zip, not the first, it is unchanged.
    november_lines = [ln.split(",") for ln in zipfile.ZipFile(io.BytesIO(new_zip)).read(MEMBER).decode().splitlines()]
    repacked = _join(november_lines, when=(2026, 12, 22, 7, 0, 2))
    assert repacked != new_zip
    assert fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 22), client=Hub(zip_bytes=repacked, meta=new_meta).client()) == []
    assert not (raw / "ia" / "2026-12-22").exists()
    # A revised cell with no new month is a new vintage too.
    revised = _edit("19001202507", HOUSEHOLDS, "239")
    recs = fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 28), client=Hub(zip_bytes=revised).client())
    assert [r.stored for r in recs] == [True, True]  # the metadata went back to October's, which is not the newest copy


def test_cached_export_from_before_an_update_is_refused_and_nothing_stored(tmp_path):
    raw = tmp_path / "data" / "raw"
    _, new_meta = _with_november()
    with pytest.raises(RefusedBytes, match="18928 rows and the metadata says numRows 19028.*nothing stored"):
        fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 21), client=Hub(meta=new_meta).client())
    assert not raw.exists()


@pytest.mark.parametrize("zip_bytes", [b"<html>Just a moment...</html>", b""])
def test_bytes_that_are_not_the_export_are_refused_and_nothing_stored(tmp_path, zip_bytes):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(RefusedBytes, match="not a zip"):
        fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=Hub(zip_bytes=zip_bytes).client())
    assert not raw.exists()


def test_error_status_raises_and_stores_nothing(tmp_path):
    raw = tmp_path / "data" / "raw"
    with pytest.raises(httpx.HTTPStatusError):
        fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=Hub(rows_status=503).client())
    assert not raw.exists()


def test_zip_is_stored_again_when_the_last_copy_is_not_on_disk(tmp_path):
    # A clone without the archive's files has the log and not the zip; there is nothing to compare with.
    raw = tmp_path / "data" / "raw"
    fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=Hub().client())
    (raw / "ia" / "2026-12-04" / ZIP_FILENAME).unlink()
    recs = fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 7), client=Hub(zip_bytes=_repacked((2026, 12, 7, 7, 0, 2))).client())
    assert [r.stored for r in recs] == [False, True]


# ---- The parse command pairs a zip with the metadata its fetch logged


def test_metadata_for_is_the_line_logged_just_before_the_zip(tmp_path):
    raw = tmp_path / "data" / "raw"
    fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 4), client=Hub().client())
    fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 7), client=Hub(zip_bytes=_repacked((2026, 12, 7, 7, 0, 2))).client())
    new_zip, new_meta = _with_november()
    fetch_ia(raw_dir=raw, fetch_date=dt.date(2026, 12, 21), client=Hub(zip_bytes=new_zip, meta=new_meta).client())
    log = read_log(raw / "fetch_log.jsonl")
    first, second = [r for r in log if r.url == ROWS_URL]
    assert metadata_for(first, log).path == "data/raw/ia/2026-12-04/956.meta.json"
    assert metadata_for(second, log).path == "data/raw/ia/2026-12-21/956.meta.json"
    assert metadata_for(first, [r for r in log if r.url == ROWS_URL]) is None
