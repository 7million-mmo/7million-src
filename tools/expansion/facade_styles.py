"""Style catalog for procedural buildings (see facades.py for the API).

Each style is a function ``fn(B) -> None`` working on a ``B`` bundle (output,
clean footprint, height, roof info, rng, doors).  Styles are compositions of
the generic storey/bay facade in facade_core plus style-specific extras
(towers, walkways, canopies, porticos, domes, spires ...).
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import facade_core as fc
from facade_core import (NO_SUB, Edge, Out, Vol, compose, default_spec, ebox, face, mat, quad, roof_flat,
                         roof_pitched, strip, wall)
from sm_common import CollisionPoly, PointLight, Quad

Pt2 = Tuple[float, float]


class B:
    def __init__(self, o: Out, fp: fc.Footprint, H: float, roof: str, rgb, rng: random.Random, doors, gz: float,
                 style: str):
        self.o = o
        self.fp = fp
        self.H = H
        self.roof = roof
        self.rgb = _rgb01(rgb)
        self.rng = rng
        self.doors = doors or []
        self.gz = gz
        self.style = style
        self.spots: List[dict] = []
        self.area = abs(fc.area2(fp.pts))
        x0, y0, x1, y1 = fp.local_bbox()
        self.W, self.D = x1 - x0, y1 - y0

    def vol(self, pts=None, z0=None, doors=True) -> Vol:
        v = Vol(self.o, pts if pts is not None else self.fp.pts, self.gz if z0 is None else z0, self.fp)
        if doors:
            self.spots = v.attach_doors(self.doors)
        return v

    def pick(self, seq):
        return self.rng.choice(seq)


def _rgb01(rgb) -> Tuple[float, float, float]:
    try:
        r, g, b = (float(c) for c in list(rgb)[:3])
    except Exception:
        return (0.5, 0.5, 0.5)
    if max(r, g, b) > 1.0:
        r, g, b = r / 255.0, g / 255.0, b / 255.0
    return (r, g, b)


def roof_class(rgb) -> str:
    r, g, b = _rgb01(rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    if mx - mn < 0.07:
        return "grey" if mx > 0.35 else "dark"
    if r >= g and r >= b:
        if r > g * 1.55:
            return "red"
        if r > g * 1.18:
            return "terracotta" if mx > 0.35 else "brown"
        return "tan"
    if g >= r and g >= b:
        return "teal" if b > r else "green"
    return "blue"


def pitched_roof_mat(b: B, default: str) -> str:
    rc = roof_class(b.rgb)
    return {"red": "roof_red", "terracotta": "roof_terracotta", "brown": "roof_brown", "green": "roof_green",
            "teal": "roof_green", "dark": "roof_slate", "grey": "roof_slate", "blue": "roof_slate"}.get(rc, default)


def _sd(spec: dict, z0: float) -> dict:
    spec["_z0"] = z0
    return spec


def _nup(H: float, G: float, S: float, attic: float, lo: int = 0, hi: int = 40) -> int:
    return int(max(lo, min(hi, round((H - G - attic) / S))))


def _inset_rect(b: B, fx: float, fy: float, away_from: Optional[Pt2] = None, max_w=1e9, max_d=1e9,
                min_side=8.0) -> Optional[List[Pt2]]:
    """A rectangle (world pts) inside the footprint, sized fx/fy of the local
    bbox, pushed away from ``away_from`` (main door)."""
    x0, y0, x1, y1 = b.fp.local_bbox()
    W, D = x1 - x0, y1 - y0
    tw, td = min(W * fx, max_w), min(D * fy, max_d)
    if min(tw, td) < min_side:
        return None
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if away_from is not None:
        lx, ly = b.fp.to_local(away_from)
        dx, dy = lx - cx, ly - cy
        if abs(dx) / max(W, 1e-3) > abs(dy) / max(D, 1e-3):
            cx = cx - math.copysign((W - tw) / 2 - 2.0, dx) if W - tw > 4 else cx
        else:
            cy = cy - math.copysign((D - td) / 2 - 2.0, dy) if D - td > 4 else cy
    for k in range(6):
        s = 1.0 - 0.12 * k
        hw, hd = tw * s / 2, td * s / 2
        loc = [(cx - hw, cy - hd), (cx + hw, cy - hd), (cx + hw, cy + hd), (cx - hw, cy + hd)]
        wp = [b.fp.to_world(p) for p in loc]
        test = wp + [b.fp.to_world((cx, cy))]
        if all(fc.point_in_poly(p, b.fp.pts) for p in test) and \
                all(fc.dist_poly_edges(p, b.fp.pts) > 1.5 for p in wp) and min(hw, hd) * 2 >= min_side:
            # all footprint vertices must be outside the rect (no wall crossing it)
            if not any(fc.point_in_poly(q, wp) for q in b.fp.pts):
                return wp
    return None


def _tower_sites(b: B, inset: float = 3.0, max_w: float = 46.0, max_d: float = 30.0, min_side: float = 12.0,
                 away_from: Optional[Pt2] = None, n: int = 2) -> List[List[Pt2]]:
    """Rectangles (world pts) for towers on top of a podium: the largest
    rectangles of the footprint's rectangle decomposition, inset and capped,
    pushed away from the main door.  Falls back to _inset_rect."""
    out: List[List[Pt2]] = []
    rects = fc.rect_decompose(b.fp.local_pts(), 40) if b.fp.rectilinear else None
    if rects:
        rects = sorted(rects, key=lambda r: -(r[2] - r[0]) * (r[3] - r[1]))
        al = b.fp.to_local(away_from) if away_from else None
        for r in rects:
            x0, y0, x1, y1 = r[0] + inset, r[1] + inset, r[2] - inset, r[3] - inset
            W, D = x1 - x0, y1 - y0
            if min(W, D) < min_side:
                continue
            # orient caps: long side up to max_w
            if W >= D:
                tw, td = min(W, max_w), min(D, max_d)
            else:
                tw, td = min(W, max_d), min(D, max_w)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if al is not None:
                cx = cx - math.copysign((W - tw) / 2, al[0] - cx)
                cy = cy - math.copysign((D - td) / 2, al[1] - cy)
            loc = [(cx - tw / 2, cy - td / 2), (cx + tw / 2, cy - td / 2), (cx + tw / 2, cy + td / 2),
                   (cx - tw / 2, cy + td / 2)]
            wp = [b.fp.to_world(p) for p in loc]
            if any(fc.point_in_poly(q, wp) for q in b.fp.pts):
                continue
            if all(fc.point_in_poly(p, b.fp.pts) for p in wp):
                out.append(wp)
            if len(out) >= n:
                break
    if not out:
        r = _inset_rect(b, 0.55, 0.5, away_from, max_w, max_d, min_side)
        if r:
            out.append(r)
    return out


# ==========================================================================
# palettes
# ==========================================================================

STRIP_WALLS = ["plaster_tan_b", "plaster_salmon_b", "plaster_pink_b", "plaster_peach", "cream", "plaster_grey_b",
               "sky", "panel_cream"]
CURAM_WALLS = ["brick_red", "brick_brown", "brick_08", "brick_pale", "brick_small", "plaster_white_worn", "sage",
               "cream", "brick_dark"]
STIM_WALLS = ["ochre", "rose", "sage", "cream", "terra", "sky", "stim_orange", "plaster_pink", "plaster_salmon",
              "plaster_white", "ochre"]
SHUTTERS = ["fac_shutter_green", "fac_shutter_teal", "fac_shutter_brown", "fac_shutter_red", "fac_shutter_blue"]
SMALL_PANES = [("fac_win_white", "fac_win_lit_bright"), ("fac_win_grey", "fac_win_blind_bright"),
               ("fac_win_curtain", "fac_win_lit_bright"), ("fac_win_blue", "fac_win_blind_bright")]
TALL_PANES = [("fac_win_green_frame", "fac_win_tall_bright"), ("fac_win_ornate", "fac_win_tall_bright"),
              ("fac_win_blue_frame", "fac_win_tall_bright"), ("fac_win_louvre", "fac_win_tall_bright")]
SASH_PANES = [("fac_win_sash", "fac_win_sash_bright"), ("fac_win_sash", "fac_win_curtain_bright")]
SHOP_GLASS = [("fac_shop_black", "fac_win_grid_lit_bright"), ("glass_tint01", "fac_shop_yellow_bright"),
              ("fac_glass_dark", "fac_win_orange_bright")]
PAINTS = ["paint_red", "paint_blue", "paint_green", "paint_yellow", "paint_cream"]
AWNINGS = ["awning_red", "awning_green", "awning_blue"]


# ==========================================================================
# styles
# ==========================================================================

def st_shop_row(b: B, palette: str = "strip"):
    v = b.vol()
    s = default_spec()
    walls = {"strip": STRIP_WALLS, "city": ["brick_brown", "brick_pale", "plaster_grey", "stone", "cream", "brick_red",
                                             "panel_cream", "lightpanel"],
             "suburb": ["plaster_tan_b", "cream", "sky", "plaster_peach", "brick_pale", "plaster_white"]}[palette]
    G, S = 7.5, 6.5
    s.update(G=G, S=S, attic=1.4, n_up=_nup(b.H, G, S, 1.4, 0, 2))
    s["units"] = (8.0, 14.0, walls)
    s["unit_pier"] = (b.pick(["plaster_white", "stone", "cornice_white"]), 0.7, 0.22)
    s["plinth"] = (b.pick(["stone", "concrete", "brick_dark"]), 0.9, 0.12)
    s["band"] = ("cornice_white", 0.4, 0.22)
    s["cornice"] = (b.pick(["cornice_white", "cornice_grey", "cornice_vegas"]), 0.9, 0.45)
    s["win"].update(w=2.2, h=3.2, sill=1.9, panes=SMALL_PANES[:2] + [("fac_win_grid", "fac_win_blind_bright")],
                    p_lit=0.35, reveal="plaster_white", sill_m="stone")
    s["ground"] = {"kind": "shop", "glass": SHOP_GLASS, "p_lit": 0.65, "unit": 7.5, "z0": 0.9, "z1": 5.0,
                   "fascia": (["shop_fascia", "paint_red", "paint_blue", "paint_green", "paint_cream", "teal_panel"],
                              1.1, 0.3),
                   "awning": AWNINGS, "p_awning": 0.45, "reveal": "metal", "glass_w": 3.5, "mullion": "metal"}
    s["door"] = {"kind": b.pick(["canopy", "awning"]), "frame": "stone", "canopy": "metal", "depth": 2.6,
                 "awning": b.pick(AWNINGS), "light": (1.0, 0.85, 0.6)}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    neon = palette == "strip" and b.rng.random() < 0.5
    if neon:
        nm = b.pick(["neon_pink", "neon_cyan", "neon_red", "led_gold"])
        for e in v.edges:
            if e.L > 8:
                strip(b.o, e, zt - 1.6, zt - 1.25, 0.5, nm, faces="ftb")
    _roof_generic(b, v, zt, s, parapet=b.pick([1.0, 1.4, 2.0]))
    v.collide(zt)


def _roof_generic(b: B, v: Vol, zt: float, spec: dict, parapet=1.2, pitch=0.45, kind="hip", clutter=None,
                  coping="cornice_grey1", roof_default="roof_slate", overhang=0.9, chimneys=None, wall_m=None):
    if b.roof == "pitched":
        roof_pitched(v, zt, b.rng, pitched_roof_mat(b, roof_default), pitch=pitch, overhang=overhang, kind=kind,
                     gable_m=wall_m or _first_wall(spec), chimneys=chimneys,
                     flat_fallback={"wall_m": wall_m or _first_wall(spec)})
    else:
        roof_flat(v, zt, b.rng, parapet, wall_m or _first_wall(spec), coping=coping,
                  clutter=clutter if clutter is not None else {"per": 160.0, "max": 7}, wall_at=None)


def _first_wall(spec: dict) -> str:
    if spec.get("units"):
        return spec["units"][2][0]
    w = spec["wall"]
    return w[0] if isinstance(w, list) else w


# -- Lawford: casinos / hotels / entertainment ------------------------------

NEON_SETS = [("led_gold", "neon_gold", (1.0, 0.8, 0.35)), ("led_blue", "neon_cyan", (0.4, 0.8, 1.0)),
             ("led_pink", "neon_pink", (1.0, 0.45, 0.85)), ("led_green2", "neon_red", (1.0, 0.4, 0.3))]


def _podium(b: B, v: Vol, G=8.5, attic=4.5, walls=None, neon=None) -> float:
    s = default_spec()
    s.update(G=G, S=6.0, n_up=0, attic=attic)
    s["wall"] = walls or b.pick(["casino_panels", "panel_cream", "cream", "plaster_peach", "panel_grey"])
    s["plinth"] = ("stone", 1.0, 0.2)
    s["band"] = None
    s["cornice"] = ("cornice_vegas", 1.0, 0.7)
    s["ground"] = {"kind": "glass", "glass": [("fac_glass_dark", "fac_win_orange_bright"),
                                              ("glass_tint01", "fac_win_grid_lit_bright"),
                                              ("fac_glass_dark", "fac_glass_green_bright")],
                   "p_lit": 0.8, "unit": 9.0, "z0": 1.0, "z1": 6.2, "pier": 1.6, "reveal": "chrome", "glass_w": 3.0,
                   "mullion": "chrome", "margin": 2.0}
    led, neon_m, lc = neon or b.pick(NEON_SETS)
    s["door"] = {"kind": "porte", "canopy": b.pick(["panel_cream", "chrome", "panel_red"]), "edge": neon_m,
                 "depth": 7.5, "width": 13.0, "z": 7.2, "col_m": "chrome", "light": lc, "frame": None,
                 "sign": None}
    s["quoins"] = (b.pick(["stone", "chrome", "cornice_white"]), 1.4, 0.35)
    info = compose(v, _sd(s, v.z0), b.rng)
    zt = info["eave"]
    for e in v.edges:
        if e.L < 6:
            continue
        # neon frieze + marquee bulbs on the podium attic
        strip(b.o, e, v.z0 + G + 0.9, v.z0 + G + 3.0, 0.25, "neon_gold" if b.rng.random() < 0.6 else neon_m, faces="f")
        strip(b.o, e, v.z0 + G + 0.25, v.z0 + G + 0.65, 0.3, "bulbs", faces="ftb")
        strip(b.o, e, v.z0 + G + 3.3, v.z0 + G + 3.6, 0.3, led, faces="f")
    for e in sorted(v.edges, key=lambda e: -e.L)[:2]:
        x, y = e.xy(e.L / 2, 4.0)
        b.o.lights.append(PointLight((x, y, v.z0 + G + 2.0), lc, 1.1, 16.0))
    return zt


def _tower(b: B, pts: Sequence[Pt2], z0: float, top: float, glass=None, neon=None, crown=True, S=4.5,
           shell="concrete"):
    o = b.o
    tv = Vol(o, pts, z0, b.fp)
    s = default_spec()
    nfl = max(3, int((top - z0 - 4.0) / S))
    s.update(G=S, S=S, n_up=nfl - 1, attic=4.0)
    s["wall"] = shell
    s["plinth"] = None
    s["band"] = None
    s["cornice"] = ("cornice_vegas", 0.8, 0.5)
    g = glass or b.pick([("building12", "building13"), ("fac_glass_blue", "fac_glass_green_bright"),
                         ("glass_tint01", "fac_win_grid_lit_bright"), ("fac_glass_dark", "fac_win_orange_bright"),
                         ("building02", "fac_win_grid_lit_bright")])
    s["win_strip"] = {"tex": [g], "bay": b.pick([3.0, 3.6, 4.2]), "p_lit": 0.45, "spandrel": (shell, 0.8)}
    s["strip_ground"] = True
    s["ground"] = {"kind": "plain"}
    s["quoins"] = (shell, 1.2, 0.3)
    info = compose(tv, _sd(s, z0), b.rng)
    zt = info["eave"]
    led, neon_m, lc = neon or b.pick(NEON_SETS)
    every = b.pick([3, 4, 5])
    for e in tv.edges:
        if e.L < 2:
            continue
        for k in range(every, nfl, every):
            zz = z0 + k * S
            strip(o, e, zz - 0.2, zz + 0.25, 0.35, led, faces="ftb")
        if crown:
            strip(o, e, zt - 3.8, zt - 0.8, 0.2, b.pick(["neon_gold", neon_m]), faces="f")
    # corner neon fins
    for e in tv.edges:
        if e.cvx_a and e.L > 3:
            ebox(o, e, -0.5, 0.25, z0 + 2, zt - 4, 0.3, 0.55, neon_m, "flr")
    tv.collide(zt)
    if crown:
        roof_flat(tv, zt, b.rng, 1.2, shell, clutter=None)
        cp = fc.offset_poly(tv.pts, -min(b.W, b.D) * 0.08 - 2.0)
        if fc.is_simple(cp) and fc.area2(cp) > 30:
            cv = Vol(o, cp, zt, b.fp)
            for e in cv.edges:
                wall(o, e, 0, e.L, zt, zt + 6.0, "neon_gold" if b.rng.random() < 0.5 else shell)
                strip(o, e, zt + 6.0, zt + 6.8, 0.5, "cornice_vegas")
            roof_flat(cv, zt + 6.8, b.rng, 0.0, shell)
            c = fc.centroid(cp)
            sp_h = b.rng.uniform(8, 18)
            import geom
            for q in geom.frustum(c[0], c[1], zt + 6.8, zt + 6.8 + sp_h, 1.2, 0.08, "cornice_chrome01", 2.0, segs=8,
                                  caps=""):
                o.add(q, NO_SUB)
            o.lights.append(PointLight((c[0], c[1], zt + 7.5), lc, 1.0, 14.0))
    else:
        roof_flat(tv, zt, b.rng, 1.2, shell, clutter={"per": 120, "max": 5, "kinds": ["ac", "vent", "antenna", "bulkhead"]})
    return zt


def st_strip_casino_tower(b: B):
    v = b.vol()
    neon = b.pick(NEON_SETS)
    zp = _podium(b, v, neon=neon)
    roof_flat(v, zp, b.rng, 1.0, _first_wall({"wall": "panel_cream"}) if False else "panel_cream",
              coping="cornice_vegas", clutter={"per": 400, "max": 6, "kinds": ["ac", "ac", "vent"]})
    v.collide(zp)
    md = v.main_door()
    sites = _tower_sites(b, 4.0, 44, 30, 12, (md["x"], md["y"]) if md else None, n=2 if b.area > 7000 else 1)
    top = b.gz + max(48.0, min(100.0, b.H * 2.0))
    shell = b.pick(["concrete", "panel_cream", "lightpanel", "stone"])
    for k, rect in enumerate(sites):
        _tower(b, rect, zp, top * (1.0 if k == 0 else b.rng.uniform(0.6, 0.8)), neon=neon, shell=shell)


def st_strip_entertainment(b: B):
    v = b.vol()
    neon = b.pick(NEON_SETS)
    attic = max(4.5, min(12.0, b.H * 0.6 - 8.5))
    zp = _podium(b, v, G=9.0, attic=attic, neon=neon,
                 walls=b.pick(["panel_grey", "casino_panels", "panel_blue", "panel_red", "cream"]))
    # tall neon sign blade on the main facade
    md = v.main_door()
    e = v.edges[md["edge"]] if md else v.longest()
    s = md["s"] if md else e.L / 2
    if e.L > 16:
        sx = s + (6.0 if s + 9 < e.L else -6.0)
        led, nm, lc = neon
        ebox(b.o, e, sx - 1.2, sx + 1.2, v.z0 + 10.0, zp + 8.0, 0.0, 1.2, "metal", "tblr")
        face(b.o, e, sx - 1.2, sx + 1.2, v.z0 + 10.0, zp + 8.0, 1.21, (mat(nm)[0], 1.0, None), uv=(0, 1, 0, 6), sub=NO_SUB)
    roof_flat(v, zp, b.rng, 1.2, "panel_cream", coping="cornice_vegas",
              clutter={"per": 300, "max": 8, "kinds": ["ac", "ac", "vent", "bulkhead"]})
    v.collide(zp)


def st_strip_hotel(b: B):
    v = b.vol()
    neon = b.pick(NEON_SETS)
    big = b.W * b.D > 3500 and min(b.W, b.D) > 30
    if big:
        zp = _podium(b, v, G=8.5, attic=3.5, neon=neon)
        roof_flat(v, zp, b.rng, 1.0, "panel_cream", coping="cornice_vegas", clutter={"per": 400, "max": 4})
        v.collide(zp)
        md = v.main_door()
        sites = _tower_sites(b, 3.0, 70, 22, 10, (md["x"], md["y"]) if md else None, n=1)
        if not sites:
            return
        rect = sites[0]
        tv = Vol(b.o, rect, zp, b.fp)
        z0 = zp
    else:
        tv = v
        z0 = b.gz
    o = b.o
    s = default_spec()
    S = 5.5
    top = b.gz + max(30.0, min(80.0, b.H * (2.0 if big else 1.5)))
    G = 8.0 if not big else S
    s.update(G=G, S=S, n_up=max(2, int((top - z0 - G - 3) / S)), attic=3.0)
    shell = b.pick(["cream", "plaster_peach", "plaster_tan_b", "plaster_pink_b", "lightpanel", "sky"])
    s["wall"] = shell
    s["plinth"] = ("stone", 0.9, 0.15) if not big else None
    s["band"] = ("cornice_white", 0.35, b.pick([0.9, 1.3]))     # balcony slabs
    s["ground_band"] = ("cornice_vegas", 0.8, 0.5)
    s["cornice"] = ("cornice_vegas", 1.0, 0.7)
    s["win_strip"] = {"tex": [b.pick([("fac_motel_window", "fac_win_amber_bright"), ("building03", "fac_win_amber_bright"),
                                      ("fac_glass_dark", "fac_win_orange_bright")])],
                      "bay": b.pick([3.4, 4.0]), "p_lit": 0.45}
    if not big:
        s["ground"] = {"kind": "glass", "glass": [("fac_glass_dark", "fac_win_orange_bright")], "p_lit": 0.8,
                       "unit": 8.0, "z0": 0.9, "z1": 5.6, "reveal": "chrome", "glass_w": 3.0, "mullion": "chrome"}
        s["door"] = {"kind": "porte", "canopy": "panel_cream", "edge": neon[1], "depth": 6.5, "width": 11.0, "z": 6.8,
                     "col_m": "chrome", "light": neon[2], "frame": None}
    else:
        s["strip_ground"] = True
        s["ground"] = {"kind": "plain"}
    s["quoins"] = (b.pick(["stone", "cornice_white"]), 1.2, 0.3)
    info = compose(tv, _sd(s, z0), b.rng)
    zt = info["eave"]
    roof_flat(tv, zt, b.rng, 1.4, shell, coping="cornice_vegas",
              clutter={"per": 150, "max": 5, "kinds": ["ac", "vent", "bulkhead", "antenna"]})
    tv.collide(zt)
    # rooftop sign on the longest edge
    e = tv.longest()
    if e.L > 14:
        sw = min(16.0, e.L * 0.6)
        a = e.L / 2 - sw / 2
        tex = b.pick(["sign_nevada01", mat(neon[1])[0], "wall_casino_tower07_bright"])
        ebox(o, e, a, a + sw, zt + 1.4, zt + 1.4 + sw * 0.55, -2.2, -1.8, "metal", "tblr")
        face(o, e, a, a + sw, zt + 1.4, zt + 1.4 + sw * 0.55, -1.79, (tex, 1.0, None), uv=(0, 1, 0, 1), sub=NO_SUB)
        face(o, e, a, a + sw, zt + 1.4, zt + 1.4 + sw * 0.55, -2.21, (tex, 1.0, None), uv=(1, 0, 0, 1), sub=NO_SUB,
             back=True)
        x, y = e.xy(e.L / 2, 2.0)
        o.lights.append(PointLight((x, y, zt + 4.0), neon[2], 1.0, 14.0))


def st_motel(b: B):
    v = b.vol()
    o = b.o
    s = default_spec()
    G, S = 6.6, 6.0
    two = b.H > 8.5 and b.area > 250
    s.update(G=G, S=S, n_up=1 if two else 0, attic=1.0)
    s["wall"] = b.pick(["plaster_blue", "plaster_salmon_b", "sky", "plaster_peach", "cream", "plaster_pink_b"])
    s["plinth"] = ("concrete", 0.5, 0.1)
    s["band"] = None
    s["cornice"] = None
    s["win"].update(panes=[("fac_motel_window", "fac_win_amber_bright"), ("fac_win_grey", "fac_win_blind_bright")],
                    p_lit=0.5)
    rooms = {"kind": "decal_doors", "doors": ["fac_door_red", "fac_door_wood", "fac_door_red"], "bay": 6.5}
    s["ground"] = rooms
    s["upper"] = rooms
    s["door"] = {"kind": "canopy", "frame": "plaster_white", "canopy": "panel_cream", "depth": 3.0, "z": G - 0.6,
                 "sign": None, "light": (1.0, 0.75, 0.5)}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    neon_m = b.pick(["neon_pink", "neon_cyan", "neon_red"])
    lc = {"neon_pink": (1.0, 0.45, 0.85), "neon_cyan": (0.4, 0.85, 1.0), "neon_red": (1.0, 0.35, 0.3)}[neon_m]
    for e in v.edges:
        if e.L < 10:
            continue
        dz = e.door_zones(0.5)
        # walkway / canopy deck + roof overhang on posts
        dep = 3.2
        if two:
            ebox(o, e, 0.2, e.L - 0.2, b.gz + G - 0.4, b.gz + G, 0, dep, "concrete", "ftblr")
            rail_z = b.gz + G
            face(o, e, 0.2, e.L - 0.2, rail_z, rail_z + 2.2, dep - 0.1, ("grid_wood_white01_mask", 1.0, None),
                 uv=(0, (e.L - 0.4) / 1.6, 0, 1.4), sub=NO_SUB)
            face(o, e, 0.2, e.L - 0.2, rail_z, rail_z + 2.2, dep - 0.12, ("grid_wood_white01_mask", 1.0, None),
                 uv=(0, (e.L - 0.4) / 1.6, 0, 1.4), sub=NO_SUB, back=True)
            ebox(o, e, 0.2, e.L - 0.2, rail_z + 2.2, rail_z + 2.4, dep - 0.2, dep, "plaster_white", "ftb")
        ebox(o, e, -0.3, e.L + 0.3, zt - 0.5, zt, 0, dep + 0.4, "panel_cream", "ftblr")
        ebox(o, e, -0.3, e.L + 0.3, zt - 0.4, zt - 0.1, dep + 0.4, dep + 0.46, neon_m, "f")
        n = max(1, int(e.L / 7.0))
        for k in range(n + 1):
            sx = 0.8 + (e.L - 1.6) * k / n
            if any(a - 0.4 < sx < b_ + 0.4 for a, b_ in dz):
                continue
            ebox(o, e, sx - 0.2, sx + 0.2, b.gz, zt - 0.5, dep - 0.4, dep, "plaster_white", "flrk")
            o.collision.extend(fc._col_box(e, sx - 0.2, sx + 0.2, dep - 0.4, dep, b.gz, zt - 0.5))
        for k in range(max(1, int(e.L / 20))):
            x, y = e.xy(e.L * (k + 0.5) / max(1, int(e.L / 20)), 2.0)
            o.lights.append(PointLight((x, y, b.gz + G - 1.0), (1.0, 0.8, 0.55), 0.6, 9.0))
    if b.roof == "pitched":
        roof_pitched(v, zt, b.rng, pitched_roof_mat(b, "roof_terracotta"), 0.3, 0.6, "hip")
    else:
        roof_flat(v, zt, b.rng, 0.6, s["wall"], clutter={"per": 200, "max": 6, "kinds": ["ac", "ac", "vent"]})
    v.collide(zt)
    # motel sign pylon (canonical neon sign) at a convex corner of the longest edge
    e = v.longest()
    x, y = e.xy(-3.0 if e.cvx_a else e.L + 3.0, 4.0)
    o.props.append({"kit": "kit_canonical", "piece": "sign_nevada_cactus_neon", "x": x, "y": y, "z": b.gz,
                    "h": e.heading()})
    o.lights.append(PointLight((x, y, b.gz + 6.0), lc, 1.0, 12.0))


def st_desert_house(b: B, suburban: bool = False):
    v = b.vol()
    s = default_spec()
    G = 8.0
    s.update(G=G, S=6.5, n_up=1 if (b.H > 12.5 and b.area > 180) else 0, attic=0.9)
    if suburban:
        s["wall"] = b.pick(["siding", "brick_pale", "cream", "plaster_white", "brick_brown", "sky"])
    else:
        s["wall"] = b.pick(["plaster_tan_b", "plaster_salmon_b", "plaster_pink_b", "plaster_peach", "cream", "ochre",
                            "plaster_grey_b"])
    s["plinth"] = (b.pick(["stone", "plaster_grey", "brick_dark"]), 0.7, 0.1)
    s["band"] = ("plaster_white", 0.35, 0.15)
    s["cornice"] = ("cornice_white", 0.45, 0.25) if b.roof != "pitched" else None
    s["bay"] = 5.0
    s["win"].update(w=2.2, h=3.0, sill=2.0, panes=SMALL_PANES, p_lit=0.45, reveal="plaster_white", sill_m="plaster_white",
                    frame=("plaster_white", 0.25) if b.rng.random() < 0.6 else None,
                    shutters=SHUTTERS if (suburban and b.rng.random() < 0.6) else None)
    s["ground"] = {"kind": "garage"}
    if b.area > 160:
        cands = [e for e in v.edges if not e.doors and e.L >= 11]
        if cands:
            max(cands, key=lambda e: e.L).tag = "garage"
    s["door"] = {"kind": b.pick(["canopy", "frame"]), "frame": "plaster_white", "canopy": "wood_dark", "depth": 2.4,
                 "z": 6.0, "light": (1.0, 0.82, 0.55), "light_i": 0.7}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    if b.roof == "pitched" or (suburban and b.rng.random() < 0.7):
        rm = pitched_roof_mat(b, "roof_terracotta" if not suburban else "roof_slate")
        roof_pitched(v, zt, b.rng, rm, 0.65 if suburban else 0.38, 1.0, "gable" if suburban else "hip",
                     gable_m=s["wall"], chimneys={"m": "brick_brown", "p": 0.6} if suburban else None,
                     fascia_m="plaster_white")
    else:
        roof_flat(v, zt, b.rng, 0.9, s["wall"], coping="cornice_white",
                  clutter={"per": 120, "max": 3, "kinds": ["ac", "ac", "vent", "antenna"]})
    v.collide(zt)


def st_trailer(b: B):
    v = b.vol()
    s = default_spec()
    rc = roof_class(b.rgb)
    s.update(G=5.6, S=5.0, n_up=0, attic=0.2)
    s["wall"] = "corr_teal" if rc in ("teal", "green") else b.pick(["siding", "corr_white", "siding", "plaster_white"])
    s["plinth"] = ("metal", 1.0, 0.02)
    s["band"] = None
    s["cornice"] = ("chrome", 0.3, 0.12)
    s["bay"] = 4.5
    s["margin"] = 1.2
    s["win"].update(w=1.8, h=1.5, sill=2.4, kind="decal", panes=[("fac_win_grey", "fac_win_blind_bright"),
                                                                ("fac_win_white", "fac_win_lit_bright")], p_lit=0.5,
                    sill_m=None, frame=("chrome", 0.12))
    s["ground"] = {"kind": "windows"}
    s["door"] = {"kind": b.pick(["awning", "none"]), "frame": None, "awning": b.pick(AWNINGS),
                 "light": (1.0, 0.85, 0.6), "light_i": 0.6}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    stripe = b.pick(["stripes_red", "paint_blue", "paint_green", "paint_red"])
    for e in v.edges:
        if e.L > 2:
            strip(b.o, e, b.gz + 4.3, b.gz + 4.8, 0.06, stripe, faces="f", gaps=[(a, c) for a, c in e.door_zones(0.2)])
    roof_pitched(v, zt, b.rng, "steel", 0.12, 0.35, "gable", gable_m=s["wall"], fascia_m="chrome", max_rise=1.5,
                 flat_fallback={"wall_m": s["wall"], "roof_m": "steel", "parapet": 0.3})
    v.collide(zt)


def st_gas_station(b: B):
    o = b.o
    fp = b.fp
    x0, y0, x1, y1 = fp.local_bbox()
    W, D = x1 - x0, y1 - y0
    v0 = Vol(o, fp.pts, b.gz, fp)
    spots = v0.attach_doors(b.doors)
    md = spots[0] if spots else None
    # kiosk band along the side of the bbox nearest the door
    if md:
        lx, ly = fp.to_local((md["x"], md["y"]))
    else:
        lx, ly = (x0 + x1) / 2, y0
    dists = {"y0": ly - y0, "y1": y1 - ly, "x0": lx - x0, "x1": x1 - lx}
    side = min(dists, key=dists.get)
    kd = min(11.0, max(7.0, (D if side[0] == "y" else W) * 0.38))
    kw = min(18.0, max(9.0, (W if side[0] == "y" else D) * 0.5))
    if side[0] == "y":
        cx = max(x0 + kw / 2, min(x1 - kw / 2, lx))
        ky0, ky1 = (y0, y0 + kd) if side == "y0" else (y1 - kd, y1)
        kio = [(cx - kw / 2, ky0), (cx + kw / 2, ky0), (cx + kw / 2, ky1), (cx - kw / 2, ky1)]
        can = (x0, y0 + kd, x1, y1) if side == "y0" else (x0, y0, x1, y1 - kd)
    else:
        cy = max(y0 + kw / 2, min(y1 - kw / 2, ly))
        kx0, kx1 = (x0, x0 + kd) if side == "x0" else (x1 - kd, x1)
        kio = [(kx0, cy - kw / 2), (kx1, cy - kw / 2), (kx1, cy + kw / 2), (kx0, cy + kw / 2)]
        can = (x0 + kd, y0, x1, y1) if side == "x0" else (x0, y0, x1 - kd, y1)
    if min(W, D) < 14:
        # too small for a canopy: just a kiosk on the whole footprint
        kio = fp.local_pts()
        can = None
    kv = Vol(o, [fp.to_world(p) for p in kio], b.gz, fp)
    b.spots = kv.attach_doors(b.doors, snap=6.0)
    s = default_spec()
    s.update(G=7.0, S=6.0, n_up=0, attic=1.6)
    s["wall"] = b.pick(["paint_cream", "plaster_white", "panel_cream"])
    s["plinth"] = ("stripes_red", 0.6, 0.05)
    s["band"] = None
    s["cornice"] = ("chrome", 0.5, 0.2)
    s["ground"] = {"kind": "shop", "glass": [("fac_glass_dark", "fac_win_grid_lit_bright")], "p_lit": 0.9,
                   "unit": 6.0, "z0": 0.8, "z1": 5.2, "reveal": "chrome", "glass_w": 3.0, "mullion": "chrome",
                   "fascia": (["stripes_red", "paint_red", "paint_blue"], 1.0, 0.2), "fascia_z": 6.8, "min_edge": 6.0}
    s["door"] = {"kind": "frame", "frame": "chrome", "light": (0.85, 0.95, 1.0)}
    info = compose(kv, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    roof_flat(kv, zt, b.rng, 0.6, s["wall"], coping="chrome", clutter={"per": 60, "max": 2, "kinds": ["ac"]})
    kv.collide(zt)
    if can:
        cx0, cy0, cx1, cy1 = can
        cz = b.gz + 7.6
        loc = [(cx0 + 0.5, cy0 + 0.5), (cx1 - 0.5, cy0 + 0.5), (cx1 - 0.5, cy1 - 0.5), (cx0 + 0.5, cy1 - 0.5)]
        cp = [fp.to_world(p) for p in loc]
        cvv = Vol(o, cp, cz, fp)
        fascia = b.pick(["stripes_red", "paint_red", "paint_blue", "paint_yellow"])
        for e in cvv.edges:
            wall(o, e, 0, e.L, cz, cz + 1.6, fascia)
            strip(o, e, cz + 1.6, cz + 1.8, 0.1, "chrome", faces="ft")
        fc.roof_fill(o, cp, cz + 1.8, "roof_flat")
        fc.roof_fill(o, cp, cz, "panel_window01", down=True)
        # columns + pumps
        cols = []
        nx = max(1, int((cx1 - cx0) / 12))
        ny = max(1, int((cy1 - cy0) / 14))
        for i in range(nx):
            for j in range(ny):
                px = cx0 + (cx1 - cx0) * (i + 0.5) / nx
                py = cy0 + (cy1 - cy0) * (j + 0.5) / ny
                cols.append((px, py))
        from sm_common import box as _box
        import geom
        for (px, py) in cols:
            for q in geom.rotate(_box(-0.45, -0.45, b.gz, 0.45, 0.45, cz, "cornice_chrome01", 2.0, faces="nsew"),
                                 math.degrees(fp.ang)):
                wx, wy = fp.to_world((px, py))
                o.add(Quad([(p[0] + wx, p[1] + wy, p[2]) for p in q.pts], q.uvs, q.tex), NO_SUB)
            # pump island
            for q in geom.rotate(_box(-0.8, -2.6, b.gz, 0.8, 2.6, b.gz + 0.35, "floor_concrete01", 2.0, faces="nsewt") +
                                 _box(-0.45, 1.0, b.gz + 0.35, 0.45, 1.7, b.gz + 3.2, "paint_red01", 2.0, faces="nsewt") +
                                 _box(-0.45, -1.7, b.gz + 0.35, 0.45, -1.0, b.gz + 3.2, "paint_red01", 2.0, faces="nsewt"),
                                 math.degrees(fp.ang)):
                wx, wy = fp.to_world((px, py))
                o.add(Quad([(p[0] + wx, p[1] + wy, p[2]) for p in q.pts], q.uvs, q.tex), NO_SUB)
            wx, wy = fp.to_world((px, py))
            o.collision.extend(_col_square(wx, wy, 0.9, 2.7, fp.ang, b.gz, b.gz + 3.2))
            o.lights.append(PointLight((wx, wy, cz - 1.0), (0.85, 0.95, 1.0), 1.0, 13.0))


def _col_square(cx, cy, hx, hy, ang, z0, z1) -> List[CollisionPoly]:
    loc = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    pts = [fc.rot2(p, ang) for p in loc]
    pts = [(p[0] + cx, p[1] + cy) for p in pts]
    out = []
    for i in range(4):
        a, c = pts[i], pts[(i + 1) % 4]
        out.append(CollisionPoly([(a[0], a[1], z0), (c[0], c[1], z0), (c[0], c[1], z1), (a[0], a[1], z1)]))
    return out


def st_office_tower(b: B):
    o = b.o
    v = b.vol()
    shell = b.pick(["concrete", "stone", "lightpanel", "panel_grey", "plaster_grey"])
    glass = b.pick([("fac_glass_blue", "fac_glass_green_bright"), ("glass_tint01", "fac_win_grid_lit_bright"),
                    ("building02", "fac_win_grid_lit_bright"), ("building12", "building13"),
                    ("fac_glass_dark", "fac_win_orange_bright")])
    H = max(14.0, b.H)
    setback = H > 42 and b.fp.rectilinear and len(b.fp.pts) <= 8 and min(b.W, b.D) > 26
    S = 4.6
    s = default_spec()
    lowtop = b.gz + (H * 0.62 if setback else H)
    s.update(G=8.5, S=S, n_up=max(1, int((lowtop - b.gz - 8.5 - 1.2) / S)), attic=1.2)
    s["wall"] = shell
    s["plinth"] = ("stone", 1.0, 0.15)
    s["band"] = None
    s["ground_band"] = ("cornice_grey", 0.8, 0.5)
    s["cornice"] = ("cornice_grey", 0.8, 0.4)
    s["win_strip"] = {"tex": [glass], "bay": b.pick([3.0, 3.5, 4.0]), "p_lit": 0.4, "spandrel": (shell, 0.9)}
    s["ground"] = {"kind": "glass", "glass": [("fac_glass_dark", "fac_win_grid_lit_bright"), ("glass_tint01", "fac_glass_green_bright")],
                   "p_lit": 0.7, "unit": 7.0, "z0": 0.8, "z1": 6.5, "reveal": "chrome", "glass_w": 3.0,
                   "mullion": "chrome"}
    s["door"] = {"kind": "canopy", "frame": "chrome", "canopy": "chrome", "depth": 3.5, "z": 6.9,
                 "sign": None, "light": (0.9, 0.95, 1.0)}
    s["quoins"] = (shell, 1.0, 0.3)
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    v.collide(zt)
    # vertical fins every few bays on long edges
    for e in v.edges:
        if e.L > 16 and b.rng.random() < 0.5:
            n = int(e.L / 8)
            for k in range(1, n):
                sx = e.L * k / n
                if any(a - 0.5 < sx < c + 0.5 for a, c in e.door_zones(1.0)):
                    continue
                ebox(o, e, sx - 0.25, sx + 0.25, b.gz + 8.5, zt - 0.8, 0, 0.6, shell, "flr")
    if setback:
        roof_flat(v, zt, b.rng, 1.2, shell, clutter={"per": 400, "max": 3, "kinds": ["ac", "vent"]})
        up = fc.offset_poly(v.pts, -4.0)
        if fc.is_simple(up) and fc.area2(up) > 100:
            uv = Vol(o, up, zt, b.fp)
            s2 = dict(s)
            s2.update(G=S, n_up=max(1, int((b.gz + H - zt - S - 2.0) / S)), attic=2.0, plinth=None, ground_band=None)
            s2["strip_ground"] = True
            s2["ground"] = {"kind": "plain"}
            info2 = compose(uv, _sd(s2, zt), b.rng)
            zt = info2["eave"]
            uv.collide(zt)
            v = uv
    roof_flat(v, zt, b.rng, 1.4, shell, clutter={"per": 140, "max": 7, "kinds": ["ac", "ac", "vent", "bulkhead",
                                                                                 "antenna", "tank"],
                                                 "tank_m": "steel"})


def st_civic(b: B, prison: bool = False):
    o = b.o
    v = b.vol()
    s = default_spec()
    G, S = 9.5, 8.0
    s.update(G=G, S=S, n_up=_nup(b.H, G, S, 2.0, 0, 3), attic=2.0)
    s["wall"] = b.pick(["stone", "stone", "plaster_white", "cream", "brick_pale"]) if not prison else "labyrinth"
    s["plinth"] = ("stone", 1.6, 0.25)
    s["band"] = ("cornice_white", 0.6, 0.35)
    s["cornice"] = ("cornice_white", 1.4, 0.9)
    s["quoins"] = ("stone", 1.3, 0.25)
    s["bay"] = 5.5
    if prison:
        s["win"].update(w=1.4, h=2.6, sill=3.5, panes=[("fac_win_grid", "fac_win_grid")], p_lit=0.0, reveal="stone",
                        sill_m="stone")
        s["bay"] = 7.0
    else:
        s["win"].update(w=2.6, h=5.0, sill=1.8, panes=TALL_PANES, p_lit=0.35, reveal="stone", sill_m="stone",
                        lintel_m="cornice_white", frame=("stone", 0.3))
    s["ground"] = {"kind": "windows", "win": {"sill": 2.6, "h": 5.2} if not prison else {}}
    s["door"] = {"kind": "portico", "frame": "stone", "col_m": "stone", "cols": b.pick([4, 6]) if not prison else 2,
                 "depth": 5.5, "col_h": G + 1.0, "ent_m": "cornice_white", "ped_roof": "roof_slate",
                 "light": (1.0, 0.85, 0.6), "lamps": True}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    # balustrade-like parapet: stone with a light band
    roof_flat(v, zt, b.rng, 1.6, "stone", coping="cornice_white", clutter={"per": 600, "max": 3, "kinds": ["vent", "ac"]})
    v.collide(zt)
    c = fc.centroid(v.pts)
    if not prison and b.area > 2500 and fc.point_in_poly(c, v.pts):
        r = min(14.0, 0.18 * math.sqrt(b.area), fc.dist_poly_edges(c, v.pts) - 2.0)
        if r > 4:
            import geom
            zd = zt + 1.6
            sm = mat("stone")
            for q in geom.cylinder(c[0], c[1], zd, zd + r * 0.5, r, sm[0], sm[1], segs=16, caps=""):
                o.add(q)
            # pilasters / windows ring on the drum (decals)
            for q in geom.sphere(c[0], c[1], zd + r * 0.5, r * 1.02, b.pick(["roof07", "fac_roof_slate", "roof03"]), 3.0,
                                 segs=16, rings=5, lower=False):
                o.add(q)
            for q in geom.cylinder(c[0], c[1], zd + r * 1.5, zd + r * 1.5 + 3.0, 1.2, sm[0], sm[1], segs=8, caps="t"):
                o.add(q, NO_SUB)
            for q in geom.frustum(c[0], c[1], zd + r * 1.5 + 3.0, zd + r * 1.5 + 5.0, 1.5, 0.0, "roof07", 2.0, segs=8,
                                  caps=""):
                o.add(q, NO_SUB)
    if prison:
        # watch towers at convex corners
        for e in v.edges:
            if e.cvx_a and e.L > 10:
                x, y = e.a
                d = (e.t[0] - v.edges[e.i - 1].t[0], e.t[1] - v.edges[e.i - 1].t[1])
                tp = [(x - 3, y - 3), (x + 3, y - 3), (x + 3, y + 3), (x - 3, y + 3)]
                tv = Vol(o, tp, b.gz, None)
                for te in tv.edges:
                    wall(o, te, 0, te.L, b.gz, zt + 8, "labyrinth")
                    strip(o, te, zt + 8, zt + 9, 0.4, "stone")
                fc.roof_fill(o, tp, zt + 9, "roof_concrete")


def st_warehouse(b: B, factory: bool = False):
    o = b.o
    v = b.vol()
    s = default_spec()
    H = max(9.0, min(17.0, b.H))
    s.update(G=H, S=6.0, n_up=0, attic=0.0)
    brick = b.rng.random() < (0.55 if factory else 0.3)
    s["wall"] = b.pick(["brick_red", "brick_08", "brick_pale", "brick_brown"]) if brick else \
        b.pick(["corr_blue", "corr_white", "corr_teal", "wood_planks", "corr_white", "panel_grey"])
    s["plinth"] = ("concrete", 1.2, 0.12)
    s["band"] = None
    s["cornice"] = ("cornice_grey", 0.7, 0.35) if brick else ("gutter", 0.4, 0.25)
    s["bay"] = 7.0
    s["win"].update(w=4.5, h=1.8, sill=H - 3.6, kind="recess", panes=[("fac_win_dark_strip", "fac_win_dark_strip"),
                                                                     ("fac_win_grid", "fac_win_curtain_bright")],
                    p_lit=0.2, reveal="concrete", sill_m=None, pane_rep=1)
    s["ground"] = {"kind": "windows"}
    s["door"] = {"kind": "canopy", "frame": "concrete", "canopy": "steel", "depth": 2.4, "z": 6.0,
                 "light": (1.0, 0.85, 0.6)}
    # roller doors on the two longest door-free edges
    lt = sorted([e for e in v.edges if e.L >= 12 and not e.doors], key=lambda e: -e.L)[:2]
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    for e in lt:
        n = max(1, int(e.L / 22))
        for k in range(n):
            c = e.L * (k + 0.5) / n
            gw = min(7.0, e.L - 4)
            face(o, e, c - gw / 2, c + gw / 2, b.gz, b.gz + 6.0, 0.06, ("fac_roller_door", 1.0, None),
                 uv=(0, 1, 0, 1), sub=NO_SUB)
            ebox(o, e, c - gw / 2 - 0.4, c + gw / 2 + 0.4, b.gz + 6.0, b.gz + 6.5, 0, 0.3, "steel", "ftblr")
            ebox(o, e, c - gw / 2 - 1.0, c + gw / 2 + 1.0, b.gz + 7.2, b.gz + 7.5, 0, 2.6, "steel", "ftblr")
            x, y = e.xy(c, 1.5)
            o.lights.append(PointLight((x, y, b.gz + 6.8), (1.0, 0.82, 0.5), 0.7, 9.0))
    if b.roof == "pitched" or b.rng.random() < 0.35:
        roof_pitched(v, zt, b.rng, b.pick(["steel", "roof_slate", "steel"]) if not brick else pitched_roof_mat(b, "roof_slate"),
                     0.28, 0.6, "gable", gable_m=s["wall"], fascia_m="steel", max_rise=7.0,
                     flat_fallback={"wall_m": s["wall"]})
    else:
        roof_flat(v, zt, b.rng, 0.8, s["wall"], coping="steel",
                  clutter={"per": 90, "max": 10, "kinds": ["skylight", "skylight", "vent", "ac", "tank"],
                           "tank_m": "steel"})
    v.collide(zt)
    if factory:
        p = v.random_inside(b.rng, 4.0)
        if p:
            import geom
            bm = mat("brick_red")
            for q in geom.frustum(p[0], p[1], zt, zt + max(14.0, H * 1.4), 1.9, 1.4, bm[0], bm[1], segs=10, caps="t"):
                o.add(q)
            for q in geom.cylinder(p[0], p[1], zt + max(14.0, H * 1.4) - 1.2, zt + max(14.0, H * 1.4), 1.7, "cornice_grey02",
                                   2.0, segs=10, caps=""):
                o.add(q, NO_SUB)


def st_curam_terrace(b: B, pub: bool = False):
    o = b.o
    v = b.vol()
    s = default_spec()
    G, S = 7.6, 6.6
    s.update(G=G, S=S, n_up=_nup(b.H, G, S, 1.2, 1, 3), attic=1.2)
    s["units"] = (5.5, 9.0, CURAM_WALLS)
    s["units_min_edge"] = 7.0
    s["unit_pier"] = (b.pick(["stone", "brick_dark", "plaster_white_worn"]), 0.5, 0.15)
    s["plinth"] = ("stone", 0.7, 0.12)
    s["band"] = ("stone", 0.35, 0.15)
    s["ground_band"] = ("cornice_grey", 0.6, 0.35)
    s["cornice"] = (b.pick(["cornice_grey", "cornice_white", "cornice_brown"]), 0.8, 0.45)
    s["bay"] = 4.2
    s["margin"] = 1.3
    s["win"].update(w=2.2, h=3.8, sill=1.7, panes=SASH_PANES, p_lit=0.45, reveal="stone", sill_m="stone",
                    lintel_m="stone")
    shops = pub or b.rng.random() < 0.6
    if shops:
        s["ground"] = {"kind": "shop", "glass": [("fac_win_grid", "fac_shop_pub_bright"), ("fac_shop_black", "fac_shop_pub_bright"),
                                                 ("fac_win_dark_strip", "fac_win_curtain_bright")] if not pub else
                       [("fac_shop_pub_bright", "fac_shop_pub_bright")],
                       "p_lit": 0.6 if not pub else 1.0, "unit": 5.5, "z0": 1.0, "z1": 5.0, "pier": 0.8,
                       "reveal": "wood_dark", "glass_w": 3.2, "mullion": None,
                       "fascia": (["paint_green", "paint_red", "metal", "teal_panel", "shop_fascia", "wood_dark",
                                   "paint_blue"] if not pub else ["wood_dark", "paint_green", "metal"], 1.0, 0.3),
                       "awning": AWNINGS + ["awning_green"], "p_awning": 0.25 if not pub else 0.0}
    else:
        s["ground"] = {"kind": "windows", "win": {"sill": 1.8}}
    s["door"] = {"kind": "frame", "frame": b.pick(["stone", "wood_dark"]), "light": (1.0, 0.8, 0.5), "lamps": pub,
                 "sign": None}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    # decorative entrance doors on residential units (decals, away from real doors)
    if not shops:
        for e in v.edges:
            if e.L < 9:
                continue
            for c in fc.bays(e, 9.0, 2.0, e.door_zones(2.0), 2.4):
                if b.rng.random() < 0.45:
                    face(o, e, c - 1.2, c + 1.2, b.gz, b.gz + 5.0, 0.05,
                         (b.pick(["fac_door_red", "fac_door_wood", "fac_door_stained"]), 1.0, None), uv=(0, 1, 0, 1),
                         sub=NO_SUB)
                    ebox(o, e, c - 1.6, c + 1.6, b.gz + 5.0, b.gz + 5.5, 0, 0.3, "stone", "ftblr")
    if pub:
        md = v.main_door()
        if md:
            e = v.edges[md["edge"]]
            sx = md["s"] + md["w"] / 2 + 2.0
            if sx < e.L - 1.0:
                x, y = e.xy(sx, 0.0)
                o.props.append({"kit": "kit_canonical", "piece": "sign_pub_hanging", "x": x, "y": y, "z": b.gz + 6.0,
                                "h": e.heading() + 90.0})
    if b.roof == "pitched":
        roof_pitched(v, zt, b.rng, pitched_roof_mat(b, "roof_slate"), 0.75, 0.6, "gable",
                     gable_m=info["units"] and s["units"][2][0] or "brick_brown", fascia_m="wood_dark",
                     chimneys={"m": "brick_brown", "p": 0.85, "pots": 2}, max_rise=12.0,
                     flat_fallback={"wall_m": "brick_brown"})
    else:
        roof_flat(v, zt, b.rng, 1.1, "brick_brown", coping="stone",
                  clutter={"per": 90, "max": 6, "kinds": ["vent", "tank", "ac", "antenna"], "tank_m": "wood_dark"})
        # chimney stacks on the parapet line
        for e in v.edges:
            if e.L > 14 and b.rng.random() < 0.6:
                c = e.L * b.rng.uniform(0.25, 0.75)
                ebox(o, e, c - 1.0, c + 1.0, zt, zt + 3.4, -1.4, -0.1, "brick_brown", "ftlrk")
                ebox(o, e, c - 1.15, c + 1.15, zt + 3.4, zt + 3.7, -1.55, 0.05, "stone", "ftlrkb")
    v.collide(zt)


def st_stimato(b: B):
    o = b.o
    v = b.vol()
    s = default_spec()
    G, S = 7.6, 6.4
    s.update(G=G, S=S, n_up=_nup(b.H, G, S, 1.2, 0, 4), attic=1.2)
    s["units"] = (6.0, 11.0, STIM_WALLS)
    s["units_min_edge"] = 8.0
    s["unit_pier"] = None
    s["plinth"] = (b.pick(["stone", "plaster_grey"]), 0.9, 0.12)
    s["band"] = ("plaster_white", 0.35, 0.12)
    s["ground_band"] = ("cornice_white", 0.5, 0.25)
    s["cornice"] = (b.pick(["cornice_brown", "cornice_white"]), 0.8, 0.5)
    s["quoins"] = ("stone", 1.0, 0.1) if b.rng.random() < 0.4 else None
    s["bay"] = 4.6
    s["win"].update(w=1.8, h=3.6, sill=1.8, kind="decal", panes=SMALL_PANES, p_lit=0.4, sill_m="stone",
                    frame=("plaster_white", 0.22), shutters=SHUTTERS, p_shutter=0.85,
                    balcony=(0.18, "stone", "metal"))
    if b.rng.random() < 0.55:
        s["ground"] = {"kind": "shop", "glass": [("fac_shop_black", "fac_shop_yellow_bright"),
                                                 ("fac_win_arch_dark", "fac_win_arch_dark"),
                                                 ("glass_tint01", "fac_win_orange_bright")],
                       "p_lit": 0.6, "unit": 6.0, "z0": 0.6, "z1": 5.2, "reveal": "plaster_white", "glass_w": 4.0,
                       "awning": AWNINGS, "p_awning": 0.7, "awning_depth": 2.4}
    else:
        s["ground"] = {"kind": "arcade", "tex": ["fac_win_arch_dark", "fac_win_arch_white", "fac_door_arch_wood",
                                                 "fac_door_green_arch"], "bay": 5.0, "h": 5.4}
    s["door"] = {"kind": b.pick(["frame", "awning"]), "frame": "stone", "awning": b.pick(AWNINGS),
                 "light": (1.0, 0.8, 0.5), "lamps": b.rng.random() < 0.5}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    if b.roof == "pitched" or b.rng.random() < 0.35:
        roof_pitched(v, zt, b.rng, "roof_terracotta" if roof_class(b.rgb) not in ("red",) else "roof_red", 0.42, 1.1,
                     "hip", fascia_m="wood_dark", max_rise=9.0, flat_fallback={"wall_m": "ochre"})
    else:
        roof_flat(v, zt, b.rng, 1.0, "plaster_white", coping="roof_terracotta",
                  clutter={"per": 160, "max": 4, "kinds": ["tank", "vent", "antenna"], "tank_m": "terracotta" if False else "wood_dark"})
    v.collide(zt)


def st_villa(b: B):
    v = b.vol()
    s = default_spec()
    G, S = 8.0, 7.0
    s.update(G=G, S=S, n_up=1 if b.area > 120 else 0, attic=1.0)
    s["wall"] = b.pick(["plaster_white", "cream", "ochre", "rose", "plaster_peach"])
    s["plinth"] = ("stone", 0.9, 0.15)
    s["band"] = ("cornice_white", 0.4, 0.2)
    s["cornice"] = ("cornice_white", 0.7, 0.4)
    s["quoins"] = ("stone", 1.0, 0.12)
    s["bay"] = 5.2
    s["win"].update(w=1.9, h=3.6, sill=1.6, kind="decal", panes=SMALL_PANES, p_lit=0.45, sill_m="stone",
                    frame=("plaster_white", 0.25), shutters=SHUTTERS, balcony=(0.25, "stone", "metal"))
    s["ground"] = {"kind": "windows", "win": {"w": 3.0, "h": 4.6, "sill": 0.9, "kind": "decal", "shutters": None,
                                              "panes": [("fac_win_arch_white", "fac_win_arch_white"),
                                                        ("fac_win_arch_dark", "fac_win_arch_dark")], "frame": None,
                                              "balcony": None}}
    s["door"] = {"kind": "portico", "cols": 2, "col_m": "plaster_white", "depth": 4.0, "col_h": G - 0.6,
                 "ent_m": "cornice_white", "ped_roof": "roof_terracotta", "frame": "stone", "pediment": True,
                 "light": (1.0, 0.82, 0.55)}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    roof_pitched(v, zt, b.rng, pitched_roof_mat(b, "roof_terracotta") if b.roof == "pitched" else "roof_terracotta",
                 0.42, 1.2, "hip", fascia_m="wood_dark", chimneys={"m": s["wall"], "p": 0.5, "pots": 1},
                 flat_fallback={"wall_m": s["wall"]})
    v.collide(zt)


def st_stadium(b: B):
    o = b.o
    pts = b.fp.pts
    c = fc.centroid(pts)
    if not fc.is_star_shaped(pts, c) or b.area < 1500:
        return st_warehouse(b)
    v = b.vol()
    H = max(14.0, min(22.0, b.H * 0.8))
    s = default_spec()
    s.update(G=H, S=6.0, n_up=0, attic=0.0)
    s["wall"] = "concrete"
    s["plinth"] = ("stone", 1.0, 0.15)
    s["band"] = None
    s["cornice"] = ("cornice_grey", 1.0, 0.6)
    s["bay"] = 7.0
    s["win"].update(w=5.0, h=3.0, sill=H - 6.5, kind="recess", panes=[("fac_glass_dark", "fac_win_grid_lit_bright")],
                    p_lit=0.5, reveal="concrete", sill_m=None)
    s["ground"] = {"kind": "windows"}
    s["door"] = {"kind": "canopy", "frame": "concrete", "canopy": "chrome", "depth": 3.5, "z": 6.5,
                 "light": (0.9, 0.95, 1.0)}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    v.collide(zt)
    # piers
    for e in v.edges:
        n = int(e.L / 7)
        for k in range(1, n):
            sx = e.L * k / n
            if any(a - 0.5 < sx < c2 + 0.5 for a, c2 in e.door_zones(1.0)):
                continue
            ebox(o, e, sx - 0.5, sx + 0.5, b.gz, zt, 0, 0.7, "concrete", "flr")
    # stands: from the rim down to the pitch, roof canopy ring
    k1, k2 = 0.82, 0.55
    rim = [(c[0] + (p[0] - c[0]) * k1, c[1] + (p[1] - c[1]) * k1) for p in pts]
    pit = [(c[0] + (p[0] - c[0]) * k2, c[1] + (p[1] - c[1]) * k2) for p in pts]
    n = len(pts)
    sm = mat("steps")
    rf = mat("roof_concrete")
    for i in range(n):
        a, bb = pts[i], pts[(i + 1) % n]
        ra, rb = rim[i], rim[(i + 1) % n]
        pa, pb = pit[i], pit[(i + 1) % n]
        L = math.hypot(bb[0] - a[0], bb[1] - a[1])
        # rim walkway (top of outer wall to rim)
        o.add(quad([(a[0], a[1], zt), (bb[0], bb[1], zt), (rb[0], rb[1], zt), (ra[0], ra[1], zt)],
                   [(0, 0), (L / 4, 0), (L / 4, 1), (0, 1)], rf[0]), NO_SUB)
        # seating rake (faces up/in)
        dep = math.hypot(ra[0] - pa[0], ra[1] - pa[1])
        o.add(quad([(ra[0], ra[1], zt), (rb[0], rb[1], zt), (pb[0], pb[1], b.gz + 2.0), (pa[0], pa[1], b.gz + 2.0)],
                   [(0, 0), (L * k1 / 1.5, 0), (L * k1 / 1.5, dep * 3 / 1.5), (0, dep * 3 / 1.5)], sm[0]))
        # pitch wall
        o.add(quad([(pb[0], pb[1], b.gz + 2.0), (pa[0], pa[1], b.gz + 2.0), (pa[0], pa[1], b.gz), (pb[0], pb[1], b.gz)][::-1],
                   [(0, 0), (1, 0), (1, 1), (0, 1)], "wall_concrete05"), NO_SUB)
        # cantilever roof over the upper stands
        ca = (a[0] + (ra[0] - a[0]) * 2.2, a[1] + (ra[1] - a[1]) * 2.2)
        cb = (bb[0] + (rb[0] - bb[0]) * 2.2, bb[1] + (rb[1] - bb[1]) * 2.2)
        o.add(quad([(a[0], a[1], zt + 6.0), (bb[0], bb[1], zt + 6.0), (cb[0], cb[1], zt + 7.5), (ca[0], ca[1], zt + 7.5)],
                   [(0, 0), (L / 4, 0), (L / 4, 1), (0, 1)], "ship_metal_hull01"), NO_SUB)
        o.add(quad([(a[0], a[1], zt + 6.0), (bb[0], bb[1], zt + 6.0), (cb[0], cb[1], zt + 7.5), (ca[0], ca[1], zt + 7.5)][::-1],
                   [(0, 0), (L / 4, 0), (L / 4, 1), (0, 1)][::-1], "ship_metal_hull01"), NO_SUB)
        e = v.edges[i]
        wall(o, e, 0, e.L, zt, zt + 6.0, "concrete")
    fc.roof_fill(o, pit, b.gz + 0.6, "grass")
    # floodlight masts at 4 extreme points
    import geom
    ext = sorted(range(n), key=lambda i: -((pts[i][0] - c[0]) ** 2 + (pts[i][1] - c[1]) ** 2))[:4]
    for i in ext:
        p = rim[i]
        for q in geom.cylinder(p[0], p[1], zt, zt + 22.0, 0.5, "ship_metal_hull01", 4.0, segs=6, caps=""):
            o.add(q, NO_SUB)
        from sm_common import box as _box
        for q in _box(p[0] - 2.0, p[1] - 0.4, zt + 22.0, p[0] + 2.0, p[1] + 0.4, zt + 24.5, "panel_window01", 4.0):
            o.add(q, NO_SUB)
        o.lights.append(PointLight((p[0], p[1], zt + 20.0), (0.9, 0.95, 1.0), 1.0, 30.0))


def st_church(b: B):
    o = b.o
    v = b.vol()
    s = default_spec()
    G = max(12.0, min(20.0, b.H * 0.8))
    s.update(G=G, S=6.0, n_up=0, attic=0.6)
    s["wall"] = b.pick(["stone", "brick_pale", "plaster_white"])
    s["plinth"] = ("stone", 1.2, 0.2)
    s["band"] = None
    s["cornice"] = ("cornice_white", 0.7, 0.4)
    s["quoins"] = ("stone", 1.2, 0.3)
    s["bay"] = 6.0
    s["win"].update(w=2.2, h=G - 6.0, sill=3.5, kind="recess", panes=[("fac_door_stained", "fac_door_stained"),
                                                                      ("fac_win_arch_dark", "fac_win_arch_dark")],
                    p_lit=0.0, reveal="stone", sill_m="stone")
    s["ground"] = {"kind": "windows"}
    s["door"] = {"kind": "frame", "frame": "stone", "sign": None, "light": (1.0, 0.8, 0.5), "lamps": True}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    # buttresses between bays
    for e in v.edges:
        if e.L < 12:
            continue
        n = int(e.L / 6.0)
        for k in range(1, n):
            sx = e.L * k / n
            if any(a - 0.8 < sx < c + 0.8 for a, c in e.door_zones(1.0)):
                continue
            ebox(o, e, sx - 0.5, sx + 0.5, b.gz, zt - 2.0, 0, 1.2, "stone", "ftlr")
    roof_pitched(v, zt, b.rng, "roof_slate", 1.0, 0.7, "gable", gable_m=s["wall"], fascia_m="stone", max_rise=16.0,
                 flat_fallback={"wall_m": s["wall"]})
    v.collide(zt)
    # bell tower with spire near the main door
    md = v.main_door()
    rect = _inset_rect(b, 0.3, 0.3, None, 11, 11, 6.0)
    if md:
        e = v.edges[md["edge"]]
        # square tower straddling the facade beside the door
        side = 1 if md["s"] + 9 < e.L else -1
        sx = md["s"] + side * (md["w"] / 2 + 5.0)
        if 4 < sx < e.L - 4:
            tw = 7.0
            loc = [(sx - tw / 2, -tw + 1.0), (sx + tw / 2, -tw + 1.0), (sx + tw / 2, 1.0), (sx - tw / 2, 1.0)]
            rect = [e.xy(p[0], p[1]) for p in loc]
    if rect:
        tv = Vol(o, rect, b.gz, b.fp)
        th = zt + max(10.0, G * 0.9)
        for te in tv.edges:
            wall(o, te, 0, te.L, b.gz, th, s["wall"])
            face(o, te, te.L / 2 - 1.2, te.L / 2 + 1.2, th - 6.5, th - 1.5, 0.05, ("fac_win_louvre", 1.0, None),
                 uv=(0, 1, 0, 1), sub=NO_SUB)
            strip(o, te, th - 0.8, th, 0.4, "cornice_white")
            strip(o, te, zt - 0.6, zt, 0.3, "cornice_white")
        tv.collide(th)
        fc.roof_fill(o, rect, th, "roof_concrete")
        c = fc.centroid(rect)
        apex = th + 14.0
        for i in range(4):
            a, bb = rect[i], rect[(i + 1) % 4]
            L = math.hypot(bb[0] - a[0], bb[1] - a[1])
            o.add(quad([(a[0], a[1], th), (bb[0], bb[1], th), (c[0], c[1], apex)],
                       [(0, 0), (L / 3, 0), (L / 6, 14.0 / 3)], "fac_roof_slate"), NO_SUB)
        o.lights.append(PointLight((c[0], c[1], th - 4), (1.0, 0.85, 0.6), 0.6, 10.0))


def st_shed(b: B):
    v = b.vol()
    s = default_spec()
    s.update(G=5.8, S=5.0, n_up=0, attic=0.3)
    s["wall"] = b.pick(["wood_planks", "corr_white", "corr_blue", "wood_dark", "brick_08", "plaster_white_worn"])
    s["plinth"] = ("concrete", 0.5, 0.05)
    s["band"] = None
    s["cornice"] = None
    s["win"].update(w=1.6, h=1.4, sill=2.8, kind="decal", panes=[("fac_win_grid", "fac_win_blind_bright")],
                    sill_m=None, p_lit=0.3)
    s["ground"] = {"kind": "windows"}
    s["door"] = {"kind": "none", "frame": None, "light": (1.0, 0.82, 0.55), "light_i": 0.6}
    info = compose(v, _sd(s, b.gz), b.rng)
    zt = info["eave"]
    roof_pitched(v, zt, b.rng, pitched_roof_mat(b, "steel") if b.roof == "pitched" else "steel", 0.3, 0.5, "gable",
                 gable_m=s["wall"], fascia_m="wood_dark", max_rise=3.0, flat_fallback={"wall_m": s["wall"], "parapet": 0.4})
    v.collide(zt)


def st_boat(b: B):
    """Moored vessel: tapered hull, deck, cabin, mast."""
    o = b.o
    pts = b.fp.pts
    c = fc.centroid(pts)
    v = b.vol()
    hull_top = b.gz + 3.0
    low = [(c[0] + (p[0] - c[0]) * 0.86, c[1] + (p[1] - c[1]) * 0.86) for p in pts]
    hm = b.pick(["paint_red01", "paint_blue01", "paint_green01", "ship_metal_hull01"])
    n = len(pts)
    for i in range(n):
        a, bb = pts[i], pts[(i + 1) % n]
        la, lb = low[i], low[(i + 1) % n]
        L = math.hypot(bb[0] - a[0], bb[1] - a[1])
        o.add(quad([(la[0], la[1], b.gz - 1.0), (lb[0], lb[1], b.gz - 1.0), (bb[0], bb[1], hull_top - 0.8),
                    (a[0], a[1], hull_top - 0.8)], [(0, 0), (L / 4, 0), (L / 4, 1), (0, 1)], hm))
        o.add(quad([(a[0], a[1], hull_top - 0.8), (bb[0], bb[1], hull_top - 0.8), (bb[0], bb[1], hull_top),
                    (a[0], a[1], hull_top)], [(0, 0), (L / 2, 0), (L / 2, 1), (0, 1)], "paint_cream01"), NO_SUB)
    fc.roof_fill(o, pts, hull_top, "wood_planks" if False else "wall_warehouse03")
    v.collide(hull_top + 1.0)
    cab = fc.offset_poly(pts, -max(1.5, min(b.W, b.D) * 0.22))
    if fc.is_simple(cab) and fc.area2(cab) > 8:
        cv = Vol(o, cab, hull_top, b.fp)
        s = default_spec()
        s.update(G=4.5, S=4.0, n_up=1 if b.area > 250 else 0, attic=0.3)
        s["wall"] = "paint_cream"
        s["plinth"] = None
        s["band"] = ("steel", 0.25, 0.1)
        s["cornice"] = ("steel", 0.3, 0.2)
        s["bay"] = 3.0
        s["margin"] = 0.8
        s["win"].update(w=1.6, h=1.3, sill=2.0, kind="decal", panes=[("fac_win_grey", "fac_win_blind_bright")],
                        sill_m=None, p_lit=0.5)
        s["ground"] = {"kind": "windows"}
        s["door"] = {"kind": "none", "frame": None}
        info = compose(cv, _sd(s, hull_top), b.rng)
        zt = info["eave"]
        roof_flat(cv, zt, b.rng, 0.5, "paint_cream", coping="steel", clutter={"per": 50, "max": 2, "kinds": ["antenna", "vent"]})
        import geom
        p = fc.centroid(cab)
        for q in geom.cylinder(p[0], p[1], zt, zt + 9.0, 0.2, "metal_black_02", 40.0, segs=6, caps="t"):
            o.add(q, NO_SUB)


def st_generic(b: B):
    st_shop_row(b, "suburb")


# --------------------------------------------------------------------------

STYLE_FUNCS: Dict[str, Callable[[B], None]] = {
    "strip_casino_tower": st_strip_casino_tower,
    "strip_entertainment": st_strip_entertainment,
    "strip_hotel": st_strip_hotel,
    "motel": st_motel,
    "desert_house": lambda b: st_desert_house(b, False),
    "suburban_house": lambda b: st_desert_house(b, True),
    "trailer": st_trailer,
    "gas_station": st_gas_station,
    "shop_row": lambda b: st_shop_row(b, "strip"),
    "city_shop_row": lambda b: st_shop_row(b, "city"),
    "suburb_shop_row": lambda b: st_shop_row(b, "suburb"),
    "office_tower": st_office_tower,
    "civic": lambda b: st_civic(b, False),
    "prison": lambda b: st_civic(b, True),
    "warehouse": lambda b: st_warehouse(b, False),
    "factory": lambda b: st_warehouse(b, True),
    "curam_brick_terrace": lambda b: st_curam_terrace(b, False),
    "curam_pub": lambda b: st_curam_terrace(b, True),
    "stimato_mediterranean": st_stimato,
    "villa": st_villa,
    "stadium": st_stadium,
    "church": st_church,
    "shed": st_shed,
    "boat": st_boat,
    "generic": st_generic,
}

STYLES: Dict[str, str] = {
    "strip_casino_tower": "Vegas Strip casino: neon-banded podium (glass entrances, marquee bulbs, porte-cochere) + "
                          "window-grid tower with light bands, neon corner fins, crown and spire",
    "strip_entertainment": "Strip box (multiplex / bowling / club): panelled podium, neon frieze, marquee bulbs, "
                           "porte-cochere, neon blade sign",
    "strip_hotel": "Strip hotel slab: lobby glazing, balcony slabs every floor, lit window grid, rooftop sign",
    "motel": "1-2 storey motel: pastel stucco, rows of room doors + windows, upper walkway with lattice rail, "
             "deck canopy on posts with neon edge, cactus sign pylon prop",
    "desert_house": "single-storey stucco house: framed windows, garage roller door, flat parapet + AC or low "
                    "terracotta hip roof",
    "suburban_house": "suburban house: siding/brick, shuttered windows, gable roof with chimney, porch canopy",
    "trailer": "trailer home: siding / corrugated skin, skirt, colour stripe, small windows, shallow gable",
    "gas_station": "kiosk with lit shopfront + big striped canopy on chrome columns with pump islands and lights",
    "shop_row": "Strip-side shop row: pastel units, shopfronts with sign fascias and striped awnings, optional "
                "neon band, parapet with clutter",
    "city_shop_row": "downtown shop row: brick/stone units, shopfronts, fascias",
    "suburb_shop_row": "suburban parade of shops",
    "office_tower": "office tower: lobby glass, spandrel + glazing grid, fins, setback upper block, rooftop plant",
    "civic": "civic / museum / bank: stone, tall framed windows, heavy cornice, columned portico with pediment, "
             "dome on large footprints",
    "prison": "fortress block: grim masonry, small barred windows, corner watch towers",
    "warehouse": "warehouse: corrugated or brick, roller doors with canopies, high strip windows, low gable or "
                 "flat roof with skylights",
    "factory": "factory: warehouse + brick chimney stack",
    "curam_brick_terrace": "Curam terrace: brick/painted units, sash windows with stone sills/lintels, shopfronts "
                           "with painted fascias, slate gable roofs with chimneys",
    "curam_pub": "Curam pub: terrace with lit pub windows across the ground floor, dark fascias, lanterns, "
                 "hanging pub sign prop",
    "stimato_mediterranean": "Stimato: pastel plaster units, shuttered windows, small balconies, arcades or "
                             "shopfronts with striped awnings, terracotta hip roofs",
    "villa": "villa: white/ochre plaster, arched ground windows, shuttered upper floor, portico, terracotta hip roof",
    "stadium": "stadium / arena: concrete bowl with piers, seating rake, cantilever roof ring, pitch, floodlights",
    "church": "church: stone nave with stained-glass lancets and buttresses, steep slate roof, bell tower + spire",
    "shed": "small shed / kiosk: planks or corrugated, pent gable",
    "boat": "moored vessel: tapered hull, deck, cabin, mast",
    "generic": "plain shop-row fallback",
}


# --------------------------------------------------------------------------
# style picking
# --------------------------------------------------------------------------

_BP_CACHE: Dict[str, dict] = {}


def _door_names(hub_scene: str, rec: dict) -> List[str]:
    names = []
    for k in ("door_names", "names"):
        if rec.get(k):
            names += [str(n) for n in rec[k]]
    ids = rec.get("doors") or []
    if ids and hub_scene:
        bp = _BP_CACHE.get(hub_scene)
        if bp is None:
            bp = {}
            try:
                from sm_common import EXPANSION_DIR
                p = EXPANSION_DIR / "citymap" / f"{hub_scene}.blueprint.json"
                d = json.loads(p.read_text("utf-8"))
                for dd in d.get("doors", []):
                    tgt = (dd.get("target") or {}).get("scene") or ""
                    bp[dd["id"]] = (dd.get("name") or "", dd.get("kind") or "", tgt)
            except Exception:
                pass
            _BP_CACHE[hub_scene] = bp
        for i in ids:
            if isinstance(i, dict):
                names.append(f"{i.get('name', '')} {i.get('kind', '')} {i.get('target', '')}")
            elif i in bp:
                names.append(" ".join(bp[i]))
    return [n.lower() for n in names]


HUB_KIND = {
    "Lawford": "strip", "Curam": "curam", "Stimato": "stimato", "hub_curam_p": "bluff", "hub_curam_q": "island",
    "hub_dockside": "dock", "hub_lawford_q": "resort", "hub_stimato_p": "haven", "hub_curam_lawford_ij": "suburb",
    "hub_curam_stimato_hk": "east", "hub_lawford_hk_stimato_ij": "west", "hub_curam_lawford_stimato_lmn": "central",
}


def _hash(*a) -> float:
    return random.Random(":".join(str(x) for x in a)).random()


def pick_style(hub_scene: str, rec: dict) -> str:
    area = float(rec.get("area") or 0.0)
    rt = rec.get("roof_type") or "flat"
    rgb = rec.get("roof_rgb") or (128, 128, 128)
    rc = rec.get("roof_class") or roof_class(rgb)
    H = float(rec.get("height") or 10.0)
    rect = float(rec.get("rectangularity") or 1.0)
    hub = HUB_KIND.get(hub_scene, "")
    h = _hash(hub_scene, rec.get("id"))
    obb = rec.get("obb") or {}
    w, d = float(obb.get("w") or math.sqrt(max(area, 1))), float(obb.get("h") or math.sqrt(max(area, 1)))
    slim = max(w, d) / max(1e-3, min(w, d))
    names = " | ".join(_door_names(hub_scene, rec))
    kw = lambda *ws: any(x in names for x in ws)  # noqa: E731

    # ---- named doors first ----
    if names:
        if kw("barge", "trawler", "ss barbarossa", "sea queen", "paulie shark"):
            return "boat" if area < 700 else "warehouse"
        if kw("gas station", "staroil", "gasstation"):
            return "gas_station"
        if kw("trailer"):
            return "trailer"
        if kw("motel"):
            return "motel"
        if kw("cathedral", "chapel", "monastery"):
            return "church"
        if kw("prison"):
            return "prison"
        if kw("stadium", "grandstand", "arena basement"):
            return "stadium" if area > 1500 else "civic"
        if kw("casino"):
            if area >= 2500:
                return "strip_casino_tower"
            return "strip_entertainment" if area > 400 else "shop_row"
        if kw("museum", "library", "city hall", "bank", "opera", "theatre", "mausoleum", "cityhall", "mainbank"):
            return "civic" if area > 150 else ("villa" if rt == "pitched" else "city_shop_row")
        if kw("multiplex", "bowling", "music palace", "nightclub", "snake pit", "pictures", "cinema"):
            if hub in ("curam", "east", "bluff"):
                return "curam_brick_terrace"
            if hub in ("stimato", "haven"):
                return "stimato_mediterranean"
            return "strip_entertainment" if area > 800 else "shop_row"
        if kw("plant", "factory", "distillery", "printworks", "press", "daily post", "works -", "works unit", "ironbride works", "chemicals",
              "studio", "tinning", "times"):
            return "factory" if area > 600 else ("curam_brick_terrace" if hub == "curam" else "warehouse")
        if hub == "strip" and kw("hotel", "penthouse"):
            return "strip_hotel" if area > 900 else "motel"
        if kw("pub_", " pub", "bar", "tavern", "inn", "taverna") and hub in ("curam", "east", "bluff"):
            return "curam_pub"
        if kw("desert drive", "cheaphouse"):
            return "desert_house"
        if kw("diner", "salon", "junk", "music store", "musicworkshop"):
            if hub == "strip":
                return "shop_row"
        if kw("headquarters", "hq_"):
            return {"curam": "curam_brick_terrace", "bluff": "villa", "haven": "villa", "resort": "villa"}.get(hub,
                                                                                                               "villa")

    # ---- by hub ----
    if area < 45:
        return "shed"
    if hub == "strip":
        if rc in ("white", "teal") and area < 400:
            return "trailer"
        if area > 4500:
            return "strip_casino_tower" if h < 0.55 else ("strip_hotel" if h < 0.8 else "strip_entertainment")
        if area > 1800:
            return "strip_hotel" if h < 0.45 else ("strip_entertainment" if h < 0.75 else "shop_row")
        if area > 450:
            return "shop_row" if h < 0.7 else "motel"
        return "desert_house"
    if hub == "resort":
        if area > 3000:
            return "strip_hotel" if h < 0.6 else "strip_entertainment"
        if area > 600:
            return "villa" if rt == "pitched" else "civic"
        return "villa" if h < 0.6 else "suburban_house"
    if hub == "curam":
        if area > 3500 and rt == "flat" and not names:
            return "factory" if h < 0.3 else ("warehouse" if h < 0.45 else "curam_brick_terrace")
        if rc in ("terracotta", "red") and area < 400:
            return "suburban_house"
        return "curam_brick_terrace"
    if hub in ("bluff",):
        return "villa" if area > 60 else "shed"
    if hub == "island":
        return "prison"
    if hub == "stimato":
        if area > 6000 and rt == "flat":
            return "stadium" if rect < 0.8 else "civic"
        if area > 2500 and rt == "flat" and h < 0.3:
            return "civic"
        if rc in ("blue", "teal") and area < 600:
            return "boat"
        return "stimato_mediterranean"
    if hub == "dock":
        if rc in ("terracotta", "red") and area < 500:
            return "stimato_mediterranean" if h < 0.4 else "warehouse"
        if area < 120:
            return "shed"
        return "warehouse" if h < 0.8 else "factory"
    if hub == "haven":
        if area > 2500:
            return "stimato_mediterranean" if rt == "pitched" else ("civic" if h < 0.3 else "city_shop_row")
        if rt == "pitched" or rc in ("terracotta", "brown", "red"):
            return "villa" if h < 0.5 else "stimato_mediterranean"
        return "suburban_house" if h < 0.6 else "desert_house"
    if hub == "suburb":
        if area > 6000:
            return "stadium" if rect < 0.8 else ("civic" if h < 0.5 else "office_tower")
        if area > 2500:
            return "office_tower" if h < 0.4 else ("civic" if h < 0.6 else "suburb_shop_row")
        if area > 600:
            return "suburb_shop_row" if h < 0.7 else "civic"
        return "suburban_house" if rt == "pitched" or h < 0.6 else "desert_house"
    if hub == "east":
        if area > 1500:
            return "factory" if h < 0.4 else "warehouse"
        if rc in ("terracotta", "red"):
            return "stimato_mediterranean"
        if rt == "pitched":
            return "curam_brick_terrace"
        return "city_shop_row" if area > 300 else "curam_brick_terrace"
    if hub == "west":
        if area > 6000:
            return "warehouse" if h < 0.5 else "office_tower"
        if area > 1500:
            return "office_tower" if h < 0.5 else "city_shop_row"
        if rc in ("terracotta", "red") or rt == "pitched":
            return "stimato_mediterranean" if h < 0.6 else "villa"
        return "desert_house" if area < 300 else "city_shop_row"
    if hub == "central":
        if area > 2000:
            return "office_tower" if (h < 0.7 or H > 30) else "civic"
        if rt == "pitched":
            return "civic" if area > 500 else "curam_brick_terrace"
        return "city_shop_row" if area > 250 else ("office_tower" if h < 0.3 else "city_shop_row")
    # unknown hub
    if area > 3000:
        return "office_tower"
    if rt == "pitched":
        return "suburban_house"
    return "generic"
