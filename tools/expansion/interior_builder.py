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

    def side_coord(self, side: str) -> float:
        return {"S": self.y0, "N": self.y1, "W": self.x0, "E": self.x1}[side]

    def span(self, side: str) -> Tuple[float, float]:
        return (self.x0, self.x1) if side in "SN" else (self.y0, self.y1)

    def center(self) -> Tuple[float, float]:
        return ((self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2)


@dataclass
class Cut:
    at: float; width: float; height: float

    @property
    def a(self): return self.at - self.width / 2

    @property
    def b(self): return self.at + self.width / 2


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
# geometry generation
# --------------------------------------------------------------------------

class InteriorBuild:
    def __init__(self, plan: dict):
        self.plan = plan
        self.t = float(plan.get("wall_thickness", 0.4))
        self.rooms: Dict[str, Room] = {}
        for r in plan["rooms"]:
            self.rooms[r["id"]] = Room(r["id"], r["x0"], r["y0"], r["x1"], r["y1"], r["height"],
                                       r["wall"], r.get("skirting"), r.get("cornice"), r["floor"], r["ceiling"],
                                       r.get("light_intensity", 0.8))
        self.cuts: Dict[Tuple[str, str], List[Cut]] = {}
        self.quads: List[Quad] = []
        self.collision: List[CollisionPoly] = []
        self.portal_entities: List[dict] = []
        self.env = BakeEnv()
        self.stats: Dict[str, object] = {}

    # -- cuts --------------------------------------------------------------
    def add_cut(self, room: str, side: str, cut: Cut):
        self.cuts.setdefault((room, side), []).append(cut)

    def _walk(self, room: Room, side: str) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        """Start/end points walking clockwise so quad fronts face inward."""
        if side == "S": return (room.x1, room.y0), (room.x0, room.y0)
        if side == "W": return (room.x0, room.y0), (room.x0, room.y1)
        if side == "N": return (room.x0, room.y1), (room.x1, room.y1)
        return (room.x1, room.y1), (room.x1, room.y0)

    def _wall_strip(self, p0, p1, z0, z1, room: Room, u_off: float, skirting: bool, cornice: bool):
        out = []
        z = z0
        if skirting and room.skirting and z0 < 0.4:
            S = kits.mat(room.skirting)
            out.append(quad_wall(p0, p1, z0, 0.4, S.tex, S.tile, shade=0.85, u_offset=u_off))
            z = 0.4
        top = z1 - (0.5 if (cornice and room.cornice) else 0.0)
        W = kits.mat(room.wall)
        if top > z:
            out.append(quad_wall(p0, p1, z, top, W.tex, W.tile, u_offset=u_off))
        if cornice and room.cornice:
            C = kits.mat(room.cornice)
            out.append(quad_wall(p0, p1, top, z1, C.tex, C.tile, shade=1.05, u_offset=u_off))
        return out

    def build_room(self, room: Room):
        F = kits.mat(room.floor); Cl = kits.mat(room.ceiling)
        self.quads.append(quad_floor(room.x0, room.y0, room.x1, room.y1, 0.0, F.tex, F.tile, True))
        self.quads.append(quad_floor(room.x0, room.y0, room.x1, room.y1, room.height, Cl.tex, Cl.tile, False, shade=0.9))
        for side in "SWNE":
            (sx, sy), (ex, ey) = self._walk(room, side)
            along = "x" if side in "SN" else "y"
            start = sx if along == "x" else sy
            end = ex if along == "x" else ey
            direction = 1 if end > start else -1
            cuts = sorted(self.cuts.get((room.id, side), []), key=lambda c: c.at * direction)

            def pt(c):
                return (c, sy) if along == "x" else (sx, c)

            cur = start
            for c in cuts:
                lo, hi = (c.a, c.b) if direction > 0 else (c.b, c.a)
                if (lo - cur) * direction > 1e-4:
                    self.quads += self._wall_strip(pt(cur), pt(lo), 0, room.height, room, abs(cur - start), True, True)
                    self.collision.append(CollisionPoly([(*pt(cur), 0), (*pt(lo), 0), (*pt(lo), room.height), (*pt(cur), room.height)]))
                # lintel above the opening
                if room.height - c.height > 0.05:
                    self.quads += self._wall_strip(pt(lo), pt(hi), c.height, room.height, room, abs(lo - start), False, True)
                    self.collision.append(CollisionPoly([(*pt(lo), c.height), (*pt(hi), c.height), (*pt(hi), room.height), (*pt(lo), room.height)]))
                cur = hi
            if (end - cur) * direction > 1e-4:
                self.quads += self._wall_strip(pt(cur), pt(end), 0, room.height, room, abs(cur - start), True, True)
                self.collision.append(CollisionPoly([(*pt(cur), 0), (*pt(end), 0), (*pt(end), room.height), (*pt(cur), room.height)]))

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
        model_cfg = f"data/models/world/indoor/{self.plan['kit']}/{piece.name}.ini"
        oid = int(oids[p["oid_key"]])
        self.portal_entities.append({
            "line": entity_line("Portal", "wos", p["name"], PORTAL_CFG, "StaticModel", model_cfg,
                                cx, cy, 0.0, h, {"objectID": oid, "textId": int(text_ids[p["text_key"]]),
                                                  "destinationPortal": 0,
                                                  "spawnPos": [0.0, 0.0, 0.0], "spawnH": 0.0}),
            "oid": oid, "dest": int(p["dest_sector_id"]), "pos": (cx, cy, 0.0), "name": p["name"],
        })

    def build_prop(self, pr: dict):
        piece = kits.make(pr["piece"])
        pos = (float(pr["x"]), float(pr["y"]), float(pr.get("z", 0.0)))
        h = float(pr.get("h", 0.0))
        self.quads += [q.transformed(pos, h) for q in piece.quads]
        self.collision += [c.transformed(pos, h) for c in piece.collision]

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
        for e in L.get("extra", []):
            self.env.lights.append(PointLight(tuple(e["pos"]), tuple(e.get("color", col)), e.get("intensity", 0.8), e.get("radius", 12)))

    def build(self):
        self.build_lights()
        for op in self.plan.get("openings", []):
            self.build_opening(op)
        for p in self.plan.get("portals", []):
            self.build_portal(p, self.plan["portal_oids"], self.plan["text_ids"])
        for r in self.rooms.values():
            self.build_room(r)
        for pr in self.plan.get("props", []):
            self.build_prop(pr)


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
        for sq in q.subdivide(SUBDIV):
            cx, cy = chunk_of(*[(sum(p[i] for p in sq.pts) / 4) for i in (0, 1)])
            key = (encode_coords(cx, cy), shard_kind(sq.tex))
            w = buckets.setdefault(key, EggWriter())
            cols = [bake_vertex(p, sq.normal, b.env) for p in sq.pts]
            if sq.shade != 1.0:
                cols = [tuple(min(1.0, c * sq.shade) for c in col) for col in cols]
            w.add_quad(sq, cols)
            textures.add(sq.tex)
            tri_total += 2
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
        model_cfg=f"data/models/world/indoor/{plan['kit']}/{door.get('piece', 'door_leaf_2p4x5')}.ini",
        x=door["x"], y=door["y"], z=door.get("z", 0.0), h=door["h"])]
    if door.get("frame", True):
        entries.append(world_expander.static_entry(f"frame_{scene}", f"data/models/world/indoor/{plan['kit']}/doorframe_2p4x5.ini",
                                                   door["x"], door["y"], door.get("z", 0.0), door["h"]))
    if "sign" in outer:
        s = outer["sign"]
        entries.append(world_expander.static_entry(f"sign_{scene}", f"data/models/world/indoor/{plan['kit']}/{s['piece']}.ini",
                                                   s["x"], s["y"], s.get("z", 0.0), s["h"]))
    for i, d in enumerate(outer.get("dressing", [])):
        entries.append(world_expander.static_entry(f"dress_{scene}_{i}", f"data/models/world/indoor/{plan['kit']}/{d['piece']}.ini",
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
