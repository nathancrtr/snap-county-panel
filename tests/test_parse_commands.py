"""Every `snap-panel parse <source>`, run through the command line on an archive of that source's
committed fixtures, in a temporary folder.

A command that loses its `return` gives None, which the shell reads as success; twice a merge
dropped one and no test saw it (issue #9). The values each parser reads are the business of its
own test file.

A source needs nothing here when its fixtures follow the convention: `tests/fixtures/<source>/`
holds each file beside a sidecar (`<stem>.json`, or `<stem>.sidecar.json` for a file that is JSON)
giving `from_archive`, `url` and `fetch_date`, and the files parse together as one archive. They
are archived as the fetches would have left them: on each fetch date, every address known by then,
the newest file for each. Of several fixtures cut from one archived file, the last by name is used.
Files in a subfolder of the fixture folder are not. A source whose files do not make a whole
archive says in PREPARE what it uses and what it does about the rest."""

import datetime as dt
import functools
import importlib
import hashlib
import json
import pkgutil
import sys
import zipfile
from pathlib import Path

import polars as pl
import pytest

import snap_panel
from snap_panel import cli
from snap_panel.commands import parse_commands
from snap_panel.fetch.archive import archive_bytes, gzip_bytes, read_log
from snap_panel.parse.common import ParseError

FIXTURES = Path(__file__).parent / "fixtures"
CENSUS = FIXTURES / "census"
SOURCES = sorted(parse_commands())

# The table a command writes, where it is not data/interim/<source>.parquet alone.
WRITES = {
    "abawd": {"abawd_waivers"}, "ca": {"ca", "ca_mechanism"}, "fns": {"fns_state_monthly"}, "fns-county": {"fns_county_biannual"},
    "nc": {"nc", "nc_mechanism"}, "or": {"or", "or_mechanism"}, "popest": {"census_popest_county"},
}


@pytest.fixture(scope="session", autouse=True)
def _every_module():
    """Import every module of the package first: one imported while a test has `paths` pointed at its own folder would keep it."""
    for m in pkgutil.walk_packages(snap_panel.__path__, "snap_panel."):
        importlib.import_module(m.name)


class Archive:
    """An archive under a temporary folder, with every module of the package pointed at it."""

    def __init__(self, root: Path, monkeypatch):
        self.root, self.raw, self.interim, self.monkeypatch = root, root / "data" / "raw", root / "data" / "interim", monkeypatch
        for name, module in list(sys.modules.items()):
            if name == "snap_panel" or name.startswith("snap_panel."):
                for attr, value in (("REPO_ROOT", root), ("RAW_DIR", self.raw), ("INTERIM_DIR", self.interim)):
                    if hasattr(module, attr):
                        monkeypatch.setattr(module, attr, value)

    def store(self, path: str, data: bytes, *, url: str | None = None, day: str | None = None, note: str | None = None):
        """Archive bytes at data/raw/<source_id>/<date>/<name>, `path`; `day` is a later fetch's date."""
        _, _, source_id, date, name = path.split("/", 4)
        return archive_bytes(source_id, url or path, data, raw_dir=self.raw, fetch_date=dt.date.fromisoformat(day or date), filename=name, note=note)

    def census(self, codes: str = "national_county2020.txt") -> None:
        self.store("data/raw/census_county_codes/2026-10-02/national_county2020.txt", (CENSUS / codes).read_bytes())

    def fixtures(self, folder: str, *names: str) -> None:
        """Archive the fixtures of a folder, all of them or those named."""
        files = {}
        for sidecar in sorted((FIXTURES / folder).glob("*.json")):
            meta = json.loads(sidecar.read_text())
            if not isinstance(meta, dict) or "from_archive" not in meta:
                continue  # a JSON file that is itself the fixture
            stem = sidecar.name.removesuffix(".json").removesuffix(".sidecar")
            (file,) = [p for p in sidecar.parent.iterdir() if p != sidecar and p.name.startswith(stem + ".") and p.name.count(".") == stem.count(".") + 1]
            if not names or file.name in names:
                # A fixture cut before its file was archived gives null: it goes where the archiver would put it.
                path = meta["from_archive"] or f"data/raw/{folder}/{meta['fetch_date']}/{meta['url'].rsplit('/', 1)[-1]}"
                files[path] = (meta, file.read_bytes())
        assert files and (not names or len(files) == len(names)), f"{folder}: {sorted(files)}"
        for day in sorted({meta["fetch_date"] for meta, _ in files.values()}):
            newest = {}
            for path, (meta, data) in sorted(files.items(), key=lambda f: (f[1][0]["fetch_date"], f[0])):
                if meta["fetch_date"] <= day:
                    newest[meta.get("url", path)] = (path, data, meta.get("log_note"))
            for url, (path, data, note) in newest.items():
                self.store(path, data, url=url, day=day, note=note)

    def tables(self) -> dict[str, pl.DataFrame]:
        return {p.stem: pl.read_parquet(p) for p in self.interim.glob("*.parquet")}


# --- the sources whose fixtures are not a whole archive ----------------------------------------


def _abawd(a: Archive) -> None:
    # The facts file is the repository's own. The letters it cites are in the archive, and the command asks only that they exist.
    from snap_panel.crosswalk.counties import load_counties
    from snap_panel.parse import abawd

    a.monkeypatch.setattr(abawd, "missing_sources", functools.partial(abawd.missing_sources, root=a.root))
    facts = abawd.load_facts(abawd.FACTS_PATH, abawd.counties_by_state(load_counties(CENSUS / "national_county2020.txt")))
    for path in abawd.cited_files(facts):
        (a.root / path).parent.mkdir(parents=True, exist_ok=True)
        (a.root / path).touch()


def _ct(a: Archive) -> None:
    # The town file is archived gzipped, and the parse checks three Census files against one another.
    ct = FIXTURES / "ct"
    a.store("data/raw/ct/2026-12-04/g7bd-zbqw.csv.gz", gzip_bytes((ct / "g7bd-zbqw_snap_rows.csv").read_bytes()))
    a.store("data/raw/ct/2026-12-04/sx77-vjbh.csv", (ct / "sx77-vjbh.csv").read_bytes())
    a.store("data/raw/census_ct_cousub_crosswalk/2026-12-04/ct_cou_to_cousub_crosswalk.txt", (CENSUS / "ct_cou_to_cousub_crosswalk.txt").read_bytes())
    a.store("data/raw/census_popest_county/2026-10-03/co-est2025-alldata.csv", (FIXTURES / "census_popest" / "co-est2025-alldata.csv").read_bytes())
    # The boundary file is large and has no fixture: its Connecticut rows are taken from the crosswalk, which it must agree with.
    from snap_panel.crosswalk import ct as crosswalk

    regions = crosswalk.regions_of(crosswalk.load_ct_crosswalk(CENSUS / "ct_cou_to_cousub_crosswalk.txt"))
    a.monkeypatch.setattr(crosswalk, "boundary_regions", lambda data: regions)
    a.store("data/raw/census_cb_county/2026-12-04/cb_2025_us_county_500k.zip", b"stands for the boundary file")


def _zip(a: Archive, path: str, members: dict[str, Path]) -> None:
    file = a.root / "members.zip"
    with zipfile.ZipFile(file, "w") as z:
        for name, member in members.items():
            z.write(member, name)
    a.store(path, file.read_bytes())


def _fns(a: Archive) -> None:
    _zip(a, "data/raw/fns_state_monthly/2026-10-23/snap-zip-fy69tocurrent-10.zip", {"FY26.xlsx": FIXTURES / "fns" / "FY26.xlsx"})
    for file in sorted((FIXTURES / "fns" / "latest-month-2026-10-23").glob("*.xlsx")):
        a.store(f"data/raw/fns_state_latest_month/2026-10-23/{file.name}", file.read_bytes())


def _fns_county(a: Archive) -> None:
    folder = FIXTURES / "fns_county_biannual"
    _zip(a, "data/raw/fns_county_biannual/2026-10-02/snap-zip-fns388a-2.zip", {json.loads((folder / "JUL2025.json").read_text())["member"]: folder / "JUL2025.xlsx"})


def _hi(a: Archive) -> None:
    # The summaries on file as fixtures leave years out, so the series starts with the newest one's first month.
    from snap_panel.parse import hi

    a.monkeypatch.setattr(hi, "parse_editions", functools.partial(hi.parse_editions, first_month="2026-07", absent_months=()))
    a.fixtures("hi", "bessd-2026-10_SFY-2027-SUMMARY-1.xls", "media-bessd.json", "media-main.json")


def _in(a: Archive) -> None:
    # STATS Indiana's page is archived gzipped, one a month from January 2023, and one month's is a fixture.
    # The three FSSA reports on file print earlier months, so none of their figures is compared here.
    from snap_panel.parse import in_, in_stats

    for module in (in_, in_stats):
        a.monkeypatch.setattr(module, "FIRST_MONTH", "2026-11")
    page = json.loads((FIXTURES / "in" / "stats-indiana-fssa_2026-11.json").read_text())
    a.store(page["from_archive"], gzip_bytes((FIXTURES / "in" / "stats-indiana-fssa_2026-11.html").read_bytes()), url=page["url"])
    a.fixtures("in", *(p.name for p in sorted((FIXTURES / "in").glob("*.pdf"))))


def _ks(a: Archive) -> None:
    from snap_panel.parse import ks

    a.monkeypatch.setattr(ks, "FIRST_MONTH", "2025-07")
    a.monkeypatch.setattr(ks, "ABSENT_MONTHS", ())
    a.fixtures("ks", "SFY2026_Cnty_Caseload_Rpt.pdf")


def _me(a: Archive) -> None:
    # One monthly report, the index page that links it, and the workbook that carries the series on.
    from snap_panel.fetch import me

    a.monkeypatch.setattr(me, "FIRST_MONTH", "2026-09")
    a.fixtures("me", "2026-09_SepGEOReport2026.pdf", "data-reports.html", "data-reports_2026-12-23.html", "OFI Monthly Enrollment Summary.xlsx")


def _mt(a: Archive) -> None:
    # Three of a session's 178 responses are fixtures. They are replayed as archived; the views the
    # others would give are made up, 100 in each county, and the all-members view is their sum.
    from snap_panel.fetch.mt import START_URL
    from snap_panel.parse import mt

    replay, names = mt.replay, sorted(mt.county_fips(CENSUS / "national_county2020_mt.txt"))

    def whole_session(responses):
        read = {(v.type, v.unit): v for v in replay(responses)}
        assert sorted(read) == [("Recipients", "Beaverhead"), ("Recipients", "Big Horn"), ("Recipients", mt.STATE_TOTALS)]
        months = list(read["Recipients", mt.STATE_TOTALS].series)
        out = []
        for type_ in mt.TYPES:
            for unit in [*names, mt.STATE_TOTALS]:
                made = mt.View(type_, unit, dict.fromkeys(months, 100), "" if unit == mt.STATE_TOTALS else mt.FOOTNOTES[type_], "made", "sha")
                out.append(read.get((type_, unit), made))
            total = {m: sum(v.series[m] for v in out if v.type == type_) for m in months}
            out.append(mt.View(type_, mt.ALL_MEMBERS, total, "", "made", "sha", (*names, mt.STATE_TOTALS)))
        return out

    a.monkeypatch.setattr(mt, "replay", whole_session)
    a.store("data/raw/mt/2026-10-24/233701_000_startSession.json", b"{}", url=START_URL)
    a.fixtures("mt")


def _popest(a: Archive) -> None:
    a.census("national_county2020_popest.txt")
    a.fixtures("census_popest")


def _sd(a: Archive) -> None:
    # The statewide response lists 63 months, and one of them has its county file here.
    from snap_panel.parse import sd

    read = sd.parse_dashboard_state
    a.monkeypatch.setattr(sd, "parse_dashboard_state", lambda data, **kw: {"2025-07": read(data, **kw)["2025-07"]})
    a.fixtures("sd")


def _vt(a: Archive) -> None:
    # Two of the months on file are fixtures, July and December 2025.
    from snap_panel.parse import vt

    a.monkeypatch.setattr(vt, "parse_copies", functools.partial(
        vt.parse_copies, first_month="2025-07", absent_months=("2025-08", "2025-09", "2025-10", "2025-11")))
    a.fixtures("vt")


PREPARE = {
    "abawd": _abawd,
    "ct": _ct,
    "fns": _fns,
    "fns-county": _fns_county,
    "hi": _hi,
    "il": lambda a: a.fixtures("il", "2026-06_item-179702.html"),  # the parse refuses a month missing between two
    "in": _in,
    "ks": _ks,
    "la": lambda a: a.fixtures("la", "fy2026_FS_Age.pdf", "fy2026_FS_Apps.pdf", "fy2026_FS_Closures.pdf", "fy2026_FS_Part_Reg.pdf"),  # one whole fiscal year
    "md": lambda a: a.fixtures("md", "SFY-2027-All-Prg-MoStat-Public-Web-w-Charts-October-2026.pdf"),  # one edition, for time
    "me": _me,
    "mi": lambda a: a.fixtures("mi", "2026-08_2026_08_GreenBook.pdf"),  # the parse refuses a month missing between two
    "mt": _mt,
    "nj": lambda a: a.fixtures("nj", "2025-07_CPS_July2025.pdf"),  # one month, for time
    "popest": _popest,
    "sd": _sd,
    "vt": _vt,
}


@pytest.fixture
def archive(tmp_path, monkeypatch):
    return Archive(tmp_path, monkeypatch)


# Under `pytest -n` a source's case runs beside its own test file where that file is kept in one process
# (conftest.py), so a PDF both read is read once.
@pytest.mark.parametrize("source", [pytest.param(s, marks=pytest.mark.xdist_group(f"test_{s.replace('-', '_')}")) for s in SOURCES])
def test_parse_writes_its_table_and_exits_zero(source, archive):
    if source != "popest":
        archive.census()
    PREPARE.get(source, lambda a: a.fixtures(source))(archive)
    code = cli.main(["parse", source])
    assert code == 0  # None, from a command that lost its `return`, is what the shell would call success
    tables = archive.tables()
    assert set(tables) == WRITES.get(source, {source})
    for name, table in tables.items():
        assert table.height > 0, name
        if "vintage" in table.columns:  # every row names a day this archive holds
            assert set(table["vintage"]) <= {r.fetch_date for r in read_log(archive.raw / "fetch_log.jsonl")}


# --- North Carolina's weekly reports, which only the command puts together ---------------------

NC_WEEKS = {dt.date(2025, 7, 6), dt.date(2025, 7, 13), dt.date(2026, 7, 12)}  # the week each fixture's title gives


def test_north_carolina_takes_each_weeks_end_from_its_file_name(archive):
    archive.census()
    archive.fixtures("nc")
    assert cli.main(["parse", "nc"]) == 0
    assert set(archive.tables()["nc_mechanism"]["period_end"]) == NC_WEEKS
    # The report for the week ending July 6, 2025, filed under the next week's name by a later fetch.
    week = (FIXTURES / "nc" / "2025-07-06_Jun30_Jul06_2025.pdf").read_bytes()
    archive.store(f"data/raw/nc/{_nc_day(archive)}/2025-07-20_Jul14_Jul20_2025.pdf", week)
    with pytest.raises(ParseError, match="week ending 2025-07-06 but was labeled 2025-07-20"):
        cli.main(["parse", "nc"])


def test_north_carolina_skips_the_file_known_not_to_be_a_weekly_report(archive, monkeypatch, capsys):
    # The state links one week of December 2025 to another report. That file is known by its hash; this one stands for it.
    from snap_panel.parse import nc

    other = b"%PDF-1.4 a monthly recertification report"
    archive.census()
    archive.fixtures("nc")
    archive.store(f"data/raw/nc/{_nc_day(archive)}/2025-12-07_November_2025.pdf", other)
    monkeypatch.setitem(nc.NOT_TIMELINESS, hashlib.sha256(other).hexdigest(), "the November 2025 report")
    assert cli.main(["parse", "nc"]) == 0
    assert "2025-12-07_November_2025.pdf: the November 2025 report" in capsys.readouterr().err
    assert set(archive.tables()["nc_mechanism"]["period_end"]) == NC_WEEKS


def _nc_day(archive) -> str:
    """The day of the fetch the command reads, the newest that holds a caseload workbook."""
    return max(r.fetch_date for r in read_log(archive.raw / "fetch_log.jsonl") if r.source_id == "nc")


def test_parse_with_nothing_archived_says_what_to_run_and_fails(archive, capsys):
    archive.raw.mkdir(parents=True)
    (archive.raw / "fetch_log.jsonl").touch()
    said = {}
    for source in SOURCES:
        if source != "abawd":  # it reads the repository's facts file, and has no archived file of its own to miss
            code = cli.main(["parse", source])
            said[source] = (code, "no archived" in (err := capsys.readouterr().err) and "run `snap-panel " in err)
    assert said == dict.fromkeys(said, (1, True))
