"""Modular interior kit definitions derived from canonical 7Million textures.

Every material below points at a ``.txo`` that ships inside one of the three
canonical sector folders (``data/scenes/cc_scene_*/__optimized__``).  The tile
size (world units per texture repeat) was measured from the UV/position ratio
of the shipped geometry (``docs/expansion/00_audit.md`` §4), so new surfaces
have the same texel density as the originals.

Pieces are pure geometry generators (lists of :class:`Quad` +
:class:`CollisionPoly`) so the same definition can be

* written out as a standalone re-usable model (``kit_builder.py``), or
* instanced/transformed and baked straight into a sector shard
  (``interior_builder.py``) — mirroring the original "optimized" export that
  flattened placed props into per-chunk shards.

Conventions (match the shipped assets): Z-up, 1 unit ≈ 0.45 m (avatar is 4.0
units tall), piece origin at floor level in the centre of the footprint,
"front" faces -Y at heading 0.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import geom as G
from sm_common import CollisionPoly, Quad, box, box_collision, quad_floor, quad_wall

# --------------------------------------------------------------------------
# material table: logical name -> (canonical texture, tile size in units)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Material:
    tex: str
    tile: float
    source_sector: str
    note: str = ""


MATERIALS: Dict[str, Material] = {
    # walls (colour notes from the canonical .txo contact sheet)
    "wall_plaster":     Material("wall02", 1.0, "lawford2/curam", "tan/orange plaster, 64x64, 64 texel/unit"),
    "wall_plaster_b":   Material("wall03", 1.0, "lawford2", "salmon plaster"),
    "wall_plaster_c":   Material("wall04", 1.0, "lawford2", "pink plaster"),
    "wall_light":       Material("wall08", 2.0, "lawford2", "light grey-beige plaster (ceilings, corridors)"),
    "wall_blue":        Material("wall13", 2.0, "lawford2", "light blue plaster"),
    "wall_peach":       Material("wall14", 1.0, "lawford2", "pale peach plaster 32x32"),
    "wall_trim":        Material("wall_wood_old", 3.0, "curam", "dark wood used as skirting board"),
    "wall_brick":       Material("wall_brick03", 1.0, "lawford2", "grey tile"),
    "wall_brick_dark":  Material("wall_brick10", 1.0, "curam", "dark brick"),
    "wall_concrete":    Material("wall_concrete05", 4.0, "lawford2", "beige concrete panels"),
    "wall_panel":       Material("wall_casino_tower02", 4.0, "lawford2", "grey vertical panelling"),
    "wall_blue_panel":  Material("wall_panel_blue02", 4.0, "lawford2", "dark blue metal panel"),
    "wall_lightpanel":  Material("wall_lightpanel05", 2.0, "lawford2", "cream light panel"),
    "wall_stone":       Material("wall_stone14_01", 1.5, "lawford2", "white stone"),
    "wall_old_white":   Material("wall_old_white01", 2.0, "stimato", "pale lilac-white plaster"),
    "panel_shop":       Material("panel_shop01", 4.0, "lawford2", "red-brown shop fascia 64x32"),
    "panel_window":     Material("panel_window01", 1.0, "lawford2", "white gradient panel"),
    "cornice_white":    Material("cornice_white02", 2.0, "lawford2", "grey dentil cornice"),
    "cornice_vegas":    Material("cornice_vegas02", 4.0, "lawford2", "pale blue cornice"),
    # floors
    "floor_carpet":     Material("floor_carpetred01", 1.0, "lawford2", "red carpet 64x64, 64 texel/unit"),
    "floor_concrete":   Material("floor_concrete01", 1.0, "lawford2/stimato"),
    "floor_tile":       Material("floor_sidewalk03", 2.0, "lawford2", "beige tile slabs"),
    "floor_stone":      Material("stone_path01", 2.0, "lawford2"),
    "floor_sand":       Material("floor_sand01", 2.0, "lawford2"),
    # furniture / fixtures
    "wood":             Material("wall_wood_old", 3.0, "curam", "dark aged wood"),
    "metal_black":      Material("metal_black_02", 40.0, "curam", "4x4 flat black metal (huge tile = flat colour)"),
    "garden":           Material("tropic_garden02", 4.0, "lawford2", "tropical leaves"),
    "roof":             Material("roof03", 8.0, "lawford2"),
    "stairs":           Material("stairs01", 1.0, "curam"),
    # emissive (_bright => ColorAttrib off / unlit)
    "light_band":       Material("lightband_1_bright", 1.0, "lawford2", "green LED strip"),
    "light_band_b":     Material("lightband_2_bright", 2.0, "lawford2", "green LED strip"),
    "neon_tube":        Material("lightsnake_01_1_bright", 1.0, "lawford2", "cyan neon tube"),
    "window_bright":    Material("window_04_bright", 2.0, "lawford2", "warm gold backlit window 64x128"),
    "neon_panel":       Material("wall_casino_tower07_bright", 6.0, "lawford2", "gold casino neon fascia"),
    # alpha (_mask => binary alpha, goes to the Mask shard)
    "lattice_mask":     Material("grid_wood_white01_mask", 1.0, "stimato", "white wooden lattice"),
    # derived variants (tools/expansion/texture_variants.py; provenance in data/expansion/textures.json)
    "floor_checker":    Material("floor_checker01", 2.0, "derived<wall_stone14_01", "2x2 light/dark stone checker, 128px = 64 texel/unit"),
    "floor_carpet_blue": Material("floor_carpetblue01", 1.0, "derived<floor_carpetred01", "hue-shifted carpet"),
    "floor_carpet_green": Material("floor_carpetgreen01", 1.0, "derived<floor_carpetred01"),
    "floor_concrete_worn": Material("floor_concrete01_worn", 1.0, "derived<floor_concrete01", "grime from floor_soil_02"),
    "vinyl_red":        Material("wall_panel_red02", 4.0, "derived<wall_panel_blue02", "diner booth vinyl"),
    "wall_cream":       Material("wall_panel_cream02", 4.0, "derived<wall_panel_blue02", "cream panelling"),
    "cornice_chrome":   Material("cornice_chrome01", 2.0, "derived<cornice_grey01", "chrome trim"),
    "panel_shop_worn":  Material("panel_shop01_worn", 4.0, "derived<panel_shop01", "worn shop fascia"),
    "wall_old_white_worn": Material("wall_old_white01_worn", 2.0, "derived<wall_old_white01", "kitchen wall"),
    "wall_bleached":    Material("wall02_bleached", 1.0, "derived<wall02", "sun-bleached plaster (Palmview)"),
    "neon_pink":        Material("lightsnake_01_1_pink_bright", 1.0, "derived<lightsnake_01_1_bright", "emissive"),
    "neon_red":         Material("lightsnake_01_1_red_bright", 1.0, "derived<lightsnake_01_1_bright", "emissive"),
    "window_cool_bright": Material("window_04_cool_bright", 2.0, "derived<window_04_bright", "cool backlit pane"),
    # detail materials for the furniture pieces (canonical or texture_variants.py derived)
    "terracotta":       Material("wall_stimato17", 2.0, "stimato", "orange mottled plaster = terracotta pot"),
    "soil":             Material("floor_soil_02", 1.0, "lawford2", "potting soil"),
    "glass_tint":       Material("glass_tint01", 2.0, "derived<panel_window01", "smoked glass (oven window, lens, jars)"),
    "paint_cream":      Material("paint_cream01", 4.0, "derived<ship_metal_hull01", "cream enamel (fridge, camera)"),
    "paint_red":        Material("paint_red01", 4.0, "derived<ship_metal_hull01", "red enamel (chips, pockets, books)"),
    "paint_blue":       Material("paint_blue01", 4.0, "derived<ship_metal_hull01"),
    "paint_green":      Material("paint_green01", 4.0, "derived<ship_metal_hull01"),
    "paint_yellow":     Material("paint_yellow01", 4.0, "derived<ship_metal_hull01"),
    "lens_bright":      Material("lamp_lens01_bright", 1.0, "derived<lawford2 palette", "round lit lens, map once"),
    "lens_red":         Material("lamp_lens01_red_bright", 1.0, "derived<lamp_lens01_bright", "red lit button"),
    "lens_green":       Material("lamp_lens01_green_bright", 1.0, "derived<lamp_lens01_bright", "green lit button"),
    "frond":            Material("palm_frond01_plant", 1.0, "derived<lawford2 palette", "palm frond, dual alpha"),
}


def mat(name: str) -> Material:
    return MATERIALS[name]


# --------------------------------------------------------------------------
# piece model
# --------------------------------------------------------------------------

@dataclass
class Piece:
    name: str
    quads: List[Quad]
    collision: List[CollisionPoly]
    size: Tuple[float, float, float]          # footprint x, y and height
    derived_from: List[str]
    tags: List[str] = field(default_factory=list)
    portal_collision: Optional[CollisionPoly] = None   # named 'collision' node for Portal models

    def materials(self) -> List[str]:
        return sorted({q.tex for q in self.quads})


PieceFactory = Callable[[], Piece]
_REGISTRY: Dict[str, PieceFactory] = {}


def piece(fn: PieceFactory) -> PieceFactory:
    if fn.__module__ == __name__:
        inner = fn

        def fn() -> Piece:   # noqa: F811 - wrapped factory, same name
            return _finish(inner())
        fn.__name__, fn.__doc__ = inner.__name__, inner.__doc__
    _REGISTRY[fn.__name__] = fn
    return fn


CHROME_FLAT_UV = (0.5, 0.735)   # a mid-bright band of cornice_chrome01


def _finish(p: Piece) -> Piece:
    """Post-pass for this module's pieces: the banded chrome texture reads as
    brushed metal on vertical faces but as zebra stripes on flat tops, so
    horizontal chrome faces get one uniform texel."""
    chrome = MATERIALS["cornice_chrome"].tex
    for q in p.quads:
        if q.tex == chrome and abs(q.normal[2]) > 0.9:
            q.uvs = [CHROME_FLAT_UV] * len(q.uvs)
    return p


def all_pieces() -> Dict[str, PieceFactory]:
    return dict(_REGISTRY)


def make(name: str) -> Piece:
    return _REGISTRY[name]()


# helpers --------------------------------------------------------------------

def _box(m: str, x0, y0, z0, x1, y1, z1, faces="nsewtb", top: Optional[str] = None, shade=1.0) -> List[Quad]:
    M = mat(m)
    return box(x0, y0, z0, x1, y1, z1, M.tex, M.tile, top_tex=mat(top).tex if top else None, faces=faces, shade=shade)


def _sources(*names: str) -> List[str]:
    return sorted({f"{mat(n).tex}.txo ({mat(n).source_sector})" for n in names})


GLOW_UV = (0.5, 0.72)   # centre of the lit pane in window_04_bright (64x128)


def _flat(quads: List[Quad], uv: Tuple[float, float] = GLOW_UV) -> List[Quad]:
    """Pin every vertex to one texel so an emissive surface reads as a uniform glow."""
    for q in quads:
        q.uvs = [uv] * len(q.uvs)
    return quads


# richer shape helpers (thin wrappers over geom.py taking material names) -----

def _bb(m: str, x0, y0, z0, x1, y1, z1, b=0.05, top=True, bottom=False, shade=1.0) -> List[Quad]:
    """Chamfered box (vertical edges + top rim)."""
    M = mat(m)
    return G.bevel_box(x0, y0, z0, x1, y1, z1, M.tex, M.tile, b, top=top, bottom=bottom, shade=shade)


def _rb(m: str, x0, y0, z0, x1, y1, z1, r, segs=2, top=True, bottom=False, round_bottom=False, shade=1.0
        ) -> List[Quad]:
    """Rounded box (soft cushions, cabinets, housings)."""
    M = mat(m)
    return G.rounded_box(x0, y0, z0, x1, y1, z1, r, M.tex, M.tile, segs, top, bottom, round_bottom, shade)


def _lat(m: str, prof, x=0.0, y=0.0, segs=8, top=True, bottom=False, crease=None, shade=1.0, smooth=True,
         a0=0.0, a1=2 * math.pi, cap: Optional[str] = None) -> List[Quad]:
    """Turned part: (radius, z) profile revolved about a vertical axis at (x, y)."""
    M = mat(m)
    return G.lathe(prof, M.tex, M.tile, x, y, segs, top, bottom, shade, smooth, a0, a1,
                   cap_tex=mat(cap).tex if cap else None, crease=crease)


def _cyl(m: str, x, y, z0, z1, r, segs=8, caps="t", shade=1.0) -> List[Quad]:
    return _lat(m, [(r, z0), (r, z1)], x, y, segs, "t" in caps, "b" in caps, shade=shade)


def _sph(m: str, x, y, z, r, segs=8, rings=4, shade=1.0, lower=True) -> List[Quad]:
    M = mat(m)
    return G.sphere(x, y, z, r, M.tex, M.tile, segs, rings, shade, lower=lower)


def _tor(m: str, x, y, z, R, r, segs=12, tube=4, shade=1.0) -> List[Quad]:
    M = mat(m)
    return G.torus(x, y, z, R, r, M.tex, M.tile, segs, tube, shade)


def _slab(m: str, p0, p1, w, t, shade=1.0) -> List[Quad]:
    M = mat(m)
    return G.slab(p0, p1, w, t, M.tex, M.tile, shade)


def _tube(m: str, path, r, segs=6, shade=1.0) -> List[Quad]:
    M = mat(m)
    return G.tube(path, r, M.tex, M.tile, segs, shade)


def _ext(m: str, outline, axis, a0, a1, caps="01", crease=None, shade=1.0, sides=None) -> List[Quad]:
    M = mat(m)
    return G.extrude(outline, axis, a0, a1, M.tex, M.tile, caps, shade, crease, sides=sides)


def _mould(m: str, x0, y0, x1, y1, prof, top=True, shade=1.0) -> List[Quad]:
    """Rectangular moulding around the rect (x0,y0)-(x1,y1): ``prof`` is a
    list of (outward offset, z) walked bottom -> top (plinths, cornices,
    capitals, table edges).  Flat faces = crisp highlights in the bake."""
    M = mat(m)
    rings = [[(x0 - d, y0 - d, z), (x1 + d, y0 - d, z), (x1 + d, y1 + d, z), (x0 - d, y1 + d, z)] for d, z in prof]
    out: List[Quad] = []
    for k in range(len(prof) - 1):
        if abs(prof[k][0] - prof[k + 1][0]) < 1e-9 and abs(prof[k][1] - prof[k + 1][1]) < 1e-9:
            continue
        A, B = rings[k], rings[k + 1]
        for i in range(4):
            out.append(G.poly([A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]], M.tex, M.tile, shade))
    if top:
        out.append(G.poly(rings[-1], M.tex, M.tile, shade, "xy"))
    return out


def _orient(q: Quad, want: Tuple[float, float, float]) -> Quad:
    if q.normal[0] * want[0] + q.normal[1] * want[1] + q.normal[2] * want[2] < 0:
        return Quad(q.pts[::-1], q.uvs[::-1], q.tex, None, q.shade, q.group,
                    q.vnormals[::-1] if q.vnormals else None)
    return q


def _rect(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


RELIEF = (0.72, 0.9, 1.15, 0.95)   # bottom, right, top, left bevel shade (baked relief)


def _loft(m: str, ra, ya, rb, yb, want: str, shade=1.0, relief=None) -> List[Quad]:
    """Four quads joining rectangle ``ra`` (XZ, at y=ya) to ``rb`` (at y=yb);
    ``want`` = 'front' (-Y), 'out' (away from the centre) or 'in'.
    ``relief`` (4 multipliers, bottom/right/top/left) exaggerates the
    bake so small mouldings read at game distance."""
    M = mat(m)
    cx = (ra[0][0] + ra[2][0]) / 2
    cz = (ra[0][1] + ra[2][1]) / 2
    out = []
    for k in range(4):
        a, b = ra[k], ra[(k + 1) % 4]
        c, d = rb[(k + 1) % 4], rb[k]
        pts = [(a[0], ya, a[1]), (b[0], ya, b[1]), (c[0], yb, c[1]), (d[0], yb, d[1])]
        if want == "front":
            w = (0.0, -1.0, 0.0)
        else:
            mx, mz = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cz
            w = (mx, 0.0, mz) if want == "out" else (-mx, 0.0, -mz)
        sh = shade * (relief[k] if relief else 1.0)
        out.append(_orient(G.poly(pts, M.tex, M.tile, sh), w))
    return out


def _face(m: str, r, y, shade=1.0) -> List[Quad]:
    """Front-facing (-Y) polygon from an (x, z) outline listed CCW seen from the front."""
    M = mat(m)
    return [G.poly([(p[0], y, p[1]) for p in r], M.tex, M.tile, shade)]


def _raised_panel(m: str, x0, z0, x1, z1, yb, h=0.03, b=0.08, shade=1.0) -> List[Quad]:
    """Raised (fielded) panel on a front face at y=yb: bevelled border + field."""
    o, i = _rect(x0, z0, x1, z1), _rect(x0 + b, z0 + b, x1 - b, z1 - b)
    return _loft(m, o, yb, i, yb - h, "front", shade, RELIEF) + _face(m, i, yb - h, shade * 1.04)


def _bezel(m: str, x0, z0, x1, z1, w, yb, h, recess=0.02, shade=1.0, sides=True) -> List[Quad]:
    """Picture-frame bezel standing ``h`` proud of the face y=yb, its reveal
    stepping back to y=yb+recess where the glass / screen sits."""
    o, i = _rect(x0, z0, x1, z1), _rect(x0 + w, z0 + w, x1 - w, z1 - w)
    yf = yb - h
    out = _loft(m, o, yb, o, yf, "out", shade) if sides else []
    out += _loft(m, o, yf, i, yf, "front", shade)
    out += _loft(m, i, yf, i, yb + recess, "in", shade, RELIEF[2:] + RELIEF[:2])
    return out


def _recess(m: str, x0, z0, x1, z1, yb, lip=0.03, shade=0.6) -> List[Quad]:
    """Opening (dispenser bay, niche, slot) on a closed body: a dark panel
    just proud of the face y=yb inside a thin inward-shaded lip (bodies are
    closed solids, so a real hole is not cut)."""
    r = _rect(x0, z0, x1, z1)
    return _loft(m, _rect(x0 - lip, z0 - lip, x1 + lip, z1 + lip), yb, r, yb - 0.004, "front", shade * 1.2,
                 RELIEF[2:] + RELIEF[:2]) + _face(m, r, yb - 0.004, shade * 0.55)


def _front_lathe(m: str, prof, x, y, z, segs=8, top=True, crease=None, shade=1.0, cap=None) -> List[Quad]:
    """Lathe whose axis points out of the front (-Y): profile = (radius, depth)."""
    return G.translate(G.rotate_axis(_lat(m, prof, 0, 0, segs, top, False, crease, shade, cap=cap), "x", 90), x, y, z)


def _side_lathe(m: str, prof, x, y, z, segs=8, top=True, crease=None, shade=1.0) -> List[Quad]:
    """Lathe whose axis points to +X (side bosses, axles)."""
    return G.translate(G.rotate_axis(_lat(m, prof, 0, 0, segs, top, False, crease, shade), "y", 90), x, y, z)


def _planar(quads: List[Quad], axes: str, u0, v0, su, sv) -> List[Quad]:
    return G.planar_uvs(quads, axes, u0, v0, su, sv)


def _sqleg(m: str, x, y, z0, z1, r0, r1, shade=1.0) -> List[Quad]:
    """Tapered square leg (4 flat sides), half-widths r0 at z0 -> r1 at z1."""
    return _lat(m, [(r0 * math.sqrt(2), z0), (r1 * math.sqrt(2), z1)], x, y, 4, False, False, shade=shade,
                smooth=False, a0=math.pi / 4, a1=math.pi / 4 + 2 * math.pi)


def _turned_leg(m: str, x, y, z0, z1, r=0.06, segs=6, shade=1.0) -> List[Quad]:
    """Turned leg: foot, slim taper, bead and a fuller collar under the top."""
    h = z1 - z0
    prof = [(r * 0.75, z0), (r * 0.65, z0 + h * 0.12), (r * 1.05, z0 + h * 0.2), (r * 0.7, z0 + h * 0.3),
            (r * 0.95, z0 + h * 0.78), (r * 1.15, z0 + h * 0.86), (r * 1.15, z1)]
    return _lat(m, prof, x, y, segs, False, False, crease=35, shade=shade)


# --------------------------------------------------------------------------
# architectural pieces
# --------------------------------------------------------------------------

def _profile_strip(m: str, prof, length: float, u_offset: float = 0.0, shade=1.0, caps: bool = True) -> List[Quad]:
    """Moulding run along +X from 0 to ``length`` in front of the wall plane
    y=0: ``prof`` = (y <= 0, z) points walked bottom -> top.  End caps are
    built from trapezoids against the wall plane so they stay convex."""
    M = mat(m)
    out: List[Quad] = []
    for (ya, za), (yb, zb) in zip(prof, prof[1:]):
        pts = [(0.0, ya, za), (length, ya, za), (length, yb, zb), (0.0, yb, zb)]
        want = (0.0, -(zb - za), (yb - ya))
        q = _orient(G.poly(pts, M.tex, M.tile, shade), want)
        q.uvs = [((p[0] + u_offset) / M.tile, (p[2] if abs(want[2]) < 0.7 else p[1]) / M.tile) for p in q.pts]
        out.append(q)
    if caps:
        for x, wx in ((0.0, -1.0), (length, 1.0)):
            for (ya, za), (yb, zb) in zip(prof, prof[1:]):
                if abs(zb - za) < 1e-9 or (abs(ya) < 1e-9 and abs(yb) < 1e-9):
                    continue
                pts = [(x, 0.0, za), (x, ya, za), (x, yb, zb), (x, 0.0, zb)]
                pts = [pt for k, pt in enumerate(pts) if pt != pts[k - 1]]
                out.append(_orient(G.poly(pts, M.tex, M.tile, shade * 0.9), (wx, 0.0, 0.0)))
    return out


def wall_segment(length: float, height: float, material: str = "wall_plaster",
                 skirting: Optional[str] = "wall_trim", cornice: Optional[str] = "cornice_white",
                 u_offset: float = 0.0) -> List[Quad]:
    """Inward-facing wall strip from (0,0) to (length,0), front = -Y.
    The plaster plane stays at y=0; the skirting board (0.4, chamfered top)
    and the crown cornice (0.5, bead + cove) stand proud of it like the
    canonical facade cornices."""
    out: List[Quad] = []
    z = 0.0
    if skirting:
        out += _profile_strip(skirting, [(0.0, 0.0), (-0.06, 0.0), (-0.06, 0.34), (0.0, 0.42)], length, u_offset, 0.85)
        z = 0.4
    top = height - (0.5 if cornice else 0.0)
    W = mat(material)
    out.append(quad_wall((0, 0), (length, 0), z, top, W.tex, W.tile, u_offset=u_offset))
    if cornice:
        out += _profile_strip(cornice, [(0.0, top), (-0.05, top), (-0.05, top + 0.06), (-0.1, top + 0.11),
                                        (-0.1, height - 0.1), (-0.16, height - 0.04), (-0.16, height),
                                        (0.0, height)], length, u_offset, 1.05)
        out = [q for q in out if not (abs(q.normal[2] - 1.0) < 1e-6 and min(p[2] for p in q.pts) >= height - 1e-6)]
    return out


@piece
def wall_4x6() -> Piece:
    q = [w.transformed((-2, 0, 0), 0) for w in wall_segment(4, 6)]
    return Piece("wall_4x6", q, [CollisionPoly([(-2, 0, 0), (2, 0, 0), (2, 0, 6), (-2, 0, 6)])],
                 (4, 0, 6), _sources("wall_plaster", "wall_trim", "cornice_white"), ["wall", "kit"])


@piece
def wall_2x6() -> Piece:
    q = [w.transformed((-1, 0, 0), 0) for w in wall_segment(2, 6)]
    return Piece("wall_2x6", q, [CollisionPoly([(-1, 0, 0), (1, 0, 0), (1, 0, 6), (-1, 0, 6)])],
                 (2, 0, 6), _sources("wall_plaster", "wall_trim", "cornice_white"), ["wall", "kit"])


@piece
def wall_panel_4x6() -> Piece:
    q = [w.transformed((-2, 0, 0), 0) for w in wall_segment(4, 6, "wall_light", "wall_trim", "cornice_vegas")]
    # dado rail + two raised wainscot panels below it (all proud of the y=0 plane)
    q += G.translate(_profile_strip("wall_trim", [(0.0, 2.0), (-0.05, 2.02), (-0.05, 2.12), (0.0, 2.16)], 4.0), -2, 0)
    for x0 in (-1.85, 0.05):
        q += _raised_panel("wall_light", x0, 0.6, x0 + 1.8, 1.85, 0.0, 0.03, 0.1, shade=0.95)
    return Piece("wall_panel_4x6", q, [CollisionPoly([(-2, 0, 0), (2, 0, 0), (2, 0, 6), (-2, 0, 6)])],
                 (4, 0, 6), _sources("wall_light", "wall_trim", "cornice_vegas"), ["wall", "kit"])


@piece
def pillar_1x1x6() -> Piece:
    """Plaster pier with chamfered arrises, a stepped wood plinth and a
    moulded cornice capital."""
    T = mat("wall_plaster")
    q = G.prism(G.rounded_rect(-0.5, -0.5, 0.5, 0.5, 0.06, 1), 0.4, 5.3, T.tex, T.tile, caps="")
    q += _mould("wall_trim", -0.5, -0.5, 0.5, 0.5, [(0.1, 0.0), (0.1, 0.26), (0.07, 0.3), (0.04, 0.33), (0.04, 0.4),
                                                      (0.0, 0.43)], top=False, shade=0.9)
    q += _mould("cornice_white", -0.5, -0.5, 0.5, 0.5, [(0.0, 5.25), (0.03, 5.28), (0.03, 5.36), (0.0, 5.39),
                                                          (0.0, 5.45), (0.06, 5.5), (0.1, 5.68), (0.1, 6.0)],
                shade=1.05)
    return Piece("pillar_1x1x6", q, box_collision(-0.5, -0.5, 0, 0.5, 0.5, 6), (1.2, 1.2, 6),
                 _sources("wall_plaster", "wall_trim", "cornice_white"), ["structure"])


DOOR_W, DOOR_H, WALL_T = 2.4, 5.0, 0.4


@piece
def doorframe_2p4x5() -> Piece:
    """Black metal frame lining a 2.4 x 5.0 opening through a 0.4 thick wall:
    jamb lining plus a moulded casing (chamfered back band) on both wall
    faces and plinth blocks at the foot.  Origin = floor centre of the
    opening; the wall runs along X."""
    j = 0.15
    hw = DOOR_W / 2
    M = mat("metal_black")
    # right post cross-section (x, y), CCW from above; edge 4 is inside the wall
    post = [(hw, 0.27), (hw, -0.27), (hw + 0.03, -0.3), (hw + 0.11, -0.3), (hw + j, -0.26), (hw + j, 0.26),
            (hw + 0.11, 0.3), (hw + 0.03, 0.3)]
    sides = [True, True, True, True, False, True, True, True]
    q = G.extrude(post, "z", 0.0, DOOR_H, M.tex, M.tile, caps="", sides=sides)
    left = [(-x, y) for x, y in reversed(post)]
    q += G.extrude(left, "z", 0.0, DOOR_H, M.tex, M.tile, caps="", sides=list(reversed(sides[:-1])) + [sides[-1]])
    # head: same section turned onto its side, (x, y) -> (y, z)
    head = [(y, DOOR_H + (x - hw)) for x, y in reversed(post)]
    q += G.extrude(head, "x", -hw - j, hw + j, M.tex, M.tile, caps="01")
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0, x1 = sorted((sx * (hw - 0.01), sx * (hw + j + 0.02)))
            y0, y1 = sorted((sy * 0.2, sy * 0.33))
            q += G.bevel_box(x0, y0, 0.0, x1, y1, 0.55, M.tex, M.tile, 0.02, shade=0.9)
    return Piece("doorframe_2p4x5", q, [], (DOOR_W + 2 * j, WALL_T, DOOR_H + j), _sources("metal_black"), ["door"])


def _door_knob(x: float, y: float, z: float, back: bool = False) -> List[Quad]:
    """Round chrome knob on a rosette (front-facing; ``back`` faces +Y)."""
    prof = [(0.09, 0.0), (0.085, 0.02), (0.03, 0.035), (0.03, 0.07), (0.075, 0.1), (0.07, 0.135), (0.0, 0.155)]
    q = _front_lathe("cornice_chrome", prof, 0, 0, 0, segs=8, top=False, crease=50)
    if back:
        q = G.rotate(q, 180)
    return G.translate(q, x, y, z)


@piece
def door_leaf_2p4x5() -> Piece:
    """Six-panel wooden door: raised panels both sides, round chrome knobs on
    rosettes, brushed kick plate, three hinge knuckles.  Carries a
    ``collision`` polygon on its front face so it can be used as the model
    of a ``Portal`` entity (the client renames ``**/collision`` after the
    portal and fires ``player-into-portal-<name>`` when the avatar sphere
    touches it)."""
    hw = DOOR_W / 2
    q = _box("wood", -hw, -0.05, 0, hw, 0.05, DOOR_H, faces="nsewt")
    rows = ((0.85, 2.0), (2.4, 3.65), (3.95, 4.78))
    one: List[Quad] = []
    for z0, z1 in rows:
        for x0, x1 in ((-hw + 0.22, -0.1), (0.1, hw - 0.22)):
            one += _raised_panel("wood", x0, z0, x1, z1, -0.05, 0.025, 0.1)
    one += _box("cornice_chrome", -hw + 0.08, -0.056, 0.06, hw - 0.08, -0.05, 0.62, faces="s", shade=0.95)
    q += one + G.rotate(one, 180)
    q += _door_knob(hw - 0.25, -0.05, 2.3) + _door_knob(-(hw - 0.25), 0.05, 2.3, back=True)
    q += _front_lathe("cornice_chrome", [(0.035, 0.0), (0.035, 0.012)], hw - 0.25, -0.05, 2.62, segs=6)  # keyhole rose
    for z in (0.5, 2.5, 4.5):
        q += _cyl("cornice_chrome", -hw - 0.02, 0.0, z - 0.2, z + 0.2, 0.04, segs=6, caps="tb")
    trigger = CollisionPoly([(-hw, -0.05, 0), (hw, -0.05, 0), (hw, -0.05, DOOR_H), (-hw, -0.05, DOOR_H)])
    return Piece("door_leaf_2p4x5", q, [], (DOOR_W, 0.1, DOOR_H), _sources("wood", "metal_black", "cornice_chrome"),
                 ["door", "portal"], portal_collision=trigger)


@piece
def door_leaf_double_4x5() -> Piece:
    """Double glass-panel lobby door (backlit panes in moulded black frames,
    chrome push bars and kick plates both sides); portal-capable."""
    hw = 2.0
    W = mat("window_bright")
    q: List[Quad] = []
    for x0, x1 in ((-hw, -0.01), (0.01, hw)):
        q += _box("metal_black", x0, -0.04, 0, x1, 0.04, DOOR_H, faces="nsewt", shade=0.9)
        one: List[Quad] = []
        gx0, gx1, gz0, gz1 = x0 + 0.2, x1 - 0.2, 0.8, DOOR_H - 0.3
        one += _bezel("metal_black", gx0 - 0.06, gz0 - 0.06, gx1 + 0.06, gz1 + 0.06, 0.08, -0.04, 0.035, -0.004)
        pane = _planar([G.poly([(gx0 + 0.02, -0.045, gz0 + 0.02), (gx1 - 0.02, -0.045, gz0 + 0.02),
                                (gx1 - 0.02, -0.045, gz1 - 0.02), (gx0 + 0.02, -0.045, gz1 - 0.02)], W.tex, W.tile)],
                       "xz", gx0 - 0.05, gz0 - 0.1, gx1 - gx0 + 0.1, gz1 - gz0 + 0.2)
        one += pane
        one += _box("cornice_chrome", x0 + 0.06, -0.046, 0.06, x1 - 0.06, -0.04, 0.62, faces="s")
        bx0, bx1 = x0 + 0.3, x1 - 0.3
        one += _tube("cornice_chrome", [(bx0, -0.04, 2.4), (bx0, -0.16, 2.4), (bx1, -0.16, 2.4), (bx1, -0.04, 2.4)],
                     0.035, 6)
        # mirror onto the back face of the same leaf
        q += one + G.translate(G.rotate(G.translate(one, -(x0 + x1) / 2, 0), 180), (x0 + x1) / 2, 0)
    trigger = CollisionPoly([(-hw, -0.06, 0), (hw, -0.06, 0), (hw, -0.06, DOOR_H), (-hw, -0.06, DOOR_H)])
    return Piece("door_leaf_double_4x5", q, [], (4.0, 0.12, DOOR_H),
                 _sources("metal_black", "window_bright", "cornice_chrome"), ["door", "portal"], portal_collision=trigger)


@piece
def window_panel_4x3() -> Piece:
    """Backlit window with panel surround: moulded wood casing, cross
    mullions (four lit panes), stone sill and a cornice head."""
    W = mat("window_bright")
    q = _box("panel_window", -2, -0.1, 0, 2, 0.0, 3, faces="s")
    q += _bezel("wall_trim", -1.75, 0.3, 1.75, 2.7, 0.12, -0.1, 0.05, -0.004, shade=0.9)
    gx0, gx1, gz0, gz1 = -1.63, 1.63, 0.42, 2.58
    for x0, x1 in ((gx0, -0.03), (0.03, gx1)):
        for z0, z1 in ((gz0, 1.47), (1.53, gz1)):
            pane = [G.poly([(x0, -0.106, z0), (x1, -0.106, z0), (x1, -0.106, z1), (x0, -0.106, z1)], W.tex, W.tile)]
            q += _planar(pane, "xz", x0, z0, x1 - x0, z1 - z0)
    q += _box("wall_trim", -0.04, -0.135, gz0, 0.04, -0.106, gz1, faces="sew", shade=0.85)
    q += _box("wall_trim", gx0, -0.135, 1.46, gx1, -0.106, 1.54, faces="stb", shade=0.85)
    q += _bb("wall_stone", -1.95, -0.24, 0.12, 1.95, -0.1, 0.3, 0.03, bottom=True)
    q += _mould("cornice_white", -1.85, -0.16, 1.85, -0.1, [(0.0, 2.7), (0.03, 2.74), (0.06, 2.84), (0.06, 2.92)],
                shade=1.05)
    return Piece("window_panel_4x3", q, [], (4, 0.12, 3), _sources("panel_window", "window_bright", "wall_trim",
                                                                    "wall_stone", "cornice_white"), ["wall", "window"])


@piece
def ceiling_light_2x2() -> Piece:
    """Round flush ceiling fixture: moulded black trim ring around a domed,
    backlit lens (lamp_lens graphic stretched once over the dome).  Origin
    at the ceiling plane (place at z = room height)."""
    L = mat("lens_bright")
    q = _lat("metal_black", [(0.76, -0.112), (0.82, -0.118), (0.9, -0.1), (0.96, -0.05), (0.96, 0.0)], segs=16,
             top=False, crease=40, shade=0.9)
    lens = G.lathe([(0.0, -0.15), (0.42, -0.143), (0.78, -0.11)], L.tex, L.tile, 0, 0, 16, False, False)
    q += _planar(lens, "xy", -0.9, -0.9, 1.8, 1.8)
    return Piece("ceiling_light_2x2", q, [], (2, 2, 0.15), _sources("lens_bright", "metal_black"), ["light", "ceiling"])


@piece
def railing_lattice_4x2() -> Piece:
    """White lattice screen (binary-alpha mask texture -> Mask shard) in a
    wooden frame: chamfered posts, moulded cap rail, bottom rail."""
    M = mat("lattice_mask")
    q: List[Quad] = []
    for x0, x1 in ((-1.95, -0.05), (0.05, 1.95)):
        q += box(x0, -0.03, 0.12, x1, 0.03, 2.0, M.tex, M.tile, faces="ns")
    for x in (-2.0, 0.0, 2.0):
        q += _bb("wood", x - 0.06, -0.06, 0.0, x + 0.06, 0.06, 2.0, 0.02, top=False)
    q += _bb("wood", -2.05, -0.08, 2.0, 2.05, 0.08, 2.15, 0.035, bottom=True)
    q += _bb("wood", -1.95, -0.045, 0.0, 1.95, 0.045, 0.12, 0.02)
    return Piece("railing_lattice_4x2", q, [CollisionPoly([(-2, 0, 0), (2, 0, 0), (2, 0, 2.15), (-2, 0, 2.15)]),
                                             CollisionPoly([(2, 0, 0), (-2, 0, 0), (-2, 0, 2.15), (2, 0, 2.15)])],
                 (4.1, 0.12, 2.15), _sources("lattice_mask", "wood"), ["railing", "mask"])


@piece
def sign_neon_4x1() -> Piece:
    """Neon fascia sign (unlit casino-tower texture, mapped once) in a
    chrome bezel on a chamfered black case with two wall brackets."""
    q = _bb("metal_black", -2, -0.1, 0, 2, 0.1, 1.0, 0.04, bottom=True, shade=0.9)
    q += _bezel("cornice_chrome", -2.0, 0.0, 2.0, 1.0, 0.09, -0.1, 0.03, 0.0, sides=False)
    N = mat("neon_panel")
    face = [G.poly([(-1.91, -0.101, 0.09), (1.91, -0.101, 0.09), (1.91, -0.101, 0.91), (-1.91, -0.101, 0.91)],
                   N.tex, N.tile)]
    q += _planar(face, "xz", -1.91, 0.09, 3.82, 0.82)
    for x in (-1.4, 1.4):
        q += _box("metal_black", x - 0.04, -0.05, 1.0, x + 0.04, 0.1, 1.08, faces="sewt", shade=0.8)
    return Piece("sign_neon_4x1", q, [], (4, 0.22, 1), _sources("metal_black", "neon_panel", "cornice_chrome"),
                 ["sign", "bright"])


@piece
def stairs_4w_6h() -> Piece:
    """Straight stair: 4 wide, rises 6 over 8 deep (12 risers of 0.5 / 0.667):
    nosed wood treads, closed plaster strings with a capping board, red
    carpet runner held by chrome stair rods.  Only visual — the client
    walks on z=0, so use for mezzanine dressing."""
    q: List[Quad] = []
    n = 12
    rise, run = 6.0 / n, 8.0 / n
    S, W, C, P = mat("stairs"), mat("wood"), mat("floor_carpet"), mat("wall_plaster")
    for i in range(n):
        y0 = i * run
        z0, z1 = i * rise, (i + 1) * rise
        q += box(-2.0, y0, z0, 2.0, y0 + run, z1 - 0.08, S.tex, S.tile, faces="s")                   # riser
        q += box(-2.02, max(0.0, y0 - 0.06), z1 - 0.08, 2.02, y0 + run, z1, W.tex, W.tile, faces="stbew")  # nosed tread
        q += box(-1.3, y0 - 0.075 if i else y0, z0 + 0.02, 1.3, y0 + run, z1 + 0.012, C.tex, C.tile, faces="st", shade=0.95)
        q += _tube("cornice_chrome", [(-1.42, y0 - 0.09 if i else y0 + 0.03, z0 + 0.06),
                                      (1.42, y0 - 0.09 if i else y0 + 0.03, z0 + 0.06)], 0.025, 4)
        for x, sgn in ((-2.0, -1.0), (2.0, 1.0)):                                                  # cut-string teeth
            tooth = [(x, y0, z0), (x, y0 + run, z1), (x, y0, z1)]
            q.append(_orient(G.poly(tooth, P.tex, P.tile), (sgn, 0.0, 0.0)))
    for x, sgn in ((-2.0, -1.0), (2.0, 1.0)):
        tri = [(x, 0.0, 0.0), (x, 8.0, 0.0), (x, 8.0, 6.0)]
        q.append(_orient(G.poly(tri, P.tex, P.tile), (sgn, 0.0, 0.0)))
        q += _slab("wood", (x + sgn * 0.03, 0.45, 0.75 * 0.45 - 0.15), (x + sgn * 0.03, 7.8, 0.75 * 7.8 - 0.15), 0.06, 0.3)
    q += _box("wall_plaster", -2, 7.95, 0, 2, 8.0, 6.0, faces="n", shade=0.8)
    return Piece("stairs_4w_6h", q, box_collision(-2, 0, 0, 2, 8, 6), (4, 8, 6),
                 _sources("stairs", "wood", "wall_plaster", "floor_carpet", "cornice_chrome"), ["structure"])


# --------------------------------------------------------------------------
# furniture / props
# --------------------------------------------------------------------------

def _counter(hw: float, front: str, panels: int, kick: str = "wall_brick_dark") -> List[Quad]:
    """Shared reception / cashier counter body (front = -Y, top at 2.2-2.4)."""
    q = _box(kick, -hw + 0.06, -0.52, 0, hw - 0.06, 0.6, 0.25, faces="sew", shade=0.7)       # recessed toe kick
    q += _box(front, -hw, -0.6, 0.25, hw, 0.6, 2.2, faces="sew")
    q += _box("wood", -hw, 0.5, 0.25, hw, 0.6, 2.2, faces="n")
    pw = (2 * hw - 0.18 * (panels + 1)) / panels
    for k in range(panels):
        x0 = -hw + 0.18 + k * (pw + 0.18)
        q += _raised_panel(front, x0, 0.45, x0 + pw, 1.95, -0.6, 0.035, 0.1, shade=1.05)
    q += _ext("wood", [(-0.6, 2.08), (-0.6, 2.2), (-0.66, 2.2)], "x", -hw, hw, caps="01", shade=0.9)   # cove under top
    q += _bb("wood", -hw - 0.1, -0.7, 2.2, hw + 0.1, 0.7, 2.4, 0.05, bottom=True)
    return q


@piece
def counter_4x1p2() -> Piece:
    """Reception counter: raised-panel shop-fascia front, recessed kick,
    chamfered wood top with a cove, service bell and guest ledger."""
    q = _counter(2.0, "panel_shop", 3)
    q += _lat("cornice_chrome", [(0.13, 2.4), (0.13, 2.42), (0.11, 2.45), (0.08, 2.52), (0.03, 2.56), (0.015, 2.6),
                                 (0.03, 2.62), (0.0, 2.63)], 1.3, -0.25, segs=10, top=False, crease=60)
    q += _bb("wall_old_white", -1.0, -0.45, 2.4, -0.3, 0.0, 2.45, 0.01, shade=1.1)                    # ledger pages
    q += _box("vinyl_red", -1.02, -0.47, 2.4, -0.28, 0.02, 2.42, faces="nsew")                         # cover
    return Piece("counter_4x1p2", q, box_collision(-2.1, -0.7, 0, 2.1, 0.7, 2.4), (4.2, 1.4, 2.4),
                 _sources("panel_shop", "wall_brick_dark", "wood", "cornice_chrome", "wall_old_white", "vinyl_red"),
                 ["furniture", "counter"])


@piece
def bed_single_2x4p4() -> Piece:
    """Single bed: square posts with ball finials, arched headboard, low
    footboard, side rails, soft rounded mattress, blanket with a turned-down
    sheet and a plump pillow."""
    q: List[Quad] = []
    for x in (-0.92, 0.92):
        q += _bb("wood", x - 0.06, -2.12, 0.35, x + 0.06, 2.2, 0.8, 0.025)                               # side rails
        for y, top in ((2.27, 2.22), (-2.12, 1.2)):
            q += _lat("wood", [(0.08 * math.sqrt(2), 0.0), (0.08 * math.sqrt(2), top - 0.1),
                               (0.1 * math.sqrt(2), top - 0.07), (0.1 * math.sqrt(2), top),
                               (0.06 * math.sqrt(2), top + 0.03)], x, y, 4, smooth=False,
                      a0=math.pi / 4, a1=math.pi / 4 + 2 * math.pi)
            q += _sph("wood", x, y, top + 0.1, 0.075, segs=6, rings=3)
    head = [(-0.86, 0.75)] + [(0.86, 0.75)] + G.arc(0.0, 1.35, 1.0, 26, 154, 6)
    q += _ext("wood", head, "y", 2.21, 2.33, caps="01", crease=30)
    q += _bb("wood", -0.86, -2.18, 0.45, 0.86, -2.06, 1.05, 0.03)                                        # footboard
    q += _raised_panel("wood", -0.7, 0.55, 0.7, 0.95, -2.18, 0.02, 0.07)
    q += _rb("wall_old_white", -0.86, -2.06, 0.75, 0.86, 2.2, 1.28, 0.1, segs=2)                       # mattress
    q += _rb("floor_carpet", -0.9, -2.1, 0.95, 0.9, 0.95, 1.36, 0.1, segs=2, shade=0.95)               # blanket
    q += _bb("wall_old_white", -0.905, 0.75, 0.97, 0.905, 1.15, 1.385, 0.05, shade=1.1)                 # sheet fold
    pillow = G.scale(_sph("wall_old_white", 0, 0, 0, 1.0, segs=8, rings=4, shade=1.1), 0.62, 0.3, 0.14)
    q += G.translate(pillow, 0, 1.72, 1.42)
    return Piece("bed_single_2x4p4", q, box_collision(-1.0, -2.2, 0, 1.0, 2.35, 2.4), (2.0, 4.55, 2.4),
                 _sources("wood", "wall_old_white", "floor_carpet"), ["furniture", "bedroom"])


@piece
def nightstand_1x1() -> Piece:
    """Bedside cabinet (tapered feet, drawer with knob, open niche) with a
    turned ceramic table lamp and a glowing shade."""
    q = _bb("wood", -0.45, -0.45, 0.2, 0.45, 0.45, 1.3, 0.03, top=False)
    q += _bb("wood", -0.5, -0.5, 1.3, 0.5, 0.5, 1.4, 0.03, bottom=True)
    for x in (-0.38, 0.38):
        for y in (-0.38, 0.38):
            q += _sqleg("wood", x, y, 0.0, 0.2, 0.035, 0.05, shade=0.85)
    q += _raised_panel("wood", -0.38, 0.86, 0.38, 1.22, -0.45, 0.025, 0.05)
    q += _sph("cornice_chrome", 0, -0.5, 1.04, 0.035, segs=6, rings=3)
    q += _recess("wood", -0.36, 0.32, 0.36, 0.74, -0.45, 0.04, shade=0.7)
    q += _lat("wall_old_white", [(0.12, 1.4), (0.17, 1.47), (0.18, 1.58), (0.12, 1.72), (0.045, 1.8), (0.035, 1.86)],
              0, 0, segs=8, top=True, crease=None)
    q += _cyl("cornice_chrome", 0, 0, 1.86, 2.0, 0.018, segs=6, caps="")
    L = mat("window_bright")
    q += _flat(G.lathe([(0.37, 1.9), (0.25, 2.4)], L.tex, L.tile, 0, 0, 10, True, False))
    q += _flat(G.disc(0, 0, 1.92, 0.33, L.tex, L.tile, 10, up=False))
    return Piece("nightstand_1x1", q, box_collision(-0.5, -0.5, 0, 0.5, 0.5, 1.4), (1, 1, 2.4),
                 _sources("wood", "cornice_chrome", "wall_old_white", "window_bright"), ["furniture", "bedroom", "light"])


@piece
def wardrobe_2x1x5() -> Piece:
    """Two-door wardrobe: plinth, raised-panel doors and sides, chrome bar
    handles, moulded crown."""
    q = _bb("wood", -1.0, -0.5, 0.0, 1.0, 0.5, 0.25, 0.03, top=False, shade=0.8)
    q += _bb("wood", -0.95, -0.45, 0.25, 0.95, 0.45, 4.7, 0.03, top=False)
    q += _mould("wood", -0.95, -0.45, 0.95, 0.45, [(0.0, 4.7), (0.015, 4.72), (0.015, 4.76), (0.05, 4.86),
                                                     (0.05, 5.0)])
    for x0, x1 in ((-0.9, -0.03), (0.03, 0.9)):
        q += _raised_panel("wood", x0, 0.45, x1, 2.2, -0.45, 0.03, 0.1)
        q += _raised_panel("wood", x0, 2.4, x1, 4.55, -0.45, 0.03, 0.1)
    q += _box("metal_black", -0.03, -0.452, 0.3, 0.03, -0.45, 4.65, faces="s", shade=0.6)
    for x in (-0.13, 0.13):
        q += _tube("cornice_chrome", [(x, -0.45, 2.15), (x, -0.53, 2.2), (x, -0.53, 2.75), (x, -0.45, 2.8)], 0.022, 5)
    side = _raised_panel("wood", -0.35, 0.45, 0.35, 2.2, -0.95, 0.025, 0.08) + \
        _raised_panel("wood", -0.35, 2.4, 0.35, 4.55, -0.95, 0.025, 0.08)
    q += G.rotate(side, 90) + G.rotate(side, -90)
    return Piece("wardrobe_2x1x5", q, box_collision(-1.0, -0.5, 0, 1.0, 0.5, 5.0), (2, 1, 5),
                 _sources("wood", "metal_black", "cornice_chrome"), ["furniture", "bedroom"])


@piece
def lamp_floor() -> Piece:
    """Standard lamp: domed weighted base, slim pole with a collar, trimmed
    glowing drum shade lit underneath."""
    q = _lat("metal_black", [(0.3, 0.0), (0.3, 0.04), (0.24, 0.09), (0.1, 0.15), (0.05, 0.2)], segs=10, top=False,
             crease=50)
    q += _cyl("metal_black", 0, 0, 0.2, 4.25, 0.035, segs=6, caps="")
    q += _lat("cornice_chrome", [(0.035, 2.12), (0.06, 2.17), (0.06, 2.23), (0.035, 2.28)], segs=6, top=False)
    L = mat("window_bright")
    q += _flat(G.lathe([(0.5, 4.22), (0.32, 4.97)], L.tex, L.tile, 0, 0, 10, True, False))
    q += _flat(G.disc(0, 0, 4.26, 0.46, L.tex, L.tile, 10, up=False))
    q += _lat("metal_black", [(0.515, 4.18), (0.515, 4.26)], segs=10, top=False, shade=0.8)
    q += _lat("metal_black", [(0.335, 4.94), (0.335, 5.0)], segs=10, top=False, shade=0.8)
    return Piece("lamp_floor", q, box_collision(-0.3, -0.3, 0, 0.3, 0.3, 5.0), (1, 1, 5),
                 _sources("metal_black", "cornice_chrome", "window_bright"), ["furniture", "light"])


@piece
def vending_machine_2x1p2x5() -> Piece:
    """Snack machine: rounded blue cabinet, lit display window with chrome
    shelves and product facings, keypad, coin slot, recessed dispenser bay."""
    q = _rb("wall_blue_panel", -1.0, -0.55, 0.15, 1.0, 0.6, 5.0, 0.12, segs=2)
    q += _box("metal_black", -0.95, -0.5, 0, 0.95, 0.55, 0.15, faces="sew", shade=0.6)
    W = mat("window_bright")
    q += _bezel("cornice_chrome", -0.88, 1.65, 0.42, 4.7, 0.07, -0.55, 0.05, -0.004)
    win = [G.poly([(-0.81, -0.556, 1.72), (0.35, -0.556, 1.72), (0.35, -0.556, 4.63), (-0.81, -0.556, 4.63)], W.tex, W.tile)]
    q += _planar(win, "xz", -0.85, 1.6, 1.24, 3.2)
    prods = ["paint_red", "paint_yellow", "paint_green", "paint_blue", "paint_cream"]
    for r, z in enumerate((1.78, 2.5, 3.22, 3.94)):
        q += _box("cornice_chrome", -0.81, -0.59, z - 0.04, 0.35, -0.556, z, faces="st")
        for c in range(5):
            x0 = -0.76 + c * 0.22
            m = prods[(r * 2 + c) % len(prods)]
            q += _box(m, x0, -0.562, z, x0 + 0.16, -0.56, z + 0.42 - 0.06 * ((r + c) % 2), faces="s")
    q += _bb("metal_black", 0.52, -0.58, 2.4, 0.88, -0.54, 4.5, 0.015, shade=0.9)
    for r in range(5):
        for c in range(2):
            x0, z0 = 0.58 + c * 0.16, 3.6 + r * 0.16
            q += _box("cornice_chrome", x0, -0.62, z0, x0 + 0.1, -0.58, z0 + 0.1, faces="sewt")
    q += _box("cornice_chrome", 0.6, -0.61, 2.95, 0.8, -0.58, 3.3, faces="sewtb")
    q += _box("metal_black", 0.66, -0.612, 3.05, 0.74, -0.61, 3.22, faces="s", shade=0.4)        # coin slot
    q += _bezel("cornice_chrome", -0.8, 0.45, 0.35, 1.25, 0.05, -0.55, 0.03, -0.004)
    q += _face("metal_black", _rect(-0.75, 0.5, 0.3, 1.2), -0.555, 0.35)
    q += _slab("wall_blue_panel", (-0.74, -0.6, 1.12), (0.29, -0.6, 1.12), 0.06, 0.12, shade=0.9)   # push flap
    L = mat("window_cool_bright")
    q += _flat(box(-0.9, -0.551, 4.78, 0.9, -0.55, 4.9, L.tex, L.tile, faces="s"), (0.5, 0.72))
    return Piece("vending_machine_2x1p2x5", q, box_collision(-1.0, -0.6, 0, 1.0, 0.6, 5.0), (2, 1.2, 5),
                 _sources("wall_blue_panel", "window_bright", "metal_black", "cornice_chrome", "window_cool_bright",
                          *prods), ["furniture", "machine", "light"])


@piece
def bench_3x1() -> Piece:
    """Park/lobby bench: cast black side frames with armrests, four chamfered
    wood seat slats and three raked back slats."""
    q: List[Quad] = []
    for x in (-1.3, 1.3):
        q += _slab("metal_black", (x, -0.38, 0.0), (x, -0.36, 1.02), 0.07, 0.08)              # front leg
        q += _slab("metal_black", (x, 0.38, 0.0), (x, 0.3, 1.02), 0.07, 0.08)                 # back leg
        q += _slab("metal_black", (x, 0.3, 0.98), (x, 0.42, 2.38), 0.07, 0.08)                # back upright
        q += _slab("metal_black", (x, -0.45, 1.0), (x, 0.36, 1.0), 0.07, 0.06)                # seat rail
        q += _slab("metal_black", (x, -0.36, 1.0), (x, -0.4, 1.62), 0.06, 0.06)               # arm post
        q += _slab("metal_black", (x, -0.48, 1.65), (x, 0.36, 1.7), 0.1, 0.06)                # armrest
        q += _sph("metal_black", x, -0.48, 1.65, 0.06, segs=6, rings=3)
    for k in range(4):
        y0 = -0.45 + k * 0.205
        q += _bb("wood", -1.5, y0, 1.03, 1.5, y0 + 0.17, 1.13, 0.025)
    tilt = -math.degrees(math.atan2(0.12, 1.4))
    for z in (0.35, 0.75, 1.15):
        s = _bb("wood", -1.5, -0.035, z, 1.5, 0.035, z + 0.2, 0.02, bottom=True)
        q += G.translate(G.rotate_axis(s, "x", tilt), 0, 0.36, 1.0)
    return Piece("bench_3x1", q, box_collision(-1.5, -0.5, 0, 1.5, 0.5, 2.4), (3, 1, 2.4),
                 _sources("wood", "metal_black"), ["furniture", "seat"])


@piece
def table_2x2() -> Piece:
    """Cafe table: chamfered wood top on an apron, turned pedestal, four
    splayed feet."""
    q = _bb("wood", -1.0, -1.0, 1.72, 1.0, 1.0, 1.85, 0.04)
    q += _box("wood", -0.9, -0.9, 1.6, 0.9, 0.9, 1.72, faces="nsewb", shade=0.75)
    q += _lat("metal_black", [(0.11, 0.1), (0.075, 0.24), (0.06, 1.0), (0.075, 1.42), (0.13, 1.53), (0.2, 1.6)],
              segs=8, top=False, crease=40)
    q += _cyl("metal_black", 0, 0, 0.0, 0.16, 0.14, segs=8, caps="t")
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        q += _slab("metal_black", (0.0, 0.0, 0.1), (0.6 * sx, 0.6 * sy, 0.035), 0.12, 0.07)
    return Piece("table_2x2", q, box_collision(-1.0, -1.0, 0, 1.0, 1.0, 1.85), (2, 2, 1.85),
                 _sources("wood", "metal_black"), ["furniture"])


@piece
def chair_1x1() -> Piece:
    """Bistro chair: chamfered seat, turned front legs, back legs sweeping
    up into a curved crest rail with three slats, side + front stretchers."""
    q = _bb("wood", -0.45, -0.45, 1.0, 0.45, 0.42, 1.12, 0.035)
    for x in (-0.37, 0.37):
        q += _lat("wood", [(0.035, 0.0), (0.05, 0.7), (0.045, 1.0)], x, -0.37, 6, False, crease=None)
        q += _tube("wood", [(x, 0.35, 0.0), (x, 0.35, 1.0), (x, 0.41, 2.25)], 0.042, 6)
        q += _slab("wood", (x, -0.37, 0.35), (x, 0.35, 0.35), 0.035, 0.05)
    q += _slab("wood", (-0.37, -0.37, 0.3), (0.37, -0.37, 0.3), 0.035, 0.05)
    arc = [(-0.44, 0.4), (-0.16, 0.44), (0.16, 0.44), (0.44, 0.4)]
    for (xa, ya), (xb, yb) in zip(arc, arc[1:]):
        q += _slab("wood", (xa, ya, 2.08), (xb, yb, 2.08), 0.06, 0.26)
    for x in (-0.18, 0.0, 0.18):
        q += _slab("wood", (x, 0.39, 1.12), (x, 0.43, 1.96), 0.035, 0.09)
    return Piece("chair_1x1", q, box_collision(-0.45, -0.45, 0, 0.45, 0.45, 2.3), (0.9, 0.9, 2.3),
                 _sources("wood"), ["furniture", "seat"])


def _frond(ang: float, r0: float, z0: float, length: float, lift: float, droop: float, w: float) -> List[Quad]:
    """One arching palm frond (two bent quads, double-sided, alpha texture)."""
    F = mat("frond")
    c, s = math.cos(ang), math.sin(ang)
    px, py = -s * w / 2, c * w / 2
    spine = [(r0, z0), (r0 + length * 0.5, z0 + lift), (r0 + length, z0 + lift - droop)]
    pts = [((c * r, s * r, z)) for r, z in spine]
    out = []
    for k in range(2):
        a, b = pts[k], pts[k + 1]
        quad = [(a[0] - px, a[1] - py, a[2]), (a[0] + px, a[1] + py, a[2]), (b[0] + px, b[1] + py, b[2]),
                (b[0] - px, b[1] - py, b[2])]
        out.append(Quad(quad, [(0, k * 0.5), (1, k * 0.5), (1, k * 0.5 + 0.5), (0, k * 0.5 + 0.5)], F.tex))
    return G.double_sided([_orient(q, (0.0, 0.0, 1.0)) for q in out])


@piece
def planter_2x2() -> Piece:
    """Round terracotta pot with a rolled rim, soil, a leafy tropical mound
    (canonical tropic_garden02) and arching palm fronds."""
    q = _lat("terracotta", [(0.62, 0.0), (0.68, 0.08), (0.88, 0.62), (0.98, 0.68), (0.98, 0.82), (0.9, 0.84)],
             segs=10, top=False, crease=40)
    q += G.disc(0, 0, 0.8, 0.9, mat("soil").tex, mat("soil").tile, 10)
    q += G.translate(G.scale(_sph("garden", 0, 0, 0, 1.0, segs=8, rings=3, lower=False), 0.8, 0.76, 0.55),
                     -0.05, 0.04, 0.78)
    q += G.translate(G.scale(_sph("garden", 0, 0, 0, 1.0, segs=6, rings=3, lower=False), 0.4, 0.4, 0.5),
                     0.28, -0.3, 1.0)
    for k in range(7):
        q += _frond(k * 2 * math.pi / 7 + 0.3, 0.08, 1.15 + 0.1 * (k % 2), 0.88, 0.75 - 0.12 * (k % 3), 0.55, 0.5)
    return Piece("planter_2x2", q, box_collision(-1.0, -1.0, 0, 1.0, 1.0, 2.2), (2, 2, 2.2),
                 _sources("terracotta", "soil", "garden", "frond"), ["prop", "plant"])


@piece
def ice_machine_2x1x4() -> Piece:
    """Motel ice machine: rounded white cabinet, neon 'ICE' header in a
    chrome bezel, recessed dispenser bay with nozzle and drip tray, button,
    louvred kick grille."""
    q = _rb("wall_old_white", -1.0, -0.5, 0.2, 1.0, 0.5, 4.0, 0.1, segs=2)
    q += _box("metal_black", -0.95, -0.45, 0, 0.95, 0.45, 0.2, faces="sew", shade=0.6)
    q += _bezel("cornice_chrome", -0.75, 3.1, 0.75, 3.7, 0.05, -0.5, 0.03, 0.0)
    L = mat("neon_tube")
    q += box(-0.7, -0.502, 3.15, 0.7, -0.5, 3.65, L.tex, L.tile, faces="s")
    q += _bezel("cornice_chrome", -0.66, 1.14, 0.66, 2.56, 0.06, -0.5, 0.03, -0.004)
    q += _face("metal_black", _rect(-0.6, 1.2, 0.6, 2.5), -0.505, 0.35)
    q += _bb("cornice_chrome", -0.5, -0.72, 1.2, 0.5, -0.5, 1.3, 0.02)
    q += _lat("cornice_chrome", [(0.0, 2.2), (0.04, 2.22), (0.07, 2.4), (0.07, 2.5)], 0, -0.6, 6, top=False)
    q += _slab("cornice_chrome", (0, -0.5, 2.47), (0, -0.6, 2.47), 0.08, 0.05)
    G_ = mat("lens_green")
    btn = [G.poly([(0.72, -0.53, 2.1), (0.86, -0.53, 2.1), (0.86, -0.53, 2.24), (0.72, -0.53, 2.24)], G_.tex, G_.tile)]
    q += _planar(btn, "xz", 0.72, 2.1, 0.14, 0.14)
    q += _box("cornice_chrome", 0.7, -0.53, 2.08, 0.88, -0.5, 2.26, faces="ewtb")
    q += _recess("metal_black", -0.75, 0.35, 0.75, 0.95, -0.5)
    for k in range(5):
        z = 0.42 + k * 0.11
        q += _slab("wall_old_white", (-0.74, -0.53, z), (0.74, -0.53, z), 0.05, 0.06, shade=0.9)
    return Piece("ice_machine_2x1x4", q, box_collision(-1.0, -0.5, 0, 1.0, 0.5, 4.0), (2, 1, 4),
                 _sources("wall_old_white", "metal_black", "neon_tube", "cornice_chrome", "lens_green"),
                 ["furniture", "machine", "light"])


@piece
def luggage_rack_1x2() -> Piece:
    """Folding luggage rack: crossed wood legs, chamfered top rails, black
    webbing straps, chrome pivot axles."""
    q: List[Quad] = []
    for y in (-0.88, 0.88):
        q += _slab("wood", (-0.44, y, 0.0), (0.44, y, 1.02), 0.06, 0.06)
        q += _slab("wood", (0.44, y + 0.07 * (1 if y < 0 else -1), 0.0),
                   (-0.44, y + 0.07 * (1 if y < 0 else -1), 1.02), 0.06, 0.06)
    q += _tube("cornice_chrome", [(0.0, -0.95, 0.51), (0.0, 0.95, 0.51)], 0.03, 6)
    for x in (-0.45, 0.45):
        q += _bb("wood", x - 0.05, -1.0, 1.0, x + 0.05, 1.0, 1.1, 0.02)
        q += _slab("wood", (x, -0.9, 0.06), (x, 0.9, 0.06), 0.05, 0.05)
    for y in (-0.6, -0.2, 0.2, 0.6):
        q += _box("metal_black", -0.42, y - 0.08, 1.07, 0.42, y + 0.08, 1.1, faces="tsn", shade=0.9)
        q += _box("metal_black", -0.5, y - 0.08, 1.06, 0.5, y + 0.08, 1.11, faces="ew", shade=0.9)
    return Piece("luggage_rack_1x2", q, box_collision(-0.5, -1.0, 0, 0.5, 1.0, 1.1), (1, 2, 1.1),
                 _sources("wood", "metal_black", "cornice_chrome"), ["furniture"])


@piece
def shelf_unit_3x1x5() -> Piece:
    """Open shelving: chamfered sides and top, recessed plinth, four shelves
    dressed with books, jars and storage boxes."""
    q = _bb("wood", -1.5, -0.5, 0.0, -1.42, 0.5, 4.85, 0.02, top=False)
    q += _bb("wood", 1.42, -0.5, 0.0, 1.5, 0.5, 4.85, 0.02, top=False)
    q += _bb("wood", -1.5, -0.5, 4.85, 1.5, 0.5, 5.0, 0.03)
    q += _box("wood", -1.42, 0.44, 0.0, 1.42, 0.5, 4.85, faces="s", shade=0.7)
    q += _box("wood", -1.42, -0.44, 0.0, 1.42, 0.4, 0.22, faces="s", shade=0.6)
    for z in (0.22, 1.35, 2.5, 3.65):
        q += _bb("wood", -1.42, -0.47, z, 1.42, 0.44, z + 0.08, 0.02, bottom=z > 0.3)
    books = ["paint_red", "paint_blue", "paint_green", "paint_cream", "wood", "paint_red", "paint_blue"]
    for shelf, z in ((0, 1.43), (1, 2.58)):
        x = -1.3 + shelf * 0.5
        for k in range(6):
            w = 0.1 + 0.03 * ((k + shelf) % 3)
            h = 0.72 + 0.08 * ((k * 2 + shelf) % 3)
            q += _box(books[(k + shelf * 3) % len(books)], x, -0.34, z, x + w, 0.22, z + h, faces="sewt",
                      shade=0.9 + 0.05 * (k % 2))
            x += w + 0.01
    for k, x in enumerate((0.55, 0.85, 1.15)):
        q += _cyl("glass_tint" if k != 1 else "wall_old_white", x, -0.1, 3.73, 4.15 - 0.05 * k, 0.12, segs=8, caps="t")
        q += _cyl("cornice_chrome", x, -0.1, 4.15 - 0.05 * k, 4.2 - 0.05 * k, 0.125, segs=8, caps="t")
    for x0 in (-1.3, -0.55):
        q += _box("panel_shop", x0, -0.35, 0.3, x0 + 0.65, 0.3, 0.95, faces="sewt", shade=0.95)
    q += _box("wall_old_white", 0.2, -0.3, 3.73, 0.36, 0.2, 4.3, faces="sewt")
    q += _box("paint_red", -1.2, -0.3, 3.73, -0.5, 0.25, 4.0, faces="sewt", shade=0.9)
    return Piece("shelf_unit_3x1x5", q, box_collision(-1.5, -0.5, 0, 1.5, 0.5, 5.0), (3, 1, 5),
                 _sources("wood", "paint_red", "paint_blue", "paint_green", "paint_cream", "glass_tint",
                          "wall_old_white", "cornice_chrome", "panel_shop"), ["furniture", "storage"])


# --------------------------------------------------------------------------
# diner pieces (derived textures: red vinyl, chrome, checker floor)
# --------------------------------------------------------------------------

@piece
def booth_4x2p4() -> Piece:
    """Two facing vinyl benches (soft cushions, rounded raked backs, black
    kick) with a chrome-banded table on a pedestal between them.  Long axis
    along X; sits against a wall at +Y (back bench) or free."""
    bench: List[Quad] = []
    back = [(-1.2, 0.25), (-0.97, 0.25), (-0.97, 1.05)] + G.arc(-1.095, 2.28, 0.1, 0.0, 180.0, 4)
    bench += _ext("vinyl_red", back, "x", -2.0, 2.0, caps="01", crease=40)
    bench += _rb("vinyl_red", -1.99, -1.0, 0.72, 1.99, -0.68, 1.1, 0.07, segs=1)
    bench += _box("vinyl_red", -2.0, -0.97, 0.25, 2.0, -0.72, 0.75, faces="new", shade=0.85)
    bench += _box("metal_black", -1.97, -1.17, 0.0, 1.97, -0.75, 0.25, faces="nsew", shade=0.7)
    q = bench + G.rotate(bench, 180)
    q += _bb("wood", -1.8, -0.55, 1.62, 1.8, 0.55, 1.72, 0.03)
    q += _box("cornice_chrome", -1.81, -0.56, 1.58, 1.81, 0.56, 1.68, faces="nsewb")
    q += _cyl("metal_black", 0, 0, 0.08, 1.58, 0.07, segs=6, caps="")
    q += _lat("cornice_chrome", [(0.42, 0.0), (0.4, 0.04), (0.12, 0.1)], 0, 0, 8, top=True)
    return Piece("booth_4x2p4", q, box_collision(-2.0, -1.2, 0, 2.0, 1.2, 2.4), (4, 2.4, 2.4),
                 _sources("vinyl_red", "metal_black", "wood", "cornice_chrome"), ["furniture", "diner", "seat"])


@piece
def bar_counter_8x1p2() -> Piece:
    """Long diner counter: worn raised-panel fascia with chrome pilaster
    strips, recessed kick, bull-nosed wood top on a chrome band, brass-rail
    style chrome foot rail on brackets."""
    q = _box("wall_brick_dark", -3.95, -0.52, 0, 3.95, 0.6, 0.25, faces="sew", shade=0.7)
    q += _box("panel_shop_worn", -4, -0.6, 0.25, 4, 0.6, 2.12, faces="sew")
    q += _box("wood", -4, 0.5, 0.25, 4, 0.6, 2.12, faces="n")
    n = 6
    pw = (8.0 - 0.16 * (n + 1)) / n
    for k in range(n):
        x0 = -4 + 0.16 + k * (pw + 0.16)
        q += _raised_panel("panel_shop_worn", x0, 0.5, x0 + pw, 1.9, -0.6, 0.03, 0.09, shade=1.05)
        if k:
            q += _box("cornice_chrome", x0 - 0.11, -0.625, 0.3, x0 - 0.05, -0.6, 2.05, faces="sew")
    q += _box("cornice_chrome", -4.1, -0.71, 2.12, 4.1, 0.71, 2.22, faces="nsewb")
    top = [(-0.7, 2.22), (0.7, 2.22), (0.7, 2.4), (-0.62, 2.4), (-0.68, 2.375), (-0.705, 2.32)]
    q += _ext("wood", top, "x", -4.1, 4.1, caps="01", crease=50)
    q += _tube("cornice_chrome", [(-3.9, -0.66, 0.45), (3.9, -0.66, 0.45)], 0.04, 8)
    for x in (-3.6, -1.2, 1.2, 3.6):
        q += _slab("cornice_chrome", (x, -0.6, 0.45), (x, -0.66, 0.45), 0.05, 0.05)
    return Piece("bar_counter_8x1p2", q, box_collision(-4.1, -0.7, 0, 4.1, 0.7, 2.4), (8.2, 1.4, 2.4),
                 _sources("panel_shop_worn", "wall_brick_dark", "cornice_chrome", "wood"), ["furniture", "diner", "counter"])


@piece
def stool_0p8() -> Piece:
    """Diner stool: puffy round vinyl seat on a chrome ring, pole with a
    footring on spokes, domed chrome base."""
    q = _planar(_lat("vinyl_red", [(0.33, 1.3), (0.39, 1.35), (0.4, 1.44), (0.36, 1.53), (0.0, 1.55)], segs=10,
                     top=False), "xy", -2.0, -2.0, 4.0, 4.0)
    q += _lat("cornice_chrome", [(0.25, 1.24), (0.34, 1.3)], segs=10, top=False)
    q += _cyl("cornice_chrome", 0, 0, 0.12, 1.25, 0.055, segs=6, caps="")
    q += _tor("cornice_chrome", 0, 0, 0.55, 0.3, 0.025, segs=10, tube=3)
    q += _slab("cornice_chrome", (-0.3, 0.0, 0.55), (0.3, 0.0, 0.55), 0.03, 0.03)
    q += _slab("cornice_chrome", (0.0, -0.3, 0.55), (0.0, 0.3, 0.55), 0.03, 0.03)
    q += _lat("cornice_chrome", [(0.35, 0.0), (0.35, 0.035), (0.2, 0.09), (0.06, 0.13)], segs=10, top=True, crease=50)
    return Piece("stool_0p8", q, box_collision(-0.4, -0.4, 0, 0.4, 0.4, 1.55), (0.8, 0.8, 1.55),
                 _sources("vinyl_red", "cornice_chrome"), ["furniture", "diner", "seat"])


@piece
def jukebox_1p6x1x4() -> Piece:
    """1940s jukebox: arched wood cabinet, pink + red neon tubes running up
    the sides and over the arch, cool-lit glass dome, selector row, chrome
    speaker grille and plinth."""
    outline = [(-0.8, 0.0), (0.8, 0.0)] + G.arc(0.0, 3.2, 0.8, 0.0, 180.0, 8)
    q = _ext("wood", outline, "y", -0.45, 0.5, caps="01", crease=30)
    q += _bb("cornice_chrome", -0.82, -0.5, 0.0, 0.82, 0.5, 0.22, 0.03)
    path = [(-0.66, -0.47, 0.3)] + [(x, -0.47, z) for x, z in G.arc(0.0, 3.2, 0.66, 180.0, 0.0, 8)] + [(0.66, -0.47, 0.3)]
    q += _tube("neon_pink", path, 0.06, 6)
    q += _tube("neon_red", [(x, -0.47, z) for x, z in G.arc(0.0, 3.2, 0.5, 180.0, 0.0, 6)], 0.04, 5)
    W = mat("window_cool_bright")
    dome = [(-0.42, 1.95), (0.42, 1.95)] + G.arc(0.0, 3.1, 0.42, 0.0, 180.0, 6)
    glass = [G.poly([(x, -0.455, z) for x, z in dome], W.tex, W.tile)]
    q += _planar(glass, "xz", -0.45, 1.9, 0.9, 1.65)
    q += _ext("paint_cream", [(-0.45, 1.55), (-0.45, 1.85), (-0.58, 1.75), (-0.58, 1.62)], "x", -0.55, 0.55,
              caps="01", sides=[True, False, True, True])
    for k in range(6):
        x0 = -0.47 + k * 0.16
        q += _box("lens_red" if k % 2 else "cornice_chrome", x0, -0.56, 1.76, x0 + 0.1, -0.5, 1.82, faces="sewt")
    q += _bezel("cornice_chrome", -0.58, 0.32, 0.58, 1.5, 0.06, -0.45, 0.03, -0.004)
    q += _box("metal_black", -0.52, -0.456, 0.38, 0.52, -0.455, 1.44, faces="s", shade=0.6)
    for k in range(7):
        x = -0.42 + k * 0.14
        q += _box("cornice_chrome", x - 0.02, -0.475, 0.38, x + 0.02, -0.456, 1.44, faces="sew")
    return Piece("jukebox_1p6x1x4", q, box_collision(-0.8, -0.5, 0, 0.8, 0.5, 4.0), (1.6, 1, 4),
                 _sources("wood", "window_cool_bright", "neon_pink", "neon_red", "cornice_chrome", "paint_cream",
                          "lens_red", "metal_black"), ["furniture", "diner", "light"])


@piece
def menu_board_4x1p2() -> Piece:
    """Backlit menu board in a chrome bezel with three columns of dark menu
    lines and red neon headings, red neon tube along the top.  Hang on a
    wall (origin = floor centre, place z=3.4)."""
    q = _bb("metal_black", -2, -0.08, 0, 2, 0.0, 1.13, 0.02, bottom=True, shade=0.9)
    W = mat("window_bright")
    q += _flat(box(-1.9, -0.082, 0.08, 1.9, -0.08, 1.05, W.tex, W.tile, faces="s"))
    q += _bezel("cornice_chrome", -1.98, 0.02, 1.98, 1.11, 0.08, -0.08, 0.02, 0.0, sides=False)
    N = mat("neon_red")
    for c in range(3):
        x0 = -1.8 + c * 1.24
        q += _flat(box(x0 + 0.15, -0.09, 0.88, x0 + 0.95, -0.085, 0.96, N.tex, N.tile, faces="s"), (0.5, 0.5))
        for r in range(4):
            z = 0.7 - r * 0.15
            q += _box("metal_black", x0, -0.088, z, x0 + 0.72 - 0.1 * (r % 2), -0.085, z + 0.05, faces="s", shade=0.5)
            q += _box("metal_black", x0 + 0.9, -0.088, z, x0 + 1.06, -0.085, z + 0.05, faces="s", shade=0.5)
    q += _tube("neon_red", [(-1.95, -0.1, 1.16), (1.95, -0.1, 1.16)], 0.035, 6)
    return Piece("menu_board_4x1p2", q, [], (4, 0.1, 1.2), _sources("metal_black", "window_bright", "neon_red",
                                                                     "cornice_chrome"), ["sign", "diner", "light"])


def _knob_row(xs, y, z, r=0.07) -> List[Quad]:
    out: List[Quad] = []
    for x in xs:
        out += _front_lathe("metal_black", [(r, 0.0), (r, 0.05), (r * 0.7, 0.075), (0.0, 0.08)], x, y, z, segs=6,
                            top=False)
    return out


@piece
def kitchen_range_4x1x3() -> Piece:
    """Diner range: twin oven doors (tinted window, chrome bezel and bar
    handle), control knobs, chrome cooktop with four burners and grates,
    tiled splashback with a chrome shelf, stock pot on a burner."""
    q = _bb("wall_old_white_worn", -2, -0.5, 0.15, 2, 0.5, 2.6, 0.04, top=False)
    q += _box("metal_black", -1.95, -0.45, 0, 1.95, 0.45, 0.15, faces="sew", shade=0.6)
    q += _bb("cornice_chrome", -2, -0.5, 2.6, 2, 0.5, 2.75, 0.03)
    for x in (-1.5, -0.5, 0.5, 1.5):
        q += _cyl("metal_black", x, 0.0, 2.75, 2.78, 0.32, segs=8, caps="t", shade=0.8)
        q += _slab("metal_black", (x - 0.32, 0.0, 2.84), (x + 0.32, 0.0, 2.84), 0.04, 0.04)
        q += _slab("metal_black", (x, -0.32, 2.84), (x, 0.32, 2.84), 0.04, 0.04)
    q += _knob_row((-1.5, -0.5, 0.5, 1.5), -0.5, 2.38)
    q += _box("metal_black", -1.95, -0.502, 2.25, 1.95, -0.5, 2.52, faces="s", shade=0.8)
    for x0, x1 in ((-1.88, -0.1), (0.1, 1.88)):
        q += _raised_panel("wall_old_white_worn", x0, 0.3, x1, 2.05, -0.5, 0.03, 0.06)
        q += _bezel("cornice_chrome", x0 + 0.25, 0.85, x1 - 0.25, 1.65, 0.05, -0.53, 0.02, 0.0, sides=False)
        q += _box("glass_tint", x0 + 0.3, -0.531, 0.9, x1 - 0.3, -0.53, 1.6, faces="s")
        q += _tube("cornice_chrome", [(x0 + 0.2, -0.53, 1.88), (x0 + 0.2, -0.64, 1.88), (x1 - 0.2, -0.64, 1.88),
                                      (x1 - 0.2, -0.53, 1.88)], 0.025, 6)
    q += _box("wall_brick", -2, 0.4, 2.75, 2, 0.5, 4.2, faces="sewt")
    q += _bb("cornice_chrome", -2, 0.12, 3.72, 2, 0.4, 3.8, 0.02, bottom=True)
    q += _lat("cornice_chrome", [(0.22, 2.84), (0.24, 2.87), (0.24, 3.15), (0.26, 3.18)], 0.5, 0.0, 8, top=False)
    q += _cyl("metal_black", 0.5, 0.0, 3.1, 3.11, 0.24, segs=8, caps="t", shade=0.5)
    return Piece("kitchen_range_4x1x3", q, box_collision(-2, -0.5, 0, 2, 0.5, 2.8), (4, 1, 4.2),
                 _sources("wall_old_white_worn", "cornice_chrome", "metal_black", "glass_tint", "wall_brick"),
                 ["furniture", "kitchen"])


@piece
def fridge_2x1x5() -> Piece:
    """Retro round-shouldered fridge in cream enamel: freezer + main door
    with chrome lever handles, badge, hinges, recessed kick grille."""
    q = _rb("paint_cream", -1.0, -0.45, 0.2, 1.0, 0.5, 5.0, 0.2, segs=2)
    q += _box("metal_black", -0.9, -0.4, 0, 0.9, 0.45, 0.2, faces="sew", shade=0.6)
    q += _box("cornice_chrome", -0.8, -0.402, 0.04, 0.8, -0.4, 0.16, faces="s")
    for z0, z1 in ((0.3, 3.55), (3.65, 4.72)):
        q += _raised_panel("paint_cream", -0.9, z0, 0.9, z1, -0.45, 0.03, 0.05, shade=1.05)
        zm, zn = (2.1, 2.9) if z1 < 4 else (3.9, 4.35)
        q += _tube("cornice_chrome", [(0.7, -0.48, zm), (0.7, -0.6, zm + 0.06), (0.7, -0.6, zn - 0.06), (0.7, -0.48, zn)],
                   0.035, 6)
        for z in (z0 + 0.2, z1 - 0.3):
            q += _box("cornice_chrome", -0.97, -0.5, z, -0.88, -0.46, z + 0.18, faces="sewtb")
    q += _box("metal_black", -0.9, -0.452, 3.55, 0.9, -0.45, 3.65, faces="s", shade=0.5)
    q += _bb("cornice_chrome", -0.3, -0.5, 3.3, 0.3, -0.47, 3.42, 0.01)
    return Piece("fridge_2x1x5", q, box_collision(-1, -0.5, 0, 1, 0.5, 5.0), (2, 1, 5),
                 _sources("paint_cream", "cornice_chrome", "metal_black"), ["furniture", "kitchen"])


def _camera(yf: float, yb: float, z0: float, z1: float, hw: float) -> List[Quad]:
    """Surveillance camera body facing -Y: rounded cream housing, black sun
    hood, chrome lens barrel with tinted glass, red record LED."""
    q = _rb("paint_cream", -hw, yf, z0, hw, yb, z1, min(0.06, (z1 - z0) / 4), segs=1, bottom=True)
    q += _box("metal_black", -hw - 0.04, yf - 0.1, z1, hw + 0.04, yb + 0.02, z1 + 0.04, faces="nsewtb", shade=0.9)
    rr = (z1 - z0) * 0.32
    q += _front_lathe("cornice_chrome", [(rr, 0.0), (rr, 0.05), (rr * 0.78, 0.065)], 0.0, yf, (z0 + z1) / 2 - 0.02,
                      segs=8, cap="glass_tint")
    L = mat("neon_red")
    q += box(hw - 0.09, yf - 0.002, z1 - 0.1, hw - 0.04, yf, z1 - 0.05, L.tex, L.tile, faces="s")
    return q


@piece
def lamppost_camera_6() -> Piece:
    """Palmview street lamp (8.5 high like the canonical posts) carrying the
    surveillance camera the canonical quest 'Trainspotting' (29220) sends
    players to: turned tapered pole on a bell base, swan-neck arm with a
    scroll brace, acorn lamp head with a lit lens; camera on a clamp
    bracket.  Outdoor dressing / MiniGameTrigger piece."""
    H = 8.5
    q = _lat("metal_black", [(0.3, 0.0), (0.3, 0.14), (0.27, 0.18), (0.2, 0.42), (0.14, 0.55), (0.13, 0.7),
                             (0.105, 3.0), (0.12, 3.05), (0.12, 3.12), (0.095, 3.17), (0.075, H - 0.3),
                             (0.09, H - 0.26), (0.09, H - 0.18), (0.05, H - 0.1), (0.0, H + 0.12)],
             segs=8, top=False, crease=40)
    q += _tube("metal_black", [(0, 0.05, H - 0.4), (0, 0.4, H - 0.1), (0, 0.9, H + 0.02), (0, 1.8, H + 0.0)], 0.05, 6)
    q += _tube("metal_black", [(0, 0.06, H - 1.1), (0, 0.35, H - 0.85), (0, 0.6, H - 0.4), (0, 0.75, H - 0.02)], 0.025, 4)
    q += _lat("metal_black", [(0.3, H - 0.36), (0.36, H - 0.28), (0.34, H - 0.15), (0.2, H - 0.04), (0.06, H + 0.04),
                              (0.0, H + 0.08)], 0, 1.8, 10, top=False, crease=50)
    L = mat("lens_bright")
    lens = G.lathe([(0.0, H - 0.46), (0.2, H - 0.44), (0.3, H - 0.36)], L.tex, L.tile, 0, 1.8, 10, False, False)
    q += _planar(lens, "xy", -0.34, 1.46, 0.68, 0.68)
    q += _tor("metal_black", 0, 0, 5.0, 0.13, 0.03, segs=8, tube=3)
    q += _slab("metal_black", (0, -0.12, 5.0), (0, -0.42, 5.0), 0.08, 0.08)
    q += _cyl("metal_black", 0, -0.42, 5.0, 5.08, 0.05, segs=6, caps="t")
    q += _camera(-0.68, -0.2, 5.08, 5.4, 0.17)
    return Piece("lamppost_camera_6", q, box_collision(-0.3, -0.3, 0, 0.3, 0.3, H), (0.7, 3.0, H + 0.12),
                 _sources("metal_black", "lens_bright", "paint_cream", "cornice_chrome", "glass_tint", "neon_red"),
                 ["prop", "outdoor", "light"])


@piece
def camera_mount() -> Piece:
    """Pole-mounted surveillance camera for existing canonical lampposts:
    place at the post position, z = 0, facing the street (-Y).  Housing at
    4.9-5.5 so it sits below the canonical lamp arm; bracket arm with a
    pan-tilt knuckle back to a clamp plate at +Y."""
    q = _camera(-0.9, -0.25, 4.95, 5.45, 0.3)
    q += _slab("metal_black", (0.0, -0.45, 4.9), (0.0, 0.3, 4.9), 0.1, 0.1)
    q += _cyl("metal_black", 0.0, -0.55, 4.85, 4.95, 0.08, segs=8, caps="tb")
    q += _bb("metal_black", -0.15, 0.3, 4.65, 0.15, 0.35, 5.2, 0.02, bottom=True)
    return Piece("camera_mount", q, [], (0.7, 1.3, 5.6),
                 _sources("metal_black", "paint_cream", "cornice_chrome", "glass_tint", "neon_red"),
                 ["prop", "outdoor", "minigame"])


@piece
def briefcase() -> Piece:
    """Loot container: rounded leather-look case (dark wood tile) with a
    chrome seam band, two latches and an arched carry handle on lugs,
    lying on the ground.  Collision box doubles as the particle volume
    (client reads the first CollisionNode)."""
    q = _rb("wood", -0.55, -0.2, 0.0, 0.55, 0.2, 0.75, 0.07, segs=2)
    C = mat("cornice_chrome")
    q += G.prism(G.rounded_rect(-0.555, -0.205, 0.555, 0.205, 0.07, 2), 0.55, 0.585, C.tex, C.tile, caps="")
    for x in (-0.3, 0.2):
        q += _box("cornice_chrome", x, -0.235, 0.5, x + 0.1, -0.2, 0.64, faces="sewtb")
    q += _tube("metal_black", [(-0.2, 0.0, 0.73), (-0.18, 0.0, 0.82), (-0.09, 0.0, 0.865), (0.09, 0.0, 0.865),
                               (0.18, 0.0, 0.82), (0.2, 0.0, 0.73)], 0.03, 6)
    for x in (-0.21, 0.21):
        q += _box("cornice_chrome", x - 0.04, -0.04, 0.74, x + 0.04, 0.04, 0.78, faces="sewtn")
    return Piece("briefcase", q, box_collision(-0.55, -0.2, 0, 0.55, 0.2, 0.9), (1.1, 0.4, 0.9),
                 _sources("wood", "cornice_chrome", "metal_black"), ["prop", "container"])


@piece
def strongbox_1x1() -> Piece:
    """Loot container: black strongbox with a chrome lid band, inset door,
    combination dial, three-spoke handle and hinge knuckles."""
    q = _rb("metal_black", -0.5, -0.5, 0.0, 0.5, 0.5, 0.86, 0.05, segs=1, shade=0.9)
    q += _bb("cornice_chrome", -0.52, -0.52, 0.84, 0.52, 0.52, 0.95, 0.03, bottom=True)
    q += _raised_panel("metal_black", -0.38, 0.1, 0.38, 0.74, -0.5, 0.02, 0.04, shade=0.95)
    q += _front_lathe("cornice_chrome", [(0.12, 0.0), (0.12, 0.03), (0.08, 0.045), (0.0, 0.05)], -0.1, -0.52, 0.45,
                      segs=10, top=False)
    for k in range(3):
        a = math.radians(90 + k * 120)
        q += _tube("cornice_chrome", [(0.2, -0.54, 0.42), (0.2 + 0.11 * math.cos(a), -0.54, 0.42 + 0.11 * math.sin(a))],
                   0.018, 4)
    q += _front_lathe("cornice_chrome", [(0.04, 0.0), (0.04, 0.06)], 0.2, -0.5, 0.42, segs=6)
    for z in (0.2, 0.55):
        q += _cyl("cornice_chrome", -0.43, -0.53, z, z + 0.14, 0.03, segs=6, caps="tb")
    return Piece("strongbox_1x1", q, box_collision(-0.52, -0.52, 0, 0.52, 0.52, 0.95), (1.04, 1.04, 0.95),
                 _sources("metal_black", "cornice_chrome"), ["prop", "container"])


# --------------------------------------------------------------------------
# casino pieces (Lawford casino palette: gold neon fascia, red carpet, chrome)
# --------------------------------------------------------------------------

@piece
def slot_machine_1x1x4() -> Piece:
    """Upright slot machine: red vinyl cabinet on a chrome plinth, glowing
    arched topper with a gold casino face, chrome reel bezel framing three
    lit reels (lens symbols), sloped button deck with lit buttons, payout
    tray, side lever with a red ball knob.  Also a CodeCracker trigger."""
    q = _box("cornice_chrome", -0.5, -0.5, 0, 0.5, 0.5, 0.3, faces="nsewt")
    V = mat("vinyl_red")
    cab = G.rounded_rect(-0.45, -0.38, 0.45, 0.45, 0.04, 1)
    q += G.extrude(cab, "z", 0.3, 3.3, V.tex, V.tile, caps="", sides=[True] * 7 + [False])
    for x0, z0, x1, z1 in ((-0.41, 0.3, 0.41, 1.75), (-0.41, 2.75, 0.41, 3.3), (-0.41, 1.75, -0.3, 2.75),
                           (0.3, 1.75, 0.41, 2.75)):
        q += _face("vinyl_red", _rect(x0, z0, x1, z1), -0.38)
    q += _face("metal_black", _rect(-0.3, 1.75, 0.3, 2.75), -0.1, 0.4)
    q += _box("cornice_chrome", -0.48, -0.41, 3.3, 0.48, 0.48, 3.36, faces="nsewt")
    arch = [(-0.45, 3.36), (0.45, 3.36)] + G.arc(0.0, 3.45, 0.45, 0.0, 180.0, 6)
    q += _ext("neon_pink", arch, "y", -0.38, 0.42, caps="1", crease=35)
    N = mat("neon_panel")
    q += _planar([G.poly([(x, -0.38, z) for x, z in arch], N.tex, N.tile)], "xz", -0.45, 3.36, 0.9, 0.54)
    q += _bezel("cornice_chrome", -0.36, 1.75, 0.36, 2.75, 0.06, -0.38, 0.04, 0.28)
    R = mat("lens_bright")
    yc, zc, Rr = 0.09, 2.25, 0.45
    for x0, x1 in ((-0.3, -0.105), (-0.095, 0.095), (0.105, 0.3)):
        for k in range(3):
            t0, t1 = math.radians(-50 + k * 100 / 3), math.radians(-50 + (k + 1) * 100 / 3)
            pa = (x0, yc - Rr * math.cos(t0), zc + Rr * math.sin(t0))
            pb = (x1, yc - Rr * math.cos(t0), zc + Rr * math.sin(t0))
            pc = (x1, yc - Rr * math.cos(t1), zc + Rr * math.sin(t1))
            pd = (x0, yc - Rr * math.cos(t1), zc + Rr * math.sin(t1))
            n0, n1 = (0.0, -math.cos(t0), math.sin(t0)), (0.0, -math.cos(t1), math.sin(t1))
            q.append(Quad([pa, pb, pc, pd], [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)], R.tex, vnormals=[n0, n0, n1, n1]))
    deck = [(-0.5, 1.3), (-0.38, 1.2), (-0.38, 1.47), (-0.5, 1.4)]
    q += _ext("metal_black", deck, "x", -0.42, 0.42, caps="01", sides=[True, False, True, True])
    for k, m in enumerate(("lens_red", "lens_bright", "lens_green")):
        x0 = -0.3 + k * 0.22
        q += _box("cornice_chrome", x0, -0.47, 1.4, x0 + 0.14, -0.41, 1.47, faces="sew")
        M = mat(m)
        q += _planar([G.poly([(x0, -0.47, 1.47), (x0 + 0.14, -0.47, 1.47), (x0 + 0.14, -0.41, 1.47),
                              (x0, -0.41, 1.47)], M.tex, M.tile)], "xy", x0, -0.47, 0.14, 0.06)
    q += _recess("metal_black", -0.24, 0.6, 0.24, 0.9, -0.38)
    q += _box("cornice_chrome", -0.28, -0.48, 0.44, 0.28, -0.38, 0.54, faces="stew")
    q += _side_lathe("cornice_chrome", [(0.11, 0.0), (0.1, 0.04), (0.06, 0.07), (0.0, 0.075)], 0.45, 0.0, 1.65,
                     segs=6, top=False)
    q += _tube("cornice_chrome", [(0.5, 0.0, 1.66), (0.53, 0.0, 2.42)], 0.025, 6)
    q += _sph("vinyl_red", 0.53, 0.0, 2.48, 0.08, segs=6, rings=4, shade=1.1)
    return Piece("slot_machine_1x1x4", q, box_collision(-0.5, -0.5, 0, 0.5, 0.5, 3.9), (1.1, 1, 3.9),
                 _sources("cornice_chrome", "vinyl_red", "neon_pink", "neon_panel", "lens_bright", "lens_red",
                          "lens_green", "metal_black"),
                 ["furniture", "casino", "light", "minigame"])


@piece
def card_table_4x2p4() -> Piece:
    """Half-moon blackjack table: green felt with betting spots, padded red
    vinyl bolster around the curve, wood apron on turned legs, chrome
    dealer edge, chip tray with chip stacks, card shoe.  Dealer side is +Y."""
    cy, a, b = 1.15, 1.88, 2.38
    F = mat("floor_carpet_green")
    half = [(a * math.cos(t), cy + b * math.sin(t)) for t in [math.pi + math.pi * k / 12 for k in range(13)]]
    felt = [(x * 0.96, cy + (y - cy) * 0.97) for x, y in half]
    q = [G.poly([(x, y, 1.62) for x, y in felt], F.tex, F.tile, 1.0, "xy")]
    W = mat("wood")
    q += G.prism(half, 1.3, 1.62, W.tex, W.tile, caps="b")
    V = mat("vinyl_red")
    r = 0.12
    prof = [((a - 0.02) + r * math.cos(t), 1.73 + r * math.sin(t)) for t in [-math.pi + 2 * math.pi * k / 6 for k in range(7)]]
    rail = G.lathe(prof, V.tex, V.tile, 0, cy, 10, False, False, a0=math.pi, a1=2 * math.pi)
    q += G.scale(rail, 1.0, b / a, 1.0, (0.0, cy, 0.0))
    for sx in (-1, 1):
        ring = [(sx * ((a - 0.02) + r * math.cos(t)), cy, 1.73 + r * math.sin(t))
                for t in [-math.pi + 2 * math.pi * k / 6 for k in range(6)]]
        q.append(_orient(G.poly(ring, V.tex, V.tile), (0.0, 1.0, 0.0)))
    q += _box("cornice_chrome", -1.86, 1.08, 1.5, 1.86, 1.18, 1.68, faces="nstb")
    for k in range(5):
        t = math.pi + math.pi * (k + 1) / 6
        q += G.disc(1.25 * math.cos(t), cy + 1.6 * math.sin(t), 1.625, 0.13, mat("wall_old_white").tex, 1.0, 8)
    q += _bb("cornice_chrome", -0.5, 0.82, 1.62, 0.5, 1.08, 1.7, 0.02)
    chips = ["paint_red", "paint_blue", "paint_green", "paint_cream", "paint_red"]
    for k, m in enumerate(chips):
        q += _cyl(m, -0.4 + k * 0.2, 0.95, 1.7, 1.74 + 0.02 * (k % 3), 0.06, segs=5, caps="t")
    q += _bb("metal_black", 0.9, 0.78, 1.62, 1.22, 1.06, 1.76, 0.02)
    for x, y in ((-1.3, 0.8), (1.3, 0.8), (-0.75, -0.65), (0.75, -0.65)):
        q += _turned_leg("wood", x, y, 0.0, 1.3, 0.075, segs=6)
    return Piece("card_table_4x2p4", q, box_collision(-2.0, -1.35, 0, 2.0, 1.2, 1.85), (4, 2.55, 1.85),
                 _sources("floor_carpet_green", "wood", "vinyl_red", "cornice_chrome", "wall_old_white",
                          "metal_black", *chips), ["furniture", "casino"])


@piece
def roulette_table_6x2p6() -> Piece:
    """Roulette table: felt with a chalk-line betting grid, padded front rail,
    and a real lathed wheel at +X — wood bowl rim, chrome ball track,
    alternating red/black pocket ring, wood rotor cone and a chrome spindle
    with a cross handle."""
    F = mat("floor_carpet_green")
    q = _bb("wood", -3.0, -1.3, 1.3, 3.0, 1.3, 1.7, 0.04, bottom=True)
    q += box(-2.9, -1.2, 1.7, 1.2, 1.2, 1.705, F.tex, F.tile, faces="t")
    Wl = mat("wall_old_white")
    for k in range(4):
        y = -0.6 + k * 0.45
        q += box(-2.6, y - 0.015, 1.706, 0.8, y + 0.015, 1.707, Wl.tex, Wl.tile, faces="t")
    for k in range(13):
        x = -2.6 + k * (3.4 / 12)
        q += box(x - 0.015, -0.6, 1.706, x + 0.015, 0.75, 1.707, Wl.tex, Wl.tile, faces="t")
    q += box(-2.6, -1.0, 1.706, 0.8, -0.97, 1.707, Wl.tex, Wl.tile, faces="t")
    rail = [(-1.42, 1.6), (-1.3, 1.6), (-1.3, 1.85), (-1.38, 1.83), (-1.44, 1.77), (-1.45, 1.69)]
    q += _ext("vinyl_red", rail, "x", -3.0, 3.0, caps="01", crease=50)
    cx = 2.1
    q += _lat("wood", [(0.85, 1.7), (0.85, 1.92), (0.8, 1.97), (0.72, 1.97)], cx, 0.0, 16, top=False, crease=50)
    q += _lat("cornice_chrome", [(0.72, 1.97), (0.66, 1.91), (0.58, 1.875)], cx, 0.0, 16, top=False)
    for k in range(16):
        m = "paint_red" if k % 2 else "metal_black"
        a0 = 2 * math.pi * k / 16
        q += _lat(m, [(0.58, 1.875), (0.42, 1.9)], cx, 0.0, 1, top=False, a0=a0, a1=a0 + 2 * math.pi / 16)
    q += _lat("wood", [(0.42, 1.9), (0.3, 1.96), (0.12, 2.0)], cx, 0.0, 16, top=False)
    q += _lat("cornice_chrome", [(0.12, 2.0), (0.08, 2.03), (0.05, 2.1), (0.03, 2.28), (0.05, 2.34), (0.0, 2.38)],
              cx, 0.0, 8, top=False, crease=50)
    q += _tube("cornice_chrome", [(cx - 0.22, 0.0, 2.16), (cx + 0.22, 0.0, 2.16)], 0.02, 4)
    q += _tube("cornice_chrome", [(cx, -0.22, 2.16), (cx, 0.22, 2.16)], 0.02, 4)
    for x in (-2.75, 2.75):
        for y in (-1.05, 1.05):
            q += _sqleg("metal_black", x, y, 0.0, 1.3, 0.06, 0.1)
    return Piece("roulette_table_6x2p6", q, box_collision(-3.0, -1.45, 0, 3.0, 1.3, 2.5), (6, 2.75, 2.5),
                 _sources("floor_carpet_green", "wood", "vinyl_red", "cornice_chrome", "metal_black", "paint_red",
                          "wall_old_white"), ["furniture", "casino"])


@piece
def stage_platform_8x4() -> Piece:
    """Low show stage: wood plinth with raised apron panels and inset lens
    footlights, recessed neon channel under a rounded wood lip, carpet top."""
    q = _mould("wood", -3.9, -1.9, 3.9, 1.9, [(0.1, 0.0), (0.1, 0.45), (0.06, 0.45)], top=False)
    q += _mould("neon_tube", -3.9, -1.9, 3.9, 1.9, [(0.06, 0.45), (0.06, 0.6)], top=False)
    q += _mould("wood", -3.9, -1.9, 3.9, 1.9, [(0.06, 0.6), (0.1, 0.62), (0.1, 0.76), (0.08, 0.8), (0.0, 0.81)],
                top=False)
    q += _box("floor_carpet", -3.9, -1.9, 0.8, 3.9, 1.9, 0.81, faces="t")
    L = mat("lens_bright")
    for k in range(4):
        x0 = -3.85 + k * 1.95
        q += _raised_panel("wood", x0 + 0.25, 0.06, x0 + 1.45, 0.4, -2.0, 0.02, 0.05)
    for k in range(5):
        x = -3.9 + k * 1.95
        x = max(-3.75, min(3.75, x))
        lens = G.disc(0, 0, 0, 0.1, L.tex, L.tile, 8)
        lens = G.translate(G.rotate_axis(lens, "x", 90), x, -2.005, 0.23)
        q += _planar(lens, "xz", x - 0.1, 0.13, 0.2, 0.2)
    return Piece("stage_platform_8x4", q, box_collision(-4, -2, 0, 4, 2, 0.81), (8, 4, 0.81),
                 _sources("wood", "floor_carpet", "neon_tube", "lens_bright"), ["structure", "casino", "light"])


@piece
def cashier_cage_4x1p2() -> Piece:
    """Cashier window: panelled counter, white lattice screen between turned
    chrome posts, chrome-framed teller opening with a deal tray, chrome
    cornice."""
    q = _counter(2.0, "panel_shop", 3)
    M = mat("lattice_mask")
    for x0, x1 in ((-1.94, -0.62), (0.62, 1.94)):
        q += box(x0, -0.03, 2.4, x1, 0.03, 5.0, M.tex, M.tile, faces="ns")
    q += box(-0.62, -0.03, 3.62, 0.62, 0.03, 5.0, M.tex, M.tile, faces="ns")
    q += _tube("cornice_chrome", [(-0.6, 0.0, 2.4), (-0.6, 0.0, 3.6), (0.6, 0.0, 3.6), (0.6, 0.0, 2.4)], 0.04, 6)
    q += _bb("cornice_chrome", -0.4, -0.2, 2.4, 0.4, 0.2, 2.44, 0.015)
    for x in (-2.0, 2.0):
        q += _lat("cornice_chrome", [(0.08, 2.4), (0.06, 2.5), (0.045, 2.6), (0.045, 4.85), (0.07, 4.95), (0.07, 5.0)],
                  x, 0.0, 6, top=False, crease=40)
    q += _mould("cornice_chrome", -2.05, -0.04, 2.05, 0.04, [(0.0, 5.0), (0.04, 5.04), (0.04, 5.14), (0.0, 5.2)])
    return Piece("cashier_cage_4x1p2", q, box_collision(-2.1, -0.7, 0, 2.1, 0.7, 5.2), (4.2, 1.4, 5.2),
                 _sources("panel_shop", "wall_brick_dark", "wood", "lattice_mask", "cornice_chrome"),
                 ["furniture", "casino", "counter", "mask"])


@piece
def casino_pillar_1p2x9() -> Piece:
    """Tall hall column: chamfered grey casino panelling on a stepped chrome
    base, gold neon band between chrome astragals, flared cornice_vegas
    capital."""
    P = mat("wall_panel")
    q = G.prism(G.rounded_rect(-0.6, -0.6, 0.6, 0.6, 0.1, 1), 0.45, 7.5, P.tex, P.tile, caps="")
    q += _mould("cornice_chrome", -0.6, -0.6, 0.6, 0.6, [(0.15, 0.0), (0.15, 0.22), (0.12, 0.26), (0.1, 0.34),
                                                           (0.04, 0.4), (0.0, 0.46)], top=False)
    q += _mould("cornice_chrome", -0.6, -0.6, 0.6, 0.6, [(0.0, 7.5), (0.1, 7.52), (0.1, 7.62), (0.08, 7.64)],
                top=False)
    N = mat("neon_panel")
    q += G.prism(G.rounded_rect(-0.68, -0.68, 0.68, 0.68, 0.08, 1), 7.64, 8.56, N.tex, N.tile, caps="")
    q += _mould("cornice_chrome", -0.6, -0.6, 0.6, 0.6, [(0.08, 8.56), (0.1, 8.58), (0.1, 8.66), (0.02, 8.7)],
                top=False)
    q += _mould("cornice_vegas", -0.6, -0.6, 0.6, 0.6, [(0.02, 8.7), (0.06, 8.74), (0.15, 8.86), (0.15, 9.0)],
                shade=1.05)
    return Piece("casino_pillar_1p2x9", q, box_collision(-0.6, -0.6, 0, 0.6, 0.6, 9.0), (1.5, 1.5, 9),
                 _sources("wall_panel", "neon_panel", "cornice_vegas", "cornice_chrome"), ["structure", "casino", "light"])


@piece
def chandelier_3x3() -> Piece:
    """Hanging chandelier: ceiling canopy and rod, turned chrome urn, two
    chrome hoops (tori), six curved arms with candle cups and glowing bulbs,
    a skirt of crystal drops and a pink neon finial.  Origin at the ceiling
    plane; hangs 1.6 down."""
    q = _lat("cornice_chrome", [(0.0, -0.1), (0.2, -0.085), (0.28, -0.03), (0.28, 0.0)], segs=8, top=False)
    q += _cyl("metal_black", 0, 0, -0.62, -0.08, 0.03, segs=6, caps="")
    q += _lat("cornice_chrome", [(0.0, -1.22), (0.13, -1.17), (0.18, -1.03), (0.1, -0.88), (0.13, -0.74), (0.04, -0.62)],
              segs=8, top=False)
    q += _tor("cornice_chrome", 0, 0, -0.86, 1.3, 0.05, segs=12, tube=3)
    q += _tor("cornice_chrome", 0, 0, -1.05, 0.75, 0.04, segs=10, tube=3)
    W, C = mat("window_bright"), mat("window_cool_bright")
    for k in range(6):
        a = k * math.pi / 3
        c, s = math.cos(a), math.sin(a)
        q += _tube("cornice_chrome", [(0.15 * c, 0.15 * s, -0.95), (0.75 * c, 0.75 * s, -1.06), (1.3 * c, 1.3 * s, -0.86)],
                   0.025, 4)
        x, y = 1.3 * c, 1.3 * s
        q += _lat("cornice_chrome", [(0.04, -0.86), (0.09, -0.8)], x, y, 6, top=True)
        q += _flat(G.lathe([(0.0, -0.8), (0.065, -0.7), (0.0, -0.57)], W.tex, W.tile, x, y, 6, False, False))
    for k in range(12):
        a = (k + 0.5) * math.pi / 6
        x, y = 1.3 * math.cos(a), 1.3 * math.sin(a)
        q += _flat(G.lathe([(0.0, -1.12 - 0.06 * (k % 2)), (0.05, -1.0), (0.0, -0.9)], C.tex, C.tile, x, y, 3, False,
                           False), (0.5, 0.6))
    q += _sph("neon_pink", 0, 0, -1.32, 0.1, segs=6, rings=3)
    return Piece("chandelier_3x3", q, [], (3, 3, 1.6),
                 _sources("metal_black", "cornice_chrome", "window_bright", "window_cool_bright", "neon_pink"),
                 ["light", "ceiling", "casino"])


@piece
def rope_barrier_4() -> Piece:
    """Two weighted chrome stanchions with ball finials and a sagging red
    vinyl rope between them."""
    q: List[Quad] = []
    for x in (-1.9, 1.9):
        q += _lat("cornice_chrome", [(0.25, 0.0), (0.25, 0.04), (0.1, 0.12), (0.035, 0.2), (0.035, 1.78), (0.06, 1.84)],
                  x, 0.0, 8, top=True, crease=50)
        q += _sph("cornice_chrome", x, 0.0, 1.92, 0.08, segs=6, rings=4)
    path = []
    for k in range(9):
        t = k / 8
        x = -1.84 + 3.68 * t
        path.append((x, 0.0, 1.62 - 0.3 * (1 - (2 * t - 1) ** 2)))
    q += _tube("vinyl_red", path, 0.05, 6)
    return Piece("rope_barrier_4", q, [CollisionPoly([(-2.0, 0, 0), (2.0, 0, 0), (2.0, 0, 2.0), (-2.0, 0, 2.0)]),
                                       CollisionPoly([(2.0, 0, 0), (-2.0, 0, 0), (-2.0, 0, 2.0), (2.0, 0, 2.0)])],
                 (4.3, 0.5, 2.0), _sources("cornice_chrome", "vinyl_red"), ["prop", "casino"])


_CASINO_PIECES = ["doorframe_2p4x5", "door_leaf_2p4x5", "door_leaf_double_4x5", "ceiling_light_2x2", "sign_neon_4x1",
                  "casino_pillar_1p2x9", "chandelier_3x3", "slot_machine_1x1x4", "card_table_4x2p4", "roulette_table_6x2p6",
                  "stage_platform_8x4", "cashier_cage_4x1p2", "rope_barrier_4", "bar_counter_8x1p2", "stool_0p8",
                  "chair_1x1", "table_2x2", "planter_2x2", "bench_3x1", "strongbox_1x1"]


_MOTEL_PIECES = ["wall_4x6", "wall_2x6", "wall_panel_4x6", "pillar_1x1x6", "doorframe_2p4x5", "door_leaf_2p4x5",
                 "door_leaf_double_4x5", "window_panel_4x3", "ceiling_light_2x2", "railing_lattice_4x2", "sign_neon_4x1",
                 "stairs_4w_6h", "counter_4x1p2", "bed_single_2x4p4", "nightstand_1x1", "wardrobe_2x1x5", "lamp_floor",
                 "vending_machine_2x1p2x5", "bench_3x1", "table_2x2", "chair_1x1", "planter_2x2", "ice_machine_2x1x4",
                 "luggage_rack_1x2", "shelf_unit_3x1x5"]
_DINER_PIECES = ["doorframe_2p4x5", "door_leaf_2p4x5", "door_leaf_double_4x5", "ceiling_light_2x2", "sign_neon_4x1",
                 "pillar_1x1x6", "booth_4x2p4", "bar_counter_8x1p2", "stool_0p8", "jukebox_1p6x1x4", "menu_board_4x1p2",
                 "kitchen_range_4x1x3", "fridge_2x1x5", "shelf_unit_3x1x5", "table_2x2", "chair_1x1", "planter_2x2",
                 "lamppost_camera_6", "camera_mount", "briefcase", "strongbox_1x1"]

KIT_FAMILIES: Dict[str, Dict[str, object]] = {
    "kit_lawford_motel": {
        "description": "Lawford low-rise interior kit (motels, diners, offices). Derived from the "
                       "cc_scene_lawford2 plaster/carpet/neon palette with curam wood + metal accents.",
        "pieces": sorted(_MOTEL_PIECES),
        "default_room_style": {
            "wall": "wall_plaster", "skirting": "wall_trim", "cornice": "cornice_white",
            "floor": "floor_carpet", "ceiling": "wall_light",
        },
    },
    "kit_lawford_diner": {
        "description": "Lawford diner/cafe kit: booths, counter, stools, jukebox, kitchen line, and the Palmview "
                       "camera lamppost. Uses derived textures (red vinyl, chrome, checker floor) built from "
                       "canonical tiles by texture_variants.py.",
        "pieces": sorted(_DINER_PIECES),
        "default_room_style": {
            "wall": "wall_cream", "skirting": "vinyl_red", "cornice": "cornice_chrome",
            "floor": "floor_checker", "ceiling": "wall_light",
        },
    },
    "kit_lawford_casino": {
        "description": "Lawford casino hall kit: slot machines, card/roulette tables, stage, cashier cage, tall neon "
                       "columns and chandeliers. Palette = canonical wall_casino_tower02/07_bright, red carpet, "
                       "cornice_vegas plus derived green felt / red vinyl / chrome.",
        "pieces": sorted(_CASINO_PIECES),
        "default_room_style": {
            "wall": "wall_panel", "skirting": "vinyl_red", "cornice": "cornice_vegas",
            "floor": "floor_carpet", "ceiling": "wall_blue",
        },
    },
}


# --------------------------------------------------------------------------
# model locations + extension modules
# --------------------------------------------------------------------------

def model_subdir(kit: str) -> str:
    """'indoor' (default) or 'outdoor' — families may set ``"models_dir"``."""
    fam = KIT_FAMILIES.get(kit, {})
    return str(fam.get("models_dir", "indoor"))


def model_cfg(kit: str, piece_name: str) -> str:
    """Repo-relative StaticModel config path of a built kit piece."""
    return f"data/models/world/{model_subdir(kit)}/{kit}/{piece_name}.ini"


# Extension modules register extra pieces (@piece), materials (MATERIALS[...])
# and families (KIT_FAMILIES[...]) on import.  They import this module, so
# they are loaded last, once everything above is defined.
import importlib as _importlib  # noqa: E402
import os as _os  # noqa: E402

for _mod in ("kits_street", "kits_interior2", "kits_objects"):
    if _os.path.exists(_os.path.join(_os.path.dirname(__file__), _mod + ".py")):
        _importlib.import_module(_mod)
