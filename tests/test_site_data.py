"""The page's data (site/data.py) on a synthetic panel whose expected values are
worked by hand in the comments, and two tests on the real panel, skipped
when data/panel/panel.parquet is absent: a one-state rebuild compared byte
for byte with a full build, and one panel cell changed to see exactly which
numbers move."""

import argparse
import hashlib
import json
import shutil
import re
import subprocess
from datetime import date

import polars as pl
import pytest

from test_fna_county import SCHEMA as FNA_COUNTY_SCHEMA

from snap_panel.crosswalk.states import STATE_FIPS
from snap_panel.panel import SCHEMA as PANEL_SCHEMA
from snap_panel.paths import PANEL_DIR, REPO_ROOT
from snap_panel.site import commands, data, fna_county
from snap_panel.site.data import NO_PAGE, Inputs, SiteDataError, build_dictionary, build_national, build_site, build_state, dumps, no_page
from snap_panel.site.data import built_from_block, github_repository, linked_archive_paths, links_block
from snap_panel.site.dictionary import FLAGS
from snap_panel.validate.reconcile import reconcile

FNS = "fns_state_monthly"
MONTHS = ("2025-06", "2025-07", "2025-08", "2025-09", "2025-10")


def _rows(rows):
    return pl.DataFrame(
        [{"state_fips": s, "county_fips": c, "source_unit_id": u, "month": m, "measure": "persons", "value": v,
          "source_id": src, "vintage": "2026-10-01", "raw_sha256": f"sha-{src}-{m}", "flags": list(f)}
         for s, c, u, m, v, src, f in rows],
        schema=PANEL_SCHEMA,
    )


def _state(src, fips, table):
    """table: unit -> (county_fips, {month: value or (value, flags)})."""
    out = []
    for unit, (county, by_month) in table.items():
        for m, v in by_month.items():
            value, flags = v if isinstance(v, tuple) else (v, ())
            out.append((fips, county, unit, m, value, src, flags))
    return out


# FNA persons for all 51 jurisdictions: 01 and 02 and 04 as below, the other 48 a flat 1000.
# Every month 2025-09 value is preliminary and every 2025-10 value initial.
FNS_01 = {"2025-06": 1480, "2025-07": 1500, "2025-08": 1250, "2025-09": 1000, "2025-10": None}
FNS_02 = {"2025-06": 2000, "2025-07": 2000, "2025-08": 1900, "2025-09": 1800, "2025-10": 1700}
FNS_04 = dict.fromkeys(MONTHS, 1000)


def _fns(extra_flags=None):
    out = []
    for fips in STATE_FIPS.values():
        series = {"01": FNS_01, "02": FNS_02, "04": FNS_04}.get(fips, dict.fromkeys(MONTHS, 1000))
        for m, v in series.items():
            flags = ("not_reported",) if v is None else {"2025-09": ("fns_preliminary",), "2025-10": ("fns_initial",)}.get(m, ())
            flags += (extra_flags or {}).get((fips, m), ())
            out.append((fips, None, f"fns:{fips}", m, v, FNS, flags))
    return out


# State xa (01): two counties, a unit with no place, the state's own total row.
# May 2025 is partial. July 2025 sums to 1000 + 400 + 100 = 1500; September to
# 800 + 200 + 100 = 1100; October 700 + 150 + 100 = 950, where FNA has no figure.
XA = {
    "xa:001": ("01001", {"2025-05": (900, ("partial_month",)), "2025-06": 1000, "2025-07": 1000, "2025-08": 900, "2025-09": 800, "2025-10": 700}),
    "xa:003": ("01003", {"2025-05": (None, ("partial_month", "not_reported")), "2025-06": 400, "2025-07": 400, "2025-08": 300, "2025-09": 200, "2025-10": 150}),
    "xa:900": (None, {"2025-05": (100, ("partial_month",)), "2025-06": 100, "2025-07": 100, "2025-08": 100, "2025-09": 100, "2025-10": 100}),
}
XA_TOTAL = {"xa:state": (None, {m: (v, ("state_total",)) for m, v in {"2025-06": 1500, "2025-07": 1500, "2025-08": 1300, "2025-09": 1100, "2025-10": 950}.items()})}
# State xb (02): a series that starts in August 2025, like Oregon's.
XB = {"xb:013": ("02013", {"2025-08": 950, "2025-09": 900, "2025-10": 855})}
# State xc (04): a break after the baseline, where September 2025 starts a new series.
XC = {"xc:001": ("04001", {"2025-07": 500, "2025-08": 450,
                          "2025-09": (600, ("series_break", "after_series_break")), "2025-10": (540, ("after_series_break",))})}
# State xd (05): June 2025 usable, July 2025 partial, so the base is August, never June; a
# unit of two member counties (no county_fips of its own); October 2025 not reported anywhere.
XD = {
    "xd:001": ("05001", {"2025-06": 300, "2025-07": (290, ("partial_month",)), "2025-08": 280, "2025-09": 270,
                         "2025-10": (None, ("not_reported",))}),
    "xd:pair": (None, {"2025-06": 600, "2025-07": (None, ("partial_month", "not_reported")), "2025-08": 560, "2025-09": 540,
                       "2025-10": (None, ("not_reported",))}),
}
XD_MEMBERS = {"xd:pair": ("05003", "05005")}
NOTES = {s: {"checked": date(2026, 10, 23), "source": f"3 counties, from the {s} report", "ratio": f"{s} ratio sentence", "ratio_leads": True, "series": None} for s in ("xa", "xb", "xc", "xd")}
# What the restructured pages need of the notes (site/pages.py; tests/test_site_pages.py): words
# for xa's row that is no place, and the sentence for xc's break.
NOTES["xa"]["not_places"] = {"xa:900": "not a county; cases with no county"}
NOTES["xc"]["break"] = "In September 2025 xc's total rose {rose} percent, so changes across that month are not printed."
POPEST = pl.DataFrame({"county_fips": ["01001", "01003", "01001", "05001", "05003", "05005"], "year": [2025, 2025, 2024, 2025, 2025, 2025],
                       "measure": ["population"] * 6, "value": [10000, 8000, 1, 3000, 2000, 4000]})


COUNTY_NAMES = {"01001": "Alpha County", "01003": "Beta County", "02013": "Gamma Borough", "04001": "Delta County", "05001": "Epsilon County",
                "05003": "Zeta County", "05005": "Eta County"}


def _inputs(extra=(), notes=NOTES, xa=XA, fns_flags=None, other_measures=None, combined=None, county_names=COUNTY_NAMES):
    state_rows = _state("xa", "01", xa | XA_TOTAL) + _state("xb", "02", XB) + _state("xc", "04", XC) + _state("xd", "05", XD)
    fns = _rows(_fns(fns_flags))
    states = _rows(state_rows + list(extra))
    if other_measures is not None:
        states = pl.concat([states, other_measures])
    panel = pl.concat([fns, states])
    fips = {"xa": "01", "xb": "02", "xc": "04", "xd": "05"}
    recs = {st: reconcile(states.filter(pl.col("source_id") == st), fns, f).table for st, f in fips.items()}
    return Inputs(
        panel=panel, reconciliation=recs, state_fips=fips,
        unit_names={"xa:001": "One County", "xa:003": "Three County", "xa:900": "Specialty", "xb:013": "Thirteen", "xc:001": "One",
                    "xd:001": "One", "xd:pair": "Three and Five"},
        popest=POPEST, members=XD_MEMBERS, county_names=county_names, combined=combined or {}, notes=notes,
        archive_paths={"sha-xa-2025-07": ["data/raw/xa/2026-10-01/report.pdf"]},
        built_from={"panel_sha256": "test"},
        fetches={"xa": [{"url": "https://xa.example/report.pdf", "fetched_at": f"{d}T12:00:00+00:00", "fetch_date": d,
                         "path": f"data/raw/xa/{d}/report.pdf", "stored": True} for d in ("2026-09-15", "2026-10-01")]},
    )


def _state_doc(st, inp=None):
    inp = inp or _inputs()
    return build_state(inp, st, build_national(inp))


def _month(series, month):
    return next(r for r in series["months"] if r["month"] == month)


def test_national_path_sums_the_51_and_marks_fns_revision():
    # July 2025: 1500 + 2000 + 1000 + 48 x 1000 = 52500. September: 1000 + 1800 + 1000 + 48000 = 51800,
    # 100 * (51800 / 52500 - 1) = -1.333333. October: 01 is null, so the sum is null.
    national = build_national(_inputs())
    path = {r["month"]: r for r in national["path"]}
    assert path["2025-07"]["persons"] == 52500 and path["2025-07"]["change_pct"] == 0.0
    assert path["2025-09"]["persons"] == 51800
    assert path["2025-09"]["change_pct"] == pytest.approx(-1.333333, abs=1e-6)
    assert path["2025-09"]["preliminary"] is True and path["2025-09"]["initial"] is False
    assert path["2025-10"]["persons"] is None and path["2025-10"]["change_pct"] is None
    j = {r["state_fips"]: r for r in national["jurisdictions"]}
    # 01's last non-null month is September (preliminary): 1000 / 1500 - 1 = -33.333333.
    assert j["01"]["latest_month"] == "2025-09" and j["01"]["latest_status"] == "preliminary"
    assert j["01"]["change_pct"] == pytest.approx(-33.333333, abs=1e-6)
    # 02's is October (initial): 1700 / 2000 - 1 = -15.
    assert j["02"]["latest_month"] == "2025-10" and j["02"]["latest_status"] == "initial"
    assert j["02"]["change_pct"] == pytest.approx(-15.0)
    assert j["01"]["has_panel_series"] and j["01"]["panel_source_id"] == "xa" and not j["06"]["has_panel_series"]


def test_headline_is_the_latest_month_both_series_hold():
    # The state holds October and FNA does not, so the window is July to September.
    # State: 1100 / 1500 - 1 = -26.666667. FNA: 1000 / 1500 - 1 = -33.333333. Ratio 1100 / 1000 = 1.1.
    doc, _ = _state_doc("xa")
    h = doc["headline"]
    assert (h["baseline_month"], h["baseline_is_2025_07"], h["latest_month"]) == ("2025-07", True, "2025-09")
    assert h["state_change_pct"] == pytest.approx(-26.666667, abs=1e-6)
    assert h["fns_change_pct"] == pytest.approx(-33.333333, abs=1e-6)
    assert h["ratio_at_latest"] == pytest.approx(1.1)
    # The state's own total row is not summed: July is 1500, not 3000.
    assert _month(doc["series"]["persons"], "2025-07")["state_value"] == 1500


def test_partial_month_is_not_usable_and_carries_no_ratio():
    # May 2025: every row partial_month. Its sum (900 + 100) is of the units present, not the
    # state, so it is null (null is empty), not usable, with no change and no ratio; FNA has no May row.
    doc, _ = _state_doc("xa")
    may = _month(doc["series"]["persons"], "2025-05")
    assert may["state_value"] is None and may["usable"] is False and "partial_month" in may["flags"]
    assert may["state_change_pct"] is None and may["ratio"] is None
    # June is usable and drawn from July: 1500 / 1500 - 1 = 0; FNA 1480 / 1500 - 1 = -1.333333.
    june = _month(doc["series"]["persons"], "2025-06")
    assert june["usable"] and june["state_change_pct"] == 0.0
    assert june["fns_change_pct"] == pytest.approx(-1.333333, abs=1e-6)


def test_a_unit_keeps_its_month_where_only_another_units_row_is_partial():
    # California's April and June 2025 (decided 2026-12-08): one unit's count nulled as a copy,
    # with partial_month on that row and the state's own, and the other rows unmarked. Here
    # August 2025: xa:003 null and flagged, xa:001 (900) and xa:900 (100) left as they are.
    xa = {u: (c, dict(by)) for u, (c, by) in XA.items()}
    xa["xa:003"][1]["2025-08"] = (None, ("source_defect", "partial_month"))
    inp = _inputs(xa=xa)
    doc, units = build_state(inp, "xa", build_national(inp))
    aug = _month(doc["series"]["persons"], "2025-08")
    assert aug["state_value"] is None and aug["usable"] is False and aug["ratio"] is None
    path = {r["month"]: r for r in units["001"]["paths"]["persons"]}["2025-08"]
    # 900 / 1000 - 1 = -10 percent, from July 2025 as in any other month.
    assert path["usable"] is True and path["value"] == 900
    assert path["change_pct"] == pytest.approx(-10.0) and path["change_reason"] is None
    assert path["state_change_pct"] is None
    beta = {r["month"]: r for r in units["003"]["paths"]["persons"]}["2025-08"]
    assert beta["usable"] is False and beta["value"] is None and beta["change_pct"] is None


def test_deviation_small_threshold_and_a_unit_with_no_place():
    doc, units = _state_doc("xa")
    u = {r["source_unit_id"]: r for r in doc["units"]}
    assert set(u) == {"xa:001", "xa:003", "xa:900"}  # xa:state is not a unit
    # xa:001: 800 / 1000 - 1 = -20; deviation -20 - (-26.666667) = +6.666667. Rate 1000 / 10000.
    assert u["xa:001"]["change_pct"] == pytest.approx(-20.0)
    assert u["xa:001"]["deviation_pts"] == pytest.approx(6.666667, abs=1e-6)
    assert u["xa:001"]["rate_base"] == pytest.approx(0.1) and u["xa:001"]["population_2025"] == 10000
    assert u["xa:001"]["small"] is False and u["xa:001"]["base_month"] == "2025-07"  # 1000 at the base
    # xa:003: 200 / 400 - 1 = -50; deviation -23.333333; 400 < 500 so small. Rate 400 / 8000.
    assert u["xa:003"]["deviation_pts"] == pytest.approx(-23.333333, abs=1e-6)
    assert u["xa:003"]["small"] is True and u["xa:003"]["rate_base"] == pytest.approx(0.05)
    # xa:900 has neither a county nor members: no place, no population, listed off the map.
    assert u["xa:900"]["is_place"] is False and u["xa:900"]["population_2025"] is None and u["xa:900"]["rate_base"] is None
    assert doc["off_map"] == [{"source_unit_id": "xa:900", "name": "Specialty", "persons_base": 100}]
    assert sorted(units) == ["001", "003", "900"]
    july = next(r for r in units["001"]["months"] if r["month"] == "2025-07")
    assert july["archive_path"] == "data/raw/xa/2026-10-01/report.pdf"
    assert next(r for r in units["001"]["months"] if r["month"] == "2025-08")["archive_path"] is None


def test_the_unit_page_prints_the_vintage_of_the_copy_it_links():
    # Wayne County, Michigan: the July 2025 Green Book was stored on 2026-10-13 and logged again,
    # unstored, on 2026-10-24; the row carries the later date and the page links the stored copy,
    # so the Vintage column shows the copy's directory date, as the dictionary defines the word.
    from snap_panel.site.data import stored_vintage

    assert stored_vintage("data/raw/mi/2026-10-13/2025-07_GreenBook.pdf", "mi", "2026-10-24") == "2026-10-13"
    assert stored_vintage("data/raw/mi/2026-10-13/2025-07_GreenBook.pdf", "mi", "2026-10-13") == "2026-10-13"
    assert stored_vintage(None, "mi", "2026-10-24") == "2026-10-24"  # no file: the row's own date
    assert stored_vintage("data/raw/fns/2026-10-13/x.zip", "mi", "2026-10-24") == "2026-10-24"  # another source's copy
    inp = _inputs()
    inp = Inputs(**{**inp.__dict__, "archive_paths": {"sha-xa-2025-07": ["data/raw/xa/2026-09-15/report.pdf"]}})
    _, units = build_state(inp, "xa", build_national(inp))
    july = next(r for r in units["001"]["months"] if r["month"] == "2025-07")
    assert july["archive_path"] == "data/raw/xa/2026-09-15/report.pdf"
    assert july["vintage"] == "2026-09-15"


def _flag_month(table, month, flag):
    """The table with `flag` added to every unit's row for `month`."""
    out = {}
    for unit, (county, by_month) in table.items():
        rows = {}
        for m, v in by_month.items():
            value, flags = v if isinstance(v, tuple) else (v, ())
            rows[m] = (value, flags + ((flag,) if m == month else ()))
        out[unit] = (county, rows)
    return out


@pytest.mark.parametrize("where", ["state", "fns"])
def test_an_event_flagged_latest_month_is_never_the_headline(where):
    # September 2025 is the latest month both hold; flagged unexplained_spike on the state's rows,
    # or issuance_delayed on FNA's, the headline steps back to August:
    # state 1300 / 1500 - 1 = -13.333333, FNA 1250 / 1500 - 1 = -16.666667, ratio 1300 / 1250 = 1.04.
    if where == "state":
        inp = _inputs(xa=_flag_month(XA, "2025-09", "unexplained_spike"))
    else:
        inp = _inputs(fns_flags={("01", "2025-09"): ("issuance_delayed",)})
    doc, units = build_state(inp, "xa", build_national(inp))
    h = doc["headline"]
    assert h["latest_month"] == "2025-08"
    assert h["state_change_pct"] == pytest.approx(-13.333333, abs=1e-6)
    assert h["fns_change_pct"] == pytest.approx(-16.666667, abs=1e-6)
    assert h["ratio_at_latest"] == pytest.approx(1.04)
    # The units' changes are to August too: xa:001 900 / 1000 - 1 = -10.
    assert next(u for u in doc["units"] if u["source_unit_id"] == "xa:001")["change_pct"] == pytest.approx(-10.0)
    # September stays in the series, usable, with its flag.
    sept = _month(doc["series"]["persons"], "2025-09")
    assert sept["usable"] and sept["state_value"] == 1100
    if where == "state":
        assert "unexplained_spike" in sept["flags"]


def test_unit_files_carry_the_page_measures_only():
    apps = pl.DataFrame([{"state_fips": "01", "county_fips": "01001", "source_unit_id": "xa:001", "month": "2025-07", "measure": "applications",
                          "value": 40, "source_id": "xa", "vintage": "2026-10-01", "raw_sha256": "sha-xa-2025-07", "flags": []}], schema=PANEL_SCHEMA)
    inp = _inputs(other_measures=apps)
    _, units = build_state(inp, "xa", build_national(inp))
    assert {r["measure"] for r in units["001"]["months"]} == {"persons"}
    d = build_dictionary(inp.panel)
    assert d["page_measures"] == ["persons", "households", "persons_adults", "persons_children"]
    assert "applications" in d["measures"]  # still glossed: it is in the Parquet download


def test_a_unit_with_no_page_measure_has_no_page():
    # A unit the source lists under applications alone (Florida's code 99) is in the Parquet and
    # nowhere on the page: no record in the state file, no unit file, and it is
    # not listed with the units off the map, so the geo sidecar must not list it either.
    apps = pl.DataFrame([{"state_fips": "01", "county_fips": None, "source_unit_id": "xa:99", "month": "2025-07", "measure": "applications",
                          "value": 3, "source_id": "xa", "vintage": "2026-10-01", "raw_sha256": "sha-xa-2025-07", "flags": []}], schema=PANEL_SCHEMA)
    inp = _inputs(other_measures=apps)
    assert "xa:99" in set(inp.panel["source_unit_id"])
    national = build_national(inp)
    doc, units = build_state(inp, "xa", national)
    assert {u["source_unit_id"] for u in doc["units"]} == {"xa:001", "xa:003", "xa:900"}
    assert "99" not in units and {u["source_unit_id"] for u in doc["off_map"]} == {"xa:900"}


def test_a_series_with_no_july_2025_has_its_own_base_and_no_headline_change():
    # xb starts in August 2025: drawn from August (900 / 950 - 1 = -5.263158 in September),
    # no headline change, the ratio still printed (September: 900 / 1800 = 0.5).
    doc, _ = _state_doc("xb")
    h = doc["headline"]
    assert (h["baseline_month"], h["baseline_is_2025_07"], h["latest_month"]) == ("2025-08", False, "2025-10")
    assert h["state_change_pct"] is None and h["fns_change_pct"] is None
    assert h["ratio_at_latest"] == pytest.approx(855 / 1700)
    assert _month(doc["series"]["persons"], "2025-09")["state_change_pct"] == pytest.approx(-5.263158, abs=1e-6)
    # FNA is still drawn from July 2025: 1800 / 2000 - 1 = -10.
    assert _month(doc["series"]["persons"], "2025-09")["fns_change_pct"] == pytest.approx(-10.0)
    assert doc["units"][0]["change_pct"] is None and doc["units"][0]["persons_base"] == 950 and doc["units"][0]["base_month"] == "2025-08"


def test_a_break_after_the_baseline_starts_a_new_series():
    # xc: July and August are the old series (450 / 500 - 1 = -10 in August); September starts
    # the new one (0), October 540 / 600 - 1 = -10. The current series has no July 2025.
    doc, units = _state_doc("xc")
    s = doc["series"]["persons"]
    assert _month(s, "2025-08")["state_change_pct"] == pytest.approx(-10.0) and _month(s, "2025-08")["segment"] == "series"
    assert _month(s, "2025-09")["state_change_pct"] == 0.0 and _month(s, "2025-09")["segment"] == "after_series_break"
    assert _month(s, "2025-10")["state_change_pct"] == pytest.approx(-10.0)
    h = doc["headline"]
    assert (h["baseline_month"], h["baseline_is_2025_07"], h["latest_month"], h["state_change_pct"]) == ("2025-09", False, "2025-10", None)
    path = {r["month"]: r["change_pct"] for r in units["001"]["paths"]["persons"]}
    assert path["2025-08"] == pytest.approx(-10.0) and path["2025-10"] == pytest.approx(-10.0)


def test_an_unusable_july_takes_the_next_month_as_base_never_an_earlier_one():
    # xd: June 2025 is usable, July partial, so the base is August 2025, not June.
    # September: (270 + 540) / (280 + 560) - 1 = 810 / 840 - 1 = -3.571429.
    doc, _ = _state_doc("xd")
    assert doc["headline"]["baseline_month"] == "2025-08" and doc["headline"]["baseline_is_2025_07"] is False
    assert _month(doc["series"]["persons"], "2025-09")["state_change_pct"] == pytest.approx(-3.571429, abs=1e-6)
    # June is drawn against August: 900 / 840 - 1 = +7.142857.
    assert _month(doc["series"]["persons"], "2025-06")["state_change_pct"] == pytest.approx(7.142857, abs=1e-6)


def test_a_unit_of_member_counties_is_a_place_with_their_population():
    # xd:pair has no county_fips and members 05003 and 05005: a place, population 2000 + 4000 = 6000,
    # base 560 at August 2025, rate 560 / 6000 = 0.093333.
    doc, units = _state_doc("xd")
    u = {r["source_unit_id"]: r for r in doc["units"]}["xd:pair"]
    assert u["is_place"] is True and u["member_county_fips"] == ["05003", "05005"]
    assert u["population_2025"] == 6000 and u["rate_base"] == pytest.approx(0.093333, abs=1e-6)
    assert doc["off_map"] == []
    assert units["pair"]["is_place"] is True and units["pair"]["population_2025"] == 6000


def test_a_month_no_unit_reports_has_no_state_value():
    # xd October 2025: both rows not_reported and null. The sum is null, not 0, and not usable.
    doc, _ = _state_doc("xd")
    october = _month(doc["series"]["persons"], "2025-10")
    assert october["state_value"] is None and october["usable"] is False and october["ratio"] is None


# The notes lint's rule, shared by the lint and its own negative test so the two cannot drift.
# Per sentence, and the range, bound or month must be the percentage's own: "fell 48.1 percent
# according to DES" must not pass on the "to" in "according to".
_NUM = r"\d+(?:\.\d+)?"
NOTES_QUALIFIED = re.compile(
    rf"(?:{_NUM} to {_NUM} percent"                      # a range
    rf"|(?:within|up to|under|over|about) {_NUM} percent"  # a bound
    rf"|(?:within|up to) about {_NUM} percent"
    rf"|a tenth)",
)
NOTES_MONTH = re.compile(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\b(?: \d{4})?")


def test_notes_describe_the_series_not_the_headline():
    # Cheap lint of docs/site/state-notes.yaml and docs/site/known-issues.yaml (their
    # headers say why): no headline figure.
    import yaml

    from snap_panel.site.commands import KNOWN_ISSUES_PATH, NOTES_PATH

    notes = yaml.safe_load(NOTES_PATH.read_text())
    texts = []
    for st, n in notes.items():
        texts += [(st, key, n.get(key)) for key in ("source", "ratio", "series")]
        texts += [(st, f"panels.{pid}", t) for pid, ts in (n.get("panels") or {}).items() for t in ts]
        # The restructured pages' fields (docs/site/design.md, *What the pages say*) keep the rule.
        texts += [(st, key, n.get(key)) for key in ("source_words", "ratio_words", "series_words", "break")]
        texts += [(st, f"short.{m}", e["text"]) for m, e in (n.get("short") or {}).items()]
        texts += [(st, f"panel_short.{pid}", e["text"]) for pid, e in (n.get("panel_short") or {}).items()]
    known = yaml.safe_load(KNOWN_ISSUES_PATH.read_text())
    general = known["general"]
    assert len(general) == 6
    texts += [("known-issues", f"{e['id']}.{key}", e[key]) for e in general for key in ("title", "text")]
    texts += [("known-issues notes", f"{e['id']}.{key}", e[key]) for e in known["notes"] for key in ("title", "text")]
    for st, key, text in texts:
        if text is None:
            continue
        assert "percent on" not in text and "reads as" not in text, (st, key, text)
        for sentence in re.split(r"(?<=[.;])\s+", text):
            if "percent" not in sentence:
                continue
            assert NOTES_QUALIFIED.search(sentence) or NOTES_MONTH.search(sentence), (st, key, sentence)
        # The agency is FNA in prose (AGENTS.md); FNS survives only in identifiers, form names and
        # North Carolina's own program name, which its source line quotes in backticks.
        assert not re.search(r"\bFNS\b", re.sub(r"`[^`]+`", "", text)), (st, key, text)


def test_the_notes_lint_fails_on_a_bare_percentage():
    # The lint's own regexes, on sentences the first version let through.
    assert not NOTES_QUALIFIED.search("Arizona's count fell 48.1 percent from the baseline according to DES.")
    assert not NOTES_QUALIFIED.search("The state's decline is 21.6 percent to date.")
    assert NOTES_QUALIFIED.search("runs 2 to 8 percent below FNA")
    assert NOTES_QUALIFIED.search("agree within about 1 percent")
    assert NOTES_MONTH.search("November 2025 is 7 percent below") and not NOTES_MONTH.search("may be 7 percent below")


def test_a_flag_with_no_dictionary_entry_is_refused():
    inp = _inputs()
    build_dictionary(inp.panel)  # every synthetic flag is glossed
    bad = _rows([("01", "01001", "xa:001", "2025-11", 5, "xa", ("brand_new_flag",))])
    with pytest.raises(SiteDataError, match="brand_new_flag"):
        build_dictionary(pl.concat([inp.panel, bad]))


def test_a_state_with_no_notes_entry_is_refused():
    inp = _inputs(notes={k: v for k, v in NOTES.items() if k != "xb"})
    with pytest.raises(SiteDataError, match=r"\[xb\] no entry"):
        build_state(inp, "xb", build_national(inp))


def _households_only(src, fips, county):
    return _rows(_state(src, fips, {f"{src}:{county[2:]}": (county, {"2025-07": 400, "2025-08": 390})})).with_columns(pl.lit("households").alias("measure"))


def test_a_source_named_as_having_no_page_is_left_out_and_any_other_without_persons_still_stops():
    # Georgia publishes households and dollars and no persons: named in NO_PAGE, it is left off
    # the page and stays in the panel. The name is the whole rule: a source nobody named that has
    # no persons rows is not skipped, and `build_state` stops on it as before.
    assert set(NO_PAGE) == {"ga"}
    inp = _inputs()
    panel = pl.concat([inp.panel, _households_only("ga", "13", "13001"), _households_only("xe", "06", "06001")])
    assert no_page(panel, ["ga", "xa", "xb", "xe"]) == {"ga": NO_PAGE["ga"]}
    assert no_page(panel, ["xa", "xb"]) == {}
    # Named, and the panel has persons for it: the entry is out of date and the build says so.
    with_persons = pl.concat([panel, _rows(_state("ga", "13", {"ga:001": ("13001", {"2025-07": 900})}))])
    with pytest.raises(SiteDataError, match=r"\[ga\] is left off the page .* the panel has persons rows"):
        no_page(with_persons, ["ga", "xa"])
    # xa stripped to its households: no name, no skip.
    only_hh = inp.panel.filter(pl.col("source_id") != "xa")
    hh = _households_only("xa", "01", "01001")
    bare = Inputs(panel=pl.concat([only_hh, hh]), reconciliation={"xa": reconcile(hh, only_hh, "01").table}, state_fips={"xa": "01"},
                  unit_names={}, popest=POPEST, members={}, county_names=COUNTY_NAMES, combined={}, notes=NOTES, archive_paths={},
                  built_from={"panel_sha256": "test"})
    with pytest.raises(SiteDataError, match=r"\[xa\] no persons rows"):
        build_state(bare, "xa", build_national(bare))


def test_the_home_row_of_a_state_with_no_page_is_fnas_count_and_says_what_the_download_holds():
    # Georgia's households for two counties: the row is FNA's count, like Wyoming's, and its
    # county-data cell counts the counties and names the measure instead of "state total only".
    inp = _inputs()
    ga = pl.concat([_households_only("ga", "13", "13001"), _households_only("ga", "13", "13003")])
    inp = Inputs(**{**inp.__dict__, "panel": pl.concat([inp.panel, ga]), "no_page": {"ga": NO_PAGE["ga"]}})
    rows = {r["name"]: r for r in build_site(inp, sorted(inp.state_fips))["national.json"]["home"]["states"]}
    georgia, wyoming = rows["Georgia"], rows["Wyoming"]
    assert georgia["county_data"] == "2 counties' households in the download; no page yet"
    keys = ("whose", "source_id", "places", "measure", "noun")
    assert [georgia[k] for k in keys] == [wyoming[k] for k in keys] == ["fna", None, 0, "persons", "people"]
    # Its difference from FNA is no number: the row is FNA's own count, and the cell says so.
    assert georgia["fna_difference"] == wyoming["fna_difference"] == {
        "pct": None, "month": None, "difference": None, "text": "FNA's count", "phrase": None, "reason": "FNA's count", "first_release": False,
        "month_label": None}
    assert georgia["value"] == georgia["fna"]["value"] and georgia["month"] == georgia["fna"]["month"]
    assert wyoming["county_data"] == "state total only"
    # The report form lists Georgia's counties, which the download holds, and its months, and says
    # why there is no page; Wyoming's row has none of that, and the form says FNA's count is all.
    assert georgia["report"]["note"] == "The site has no page for Georgia yet; its 2 counties' households are in the download."
    assert [u["source_unit_id"] for u in georgia["report"]["units"]] == ["ga:001", "ga:003"]
    assert georgia["report"]["months"] == ["2025-07", "2025-08"] and "report" not in wyoming
    # Georgia's counties are not the page's: four states with county data, as before.
    assert sum(1 for r in rows.values() if r["whose"] == "state") == 4


def test_a_state_left_off_the_page_needs_a_count_in_the_download():
    # One county-month with a count is enough to say what the download holds; with none, the build stops.
    inp, ga = _inputs(), _households_only("ga", "13", "13001")

    def build(values):
        rows = ga.with_columns(pl.Series("value", values, dtype=pl.Int64))
        return build_site(Inputs(**{**inp.__dict__, "panel": pl.concat([inp.panel, rows]), "no_page": {"ga": NO_PAGE["ga"]}}), ["xa"])

    georgia = next(r for r in build([None, 390])["national.json"]["home"]["states"] if r["name"] == "Georgia")
    assert georgia["report"]["months"] == ["2025-08"]
    with pytest.raises(SiteDataError, match=r"\[ga\] is left off the page and the panel has no count for it on"):
        build([None, None])


def test_the_home_table_has_a_state_in_the_download_with_its_own_count_and_no_link():
    # The download holds five states' counties and the page four. FNA's July 2025 persons: xa (01)
    # 1,500, xb (02) 2,000, xc (04) 1,000, xd (05) 1,000 and Georgia (13) 1,000, of 52,500 in all
    # (01, 02, 04 and 48 states at 1,000). The five hold 6,500, 12.4 percent; the four with a page
    # 5,500, 10.5 percent. Places with a page: 2 + 1 + 1 + 2.
    inp = _inputs()
    ga = pl.concat([_households_only("ga", "13", "13001"), _households_only("ga", "13", "13003")])
    inp = Inputs(**{**inp.__dict__, "panel": pl.concat([inp.panel, ga]), "no_page": {"ga": NO_PAGE["ga"]}})
    home = build_site(inp, sorted(inp.state_fips))["national.json"]["home"]
    assert "in July 2025, 12 percent were in the 5 states in this table" in home["national"]["text"]
    assert "6 counties, regions, and local offices in 4 states" in home["opening"]
    georgia = next(r for r in home["table"]["rows"] if r["name"] == "Georgia")
    last = ga.filter(pl.col("month") == "2025-08")["value"].sum()
    assert (georgia["source_id"], georgia["county_data"], georgia["noun"], georgia["month"], georgia["value"]) == (
        None, "2 counties, households only", "households", "2025-08", last)
    assert georgia["coverage"] == [{"from": "2025-07", "to": "2025-08", "whole": True}]
    assert "Georgia" not in {r["name"] for r in home["rest"]["rows"]}
    assert [k["kind"] for k in home["map"]["key"]] == ["counts", "download", "none"]
    # Without Georgia the table is the page's four.
    plain = build_site(_inputs(), sorted(_inputs().state_fips))["national.json"]["home"]
    assert "10 percent were in the 4 states in this table" in plain["national"]["text"] and len(plain["table"]["rows"]) == 4


def test_the_picture_of_a_report_stops_the_build_when_the_panel_no_longer_says_what_it_shows():
    inp = _inputs()
    row = inp.panel.filter((pl.col("source_id") == "xa") & (pl.col("measure") == "persons") & pl.col("value").is_not_null()
                           & ~pl.col("flags").list.contains("state_total"))
    month, sha = row["month"].max(), row.filter(pl.col("month") == row["month"].max())["raw_sha256"][0]
    here = row.filter((pl.col("month") == month) & (pl.col("raw_sha256") == sha))
    ex = {"source_id": "xa", "state": "Alabama", "report": "one-page report", "place": "One County", "source_unit_id": here["source_unit_id"][0],
          "month": month, "value": here["value"][0], "state_total": here["value"].sum(), "path": "data/raw/xa/2026-10-02/a.pdf", "sha256": sha,
          "image": "/a.png", "width": 10, "height": 5, "marks": []}
    home = lambda **over: build_site(Inputs(**{**inp.__dict__, "source_example": {**ex, **over}}), ["xa"])["national.json"]["home"]  # noqa: E731
    shown = home()["source_example"]
    assert "saved on October 2, 2026" in shown["steps"][0]["text"] and shown["path"] == ex["path"]
    assert build_site(inp, ["xa"])["national.json"]["home"]["source_example"] is None
    for over in ({"value": ex["value"] + 1}, {"state_total": ex["state_total"] + 1}, {"sha256": "0" * 64}):
        with pytest.raises(SiteDataError, match="source-example.json"):
            home(**over)


@pytest.mark.skipif(not (REPO_ROOT / "data" / "raw" / "sc").exists(), reason="needs the archive")
def test_the_picture_is_the_archived_reports_own_page():
    # Read by eye from the report: Charleston 22,726 persons, State Total 464,890, October 2026.
    ex = json.loads((REPO_ROOT / "docs" / "site" / "source-example.json").read_text())
    assert (ex["place"], ex["value"], ex["state_total"], ex["month"]) == ("Charleston County", 22726, 464890, "2026-10")
    assert hashlib.sha256((REPO_ROOT / ex["path"]).read_bytes()).hexdigest() == ex["sha256"]
    png = (REPO_ROOT / "site" / ex["image"].lstrip("/")).read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and (int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")) == (ex["width"], ex["height"])
    assert [m["kind"] for m in ex["marks"]] == ["place", "place", "total"]


def test_the_build_record_gives_one_date_or_a_count_with_the_first_and_the_last():
    rows = [("one", "2026-12-04"), ("one", "2026-12-04"), ("one", None),
            ("many", "2026-12-07"), ("many", "2025-01-11"), ("many", "2026-10-24"), ("many", "2025-01-11")]
    panel = pl.DataFrame(rows, schema=["source_id", "vintage"], orient="row")
    assert built_from_block(panel, "ab", "2026-12-22", {})["sources"] == {
        "many": {"dates": 3, "first": "2025-01-11", "last": "2026-12-07"},
        "one": "2026-12-04"}


@pytest.mark.skipif(not (PANEL_DIR / "reconciliation_ga.parquet").exists(), reason="the panel on file has no Georgia")
def test_site_data_says_it_skipped_georgia_and_builds_nothing_for_it(real_build, tmp_path, monkeypatch, capsys):
    assert "[ga] skipped: its source has no count of persons; its rows are in panel.parquet and it has no page" in real_build.out
    assert not (real_build.dir / "states" / "ga.json").exists() and not (real_build.dir / "units" / "ga").exists()
    georgia = next(j for j in json.loads((real_build.dir / "national.json").read_text())["jurisdictions"] if j["state_fips"] == "13")
    assert georgia["has_panel_series"] is False and georgia["panel_source_id"] is None
    manifest = json.loads((real_build.dir / "manifest.json").read_text())
    assert "ga" in manifest["built_from"]["sources"] and not any("ga" in f.split("/") or f.endswith("/ga.json") for f in manifest["files"])
    # The manifest names it among the panel's states with no page, with what the download holds
    # (docs/sources/ga.md: 159 counties, October 2019 to June 2026), for the release notes.
    assert manifest["no_page"] == {"ga": {
        "state_fips": "13", "name": "Georgia", "reason": "its source has no count of persons", "counties": 159,
        "measures": ["benefits_usd", "households"], "first_month": "2019-10", "latest_month": "2026-06",
        "county_data": "159 counties' households in the download; no page yet"}}
    downloaded = pl.read_parquet(real_build.dir / "panel.parquet")
    assert downloaded.filter(pl.col("source_id") == "ga")["measure"].unique().sort().to_list() == ["benefits_usd", "households"]
    # The home table's row for Georgia is FNA's count, as for any state with no page, and says
    # in words what the download has.
    home = next(r for r in json.loads((real_build.dir / "national.json").read_text())["home"]["states"] if r["name"] == "Georgia")
    assert (home["whose"], home["source_id"], home["places"], home["county_data"]) == (
        "fna", None, 0, "159 counties' households in the download; no page yet")
    # The report form offers those 159 counties by name.
    assert len(home["report"]["units"]) == 159 and all(u["name"] for u in home["report"]["units"])
    # Asked for by name, it is refused with the reason, not reported as missing from the panel.
    monkeypatch.setattr(commands, "SITE_DIR", tmp_path)
    assert commands.cmd_data(argparse.Namespace(state=["ga"])) == 1
    assert "no page is built for: ['ga']" in capsys.readouterr().err


def test_units_must_sum_to_the_reconciliation_state_sum():
    inp = _inputs()
    rec = inp.reconciliation["xa"].with_columns(
        pl.when(pl.col("month") == "2025-08").then(pl.col("state_sum") + 1).otherwise(pl.col("state_sum")).alias("state_sum"))
    bad = Inputs(**{**inp.__dict__, "reconciliation": {**inp.reconciliation, "xa": rec}})
    with pytest.raises(SiteDataError, match="2025-08"):
        build_state(bad, "xa", build_national(bad))


def test_the_state_page_draws_the_waiver_end_and_clock_month_it_is_given():
    # A waiver ending 31 August counts September, October and December (FNA excluded November 2025),
    # so January 2026 is the first month a case can close.
    inp = _inputs()
    inp = Inputs(**{**inp.__dict__, "waiver_ends": {"01": "2025-08-31"}})
    doc, _ = build_state(inp, "xa", build_national(inp))
    assert doc["waiver"] == {"end_date": "2025-08-31", "end_month": "2025-08", "clock_month": "2026-01"}
    doc, _ = _state_doc("xb")
    assert doc["waiver"] == {"end_date": None, "end_month": None, "clock_month": None}


def test_the_state_page_floors_the_clock_where_the_states_letter_says_so(monkeypatch):
    # A state in LOST_FLOOR counts no month before its floor: a waiver ending 31 January with a
    # June floor gives September, where the rule alone would give May (ACL 25-93, California).
    from snap_panel.site import data as site_data

    monkeypatch.setattr(site_data, "LOST_FLOOR", {"01": "2026-06"})
    inp = _inputs()
    inp = Inputs(**{**inp.__dict__, "waiver_ends": {"01": "2026-01-31"}})
    doc, _ = build_state(inp, "xa", build_national(inp))
    assert doc["waiver"]["clock_month"] == "2026-09"
    monkeypatch.setattr(site_data, "LOST_FLOOR", {})
    doc, _ = build_state(inp, "xa", build_national(inp))
    assert doc["waiver"]["clock_month"] == "2026-05"


# --- a unit's own flags, a path per measure, county names, combined features ------------------


def _channel(inp, flag):
    return build_dictionary(inp.panel)["flags"][flag]["channel"]


def _flag_cells(table, flags_by_month):
    """The table with each month's flags added to every unit's row."""
    out = {}
    for unit, (county, by_month) in table.items():
        rows = {}
        for m, v in by_month.items():
            value, flags = v if isinstance(v, tuple) else (v, ())
            rows[m] = (value, flags + flags_by_month.get(m, ()))
        out[unit] = (county, rows)
    return out


def test_a_unit_carries_its_own_flags_and_never_a_pair_flag():
    # The panel stamps fns_gap (channel pair) on every unit row of September; month_end_count (series)
    # is on xa:001's row alone. The unit record, its unit file's rows and its path keep month_end_count and
    # lose fns_gap; the state's September series still holds both, since the state's flags are the union.
    xa = _flag_cells(XA, {"2025-09": ("fns_gap",)})
    xa["xa:001"] = (xa["xa:001"][0], {**xa["xa:001"][1], "2025-09": (800, ("fns_gap", "month_end_count"))})
    inp = _inputs(xa=xa)
    doc, units = build_state(inp, "xa", build_national(inp))
    assert _channel(inp, "fns_gap") == "pair" and _channel(inp, "month_end_count") == "series"
    u = {r["source_unit_id"]: r for r in doc["units"]}
    assert u["xa:001"]["flags_latest"] == ["month_end_count"]
    assert u["xa:003"]["flags_latest"] == []
    assert _month(doc["series"]["persons"], "2025-09")["flags"] == ["fns_gap", "month_end_count"]
    sept = next(r for r in units["001"]["months"] if r["month"] == "2025-09")
    assert sept["flags"] == ["month_end_count"]
    assert next(r for r in units["001"]["paths"]["persons"] if r["month"] == "2025-09")["flags"] == ["month_end_count"]
    # Through the dictionary's channel map: no pair flag anywhere in a unit record or a unit file's rows.
    seen = set()
    for r in doc["units"]:
        seen |= set(r["flags_latest"] or [])
    for d in units.values():
        for r in d["months"]:
            seen |= set(r["flags"])
        for rows in d["paths"].values():
            for r in rows:
                seen |= set(r["flags"])
    assert seen == {"month_end_count", "partial_month", "not_reported"}  # May 2025's own coverage flags
    assert not [f for f in seen if _channel(inp, f) == "pair"]
    assert not [f for f in seen if FLAGS[f][0] == "pair"]


def _hh_adults():
    def rows(unit, county, measure, values):
        return [("01", county, unit, m, v, "xa", ()) for m, v in zip(("2025-07", "2025-08", "2025-09"), values)]

    out = (rows("xa:001", "01001", "households", (400, 360, 300)) + rows("xa:003", "01003", "households", (160, 120, 80)))
    hh = _rows(out).with_columns(pl.lit("households").alias("measure"))
    ad = _rows(rows("xa:001", "01001", "a", (700, 650, 560)) + rows("xa:003", "01003", "a", (300, 250, 150))).with_columns(
        pl.lit("persons_adults").alias("measure"))
    return pl.concat([hh, ad])


def test_a_unit_has_a_path_for_each_page_measure_it_has():
    # xa:001 households 400, 360, 300 (July, August, September): -10 and -25 from July. The state's
    # households 560, 480, 380: August 480 / 560 - 1 = -14.285714, September -32.142857.
    # Adults 700, 650, 560 for xa:001 (-7.142857, -20); the state's 1000, 900, 710 (-10, -29).
    # The national change is FNA's persons, so it is on persons alone; xa:900 has persons only.
    inp = _inputs(other_measures=_hh_adults())
    doc, units = build_state(inp, "xa", build_national(inp))
    p = units["001"]["paths"]
    assert list(p) == ["persons", "households", "persons_adults"]  # PAGE_MEASURES order
    by = lambda measure: {r["month"]: r for r in p[measure]}  # noqa: E731
    hh, ad, pe = by("households"), by("persons_adults"), by("persons")
    assert (hh["2025-07"]["value"], hh["2025-07"]["change_pct"]) == (400, 0.0)
    assert hh["2025-08"]["change_pct"] == pytest.approx(-10.0)
    assert hh["2025-09"]["change_pct"] == pytest.approx(-25.0)
    assert hh["2025-08"]["state_change_pct"] == pytest.approx(-14.285714, abs=1e-6)
    assert hh["2025-09"]["state_change_pct"] == pytest.approx(-32.142857, abs=1e-6)
    assert ad["2025-08"]["change_pct"] == pytest.approx(-7.142857, abs=1e-6)
    assert ad["2025-09"]["change_pct"] == pytest.approx(-20.0)
    assert ad["2025-09"]["state_change_pct"] == pytest.approx(-29.0)
    assert hh["2025-09"]["national_change_pct"] is None and ad["2025-09"]["national_change_pct"] is None
    assert pe["2025-09"]["national_change_pct"] == pytest.approx(-1.333333, abs=1e-6)
    assert pe["2025-09"]["change_pct"] == pytest.approx(-20.0) and pe["2025-09"]["value"] == 800
    assert hh["2025-09"]["usable"] and hh["2025-09"]["segment"] == "series"
    assert list(units["900"]["paths"]) == ["persons"]
    # The alias of paths.persons is gone.
    assert "path" not in units["001"]
    # The state's series for the measures agrees: a path's state change is the series' own.
    assert _month(doc["series"]["households"], "2025-09")["state_change_pct"] == pytest.approx(-32.142857, abs=1e-6)


def test_a_path_is_from_the_measures_own_segment_base_and_not_usable_where_the_unit_is_not():
    # xc's September starts a new series: October 540 / 600 - 1 = -10 on persons. A unit month
    # carrying not_reported has no change and is not usable (xd:001, October).
    _, units = _state_doc("xc")
    sept = {r["month"]: r for r in units["001"]["paths"]["persons"]}
    assert sept["2025-09"]["segment"] == "after_series_break" and sept["2025-09"]["change_pct"] == 0.0
    assert sept["2025-10"]["change_pct"] == pytest.approx(-10.0)
    _, units = _state_doc("xd")
    october = {r["month"]: r for r in units["001"]["paths"]["persons"]}["2025-10"]
    assert october["usable"] is False and october["change_pct"] is None and october["value"] is None
    assert october["flags"] == ["not_reported"]


def test_each_measure_is_drawn_from_its_own_base():
    # xd's persons base is August (July is partial), but xd:001's households are whole in July:
    # 100, 90, 80 give -10 in August and -20 in September, from July, where persons say -3.571429.
    rows = _rows([("05", "05001", "xd:001", m, v, "xd", ()) for m, v in (("2025-07", 100), ("2025-08", 90), ("2025-09", 80))]).with_columns(
        pl.lit("households").alias("measure"))
    inp = _inputs(other_measures=rows)
    doc, units = build_state(inp, "xd", build_national(inp))
    hh = {r["month"]: r for r in units["001"]["paths"]["households"]}
    assert hh["2025-09"]["change_pct"] == pytest.approx(-20.0) and hh["2025-08"]["change_pct"] == pytest.approx(-10.0)
    assert hh["2025-09"]["state_change_pct"] == pytest.approx(-20.0)
    assert doc["series"]["households"]["bases"]["series"] == "2025-07" and doc["headline"]["baseline_month"] == "2025-08"


def test_every_county_code_has_a_name_beside_it():
    inp = _inputs()
    docs = [_state_doc(st, inp) for st in ("xa", "xb", "xc", "xd")]
    doc, units = docs[3]
    u = {r["source_unit_id"]: r for r in doc["units"]}
    assert u["xd:001"]["county_name"] == "Epsilon County" and u["xd:001"]["member_counties"] == []
    assert u["xd:pair"]["county_name"] is None
    assert u["xd:pair"]["member_counties"] == [{"fips": "05003", "name": "Zeta County"}, {"fips": "05005", "name": "Eta County"}]
    assert u["xd:pair"]["member_county_fips"] == ["05003", "05005"]  # the plain list stays
    assert units["pair"]["member_counties"] == u["xd:pair"]["member_counties"]
    assert units["001"]["county_name"] == "Epsilon County"
    assert {r["source_unit_id"]: r for r in docs[0][0]["units"]}["xa:900"]["county_name"] is None

    # Anywhere in any file: a county_fips with a name, a member list with the same codes in names.
    def walk(o):
        if isinstance(o, dict):
            if o.get("county_fips"):
                assert o["county_name"] == COUNTY_NAMES[o["county_fips"]], o
            if "member_county_fips" in o:
                assert [m["fips"] for m in o["member_counties"]] == o["member_county_fips"]
                assert all(m["name"] == COUNTY_NAMES[m["fips"]] for m in o["member_counties"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for d, us in docs:
        walk(d)
        walk(us)


def test_a_county_with_no_census_name_is_refused():
    inp = _inputs(county_names={k: v for k, v in COUNTY_NAMES.items() if k != "05003"})
    with pytest.raises(SiteDataError, match="05003"):
        build_state(inp, "xd", build_national(inp))


def _feature(units, name, counties):
    return {"units": units, "name": name, "member_county_fips": counties, "combined": True}


def test_a_combined_feature_is_one_figure_from_the_sums_of_its_units():
    # xa:001 and xa:003 at July 1000 + 400 = 1400 and September 800 + 200 = 1000: change
    # 1000 / 1400 - 1 = -28.571429, the state's -26.666667, deviation -1.904762. Not small (1400).
    # Flags are the union of the units' own: month_end_count on xa:001, includes_state_funded on xa:003,
    # and fns_gap, on both, left out.
    xa = _flag_cells(XA, {"2025-09": ("fns_gap",)})
    xa["xa:001"] = (xa["xa:001"][0], {**xa["xa:001"][1], "2025-09": (800, ("fns_gap", "month_end_count"))})
    xa["xa:003"] = (xa["xa:003"][0], {**xa["xa:003"][1], "2025-09": (200, ("fns_gap", "includes_state_funded"))})
    inp = _inputs(xa=xa, combined={"xa": [_feature(["xa:001", "xa:003"], "One and Three", ["01001", "01003"]),
                                          _feature(["xa:003", "xa:900"], "Three and Specialty", ["01003"])]})
    doc, _ = build_state(inp, "xa", build_national(inp))
    one, edge = doc["combined"]
    assert one["units"] == ["xa:001", "xa:003"] and one["name"] == "One and Three"
    assert (one["persons_base"], one["persons_latest"], one["base_month"]) == (1400, 1000, "2025-07")
    assert one["change_pct"] == pytest.approx(-28.571429, abs=1e-6)
    assert one["deviation_pts"] == pytest.approx(-1.904762, abs=1e-6)
    assert one["small"] is False
    assert one["flags_latest"] == ["includes_state_funded", "month_end_count"]
    assert one["member_county_fips"] == ["01001", "01003"]
    assert one["member_counties"] == [{"fips": "01001", "name": "Alpha County"}, {"fips": "01003", "name": "Beta County"}]
    # 400 + 100 = 500 at the base is not under 500; latest 200 + 100 = 300: 300 / 500 - 1 = -40.
    assert edge["persons_base"] == 500 and edge["small"] is False and edge["change_pct"] == pytest.approx(-40.0)
    # The units stay apart in `units`.
    assert {r["source_unit_id"] for r in doc["units"]} == {"xa:001", "xa:003", "xa:900"}


def test_where_another_units_event_takes_the_states_change_a_unit_and_a_combined_feature_keep_their_own():
    # July 2025 is a one-month event on xa:900 and xa:901, two rows of four, so the state has no change
    # from it. xa:001 and xa:003 keep theirs (800 / 1000 and 200 / 400), and so does the feature that
    # joins them, with no distance from the state's. A unit with a reason of its own, a base of zero,
    # says that reason. One row's event alone would stay with that row (pages.ONE_ROWS_OWN), below.
    spiked = (XA["xa:900"][0], {**XA["xa:900"][1], "2025-07": (100, ("unexplained_spike",))})
    xa = {**XA, "xa:900": spiked, "xa:901": spiked}
    inp = _inputs(xa=xa, combined={"xa": [_feature(["xa:001", "xa:003"], "One and Three", ["01001", "01003"])]})
    doc, _ = build_state(inp, "xa", build_national(inp))
    event = "July 2025 has a one-month jump or dip the source does not explain"
    assert (doc["headline"]["state_change_pct"], doc["headline"]["state_change_reason"]) == (None, event)
    u = {r["source_unit_id"]: (r["change_pct"], r["change_reason"], r["deviation_pts"]) for r in doc["units"]}
    assert u == {"xa:001": (pytest.approx(-20.0), None, None), "xa:003": (pytest.approx(-50.0), None, None), "xa:900": (None, event, None),
                 "xa:901": (None, event, None)}
    (c,) = doc["combined"]
    assert (c["change_pct"], c["change_reason"], c["deviation_pts"]) == (pytest.approx(-28.571429, abs=1e-6), None, None)
    lone = {**XA, "xa:900": (XA["xa:900"][0], {**XA["xa:900"][1], "2025-07": (100, ("unexplained_spike",))})}
    inp = _inputs(xa=lone)
    doc, _ = build_state(inp, "xa", build_national(inp))
    assert doc["headline"]["state_change_pct"] is not None and doc["headline"]["state_change_reason"] is None
    u = {r["source_unit_id"]: (r["change_pct"], r["change_reason"], r["deviation_pts"] is None) for r in doc["units"]}
    assert u == {"xa:001": (pytest.approx(-20.0), None, False), "xa:003": (pytest.approx(-50.0), None, False),
                 "xa:900": (None, "July 2025 has a one-month jump or dip the source does not explain", True)}
    xa["xa:003"] = ("01003", {**XA["xa:003"][1], "2025-07": 0})
    inp = _inputs(xa=xa)
    doc, units = build_state(inp, "xa", build_national(inp))
    (three,) = [r for r in doc["units"] if r["source_unit_id"] == "xa:003"]
    latest = {r["month"]: r for r in units["003"]["paths"]["persons"]}[doc["headline"]["latest_month"]]
    assert three["change_pct"] is None and three["change_reason"] == latest["change_reason"] and "zero" in three["change_reason"]


def test_a_combined_feature_under_500_is_small_and_one_with_no_base_is_null():
    xa = {**XA, "xa:003": ("01003", {**XA["xa:003"][1], "2025-07": (None, ("not_reported",)), "2025-06": 50})}
    inp = _inputs(xa=xa, combined={"xa": [_feature(["xa:001", "xa:003"], "One and Three", ["01001", "01003"])]})
    c = build_state(inp, "xa", build_national(inp))[0]["combined"][0]
    assert c["persons_base"] is None and c["persons_latest"] == 1000
    assert c["change_pct"] is None and c["deviation_pts"] is None and c["small"] is None
    xs = {"xa:003": XA["xa:003"], "xa:001": ("01001", {**XA["xa:001"][1], "2025-07": 99})}
    inp = _inputs(xa=xs, combined={"xa": [_feature(["xa:001"], "Alone", ["01001"])]})
    assert build_state(inp, "xa", build_national(inp))[0]["combined"][0]["small"] is True


def test_a_combined_figure_has_no_change_where_a_unit_end_is_not_usable():
    # xa:003's September row is suppressed (value kept for the test): the sums stay, the change is withheld,
    # as a single unit's would be.
    xa = {**XA, "xa:003": ("01003", {**XA["xa:003"][1], "2025-09": (200, ("suppressed",))})}
    inp = _inputs(xa=xa, combined={"xa": [_feature(["xa:001", "xa:003"], "One and Three", ["01001", "01003"])]})
    doc, _ = build_state(inp, "xa", build_national(inp))
    c = doc["combined"][0]
    assert c["persons_latest"] == 1000 and c["persons_base"] == 1400
    assert c["change_pct"] is None and c["deviation_pts"] is None
    assert c["flags_latest"] == ["suppressed"]


def test_a_state_without_combined_features_has_an_empty_list_and_a_stray_unit_is_refused():
    assert _state_doc("xa")[0]["combined"] == []
    inp = _inputs(combined={"xa": [_feature(["xa:001", "xa:404"], "Ghost", ["01001"])]})
    with pytest.raises(SiteDataError, match="xa:404"):
        build_state(inp, "xa", build_national(inp))


def test_the_dictionary_glosses_the_new_fields():
    inp = _inputs(combined={"xa": [_feature(["xa:001", "xa:003"], "One and Three", ["01001", "01003"])]},
                  other_measures=_hh_adults())
    d = build_dictionary(inp.panel)["fields"]
    doc, units = build_state(inp, "xa", build_national(inp))
    emitted = set(doc["combined"][0]) | set(units["001"]["paths"]["persons"][0]) | {"paths", "county_name", "member_counties", "combined"}
    assert emitted - {"units", "name", "base_month", "month", "value", "segment", "member_county_fips"} <= set(d)
    assert all(g.endswith(".") and g for g in d.values())


GENERAL = [{"id": "fna-revisions", "title": "FNA revises", "text": "Its newest months carry `fns_preliminary`."}]


def test_a_sentence_the_notes_replace_with_new_words_is_in_no_file():
    # state-notes.yaml's `source`, `ratio` and `series` were the earlier page's. Where a
    # `source_words`, `ratio_words` or `series_words` replaces one, the page prints the new words
    # and the build checks their figures, so the old sentence goes into no file the build writes.
    notes = {**NOTES, "xa": {**NOTES["xa"], "series": "xa series sentence", "source_words": "xa source in new words.",
                             "ratio_words": "xa ratio in new words", "series_words": "xa series in new words"}}
    files = json.dumps(build_site(_inputs(notes=notes), ["xa", "xb", "xc", "xd"]))
    for old in ("3 counties, from the xa report", "xa ratio sentence", "xa series sentence"):
        assert old not in files, old
    for new in ("xa source in new words.", "xa ratio in new words", "xa series in new words"):
        assert new in files, new


def test_known_issues_says_what_each_state_file_says():
    # xa: fns_gap (pair) on persons in August and September 2025 and on households in
    # September; fns_missing (pair) on persons in October; month_end_count (series) on
    # xa:001's September row, the headline's latest month. December 2024 carries fns_gap
    # too and is before the axis (January 2025 on), so it is not listed.
    xa = _flag_cells(XA, {"2025-08": ("fns_gap",), "2025-09": ("fns_gap",), "2025-10": ("fns_missing",)})
    xa["xa:001"] = (xa["xa:001"][0], {**xa["xa:001"][1], "2025-09": (800, ("fns_gap", "month_end_count")), "2024-12": (1000, ("fns_gap",))})
    xa["xa:003"] = (xa["xa:003"][0], {**xa["xa:003"][1], "2024-12": (400, ("fns_gap",))})
    xa["xa:900"] = (xa["xa:900"][0], {**xa["xa:900"][1], "2024-12": (100, ("fns_gap",))})
    hh = _rows([("01", c, u, m, v, "xa", ("fns_gap",) if m == "2025-09" else ())
                for u, c, vs in (("xa:001", "01001", (400, 360, 300)), ("xa:003", "01003", (160, 120, 80)))
                for m, v in zip(("2025-07", "2025-08", "2025-09"), vs)]).with_columns(pl.lit("households").alias("measure"))
    inp = Inputs(**{**_inputs(xa=xa, other_measures=hh).__dict__, "known_issues": GENERAL})
    ki = build_site(inp, ["xa", "xb", "xc", "xd"])["known-issues.json"]
    assert ki["general"] == GENERAL
    assert [s["source_id"] for s in ki["states"]] == ["xa", "xb", "xc", "xd"]  # Alabama, Alaska, Arizona, Arkansas
    a, b, c, _ = ki["states"]
    assert a["name"] == "Alabama" and a["checked"] == "2026-10-23"
    assert a["pair_flags"] == {"persons": {"fns_gap": ["2025-08", "2025-09"], "fns_missing": ["2025-10"]},
                               "households": {"fns_gap": ["2025-09"]}}
    assert a["series_flags"] == ["month_end_count"]
    assert a["segment"] == {"segment": "series", "baseline_month": "2025-07", "baseline_is_2025_07": True,
                            "change_printed": True, "breaks": []}
    # xb's series starts in August 2025: no July 2025 base, no change printed, no break.
    assert b["pair_flags"] == {} and b["series_flags"] == []
    assert b["segment"] == {"segment": "series", "baseline_month": "2025-08", "baseline_is_2025_07": False,
                            "change_printed": False, "breaks": []}
    # xc's count changes definition in September 2025, which opens the segment after the break.
    assert c["segment"] == {"segment": "after_series_break", "baseline_month": "2025-09", "baseline_is_2025_07": False,
                            "change_printed": False, "breaks": [{"month": "2025-09", "segment": "after_series_break"}]}
    # A partial build writes no known-issues.json, as it writes no search index.
    assert "known-issues.json" not in build_site(inp, ["xa"])


@pytest.mark.parametrize(("entry", "match"), [
    ({"id": "fna-revisions", "title": "FNA revises"}, r"missing \['text'\]"),
    ({"id": "fna-revisions", "title": " ", "text": "Text."}, r"missing \['title'\]"),
    ({**GENERAL[0], "link": "#/"}, r"unknown fields \['link'\]"),
    ({**GENERAL[0], "text": "Flagged `no_such_flag`."}, "no_such_flag"),
    ({**GENERAL[0], "id": "ny"}, "slug"),
])
def test_a_general_entry_that_breaks_the_rules_is_refused(entry, match):
    inp = Inputs(**{**_inputs().__dict__, "known_issues": [entry]})
    with pytest.raises(SiteDataError, match=match):
        build_site(inp, ["xa", "xb", "xc", "xd"])


def test_a_repeated_general_id_is_refused():
    inp = Inputs(**{**_inputs().__dict__, "known_issues": GENERAL + GENERAL})
    with pytest.raises(SiteDataError, match="fna-revisions"):
        build_site(inp, ["xa", "xb", "xc", "xd"])


# --- links out of the page ----------------------------------------------------------------

ARCHIVE_SHA = "2c55664a385e482066cd279a4043da62a54d5031"
CODE_SHA = "c0de" * 10  # a made-up commit
CODE = f"https://github.com/nathancrtr/snap-county-panel/blob/{CODE_SHA}/"
NOTE = "The source files this page links to are kept in an archive that opens later."


def _links(**kw):
    args = {"code_repository": "https://github.com/nathancrtr/snap-county-panel", "code_commit": CODE_SHA, "code_changed": [],
            "archive_repository": "https://github.com/nathancrtr/snap-county-panel-sources.git", "archive_commit": ARCHIVE_SHA,
            "archive_files": {"ny/2026-12-03/dq6j-8u8z.csv", "ca/2026-12-03/CF256 May 2024 and Ongoing.xlsx"},
            "linked": {"data/raw/ny/2026-12-03/dq6j-8u8z.csv", "data/raw/ca/2026-12-03/CF256 May 2024 and Ongoing.xlsx"},
            "archive_note": NOTE}
    return links_block(**{**args, **kw})


def test_the_links_name_the_archive_at_the_commit_the_build_read_and_the_code_at_the_commit_it_was_made_from():
    block, missing = _links()
    assert block == {"archive": f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/",
                     "code": CODE, "archive_note": NOTE}
    assert missing == []
    # The archive's commit is the one given, not a branch: another commit, another address.
    other = "0" * 40
    assert _links(archive_commit=other)[0]["archive"] == f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{other}/"
    # The build never says it is the deploy; deploy-site.sh adds that to its own copy.
    assert "deployed" not in block


def test_the_methods_link_names_the_build_s_commit_never_a_branch():
    # The methods must describe the numbers on the page, and main's may describe a later panel
    # (decided 2026-12-11): another commit gives another address, and a branch gives none.
    other = "0" * 40
    assert _links(code_commit=other)[0]["code"] == f"https://github.com/nathancrtr/snap-county-panel/blob/{other}/"
    for branch in ("main", "HEAD", "c0dec0d"):
        assert _links(code_commit=branch)[0]["code"] is None, branch
    assert "/blob/main/" not in json.dumps(_links()[0])
    # A build made with tracked files changed is of no commit, and so is one where git could not
    # say; outside git there is no commit at all. The archive's address does not depend on it.
    for kw in ({"code_changed": ["src/snap_panel/site/data.py"]}, {"code_changed": None}, {"code_commit": None, "code_changed": None}):
        block = _links(**kw)[0]
        assert block["code"] is None and block["archive"] == f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/", kw


def test_an_archive_commit_that_does_not_hold_a_linked_file_gives_no_archive_address():
    # A file fetched but not yet committed to the archive, or changed since: a link at that
    # commit would answer "not found" for good, so the build gives none and says which.
    block, missing = _links(linked={"data/raw/ny/2026-12-03/dq6j-8u8z.csv", "data/raw/ny/2026-12-10/new.csv"})
    assert block["archive"] is None and block["archive_note"] is None and missing == ["data/raw/ny/2026-12-10/new.csv"]
    assert block["code"] == CODE
    # Outside git: no archive commit, no archive address; a short or malformed commit is none.
    assert _links(archive_commit=None, archive_files=None)[0]["archive"] is None
    assert _links(archive_commit="2c55664")[0]["archive"] is None


def test_the_archive_line_is_refused_with_a_banned_word_like_any_sentence():
    with pytest.raises(SiteDataError, match="fns_gap"):
        _links(archive_note="These flagged units are in the fns_gap archive.")
    with pytest.raises(SiteDataError, match="flagged"):
        _links(archive_note="Files flagged here open later.")
    # At the release it is None, and there is nothing to read.
    assert _links(archive_note=None)[0]["archive_note"] is None
    # The archive opened with release 2026.12.17, so the build carries no note.
    from snap_panel.site.words import ARCHIVE_NOTE
    assert ARCHIVE_NOTE is None


def test_only_a_github_repository_over_https_is_linked():
    assert github_repository("https://github.com/o/r/") == "https://github.com/o/r"
    assert github_repository("https://github.com/o/r.git") == "https://github.com/o/r"
    assert github_repository("git@github.com:o/r.git") is None
    assert github_repository("https://gitlab.com/o/r") is None
    assert github_repository(None) is None
    assert _links(code_repository="https://gitlab.com/o/r")[0]["code"] is None


# link_facts, against scratch repositories: a checkout with .gitmodules naming its archive, and
# the archive a git repository of its own at data/raw.

def _sh(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "init.defaultBranch=main", *a],
                          cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def _checkout_with_archive(tmp_path):
    root = tmp_path / "checkout"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    _sh(root, "init", "-q")
    (root / ".gitmodules").write_text('[submodule "data/raw"]\n\tpath = data/raw\n\turl = https://github.com/o/archive.git\n')
    _sh(raw, "init", "-q")
    (raw / "ny").mkdir()
    (raw / "ny" / "a b.csv").write_text("1\n")
    (raw / "ny" / "c.csv").write_text("2\n")
    _sh(raw, "add", ".")
    _sh(raw, "commit", "-q", "-m", "archive")
    return root, raw, _sh(raw, "rev-parse", "HEAD")


def test_link_facts_reads_the_archive_checked_out_and_what_it_holds_as_committed(tmp_path):
    root, raw, commit = _checkout_with_archive(tmp_path)
    # The checkout itself has no commit yet, so there is no code commit.
    assert commands.link_facts(root, raw) == {"archive_commit": commit, "archive_repository": "https://github.com/o/archive.git",
                                              "archive_files": {"ny/a b.csv", "ny/c.csv"}, "code_commit": None, "code_changed": None}
    # A file changed, staged or deleted in the archive's working tree is not held as committed;
    # an untracked one never was.
    (raw / "ny" / "a b.csv").write_text("changed\n")
    (raw / "ny" / "new.csv").write_text("3\n")
    assert commands.link_facts(root, raw)["archive_files"] == {"ny/c.csv"}
    _sh(raw, "checkout", "-q", "--", "ny/a b.csv")
    _sh(raw, "rm", "-q", "ny/c.csv")
    assert commands.link_facts(root, raw)["archive_files"] == {"ny/a b.csv"}
    # Checked out at another commit, it names that one, which is what the build read.
    _sh(raw, "reset", "-q", "--hard", "HEAD")
    (raw / "ny" / "d.csv").write_text("4\n")
    _sh(raw, "add", ".")
    _sh(raw, "commit", "-q", "-m", "more")
    _sh(raw, "checkout", "-q", commit)
    assert commands.link_facts(root, raw)["archive_commit"] == commit


def test_link_facts_finds_no_archive_in_a_plain_directory(tmp_path):
    # data/raw as a directory inside the checkout, not a repository of its own: git would answer
    # with the checkout's HEAD, which is not the archive's.
    root = tmp_path / "checkout"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    _sh(root, "init", "-q")
    (raw / "f").write_text("x")
    _sh(root, "add", ".")
    _sh(root, "commit", "-q", "-m", "x")
    head = _sh(root, "rev-parse", "HEAD")
    assert commands.link_facts(root, raw) == {"archive_commit": None, "archive_repository": None, "archive_files": None,
                                              "code_commit": head, "code_changed": []}
    # And outside git altogether.
    plain = tmp_path / "plain"
    (plain / "data" / "raw").mkdir(parents=True)
    assert commands.link_facts(plain, plain / "data" / "raw") == {"archive_commit": None, "archive_repository": None, "archive_files": None,
                                                                  "code_commit": None, "code_changed": None}


def test_link_facts_reads_the_checkout_s_head_and_the_tracked_files_changed_against_it(tmp_path):
    root, raw, archive = _checkout_with_archive(tmp_path)
    (root / "docs").mkdir()
    (root / "docs" / "methods.md").write_text("# Methods\n")
    (root / "README.md").write_text("x\n")
    _sh(root, "add", ".gitmodules", "docs", "README.md")
    _sh(root, "update-index", "--add", "--cacheinfo", f"160000,{archive},data/raw")
    _sh(root, "commit", "-q", "-m", "code")
    head = _sh(root, "rev-parse", "HEAD")
    assert {k: v for k, v in commands.link_facts(root, raw).items() if k.startswith("code_")} == {"code_commit": head, "code_changed": []}
    # An untracked file is not part of any commit, and an archive checked out at another commit
    # than the one HEAD pins is the archive's fact, not the code's.
    (root / "notes.txt").write_text("scratch\n")
    (raw / "ny" / "d.csv").write_text("4\n")
    _sh(raw, "add", ".")
    _sh(raw, "commit", "-q", "-m", "more")
    assert commands.link_facts(root, raw)["code_changed"] == []
    # A tracked file changed, staged or deleted makes the build one of no commit.
    (root / "docs" / "methods.md").write_text("# Methods, edited\n")
    assert commands.link_facts(root, raw)["code_changed"] == ["docs/methods.md"]
    _sh(root, "add", "docs/methods.md")
    _sh(root, "rm", "-q", "README.md")
    facts = commands.link_facts(root, raw)
    assert facts["code_commit"] == head and facts["code_changed"] == ["README.md", "docs/methods.md"]


def test_the_linked_archive_paths_are_every_path_under_data_raw_in_the_json():
    docs = {"states/x.json": {"page": {"files": [{"path": "data/raw/x/2026-01-01/a b.pdf", "name": "a b.pdf"}],
                                       "files_once": {"paths": ["data/raw/x/2026-01-01/c.pdf"]}}},
            "units/x/1.json": {"months": [{"archive_path": "data/raw/x/2026-01-01/d.csv"}, {"archive_path": None}]},
            "national.json": {"home": {"fna_files": [{"path": "data/raw/fns/2026-12-03/z.zip"}], "source": "data/site/panel.parquet"}}}
    assert linked_archive_paths(docs) == {"data/raw/x/2026-01-01/a b.pdf", "data/raw/x/2026-01-01/c.pdf",
                                          "data/raw/x/2026-01-01/d.csv", "data/raw/fns/2026-12-03/z.zip"}


def test_dumps_is_sorted_and_rounded():
    assert dumps({"b": 1 / 3, "a": [2.0000004, None]}) == '{"a":[2.0,null],"b":0.333333}\n'


# --- the real panel -------------------------------------------------------------------

REAL = PANEL_DIR / "panel.parquet"
REPO_SITE = commands.SITE_DIR  # the repository's own build, before a test points SITE_DIR elsewhere
real = pytest.mark.skipif(not REAL.exists(), reason="data/panel/panel.parquet not built")


def _files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*.json")}


@real
def test_a_full_build_writes_the_front_page_and_a_template_without_its_markers_writes_nothing(real_build, tmp_path, monkeypatch, capsys):
    good, bad = real_build.dir, tmp_path / "bad"
    page = (good / "html" / "index.html").read_text(encoding="utf-8")
    national = json.loads((good / "national.json").read_text(encoding="utf-8"))
    assert national["home"]["heading"] in page and '"@type": "Dataset"' in page and "<!-- static:" not in page
    assert (good / "html" / "robots.txt").exists() and (good / "html" / "sitemap.xml").exists()
    # A page for each state with one and for the notes, each written in whole, and 404.html.
    html = good / "html"
    st = next(r["source_id"] for r in national["home"]["states"] if r.get("source_id"))
    notes = json.loads((good / "notes.json").read_text(encoding="utf-8"))
    state_page = (html / "state" / st / "index.html").read_text(encoding="utf-8")
    assert f'if (path === "/state/{st}/"' in state_page and re.search(f'<link rel="canonical" href="https://[^"/]+/state/{st}/">', state_page)
    assert (html / "notes" / "index.html").exists() and (html / "notes" / notes["states"][0]["anchor"] / "index.html").exists()
    pages = sorted(html.rglob("index.html"))
    # And one for each county or office and each state's applications and closures (2026-12-21).
    paged = [json.loads((good / "states" / f"{r['source_id']}.json").read_text(encoding="utf-8"))
             for r in national["home"]["states"] if r.get("source_id")]
    units = sum(len(s["units"]) for s in paged)
    assert units > 2000 and units == len(list((html / "unit").rglob("index.html")))
    assert len(pages) == 2 + len(paged) + len(notes["states"]) + units + sum(1 for s in paged if s.get("flows"))
    unit = next((html / "unit").rglob("index.html")).read_text(encoding="utf-8")
    assert "<h2>Every month, with its source</h2>" in unit and re.search(r'<link rel="canonical" href="https://[^"/]+/unit/[a-z]{2}/[a-z0-9_-]+/">', unit)
    assert all("<!-- static:" not in p.read_text(encoding="utf-8") for p in pages)
    assert "<!-- static:" not in (html / "404.html").read_text(encoding="utf-8")
    assert (html / "sitemap.xml").read_text(encoding="utf-8").count("<loc>") == len(pages)
    # A template that has lost a marker stops the build before it writes a file. The documents are
    # the ones already built; the template is read after them.
    monkeypatch.setattr(data, "build_site", lambda inp, states: real_build.files)
    template = tmp_path / "index.html"
    template.write_text(commands.TEMPLATE_PATH.read_text(encoding="utf-8").replace("<!-- static:footer -->", ""), encoding="utf-8")
    monkeypatch.setattr(commands, "TEMPLATE_PATH", template)
    monkeypatch.setattr(commands, "SITE_DIR", bad)
    assert commands.cmd_data(argparse.Namespace(state=None)) == 1
    assert "static:footer" in capsys.readouterr().err
    assert not bad.exists() or not any(bad.rglob("*"))


@real
def test_one_state_rebuilt_matches_the_full_build_byte_for_byte(real_build, tmp_path, monkeypatch):
    full, one = real_build.dir, tmp_path / "one"
    monkeypatch.setattr(commands, "SITE_DIR", one)
    assert commands.cmd_data(argparse.Namespace(state=["sc"])) == 0
    a, b = _files(full), _files(one)
    assert "finder/index.json" in a and "finder/index.json" not in b
    assert "known-issues.json" in a and "known-issues.json" not in b
    assert {"finder/index.json", "known-issues.json"} <= set(json.loads(a["manifest.json"])["files"])
    sc = {k for k in b if k.startswith(("states/sc.json", "units/sc/"))}
    assert len(sc) == 47  # the state file and its 46 counties
    for k in sc | {"national.json", "dictionary.json"}:
        assert b[k] == a[k], k
    # The downloads beside the JSON: the panel the JSON was built from (its hash is the
    # built_from block's) and the fetch log as committed; a --state build writes neither.
    manifest_doc = json.loads(a["manifest.json"])
    panel_bytes = (full / "panel.parquet").read_bytes()
    assert hashlib.sha256(panel_bytes).hexdigest() == manifest_doc["built_from"]["panel_sha256"]
    assert manifest_doc["downloads"]["panel.parquet"] == {"bytes": len(panel_bytes), "sha256": manifest_doc["built_from"]["panel_sha256"]}
    assert (full / "fetch_log.jsonl").read_bytes() == (commands.RAW_DIR / "fetch_log.jsonl").read_bytes()
    zipped = (full / "panel-csv.zip").read_bytes()
    assert manifest_doc["downloads"]["panel-csv.zip"] == {"bytes": len(zipped), "sha256": hashlib.sha256(zipped).hexdigest()}
    assert not (one / "panel-csv.zip").exists()
    assert not (one / "panel.parquet").exists() and not (one / "fetch_log.jsonl").exists()
    # The links name the archive at the commit checked out under data/raw, which holds every
    # file the JSON links, and this repository at its HEAD, where the checkout is that commit
    # (a checkout with tracked changes builds from no commit and gives no address).
    git = lambda d, *a: subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout.strip()
    links = manifest_doc["links"]
    assert links["archive"] == f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{git(commands.RAW_DIR, 'rev-parse', 'HEAD')}/"
    clean = not git(commands.REPO_ROOT, "status", "--porcelain", "--untracked-files=no", "--ignore-submodules=all")
    head = git(commands.REPO_ROOT, "rev-parse", "HEAD")
    assert links["code"] == (f"https://github.com/nathancrtr/snap-county-panel/blob/{head}/" if clean else None)
    assert "deployed" not in links
    from snap_panel.site.words import ARCHIVE_NOTE
    assert links["archive_note"] == ARCHIVE_NOTE
    held = set(git(commands.RAW_DIR, "ls-tree", "-r", "--name-only", "HEAD").splitlines())
    linked = linked_archive_paths({k: json.loads(v) for k, v in a.items()})
    assert linked and all(p.removeprefix("data/raw/") in held for p in linked)
    # And against the repository's own build, when it was made from this panel.
    manifest = REPO_SITE / "manifest.json"
    if manifest.exists() and json.loads(manifest.read_text())["built_from"]["panel_sha256"] == json.loads(a["manifest.json"])["built_from"]["panel_sha256"]:
        assert (REPO_SITE / "states" / "sc.json").read_bytes() == a["states/sc.json"]


def _diff(a, b, path=""):
    """Paths where two JSON values differ; a list of month records is keyed by month (and measure)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = set()
        for k in set(a) | set(b):
            out |= _diff(a.get(k), b.get(k), f"{path}.{k}")
        return out
    if isinstance(a, list) and isinstance(b, list) and a and isinstance(a[0], dict) and "month" in a[0]:
        key = lambda r: r["month"] + (f"/{r['measure']}" if "measure" in r else "")  # noqa: E731
        return _diff({key(r): r for r in a}, {key(r): r for r in b}, path)
    return set() if a == b else {path}


@real
def test_one_changed_cell_moves_exactly_its_numbers(tmp_path):
    # Abbeville County (sc:45001), December 2025, persons + 100. The state's December sum and
    # its change and ratio move, and so does the unit's own December value and change, and
    # every South Carolina unit's copy of the state's December change. Nothing at July 2025
    # or the latest month moves, so no unit record in the state file does.
    for p in PANEL_DIR.glob("reconciliation_*.parquet"):
        shutil.copy(p, tmp_path / p.name)
    panel = pl.read_parquet(REAL)
    hit = (pl.col("source_unit_id") == "sc:45001") & (pl.col("month") == "2025-12") & (pl.col("measure") == "persons")
    assert panel.filter(hit).height == 1
    panel.with_columns(pl.when(hit).then(pl.col("value") + 100).otherwise(pl.col("value")).alias("value")).write_parquet(tmp_path / "panel.parquet")
    rec_path = tmp_path / "reconciliation_sc.parquet"
    at = (pl.col("month") == "2025-12") & (pl.col("measure") == "persons")
    pl.read_parquet(rec_path).with_columns(
        pl.when(at).then(pl.col("state_sum") + 100).otherwise(pl.col("state_sum")).alias("state_sum")
    ).with_columns(pl.when(at).then(pl.col("state_sum") / pl.col("fns_value")).otherwise(pl.col("ratio")).alias("ratio")).write_parquet(rec_path)

    before, after = commands.load_inputs(), commands.load_inputs(panel_dir=tmp_path)
    doc0, units0 = build_state(before, "sc", build_national(before))
    doc1, units1 = build_state(after, "sc", build_national(after))
    assert _diff(json.loads(dumps(doc0)), json.loads(dumps(doc1))) == {
        ".built_from.panel_sha256",
        ".series.persons.months.2025-12.state_value",
        ".series.persons.months.2025-12.state_change_pct",
        ".series.persons.months.2025-12.ratio",
    }
    assert _diff(json.loads(dumps(units0["45001"])), json.loads(dumps(units1["45001"]))) == {
        ".built_from.panel_sha256",
        ".months.2025-12/persons.value",
        ".paths.persons.2025-12.value",
        ".paths.persons.2025-12.change_pct",
        ".paths.persons.2025-12.state_change_pct",
    }
    assert _diff(json.loads(dumps(units0["45003"])), json.loads(dumps(units1["45003"]))) == {
        ".built_from.panel_sha256",
        ".paths.persons.2025-12.state_change_pct",
    }
    # The cell the page reads changed by exactly the edit.
    old, new = (_month(d["series"]["persons"], "2025-12")["state_value"] for d in (doc0, doc1))
    assert new - old == 100


@real
def test_known_issues_on_the_real_panel(real_site):
    # Facts from the source notes' reconciliation decisions, not from a build: Ohio's report month
    # is the issuance month; Minnesota's count includes state-funded food; Illinois breaks in
    # July 2025, at the baseline, so its earlier months are the ones not drawn; Texas's change
    # of source in September 2025 and Louisiana's change of agency in October 2025 are no
    # breaks, so both print a change from July 2025; Oregon starts in August 2025; every Ohio
    # month carries fns_gap on persons.
    site = real_site
    ki = site["known-issues.json"]
    assert [g["id"] for g in ki["general"]] == ["fna-revisions", "funding-lapse", "definitions", "fna-defects", "fna-repeated-month", "dated-month"]
    # FNA's North Dakota October 2025 counts are its own error (parse fns, DEFECT_CELLS): null and
    # flagged on North Dakota's line, and the national path, which sums all 51, has no point there.
    nd = next(j for j in site["national.json"]["jurisdictions"] if j["state_fips"] == "38")
    october = next(m for m in nd["months"] if m["month"] == "2025-10")
    assert october["persons"] is None and october["flags"] == ["source_defect"] and not october["usable"]
    assert next(p for p in site["national.json"]["path"] if p["month"] == "2025-10")["persons"] is None
    by = {s["source_id"]: s for s in ki["states"]}
    assert len(by) == 34 and [s["name"] for s in ki["states"]] == sorted(s["name"] for s in ki["states"])
    assert "issuance_month" in by["oh"]["series_flags"] and "includes_state_funded" in by["mn"]["series_flags"]
    assert by["il"]["segment"]["breaks"] == [{"month": "2025-07", "segment": "series"}]
    for st in ("tx", "la"):
        assert by[st]["segment"] == {"segment": "series", "baseline_month": "2025-07", "baseline_is_2025_07": True,
                                     "change_printed": True, "breaks": []}
    assert by["al"]["segment"]["breaks"] == [{"month": "2026-05", "segment": "after_series_break"}]
    assert not by["al"]["segment"]["change_printed"] and by["oh"]["segment"]["change_printed"]
    assert by["or"]["segment"]["baseline_month"] == "2025-08"
    oh = by["oh"]["pair_flags"]["persons"]["fns_gap"]
    assert oh[0] == "2025-01" and all(m in oh for m in ("2025-07", "2025-12", "2026-06"))


@real
def test_a_source_line_counts_what_the_state_file_holds(real_site):
    # The number a person wrote at the head of each `source` line is checked
    # against the state file: the units on the map that are one county each. Two lines
    # count otherwise and say so in their words: Missouri's "114 counties and the City of
    # St. Louis" (the state file holds the city, 29510, as one more county-equivalent unit)
    # and Illinois's "53 ... offices and Cook County" (its units on the map less Cook).
    import re

    import yaml

    from snap_panel.site.commands import NOTES_PATH

    checked = 0
    for st, n in yaml.safe_load(NOTES_PATH.read_text()).items():
        if not n.get("source"):
            continue
        doc = real_site[f"states/{st}.json"]
        single = sum(1 for u in doc["units"] if u["is_place"] and u["county_fips"])
        places = sum(1 for u in doc["units"] if u["is_place"])
        expected = {"mo": single - 1, "il": places - 1, "va": places}.get(st, single)  # va: Roanoke County carries Salem, so has no county_fips
        assert int(re.match(r"(\d+) ", n["source"])[1]) == expected, (st, n["source"], expected)
        # The units the map does not draw are summed into the state's totals, so the line names each
        # (Michigan's x-Unassigned, Illinois's specialty offices, Minnesota's tribal units and Other, ...).
        unnamed = [u["name"] for u in doc["off_map"] if u["name"].lower() not in n["source"].lower()]
        assert not unnamed, (st, n["source"], unnamed)
        checked += 1
    assert checked == 34  # the panel states, Montana the 23rd (2026-10-24), Virginia the 24th (2026-10-29), Maryland the 25th and Alabama the 26th (2026-12-02), Iowa the 27th (2026-12-04), Massachusetts the 28th (2026-12-04), Utah the 29th (2026-12-04), Connecticut the 30th (2026-12-04), Kansas the 31st with a page (2026-12-04), Hawaii the 32nd with a page (2026-12-04), Vermont the 33rd with a page (2026-12-04), Maine the 34th with a page (2026-12-22)


def test_the_reconciliation_fns_value_must_be_the_panels():
    # The FNA cross-check in _check_reconciliation.
    inp = _inputs()
    rec = inp.reconciliation["xa"].with_columns(
        pl.when(pl.col("month") == "2025-08").then(pl.col("fns_value") + 1).otherwise(pl.col("fns_value")).alias("fns_value"))
    bad = Inputs(**{**inp.__dict__, "reconciliation": {**inp.reconciliation, "xa": rec}})
    with pytest.raises(SiteDataError, match="2025-08.*FNA row"):
        build_state(bad, "xa", build_national(bad))


def test_archive_path_prefers_the_rows_own_vintage():
    # M5: the same bytes stored under two vintages link the copy the row was read from.
    from snap_panel.site.data import archive_path

    paths = ["data/raw/mi/2026-10-13/2025-07_GreenBook.pdf", "data/raw/mi/2026-10-24/2025-07_GreenBook.pdf"]
    assert archive_path(paths, "mi", "2026-10-24") == "data/raw/mi/2026-10-24/2025-07_GreenBook.pdf"
    assert archive_path(paths, "mi", "2026-10-13") == "data/raw/mi/2026-10-13/2025-07_GreenBook.pdf"
    assert archive_path(paths, "mi", "2026-11-01") == paths[0]
    assert archive_path([], "mi", "2026-10-24") is None


def test_the_headline_never_falls_before_its_base():
    # M3: with FNA figures only before the baseline and the state's months around it, the
    # headline has no month rather than one before July 2025.
    from snap_panel.site.data import _Month, _headline

    months = {m: _Month(100, [], "series", True, True) for m in ("2025-01", "2025-03", "2025-05", "2025-07", "2025-09")}
    fns = {"2025-01": 100, "2025-03": 100, "2025-05": 100}
    hl = _headline(months, fns, {}, {})
    assert hl["baseline_month"] == "2025-07" and hl["latest_month"] is None and hl["state_change_pct"] is None


def test_the_headline_status_and_the_months_after_it_come_from_their_own_flags():
    # The status is the headline month's own FNA flag, and each later month says why it is not
    # the headline, FNA unpublished or a skip flag.
    from snap_panel.site.data import _Month, _headline

    months = {m: _Month(100, [], "series", True, True) for m in ("2025-07", "2026-06", "2026-07", "2026-08", "2026-09")}
    months["2026-08"] = _Month(100, ["unexplained_spike"], "series", True, True)
    fns = {"2025-07": 100, "2026-06": 99, "2026-07": 98, "2026-08": 97}
    fns_flags = {"2026-06": ["fns_preliminary"], "2026-07": ["fns_preliminary"], "2026-08": ["fns_initial"]}
    hl = _headline(months, fns, fns_flags, {})
    assert hl["latest_month"] == "2026-07" and hl["latest_status"] == "preliminary"
    assert hl["after_latest"] == [{"month": "2026-08", "why": ["unexplained_spike"]}, {"month": "2026-09", "why": ["fns_missing"]}]


def test_a_state_file_carries_fns_revision_flags_on_every_measures_rows():
    # Site 2: the households view marks FNA's preliminary and initial months hollow too.
    inp = _inputs()
    doc, _ = build_state(inp, "xa", build_national(inp))
    # The fixture flags FNA's September 2025 preliminary and October 2025 initial (`_fns`); xa's
    # FNA has no October figure, so only September carries a flag there, and xb carries both.
    for measure in ("persons", "households"):
        if measure not in doc["series"]:
            continue
        rows = {r["month"]: r for r in doc["series"][measure]["months"]}
        assert all("fns_flags" in r for r in rows.values())
        assert {m: r["fns_flags"] for m, r in rows.items() if r["fns_flags"]} == {"2025-09": ["fns_preliminary"]}, measure
    xb = {r["month"]: r for r in build_state(inp, "xb", build_national(inp))[0]["series"]["persons"]["months"]}
    assert {m: r["fns_flags"] for m, r in xb.items() if r["fns_flags"]} == {"2025-09": ["fns_preliminary"], "2025-10": ["fns_initial"]}


def test_a_placeholder_rows_not_reported_does_not_flag_a_whole_state_month():
    # Site 5: Illinois's specialty office before July 2025 is a null not_reported row so the grid
    # is whole; the state's figure is whole, so the month is not flagged.
    inp = _inputs()
    extra = _rows([("01", None, "xa:placeholder", m, None, "xa", ("not_reported",)) for m in ("2025-07", "2025-08")])
    with_placeholder = Inputs(**{**inp.__dict__, "panel": pl.concat([inp.panel, extra])})
    doc, _ = build_state(with_placeholder, "xa", build_national(with_placeholder))
    rows = {r["month"]: r for r in doc["series"]["persons"]["months"]}
    assert "not_reported" not in rows["2025-07"]["flags"] and rows["2025-07"]["state_value"] is not None


def test_a_gap_after_a_unit_has_reported_keeps_not_reported_on_the_state_month():
    # A parser that writes a null not_reported row for one county's blank cell without
    # partial_month (North Carolina): the state's figure is short, and the month says so.
    xa = {**XA, "xa:003": ("01003", {**XA["xa:003"][1], "2025-08": (None, ("not_reported",))})}
    doc, _ = _state_doc("xa", _inputs(xa=xa))
    rows = {r["month"]: r for r in doc["series"]["persons"]["months"]}
    assert "not_reported" in rows["2025-08"]["flags"] and rows["2025-08"]["state_value"] == 1000
    assert "not_reported" not in rows["2025-07"]["flags"]


def test_an_unglossed_panel_column_is_refused_not_a_key_error():
    # Site 7.
    inp = _inputs()
    with pytest.raises(SiteDataError, match="new_column"):
        build_dictionary(inp.panel.with_columns(pl.lit(1).alias("new_column")))


def _link_build(tmp_path, monkeypatch, not_held=(), **facts):
    """manifest.json's links after a full `site data` of the synthetic panel, with `facts` over
    what git says of a clean checkout whose archive holds every linked file but `not_held`."""
    panel_dir, raw, site = tmp_path / "panel", tmp_path / "raw", tmp_path / "site"
    for d in (panel_dir, raw, site):
        d.mkdir()
    (panel_dir / "panel.parquet").write_bytes(b"panel")
    (raw / "fetch_log.jsonl").write_bytes(b"log")
    inp = _inputs()
    inp = Inputs(**{**inp.__dict__, "built_from": {"panel_sha256": "test", "fns_data_as_of": "2026-11-13"},
                    "archive_paths": {**inp.archive_paths, "sha-xa-2025-08": ["data/raw/xa/2026-09-15/report.pdf"]},
                    "fna_county": inp.fna_county if inp.fna_county is not None else pl.DataFrame(schema=FNA_COUNTY_SCHEMA)})
    monkeypatch.setattr(fna_county, "UNIT_ROWS", {})
    linked = linked_archive_paths(build_site(inp, sorted(inp.state_fips)))
    assert len(linked) > 1 and set(not_held) < linked
    clean = {"archive_commit": ARCHIVE_SHA, "archive_repository": "https://github.com/nathancrtr/snap-county-panel-sources.git",
             "archive_files": {p.removeprefix("data/raw/") for p in linked - set(not_held)}, "code_commit": CODE_SHA, "code_changed": []}
    for name, value in {"PANEL_DIR": panel_dir, "RAW_DIR": raw, "SITE_DIR": site, "load_inputs": lambda: inp,
                        "link_facts": lambda *a: {**clean, **facts}}.items():
        monkeypatch.setattr(commands, name, value)
    assert commands.cmd_data(argparse.Namespace(state=None)) == 0
    return json.loads((site / "manifest.json").read_text())["links"]


def test_one_state_is_not_rebuilt_from_another_panel_than_the_rest_of_the_folder(tmp_path, monkeypatch, capsys):
    # A --state run rewrites national.json and that state's files, and leaves the search files, the notes, and the
    # other states as they are, so it is refused once the panel is another one than manifest.json names.
    _link_build(tmp_path, monkeypatch)
    site, inp = tmp_path / "site", commands.load_inputs()
    before = _files(site)
    assert {"national.json", "states/xa.json", "states/xb.json", "notes.json", "known-issues.json"} <= set(before)
    # The same panel: the state is written again, and every file says what it said.
    assert commands.cmd_data(argparse.Namespace(state=["xa"])) == 0
    assert _files(site) == before
    # xa's August 2025 count for One County corrected, and the panel's hash with it.
    changed = _inputs(xa={**XA, "xa:001": (XA["xa:001"][0], {**XA["xa:001"][1], "2025-08": XA["xa:001"][1]["2025-08"] + 7})})
    changed = Inputs(**{**inp.__dict__, "panel": changed.panel, "reconciliation": changed.reconciliation})
    capsys.readouterr()
    monkeypatch.setattr(commands, "load_inputs", lambda *a, **kw: Inputs(**{**changed.__dict__, "built_from": {**inp.built_from, "panel_sha256": "another"}}))
    assert commands.cmd_data(argparse.Namespace(state=["xa"])) == 1
    assert "is not the one manifest.json was built from" in capsys.readouterr().err
    assert _files(site) == before


def test_a_full_build_from_a_clean_checkout_gives_both_addresses_and_no_reason(tmp_path, monkeypatch, capsys):
    links = _link_build(tmp_path, monkeypatch)
    assert links["code"] == CODE and links["archive"] == f"https://github.com/nathancrtr/snap-county-panel-sources/blob/{ARCHIVE_SHA}/"
    assert "manifest.json gives no GitHub address" not in capsys.readouterr().err


def test_a_full_build_gives_no_archive_address_when_the_archive_commit_lacks_a_linked_file(tmp_path, monkeypatch, capsys):
    # As if one file the page links had been fetched and not yet committed to the archive.
    links = _link_build(tmp_path, monkeypatch, not_held=["data/raw/xa/2026-10-01/report.pdf"])
    assert links["archive"] is None and links["archive_note"] is None and links["code"] == CODE
    assert "1 archived files the page links are not in the archive commit as committed (first data/raw/xa/2026-10-01/report.pdf)" in capsys.readouterr().err


def test_a_full_build_from_a_changed_checkout_gives_no_methods_address_and_says_why(tmp_path, monkeypatch, capsys):
    # As if src had been edited and not committed: the numbers are no commit's, so no commit's
    # methods describe them.
    links = _link_build(tmp_path, monkeypatch, code_changed=["src/snap_panel/site/data.py"])
    assert links["code"] is None and links["archive"] is not None
    assert "1 tracked files differ from HEAD c0dec0d, so the build is of no commit (first src/snap_panel/site/data.py)" in capsys.readouterr().err


def test_a_full_build_whose_head_is_not_a_40_character_hash_says_so(tmp_path, monkeypatch, capsys):
    # A clean checkout whose HEAD links_block does not take (a SHA-256 repository's 64
    # characters): no file differs, and the build still writes its manifest and says why.
    sha256_head = "c0de" * 16
    links = _link_build(tmp_path, monkeypatch, code_commit=sha256_head)
    assert links["code"] is None
    assert f"HEAD {sha256_head} is not a 40-character commit hash" in capsys.readouterr().err
