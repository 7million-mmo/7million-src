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

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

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
    _REGISTRY[fn.__name__] = fn
    return fn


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


# --------------------------------------------------------------------------
# architectural pieces
# --------------------------------------------------------------------------

def wall_segment(length: float, height: float, material: str = "wall_plaster",
                 skirting: Optional[str] = "wall_trim", cornice: Optional[str] = "cornice_white",
                 u_offset: float = 0.0) -> List[Quad]:
    """Inward-facing wall strip from (0,0) to (length,0), front = -Y.
    Skirting (0.4) and cornice (0.5) bands echo the canonical facades, which
    always cap plaster walls with a cornice strip."""
    out: List[Quad] = []
    z = 0.0
    if skirting:
        S = mat(skirting)
        out.append(quad_wall((0, 0), (length, 0), 0.0, 0.4, S.tex, S.tile, shade=0.85, u_offset=u_offset))
        z = 0.4
    top = height - (0.5 if cornice else 0.0)
    W = mat(material)
    out.append(quad_wall((0, 0), (length, 0), z, top, W.tex, W.tile, u_offset=u_offset))
    if cornice:
        C = mat(cornice)
        out.append(quad_wall((0, 0), (length, 0), top, height, C.tex, C.tile, shade=1.05, u_offset=u_offset))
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
    return Piece("wall_panel_4x6", q, [CollisionPoly([(-2, 0, 0), (2, 0, 0), (2, 0, 6), (-2, 0, 6)])],
                 (4, 0, 6), _sources("wall_light", "wall_trim", "cornice_vegas"), ["wall", "kit"])


@piece
def pillar_1x1x6() -> Piece:
    q = _box("wall_plaster", -0.5, -0.5, 0, 0.5, 0.5, 5.5, faces="nsew")
    q += _box("cornice_white", -0.6, -0.6, 5.5, 0.6, 0.6, 6.0, faces="nsewb", shade=1.05)
    return Piece("pillar_1x1x6", q, box_collision(-0.5, -0.5, 0, 0.5, 0.5, 6), (1.2, 1.2, 6),
                 _sources("wall_plaster", "cornice_white"), ["structure"])


DOOR_W, DOOR_H, WALL_T = 2.4, 5.0, 0.4


@piece
def doorframe_2p4x5() -> Piece:
    """Black metal frame lining a 2.4 x 5.0 opening through a 0.4 thick wall.
    Origin = floor centre of the opening; the wall runs along X."""
    j = 0.15
    hw, hd = DOOR_W / 2, WALL_T / 2 + 0.04   # protrudes 0.04 past each wall plane
    q: List[Quad] = []
    q += _box("metal_black", -hw - j, -hd, 0, -hw, hd, DOOR_H + j, faces="nsew")
    q += _box("metal_black", hw, -hd, 0, hw + j, hd, DOOR_H + j, faces="nsew")
    q += _box("metal_black", -hw - j, -hd, DOOR_H, hw + j, hd, DOOR_H + j, faces="nsb")
    return Piece("doorframe_2p4x5", q, [], (DOOR_W + 2 * j, WALL_T, DOOR_H + j), _sources("metal_black"), ["door"])


@piece
def door_leaf_2p4x5() -> Piece:
    """Wooden door leaf with kick plate.  Carries a ``collision`` polygon on
    its front face so it can be used as the model of a ``Portal`` entity
    (the client renames ``**/collision`` after the portal and fires
    ``player-into-portal-<name>`` when the avatar sphere touches it)."""
    hw = DOOR_W / 2
    q = _box("wood", -hw, -0.05, 0, hw, 0.05, DOOR_H, faces="nsew")
    q += _box("metal_black", -hw, -0.06, 0, hw, 0.06, 0.6, faces="ns", shade=0.9)
    q += _box("metal_black", hw - 0.5, -0.12, 2.3, hw - 0.3, -0.06, 2.4, faces="nsewtb")   # handle (front)
    q += _box("metal_black", hw - 0.5, 0.06, 2.3, hw - 0.3, 0.12, 2.4, faces="nsewtb")     # handle (back)
    trigger = CollisionPoly([(-hw, -0.05, 0), (hw, -0.05, 0), (hw, -0.05, DOOR_H), (-hw, -0.05, DOOR_H)])
    return Piece("door_leaf_2p4x5", q, [], (DOOR_W, 0.1, DOOR_H), _sources("wood", "metal_black"),
                 ["door", "portal"], portal_collision=trigger)


@piece
def door_leaf_double_4x5() -> Piece:
    """Double glass-panel door (backlit) for lobby entrances; portal-capable."""
    hw = 2.0
    q = _box("metal_black", -hw, -0.05, 0, hw, 0.05, DOOR_H, faces="nsew", shade=0.9)
    W = mat("window_bright")
    for x0, x1 in ((-hw + 0.15, -0.15), (0.15, hw - 0.15)):
        q += box(x0, -0.06, 0.6, x1, 0.06, DOOR_H - 0.3, W.tex, W.tile, faces="ns")
    trigger = CollisionPoly([(-hw, -0.06, 0), (hw, -0.06, 0), (hw, -0.06, DOOR_H), (-hw, -0.06, DOOR_H)])
    return Piece("door_leaf_double_4x5", q, [], (4.0, 0.12, DOOR_H), _sources("metal_black", "window_bright"),
                 ["door", "portal"], portal_collision=trigger)


@piece
def window_panel_4x3() -> Piece:
    """Backlit window with panel surround, for exterior facades / lobby walls."""
    q = _box("panel_window", -2, -0.1, 0, 2, 0.0, 3, faces="s")
    q += _box("window_bright", -1.7, -0.12, 0.3, 1.7, -0.1, 2.7, faces="s")
    return Piece("window_panel_4x3", q, [], (4, 0.12, 3), _sources("panel_window", "window_bright"), ["wall", "window"])


@piece
def ceiling_light_2x2() -> Piece:
    """Recessed ceiling light: warm backlit panel in a black surround.  Origin
    at the ceiling plane (place at z = room height)."""
    W = mat("window_bright")
    q = _flat(box(-0.9, -0.9, -0.12, 0.9, 0.9, 0, W.tex, W.tile, faces="b"))
    q += _box("metal_black", -1, -1, -0.15, 1, 1, 0, faces="nsew", shade=0.8)
    q += _box("wall_lightpanel", -1, -1, -0.15, -0.9, 1, -0.12, faces="b")
    q += _box("wall_lightpanel", 0.9, -1, -0.15, 1, 1, -0.12, faces="b")
    q += _box("wall_lightpanel", -1, -1, -0.15, 1, -0.9, -0.12, faces="b")
    q += _box("wall_lightpanel", -1, 0.9, -0.15, 1, 1, -0.12, faces="b")
    return Piece("ceiling_light_2x2", q, [], (2, 2, 0.15), _sources("window_bright", "metal_black", "wall_lightpanel"), ["light", "ceiling"])


@piece
def railing_lattice_4x2() -> Piece:
    """White lattice screen (binary-alpha mask texture -> Mask shard)."""
    M = mat("lattice_mask")
    q = box(-2, -0.03, 0, 2, 0.03, 2.0, M.tex, M.tile, faces="ns")
    q += _box("wood", -2.05, -0.06, 2.0, 2.05, 0.06, 2.15, faces="nsewt")
    return Piece("railing_lattice_4x2", q, [CollisionPoly([(-2, 0, 0), (2, 0, 0), (2, 0, 2.15), (-2, 0, 2.15)]),
                                             CollisionPoly([(2, 0, 0), (-2, 0, 0), (-2, 0, 2.15), (2, 0, 2.15)])],
                 (4.1, 0.12, 2.15), _sources("lattice_mask", "wood"), ["railing", "mask"])


@piece
def sign_neon_4x1() -> Piece:
    """Neon fascia sign (unlit casino-tower texture) on a black backing box.
    The face maps the whole 64x64 fascia texture once (like the canonical
    casino signage) instead of tiling it."""
    q = _box("metal_black", -2, -0.1, 0, 2, 0.1, 1.0, faces="newt", shade=0.9)
    N = mat("neon_panel")
    face = box(-2, -0.12, 0, 2, 0.1, 1.0, N.tex, N.tile, faces="s")
    face[0].uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    q += face
    return Piece("sign_neon_4x1", q, [], (4, 0.22, 1), _sources("metal_black", "neon_panel"), ["sign", "bright"])


@piece
def stairs_4w_6h() -> Piece:
    """Straight stair: 4 wide, rises 6 over 8 deep (12 risers of 0.5 / 0.667).
    Only visual — the client walks on z=0, so use for mezzanine dressing."""
    q: List[Quad] = []
    n = 12
    rise, run = 6.0 / n, 8.0 / n
    S = mat("stairs")
    W = mat("wood")
    for i in range(n):
        y0 = i * run
        z1 = (i + 1) * rise
        q += box(-2, y0, i * rise, 2, y0 + run, z1, S.tex, S.tile, faces="s")           # riser
        q += box(-2, y0, z1 - 0.001, 2, y0 + run, z1, W.tex, W.tile, faces="t")           # tread
    q += _box("wall_plaster", -2, 0, 0, 2, 8, 0.001, faces="ew")
    return Piece("stairs_4w_6h", q, box_collision(-2, 0, 0, 2, 8, 6), (4, 8, 6), _sources("stairs", "wood", "wall_plaster"), ["structure"])


# --------------------------------------------------------------------------
# furniture / props
# --------------------------------------------------------------------------

@piece
def counter_4x1p2() -> Piece:
    """Reception counter: shop-fascia front, wood top, black kick."""
    q = _box("panel_shop", -2, -0.6, 0.25, 2, 0.6, 2.2, faces="sew")
    q += _box("wall_brick_dark", -2, -0.6, 0, 2, 0.6, 0.25, faces="sew", shade=0.8)
    q += _box("wood", -2.1, -0.7, 2.2, 2.1, 0.7, 2.4, faces="nsewt")
    q += _box("wood", -2, 0.5, 0.25, 2, 0.6, 2.2, faces="n")
    return Piece("counter_4x1p2", q, box_collision(-2.1, -0.7, 0, 2.1, 0.7, 2.4), (4.2, 1.4, 2.4),
                 _sources("panel_shop", "wall_trim", "wood"), ["furniture", "counter"])


@piece
def bed_single_2x4p4() -> Piece:
    q = _box("wood", -1.0, -2.2, 0, 1.0, 2.2, 0.8, faces="nsew")
    q += _box("wall_old_white", -0.95, -2.1, 0.8, 0.95, 2.1, 1.3, faces="nsew", shade=1.05)        # mattress
    q += _box("floor_carpet", -0.95, -2.1, 1.3, 0.95, 1.0, 1.32, faces="t", shade=0.95)           # blanket
    q += _box("wall_old_white", -0.95, 1.0, 1.3, 0.95, 2.1, 1.32, faces="t", shade=1.1)            # sheet
    q += _box("wall_old_white", -0.7, 1.3, 1.32, 0.7, 2.0, 1.6, faces="nsewt", shade=1.1)          # pillow
    q += _box("wood", -1.0, 2.2, 0, 1.0, 2.35, 2.4, faces="nsewt")                               # headboard
    return Piece("bed_single_2x4p4", q, box_collision(-1.0, -2.2, 0, 1.0, 2.35, 2.4), (2.0, 4.55, 2.4),
                 _sources("wood", "wall_old_white", "floor_carpet"), ["furniture", "bedroom"])


@piece
def nightstand_1x1() -> Piece:
    q = _box("wood", -0.5, -0.5, 0, 0.5, 0.5, 1.4, faces="nsewt")
    q += _box("metal_black", -0.1, -0.1, 1.4, 0.1, 0.1, 1.5, faces="nsewt")      # lamp base
    L = mat("window_bright")
    q += _flat(box(-0.35, -0.35, 1.9, 0.35, 0.35, 2.4, L.tex, L.tile, faces="nsewt"))   # lamp shade (emissive)
    q += _box("metal_black", -0.03, -0.03, 1.5, 0.03, 0.03, 1.9, faces="nsew")
    return Piece("nightstand_1x1", q, box_collision(-0.5, -0.5, 0, 0.5, 0.5, 1.4), (1, 1, 2.4),
                 _sources("wood", "metal_black", "window_bright"), ["furniture", "bedroom", "light"])


@piece
def wardrobe_2x1x5() -> Piece:
    q = _box("wood", -1.0, -0.5, 0, 1.0, 0.5, 5.0, faces="nsewt")
    q += _box("metal_black", -0.08, -0.55, 2.3, -0.02, -0.5, 2.7, faces="nsewtb")
    q += _box("metal_black", 0.02, -0.55, 2.3, 0.08, -0.5, 2.7, faces="nsewtb")
    return Piece("wardrobe_2x1x5", q, box_collision(-1.0, -0.5, 0, 1.0, 0.5, 5.0), (2, 1, 5),
                 _sources("wood", "metal_black"), ["furniture", "bedroom"])


@piece
def lamp_floor() -> Piece:
    q = _box("metal_black", -0.3, -0.3, 0, 0.3, 0.3, 0.1, faces="nsewt")
    q += _box("metal_black", -0.05, -0.05, 0.1, 0.05, 0.05, 4.2, faces="nsew")
    L = mat("window_bright")
    q += _flat(box(-0.5, -0.5, 4.2, 0.5, 0.5, 5.0, L.tex, L.tile, faces="nsewtb"))
    return Piece("lamp_floor", q, box_collision(-0.3, -0.3, 0, 0.3, 0.3, 5.0), (1, 1, 5),
                 _sources("metal_black", "window_bright"), ["furniture", "light"])


@piece
def vending_machine_2x1p2x5() -> Piece:
    q = _box("wall_blue_panel", -1.0, -0.6, 0, 1.0, 0.6, 5.0, faces="nsewt")
    W = mat("window_bright")
    q += box(-0.8, -0.62, 2.0, 0.8, -0.6, 4.6, W.tex, W.tile, faces="s")
    q += _box("metal_black", -0.8, -0.62, 0.4, 0.8, -0.6, 1.2, faces="s", shade=0.8)   # dispenser slot
    return Piece("vending_machine_2x1p2x5", q, box_collision(-1.0, -0.6, 0, 1.0, 0.6, 5.0), (2, 1.2, 5),
                 _sources("wall_blue_panel", "window_bright", "metal_black"), ["furniture", "machine", "light"])


@piece
def bench_3x1() -> Piece:
    q = _box("wood", -1.5, -0.5, 1.0, 1.5, 0.5, 1.2, faces="nsewtb")
    q += _box("wood", -1.5, 0.35, 1.2, 1.5, 0.5, 2.4, faces="nsewt")
    for x in (-1.3, 1.2):
        q += _box("metal_black", x, -0.45, 0, x + 0.1, 0.45, 1.0, faces="nsew")
    return Piece("bench_3x1", q, box_collision(-1.5, -0.5, 0, 1.5, 0.5, 2.4), (3, 1, 2.4),
                 _sources("wood", "metal_black"), ["furniture", "seat"])


@piece
def table_2x2() -> Piece:
    q = _box("wood", -1.0, -1.0, 1.7, 1.0, 1.0, 1.85, faces="nsewtb")
    q += _box("metal_black", -0.08, -0.08, 0, 0.08, 0.08, 1.7, faces="nsew")
    q += _box("metal_black", -0.6, -0.6, 0, 0.6, 0.6, 0.08, faces="nsewt")
    return Piece("table_2x2", q, box_collision(-1.0, -1.0, 0, 1.0, 1.0, 1.85), (2, 2, 1.85),
                 _sources("wood", "metal_black"), ["furniture"])


@piece
def chair_1x1() -> Piece:
    q = _box("wood", -0.45, -0.45, 1.0, 0.45, 0.45, 1.15, faces="nsewtb")
    q += _box("wood", -0.45, 0.3, 1.15, 0.45, 0.45, 2.3, faces="nsewt")
    for x, y in ((-0.4, -0.4), (0.32, -0.4), (-0.4, 0.32), (0.32, 0.32)):
        q += _box("metal_black", x, y, 0, x + 0.08, y + 0.08, 1.0, faces="nsew")
    return Piece("chair_1x1", q, box_collision(-0.45, -0.45, 0, 0.45, 0.45, 2.3), (0.9, 0.9, 2.3),
                 _sources("wood", "metal_black"), ["furniture", "seat"])


@piece
def planter_2x2() -> Piece:
    """Boxy tropical planter — canonical Lawford uses tropic_garden02 as flat hedge blocks."""
    q = _box("wall_brick_dark", -1.0, -1.0, 0, 1.0, 1.0, 0.8, faces="nsew", shade=0.9)
    q += _box("garden", -0.9, -0.9, 0.8, 0.9, 0.9, 2.2, faces="nsewt")
    return Piece("planter_2x2", q, box_collision(-1.0, -1.0, 0, 1.0, 1.0, 2.2), (2, 2, 2.2),
                 _sources("wall_brick_dark", "garden"), ["prop", "plant"])


@piece
def ice_machine_2x1x4() -> Piece:
    q = _box("wall_old_white", -1.0, -0.5, 0, 1.0, 0.5, 4.0, faces="nsewt")
    q += _box("metal_black", -0.7, -0.52, 1.2, 0.7, -0.5, 2.4, faces="s", shade=0.8)
    L = mat("neon_tube")
    q += box(-0.7, -0.52, 3.2, 0.7, -0.5, 3.6, L.tex, L.tile, faces="s")
    return Piece("ice_machine_2x1x4", q, box_collision(-1.0, -0.5, 0, 1.0, 0.5, 4.0), (2, 1, 4),
                 _sources("wall_old_white", "metal_black", "neon_tube"), ["furniture", "machine", "light"])


@piece
def luggage_rack_1x2() -> Piece:
    q = _box("metal_black", -0.5, -1.0, 1.0, 0.5, 1.0, 1.1, faces="nsewt")
    for x, y in ((-0.45, -0.95), (0.4, -0.95), (-0.45, 0.9), (0.4, 0.9)):
        q += _box("metal_black", x, y, 0, x + 0.05, y + 0.05, 1.0, faces="nsew")
    return Piece("luggage_rack_1x2", q, box_collision(-0.5, -1.0, 0, 0.5, 1.0, 1.1), (1, 2, 1.1),
                 _sources("metal_black"), ["furniture"])


@piece
def shelf_unit_3x1x5() -> Piece:
    q = _box("wood", -1.5, -0.5, 0, 1.5, 0.5, 5.0, faces="newt")
    q += _box("wood", -1.5, 0.45, 0, 1.5, 0.5, 5.0, faces="s")
    for z in (1.2, 2.4, 3.6):
        q += _box("wood", -1.45, -0.45, z, 1.45, 0.45, z + 0.1, faces="stb")
    return Piece("shelf_unit_3x1x5", q, box_collision(-1.5, -0.5, 0, 1.5, 0.5, 5.0), (3, 1, 5),
                 _sources("wood"), ["furniture", "storage"])


# --------------------------------------------------------------------------
# diner pieces (derived textures: red vinyl, chrome, checker floor)
# --------------------------------------------------------------------------

@piece
def booth_4x2p4() -> Piece:
    """Two facing vinyl benches with a chrome-edged table between them.
    Long axis along X; sits against a wall at +Y (back bench) or free."""
    q: List[Quad] = []
    for y0, y1, back_y0, back_y1 in ((-1.2, -0.7, -1.2, -1.05), (0.7, 1.2, 1.05, 1.2)):
        q += _box("vinyl_red", -2.0, y0, 0.3, 2.0, y1, 1.1, faces="nsewt")           # seat
        q += _box("vinyl_red", -2.0, back_y0, 1.1, 2.0, back_y1, 2.4, faces="nsewt")  # backrest
        q += _box("metal_black", -2.0, y0, 0, 2.0, y1, 0.3, faces="nsew", shade=0.8)
    q += _box("wood", -1.8, -0.55, 1.6, 1.8, 0.55, 1.72, faces="tb")
    q += _box("cornice_chrome", -1.8, -0.55, 1.6, 1.8, 0.55, 1.72, faces="nsew")
    q += _box("metal_black", -0.08, -0.08, 0, 0.08, 0.08, 1.6, faces="nsew")
    return Piece("booth_4x2p4", q, box_collision(-2.0, -1.2, 0, 2.0, 1.2, 2.4), (4, 2.4, 2.4),
                 _sources("vinyl_red", "metal_black", "wood", "cornice_chrome"), ["furniture", "diner", "seat"])


@piece
def bar_counter_8x1p2() -> Piece:
    """Long diner counter: worn shop-fascia front, chrome edge, wood top."""
    q = _box("panel_shop_worn", -4, -0.6, 0.25, 4, 0.6, 2.2, faces="sew")
    q += _box("wall_brick_dark", -4, -0.6, 0, 4, 0.6, 0.25, faces="sew", shade=0.8)
    q += _box("cornice_chrome", -4.1, -0.7, 2.2, 4.1, 0.7, 2.4, faces="nsew")
    q += _box("wood", -4.1, -0.7, 2.2, 4.1, 0.7, 2.4, faces="t")
    q += _box("wood", -4, 0.5, 0.25, 4, 0.6, 2.2, faces="n")
    return Piece("bar_counter_8x1p2", q, box_collision(-4.1, -0.7, 0, 4.1, 0.7, 2.4), (8.2, 1.4, 2.4),
                 _sources("panel_shop_worn", "wall_brick_dark", "cornice_chrome", "wood"), ["furniture", "diner", "counter"])


@piece
def stool_0p8() -> Piece:
    q = _box("vinyl_red", -0.4, -0.4, 1.3, 0.4, 0.4, 1.55, faces="nsewt")
    q += _box("metal_black", -0.07, -0.07, 0.08, 0.07, 0.07, 1.3, faces="nsew")
    q += _box("cornice_chrome", -0.35, -0.35, 0, 0.35, 0.35, 0.08, faces="nsewt")
    return Piece("stool_0p8", q, box_collision(-0.4, -0.4, 0, 0.4, 0.4, 1.55), (0.8, 0.8, 1.55),
                 _sources("vinyl_red", "metal_black", "cornice_chrome"), ["furniture", "diner", "seat"])


@piece
def jukebox_1p6x1x4() -> Piece:
    q = _box("wall_blue_panel", -0.8, -0.5, 0, 0.8, 0.5, 4.0, faces="nsewt")
    W = mat("window_cool_bright")
    q += _flat(box(-0.6, -0.52, 2.2, 0.6, -0.5, 3.4, W.tex, W.tile, faces="s"), (0.5, 0.72))
    N = mat("neon_pink")
    q += box(-0.8, -0.53, 3.4, 0.8, -0.5, 3.7, N.tex, N.tile, faces="s")
    q += box(-0.8, -0.53, 1.8, 0.8, -0.5, 2.1, N.tex, N.tile, faces="s")
    q += _box("cornice_chrome", -0.8, -0.55, 0.4, 0.8, -0.5, 1.2, faces="s")
    return Piece("jukebox_1p6x1x4", q, box_collision(-0.8, -0.5, 0, 0.8, 0.5, 4.0), (1.6, 1, 4),
                 _sources("wall_blue_panel", "window_cool_bright", "neon_pink", "cornice_chrome"), ["furniture", "diner", "light"])


@piece
def menu_board_4x1p2() -> Piece:
    """Backlit menu board: hang on a wall (origin = floor centre, place z=3.4)."""
    q = _box("metal_black", -2, -0.08, 0, 2, 0.0, 1.2, faces="sewtb", shade=0.9)
    W = mat("window_bright")
    q += _flat(box(-1.9, -0.1, 0.1, 1.9, -0.08, 1.1, W.tex, W.tile, faces="s"))
    N = mat("neon_red")
    q += box(-2, -0.1, 1.1, 2, -0.08, 1.2, N.tex, N.tile, faces="s")
    return Piece("menu_board_4x1p2", q, [], (4, 0.1, 1.2), _sources("metal_black", "window_bright", "neon_red"), ["sign", "diner", "light"])


@piece
def kitchen_range_4x1x3() -> Piece:
    q = _box("wall_old_white_worn", -2, -0.5, 0, 2, 0.5, 2.6, faces="nsew")
    q += _box("cornice_chrome", -2, -0.5, 2.6, 2, 0.5, 2.8, faces="nsewt")
    for x in (-1.4, -0.5, 0.4, 1.3):
        q += _box("metal_black", x, -0.35, 2.8, x + 0.7, 0.35, 2.85, faces="nsewt")
    q += _box("metal_black", -2, 0.45, 2.8, 2, 0.5, 4.2, faces="nsewt", shade=0.9)  # splashback
    return Piece("kitchen_range_4x1x3", q, box_collision(-2, -0.5, 0, 2, 0.5, 2.8), (4, 1, 4.2),
                 _sources("wall_old_white_worn", "cornice_chrome", "metal_black"), ["furniture", "kitchen"])


@piece
def fridge_2x1x5() -> Piece:
    q = _box("cornice_chrome", -1, -0.5, 0, 1, 0.5, 5.0, faces="nsewt")
    q += _box("metal_black", -0.9, -0.52, 0.4, 0.9, -0.5, 4.6, faces="s", shade=0.85)
    q += _box("metal_black", 0.55, -0.6, 1.5, 0.65, -0.52, 3.5, faces="nsewtb")
    return Piece("fridge_2x1x5", q, box_collision(-1, -0.5, 0, 1, 0.5, 5.0), (2, 1, 5),
                 _sources("cornice_chrome", "metal_black"), ["furniture", "kitchen"])


@piece
def lamppost_camera_6() -> Piece:
    """Palmview street lamp (8.5 high like the canonical posts) carrying the
    surveillance camera the canonical quest 'Trainspotting' (29220) sends
    players to.  Outdoor dressing / MiniGameTrigger piece."""
    H = 8.5
    q = _box("metal_black", -0.3, -0.3, 0, 0.3, 0.3, 0.4, faces="nsewt")
    q += _box("metal_black", -0.12, -0.12, 0.4, 0.12, 0.12, H, faces="nsew")
    q += _box("metal_black", -0.12, -0.12, H - 0.12, 0.12, 2.0, H + 0.12, faces="nsewtb")
    W = mat("window_bright")
    q += _flat(box(-0.35, 1.4, H - 0.5, 0.35, 2.2, H - 0.05, W.tex, W.tile, faces="nsewb"))
    q += _box("metal_black", -0.2, -0.75, 5.0, 0.2, -0.12, 5.45, faces="nsewtb", shade=0.8)   # camera housing
    L = mat("neon_red")
    q += box(-0.08, -0.77, 5.15, 0.08, -0.75, 5.3, L.tex, L.tile, faces="s")                  # rec LED
    return Piece("lamppost_camera_6", q, box_collision(-0.3, -0.3, 0, 0.3, 0.3, H), (0.7, 3.0, H + 0.12),
                 _sources("metal_black", "window_bright", "neon_red"), ["prop", "outdoor", "light"])


@piece
def camera_mount() -> Piece:
    """Pole-mounted surveillance camera for existing canonical lampposts:
    place at the post position, z = 0, facing the street (-Y).  Housing at
    5.0-5.6 so it sits below the canonical lamp arm."""
    q = _box("metal_black", -0.35, -0.9, 4.9, 0.35, -0.2, 5.6, faces="nsewtb", shade=0.8)    # housing
    q += _box("metal_black", -0.1, -0.2, 5.15, 0.1, 0.35, 5.35, faces="nsewtb")               # bracket to pole
    q += _box("cornice_chrome", -0.3, -0.95, 4.95, 0.3, -0.9, 5.55, faces="s")                 # lens plate
    L = mat("neon_red")
    q += box(-0.1, -0.97, 5.4, 0.1, -0.95, 5.52, L.tex, L.tile, faces="s")
    return Piece("camera_mount", q, [], (0.7, 1.3, 5.6), _sources("metal_black", "cornice_chrome", "neon_red"), ["prop", "outdoor", "minigame"])


@piece
def briefcase() -> Piece:
    """Loot container: leather-look briefcase (dark wood tile) with chrome
    latches, lying on the ground.  Collision box doubles as the particle
    volume (client reads the first CollisionNode)."""
    q = _box("wood", -0.55, -0.2, 0, 0.55, 0.2, 0.75, faces="nsewt")
    q += _box("cornice_chrome", -0.55, -0.21, 0.55, 0.55, -0.2, 0.62, faces="s")       # trim line
    for x in (-0.3, 0.2):
        q += _box("cornice_chrome", x, -0.23, 0.6, x + 0.1, -0.2, 0.7, faces="nsewt")   # latches
    q += _box("metal_black", -0.2, -0.05, 0.75, 0.2, 0.05, 0.9, faces="nsewt")           # handle
    return Piece("briefcase", q, box_collision(-0.55, -0.2, 0, 0.55, 0.2, 0.9), (1.1, 0.4, 0.9),
                 _sources("wood", "cornice_chrome", "metal_black"), ["prop", "container"])


@piece
def strongbox_1x1() -> Piece:
    """Loot container: chrome-edged black strongbox."""
    q = _box("metal_black", -0.5, -0.5, 0, 0.5, 0.5, 0.9, faces="nsewt", shade=0.9)
    q += _box("cornice_chrome", -0.52, -0.52, 0.85, 0.52, 0.52, 0.95, faces="nsewt")
    q += _box("cornice_chrome", -0.15, -0.53, 0.35, 0.15, -0.5, 0.6, faces="s")          # lock plate
    return Piece("strongbox_1x1", q, box_collision(-0.52, -0.52, 0, 0.52, 0.52, 0.95), (1.04, 1.04, 0.95),
                 _sources("metal_black", "cornice_chrome"), ["prop", "container"])


# --------------------------------------------------------------------------
# casino pieces (Lawford casino palette: gold neon fascia, red carpet, chrome)
# --------------------------------------------------------------------------

@piece
def slot_machine_1x1x4() -> Piece:
    """Upright slot machine: red vinyl cabinet, warm backlit reel window,
    pink neon topper, chrome base.  Also used as a CodeCracker trigger."""
    q = _box("cornice_chrome", -0.5, -0.5, 0, 0.5, 0.5, 0.3, faces="nsewt")
    q += _box("vinyl_red", -0.45, -0.45, 0.3, 0.45, 0.45, 3.4, faces="nsewt")
    W = mat("window_bright")
    q += _flat(box(-0.35, -0.47, 1.8, 0.35, -0.45, 2.7, W.tex, W.tile, faces="s"))            # reels
    q += _box("metal_black", -0.35, -0.47, 1.2, 0.35, -0.45, 1.6, faces="s", shade=0.8)      # button deck
    q += _box("metal_black", 0.45, -0.1, 1.5, 0.55, 0.0, 2.4, faces="nsewtb")                 # arm
    q += _box("cornice_chrome", 0.42, -0.15, 2.4, 0.58, 0.05, 2.55, faces="nsewtb")            # knob
    N = mat("neon_pink")
    q += box(-0.5, -0.5, 3.4, 0.5, 0.5, 3.9, N.tex, N.tile, faces="nsewt")                    # topper
    return Piece("slot_machine_1x1x4", q, box_collision(-0.5, -0.5, 0, 0.5, 0.5, 3.9), (1.1, 1, 3.9),
                 _sources("cornice_chrome", "vinyl_red", "window_bright", "metal_black", "neon_pink"),
                 ["furniture", "casino", "light", "minigame"])


@piece
def card_table_4x2p4() -> Piece:
    """Blackjack table: green felt (hue-shifted carpet), padded red rail,
    wood apron, chrome-capped legs.  Dealer side is +Y."""
    F = mat("floor_carpet_green")
    q = box(-2.0, -1.2, 1.55, 2.0, 1.2, 1.7, F.tex, F.tile, faces="t")
    q += _box("wood", -2.0, -1.2, 1.3, 2.0, 1.2, 1.7, faces="nsewb")
    q += _box("vinyl_red", -2.0, -1.35, 1.6, 2.0, -1.2, 1.85, faces="nsewt")                 # player rail
    for x in (-1.8, 1.6):
        q += _box("metal_black", x, -1.0, 0, x + 0.2, 1.0, 1.3, faces="nsew")
    q += _box("cornice_chrome", -0.4, 0.9, 1.7, 0.4, 1.2, 1.85, faces="nsewt")                # chip tray
    return Piece("card_table_4x2p4", q, box_collision(-2.0, -1.35, 0, 2.0, 1.2, 1.85), (4, 2.55, 1.85),
                 _sources("floor_carpet_green", "wood", "vinyl_red", "metal_black", "cornice_chrome"), ["furniture", "casino"])


@piece
def roulette_table_6x2p6() -> Piece:
    """Roulette table: felt layout plus a chrome-rimmed wheel at +X."""
    F = mat("floor_carpet_green")
    q = box(-3.0, -1.3, 1.55, 1.2, 1.3, 1.7, F.tex, F.tile, faces="t")
    q += _box("wood", -3.0, -1.3, 1.3, 3.0, 1.3, 1.7, faces="nsewb")
    q += _box("wood", 1.2, -1.3, 1.55, 3.0, 1.3, 1.7, faces="t")
    q += _box("vinyl_red", -3.0, -1.45, 1.6, 3.0, -1.3, 1.85, faces="nsewt")
    q += _box("cornice_chrome", 1.4, -1.0, 1.7, 2.9, 1.0, 1.95, faces="nsewt")                # wheel rim
    q += _box("metal_black", 1.6, -0.8, 1.95, 2.7, 0.8, 2.05, faces="nsewt", shade=0.8)       # wheel bowl
    q += _box("cornice_chrome", 2.05, -0.1, 2.05, 2.25, 0.1, 2.5, faces="nsewt")             # turret
    for x in (-2.8, 2.6):
        q += _box("metal_black", x, -1.1, 0, x + 0.2, 1.1, 1.3, faces="nsew")
    return Piece("roulette_table_6x2p6", q, box_collision(-3.0, -1.45, 0, 3.0, 1.3, 2.5), (6, 2.75, 2.5),
                 _sources("floor_carpet_green", "wood", "vinyl_red", "cornice_chrome", "metal_black"), ["furniture", "casino"])


@piece
def stage_platform_8x4() -> Piece:
    """Low show stage: carpeted top, wood riser, neon edge strip."""
    q = _box("wood", -4, -2, 0, 4, 2, 0.8, faces="nsew")
    q += _box("floor_carpet", -4, -2, 0.8, 4, 2, 0.81, faces="t")
    N = mat("neon_tube")
    q += box(-4.02, -2.02, 0.6, 4.02, 2.02, 0.75, N.tex, N.tile, faces="nsew")
    return Piece("stage_platform_8x4", q, box_collision(-4, -2, 0, 4, 2, 0.81), (8, 4, 0.81),
                 _sources("wood", "floor_carpet", "neon_tube"), ["structure", "casino", "light"])


@piece
def cashier_cage_4x1p2() -> Piece:
    """Cashier window: counter with a white lattice screen above it."""
    q = _box("panel_shop", -2, -0.6, 0.25, 2, 0.6, 2.2, faces="sew")
    q += _box("wall_brick_dark", -2, -0.6, 0, 2, 0.6, 0.25, faces="sew", shade=0.8)
    q += _box("wood", -2.1, -0.7, 2.2, 2.1, 0.7, 2.4, faces="nsewt")
    M = mat("lattice_mask")
    q += box(-2, -0.03, 2.4, 2, 0.03, 5.0, M.tex, M.tile, faces="ns")
    q += _box("cornice_chrome", -2.1, -0.08, 5.0, 2.1, 0.08, 5.2, faces="nsewtb")
    q += _box("wood", -2, 0.5, 0.25, 2, 0.6, 2.2, faces="n")
    return Piece("cashier_cage_4x1p2", q, box_collision(-2.1, -0.7, 0, 2.1, 0.7, 5.2), (4.2, 1.4, 5.2),
                 _sources("panel_shop", "wall_brick_dark", "wood", "lattice_mask", "cornice_chrome"), ["furniture", "casino", "counter", "mask"])


@piece
def casino_pillar_1p2x9() -> Piece:
    """Tall hall column: grey casino panelling with a gold neon fascia band."""
    q = _box("wall_panel", -0.6, -0.6, 0, 0.6, 0.6, 7.6, faces="nsew")
    N = mat("neon_panel")
    q += box(-0.7, -0.7, 7.6, 0.7, 0.7, 8.6, N.tex, N.tile, faces="nsew")
    q += _box("cornice_vegas", -0.75, -0.75, 8.6, 0.75, 0.75, 9.0, faces="nsewb", shade=1.05)
    q += _box("cornice_chrome", -0.7, -0.7, 0, 0.7, 0.7, 0.4, faces="nsewt")
    return Piece("casino_pillar_1p2x9", q, box_collision(-0.6, -0.6, 0, 0.6, 0.6, 9.0), (1.5, 1.5, 9),
                 _sources("wall_panel", "neon_panel", "cornice_vegas", "cornice_chrome"), ["structure", "casino", "light"])


@piece
def chandelier_3x3() -> Piece:
    """Hanging chandelier: chrome ring with four warm glow lamps and a pink
    neon core.  Origin at the ceiling plane; hangs 1.6 down."""
    q = _box("metal_black", -0.06, -0.06, -0.6, 0.06, 0.06, 0, faces="nsew")
    q += _box("cornice_chrome", -1.5, -1.5, -0.8, 1.5, 1.5, -0.6, faces="nsewtb")
    q += _box("cornice_chrome", -0.5, -0.5, -0.8, 0.5, 0.5, -0.6, faces="tb")
    W = mat("window_bright")
    for x, y in ((-1.2, -1.2), (1.2 - 0.6, -1.2), (-1.2, 1.2 - 0.6), (0.6, 0.6)):
        q += _flat(box(x, y, -1.6, x + 0.6, y + 0.6, -0.8, W.tex, W.tile, faces="nsewb"))
    N = mat("neon_pink")
    q += box(-0.3, -0.3, -1.3, 0.3, 0.3, -0.8, N.tex, N.tile, faces="nsewb")
    return Piece("chandelier_3x3", q, [], (3, 3, 1.6), _sources("metal_black", "cornice_chrome", "window_bright", "neon_pink"), ["light", "ceiling", "casino"])


@piece
def rope_barrier_4() -> Piece:
    """Two chrome posts with a red rope (thin vinyl box) between them."""
    q: List[Quad] = []
    for x in (-2.0, 1.8):
        q += _box("cornice_chrome", x, -0.1, 0, x + 0.2, 0.1, 2.0, faces="nsewt")
        q += _box("cornice_chrome", x - 0.15, -0.25, 0, x + 0.35, 0.25, 0.08, faces="nsewt")
    q += _box("vinyl_red", -1.8, -0.05, 1.5, 1.8, 0.05, 1.65, faces="nsewtb")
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
