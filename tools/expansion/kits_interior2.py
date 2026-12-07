"""Kit family ``kit_lawford_lounge`` — detailed furniture for bars, lounges,
apartments and shops (Package D).

Loaded automatically by the extension hook at the bottom of ``kits.py``.
Pieces follow the kits.py conventions: origin at the floor centre of the
footprint (ceiling pieces: origin at the ceiling plane, geometry hangs down
-Z), front faces -Y at heading 0, sizes in world units (avatar = 4.0 tall),
collision = outward side walls only (the client walks on z = 0).

All surfaces reuse canonical / already-derived ``.txo`` files (no new
textures); the extra MATERIALS entries below are aliases with a tile size
suited to furniture-scale UVs.  Round parts use ``geom`` lathes/cylinders with
per-vertex normals, so the vertex bake shades them smoothly.

Budgets: repeated small items <= ~250 tris, hero pieces <= ~800 tris.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

import kits
import geom
from kits import Material, Piece, piece, mat
from sm_common import CollisionPoly, Quad, box, box_collision

# --------------------------------------------------------------------------
# material aliases (canonical / derived textures only)
# --------------------------------------------------------------------------

kits.MATERIALS.update({
    "fabric_blue":   Material("floor_carpetblue01", 1.5, "derived<floor_carpetred01", "blue velvet upholstery"),
    "fabric_green":  Material("floor_carpetgreen01", 1.5, "derived<floor_carpetred01", "green upholstery"),
    "fabric_red":    Material("floor_carpetred01", 1.5, "lawford2", "red velvet upholstery / rug field"),
    "felt_green":    Material("floor_carpetgreen01", 2.0, "derived<floor_carpetred01", "pool-table cloth"),
    "paper_white":   Material("wall_old_white01", 1.0, "stimato", "paper, lamp shades, piano keys"),
    "brass":         Material("cornice_brown03", 2.0, "lawford2", "warm brown metal trim"),
    "art_city":      Material("textures_cc_scene_lawford2_palette_4amlc_1", 4.0, "lawford2", "sector palette atlas used whole as an abstract city collage"),
    "art_palms":     Material("tropic_garden02", 4.0, "lawford2", "foliage texture used as a jungle painting"),
    "art_old":       Material("window_old02", 2.0, "lawford2", "old window texture used as a print"),
    "soil":          Material("floor_soil_02", 1.0, "lawford2", "potting soil"),
    "wood_light":    Material("wall_warehouse03", 4.0, "lawford2", "pale planked wood"),
})

_GLOW = kits.GLOW_UV


def B(m: str, x0, y0, z0, x1, y1, z1, faces="nsewt", shade=1.0, top: str = None) -> List[Quad]:
    M = mat(m)
    return box(x0, y0, z0, x1, y1, z1, M.tex, M.tile, top_tex=mat(top).tex if top else None, faces=faces, shade=shade)


def BB(m: str, x0, y0, z0, x1, y1, z1, bevel=0.06, top: str = None, shade=1.0) -> List[Quad]:
    M = mat(m)
    return geom.bevel_box(x0, y0, z0, x1, y1, z1, M.tex, M.tile, bevel, top_tex=mat(top).tex if top else None,
                          shade=shade)


def LATHE(m: str, prof, cx=0.0, cy=0.0, segs=8, cap_top=True, cap_bottom=False, shade=1.0) -> List[Quad]:
    M = mat(m)
    return geom.lathe(prof, M.tex, M.tile, cx, cy, segs, cap_top, cap_bottom, shade)


def CYL(m: str, cx, cy, z0, z1, r, segs=8, caps="t", shade=1.0) -> List[Quad]:
    M = mat(m)
    return geom.cylinder(cx, cy, z0, z1, r, M.tex, M.tile, segs, caps, shade)


def SLAB(m: str, p0, p1, w, t, shade=1.0) -> List[Quad]:
    M = mat(m)
    return geom.slab(p0, p1, w, t, M.tex, M.tile, shade)


def GLOW(m: str, quads: List[Quad]) -> List[Quad]:
    return kits._flat(quads, _GLOW)


def _src(*names: str) -> List[str]:
    return sorted({f"{mat(n).tex}.txo ({mat(n).source_sector})" for n in names})


def _mats(quads: Sequence[Quad]) -> List[str]:
    tex2mat = {}
    for k, m in kits.MATERIALS.items():
        tex2mat.setdefault(m.tex, k)
    return sorted({tex2mat.get(q.tex, q.tex) for q in quads})


def _piece(name, quads, coll, size, tags) -> Piece:
    return Piece(name, quads, coll, tuple(round(v, 3) for v in size), _src(*_mats(quads)), tags)


# --------------------------------------------------------------------------
# seating
# --------------------------------------------------------------------------

def _sofa(name: str, width: float, fabric: str) -> Piece:
    """Upholstered sofa/armchair: plinth, bevelled seat cushions, rolled arms,
    back cushions, turned wooden feet.  Back at +Y."""
    hw, d = width / 2, 1.0
    q: List[Quad] = []
    q += B(fabric, -hw, -d, 0.35, hw, d, 0.95, "nsewb", shade=0.85)                  # base frame
    q += BB(fabric, -hw, 0.45, 0.95, hw, d, 2.6, 0.12, shade=0.9)                     # back
    arm_w = 0.38
    for x0 in (-hw, hw - arm_w):
        q += BB(fabric, x0, -d, 0.95, x0 + arm_w, 0.45, 1.75, 0.1)                   # arm block
    n = max(1, int(round((width - 2 * arm_w) / 1.4)))
    cw = (width - 2 * arm_w) / n
    for i in range(n):
        x0 = -hw + arm_w + i * cw
        q += BB(fabric, x0 + 0.03, -d + 0.05, 0.95, x0 + cw - 0.03, 0.45, 1.3, 0.1)  # seat cushion
        q += B(fabric, x0 + 0.05, 0.2, 1.3, x0 + cw - 0.05, 0.45, 2.3, "swet", shade=1.05)  # back cushion
    for x, y in ((-hw + 0.2, -d + 0.2), (hw - 0.2, -d + 0.2), (-hw + 0.2, d - 0.2), (hw - 0.2, d - 0.2)):
        q += geom.frustum(x, y, 0.0, 0.35, 0.09, 0.13, mat("wood").tex, mat("wood").tile, 5, caps="")
    return _piece(name, q, box_collision(-hw, -d, 0, hw, d, 2.6), (width, 2 * d, 2.6), ["furniture", "lounge", "seat"])


@piece
def sofa_3seat() -> Piece:
    return _sofa("sofa_3seat", 5.2, "fabric_blue")


@piece
def sofa_red_3seat() -> Piece:
    return _sofa("sofa_red_3seat", 5.2, "vinyl_red")


@piece
def armchair() -> Piece:
    return _sofa("armchair", 2.3, "fabric_green")


@piece
def coffee_table() -> Piece:
    """Low oval-ish coffee table: rounded wood top with a lower shelf and
    turned legs; a glossy cool inlay (backlit tile) reads as glass."""
    q: List[Quad] = []
    W = mat("wood")
    q += geom.prism(geom.rounded_rect(-1.4, -0.75, 1.4, 0.75, 0.35, 2), 1.0, 1.15, W.tex, W.tile, caps="tb")
    G = mat("window_cool_bright")
    q += GLOW("window_cool_bright", geom.prism(geom.rounded_rect(-1.1, -0.5, 1.1, 0.5, 0.2, 2), 1.15, 1.16,
                                                G.tex, G.tile, caps="t"))
    q += B("wood", -1.15, -0.5, 0.3, 1.15, 0.5, 0.38, faces="nsewt")                        # shelf
    for x, y in ((-1.15, -0.5), (1.15, -0.5), (-1.15, 0.5), (1.15, 0.5)):
        q += LATHE("wood", [(0.07, 0.0), (0.1, 0.15), (0.06, 0.6), (0.08, 1.0)], x, y, 5, cap_top=False)
    return _piece("coffee_table", q, box_collision(-1.4, -0.75, 0, 1.4, 0.75, 1.16), (2.8, 1.5, 1.16),
                  ["furniture", "lounge", "table"])


@piece
def office_chair() -> Piece:
    """Swivel office chair: five-star base with castors, gas lift, padded
    seat and back on a curved spine.  Faces -Y."""
    q: List[Quad] = []
    for i in range(5):
        a = math.radians(90 + 72 * i)
        tip = (0.75 * math.cos(a), 0.75 * math.sin(a), 0.2)
        q += SLAB("metal_black", (0, 0, 0.25), tip, 0.12, 0.08)
        q += CYL("metal_black", tip[0], tip[1], 0.0, 0.16, 0.08, 5)
    q += CYL("cornice_chrome", 0, 0, 0.25, 1.2, 0.07, 6)
    q += BB("wall_blue_panel", -0.65, -0.65, 1.2, 0.65, 0.55, 1.5, 0.12)
    q += SLAB("metal_black", (0, 0.45, 1.3), (0, 0.6, 1.9), 0.15, 0.06)
    q += BB("wall_blue_panel", -0.55, 0.55, 1.8, 0.55, 0.75, 3.0, 0.1)
    return _piece("office_chair", q, box_collision(-0.75, -0.75, 0, 0.75, 0.75, 3.0), (1.5, 1.5, 3.0),
                  ["furniture", "office", "seat"])


@piece
def bar_stool_round() -> Piece:
    """Lounge bar stool: lathed chrome column, foot ring, red vinyl cushion."""
    q = LATHE("cornice_chrome", [(0.4, 0.0), (0.38, 0.06), (0.08, 0.12), (0.06, 1.7)], segs=8, cap_top=False)
    M = mat("cornice_chrome")
    q += geom.torus(0, 0, 0.75, 0.35, 0.03, M.tex, M.tile, 6, 3)
    q += LATHE("vinyl_red", [(0.42, 1.7), (0.45, 1.85), (0.38, 1.95), (0.0, 1.97)], segs=8, cap_top=False)
    return _piece("bar_stool_round", q, box_collision(-0.45, -0.45, 0, 0.45, 0.45, 1.97), (0.9, 0.9, 1.97),
                  ["furniture", "lounge", "seat"])


# --------------------------------------------------------------------------
# bar / entertainment
# --------------------------------------------------------------------------

def _bottle(cx, cy, z, kind: int) -> List[Quad]:
    prof = [(0.11, 0.0), (0.11, 0.38), (0.04, 0.52), (0.035, 0.66)]
    if kind % 3 == 1:
        prof = [(0.09, 0.0), (0.09, 0.5), (0.035, 0.58), (0.035, 0.7)]
    elif kind % 3 == 2:
        prof = [(0.13, 0.0), (0.13, 0.28), (0.05, 0.36), (0.04, 0.48)]
    prof = [(r, zz + z) for r, zz in prof]
    m = ("window_bright", "fabric_green", "cornice_chrome", "neon_red", "window_cool_bright")[kind % 5]
    q = LATHE(m, prof, cx, cy, 5, cap_top=True)
    if m.endswith("bright") or m.startswith("neon") or m == "window_bright":
        q = GLOW(m, q)
    return q


@piece
def bar_back_shelf() -> Piece:
    """Back-bar: cabinet base, two lit glass shelves of lathed bottles in
    front of a backlit panel, crown moulding.  6 wide, 0.9 deep, against a
    wall at +Y."""
    q: List[Quad] = []
    q += B("wood", -3, -0.45, 0.2, 3, 0.45, 2.2, faces="sewt")                      # base cabinet
    q += B("wall_brick_dark", -3, -0.4, 0, 3, 0.4, 0.2, faces="sew", shade=0.8)     # kick
    for i in range(4):                                                               # cabinet doors
        x0 = -2.9 + i * 1.45
        q += B("wood", x0 + 0.05, -0.5, 0.35, x0 + 1.4, -0.45, 2.0, faces="sewt", shade=1.1)
        q += B("cornice_chrome", x0 + 1.15, -0.55, 1.6, x0 + 1.22, -0.5, 1.85, faces="sewt")
    G = mat("window_bright")
    q += GLOW("window_bright", box(-2.9, 0.35, 2.2, 2.9, 0.4, 5.4, G.tex, G.tile, faces="s"))   # backlit panel
    for x0, x1 in ((-3, -2.85), (2.85, 3)):
        q += B("wood", x0, -0.2, 2.2, x1, 0.45, 5.6, faces="nsewt")                  # side posts
    q += B("wood", -3.1, -0.3, 5.6, 3.1, 0.45, 5.9, faces="sewtb")                  # top
    q += B("cornice_chrome", -3.15, -0.35, 5.45, 3.15, -0.3, 5.6, faces="sewtb")    # crown lip
    for z in (3.1, 4.3):
        q += B("cornice_chrome", -2.85, -0.2, z - 0.05, 2.85, 0.35, z, faces="stb")   # glass shelf
    k = 0
    for z in (2.2, 3.1, 4.3):
        xs = [-2.4 + 0.7 * i for i in range(8)] if z > 2.5 else [-2.5 + 0.55 * i for i in range(10)]
        if z < 2.5:
            continue
        for x in xs:
            q += _bottle(x, 0.05, z, k)
            k += 1
    # a few bottles on the counter top
    for x in (-2.0, -1.6, 1.8):
        q += _bottle(x, -0.1, 2.2, k)
        k += 1
    return _piece("bar_back_shelf", q, box_collision(-3.1, -0.45, 0, 3.1, 0.45, 5.9), (6.2, 0.9, 5.9),
                  ["furniture", "bar", "lounge", "light"])


@piece
def pool_table() -> Piece:
    """Pool table 6 x 3.4: green cloth, cushions, wooden rails with brass
    corner caps, six pockets, turned legs, two cues and a few balls."""
    L, W, Z = 3.0, 1.7, 2.0
    q: List[Quad] = []
    q += B("felt_green", -L + 0.3, -W + 0.3, Z - 0.25, L - 0.3, W - 0.3, Z - 0.2, faces="t")       # bed
    q += BB("wood", -L, -W, Z - 0.7, L, W, Z - 0.25, 0.08)                                           # apron
    for (x0, y0, x1, y1) in ((-L, -W, L, -W + 0.3), (-L, W - 0.3, L, W), (-L, -W + 0.3, -L + 0.3, W - 0.3),
                             (L - 0.3, -W + 0.3, L, W - 0.3)):
        q += B("wood", x0, y0, Z - 0.25, x1, y1, Z, faces="nsewt")                                 # rails
    for (x0, y0, x1, y1) in ((-L + 0.3, -W + 0.3, L - 0.3, -W + 0.42), (-L + 0.3, W - 0.42, L - 0.3, W - 0.3),
                             (-L + 0.3, -W + 0.42, -L + 0.42, W - 0.42), (L - 0.42, -W + 0.42, L - 0.3, W - 0.42)):
        q += B("felt_green", x0, y0, Z - 0.2, x1, y1, Z - 0.08, faces="nsewt", shade=0.9)          # cushions
    M = mat("metal_black")
    for x in (-L + 0.35, 0.0, L - 0.35):
        for y in (-W + 0.35, W - 0.35):
            q += geom.disc(x, y, Z + 0.005, 0.17, M.tex, M.tile, 8)                                 # pockets
            if x != 0.0:
                q += CYL("brass", x, y, Z - 0.25, Z + 0.003, 0.24, 8, caps="")                      # corner caps
    for x in (-L + 0.5, L - 0.5):
        for y in (-W + 0.5, W - 0.5):
            q += LATHE("wood", [(0.22, 0.0), (0.16, 0.25), (0.12, 0.7), (0.2, 1.0), (0.14, Z - 0.7)], x, y, 6,
                       cap_top=False)
    q += SLAB("wood_light", (-2.2, -0.9, Z + 0.06), (1.6, -0.55, Z + 0.1), 0.06, 0.06)              # cues
    q += SLAB("wood_light", (-1.6, 0.9, Z + 0.06), (2.1, 0.6, Z + 0.1), 0.06, 0.06)
    balls = [((1.0, 0.0), "paper_white"), ((-1.2, 0.2), "neon_red"), ((-1.45, 0.05), "window_bright"),
             ((-1.45, 0.35), "fabric_blue")]
    for (x, y), m in balls:
        Mb = mat(m)
        s = geom.sphere(x, y, Z - 0.2 + 0.1, 0.1, Mb.tex, Mb.tile, 6, 3)
        q += GLOW(m, s) if "bright" in Mb.tex else s
    return _piece("pool_table", q, box_collision(-L, -W, 0, L, W, Z), (2 * L, 2 * W, Z),
                  ["furniture", "bar", "lounge", "game"])


@piece
def cue_rack() -> Piece:
    """Wall-mounted cue rack with four cues.  Origin floor centre against the wall (+Y)."""
    q = B("wood", -0.8, 0.0, 0.6, 0.8, 0.15, 0.8, faces="sewt")
    q += B("wood", -0.8, 0.0, 4.2, 0.8, 0.2, 4.4, faces="sewtb")
    for i in range(4):
        x = -0.55 + i * 0.37
        q += SLAB("wood_light", (x, 0.08, 0.7), (x, 0.12, 4.6), 0.05, 0.05)
    return _piece("cue_rack", q, [], (1.6, 0.2, 4.6), ["furniture", "bar", "wall"])


@piece
def upright_piano() -> Piece:
    """Upright piano (black lacquer): case, keybed with white and raised black
    keys, fallboard, music desk, pedals and a matching bench in front."""
    q: List[Quad] = []
    q += BB("metal_black", -2.4, -0.1, 0, 2.4, 0.9, 4.6, 0.08, shade=1.1)                  # case
    q += B("metal_black", -2.4, -0.9, 1.9, 2.4, -0.1, 2.3, faces="sewb", shade=1.1)         # keybed
    q += B("paper_white", -2.2, -0.85, 2.3, 2.2, -0.15, 2.36, faces="st", shade=1.15)       # white keys
    for i in range(36):
        if i % 7 in (2, 6):
            continue
        x = -2.15 + i * (4.3 / 36)
        q += B("metal_black", x, -0.5, 2.36, x + 0.06, -0.15, 2.46, faces="swet")           # black keys
    q += B("metal_black", -2.4, -0.9, 2.3, -2.2, -0.1, 2.6, faces="sewt", shade=1.1)        # cheek blocks
    q += B("metal_black", 2.2, -0.9, 2.3, 2.4, -0.1, 2.6, faces="sewt", shade=1.1)
    q += B("metal_black", -2.2, -0.2, 2.36, 2.2, -0.1, 3.4, faces="st", shade=1.05)         # fallboard / desk
    q += B("paper_white", -0.6, -0.2, 2.9, 0.6, -0.15, 3.6, faces="s", shade=1.1)           # sheet music
    for x in (-0.3, 0.0, 0.3):
        q += B("brass", x - 0.05, -0.4, 0.2, x + 0.05, -0.1, 0.28, faces="swet")            # pedals
    for x in (-2.3, 2.3):
        q += B("metal_black", x - 0.08, -1.0, 0, x + 0.08, -0.1, 1.9, faces="sewt", shade=1.1)  # legs
    # bench
    q += BB("metal_black", -1.3, -2.3, 1.3, 1.3, -1.5, 1.6, 0.06, shade=1.1)
    for x, y in ((-1.2, -2.2), (1.2, -2.2), (-1.2, -1.6), (1.2, -1.6)):
        q += B("metal_black", x - 0.06, y - 0.06, 0, x + 0.06, y + 0.06, 1.3, faces="nsew")
    coll = box_collision(-2.4, -1.0, 0, 2.4, 0.9, 4.6) + box_collision(-1.3, -2.3, 0, 1.3, -1.5, 1.6)
    return _piece("upright_piano", q, coll, (4.8, 3.2, 4.6), ["furniture", "lounge", "music"])


@piece
def tv_on_stand() -> Piece:
    """2008-era CRT-depth TV with a glowing screen on a low media cabinet."""
    q: List[Quad] = []
    q += BB("wood", -1.6, -0.6, 0.15, 1.6, 0.6, 1.5, 0.06)
    q += B("metal_black", -1.5, -0.62, 0.3, -0.05, -0.6, 1.35, faces="s", shade=0.8)       # glass doors
    q += B("metal_black", 0.05, -0.62, 0.3, 1.5, -0.6, 1.35, faces="s", shade=0.8)
    for x in (-1.45, 1.45):
        q += B("metal_black", x - 0.08, -0.5, 0, x + 0.08, 0.5, 0.15, faces="nsew")
    q += BB("metal_black", -1.3, -0.5, 1.5, 1.3, 0.3, 3.4, 0.1, shade=1.1)                  # TV body
    q += geom.prism(geom.rounded_rect(-0.8, 0.3, 0.8, 0.8, 0.15, 1), 1.6, 3.2, mat("metal_black").tex, 40.0, caps="t")
    G = mat("window_cool_bright")
    q += GLOW("window_cool_bright", box(-1.1, -0.52, 1.75, 1.1, -0.5, 3.2, G.tex, G.tile, faces="s"))
    q += B("cornice_chrome", -0.8, -0.53, 1.58, 0.8, -0.5, 1.68, faces="s")
    return _piece("tv_on_stand", q, box_collision(-1.6, -0.6, 0, 1.6, 0.8, 3.4), (3.2, 1.4, 3.4),
                  ["furniture", "apartment", "light"])


# --------------------------------------------------------------------------
# storage / office / shop
# --------------------------------------------------------------------------

@piece
def bookshelf_books() -> Piece:
    """Tall bookcase (3 x 0.9 x 6) with four shelves of varied books and a
    couple of leaning volumes.  Back against +Y."""
    q: List[Quad] = []
    q += B("wood", -1.5, -0.45, 0, -1.38, 0.45, 6.0, faces="nsewt")
    q += B("wood", 1.38, -0.45, 0, 1.5, 0.45, 6.0, faces="nsewt")
    q += B("wood", -1.55, -0.5, 6.0, 1.55, 0.5, 6.2, faces="nsewtb")
    q += B("wood", -1.38, 0.4, 0, 1.38, 0.45, 6.0, faces="s", shade=0.7)
    q += B("wood", -1.38, -0.45, 0, 1.38, 0.4, 0.35, faces="st")
    colours = ["vinyl_red", "wall_blue_panel", "fabric_green", "panel_shop", "wall_cream", "wall_brick_dark",
               "paper_white", "fabric_blue"]
    shelves = [0.35, 1.75, 3.15, 4.55]
    k = 0
    for si, z in enumerate(shelves):
        if si > 0:
            q += B("wood", -1.38, -0.45, z - 0.08, 1.38, 0.4, z, faces="stb")
        x = -1.33
        while x < 1.1:
            k += 1
            w = 0.12 + 0.06 * ((k * 7) % 4)
            h = 0.85 + 0.12 * ((k * 5) % 5)
            if (k * 3) % 11 == 0:       # gap
                x += 0.25
                continue
            if x + w > 1.33:
                break
            q += B(colours[(k * 5 + si) % len(colours)], x, -0.32, z, x + w, 0.35, z + h, faces="stw" if (k % 3) else "st",
                   shade=0.9 + 0.05 * (k % 3))
            x += w + 0.01
    coll = box_collision(-1.55, -0.5, 0, 1.55, 0.5, 6.2)
    return _piece("bookshelf_books", q, coll, (3.1, 1.0, 6.2), ["furniture", "storage", "apartment"])


@piece
def office_desk() -> Piece:
    """Executive desk: wood top with chamfered edge, drawer pedestal with
    chrome pulls, modesty panel, desk lamp, blotter and papers.  User side -Y
    is the front (chair goes at -Y)."""
    q: List[Quad] = []
    q += BB("wood", -2.0, -1.0, 1.75, 2.0, 1.0, 1.95, 0.05)
    q += B("wood", 0.6, -0.9, 0, 1.9, 0.9, 1.75, faces="nsewt")                         # pedestal
    for i, z in enumerate((0.15, 0.7, 1.2)):
        q += B("wood", 0.68, -0.95, z, 1.82, -0.9, z + 0.45, faces="sewt", shade=1.1)
        q += B("cornice_chrome", 1.1, -1.0, z + 0.25, 1.4, -0.95, z + 0.32, faces="sewt")
    q += B("wood", -1.9, -0.9, 0, -1.7, 0.9, 1.75, faces="nsew")                         # end panel
    q += B("wood", -1.7, 0.7, 0.5, 0.6, 0.8, 1.75, faces="ns")                            # modesty panel
    q += B("fabric_green", -0.9, -0.7, 1.95, 0.5, 0.2, 1.97, faces="t")                  # blotter
    q += B("paper_white", -0.5, -0.5, 1.97, 0.0, -0.1, 1.98, faces="t", shade=1.1)
    q += CYL("brass", -1.5, 0.5, 1.95, 2.0, 0.18, 6)                                     # lamp
    q += SLAB("brass", (-1.5, 0.5, 2.0), (-1.4, 0.3, 2.8), 0.04, 0.04)
    G = mat("window_bright")
    q += GLOW("window_bright", geom.frustum(-1.35, 0.25, 2.6, 2.85, 0.3, 0.15, G.tex, G.tile, 6, caps="t"))
    return _piece("office_desk", q, box_collision(-2.0, -1.0, 0, 2.0, 1.0, 1.95), (4.0, 2.0, 2.85),
                  ["furniture", "office", "light"])


@piece
def filing_cabinet() -> Piece:
    """Four-drawer steel filing cabinet with label holders and pulls."""
    q = BB("wall_concrete", -0.55, -0.7, 0, 0.55, 0.7, 4.2, 0.04)
    for i in range(4):
        z = 0.15 + i * 1.0
        q += B("wall_concrete", -0.5, -0.74, z, 0.5, -0.7, z + 0.9, faces="sewt", shade=1.1)
        q += B("cornice_chrome", -0.25, -0.8, z + 0.5, 0.25, -0.74, z + 0.6, faces="sewtb")
        q += B("paper_white", -0.15, -0.75, z + 0.68, 0.15, -0.74, z + 0.8, faces="s")
    return _piece("filing_cabinet", q, box_collision(-0.55, -0.8, 0, 0.55, 0.7, 4.2), (1.1, 1.5, 4.2),
                  ["furniture", "office", "storage"])


@piece
def display_case_glass() -> Piece:
    """Shop display counter (4 x 1.2): wood plinth, chrome frame, lit glass
    showcase with trinkets visible on two glowing shelves, glass top.
    Customer side -Y."""
    q: List[Quad] = []
    q += B("wood", -2.0, -0.6, 0, 2.0, 0.6, 0.9, faces="nsewt")
    G = mat("window_cool_bright")
    q += GLOW("window_cool_bright", box(-1.9, -0.5, 0.9, 1.9, 0.5, 2.3, G.tex, G.tile, faces="t"))   # glowing deck
    for x in (-2.0, 2.0):
        for y in (-0.6, 0.6):
            q += B("cornice_chrome", x - 0.05, y - 0.05, 0.9, x + 0.05, y + 0.05, 2.45, faces="nsew")
    q += B("cornice_chrome", -2.05, -0.65, 2.35, 2.05, 0.65, 2.45, faces="nsewt")          # top rim
    Gl = mat("window_cool_bright")
    glass = GLOW("window_cool_bright", box(-1.95, -0.58, 1.6, 1.95, -0.55, 2.35, Gl.tex, Gl.tile, faces="s"))
    for g in glass:
        g.shade = 0.55
    q += glass
    # trinkets on the deck (watches, rings boxes, a radio)
    items = [(-1.5, "vinyl_red"), (-0.9, "brass"), (-0.3, "wall_blue_panel"), (0.4, "brass"), (1.1, "vinyl_red"),
             (1.6, "cornice_chrome")]
    for x, m in items:
        q += B(m, x - 0.15, -0.15, 2.3, x + 0.15, 0.15, 2.5, faces="nsewt")
    q += B("wall_brick_dark", -2.0, -0.6, 0, 2.0, 0.6, 0.12, faces="sew", shade=0.7)
    return _piece("display_case_glass", q, box_collision(-2.05, -0.65, 0, 2.05, 0.65, 2.5), (4.1, 1.3, 2.5),
                  ["furniture", "shop", "counter", "light"])


@piece
def cash_register() -> Piece:
    """Brass-trimmed cash register with key bank, display hood and cash
    drawer.  Origin at its base: place on a counter top (z = counter height)."""
    q: List[Quad] = []
    q += BB("metal_black", -0.6, -0.5, 0.0, 0.6, 0.5, 0.35, 0.04, shade=1.2)            # drawer
    q += B("brass", -0.2, -0.53, 0.12, 0.2, -0.5, 0.2, faces="sewt")
    q += geom.prism([(-0.55, -0.45), (0.55, -0.45), (0.55, 0.35), (-0.55, 0.35)], 0.35, 0.5,
                    mat("metal_black").tex, 40.0, caps="")
    # sloped key bank
    M = mat("brass")
    q.append(geom.poly([(-0.55, -0.45, 0.5), (0.55, -0.45, 0.5), (0.55, 0.1, 0.85), (-0.55, 0.1, 0.85)], M.tex, M.tile))
    for i in range(4):
        for j in range(3):
            x, y = -0.38 + i * 0.25, -0.33 + j * 0.16
            z = 0.5 + (y + 0.45) / 0.55 * 0.35
            q += B("paper_white", x - 0.05, y - 0.05, z, x + 0.05, y + 0.05, z + 0.05, faces="st")
    q += BB("metal_black", -0.5, 0.1, 0.5, 0.5, 0.45, 1.05, 0.04, shade=1.2)
    G = mat("window_bright")
    q += GLOW("window_bright", box(-0.35, 0.18, 1.05, 0.35, 0.38, 1.3, G.tex, G.tile, faces="nsewt"))
    return _piece("cash_register", q, [], (1.2, 1.0, 1.3), ["prop", "shop"])


# --------------------------------------------------------------------------
# lights, plants, decor
# --------------------------------------------------------------------------

@piece
def potted_plant() -> Piece:
    """Lathed terracotta-style pot with a fan of double-sided tropical leaves."""
    q = LATHE("panel_shop", [(0.35, 0.0), (0.5, 0.15), (0.6, 1.1), (0.68, 1.2), (0.62, 1.25)], segs=8, cap_top=False)
    q += geom.disc(0, 0, 1.15, 0.58, mat("soil").tex, 1.0, 8)
    G = mat("garden")
    leaves: List[Quad] = []
    for i in range(7):
        a = math.radians(i * 360 / 7 + 15)
        lift = 1.8 + 0.5 * ((i * 3) % 4) / 3
        reach = 1.1 + 0.25 * (i % 3)
        ca, sa = math.cos(a), math.sin(a)
        px, py = -sa * 0.25, ca * 0.25            # perpendicular half-width
        base = (0.0, 0.0, 1.15)
        mid = (ca * reach * 0.55, sa * reach * 0.55, 1.15 + lift)
        tip = (ca * reach, sa * reach, 1.15 + lift * 0.7)
        leaves.append(Quad([base, (mid[0] + px, mid[1] + py, mid[2]), tip, (mid[0] - px, mid[1] - py, mid[2])],
                           [(0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5)], G.tex))
    q += geom.double_sided(leaves)
    q += CYL("wood", 0, 0, 1.15, 2.0, 0.06, 5, caps="")
    return _piece("potted_plant", q, box_collision(-0.6, -0.6, 0, 0.6, 0.6, 1.25), (2.6, 2.6, 3.4),
                  ["prop", "plant"])


@piece
def floor_lamp_shade() -> Piece:
    """Standard lamp: lathed weighted base, slim pole, glowing fabric shade."""
    q = LATHE("brass", [(0.45, 0.0), (0.42, 0.08), (0.12, 0.2), (0.06, 0.3)], segs=8, cap_top=False)
    q += CYL("brass", 0, 0, 0.3, 4.3, 0.04, 5, caps="")
    G = mat("window_bright")
    q += GLOW("window_bright", geom.frustum(0, 0, 4.1, 5.0, 0.65, 0.4, G.tex, G.tile, 10, caps="t"))
    return _piece("floor_lamp_shade", q, box_collision(-0.45, -0.45, 0, 0.45, 0.45, 5.0), (1.3, 1.3, 5.0),
                  ["furniture", "light"])


@piece
def table_lamp() -> Piece:
    """Ginger-jar table lamp; origin at its base (place on a table top)."""
    q = LATHE("wall_blue_panel", [(0.15, 0.0), (0.28, 0.15), (0.32, 0.45), (0.15, 0.75), (0.06, 0.85)], segs=8,
              cap_top=False)
    q += CYL("brass", 0, 0, 0.85, 1.1, 0.025, 4, caps="")
    G = mat("window_bright")
    q += GLOW("window_bright", geom.frustum(0, 0, 1.0, 1.55, 0.42, 0.25, G.tex, G.tile, 8, caps="t"))
    return _piece("table_lamp", q, [], (0.84, 0.84, 1.55), ["prop", "light"])


@piece
def rug_4x6() -> Piece:
    """Rectangular rug: patterned field, contrasting border band and fringe.
    Floor-hugging (z 0.02..0.04), no collision."""
    q: List[Quad] = []
    F = mat("fabric_red"); Bd = mat("fabric_blue"); P = mat("paper_white")
    hx, hy, b = 3.0, 2.0, 0.35
    z = 0.03
    # border ring as four strips + field (non-overlapping, so no z-fight)
    q.append(geom.poly([(-hx, -hy, z), (hx, -hy, z), (hx, -hy + b, z), (-hx, -hy + b, z)], Bd.tex, Bd.tile))
    q.append(geom.poly([(-hx, hy - b, z), (hx, hy - b, z), (hx, hy, z), (-hx, hy, z)], Bd.tex, Bd.tile))
    q.append(geom.poly([(-hx, -hy + b, z), (-hx + b, -hy + b, z), (-hx + b, hy - b, z), (-hx, hy - b, z)], Bd.tex, Bd.tile))
    q.append(geom.poly([(hx - b, -hy + b, z), (hx, -hy + b, z), (hx, hy - b, z), (hx - b, hy - b, z)], Bd.tex, Bd.tile))
    q.append(geom.poly([(-hx + b, -hy + b, z), (hx - b, -hy + b, z), (hx - b, hy - b, z), (-hx + b, hy - b, z)], F.tex, F.tile))
    # inner medallion (diamond) slightly raised
    q.append(geom.poly([(0, -1.0, z + 0.004), (1.4, 0, z + 0.004), (0, 1.0, z + 0.004), (-1.4, 0, z + 0.004)], Bd.tex, Bd.tile))
    for x in (-hx, hx):                   # fringe: thin sloped strip off each short end
        e = x + (0.2 if x > 0 else -0.2)
        q.append(geom.poly([(x, -hy, z), (e, -hy, 0.01), (e, hy, 0.01), (x, hy, z)], P.tex, P.tile))
    for qq in q:          # make sure everything faces up
        if qq.normal[2] < 0:
            qq.pts = qq.pts[::-1]; qq.uvs = qq.uvs[::-1]; qq.normal = (0.0, 0.0, 1.0)
    q.append(geom.poly([(-hx, -hy, 0.0), (hx, -hy, 0.0), (hx, -hy, z), (-hx, -hy, z)], Bd.tex, Bd.tile, 0.8))
    q.append(geom.poly([(hx, hy, 0.0), (-hx, hy, 0.0), (-hx, hy, z), (hx, hy, z)], Bd.tex, Bd.tile, 0.8))
    return _piece("rug_4x6", q, [], (6.4, 4.0, 0.04), ["prop", "floor", "lounge"])


@piece
def ceiling_fan() -> Piece:
    """Ceiling fan with lathed motor housing, four wood blades and a glass
    light bowl.  Origin at the ceiling plane (place z = room height)."""
    q = LATHE("brass", [(0.25, -0.05), (0.2, 0.0)], segs=8, cap_top=False)
    q += CYL("brass", 0, 0, -0.8, -0.05, 0.05, 5, caps="")
    q += LATHE("brass", [(0.0, -1.25), (0.35, -1.2), (0.42, -1.0), (0.3, -0.82), (0.06, -0.78)], segs=10, cap_top=False)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        ca, sa = math.cos(a), math.sin(a)
        p0 = (ca * 0.4, sa * 0.4, -1.05)
        p1 = (ca * 2.4, sa * 2.4, -1.0)
        q += SLAB("wood", p0, p1, 0.5, 0.04)
        q += SLAB("brass", (ca * 0.25, sa * 0.25, -1.08), (ca * 0.7, sa * 0.7, -1.06), 0.12, 0.04)
    G = mat("window_bright")
    q += GLOW("window_bright", geom.sphere(0, 0, -1.3, 0.3, G.tex, G.tile, 8, 3, lower=True, z_scale=0.7)[:24])
    return _piece("ceiling_fan", q, [], (4.8, 4.8, 1.55), ["light", "ceiling", "lounge"])


def _art(name: str, w: float, h: float, art: str) -> Piece:
    """Picture frame with a stepped moulding and mat; hangs flat on a wall.
    Origin at floor level under the frame centre, back at y=0 (wall plane),
    picture centre at z = 4.0 (place with z offset to move)."""
    zc = 3.6
    q: List[Quad] = []
    fw = 0.18
    x0, x1, z0, z1 = -w / 2, w / 2, zc - h / 2, zc + h / 2
    for (a0, a1, b0, b1) in ((x0 - fw, x1 + fw, z0 - fw, z0), (x0 - fw, x1 + fw, z1, z1 + fw),
                             (x0 - fw, x0, z0, z1), (x1, x1 + fw, z0, z1)):
        q += B("brass", a0, -0.12, b0, a1, 0.0, b1, faces="sewtb")
    q += B("paper_white", x0, -0.06, z0, x1, -0.03, z1, faces="s", shade=1.05)        # mat
    A = mat(art)
    pic = box(x0 + 0.2, -0.07, z0 + 0.2, x1 - 0.2, -0.06, z1 - 0.2, A.tex, A.tile, faces="s")
    pic[0].uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]                                       # whole texture once
    q += pic
    return _piece(name, q, [], (w + 2 * fw, 0.12, z1 + fw), ["decor", "wall", "art"])


@piece
def wall_art_city() -> Piece:
    return _art("wall_art_city", 3.0, 2.0, "art_city")


@piece
def wall_art_palms() -> Piece:
    return _art("wall_art_palms", 2.0, 2.6, "art_palms")


# --------------------------------------------------------------------------
# ceiling fixtures (also used by interior_builder for visible bake lights)
# --------------------------------------------------------------------------

@piece
def pendant_lamp() -> Piece:
    """Pendant: ceiling rose, rod, lathed metal dome shade with a glowing
    diffuser underneath.  Origin at the ceiling plane; hangs 1.6 down."""
    q = LATHE("brass", [(0.3, -0.1), (0.3, -0.04), (0.2, 0.0)], segs=8, cap_top=False)
    q += CYL("metal_black", 0, 0, -1.0, -0.1, 0.03, 4, caps="")
    q += LATHE("metal_black", [(0.85, -1.6), (0.7, -1.3), (0.35, -1.08), (0.1, -1.0)], segs=8, cap_top=True, shade=1.1)
    G = mat("window_bright")
    q += GLOW("window_bright", geom.disc(0, 0, -1.55, 0.78, G.tex, G.tile, 8, up=False))
    return _piece("pendant_lamp", q, [], (1.7, 1.7, 1.6), ["light", "ceiling"])


@piece
def dome_light() -> Piece:
    """Flush ceiling dome: brass ring and a glowing lathed bowl.  Origin at
    the ceiling plane."""
    q = LATHE("brass", [(0.75, -0.12), (0.8, -0.04), (0.7, 0.0)], segs=10, cap_top=False)
    G = mat("window_bright")
    bowl = geom.lathe([(0.7, -0.12), (0.55, -0.3), (0.28, -0.42), (0.0, -0.45)], G.tex, G.tile, 0, 0, 10, False, False)
    q += GLOW("window_bright", bowl)
    return _piece("dome_light", q, [], (1.6, 1.6, 0.45), ["light", "ceiling"])


@piece
def troffer_2x4() -> Piece:
    """Recessed fluorescent troffer (utility rooms): steel frame, cool
    diffuser and a centre louvre.  Origin at the ceiling plane."""
    G = mat("window_cool_bright")
    q = GLOW("window_cool_bright", box(-1.9, -0.9, -0.1, 1.9, 0.9, -0.02, G.tex, G.tile, faces="b"))
    for (x0, y0, x1, y1) in ((-2, -1, 2, -0.9), (-2, 0.9, 2, 1), (-2, -0.9, -1.9, 0.9), (1.9, -0.9, 2, 0.9)):
        q += B("cornice_chrome", x0, y0, -0.14, x1, y1, 0.0, faces="nsewb")
    q += B("cornice_chrome", -1.9, -0.04, -0.14, 1.9, 0.04, -0.02, faces="nsb")
    return _piece("troffer_2x4", q, [], (4, 2, 0.14), ["light", "ceiling", "utility"])


_LOUNGE_PIECES = [
    # new detailed pieces
    "sofa_3seat", "sofa_red_3seat", "armchair", "coffee_table", "office_chair", "bar_stool_round", "bar_back_shelf",
    "pool_table", "cue_rack", "upright_piano", "tv_on_stand", "bookshelf_books", "office_desk", "filing_cabinet",
    "display_case_glass", "cash_register", "potted_plant", "floor_lamp_shade", "table_lamp", "rug_4x6",
    "ceiling_fan", "wall_art_city", "wall_art_palms", "pendant_lamp", "dome_light", "troffer_2x4",
    # shared architecture so a lounge-kit plan is self-contained (doors / frames / signs)
    "doorframe_2p4x5", "door_leaf_2p4x5", "door_leaf_double_4x5", "sign_neon_4x1", "bar_counter_8x1p2",
    "planter_2x2", "ceiling_light_2x2",
]

kits.KIT_FAMILIES["kit_lawford_lounge"] = {
    "description": "Lawford lounge/apartment/shop kit: upholstered seating, bar back with lathed bottles, pool "
                   "table, upright piano, bookcase, office set, CRT TV, shop vitrine and register, plants, lamps, "
                   "rug, ceiling fan, framed art and ceiling fixtures. Smooth-shaded geom primitives over "
                   "canonical/derived Lawford textures (no new textures).",
    "pieces": sorted(_LOUNGE_PIECES),
    "default_room_style": {
        "wall": "wall_cream", "skirting": "wall_trim", "cornice": "cornice_white",
        "floor": "floor_carpet_blue", "ceiling": "wall_light",
    },
}
