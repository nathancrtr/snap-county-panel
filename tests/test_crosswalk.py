"""The state crosswalks against a Census county list that is not the one they were written for.

Each crosswalk names its counties in code and takes their FIPS codes from the archived Census file.
A parser would carry a county left out of that file, or one too many, into every row it writes, so
each refuses the list first. The names a state prints are tested beside its parser."""

import csv
from pathlib import Path

import pytest

from snap_panel.crosswalk import al, az, ca, counties, fl, hi, ia, il, in_, la, mi, pa, tx
from snap_panel.parse import me

CENSUS = Path(__file__).parent / "fixtures" / "census"


def _lines(state: str) -> list[str]:
    return (CENSUS / f"national_county2020_{state}.txt").read_text(encoding="utf-8").splitlines(True)


def _names(state: str) -> dict[str, str]:
    """Three-digit code -> name without " County", from the whole fixture, as a state's own file would print them."""
    return {r["COUNTYFP"]: r["COUNTYNAME"].removesuffix(" County") for r in csv.DictReader(_lines(state), delimiter="|")}


BUILD = {
    "al": al.build_al_crosswalk, "az": az.build_az_crosswalk, "ca": ca.build_ca_crosswalk, "hi": hi.build_hi_crosswalk,
    "il": il.check_crosswalk, "in": in_.in_counties, "la": la.check_against_census, "me": me._counties, "mi": mi.build_mi_crosswalk, "tx": tx.build_tx_crosswalk,
    "fl": lambda path: fl.build_fl_crosswalk(dict(enumerate(_names("fl").values(), start=1)), path),
    "ia": lambda path: ia.build_ia_crosswalk({"19" + c: n for c, n in _names("ia").items()}, path),
    "pa": lambda path: pa.build_pa_crosswalk({f"{i:02d}": row for i, row in enumerate(_names("pa").items(), start=1)}, path),
}

# The first county of each list left out, and one more than the list has.
SHORT = {
    "al": "lists 66 Alabama counties, expected 67", "az": "lists 14 Arizona counties, expected 15", "ca": r"codes 01-58: missing \['01'\], extra \[\]",
    "fl": "'Alachua' is not a Florida county", "hi": r"Hawaii Branch: \['Hawaii'\] not a Hawaii county name", "ia": "lists 98 Iowa counties, expected 99",
    "il": "lists 101 Illinois counties, expected 102", "in": "lists 91 Indiana counties, expected 92", "la": r"disagrees .*\[\('22001', 'Acadia'\)\]",
    "me": "lists 15 Maine counties, expected 16", "mi": "lists 82 Michigan counties, expected 83", "pa": "lists 66 Pennsylvania counties, expected 67", "tx": "lists 253 Texas counties, expected 254",
}
LONG = {
    "al": "lists 68 Alabama", "az": "lists 16 Arizona", "ca": r"missing \[\], extra \['499'\]", "fl": r"does not cover the Census counties: missing \['12997'\]",
    "hi": "Hawaii counties and branch members differ", "ia": "lists 100 Iowa", "il": "lists 103 Illinois", "in": "lists 93 Indiana",
    "la": r"disagrees .*\[\('22997', 'Nowhere'\)\]", "me": "lists 17 Maine", "mi": "lists 84 Michigan", "pa": "lists 68 Pennsylvania", "tx": "lists 255 Texas",
}


@pytest.mark.parametrize("state", sorted(BUILD))
def test_a_census_list_one_county_short_or_long_is_refused(state, tmp_path):
    path = tmp_path / "counties.txt"
    header, first, *rest = _lines(state)
    path.write_text("".join([header, first, *rest]), encoding="utf-8")
    BUILD[state](path)
    path.write_text("".join([header, *rest]), encoding="utf-8")
    with pytest.raises(ValueError, match=SHORT[state]):
        BUILD[state](path)
    postal, fips, *_ = first.split("|")
    path.write_text("".join([header, first, *rest, f"{postal}|{fips}|997|0|Nowhere|H1|A\n"]), encoding="utf-8")
    with pytest.raises(ValueError, match=LONG[state]):
        BUILD[state](path)


@pytest.mark.parametrize("state, old, new, match", [
    ("az", "|Apache County|", "|Apachee County|", "Apache: not an Arizona county in the Census file"),
    ("ca", "|06|001|", "|06|002|", "county Alameda has even FIPS 06002"),  # 002 would otherwise pass for code 01
    ("il", "|17|001|", "|17|002|", "office 010: Adams is 17002 in Census 2020, not 17001"),
    ("il", "|17|031|", "|17|032|", "Cook is 17032 in Census 2020"),
    ("in", "|LaPorte County|", "|La Porte County|", "alias 'Laporte' -> 'LaPorte': no such Indiana county"),
])
def test_a_census_list_with_another_name_or_code_is_refused(state, old, new, match, tmp_path):
    text = "".join(_lines(state))
    assert text.count(old) == 1
    path = tmp_path / "counties.txt"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError, match=match):
        BUILD[state](path)


def test_texas_refuses_two_counties_the_dashboard_would_print_alike(tmp_path):
    # The dashboard's names are matched on their letters alone, and "De Witt" and "DeWitt" have the same ones.
    text = "".join(_lines("tx"))
    assert text.count("|Anderson County|") == 1 and "|DeWitt County|" in text
    path = tmp_path / "counties.txt"
    path.write_text(text.replace("|Anderson County|", "|De Witt County|"), encoding="utf-8")
    with pytest.raises(tx.CrosswalkError, match="two Texas counties share a name key"):
        tx.build_tx_crosswalk(path)


def test_a_file_that_is_not_the_census_list_is_refused(tmp_path):
    path = tmp_path / "counties.txt"
    path.write_text("".join(_lines("az")).replace("COUNTYFP|COUNTYNS", "COUNTYNS|COUNTYFP", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="unexpected header"):
        counties.load_counties(path)


@pytest.mark.parametrize("fips", ["06001", "US-06002", "US-06117", "US-41001", "US-0600A"])
def test_california_refuses_a_dashboard_code_that_is_not_one_of_its_counties(fips):
    assert ca.code_for_dashboard_fips("US-06001") == "01" and ca.code_for_dashboard_fips("US-06115") == "58"  # Alameda and Yuba
    with pytest.raises(ca.CrosswalkError, match="not a California"):
        ca.code_for_dashboard_fips(fips)
