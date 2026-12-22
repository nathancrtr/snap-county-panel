"""The Census file of cities (crosswalk/cities.py), on rows cut from the archived file.

Read by eye in sub-est2025.csv: Detroit 649,095, all in Wayne County (26163), which has
1,769,038. Kansas City, Missouri 521,220: Jackson 320,794, Clay 144,263, Platte 56,064, Cass 99.
Philadelphia is all of its county, 1,574,281, and Salem city, Virginia, all of its own, 25,816.
"""

import json
from pathlib import Path

import pytest

from snap_panel.crosswalk.cities import CityFileError, bare_name, parse_cities

FIX = Path(__file__).parent / "fixtures" / "census" / "sub-est2025_cities.csv"
DATA = FIX.read_bytes()


def _by_name(min_population=25000, data=DATA):
    return {(c.name, c.state_fips): c for c in parse_cities(data, min_population)}


def test_the_fixture_names_its_archived_file():
    meta = json.loads(FIX.with_suffix(".json").read_text())
    assert meta["from_archive"] == "data/raw/census_popest_city/2026-12-22/sub-est2025.csv"


def test_a_city_has_its_counties_and_the_people_in_each():
    c = _by_name()
    assert c["Detroit", "26"].parts == (("26163", 649095),) and c["Detroit", "26"].whole_county is None
    kc = c["Kansas City", "29"]
    assert kc.population == 521220
    assert kc.parts == (("29095", 320794), ("29047", 144263), ("29165", 56064), ("29037", 99))


def test_a_city_that_is_its_whole_county_says_so():
    c = _by_name()
    assert c["Philadelphia", "42"].whole_county == "42101"
    assert c["Salem", "51"].whole_county == "51775" and c["Carson City", "32"].whole_county == "32510"
    # Nashville's balance leaves out the small cities of Davidson County.
    assert c["Nashville-Davidson", "47"].whole_county is None


def test_a_town_is_read_where_towns_govern_and_once_where_it_is_the_city_again():
    names = [(c.name, c.state_fips) for c in parse_cities(DATA, 25000)]
    assert ("Brookline", "25") in names  # a Massachusetts town of 63,414
    assert ("Aurora", "17") not in names  # an Illinois township of 127,446
    # Portland, Maine, Detroit and Hartford are each printed as a city and again as a town; the
    # town of Hempstead shares its name and county with the village in it.
    assert len(names) == len(set(names))
    assert _by_name()["Hempstead", "36"].population == 59819


def test_the_floor_is_the_one_asked_for():
    assert ("Hamtramck", "26") in _by_name(27261) and ("Hamtramck", "26") not in _by_name(27262)


@pytest.mark.parametrize("printed, name", [
    ("Detroit city", "Detroit"), ("Kansas City city", "Kansas City"), ("Carson City", "Carson City"),
    ("Nashville-Davidson metropolitan government (balance)", "Nashville-Davidson"), ("Hempstead village", "Hempstead"),
    ("Juneau city and borough", "Juneau"), ("Village of Clarkston city", "Village of Clarkston"), ("Urban Honolulu CDP", "Urban Honolulu CDP"),
])
def test_the_census_word_for_a_kind_of_place_is_not_its_name(printed, name):
    assert bare_name(printed) == name


def test_a_file_that_does_not_add_up_or_has_moved_is_refused():
    text = DATA.decode("latin-1")
    kansas_city = next(line for line in text.splitlines() if line.startswith("157,29,095"))
    with pytest.raises(CityFileError, match="Kansas City city, Missouri: its counties hold 200426 people, not 521220"):
        parse_cities(text.replace(kansas_city + "\n", "").encode("latin-1"), 25000)
    with pytest.raises(CityFileError, match="POPESTIMATE2025"):
        parse_cities(text.replace("POPESTIMATE2025", "POPESTIMATE2026").encode("latin-1"), 25000)
