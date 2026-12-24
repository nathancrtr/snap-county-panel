"""The home page's map: the country's states and every county, region and office the panel
counts, drawn as coverage and never as a level or a change (docs/site/design.md, *The home page*).

Two files, written by a full `site geo`:

- `us.json`, what the page draws at once: each state's outline and, for a state with county
  rows, the lines between them, as SVG path data in the coordinates of `view_box`. The lines are
  a picture; the states are what a reader can choose.
- `us-places.json`, the outline of every place and of every county in a state with none, by id,
  which `site data` puts in the finder's answers so the map can mark the one a reader asked for.

The projection is the one d3 calls geoAlbersUsa: three equal-area conics, with Alaska at 35
percent of its scale and Hawaii moved in under the Southwest. The county polygons are simplified
together (`shapely.coverage_simplify`), so a border two counties share stays one line, and every
other shape here is a union of them.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry.base import BaseGeometry

from snap_panel.site.geo import DRAWN_EXTENT, GeoError

WIDTH = 975
SCALE = 1300.0
CENTER = (487.5, 305.0)
# Alaska and Hawaii sit this much right of d3's place for them, so the Aleutians stay on the map.
INSET_SHIFT = 72.0
SIMPLIFY = 0.55  # in the map's own units, of which the country is about 900 wide
SPECK = 0.35  # an island of less area than this, in square units, is left out unless it is the largest piece
VIEW_BOX = (4, 4, 945, 618)
ALASKA, HAWAII = "02", "15"


def _albers(parallels: tuple[float, float], center: tuple[float, float], k: float, at: tuple[float, float]):
    """The equal-area conic on two standard parallels, centered on `center` (longitude,
    latitude), at scale k with the center drawn at `at`."""
    a, b = np.radians(parallels)
    lon0, lat0 = np.radians(center)
    n = (np.sin(a) + np.sin(b)) / 2
    c = np.cos(a) ** 2 + 2 * n * np.sin(a)
    r0 = np.sqrt(c - 2 * n * np.sin(lat0)) / n

    def project(xy: np.ndarray) -> np.ndarray:
        turn = (np.radians(xy[:, 0]) - lon0 + np.pi) % (2 * np.pi) - np.pi  # the Aleutians cross 180
        r = np.sqrt(c - 2 * n * np.sin(np.radians(xy[:, 1]))) / n
        return np.c_[at[0] + k * r * np.sin(n * turn), at[1] - k * (r0 - r * np.cos(n * turn))]

    return project


_X, _Y = CENTER
LOWER_48 = _albers((29.5, 45.5), (-96.0, 38.4), SCALE, (_X, _Y))
INSETS = {
    ALASKA: _albers((55.0, 65.0), (-154.0, 60.5), 0.35 * SCALE, (_X - 0.307 * SCALE + INSET_SHIFT, _Y + 0.201 * SCALE)),
    HAWAII: _albers((8.0, 18.0), (-157.0, 20.5), SCALE, (_X - 0.205 * SCALE + INSET_SHIFT, _Y + 0.212 * SCALE)),
}


def project_counties(counties_geom: dict[str, BaseGeometry]) -> dict[str, BaseGeometry]:
    """Every county of the fifty states and D.C., projected and simplified together."""
    fips = sorted(f for f in counties_geom if f[:2] <= "56")
    drawn = []
    for f in fips:
        g = counties_geom[f]
        if f[:2] in DRAWN_EXTENT:
            g = shapely.intersection(g, shapely.box(*DRAWN_EXTENT[f[:2]]))
        drawn.append(shapely.transform(shapely.make_valid(g), INSETS.get(f[:2], LOWER_48)))
    return dict(zip(fips, shapely.coverage_simplify(np.array(drawn, dtype=object), SIMPLIFY)))


def _steps(points: np.ndarray, close: bool) -> str:
    """One line as SVG path data, to a tenth of a unit, each point a step from the last."""
    q = np.round(points, 1)
    steps, at = [], q[0]
    for p in q[1:]:
        d = np.round(p - at, 1)
        if d.any():
            steps.append("l%g,%g" % tuple(d))
        at = p
    return ("M%g,%g" % tuple(q[0]) + "".join(steps) + ("z" if close else "")) if steps else ""


def outline(geom: BaseGeometry) -> str:
    """A shape's rings as SVG path data, without its specks."""
    parts = [p for p in shapely.get_parts(shapely.make_valid(geom)) if p.geom_type == "Polygon"]
    if not parts:
        raise GeoError(f"nothing to draw in a {geom.geom_type}")
    largest = max(p.area for p in parts)
    out = []
    for p in parts:
        if p.area < SPECK and p.area < largest:
            continue
        rings = [p.exterior, *(r for r in p.interiors if shapely.Polygon(r).area > SPECK)]
        out += [_steps(np.array(r.coords)[:-1], True) for r in rings]
    return "".join(out)


def inner_lines(places: list[BaseGeometry]) -> str:
    """The borders between places as SVG path data, each drawn once: none for Hawaii's branches, which are islands."""
    if len(places) < 2:
        return ""
    edges = shapely.unary_union([p.boundary for p in places])
    inner = shapely.difference(edges, shapely.unary_union(places).boundary)
    merged = shapely.line_merge(inner) if inner.geom_type == "MultiLineString" else inner
    return "".join(_steps(np.array(p.coords), False) for p in shapely.get_parts(merged)
                   if p.geom_type == "LineString" and not p.is_empty)


def _dot(geom: BaseGeometry) -> list[float]:
    """A point inside a shape, for a mark on one too small to see filled."""
    return [round(float(v), 1) for v in shapely.get_coordinates(shapely.point_on_surface(geom))[0]]


def build_us_map(counties_geom: dict[str, BaseGeometry], covers: dict[str, dict[str, tuple[str, ...]]]) -> tuple[dict, dict]:
    """(us.json, us-places.json). covers: state FIPS -> place id -> the counties it covers, for
    each state with county rows in the panel (`geo.unit_features` holds the same fact as map
    features; an office that shares its county with another is its own outline here)."""
    counties = project_counties(counties_geom)
    by_state: dict[str, list[str]] = {}
    for f in counties:
        by_state.setdefault(f[:2], []).append(f)
    states, places = [], {}
    for fips, held in sorted(by_state.items()):
        whole = shapely.union_all([counties[f] for f in held])
        mine = covers.get(fips, {})
        shapes = {}
        for uid, members in mine.items():
            stray = [m for m in members if m not in counties or m[:2] != fips]
            if stray:
                raise GeoError(f"{uid}: counties {stray} are not among state {fips}'s in the boundary file")
            shapes[uid] = shapely.union_all([counties[m] for m in members])
        states.append({"state_fips": fips, "outline": outline(whole), "lines": inner_lines(list(shapes.values())), "at": _dot(whole)})
        drawn = shapes or {f: counties[f] for f in held}
        places.update({uid: {"outline": outline(g), "at": _dot(g)} for uid, g in drawn.items()})
    return {"view_box": list(VIEW_BOX), "states": states}, places


def write_us_map(out_dir: Path, counties_geom: dict[str, BaseGeometry], covers: dict[str, dict[str, tuple[str, ...]]], boundary: dict) -> tuple[int, int]:
    """Write both files, and return their sizes in bytes."""
    us, places = build_us_map(counties_geom, covers)
    us["boundary"] = boundary
    out_dir.mkdir(parents=True, exist_ok=True)
    sizes = []
    for name, doc in (("us.json", us), ("us-places.json", places)):
        text = json.dumps(doc, separators=(",", ":"))
        (out_dir / name).write_text(text, encoding="utf-8")
        sizes.append(len(text))
    return sizes[0], sizes[1]
