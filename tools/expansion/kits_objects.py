"""kit_world_objects — interactive street objects (loot containers, minigame
triggers, signs, mailboxes, advert boards) placed by
``tools/expansion/place_world_objects.py``.

Extension module for :mod:`kits` (imported from the hook at the bottom of
``kits.py``): registers pieces with ``kits.piece`` and the family in
``kits.KIT_FAMILIES`` with ``"models_dir": "outdoor"`` so ``kit_builder.py``
writes ``data/models/world/outdoor/kit_world_objects/``.

Conventions (kits.py): Z-up, 1 unit ~ 0.45 m (avatar 4.0 tall), origin at
floor centre, front faces -Y at heading 0.  Every piece carries a box
collision: the client's ``ParticleMixin`` sizes the "interactive" sparkle
from the first CollisionNode, and the picker prefers collision solids, so a
clickable object needs one even when it is small.  The clickable part of
every trigger sits below z = 5 (``actionClickDistance`` 6 is measured from
the player's feet to the hit point).

Every surface is a canonical ``.txo`` or a ``texture_variants.py`` derivative
already used by the street / interior kits (no new textures).
"""

from __future__ import annotations

import math
from typing import List

import kits
from kits import Piece, piece
from geom import bevel_box, cylinder, double_sided, lathe
from sm_common import CollisionPoly, Quad, box, box_collision

KIT = "kit_world_objects"


def T(m: str):
    M = kits.MATERIALS[m]
    return M.tex, M.tile


def _B(m: str, x0, y0, z0, x1, y1, z1, faces="nsewt", shade=1.0) -> List[Quad]:
    t, tl = T(m)
    return box(x0, y0, z0, x1, y1, z1, t, tl, faces=faces, shade=shade)


def _bev(m: str, x0, y0, z0, x1, y1, z1, bevel=0.08, shade=1.0, top_m=None) -> List[Quad]:
    t, tl = T(m)
    return bevel_box(x0, y0, z0, x1, y1, z1, t, tl, bevel, top_tex=T(top_m)[0] if top_m else None, shade=shade)


def _cyl(m: str, cx, cy, z0, z1, r, segs=10, caps="t", shade=1.0) -> List[Quad]:
    t, tl = T(m)
    return cylinder(cx, cy, z0, z1, r, t, tl, segs, caps, shade)


def _flat(quads: List[Quad], uv=(0.5, 0.5)) -> List[Quad]:
    for q in quads:
        q.uvs = [uv] * len(q.uvs)
    return quads


def _mats(quads: List[Quad]) -> List[str]:
    rev = {}
    for k, M in kits.MATERIALS.items():
        rev.setdefault(M.tex, k)
    return sorted({rev[q.tex] for q in quads if q.tex in rev})


def _P(name, quads, coll, size, tags) -> Piece:
    return Piece(name, quads, coll, size, kits._sources(*_mats(quads)), tags)


# --------------------------------------------------------------------------
# loot containers
# --------------------------------------------------------------------------

@piece
def dumpster() -> Piece:
    """Green steel trade-waste dumpster: tapered body, ribbed sides, two black
    lids, side lift pockets and castors."""
    m = "st_paint_green"
    q = _bev(m, -2.0, -1.0, 0.35, 2.0, 1.1, 2.4, bevel=0.06)
    q += _B("st_metal", -2.05, -1.05, 2.3, 2.05, 1.15, 2.42, faces="nsewt")                   # rim
    for x0 in (-2.0, 0.02):                                                                  # lids, slightly open slope
        q += _B("st_metal", x0, -1.0, 2.42, x0 + 1.98, 1.1, 2.55, faces="nsewt", shade=0.8)
    for x in (-1.3, -0.4, 0.5, 1.4):                                                         # front ribs
        q += _B(m, x - 0.08, -1.08, 0.5, x + 0.08, -1.0, 2.25, faces="sew", shade=0.85)
    for x in (-2.12, 2.0):                                                                   # lift pockets
        q += _B("st_steel", x, -0.6, 1.3, x + 0.12, 0.6, 1.7, faces="nsewt")
    for x in (-1.7, 1.7):
        for y in (-0.7, 0.8):
            q += _cyl("st_metal", x, y, 0.0, 0.35, 0.18, segs=6)
    q += _B("st_paint_cream", -0.6, -1.09, 1.5, 0.6, -1.08, 1.95, faces="s")                 # stencil plate
    return _P("dumpster", q, box_collision(-2.1, -1.05, 0, 2.1, 1.15, 2.5), (4.3, 2.3, 2.55),
              ["prop", "outdoor", "container", "placement:alley", "placement:parking"])


def _crate(x0, y0, z0, s, m="wood") -> List[Quad]:
    x1, y1, z1 = x0 + s, y0 + s, z0 + s
    q = _B(m, x0, y0, z0, x1, y1, z1, faces="nsewt")
    b = 0.09
    for (fx, fy, face) in ((0, -1, "s"), (0, 1, "n"), (-1, 0, "w"), (1, 0, "e")):
        # frame battens on each side
        if face in "sn":
            y = y0 - 0.02 if face == "s" else y1
            q += _B(m, x0, y, z0, x1, y + 0.02, z0 + b, faces=face, shade=0.75)
            q += _B(m, x0, y, z1 - b, x1, y + 0.02, z1, faces=face, shade=0.75)
            q += _B(m, x0, y, z0, x0 + b, y + 0.02, z1, faces=face, shade=0.75)
            q += _B(m, x1 - b, y, z0, x1, y + 0.02, z1, faces=face, shade=0.75)
        else:
            x = x0 - 0.02 if face == "w" else x1
            q += _B(m, x, y0, z0, x + 0.02, y1, z0 + b, faces=face, shade=0.75)
            q += _B(m, x, y0, z1 - b, x + 0.02, y1, z1, faces=face, shade=0.75)
    return q


@piece
def crate_stack() -> Piece:
    """Three wooden shipping crates: two side by side, one stacked."""
    q = _crate(-1.6, -0.75, 0.0, 1.5) + _crate(0.05, -0.7, 0.0, 1.4) + _crate(-1.2, -0.6, 1.5, 1.2)
    return _P("crate_stack", q, box_collision(-1.62, -0.77, 0, 1.47, 0.77, 2.7), (3.1, 1.55, 2.7),
              ["prop", "outdoor", "container", "placement:alley", "placement:dock"])


@piece
def barrel_pair() -> Piece:
    """Two steel oil drums (blue and red) with rolled hoops and lids."""
    q: List[Quad] = []
    for cx, m in ((-0.6, "st_paint_blue"), (0.6, "st_paint_red")):
        t, tl = T(m)
        q += lathe([(0.5, 0.0), (0.55, 0.05), (0.55, 2.0), (0.5, 2.05)], t, tl, cx, 0.0, 12, True, False)
        for z in (0.65, 1.35):
            q += lathe([(0.55, z - 0.05), (0.59, z), (0.55, z + 0.05)], t, tl, cx, 0.0, 12, False, False, 0.8)
        q += _cyl("st_metal", cx + 0.25, 0.1, 2.05, 2.12, 0.07, segs=6)                    # bung
    return _P("barrel_pair", q, box_collision(-1.17, -0.6, 0, 1.17, 0.6, 2.1), (2.35, 1.2, 2.12),
              ["prop", "outdoor", "container", "placement:alley", "placement:dock"])


@piece
def locker_bank() -> Piece:
    """Three grey steel lockers with vents, handles and number plates."""
    q: List[Quad] = []
    for i in range(3):
        x0 = -1.5 + i * 1.0
        q += _bev("st_steel", x0 + 0.02, -0.45, 0.2, x0 + 0.98, 0.45, 4.6, bevel=0.03)
        for z in (3.9, 4.05, 4.2):
            q += _B("st_metal", x0 + 0.25, -0.47, z, x0 + 0.75, -0.45, z + 0.06, faces="s")
        q += _B("st_chrome", x0 + 0.78, -0.52, 2.2, x0 + 0.86, -0.45, 2.7, faces="nsewt")
        q += _B("st_paint_cream", x0 + 0.35, -0.46, 3.5, x0 + 0.65, -0.45, 3.65, faces="s")
    q += _B("st_metal", -1.5, -0.45, 0.0, 1.5, 0.45, 0.2, faces="nsewt")
    return _P("locker_bank", q, box_collision(-1.5, -0.5, 0, 1.5, 0.45, 4.6), (3.0, 0.95, 4.6),
              ["prop", "indoor", "outdoor", "container", "placement:wall"])


# --------------------------------------------------------------------------
# minigame triggers
# --------------------------------------------------------------------------

@piece
def utility_cabinet() -> Piece:
    """Roadside electrical distribution cabinet (ElectricityMinigame): grey
    double-door box on a plinth, louvres, hazard plate, lit status lamp."""
    q = _B("st_concrete", -0.95, -0.55, 0.0, 0.95, 0.55, 0.3, faces="nsewt")
    q += _bev("st_steel", -0.85, -0.45, 0.3, 0.85, 0.45, 2.7, bevel=0.05)
    q += _B("st_steel", -0.92, -0.52, 2.7, 0.92, 0.52, 2.82, faces="nsewt", shade=0.85)    # drip cap
    q += _B("st_metal", -0.01, -0.47, 0.45, 0.01, -0.45, 2.55, faces="s")                   # door split
    for x in (-0.45, 0.45):
        for k in range(4):
            z = 1.9 + k * 0.12
            q += _B("st_metal", x - 0.25, -0.47, z, x + 0.25, -0.45, z + 0.05, faces="s")
    q += _B("st_paint_yellow", -0.6, -0.47, 1.2, -0.25, -0.46, 1.55, faces="s")             # hazard plate
    q += _B("st_metal", -0.5, -0.48, 1.3, -0.35, -0.47, 1.45, faces="s")
    q += _B("st_chrome", 0.1, -0.52, 1.25, 0.16, -0.45, 1.6, faces="nsewt")                 # handle
    q += _flat(_B("st_lens_green", 0.55, -0.48, 2.45, 0.7, -0.46, 2.6, faces="s"))
    return _P("utility_cabinet", q, box_collision(-0.95, -0.55, 0, 0.95, 0.55, 2.8), (1.9, 1.1, 2.82),
              ["prop", "outdoor", "trigger", "minigame:electricity", "placement:curb", "placement:sidewalk"])


@piece
def transformer_box() -> Piece:
    """Pad-mounted transformer (ElectricityMinigame): green box with cooling
    fins, warning sign and a cable conduit into the ground."""
    m = "st_paint_green"
    q = _B("st_concrete", -1.6, -1.1, 0.0, 1.6, 1.1, 0.25, faces="nsewt")
    q += _bev(m, -1.4, -0.9, 0.25, 1.4, 0.9, 2.6, bevel=0.06)
    for x in (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0):                                             # fins (sides)
        q += _B(m, x - 0.05, 0.9, 0.5, x + 0.05, 1.05, 2.3, faces="new", shade=0.8)
    for y in (-0.5, 0.0, 0.5):
        for x, f in ((-1.55, "w"), (1.4, "e")):
            q += _B(m, x, y - 0.05, 0.5, x + 0.15, y + 0.05, 2.3, faces=f + "ns", shade=0.8)
    q += _B("st_paint_yellow", -0.4, -0.92, 1.6, 0.4, -0.9, 2.1, faces="s")
    q += _B("st_metal", -0.3, -0.93, 1.7, 0.3, -0.92, 1.8, faces="s")
    q += _B("st_chrome", 0.8, -0.97, 1.0, 0.9, -0.9, 1.5, faces="nsewt")
    q += _cyl("st_metal", 1.2, -0.6, 0.25, 0.9, 0.12, segs=6)
    return _P("transformer_box", q, box_collision(-1.6, -1.1, 0, 1.6, 1.1, 2.65), (3.2, 2.2, 2.65),
              ["prop", "outdoor", "trigger", "minigame:electricity", "placement:alley", "placement:park"])


@piece
def cctv_post() -> Piece:
    """Security camera mast (SecurityHacker): steel pole, junction box at
    hand height (the clickable part), bracket arm and camera housing with a
    red tally light."""
    q = _cyl("st_steel", 0.0, 0.0, 0.0, 7.2, 0.13, segs=8)
    q += _cyl("st_concrete", 0.0, 0.0, 0.0, 0.3, 0.35, segs=8)
    q += _bev("st_steel", -0.35, -0.42, 1.4, 0.35, -0.12, 2.5, bevel=0.03)                 # junction box
    q += _B("st_paint_yellow", -0.22, -0.43, 2.1, 0.22, -0.42, 2.35, faces="s")
    q += _flat(_B("st_lens_green", 0.12, -0.43, 1.6, 0.24, -0.42, 1.72, faces="s"))
    q += _B("st_steel", -0.06, -1.1, 6.9, 0.06, 0.0, 7.02, faces="nsewtb")                   # arm
    q += _bev("st_paint_cream", -0.22, -1.75, 6.45, 0.22, -0.85, 6.9, bevel=0.04)           # housing
    q += _B("st_paint_cream", -0.28, -1.85, 6.9, 0.28, -0.8, 6.95, faces="nsewt")           # sun hood
    q += _flat(_B("st_glass", -0.14, -1.77, 6.52, 0.14, -1.75, 6.8, faces="s"))
    q += _flat(_B("st_lens_red", 0.12, -1.2, 6.92, 0.2, -1.12, 6.96, faces="nsewt"))
    return _P("cctv_post", q, box_collision(-0.36, -0.44, 0, 0.36, 0.36, 7.0), (0.72, 1.9, 7.2),
              ["prop", "outdoor", "trigger", "minigame:securityhacker", "placement:curb", "placement:sidewalk"])


@piece
def info_terminal() -> Piece:
    """City information terminal (InterfaceHacker): slim pylon with a lit
    map screen, keypad shelf and a glowing header."""
    q = _B("st_concrete", -0.8, -0.5, 0.0, 0.8, 0.5, 0.2, faces="nsewt")
    q += _bev("st_paint_blue", -0.7, -0.35, 0.2, 0.7, 0.35, 4.2, bevel=0.06)
    q += _flat(_B("st_screen", -0.55, -0.37, 2.4, 0.55, -0.35, 3.7, faces="s"), (0.5, 0.6))
    q += _flat(_B("st_screen", -0.55, 0.35, 2.4, 0.55, 0.37, 3.7, faces="n"), (0.5, 0.6))
    q += _B("st_steel", -0.6, -0.75, 1.95, 0.6, -0.35, 2.05, faces="nsewt")                  # keypad shelf
    q += _B("st_chrome", -0.35, -0.7, 2.05, 0.35, -0.45, 2.08, faces="t")
    q += _flat(_B("st_neon_cyan", -0.7, -0.36, 3.95, 0.7, 0.36, 4.1, faces="nsew"))
    q += _B("st_paint_blue", -0.75, -0.4, 4.2, 0.75, 0.4, 4.35, faces="nsewt", shade=0.8)
    return _P("info_terminal", q, box_collision(-0.72, -0.76, 0, 0.72, 0.37, 4.3), (1.6, 1.0, 4.35),
              ["prop", "outdoor", "trigger", "minigame:interfacehacker", "placement:sidewalk", "placement:plaza"])


# --------------------------------------------------------------------------
# signs / adverts
# --------------------------------------------------------------------------

@piece
def street_sign() -> Piece:
    """District street sign: steel pole with two crossed green name blades
    and a finial (Sign entity; the tooltip carries the district name)."""
    q = _cyl("st_steel", 0.0, 0.0, 0.0, 6.4, 0.09, segs=8)
    q += _cyl("st_metal", 0.0, 0.0, 0.0, 0.25, 0.2, segs=8)
    q += _B("st_paint_green", -1.6, -0.04, 5.6, 1.6, 0.04, 6.05, faces="nsewtb")
    q += _B("st_paint_cream", -1.45, -0.05, 5.7, 1.45, -0.04, 5.95, faces="s")
    q += _B("st_paint_cream", -1.45, 0.04, 5.7, 1.45, 0.05, 5.95, faces="n")
    q += _B("st_paint_green", -0.04, -1.4, 6.1, 0.04, 1.4, 6.5, faces="nsewtb")
    q += _B("st_paint_cream", -0.05, -1.25, 6.18, -0.04, 1.25, 6.42, faces="w")
    q += _B("st_paint_cream", 0.04, -1.25, 6.18, 0.05, 1.25, 6.42, faces="e")
    q += _cyl("st_chrome", 0.0, 0.0, 6.5, 6.7, 0.12, segs=8)
    # a low collar so the pole (not only the blades) is easy to hover
    return _P("street_sign", q, box_collision(-0.2, -0.2, 0, 0.2, 0.2, 6.5), (3.2, 2.8, 6.7),
              ["prop", "outdoor", "sign", "placement:curb", "placement:intersection"])


@piece
def poster_board() -> Piece:
    """Free-standing double-sided advert board (Advertisment entity).  The
    client textures the whole model with the advert image, so every face
    maps the full 0..1 image and the frame faces sample its border."""
    tex = T("st_billboard")[0]      # canonical-derived 'Palmview Pictures' art; the client overrides it
    W, Z0, Z1, D = 2.6, 1.2, 5.2, 0.12
    q: List[Quad] = []
    q.append(Quad([(-W, -D, Z0), (W, -D, Z0), (W, -D, Z1), (-W, -D, Z1)], [(0, 0), (1, 0), (1, 1), (0, 1)], tex))
    q.append(Quad([(W, D, Z0), (-W, D, Z0), (-W, D, Z1), (W, D, Z1)], [(0, 0), (1, 0), (1, 1), (0, 1)], tex))
    for x0, x1 in ((-W - 0.15, -W), (W, W + 0.15)):                                          # legs/posts
        for qq in box(x0, -D - 0.05, 0.0, x1, D + 0.05, Z1 + 0.1, tex, 1.0, faces="nsewt"):
            qq.uvs = [(0.02, 0.02)] * len(qq.uvs)
            q.append(qq)
    for qq in box(-W, -D, Z1, W, D, Z1 + 0.1, tex, 1.0, faces="nst") + box(-W, -D, Z0 - 0.1, W, D, Z0, tex, 1.0, faces="nsb"):
        qq.uvs = [(0.02, 0.02)] * len(qq.uvs)
        q.append(qq)
    coll = [CollisionPoly([(-W, -D, 0), (W, -D, 0), (W, -D, Z1), (-W, -D, Z1)]),
            CollisionPoly([(W, D, 0), (-W, D, 0), (-W, D, Z1), (W, D, Z1)])]
    return Piece("poster_board", q, coll, (2 * W + 0.3, 2 * D + 0.1, Z1 + 0.1),
                 kits._sources("st_billboard"),
                 ["prop", "outdoor", "advert", "placement:plaza", "placement:sidewalk"])


# --------------------------------------------------------------------------
# hitboxes: collision-only twins of props that are *baked* into hub / interior
# shards (street furniture, casino tables, safes ...).  A Container /
# MiniGameTrigger entity using one sits exactly on the baked prop: the client
# picks the collision solids (cursor, tooltip, click) and sizes the
# interactive sparkle from them, without a second visible copy z-fighting
# with the baked one.
# --------------------------------------------------------------------------

HITBOX_SOURCES = ["trash_can", "newspaper_boxes_3", "mailbox_blue", "phone_booth", "atm_kiosk",
                  "slot_machine_1x1x4", "card_table_4x2p4", "roulette_table_6x2p6", "strongbox_1x1",
                  "cash_register", "vending_machine_2x1p2x5", "jukebox_1p6x1x4", "office_desk", "filing_cabinet",
                  "wardrobe_2x1x5", "luggage_rack_1x2", "fridge_2x1x5", "display_case_glass", "ice_machine_2x1x4",
                  "bookshelf_books", "shelf_unit_3x1x5", "tv_on_stand", "pool_table", "cashier_cage_4x1p2"]


def _hitbox(src: str) -> Piece:
    p = kits.make(src)
    pts = [v for q in p.quads for v in q.pts]
    pad = 0.06
    x0, x1 = min(v[0] for v in pts) - pad, max(v[0] for v in pts) + pad
    y0, y1 = min(v[1] for v in pts) - pad, max(v[1] for v in pts) + pad
    z0, z1 = max(0.0, min(v[2] for v in pts)), max(v[2] for v in pts) + pad
    coll = box_collision(x0, y0, z0, x1, y1, z1)
    coll.append(CollisionPoly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]))     # lid (top-down picks)
    return Piece(f"hit_{src}", [], coll, (x1 - x0, y1 - y0, z1 - z0), [f"collision twin of {src}"],
                 ["hitbox", "overlay"])


def _register_hitbox(src: str) -> None:
    def fn() -> Piece:
        return _hitbox(src)
    fn.__name__ = f"hit_{src}"
    piece(fn)


for _src in HITBOX_SOURCES:
    _register_hitbox(_src)


OBJECT_PIECES = ["dumpster", "crate_stack", "barrel_pair", "locker_bank", "utility_cabinet", "transformer_box",
                 "cctv_post", "info_terminal", "street_sign", "poster_board"]

kits.KIT_FAMILIES[KIT] = {
    "description": "Interactive world objects: loot containers (dumpster, crates, drums, lockers), minigame "
                   "trigger props (utility cabinet / transformer = electricity, CCTV mast = security hacker, "
                   "info terminal = interface hacker), district street signs and advert boards. Canonical tiles "
                   "and texture_variants.py derivatives only.",
    "pieces": sorted(OBJECT_PIECES) + [f"hit_{n}" for n in HITBOX_SOURCES],
    "models_dir": "outdoor",
    "default_room_style": {},
}
