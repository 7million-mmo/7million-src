"""Procedural building generator for map-conformant hubs.

Contract between ``hub_builder.py`` (lays out a hub from its city-map
blueprint) and this module (turns one building footprint into a detailed,
vertex-lit mesh in the canonical 7Million style).  All coordinates are WORLD
coordinates (Z-up, 1 unit ~ 0.45 m, avatar 4 units tall); the mesh is emitted
in place, not around an origin.

    mesh = build_building(poly, height, style=pick_style(scene, rec), roof=rec["roof_type"],
                          roof_rgb=rec["roof_rgb"], seed=rec["id"], doors=[...])

``doors``: list of {"x", "y", "heading", "width"} — world position on the
facade of each map door (a Portal entity with a door model is placed there by
hub_builder).  The facade keeps that spot walkable up to the facade plane (no
props/steps/columns in a ~3-unit zone in front) and frames it (entrance
canopy / porch / porte-cochere, sign band, frame, entrance light).

The footprint is cleaned first (pixel jaggies removed, near-rectilinear
outlines squared to their dominant axes); a facade edge within 3.5 units of a
door is shifted so the door sits flush on it.  ``mesh.door_spots`` gives the
resulting door positions/headings (x, y, heading, width, edge) — use them for
the door model if you want it exactly on the wall plane.

``mesh.collision`` = walls only (outward-facing CollisionPolys around the
footprint at the facade plane, plus slim columns of canopies; the client has
no ground collision).  ``mesh.lights`` are bake hints (entrance glow, neon,
canopy lights) that hub_builder adds to the chunk bake.  ``mesh.props`` are
optional kit placements {kit, piece, x, y, z, h} (kit_canonical wall
lanterns, pub signs, motel neon sign) that hub_builder bakes or places.

Quads carry an optional ``subdiv`` attribute: the bake should use
``q.subdivide(getattr(q, "subdiv", DEFAULT))``; decals/trim set a huge value
(no split), walls are already pre-split into <= 8-unit pieces.

Styles live in ``facade_styles.py`` (catalog + pick rules) on top of the
geometry engine ``facade_core.py``.  If either fails to import, or a style
raises, the plain stub box below is returned so hub builds never break.
"""

from __future__ import annotations

import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sm_common import BakeEnv, CollisionPoly, PointLight, Quad  # noqa: E402

Pt2 = Tuple[float, float]


@dataclass
class BuildingMesh:
    quads: List[Quad] = field(default_factory=list)
    collision: List[CollisionPoly] = field(default_factory=list)
    lights: List[PointLight] = field(default_factory=list)
    props: List[dict] = field(default_factory=list)
    door_spots: List[dict] = field(default_factory=list)
    style: str = ""

    def tri_count(self) -> int:
        return sum(q.tri_count() for q in self.quads)

    def textures(self) -> List[str]:
        return sorted({q.tex for q in self.quads})


try:
    import facade_styles as _fs  # noqa: E402
    STYLES: Dict[str, str] = dict(_fs.STYLES)
    _IMPORT_ERROR = None
except Exception as _e:  # pragma: no cover - keep the hub build alive
    _fs = None
    _IMPORT_ERROR = traceback.format_exc()
    STYLES = {"generic": "plain plaster box with cornice (stub)"}


def sunset_env(extra_lights: Sequence[PointLight] = ()) -> BakeEnv:
    """Outdoor bake environment matching the canonical warm-sunset vertex
    colours (low warm sun from the west + cool sky fill)."""
    sun = PointLight((-5000.0, 1500.0, 2600.0), (1.0, 0.78, 0.52), 0.62, 1e6)
    fill = PointLight((4000.0, -3000.0, 3000.0), (0.45, 0.5, 0.62), 0.22, 1e6)
    return BakeEnv(ambient=(0.30, 0.26, 0.24), lights=[sun, fill] + list(extra_lights), sky=(0.10, 0.09, 0.09))


def pick_style(hub_scene: str, rec: dict) -> str:
    """Choose a style from the hub and a buildings.json record
    (area, height, roof_class, roof_rgb, roof_type, doors, ...).  Door ids are
    resolved to names through the hub blueprint (casino, motel, pub ...)."""
    if _fs is None:
        return "generic"
    try:
        return _fs.pick_style(hub_scene, rec)
    except Exception:
        traceback.print_exc()
        return "generic"


def build_building(poly: Sequence[Pt2], height: float, *, style: str = "generic", roof: str = "flat",
                   roof_rgb: Sequence[float] = (0.5, 0.5, 0.5), seed: int = 0,
                   doors: Optional[List[dict]] = None, ground_z: float = 0.0) -> BuildingMesh:
    """Build one building.  ``poly`` is CCW (seen from above), world coords."""
    if _fs is not None:
        try:
            return _build(poly, height, style, roof, roof_rgb, seed, doors, ground_z)
        except Exception:
            sys.stderr.write(f"[facades] style {style!r} seed {seed} failed, using stub:\n{traceback.format_exc()}")
    return _stub(poly, height, ground_z)


def _build(poly, height, style, roof, roof_rgb, seed, doors, gz) -> BuildingMesh:
    import random
    import facade_core as fc
    fp = fc.clean_footprint(poly)
    if len(fp.pts) < 3 or abs(fc.area2(fp.pts)) < 1.0:
        return _stub(poly, height, gz)
    fn = _fs.STYLE_FUNCS.get(style) or _fs.STYLE_FUNCS["generic"]
    o = fc.Out()
    rng = random.Random(f"{style}:{seed}")
    b = _fs.B(o, fp, float(height or 10.0), roof or "flat", roof_rgb, rng, doors or [], float(gz), style)
    fn(b)
    spots = [{"x": d["x"], "y": d["y"], "heading": d["heading"], "width": d["w"], "edge": d["edge"]}
             for d in b.spots]
    return BuildingMesh(o.quads, o.collision, o.lights, o.props, spots, style)


def _stub(poly, height, ground_z) -> BuildingMesh:
    """Extruded plaster walls + flat roof (fallback)."""
    import kits
    from geom import poly as gpoly
    W = kits.mat("wall_plaster")
    R = kits.mat("roof")
    m = BuildingMesh(style="stub")
    pts = list(poly)
    a2 = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if a2 < 0:
        pts.reverse()
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) < 1e-6:
            continue
        q = [(a[0], a[1], ground_z), (b[0], b[1], ground_z), (b[0], b[1], ground_z + height), (a[0], a[1], ground_z + height)]
        m.quads.append(gpoly(q, W.tex, W.tile))
        m.collision.append(CollisionPoly(list(q)))
    try:
        import facade_core as fc
        for t in fc.triangulate(pts):
            m.quads.append(gpoly([(p[0], p[1], ground_z + height) for p in t], R.tex, R.tile, uv_axes="xy"))
    except Exception:
        m.quads.append(gpoly([(p[0], p[1], ground_z + height) for p in pts], R.tex, R.tile, uv_axes="xy"))
    return m
