"""kit_lawford_street — outdoor street furniture for the Lawford / Palmview
(Vegas desert-suburb) hubs.

Extension module for :mod:`kits` (imported from the hook at the bottom of
``kits.py``): registers pieces with ``kits.piece``, materials in
``kits.MATERIALS`` and the family in ``kits.KIT_FAMILIES`` with
``"models_dir": "outdoor"`` so ``kit_builder.py`` writes
``data/models/world/outdoor/kit_lawford_street/``.

Built from the smooth primitives in :mod:`geom` (lathes, tubes, bevels,
double-sided foliage).  Every surface is a canonical ``.txo`` or a variant
derived from one by ``texture_variants.py``: the cars wear the canonical
vehicle sheets cut out of the Lawford palette atlases (the same art as the
parked cars baked into the Lawford shards), the palms use the canonical frond
tile with a derived ``_plant`` alpha and ``palmbark01`` trunks, lamp globes and
signal lenses are the canonical traffic-light lamp (``_bright`` => unlit).

Conventions (kits.py): Z-up, 1 unit ~ 0.45 m (avatar 4.0 tall), origin at
floor centre, front faces -Y at heading 0, walls-only collision (nothing for
small things the player can brush past).  Every piece carries one or more
``placement:<class>`` tags (sidewalk, plaza, parking, park, roadside,
shopfront, curb, intersection) for automated placers.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

import kits
from kits import Material, Piece, piece
import geom
from geom import (bevel_box, cylinder, disc, double_sided, frustum, lathe, poly, prism, regular_polygon,
                  rotate, rounded_rect, slab, sphere, torus, translate, tube)
from sm_common import CollisionPoly, Quad, Vec, box, box_collision, v_add, v_cross, v_len, v_norm, v_sub

KIT = "kit_lawford_street"

# --------------------------------------------------------------------------
# materials
# --------------------------------------------------------------------------

_M = {
    # canonical
    "st_bark":        Material("palmbark01", 2.0, "lawford2", "canonical palm trunk bark (shards' palms)"),
    "st_concrete":    Material("floor_concrete01", 2.0, "lawford2/stimato"),
    "st_stone":       Material("wall_stone14_01", 1.5, "lawford2", "white stone"),
    "st_sandstone":   Material("floor_sidewalk03", 2.0, "lawford2", "beige slabs"),
    "st_metal":       Material("metal_black_02", 40.0, "curam", "flat black metal"),
    "st_steel":       Material("ship_metal_hull01", 4.0, "stimato", "grey painted metal"),
    "st_chrome":      Material("cornice_chrome01", 2.0, "derived<cornice_grey01", "chrome"),
    "st_wood":        Material("wall_wood_old", 3.0, "curam", "dark aged wood"),
    "st_window":      Material("panel_window01", 1.0, "lawford2", "white gradient panel"),
    "st_glow":        Material("window_04_bright", 2.0, "lawford2", "warm backlit pane"),
    "st_screen":      Material("window_04_cool_bright", 2.0, "derived<window_04_bright", "cool lit screen"),
    "st_neon_cyan":   Material("lightsnake_01_1_bright", 1.0, "lawford2", "cyan neon"),
    "st_neon_red":    Material("lightsnake_01_1_red_bright", 1.0, "derived<lightsnake_01_1_bright"),
    "st_neon_pink":   Material("lightsnake_01_1_pink_bright", 1.0, "derived<lightsnake_01_1_bright"),
    "st_neon_gold":   Material("wall_casino_tower07_bright", 6.0, "lawford2", "gold casino neon"),
    "st_garden":      Material("tropic_garden02", 4.0, "lawford2", "tropical leaves"),
    "st_soil":        Material("floor_soil_02", 2.0, "lawford2"),
    "st_terracotta":  Material("wall04", 1.0, "lawford2", "pink plaster (planter pots)"),
    "st_vinyl_red":   Material("wall_panel_red02", 4.0, "derived<wall_panel_blue02"),
    # derived (texture_variants.py: crops of canonical atlas art / recolours)
    "st_frond":       Material("palm_frond01_plant", 1.0, "derived<lawford2 palette 3cmlc_1 frond tile", "dual alpha frond"),
    "st_bark_smooth": Material("palm_bark02", 2.0, "derived<lawford2 palette 3cmlc_1 trunk tile"),
    "st_lens":        Material("lamp_lens01_bright", 1.0, "derived<lawford2 palette traffic lamp", "unlit"),
    "st_lens_red":    Material("lamp_lens01_red_bright", 1.0, "derived<lamp_lens01_bright"),
    "st_lens_green":  Material("lamp_lens01_green_bright", 1.0, "derived<lamp_lens01_bright"),
    "st_sign_p":      Material("sign_parking01", 1.0, "derived<lawford2 palette 'P' sign"),
    "st_sign_poker":  Material("sign_poker01", 1.0, "derived<lawford2 palette POKER sign"),
    "st_sign_nevada": Material("sign_nevada01", 1.0, "derived<lawford2 palette Nevada Hotel sign"),
    "st_billboard":   Material("billboard_palmview01", 1.0, "derived<lawford2 alpha palette 'Palmview Pictures'"),
    "st_paint_red":   Material("paint_red01", 4.0, "derived<ship_metal_hull01"),
    "st_paint_blue":  Material("paint_blue01", 4.0, "derived<ship_metal_hull01"),
    "st_paint_green": Material("paint_green01", 4.0, "derived<ship_metal_hull01"),
    "st_paint_yellow": Material("paint_yellow01", 4.0, "derived<ship_metal_hull01"),
    "st_paint_cream": Material("paint_cream01", 4.0, "derived<ship_metal_hull01"),
    "st_awning_red":  Material("awning_stripe_red01", 2.0, "derived<wall_old_white01", "striped fabric"),
    "st_awning_green": Material("awning_stripe_green01", 2.0, "derived<wall_old_white01"),
    "st_awning_blue": Material("awning_stripe_blue01", 2.0, "derived<wall_old_white01"),
    "st_glass":       Material("glass_tint01", 2.0, "derived<panel_window01", "dark tinted glass"),
    "st_water":       Material("water_pool01", 4.0, "derived<lawford2 palette 3cmlc_2 pool water"),
    "car_wagon_tan":  Material("car_wagon_tan01", 1.0, "derived<lawford2 palette 3cmlc_1 wagon sheet"),
    "car_wagon_teal": Material("car_wagon_teal01", 1.0, "derived<car_wagon_tan01"),
    "car_wagon_red":  Material("car_wagon_red01", 1.0, "derived<car_wagon_tan01"),
    "car_suv_silver": Material("car_suv_silver01", 1.0, "derived<lawford2 palette 3cmlc_1 SUV sheet"),
    "car_suv_black":  Material("car_suv_black01", 1.0, "derived<car_suv_silver01"),
    "car_truck_red":  Material("car_truck_red01", 1.0, "derived<lawford2 palette 3cmlc_2 truck sheet"),
    "car_truck_blue": Material("car_truck_blue01", 1.0, "derived<car_truck_red01"),
}
kits.MATERIALS.update(_M)


def T(m: str) -> Tuple[str, float]:
    M = kits.MATERIALS[m]
    return M.tex, M.tile


def _src(*names: str) -> List[str]:
    return kits._sources(*names)


def _mats(quads: List[Quad]) -> List[str]:
    rev = {}
    for k, M in kits.MATERIALS.items():
        rev.setdefault(M.tex, k)
    return sorted({rev[q.tex] for q in quads if q.tex in rev})


def _P(name, quads, coll, size, tags) -> Piece:
    return Piece(name, quads, coll, size, _src(*_mats(quads)), tags)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _orient(pts: Sequence[Vec], uvs, tex: str, away_from: Optional[Vec] = None, toward: Optional[Vec] = None,
            shade: float = 1.0, vnormals=None) -> Quad:
    """Quad with explicit UVs whose winding is flipped if needed so the face
    normal points away from ``away_from`` (a point) or along ``toward``."""
    q = Quad(list(pts), list(uvs), tex, shade=shade, vnormals=vnormals)
    if away_from is not None:
        c = tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))
        d = v_sub(c, away_from)
    elif toward is not None:
        d = toward
    else:
        return q
    if q.normal[0] * d[0] + q.normal[1] * d[1] + q.normal[2] * d[2] < 0:
        q = Quad(list(pts)[::-1], list(uvs)[::-1], tex, shade=shade,
                 vnormals=[(-n[0], -n[1], -n[2]) for n in vnormals[::-1]] if vnormals else None)
    return q


def _flat(quads: List[Quad], uv=(0.5, 0.5)) -> List[Quad]:
    for q in quads:
        q.uvs = [uv] * len(q.uvs)
    return quads


def _B(m: str, x0, y0, z0, x1, y1, z1, faces="nsewt", shade=1.0) -> List[Quad]:
    t, tl = T(m)
    return box(x0, y0, z0, x1, y1, z1, t, tl, faces=faces, shade=shade)


def _bev(m: str, x0, y0, z0, x1, y1, z1, bevel=0.08, shade=1.0, top_m: Optional[str] = None) -> List[Quad]:
    t, tl = T(m)
    return bevel_box(x0, y0, z0, x1, y1, z1, t, tl, bevel, top_tex=T(top_m)[0] if top_m else None, shade=shade)


def _lathe(m: str, prof, cx=0.0, cy=0.0, segs=12, cap_top=True, cap_bottom=False, shade=1.0) -> List[Quad]:
    t, tl = T(m)
    return lathe(prof, t, tl, cx, cy, segs, cap_top, cap_bottom, shade)


def _tube(m: str, path, r, segs=6, shade=1.0) -> List[Quad]:
    t, tl = T(m)
    return tube(path, r, t, tl, segs, shade)


def _cyl_x(m: str, x0, x1, cy, cz, r, segs=10, caps=True, cap_m: Optional[str] = None, cap_rect=None,
           shade=1.0) -> List[Quad]:
    """Horizontal cylinder along X (wheels, nozzles, rails); optional caps.
    ``cap_rect`` = (u0, v0, u1, v1) maps a circular decal (wheel rim) onto
    the caps."""
    out = _tube(m, [(x0, cy, cz), (x1, cy, cz)], r, segs, shade)
    if caps:
        ct = T(cap_m or m)[0]
        for x, sgn in ((x0, -1), (x1, 1)):
            pts, uvs = [], []
            for i in range(segs):
                a = 2 * math.pi * i / segs
                pts.append((x, cy + r * math.cos(a), cz + r * math.sin(a)))
                if cap_rect:
                    u0, v0, u1, v1 = cap_rect
                    uc, vc, ru, rv = (u0 + u1) / 2, (v0 + v1) / 2, (u1 - u0) / 2, (v1 - v0) / 2
                    uvs.append((uc + ru * math.cos(a) * (-sgn), vc + rv * math.sin(a)))
                else:
                    uvs.append((0.5, 0.5))
            out.append(_orient(pts, uvs, ct, toward=(sgn, 0, 0), shade=shade))
    return out


def _cyl_y(m: str, y0, y1, cx, cz, r, segs=8, shade=1.0) -> List[Quad]:
    return _tube(m, [(cx, y0, cz), (cx, y1, cz)], r, segs, shade)


def _loft(m: str, centers: Sequence[Vec], radii: Sequence[float], segs: int = 8, shade: float = 1.0,
          u_repeats: int = 1, cap: bool = True) -> List[Quad]:
    """Smooth tube with a radius per ring along a polyline (palm trunks)."""
    t, tl = T(m)
    n = len(centers)
    frames = []
    for i in range(n):
        a = centers[max(0, i - 1)]
        b = centers[min(n - 1, i + 1)]
        d = v_norm(v_sub(b, a))
        ref = (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0)
        s = v_norm(v_cross(d, ref))
        u = v_norm(v_cross(s, d))
        frames.append((s, u))
    rings, norms = [], []
    for i, c in enumerate(centers):
        s, u = frames[i]
        ring, nr = [], []
        for j in range(segs + 1):
            a = 2 * math.pi * j / segs
            nv = tuple(s[k] * math.cos(a) + u[k] * math.sin(a) for k in range(3))
            ring.append(v_add(c, tuple(x * radii[i] for x in nv)))
            nr.append(nv)
        rings.append(ring)
        norms.append(nr)
    out = []
    vacc = 0.0
    for i in range(n - 1):
        L = v_len(v_sub(centers[i + 1], centers[i]))
        v0, v1 = vacc / tl, (vacc + L) / tl
        vacc += L
        for j in range(segs):
            u0, u1 = u_repeats * j / segs, u_repeats * (j + 1) / segs
            pts = [rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]]
            nv = [norms[i][j], norms[i][j + 1], norms[i + 1][j + 1], norms[i + 1][j]]
            # winding: (j -> j+1) is CCW about the tangent; make outward
            q = Quad(pts, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], t, shade=shade, vnormals=nv)
            if q.normal[0] * nv[0][0] + q.normal[1] * nv[0][1] + q.normal[2] * nv[0][2] < 0:
                q = Quad(pts[::-1], q.uvs[::-1], t, shade=shade, vnormals=nv[::-1])
            out.append(q)
    if cap:
        top = rings[-1][:-1]
        out.append(_orient(top, [(0.5, 0.5)] * len(top), t, toward=v_sub(centers[-1], centers[-2]), shade=shade))
    return out


def _frond(base: Vec, az_deg: float, length: float, width: float, elev_deg: float, droop: float,
           segs: int = 4, fold: float = 0.22, twist: float = 0.0) -> List[Quad]:
    """One palm frond: a V-folded strip arching out from ``base`` along
    azimuth ``az``, textured stem (v=0) -> tip (v=1), double-sided."""
    tex = T("st_frond")[0]
    az = math.radians(az_deg)
    dh = (math.cos(az), math.sin(az), 0.0)
    side = (-math.sin(az), math.cos(az), 0.0)
    e = math.radians(elev_deg)
    pts_c, pts_l, pts_r = [], [], []
    for i in range(segs + 1):
        s = i / segs
        h = length * s * math.cos(e) * (1.0 - 0.15 * s)
        z = length * (math.sin(e) * s - droop * s * s)
        c = (base[0] + dh[0] * h, base[1] + dh[1] * h, base[2] + z)
        # half-width follows the frond outline; texture alpha does the detail
        hw = width / 2 * (0.35 + 0.65 * math.sin(math.pi * min(1.0, 0.1 + 0.9 * s)) if s < 1 else 0.05)
        hw = max(hw, 0.12)
        lift = fold * hw * (1.0 - 0.5 * s)
        tw = twist * s
        sx, sy = side[0] * math.cos(tw), side[1] * math.cos(tw)
        pts_c.append(c)
        pts_l.append((c[0] - sx * hw, c[1] - sy * hw, c[2] + lift + hw * math.sin(tw)))
        pts_r.append((c[0] + sx * hw, c[1] + sy * hw, c[2] + lift - hw * math.sin(tw)))
    out = []
    for i in range(segs):
        v0, v1 = i / segs, (i + 1) / segs
        left = Quad([pts_l[i], pts_c[i], pts_c[i + 1], pts_l[i + 1]], [(0, v0), (0.5, v0), (0.5, v1), (0, v1)], tex)
        right = Quad([pts_c[i], pts_r[i], pts_r[i + 1], pts_c[i + 1]], [(0.5, v0), (1, v0), (1, v1), (0.5, v1)], tex)
        for q in (left, right):
            if q.normal[2] < 0:      # front face up
                q = Quad(q.pts[::-1], q.uvs[::-1], tex)
            out.append(q)
    return double_sided(out)


def _crown(top: Vec, n: int, length: float, width: float, seed: int = 0, droop: float = 0.75,
           young: int = 3, segs: int = 4) -> List[Quad]:
    out = []
    rnd = _rng(seed)
    for i in range(n):
        az = 360.0 * i / n + rnd() * 18.0
        el = 22.0 + rnd() * 26.0
        L = length * (0.85 + 0.25 * rnd())
        out += _frond(top, az, L, width, el, droop * (0.8 + 0.4 * rnd()), segs=segs, twist=(rnd() - 0.5) * 0.5)
    for i in range(young):                   # young upright fronds in the middle
        az = 360.0 * i / max(1, young) + 40 + rnd() * 30
        out += _frond(top, az, length * 0.55, width * 0.8, 62 + rnd() * 12, 0.25, segs=3)
    return out


def _extent(quads: List[Quad]) -> Tuple[float, float, float]:
    """(x size, y size, height) of the geometry footprint (fronds overhang)."""
    xs = [p[0] for q in quads for p in q.pts]
    ys = [p[1] for q in quads for p in q.pts]
    zs = [p[2] for q in quads for p in q.pts]
    return (round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs), 2))


def _rng(seed: int):
    state = [seed * 9301 + 49297]

    def r() -> float:
        state[0] = (state[0] * 9301 + 49297) % 233280
        return state[0] / 233280.0
    return r


def _sheet_uv(px: float, py: float, w: float = 256.0, h: float = 128.0) -> Tuple[float, float]:
    return (px / w, 1.0 - py / h)


# --------------------------------------------------------------------------
# vegetation
# --------------------------------------------------------------------------

def _palm(height: float, bend: float, lean_az: float, n_fronds: int, frond_len: float, seed: int,
          r0: float = 0.62, r1: float = 0.38, rings: int = 9, frond_w: float = 3.0, young: int = 3,
          frond_segs: int = 4) -> Tuple[List[Quad], Vec]:
    """Curved segmented trunk (bark rings = flared ring every segment) +
    crown.  Returns quads and the crown top point."""
    az = math.radians(lean_az)
    centers, radii = [], []
    for k in range(rings + 1):
        t = k / rings
        off = bend * t * t
        c = (math.cos(az) * off, math.sin(az) * off, height * t)
        r = r0 + (r1 - r0) * t ** 0.7
        if k == 0:
            centers.append((c[0], c[1], 0.0)); radii.append(r * 1.35)   # root flare
            centers.append((c[0], c[1], 0.35)); radii.append(r * 1.08)
            continue
        # leaf-scar ring: a short flared band then the plain segment
        cb = (math.cos(az) * bend * (t - 0.03) ** 2, math.sin(az) * bend * (t - 0.03) ** 2, height * (t - 0.03))
        centers.append(cb); radii.append(r * 1.13)
        centers.append(c); radii.append(r)
    q = _loft("st_bark", centers, radii, segs=8, u_repeats=2, cap=True)
    top = centers[-1]
    # crown shaft / boot + coconut cluster
    q += _lathe("st_bark_smooth", [(r1 * 1.05, top[2] - 0.2), (r1 * 1.5, top[2] + 0.4), (r1 * 0.9, top[2] + 1.0),
                                   (0.0, top[2] + 1.25)], top[0], top[1], segs=8, cap_top=False)
    rnd = _rng(seed + 7)
    for i in range(4):
        a = 2 * math.pi * i / 4 + rnd()
        q += sphere(top[0] + math.cos(a) * r1 * 1.3, top[1] + math.sin(a) * r1 * 1.3, top[2] + 0.1, 0.32,
                    T("st_wood")[0], 1.0, segs=6, rings=4)
    ctop = (top[0], top[1], top[2] + 0.75)
    q += _crown(ctop, n_fronds, frond_len, frond_w, seed, young=young, segs=frond_segs)
    return q, ctop


@piece
def palm_tree_16() -> Piece:
    """Street palm (~7 m): curved, ringed palmbark01 trunk, 13 double-sided
    fronds (canonical frond tile + derived dual alpha), coconut cluster."""
    q, top = _palm(15.0, 1.6, 30.0, 13, 9.5, seed=3, frond_w=3.2)
    return _P("palm_tree_16", q, box_collision(-0.7, -0.7, 0, 0.7, 0.7, 6.0), _extent(q),
              ["prop", "outdoor", "plant", "palm", "placement:sidewalk", "placement:plaza", "placement:park",
               "placement:roadside"])


@piece
def palm_tree_24() -> Piece:
    """Tall Vegas fan-row palm (~11 m) like the canonical plaza palms; slimmer trunk, larger crown."""
    q, top = _palm(23.0, 2.4, 200.0, 15, 12.0, seed=11, r0=0.7, r1=0.4, rings=11, frond_w=3.6)
    return _P("palm_tree_24", q, box_collision(-0.75, -0.75, 0, 0.75, 0.75, 6.0), _extent(q),
              ["prop", "outdoor", "plant", "palm", "placement:plaza", "placement:park", "placement:roadside"])


@piece
def palm_potted() -> Piece:
    """Small palm in a round stone planter (shop fronts, plazas, casino entrances)."""
    q = _lathe("st_stone", [(0.9, 0.0), (1.05, 0.15), (1.1, 1.3), (1.25, 1.45), (1.25, 1.6), (1.08, 1.6)], segs=12,
               cap_top=False)
    q += disc(0, 0, 1.45, 1.08, T("st_soil")[0], T("st_soil")[1], 12)
    pq, top = _palm(3.6, 0.35, 60.0, 9, 3.6, seed=5, r0=0.26, r1=0.2, rings=4, frond_w=1.6, young=2, frond_segs=3)
    q += translate(pq, 0, 0, 1.4)
    return _P("palm_potted", q, box_collision(-1.1, -1.1, 0, 1.1, 1.1, 1.6), _extent(q),
              ["prop", "outdoor", "plant", "placement:shopfront", "placement:plaza", "placement:sidewalk"])


@piece
def hedge_planter_6() -> Piece:
    """Long raised sandstone planter with a clipped tropical hedge (sidewalk edges, plaza borders)."""
    q = _bev("st_sandstone", -3.0, -0.8, 0, 3.0, 0.8, 1.1, bevel=0.12, top_m="st_soil")
    q += _bev("st_garden", -2.8, -0.6, 1.1, 2.8, 0.6, 2.4, bevel=0.3)
    return _P("hedge_planter_6", q, box_collision(-3.0, -0.8, 0, 3.0, 0.8, 2.4), (6.0, 1.6, 2.4),
              ["prop", "outdoor", "plant", "placement:sidewalk", "placement:plaza", "placement:parking"])


# --------------------------------------------------------------------------
# lighting / traffic
# --------------------------------------------------------------------------

def _globe(cx, cy, cz, r) -> List[Quad]:
    return _flat(sphere(cx, cy, cz, r, T("st_lens")[0], 1.0, segs=8, rings=5), (0.5, 0.5))


@piece
def street_lamp_double() -> Piece:
    """Ornate double-arm street lamp: fluted lathe base, tapered pole with
    collar rings, scrolled arms (tubes) carrying two glowing globes."""
    H = 10.0
    q = _lathe("st_metal", [(0.55, 0.0), (0.55, 0.3), (0.42, 0.45), (0.42, 1.3), (0.3, 1.6), (0.24, 1.9)], segs=10,
               cap_top=False)
    q += torus(0, 0, 1.95, 0.24, 0.07, T("st_chrome")[0], 1.0, segs=8, tube_segs=3)
    q += _lathe("st_metal", [(0.2, 1.9), (0.14, H - 0.6), (0.2, H - 0.4), (0.12, H)], segs=8, cap_top=True)
    for z in (4.5, H - 1.0):
        q += torus(0, 0, z, 0.17, 0.06, T("st_metal")[0], 1.0, segs=6, tube_segs=3)
    for sgn in (-1, 1):
        arm = [(0, 0, H - 1.2), (sgn * 0.8, 0, H - 0.5), (sgn * 1.6, 0, H - 0.25), (sgn * 2.2, 0, H - 0.45)]
        q += _tube("st_metal", arm, 0.07, segs=4)
        curl = [(sgn * 0.2, 0, H - 2.2), (sgn * 0.75, 0, H - 1.9), (sgn * 1.0, 0, H - 1.45), (sgn * 0.85, 0, H - 1.1)]
        q += _tube("st_metal", curl, 0.05, segs=4)
        gx = sgn * 2.2
        q += _lathe("st_metal", [(0.08, H - 0.45), (0.32, H - 0.75), (0.3, H - 0.85)], gx, 0, segs=8, cap_top=False)
        q += _globe(gx, 0, H - 1.25, 0.45)
        q += frustum(gx, 0, H - 1.85, H - 1.7, 0.08, 0.2, T("st_metal")[0], 1.0, segs=8)
    return _P("street_lamp_double", q, box_collision(-0.55, -0.55, 0, 0.55, 0.55, 6.0), (5.4, 1.1, H + 0.1),
              ["prop", "outdoor", "light", "placement:sidewalk", "placement:plaza", "placement:parking"])


@piece
def street_lamp_single() -> Piece:
    """Cobra-head street light for roadsides and parking lots (8.5 high like the canonical posts)."""
    H = 8.5
    q = _lathe("st_steel", [(0.45, 0.0), (0.45, 0.35), (0.22, 0.6), (0.18, H)], segs=8, cap_top=True)
    arm = [(0, 0, H - 0.3), (0, -1.0, H + 0.1), (0, -2.4, H + 0.2)]
    q += _tube("st_steel", arm, 0.09, segs=5)
    q += _bev("st_steel", -0.38, -3.6, H - 0.05, 0.38, -2.2, H + 0.35, bevel=0.1)
    q += _flat(_B("st_lens", -0.3, -3.5, H - 0.12, 0.3, -2.3, H - 0.05, faces="b"))
    return _P("street_lamp_single", q, box_collision(-0.45, -0.45, 0, 0.45, 0.45, 6.0), (0.9, 3.7, H + 0.4),
              ["prop", "outdoor", "light", "placement:roadside", "placement:parking"])


def _signal_head(cx, cy, ztop, facing=-1) -> List[Quad]:
    """3-lens signal head facing -Y (facing=-1) or +Y, visors, backplate."""
    q = _bev("st_paint_yellow", cx - 0.42, cy - 0.32, ztop - 2.6, cx + 0.42, cy + 0.32, ztop, bevel=0.08)
    q += _B("st_metal", cx - 0.7, cy + 0.32, ztop - 2.8, cx + 0.7, cy + 0.38, ztop + 0.2, faces="nsewtb")
    yf = cy - 0.33 if facing < 0 else cy + 0.33
    for i, m in enumerate(("st_lens_red", "st_lens", "st_lens_green")):
        z = ztop - 0.45 - i * 0.82
        ring = [(cx + 0.28 * math.cos(2 * math.pi * k / 10), yf, z + 0.28 * math.sin(2 * math.pi * k / 10)) for k in range(10)]
        uvs = [(0.5 + 0.42 * math.cos(2 * math.pi * k / 10), 0.5 + 0.42 * math.sin(2 * math.pi * k / 10)) for k in range(10)]
        q.append(_orient(ring, uvs, T(m)[0], toward=(0, facing, 0)))
        # visor: half-cylinder hood
        vis = []
        for k in range(5):
            a0, a1 = math.pi * k / 5, math.pi * (k + 1) / 5
            p0 = (cx + 0.34 * math.cos(a0), yf, z + 0.34 * math.sin(a0))
            p1 = (cx + 0.34 * math.cos(a1), yf, z + 0.34 * math.sin(a1))
            d = 0.45 * facing
            vis.append(Quad([p0, p1, (p1[0], p1[1] + d, p1[2]), (p0[0], p0[1] + d, p0[2])],
                            [(0, 0), (1, 0), (1, 1), (0, 1)], T("st_metal")[0]))
        q += double_sided(vis)
    return q


@piece
def traffic_light_mast() -> Piece:
    """Signal pole at the corner with a 9-unit mast arm reaching over the
    road along +X; two signal heads face oncoming traffic (-Y), plus a
    pole-mounted head and a pedestrian 'P' sign."""
    H = 9.0
    q = _lathe("st_steel", [(0.6, 0.0), (0.6, 0.4), (0.32, 0.6), (0.24, H), (0.0, H + 0.25)], segs=10, cap_top=False)
    q += _tube("st_steel", [(0, 0, H - 0.6), (3.0, 0, H - 0.45), (9.5, 0, H - 0.2)], 0.16, segs=6)
    q += _tube("st_steel", [(0, 0, H - 2.0), (2.5, 0, H - 0.55)], 0.07, segs=4)     # brace
    q += _signal_head(5.0, 0.0, H - 0.6)
    q += _signal_head(8.6, 0.0, H - 0.4)
    q += _signal_head(0.0, -0.75, 5.2)
    sp = T("st_sign_p")[0]
    q += [Quad([(-0.5, 0.26, 2.6), (0.5, 0.26, 2.6), (0.5, 0.26, 3.6), (-0.5, 0.26, 3.6)][::-1],
               [(0, 0), (1, 0), (1, 1), (0, 1)][::-1], sp)]
    return _P("traffic_light_mast", q, box_collision(-0.6, -0.6, 0, 0.6, 0.6, 6.0), (10.2, 1.6, H + 0.3),
              ["prop", "outdoor", "traffic", "light", "placement:intersection", "placement:curb"])


@piece
def bollard() -> Piece:
    """Concrete-and-chrome sidewalk bollard (no collision: small)."""
    q = _lathe("st_concrete", [(0.32, 0.0), (0.32, 1.7), (0.26, 1.95), (0.0, 2.05)], segs=10, cap_top=False)
    q += torus(0, 0, 1.45, 0.33, 0.05, T("st_chrome")[0], 1.0, segs=10, tube_segs=4)
    return _P("bollard", q, [], (0.7, 0.7, 2.05), ["prop", "outdoor", "placement:curb", "placement:plaza",
                                                    "placement:shopfront"])


@piece
def parking_meter() -> Piece:
    """Twin-head parking meter on a post (no collision)."""
    q = _lathe("st_steel", [(0.16, 0.0), (0.1, 0.1), (0.08, 2.4)], segs=6, cap_top=True)
    q += _bev("st_steel", -0.42, -0.15, 2.35, 0.42, 0.15, 2.55, bevel=0.05)
    for x in (-0.24, 0.24):
        q += _bev("st_paint_cream", x - 0.17, -0.18, 2.55, x + 0.17, 0.18, 3.1, bevel=0.05)
        q += sphere(x, 0, 3.1, 0.17, T("st_paint_cream")[0], 4.0, segs=8, rings=3, lower=False)
        q += _flat(_B("st_window", x - 0.11, -0.19, 2.75, x + 0.11, -0.18, 3.0, faces="s"), (0.5, 0.7))
        q += _B("st_paint_red", x - 0.05, -0.19, 2.62, x + 0.05, -0.185, 2.7, faces="s")
    return _P("parking_meter", q, [], (0.9, 0.4, 3.3), ["prop", "outdoor", "placement:curb", "placement:parking"])


@piece
def fire_hydrant() -> Piece:
    """Red cast hydrant: lathe body, bonnet, two side nozzles + pumper cap."""
    m = "st_paint_red"
    q = _lathe(m, [(0.5, 0.0), (0.5, 0.12), (0.34, 0.2), (0.32, 1.2), (0.42, 1.3), (0.38, 1.4), (0.26, 1.62),
                   (0.08, 1.75), (0.0, 1.78)], segs=10, cap_top=False)
    q += _cyl_x("st_chrome", 0.3, 0.62, 0, 1.0, 0.13, segs=6)
    q += _cyl_x("st_chrome", -0.62, -0.3, 0, 1.0, 0.13, segs=6)
    q += _cyl_y("st_chrome", -0.62, -0.28, 0, 0.85, 0.17, segs=6)
    q += _cyl_y(m, -0.68, -0.6, 0, 0.85, 0.2, segs=6)
    q += _lathe("st_chrome", [(0.07, 1.75), (0.07, 1.92), (0.0, 1.95)], segs=5, cap_top=False)
    return _P("fire_hydrant", q, [], (1.3, 1.3, 1.95), ["prop", "outdoor", "placement:curb", "placement:sidewalk"])


# --------------------------------------------------------------------------
# street furniture
# --------------------------------------------------------------------------

def _bench_end(x: float, m: str) -> List[Quad]:
    """Cast-iron bench end: S-curved leg + armrest built from tubes."""
    q = _tube(m, [(x, -0.75, 0.0), (x, -0.6, 0.6), (x, -0.55, 1.05), (x, -0.6, 1.6), (x, -0.45, 1.75), (x, 0.2, 1.75)],
              0.09, segs=5)
    q += _tube(m, [(x, 0.55, 0.0), (x, 0.45, 0.6), (x, 0.4, 1.05), (x, 0.55, 2.0), (x, 0.7, 2.9)], 0.09, segs=5)
    q += _tube(m, [(x, -0.62, 1.05), (x, 0.4, 1.05)], 0.07, segs=4)
    for y in (-0.75, 0.55):
        q += _lathe(m, [(0.17, 0.0), (0.12, 0.12)], x, y, segs=6, cap_top=True)
    return q


@piece
def park_bench() -> Piece:
    """Slatted wooden bench with cast-iron scroll ends (4.6 long)."""
    L = 2.3
    q = _bench_end(-L + 0.25, "st_paint_green") + _bench_end(L - 0.25, "st_paint_green")
    for i in range(5):        # seat slats
        y = -0.6 + i * 0.25
        q += _bev("st_wood", -L, y, 1.05, L, y + 0.19, 1.15, bevel=0.03)
    for i in range(4):        # back slats, leaning back
        z = 1.35 + i * 0.36
        yb = 0.45 + (z - 1.3) * 0.17
        q += [_orient([(-L, yb - 0.04, z - 0.13), (L, yb - 0.04, z - 0.13), (L, yb + 0.02, z + 0.13), (-L, yb + 0.02, z + 0.13)],
                      [(-L / 3, 0), (L / 3, 0), (L / 3, 0.1), (-L / 3, 0.1)], T("st_wood")[0], toward=(0, -1, 0.2))]
        q += [_orient([(-L, yb + 0.06, z - 0.13), (L, yb + 0.06, z - 0.13), (L, yb + 0.12, z + 0.13), (-L, yb + 0.12, z + 0.13)],
                      [(-L / 3, 0), (L / 3, 0), (L / 3, 0.1), (-L / 3, 0.1)], T("st_wood")[0], toward=(0, 1, 0), shade=0.8)]
        q += [_orient([(-L, yb - 0.04, z + 0.13), (L, yb - 0.04, z + 0.13), (L, yb + 0.12, z + 0.13), (-L, yb + 0.12, z + 0.13)],
                      [(0, 0)] * 4, T("st_wood")[0], toward=(0, 0, 1))]
    return _P("park_bench", q, box_collision(-L, -0.75, 0, L, 0.6, 1.2), (2 * L, 1.5, 2.9),
              ["prop", "outdoor", "seat", "placement:sidewalk", "placement:plaza", "placement:park"])


@piece
def trash_can() -> Piece:
    """Green steel litter bin: ribbed drum, chrome band, domed lid with slot."""
    m = "st_paint_green"
    q = _lathe(m, [(0.62, 0.0), (0.68, 0.12), (0.68, 2.0), (0.74, 2.1), (0.74, 2.2)], segs=12, cap_top=False)
    q += torus(0, 0, 0.9, 0.69, 0.04, T("st_chrome")[0], 1.0, segs=12, tube_segs=3)
    q += torus(0, 0, 1.6, 0.69, 0.04, T("st_chrome")[0], 1.0, segs=12, tube_segs=3)
    q += _lathe("st_metal", [(0.74, 2.2), (0.6, 2.5), (0.3, 2.7), (0.0, 2.75)], segs=12, cap_top=False)
    q += _B("st_metal", -0.35, -0.66, 2.25, 0.35, -0.6, 2.42, faces="s", shade=0.4)
    return _P("trash_can", q, box_collision(-0.7, -0.7, 0, 0.7, 0.7, 2.2), (1.5, 1.5, 2.75),
              ["prop", "outdoor", "placement:sidewalk", "placement:plaza", "placement:parking", "placement:park"])


def _newsbox(x: float, m: str) -> List[Quad]:
    q = _bev(m, x - 0.55, -0.45, 0.8, x + 0.55, 0.45, 2.6, bevel=0.06)
    q += _bev(m, x - 0.58, -0.48, 2.6, x + 0.58, 0.48, 2.72, bevel=0.04)
    q += _flat(_B("st_window", x - 0.4, -0.47, 1.6, x + 0.4, -0.45, 2.4, faces="s"), (0.5, 0.55))
    q += _B("st_paint_cream", x - 0.33, -0.48, 1.7, x + 0.33, -0.47, 2.25, faces="s")           # paper behind glass
    q += _B("st_chrome", x - 0.4, -0.5, 1.45, x + 0.4, -0.45, 1.55, faces="sbt")                 # handle
    q += _B("st_chrome", x + 0.25, -0.47, 2.45, x + 0.4, -0.45, 2.55, faces="s")                # coin slot
    for lx in (x - 0.45, x + 0.45):
        for ly in (-0.35, 0.35):
            q += _B("st_metal", lx - 0.05, ly - 0.05, 0, lx + 0.05, ly + 0.05, 0.8, faces="nsew")
    return q


@piece
def newspaper_boxes_3() -> Piece:
    """Three coin-op newspaper vending boxes (red / blue / yellow) on legs."""
    q = _newsbox(-1.25, "st_paint_red") + _newsbox(0.0, "st_paint_blue") + _newsbox(1.25, "st_paint_yellow")
    return _P("newspaper_boxes_3", q, box_collision(-1.85, -0.5, 0, 1.85, 0.5, 2.7), (3.7, 1.0, 2.75),
              ["prop", "outdoor", "placement:sidewalk", "placement:shopfront"])


@piece
def mailbox_blue() -> Piece:
    """US-style blue collection mailbox with a rounded top and pull-down chute."""
    m = "st_paint_blue"
    q = _bev(m, -0.8, -0.65, 0.45, 0.8, 0.65, 2.5, bevel=0.06, top_m=m)
    # rounded top: half cylinder along Y
    segs = 8
    for k in range(segs):
        a0, a1 = math.pi * k / segs, math.pi * (k + 1) / segs
        p = [(0.8 * math.cos(a0), -0.65, 2.5 + 0.55 * math.sin(a0)), (0.8 * math.cos(a1), -0.65, 2.5 + 0.55 * math.sin(a1)),
             (0.8 * math.cos(a1), 0.65, 2.5 + 0.55 * math.sin(a1)), (0.8 * math.cos(a0), 0.65, 2.5 + 0.55 * math.sin(a0))]
        nv = [(math.cos(a), 0, math.sin(a)) for a in (a0, a1, a1, a0)]
        q.append(_orient(p, [(a0, 0), (a1, 0), (a1, 1.3), (a0, 1.3)], T(m)[0], away_from=(0, 0, 2.5), vnormals=nv))
    for y, sgn in ((-0.65, -1), (0.65, 1)):
        pts = [(0.8 * math.cos(math.pi * k / segs), y, 2.5 + 0.55 * math.sin(math.pi * k / segs)) for k in range(segs + 1)]
        q.append(_orient(pts, [(p[0] / 4, p[2] / 4) for p in pts], T(m)[0], toward=(0, sgn, 0)))
    q += _B("st_chrome", -0.5, -0.72, 2.25, 0.5, -0.65, 2.55, faces="stbew")                    # chute handle
    q += _B("st_paint_cream", -0.45, -0.66, 1.4, 0.45, -0.65, 1.8, faces="s")                    # label
    for x in (-0.65, 0.65):
        for y in (-0.5, 0.5):
            q += _B("st_metal", x - 0.08, y - 0.08, 0, x + 0.08, y + 0.08, 0.45, faces="nsew")
    return _P("mailbox_blue", q, box_collision(-0.8, -0.65, 0, 0.8, 0.65, 3.0), (1.6, 1.4, 3.05),
              ["prop", "outdoor", "placement:sidewalk", "placement:curb"])


@piece
def phone_booth() -> Piece:
    """Glass-and-steel public phone booth with a lit roof sign band."""
    W, D, H = 1.6, 1.6, 5.2
    x0, x1, y0, y1 = -W / 2, W / 2, -D / 2, D / 2
    q = []
    for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        q += _B("st_steel", x - 0.08 if x < 0 else x - 0.08, y - 0.08, 0, x + 0.08, y + 0.08, H - 0.6, faces="nsew")
    q += _bev("st_steel", x0 - 0.1, y0 - 0.1, H - 0.6, x1 + 0.1, y1 + 0.1, H, bevel=0.06)
    q += _flat(_B("st_screen", x0 - 0.11, y0 - 0.11, H - 0.5, x1 + 0.11, y1 + 0.11, H - 0.15, faces="nsew"), (0.5, 0.65))
    q += _B("st_steel", x0, y0, 0.0, x1, y1, 0.15, faces="nsewt")
    g = T("st_glass")
    for side in ("w", "e", "n"):
        q += double_sided(box(x0 + 0.02, y0 + 0.02, 0.6, x1 - 0.02, y1 - 0.02, H - 0.7, g[0], g[1], faces=side))
    # phone unit on the back wall + shelf
    q += _bev("st_steel", -0.4, y1 - 0.35, 2.2, 0.4, y1 - 0.05, 3.4, bevel=0.05)
    q += _B("st_metal", -0.25, y1 - 0.4, 2.9, -0.1, y1 - 0.35, 3.3, faces="nsewt")
    q += _B("st_chrome", -0.6, y1 - 0.6, 1.9, 0.6, y1 - 0.05, 2.0, faces="nsewt")
    # open front (door folded) -> walls-only collision on three sides
    coll = [CollisionPoly([(x0, y1, 0), (x0, y0, 0), (x0, y0, H), (x0, y1, H)]),
            CollisionPoly([(x1, y0, 0), (x1, y1, 0), (x1, y1, H), (x1, y0, H)]),
            CollisionPoly([(x1, y1, 0), (x0, y1, 0), (x0, y1, H), (x1, y1, H)]),
            CollisionPoly([(x0, y0, 0), (x1, y0, 0), (x1, y0, H), (x0, y0, H)])]
    return _P("phone_booth", q, coll, (W + 0.2, D + 0.2, H), ["prop", "outdoor", "placement:sidewalk", "placement:shopfront"])


@piece
def bus_shelter() -> Piece:
    """Bus-stop shelter: four posts, sloped roof, tinted glass back, side
    ad panel (canonical 'Palmview Pictures' art), bench inside."""
    W, D, H = 8.0, 2.6, 5.4
    x0, x1, y0, y1 = -W / 2, W / 2, -D / 2, D / 2
    q = []
    for x in (x0 + 0.2, x1 - 0.2):
        for y in (y0 + 0.2, y1 - 0.15):
            q += _cyl_post(x, y, 0, H - (0.3 if y < 0 else 0.0), 0.1)
    roof = _bev("st_steel", x0 - 0.2, y0 - 0.4, H - 0.15, x1 + 0.2, y1 + 0.2, H + 0.2, bevel=0.08)
    q += roof
    q += _B("st_steel", x0 - 0.2, y0 - 0.4, H - 0.15, x1 + 0.2, y1 + 0.2, H - 0.14, faces="b", shade=0.7)
    q += _flat(_B("st_glow", x0 + 0.4, -0.3, H - 0.2, x1 - 0.4, 0.3, H - 0.15, faces="b"))
    g = T("st_glass")
    q += double_sided(box(x0 + 0.3, y1 - 0.2, 0.5, x1 - 0.3, y1 - 0.1, H - 0.5, g[0], g[1], faces="s"))
    q += _B("st_steel", x0 + 0.3, y1 - 0.2, 0.0, x1 - 0.3, y1 - 0.1, 0.5, faces="nst")
    # ad panel (west side), both sides: canonical 'Nevada Hotel' sign art
    bb = T("st_sign_nevada")[0]
    yA, yB = y0 + 0.35, y1 - 0.25
    for xs, sgn in ((x0 + 0.2, -1), (x0 + 0.3, 1)):
        pts = [(xs, yB, 0.8), (xs, yA, 0.8), (xs, yA, H - 0.6), (xs, yB, H - 0.6)]
        q.append(_orient(pts, [(0.12, 0.0), (0.88, 0.0), (0.88, 1.0), (0.12, 1.0)], bb, toward=(sgn, 0, 0)))
    q += _B("st_steel", x0 + 0.15, yA, 0.6, x0 + 0.35, yB, 0.8, faces="nsewt")
    q += _B("st_steel", x0 + 0.15, yA, H - 0.6, x0 + 0.35, yB, H - 0.4, faces="nsewb")
    # bench
    q += _bev("st_wood", -2.5, y1 - 1.0, 1.0, 2.5, y1 - 0.35, 1.15, bevel=0.04)
    for x in (-2.2, 0.0, 2.2):
        q += _B("st_metal", x - 0.08, y1 - 0.8, 0, x + 0.08, y1 - 0.5, 1.0, faces="nsew")
    # route sign on the east post
    q += _bev("st_paint_blue", x1 - 0.35, y0 + 0.05, H - 1.9, x1 + 0.15, y0 + 0.35, H - 0.5, bevel=0.03)
    coll = box_collision(x0 + 0.3, y1 - 0.2, 0, x1 - 0.3, y1 - 0.1, H) + box_collision(x0 + 0.15, yA, 0, x0 + 0.35, yB, H)
    return _P("bus_shelter", q, coll, (W + 0.4, D + 0.6, H + 0.2),
              ["prop", "outdoor", "structure", "placement:sidewalk", "placement:roadside"])


def _cyl_post(x, y, z0, z1, r, m="st_steel", segs=6) -> List[Quad]:
    t, tl = T(m)
    return cylinder(x, y, z0, z1, r, t, tl, segs=segs, caps="t")


def _awning(width: float, m: str, depth: float = 3.0, z_top: float = 6.4, drop: float = 1.6) -> List[Quad]:
    """Wall-mounted sloped fabric awning, scalloped valance, side cheeks,
    double-sided (seen from the street and from beneath)."""
    t, tl = T(m)
    x0, x1 = -width / 2, width / 2
    zf = z_top - drop
    q = []
    # canopy split in 3 slightly curved strips
    prof = [(0.0, z_top), (-depth * 0.45, z_top - drop * 0.55), (-depth * 0.8, zf + drop * 0.1), (-depth, zf)]
    for i in range(3):
        (ya, za), (yb, zb) = prof[i], prof[i + 1]
        ua, ub = abs(ya) / tl, abs(yb) / tl
        q.append(Quad([(x0, yb, zb), (x1, yb, zb), (x1, ya, za), (x0, ya, za)],
                      [(x0 / tl, ub), (x1 / tl, ub), (x1 / tl, ua), (x0 / tl, ua)], t))
    # valance with scallops
    n = max(3, int(round(width / 1.0)))
    vz = 0.55
    for i in range(n):
        xa, xb = x0 + width * i / n, x0 + width * (i + 1) / n
        xm = (xa + xb) / 2
        pts = [(xa, -depth, zf), (xa, -depth, zf - vz * 0.6), (xm, -depth, zf - vz), (xb, -depth, zf - vz * 0.6), (xb, -depth, zf)]
        q.append(_orient(pts, [(p[0] / tl, p[2] / tl) for p in pts], t, toward=(0, -1, 0)))
    # side cheeks
    for x, sgn in ((x0, -1), (x1, 1)):
        pts = [(x, 0.0, z_top), (x, 0.0, z_top - 0.3)] + [(x, -depth, zf - 0.2)] + [(x, p[0], p[1]) for p in prof[::-1][:-1]]
        pts = [(x, 0.0, z_top - 0.3), (x, -depth, zf - 0.3), (x, -depth, zf), (x, -depth * 0.8, zf + drop * 0.1),
               (x, -depth * 0.45, z_top - drop * 0.55), (x, 0.0, z_top)]
        q.append(_orient(pts, [(p[1] / tl, p[2] / tl) for p in pts], t, toward=(sgn, 0, 0)))
    q = double_sided(q)
    # frame: wall rail + front bar + 2 support arms
    q += _tube("st_metal", [(x0, -depth, zf), (x1, -depth, zf)], 0.05, segs=4)
    q += _B("st_metal", x0, 0.0, z_top - 0.1, x1, 0.12, z_top + 0.12, faces="stbew")
    for x in (x0 + 0.15, x1 - 0.15):
        q += _tube("st_metal", [(x, 0.0, z_top - 1.8), (x, -depth + 0.05, zf - 0.02)], 0.04, segs=4)
    return q


@piece
def awning_red_6() -> Piece:
    """Red/white striped shop awning, 6 wide (mount: origin on the facade at ground level, front -Y)."""
    return _P("awning_red_6", _awning(6.0, "st_awning_red"), [], (6.0, 3.2, 6.6),
              ["prop", "outdoor", "facade", "placement:shopfront"])


@piece
def awning_green_4() -> Piece:
    """Green/white striped awning, 4 wide (doorways, cafe windows)."""
    return _P("awning_green_4", _awning(4.0, "st_awning_green", depth=2.6, drop=1.4), [], (4.0, 2.8, 6.6),
              ["prop", "outdoor", "facade", "placement:shopfront"])


@piece
def awning_blue_8() -> Piece:
    """Blue/white striped awning, 8 wide (shop fronts, diner)."""
    return _P("awning_blue_8", _awning(8.0, "st_awning_blue", depth=3.2), [], (8.0, 3.4, 6.6),
              ["prop", "outdoor", "facade", "placement:shopfront"])


@piece
def billboard_roadside() -> Piece:
    """Roadside billboard on twin I-beam posts: 14x5 face (canonical 'Palmview
    Pictures' art), lit by three goose-neck lamps, catwalk below."""
    W, z0, z1 = 14.0, 7.0, 12.0
    q = []
    for x in (-4.5, 4.5):
        q += _B("st_steel", x - 0.35, -0.12, 0, x + 0.35, 0.12, z0 + 0.2, faces="nsew")
        q += _B("st_steel", x - 0.08, -0.4, 0, x + 0.08, 0.4, z0 + 0.2, faces="nsew", shade=0.85)
        q += _B("st_concrete", x - 0.7, -0.7, 0, x + 0.7, 0.7, 0.4, faces="nsewt")
    q += _bev("st_steel", -W / 2 - 0.2, 0.0, z0 - 0.2, W / 2 + 0.2, 0.5, z1 + 0.2, bevel=0.1, shade=0.8)
    bb = T("st_billboard")[0]
    q.append(Quad([(-W / 2, -0.01, z0), (W / 2, -0.01, z0), (W / 2, -0.01, z1), (-W / 2, -0.01, z1)],
                  [(0, 0.02), (1, 0.02), (1, 0.98), (0, 0.98)], bb))
    q += _B("st_metal", -W / 2, -1.3, z0 - 0.35, W / 2, 0.0, z0 - 0.25, faces="nsewtb")      # catwalk
    q += _tube("st_metal", [(-W / 2, -1.3, z0 + 0.6), (W / 2, -1.3, z0 + 0.6)], 0.04, segs=4)
    for x in (-W / 3, 0.0, W / 3):
        q += _tube("st_metal", [(x, 0.0, z1 + 0.15), (x, -0.8, z1 + 0.8), (x, -1.6, z1 + 0.7)], 0.05, segs=4)
        q += _lathe("st_metal", [(0.05, z1 + 0.75), (0.35, z1 + 0.55), (0.32, z1 + 0.45)], x, -1.6, segs=6, cap_top=False)
        q += _flat(disc(x, -1.6, z1 + 0.47, 0.3, T("st_lens")[0], 1.0, 6, up=False))
    coll = box_collision(-4.85, -0.4, 0, -4.15, 0.4, 6.0) + box_collision(4.15, -0.4, 0, 4.85, 0.4, 6.0)
    return _P("billboard_roadside", q, coll, (W + 0.4, 2.0, z1 + 0.9),
              ["prop", "outdoor", "sign", "placement:roadside", "placement:parking"])


@piece
def atm_kiosk() -> Piece:
    """Free-standing ATM: bevelled cabinet, lit cool screen, keypad, card
    slot, glowing header and a small canopy."""
    q = _bev("st_steel", -0.9, -0.7, 0, 0.9, 0.7, 4.0, bevel=0.1)
    q += _bev("st_paint_blue", -1.05, -0.95, 4.0, 1.05, 0.8, 4.35, bevel=0.06)
    q += _flat(_B("st_screen", -0.85, -0.96, 4.05, 0.85, -0.95, 4.3, faces="s"), (0.5, 0.6))
    # inclined fascia with screen & keypad
    q += [_orient([(-0.75, -0.71, 2.7), (0.75, -0.71, 2.7), (0.75, -0.71, 3.5), (-0.75, -0.71, 3.5)],
                  [(0, 0)] * 4, T("st_metal")[0], toward=(0, -1, 0))]
    q += _flat(_B("st_screen", -0.55, -0.73, 2.85, 0.55, -0.71, 3.4, faces="s"), (0.5, 0.55))
    q += _B("st_metal", -0.7, -1.05, 2.15, 0.7, -0.7, 2.25, faces="nsewt")
    q += [_orient([(-0.5, -1.0, 2.26), (0.2, -1.0, 2.26), (0.2, -0.75, 2.26), (-0.5, -0.75, 2.26)],
                  [(0, 0), (1, 0), (1, 1), (0, 1)], T("st_chrome")[0], toward=(0, 0, 1))]
    q += _flat(_B("st_neon_cyan", 0.35, -0.72, 2.45, 0.6, -0.71, 2.52, faces="s"))
    return _P("atm_kiosk", q, box_collision(-0.9, -0.7, 0, 0.9, 0.7, 4.3), (2.1, 1.75, 4.35),
              ["prop", "outdoor", "placement:sidewalk", "placement:shopfront", "placement:plaza"])


@piece
def fountain_tiered() -> Piece:
    """Three-tier plaza fountain: 16-sided stone basin with a moulded rim and
    pool water, fluted pedestal, two lathed bowls with falling-water sheets
    and a pineapple finial."""
    st = "st_stone"
    R = 5.0
    q = _lathe(st, [(R + 0.2, 0.0), (R + 0.2, 0.9), (R + 0.35, 1.0), (R + 0.35, 1.2), (R - 0.4, 1.2), (R - 0.4, 0.6)],
               segs=16, cap_top=False)
    q += disc(0, 0, 0.75, R - 0.4, T("st_water")[0], T("st_water")[1], 16)
    # pedestal
    q += _lathe(st, [(1.2, 0.75), (1.0, 1.1), (0.55, 1.4), (0.45, 3.4), (0.7, 3.7)], segs=12, cap_top=False)
    # lower bowl (outside + inside + water)
    q += _lathe(st, [(0.7, 3.6), (1.6, 3.9), (2.7, 4.5), (3.0, 4.8), (2.9, 4.95)], segs=16, cap_top=False)
    q += disc(0, 0, 4.75, 2.85, T("st_water")[0], T("st_water")[1], 16)
    # second stem + upper bowl
    q += _lathe(st, [(0.4, 4.75), (0.3, 5.2), (0.3, 6.8), (0.5, 7.1)], segs=10, cap_top=False)
    q += _lathe(st, [(0.5, 7.0), (1.0, 7.25), (1.6, 7.7), (1.75, 7.9), (1.68, 8.0)], segs=12, cap_top=False)
    q += disc(0, 0, 7.85, 1.65, T("st_water")[0], T("st_water")[1], 12)
    # finial
    q += _lathe(st, [(0.22, 7.85), (0.18, 8.6), (0.38, 8.9), (0.3, 9.4), (0.0, 9.8)], segs=8, cap_top=False)
    # water: arcing spill streams from both bowl lips + a crown jet
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        c, s_ = math.cos(a), math.sin(a)
        q += _tube("st_water", [(3.0 * c, 3.0 * s_, 4.9), (3.35 * c, 3.35 * s_, 4.4), (3.6 * c, 3.6 * s_, 2.6),
                                (3.75 * c, 3.75 * s_, 0.75)], 0.12, segs=4, shade=1.2)
    for k in range(6):
        a = 2 * math.pi * k / 6
        c, s_ = math.cos(a), math.sin(a)
        q += _tube("st_water", [(1.75 * c, 1.75 * s_, 8.0), (2.0 * c, 2.0 * s_, 7.5), (2.25 * c, 2.25 * s_, 6.0),
                                (2.4 * c, 2.4 * s_, 4.75)], 0.09, segs=4, shade=1.2)
    q += _tube("st_water", [(0, 0, 9.7), (0, 0, 10.6)], 0.1, segs=4, shade=1.25)
    # basin ripple ring where the streams land
    q += torus(0, 0, 0.78, 3.75, 0.1, T("st_water")[0], 4.0, segs=16, tube_segs=3, shade=1.25)
    # 16-gon wall collision around the basin
    coll = []
    pts = regular_polygon(0, 0, R + 0.35, 16)
    for i in range(16):
        a, b = pts[i], pts[(i + 1) % 16]
        coll.append(CollisionPoly([(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], 2.0), (a[0], a[1], 2.0)]))
    return _P("fountain_tiered", q, coll, (2 * R + 0.7, 2 * R + 0.7, 9.8),
              ["prop", "outdoor", "landmark", "placement:plaza", "placement:park"])


def _chair(cx, cy, h_deg) -> List[Quad]:
    q = []
    for x in (-0.45, 0.45):
        for y in (-0.45, 0.45):
            q += _tube("st_chrome", [(x, y, 0.0), (x * 0.95, y * 0.95, 1.05)], 0.045, segs=4)
    q += _bev("st_paint_cream", -0.55, -0.55, 1.05, 0.55, 0.55, 1.15, bevel=0.04)
    q += _tube("st_chrome", [(-0.45, 0.5, 1.1), (-0.48, 0.6, 2.1), (0.48, 0.6, 2.1), (0.45, 0.5, 1.1)], 0.04, segs=4)
    for z in (1.55, 1.9):
        q += _B("st_paint_cream", -0.47, 0.54, z - 0.1, 0.47, 0.62, z + 0.1, faces="nsewtb")
    return translate(rotate(q, h_deg), cx, cy)


@piece
def cafe_table_umbrella() -> Piece:
    """Round cafe table with a striped parasol (double-sided) and three chairs."""
    q = _lathe("st_metal", [(0.55, 0.0), (0.45, 0.08), (0.08, 0.15), (0.07, 1.55)], segs=8, cap_top=False)
    q += _lathe("st_paint_cream", [(1.05, 1.55), (1.1, 1.62), (1.1, 1.68)], segs=12, cap_top=True)
    q += cylinder(0, 0, 1.6, 6.3, 0.06, T("st_chrome")[0], 1.0, segs=5, caps="t")
    a, at = T("st_awning_red")
    can = lathe([(3.0, 4.8), (2.0, 5.55), (0.9, 6.05), (0.08, 6.25)], a, at, 0, 0, 8, False, False)
    q += double_sided(can)
    # valance flaps
    fl = []
    for i in range(8):
        a0, a1 = 2 * math.pi * i / 8, 2 * math.pi * (i + 1) / 8
        p0, p1 = (3.0 * math.cos(a0), 3.0 * math.sin(a0)), (3.0 * math.cos(a1), 3.0 * math.sin(a1))
        fl.append(Quad([(p0[0], p0[1], 4.45), (p1[0], p1[1], 4.45), (p1[0], p1[1], 4.8), (p0[0], p0[1], 4.8)],
                       [(0, 0), (1, 0), (1, 0.2), (0, 0.2)], a))
    q += double_sided(fl)
    for i, h in enumerate((0, 120, 240)):
        r = math.radians(h - 90)
        q += _chair(1.75 * math.cos(r), 1.75 * math.sin(r), h)
    return _P("cafe_table_umbrella", q, box_collision(-1.1, -1.1, 0, 1.1, 1.1, 1.7), (6.0, 6.0, 6.3),
              ["prop", "outdoor", "seat", "placement:plaza", "placement:shopfront", "placement:sidewalk"])


# --------------------------------------------------------------------------
# signs
# --------------------------------------------------------------------------

def _neon_letters(text: str, x0: float, z0: float, h: float, y: float, m: str, r: float = 0.07) -> List[Quad]:
    """Bent-glass neon tube letters (O P E N C A S I) in the XZ plane at y."""
    w = h * 0.62
    L = {
        "O": [[(0.5, 0.0), (0.85, 0.12), (1.0, 0.5), (0.85, 0.88), (0.5, 1.0), (0.15, 0.88), (0.0, 0.5), (0.15, 0.12), (0.5, 0.0)]],
        "P": [[(0.0, 0.0), (0.0, 1.0), (0.7, 1.0), (0.95, 0.8), (0.95, 0.65), (0.7, 0.48), (0.0, 0.48)]],
        "E": [[(1.0, 1.0), (0.0, 1.0), (0.0, 0.0), (1.0, 0.0)], [(0.0, 0.5), (0.75, 0.5)]],
        "N": [[(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)]],
    }
    out = []
    x = x0
    for ch in text:
        for stroke in L.get(ch, []):
            out += _tube(m, [(x + px * w, y, z0 + pz * h) for px, pz in stroke], r, segs=4)
        x += w * 1.35
    return out


@piece
def neon_open_sign() -> Piece:
    """Window/wall 'OPEN' sign in red neon tube letters on a black backing
    with a cyan border tube (mount on a facade, front -Y)."""
    q = _bev("st_metal", -2.0, 0.0, 3.4, 2.0, 0.15, 5.0, bevel=0.05)
    q += _neon_letters("OPEN", -1.7, 3.7, 1.0, -0.12, "st_neon_red", 0.07)
    q += _tube("st_neon_cyan", [(-1.9, -0.08, 3.5), (1.9, -0.08, 3.5), (1.9, -0.08, 4.9), (-1.9, -0.08, 4.9), (-1.9, -0.08, 3.5)],
               0.05, segs=4)
    return _P("neon_open_sign", q, [], (4.0, 0.3, 5.0), ["prop", "outdoor", "sign", "light", "placement:shopfront"])


@piece
def neon_casino_arrow() -> Piece:
    """Pole-mounted Vegas arrow sign: gold neon arrow outline with chaser
    bulbs, 'POKER' (canonical sign art) on the shaft, cyan trim."""
    H = 7.0
    q = _lathe("st_steel", [(0.5, 0.0), (0.5, 0.3), (0.25, 0.5), (0.22, H)], segs=8, cap_top=True)
    # arrow body (prism outline in XZ -> build as a flat slab front/back)
    out = [(-2.0, 0.8), (3.0, 0.8), (3.0, 0.0), (5.2, 1.6), (3.0, 3.2), (3.0, 2.4), (-2.0, 2.4)]
    zb = H - 0.4
    pts_f = [(x, -0.3, zb + z) for x, z in out]
    pts_b = [(x, 0.3, zb + z) for x, z in out]
    sh = T("st_paint_red")[0]
    # front/back faces as convex parts: shaft rect + head triangle
    for y, sgn in ((-0.3, -1), (0.3, 1)):
        q.append(_orient([(-2.0, y, zb + 0.8), (3.0, y, zb + 0.8), (3.0, y, zb + 2.4), (-2.0, y, zb + 2.4)],
                         [(0.02, 0.05), (0.98, 0.05), (0.98, 0.95), (0.02, 0.95)], T("st_sign_poker")[0], toward=(0, sgn, 0)))
        q.append(_orient([(3.0, y, zb + 0.0), (5.2, y, zb + 1.6), (3.0, y, zb + 3.2)], [(0, 0), (1, 0.5), (0, 1)], sh,
                         toward=(0, sgn, 0)))
    n = len(out)
    for i in range(n):
        a, b = pts_f[i], pts_f[(i + 1) % n]
        c, d = pts_b[(i + 1) % n], pts_b[i]
        mid = ((a[0] + b[0]) / 2, 0, (a[2] + b[2]) / 2)
        q.append(_orient([a, b, c, d], [(0, 0), (1, 0), (1, 1), (0, 1)], sh, away_from=(1.0, 0, zb + 1.6), shade=0.85))
    ring = [(x, -0.38, zb + z) for x, z in out] + [(out[0][0], -0.38, zb + out[0][1])]
    q += _tube("st_neon_gold", ring, 0.06, segs=4)
    # chaser bulbs along the top edge
    for k in range(9):
        x = -1.7 + k * 0.6
        q += _flat(sphere(x, -0.38, zb + 2.75, 0.12, T("st_lens")[0], 1.0, segs=5, rings=3))
    q += _tube("st_neon_cyan", [(-2.0, -0.34, zb + 0.6), (3.0, -0.34, zb + 0.6)], 0.05, segs=4)
    return _P("neon_casino_arrow", q, box_collision(-0.5, -0.5, 0, 0.5, 0.5, 6.0), (7.4, 1.0, H + 3.0),
              ["prop", "outdoor", "sign", "light", "placement:roadside", "placement:parking", "placement:plaza"])


@piece
def sign_parking_post() -> Piece:
    """Blue 'P' parking sign (canonical sign art) on a slim post."""
    q = _lathe("st_steel", [(0.1, 0.0), (0.07, 0.1), (0.07, 5.2)], segs=6, cap_top=True)
    sp = T("st_sign_p")[0]
    q.append(Quad([(-0.7, -0.1, 3.8), (0.7, -0.1, 3.8), (0.7, -0.1, 5.2), (-0.7, -0.1, 5.2)], [(0, 0), (1, 0), (1, 1), (0, 1)], sp))
    q += _B("st_steel", -0.7, -0.09, 3.8, 0.7, -0.05, 5.2, faces="newtb")
    return _P("sign_parking_post", q, [], (1.4, 0.3, 5.2), ["prop", "outdoor", "sign", "placement:parking",
                                                             "placement:curb"])


# --------------------------------------------------------------------------
# vehicles (canonical vehicle sheets; nose at -Y)
# --------------------------------------------------------------------------

# Sheet rects in pixels of the 256x128 derived crops (top-left origin).
WAGON_SHEET = {
    "side": (0, 83, 256, 128), "arches": (65, 217), "win": ((135, 76), (152, 55), (207, 55), (212, 76)),
    "shield": (63, 36, 130, 77), "grille": (84, 4, 132, 30), "head": (61, 5, 80, 28), "rear": (136, 0, 256, 35),
    "rim": (1, 0, 58, 57), "paint": (160, 40, 175, 48),
}
SUV_SHEET = {
    "side": (0, 83, 256, 128), "arches": (60, 222), "win": ((150, 78), (165, 58), (242, 58), (250, 78)),
    "shield": (64, 52, 130, 79), "grille": (97, 5, 135, 34), "head": (67, 7, 94, 21), "rear": None,
    "tail": (138, 4, 150, 23), "rim": (2, 0, 57, 56), "paint": (200, 30, 220, 40),
}
TRUCK_SHEET = {
    "side": (45, 92, 256, 128), "arches": (100, 228), "win": ((48, 92), (62, 70), (170, 72), (185, 92)),
    "front": (0, 0, 66, 30), "bumper": (66, 0, 192, 20), "tail": (80, 22, 92, 64), "tail_size": (0.35, 1.0),
    "rim": (194, 2, 254, 62), "paint": (80, 100, 95, 108), "shield": (105, 22, 140, 68),
}


def _uvrect(r, flip_u=False):
    u0, v0 = _sheet_uv(r[0], r[3])
    u1, v1 = _sheet_uv(r[2], r[1])
    if flip_u:
        u0, u1 = u1, u0
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _paint_uv(sh):
    p = sh["paint"]
    return _sheet_uv((p[0] + p[2]) / 2, (p[1] + p[3]) / 2)


def _wheel(m: str, sh, x_out: float, y: float, r: float = 0.85, w: float = 0.7) -> List[Quad]:
    rim = sh["rim"]
    u0, v0 = _sheet_uv(rim[0], rim[3])
    u1, v1 = _sheet_uv(rim[2], rim[1])
    sgn = 1 if x_out > 0 else -1
    xa, xb = x_out - sgn * w, x_out
    lo, hi = min(xa, xb), max(xa, xb)
    q = _tube("st_metal", [(lo, y, r), (hi, y, r)], r, segs=10)
    segs = 10
    pts = [(x_out, y + r * math.cos(2 * math.pi * i / segs), r + r * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
    uvs = [((u0 + u1) / 2 + (u1 - u0) / 2 * math.cos(2 * math.pi * i / segs) * (-sgn),
            (v0 + v1) / 2 + (v1 - v0) / 2 * math.sin(2 * math.pi * i / segs)) for i in range(segs)]
    q.append(_orient(pts, uvs, T(m)[0], toward=(sgn, 0, 0)))
    return q


def _car(m: str, sh, L: float, W: float, belt: float, roof: float, sill: float, cab: Tuple[float, float, float, float],
         nose_slope: float = 0.5, wheel_r: float = 0.85, trunk: bool = True) -> List[Quad]:
    """Low-poly car: lower body (sheet side band), greenhouse (sheet window
    trapezoid), windshield / rear glass, hood/trunk/roof (paint texel),
    front fascia (grille + headlights), rear (tail sheet), four wheels with
    rim decals.  ``cab`` = (y_shield_bottom, y_shield_top, y_rear_top,
    y_rear_bottom) along the length (nose at -L/2)."""
    tex = T(m)[0]
    hw = W / 2
    y0, y1 = -L / 2, L / 2
    side = sh["side"]
    pu = _paint_uv(sh)
    q: List[Quad] = []
    # lower body sides: u along the length from the nose
    for x, sgn in ((-hw, -1), (hw, 1)):
        pts = [(x, y0, sill), (x, y1, sill), (x, y1, belt), (x, y0, belt)]
        su0, sv0 = _sheet_uv(side[0], side[3])
        su1, sv1 = _sheet_uv(side[2], side[1])
        q.append(_orient(pts, [(su0, sv0), (su1, sv0), (su1, sv1), (su0, sv1)], tex, toward=(sgn, 0, 0)))
    # nose and tail lower faces
    hdx = hw * 0.62
    fz0, fz1 = sill, belt
    fy = y0
    if "front" in sh:
        q.append(_orient([(-hw, fy, fz0), (hw, fy, fz0), (hw, fy, fz1), (-hw, fy, fz1)], _uvrect(sh["front"]), tex,
                         toward=(0, -1, 0)))
    else:
        g = sh["grille"]
        h = sh["head"]
        q.append(_orient([(-hdx, fy, fz0 + 0.3), (hdx, fy, fz0 + 0.3), (hdx, fy, fz1), (-hdx, fy, fz1)], _uvrect(g), tex,
                         toward=(0, -1, 0)))
        q.append(_orient([(-hw, fy, fz0 + 0.3), (-hdx, fy, fz0 + 0.3), (-hdx, fy, fz1), (-hw, fy, fz1)], _uvrect(h), tex,
                         toward=(0, -1, 0)))
        q.append(_orient([(hdx, fy, fz0 + 0.3), (hw, fy, fz0 + 0.3), (hw, fy, fz1), (hdx, fy, fz1)], _uvrect(h, True), tex,
                         toward=(0, -1, 0)))
        q.append(_orient([(-hw, fy, fz0), (hw, fy, fz0), (hw, fy, fz0 + 0.3), (-hw, fy, fz0 + 0.3)], [pu] * 4, tex,
                         toward=(0, -1, 0), shade=0.8))
    # chrome bumpers
    cb = T("st_chrome")
    q += box(-hw - 0.05, y0 - 0.2, sill + 0.05, hw + 0.05, y0 + 0.15, sill + 0.4, cb[0], cb[1], faces="sewtb")
    q += box(-hw - 0.05, y1 - 0.15, sill + 0.05, hw + 0.05, y1 + 0.2, sill + 0.4, cb[0], cb[1], faces="newtb")
    if sh.get("rear"):
        q.append(_orient([(hw, y1, fz0), (-hw, y1, fz0), (-hw, y1, fz1), (hw, y1, fz1)], _uvrect(sh["rear"]), tex,
                         toward=(0, 1, 0)))
    else:
        q.append(_orient([(hw, y1, fz0), (-hw, y1, fz0), (-hw, y1, fz1), (hw, y1, fz1)], [pu] * 4, tex, toward=(0, 1, 0)))
        t = sh["tail"]
        tw, th = sh.get("tail_size", (0.5, 0.65))
        for x in (-hw + 0.08, hw - 0.08 - tw):
            q.append(_orient([(x + tw, y1 + 0.01, fz1 - 0.05 - th), (x, y1 + 0.01, fz1 - 0.05 - th), (x, y1 + 0.01, fz1 - 0.05),
                              (x + tw, y1 + 0.01, fz1 - 0.05)], _uvrect(t), tex, toward=(0, 1, 0)))
    # hood + trunk (belt-level tops), slightly crowned
    ys0, ys1, yr1, yr0 = cab
    q.append(_orient([(-hw, y0, belt), (hw, y0, belt), (hw, ys0, belt + 0.08), (-hw, ys0, belt + 0.08)], [pu] * 4, tex,
                     toward=(0, 0, 1)))
    if trunk and yr0 < y1 - 0.05:
        q.append(_orient([(-hw, yr0, belt + 0.05), (hw, yr0, belt + 0.05), (hw, y1, belt), (-hw, y1, belt)], [pu] * 4, tex,
                         toward=(0, 0, 1)))
    # greenhouse
    inset = 0.3
    gx = hw - inset
    win = sh["win"]
    wuv = [_sheet_uv(*p) for p in win]          # BL, TL, TR, BR in sheet (front -> rear)
    for x, sgn in ((-hw, -1), (hw, 1)):
        xi = -gx if sgn < 0 else gx
        pts = [(x, ys0, belt + 0.08), (xi, ys1, roof), (xi, yr1, roof), (x, yr0, belt + 0.05)]
        q.append(_orient(pts, [wuv[0], wuv[1], wuv[2], wuv[3]], tex, toward=(sgn, 0, 0)))
    q.append(_orient([(-hw, ys0, belt + 0.08), (hw, ys0, belt + 0.08), (gx, ys1, roof), (-gx, ys1, roof)],
                     _uvrect(sh["shield"]), tex, toward=(0, -1, 0.6)))
    q.append(_orient([(hw, yr0, belt + 0.05), (-hw, yr0, belt + 0.05), (-gx, yr1, roof), (gx, yr1, roof)],
                     _uvrect(sh["shield"]), tex, toward=(0, 1, 0.6), shade=0.85))
    q.append(_orient([(-gx, ys1, roof), (gx, ys1, roof), (gx, yr1, roof), (-gx, yr1, roof)], [pu] * 4, tex,
                     toward=(0, 0, 1)))
    # underbody + wheels
    q += _B("st_metal", -hw + 0.3, y0 + 0.4, 0.3, hw - 0.3, y1 - 0.4, sill, faces="nsewb", shade=0.5)
    a0, a1 = sh["arches"]
    sw = side[2] - side[0]
    for ax in (a0, a1):
        yw = y0 + (ax - side[0]) / sw * L
        for x in (-hw + 0.05, hw - 0.05):
            q += _wheel(m, sh, x, yw, wheel_r, 0.75)
    return q


def _car_coll(L, W, H) -> List[CollisionPoly]:
    return box_collision(-W / 2, -L / 2 - 0.2, 0, W / 2, L / 2 + 0.2, H)


def _car_piece(name, m, sh, L, W, belt, roof, sill, cab, tags, doc_note) -> Piece:
    q = _car(m, sh, L, W, belt, roof, sill, cab)
    return _P(name, q, _car_coll(L, W, roof), (W + 0.1, L + 0.4, roof),
              ["prop", "outdoor", "vehicle", "placement:parking", "placement:curb"] + tags)


@piece
def car_wagon_tan() -> Piece:
    """1970s station wagon (canonical Lawford tan wagon sheet), nose -Y, 12 long."""
    return _car_piece("car_wagon_tan", "car_wagon_tan", WAGON_SHEET, 12.0, 4.4, 2.0, 3.25, 0.55,
                      (-2.4, -0.9, 5.4, 5.75), ["car"], "")


@piece
def car_wagon_teal() -> Piece:
    """Station wagon, teal repaint (hue-shifted canonical sheet)."""
    return _car_piece("car_wagon_teal", "car_wagon_teal", WAGON_SHEET, 12.0, 4.4, 2.0, 3.25, 0.55,
                      (-2.4, -0.9, 5.4, 5.75), ["car"], "")


@piece
def car_sedan_red() -> Piece:
    """Sedan body (short roof, trunk) on the wagon sheet, red repaint."""
    return _car_piece("car_sedan_red", "car_wagon_red", WAGON_SHEET, 11.5, 4.3, 1.95, 3.15, 0.55,
                      (-2.0, -0.6, 2.4, 3.6), ["car"], "")


@piece
def car_suv_silver() -> Piece:
    """Modern SUV (canonical silver SUV sheet), tall greenhouse."""
    return _car_piece("car_suv_silver", "car_suv_silver", SUV_SHEET, 11.0, 4.5, 2.35, 3.9, 0.75,
                      (-2.2, -1.1, 4.9, 5.4), ["car", "suv"], "")


@piece
def car_suv_black() -> Piece:
    """Modern SUV, black (value-darkened canonical sheet)."""
    return _car_piece("car_suv_black", "car_suv_black", SUV_SHEET, 11.0, 4.5, 2.35, 3.9, 0.75,
                      (-2.2, -1.1, 4.9, 5.4), ["car", "suv"], "")


def _pickup(m: str) -> List[Quad]:
    """Pickup: canonical truck sheet cab + open bed (bed walls reuse the
    sheet's lower side band; bed floor/inner walls dark metal)."""
    sh = TRUCK_SHEET
    L, W = 12.5, 4.6
    q = _car(m, sh, L, W, 2.4, 4.0, 0.85, (-2.2, -1.1, 0.9, 1.1), wheel_r=1.0, trunk=False)
    hw = W / 2
    # bed: inner walls + floor (open top)
    yb0, yb1 = 1.2, L / 2 - 0.05
    mt = T("st_metal")
    q += box(-hw + 0.15, yb0, 1.3, hw - 0.15, yb1, 1.35, mt[0], mt[1], faces="t", shade=0.6)
    for x, sgn in ((-hw + 0.15, 1), (hw - 0.15, -1)):
        q.append(_orient([(x, yb0, 1.35), (x, yb1, 1.35), (x, yb1, 2.4), (x, yb0, 2.4)], [(0, 0)] * 4, mt[0],
                         toward=(sgn, 0, 0), shade=0.7))
    q.append(_orient([(-hw, yb0, 1.35), (hw, yb0, 1.35), (hw, yb0, 2.4), (-hw, yb0, 2.4)], [(0, 0)] * 4, mt[0],
                     toward=(0, 1, 0), shade=0.7))
    q.append(_orient([(-hw, yb1, 1.35), (hw, yb1, 1.35), (hw, yb1, 2.4), (-hw, yb1, 2.4)], [(0, 0)] * 4, mt[0],
                     toward=(0, -1, 0), shade=0.7))
    # bed rails
    pu = _paint_uv(sh)
    tex = T(m)[0]
    for x in (-hw, hw - 0.15):
        q += [_orient([(x, yb0, 2.4), (x + 0.15, yb0, 2.4), (x + 0.15, yb1, 2.4), (x, yb1, 2.4)], [pu] * 4, tex,
                      toward=(0, 0, 1))]
    # rear of cab (window band) + roof lights
    q.append(_orient([(hw, 0.9, 2.4), (-hw, 0.9, 2.4), (-hw + 0.3, 1.1, 4.0), (hw - 0.3, 1.1, 4.0)],
                     _uvrect(sh["shield"]), tex, toward=(0, 1, 0)))
    for x in (-0.6, 0.0, 0.6):
        q += _flat(_B("st_lens", x - 0.12, -1.0, 4.0, x + 0.12, -0.85, 4.12, faces="nsewt"))
    return q


@piece
def pickup_truck_red() -> Piece:
    """Pickup truck on the canonical red truck sheet (cab + open bed)."""
    q = _pickup("car_truck_red")
    return _P("pickup_truck_red", q, _car_coll(12.5, 4.6, 4.0), (4.7, 12.9, 4.15),
              ["prop", "outdoor", "vehicle", "truck", "placement:parking", "placement:curb", "placement:roadside"])


@piece
def pickup_truck_blue() -> Piece:
    """Pickup truck, blue repaint."""
    q = _pickup("car_truck_blue")
    return _P("pickup_truck_blue", q, _car_coll(12.5, 4.6, 4.0), (4.7, 12.9, 4.15),
              ["prop", "outdoor", "vehicle", "truck", "placement:parking", "placement:curb", "placement:roadside"])


# --------------------------------------------------------------------------
# family
# --------------------------------------------------------------------------

STREET_PIECES = [
    "palm_tree_16", "palm_tree_24", "palm_potted", "hedge_planter_6",
    "street_lamp_double", "street_lamp_single", "traffic_light_mast", "bollard", "parking_meter", "fire_hydrant",
    "park_bench", "trash_can", "newspaper_boxes_3", "mailbox_blue", "phone_booth", "bus_shelter",
    "awning_red_6", "awning_green_4", "awning_blue_8", "billboard_roadside", "atm_kiosk", "fountain_tiered",
    "cafe_table_umbrella", "neon_open_sign", "neon_casino_arrow", "sign_parking_post",
    "car_wagon_tan", "car_wagon_teal", "car_sedan_red", "car_suv_silver", "car_suv_black",
    "pickup_truck_red", "pickup_truck_blue",
]

kits.KIT_FAMILIES[KIT] = {
    "description": "Lawford/Palmview outdoor street furniture: palms, ornate lamps, signals, hydrants, benches, "
                   "bins, news boxes, phone booth, bus shelter, striped awnings, billboard, ATM, tiered fountain, "
                   "cafe tables, neon signs and parked cars/pickups. Built with geom.py smooth primitives; "
                   "textures are canonical tiles or texture_variants.py crops/recolours of canonical atlas art "
                   "(vehicle sheets, frond tile, traffic lamp, signs).",
    "pieces": sorted(STREET_PIECES),
    "models_dir": "outdoor",
    "default_room_style": {},
}
