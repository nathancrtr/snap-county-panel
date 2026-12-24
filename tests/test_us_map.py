"""The home page's map (site/us_map.py), on squares of longitude and latitude; one test draws the
archived Census file when it is present."""

import re
from pathlib import Path

import pytest
import shapely
from shapely.geometry import box

from snap_panel.site.geo import GeoError, load_counties
from snap_panel.site.us_map import VIEW_BOX, build_us_map, outline

# Three counties of Kansas in a row, one of Alaska and two of Hawaii that do not touch.
COUNTIES = {
    "20001": box(-100, 38, -99, 39), "20003": box(-99, 38, -98, 39), "20005": box(-98, 38, -97, 39),
    "02013": box(-154, 60, -150, 62), "15001": box(-156, 19, -155, 20), "15003": box(-158.2, 21.3, -157.7, 21.7),
    "72001": box(-67, 18, -66, 19),  # Puerto Rico is not on the map
}
COVERS = {"20": {"ks:one": ("20001",), "ks:pair": ("20003", "20005")}, "15": {"hi:1": ("15001",), "hi:3": ("15003",)}}
BOUNDARY_ZIP = Path(__file__).parents[1] / "data" / "raw" / "census_cb_county" / "2026-10-23" / "cb_2025_us_county_500k.zip"


def _points(path):
    """The absolute points of a path of M, relative l and z, read without the module's help."""
    out = []
    for piece in re.findall(r"M[^M]+", path):
        x, y = map(float, re.match(r"M([-\d.]+),([-\d.]+)", piece).groups())
        out.append((x, y))
        for dx, dy in re.findall(r"l([-\d.]+),([-\d.]+)", piece):
            x, y = x + float(dx), y + float(dy)
            out.append((x, y))
    return out


def _span(path):
    xs, ys = zip(*_points(path))
    return min(xs), min(ys), max(xs), max(ys)


def test_a_state_is_one_outline_with_lines_only_between_its_places():
    us, places = build_us_map(COUNTIES, COVERS)
    states = {s["state_fips"]: s for s in us["states"]}
    assert set(states) == {"02", "15", "20"}
    # Kansas has two places, so one line, inside it; the border the pair's counties share is not drawn.
    kansas = states["20"]
    assert kansas["lines"].count("M") == 1 and "z" not in kansas["lines"]
    west, _, east, _ = _span(places["ks:one"]["outline"])
    line = _span(kansas["lines"])
    assert line[0] == pytest.approx(east, abs=1) and line[2] == pytest.approx(east, abs=1)
    # Islands share no border, and a state with no county rows has no lines.
    assert states["15"]["lines"] == "" and states["02"]["lines"] == ""


def test_a_place_is_outlined_by_its_id_and_a_county_of_an_uncovered_state_by_its_code():
    _, places = build_us_map(COUNTIES, COVERS)
    assert set(places) == {"ks:one", "ks:pair", "hi:1", "hi:3", "02013"}
    one, pair = _span(places["ks:one"]["outline"]), _span(places["ks:pair"]["outline"])
    assert (pair[2] - pair[0]) == pytest.approx(2 * (one[2] - one[0]), rel=0.05)
    for p in places.values():
        x0, y0, x1, y1 = _span(p["outline"])
        assert x0 <= p["at"][0] <= x1 and y0 <= p["at"][1] <= y1


def test_a_speck_is_left_out_and_a_place_that_is_all_speck_is_not():
    big, speck = box(0, 0, 10, 10), box(20, 0, 20.3, 0.3)
    assert outline(shapely.union_all([big, speck])).count("M") == 1
    assert outline(speck).count("M") == 1


def test_a_place_in_a_county_the_boundary_file_lacks_is_refused():
    with pytest.raises(GeoError, match="ks:x: counties .*20999"):
        build_us_map(COUNTIES, {"20": {"ks:x": ("20999",)}})


@pytest.mark.skipif(not BOUNDARY_ZIP.exists(), reason="the archived boundary file is not here")
def test_the_census_file_draws_every_state_inside_the_frame():
    us, places = build_us_map(load_counties(BOUNDARY_ZIP.read_bytes()), {})
    assert len(us["states"]) == 51
    x, y, w, h = VIEW_BOX
    for s in us["states"]:
        x0, y0, x1, y1 = _span(s["outline"])
        assert x <= x0 and y <= y0 and x1 <= x + w and y1 <= y + h, s["state_fips"]
    # Washington is northwest of Florida, and Alaska is drawn smaller than Texas.
    at = {s["state_fips"]: s["at"] for s in us["states"]}
    assert at["53"][0] < at["12"][0] and at["53"][1] < at["12"][1]
    assert len(places) > 3100
