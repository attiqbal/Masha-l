"""Rebuild the offline SVG maps from Natural Earth (public domain). Developer tool only.

    git clone --depth 1 --filter=blob:none --sparse https://github.com/nvkelso/natural-earth-vector
    uv run --with shapely python -m mashal.subjects.geography.maps.build \
        path/to/natural-earth-vector/geojson

The hub never runs this; it serves the SVG files it wrote. The maps carry no words: every
name and fact shown on a map comes from a lesson, so it goes through teacher approval.

Borders follow the Pakistan point of view in Natural Earth (``ne_10m_admin_0_countries_pak``),
checked against Pakistan's official political map of 4 August 2020 (Survey of Pakistan):

- Jammu and Kashmir in its entirety (Azad Jammu and Kashmir, Gilgit-Baltistan and the part
  India holds) is one distinct colour (class ``jk``); the part India holds is also hatched
  (``jk-disputed``) and a lesson must carry the official note that it is disputed territory
  whose final status is to be decided under the relevant UNSC resolutions.
- The Line of Control is a red dotted line (``loc``), "approximately" as the official map says.
- Junagadh and Manavadar are drawn as the official map shows them (``junagadh``).

Every lesson that uses a map with ``sensitive: true`` in maps.json is flagged for teacher
review of borders (see docs/subjects/geography.md).
"""

import json
import math
import sys
from pathlib import Path

from shapely.geometry import LineString, Point, box, mapping, shape  # noqa: F401
from shapely.ops import unary_union

OUT = Path(__file__).resolve().parents[3] / "web" / "static" / "subjects" / "geography" / "maps"


def _load(src: Path, name: str) -> list[dict]:
    return json.loads((src / name).read_text())["features"]


class Proj:
    """Equirectangular projection, scaled by cos(lat0), fitted to a box of width W."""

    def __init__(self, lon0, lat0, lon1, lat1, width=1000, lat_ref=None):
        self.lon0, self.lat1 = lon0, lat1
        self.k = math.cos(math.radians(lat_ref if lat_ref is not None else (lat0 + lat1) / 2))
        self.s = width / ((lon1 - lon0) * self.k)
        self.w = width
        self.h = round((lat1 - lat0) * self.s)

    def xy(self, lon, lat):
        return ((lon - self.lon0) * self.k * self.s, (self.lat1 - lat) * self.s)


def _ring(coords, p: Proj) -> str:
    pts = [p.xy(x, y) for x, y in coords]
    out = [f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"]
    out += [f"L{x:.1f} {y:.1f}" for x, y in pts[1:]]
    return "".join(out) + "Z"


def path_d(geom, p: Proj) -> str:
    if geom.is_empty:
        return ""
    if geom.geom_type == "Polygon":
        polys = [geom]
    elif geom.geom_type in ("MultiPolygon", "GeometryCollection"):
        polys = [g for g in geom.geoms if g.geom_type == "Polygon"]
    else:
        raise ValueError(geom.geom_type)
    parts = []
    for poly in polys:
        parts.append(_ring(poly.exterior.coords, p))
        parts += [_ring(r.coords, p) for r in poly.interiors]
    return "".join(parts)


def line_d(geom, p: Proj) -> str:
    lines = [geom] if geom.geom_type == "LineString" else list(getattr(geom, "geoms", []))
    out = []
    for ln in lines:
        if ln.geom_type != "LineString" or ln.is_empty:
            continue
        pts = [p.xy(x, y) for x, y in ln.coords]
        out.append(
            f"M{pts[0][0]:.1f} {pts[0][1]:.1f}" + "".join(f"L{x:.1f} {y:.1f}" for x, y in pts[1:])
        )
    return "".join(out)


def anchor(geom, p: Proj) -> tuple[float, float]:
    pt = geom.representative_point() if geom.geom_type != "Point" else geom
    x, y = p.xy(pt.x, pt.y)
    return round(x), round(y)


def svg(p: Proj, body: list[str], title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {p.w} {p.h}" role="img" '
        f'class="geo-map"><title>{title}</title>\n'
        '<defs><pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" '
        'patternTransform="rotate(45)"><rect width="8" height="8" class="hatch-bg"/>'
        '<line x1="0" y1="0" x2="0" y2="8" class="hatch-line"/></pattern>'
        '<pattern id="hatch-grey" width="8" height="8" patternUnits="userSpaceOnUse" '
        'patternTransform="rotate(45)"><rect width="8" height="8" class="hatch-grey-bg"/>'
        '<line x1="0" y1="0" x2="0" y2="8" class="hatch-grey-line"/></pattern></defs>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def region(key, geom, p, cls="region", tol=0.0):
    g = geom.simplify(tol, preserve_topology=True) if tol else geom
    x, y = anchor(geom, p)
    return (
        f'<path id="f-{key}" class="{cls}" data-key="{key}" data-x="{x}" data-y="{y}" '
        f'd="{path_d(g, p)}"/>'
    )


def river(key, geom, p, tol=0.0):
    g = geom.simplify(tol) if tol else geom
    pt = g.interpolate(0.55, normalized=True)
    x, y = p.xy(pt.x, pt.y)
    d = line_d(g, p)
    return (
        f'<g id="f-{key}" class="river" data-key="{key}" data-x="{round(x)}" data-y="{round(y)}">'
        f'<path class="river-hit" d="{d}"/><path class="river-line" d="{d}"/></g>'
    )


def point(key, lon, lat, p, cls="place"):
    x, y = p.xy(lon, lat)
    shape_ = (
        f'<path class="peak-mark" d="M{x:.0f} {y - 9:.0f}L{x + 8:.0f} {y + 6:.0f}L{x - 8:.0f} '
        f'{y + 6:.0f}Z"/>'
        if cls == "peak"
        else f'<circle class="place-mark" cx="{x:.0f}" cy="{y:.0f}" r="6"/>'
    )
    return (
        f'<g id="f-{key}" class="{cls}" data-key="{key}" data-x="{round(x)}" '
        f'data-y="{round(y) - 12}"><circle class="hit" cx="{x:.0f}" cy="{y:.0f}" r="18"/>'
        f"{shape_}</g>"
    )


def area_label(key, lon, lat, p, cls="area"):
    """A tappable named area without a drawn border (a mountain range, a desert, a sea)."""
    x, y = p.xy(lon, lat)
    return (
        f'<g id="f-{key}" class="{cls}" data-key="{key}" data-x="{round(x)}" data-y="{round(y)}">'
        f'<circle class="hit" cx="{x:.0f}" cy="{y:.0f}" r="26"/>'
        f'<circle class="area-mark" cx="{x:.0f}" cy="{y:.0f}" r="5"/></g>'
    )


# Rivers Natural Earth does not carry at 10m. Hand-traced through towns on the river, so they
# are approximate; good enough for a Grade 5 sketch map.
HAND_RIVERS = {
    "kabul-river": [
        (69.17, 34.53),
        (70.45, 34.43),
        (71.05, 34.25),
        (71.40, 34.16),
        (71.70, 34.05),
        (71.98, 34.01),
        (72.24, 33.90),
    ],
    "swat-river": [
        (72.58, 35.47),
        (72.56, 35.21),
        (72.45, 34.95),
        (72.36, 34.78),
        (72.03, 34.65),
        (71.85, 34.40),
        (71.73, 34.15),
    ],
    "chitral-river": [
        (72.20, 36.35),
        (71.79, 35.85),
        (71.79, 35.56),
        (71.37, 35.33),
        (71.15, 34.87),
        (70.45, 34.43),
    ],
}

PAK_PROVINCES = {
    "balochistan": ["Baluchistan"],
    "kp": ["K.P.", "F.A.T.A."],  # FATA merged into KP by the 25th Amendment (2018)
    "punjab": ["Punjab"],
    "sindh": ["Sind"],
    "ict": ["F.C.T."],
    "gb": ["Northern Areas"],
    "ajk": ["Azad Kashmir"],
}

PLACES = {
    "islamabad": (73.05, 33.69),
    "karachi": (67.01, 24.86),
    "lahore": (74.34, 31.55),
    "quetta": (66.99, 30.18),
    "peshawar": (71.58, 34.01),
    "gilgit": (74.31, 35.92),
    "muzaffarabad": (73.47, 34.37),
}
PEAKS = {"k2": (76.51, 35.88), "nanga-parbat": (74.59, 35.24), "tirich-mir": (71.84, 36.26)}
PAK_AREAS = {
    "karakoram": (76.0, 36.2),
    "himalaya": (74.0, 34.9),
    "hindu-kush": (71.6, 36.0),
    "sulaiman": (69.9, 31.0),
    "balochistan-plateau": (65.9, 28.6),
    "potohar": (72.9, 33.1),
    "indus-plain": (71.0, 29.3),
    "thar": (70.3, 25.6),
    "cholistan": (72.0, 28.5),
    "thal": (71.5, 31.3),
    "kharan": (64.6, 28.1),
    "arabian-sea": (64.5, 22.6),
    "coast": (66.2, 25.25),
}
KP_PLACES = {
    "peshawar": (71.58, 34.01),
    "mardan": (72.04, 34.20),
    "mingora": (72.36, 34.78),
    "chitral": (71.79, 35.85),
    "abbottabad": (73.21, 34.15),
    "di-khan": (70.90, 31.83),
    "bannu": (70.60, 32.99),
    "kohat": (71.44, 33.59),
    "tarbela": (72.70, 34.09),
}
KP_AREAS = {
    "khyber-pass": (71.10, 34.10),
    "swat-valley": (72.45, 35.15),
    "kaghan-valley": (73.55, 34.85),
    "spin-ghar": (70.4, 34.05),
    "lowari-pass": (71.80, 35.35),
}
KP_PEAKS = {"tirich-mir": (71.84, 36.26)}


def build_pakistan(src: Path) -> dict:
    pak_pov = {
        f["properties"]["ADM0_A3"]: shape(f["geometry"])
        for f in _load(src, "ne_10m_admin_0_countries_pak.geojson")
    }
    adm1 = [
        f
        for f in _load(src, "ne_10m_admin_1_states_provinces.geojson")
        if f["properties"].get("adm0_a3") == "PAK"
    ]
    by_name = {f["properties"]["name"]: shape(f["geometry"]) for f in adm1}
    provinces = {k: unary_union([by_name[n] for n in names]) for k, names in PAK_PROVINCES.items()}
    administered = unary_union(list(provinces.values()))
    claimed = pak_pov["PAK"]
    rest = claimed.difference(administered.buffer(0.02))
    kashmir_box = box(73.0, 32.2, 80.5, 37.2)
    jk = unary_union(
        [g for g in getattr(rest, "geoms", [rest]) if g.area > 0.5 and g.intersects(kashmir_box)]
    )
    # Clean the seam: take the disputed area as the claim minus what Pakistan administers.
    jk = claimed.intersection(jk.buffer(0.03)).difference(administered)
    junagadh = unary_union(
        [
            g
            for g in getattr(claimed, "geoms", [claimed])
            if g.centroid.y < 22.5 and g.centroid.x > 69.5
        ]
    )
    p = Proj(60.5, 20.6, 81.0, 37.3, width=1000, lat_ref=30)
    view = box(60.5, 20.6, 81.0, 37.3)
    tol = 0.02
    body = ['<rect class="sea" x="0" y="0" width="100%" height="100%"/>', '<g class="neighbours">']
    for code, key in (
        ("AFG", "afghanistan"),
        ("IRN", "iran"),
        ("IND", "india"),
        ("CHN", "china"),
        ("TJK", "tajikistan"),
    ):
        g = pak_pov[code].intersection(view)
        body.append(region(key, g, p, cls="neighbour", tol=tol))
    body.append('</g>\n<g class="regions">')
    for key, g in provinces.items():
        cls = "region jk" if key in ("gb", "ajk") else "region"
        body.append(region(key, g, p, cls=cls, tol=tol))
    body.append(region("jk-disputed", jk, p, cls="region jk disputed", tol=tol))
    body.append(region("junagadh", junagadh, p, cls="region", tol=0.005))
    body.append('</g>\n<g class="rivers">')
    rivers = [
        f
        for f in _load(src, "ne_10m_rivers_lake_centerlines.geojson")
        if f["properties"]["name"] in ("Indus", "Jhelum", "Chenab", "Ravi", "Sutlej")
    ]
    grouped: dict[str, list] = {}
    for f in rivers:
        grouped.setdefault(f["properties"]["name"].lower(), []).append(shape(f["geometry"]))
    for name, geoms in grouped.items():
        g = unary_union(geoms).intersection(view)
        body.append(river(f"{name}-river", g, p, tol=0.01))
    for key, coords in HAND_RIVERS.items():
        if key != "chitral-river":
            body.append(river(key, LineString(coords), p))
    body.append('</g>\n<g class="areas">')
    body += [area_label(k, *ll, p) for k, ll in PAK_AREAS.items()]
    body.append('</g>\n<g class="places">')
    body += [point(k, *ll, p, cls="peak") for k, ll in PEAKS.items()]
    body += [point(k, *ll, p) for k, ll in PLACES.items()]
    # The Line of Control: the edge between Pakistan-administered areas and the disputed area.
    # Only along AJK and Gilgit-Baltistan; the Punjab edge is the Working Boundary, not the LoC.
    held_jk = unary_union([provinces["ajk"], provinces["gb"]])
    loc = held_jk.boundary.intersection(jk.buffer(0.01))
    body.append(f'</g>\n<path id="loc" class="loc" d="{line_d(loc.simplify(0.01), p)}"/>')
    (OUT / "pakistan.svg").write_text(svg(p, body, "Pakistan"))
    return {"provinces": provinces, "jk": jk, "pov": pak_pov}


def build_kp(src: Path, pak: dict) -> None:
    kp = pak["provinces"]["kp"]
    minx, miny, maxx, maxy = kp.bounds
    pad = 0.35
    p = Proj(minx - pad, miny - pad, maxx + pad, maxy + pad, width=700)
    view = box(minx - pad, miny - pad, maxx + pad, maxy + pad)
    # Khyber Pakhtunkhwa has no coast: the background is land, not sea.
    body = [
        '<rect class="land-bg" x="0" y="0" width="100%" height="100%"/>',
        '<g class="neighbours">',
    ]
    for code, key in (("AFG", "afghanistan"), ("TJK", "tajikistan"), ("CHN", "china")):
        g = pak["pov"][code].intersection(view)
        if not g.is_empty:
            body.append(region(key, g, p, cls="neighbour", tol=0.005))
    g = pak["jk"].intersection(view)
    if not g.is_empty:
        body.append(region("jk-disputed", g, p, cls="neighbour disputed", tol=0.005))
    for key in ("punjab", "gb", "ajk", "balochistan", "ict"):
        g = pak["provinces"][key].intersection(view)
        if not g.is_empty:
            body.append(region(key, g, p, cls="neighbour", tol=0.005))
    body.append('</g>\n<g class="regions">')
    body.append(region("kp", kp, p, tol=0.005))
    body.append('</g>\n<g class="rivers">')
    indus = [
        shape(f["geometry"])
        for f in _load(src, "ne_10m_rivers_lake_centerlines.geojson")
        if f["properties"]["name"] == "Indus"
    ]
    body.append(river("indus-river", unary_union(indus).intersection(view), p))
    for key, coords in HAND_RIVERS.items():
        body.append(river(key, LineString(coords).intersection(view), p))
    body.append('</g>\n<g class="areas">')
    body += [area_label(k, *ll, p) for k, ll in KP_AREAS.items()]
    body.append('</g>\n<g class="places">')
    body += [point(k, *ll, p, cls="peak") for k, ll in KP_PEAKS.items()]
    body += [point(k, *ll, p) for k, ll in KP_PLACES.items()]
    body.append("</g>")
    (OUT / "kp.svg").write_text(svg(p, body, "Khyber Pakhtunkhwa"))


CONTINENTS = {
    "Asia": "asia",
    "Africa": "africa",
    "Europe": "europe",
    "North America": "north-america",
    "South America": "south-america",
    "Oceania": "australia",
    "Antarctica": "antarctica",
}
# Ocean areas: boxes minus land. The borders between oceans are conventions (IHO), drawn
# here as straight lines, which is how Grade 4-6 textbooks show them.
OCEAN_BOXES = {
    "pacific": [
        box(-180, -60, -70, 66),
        box(120, -60, 180, 66),
        box(100, 0, 120, 30),
        box(-70, -60, -68, -56),
    ],
    "atlantic": [box(-100, 8, 20, 66), box(-70, -60, 20, 8)],
    "indian": [box(20, -60, 147, 30)],
    "arctic": [box(-180, 66, 180, 90)],
    "southern": [box(-180, -90, 180, -60)],
}
OCEAN_ANCHORS = {
    "pacific": (-150, 0),
    "atlantic": (-35, 15),
    "indian": (78, -18),
    "arctic": (0, 80),
    "southern": (40, -64),
}
CONTINENT_ANCHORS = {
    "asia": (90, 48),
    "africa": (20, 5),
    "europe": (20, 52),
    "north-america": (-100, 45),
    "south-america": (-60, -15),
    "australia": (134, -25),
    "antarctica": (0, -82),
}


def build_world(src: Path) -> None:
    feats = _load(src, "ne_110m_admin_0_countries.geojson")
    groups: dict[str, list] = {}
    for f in feats:
        c = CONTINENTS.get(f["properties"]["CONTINENT"])
        if c:
            groups.setdefault(c, []).append(shape(f["geometry"]).buffer(0))
    land = {k: unary_union(v) for k, v in groups.items()}
    all_land = unary_union(list(land.values()))
    p = Proj(-180, -90, 180, 90, width=1000, lat_ref=0)
    body = ['<rect class="sea" x="0" y="0" width="100%" height="100%"/>', '<g class="regions">']
    for key, boxes in OCEAN_BOXES.items():
        g = unary_union(boxes).difference(all_land)
        x, y = p.xy(*OCEAN_ANCHORS[key])
        body.append(
            f'<path id="f-{key}" class="region ocean" data-key="{key}" data-x="{round(x)}" '
            f'data-y="{round(y)}" d="{path_d(g.simplify(0.2), p)}"/>'
        )
    for key, g in land.items():
        x, y = p.xy(*CONTINENT_ANCHORS[key])
        body.append(
            f'<path id="f-{key}" class="region land" data-key="{key}" data-x="{round(x)}" '
            f'data-y="{round(y)}" d="{path_d(g.simplify(0.2), p)}"/>'
        )
    body.append("</g>")
    # Latitude and longitude lines every 30 degrees, with the equator and prime meridian marked.
    grid = []
    for lat in range(-60, 91, 30):
        y = p.xy(0, lat)[1]
        cls = "grid equator" if lat == 0 else "grid"
        key = (
            f' id="f-equator" data-key="equator" data-x="560" data-y="{y - 8:.0f}"'
            if lat == 0
            else ""
        )
        grid.append(f'<path{key} class="{cls}" d="M0 {y:.0f}H{p.w}"/>')
    for lon in range(-150, 181, 30):
        x = p.xy(lon, 0)[0]
        cls = "grid meridian" if lon == 0 else "grid"
        key = (
            f' id="f-prime-meridian" data-key="prime-meridian" data-x="{x + 6:.0f}" data-y="60"'
            if lon == 0
            else ""
        )
        grid.append(f'<path{key} class="{cls}" d="M{x:.0f} 0V{p.h}"/>')
    body.append('<g class="grid-lines">' + "".join(grid) + "</g>")
    body.append(point("pakistan", 69.3, 30.0, p))
    (OUT / "world.svg").write_text(svg(p, body, "World"))


# --- the village map (drawn by hand, not from data) ---------------------------------------
# A 6 x 6 grid of 100-unit squares, north at the top. Grid reference = easting then northing,
# two digits each: the school stands in square 0303. Every building sits in the middle of a
# square so its grid reference is never on a line.
VILLAGE = {
    # key: (x, y), all square centres
    "school": (250, 350),
    "mosque": (250, 150),
    "bazaar": (450, 350),
    "health-centre": (450, 150),
    "hujra": (50, 350),
    "union-council": (250, 550),
    "well": (50, 550),
}


def grid_ref(x: float, y: float) -> str:
    """Four-figure grid reference of a point on the village map (used by the tests too)."""
    return f"{int(x // 100) + 1:02d}{int((600 - y) // 100) + 1:02d}"


def _bldg(key: str, inner: str) -> str:
    x, y = VILLAGE[key]
    return (
        f'<g id="f-{key}" class="place bldg" data-key="{key}" data-x="{x}" data-y="{y - 34}" '
        f'data-grid="{grid_ref(x, y)}"><circle class="hit" cx="{x}" cy="{y}" r="34"/>{inner}</g>'
    )


def _box(key: str, fill: str) -> str:
    x, y = VILLAGE[key]
    return (
        f'<rect x="{x - 26}" y="{y - 18}" width="52" height="36" rx="3" fill="{fill}" '
        'stroke="#4e4430" stroke-width="2"/>'
    )


def build_village() -> None:
    b = ['<rect x="0" y="0" width="600" height="600" fill="#eef3df"/>']
    cells = "".join(
        f'<rect x="{320 + i * 58}" y="{420 + j * 58}" width="50" height="50" fill="#b7d68b" '
        'stroke="#7da349"/>'
        for i in range(2)
        for j in range(2)
    )
    b.append(
        '<g id="f-fields" class="place area" data-key="fields" data-x="380" data-y="430">'
        f'<rect class="hit" x="310" y="410" width="130" height="130"/>{cells}</g>'
    )
    d = "M560 0 C520 120 560 230 540 400 C520 470 560 520 550 600"
    b.append(
        '<g id="f-stream" class="river" data-key="stream" data-x="560" data-y="80">'
        f'<path class="river-hit" d="{d}"/><path class="river-line stream" d="{d}"/></g>'
    )
    roads = "M0 250H600M200 0V600"
    b.append(f'<path class="road" d="{roads}"/><path class="road-mid" d="{roads}"/>')
    b.append(
        '<g id="f-bridge" class="place" data-key="bridge" data-x="545" data-y="220">'
        '<circle class="hit" cx="545" cy="250" r="26"/><rect x="525" y="238" width="40" '
        'height="24" fill="#8d6e63" stroke="#4e342e" stroke-width="2"/></g>'
    )
    b.append(
        _bldg(
            "school",
            _box("school", "#90caf9")
            + '<path d="M238 350h24M250 338v24" stroke="#0d47a1" stroke-width="3"/>',
        )
    )
    b.append(
        _bldg(
            "mosque",
            _box("mosque", "#e0e0e0")
            + '<path d="M232 132a18 18 0 0 1 36 0z" fill="#26a69a" stroke="#4e4430" '
            'stroke-width="2"/><rect x="268" y="110" width="8" height="40" fill="#e0e0e0" '
            'stroke="#4e4430" stroke-width="2"/>',
        )
    )
    stalls = "".join(
        f'<rect x="{422 + i * 20}" y="336" width="18" height="28" fill="{c}" stroke="#4e4430" '
        'stroke-width="2"/>'
        for i, c in enumerate(("#ffcc80", "#ef9a9a", "#fff59d"))
    )
    b.append(_bldg("bazaar", stalls))
    b.append(
        _bldg(
            "health-centre",
            _box("health-centre", "#ffffff")
            + '<path d="M452 150h16M460 142v16" stroke="#c62828" stroke-width="4" '
            'transform="translate(-10 0)"/>',
        )
    )
    b.append(
        _bldg(
            "hujra",
            _box("hujra", "#d7ccc8")
            + '<rect x="44" y="354" width="12" height="14" fill="#6d4c41"/>',
        )
    )
    b.append(
        _bldg(
            "union-council",
            _box("union-council", "#fff3e0")
            + '<rect x="240" y="520" width="3" height="20" fill="#4e4430"/>'
            '<rect x="243" y="520" width="14" height="9" fill="#2e7d32"/>',
        )
    )
    b.append(
        _bldg(
            "well",
            '<circle cx="50" cy="550" r="16" fill="#90a4ae" stroke="#37474f" '
            'stroke-width="3"/><circle cx="50" cy="550" r="8" fill="#1e88e5"/>',
        )
    )
    grid = []
    for i in range(7):
        grid.append(f'<path class="village-grid" d="M{i * 100} 0V600M0 {i * 100}H600"/>')
    for i in range(6):
        grid.append(
            f'<text class="grid-num" x="{i * 100 + 50}" y="625" '
            f'text-anchor="middle">{i + 1:02d}</text>'
        )
        grid.append(
            f'<text class="grid-num" x="-12" y="{600 - i * 100 - 45}" '
            f'text-anchor="end">{i + 1:02d}</text>'
        )
    b.append('<g class="grid-lines">' + "".join(grid) + "</g>")
    cx, cy = 680, 90
    b.append(
        f'<g class="compass"><circle cx="{cx}" cy="{cy}" r="38" fill="#fff" stroke="#4e4430" '
        f'stroke-width="2"/><path d="M{cx} {cy - 34}L{cx + 8} {cy}L{cx} {cy + 34}L{cx - 8} {cy}Z" '
        f'fill="#c0392b"/><path d="M{cx} {cy}L{cx + 8} {cy}L{cx} {cy + 34}Z" fill="#4e4430"/>'
        f'<path d="M{cx - 34} {cy}L{cx} {cy - 6}L{cx + 34} {cy}L{cx} {cy + 6}Z" fill="#9e9e9e" '
        'opacity=".7"/></g>'
    )
    points = {
        "north": (cx, cy - 50),
        "south": (cx, cy + 56),
        "east": (cx + 50, cy + 3),
        "west": (cx - 50, cy + 3),
    }
    for key, (x, y) in points.items():
        b.append(
            f'<g id="f-{key}" class="place compass-point" data-key="{key}" data-x="{x}" '
            f'data-y="{y - 12}"><circle class="hit" cx="{x}" cy="{y}" r="16"/>'
            f'<circle class="area-mark" cx="{x}" cy="{y}" r="4"/></g>'
        )
    # Scale bar: 100 units on the map = 200 metres on the ground.
    b.append(
        '<g id="f-scale" class="place" data-key="scale" data-x="550" data-y="640">'
        '<rect class="hit" x="495" y="640" width="110" height="34"/>'
        '<path class="scale-bar" d="M500 660h100M500 652v16M600 652v16"/></g>'
    )
    out = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-60 -20 820 700" role="img" '
        'class="geo-map village"><title>Village</title>\n' + "\n".join(b) + "\n</svg>\n"
    )
    (OUT / "village.svg").write_text(out)


def main(src: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    srcp = Path(src)
    pak = build_pakistan(srcp)
    build_kp(srcp, pak)
    build_world(srcp)
    build_village()
    for f in sorted(OUT.glob("*.svg")):
        print(f.name, f.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1])
