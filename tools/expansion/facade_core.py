"""Geometry engine for procedural building facades (used by facade_styles).

Everything here is style-agnostic:

* footprint cleanup (pixel-jaggy map outlines -> clean rectilinear or
  simplified polygons, doors snapped onto the facade plane),
* an edge frame (s along the edge, z up, d outward) with face / box /
  opening helpers that emit ``sm_common.Quad``s,
* a generic storey/bay facade composer driven by a spec dict,
* roofs: flat with parapet + rooftop clutter, hip / gable over a rectangle
  decomposition, pyramid over star-shaped outlines.

World coordinates, Z-up, 1 unit ~ 0.45 m.
"""

from __future__ import annotations

import math
import random
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from sm_common import CollisionPoly, PointLight, Quad

Pt2 = Tuple[float, float]
Vec = Tuple[float, float, float]

# --------------------------------------------------------------------------
# materials: name -> (texture, u tile, v tile | None = fit the face height)
# --------------------------------------------------------------------------

M: Dict[str, Tuple[str, float, Optional[float]]] = {
    # plasters / stucco
    "plaster_tan": ("wall02", 2.0, 2.0), "plaster_salmon": ("wall03", 2.5, 2.5), "plaster_pink": ("wall04", 2.5, 2.5),
    "plaster_tan_b": ("wall02_bleached", 2.0, 2.0), "plaster_salmon_b": ("wall03_bleached", 2.5, 2.5),
    "plaster_pink_b": ("wall04_bleached", 2.5, 2.5), "plaster_grey": ("wall08", 3.0, 3.0),
    "plaster_grey_b": ("wall08_bleached", 3.0, 3.0), "plaster_blue": ("wall13", 3.0, 3.0),
    "plaster_peach": ("wall14", 2.0, 2.0), "plaster_white": ("wall_old_white01", 2.5, 2.5),
    "plaster_white_worn": ("wall_old_white01_worn", 2.5, 2.5),
    "ochre": ("fac_plaster_ochre", 2.5, 2.5), "sage": ("fac_plaster_sage", 2.5, 2.5),
    "rose": ("fac_plaster_rose", 2.5, 2.5), "cream": ("fac_plaster_cream", 2.5, 2.5),
    "sky": ("fac_plaster_sky", 2.5, 2.5), "terra": ("fac_plaster_terra", 2.5, 2.5),
    "stim_blue": ("wall_stimato12", 4.0, 4.0), "stim_orange": ("wall_stimato17", 5.0, 5.0),
    # masonry
    "brick_grey_tile": ("wall_brick03", 2.0, 2.0), "brick_brown": ("wall_brick05", 2.5, 2.5),
    "brick_08": ("wall_brick08", 2.5, 2.5), "brick_dark": ("wall_brick10", 2.5, 2.5),
    "brick_green": ("wall_brick12", 2.5, 2.5), "brick_small": ("wall_brick18", 3.5, 3.5),
    "brick_red": ("fac_brick_red", 3.5, 3.5), "brick_pale": ("fac_brick_grey", 7.0, 2.6),
    "stone": ("wall_stone14_01", 3.0, 3.0), "concrete": ("wall_concrete05", 6.0, 6.0),
    "lightpanel": ("wall_lightpanel05", 3.0, 3.0), "labyrinth": ("wall_labyrinth01", 3.0, 3.0),
    # panels / cladding
    "panel_grey": ("wall_casino_tower02", 4.0, 4.0), "panel_blue": ("wall_panel_blue02", 6.0, 3.0),
    "panel_cream": ("wall_panel_cream02", 6.0, 3.0), "panel_red": ("wall_panel_red02", 6.0, 3.0),
    "casino_panels": ("fac_casino_panels", 12.0, 6.0), "corr_blue": ("fac_corr_blue", 2.5, 10.0),
    "corr_white": ("fac_corr_white", 2.5, 10.0), "corr_teal": ("fac_corr_teal", 2.5, 6.0),
    "wood_planks": ("wall_warehouse03", 4.0, 4.0), "wood_dark": ("wall_wood_old", 3.0, 3.0),
    "siding": ("fac_siding_white", 3.0, 3.0), "rivet": ("fac_metal_rivet", 6.0, 3.0),
    "teal_panel": ("fac_panel_teal", 8.0, None), "blue_band": ("fac_panel_blue", 8.0, None),
    "stripes_red": ("fac_stripes_red", 6.0, None),
    # trims (v fitted to the strip height)
    "cornice_white": ("cornice_white02", 2.0, None), "cornice_grey": ("cornice_grey02", 2.0, None),
    "cornice_grey1": ("cornice_grey01", 2.0, None), "cornice_vegas": ("cornice_vegas02", 4.0, None),
    "cornice_brown": ("cornice_brown03", 2.0, None), "cornice_green": ("cornice_green03", 2.0, None),
    "chrome": ("cornice_chrome01", 2.0, None), "gutter": ("gutter01", 2.0, None),
    "shop_fascia": ("panel_shop01", 4.0, None), "shop_fascia_worn": ("panel_shop01_worn", 4.0, None),
    # metals / paints
    "metal": ("metal_black_02", 40.0, 40.0), "steel": ("ship_metal_hull01", 4.0, 4.0),
    "paint_red": ("paint_red01", 4.0, 4.0), "paint_blue": ("paint_blue01", 4.0, 4.0),
    "paint_green": ("paint_green01", 4.0, 4.0), "paint_yellow": ("paint_yellow01", 4.0, 4.0),
    "paint_cream": ("paint_cream01", 4.0, 4.0),
    # roofs / ground
    "roof_flat": ("fac_roof_flat", 4.0, 4.0), "roof_concrete": ("floor_concrete01", 4.0, 4.0),
    "roof_terracotta": ("roof03", 3.0, 3.0), "roof_red": ("roof06", 3.0, 3.0), "roof_green": ("roof07", 3.0, 3.0),
    "roof_slate": ("fac_roof_slate", 3.0, 3.0), "roof_brown": ("fac_roof_brown", 3.0, 3.0),
    "grass": ("floor_grass01", 4.0, 4.0), "steps": ("stairs01", 1.5, 1.5), "tile_floor": ("floor_sidewalk03", 3.0, 3.0),
    # awnings
    "awning_red": ("awning_stripe_red01", 2.0, 2.0), "awning_green": ("awning_stripe_green01", 2.0, 2.0),
    "awning_blue": ("awning_stripe_blue01", 2.0, 2.0),
    # emissive (unlit) bands
    "neon_gold": ("wall_casino_tower07_bright", 6.0, None), "led_green": ("lightband_1_bright", 1.0, None),
    "led_green2": ("lightband_2_bright", 2.0, None), "led_gold": ("fac_neon_gold_bright", 2.0, None),
    "led_blue": ("fac_neon_blue_bright", 2.0, None), "led_pink": ("fac_neon_pink_bright", 2.0, None),
    "neon_cyan": ("lightsnake_01_1_bright", 1.5, None), "neon_pink": ("lightsnake_01_1_pink_bright", 1.5, None),
    "neon_red": ("lightsnake_01_1_red_bright", 1.5, None), "bulbs": ("fac_bulbs_bright", 16.0, None),
    "glow_panel": ("panel_window01", 4.0, None),
    # glazing used as tiled cladding
    "glass_blue": ("fac_glass_blue", 17.5, 10.0), "glass_tint": ("glass_tint01", 4.0, 4.0),
}


def mat(name_or_tuple):
    """Material tuple; unknown names are treated as raw texture names (4-unit tile)."""
    if isinstance(name_or_tuple, tuple):
        return name_or_tuple
    m = M.get(name_or_tuple)
    return m if m is not None else (name_or_tuple, 4.0, 4.0)


# --------------------------------------------------------------------------
# 2D polygon helpers
# --------------------------------------------------------------------------

def area2(p: Sequence[Pt2]) -> float:
    a = 0.0
    n = len(p)
    for i in range(n):
        x0, y0 = p[i]
        x1, y1 = p[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return a * 0.5


def centroid(p: Sequence[Pt2]) -> Pt2:
    a = area2(p)
    if abs(a) < 1e-9:
        return (sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p))
    cx = cy = 0.0
    n = len(p)
    for i in range(n):
        x0, y0 = p[i]
        x1, y1 = p[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    return (cx / (6 * a), cy / (6 * a))


def _cross(o: Pt2, a: Pt2, b: Pt2) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _seg_x(p1: Pt2, p2: Pt2, p3: Pt2, p4: Pt2) -> bool:
    d1 = _cross(p3, p4, p1)
    d2 = _cross(p3, p4, p2)
    d3 = _cross(p1, p2, p3)
    d4 = _cross(p1, p2, p4)
    return ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and \
           ((d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9))


def is_simple(p: Sequence[Pt2]) -> bool:
    n = len(p)
    if n < 3:
        return False
    for i in range(n):
        a1, a2 = p[i], p[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if _seg_x(a1, a2, p[j], p[(j + 1) % n]):
                return False
    # also reject duplicate vertices
    seen = set()
    for q in p:
        k = (round(q[0], 3), round(q[1], 3))
        if k in seen:
            return False
        seen.add(k)
    return True


def point_in_poly(pt: Pt2, p: Sequence[Pt2]) -> bool:
    x, y = pt
    inside = False
    n = len(p)
    j = n - 1
    for i in range(n):
        xi, yi = p[i]
        xj, yj = p[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-300) + xi:
            inside = not inside
        j = i
    return inside


def dist_seg(pt: Pt2, a: Pt2, b: Pt2) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / L2))
    return math.hypot(pt[0] - a[0] - t * dx, pt[1] - a[1] - t * dy)


def dist_poly_edges(pt: Pt2, p: Sequence[Pt2]) -> float:
    return min(dist_seg(pt, p[i], p[(i + 1) % len(p)]) for i in range(len(p)))


def rdp_closed(p: Sequence[Pt2], eps: float) -> List[Pt2]:
    n = len(p)
    if n <= 4:
        return list(p)
    # split at the two most distant vertices to make it robust for closed rings
    i0 = 0
    i1 = max(range(n), key=lambda k: (p[k][0] - p[0][0]) ** 2 + (p[k][1] - p[0][1]) ** 2)

    def rdp(pts):
        if len(pts) < 3:
            return list(pts)
        a, b = pts[0], pts[-1]
        dmax, idx = -1.0, 0
        for k in range(1, len(pts) - 1):
            d = dist_seg(pts[k], a, b)
            if d > dmax:
                dmax, idx = d, k
        if dmax > eps:
            return rdp(pts[:idx + 1])[:-1] + rdp(pts[idx:])
        return [a, b]

    c1 = [p[k] for k in range(i0, i1 + 1)]
    c2 = [p[k % n] for k in range(i1, n + 1)]
    out = rdp(c1)[:-1] + rdp(c2)[:-1]
    return out


def dedupe(p: Sequence[Pt2], tol: float = 1e-3) -> List[Pt2]:
    out: List[Pt2] = []
    for q in p:
        if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > tol:
            out.append((float(q[0]), float(q[1])))
    while len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= tol:
        out.pop()
    return out


def drop_collinear(p: Sequence[Pt2], tol: float = 0.05) -> List[Pt2]:
    out = list(p)
    changed = True
    while changed and len(out) > 3:
        changed = False
        n = len(out)
        for i in range(n):
            a, b, c = out[i - 1], out[i], out[(i + 1) % n]
            L = math.hypot(c[0] - a[0], c[1] - a[1])
            if L < 1e-9 or abs(_cross(a, b, c)) / L < tol:
                out.pop(i)
                changed = True
                break
    return out


def triangulate(p: Sequence[Pt2]) -> List[Tuple[Pt2, Pt2, Pt2]]:
    """Ear clipping for a simple CCW polygon."""
    idx = list(range(len(p)))
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        n = len(idx)
        ear = False
        for k in range(n):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % n]
            a, b, c = p[i0], p[i1], p[i2]
            if _cross(a, b, c) <= 1e-9:
                continue
            ok = True
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                q = p[j]
                if _cross(a, b, q) >= -1e-9 and _cross(b, c, q) >= -1e-9 and _cross(c, a, q) >= -1e-9:
                    ok = False
                    break
            if ok:
                tris.append((a, b, c))
                idx.pop(k)
                ear = True
                break
        if not ear:
            # degenerate: drop the flattest vertex
            k = min(range(n), key=lambda k: abs(_cross(p[idx[k - 1]], p[idx[k]], p[idx[(k + 1) % n]])))
            idx.pop(k)
    if len(idx) == 3:
        tris.append((p[idx[0]], p[idx[1]], p[idx[2]]))
    return tris


def line_x(p: Pt2, d: Pt2, q: Pt2, e: Pt2) -> Optional[Pt2]:
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * t, p[1] + d[1] * t)


def offset_poly(p: Sequence[Pt2], dist: float, miter_limit: float = 3.0) -> List[Pt2]:
    """Offset a CCW polygon outward by ``dist`` (negative = inward), mitred."""
    n = len(p)
    out = []
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        d1 = _unit((b[0] - a[0], b[1] - a[1]))
        d2 = _unit((c[0] - b[0], c[1] - b[1]))
        n1 = (d1[1], -d1[0])
        n2 = (d2[1], -d2[0])
        pa = (a[0] + n1[0] * dist, a[1] + n1[1] * dist)
        pb = (b[0] + n2[0] * dist, b[1] + n2[1] * dist)
        x = line_x(pa, d1, pb, d2)
        if x is None or math.hypot(x[0] - b[0], x[1] - b[1]) > abs(dist) * miter_limit:
            x = (b[0] + (n1[0] + n2[0]) * 0.5 * dist, b[1] + (n1[1] + n2[1]) * 0.5 * dist)
        out.append(x)
    return out


def _unit(v: Pt2) -> Pt2:
    L = math.hypot(v[0], v[1])
    return (v[0] / L, v[1] / L) if L > 1e-12 else (1.0, 0.0)


def rot2(p: Pt2, ang: float, c: Pt2 = (0.0, 0.0)) -> Pt2:
    cs, sn = math.cos(ang), math.sin(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * cs - y * sn, c[1] + x * sn + y * cs)


def dominant_angle(p: Sequence[Pt2]) -> float:
    sx = sy = 0.0
    n = len(p)
    for i in range(n):
        a, b = p[i], p[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        th = math.atan2(dy, dx)
        sx += L * math.cos(4 * th)
        sy += L * math.sin(4 * th)
    return math.atan2(sy, sx) / 4.0


def is_star_shaped(p: Sequence[Pt2], c: Pt2) -> bool:
    n = len(p)
    return all(_cross(p[i], p[(i + 1) % n], c) > 1e-6 for i in range(n))


# --------------------------------------------------------------------------
# footprint cleanup
# --------------------------------------------------------------------------

class Footprint:
    """Clean CCW polygon + its local (OBB-aligned) frame."""

    def __init__(self, pts: List[Pt2], ang: float, origin: Pt2, rectilinear: bool, area_src: float):
        self.pts = pts
        self.ang = ang
        self.origin = origin
        self.rectilinear = rectilinear
        self.area_src = area_src

    def to_local(self, p: Pt2) -> Pt2:
        return rot2((p[0] - self.origin[0], p[1] - self.origin[1]), -self.ang)

    def to_world(self, p: Pt2) -> Pt2:
        q = rot2(p, self.ang)
        return (q[0] + self.origin[0], q[1] + self.origin[1])

    def local_pts(self) -> List[Pt2]:
        return [self.to_local(p) for p in self.pts]

    def local_bbox(self) -> Tuple[float, float, float, float]:
        lp = self.local_pts()
        xs = [p[0] for p in lp]
        ys = [p[1] for p in lp]
        return (min(xs), min(ys), max(xs), max(ys))


def _rectilinearize(loc: List[Pt2], min_len: float) -> Optional[List[Pt2]]:
    n = len(loc)
    if n < 4:
        return None
    cls = []
    for i in range(n):
        a, b = loc[i], loc[(i + 1) % n]
        cls.append("H" if abs(b[1] - a[1]) <= abs(b[0] - a[0]) else "V")
    # runs of equal class: [cls, list of (a, b, length)]
    runs: List[list] = []
    for i in range(n):
        a, b = loc[i], loc[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if runs and runs[-1][0] == cls[i]:
            runs[-1][1].append((a, b, L))
        else:
            runs.append([cls[i], [(a, b, L)]])
    if len(runs) > 1 and runs[0][0] == runs[-1][0]:
        runs[0][1] = runs[-1][1] + runs[0][1]
        runs.pop()
    if len(runs) < 4 or len(runs) % 2:
        return None

    # coordinate per run (length-weighted mean of the constant axis)
    def coord(r):
        k = 1 if r[0] == "H" else 0
        wsum = sum(max(L, 1e-3) for _, _, L in r[1])
        return sum((a[k] + b[k]) * 0.5 * max(L, 1e-3) for a, b, L in r[1]) / wsum

    R = [[r[0], coord(r), sum(L for _, _, L in r[1])] for r in runs]

    def verts(R):
        out = []
        m = len(R)
        for k in range(m):
            r0, r1 = R[k], R[(k + 1) % m]
            if r0[0] == "H":
                out.append((r1[1], r0[1]))
            else:
                out.append((r0[1], r1[1]))
        return out

    for _ in range(200):
        if len(R) < 4:
            return None
        V = verts(R)
        m = len(R)
        # run k spans vertex k-1 -> vertex k
        lens = [math.hypot(V[k][0] - V[k - 1][0], V[k][1] - V[k - 1][1]) for k in range(m)]
        k = min(range(m), key=lambda j: lens[j])
        if lens[k] >= min_len:
            break
        if m <= 4:
            return None
        # drop run k; merge its neighbours (same class)
        kp, kn = (k - 1) % m, (k + 1) % m
        wp, wn = max(R[kp][2], 1e-3), max(R[kn][2], 1e-3)
        merged = [R[kp][0], (R[kp][1] * wp + R[kn][1] * wn) / (wp + wn), R[kp][2] + R[kn][2]]
        newR = []
        for j in range(m):
            if j == k or j == kn:
                continue
            newR.append(merged if j == kp else R[j])
        R = newR
    V = verts(R)
    V = drop_collinear(V, 0.02)
    return V if len(V) >= 4 else None


def clean_footprint(poly: Sequence[Pt2]) -> Footprint:
    pts = dedupe(poly)
    if area2(pts) < 0:
        pts = pts[::-1]
    A0 = abs(area2(pts))
    ang = dominant_angle(pts)
    c = centroid(pts)
    fp_loc = [rot2((p[0] - c[0], p[1] - c[1]), -ang) for p in pts]
    perim = sum(math.hypot(fp_loc[(i + 1) % len(fp_loc)][0] - fp_loc[i][0],
                           fp_loc[(i + 1) % len(fp_loc)][1] - fp_loc[i][1]) for i in range(len(fp_loc)))
    # fraction of the outline that is axis aligned (within 20 deg)
    ax = 0.0
    for i in range(len(fp_loc)):
        a, b = fp_loc[i], fp_loc[(i + 1) % len(fp_loc)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        th = abs(math.degrees(math.atan2(dy, dx))) % 90.0
        if th < 20 or th > 70:
            ax += L
    scale = math.sqrt(max(A0, 1.0))
    eps = min(3.0, max(0.6, 0.035 * scale))
    simp = rdp_closed(fp_loc, eps)
    simp = dedupe(simp)
    if len(simp) >= 3 and area2(simp) < 0:
        simp = simp[::-1]
    min_len = min(4.0, max(1.0, 0.05 * scale))
    res: Optional[List[Pt2]] = None
    rectilinear = False
    if ax / max(perim, 1e-6) > 0.72:
        r = _rectilinearize(simp, min_len)
        if r and is_simple(r) and area2(r) > 0 and 0.82 < area2(r) / max(A0, 1e-6) < 1.18:
            res, rectilinear = r, True
    if res is None:
        s = drop_collinear(simp, 0.15)
        # merge very short edges
        changed = True
        while changed and len(s) > 3:
            changed = False
            for i in range(len(s)):
                a, b = s[i], s[(i + 1) % len(s)]
                if math.hypot(b[0] - a[0], b[1] - a[1]) < min_len * 0.6:
                    s[i] = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    s.pop((i + 1) % len(s))
                    changed = True
                    break
        if len(s) >= 3 and is_simple(s) and area2(s) > 0.5 * A0:
            res = s
        else:
            res = fp_loc if is_simple(fp_loc) else simp
    world = [rot2(p, ang) for p in res]
    world = [(p[0] + c[0], p[1] + c[1]) for p in world]
    return Footprint(world, ang, c, rectilinear, A0)


# --------------------------------------------------------------------------
# output container
# --------------------------------------------------------------------------

class Out:
    def __init__(self):
        self.quads: List[Quad] = []
        self.collision: List[CollisionPoly] = []
        self.lights: List[PointLight] = []
        self.props: List[dict] = []

    def add(self, q: Quad, subdiv: Optional[float] = None) -> Quad:
        if subdiv is not None:
            q.subdiv = subdiv
        self.quads.append(q)
        return q

    def tri(self) -> int:
        return sum(q.tri_count() for q in self.quads)


NO_SUB = 1e9          # decals / small parts: never subdivide in the bake


def quad(pts, uvs, tex) -> Quad:
    return Quad([tuple(p) for p in pts], [tuple(u) for u in uvs], tex)


# --------------------------------------------------------------------------
# edge frame
# --------------------------------------------------------------------------

class Edge:
    def __init__(self, i: int, a: Pt2, b: Pt2, u0: float, cvx_a: bool, cvx_b: bool):
        self.i = i
        self.a = a
        self.b = b
        dx, dy = b[0] - a[0], b[1] - a[1]
        self.L = math.hypot(dx, dy)
        self.t = (dx / self.L, dy / self.L) if self.L > 1e-9 else (1.0, 0.0)
        self.n = (self.t[1], -self.t[0])
        self.u0 = u0
        self.cvx_a = cvx_a
        self.cvx_b = cvx_b
        self.doors: List[dict] = []
        self.tag = ""            # style hint, e.g. 'front'

    def P(self, s: float, z: float, d: float = 0.0) -> Vec:
        return (self.a[0] + self.t[0] * s + self.n[0] * d, self.a[1] + self.t[1] * s + self.n[1] * d, z)

    def xy(self, s: float, d: float = 0.0) -> Pt2:
        return (self.a[0] + self.t[0] * s + self.n[0] * d, self.a[1] + self.t[1] * s + self.n[1] * d)

    def heading(self) -> float:
        """Panda H so that a model's -Y front faces outward along n."""
        return math.degrees(math.atan2(self.n[0], -self.n[1]))

    def ext(self, d: float) -> Tuple[float, float]:
        """End extension for a strip protruding by d (close convex corners,
        stay clear of concave ones)."""
        return (d if self.cvx_a else -d, d if self.cvx_b else -d)

    def door_zones(self, pad: float = 0.8) -> List[Tuple[float, float]]:
        return [(dd["s"] - dd["w"] / 2 - pad, dd["s"] + dd["w"] / 2 + pad) for dd in self.doors]


def _uv_tile(m, us, zs, z0, z1):
    tex, tu, tv = m
    out = []
    for u, z in zip(us, zs):
        v = (z - z0) / (z1 - z0) if tv is None else z / tv
        out.append((u / tu, v))
    return out


# ---- faces on an edge ------------------------------------------------------

def face(o: Out, e: Edge, s0, s1, z0, z1, d, m, uv=None, sub=None, back=False) -> Optional[Quad]:
    """Rectangle in the facade plane offset ``d`` outward; faces outward
    (or inward with ``back``).  ``uv`` = (u0, u1, v0, v1) explicit, else
    tiled by material in perimeter/world space."""
    if s1 - s0 < 1e-4 or z1 - z0 < 1e-4:
        return None
    m = mat(m)
    pts = [e.P(s0, z0, d), e.P(s1, z0, d), e.P(s1, z1, d), e.P(s0, z1, d)]
    if uv is None:
        uvs = _uv_tile(m, [e.u0 + s0, e.u0 + s1, e.u0 + s1, e.u0 + s0], [z0, z0, z1, z1], z0, z1)
    else:
        u0, u1, v0, v1 = uv
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if back:
        pts = [pts[1], pts[0], pts[3], pts[2]]
        uvs = [uvs[1], uvs[0], uvs[3], uvs[2]]
    return o.add(quad(pts, uvs, m[0]), sub)


def wall(o: Out, e: Edge, s0, s1, z0, z1, m, seg: float = 8.0, d: float = 0.0):
    """Tiled wall strip split for vertex lighting."""
    if s1 - s0 < 1e-4 or z1 - z0 < 1e-4:
        return
    n = max(1, int(math.ceil((s1 - s0) / seg)))
    for k in range(n):
        a = s0 + (s1 - s0) * k / n
        b = s0 + (s1 - s0) * (k + 1) / n
        face(o, e, a, b, z0, z1, d, m, sub=NO_SUB)


def ebox(o: Out, e: Edge, s0, s1, z0, z1, d0, d1, m, faces: str = "ftblr", top_m=None):
    """Box in the edge frame.  faces: f(ront) t(op) b(ottom) l(eft, s0) r(ight, s1) k(back)."""
    m = mat(m)
    tm = mat(top_m) if top_m else m
    tex, tu, tv = m
    C = e.P
    if s1 - s0 < 1e-4 or z1 - z0 < 1e-4 or d1 - d0 < 1e-4:
        return
    if "f" in faces:
        face(o, e, s0, s1, z0, z1, d1, m, sub=NO_SUB)
    if "k" in faces:
        face(o, e, s0, s1, z0, z1, d0, m, sub=NO_SUB, back=True)
    ttu = tm[1]
    if "t" in faces:
        o.add(quad([C(s0, z1, d1), C(s1, z1, d1), C(s1, z1, d0), C(s0, z1, d0)],
                   [((e.u0 + s0) / ttu, d1 / ttu), ((e.u0 + s1) / ttu, d1 / ttu), ((e.u0 + s1) / ttu, d0 / ttu),
                    ((e.u0 + s0) / ttu, d0 / ttu)], tm[0]), NO_SUB)
    if "b" in faces:
        o.add(quad([C(s0, z0, d0), C(s1, z0, d0), C(s1, z0, d1), C(s0, z0, d1)],
                   [((e.u0 + s0) / tu, d0 / tu), ((e.u0 + s1) / tu, d0 / tu), ((e.u0 + s1) / tu, d1 / tu),
                    ((e.u0 + s0) / tu, d1 / tu)], tex), NO_SUB)
    vz = (lambda z: (z - z0) / (z1 - z0)) if tv is None else (lambda z: z / tv)
    if "l" in faces:
        o.add(quad([C(s0, z0, d0), C(s0, z0, d1), C(s0, z1, d1), C(s0, z1, d0)],
                   [(d0 / tu, vz(z0)), (d1 / tu, vz(z0)), (d1 / tu, vz(z1)), (d0 / tu, vz(z1))], tex), NO_SUB)
    if "r" in faces:
        o.add(quad([C(s1, z0, d1), C(s1, z0, d0), C(s1, z1, d0), C(s1, z1, d1)],
                   [(d1 / tu, vz(z0)), (d0 / tu, vz(z0)), (d0 / tu, vz(z1)), (d1 / tu, vz(z1))], tex), NO_SUB)


def strip(o: Out, e: Edge, z0, z1, depth, m, s0=None, s1=None, faces="ftb", gaps=()):
    """Protruding horizontal band along the whole edge (corner-aware ends),
    optionally interrupted by ``gaps`` [(s0, s1)]."""
    ea, eb = e.ext(depth)
    a = (-ea if s0 is None else s0)
    b = (e.L + eb if s1 is None else s1)
    if s0 is None and not e.cvx_a:
        a = depth   # concave start: begin clear of the neighbour wall
    if s1 is None and not e.cvx_b:
        b = e.L - depth
    spans = [(a, b)]
    for g0, g1 in sorted(gaps):
        nxt = []
        for x0, x1 in spans:
            if g1 <= x0 or g0 >= x1:
                nxt.append((x0, x1))
                continue
            if g0 > x0:
                nxt.append((x0, g0))
            if g1 < x1:
                nxt.append((g1, x1))
        spans = nxt
    for x0, x1 in spans:
        if x1 - x0 > 0.05:
            f = faces
            if x0 > a + 1e-6 or (s0 is None and not e.cvx_a):
                f += "l"
            if x1 < b - 1e-6 or (s1 is None and not e.cvx_b):
                f += "r"
            ebox(o, e, x0, x1, z0, z1, 0.0, depth, m, f)


def opening(o: Out, e: Edge, s0, s1, z0, z1, depth, pane_tex, pane_uv=(0, 1, 0, 1), reveal_m="plaster_white",
            sill: bool = True):
    """Recessed pane + 4 reveal faces (the wall around it is cut by wall_row)."""
    face(o, e, s0, s1, z0, z1, -depth, (pane_tex, 1.0, None), uv=pane_uv, sub=NO_SUB)
    rm = mat(reveal_m)
    tex, tu, _ = rm
    C = e.P
    r = depth
    o.add(quad([C(s0, z0, 0), C(s0, z0, -r), C(s0, z1, -r), C(s0, z1, 0)],
               [(0, z0 / tu), (r / tu, z0 / tu), (r / tu, z1 / tu), (0, z1 / tu)], tex), NO_SUB)
    o.add(quad([C(s1, z0, -r), C(s1, z0, 0), C(s1, z1, 0), C(s1, z1, -r)],
               [(0, z0 / tu), (r / tu, z0 / tu), (r / tu, z1 / tu), (0, z1 / tu)], tex), NO_SUB)
    o.add(quad([C(s0, z1, -r), C(s1, z1, -r), C(s1, z1, 0), C(s0, z1, 0)],
               [(s0 / tu, 0), (s1 / tu, 0), (s1 / tu, r / tu), (s0 / tu, r / tu)], tex), NO_SUB)
    if sill:
        o.add(quad([C(s0, z0, 0), C(s1, z0, 0), C(s1, z0, -r), C(s0, z0, -r)],
                   [(s0 / tu, 0), (s1 / tu, 0), (s1 / tu, r / tu), (s0 / tu, r / tu)], tex), NO_SUB)


def wall_row(o: Out, e: Edge, z0, z1, holes: Sequence[Tuple[float, float, float, float]], mat_at: Callable,
             cuts: Sequence[float] = (), seg: float = 8.0, d: float = 0.0):
    """Wall strip [0, L] x [z0, z1] with rectangular holes (s0, s1, hz0, hz1)
    cut out; ``mat_at(s)`` picks the material (per terrace unit)."""
    L = e.L
    xs = {0.0, L}
    for h in holes:
        xs.add(max(0.0, min(L, h[0])))
        xs.add(max(0.0, min(L, h[1])))
    for c in cuts:
        if 0 < c < L:
            xs.add(c)
    xs = sorted(xs)
    for k in range(len(xs) - 1):
        a, b = xs[k], xs[k + 1]
        if b - a < 1e-3:
            continue
        mid = (a + b) / 2
        hz = sorted((max(z0, h[2]), min(z1, h[3])) for h in holes if h[0] <= mid <= h[1] and h[3] > z0 and h[2] < z1)
        zc = z0
        m = mat_at(mid)
        spans = []
        for hz0, hz1 in hz:
            if hz0 > zc + 1e-4:
                spans.append((zc, hz0))
            zc = max(zc, hz1)
        if z1 > zc + 1e-4:
            spans.append((zc, z1))
        for za, zb in spans:
            wall(o, e, a, b, za, zb, m, seg, d)


def bays(e: Edge, bay_w: float, margin: float, avoid: Sequence[Tuple[float, float]] = (), win_w: float = 2.0,
         min_n: int = 0) -> List[float]:
    """Centres of evenly spaced window bays along an edge, skipping ``avoid`` spans."""
    span = e.L - 2 * margin
    if span < win_w:
        return [e.L / 2] if (min_n and e.L > win_w + 0.6) else []
    n = max(min_n, int(span // bay_w))
    if n < 1:
        n = 1 if span >= win_w + 0.5 else 0
    out = []
    for k in range(n):
        c = margin + (k + 0.5) * span / n
        if any(c + win_w / 2 > a0 and c - win_w / 2 < a1 for a0, a1 in avoid):
            continue
        out.append(c)
    return out


# --------------------------------------------------------------------------
# volume: one extruded prism (a whole building or a tower on a podium)
# --------------------------------------------------------------------------

class Vol:
    def __init__(self, o: Out, pts: Sequence[Pt2], z0: float, fp: Optional[Footprint] = None):
        self.o = o
        self.pts = list(pts)
        if area2(self.pts) < 0:
            self.pts.reverse()
        self.z0 = z0
        self.fp = fp
        n = len(self.pts)
        self.edges: List[Edge] = []
        u = 0.0
        for i in range(n):
            a, b = self.pts[i], self.pts[(i + 1) % n]
            pa = self.pts[i - 1]
            pb = self.pts[(i + 2) % n]
            cvx_a = _cross(pa, a, b) > 1e-9
            cvx_b = _cross(a, b, pb) > 1e-9
            e = Edge(i, a, b, u, cvx_a, cvx_b)
            u += e.L
            self.edges.append(e)
        self.perimeter = u
        self.area = area2(self.pts)

    # -- doors ---------------------------------------------------------------
    def attach_doors(self, doors: Sequence[dict], snap: float = 3.5) -> List[dict]:
        """Assign each door to its facade edge; shift that edge onto the door
        point if it is within ``snap`` (the door model sits flush on it)."""
        spots = []
        for dd in doors or []:
            try:
                x, y = float(dd["x"]), float(dd["y"])
            except (KeyError, TypeError, ValueError):
                continue
            w = float(dd.get("width", 2.4) or 2.4)
            h = dd.get("heading")
            face_dir = None
            if h is not None:
                r = math.radians(float(h))
                face_dir = (-math.sin(r), math.cos(r))
            best, bi = None, -1
            for e in self.edges:
                if e.L < 1e-6:
                    continue
                s = (x - e.a[0]) * e.t[0] + (y - e.a[1]) * e.t[1]
                dist = (x - e.a[0]) * e.n[0] + (y - e.a[1]) * e.n[1]
                sc = max(0.0, -s, s - e.L)
                cost = abs(dist) + sc * 2
                if face_dir is not None:
                    dot = e.n[0] * face_dir[0] + e.n[1] * face_dir[1]
                    cost += (1 - dot) * 4.0
                if best is None or cost < best:
                    best, bi = cost, e.i
            if bi < 0:
                continue
            e = self.edges[bi]
            dist = (x - e.a[0]) * e.n[0] + (y - e.a[1]) * e.n[1]
            if 0.05 < abs(dist) <= snap:
                self._shift_edge(bi, dist)
                e = self.edges[bi]
            s = (x - e.a[0]) * e.t[0] + (y - e.a[1]) * e.t[1]
            # keep clear of the ends; concave ends have a perpendicular wall in front
            ma = w / 2 + (2.0 if not e.cvx_a else 0.3)
            mb = w / 2 + (2.0 if not e.cvx_b else 0.3)
            if e.L > ma + mb:
                s = max(ma, min(e.L - mb, s))
            else:
                s = max(min(w / 2 + 0.2, e.L / 2), min(e.L - w / 2 - 0.2, s)) if e.L > w + 0.4 else e.L / 2
            rec = {"s": s, "w": w, "x": e.xy(s)[0], "y": e.xy(s)[1], "heading": e.heading(), "edge": bi,
                   "src": dd}
            e.doors.append(rec)
            spots.append(rec)
        return spots

    def _shift_edge(self, i: int, dist: float):
        n = len(self.pts)
        pts = list(self.pts)
        e = self.edges[i]
        a2 = (e.a[0] + e.n[0] * dist, e.a[1] + e.n[1] * dist)
        pa = pts[i - 1]
        pb = pts[(i + 2) % n]
        b = pts[(i + 1) % n]
        na = line_x(a2, e.t, pa, _unit((e.a[0] - pa[0], e.a[1] - pa[1])))
        nb = line_x(a2, e.t, b, _unit((pb[0] - b[0], pb[1] - b[1])))
        if na is None:
            na = a2
        if nb is None:
            nb = (b[0] + e.n[0] * dist, b[1] + e.n[1] * dist)
        if math.hypot(na[0] - e.a[0], na[1] - e.a[1]) > abs(dist) * 4 + 1 or \
                math.hypot(nb[0] - b[0], nb[1] - b[1]) > abs(dist) * 4 + 1:
            return
        pts[i] = na
        pts[(i + 1) % n] = nb
        if not is_simple(pts) or area2(pts) <= 0:
            return
        keep = {k: list(self.edges[k].doors) for k in range(n)}
        self.__init__(self.o, pts, self.z0, self.fp)
        for k, ds in keep.items():
            self.edges[k].doors = ds

    def main_door(self) -> Optional[dict]:
        for e in self.edges:
            if e.doors:
                return e.doors[0]
        return None

    def longest(self, exclude_doors: bool = False) -> Edge:
        es = [e for e in self.edges if not (exclude_doors and e.doors)] or self.edges
        return max(es, key=lambda e: e.L)

    def collide(self, z1: float):
        for e in self.edges:
            if e.L < 0.05:
                continue
            self.o.collision.append(CollisionPoly([e.P(0, self.z0, 0), e.P(e.L, self.z0, 0),
                                                   e.P(e.L, z1, 0), e.P(0, z1, 0)]))

    def random_inside(self, rng: random.Random, margin: float, tries: int = 30) -> Optional[Pt2]:
        xs = [p[0] for p in self.pts]
        ys = [p[1] for p in self.pts]
        for _ in range(tries):
            q = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
            if point_in_poly(q, self.pts) and dist_poly_edges(q, self.pts) >= margin:
                return q
        return None


# --------------------------------------------------------------------------
# generic facade composer
# --------------------------------------------------------------------------

def default_spec() -> dict:
    return {
        "wall": "plaster_tan",          # material or callable(edge, s) -> material
        "units": None,                  # (min_w, max_w, [materials]) terrace units along edges
        "unit_pier": None,              # (material, width, depth) vertical strip at unit boundaries
        "G": 7.5, "S": 6.5, "n_up": 1, "attic": 1.0,
        "plinth": ("stone", 0.8, 0.15),
        "band": ("cornice_grey", 0.45, 0.25),
        "ground_band": None,            # band at top of the ground floor (else 'band')
        "cornice": ("cornice_white", 0.8, 0.5),
        "quoins": None,                 # (material, width, depth)
        "bay": 5.5, "margin": 1.6,
        "win": {"w": 2.2, "h": 3.4, "sill": 1.8, "depth": 0.3, "kind": "recess",
                "panes": [("fac_win_white", "fac_win_lit_bright")], "p_lit": 0.4,
                "reveal": "plaster_white", "frame": None, "sill_m": "stone", "lintel_m": None,
                "shutters": None, "pane_rep": 1},
        "win_strip": None,              # tower mode: {'tex': [(unlit, lit)], 'bay': w, 'p_lit': p, 'spandrel': (m, h)}
        "ground": {"kind": "windows"},
        "door": {"kind": "canopy", "frame": "stone", "canopy": "metal", "depth": 2.6, "sign": None,
                 "light": (1.0, 0.82, 0.55), "light_i": 0.9},
        "min_facade": 3.0,
    }


def storey_levels(spec: dict, z0: float) -> List[Tuple[float, float, str]]:
    """[(z_bottom, z_top, 'ground'|'upper')] + attic."""
    out = [(z0, z0 + spec["G"], "ground")]
    z = z0 + spec["G"]
    for _ in range(spec["n_up"]):
        out.append((z, z + spec["S"], "upper"))
        z += spec["S"]
    return out


def eave_z(spec: dict, z0: float) -> float:
    return z0 + spec["G"] + spec["n_up"] * spec["S"] + spec["attic"]


def _units_for_edge(e: Edge, spec: dict, rng: random.Random):
    u = spec.get("units")
    if not u:
        return None
    wmin, wmax, mats = u
    cuts, ms = [], []
    s = 0.0
    while s < e.L - 1e-6:
        w = rng.uniform(wmin, wmax)
        if e.L - (s + w) < wmin * 0.6:
            w = e.L - s
        cuts.append(s)
        ms.append(rng.choice(mats))
        s += w
    # avoid identical neighbours
    for k in range(1, len(ms)):
        if ms[k] == ms[k - 1] and len(mats) > 1:
            ms[k] = rng.choice([m for m in mats if m != ms[k - 1]])
    return cuts, ms


def compose(v: Vol, spec: dict, rng: random.Random, top_z: Optional[float] = None) -> dict:
    """Walls, openings, bands, cornice, ground floor and door dressing for
    every edge of ``v``.  Returns info (eave z, per-edge units)."""
    o = v.o
    z0 = v.z0
    levels = storey_levels(spec, z0)
    zt = eave_z(spec, z0) if top_z is None else top_z
    info = {"eave": zt, "units": {}}
    # triangle budget: thin out window dressing on big facades
    nwin = sum(len(bays(e, spec["bay"], spec["margin"], (), spec["win"]["w"])) for e in v.edges) * \
        (len(levels) if not spec.get("win_strip") else 1)
    budget = spec.get("max_windows", 110)
    if nwin > budget:
        spec = dict(spec)
        w = dict(spec["win"])
        w["frame"] = None
        w["lintel_m"] = None
        if w.get("balcony"):
            w["balcony"] = (w["balcony"][0] * budget / nwin,) + tuple(w["balcony"][1:])
        if nwin > budget * 1.8:
            w["kind"] = "decal"
            w["sill_m"] = None if nwin > budget * 3 else w.get("sill_m")
        spec["win"] = w
        if nwin > budget * 2.5:
            spec["bay"] = spec["bay"] * 1.35
    w = spec["win"]
    if spec.get("win_strip") and v.perimeter * len(levels) > 2500:
        spec = dict(spec)
        spec["win_strip"] = dict(spec["win_strip"], run_mul=min(4.0, v.perimeter * len(levels) / 2500))
    for e in v.edges:
        if e.L < 0.05:
            continue
        un = _units_for_edge(e, spec, rng) if e.L >= spec.get("units_min_edge", 6.0) else None
        if un:
            info["units"][e.i] = un
            cuts, ms = un

            def mat_at(s, cuts=cuts, ms=ms):
                k = 0
                for j, c in enumerate(cuts):
                    if s >= c:
                        k = j
                return ms[k]
        else:
            cuts = []
            wm = spec["wall"]
            if isinstance(wm, list):
                wm = wm[e.i % len(wm)]

            def mat_at(s, wm=wm):
                return wm
        dz = e.door_zones(0.6)
        plain = e.L < spec.get("min_facade", 3.0)
        # ---------------- per storey rows ----------------
        for (za, zb, kind) in levels:
            holes = []
            if spec.get("win_strip") and not plain and (kind == "upper" or spec.get("strip_ground")):
                _strip_row(o, e, za, zb, spec, rng)
                continue
            if not plain:
                if kind == "ground":
                    holes = _ground(o, e, za, zb, spec, rng, mat_at, cuts)
                elif spec.get("upper"):
                    holes = _ground(o, e, za, zb, dict(spec, ground=spec["upper"]), rng, mat_at, cuts, upper=True)
                else:
                    holes = _windows(o, e, za, zb, spec, rng, [], mat_at, upper=True)
            wall_row(o, e, za, zb, holes, mat_at, cuts)
        # attic / parapet zone
        ztop = levels[-1][1]
        if zt > ztop + 1e-4:
            wall_row(o, e, ztop, zt, [], mat_at, cuts)
        # ---------------- trims ----------------
        if spec.get("plinth") and not plain:
            pm, ph, pd = spec["plinth"]
            strip(o, e, z0, z0 + ph, pd, pm, faces="ft", gaps=[(a - 0.1, b + 0.1) for a, b in e.door_zones(0.3)])
        elif spec.get("plinth"):
            pm, ph, pd = spec["plinth"]
            strip(o, e, z0, z0 + ph, pd, pm, faces="ft")
        for k, (za, zb, kind) in enumerate(levels):
            if k == 0:
                continue
            bnd = spec.get("ground_band") if k == 1 and spec.get("ground_band") else spec.get("band")
            if bnd:
                bm, bh, bd = bnd
                strip(o, e, za - bh * 0.5, za + bh * 0.5, bd, bm)
        if spec.get("cornice"):
            cm, ch, cd = spec["cornice"]
            strip(o, e, zt - ch, zt, cd, cm)
        if spec.get("unit_pier") and cuts:
            pm, pw, pd = spec["unit_pier"]
            for c in cuts[1:]:
                if any(a - 0.3 < c < b + 0.3 for a, b in dz):
                    continue
                ebox(o, e, c - pw / 2, c + pw / 2, z0 + (spec["plinth"][1] if spec.get("plinth") else 0), zt, 0, pd,
                     pm, "flr")
        # ---------------- doors ----------------
        for dd in e.doors:
            door_dressing(o, e, dd, spec, rng)
    if spec.get("quoins"):
        qm, qw, qd = spec["quoins"]
        for e in v.edges:
            pe = v.edges[e.i - 1]
            turn = pe.t[0] * e.t[1] - pe.t[1] * e.t[0]     # sin of the corner turn
            if e.cvx_a and e.L > max(4.0, qw * 2) and turn > 0.5:
                if pe.L > max(4.0, qw * 2):
                    ebox(o, e, -qd, qw, z0, zt, 0, qd, qm, "f")
                    ebox(o, pe, pe.L - qw, pe.L + qd, z0, zt, 0, qd, qm, "f")
    return info


def _pane(w: dict, rng: random.Random) -> Tuple[str, bool]:
    unlit, lit = rng.choice(w["panes"])
    is_lit = rng.random() < w.get("p_lit", 0.4)
    return (lit if is_lit else unlit), is_lit


def _windows(o: Out, e: Edge, za, zb, spec, rng, avoid, mat_at, wspec=None, upper=False) -> List[tuple]:
    w = wspec or spec["win"]
    ww, wh = w["w"], w["h"]
    sill = w["sill"]
    holes = []
    centers = bays(e, spec["bay"], spec["margin"], avoid, ww)
    wz0 = za + sill
    wz1 = min(zb - 0.5, wz0 + wh)
    if wz1 - wz0 < 1.0:
        return holes
    kind = w.get("kind", "recess")
    for c in centers:
        s0, s1 = c - ww / 2, c + ww / 2
        tex, lit = _pane(w, rng)
        rep = w.get("pane_rep", 1)
        if kind == "recess":
            holes.append((s0, s1, wz0, wz1))
            opening(o, e, s0, s1, wz0, wz1, w.get("depth", 0.3), tex, (0, rep, 0, 1), w.get("reveal") or mat_at(c),
                    sill=not w.get("sill_m"))
        else:  # decal
            face(o, e, s0, s1, wz0, wz1, 0.04, (tex, 1.0, None), uv=(0, rep, 0, 1), sub=NO_SUB)
        if w.get("frame"):
            fm, ft = w["frame"]
            ebox(o, e, s0 - ft, s0, wz0, wz1, 0, 0.12, fm, "flr")
            ebox(o, e, s1, s1 + ft, wz0, wz1, 0, 0.12, fm, "flr")
            ebox(o, e, s0 - ft, s1 + ft, wz1, wz1 + ft, 0, 0.12, fm, "ftlr")
        if w.get("sill_m"):
            ebox(o, e, s0 - 0.25, s1 + 0.25, wz0 - 0.22, wz0, 0, 0.3, w["sill_m"], "ftlr")
        if w.get("lintel_m"):
            ebox(o, e, s0 - 0.3, s1 + 0.3, wz1, wz1 + 0.45, 0, 0.18, w["lintel_m"], "fblr")
        if w.get("shutters") and (kind != "recess" or True):
            st = rng.choice(w["shutters"])
            sw = ww * 0.5
            if s0 - sw > 0.2 and s1 + sw < e.L - 0.2 and rng.random() < w.get("p_shutter", 0.8):
                face(o, e, s0 - sw - 0.05, s0 - 0.05, wz0, wz1, 0.06, (st, 1.0, None), uv=(0, 1, 0, 1), sub=NO_SUB)
                face(o, e, s1 + 0.05, s1 + sw + 0.05, wz0, wz1, 0.06, (st, 1.0, None), uv=(1, 0, 0, 1), sub=NO_SUB)
        if upper and w.get("balcony") and rng.random() < w["balcony"][0]:
            balcony(o, e, s0 - 0.8, s1 + 0.8, wz0 - 0.3 if kind != "recess" else za + 0.1, w["balcony"][1],
                    w["balcony"][2])
    return holes


def balcony(o: Out, e: Edge, s0, s1, z, slab_m, rail_m, depth: float = 1.4):
    ebox(o, e, s0, s1, z - 0.25, z, 0, depth, slab_m, "ftblr")
    # rail + balusters
    ebox(o, e, s0, s1, z + 1.55, z + 1.7, depth - 0.12, depth, rail_m, "ftb")
    ebox(o, e, s0, s0 + 0.1, z, z + 1.55, 0, depth, rail_m, "flr")
    ebox(o, e, s1 - 0.1, s1, z, z + 1.55, 0, depth, rail_m, "flr")
    n = max(2, int((s1 - s0) / 0.45))
    for k in range(1, n):
        s = s0 + (s1 - s0) * k / n
        ebox(o, e, s - 0.04, s + 0.04, z, z + 1.55, depth - 0.1, depth - 0.02, rail_m, "f")


def _strip_row(o: Out, e: Edge, za, zb, spec, rng):
    """Tower storey: window-wall texture tiled per bay, lit/unlit runs."""
    ws = spec["win_strip"]
    bay = ws.get("bay", 4.0)
    sp = ws.get("spandrel")
    zw0 = za
    if sp:
        sm, sh = sp
        wall(o, e, 0, e.L, za, za + sh, sm, seg=8.0 * ws.get("run_mul", 1.0))
        zw0 = za + sh
    s = 0.0
    while s < e.L - 1e-6:
        run = min(e.L - s, bay * rng.randint(1, 4) * ws.get("run_mul", 1.0))
        if e.L - s - run < bay * 0.5:
            run = e.L - s
        unlit, lit = rng.choice(ws["tex"])
        tex = lit if rng.random() < ws.get("p_lit", 0.4) else unlit
        u0 = (e.u0 + s) / bay
        u1 = (e.u0 + s + run) / bay
        face(o, e, s, s + run, zw0, zb, 0.0, (tex, 1.0, None), uv=(u0, u1, 0, 1), sub=NO_SUB)
        s += run


def _ground(o: Out, e: Edge, za, zb, spec, rng, mat_at, cuts, upper=False) -> List[tuple]:
    g = spec["ground"]
    kind = g.get("kind", "windows")
    dz = e.door_zones(1.2) if not upper else []
    if kind == "plain":
        return []
    if kind == "windows":
        ws = dict(spec["win"])
        ws.update(g.get("win", {}))
        return _windows(o, e, za, zb, spec, rng, e.door_zones(0.6), mat_at, ws)
    holes = []
    if kind in ("shop", "glass", "pub"):
        if e.L < g.get("min_edge", 5.0):
            ws = dict(spec["win"])
            ws.update(g.get("win", {}))
            return _windows(o, e, za, zb, spec, rng, e.door_zones(0.6), mat_at, ws)
        gz0 = za + g.get("z0", 0.9)
        gz1 = za + g.get("z1", 5.0)
        pier = g.get("pier", 0.9)
        unit = g.get("unit", 7.0)
        margin = g.get("margin", 1.0)
        # free spans between margins and door zones
        spans = [(margin, e.L - margin)]
        for a, b in dz:
            nxt = []
            for x0, x1 in spans:
                if b <= x0 or a >= x1:
                    nxt.append((x0, x1))
                    continue
                if a > x0:
                    nxt.append((x0, a))
                if b < x1:
                    nxt.append((b, x1))
            spans = nxt
        for x0, x1 in spans:
            if x1 - x0 < 2.0:
                continue
            n = max(1, int(round((x1 - x0) / unit)))
            uw = (x1 - x0) / n
            for k in range(n):
                s0 = x0 + k * uw + pier / 2
                s1 = x0 + (k + 1) * uw - pier / 2
                if s1 - s0 < 1.2:
                    continue
                unlit, lit = rng.choice(g["glass"])
                tex = lit if rng.random() < g.get("p_lit", 0.6) else unlit
                rep = max(1, int(round((s1 - s0) / g.get("glass_w", 4.0))))
                holes.append((s0, s1, gz0, gz1))
                opening(o, e, s0, s1, gz0, gz1, g.get("depth", 0.35), tex, (0, rep, 0, 1),
                        g.get("reveal", "metal"), sill=True)
                if g.get("mullion"):
                    for j in range(1, rep):
                        s = s0 + (s1 - s0) * j / rep
                        ebox(o, e, s - 0.08, s + 0.08, gz0, gz1, -0.35, -0.2, g["mullion"], "flr")
                if g.get("awning") and rng.random() < g.get("p_awning", 0.6):
                    awning(o, e, s0 - 0.2, s1 + 0.2, gz1 + 0.35, rng.choice(g["awning"]), g.get("awning_depth", 2.2))
        if g.get("fascia"):
            fm, fh, fd = g["fascia"]
            fz1 = za + g.get("fascia_z", gz1 + 0.5 + fh)
            fms = fm if isinstance(fm, list) else [fm]
            if cuts and len(fms) > 1:
                # one sign board per terrace unit
                for k, c in enumerate(cuts):
                    c1 = cuts[k + 1] if k + 1 < len(cuts) else e.L
                    ebox(o, e, c + 0.4, c1 - 0.4, fz1 - fh, fz1, 0, fd, rng.choice(fms), "ftblr")
            else:
                strip(o, e, fz1 - fh, fz1, fd, rng.choice(fms), faces="ftb")
        return holes
    if kind == "arcade":
        # arched openings (decal bays) along the ground floor
        bw = g.get("bay", 4.5)
        cs = bays(e, bw, 1.0, dz, bw - 1.2)
        for c in cs:
            tex = rng.choice(g["tex"])
            face(o, e, c - (bw - 1.2) / 2, c + (bw - 1.2) / 2, za + 0.3, za + min(zb - za - 0.8, g.get("h", 6.0)),
                 0.04, (tex, 1.0, None), uv=(0, 1, 0, 1), sub=NO_SUB)
        return []
    if kind == "garage":
        ws = dict(spec["win"])
        ws.update(g.get("win", {}))
        if e.tag == "garage":
            gw = min(6.0, e.L - 3.0)
            c = e.L * 0.5
            holes.append((c - gw / 2, c + gw / 2, za, za + 4.6))
            opening(o, e, c - gw / 2, c + gw / 2, za, za + 4.6, 0.25, "fac_roller_door", (0, 1, 0, 1), "plaster_white",
                    sill=False)
            return holes
        return _windows(o, e, za, zb, spec, rng, e.door_zones(0.6), mat_at, ws)
    if kind == "decal_doors":
        # rows of room doors + windows (motel)
        dw = 2.4
        bw = g.get("bay", 6.0)
        cs = bays(e, bw, 1.5, dz, bw - 0.5)
        for c in cs:
            dt = rng.choice(g["doors"])
            face(o, e, c - 2.4, c - 2.4 + dw, za, za + 5.0, 0.04, (dt, 1.0, None), uv=(0, 1, 0, 1), sub=NO_SUB)
            ebox(o, e, c - 2.4 - 0.2, c + 0.2, za + 5.0, za + 5.3, 0, 0.12, "plaster_white", "ftb")
            wt, lit = _pane(spec["win"], rng)
            face(o, e, c + 0.4, c + 2.6, za + 1.8, za + 4.6, 0.04, (wt, 1.0, None), uv=(0, 1, 0, 1), sub=NO_SUB)
        return []
    return []


def awning(o: Out, e: Edge, s0, s1, z, m, depth=2.2, drop=0.9, valance=0.45):
    tex, tu, tv = mat(m)
    C = e.P
    zl = z - drop
    # sloped top (faces up/out) and underside
    top = quad([C(s0, zl, depth), C(s1, zl, depth), C(s1, z, 0.05), C(s0, z, 0.05)],
               [(s0 / tu, 0), (s1 / tu, 0), (s1 / tu, 1), (s0 / tu, 1)], tex)
    o.add(top, NO_SUB)
    o.add(quad([C(s1, zl, depth), C(s0, zl, depth), C(s0, z, 0.05), C(s1, z, 0.05)],
               [(s1 / tu, 0), (s0 / tu, 0), (s0 / tu, 1), (s1 / tu, 1)], tex), NO_SUB)
    face(o, e, s0, s1, zl - valance, zl, depth, (tex, tu, None), uv=(s0 / tu, s1 / tu, 0, 0.3), sub=NO_SUB)
    face(o, e, s0, s1, zl - valance, zl, depth - 0.02, (tex, tu, None), uv=(s0 / tu, s1 / tu, 0, 0.3), sub=NO_SUB,
         back=True)
    # side cheeks
    o.add(quad([C(s0, zl, 0.05), C(s0, zl, depth), C(s0, z, 0.05)], [(0, 0), (1, 0), (0, 1)], tex), NO_SUB)
    o.add(quad([C(s1, zl, depth), C(s1, zl, 0.05), C(s1, z, 0.05)], [(1, 0), (0, 0), (0, 1)], tex), NO_SUB)


def door_dressing(o: Out, e: Edge, dd: dict, spec: dict, rng: random.Random):
    d = spec["door"]
    kind = d.get("kind", "canopy")
    s, w = dd["s"], dd["w"]
    zb = spec.get("_z0", 0.0)
    dh = 5.0
    a, b = s - w / 2, s + w / 2
    fm = d.get("frame")
    # frame / surround
    if fm:
        ebox(o, e, a - 1.0, a - 0.3, zb, zb + dh + 0.9, 0, 0.3, fm, "flr")
        ebox(o, e, b + 0.3, b + 1.0, zb, zb + dh + 0.9, 0, 0.3, fm, "flr")
        ebox(o, e, a - 1.2, b + 1.2, zb + dh + 0.05, zb + dh + 0.9, 0, 0.36, fm, "ftblr")
    lz = zb + 5.8
    if kind == "canopy":
        dep = d.get("depth", 2.6)
        cz = zb + d.get("z", 6.3)
        ebox(o, e, a - 1.6, b + 1.6, cz, cz + 0.45, 0, dep, d.get("canopy", "metal"), "ftblr",
             top_m=d.get("canopy_top"))
        if d.get("canopy_edge"):
            ebox(o, e, a - 1.6, b + 1.6, cz + 0.05, cz + 0.4, dep, dep + 0.06, d["canopy_edge"], "f")
        lz = cz - 0.6
    elif kind == "awning":
        awning(o, e, a - 1.2, b + 1.2, zb + 6.4, d.get("awning", "awning_red"), 2.4)
    elif kind == "portico":
        portico(o, e, s, max(w + 4.0, 8.0), zb, d)
    elif kind == "porte":
        porte_cochere(o, e, s, zb, d)
        lz = zb + 7.5
    if d.get("sign"):
        sm = d["sign"]
        sz = zb + d.get("sign_z", 7.0)
        sh = d.get("sign_h", 1.4)
        ebox(o, e, a - 1.4, b + 1.4, sz, sz + sh, 0, 0.3, sm, "ftblr")
    if d.get("lamps"):
        for sx in (a - 1.2, b + 1.2):
            if 0.5 < sx < e.L - 0.5:
                x, y = e.xy(sx, 0.0)
                o.props.append({"kit": "kit_canonical", "piece": "wall_lantern", "x": x, "y": y, "z": zb + 3.2,
                                "h": e.heading()})
    lc = d.get("light", (1.0, 0.82, 0.55))
    x, y = e.xy(s, 2.2)
    o.lights.append(PointLight((x, y, lz), lc, d.get("light_i", 0.9), d.get("light_r", 11.0)))


def portico(o: Out, e: Edge, s: float, width: float, zb: float, d: dict):
    """Classical porch: columns, entablature, pediment.  Keeps the centre bay
    (>= 5 units) clear in front of the door."""
    import geom
    dep = d.get("depth", 5.0)
    H = d.get("col_h", 8.0)
    cm = mat(d.get("col_m", "stone"))
    n = d.get("cols", 4)
    width = max(width, 10.0 if n >= 4 else 7.0)
    if s - width / 2 < 0.3 or s + width / 2 > e.L - 0.3:
        width = max(6.5, min(2 * (s - 0.3), 2 * (e.L - 0.3 - s)))
    a, b = s - width / 2, s + width / 2
    # columns in pairs, the centre bay (>= 6 units) stays clear in front of the door
    half = max(1, n // 2)
    inner, outer = 3.0, max(3.2, width / 2 - 0.8)
    xs = []
    for k in range(half):
        off = inner + (outer - inner) * (k / (half - 1) if half > 1 else 1.0)
        xs += [s - off, s + off]
    for x in xs:
        cx, cy = e.xy(x, dep - 0.8)
        for q in geom.cylinder(cx, cy, zb, zb + H, 0.55, cm[0], cm[1], segs=8, caps=""):
            o.add(q, NO_SUB)
        for q in geom.bevel_box(cx - 0.8, cy - 0.8, zb, cx + 0.8, cy + 0.8, zb + 0.5, cm[0], cm[1], 0.08):
            o.add(q, NO_SUB)
        o.collision.extend(_col_box(e, x - 0.6, x + 0.6, dep - 1.4, dep - 0.2, zb, zb + H))
    ebox(o, e, a, b, zb + H, zb + H + 1.2, 0, dep, d.get("ent_m", "cornice_white"), "ftblr")
    # pediment
    if d.get("pediment", True):
        rise = min(3.5, width * 0.22)
        zp = zb + H + 1.2
        C = e.P
        tex, tu, _ = cm
        o.add(quad([C(a, zp, dep), C(b, zp, dep), C(s, zp + rise, dep)],
                   [(0, 0), ((b - a) / tu, 0), ((s - a) / tu, rise / tu)], tex), NO_SUB)
        slope = math.hypot(width / 2, rise)
        rt, rtu, _ = mat(d.get("ped_roof", "roof_slate"))
        o.add(quad([C(a - 0.3, zp - 0.1, dep + 0.3), C(s, zp + rise, dep + 0.3), C(s, zp + rise, 0), C(a - 0.3, zp - 0.1, 0)],
                   [(0, 0), (slope / rtu, 0), (slope / rtu, dep / rtu), (0, dep / rtu)], rt), NO_SUB)
        o.add(quad([C(s, zp + rise, dep + 0.3), C(b + 0.3, zp - 0.1, dep + 0.3), C(b + 0.3, zp - 0.1, 0), C(s, zp + rise, 0)],
                   [(0, 0), (slope / rtu, 0), (slope / rtu, dep / rtu), (0, dep / rtu)], rt), NO_SUB)


def porte_cochere(o: Out, e: Edge, s: float, zb: float, d: dict):
    """Deep drive-through canopy on two/four slim columns, neon edge, lit underside."""
    dep = d.get("depth", 7.0)
    width = d.get("width", 12.0)
    a, b = max(0.2, s - width / 2), min(e.L - 0.2, s + width / 2)
    cz = zb + d.get("z", 7.2)
    ebox(o, e, a, b, cz, cz + 1.0, 0, dep, d.get("canopy", "panel_cream"), "ftlr", top_m="roof_flat")
    # lit soffit
    C = e.P
    o.add(quad([C(a, cz, 0), C(b, cz, 0), C(b, cz, dep), C(a, cz, dep)],
               [(0, 0), ((b - a) / 4, 0), ((b - a) / 4, 1), (0, 1)], d.get("soffit", "panel_window01")), NO_SUB)
    if d.get("edge"):
        ebox(o, e, a, b, cz + 0.2, cz + 0.8, dep, dep + 0.08, d["edge"], "f")
        ebox(o, e, a - 0.08, a, cz + 0.2, cz + 0.8, 0, dep, d["edge"], "l")
        ebox(o, e, b, b + 0.08, cz + 0.2, cz + 0.8, 0, dep, d["edge"], "r")
    for x in (a + 0.8, b - 0.8):
        ebox(o, e, x - 0.35, x + 0.35, zb, cz, dep - 1.2, dep - 0.5, d.get("col_m", "chrome"), "ftblrk")
        o.collision.extend(_col_box(e, x - 0.35, x + 0.35, dep - 1.2, dep - 0.5, zb, cz))
    for k in range(2):
        x, y = e.xy(a + (b - a) * (k + 0.5) / 2, dep * 0.5)
        o.lights.append(PointLight((x, y, cz - 0.8), d.get("light", (1.0, 0.85, 0.6)), 1.0, 12.0))


def _col_box(e: Edge, s0, s1, d0, d1, z0, z1) -> List[CollisionPoly]:
    C = e.P
    return [CollisionPoly([C(s0, z0, d1), C(s1, z0, d1), C(s1, z1, d1), C(s0, z1, d1)]),
            CollisionPoly([C(s1, z0, d0), C(s0, z0, d0), C(s0, z1, d0), C(s1, z1, d0)]),
            CollisionPoly([C(s0, z0, d0), C(s0, z0, d1), C(s0, z1, d1), C(s0, z1, d0)]),
            CollisionPoly([C(s1, z0, d1), C(s1, z0, d0), C(s1, z1, d0), C(s1, z1, d1)])]


# --------------------------------------------------------------------------
# roofs
# --------------------------------------------------------------------------

def roof_fill(o: Out, pts: Sequence[Pt2], z: float, m, down: bool = False):
    tex, tu, _ = mat(m)
    tris = triangulate(list(pts))
    for a, b, c in tris:
        tri = [a, b, c] if not down else [a, c, b]
        o.add(quad([(p[0], p[1], z) for p in tri], [(p[0] / tu, p[1] / tu) for p in tri], tex))


def roof_flat(v: Vol, z: float, rng: random.Random, parapet: float = 1.2, wall_m="plaster_tan", coping="cornice_grey1",
              roof_m="roof_flat", clutter: Optional[dict] = None, thick: float = 0.45, wall_at=None):
    """Parapet (outer face continues the wall) + inner faces + cap + roof
    surface + rooftop clutter."""
    o = v.o
    inner = offset_poly(v.pts, -thick)
    ok = is_simple(inner) and area2(inner) > 0
    if parapet > 0.01:
        for e in v.edges:
            if e.L < 0.05:
                continue
            wm = wall_at(e) if wall_at else wall_m
            wall(o, e, 0, e.L, z, z + parapet, wm)
            if ok:
                ia, ib = inner[e.i], inner[(e.i + 1) % len(inner)]
                tex, tu, tv = mat(wm)
                Li = math.hypot(ib[0] - ia[0], ib[1] - ia[1])
                o.add(quad([(ib[0], ib[1], z), (ia[0], ia[1], z), (ia[0], ia[1], z + parapet), (ib[0], ib[1], z + parapet)],
                           [(0, 0), (Li / tu, 0), (Li / tu, parapet / (tv or tu)), (0, parapet / (tv or tu))], tex), NO_SUB)
                ct, ctu, _ = mat(coping)
                o.add(quad([(e.a[0], e.a[1], z + parapet), (e.b[0], e.b[1], z + parapet), (ib[0], ib[1], z + parapet),
                            (ia[0], ia[1], z + parapet)],
                           [(0, 0), (e.L / ctu, 0), (Li / ctu, 1), (0, 1)], ct), NO_SUB)
        for e in v.edges:
            if e.L > 0.05:
                strip(o, e, z + parapet - 0.3, z + parapet + 0.05, 0.2, coping, faces="ftb")
    roof_fill(o, inner if ok else v.pts, z + 0.02, roof_m)
    if clutter:
        rooftop_clutter(v, z, rng, clutter)


def rooftop_clutter(v: Vol, z: float, rng: random.Random, c: dict):
    import geom
    o = v.o
    area = v.area
    n = int(min(c.get("max", 8), max(c.get("min", 0), area / c.get("per", 220.0))))
    ang = v.fp.ang if v.fp else 0.0
    cs, sn = math.cos(ang), math.sin(ang)
    kinds = c.get("kinds", ["ac", "ac", "vent", "tank", "antenna", "bulkhead"])
    placed: List[Tuple[Pt2, float]] = []
    for k in range(n):
        kind = rng.choice(kinds)
        size = {"ac": 2.0, "vent": 1.0, "tank": 2.6, "antenna": 1.0, "bulkhead": 3.0, "skylight": 3.5,
                "sign": 4.0}.get(kind, 2.0)
        p = None
        for _ in range(12):
            q = v.random_inside(rng, size + 1.0, 8)
            if q and all(math.hypot(q[0] - r[0], q[1] - r[1]) > size + rs + 0.5 for r, rs in placed):
                p = q
                break
        if not p:
            continue
        placed.append((p, size))

        def lbox(x0, y0, z0_, x1, y1, z1_, m, top=True, bevel=0.0):
            tex, tu, _ = mat(m)
            if bevel > 0:
                qs = geom.bevel_box(x0, y0, z0_, x1, y1, z1_, tex, tu, bevel)
            else:
                from sm_common import box as _box
                qs = _box(x0, y0, z0_, x1, y1, z1_, tex, tu, faces="nsew" + ("t" if top else ""))
            for q in geom.rotate(qs, math.degrees(ang)):
                q2 = Quad([(pt[0] + p[0], pt[1] + p[1], pt[2]) for pt in q.pts], q.uvs, q.tex, None, q.shade, q.group,
                          q.vnormals)
                o.add(q2, NO_SUB)

        if kind == "ac":
            w, d_, h = rng.uniform(1.8, 2.8), rng.uniform(1.4, 2.0), rng.uniform(1.0, 1.6)
            lbox(-w / 2, -d_ / 2, z, w / 2, d_ / 2, z + h, "steel", bevel=0.06)
            gt = "fac_ac_grille"
            r = min(w, d_) * 0.42
            pts = [(-r, -r), (r, -r), (r, r), (-r, r)]
            o.add(quad([(p[0] + cs * x - sn * y, p[1] + sn * x + cs * y, z + h + 0.02) for x, y in pts],
                       [(0, 0), (1, 0), (1, 1), (0, 1)], gt), NO_SUB)
        elif kind == "vent":
            lbox(-0.4, -0.4, z, 0.4, 0.4, z + 1.2, "metal")
            lbox(-0.6, -0.6, z + 1.2, 0.6, 0.6, z + 1.45, "steel")
        elif kind == "tank":
            tm = mat(c.get("tank_m", "wood_dark"))
            for lx, ly in ((-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)):
                lbox(lx - 0.12, ly - 0.12, z, lx + 0.12, ly + 0.12, z + 2.2, "metal", top=False)
            for q in geom.cylinder(p[0], p[1], z + 2.2, z + 5.0, 1.45, tm[0], tm[1], segs=10, caps="b"):
                o.add(q, NO_SUB)
            for q in geom.frustum(p[0], p[1], z + 5.0, z + 6.0, 1.55, 0.0, "metal_black_02", 40.0, segs=10, caps=""):
                o.add(q, NO_SUB)
        elif kind == "antenna":
            hh = rng.uniform(4, 9)
            lbox(-0.08, -0.08, z, 0.08, 0.08, z + hh, "metal")
            for k2 in range(2):
                zz = z + hh * (0.55 + 0.25 * k2)
                lbox(-0.9, -0.04, zz, 0.9, 0.04, zz + 0.08, "metal")
        elif kind == "bulkhead":
            lbox(-1.6, -1.4, z, 1.6, 1.4, z + 3.2, c.get("bulk_m", "concrete"))
            lbox(-1.8, -1.6, z + 3.2, 1.8, 1.6, z + 3.45, "roof_concrete")
        elif kind == "skylight":
            lbox(-1.6, -1.0, z, 1.6, 1.0, z + 0.9, "glass_tint", bevel=0.25)


def rect_decompose(lp: Sequence[Pt2], max_cells: int = 24) -> Optional[List[Tuple[float, float, float, float]]]:
    xs = sorted(set(round(p[0], 4) for p in lp))
    ys = sorted(set(round(p[1], 4) for p in lp))
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx < 1 or ny < 1 or nx > max_cells or ny > max_cells:
        return None
    inside = [[point_in_poly(((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2), lp) for j in range(ny)]
              for i in range(nx)]
    used = [[False] * ny for _ in range(nx)]
    rects = []
    for _ in range(64):
        best, br = 0.0, None
        for i0 in range(nx):
            for j0 in range(ny):
                if not inside[i0][j0] or used[i0][j0]:
                    continue
                jmax = ny
                for i1 in range(i0, nx):
                    if not inside[i1][j0] or used[i1][j0]:
                        break
                    j1 = j0
                    while j1 + 1 < jmax and inside[i1][j1 + 1] and not used[i1][j1 + 1]:
                        j1 += 1
                    jmax = j1 + 1
                    a = (xs[i1 + 1] - xs[i0]) * (ys[jmax] - ys[j0])
                    if a > best:
                        best, br = a, (i0, j0, i1, jmax - 1)
        if not br:
            break
        i0, j0, i1, j1 = br
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                used[i][j] = True
        rects.append((xs[i0], ys[j0], xs[i1 + 1], ys[j1 + 1]))
    return rects


def _roof_poly(o: Out, fp_to_world, pts_local, uvs, tex):
    pts = []
    for (x, y, z) in pts_local:
        wx, wy = fp_to_world((x, y))
        pts.append((wx, wy, z))
    o.add(quad(pts, uvs, tex), NO_SUB)


def hip_rect(o: Out, to_world, x0, y0, x1, y1, z, m, pitch=0.5, overhang=0.8, kind="hip", gable_m=None,
             fascia_m="wood_dark", max_rise=14.0, soffit_m=None) -> float:
    """Hip/gable roof over a local rectangle.  Returns the ridge z."""
    tex, tu, _ = mat(m)
    flip = (x1 - x0) < (y1 - y0)
    if flip:  # work with the ridge along local x
        def W(p):
            return to_world((p[1], p[0]))
        x0, y0, x1, y1 = y0, x0, y1, x1
    else:
        W = to_world
    o_ = overhang
    X0, Y0, X1, Y1 = x0 - o_, y0 - o_, x1 + o_, y1 + o_
    D = Y1 - Y0
    half = D / 2
    rise = min(pitch * (y1 - y0) / 2, max_rise)
    p = rise / max((y1 - y0) / 2, 1e-3)
    ze = z + 0.1 - o_ * p
    zr = ze + p * half
    cy = (Y0 + Y1) / 2
    k = math.sqrt(1 + p * p)

    def add(pl, uvs, t=tex):
        pts = []
        for (x, y, zz) in pl:
            wx, wy = W((x, y))
            pts.append((wx, wy, zz))
        q = quad(pts, uvs, t)
        if flip:   # mirrored frame flips winding
            q = quad(pts[::-1], uvs[::-1], t)
        o.add(q, NO_SUB)

    if kind == "hip" and (X1 - X0) > D + 1e-3:
        ra, rb = X0 + half, X1 - half
    elif kind == "hip":
        ra = rb = (X0 + X1) / 2
    else:
        ra, rb = X0, X1
    sl = half * k / tu
    # south / north slopes
    add([(X0, Y0, ze), (X1, Y0, ze), (rb, cy, zr), (ra, cy, zr)],
        [(X0 / tu, 0), (X1 / tu, 0), (rb / tu, sl), (ra / tu, sl)])
    add([(X1, Y1, ze), (X0, Y1, ze), (ra, cy, zr), (rb, cy, zr)],
        [(-X1 / tu, 0), (-X0 / tu, 0), (-ra / tu, sl), (-rb / tu, sl)])
    if kind == "hip":
        add([(X0, Y1, ze), (X0, Y0, ze), (ra, cy, zr)], [(Y1 / tu, 0), (Y0 / tu, 0), (cy / tu, (ra - X0) * k / tu)])
        add([(X1, Y0, ze), (X1, Y1, ze), (rb, cy, zr)], [(Y0 / tu, 0), (Y1 / tu, 0), (cy / tu, (X1 - rb) * k / tu)])
    else:
        # undersides of the barge overhang + gable walls
        add([(X1, Y0, ze), (X0, Y0, ze), (ra, cy, zr), (rb, cy, zr)][::-1],
            [(X1 / tu, 0), (X0 / tu, 0), (ra / tu, sl), (rb / tu, sl)][::-1])
        add([(X0, Y1, ze), (X1, Y1, ze), (rb, cy, zr), (ra, cy, zr)][::-1],
            [(X0 / tu, 0), (X1 / tu, 0), (rb / tu, sl), (ra / tu, sl)][::-1])
        gm = mat(gable_m or "plaster_white")
        gt, gtu, gtv = gm
        gtv = gtv or gtu
        zt = zr - o_ * p * 0.0 - 0.05
        # roof plane at wall line y0: ze + p*o_ ~ z+0.1
        for xw, sgn in ((x0, -1), (x1, 1)):
            if sgn < 0:
                add([(xw, y1, z), (xw, y0, z), (xw, (y0 + y1) / 2, zt)],
                    [(y1 / gtu, z / gtv), (y0 / gtu, z / gtv), ((y0 + y1) / 2 / gtu, zt / gtv)], gt)
            else:
                add([(xw, y0, z), (xw, y1, z), (xw, (y0 + y1) / 2, zt)],
                    [(y0 / gtu, z / gtv), (y1 / gtu, z / gtv), ((y0 + y1) / 2 / gtu, zt / gtv)], gt)
    # fascia + soffit along the eaves (long sides; all four for hip)
    ft, ftu, _ = mat(fascia_m)
    fh = 0.35
    sides = [((X0, Y0), (X1, Y0)), ((X1, Y1), (X0, Y1))]
    if kind == "hip":
        sides += [((X1, Y0), (X1, Y1)), ((X0, Y1), (X0, Y0))]
    st, stu, _ = mat(soffit_m or fascia_m)
    for (ax, ay), (bx, by) in sides:
        L = math.hypot(bx - ax, by - ay)
        add([(ax, ay, ze - fh), (bx, by, ze - fh), (bx, by, ze), (ax, ay, ze)],
            [(0, 0), (L / ftu, 0), (L / ftu, 1), (0, 1)], ft)
        # soffit: from eave edge back to the wall line, facing down
        nx_, ny_ = (by - ay) / L, -(bx - ax) / L   # outward
        ia = (ax - nx_ * o_ + (bx - ax) / L * (o_ if kind == "hip" else 0),
              ay - ny_ * o_ + (by - ay) / L * (o_ if kind == "hip" else 0))
        ib = (bx - nx_ * o_ - (bx - ax) / L * (o_ if kind == "hip" else 0),
              by - ny_ * o_ - (by - ay) / L * (o_ if kind == "hip" else 0))
        add([(ia[0], ia[1], ze - 0.02), (ib[0], ib[1], ze - 0.02), (bx, by, ze - 0.02), (ax, ay, ze - 0.02)],
            [(0, 0), (L / stu, 0), (L / stu, o_ / stu), (0, o_ / stu)], st)
    return zr


def pyramid_roof(o: Out, pts: Sequence[Pt2], z: float, m, pitch=0.5, overhang=0.8, fascia_m="wood_dark",
                 max_rise=14.0) -> float:
    tex, tu, _ = mat(m)
    c = centroid(pts)
    rmean = sum(math.hypot(p[0] - c[0], p[1] - c[1]) for p in pts) / len(pts)
    rise = min(pitch * rmean, max_rise)
    zr = z + rise
    outer = offset_poly(pts, overhang)
    n = len(pts)
    ze = z - overhang * rise / max(rmean, 1e-3)
    ft, ftu, _ = mat(fascia_m)
    for i in range(n):
        a, b = outer[i], outer[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-4:
            continue
        hd = dist_seg(c, a, b)
        sl = math.hypot(hd, zr - ze)
        t = ((c[0] - a[0]) * (b[0] - a[0]) + (c[1] - a[1]) * (b[1] - a[1])) / max(L, 1e-6)
        o.add(quad([(a[0], a[1], ze), (b[0], b[1], ze), (c[0], c[1], zr)],
                   [(0, 0), (L / tu, 0), (t / tu, sl / tu)], tex), NO_SUB)
        o.add(quad([(a[0], a[1], ze - 0.35), (b[0], b[1], ze - 0.35), (b[0], b[1], ze), (a[0], a[1], ze)],
                   [(0, 0), (L / ftu, 0), (L / ftu, 1), (0, 1)], ft), NO_SUB)
        pa, pb = pts[i], pts[(i + 1) % n]
        o.add(quad([(pa[0], pa[1], ze - 0.02), (pb[0], pb[1], ze - 0.02), (b[0], b[1], ze - 0.02), (a[0], a[1], ze - 0.02)],
                   [(0, 0), (1, 0), (1, 1), (0, 1)], ft), NO_SUB)
    return zr


def roof_pitched(v: Vol, z: float, rng: random.Random, m, pitch=0.5, overhang=0.8, kind="hip", gable_m=None,
                 fascia_m="wood_dark", chimneys: Optional[dict] = None, max_rise=14.0, min_side=3.0,
                 flat_fallback: Optional[dict] = None) -> float:
    """Pitched roof over the volume: hip/gable per rectangle of a rectilinear
    footprint, a pyramid over star-shaped outlines, flat otherwise."""
    o = v.o
    fp = v.fp
    zr = z
    lp = [fp.to_local(p) for p in v.pts] if fp else None
    rects = None
    if fp and fp.rectilinear:
        rects = rect_decompose(lp)
    if rects:
        big = [r for r in rects if min(r[2] - r[0], r[3] - r[1]) >= min_side]
        small = [r for r in rects if min(r[2] - r[0], r[3] - r[1]) < min_side]
        if not big:
            rects = None
        else:
            for r in big:
                k = kind
                zr = max(zr, hip_rect(o, fp.to_world, r[0], r[1], r[2], r[3], z, m, pitch, overhang, k, gable_m,
                                      fascia_m, max_rise))
                if chimneys and rng.random() < chimneys.get("p", 0.7):
                    _chimney(o, fp.to_world, r, z, pitch, max_rise, chimneys, rng)
            for r in small:
                pts = [fp.to_world(q) for q in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3]))]
                roof_fill(o, pts, z + 0.05, m if not flat_fallback else flat_fallback.get("roof_m", "roof_flat"))
            return zr
    c = centroid(v.pts)
    if is_star_shaped(v.pts, c):
        return pyramid_roof(o, v.pts, z, m, pitch * 0.8, overhang, fascia_m, max_rise)
    ff = flat_fallback or {}
    roof_flat(v, z, rng, ff.get("parapet", 1.0), ff.get("wall_m", "plaster_white"), roof_m=ff.get("roof_m", "roof_flat"))
    return z + 1.0


def _chimney(o: Out, to_world, r, z, pitch, max_rise, ch: dict, rng: random.Random):
    import geom
    x0, y0, x1, y1 = r
    W, D = x1 - x0, y1 - y0
    flip = W < D
    rise = min(pitch * min(W, D) / 2, max_rise)
    m = mat(ch.get("m", "brick_brown"))
    cw, cd = 1.8, 1.1
    # at one gable end, on the ridge line
    if not flip:
        cx = x0 + 1.4 if rng.random() < 0.5 else x1 - 1.4
        cy = (y0 + y1) / 2 + rng.uniform(-0.5, 0.5)
    else:
        cy = y0 + 1.4 if rng.random() < 0.5 else y1 - 1.4
        cx = (x0 + x1) / 2 + rng.uniform(-0.5, 0.5)
    from sm_common import box as _box
    zt = z + rise + 2.2
    corners = [(cx - cw / 2, cy - cd / 2), (cx + cw / 2, cy - cd / 2), (cx + cw / 2, cy + cd / 2), (cx - cw / 2, cy + cd / 2)]
    wc = [to_world(p) for p in corners]
    # build an oriented box from world corners
    pr = Vol(o, wc, z)
    for e in pr.edges:
        wall(o, e, 0, e.L, z, zt, ch.get("m", "brick_brown"))
        ebox(o, e, -0.15, e.L + 0.15, zt, zt + 0.35, 0, 0.15, "stone", "ftb")
    roof_fill(o, wc, zt + 0.35, "metal")
    # pots
    for k in range(ch.get("pots", 2)):
        f = (k + 0.5) / ch.get("pots", 2)
        px, py = to_world((cx - cw / 2 + cw * f, cy)) if not flip else to_world((cx, cy - cw / 2 + cw * f))
        for q in geom.cylinder(px, py, zt + 0.35, zt + 1.1, 0.22, "roof03", 2.0, segs=6, caps="t"):
            o.add(q, NO_SUB)
