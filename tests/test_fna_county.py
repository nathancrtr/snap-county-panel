"""FNA's county file beside the panel's rows (site/fna_county.py): the matching on made-up rows,
and on the real build figures read by eye in FNA's July and January 2025 workbooks."""

import polars as pl
import pytest
from test_site_pages import real

from snap_panel.crosswalk.fna_rows import UNIT_ROWS
from snap_panel.paths import INTERIM_DIR
from snap_panel.site import fna_county
from snap_panel.site.fna_county import FnaCounties, FnaCountyError, county_checks, difference, out_of_date, state_summary

SCHEMA = {"fns_code": pl.String, "state_fips": pl.String, "county_fips": pl.String, "month": pl.String, "measure": pl.String, "value": pl.Int64}
WORDS = {"one": "county", "many": "counties"}


@pytest.fixture(autouse=True)
def no_named_rows(request, monkeypatch):
    if "real_site" not in request.fixturenames:
        monkeypatch.setattr(fna_county, "UNIT_ROWS", {"xx:tribe": ("0199001",)})


def _fna(*rows):
    """(code, county, month, people) each; the tribe's own row is always there in July 2025."""
    rows = [("0199001", None, "2025-07", 40), *rows]
    return FnaCounties(pl.DataFrame([dict(zip(SCHEMA, (c, "01", k, m, "persons", v))) for c, k, m, v in rows], schema=SCHEMA))


def _unit(county, months, members=(), place=True, usable=True):
    return {"county_fips": county, "is_place": place, "member_counties": [{"fips": f} for f in members],
            "paths": {"persons": [{"month": m, "value": v, "usable": usable} for m, v in months.items()]}}


def _check(units, fna, shared=(), **entry):
    return county_checks("xx", "Alabama", "01", units, shared, {"fna_county": entry} if entry else {}, fna)


def test_a_county_is_read_at_the_latest_month_both_have():
    units = {"xx:1": _unit("01001", {"2025-01": 500, "2025-07": 440})}
    both = [("0100101", "01001", "2025-01", 500), ("0100101", "01001", "2025-07", 400)]
    assert _check(units, _fna(*both))["xx:1"] == {"month": "2025-07", "value": 440, "fna_value": 400, "text": "+10.0%", "name": None, "note": None}
    # A month FNA prints nothing usable for (a defect, or 0) is passed over, and so is one the state lacks.
    for july in (None, 0):
        assert _check(units, _fna(both[0], ("0100101", "01001", "2025-07", july)))["xx:1"]["month"] == "2025-01"
    assert _check({"xx:1": _unit("01001", {"2025-01": 500, "2025-07": None})}, _fna(*both))["xx:1"]["month"] == "2025-01"
    assert "why" in _check({"xx:1": _unit("01001", {"2025-07": 440}, usable=False)}, _fna(*both))["xx:1"]
    # Before 2023 nothing is compared.
    assert "why" in _check({"xx:1": _unit("01001", {"2022-07": 9})}, _fna(("0100101", "01001", "2022-07", 9), ("0100301", "01003", "2025-07", 9)))["xx:1"]


def test_a_row_of_several_counties_is_their_sum_only_where_fna_has_each():
    units = {"xx:pair": _unit(None, {"2025-07": 700}, members=("01001", "01003"))}
    one, two = ("0100101", "01001", "2025-07", 400), ("0100301", "01003", "2025-07", 300)
    assert _check(units, _fna(one, two))["xx:pair"]["fna_value"] == 700
    assert _check(units, _fna(one))["xx:pair"] == {"why": "The check here is on the state's total."}


def test_a_named_row_is_its_project_areas_and_a_shared_county_is_no_ones():
    units = {"xx:tribe": _unit(None, {"2025-07": 38}, place=False), "xx:other": _unit(None, {"2025-07": 5}, place=False),
             "xx:a": _unit("01001", {"2025-07": 300}), "xx:b": _unit("01001", {"2025-07": 100})}
    got = _check(units, _fna(("0100101", "01001", "2025-07", 400)), shared=["xx:a", "xx:b"])
    assert (got["xx:tribe"]["fna_value"], got["xx:tribe"]["text"]) == (40, "−2 people")
    assert all("why" in got[u] for u in ("xx:other", "xx:a", "xx:b"))


def test_two_counties_fna_gives_one_figure_for_are_added():
    units = {"xx:1": _unit("01001", {"2025-07": 700}), "xx:2": _unit("01003", {"2025-07": 90})}
    fna = _fna(("0100101", "01001", "2025-07", 800))
    pair = {"units": ["xx:1", "xx:2"], "county": "01001", "name": "A and B Counties", "note": "One figure."}
    got = _check(units, fna, about="2025-07", together=[pair])
    assert got["xx:1"] == got["xx:2"] == {"month": "2025-07", "value": 790, "fna_value": 800, "text": "−1.2%", "name": "A and B Counties", "note": "One figure."}


def test_what_a_person_found_is_printed_beside_its_own_month_and_no_other():
    units = {"xx:1": _unit("01001", {"2025-07": 300, "2026-01": 300}), "xx:2": _unit("01003", {"2025-07": 300, "2026-01": 300})}
    july = [("0100101", "01001", "2025-07", 600), ("0100301", "01003", "2025-07", 600)]
    entry = {"about": "2025-07", "notes": {"xx:1": "Known."}, "not_compared": {"xx:2": "An error."}}
    fna = _fna(*july)
    got = _check(units, fna, **entry)
    assert got["xx:1"]["note"] == "Known." and got["xx:2"] == {"why": "An error.", "doubted": True}
    assert out_of_date("xx", {"fna_county": entry}, fna) is None
    later = _fna(*july, ("0199001", None, "2026-01", 40), ("0100101", "01001", "2026-01", 300), ("0100301", "01003", "2026-01", 300))
    got = _check(units, later, **entry)
    assert got["xx:1"]["note"] is None and got["xx:2"]["text"] == "the same"
    assert "[xx]" in out_of_date("xx", {"fna_county": entry}, later) and "January 2026" in out_of_date("xx", {"fna_county": entry}, later)


def test_entries_that_do_not_fit_stop_the_build(monkeypatch):
    units = {"xx:1": _unit("01001", {"2025-07": 300})}
    for entry in ({"about": "2025-07", "notes": {"xx:gone": "x"}}, {"notes": {"xx:1": "x"}}, {"nones": "x"}):
        with pytest.raises(FnaCountyError, match=r"\[xx\]"):
            _check(units, _fna(), **entry)
    # A month without the state at all stops nothing: its newest month is the one before.
    FnaCounties(pl.DataFrame([("0199001", "01", None, "2025-07", "persons", 40), ("0500101", "05", "05001", "2026-01", "persons", 9)], schema=SCHEMA, orient="row"))
    monkeypatch.setattr(fna_county, "UNIT_ROWS", {"xx:tribe": ("0177701",)})
    with pytest.raises(FnaCountyError, match="0177701"):
        _fna()


def test_a_state_fna_gives_no_county_figures_for_says_so():
    units = {"xx:1": _unit("01001", {"2025-07": 300})}
    assert _check(units, _fna())["xx:1"]["why"] == "FNA's county file gives only statewide figures for Alabama, so the check is on the state's total."
    checks = _check(units, _fna())
    assert state_summary(checks, {"xx:1": "One"}, WORDS, "Alabama")["text"] == "FNA's county file gives only statewide figures for Alabama."
    assert _check(units, _fna(), none="A reason.")["xx:1"] == {"why": "A reason."}
    # A reason about one month holds for that month alone.
    july = _fna(("0100101", "01001", "2025-07", 300))
    assert _check(units, july, none="A reason.", about="2025-07")["xx:1"] == {"why": "A reason."}
    assert _check(units, july, none="A reason.", about="2025-01")["xx:1"]["fna_value"] == 300
    # A later file that leaves the state out does not bring the rejected month back.
    without = _fna(("0100101", "01001", "2025-07", 300), ("0500101", "05001", "2026-01", 9))
    assert without.months[0] == "2026-01" and _check(units, without, none="A reason.", about="2025-07")["xx:1"] == {"why": "A reason."}


@pytest.mark.parametrize("state, fna, said", [
    (400, 400, "the same"), (440, 400, "+10.0%"), (360, 400, "−10.0%"), (100001, 100000, "+1 person"),
    (199, 198, "+1 person"), (150, 199, "−49 people"), (190, 200, "−5.0%"),
])
def test_a_difference_is_in_people_where_a_percent_would_mislead(state, fna, said):
    assert difference(state, fna) == said


def test_the_states_sentence_counts_and_names_its_rows():
    fig = lambda a, b, m="2025-07": {"month": m, "value": a, "fna_value": b}  # noqa: E731
    checks = {"a": fig(1000, 1000), "b": fig(1040, 1000), "c": fig(1300, 1000), "d": fig(1050, 1000), "tiny": fig(10, 100), "e": {"why": "x", "doubted": True}}
    names = {k: k.upper() for k in checks}
    got = state_summary(checks, names, WORDS, "Alabama")
    # Differences of 0, 4, 30 and 5 percent: a middle of 4.5, and three within 5.
    assert "In July 2025, its latest usable month here, the typical county's count was 4.5 percent from FNA's, and 3 of 4 compared with at least 200 people were within 5 percent." in got["text"]
    assert "The widest gap is in C (30 percent). FNA's own figure appears to be wrong for E." in got["text"]
    assert got["strong"] == ["4.5 percent", "3 of 4"] and [x["source_unit_id"] for x in got["links"]] == ["c", "e"]
    exact = state_summary({"a": fig(1000, 1000), "b": fig(500, 500, "2024-07")}, names, WORDS, "Alabama")
    assert "each (July 2024 or July 2025), the typical county's count was the same as FNA's, and all 2 compared" in exact["text"]
    assert exact["strong"] == ["the same", "all 2"]


def test_the_build_says_which_notes_are_about_an_earlier_month_and_needs_the_file(tmp_path, monkeypatch, capsys):
    import test_site_data as sd

    from snap_panel.site.commands import load_inputs
    from snap_panel.site.data import Inputs, SiteDataError
    monkeypatch.setattr(fna_county, "UNIT_ROWS", {})
    monkeypatch.setattr(sd, "NOTES", {**sd.NOTES, "xa": {**sd.NOTES["xa"], "fna_county": {"about": "2025-01"}}})
    frame = pl.DataFrame([("0100101", "01", "01001", "2025-07", "persons", 100)], schema=SCHEMA, orient="row")
    plain = sd._inputs
    monkeypatch.setattr(sd, "_inputs", lambda: Inputs(**{**plain(notes=sd.NOTES).__dict__, "fna_county": frame}))
    sd._link_build(tmp_path, monkeypatch)
    out = capsys.readouterr().out
    assert out.count("fna_county is about January 2025 and FNA's county file now has July 2025") == 1 and "[xa]" in out
    with pytest.raises(SiteDataError, match="parse fns-county"):
        load_inputs(tmp_path, tmp_path)


# --- the real file -----------------------------------------------------------------------------


def _rows(real_site, rel):
    return real_site[f"units/{rel}.json"]["page"]["screen"]["check"]


@real
@pytest.mark.parametrize("rel, month, fna", [
    # Read by eye in "JUL 2025.xlsx", sheet Page, or for Virginia "Jan 2025.xlsx".
    ("il/010", "July 2025", 14745),  # 1700101 IL EBT ADAMS
    ("mn/74", "July 2025", 5968),  # 2714701 MN Prairie County Alliance
    ("fl/12086", "July 2025", 532265),  # 1202501 FL EBT DADE CO DFS
    ("sd/46102", "July 2025", 5838),  # 4611301 SD EBT SHANNON CO FS CSHR
    ("co/08001", "July 2025", 67692),  # 0812701 CO EBT ADAMS CO DSS
    ("va/013", "January 2025", 9137),  # 5101308 VA EBT ARLINGTON CO DPW, without 5101312 Alleghany's 2324
])
def test_the_fna_figure_beside_a_real_row(real_site, rel, month, fna):
    row = _rows(real_site, rel)["rows"][0]
    assert (row["label"].split(", ")[-1], row["fna_value"]) == (month, fna)


@real
def test_every_illinois_office_is_fnas_own_figure(real_site):
    # FNA's rows are the state's offices, so a wrong code in crosswalk/fna_rows.py shows as a difference.
    offices = [u for u in UNIT_ROWS if u.startswith("il:")]
    assert len(offices) == 54
    for u in offices:
        assert _rows(real_site, u.replace(":", "/"))["rows"][0]["difference"] == "the same", u


@real
def test_the_real_file_and_the_notes_are_about_the_same_month(real_site):
    import yaml

    from snap_panel.paths import REPO_ROOT
    fna = FnaCounties(pl.read_parquet(INTERIM_DIR / "fns_county_biannual.parquet"))
    notes = yaml.safe_load((REPO_ROOT / "docs/site/state-notes.yaml").read_text(encoding="utf-8"))
    late = [out_of_date(st, n, fna) for st, n in notes.items()]
    if any(late):
        pytest.skip("FNA has published a later month; the build says which notes to look at again")
    for st, uid in (("md", "24005"), ("in", "18101"), ("la", "cameron"), ("mi", "26065"), ("fl", "12043"), ("sd", "46015")):
        assert _rows(real_site, f"{st}/{uid}")["note"], uid
    # Cass's and Kalkaska's July 2025 counts are null in the parser (DEFECT_CELLS), so the pages give January 2025.
    for uid in ("26027", "26079"):
        assert _rows(real_site, f"mi/{uid}")["rows"][0]["label"].endswith("January 2025"), uid
