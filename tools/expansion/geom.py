"""Richer mesh primitives for the expansion kits.

Everything returns ``List[Quad]`` (a ``Quad`` is any convex polygon with 3..N
vertices, see ``sm_common.Quad``) so pieces can freely mix these with the
original axis-aligned ``box`` helpers.  Conventions match ``sm_common``:
Z-up, units = world units, UVs scaled by ``tile`` (world units per texture
repeat) so texel density matches the canonical assets.

Smooth-shaded primitives (cylinders, lathes, spheres, tori) carry per-vertex
normals, so the vertex-light bake gives soft round shading instead of the
faceted look of flat boxes.  Caps and chamfer faces stay flat.

Budget guidance (canonical props are low-poly): use ``segs`` 8 for small
round things (legs, knobs), 12 for medium (stools, lamp shades, planters),
16 only for hero pieces (fountain basin, chandelier ring).
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from sm_common import Quad, Vec, v_add, v_cross, v_len, v_norm, v_sub

Pt2 = Tuple[float, float]


# --------------------------------------------------------------------------
# basic polygons
# --------------------------------------------------------------------------

def poly(pts: Sequence[Vec], tex: str, tile: float, shade: float = 1.0, uv_axes: Optional[str] = None,
         group: str = "geom") -> Quad:
    """Planar convex polygon (CCW seen from the front) with planar-projected UVs.

    ``uv_axes`` picks the projection: 'xy', 'xz', 'yz'; default = the plane
    the face normal is most aligned with (box-mapping)."""
    q = Quad(list(pts), [(0.0, 0.0)] * len(pts), tex, shade=shade, group=group)
    q.uvs = _project_uvs(q.pts, q.normal, tile, uv_axes)
    return q


def _project_uvs(pts: Sequence[Vec], n: Vec, tile: float, axes: Optional[str] = None) -> List[Pt2]:
    if axes is None:
        ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
        if az >= ax and az >= ay:
            axes = "xy"
        elif ay >= ax:
            axes = "xz"
        else:
            axes = "yz"
    out = []
    for p in pts:
        if axes == "xy":
            u, v = p[0], p[1]
        elif axes == "xz":
            u, v = p[0] * (-1 if n[1] > 0 else 1), p[2]
        else:
            u, v = p[1] * (1 if n[0] > 0 else -1), p[2]
        out.append((u / tile, v / tile))
    return out


def _ring(cx: float, cy: float, z: float, r: float, segs: int, a0: float = 0.0, a1: float = 2 * math.pi
          ) -> List[Vec]:
    closed = abs((a1 - a0) - 2 * math.pi) < 1e-6
    n = segs if closed else segs + 1
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / segs), cy + r * math.sin(a0 + (a1 - a0) * i / segs), z)
            for i in range(n)]


def disc(cx: float, cy: float, z: float, r: float, tex: str, tile: float, segs: int = 12, up: bool = True,
         shade: float = 1.0, a0: float = 0.0) -> List[Quad]:
    """Flat circular cap (one n-gon).  ``up`` faces +Z, else -Z.  ``a0``
    rotates the polygon (match a lathe started at the same angle)."""
    ring = _ring(cx, cy, z, r, segs, a0, a0 + 2 * math.pi)
    if not up:
        ring = ring[::-1]
    return [poly(ring, tex, tile, shade, "xy")]


# --------------------------------------------------------------------------
# solids of revolution
# --------------------------------------------------------------------------

def lathe(profile: Sequence[Pt2], tex: str, tile: float, cx: float = 0.0, cy: float = 0.0, segs: int = 12,
          cap_top: bool = True, cap_bottom: bool = False, shade: float = 1.0, smooth: bool = True,
          a0: float = 0.0, a1: float = 2 * math.pi, cap_tex: Optional[str] = None,
          crease: Optional[float] = None) -> List[Quad]:
    """Revolve a profile of (radius, z) points (bottom -> top) about the Z axis
    at (cx, cy).  Outward-facing.  U wraps around the circumference in world
    units, V runs along the profile length.

    The profile is the silhouette walked with the solid on its left (up the
    outside, inward across a top, outward under an overhang).

    ``crease`` (degrees, optional): profile corners sharper than this keep a
    hard edge (separate normals per side) instead of being smoothed — e.g.
    ``crease=40`` for turned legs / lamp bases with crisp shoulders.  Default
    (None) smooths every profile vertex as before."""
    out: List[Quad] = []
    closed = abs((a1 - a0) - 2 * math.pi) < 1e-6
    # profile tangents -> 2D normals (pointing outward)
    m = len(profile)
    # a profile whose first and last points coincide (torus tube, ring) is a
    # closed loop: its end normals must use the wrapped neighbours, or the
    # seam shades with a visible crease.
    loop = m > 3 and abs(profile[0][0] - profile[-1][0]) < 1e-9 and abs(profile[0][1] - profile[-1][1]) < 1e-9
    pn: List[Pt2] = []
    for i in range(m):
        a = profile[max(0, i - 1)] if not (loop and i == 0) else profile[m - 2]
        b = profile[min(m - 1, i + 1)] if not (loop and i == m - 1) else profile[1]
        dr, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dr, dz) or 1.0
        pn.append((dz / L, -dr / L))
    # per-segment normals, then per-segment-end normals honouring ``crease``
    sn: List[Pt2] = []
    for i in range(m - 1):
        dr, dz = profile[i + 1][0] - profile[i][0], profile[i + 1][1] - profile[i][1]
        L = math.hypot(dr, dz) or 1.0
        sn.append((dz / L, -dr / L))
    seg_n0: List[Pt2] = []
    seg_n1: List[Pt2] = []
    for i in range(m - 1):
        if crease is None:
            seg_n0.append(pn[i]); seg_n1.append(pn[i + 1]); continue
        cc = math.cos(math.radians(crease))

        def avg(a: Pt2, b: Pt2) -> Pt2:
            x, y = a[0] + b[0], a[1] + b[1]
            L2 = math.hypot(x, y) or 1.0
            return (x / L2, y / L2)
        prv = sn[i - 1] if i > 0 else (sn[-1] if loop else None)
        nxt = sn[i + 1] if i + 1 < m - 1 else (sn[0] if loop else None)
        n0 = avg(prv, sn[i]) if prv is not None and prv[0] * sn[i][0] + prv[1] * sn[i][1] >= cc else sn[i]
        n1 = avg(sn[i], nxt) if nxt is not None and sn[i][0] * nxt[0] + sn[i][1] * nxt[1] >= cc else sn[i]
        seg_n0.append(n0); seg_n1.append(n1)
    vacc = [0.0]
    for i in range(1, m):
        vacc.append(vacc[-1] + math.hypot(profile[i][0] - profile[i - 1][0], profile[i][1] - profile[i - 1][1]))
    for s in range(segs):
        t0 = a0 + (a1 - a0) * s / segs
        t1 = a0 + (a1 - a0) * (s + 1) / segs
        c0, s0, c1, s1 = math.cos(t0), math.sin(t0), math.cos(t1), math.sin(t1)
        for i in range(m - 1):
            (r0, z0), (r1, z1) = profile[i], profile[i + 1]
            if (r0 < 1e-6 and r1 < 1e-6) or (abs(r1 - r0) < 1e-9 and abs(z1 - z0) < 1e-9):
                continue
            ravg = max(0.05, (r0 + r1) / 2)
            u0, u1 = ravg * t0 / tile, ravg * t1 / tile
            v0, v1 = vacc[i] / tile, vacc[i + 1] / tile
            pa = (cx + r0 * c0, cy + r0 * s0, z0)
            pb = (cx + r0 * c1, cy + r0 * s1, z0)
            pc = (cx + r1 * c1, cy + r1 * s1, z1)
            pd = (cx + r1 * c0, cy + r1 * s0, z1)
            if smooth:
                e0, e1 = seg_n0[i], seg_n1[i]
                na = v_norm((e0[0] * c0, e0[0] * s0, e0[1]))
                nb = v_norm((e0[0] * c1, e0[0] * s1, e0[1]))
                nc = v_norm((e1[0] * c1, e1[0] * s1, e1[1]))
                nd = v_norm((e1[0] * c0, e1[0] * s0, e1[1]))
            if r0 < 1e-6:      # apex at bottom -> triangle
                pts, uvs = [pa, pc, pd], [(u0, v0), (u1, v1), (u0, v1)]
                vns = [na, nc, nd] if smooth else None
            elif r1 < 1e-6:    # apex at top -> triangle
                pts, uvs = [pa, pb, pc], [(u0, v0), (u1, v0), (u1, v1)]
                vns = [na, nb, nc] if smooth else None
            else:
                pts, uvs = [pa, pb, pc, pd], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                vns = [na, nb, nc, nd] if smooth else None
            out.append(Quad(pts, uvs, tex, shade=shade, vnormals=vns))
    ct = cap_tex or tex
    if closed:
        if cap_top and profile[-1][0] > 1e-6:
            out += disc(cx, cy, profile[-1][1], profile[-1][0], ct, tile, segs, True, shade, a0)
        if cap_bottom and profile[0][0] > 1e-6:
            out += disc(cx, cy, profile[0][1], profile[0][0], ct, tile, segs, False, shade, a0)
    return out


def cylinder(cx: float, cy: float, z0: float, z1: float, r: float, tex: str, tile: float, segs: int = 12,
             caps: str = "t", shade: float = 1.0, cap_tex: Optional[str] = None) -> List[Quad]:
    """Upright cylinder.  ``caps`` subset of 'tb'."""
    return lathe([(r, z0), (r, z1)], tex, tile, cx, cy, segs, "t" in caps, "b" in caps, shade, cap_tex=cap_tex)


def frustum(cx: float, cy: float, z0: float, z1: float, r0: float, r1: float, tex: str, tile: float,
            segs: int = 12, caps: str = "t", shade: float = 1.0, cap_tex: Optional[str] = None) -> List[Quad]:
    """Truncated cone (r0 at z0, r1 at z1); r1 = 0 gives a cone."""
    return lathe([(r0, z0), (r1, z1)], tex, tile, cx, cy, segs, "t" in caps, "b" in caps, shade, cap_tex=cap_tex)


def sphere(cx: float, cy: float, cz: float, r: float, tex: str, tile: float, segs: int = 10, rings: int = 6,
           shade: float = 1.0, z_scale: float = 1.0, lower: bool = True) -> List[Quad]:
    """UV sphere (or upper hemisphere with ``lower=False``)."""
    start = -math.pi / 2 if lower else 0.0
    prof = []
    for i in range(rings + 1):
        a = start + (math.pi / 2 - start) * i / rings
        prof.append((r * math.cos(a), cz + r * math.sin(a) * z_scale))
    prof[0] = (0.0, prof[0][1]) if lower else prof[0]
    prof[-1] = (0.0, prof[-1][1])
    return lathe(prof, tex, tile, cx, cy, segs, False, False, shade)


def torus(cx: float, cy: float, cz: float, R: float, r: float, tex: str, tile: float, segs: int = 16,
          tube_segs: int = 6, shade: float = 1.0) -> List[Quad]:
    """Horizontal ring (e.g. chandelier hoop, tyre, rope coil)."""
    prof = [(R + r * math.cos(a), cz + r * math.sin(a))
            for a in [-math.pi + 2 * math.pi * i / tube_segs for i in range(tube_segs + 1)]]
    return lathe(prof, tex, tile, cx, cy, segs, False, False, shade)


# --------------------------------------------------------------------------
# beveled / extruded shapes
# --------------------------------------------------------------------------

def prism(outline: Sequence[Pt2], z0: float, z1: float, tex: str, tile: float, caps: str = "t",
          cap_tex: Optional[str] = None, shade: float = 1.0) -> List[Quad]:
    """Extrude a convex CCW 2D outline (seen from above) between z0 and z1.
    Flat-shaded sides (hard edges), optional n-gon caps."""
    out: List[Quad] = []
    n = len(outline)
    u = 0.0
    for i in range(n):
        a, b = outline[i], outline[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-6:
            continue
        out.append(Quad([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)],
                        [(u / tile, z0 / tile), ((u + L) / tile, z0 / tile), ((u + L) / tile, z1 / tile),
                         (u / tile, z1 / tile)], tex, shade=shade))
        u += L
    ct = cap_tex or tex
    if "t" in caps:
        out.append(poly([(p[0], p[1], z1) for p in outline], ct, tile, shade, "xy"))
    if "b" in caps:
        out.append(poly([(p[0], p[1], z0) for p in reversed(outline)], ct, tile, shade, "xy"))
    return out


def rounded_rect(x0: float, y0: float, x1: float, y1: float, r: float, segs: int = 3) -> List[Pt2]:
    """CCW outline of a rectangle with rounded (segs per corner) or chamfered
    (segs=1) corners — feed to ``prism``."""
    r = max(0.0, min(r, (x1 - x0) / 2 - 1e-4, (y1 - y0) / 2 - 1e-4))
    if r <= 1e-6:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    out: List[Pt2] = []
    for (cx, cy, a0) in ((x1 - r, y0 + r, -math.pi / 2), (x1 - r, y1 - r, 0.0),
                         (x0 + r, y1 - r, math.pi / 2), (x0 + r, y0 + r, math.pi)):
        for i in range(segs + 1):
            a = a0 + (math.pi / 2) * i / segs
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def regular_polygon(cx: float, cy: float, r: float, n: int, rot: float = 0.0) -> List[Pt2]:
    return [(cx + r * math.cos(rot + 2 * math.pi * i / n), cy + r * math.sin(rot + 2 * math.pi * i / n))
            for i in range(n)]


def bevel_box(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, tex: str, tile: float,
              bevel: float = 0.08, top_tex: Optional[str] = None, top: bool = True, bottom: bool = False,
              shade: float = 1.0) -> List[Quad]:
    """Box with chamfered vertical edges and a chamfered top rim — catches a
    highlight in the vertex bake so furniture stops looking like cardboard."""
    b = max(0.0, min(bevel, (x1 - x0) / 3, (y1 - y0) / 3, (z1 - z0) / 3))
    if b <= 1e-6:
        from sm_common import box as _plain_box
        faces = "nsew" + ("t" if top else "") + ("b" if bottom else "")
        return _plain_box(x0, y0, z0, x1, y1, z1, tex, tile, top_tex=top_tex, faces=faces, shade=shade)
    out = prism(rounded_rect(x0, y0, x1, y1, b, 1), z0, z1 - b if top else z1, tex, tile,
                caps="b" if bottom else "", shade=shade)
    if top:
        tt = top_tex or tex
        outer = rounded_rect(x0, y0, x1, y1, b, 1)
        inner = rounded_rect(x0 + b, y0 + b, x1 - b, y1 - b, 0.0, 1)
        # chamfer ring: connect outer rim (z1-b) to inner rim (z1); map inner
        # rectangle corners to the matching chamfered outline points.
        # outer outline (8 pts) starts at (x1-b, y0); straight side k of the
        # inner rectangle (S, E, N, W) pairs with these outer points.
        idx = [(7, 0), (1, 2), (3, 4), (5, 6)]
        sides = [(inner[0], inner[1]), (inner[1], inner[2]), (inner[2], inner[3]), (inner[3], inner[0])]
        for k, (ia, ib) in enumerate(sides):
            oa, ob = outer[idx[k][0]], outer[idx[k][1]]
            out.append(poly([(oa[0], oa[1], z1 - b), (ob[0], ob[1], z1 - b), (ib[0], ib[1], z1), (ia[0], ia[1], z1)],
                            tex, tile, shade * 1.05))
            # corner triangle between this side and the next
            nb = outer[idx[(k + 1) % 4][0]]
            out.append(poly([(ob[0], ob[1], z1 - b), (nb[0], nb[1], z1 - b), (ib[0], ib[1], z1)], tex, tile,
                            shade * 1.05))
        out.append(poly([(p[0], p[1], z1) for p in inner], tt, tile, shade, "xy"))
    return out


def slab(p0: Vec, p1: Vec, width: float, thick: float, tex: str, tile: float, shade: float = 1.0) -> List[Quad]:
    """A beam of rectangular section from p0 to p1 (any direction) — rails,
    struts, diagonal braces, palm fronds' spines.  ``width`` is horizontal,
    ``thick`` along the 'up' side of the beam."""
    d = v_norm(v_sub(p1, p0))
    up = (0.0, 0.0, 1.0) if abs(d[2]) < 0.95 else (1.0, 0.0, 0.0)
    side = v_norm(v_cross(d, up))
    upv = v_norm(v_cross(side, d))
    hw, ht = width / 2, thick / 2

    def off(p, s, t):
        return (p[0] + side[0] * s + upv[0] * t, p[1] + side[1] * s + upv[1] * t, p[2] + side[2] * s + upv[2] * t)

    L = v_len(v_sub(p1, p0))
    # corners listed so that each side face (corner i -> i+1, then along d)
    # winds outward; the p0 cap uses the reversed order.
    corners = [(-hw, -ht), (-hw, ht), (hw, ht), (hw, -ht)]
    out = []
    for i in range(4):
        (sa, ta), (sb, tb) = corners[i], corners[(i + 1) % 4]
        pts = [off(p0, sa, ta), off(p0, sb, tb), off(p1, sb, tb), off(p1, sa, ta)]
        w = thick if i % 2 == 0 else width
        out.append(Quad(pts, [(0, 0), (w / tile, 0), (w / tile, L / tile), (0, L / tile)], tex, shade=shade))
    uv4 = [(0, 0), (width / tile, 0), (width / tile, thick / tile), (0, thick / tile)]
    out.append(Quad([off(p1, *c) for c in corners], uv4, tex, shade=shade))
    out.append(Quad([off(p0, *c) for c in reversed(corners)], uv4, tex, shade=shade))
    return out


def tube(path: Sequence[Vec], r: float, tex: str, tile: float, segs: int = 6, shade: float = 1.0) -> List[Quad]:
    """Smooth round pipe along a polyline (hand rails, neon tubes, bent
    lamp arms).  Uses a parallel-transport-ish frame per segment."""
    out: List[Quad] = []
    vacc = 0.0
    for k in range(len(path) - 1):
        p0, p1 = path[k], path[k + 1]
        d = v_norm(v_sub(p1, p0))
        up = (0.0, 0.0, 1.0) if abs(d[2]) < 0.95 else (1.0, 0.0, 0.0)
        a = v_norm(v_cross(d, up))
        b = v_norm(v_cross(a, d))
        L = v_len(v_sub(p1, p0))
        for i in range(segs):
            t0, t1 = 2 * math.pi * i / segs, 2 * math.pi * (i + 1) / segs
            n0 = tuple(a[j] * math.cos(t0) + b[j] * math.sin(t0) for j in range(3))
            n1 = tuple(a[j] * math.cos(t1) + b[j] * math.sin(t1) for j in range(3))
            # wound so the face normal agrees with the (outward) vertex normals
            pts = [v_add(p0, tuple(c * r for c in n1)), v_add(p0, tuple(c * r for c in n0)),
                   v_add(p1, tuple(c * r for c in n0)), v_add(p1, tuple(c * r for c in n1))]
            u0, u1 = r * t0 / tile, r * t1 / tile
            out.append(Quad(pts, [(u1, vacc / tile), (u0, vacc / tile), (u0, (vacc + L) / tile), (u1, (vacc + L) / tile)],
                            tex, shade=shade, vnormals=[n1, n0, n0, n1]))
        vacc += L
    return out


def double_sided(quads: List[Quad]) -> List[Quad]:
    """Append back faces (for leaves, flags, awning fabric, signs seen from
    both sides).  Canonical shards are single-sided, so this is explicit."""
    out = list(quads)
    for q in quads:
        out.append(Quad(q.pts[::-1], q.uvs[::-1], q.tex, None, q.shade, q.group,
                        [(-n[0], -n[1], -n[2]) for n in q.vnormals[::-1]] if q.vnormals else None))
    return out


def translate(quads: List[Quad], dx: float, dy: float, dz: float = 0.0) -> List[Quad]:
    return [q.transformed((dx, dy, dz), 0.0) for q in quads]


def rotate(quads: List[Quad], h_deg: float, pivot: Vec = (0.0, 0.0, 0.0)) -> List[Quad]:
    """Rotate about Z through ``pivot``."""
    moved = [q.transformed((-pivot[0], -pivot[1], -pivot[2]), 0.0) for q in quads]
    return [q.transformed(pivot, h_deg) for q in moved]


def tri_count(quads: Sequence[Quad]) -> int:
    return sum(q.tri_count() for q in quads)


# --------------------------------------------------------------------------
# additions: arbitrary-axis rotation, scaling, extrusion along X/Y, rounded box
# --------------------------------------------------------------------------

def _rot_axis_vec(p: Vec, axis: str, c: float, s_: float) -> Vec:
    x, y, z = p
    if axis == "x":
        return (x, y * c - z * s_, y * s_ + z * c)
    if axis == "y":
        return (x * c + z * s_, y, -x * s_ + z * c)
    return (x * c - y * s_, x * s_ + y * c, z)


def rotate_axis(quads: List[Quad], axis: str, deg: float, pivot: Vec = (0.0, 0.0, 0.0)) -> List[Quad]:
    """Rotate about the world 'x', 'y' or 'z' axis through ``pivot``
    (right-handed: +90 about 'x' turns +Z into -Y, i.e. points a lathe built
    along Z out of the front of a piece)."""
    a = math.radians(deg)
    c, s_ = math.cos(a), math.sin(a)
    out = []
    for q in quads:
        pts = [v_add(_rot_axis_vec(v_sub(p, pivot), axis, c, s_), pivot) for p in q.pts]
        vn = [_rot_axis_vec(n, axis, c, s_) for n in q.vnormals] if q.vnormals else None
        out.append(Quad(pts, list(q.uvs), q.tex, _rot_axis_vec(q.normal, axis, c, s_), q.shade, q.group, vn))
    return out


def scale(quads: List[Quad], sx: float, sy: float, sz: float, pivot: Vec = (0.0, 0.0, 0.0)) -> List[Quad]:
    """Non-uniform scale about ``pivot`` (ellipsoid cushions, pillows, leaf
    clumps).  Normals use the inverse-transpose; negative factors mirror and
    re-wind the polygon so it stays front-facing."""
    flip = (sx < 0) ^ (sy < 0) ^ (sz < 0)

    def P(p):
        return (pivot[0] + (p[0] - pivot[0]) * sx, pivot[1] + (p[1] - pivot[1]) * sy, pivot[2] + (p[2] - pivot[2]) * sz)

    def N(n):
        return v_norm((n[0] / sx, n[1] / sy, n[2] / sz))
    out = []
    for q in quads:
        pts = [P(p) for p in q.pts]
        uvs = list(q.uvs)
        vn = [N(n) for n in q.vnormals] if q.vnormals else None
        if flip:
            pts, uvs = pts[::-1], uvs[::-1]
            vn = vn[::-1] if vn else None
        out.append(Quad(pts, uvs, q.tex, N(q.normal), q.shade, q.group, vn))
    return out


def arc(cx: float, cy: float, r: float, a0_deg: float, a1_deg: float, n: int) -> List[Pt2]:
    """n+1 points on a circular arc (degrees, CCW from +X) — outline helper."""
    return [(cx + r * math.cos(math.radians(a0_deg + (a1_deg - a0_deg) * i / n)),
             cy + r * math.sin(math.radians(a0_deg + (a1_deg - a0_deg) * i / n))) for i in range(n + 1)]


def extrude(outline: Sequence[Pt2], axis: str, a0: float, a1: float, tex: str, tile: float, caps: str = "01",
            shade: float = 1.0, crease: Optional[float] = None, cap_tex: Optional[str] = None,
            sides: Optional[Sequence[bool]] = None) -> List[Quad]:
    """Extrude a 2D outline along a world axis from ``a0`` to ``a1`` (a0 < a1).

    * axis 'x': outline is (y, z), CCW as seen from +X (the right side view);
    * axis 'y': outline is (x, z), CCW as seen from -Y (the front view);
    * axis 'z': outline is (x, y), CCW from above (same as ``prism``).

    ``caps`` '0' / '1' close the a0 / a1 end (n-gon, outline should then be
    convex).  ``crease`` (degrees) smooths outline corners flatter than the
    angle (rounded booth backs, arched tops) with per-vertex normals; None =
    all hard edges.  ``sides`` (optional, one bool per outline edge) skips
    hidden faces.  UVs are box-projected per face like ``box``."""
    pts2 = list(outline)
    n = len(pts2)

    def to3(u: float, v: float, w: float) -> Vec:
        if axis == "x":
            return (w, u, v)
        if axis == "y":
            return (u, w, v)
        return (u, v, w)
    # CCW outline in its own view -> outward edge normal is right of travel;
    # the (x, z, y) mapping of axis 'y' is a reflection, so faces re-wind.
    flip = axis == "y"

    def n3(du: float, dv: float) -> Vec:
        return to3(du, dv, 0.0)
    en: List[Pt2] = []
    for i in range(n):
        a, b = pts2[i], pts2[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        en.append((dy / L, -dx / L))
    cc = math.cos(math.radians(crease)) if crease is not None else 2.0
    out: List[Quad] = []
    for i in range(n):
        if sides is not None and not sides[i]:
            continue
        a, b = pts2[i], pts2[(i + 1) % n]
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-9:
            continue
        e = en[i]
        ep, enx = en[i - 1], en[(i + 1) % n]

        def blend(o):
            if e[0] * o[0] + e[1] * o[1] >= cc:
                x, y = e[0] + o[0], e[1] + o[1]
                L = math.hypot(x, y) or 1.0
                return (x / L, y / L)
            return e
        na, nb = blend(ep), blend(enx)
        if flip:
            quad = [to3(b[0], b[1], a0), to3(a[0], a[1], a0), to3(a[0], a[1], a1), to3(b[0], b[1], a1)]
            vns = [n3(*nb), n3(*na), n3(*na), n3(*nb)]
        else:
            quad = [to3(a[0], a[1], a0), to3(b[0], b[1], a0), to3(b[0], b[1], a1), to3(a[0], a[1], a1)]
            vns = [n3(*na), n3(*nb), n3(*nb), n3(*na)]
        q = poly(quad, tex, tile, shade)
        if crease is not None:
            q.vnormals = vns
        out.append(q)
    ct = cap_tex or tex
    ring0 = [to3(p[0], p[1], a0) for p in pts2]
    ring1 = [to3(p[0], p[1], a1) for p in pts2]
    # cap at a1 faces +axis: CCW when the mapping is a rotation
    if "1" in caps:
        out.append(poly(ring1[::-1] if flip else ring1, ct, tile, shade))
    if "0" in caps:
        out.append(poly(ring0 if flip else ring0[::-1], ct, tile, shade))
    return out


def rounded_box(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, r: float, tex: str, tile: float,
                segs: int = 2, top: bool = True, bottom: bool = False, round_bottom: bool = False,
                shade: float = 1.0, smooth: bool = True, top_tex: Optional[str] = None) -> List[Quad]:
    """Box with rounded vertical edges and a rounded top rim (radius ``r``,
    ``segs`` steps per quarter) — cushions, fridge/slot cabinets, mattresses,
    camera housings.  ``round_bottom`` rounds the lower rim too (pillows).
    Smooth per-vertex normals give the soft baked highlight."""
    r = max(1e-3, min(r, (x1 - x0) / 2 - 1e-3, (y1 - y0) / 2 - 1e-3, (z1 - z0) / (2 if round_bottom else 1) - 1e-3))
    cx0, cy0, cx1, cy1 = x0 + r, y0 + r, x1 - r, y1 - r
    dirs: List[Tuple[float, float, float, float]] = []      # (corner x, corner y, cos t, sin t)
    for (ccx, ccy, a) in ((cx1, cy0, -math.pi / 2), (cx1, cy1, 0.0), (cx0, cy1, math.pi / 2), (cx0, cy0, math.pi)):
        for i in range(segs + 1):
            t = a + (math.pi / 2) * i / segs
            dirs.append((ccx, ccy, math.cos(t), math.sin(t)))
    # rings bottom -> top as (phi, z)
    rings: List[Tuple[float, float]] = []
    if round_bottom:
        for k in range(segs + 1):
            phi = -math.pi / 2 + (math.pi / 2) * k / segs
            rings.append((phi, z0 + r + r * math.sin(phi)))
    else:
        rings.append((0.0, z0))
    if top:
        for k in range(segs + 1):
            phi = (math.pi / 2) * k / segs
            rings.append((phi, z1 - r + r * math.sin(phi)))
    else:
        rings.append((0.0, z1))

    def P(d, phi, z):
        return (d[0] + r * math.cos(phi) * d[2], d[1] + r * math.cos(phi) * d[3], z)

    def Nv(d, phi):
        return (math.cos(phi) * d[2], math.cos(phi) * d[3], math.sin(phi))
    out: List[Quad] = []
    m = len(dirs)
    for k in range(len(rings) - 1):
        (pa, za), (pb, zb) = rings[k], rings[k + 1]
        if abs(za - zb) < 1e-9 and abs(pa - pb) < 1e-9:
            continue
        for i in range(m):
            d0, d1 = dirs[i], dirs[(i + 1) % m]
            A, B, C, D = P(d0, pa, za), P(d1, pa, za), P(d1, pb, zb), P(d0, pb, zb)
            nA, nB, nC, nD = Nv(d0, pa), Nv(d1, pa), Nv(d1, pb), Nv(d0, pb)
            pts, vns = [A, B, C, D], [nA, nB, nC, nD]
            # drop collapsed vertices (corner arcs shrink to a point at the poles)
            keep_p, keep_n = [], []
            for p_, n_ in zip(pts, vns):
                if not keep_p or v_len(v_sub(p_, keep_p[-1])) > 1e-7:
                    keep_p.append(p_); keep_n.append(n_)
            if len(keep_p) > 1 and v_len(v_sub(keep_p[0], keep_p[-1])) <= 1e-7:
                keep_p.pop(); keep_n.pop()
            if len(keep_p) < 3:
                continue
            q = poly(keep_p, tex, tile, shade)
            if smooth:
                q.vnormals = [v_norm(n_) for n_ in keep_n]
            out.append(q)
    tt = top_tex or tex
    if top:
        inner = [(cx0, cy0), (cx1, cy0), (cx1, cy1), (cx0, cy1)]
        out.append(poly([(p[0], p[1], z1) for p in inner], tt, tile, shade, "xy"))
    else:
        out.append(poly([P(d, 0.0, z1) for d in dirs], tt, tile, shade, "xy"))
    if bottom:
        if round_bottom:
            inner = [(cx0, cy1), (cx1, cy1), (cx1, cy0), (cx0, cy0)]
            out.append(poly([(p[0], p[1], z0) for p in inner], tex, tile, shade, "xy"))
        else:
            out.append(poly([P(d, 0.0, z0) for d in dirs[::-1]], tex, tile, shade, "xy"))
    return out


def planar_uvs(quads: List[Quad], axes: str, u0: float, v0: float, su: float, sv: float) -> List[Quad]:
    """Re-map UVs by planar projection: u = (p[a]-u0)/su, v = (p[b]-v0)/sv with
    ``axes`` e.g. 'xz' — to stretch one picture (lens, reel, logo) over a part."""
    ia, ib = "xyz".index(axes[0]), "xyz".index(axes[1])
    for q in quads:
        q.uvs = [((p[ia] - u0) / su, (p[ib] - v0) / sv) for p in q.pts]
    return quads
