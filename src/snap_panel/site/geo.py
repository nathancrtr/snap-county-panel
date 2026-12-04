"""One TopoJSON per panel state whose features are the panel's units, for the
within-state map.

A unit with a `county_fips` is that county's polygon. A unit that spans
counties (`crosswalk.members.unit_members()`: the Illinois offices, New York
City, Minnesota's joint agencies, Ohio's two combined units) is the union of
its member counties, never allocated across them. A unit that is not a place
(`county_fips` null and no members: `il:specialty`, `mi:unassigned`, the
Wisconsin tribal units other than Menominee, every `<st>:state` row ...) has
no feature; the sidecar `<st>.json` lists it so the page can say what the map
leaves out.

A county that two units both cover cannot be colored by either one's count.
Illinois has two (Kane: Aurora 053, which also serves Kendall, and Elgin 114;
Madison: Granite City 065, and East Alton 115, which also serves Bond; see
`crosswalk/il.py`). Units linked by a shared county are combined into one
map feature: the union of every county any of them covers, `units` listing
them all, `combined` true (decided 2026-10-23). Its combined count is then
the count for exactly its area, so the map can color it; the strip and the
tables keep the offices apart. No county is drawn twice.

The geometry is the Census cartographic boundary file, which is NAD83
(geographic, degrees). GeoJSON and TopoJSON assume WGS84; the two differ by a
meter or two in the lower 48, far below the 1:500,000 generalization, so the
coordinates are written as Census publishes them, not reprojected or
simplified.

The page reads TopoJSON (decided 2026-10-23): the features become
one topology whose shared borders are stored once, quantized to a grid of a
million steps across the state's extent (`QUANTIZE`; about 1.4 m in Texas,
the widest, the same order as the NAD83 offset), which took the 22 states
of October 2026 from 12.8 MB of GeoJSON to 3.5 MB. Each feature keeps its properties.
"""

from __future__ import annotations

import io
import json
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import polars as pl
import shapefile
import shapely
from shapely.geometry import mapping, shape
from shapely.geometry.base import BaseGeometry


# The TopoJSON grid: a million steps across the state's longest extent.
QUANTIZE = 1_000_000

# state FIPS -> (west, south, east, north) in degrees: the part of the state the map draws.
# Honolulu County includes the Northwestern Hawaiian Islands, specks of land reaching 1,900 km
# northwest of Kauai to longitude 178 W, with no resident population. Drawn whole they set the
# map's extent and shrink the eight main islands to a few pixels, so Hawaii's map is cut at
# 161 W (decided 2026-12-04). The cut changes only what is drawn: the Oahu Branch's count and
# population are Honolulu County's whole.
DRAWN_EXTENT = {"15": (-161.0, 18.0, -154.0, 23.0)}


class GeoError(ValueError):
    pass


@dataclass(frozen=True)
class Unit:
    unit_id: str  # source_unit_id
    name: str | None  # source_unit_name as the state prints it, when the interim table has one
    county_fips: str | None


@dataclass
class StateGeo:
    features: list[dict]
    off_map: list[dict]  # {"source_unit_id", "name"} for every unit that is not a place
    shared_counties: list[str] = field(default_factory=list)
    uncovered_counties: list[str] = field(default_factory=list)  # counties of the state no feature draws

    @property
    def dissolved(self) -> int:
        return sum(1 for f in self.features if len(f["properties"]["member_county_fips"]) > 1)


def _feature(geom: BaseGeometry, *, units: list[str], name: str | None, county_fips: str | None,
             member_county_fips: list[str], combined: bool = False) -> dict:
    return {
        "type": "Feature",
        "properties": {
            "units": units,
            "name": name,
            "county_fips": county_fips,
            "member_county_fips": member_county_fips,
            "combined": combined,
        },
        "geometry": mapping(geom),
    }


def unit_features(
    state_fips: str,
    counties_geom: dict[str, BaseGeometry],
    units: list[Unit],
    members: dict[str, tuple[str, ...]],
) -> StateGeo:
    """The state's map features and the units left off it.

    counties_geom: county FIPS -> polygon (other states' counties may be in it).
    members: `unit_members()`, source_unit_id -> member county FIPS.
    `member_county_fips` lists the counties a feature draws when there are
    several, and is empty for a single county. Units that share a county are
    one combined feature (see the module docstring). Raises GeoError on a county
    the geometry does not hold, a county outside the state, a unit listed
    twice, or a unit that has both a county and members."""
    covers: dict[str, tuple[str, ...]] = {}
    names: dict[str, str | None] = {}
    off_map: list[dict] = []
    for u in units:
        if u.unit_id in names:
            raise GeoError(f"unit {u.unit_id} listed twice")
        names[u.unit_id] = u.name
        if u.county_fips is not None and u.unit_id in members:
            raise GeoError(f"unit {u.unit_id} has county {u.county_fips} and members {members[u.unit_id]}")
        fips = (u.county_fips,) if u.county_fips is not None else members.get(u.unit_id)
        if fips is None:
            off_map.append({"source_unit_id": u.unit_id, "name": u.name})
            continue
        for f in fips:
            if not f.startswith(state_fips):
                raise GeoError(f"unit {u.unit_id}: county {f} is not in state {state_fips}")
            if f not in counties_geom:
                raise GeoError(f"unit {u.unit_id}: county {f} is not in the boundary file")
        covers[u.unit_id] = fips

    by_county: dict[str, list[str]] = defaultdict(list)
    for uid, fips in covers.items():
        for f in fips:
            by_county[f].append(uid)
    shared = sorted(f for f, uids in by_county.items() if len(uids) > 1)

    # Units linked by a shared county form one group (connected components of
    # the unit-county graph); a group is one feature drawn over every county
    # any of its units covers.
    group_of: dict[str, str] = {uid: uid for uid in covers}

    def find(uid: str) -> str:
        while group_of[uid] != uid:
            group_of[uid] = group_of[group_of[uid]]
            uid = group_of[uid]
        return uid

    for f in shared:
        first, *rest = sorted(by_county[f])
        for other in rest:
            group_of[find(other)] = find(first)
    groups: dict[str, list[str]] = defaultdict(list)
    for uid in covers:
        groups[find(uid)].append(uid)

    features = []
    for uids in groups.values():
        uids = sorted(uids)
        fips = sorted({f for u in uids for f in covers[u]})
        geom = counties_geom[fips[0]] if len(fips) == 1 else shapely.unary_union([counties_geom[f] for f in fips])
        if state_fips in DRAWN_EXTENT:
            geom = geom.intersection(shapely.box(*DRAWN_EXTENT[state_fips]))
            if geom.is_empty or geom.geom_type not in ("Polygon", "MultiPolygon"):
                raise GeoError(f"units {uids}: nothing but {geom.geom_type} left inside the drawn extent {DRAWN_EXTENT[state_fips]}")
        if len(uids) == 1:
            features.append(_feature(geom, units=uids, name=names[uids[0]], county_fips=fips[0] if len(fips) == 1 else None,
                                     member_county_fips=fips if len(fips) > 1 else []))
        else:
            features.append(_feature(geom, units=uids, name=" / ".join(str(names[u]) for u in uids), county_fips=None,
                                     member_county_fips=fips, combined=True))
    features.sort(key=lambda feat: feat["properties"]["units"][0])

    in_state = {f for f in counties_geom if f.startswith(state_fips)}
    return StateGeo(features, sorted(off_map, key=lambda r: r["source_unit_id"]), shared, sorted(in_state - set(by_county)))


def load_counties(zip_bytes: bytes) -> dict[str, BaseGeometry]:
    """County FIPS (GEOID) -> polygon, from the zipped cartographic boundary shapefile."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        stem = next(n[: -len(".shp")] for n in z.namelist() if n.endswith(".shp"))
        parts = {ext: io.BytesIO(z.read(f"{stem}.{ext}")) for ext in ("shp", "shx", "dbf")}
    reader = shapefile.Reader(shp=parts["shp"], shx=parts["shx"], dbf=parts["dbf"], encoding="utf-8")
    fields = [f[0] for f in reader.fields[1:]]
    if "GEOID" not in fields:
        raise GeoError(f"no GEOID field in {stem}: {fields}")
    out = {}
    for sr in reader.iterShapeRecords():
        geoid = sr.record["GEOID"]
        if geoid in out:
            raise GeoError(f"GEOID {geoid} appears twice in {stem}")
        out[geoid] = shape(sr.shape.__geo_interface__)
    return out


def panel_units(panel: pl.DataFrame, source_id: str, interim: pl.DataFrame | None) -> list[Unit]:
    """The source's units as the panel carries them, named from its interim table.

    The panel has no unit names; the interim table's latest-month name is taken
    where it has the column. A unit with two different county codes raises. A unit
    with no row of a page measure is left out, as `site data` leaves it out
    (`build_state`): the page has nothing to draw or list for it."""
    from snap_panel.site.data import PAGE_MEASURES

    rows = (panel.filter((pl.col("source_id") == source_id) & pl.col("measure").is_in(PAGE_MEASURES))
            .select("source_unit_id", "county_fips").unique())
    twice = rows.group_by("source_unit_id").len().filter(pl.col("len") > 1)
    if twice.height:
        raise GeoError(f"{source_id}: units with more than one county_fips: {twice['source_unit_id'].to_list()}")
    names: dict[str, str] = {}
    if interim is not None and "source_unit_name" in interim.columns:
        latest = interim.drop_nulls("source_unit_name").sort("month").group_by("source_unit_id").agg(pl.col("source_unit_name").last())
        names = dict(zip(latest["source_unit_id"], latest["source_unit_name"]))
    return [Unit(r["source_unit_id"], names.get(r["source_unit_id"]), r["county_fips"]) for r in rows.sort("source_unit_id").iter_rows(named=True)]


def _rewind(topo: dict) -> int:
    """Put every ring of a quantized topology in d3's winding, in place: an exterior ring
    clockwise and a hole anticlockwise in longitude and latitude, as the Census file has
    them. The `topojson` package writes some rings backwards (Colorado's and Tennessee's
    among them, 2026-10-23), and d3, which draws on the sphere, reads a backward exterior
    as everything outside it and fills the map. A ring is reversed by reversing its arc
    list and reading each arc the other way (~i). Returns the number of rings reversed."""
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            pts.append((x, y))
        arcs.append(pts)

    def twice_area(ring: list[int]) -> int:
        pts = [p for i in ring for p in (arcs[i] if i >= 0 else arcs[~i][::-1])]
        return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))

    flipped = 0
    for obj in topo["objects"].values():
        for g in obj["geometries"]:
            polygons = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"] if g["type"] == "MultiPolygon" else []
            for rings in polygons:
                for k, ring in enumerate(rings):
                    if (twice_area(ring) > 0) == (k == 0):  # an anticlockwise exterior or a clockwise hole
                        rings[k] = [~i for i in reversed(ring)]
                        flipped += 1
    return flipped


def to_topojson(features: list[dict], object_name: str) -> str:
    """The features as one TopoJSON topology, its single object named object_name, shared
    borders stored once as arcs, quantized to `QUANTIZE`, neither simplified nor reprojected,
    every ring wound as d3 draws it (`_rewind`). The output is deterministic for the same
    features."""
    import topojson

    fc = {"type": "FeatureCollection", "features": features}
    topo = json.loads(topojson.Topology(fc, object_name=object_name, prequantize=QUANTIZE, toposimplify=False).to_json())
    _rewind(topo)
    return json.dumps(topo, separators=(",", ":"))


def feature_properties(topojson_text: str, object_name: str) -> list[dict]:
    """Each feature's properties from a file `to_topojson` wrote, in feature order."""
    return [g["properties"] for g in json.loads(topojson_text)["objects"][object_name]["geometries"]]


def build_state_geo(
    source_id: str,
    state_fips: str,
    *,
    counties_geom: dict[str, BaseGeometry],
    units: list[Unit],
    members: dict[str, tuple[str, ...]],
    out_dir: Path,
    boundary: dict,
) -> StateGeo:
    """Write out_dir/<source_id>.topojson, one object named source_id, and the sidecar
    out_dir/<source_id>.json; remove a <source_id>.geojson an earlier build left.

    boundary: the archived boundary file's source_id, path and sha256, carried
    into the sidecar so the map's geometry can be traced to its vintage."""
    geo = unit_features(state_fips, counties_geom, units, members)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{source_id}.topojson").write_text(to_topojson(geo.features, source_id))
    (out_dir / f"{source_id}.geojson").unlink(missing_ok=True)
    sidecar = {
        "source_id": source_id,
        "state_fips": state_fips,
        "boundary": boundary,
        "off_map": geo.off_map,
        "shared_counties": geo.shared_counties,
        "uncovered_counties": geo.uncovered_counties,
    }
    (out_dir / f"{source_id}.json").write_text(json.dumps(sidecar, indent=2) + "\n")
    return geo
