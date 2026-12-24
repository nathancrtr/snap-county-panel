"""The site's within-state map geometry (site/geo.py), on unit squares, so no
shapefile is needed; one test reads the archived Census file when present."""

import json
from pathlib import Path

import pytest
import shapely
from shapely.geometry import box, shape

from snap_panel.crosswalk import il
from snap_panel.crosswalk.members import unit_members
from snap_panel.site.data import SiteDataError, check_geo
from snap_panel.site.geo import GeoError, Unit, build_state_geo, feature_properties, load_counties, to_topojson, unit_features

# Four counties of a made-up state 99, side by side, areas 1, 2, 3 and 4.
COUNTIES = {
    "99001": box(0, 0, 1, 1),
    "99003": box(1, 0, 3, 1),
    "99005": box(3, 0, 6, 1),
    "99007": box(6, 0, 10, 1),
    "98001": box(0, 5, 1, 6),  # another state's county, never drawn for 99
}
BOUNDARY_ZIP = Path(__file__).parents[1] / "data" / "raw" / "census_cb_county" / "2026-10-23" / "cb_2025_us_county_500k.zip"


def _by_units(geo):
    return {tuple(f["properties"]["units"]): f for f in geo.features}


def _decode(text: str, name: str) -> list[tuple[dict, shapely.Geometry]]:
    """A TopoJSON decoder written from the specification (quantized arcs are delta-encoded,
    a negative index is the reversed arc ~i), so the test does not read the file back
    through the package that wrote it."""
    topo = json.loads(text)
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def ring(idx):
        out = []
        for i in idx:
            pts = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(pts if not out else pts[1:])
        return out

    def polygon(rings):
        # d3 draws on the sphere and needs an exterior clockwise and a hole anticlockwise;
        # shapely accepts either, so the winding is checked here.
        ext, holes = shapely.LinearRing(ring(rings[0])), [shapely.LinearRing(ring(r)) for r in rings[1:]]
        assert not ext.is_ccw and all(h.is_ccw for h in holes), "a ring wound against d3's convention"
        return shapely.Polygon(ext, holes)

    out = []
    for g in topo["objects"][name]["geometries"]:
        geom = polygon(g["arcs"]) if g["type"] == "Polygon" else shapely.MultiPolygon([polygon(p) for p in g["arcs"]])
        out.append((g["properties"], geom))
    return out


def test_single_county_unit_keeps_its_polygon():
    geo = unit_features("99", COUNTIES, [Unit("xx:a", "A County", "99003")], {})
    (f,) = geo.features
    assert shape(f["geometry"]).equals(box(1, 0, 3, 1))
    assert f["properties"] == {"units": ["xx:a"], "name": "A County", "county_fips": "99003", "member_county_fips": [],
                               "combined": False}
    assert geo.off_map == [] and geo.shared_counties == []
    assert geo.uncovered_counties == ["99001", "99005", "99007"]


def test_two_member_unit_is_the_union_of_its_members():
    geo = unit_features("99", COUNTIES, [Unit("xx:ab", "AB office", None)], {"xx:ab": ("99001", "99003")})
    (f,) = geo.features
    g = shape(f["geometry"])
    assert g.area == pytest.approx(1 + 2)
    assert g.geom_type == "Polygon"  # adjacent squares dissolve into one ring
    assert f["properties"]["member_county_fips"] == ["99001", "99003"]
    assert f["properties"]["county_fips"] is None
    assert geo.dissolved == 1


def test_a_unit_listed_twice_is_refused():
    a, b = Unit("xx:a", "A County", "99003"), Unit("xx:b", "B County", "99001")
    assert len(unit_features("99", COUNTIES, [a, b], {}).features) == 2
    with pytest.raises(GeoError, match="unit xx:a listed twice"):
        unit_features("99", COUNTIES, [a, b, a], {})


def test_a_unit_that_is_not_a_place_goes_to_the_sidecar_list():
    units = [Unit("xx:a", "A", "99001"), Unit("xx:state", "State Total", None), Unit("xx:unassigned", "Unassigned", None)]
    geo = unit_features("99", COUNTIES, units, {})
    assert [f["properties"]["units"] for f in geo.features] == [["xx:a"]]
    assert geo.off_map == [{"source_unit_id": "xx:state", "name": "State Total"},
                           {"source_unit_id": "xx:unassigned", "name": "Unassigned"}]


def test_units_sharing_a_county_are_one_combined_feature():
    # Illinois's two shapes: Aurora serves Kane (99001) and Kendall (99003),
    # Elgin serves Kane alone; East Alton serves Madison (99005) and Bond
    # (99007), Granite City serves Madison alone. Each pair is one feature
    # over both counties (decided 2026-10-23), and a unit sharing nothing
    # (xx:solo) is untouched.
    units = [Unit("il:053", "Aurora", None), Unit("il:114", "Elgin", "99001"),
             Unit("il:065", "Granite City", "99005"), Unit("il:115", "East Alton", None), Unit("xx:solo", "Solo", "98001")]
    members = {"il:053": ("99001", "99003"), "il:115": ("99005", "99007")}
    geo = unit_features("99", {**COUNTIES, "99009": box(10, 0, 11, 1)}, units[:4], members)
    feats = _by_units(geo)
    # The fifth unit's county is in state 98, which the check refuses.
    with pytest.raises(GeoError, match="98001 is not in state 99"):
        unit_features("99", {**COUNTIES, "99009": box(10, 0, 11, 1)}, units, members)
    assert sorted(feats) == [("il:053", "il:114"), ("il:065", "il:115")]
    assert geo.shared_counties == ["99001", "99005"]

    kane = feats[("il:053", "il:114")]
    assert kane["properties"]["combined"] is True and kane["properties"]["county_fips"] is None
    assert kane["properties"]["member_county_fips"] == ["99001", "99003"]
    assert kane["properties"]["name"] == "Aurora / Elgin"
    assert shape(kane["geometry"]).area == pytest.approx(1 + 2)  # Kane and Kendall, drawn once
    madison = feats[("il:065", "il:115")]
    assert madison["properties"]["combined"] is True
    assert madison["properties"]["member_county_fips"] == ["99005", "99007"]
    assert shape(madison["geometry"]).area == pytest.approx(3 + 4)  # Madison and Bond
    assert geo.dissolved == 2
    assert geo.uncovered_counties == ["99009"]

    # A unit that shares no county is not combined with anything.
    geo2 = unit_features("99", COUNTIES, [units[1], Unit("xx:b", "B", "99003")], {})
    assert all(not f["properties"]["combined"] for f in geo2.features) and len(geo2.features) == 2


def test_the_page_file_is_a_topology_that_decodes_to_the_features(tmp_path):
    # Two single-county units and one of two members: three features, the borders between
    # neighbors stored once, each feature's properties and polygon as unit_features made them.
    units = [Unit("xx:a", "A", "99001"), Unit("xx:b", "B", "99005"), Unit("xx:cd", "CD", None), Unit("xx:state", "Total", None)]
    (tmp_path / "xx.geojson").write_text("{}")  # an earlier build's file
    geo = build_state_geo("xx", "99", counties_geom=COUNTIES, units=units, members={"xx:cd": ("99003", "99007")},
                          out_dir=tmp_path, boundary={"source_id": "census_cb_county", "path": "p", "sha256": "s"})
    text = (tmp_path / "xx.topojson").read_text()
    assert not (tmp_path / "xx.geojson").exists()
    decoded = _decode(text, "xx")
    assert [p for p, _ in decoded] == [f["properties"] for f in geo.features] == feature_properties(text, "xx")
    for (_, g), f in zip(decoded, geo.features):
        assert g.is_valid
        assert g.symmetric_difference(shape(f["geometry"])).area < 1e-4
    # A (x 0 to 1) and CD (1 to 3, and 6 to 10) share the edge at x = 1: one arc, used by both.
    topo = json.loads(text)
    used = [abs(i if i >= 0 else ~i) for g in topo["objects"]["xx"]["geometries"]
            for rings in ([g["arcs"]] if g["type"] == "Polygon" else g["arcs"]) for r in rings for i in r]
    assert any(used.count(i) == 2 for i in set(used)), "no arc is shared between neighbors"
    assert to_topojson(geo.features, "xx") == text  # deterministic
    sidecar = json.loads((tmp_path / "xx.json").read_text())
    assert sidecar["off_map"] == [{"source_unit_id": "xx:state", "name": "Total"}]


def test_check_geo_reads_the_features_properties():
    doc = {"units": [{"source_unit_id": "xx:a", "is_place": True}, {"source_unit_id": "xx:z", "is_place": False}],
           "off_map": [{"source_unit_id": "xx:z"}]}
    check_geo("xx", doc, [{"units": ["xx:a"]}], {"off_map": [{"source_unit_id": "xx:z"}, {"source_unit_id": "xx:state"}]})
    with pytest.raises(SiteDataError, match="xx:a"):
        check_geo("xx", doc, [{"units": ["xx:b"]}], None)


def test_a_member_county_absent_from_the_geometry_raises():
    with pytest.raises(GeoError, match="99009"):
        unit_features("99", COUNTIES, [Unit("xx:ab", "AB", None)], {"xx:ab": ("99001", "99009")})


@pytest.mark.skipif(not BOUNDARY_ZIP.exists(), reason="archived Census county boundary file not present")
def test_illinois_features_cover_every_county_exactly_once():
    counties = {f: g for f, g in load_counties(BOUNDARY_ZIP.read_bytes()).items() if f.startswith(il.STATE_FIPS)}
    assert len(counties) == il.N_COUNTIES
    units = [Unit(f"il:{n}", o.names[0], o.county_fips) for n, o in il.OFFICES.items()]
    units += [Unit("il:cook", "Cook County", il.COOK_FIPS), Unit("il:specialty", "Specialty Offices", None), Unit("il:state", "Total State", None)]
    geo = unit_features(il.STATE_FIPS, counties, units, unit_members())

    drawn = [c for f in geo.features for c in (f["properties"]["member_county_fips"] or [f["properties"]["county_fips"]])]
    assert sorted(drawn) == sorted(counties)
    assert geo.shared_counties == ["17089", "17119"]  # Kane and Madison
    combined = [f["properties"] for f in geo.features if f["properties"]["combined"]]
    assert sorted(tuple(p["units"]) for p in combined) == [("il:053", "il:114"), ("il:065", "il:115")]
    assert sorted(combined[0]["member_county_fips"] + combined[1]["member_county_fips"]) == ["17005", "17089", "17093", "17119"]
    assert len(geo.features) == 52  # 54 place units, two pairs combined
    assert [r["source_unit_id"] for r in geo.off_map] == ["il:specialty", "il:state"]
    # No county drawn twice: the features' areas add up to the state's.
    assert sum(shape(f["geometry"]).area for f in geo.features) == pytest.approx(sum(g.area for g in counties.values()), rel=1e-9)

    # The page's TopoJSON keeps both combined features, their properties and their shapes:
    # each decoded polygon is valid and within a hundred-thousandth of its area of the
    # GeoJSON feature's (the quantization grid), and the 52 still tile the state.
    decoded = _decode(to_topojson(geo.features, "il"), "il")
    assert [p for p, _ in decoded] == [f["properties"] for f in geo.features]
    for (p, g), f in zip(decoded, geo.features):
        orig = shape(f["geometry"])
        assert g.is_valid, p["units"]
        assert g.symmetric_difference(orig).area / orig.area < 1e-4, p["units"]
    assert sorted(tuple(p["units"]) for p, _ in decoded if p["combined"]) == [("il:053", "il:114"), ("il:065", "il:115")]
    assert sum(g.area for _, g in decoded) == pytest.approx(sum(g.area for g in counties.values()), rel=1e-5)


@pytest.mark.skipif(not BOUNDARY_ZIP.exists(), reason="archived Census county boundary file not present")
@pytest.mark.parametrize("state_fips", ["08", "47"])
def test_every_ring_keeps_d3s_winding(state_fips):
    # Colorado and Tennessee are where the topojson package first wrote rings backwards,
    # which filled the whole map; _decode refuses a ring wound the wrong way.
    counties = {f: g for f, g in load_counties(BOUNDARY_ZIP.read_bytes()).items() if f.startswith(state_fips)}
    geo = unit_features(state_fips, counties, [Unit(f"xx:{f}", None, f) for f in sorted(counties)], {})
    decoded = _decode(to_topojson(geo.features, "xx"), "xx")
    assert len(decoded) == len(counties)


@pytest.mark.skipif(not BOUNDARY_ZIP.exists(), reason="archived Census county boundary file not present")
def test_hawaii_draws_the_maui_branch_merged_and_only_the_main_islands():
    from snap_panel.crosswalk.hi import MAUI_BRANCH_UNIT

    counties = {f: g for f, g in load_counties(BOUNDARY_ZIP.read_bytes()).items() if f.startswith("15")}
    assert counties["15003"].bounds[0] < -178  # Honolulu County reaches past 178 W in the Census file
    units = [Unit("hi:15001", "Hawaii Branch", "15001"), Unit("hi:15003", "Oahu Branch", "15003"),
             Unit("hi:15007", "Kauai Branch", "15007"), Unit(MAUI_BRANCH_UNIT, "Maui Branch", None), Unit("hi:state", "STATE", None)]
    geo = unit_features("15", counties, units, unit_members())
    by = _by_units(geo)
    maui = by[(MAUI_BRANCH_UNIT,)]["properties"]
    assert maui["member_county_fips"] == ["15005", "15009"] and maui["county_fips"] is None and geo.dissolved == 1
    assert shape(by[(MAUI_BRANCH_UNIT,)]["geometry"]).contains(counties["15005"])  # Kalawao is inside the branch's area
    assert geo.off_map == [{"source_unit_id": "hi:state", "name": "STATE"}] and geo.uncovered_counties == []
    # The map stops at 161 W, so Oahu is Honolulu County's largest polygon, whole.
    assert min(shape(f["geometry"]).bounds[0] for f in geo.features) >= -161
    oahu = shape(by[("hi:15003",)]["geometry"])
    assert max(p.area for p in counties["15003"].geoms) == pytest.approx(max(p.area for p in getattr(oahu, "geoms", [oahu])))
    assert len(_decode(to_topojson(geo.features, "hi"), "hi")) == 4


def test_a_unit_with_two_county_codes_is_refused():
    # M18: panel_units raises on a unit the panel gives two county codes.
    import polars as pl

    from snap_panel.site.geo import panel_units

    panel = pl.DataFrame({"source_id": ["xa", "xa", "xa"], "source_unit_id": ["xa:1", "xa:1", "xa:2"],
                          "county_fips": ["99001", "99003", "99005"], "measure": ["persons", "persons", "households"]})
    with pytest.raises(GeoError, match="more than one county_fips.*xa:1"):
        panel_units(panel, "xa", None)
    assert [u.unit_id for u in panel_units(panel.filter(pl.col("county_fips") != "99003"), "xa", None)] == ["xa:1", "xa:2"]


def test_a_unit_with_no_page_measure_is_not_a_map_unit():
    # Florida's code 99 has applications and nothing else: the map's files neither draw nor list it.
    import polars as pl

    from snap_panel.site.geo import panel_units

    panel = pl.DataFrame({"source_id": ["xa", "xa", "xa"], "source_unit_id": ["xa:1", "xa:1", "xa:99"],
                          "county_fips": ["99001", "99001", None], "measure": ["persons", "applications", "applications"]})
    assert [u.unit_id for u in panel_units(panel, "xa", None)] == ["xa:1"]
