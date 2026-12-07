#!/usr/bin/env python3
"""Build a fully navigable interior sector from a floorplan JSON.

Input : ``data/expansion/interiors/<scene>.json`` (see target_motel_lc.json)
Output: ``data/scenes/<scene>/__optimized__/`` in the *exact* canonical layout
        (``b<code>.lvl`` chunks, ``static_<code>_<Kind>.{egg,bam,ini}``,
        ``collision_<code>.{egg,bam,ini}``, ``blightset.lvl``, ``minimap.ini``,
        copied ``.txo`` textures) plus:

* registry entries (``scenes.ini``, ``portalToSector.ini``,
  ``targetsForSector.ini`` — materialised from the canonical .inc first),
* ``data/expansion/portal_spawns.json`` for the server,
* a ``p<code>.lvl`` sidecar in the outer sector carrying the exterior door
  portal + facade dressing (canonical chunk files are never modified),
* localisation rows (sector display name, door names) if missing,
* NPC positions patched into ``data/scenes_meta/<scene>.json``.

Usage::

    python3 tools/expansion/interior_builder.py data/expansion/interiors/target_motel_lc.json
    python3 tools/expansion/interior_builder.py <plan> --no-register   # geometry only
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kits  # noqa: E402
from sm_common import (BakeEnv, CollisionPoly, EggWriter, PointLight, Quad, SCENES_DIR, SCENES_META_DIR,  # noqa: E402
                       WORLD_SIZE, append_text_rows, bake_vertex, box, box_collision, chunk_of, copy_txo,
                       egg_to_bam, encode_coords, entity_line, lightset_line, model_stats, quad_floor,
                       quad_wall, register_portal, register_portal_spawn, register_sector, register_target,
                       rel, static_entity, write_ini, write_lvl, write_model_ini)
import world_expander  # noqa: E402

SUBDIV = 3.0                 # bake sample spacing for large surfaces
TRIM_SUBDIV = 8.0            # ... and for thin shell mouldings / beams
PORTAL_CFG = "data/gameobjects/Portal.ini"   # resolves to the canonical Portal.inc


# --------------------------------------------------------------------------
# plan model
# --------------------------------------------------------------------------

@dataclass
class Room:
    id: str
    x0: float; y0: float; x1: float; y1: float
    height: float
    wall: str; skirting: Optional[str]; cornice: Optional[str]; floor: str; ceiling: str
    light_intensity: float = 0.8
    role: str = "public"
    style: Dict[str, object] = field(default_factory=dict)

    def side_coord(self, side: str) -> float:
        return {"S": self.y0, "N": self.y1, "W": self.x0, "E": self.x1}[side]

    def span(self, side: str) -> Tuple[float, float]:
        return (self.x0, self.x1) if side in "SN" else (self.y0, self.y1)

    def center(self) -> Tuple[float, float]:
        return ((self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2)


@dataclass
class Cut:
    at: float; width: float; height: float
    z0: float = 0.0              # > 0 => window (sill height); walls stay solid for collision
    casing: bool = True          # door casing / window trim on this room's face

    @property
    def a(self): return self.at - self.width / 2

    @property
    def b(self): return self.at + self.width / 2

    @property
    def is_window(self) -> bool:
        return self.z0 > 0.0


OPPOSITE = {"S": "N", "N": "S", "E": "W", "W": "E"}


def find_shared_side(r1: Room, r2: Room, t: float) -> Tuple[str, str]:
    for s in "SNEW":
        o = OPPOSITE[s]
        if abs(r1.side_coord(s) - r2.side_coord(o)) <= t + 1e-3:
            a0, a1 = r1.span(s); b0, b1 = r2.span(o)
            if min(a1, b1) - max(a0, b0) > 0.5:
                return s, o
    raise ValueError(f"rooms {r1.id} and {r2.id} do not share a wall (thickness {t})")


# --------------------------------------------------------------------------
# room-shell styles
# --------------------------------------------------------------------------
#
# Every room gets an architectural "shell" on top of its flat wall bands.
# Keys (all optional; resolution order = generic default < kit-family role
# default < plan "shell" < plan "shell_roles"[role] < room "shell"):
#
#   skirting_profile  "stepped" | "flat" | "none"   toe + board + bead in front of the skirting band
#   crown             "stepped" | "flat" | "none"   bead + two stepped fascias under the ceiling
#   wainscot          material | null               lower-wall panelling (band from skirting to dado)
#   wainscot_height   float (2.2)                   dado height
#   dado_rail         material | null               rail profile at the dado line (default: casing/trim)
#   wainscot_stiles   float spacing | 0             raised vertical stiles in the wainscot
#   casing            material | null               door casings (jambs, head, back band, plinth blocks)
#   window_trim       material | null               window sill / apron / trim
#   ceiling_style     "coffer" | "beams" | "none"   beams cut around ceiling props and fixtures
#   ceiling_trim      material                      beam material
#   coffer_spacing    float (4.5)
#   floor_border      material | null               inset border band (floor is split, never overlaid)
#   floor_border_inset / floor_border_width  float (0.6 / 0.45)
#   fixture           "auto" | "pendant" | "dome" | "troffer" | "fan" | "none"
#                     visible fixture at each auto bake-light position (skipped where a
#                     ceiling prop is already within 2.2 units)
#
# A room's "role" (public / private / corridor / utility) is inferred from
# its id and materials, or given explicitly with "role".

UTILITY_WORDS = ("kitchen", "laundry", "store", "storage", "stock", "backstage", "back_", "restroom", "wc",
                 "bath", "cellar", "garage", "workshop", "utility")
CORRIDOR_WORDS = ("corridor", "hallway", "passage", "_hall", "landing")
PRIVATE_WORDS = ("room_", "bedroom", "guest", "bed_")
UTILITY_MATS = ("floor_concrete", "floor_concrete_worn", "wall_old_white_worn")

SHELL_BASE: Dict[str, object] = {
    "skirting_profile": "stepped", "crown": "stepped", "wainscot": None, "wainscot_height": 2.2,
    "dado_rail": None, "wainscot_stiles": 0.0, "casing": "wood", "window_trim": "wood",
    "ceiling_style": "none", "ceiling_trim": None, "coffer_spacing": 4.5,
    "floor_border": None, "floor_border_inset": 0.6, "floor_border_width": 0.45, "fixture": "auto",
}

# per kit family, per role
SHELL_KIT_DEFAULTS: Dict[str, Dict[str, Dict[str, object]]] = {
    "_any": {
        "public":   {},
        "private":  {},
        "corridor": {"ceiling_style": "beams", "coffer_spacing": 4.0},
        "utility":  {"skirting_profile": "flat", "crown": "flat", "casing": None, "fixture": "troffer",
                     "window_trim": "wall_concrete"},
    },
    "kit_lawford_motel": {
        "public":   {"wainscot": "wood", "dado_rail": "wall_trim", "wainscot_stiles": 2.0,
                     "ceiling_style": "coffer", "ceiling_trim": "wall_light", "coffer_spacing": 5.0,
                     "floor_border": "wood"},
        "private":  {"floor_border": "floor_carpet_blue", "floor_border_inset": 0.9, "floor_border_width": 0.35},
        "corridor": {"wainscot": "wall_lightpanel", "dado_rail": "wall_trim", "ceiling_style": "beams",
                     "ceiling_trim": "wall_light", "coffer_spacing": 4.0},
    },
    "kit_lawford_diner": {
        "public":   {"wainscot": "vinyl_red", "dado_rail": "cornice_chrome", "wainscot_height": 2.0,
                     "casing": "cornice_chrome", "ceiling_style": "beams", "ceiling_trim": "wall_cream",
                     "coffer_spacing": 4.0, "floor_border": "vinyl_red", "floor_border_inset": 0.4,
                     "fixture": "pendant"},
        "corridor": {"wainscot": "wall_cream", "dado_rail": "cornice_chrome", "casing": "cornice_chrome",
                     "ceiling_style": "none"},
        "private":  {"casing": "cornice_chrome"},
    },
    "kit_lawford_casino": {
        "public":   {"wainscot": "wall_blue_panel", "dado_rail": "cornice_chrome", "wainscot_height": 2.6,
                     "wainscot_stiles": 3.0, "casing": "cornice_chrome", "ceiling_style": "coffer",
                     "ceiling_trim": "cornice_vegas", "coffer_spacing": 5.0,
                     "floor_border": "floor_carpet_blue", "floor_border_inset": 1.2, "floor_border_width": 0.6,
                     "fixture": "pendant"},
        "private":  {"wainscot": "wood", "dado_rail": "cornice_chrome", "casing": "cornice_chrome"},
    },
    "kit_lawford_lounge": {
        "public":   {"wainscot": "wood", "dado_rail": "wall_trim", "wainscot_stiles": 2.2,
                     "ceiling_style": "coffer", "ceiling_trim": "wood", "coffer_spacing": 4.5,
                     "floor_border": "wood", "fixture": "pendant"},
        "private":  {"floor_border": "wood", "floor_border_inset": 0.8, "floor_border_width": 0.3,
                     "fixture": "fan"},
        "corridor": {"wainscot": "wood", "dado_rail": "wall_trim", "ceiling_style": "beams",
                     "ceiling_trim": "wood"},
    },
}


def infer_role(r: dict) -> str:
    if r.get("role"):
        return str(r["role"])
    rid = r["id"].lower()
    if any(w in rid for w in UTILITY_WORDS) or r.get("floor") in UTILITY_MATS or r.get("wall") in UTILITY_MATS:
        return "utility"
    if any(w in rid for w in CORRIDOR_WORDS):
        return "corridor"
    if any(rid.startswith(w) or w in rid for w in PRIVATE_WORDS):
        return "private"
    return "public"


def resolve_style(plan: dict, r: dict, role: str) -> Dict[str, object]:
    st: Dict[str, object] = dict(SHELL_BASE)
    kit = plan.get("kit", "")
    fam = kits.KIT_FAMILIES.get(kit, {})
    st.update(SHELL_KIT_DEFAULTS["_any"].get(role, {}))
    st.update((fam.get("shell_style") or {}).get(role, {}) if isinstance(fam.get("shell_style"), dict) else {})
    st.update(SHELL_KIT_DEFAULTS.get(kit, {}).get(role, {}))
    st.update(plan.get("shell", {}))
    st.update(plan.get("shell_roles", {}).get(role, {}))
    st.update(r.get("shell", {}))
    if st.get("dado_rail") is None and st.get("wainscot"):
        st["dado_rail"] = st.get("casing") or "wall_trim"
    if not r.get("cornice") and st["crown"] == "stepped":
        st["crown"] = "none"
    if not r.get("skirting") and st["skirting_profile"] == "stepped":
        st["skirting_profile"] = "none"
    return st


# local-frame helpers (wall plane y = 0, room on -Y, local +X = walking direction)
SIDE_H = {"N": 0.0, "S": 180.0, "W": 90.0, "E": 270.0}


def _lbox(m: str, x0, y0, z0, x1, y1, z1, faces: str, shade: float = 1.0) -> List[Quad]:
    if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
        return []
    M = kits.mat(m)
    return box(x0, y0, z0, x1, y1, z1, M.tex, M.tile, faces=faces, shade=shade)


def _shaded(q: Quad, shade: float) -> Quad:
    q.shade = shade
    return q


def _snap(v):
    return tuple(round(c, 6) + 0.0 for c in v)


def _snap_quad(q: Quad) -> Quad:
    q.pts = [_snap(p) for p in q.pts]
    return q


def _snap_coll(c: CollisionPoly) -> CollisionPoly:
    c.pts = [_snap(p) for p in c.pts]
    return c


def _subtract(intervals: List[Tuple[float, float]], lo: float, hi: float) -> List[Tuple[float, float]]:
    out = []
    for a, b in intervals:
        if hi <= a or lo >= b:
            out.append((a, b)); continue
        if lo > a: out.append((a, lo))
        if hi < b: out.append((hi, b))
    return [(a, b) for a, b in out if b - a > 0.05]


# --------------------------------------------------------------------------
# geometry generation
# --------------------------------------------------------------------------

class InteriorBuild:
    def __init__(self, plan: dict):
        self.plan = plan
        self.t = float(plan.get("wall_thickness", 0.4))
        self.rooms: Dict[str, Room] = {}
        for r in plan["rooms"]:
            role = infer_role(r)
            self.rooms[r["id"]] = Room(r["id"], r["x0"], r["y0"], r["x1"], r["y1"], r["height"],
                                       r["wall"], r.get("skirting"), r.get("cornice"), r["floor"], r["ceiling"],
                                       r.get("light_intensity", 0.8), role, resolve_style(plan, r, role))
        self.cuts: Dict[Tuple[str, str], List[Cut]] = {}
        self.quads: List[Quad] = []
        self.collision: List[CollisionPoly] = []
        self.portal_entities: List[dict] = []
        self.env = BakeEnv()
        self.stats: Dict[str, object] = {}
        self.auto_lights: List[Tuple[str, Tuple[float, float, float]]] = []   # (room id, pos)
        self.ceiling_blockers: List[Tuple[str, float, float, float]] = []       # (room, x, y, radius)
        self.shell_tris: Dict[str, int] = {}

    # -- cuts --------------------------------------------------------------
    def add_cut(self, room: str, side: str, cut: Cut):
        self.cuts.setdefault((room, side), []).append(cut)

    # -- local side frames ---------------------------------------------------
    def _frame_of(self, room: Room, side: str):
        """(origin, heading, to_local) for a room side: local wall plane y=0,
        room on -Y, local +X = the old clockwise walking direction."""
        if side == "N": return (0.0, room.y1, 0.0), 0.0, (lambda u: u)
        if side == "S": return (0.0, room.y0, 0.0), 180.0, (lambda u: -u)
        if side == "W": return (room.x0, 0.0, 0.0), 90.0, (lambda u: u)
        return (room.x1, 0.0, 0.0), 270.0, (lambda u: -u)

    def _local_span(self, room: Room, side: str) -> Tuple[float, float]:
        _, _, f = self._frame_of(room, side)
        a, b = room.span(side)
        return tuple(sorted((f(a), f(b))))

    def _local_cuts(self, room: Room, side: str) -> List[Tuple[float, float, Cut]]:
        _, _, f = self._frame_of(room, side)
        out = []
        for c in self.cuts.get((room.id, side), []):
            a, b = sorted((f(c.a), f(c.b)))
            out.append((a, b, c))
        return sorted(out, key=lambda x: x[0])

    def _emit_local(self, room: Room, side: str, quads: List[Quad], tag: str = "shell"):
        o, h, _ = self._frame_of(room, side)
        out = [_snap_quad(q.transformed(o, h)) for q in quads]
        for q in out:
            q.subdiv = TRIM_SUBDIV   # thin mouldings need few bake samples along their length
        self.quads += out
        self.shell_tris[tag] = self.shell_tris.get(tag, 0) + sum(q.tri_count() for q in quads)

    # -- flat wall bands -----------------------------------------------------
    def _bands(self, room: Room) -> List[Tuple[float, float, str, float]]:
        H = room.height
        st = room.style
        out = []
        z = 0.0
        if room.skirting:
            out.append((0.0, 0.4, room.skirting, 0.85)); z = 0.4
        top = H - (0.5 if room.cornice else 0.0)
        if st.get("wainscot") and float(st["wainscot_height"]) < top - 0.5:
            dh = float(st["wainscot_height"])
            out.append((z, dh, str(st["wainscot"]), 0.95)); z = dh
        out.append((z, top, room.wall, 1.0))
        if room.cornice:
            out.append((top, H, room.cornice, 1.05))
        return out

    def _wall_strip_local(self, room: Room, x0: float, x1: float, z0: float, z1: float, u0: float) -> List[Quad]:
        out = []
        for b0, b1, m, sh in self._bands(room):
            lo, hi = max(b0, z0), min(b1, z1)
            if hi - lo > 1e-4:
                M = kits.mat(m)
                out.append(quad_wall((x0, 0.0), (x1, 0.0), lo, hi, M.tex, M.tile, shade=sh, u_offset=x0))
        return out

    # -- room shell ----------------------------------------------------------
    def build_room(self, room: Room):
        self._build_floor(room)
        Cl = kits.mat(room.ceiling)
        self.quads.append(quad_floor(room.x0, room.y0, room.x1, room.y1, room.height, Cl.tex, Cl.tile, False, shade=0.9))
        H = room.height
        for side in "SWNE":
            lo_s, hi_s = self._local_span(room, side)
            local: List[Quad] = []
            coll: List[CollisionPoly] = []
            cur = lo_s
            for a, b, c in self._local_cuts(room, side):
                if a - cur > 1e-4:
                    local += self._wall_strip_local(room, cur, a, 0.0, H, lo_s)
                    coll.append(CollisionPoly([(cur, 0, 0), (a, 0, 0), (a, 0, H), (cur, 0, H)]))
                top = c.z0 + c.height
                if c.is_window:
                    local += self._wall_strip_local(room, a, b, 0.0, c.z0, lo_s)
                    # windows are not passable: the wall plane keeps its full collision
                    coll.append(CollisionPoly([(a, 0, 0), (b, 0, 0), (b, 0, H), (a, 0, H)]))
                if H - top > 0.05:
                    local += self._wall_strip_local(room, a, b, top, H, lo_s)
                    if not c.is_window:
                        coll.append(CollisionPoly([(a, 0, top), (b, 0, top), (b, 0, H), (a, 0, H)]))
                cur = b
            if hi_s - cur > 1e-4:
                local += self._wall_strip_local(room, cur, hi_s, 0.0, H, lo_s)
                coll.append(CollisionPoly([(cur, 0, 0), (hi_s, 0, 0), (hi_s, 0, H), (cur, 0, H)]))
            o, h, _ = self._frame_of(room, side)
            self.quads += [_snap_quad(q.transformed(o, h)) for q in local]
            self.collision += [_snap_coll(cp.transformed(o, h)) for cp in coll]
            self._build_trims(room, side)

    # profiles run along the solid parts of a wall at a given height band
    def _runs(self, room: Room, side: str, z0: float, z1: float, pad_doors: bool = True) -> List[Tuple[float, float]]:
        lo_s, hi_s = self._local_span(room, side)
        runs = [(lo_s, hi_s)]
        st = room.style
        for a, b, c in self._local_cuts(room, side):
            if c.is_window:
                pad = 0.3 if (c.casing and st.get("window_trim")) else 0.0
                cz0, cz1 = c.z0 - 0.45, c.z0 + c.height + 0.3
            else:
                pad = (0.15 + 0.32 + 0.08) if (pad_doors and c.casing and st.get("casing")) else 0.15
                cz0, cz1 = 0.0, c.height + 0.15 + 0.4
            if cz1 > z0 and cz0 < z1:
                runs = _subtract(runs, a - pad, b + pad)
        return runs

    def _profile(self, runs, steps, lo_s: float, hi_s: float) -> List[Quad]:
        """steps = [(material, z0, z1, depth, faces, shade)]; end caps where a
        run stops short of the room corner."""
        out: List[Quad] = []
        for a, b in runs:
            for m, z0, z1, d, faces, sh in steps:
                f = faces
                if a > lo_s + 1e-3: f += "w"
                if b < hi_s - 1e-3: f += "e"
                out += _lbox(m, a, -d, z0, b, 0.0, z1, f, sh)
        return out

    def _build_trims(self, room: Room, side: str):
        st = room.style
        H = room.height
        lo_s, hi_s = self._local_span(room, side)
        q: List[Quad] = []
        trim = room.skirting or "wall_trim"
        # skirting
        if st["skirting_profile"] == "stepped" and room.skirting:
            q += self._profile(self._runs(room, side, 0.0, 0.5), [
                (trim, 0.0, 0.42, 0.075, "st", 0.85),       # board
                (trim, 0.42, 0.5, 0.045, "stb", 0.95),      # bead
            ], lo_s, hi_s)
        # wainscot: dado rail + stiles
        if st.get("wainscot") and float(st["wainscot_height"]) < H - 1.0:
            dh = float(st["wainscot_height"])
            rail = str(st.get("dado_rail") or trim)
            runs = self._runs(room, side, dh - 0.1, dh + 0.15)
            q += self._profile(runs, [
                (rail, dh - 0.08, dh + 0.08, 0.07, "stb", 1.0),
                (rail, dh + 0.08, dh + 0.13, 0.04, "stb", 1.05),
            ], lo_s, hi_s)
            sp = float(st.get("wainscot_stiles") or 0.0)
            if sp > 0:
                for a, b in self._runs(room, side, 0.4, dh):
                    n = int((b - a) // sp)
                    if n < 1:
                        continue
                    off = a + ((b - a) - n * sp) / 2
                    for i in range(n + 1):
                        x = off + i * sp
                        if x - 0.07 < a + 0.05 or x + 0.07 > b - 0.05:
                            continue
                        q += _lbox(str(st["wainscot"]), x - 0.07, -0.035, 0.42, x + 0.07, 0.0, dh - 0.08, "swe", 1.08)
                    q += _lbox(str(st["wainscot"]), a, -0.03, 0.85, b, 0.0, 0.95, "stb", 1.08)   # lower rail
        # crown
        if st["crown"] == "stepped" and room.cornice:
            C = room.cornice
            q += self._profile(self._runs(room, side, H - 0.35, H, pad_doors=False), [
                (C, H - 0.3, H, 0.11, "sb", 0.95),          # first fascia
                (C, H - 0.14, H, 0.23, "sb", 1.1),          # second fascia
            ], lo_s, hi_s)
        # door casings / window trim on this face
        for a, b, c in self._local_cuts(room, side):
            if c.is_window:
                q += self._window_local(room, a, b, c)
            elif c.casing and st.get("casing"):
                q += self._casing_local(room, a, b, c, lo_s, hi_s)
        self._emit_local(room, side, q, "trim")

    def _casing_local(self, room: Room, a: float, b: float, c: Cut, lo_s: float, hi_s: float) -> List[Quad]:
        m = str(room.style["casing"])
        j, cw, bb = 0.15, 0.32, 0.08
        H = room.height
        crown_room = 0.5 if room.cornice else 0.05
        top_lim = H - crown_room - 0.02
        ch = c.height + j
        q: List[Quad] = []
        head_h = min(cw, top_lim - ch - bb)
        has_head = head_h > 0.08
        jt = ch + head_h if has_head else min(ch, top_lim)
        for sgn, edge in ((-1, a - j), (1, b + j)):
            x_in, x_out = (edge + 0.04, edge - cw) if sgn < 0 else (edge - 0.04, edge + cw)
            x_bb = x_out + sgn * bb
            lo, hi = sorted((x_in, x_out)); lob, hib = sorted((x_out, x_bb))
            lo, hi = max(lo, lo_s), min(hi, hi_s); lob, hib = max(lob, lo_s), min(hib, hi_s)
            q += _lbox(m, lo, -0.07, 0.6, hi, 0.0, jt, "swe", 1.0)                       # jamb board
            q += _lbox(m, lob, -0.1, 0.6, hib, 0.0, jt + (bb if has_head else 0.0), "swet", 0.9)   # back band
            pl0, pl1 = sorted((x_in, x_bb))
            q += _lbox(m, max(pl0, lo_s), -0.13, 0.0, min(pl1, hi_s), 0.0, 0.6, "swet", 0.85)  # plinth block
        if has_head:
            x0, x1 = max(a - j - cw - bb, lo_s), min(b + j + cw + bb, hi_s)
            q += _lbox(m, max(a - j - cw, lo_s), -0.07, ch - 0.04, min(b + j + cw, hi_s), 0.0, ch + head_h, "sb", 1.0)
            q += _lbox(m, x0, -0.1, ch + head_h, x1, 0.0, ch + head_h + bb, "stbwe", 1.1)  # cap
        return q

    def _window_local(self, room: Room, a: float, b: float, c: Cut) -> List[Quad]:
        t = self.t
        s0, s1 = c.z0, c.z0 + c.height
        q: List[Quad] = []
        rev = room.wall
        q += _lbox(rev, a - 0.01, 0.0, s0, a, t, s1, "e", 0.8)          # reveals
        q += _lbox(rev, b, 0.0, s0, b + 0.01, t, s1, "w", 0.8)
        q += _lbox(rev, a, 0.0, s1, b, t, s1 + 0.01, "b", 0.7)
        q += _lbox(rev, a, 0.0, s0 - 0.01, b, t, s0, "t", 0.9)
        glass = getattr(c, "glass", None) or "window_cool_bright"
        G = kits.mat(glass)
        pane = box(a, t - 0.06, s0, b, t - 0.05, s1, G.tex, G.tile, faces="s")
        q += kits._flat(pane, kits.GLOW_UV)
        # mullion + transom
        mx = (a + b) / 2
        q += _lbox("metal_black", mx - 0.05, t - 0.14, s0, mx + 0.05, t - 0.06, s1, "swe")
        q += _lbox("metal_black", a, t - 0.14, s1 - c.height * 0.3 - 0.05, b, t - 0.06, s1 - c.height * 0.3 + 0.05, "stb")
        trim = room.style.get("window_trim")
        if trim and c.casing:
            m = str(trim)
            q += _lbox(m, a - 0.25, -0.2, s0 - 0.12, b + 0.25, 0.05, s0, "stbwe", 1.1)      # sill
            q += _lbox(m, a - 0.12, -0.06, s0 - 0.45, b + 0.12, 0.0, s0 - 0.12, "sbwe", 0.9)  # apron
            q += _lbox(m, a - 0.22, -0.06, s0, a, 0.0, s1 + 0.22, "swet", 1.0)               # side trims
            q += _lbox(m, b, -0.06, s0, b + 0.22, 0.0, s1 + 0.22, "swet", 1.0)
            q += _lbox(m, a, -0.06, s1, b, 0.0, s1 + 0.22, "sbt", 1.0)                        # head trim
        return q

    def build_window(self, w: dict):
        room = self.rooms[w["room"]]
        side = w["side"]
        cut = Cut(float(w["at"]), float(w.get("width", 3.0)), float(w.get("height", 2.4)),
                  z0=float(w.get("sill", 1.8)), casing=bool(w.get("trim", True)))
        cut.glass = w.get("glass")  # type: ignore[attr-defined]
        lo, hi = room.span(side)
        if cut.a < lo + 0.3 or cut.b > hi - 0.3 or cut.z0 + cut.height > room.height - 0.7:
            raise ValueError(f"window {w} does not fit in {room.id}.{side}")
        # windows belong on exterior walls only
        coord = room.side_coord(side)
        for other in self.rooms.values():
            if other is room:
                continue
            oc = other.side_coord(OPPOSITE[side])
            o0, o1 = other.span(OPPOSITE[side])
            if abs(oc - coord) <= self.t + 1e-3 and min(o1, cut.b) - max(o0, cut.a) > 0:
                print(f"   WARN window in {room.id}.{side} backs onto {other.id}", file=sys.stderr)
        self.add_cut(room.id, side, cut)
        # cool night spill from the window into the room
        inward = {"S": (0, 1), "N": (0, -1), "W": (1, 0), "E": (-1, 0)}[side]
        if side in "SN":
            px, py = cut.at, coord + inward[1] * 1.5
        else:
            px, py = coord + inward[0] * 1.5, cut.at
        self.env.lights.append(PointLight((px, py, cut.z0 + cut.height / 2), (0.62, 0.72, 1.0),
                                          float(w.get("light", 0.35)), 8.0))

    # -- floor with optional inset border ---------------------------------------
    def _build_floor(self, room: Room):
        F = kits.mat(room.floor)
        st = room.style
        bm = st.get("floor_border")
        ins, bw = float(st["floor_border_inset"]), float(st["floor_border_width"])
        x0, y0, x1, y1 = room.x0, room.y0, room.x1, room.y1
        if not bm or min(x1 - x0, y1 - y0) < 2 * (ins + bw) + 2.0:
            self.quads.append(quad_floor(x0, y0, x1, y1, 0.0, F.tex, F.tile, True))
            return
        Bm = kits.mat(str(bm))

        def ring(ax0, ay0, ax1, ay1, w, M):
            return [quad_floor(ax0, ay0, ax1, ay0 + w, 0.0, M.tex, M.tile, True),
                    quad_floor(ax0, ay1 - w, ax1, ay1, 0.0, M.tex, M.tile, True),
                    quad_floor(ax0, ay0 + w, ax0 + w, ay1 - w, 0.0, M.tex, M.tile, True),
                    quad_floor(ax1 - w, ay0 + w, ax1, ay1 - w, 0.0, M.tex, M.tile, True)]
        self.quads += ring(x0, y0, x1, y1, ins, F)
        self.quads += [_shaded(q, 0.92) for q in ring(x0 + ins, y0 + ins, x1 - ins, y1 - ins, bw, Bm)]
        self.quads.append(quad_floor(x0 + ins + bw, y0 + ins + bw, x1 - ins - bw, y1 - ins - bw, 0.0, F.tex, F.tile, True))
        self.shell_tris["floor_border"] = self.shell_tris.get("floor_border", 0) + 16

    # -- ceilings: coffers / beams -------------------------------------------------
    def _build_ceiling(self, room: Room):
        st = room.style
        style = st.get("ceiling_style", "none")
        if style not in ("coffer", "beams"):
            return
        H = room.height
        m = str(st.get("ceiling_trim") or room.ceiling)
        sp = float(st["coffer_spacing"])
        bw, bd = 0.5, 0.35
        x0, y0, x1, y1 = room.x0, room.y0, room.x1, room.y1
        lx, ly = x1 - x0, y1 - y0
        if min(lx, ly) < 4.0:
            return
        blockers = [(x, y, r) for rid, x, y, r in self.ceiling_blockers if rid == room.id]

        def lines(a0, a1, spacing, axis):
            """Evenly spaced beam lines; pick the division count (around the
            nominal spacing) whose beams clash with the fewest ceiling props."""
            n0 = max(1, int(round((a1 - a0) / spacing)))
            best = None
            for n in (n0, n0 + 1, n0 - 1, n0 + 2):
                if n < 2 or (a1 - a0) / n < 2.5:
                    continue
                ls = [a0 + (a1 - a0) * i / n for i in range(1, n)]
                clash = sum(1 for v in ls for b in blockers if abs(b[axis] - v) < b[2] + bw / 2)
                if best is None or clash < best[0]:
                    best = (clash, ls)
            return best[1] if best else []

        q: List[Quad] = []
        # beams across the short axis (both axes for coffers)
        xs = lines(x0, x1, sp, 0) if (style == "coffer" or lx >= ly) else []
        ys = lines(y0, y1, sp, 1) if (style == "coffer" or ly > lx) else []
        z0 = H - bd
        for x in xs:            # beams running along Y at fixed x
            spans = [(y0, y1)]
            for bx, by, r in blockers:
                if abs(bx - x) < r + bw / 2:
                    spans = _subtract(spans, by - r, by + r)
            for a, b in spans:
                fa = "n" if b < y1 - 1e-3 else ""
                fs = "s" if a > y0 + 1e-3 else ""
                q += _lbox(m, x - bw / 2, a, z0, x + bw / 2, b, H, "ewb" + fa + fs, 0.95)
        for y in ys:            # beams along X, split at the crossing beams (no coplanar overlap)
            spans = [(x0, x1)]
            for x in xs:
                spans = _subtract(spans, x - bw / 2, x + bw / 2)
            for bx, by, r in blockers:
                if abs(by - y) < r + bw / 2:
                    spans = _subtract(spans, bx - r, bx + r)
            for a, b in spans:
                fe = "e" if b < x1 - 1e-3 and not any(abs(b - (x - bw / 2)) < 1e-3 for x in xs) else ""
                fw = "w" if a > x0 + 1e-3 and not any(abs(a - (x + bw / 2)) < 1e-3 for x in xs) else ""
                q += _lbox(m, a, y - bw / 2, z0, b, y + bw / 2, H, "nsb" + fe + fw, 0.95)
        for x in q:
            x.subdiv = TRIM_SUBDIV
        self.quads += q
        self.shell_tris["ceiling"] = self.shell_tris.get("ceiling", 0) + sum(x.tri_count() for x in q)

    # -- visible fixtures at bake light positions ---------------------------------
    def _build_fixtures(self):
        for rid, (px, py, pz) in self.auto_lights:
            room = self.rooms[rid]
            kind = room.style.get("fixture", "auto")
            if kind == "none":
                continue
            if any(r == rid and math.hypot(x - px, y - py) < max(2.2, rr) for r, x, y, rr in self.ceiling_blockers
                   if rr >= 0.9):
                continue
            if kind == "auto":
                kind = "troffer" if room.role == "utility" else ("pendant" if room.height >= 6.5 else "dome")
            name = {"pendant": "pendant_lamp", "dome": "dome_light", "troffer": "troffer_2x4",
                    "fan": "ceiling_fan"}.get(str(kind))
            if not name or name not in kits.all_pieces():
                continue
            if kind == "fan" and room.height < 6.0:
                name = "dome_light"
            piece = kits.make(name)
            h = 90.0 if (kind == "troffer" and (room.y1 - room.y0) > (room.x1 - room.x0)) else 0.0
            qs = [q.transformed((px, py, room.height), h) for q in piece.quads]
            self.quads += qs
            self.shell_tris["fixtures"] = self.shell_tris.get("fixtures", 0) + sum(q.tri_count() for q in qs)

    def _frame(self, cx: float, cy: float, h: float, width: float, height: float, depth: float):
        """Procedural black door frame (generalises kits.doorframe_2p4x5 to any width)."""
        j = 0.15
        hw, hd = width / 2, depth / 2 + 0.04   # protrude past the wall planes (no coplanar z-fight)
        M = kits.mat("metal_black")
        qs: List[Quad] = []
        qs += box(-hw - j, -hd, 0, -hw, hd, height + j, M.tex, M.tile, faces="nsew")
        qs += box(hw, -hd, 0, hw + j, hd, height + j, M.tex, M.tile, faces="nsew")
        qs += box(-hw - j, -hd, height, hw + j, hd, height + j, M.tex, M.tile, faces="nsb")
        self.quads += [q.transformed((cx, cy, 0), h) for q in qs]
        for cp in box_collision(-hw - j, -hd, 0, -hw, hd, height + j) + box_collision(hw, -hd, 0, hw + j, hd, height + j):
            self.collision.append(cp.transformed((cx, cy, 0), h))

    def _passage_floor(self, cx: float, cy: float, h: float, width: float, height: float, depth: float, floor_mat: str, ceil_mat: str):
        F = kits.mat(floor_mat); C = kits.mat(ceil_mat)
        hw, hd = width / 2, depth / 2
        fl = quad_floor(-hw, -hd, hw, hd, 0.0, F.tex, F.tile, True)
        ce = quad_floor(-hw, -hd, hw, hd, height, C.tex, C.tile, False, shade=0.9)
        self.quads += [fl.transformed((cx, cy, 0), h), ce.transformed((cx, cy, 0), h)]

    def build_opening(self, op: dict):
        r1, r2 = self.rooms[op["rooms"][0]], self.rooms[op["rooms"][1]]
        s1, s2 = find_shared_side(r1, r2, self.t)
        cut = Cut(float(op["at"]), float(op["width"]), float(op["height"]))
        self.add_cut(r1.id, s1, cut)
        self.add_cut(r2.id, s2, cut)
        depth = abs(r1.side_coord(s1) - r2.side_coord(s2))
        mid = (r1.side_coord(s1) + r2.side_coord(s2)) / 2
        if s1 in "SN":
            cx, cy, h = cut.at, mid, 0.0
        else:
            cx, cy, h = mid, cut.at, 90.0
        self._passage_floor(cx, cy, h, cut.width, cut.height, depth, r1.floor, r1.ceiling)
        if op.get("frame", True):
            self._frame(cx, cy, h, cut.width, cut.height, depth)

    def build_portal(self, p: dict, oids: dict, text_ids: dict):
        room = self.rooms[p["room"]]
        side = p["side"]
        cut = Cut(float(p["at"]), float(p["width"]), float(p["height"]))
        self.add_cut(room.id, side, cut)
        inner = room.side_coord(side)
        outward = {"S": -1, "N": 1, "W": -1, "E": 1}[side]
        outer = inner + outward * self.t
        mid = (inner + outer) / 2
        # heading so the leaf's front (-Y) faces into the room
        if side in "SN":
            cx, cy = cut.at, mid
            h = 180.0 if side == "S" else 0.0
        else:
            cx, cy = mid, cut.at
            h = 90.0 if side == "W" else 270.0
        self._passage_floor(cx, cy, 0.0 if side in "SN" else 90.0, cut.width, cut.height, self.t, room.floor, room.ceiling)
        if p.get("frame", True):
            self._frame(cx, cy, 0.0 if side in "SN" else 90.0, cut.width, cut.height, self.t)
        # closing plane on the outside so nothing sees "out" past the leaf
        # (local +Y is the outside once the leaf heading is applied)
        D = kits.mat("wall_blue_panel")
        hw = cut.width / 2
        back = quad_wall((-hw, self.t / 2 + 0.01), (hw, self.t / 2 + 0.01), 0, cut.height, D.tex, D.tile, shade=0.6)
        self.quads.append(back.transformed((cx, cy, 0), h))
        piece = kits.make(p.get("piece", "door_leaf_2p4x5"))
        model_cfg = kits.model_cfg(self.plan['kit'], piece.name)
        oid = int(oids[p["oid_key"]])
        self.portal_entities.append({
            "line": entity_line("Portal", "wos", p["name"], PORTAL_CFG, "StaticModel", model_cfg,
                                cx, cy, 0.0, h, {"objectID": oid, "textId": int(text_ids[p["text_key"]]),
                                                  "destinationPortal": 0,
                                                  "spawnPos": [0.0, 0.0, 0.0], "spawnH": 0.0}),
            "oid": oid, "dest": int(p.get("dest_sector_id", self.plan["outer"]["sector_id"])), "pos": (cx, cy, 0.0), "name": p["name"],
        })

    def build_prop(self, pr: dict):
        piece = kits.make(pr["piece"])
        pos = (float(pr["x"]), float(pr["y"]), float(pr.get("z", 0.0)))
        h = float(pr.get("h", 0.0))
        self.quads += [q.transformed(pos, h) for q in piece.quads]
        self.collision += [c.transformed(pos, h) for c in piece.collision]
        # ceiling-mounted / tall props block shell beams and fixtures
        for r in self.rooms.values():
            if r.x0 <= pos[0] <= r.x1 and r.y0 <= pos[1] <= r.y1:
                top = pos[2] + (piece.size[2] if pos[2] < r.height - 0.5 else 0.0)
                if pos[2] >= r.height - 0.5 or top >= r.height - 0.6:
                    rad = 0.5 * math.hypot(piece.size[0], piece.size[1]) + 0.2
                    self.ceiling_blockers.append((r.id, pos[0], pos[1], rad))
                break

    def build_lights(self):
        L = self.plan.get("lighting", {})
        self.env = BakeEnv(ambient=tuple(L.get("ambient", (0.30, 0.255, 0.21))))
        col = tuple(L.get("lamp_color", (1.0, 0.9, 0.72)))
        if L.get("auto_room_light", True):
            for r in self.rooms.values():
                cx, cy = r.center()
                radius = max(r.x1 - r.x0, r.y1 - r.y0) * 0.9 + 4
                # long rooms (corridors) get a chain of lamps
                n = max(1, int(round(max(r.x1 - r.x0, r.y1 - r.y0) / 10)))
                for i in range(n):
                    f = (i + 0.5) / n
                    px = r.x0 + (r.x1 - r.x0) * (f if (r.x1 - r.x0) >= (r.y1 - r.y0) else 0.5)
                    py = r.y0 + (r.y1 - r.y0) * (f if (r.y1 - r.y0) > (r.x1 - r.x0) else 0.5)
                    self.env.lights.append(PointLight((px, py, r.height - 0.5), col, r.light_intensity, min(radius, 16)))
                    self.auto_lights.append((r.id, (px, py, r.height - 0.5)))
        for e in L.get("extra", []):
            self.env.lights.append(PointLight(tuple(e["pos"]), tuple(e.get("color", col)), e.get("intensity", 0.8), e.get("radius", 12)))

    def build(self):
        self.build_lights()
        for op in self.plan.get("openings", []):
            self.build_opening(op)
        for p in self.plan.get("portals", []):
            self.build_portal(p, self.plan["portal_oids"], self.plan["text_ids"])
        for w in self.plan.get("windows", []):
            self.build_window(w)
        for pr in self.plan.get("props", []):
            self.build_prop(pr)
        for r in self.rooms.values():
            self.build_room(r)
        for r in self.rooms.values():
            self._build_ceiling(r)
        self._build_fixtures()


# --------------------------------------------------------------------------
# shard emission
# --------------------------------------------------------------------------

def shard_kind(tex: str) -> str:
    if tex.endswith("_mask"): return "Mask"
    if tex.endswith("_plant"): return "Plant"
    if tex.endswith("_shadow"): return "Shadow"
    return "NoBlend"


def emit_sector(b: InteriorBuild, scene: str, sector_id: int, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    rel_dir = f"data/scenes/{scene}/__optimized__"
    src_label = "tools/expansion/interior_builder.py"
    derivation = {"plan": f"data/expansion/interiors/{scene}.json", "kit": b.plan["kit"],
                  "textures": "canonical .txo copies from cc_scene_lawford2/curam/stimato"}

    # 1. bake + bucket quads by (chunk, kind)
    buckets: Dict[Tuple[str, str], EggWriter] = {}
    textures: set = set()
    tri_total = 0
    for q in b.quads:
        for sq in q.subdivide(getattr(q, "subdiv", SUBDIV)):
            cx, cy = chunk_of(*[(sum(p[i] for p in sq.pts) / len(sq.pts)) for i in (0, 1)])
            key = (encode_coords(cx, cy), shard_kind(sq.tex))
            w = buckets.setdefault(key, EggWriter())
            cols = [bake_vertex(p, sq.normal_at(i), b.env) for i, p in enumerate(sq.pts)]
            if sq.shade != 1.0:
                cols = [tuple(min(1.0, c * sq.shade) for c in col) for col in cols]
            w.add_quad(sq, cols)
            textures.add(sq.tex)
            tri_total += sq.tri_count()
    # collision by chunk
    coll: Dict[str, EggWriter] = {}
    for cp in b.collision:
        cx, cy = chunk_of(sum(p[0] for p in cp.pts) / len(cp.pts), sum(p[1] for p in cp.pts) / len(cp.pts))
        coll.setdefault(encode_coords(cx, cy), EggWriter()).add_collision(cp)

    missing = copy_txo(textures, out_dir)
    if missing:
        print("  WARN missing canonical textures:", missing, file=sys.stderr)

    # 2. write shards + per-chunk lvl
    chunks = sorted({k[0] for k in buckets} | set(coll))
    shard_stats = {}
    for code in chunks:
        lines: List[str] = []
        if code in coll:
            stem = f"{rel_dir}/collision_{code}"
            coll[code].write(out_dir / f"collision_{code}.egg")
            egg_to_bam(out_dir / f"collision_{code}.egg")
            write_model_ini(out_dir / f"collision_{code}.ini", [stem], src_label, derivation)
            lines.append(static_entity("collision", f"collision_{code}", f"{stem}.ini"))
            shard_stats[f"collision_{code}"] = model_stats(out_dir / f"collision_{code}.bam")
        for kind in ("NoBlend", "Alpha", "Plant", "Mask", "Shadow"):
            w = buckets.get((code, kind))
            if w is None:
                continue
            stem = f"{rel_dir}/static_{code}_{kind}"
            w.write(out_dir / f"static_{code}_{kind}.egg")
            egg_to_bam(out_dir / f"static_{code}_{kind}.egg")
            write_model_ini(out_dir / f"static_{code}_{kind}.ini", [stem], src_label, derivation)
            lines.append(static_entity("env", f"static_{kind}", f"{stem}.ini"))
            shard_stats[f"static_{code}_{kind}"] = model_stats(out_dir / f"static_{code}_{kind}.bam")
        for pe in b.portal_entities:
            pcx, pcy = chunk_of(pe["pos"][0], pe["pos"][1])
            if encode_coords(pcx, pcy) == code:
                lines.append(pe["line"])
        write_lvl(out_dir / f"b{code}.lvl", lines)

    # 3. light sets: interior variant of the canonical Lawford values
    amb = b.env.ambient
    write_lvl(out_dir / "blightset.lvl", [
        lightset_line("LIGHTSET", (amb[0] * 0.5, amb[1] * 0.5, amb[2] * 0.5),
                      [((0.80, 0.72, 0.56), (0.3, -0.6, 0.1)), ((0.42, 0.42, 0.60), (-0.3, 0.2, -0.3)), ((0.55, 0.47, 0.40), (0.0, -0.2, 0.2))]),
        lightset_line("CHARACTERS_LIGHTSET", (0.20, 0.16, 0.12),
                      [((0.78, 0.68, 0.56), (-0.3, -0.6, -0.1)), ((0.45, 0.42, 0.55), (0.1, 0, -0.3)), ((0.55, 0.47, 0.40), (-0.3, 0, -0.1))]),
    ])
    write_ini(out_dir / "minimap.ini", {"Maps": {}, "Configuration": {"pixelsPerUnit": "1.600000"}})
    return {"chunks": chunks, "tris": tri_total, "textures": sorted(textures), "shards": shard_stats,
            "collision_polys": len(b.collision), "lights": len(b.env.lights)}


# --------------------------------------------------------------------------
# registration / integration
# --------------------------------------------------------------------------

def patch_scene_meta(scene: str, npcs: List[dict], enter_oid: int, quests: Optional[List[dict]] = None) -> bool:
    path = SCENES_META_DIR / f"{scene}.json"
    if not path.exists():
        return False
    rec = json.loads(path.read_text("utf-8"))
    by_oid = {int(n["oid"]): n for n in rec.get("npcs", [])}
    for n in npcs:
        tgt = by_oid.get(int(n["oid"]))
        if tgt is None:
            continue
        tgt["x"], tgt["y"], tgt["h"] = float(n["x"]), float(n["y"]), float(n["h"])
        if "quest_ids" in n:
            tgt["quest_ids"] = [int(q) for q in n["quest_ids"]]
        if "role" in n:
            tgt["role"] = n["role"]
    # plan quests replace same-id entries, generated flavour quests are kept
    if quests:
        by_qid = {int(q["quest_id"]): q for q in rec.get("quests", [])}
        for q in quests:
            by_qid[int(q["quest_id"])] = q
        rec["quests"] = list(by_qid.values())
    inbound = rec.setdefault("inbound_portals", [])
    if int(enter_oid) not in inbound:
        inbound.append(int(enter_oid))
    rec["interior"] = {"built_by": "tools/expansion/interior_builder.py", "plan": f"data/expansion/interiors/{scene}.json"}
    path.write_text(json.dumps(rec, indent=2) + "\n", "utf-8")
    return True


def register(plan: dict, b: InteriorBuild) -> None:
    scene = plan["scene_name"]; sid = int(plan["sector_id"])
    outer = plan["outer"]; oids = plan["portal_oids"]; tids = plan["text_ids"]
    register_sector(sid, scene)
    # interior -> outer
    for pe in b.portal_entities:
        register_portal(pe["oid"], pe["dest"])
        register_portal_spawn(pe["oid"], pe["dest"], outer["exit_spawn"]["pos"], outer["exit_spawn"]["h"],
                              note=f"{scene}:{pe['name']} -> {outer['scene_name']}")
    # outer -> interior
    register_portal(int(oids["enter"]), sid)
    register_portal_spawn(int(oids["enter"]), sid, plan["entry_spawn"]["pos"], plan["entry_spawn"]["h"],
                          note=f"{outer['scene_name']} door -> {scene}")
    register_target(int(outer["sector_id"]), sid, int(tids["enter"]))
    # texts (append only if missing)
    name = plan.get("display_name", scene)
    append_text_rows("clientText", [("", scene, name)])
    append_text_rows("gameobjectName", [(str(tids["enter"]), scene, name), (str(tids["exit"]), scene, f"Leave {name}")])
    append_text_rows("clientText", [("", scene, name)], lang="ger")
    append_text_rows("gameobjectName", [(str(tids["enter"]), scene, name), (str(tids["exit"]), scene, f"{name} verlassen")], lang="ger")
    for t in plan.get("texts", []):
        append_text_rows(t["topic"], [(str(t.get("id", "")), t.get("key", scene), t["eng"])])
        if t.get("ger"):
            append_text_rows(t["topic"], [(str(t.get("id", "")), t.get("key", scene), t["ger"])], lang="ger")
    # exterior door sidecar in the outer sector
    door = outer["door"]
    entries = [world_expander.portal_entry(
        name=f"door_{scene}", oid=int(oids["enter"]), text_id=int(tids["enter"]),
        model_cfg=kits.model_cfg(plan['kit'], door.get('piece', 'door_leaf_2p4x5')),
        x=door["x"], y=door["y"], z=door.get("z", 0.0), h=door["h"])]
    if door.get("frame", True):
        entries.append(world_expander.static_entry(f"frame_{scene}", kits.model_cfg(plan['kit'], 'doorframe_2p4x5'),
                                                   door["x"], door["y"], door.get("z", 0.0), door["h"]))
    if "sign" in outer:
        s = outer["sign"]
        entries.append(world_expander.static_entry(f"sign_{scene}", kits.model_cfg(plan['kit'], s['piece']),
                                                   s["x"], s["y"], s.get("z", 0.0), s["h"]))
    for i, d in enumerate(outer.get("dressing", [])):
        entries.append(world_expander.static_entry(f"dress_{scene}_{i}", kits.model_cfg(d.get('kit', plan['kit']), d['piece']),
                                                   d["x"], d["y"], d.get("z", 0.0), d.get("h", 0.0)))
    entries += world_expander.object_entries(outer.get("objects", []), int(outer["sector_id"]), plan["kit"])
    world_expander.write_sidecar(outer["scene_name"], entries)
    # interactive objects inside the interior go into the interior's own sidecar
    inner = world_expander.object_entries(plan.get("objects", []), sid, plan["kit"])
    if inner:
        world_expander.write_sidecar(scene, inner)
    patch_scene_meta(scene, plan.get("npcs", []), int(oids["enter"]), plan.get("quests"))


# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--no-register", action="store_true", help="only write geometry")
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text("utf-8"))
    scene = plan["scene_name"]
    b = InteriorBuild(plan)
    b.build()
    out_dir = SCENES_DIR / scene / "__optimized__"
    st = emit_sector(b, scene, int(plan["sector_id"]), out_dir)
    print(f"== {scene} (sector {plan['sector_id']}) -> {rel(out_dir)}")
    print(f"   chunks={st['chunks']} tris={st['tris']} collision_polys={st['collision_polys']} lights={st['lights']}")
    print(f"   textures={len(st['textures'])}: {', '.join(st['textures'])}")
    for k, v in st["shards"].items():
        print(f"   {k:32s} {v}")
    if not a.no_register:
        register(plan, b)
        print("   registered: scenes.ini, portalToSector.ini, targetsForSector.ini, portal_spawns.json, texts, sidecar, scenes_meta")
    report = {"scene": scene, "sector_id": plan["sector_id"], **st,
              "portals": [{k: v for k, v in pe.items() if k != "line"} for pe in b.portal_entities]}
    (Path(a.plan).parent / f"{scene}.build.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
