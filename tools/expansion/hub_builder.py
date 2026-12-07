#!/usr/bin/env python3
"""Map-conformant hub generator: rebuilds a city hub sector at its real world
coordinates from its city-map blueprint (``citymap.py`` output).

    python3 tools/expansion/hub_builder.py build Lawford
    python3 tools/expansion/hub_builder.py build Lawford hub_curam_lawford_ij   # build together -> gates between them
    python3 tools/expansion/hub_builder.py build all
    python3 tools/expansion/hub_builder.py build Lawford --chunks 80027fe8,80037fe8 --no-dress
    options: --no-dress  --no-interiors (do not re-run interior_builder for wired plans)
             --jobs N (worker processes, default cpu-1)  --no-register

Pipeline (see docs/expansion/06_hub_generation.md):

1. ground (hub_ground): class raster -> 2-unit world grid -> merged textured
   quads, curbs, skirts, lane markings, crossings, parking bays, rock /
   boundary-ridge heightfields, wall collision along every non-walkable edge;
2. buildings: every footprint of ``<scene>.buildings.json`` through
   ``facades.build_building`` (owned by the facade generator), with the
   blueprint doors attached to their building;
3. doors: doors whose target interior has geometry are wired as Portals via
   the interior plan's ``outer`` block (re-pointed here, then
   ``interior_builder.py`` writes the hub-side door sidecar and the exit
   portal); other doors get a baked door + frame + sign, no portal;
4. dressing (hub_dress / hub_props): lamps, trees, furniture, cars ... baked
   into the chunk shards (canonical props keep their original vertex colours);
5. hub boundary: barriers where roads leave the hub, gates (Portal) at
   road crossings into another *built* hub, plus the Downtown link to the
   playable ``cc_scene_lawford2``;
6. bake + emit per 80x80 chunk in parallel: ``static_<code>_<Kind>_<n>.bam``
   (+ ``static_<code>_<Kind>.ini``), ``collision_<code>.bam``,
   ``b<code>.lvl``, ``blightset.lvl`` (copied from cc_scene_lawford2),
   ``minimap.ini``, ``.txo`` copies;
7. registration: scenes.ini entry check, spawn point (``hub_spawns.json``
   for the server's start-sector override), scene-meta NPC positions, gate
   portals / spawns / texts, interior wiring + targetsForSector cleanup.
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing as mp
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import hub_ground as hg  # noqa: E402
from sm_common import (CollisionPoly, EXPANSION_DIR, PointLight, Quad, REPO_ROOT, SCENES_DIR, SCENES_META_DIR,  # noqa: E402
                       WORLD_SIZE, append_text_rows, chunk_of, copy_txo, encode_coords, entity_line,
                       materialize_ini, read_config, register_portal, register_portal_spawn, rel, static_entity,
                       write_ini, write_lvl, write_model_ini, SCENES_INC, SCENES_INI, TARGETS_INC, TARGETS_INI,
                       PORTAL_INC, PORTAL_INI, PORTAL_SPAWNS_JSON,
                       BAKE_LUM_MAX, BAKE_LUM_MIN)

CITYMAP_DIR = EXPANSION_DIR / "citymap"
INTERIORS_DIR = EXPANSION_DIR / "interiors"
HUB_SPAWNS_JSON = EXPANSION_DIR / "hub_spawns.json"
GATE_MODEL_DIR = REPO_ROOT / "data" / "models" / "world" / "outdoor" / "hub_gates"
PORTAL_CFG = "data/gameobjects/Portal.ini"
SRC_LABEL = "tools/expansion/hub_builder.py"

ALL_HUBS = ["Lawford", "hub_curam_lawford_ij", "Curam", "Stimato", "hub_curam_p", "hub_curam_q", "hub_dockside",
            "hub_lawford_q", "hub_stimato_p", "hub_curam_stimato_hk", "hub_lawford_hk_stimato_ij",
            "hub_curam_lawford_stimato_lmn"]

# hand decisions per hub (everything else is derived from the blueprint)
HUB_CONFIG: Dict[str, dict] = {
    "Lawford": {
        "style": "desert",
        # the Strip plaza (fountain promenade east of the boulevard), west end
        "spawn": {"pos": [150.0, -1437.0, 0.0], "h": 90.0},
        # cc_scene_lawford2 (the playable canonical Lawford) <-> this hub
        "downtown_link": {"crossing": [408.0, -1014.0], "text_id": 40300, "oid": 92131001,
                          "lawford2_door": {"x": -134.75, "y": 86.0, "h": 90.0, "oid": 92124001, "text_id": 40301},
                          "lawford2_spawn": {"pos": [-130.5, 86.0, 0.0], "h": 270.0}},
    },
    "hub_curam_lawford_ij": {"style": "green"},
}

BIG_VENUE = re.compile(r"casino|hotel|multiplex|bowling|palace|stadium|club|bank|cinema|pictures|retirement", re.I)

# lighting: warm Lawford dusk (vertex bake) -- matches the canonical envelope
ENV_DESERT = {"ambient": (0.34, 0.285, 0.235), "sky": (0.10, 0.10, 0.13), "sun_dir": (-0.62, 0.30, 0.55),
              "sun": (0.34, 0.24, 0.14)}
ENV_GREEN = {"ambient": (0.33, 0.30, 0.26), "sky": (0.11, 0.12, 0.14), "sun_dir": (-0.55, 0.35, 0.60),
             "sun": (0.30, 0.24, 0.16)}


def log(*a):
    print(*a, flush=True)


# ==========================================================================
# hub data
# ==========================================================================

class Hub:
    def __init__(self, scene: str):
        import citymap
        self.scene = scene
        self.bp = json.loads((CITYMAP_DIR / f"{scene}.blueprint.json").read_text("utf-8"))
        self.buildings = json.loads((CITYMAP_DIR / f"{scene}.buildings.json").read_text("utf-8"))["buildings"]
        self.cls = citymap.load_class_png(CITYMAP_DIR / f"{scene}.classes.png")
        self.sector_id = int(self.bp["hub"]["sector_id"])
        self.cfg = HUB_CONFIG.get(scene, {})
        style = self.cfg.get("style") or self._auto_style()
        self.style_name = style
        self.style = hg.DESERT_STYLE if style == "desert" else hg.GREEN_STYLE
        self.seed = sum(ord(c) for c in scene) * 7919
        self.grid = hg.build_grid(self.bp, self.cls, self.buildings, self.seed, self.style)

    def _auto_style(self) -> str:
        a = self.bp["classes"]["area_world"]
        tot = sum(v for k, v in a.items() if k not in ("void", "outside")) or 1
        return "desert" if (a.get("sand", 0) + a.get("rock", 0)) / tot > 0.15 else "green"


def interior_plans() -> Dict[str, Tuple[Path, dict]]:
    out = {}
    for p in sorted(INTERIORS_DIR.glob("*.json")):
        if p.name.endswith(".build.json"):
            continue
        plan = json.loads(p.read_text("utf-8"))
        out[plan["scene_name"]] = (p, plan)
    return out


def interior_has_geometry(scene: str) -> bool:
    return any((SCENES_DIR / scene / "__optimized__").glob("b*.lvl"))


def resolve_doors(hub: Hub) -> List[dict]:
    plans = interior_plans()
    byid = {b["id"]: b for b in hub.buildings}
    doors = []
    for d in hub.bp["doors"]:
        if d.get("door_world") is None or d.get("building_id") is None:
            continue
        hx, hy = -math.sin(math.radians(d["heading_deg"])), math.cos(math.radians(d["heading_deg"]))
        b = byid.get(d["building_id"])
        big = bool(BIG_VENUE.search(d["name"] or "")) or (b is not None and b["area"] > 3000)
        tgt = d.get("target") or {}
        scene = tgt.get("scene")
        rec = {
            "id": d["id"], "name": d["name"], "text_id": d["text_id"], "kind": d["kind"],
            "x": d["door_world"][0], "y": d["door_world"][1], "heading": d["heading_deg"], "facing": (hx, hy),
            "building_id": d["building_id"], "width": 4.0 if big else 2.4,
            "piece": "door_leaf_double_4x5" if big else "door_leaf_2p4x5",
            "target_scene": scene, "target_sector": tgt.get("sector_id"),
            "inbound": (tgt.get("target_inbound_portals") or tgt.get("portal_oids") or [None])[0],
            "plan": None,
        }
        if scene in plans and interior_has_geometry(scene):
            rec["plan"] = str(plans[scene][0])
        doors.append(rec)
    return doors


# ==========================================================================
# buildings (facades.py owns the facade generator)
# ==========================================================================

def build_buildings(hub: Hub, doors: List[dict]):
    """Every footprint through facades.build_building.  Doors are moved onto
    the facade's final ``door_spots`` (the facade snaps/slides a door onto a
    flush wall), so door models / Portals sit exactly on the wall plane."""
    import facades
    out_q, out_c, out_l, out_props = [], [], [], []
    by_b: Dict[int, List[dict]] = {}
    for d in doors:
        by_b.setdefault(d["building_id"], []).append(d)
    fails = 0
    for rec in hub.buildings:
        poly = [tuple(p) for p in rec["polygon"]]
        bdoors = by_b.get(rec["id"], [])
        try:
            style = facades.pick_style(hub.scene, rec)
            m = facades.build_building(poly, float(rec["height"]), style=style, roof=rec.get("roof_type", "flat"),
                                       roof_rgb=rec.get("roof_rgb", (128, 128, 128)), seed=int(rec["id"]),
                                       doors=[{"x": d["x"], "y": d["y"], "heading": d["heading"], "width": d["width"]}
                                              for d in bdoors], ground_z=0.0)
        except Exception as ex:  # keep going: report, fall back to a plain box
            fails += 1
            log(f"  WARN facades.build_building failed for building {rec['id']}: {ex!r}")
            m = _fallback_building(poly, float(rec["height"]))
        spots = list(getattr(m, "door_spots", []) or [])
        for d in bdoors:
            if not spots:
                break
            sp = min(spots, key=lambda q: math.hypot(q["x"] - d["x"], q["y"] - d["y"]))
            spots.remove(sp)
            d["shift"] = round(math.hypot(sp["x"] - d["x"], sp["y"] - d["y"]), 2)
            d["blueprint_xy"] = (d["x"], d["y"])
            # facades reports the door MODEL heading (front -Y outward) = blueprint
            # facing heading + 180; take whichever reading matches the blueprint facing
            hs = float(sp["heading"]) % 360.0
            def adiff(a, b):
                return abs((a - b + 180.0) % 360.0 - 180.0)
            hb = (hs + 180.0) % 360.0 if adiff(hs + 180.0, d["heading"]) <= adiff(hs, d["heading"]) else hs
            d["x"], d["y"], d["heading"] = float(sp["x"]), float(sp["y"]), hb
            d["facing"] = (-math.sin(math.radians(d["heading"])), math.cos(math.radians(d["heading"])))
            d["style"] = getattr(m, "style", "")
        out_q += m.quads
        out_c += m.collision
        out_l += list(m.lights)
        out_props += list(m.props)
    return out_q, out_c, out_l, out_props, fails


def _seg_hit(p, q, a, b) -> bool:
    """2D segment p-q intersects segment a-b."""
    def cr(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    d1, d2, d3, d4 = cr(a, b, p), cr(a, b, q), cr(p, q, a), cr(p, q, b)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def door_clear(x, y, facing, walls, depth: float = 3.0) -> bool:
    """Is the approach in front of a door (``depth`` units, door width ~2)
    free of wall collision?"""
    fx, fy = facing
    tx, ty = -fy, fx
    for off in (-0.8, 0.0, 0.8):
        p = (x + fx * 0.3 + tx * off, y + fy * 0.3 + ty * off)
        q = (x + fx * depth + tx * off, y + fy * depth + ty * off)
        for a, b in walls:
            if _seg_hit(p, q, a, b):
                return False
    return True


def check_door_reachability(doors: List[dict], collision: List[CollisionPoly]) -> List[str]:
    """Doors in narrow notches: if a wall stands < 3 u in front, slide the door
    along its facade (up to 4 u) to a clear spot; report what was done."""
    walls = []
    for c in collision:
        zs = [p[2] for p in c.pts]
        if min(zs) > 3.0 or max(zs) < 0.5:
            continue
        xy = sorted({(round(p[0], 3), round(p[1], 3)) for p in c.pts})
        if len(xy) >= 2:
            a = min(xy); b = max(xy, key=lambda v: (v[0] - a[0]) ** 2 + (v[1] - a[1]) ** 2)
            walls.append((a, b))
    notes = []
    for d in doors:
        near = [w for w in walls if min(math.hypot(w[0][0] - d["x"], w[0][1] - d["y"]),
                                         math.hypot(w[1][0] - d["x"], w[1][1] - d["y"])) < 40]
        if door_clear(d["x"], d["y"], d["facing"], near):
            continue
        fx, fy = d["facing"]; tx, ty = -fy, fx
        moved = False
        for k in (1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 4.0, -4.0):
            x, y = d["x"] + tx * k, d["y"] + ty * k
            if door_clear(x, y, d["facing"], near):
                d["x"], d["y"] = x, y
                notes.append(f"door {d['id']} {d['name']!r}: wall < 3 u in front, slid {k:+.0f} u along the facade")
                moved = True
                break
        if not moved:
            d["blocked"] = True
            notes.append(f"door {d['id']} {d['name']!r}: wall < 3 u in front, no clear spot within 4 u (kept)")
    return notes


def _fallback_building(poly, height):
    import kits
    from geom import poly as gpoly
    from facades import BuildingMesh
    W = kits.mat("wall_plaster"); R = kits.mat("roof")
    m = BuildingMesh()
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        pts = [(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], height), (a[0], a[1], height)]
        m.quads.append(gpoly(pts, W.tex, W.tile))
        m.collision.append(CollisionPoly(list(pts)))
    return m


# ==========================================================================
# custom pieces: road barrier, hub gate model
# ==========================================================================

def barrier_quads(p0, p1) -> Tuple[List[Quad], List[CollisionPoly]]:
    """Row of concrete jersey barriers (red/white reflector band) from p0 to p1."""
    from geom import poly as gpoly
    q: List[Quad] = []
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    if L < 1:
        return q, []
    d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
    n = (-d[1], d[0])
    nseg = max(1, int(round(L / 4.0)))
    for i in range(nseg):
        a = i * L / nseg + 0.15; b = (i + 1) * L / nseg - 0.15
        A = (p0[0] + d[0] * a, p0[1] + d[1] * a); B = (p0[0] + d[0] * b, p0[1] + d[1] * b)
        prof = [(0.75, 0.0), (0.55, 0.35), (0.25, 1.1), (0.25, 1.9)]   # half-width, z
        for side in (1, -1):
            for (w0, z0), (w1, z1) in zip(prof, prof[1:]):
                pa0 = (A[0] + n[0] * w0 * side, A[1] + n[1] * w0 * side, z0)
                pb0 = (B[0] + n[0] * w0 * side, B[1] + n[1] * w0 * side, z0)
                pa1 = (A[0] + n[0] * w1 * side, A[1] + n[1] * w1 * side, z1)
                pb1 = (B[0] + n[0] * w1 * side, B[1] + n[1] * w1 * side, z1)
                pts = [pa0, pb0, pb1, pa1] if side == -1 else [pb0, pa0, pa1, pb1]
                tex = "paint_red01" if (z0 >= 1.1 and (i % 2 == 0)) else ("paint_cream01" if z0 >= 1.1 else "wall_concrete05")
                q.append(gpoly(pts, tex, 4.0))
        top = [(A[0] - n[0] * 0.25, A[1] - n[1] * 0.25, 1.9), (B[0] - n[0] * 0.25, B[1] - n[1] * 0.25, 1.9),
               (B[0] + n[0] * 0.25, B[1] + n[1] * 0.25, 1.9), (A[0] + n[0] * 0.25, A[1] + n[1] * 0.25, 1.9)]
        q.append(gpoly(top, "wall_concrete05", 4.0))
        for E, s in ((A, -1), (B, 1)):
            cap = [(E[0] + n[0] * w * sg, E[1] + n[1] * w * sg, z) for (w, z), sg in
                   [((0.75, 0.0), -1), ((0.75, 0.0), 1), ((0.25, 1.9), 1), ((0.25, 1.9), -1)]]
            if s < 0:
                cap = cap[::-1]
            cq = gpoly(cap, "wall_concrete05", 4.0)
            if (cq.normal[0] * d[0] + cq.normal[1] * d[1]) * s < 0:
                cq = gpoly(cap[::-1], "wall_concrete05", 4.0)
            q.append(cq)
    return q, []


def gate_model(width: float) -> str:
    """Hub gate: two lit pylons and an overhead sign band across a road of
    ``width``; a ``collision`` polygon spans the carriageway (Portal model).
    Origin = road centre on the gate line, front (-Y) faces the traveller."""
    import kits
    from sm_common import EggWriter, bake_vertex, BakeEnv, box, egg_to_bam
    w = max(8.0, math.ceil(width / 2.0) * 2.0)
    name = f"gate_road_{int(w)}"
    egg = GATE_MODEL_DIR / f"{name}.egg"
    ini = GATE_MODEL_DIR / f"{name}.ini"
    if (GATE_MODEL_DIR / f"{name}.bam").exists() and ini.exists():
        return rel(ini)
    hw = w / 2 + 1.2
    q: List[Quad] = []
    for sx in (-1, 1):
        cx = sx * hw
        q += box(cx - 0.8, -0.8, 0, cx + 0.8, 0.8, 9.5, "wall_casino_tower02", 4.0, faces="nsewt")
        q += box(cx - 0.85, -0.85, 7.6, cx + 0.85, 0.85, 8.2, "lightband_1_bright", 1.0, faces="nsew")
        q += box(cx - 1.0, -1.0, 0, cx + 1.0, 1.0, 0.6, "wall_concrete05", 4.0, faces="nsewt")
    q += box(-hw - 0.8, -0.5, 9.5, hw + 0.8, 0.5, 11.3, "panel_shop01", 4.0, faces="nsewtb")
    q += box(-hw + 0.5, -0.56, 9.85, hw - 0.5, 0.56, 10.95, "wall_casino_tower07_bright", 6.0, faces="ns")
    env = BakeEnv(ambient=(0.45, 0.40, 0.34), sky=(0.15, 0.15, 0.15))
    wr = EggWriter()
    for qq in q:
        for sq in qq.subdivide(4.0):
            wr.add_quad(sq, [bake_vertex(p, sq.normal_at(i), env) for i, p in enumerate(sq.pts)])
    wr.add_collision(CollisionPoly([(-w / 2, 0.0, 0.0), (w / 2, 0.0, 0.0), (w / 2, 0.0, 6.0), (-w / 2, 0.0, 6.0)]))
    wr.write(egg)
    copy_txo({qq.tex for qq in q}, GATE_MODEL_DIR)
    egg_to_bam(egg)
    write_model_ini(ini, [rel(GATE_MODEL_DIR / name)], SRC_LABEL, {"piece": f"hub gate for a {w:.0f}-unit road"})
    return rel(ini)


# ==========================================================================
# gates / barriers at the hub boundary
# ==========================================================================

def built_hubs(extra: Sequence[str]) -> set:
    out = set(extra)
    for s in ALL_HUBS:
        if (SCENES_DIR / s / "__optimized__" / "hub.json").exists():
            out.add(s)
    return out


def road_exit_runs(g: hg.Grid) -> List[Tuple[Tuple[float, float], Tuple[float, float]]]:
    """Runs of road/parking cells touching the outside (or a ridge)."""
    def pred(ka, kb, ia, ib):
        return "r" if (ka in (hg.K_ROAD, hg.K_PARKING) and kb in (hg.K_OUT, hg.K_RIDGE)) else None
    return [(p0, p1) for p0, p1, k, s in hg._edge_runs(g, pred)]


def plan_boundary(hub: Hub, peers: set) -> Tuple[List[dict], List[Tuple]]:
    """Returns gates [{x, y, h, width, to_scene, crossing}] and barrier runs."""
    g = hub.grid
    ov = json.loads((CITYMAP_DIR / "citymap_overview.json").read_text("utf-8"))
    crossings = []
    for adj in ov["adjacency"]:
        if hub.scene not in (adj["a"], adj["b"]):
            continue
        other = adj["b"] if adj["a"] == hub.scene else adj["a"]
        for c in adj.get("road_crossings", []):
            crossings.append((other, c))
    link = hub.cfg.get("downtown_link")
    runs = road_exit_runs(g)
    gates, barriers = [], []
    used = set()
    for p0, p1 in runs:
        mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        best = None
        for other, c in crossings:
            dd = math.hypot(c["x"] - mid[0], c["y"] - mid[1])
            if dd < max(30.0, L) and (best is None or dd < best[0]):
                best = (dd, other, c)
        d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        inward = (-d[1], d[0])          # p0->p1 has the road cell on the left
        gate = None
        if best and L >= 6:
            _, other, c = best
            if other in peers and (other, c["x"], c["y"]) not in used:
                gate = {"to_scene": other, "crossing": [c["x"], c["y"]], "kind": "hub"}
            elif link and math.hypot(link["crossing"][0] - c["x"], link["crossing"][1] - c["y"]) < 4 and "link" not in used:
                gate = {"to_scene": "cc_scene_lawford2", "crossing": list(link["crossing"]), "kind": "downtown"}
                used.add("link")
            if gate:
                used.add((other, c["x"], c["y"]))
        if gate and L >= 6:
            gx, gy = mid[0] + inward[0] * 3.0, mid[1] + inward[1] * 3.0
            # front (-Y) faces the traveller coming from inside: -Y -> inward
            from hub_props import heading_front
            gate.update({"x": gx, "y": gy, "h": heading_front(*inward), "width": L,
                         "spawn": [mid[0] + inward[0] * 12.0, mid[1] + inward[1] * 12.0, 0.0],
                         "spawn_h": math.degrees(math.atan2(-inward[0], inward[1])) % 360.0})
            gates.append(gate)
        else:
            barriers.append((p0, p1, inward))
    return gates, barriers


_HUB_CACHE: Dict[str, "Hub"] = {}


def resolve_gate_targets(hub: "Hub", gates: List[dict], barriers: list):
    """A hub gate is kept only if the neighbour hub has a matching road end
    (its arrival spawn); otherwise that road end gets a barrier instead."""
    keep = []
    for gt in gates:
        if gt["kind"] != "hub":
            keep.append(gt)
            continue
        other = gt["to_scene"]
        try:
            oh = _HUB_CACHE.get(other) or Hub(other)
            _HUB_CACHE[other] = oh
            og, _ = plan_boundary(oh, {hub.scene})
        except Exception as ex:
            log(f"   WARN gate to {other}: {ex!r}")
            og = []
        tgt = min(og, key=lambda o: math.hypot(o["crossing"][0] - gt["crossing"][0], o["crossing"][1] - gt["crossing"][1]),
                  default=None)
        if tgt is None or math.hypot(tgt["crossing"][0] - gt["crossing"][0], tgt["crossing"][1] - gt["crossing"][1]) > 60:
            log(f"   gate to {other} at ({gt['x']:.0f},{gt['y']:.0f}) dropped: no matching road end there -> barrier")
            hw = gt["width"] / 2
            h = math.radians(gt["h"])
            d = (math.cos(h), math.sin(h))                 # along the road end (local +X)
            inward = (-math.sin(h) * -1, math.cos(h) * -1)  # front (-Y) direction
            cx, cy = gt["x"] - inward[0] * 3.0, gt["y"] - inward[1] * 3.0
            barriers.append(((cx - d[0] * hw, cy - d[1] * hw), (cx + d[0] * hw, cy + d[1] * hw), inward))
            continue
        gt["_target"] = (oh, tgt)
        keep.append(gt)
    return keep, barriers


def gate_oid(sector_id: int, idx: int) -> int:
    return 92000000 + (sector_id % 1000) * 1000 + idx


# ==========================================================================
# spawn / NPCs
# ==========================================================================

def choose_spawn(hub: Hub, doors: List[dict]) -> dict:
    g = hub.grid
    if "spawn" in hub.cfg:
        s = hub.cfg["spawn"]
        if g.kind_at(s["pos"][0], s["pos"][1]) in hg.WALKABLE:
            return {"pos": list(s["pos"]), "h": s["h"]}
    from scipy import ndimage
    best = None
    for k in (hg.K_PLAZA, hg.K_SIDEWALK, hg.K_GRASS, hg.K_SAND):
        lab, n = ndimage.label(g.kind == k)
        if not n:
            continue
        sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1))
        i = int(np.argmax(sizes)) + 1
        edt = ndimage.distance_transform_edt(lab == i)
        iy, ix = np.unravel_index(np.argmax(edt), edt.shape)
        x, y = g.center(iy, ix)
        best = {"pos": [round(x, 2), round(y, 2), 0.0], "h": 0.0}
        break
    return best or {"pos": [0.0, 0.0, 0.0], "h": 0.0}


def walkable_near(g: hg.Grid, x: float, y: float, r: float = 30.0, avoid: Sequence[Tuple[float, float, float]] = ()) -> Tuple[float, float]:
    best = None
    for k in range(0, int(r / hg.G)):
        for a in range(0, 360, 20):
            px = x + math.cos(math.radians(a)) * k * hg.G
            py = y + math.sin(math.radians(a)) * k * hg.G
            if g.kind_at(px, py) in (hg.K_PLAZA, hg.K_SIDEWALK) and all(math.hypot(px - ax, py - ay) > ar for ax, ay, ar in avoid):
                return px, py
            if best is None and g.kind_at(px, py) in hg.WALKABLE:
                best = (px, py)
    return best or (x, y)


# ==========================================================================
# bake + emit (worker side)
# ==========================================================================

def bake_color(p, n, env, lights) -> Tuple[float, float, float]:
    r, g, b = env["ambient"]
    nz = n[2]
    if nz > 0:
        s = env["sky"]
        r += s[0] * nz; g += s[1] * nz; b += s[2] * nz
    sd = env["sun_dir"]
    ndl = n[0] * sd[0] + n[1] * sd[1] + n[2] * sd[2]
    if ndl > 0:
        sc = env["sun"]
        r += sc[0] * ndl; g += sc[1] * ndl; b += sc[2] * ndl
    for (lx, ly, lz, cr, cg, cb, inten, rad) in lights:
        dx, dy, dz = lx - p[0], ly - p[1], lz - p[2]
        d2 = dx * dx + dy * dy + dz * dz
        if d2 >= rad * rad or d2 < 1e-8:
            continue
        dist = math.sqrt(d2)
        k = (n[0] * dx + n[1] * dy + n[2] * dz) / dist
        k = max(0.0, k * 0.75 + 0.25)
        att = (1.0 - dist / rad) ** 1.5
        k *= inten * att
        r += cr * k; g += cg * k; b += cb * k
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if lum > BAKE_LUM_MAX:
        s = BAKE_LUM_MAX / lum; r, g, b = r * s, g * s, b * s
    elif 0 < lum < BAKE_LUM_MIN:
        s = BAKE_LUM_MIN / lum; r, g, b = r * s, g * s, b * s
    return (min(1.0, r), min(1.0, g), min(1.0, b))


def shard_kind(alias: str) -> str:
    base, _, mode = alias.partition("@")
    if mode == "dual" or base.endswith("_plant"):
        return "Plant"
    if mode == "binary" or base.endswith("_mask"):
        return "Mask"
    if base.endswith("_shadow"):
        return "Shadow"
    if mode == "blend":
        return "Alpha"
    return "NoBlend"


def write_egg(path: Path, items) -> int:
    """items: list of (Quad, colors).  Texture aliases ``tex@mode`` become
    separate egg textures (same .txo, different alpha scalar)."""
    texs = {}
    by_tex: Dict[str, list] = {}
    for q, cols in items:
        by_tex.setdefault(q.tex, []).append((q, cols))
    out = ["<CoordinateSystem> { Z-Up }", ""]
    for alias in sorted(by_tex):
        base, _, mode = alias.partition("@")
        ename = alias.replace("@", "__")
        texs[alias] = ename
        out.append(f"<Texture> {ename} {{")
        out.append(f'  "{base}.txo"')
        out.append("  <Scalar> wrap { repeat }")
        out.append("  <Scalar> minfilter { linear_mipmap_linear }")
        out.append("  <Scalar> magfilter { linear }")
        am = mode or ("binary" if base.endswith("_mask") else "dual" if base.endswith("_plant") else
                      "blend" if base.endswith("_shadow") else None)
        if am:
            out.append(f"  <Scalar> alpha {{ {am} }}")
        out.append("}")
    tris = 0
    for alias, lst in sorted(by_tex.items()):
        ename = texs[alias]
        out.append(f"<Group> geom_{ename} {{")
        out.append(f"  <VertexPool> vp_{ename} {{")
        vi = 0
        polys = []
        for q, cols in lst:
            idx = []
            for k, (p, uv, c) in enumerate(zip(q.pts, q.uvs, cols)):
                nn = q.normal_at(k)
                out.append(f"    <Vertex> {vi} {{ {p[0]:.3f} {p[1]:.3f} {p[2]:.3f} <UV> {{ {uv[0]:.4f} {uv[1]:.4f} }} "
                           f"<Normal> {{ {nn[0]:.3f} {nn[1]:.3f} {nn[2]:.3f} }} <RGBA> {{ {c[0]:.3f} {c[1]:.3f} {c[2]:.3f} 1 }} }}")
                idx.append(vi)
                vi += 1
            polys.append(idx)
            tris += len(idx) - 2
        out.append("  }")
        for idx in polys:
            out.append(f"  <Polygon> {{ <TRef> {{ {ename} }} <VertexRef> {{ {' '.join(map(str, idx))} <Ref> {{ vp_{ename} }} }} }}")
        out.append("}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return tris


def write_collision_egg(path: Path, polys: List[CollisionPoly]) -> None:
    out = ["<CoordinateSystem> { Z-Up }", "<Group> collision {", "  <Collide> { Polyset descend }", "  <VertexPool> vpc {"]
    vi = 0
    refs = []
    for cp in polys:
        idx = []
        for p in cp.pts:
            out.append(f"    <Vertex> {vi} {{ {p[0]:.3f} {p[1]:.3f} {p[2]:.3f} }}")
            idx.append(vi); vi += 1
        refs.append(idx)
    out.append("  }")
    for idx in refs:
        out.append(f"  <Polygon> {{ <VertexRef> {{ {' '.join(map(str, idx))} <Ref> {{ vpc }} }} }}")
    out.append("}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


MAX_VERTS_PER_SHARD = 60000


def emit_chunk(job: dict) -> dict:
    """Worker: bake vertex colours, write the chunk's shards / collision / lvl."""
    from sm_common import egg_to_bam
    code = job["code"]
    out_dir = Path(job["out_dir"])
    rel_dir = job["rel_dir"]
    env = job["env"]
    lights = job["lights"]
    by_kind: Dict[str, list] = {}
    for q, cols in job["items"]:
        if cols is None:
            cols = [bake_color(p, q.normal_at(i), env, lights) for i, p in enumerate(q.pts)]
            if q.shade != 1.0:
                cols = [tuple(min(1.0, c * q.shade) for c in col) for col in cols]
        if q.tex.partition("@")[0].endswith("_bright"):
            cols = [(1.0, 1.0, 1.0)] * len(q.pts)
        by_kind.setdefault(shard_kind(q.tex), []).append((q, cols))
    lines: List[str] = []
    stats = {"code": code, "tris": 0, "shards": 0, "collision": len(job["collision"])}
    derivation = {"generator": SRC_LABEL, "hub": job["scene"], "chunk": code}
    if job["collision"]:
        stem = f"{rel_dir}/collision_{code}"
        egg = out_dir / f"collision_{code}.egg"
        write_collision_egg(egg, job["collision"])
        egg_to_bam(egg)
        egg.unlink()
        write_model_ini(out_dir / f"collision_{code}.ini", [stem], SRC_LABEL, derivation)
        lines.append(static_entity("collision", f"collision_{code}", f"{stem}.ini"))
    for kind in ("NoBlend", "Alpha", "Plant", "Mask", "Shadow"):
        items = by_kind.get(kind)
        if not items:
            continue
        parts, cur, nv = [], [], 0
        for it in items:
            cur.append(it); nv += len(it[0].pts)
            if nv >= MAX_VERTS_PER_SHARD:
                parts.append(cur); cur, nv = [], 0
        if cur:
            parts.append(cur)
        stems = []
        for i, part in enumerate(parts):
            egg = out_dir / f"static_{code}_{kind}_{i}.egg"
            stats["tris"] += write_egg(egg, part)
            egg_to_bam(egg)
            egg.unlink()
            stems.append(f"{rel_dir}/static_{code}_{kind}_{i}")
            stats["shards"] += 1
        write_model_ini(out_dir / f"static_{code}_{kind}.ini", stems, SRC_LABEL, derivation)
        lines.append(static_entity("env", f"static_{kind}", f"{rel_dir}/static_{code}_{kind}.ini"))
    lines += job["entities"]
    write_lvl(out_dir / f"b{code}.lvl", lines)
    return stats


# ==========================================================================
# main build
# ==========================================================================

def chunk_key(pts) -> Tuple[int, int]:
    n = len(pts)
    return chunk_of(sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n)


def build_hub(scene: str, peers: set, only_chunks: Optional[set], dress: bool, jobs: int, register: bool,
              wire_interiors: bool) -> dict:
    import hub_dress
    from hub_props import PropLib, place
    t0 = time.time()
    hub = Hub(scene)
    g = hub.grid
    env = dict(ENV_DESERT if hub.style_name == "desert" else ENV_GREEN)
    global_lights = []
    try:
        # align with the facade generator's outdoor sunset bake (sun + sky fill
        # as far point lights, same falloff/wrap as sm_common.bake_vertex)
        import facades
        se = facades.sunset_env()
        env.update({"ambient": tuple(se.ambient), "sky": tuple(se.sky), "sun": (0.0, 0.0, 0.0)})
        global_lights = [(l.pos[0], l.pos[1], l.pos[2], l.color[0], l.color[1], l.color[2], l.intensity, l.radius)
                         for l in se.lights]
    except Exception as ex:
        log(f"   WARN facades.sunset_env unavailable ({ex!r}); using built-in dusk env")
    log(f"== {scene} (sector {hub.sector_id}) style={hub.style_name} grid {g.nx}x{g.ny} ({time.time() - t0:.1f}s)")
    out_dir = SCENES_DIR / scene / "__optimized__"
    rel_dir = f"data/scenes/{scene}/__optimized__"
    out_dir.mkdir(parents=True, exist_ok=True)

    doors = resolve_doors(hub)
    spawn = choose_spawn(hub, doors)
    gates, barriers = plan_boundary(hub, peers)
    gates, barriers = resolve_gate_targets(hub, gates, barriers)

    # -------------------------------------------------- items: (quad, colours|None)
    items: List[Tuple[Quad, Optional[list]]] = []
    collision: List[CollisionPoly] = []
    lights: List[PointLight] = []
    entities: List[Tuple[float, float, str]] = []      # (x, y, lvl line)
    props_baked = 0

    # buildings
    bq, bc, bl, bprops, bfails = build_buildings(hub, doors)
    items += [(q, None) for q in bq]
    collision += bc
    lights += bl
    log(f"   buildings: {len(hub.buildings)} footprints, {sum(q.tri_count() for q in bq)} tris, {len(bl)} lights, "
        f"{len(bprops)} facade props, fails={bfails}")
    door_notes = check_door_reachability(doors, bc)
    for n in door_notes:
        log("   " + n)

    lib = PropLib()

    def add_prop(ref, x, y, z, h, scale=1.0):
        nonlocal props_baked
        geo = lib.get(ref)
        qs, cols, cl = place(geo, x, y, z, h, scale)
        if cols is None:
            items.extend((q, None) for q in qs)
        else:
            items.extend(zip(qs, cols))
        collision.extend(cl)
        props_baked += 1

    for pr in bprops:
        ref = f"canon:{pr['piece']}" if pr.get("kit") == "kit_canonical" else f"kit:{pr['piece']}"
        try:
            add_prop(ref, pr["x"], pr["y"], pr.get("z", 0.0), pr.get("h", 0.0))
        except Exception as ex:
            log(f"   WARN building prop {pr}: {ex!r}")

    # doors without a wired interior: baked leaf + frame (+ sign); wired doors
    # are written by interior_builder into the hub sidecar
    wired = []
    for d in doors:
        h = (d["heading"] + 180.0) % 360.0
        fx, fy = d["facing"]
        x, y = d["x"] + fx * 0.25, d["y"] + fy * 0.25
        d["door_pos"] = (round(x, 3), round(y, 3), round(h, 2))
        if d["plan"]:
            wired.append(d)
            continue
        add_prop(f"kit:{d['piece']}", x, y, 0.0, h)
        if d["piece"] == "door_leaf_2p4x5":
            add_prop("kit:doorframe_2p4x5", x, y, 0.0, h)
        add_prop("kit:sign_neon_4x1", d["x"] + fx * 0.35, d["y"] + fy * 0.35, 5.6, h)
        lights.append(PointLight((d["x"] + fx * 2.0, d["y"] + fy * 2.0, 5.5), (1.0, 0.8, 0.55), 0.5, 9.0))
    for d in wired:
        lights.append(PointLight((d["x"] + d["facing"][0] * 2.0, d["y"] + d["facing"][1] * 2.0, 5.5), (1.0, 0.8, 0.55), 0.6, 10.0))

    # barriers where roads leave the hub
    for p0, p1, inward in barriers:
        a = (p0[0] + inward[0] * 1.2, p0[1] + inward[1] * 1.2)
        b = (p1[0] + inward[0] * 1.2, p1[1] + inward[1] * 1.2)
        bq2, _ = barrier_quads(a, b)
        items += [(q, None) for q in bq2]

    # gates
    gate_records = []
    for i, gt in enumerate(gates, start=1):
        cfg = gate_model(gt["width"])
        if gt["kind"] == "downtown":
            link = hub.cfg["downtown_link"]
            oid, text_id = link["oid"], link["text_id"]
        else:
            oid, text_id = gate_oid(hub.sector_id, 10 + i), 40310 + ALL_HUBS.index(gt["to_scene"])
        name = f"gate_{gt['to_scene']}_{i}"
        line = entity_line("Portal", "wos", name, PORTAL_CFG, "StaticModel", cfg, gt["x"], gt["y"], 0.0, gt["h"],
                           {"objectID": int(oid), "textId": int(text_id), "destinationPortal": 0,
                            "spawnPos": [0.0, 0.0, 0.0], "spawnH": 0.0})
        entities.append((gt["x"], gt["y"], line))
        gt.update({"oid": oid, "text_id": text_id, "name": name})
        gate_records.append(gt)
        lights.append(PointLight((gt["x"], gt["y"], 9.0), (1.0, 0.85, 0.6), 0.9, 20.0))

    # -------------------------------------------------- dressing
    dresser = None
    if dress:
        pal = hub_dress.DESERT_PALETTE if hub.style_name == "desert" else hub_dress.GREEN_PALETTE
        sizes = {f"canon:{n}": tuple(r["size"]) for n, r in lib.canon.items()}
        try:
            for pc in json.loads((EXPANSION_DIR / "kits" / "kit_lawford_street.json").read_text("utf-8"))["pieces"]:
                if isinstance(pc, dict) and pc.get("size"):
                    sizes[f"street:{pc['name']}"] = tuple(pc["size"])
        except Exception:
            pass
        dresser = hub_dress.Dresser(g, hub.seed, pal, sizes)
        keep = [(d["x"] + d["facing"][0] * 3.0, d["y"] + d["facing"][1] * 3.0, 6.0) for d in doors]
        keep += [(d["x"], d["y"], 4.0) for d in doors]
        keep += [(spawn["pos"][0], spawn["pos"][1], 6.0)]
        keep += [(gt["x"], gt["y"], gt["width"] / 2 + 4) for gt in gate_records]
        keep += [(gt["spawn"][0], gt["spawn"][1], 4.0) for gt in gate_records]
        dresser.reserve_points(keep)
        # NPC spots get placed later relative to the spawn; keep that area clear too
        roads = hub.bp["roads"]
        dresser.fountains()
        dresser.traffic_lights(roads)
        dresser.street_lamps(roads)
        dresser.plazas()
        dresser.sidewalk_furniture(roads)
        _, stalls = hg.parking_layout(g, hub.seed)
        dresser.parking(stalls)
        dresser.vegetation()
        dresser.boundary_fences()
        for it in dresser.items:
            try:
                add_prop(it["ref"], it["x"], it["y"], it["z"], it["h"], it.get("s", 1.0))
            except Exception as ex:
                log(f"   WARN prop {it['ref']}: {ex!r}")
        lights += dresser.lights
        log(f"   dressing: {len(dresser.items)} props, {len(dresser.lights)} lamp lights")

    # -------------------------------------------------- ground
    lit_chunks = {chunk_of(L.pos[0], L.pos[1]) for L in lights}
    gq = hg.ground_flat(g, hub.style, lit_chunks)
    gq += hg.skirts_and_curbs(g, hub.style)
    gq += hg.rock_mesh(g, hub.style)
    mq, crossings = hg.road_markings(g, hub.bp["roads"])
    pq, stalls = hg.parking_layout(g, hub.seed)
    items += [(q, None) for q in gq + mq + pq]
    collision += hg.collision_walls(g)
    log(f"   ground: {sum(q.tri_count() for q in gq)} tris, markings {len(mq) + len(pq)}, crossings {len(crossings)}, "
        f"stalls {len(stalls)} ({time.time() - t0:.1f}s)")

    # -------------------------------------------------- bucket by chunk
    buckets: Dict[Tuple[int, int], dict] = {}

    def B(c):
        return buckets.setdefault(c, {"items": [], "collision": [], "entities": []})

    for q, cols in items:
        if q.tex.partition("@")[0] == "" or len(q.pts) < 3:
            continue
        if cols is None and len(q.pts) == 4:
            # facades mark decals/trim never-split and pre-split walls (q.subdiv)
            for sq in q.subdivide(getattr(q, "subdiv", 8.0)):
                B(chunk_key(sq.pts))["items"].append((sq, None))
            continue
        B(chunk_key(q.pts))["items"].append((q, cols))
    for cp in collision:
        B(chunk_key(cp.pts))["collision"].append(cp)
    for x, y, line in entities:
        B(chunk_of(x, y))["entities"].append(line)
    textures = {q.tex.partition("@")[0] for q, _ in items}
    missing = copy_txo(textures, out_dir)
    if missing:
        log(f"   WARN missing textures: {missing}")

    # light lookup per chunk
    L = [(l.pos[0], l.pos[1], l.pos[2], l.color[0], l.color[1], l.color[2], l.intensity, l.radius) for l in lights]
    jobs_list = []
    for (cx, cy), bk in sorted(buckets.items()):
        code = encode_coords(cx, cy)
        if only_chunks and code not in only_chunks:
            continue
        x0, y0 = cx * WORLD_SIZE, cy * WORLD_SIZE
        near = [l for l in L if x0 - l[7] <= l[0] <= x0 + WORLD_SIZE + l[7] and y0 - l[7] <= l[1] <= y0 + WORLD_SIZE + l[7]]
        jobs_list.append({"code": code, "out_dir": str(out_dir), "rel_dir": rel_dir, "env": env, "lights": global_lights + near,
                          "items": bk["items"], "collision": bk["collision"], "entities": bk["entities"], "scene": scene})

    # clean previous outputs (keep p*.lvl sidecars and textures)
    if not only_chunks:
        for p in out_dir.iterdir():
            if re.match(r"^(b[0-9a-f]{8}\.lvl|static_.*|collision_.*)$", p.name):
                p.unlink()
    else:
        for code in only_chunks:
            for p in out_dir.glob(f"*{code}*"):
                if not p.name.startswith("p"):
                    p.unlink()

    log(f"   emitting {len(jobs_list)} chunks with {jobs} workers ...")
    t1 = time.time()
    if jobs > 1:
        ctx = mp.get_context("spawn")
        with ctx.Pool(jobs) as pool:
            stats = pool.map(emit_chunk, jobs_list, chunksize=1)
    else:
        stats = [emit_chunk(j) for j in jobs_list]
    log(f"   emitted in {time.time() - t1:.1f}s")

    # light sets: canonical Lawford values
    shutil.copy2(SCENES_DIR / "cc_scene_lawford2" / "__optimized__" / "blightset.lvl", out_dir / "blightset.lvl")
    write_ini(out_dir / "minimap.ini", {"Maps": {}, "Configuration": {"pixelsPerUnit": "1.600000"}})

    tris = [s["tris"] for s in stats]
    report = {
        "scene": scene, "sector_id": hub.sector_id, "style": hub.style_name,
        "chunks": len(stats), "tris_total": int(sum(tris)),
        "tris_per_chunk_avg": round(sum(tris) / max(1, len(tris))), "tris_per_chunk_max": max(tris) if tris else 0,
        "max_chunk": max(stats, key=lambda s: s["tris"])["code"] if stats else None,
        "collision_polys": len(collision), "buildings": len(hub.buildings), "building_fails": bfails,
        "doors": len(doors), "doors_wired": [d["name"] for d in wired], "door_notes": door_notes,
        "door_shift_max": max([d.get("shift", 0.0) for d in doors] or [0.0]), "props_baked": props_baked,
        "lights": len(lights), "gates": [{k: gt[k] for k in ("name", "to_scene", "oid", "x", "y", "h")} for gt in gate_records],
        "barriers": len(barriers), "spawn": spawn, "crossings": len(crossings), "stalls": len(stalls),
        "build_seconds": round(time.time() - t0, 1),
    }
    (out_dir / "hub.json").write_text(json.dumps({**report, "doors_detail": doors}, indent=1, default=str) + "\n", "utf-8")
    (EXPANSION_DIR / "hubs").mkdir(exist_ok=True)
    (EXPANSION_DIR / "hubs" / f"{scene}.build.json").write_text(json.dumps(report, indent=1) + "\n", "utf-8")
    log(f"   chunks={report['chunks']} tris total={report['tris_total']} avg={report['tris_per_chunk_avg']} "
        f"max={report['tris_per_chunk_max']} ({report['max_chunk']}) props={props_baked} lights={len(lights)}")

    if register and not only_chunks:
        register_hub(hub, spawn, gate_records, doors, wired, wire_interiors)
    log(f"   done in {time.time() - t0:.1f}s")
    return report


# ==========================================================================
# registration
# ==========================================================================

def register_hub(hub: Hub, spawn: dict, gates: List[dict], doors: List[dict], wired: List[dict], wire_interiors: bool):
    scene, sid = hub.scene, hub.sector_id
    # scenes.ini: entry must exist and point at data/scenes/<scene>
    sections = materialize_ini(SCENES_INC, SCENES_INI)
    cur = sections.get("Sectors", {}).get(str(sid))
    want = f"['data/scenes/{scene}.ini', 'data/scenes/{scene}']"
    if cur is None or eval(cur, {}, {})[1] != f"data/scenes/{scene}":
        sections.setdefault("Sectors", {})[str(sid)] = want
        write_ini(SCENES_INI, sections)
        log(f"   scenes.ini: {sid} -> {want}")
    # spawn table for the server start-sector override
    spawns = json.loads(HUB_SPAWNS_JSON.read_text("utf-8")) if HUB_SPAWNS_JSON.exists() else {}
    spawns[str(sid)] = {"scene": scene, "pos": [round(v, 2) for v in spawn["pos"]], "h": spawn["h"]}
    HUB_SPAWNS_JSON.write_text(json.dumps(dict(sorted(spawns.items())), indent=2) + "\n", "utf-8")
    # gates: forget this hub's gate oids from earlier builds that no longer exist
    prefix = str(gate_oid(sid, 0) // 1000)
    live = {str(gt["oid"]) for gt in gates}
    psec = materialize_ini(PORTAL_INC, PORTAL_INI)
    ptab = psec.get("PortalToDestinationSector", {})
    stale = [k for k in ptab if len(k) == 8 and k.startswith(prefix) and k not in live and k != str(gate_oid(sid, 1))]
    if stale:
        for k in stale:
            del ptab[k]
        write_ini(PORTAL_INI, psec)
        sp = json.loads(PORTAL_SPAWNS_JSON.read_text("utf-8")) if PORTAL_SPAWNS_JSON.exists() else {}
        for k in stale:
            sp.pop(k, None)
        PORTAL_SPAWNS_JSON.write_text(json.dumps(dict(sorted(sp.items())), indent=2) + "\n", "utf-8")
    texts = []
    for gt in gates:
        if gt["kind"] == "downtown":
            link = hub.cfg["downtown_link"]
            register_portal(gt["oid"], 100124)
            register_portal_spawn(gt["oid"], 100124, link["lawford2_spawn"]["pos"], link["lawford2_spawn"]["h"],
                                  note=f"{scene} gate -> cc_scene_lawford2")
            texts.append((str(gt["text_id"]), "cc_scene_lawford2", "Lawford Downtown"))
            # the way back: a double door in cc_scene_lawford2 (old temporary motel door slot)
            import world_expander, kits
            ld = link["lawford2_door"]
            _strip_named("cc_scene_lawford2", f"door_{scene}")
            register_portal(ld["oid"], sid)
            register_portal_spawn(ld["oid"], sid, gt["spawn"], gt["spawn_h"], note=f"cc_scene_lawford2 -> {scene}")
            world_expander.write_sidecar("cc_scene_lawford2", [world_expander.portal_entry(
                name=f"door_{scene}", oid=ld["oid"], text_id=ld["text_id"],
                model_cfg=kits.model_cfg("kit_lawford_motel", "door_leaf_double_4x5"),
                x=ld["x"], y=ld["y"], z=0.0, h=ld["h"])])
            texts.append((str(ld["text_id"]), scene, hub.bp["hub"]["display_name"]))
        else:
            other = gt["to_scene"]
            oh, tgt = gt["_target"]
            register_portal(gt["oid"], oh.sector_id)
            register_portal_spawn(gt["oid"], oh.sector_id, tgt["spawn"], tgt["spawn_h"], note=f"{scene} gate -> {other}")
            texts.append((str(gt["text_id"]), other, oh.bp["hub"]["display_name"]))
    for row in texts:
        append_text_rows("gameobjectName", [row])
        append_text_rows("gameobjectName", [row], lang="ger")
    # NPCs: scene-meta NPCs onto the plaza next to the spawn
    meta = SCENES_META_DIR / f"{scene}.json"
    if meta.exists():
        rec = json.loads(meta.read_text("utf-8"))
        avoid = [(d["x"], d["y"], 6.0) for d in doors] + [(spawn["pos"][0], spawn["pos"][1], 3.0)]
        for i, n in enumerate(rec.get("npcs", [])):
            a = math.radians(40 + 75 * i)
            x, y = walkable_near(hub.grid, spawn["pos"][0] + math.cos(a) * 9, spawn["pos"][1] + math.sin(a) * 9, avoid=avoid)
            n["x"], n["y"] = round(x, 2), round(y, 2)
            n["h"] = round(math.degrees(math.atan2(-(spawn["pos"][0] - x), spawn["pos"][1] - y)) % 360, 1)
            avoid.append((x, y, 3.0))
        rec["hub"] = {"built_by": SRC_LABEL, "spawn": spawn}
        meta.write_text(json.dumps(rec, indent=2) + "\n", "utf-8")
    # interiors whose map door is on this hub
    if wired:
        wire_plans(hub, wired, run_builder=wire_interiors)


def _strip_named(scene_name: str, name: str) -> None:
    od = SCENES_DIR / scene_name / "__optimized__"
    for p in od.glob("p*.lvl"):
        lines = p.read_text("latin-1").splitlines()
        keep = [l for l in lines if f"'{name}'" not in l.split(" ", 3)[2:3] and not re.match(rf"^\S+\s+<[^>]+>\s+'{re.escape(name)}'", l)]
        if len(keep) != len(lines):
            p.write_text("\n".join(keep) + "\n", encoding="latin-1")


def _strip_sidecar_entries(scene_name: str, interior: str) -> int:
    """Remove the temporary door/frame/sign/dressing entities of ``interior``
    from ``scene_name``'s sidecars."""
    od = SCENES_DIR / scene_name / "__optimized__"
    pat = re.compile(rf"^\S+\s+<[^>]+>\s+'(door|frame|sign|dress)_{re.escape(interior)}(_\d+)?'")
    n = 0
    for p in od.glob("p*.lvl"):
        lines = p.read_text("latin-1").splitlines()
        keep = [l for l in lines if not pat.match(l)]
        if len(keep) != len(lines):
            n += len(lines) - len(keep)
            if any(not l.startswith("Layer") for l in keep):
                p.write_text("\n".join(keep) + "\n", encoding="latin-1")
            else:
                p.unlink()
    return n


def wire_plans(hub: Hub, wired: List[dict], run_builder: bool = True):
    """Re-point each interior plan's ``outer`` block at the real hub door,
    strip its old temporary hookup, rebuild the interior."""
    import kits
    sid = hub.sector_id
    for d in wired:
        path = Path(d["plan"])
        plan = json.loads(path.read_text("utf-8"))
        old = plan["outer"]
        x, y, h = d["door_pos"]
        fx, fy = d["facing"]
        tx, ty = -fy, fx                     # along the facade
        kit = plan["kit"]
        piece = d["piece"]
        try:
            kits.make(piece)
        except Exception:
            piece = "door_leaf_2p4x5"
        planter = ("planter_2x2", "kit_lawford_motel")
        dress = []
        for s in (-1, 1):
            off = d["width"] / 2 + 1.8
            dress.append({"piece": planter[0], "kit": planter[1], "x": round(x + tx * off * s + fx * 1.2, 3),
                          "y": round(y + ty * off * s + fy * 1.2, 3), "z": 0.0, "h": 0.0})
        new_outer = {
            "sector_id": sid, "scene_name": hub.scene,
            "_facade": f"hub door from the city map (blueprint door {d['id']} '{d['name']}', building {d['building_id']}), "
                       f"placed by tools/expansion/hub_builder.py",
            "door": {"x": x, "y": y, "z": 0.0, "h": h, "piece": piece, "frame": piece == "door_leaf_2p4x5"},
            "sign": {"x": round(d["x"] + fx * 0.35, 3), "y": round(d["y"] + fy * 0.35, 3), "z": 5.6, "h": h, "piece": "sign_neon_4x1"},
            "dressing": dress,
            "exit_spawn": {"pos": [round(d["x"] + fx * 4.5, 2), round(d["y"] + fy * 4.5, 2), 0.0], "h": round(d["heading"], 1)},
        }
        if old.get("objects"):
            new_outer["_dropped_objects"] = old["objects"]
        if old.get("scene_name") != hub.scene:
            plan["_previous_outer"] = {k: v for k, v in old.items() if k in ("sector_id", "scene_name", "door")}
        plan["outer"] = new_outer
        for p in plan.get("portals", []):
            if "dest_sector_id" in p:
                p["dest_sector_id"] = sid
        path.write_text(json.dumps(plan, indent=2) + "\n", "utf-8")
        prev = plan.get("_previous_outer", {}).get("scene_name")
        removed = 0
        for sc in {"cc_scene_lawford2", "hub_lawford_palmview", prev} - {None, hub.scene}:
            if (SCENES_DIR / sc / "__optimized__").is_dir():
                removed += _strip_sidecar_entries(sc, plan["scene_name"])
        log(f"   wired {plan['scene_name']}: door {d['name']!r} at ({x:.1f},{y:.1f}) h={h:.0f}; removed {removed} old sidecar entities")
        if run_builder:
            r = subprocess.run([sys.executable, str(HERE / "interior_builder.py"), str(path)], cwd=REPO_ROOT,
                               capture_output=True, text=True)
            if r.returncode:
                log(r.stdout[-2000:], r.stderr[-2000:])
                raise SystemExit(f"interior_builder failed for {path}")
    fix_targets(sid, [json.loads(Path(d["plan"]).read_text("utf-8"))["sector_id"] for d in wired])


def fix_targets(hub_sid: int, interior_sids: List[int]):
    """targetsForSector: the hub lists its wired interiors; other outer
    sectors no longer do (their door moved to the hub)."""
    sections = materialize_ini(TARGETS_INC, TARGETS_INI)
    outer = sections.setdefault("OuterSectorToTargets", {})
    canon = read_config(TARGETS_INC).get("OuterSectorToTargets", {})
    for k, v in list(outer.items()):
        if int(k) == hub_sid:
            continue
        cur = eval(v, {}, {})
        keep = [t for t in cur if int(t[0]) not in interior_sids or
                any(int(c[0]) == int(t[0]) for c in eval(canon.get(k, "[]"), {}, {}))]
        if len(keep) != len(cur):
            if keep or k in canon:
                outer[k] = repr(keep)
            else:
                del outer[k]
    for s in interior_sids:
        sections.setdefault("SectorToOuterSector", {})[str(s)] = str(hub_sid)
    write_ini(TARGETS_INI, sections)


# ==========================================================================

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("scenes", nargs="+")
    b.add_argument("--chunks", default="")
    b.add_argument("--no-dress", action="store_true")
    b.add_argument("--no-register", action="store_true")
    b.add_argument("--no-interiors", action="store_true", help="re-point plans but do not run interior_builder")
    b.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args(argv)
    scenes = ALL_HUBS if a.scenes == ["all"] else a.scenes
    import hub_textures
    hub_textures.build()
    peers = built_hubs(scenes)
    only = {c.strip() for c in a.chunks.split(",") if c.strip()} or None
    reports = []
    for s in scenes:
        reports.append(build_hub(s, peers - {s}, only, not a.no_dress, a.jobs, not a.no_register, not a.no_interiors))
    for r in reports:
        log(f"{r['scene']:32s} chunks={r['chunks']:4d} avg={r['tris_per_chunk_avg']:6d} max={r['tris_per_chunk_max']:6d} "
            f"buildings={r['buildings']} doors={r['doors']} wired={len(r['doors_wired'])} props={r['props_baked']} "
            f"gates={len(r['gates'])} {r['build_seconds']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
