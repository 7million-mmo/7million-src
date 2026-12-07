#!/usr/bin/env python3
"""Place interactive world objects in the 12 city hubs and the built
interiors (sidecar ``wo_*`` entities + ``data/expansion/world_objects.json``).

Two kinds of placement, both deterministic (seeded by the scene name):

1. **Overlays on baked props.**  The hub dresser (``hub_dress.Dresser``) is
   replayed exactly as ``hub_builder.build_hub`` runs it (same seed, same
   reservations, same call order), which yields the position of every baked
   trash can, newspaper box, mailbox and phone booth.  Each candidate is
   verified against the baked shard vertices (the prop's apex must be there)
   and a subset becomes a Container / MiniGameTrigger / Mailbox using a
   collision-only ``kit_world_objects:hit_<piece>`` twin, so the baked prop
   itself turns interactive with no second visible copy.  Interiors do the
   same with their plan ``props`` (casino slots/tables, safes, registers,
   wardrobes, fridges, filing cabinets ...).

2. **New props** from ``kit_world_objects`` (+ the street ATM) on free
   ground found with the dresser's reservation grid after all dressing:
   facade spots (back to a wall, >= 3 u of sidewalk left in front), kerb
   spots, back-lot spots (far from roads, against a wall) and plaza spots.
   Doors (8 u), gates, the hub spawn, NPC spots, existing sidecar entities and
   earlier objects stay clear.

Re-running replaces every ``wo_*`` entity of the processed scenes (other
sidecar entities are kept) and every ``wo_*`` record of their sectors in
``world_objects.json``.

    python3 tools/expansion/place_world_objects.py hubs [scene ...]
    python3 tools/expansion/place_world_objects.py interiors
    python3 tools/expansion/place_world_objects.py all
    python3 tools/expansion/place_world_objects.py report
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import kits  # noqa: E402
import sm_common  # noqa: E402
from sm_common import (EXPANSION_DIR, SCENES_DIR, SCENES_META_DIR, WORLD_SIZE, chunk_of, encode_coords,  # noqa: E402
                       entity_line, rel, write_lvl)

WO_JSON = sm_common.WORLD_OBJECTS_JSON
KIT = "kit_world_objects"
OID_BASE_HUB = 70100000         # + hub index * 1000
OID_BASE_INTERIOR = 70200000    # + interior index * 1000

CFG = {"minigame": "data/gameobjects/MiniGameTrigger.ini", "container": "data/gameobjects/Container.ini",
       "sign": "data/gameobjects/Sign.ini", "mailbox": "data/gameobjects/Sign.ini",
       "advert": "data/gameobjects/Advertisment.ini"}
CLS = {"minigame": "MiniGameTrigger", "container": "Container", "sign": "Sign", "mailbox": "Mailbox",
       "advert": "Advertisment"}
MG = sm_common.MINIGAME_TYPES

# new gameobjectName texts (42000-42999)
TEXTS = [(42001, "Cash Machine", "Geldautomat"), (42002, "Newspaper Boxes", "Zeitungskästen"),
         (42003, "Mailbox", "Briefkasten"), (42004, "Vending Machine", "Verkaufsautomat"),
         (42005, "Utility Cabinet", "Verteilerkasten")]

# district street-sign names per hub (canonical gameobjectName rows)
DISTRICT_TEXTS = {
    "Lawford": [1262, 1263, 1264, 1265, 1266, 1267], "Curam": [1289, 1290, 1291, 1292, 1293, 1294, 1295],
    "Stimato": [1257, 1258, 1259, 1260, 1261], "hub_curam_p": [1278, 1277], "hub_curam_q": [1277],
    "hub_dockside": [40316], "hub_lawford_q": [1270], "hub_stimato_p": [1268, 1269],
    "hub_curam_lawford_ij": [1287, 1288], "hub_curam_stimato_hk": [1274, 1275, 1276],
    "hub_lawford_hk_stimato_ij": [1271, 1272, 1273],
    "hub_curam_lawford_stimato_lmn": [1279, 1280, 1281, 1282, 1283, 1284, 1285, 1286],
}

# ---------------------------------------------------------------------------
# object specs
# ---------------------------------------------------------------------------
# new props: key -> spec.  slot = facade | kerb | back | plaza; depth = half
# extent along the facing axis (for the wall offset); r = keep-clear radius.
NEW = {
    "atm":        {"kind": "minigame", "piece": "street:atm_kiosk", "mg": "codecracker", "text": 42001, "skill": 1,
                   "reward": "atm", "cooldown_s": 1800, "slot": "facade", "depth": 0.9, "r": 2.2, "spacing": 70},
    "terminal":   {"kind": "minigame", "piece": "info_terminal", "mg": "interfacehacker", "text": 31, "skill": 2,
                   "reward": "terminal", "cooldown_s": 1500, "slot": "plaza", "depth": 0.8, "r": 2.0, "spacing": 60},
    "fusebox":    {"kind": "minigame", "piece": "utility_cabinet", "mg": "electricity", "text": 44, "skill": 1,
                   "reward": "power", "cooldown_s": 1200, "slot": "facade", "depth": 0.6, "r": 1.8, "spacing": 55},
    "transformer": {"kind": "minigame", "piece": "transformer_box", "mg": "electricity", "text": 1255, "skill": 3,
                    "reward": "power", "cooldown_s": 2400, "slot": "back", "depth": 1.1, "r": 2.6, "spacing": 90},
    "cctv":       {"kind": "minigame", "piece": "cctv_post", "mg": "securityhacker", "text": 250, "skill": 2,
                   "reward": "cctv", "cooldown_s": 1800, "slot": "kerb", "depth": 0.5, "r": 1.6, "spacing": 60},
    "dumpster":   {"kind": "container", "piece": "dumpster", "loot": "dumpster", "text": 1017, "respawn_s": 1800,
                   "slot": "back", "depth": 1.2, "r": 3.0, "spacing": 35, "open_time": 2.5},
    "crates":     {"kind": "container", "piece": "crate_stack", "loot": "crates", "text": 1322, "respawn_s": 2700,
                   "slot": "back", "depth": 0.8, "r": 2.4, "spacing": 40, "open_time": 2.0},
    "barrels":    {"kind": "container", "piece": "barrel_pair", "loot": "barrels", "text": 1055, "respawn_s": 1800,
                   "slot": "back", "depth": 0.6, "r": 1.9, "spacing": 40, "open_time": 1.5},
    "sign":       {"kind": "sign", "piece": "street_sign", "text": None, "slot": "kerb", "depth": 0.3, "r": 1.4,
                   "spacing": 90},
    "poster":     {"kind": "advert", "piece": "poster_board", "text": 1246, "slot": "plaza", "depth": 0.3, "r": 3.2,
                   "spacing": 70},
}
NEW_HALF_WIDTH = {"street:atm_kiosk": 1.05, "utility_cabinet": 0.95, "transformer_box": 1.6, "dumpster": 2.1,
                  "crate_stack": 1.6, "barrel_pair": 1.2, "info_terminal": 0.8}
# per-hub targets for an average hub (scaled by walkable area)
TARGETS = {"atm": 4, "terminal": 3, "fusebox": 4, "transformer": 2, "cctv": 4, "dumpster": 6, "crates": 4,
           "barrels": 3, "sign": 5, "poster": 3}

# overlays on baked dressing: dresser ref -> (spec, fraction converted)
OVERLAY = {
    "street:trash_can":         ({"kind": "container", "loot": "trash", "text": 1016, "respawn_s": 900,
                                  "open_time": 1.5}, 0.45),
    "street:newspaper_boxes_3": ({"kind": "container", "loot": "newsbox", "text": 42002, "respawn_s": 1200,
                                  "open_time": 1.5}, 0.8),
    "street:mailbox_blue":      ({"kind": "mailbox", "text": 42003}, 1.0),
    "street:phone_booth":       ({"kind": "minigame", "mg": "interfacehacker", "text": 1038, "skill": 1,
                                  "reward": "terminal", "cooldown_s": 1200}, 0.8),
}

# interior plan props -> spec (overlay with hit_<piece>)
INTERIOR = {
    "slot_machine_1x1x4":   {"kind": "minigame", "mg": "codecracker", "text": 1064, "skill": 1, "reward": "casino",
                             "stake": 2500, "cooldown_s": 45, "duration_s": 75},
    "card_table_4x2p4":     {"kind": "minigame", "mg": "interfacehacker", "text": 1121, "skill": 2, "reward": "casino",
                             "stake": 5000, "cooldown_s": 60, "alt_text": 1248},
    "roulette_table_6x2p6": {"kind": "minigame", "mg": "electricity", "text": 1247, "skill": 3, "reward": "casino",
                             "stake": 10000, "cooldown_s": 90},
    "strongbox_1x1":        {"kind": "minigame", "mg": "lockcracker", "text": 1035, "skill": 2, "reward": "safe",
                             "cooldown_s": 3600},
    "cash_register":        {"kind": "minigame", "mg": "codecracker", "text": 1006, "skill": 2, "reward": "register",
                             "cooldown_s": 1800},
    "vending_machine_2x1p2x5": {"kind": "minigame", "mg": "codecracker", "text": 42004, "skill": 1,
                                "reward": "vending", "cooldown_s": 600},
    "jukebox_1p6x1x4":      {"kind": "minigame", "mg": "electricity", "text": 1046, "skill": 1, "reward": "jukebox",
                             "cooldown_s": 900},
    "office_desk":          {"kind": "minigame", "mg": "interfacehacker", "text": 1007, "skill": 2,
                             "reward": "computer", "cooldown_s": 1800},
    "filing_cabinet":       {"kind": "container", "loot": "filing", "text": 1011, "respawn_s": 1800},
    "wardrobe_2x1x5":       {"kind": "container", "loot": "wardrobe", "text": 1043, "respawn_s": 2400},
    "luggage_rack_1x2":     {"kind": "container", "loot": "luggage", "text": 1173, "respawn_s": 2400},
    "fridge_2x1x5":         {"kind": "container", "loot": "fridge", "text": 1124, "respawn_s": 1200},
    "ice_machine_2x1x4":    {"kind": "container", "loot": "fridge", "text": 1142, "respawn_s": 1200},
    "display_case_glass":   {"kind": "container", "loot": "cashbox", "text": 1089, "respawn_s": 3600},
    "bookshelf_books":      {"kind": "container", "loot": "filing", "text": 1002, "respawn_s": 2400},
}
INTERIOR_CAP = {"wardrobe_2x1x5": 3, "luggage_rack_1x2": 2, "filing_cabinet": 2, "bookshelf_books": 1,
                "fridge_2x1x5": 1}


def wo_cfg(piece: str) -> str:
    if piece.startswith("street:"):
        return kits.model_cfg("kit_lawford_street", piece.split(":", 1)[1])
    return kits.model_cfg(KIT, piece)


def kit_of(piece: str, prefer: str) -> Optional[str]:
    if piece in kits.KIT_FAMILIES.get(prefer, {}).get("pieces", []):
        return prefer
    for k, fam in kits.KIT_FAMILIES.items():
        if piece in fam.get("pieces", []):
            return k
    return None


# ---------------------------------------------------------------------------
# record / entity helpers
# ---------------------------------------------------------------------------

def make_record(spec: dict, sector_id: int, name: str, x: float, y: float, h: float, piece: str, model_cfg: str,
                text_id: int, tags: List[str]) -> dict:
    rec = {"sector_id": int(sector_id), "kind": spec["kind"], "name": name, "text_id": int(text_id),
           "pos": [round(x, 3), round(y, 3), 0.0], "h": round(h % 360.0, 2), "piece": piece, "model_cfg": model_cfg,
           "tags": tags}
    if spec["kind"] == "minigame":
        rec.update({"minigame_type": MG[spec["mg"]], "skill": int(spec.get("skill", 1)),
                    "reward": spec.get("reward", "none"), "cooldown_s": int(spec.get("cooldown_s", 1800))})
        for k in ("stake", "duration_s"):
            if spec.get(k):
                rec[k] = int(spec[k])
    elif spec["kind"] == "container":
        rec.update({"loot_table": spec["loot"], "respawn_s": int(spec.get("respawn_s", 1800)),
                    "open_time": float(spec.get("open_time", 2.0))})
    return rec


def entity_for(oid: int, rec: dict, z: float = 0.0) -> str:
    k = rec["kind"]
    data: Dict[str, object] = {"objectID": int(oid), "textId": int(rec["text_id"])}
    if k == "minigame":
        data.update({"miniGameType": int(rec["minigame_type"]), "skillLevel": int(rec["skill"]),
                     "requiredSkillLevel": int(rec["skill"]), "itemsAllowed": True})
    elif k == "container":
        data.update({"openTime": float(rec["open_time"]), "minMoney": 0, "maxMoney": 0})
    elif k == "advert":
        data = {"objectID": int(oid)}
    x, y, _ = rec["pos"]
    return entity_line(CLS[k], "wos", rec["name"], CFG[k], "StaticModel", rec["model_cfg"], x, y, z, rec["h"], data)


_NAME_RE = re.compile(r"^\S+\s+<[^>]+>\s+'([^']*)'")


def write_scene(scene: str, lines_by_xy: List[Tuple[float, float, str]]) -> int:
    """Drop every ``wo_*`` entity of ``scene``'s sidecars, then merge the new ones."""
    out_dir = SCENES_DIR / scene / "__optimized__"
    by_code: Dict[str, List[str]] = {}
    for x, y, line in lines_by_xy:
        cx, cy = chunk_of(x, y)
        by_code.setdefault(encode_coords(cx, cy), []).append(line)
    for path in sorted(out_dir.glob("p*.lvl")):
        keep = []
        for line in path.read_text("latin-1").splitlines():
            if line.startswith("Layer"):
                continue
            m = _NAME_RE.match(line)
            if m and m.group(1).startswith("wo_"):
                continue
            keep.append(line)
        code = path.stem[1:]
        keep += by_code.pop(code, [])
        write_lvl(path, keep)
    for code, lines in by_code.items():
        write_lvl(out_dir / f"p{code}.lvl", lines)
    return len(lines_by_xy)


def update_registry(sector_ids: List[int], records: Dict[int, dict]) -> None:
    objs = json.loads(WO_JSON.read_text("utf-8")) if WO_JSON.exists() else {}
    secs = {int(s) for s in sector_ids}
    objs = {k: v for k, v in objs.items()
            if not (int(v.get("sector_id", -1)) in secs and str(v.get("name", "")).startswith("wo_"))}
    for oid, rec in records.items():
        objs[str(int(oid))] = rec
    WO_JSON.write_text(json.dumps(dict(sorted(objs.items(), key=lambda kv: int(kv[0]))), indent=1) + "\n", "utf-8")


def existing_entities(scene: str) -> List[Tuple[float, float, str]]:
    out = []
    pat = re.compile(r"^(\S+)\s+<[^>]+>\s+'([^']*)'\s+'[^']*'\s+\S+\s+'[^']*'\s+(\S+)\s+(\S+)")
    for path in (SCENES_DIR / scene / "__optimized__").glob("p*.lvl"):
        for line in path.read_text("latin-1").splitlines():
            m = pat.match(line)
            if m and not m.group(2).startswith("wo_"):
                out.append((float(m.group(3)), float(m.group(4)), m.group(1)))
    return out


# ---------------------------------------------------------------------------
# baked-shard verification
# ---------------------------------------------------------------------------

class ShardIndex:
    """Vertex positions of a scene's static shards (per chunk, lazily)."""

    def __init__(self, scene: str):
        self.scene = scene
        self.cache: Dict[str, object] = {}

    def _load(self, code: str):
        import numpy as np
        if code in self.cache:
            return self.cache[code]
        base = sm_common.init_panda()
        from panda3d.core import Filename, GeomVertexReader
        pts = []
        for f in sorted((SCENES_DIR / self.scene / "__optimized__").glob(f"static_{code}_*.bam*")):
            np_ = base.loader.loadModel(Filename.fromOsSpecific(str(f)), noCache=True)
            for gnp in np_.findAllMatches("**/+GeomNode"):
                gn = gnp.node()
                for i in range(gn.getNumGeoms()):
                    vd = gn.getGeom(i).getVertexData()
                    r = GeomVertexReader(vd, "vertex")
                    while not r.isAtEnd():
                        v = r.getData3()
                        pts.append((v[0], v[1], v[2]))
            np_.removeNode()
        arr = np.array(pts, dtype=float) if pts else np.zeros((0, 3))
        self.cache[code] = arr
        return arr

    def has_vertex(self, x: float, y: float, z: float, tol: float = 0.08) -> bool:
        import numpy as np
        cx, cy = chunk_of(x, y)
        arr = self._load(encode_coords(cx, cy))
        if not len(arr):
            return False
        d = np.abs(arr - np.array([x, y, z]))
        return bool(np.any((d[:, 0] < tol) & (d[:, 1] < tol) & (d[:, 2] < tol)))


def apex(ref: str) -> Optional[Tuple[float, float, float]]:
    """A distinctive local vertex of a dresser prop (its top-centre / a top corner)."""
    name = ref.split(":", 1)[1]
    p = kits.make(name)
    pts = [v for q in p.quads for v in q.pts]
    top = max(v[2] for v in pts)
    cand = [v for v in pts if abs(v[2] - top) < 1e-6]
    return min(cand, key=lambda v: (round(v[0], 4), round(v[1], 4)))


def rot_h(p, h):
    c, s = math.cos(math.radians(h)), math.sin(math.radians(h))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


# ---------------------------------------------------------------------------
# hubs
# ---------------------------------------------------------------------------

def replay_dresser(scene: str):
    """Rebuild the hub grid + dresser exactly like hub_builder.build_hub."""
    import hub_builder as hb
    import hub_dress
    import hub_ground as hg
    from hub_props import PropLib
    hub = hb.Hub(scene)
    g = hub.grid
    doors = hb.resolve_doors(hub)
    spawn = hb.choose_spawn(hub, doors)
    gates, barriers = hb.plan_boundary(hub, set(hb.ALL_HUBS) - {scene})
    gates, barriers = hb.resolve_gate_targets(hub, gates, barriers)
    lib = PropLib()
    pal = hub_dress.DESERT_PALETTE if hub.style_name == "desert" else hub_dress.GREEN_PALETTE
    sizes = {f"canon:{n}": tuple(r["size"]) for n, r in lib.canon.items()}
    try:
        for pc in json.loads((EXPANSION_DIR / "kits" / "kit_lawford_street.json").read_text("utf-8"))["pieces"]:
            if isinstance(pc, dict) and pc.get("size"):
                sizes[f"street:{pc['name']}"] = tuple(pc["size"])
    except Exception:
        pass
    d = hub_dress.Dresser(g, hub.seed, pal, sizes)
    gate_records = []
    for i, gt in enumerate(gates, start=1):
        gate_records.append(gt)
    keep = [(dd["x"] + dd["facing"][0] * 3.0, dd["y"] + dd["facing"][1] * 3.0, 6.0) for dd in doors]
    keep += [(dd["x"], dd["y"], 4.0) for dd in doors]
    keep += [(spawn["pos"][0], spawn["pos"][1], 6.0)]
    keep += [(gt["x"], gt["y"], gt["width"] / 2 + 4) for gt in gate_records]
    keep += [(gt["spawn"][0], gt["spawn"][1], 4.0) for gt in gate_records]
    d.reserve_points(keep)
    roads = hub.bp["roads"]
    d.fountains()
    d.traffic_lights(roads)
    d.street_lamps(roads)
    d.plazas()
    d.sidewalk_furniture(roads)
    _, stalls = hg.parking_layout(g, hub.seed)
    d.parking(stalls)
    d.vegetation()
    d.boundary_fences()
    return hub, d, doors, spawn, gate_records


def place_hub(scene: str, hub_index: int, log=print) -> dict:
    import numpy as np
    import hub_ground as hg
    from hub_props import heading_front
    t0 = time.time()
    hub, d, doors, spawn, gates = replay_dresser(scene)
    g = hub.grid
    sid = hub.sector_id
    rng = random.Random(f"wo:{scene}")
    shards = ShardIndex(scene)

    # extra keep-outs: doors (wider than the dresser's), wired portals and
    # other sidecar entities, NPC spots, hub spawn record
    door_pts = [(dd["x"], dd["y"]) for dd in doors]
    for x, y, cls in existing_entities(scene):
        d.reserve(x, y, 7.0 if cls == "Portal" else 3.0)
        if cls == "Portal":
            door_pts.append((x, y))
    meta_p = SCENES_META_DIR / f"{scene}.json"
    if meta_p.exists():
        meta = json.loads(meta_p.read_text("utf-8"))
        for n in meta.get("npcs", []) or []:
            if "x" in n and "y" in n:
                d.reserve(float(n["x"]), float(n["y"]), 4.0)
    try:
        hs = json.loads((EXPANSION_DIR / "hub_spawns.json").read_text("utf-8")).get(str(sid))
        if hs:
            d.reserve(hs["pos"][0], hs["pos"][1], 8.0)
    except (OSError, ValueError):
        pass

    def near_door(x, y, r=8.0):
        return any(math.hypot(x - a, y - b) < r for a, b in door_pts)

    records: Dict[int, dict] = {}
    lines: List[Tuple[float, float, str]] = []
    seq = [0]
    counts: Dict[str, int] = {}

    def add(key: str, spec: dict, x, y, h, piece: str, model_cfg: str, text_id: int, tags):
        seq[0] += 1
        oid = OID_BASE_HUB + hub_index * 1000 + seq[0]
        name = f"wo_{key}_{seq[0]:03d}"
        rec = make_record(spec, sid, name, x, y, h, piece, model_cfg, text_id, tags)
        records[oid] = rec
        lines.append((x, y, entity_for(oid, rec)))
        counts[key] = counts.get(key, 0) + 1

    # ---- 1. overlays on the baked dressing ------------------------------
    verified = rejected = 0
    for it in d.items:
        ov = OVERLAY.get(it["ref"])
        if ov is None:
            continue
        spec, frac = ov
        if rng.random() > frac:
            continue
        a = apex(it["ref"])
        wx, wy, wz = rot_h(a, it["h"])
        if not shards.has_vertex(it["x"] + wx, it["y"] + wy, it.get("z", 0.0) + wz):
            rejected += 1
            continue
        verified += 1
        src = it["ref"].split(":", 1)[1]
        key = {"trash_can": "trash", "newspaper_boxes_3": "news", "mailbox_blue": "mailbox",
               "phone_booth": "phone"}[src]
        add(key, spec, it["x"], it["y"], it["h"], f"hit_{src}", kits.model_cfg(KIT, f"hit_{src}"), spec["text"],
            ["overlay", it["ref"]])

    # ---- 2. new props on free ground -----------------------------------
    K = g.kind
    ny_, nx_ = K.shape
    fp = g.footprint if g.footprint is not None else np.zeros(K.shape, bool)
    from scipy import ndimage
    # the dresser pre-reserves every footprint (+1 cell); wall-hugging objects
    # need those cells, so collision with buildings is checked via d_fp instead
    res_items = d.res & ~ndimage.binary_dilation(fp, iterations=1)

    def free(x, y, r):
        iy, ix = g.cell_of(x, y)
        n = int(math.ceil(r / hg.G)) + 1
        y0, y1, x0, x1 = max(0, iy - n), min(ny_, iy + n + 1), max(0, ix - n), min(nx_, ix + n + 1)
        if y0 >= y1 or x0 >= x1:
            return False
        sub = res_items[y0:y1, x0:x1]
        if not sub.any():
            return True
        yy, xx = np.nonzero(sub)
        dd = np.hypot((yy + y0 - iy) * hg.G, (xx + x0 - ix) * hg.G)
        return bool((dd > r + hg.G * 0.5).all())

    def reserve(x, y, r):
        d.reserve(x, y, r)
        iy, ix = g.cell_of(x, y)
        n = int(math.ceil(r / hg.G))
        for dy in range(-n, n + 1):
            for dx in range(-n, n + 1):
                yy, xx = iy + dy, ix + dx
                if 0 <= yy < ny_ and 0 <= xx < nx_ and (dx * dx + dy * dy) * hg.G * hg.G <= r * r + 1:
                    res_items[yy, xx] = True
    gy, gx = np.gradient(d.d_fp)
    walk_cells = int(np.isin(K, [hg.K_SIDEWALK, hg.K_PLAZA, hg.K_PARKING]).sum())
    scale = max(0.5, min(1.8, walk_cells * hg.G * hg.G / 40000.0))
    cells = {"facade": [], "kerb": [], "back": [], "plaza": []}
    for iy in range(1, ny_ - 1):
        for ix in range(1, nx_ - 1):
            k = int(K[iy, ix])
            if k not in (hg.K_SIDEWALK, hg.K_PLAZA, hg.K_PARKING, hg.K_SAND, hg.K_GRASS):
                continue
            x, y = g.center(iy, ix)
            dfp, drd, dnw = float(d.d_fp[iy, ix]), float(d.d_road[iy, ix]), float(d.d_nonwalk[iy, ix])
            if dnw < 2.0:
                continue
            if k in (hg.K_SIDEWALK, hg.K_PLAZA) and 1.5 <= dfp <= 3.5 and drd >= 6.0:
                cells["facade"].append((x, y, iy, ix))
            if k == hg.K_SIDEWALK and 1.0 <= drd <= 2.5 and dfp >= 5.0:
                cells["kerb"].append((x, y, iy, ix))
            if k in (hg.K_SIDEWALK, hg.K_PLAZA, hg.K_PARKING, hg.K_SAND) and 1.5 <= dfp <= 3.5 and drd >= 10.0:
                cells["back"].append((x, y, iy, ix))
            if k == hg.K_PLAZA and dfp >= 6.0 and drd >= 6.0:
                cells["plaza"].append((x, y, iy, ix))
    for c in cells.values():
        rng.shuffle(c)

    def facing_from_wall(iy, ix):
        vx, vy = float(gx[iy, ix]), float(gy[iy, ix])
        n = math.hypot(vx, vy)
        return (vx / n, vy / n) if n > 1e-6 else (0.0, -1.0)

    def facing_to_road(x, y):
        best, bd = (0.0, -1.0), 1e9
        for a in range(0, 360, 30):
            dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
            for step in range(1, 5):
                k = g.kind_at(x + dx * step * hg.G, y + dy * step * hg.G)
                if k == hg.K_ROAD:
                    if step < bd:
                        bd, best = step, (dx, dy)
                    break
        return best

    placed: Dict[str, List[Tuple[float, float]]] = {}
    signs = DISTRICT_TEXTS.get(scene, [40310])
    order = ["atm", "cctv", "fusebox", "terminal", "transformer", "dumpster", "crates", "barrels", "sign", "poster"]
    for key in order:
        spec = NEW[key]
        want = max(1, int(round(TARGETS[key] * scale)))
        got = 0
        for x, y, iy, ix in cells[spec["slot"]]:
            if got >= want:
                break
            if near_door(x, y):
                continue
            if any(math.hypot(x - a, y - b) < spec["spacing"] for a, b in placed.get(key, [])):
                continue
            if spec["slot"] in ("facade", "back"):
                fx, fy = facing_from_wall(iy, ix)
                # slide the object until its back is ~0.4 u off the wall
                dist = float(d.d_fp[iy, ix]) - 1.0
                shift = dist - (spec["depth"] + 1.0)        # facade plinths stick out ~0.5 u
                px, py = x - fx * shift, y - fy * shift
                h = heading_front(fx, fy)
                # flat stretch of wall only (no corners / jogs): both lateral
                # ends of the object keep the same clearance
                half = NEW_HALF_WIDTH.get(spec["piece"], 1.0) + 0.5
                tx, ty = -fy, fx
                if any(d.dfp(px + tx * s_ * half, py + ty * s_ * half) < spec["depth"] + 0.8 for s_ in (-1, 1)):
                    continue
                if abs(d.dfp(px + tx * half, py + ty * half) - d.dfp(px - tx * half, py - ty * half)) > 1.5:
                    continue
            elif spec["slot"] == "kerb":
                fx, fy = facing_to_road(x, y)
                px, py = x, y
                h = heading_front(-fx, -fy) if key == "cctv" else heading_front(fx, fy)
            else:
                px, py = x, y
                h = rng.choice([0.0, 90.0, 180.0, 270.0]) + rng.uniform(-10, 10)
            if g.kind_at(px, py) not in hg.WALKABLE or near_door(px, py) or not free(px, py, spec["r"]):
                continue
            if d.dfp(px, py) < (spec["depth"] + 0.3 if spec["slot"] in ("facade", "back") else spec["r"]):
                continue
            piece = spec["piece"]
            text = spec["text"]
            if key == "sign":
                # district name by position band along the hub's longest axis
                xs = [c[0] for c in cells["kerb"]] or [px]
                lo_, hi_ = min(xs), max(xs) + 1e-6
                text = signs[min(len(signs) - 1, int((px - lo_) / (hi_ - lo_) * len(signs)))]
            add(key, spec, px, py, h, piece, wo_cfg(piece), int(text), ["new", spec["slot"]])
            reserve(px, py, spec["r"])
            placed.setdefault(key, []).append((px, py))
            got += 1

    write_scene(scene, lines)
    update_registry([sid], records)
    log(f"  {scene:32s} sector {sid}: {len(records):3d} objects (overlays verified {verified}, rejected {rejected}; "
        f"scale {scale:.2f}) {dict(sorted(counts.items()))} [{time.time() - t0:.0f}s]")
    return {"scene": scene, "sector_id": sid, "objects": len(records), "counts": counts, "overlays_verified": verified,
            "overlays_rejected": rejected}


# ---------------------------------------------------------------------------
# interiors
# ---------------------------------------------------------------------------

def place_interior(plan_path: Path, idx: int, log=print) -> dict:
    plan = json.loads(plan_path.read_text("utf-8"))
    scene, sid, kit = plan["scene_name"], int(plan["sector_id"]), plan["kit"]
    taken = {(round(float(o["x"]), 2), round(float(o["y"]), 2)) for o in plan.get("objects", [])}
    records: Dict[int, dict] = {}
    lines = []
    counts: Dict[str, int] = {}
    seq = 0
    per_piece: Dict[str, int] = {}
    for pr in plan.get("props", []):
        piece = pr["piece"]
        spec = INTERIOR.get(piece)
        if spec is None:
            continue
        if (round(float(pr["x"]), 2), round(float(pr["y"]), 2)) in taken:
            continue          # already a plan object (quest trigger)
        cap = INTERIOR_CAP.get(piece)
        if cap is not None and per_piece.get(piece, 0) >= cap:
            continue
        per_piece[piece] = per_piece.get(piece, 0) + 1
        seq += 1
        oid = OID_BASE_INTERIOR + idx * 1000 + seq
        key = piece.split("_")[0]
        name = f"wo_{key}_{seq:03d}"
        text = spec["text"]
        if spec.get("alt_text") and seq % 2 == 0:
            text = spec["alt_text"]
        if spec["kind"] == "minigame" and scene.startswith("target_casino") and piece == "strongbox_1x1":
            spec = dict(spec, skill=3)
        x, y, z, h = float(pr["x"]), float(pr["y"]), float(pr.get("z", 0.0)), float(pr.get("h", 0.0))
        rec = make_record(spec, sid, name, x, y, h, f"hit_{piece}", kits.model_cfg(KIT, f"hit_{piece}"), text,
                          ["overlay", f"{kit_of(piece, kit)}:{piece}"])
        rec["pos"][2] = z
        records[oid] = rec
        lines.append((x, y, entity_for(oid, rec, z)))
        counts[key] = counts.get(key, 0) + 1
    write_scene(scene, lines)
    update_registry([sid], records)
    log(f"  {scene:32s} sector {sid}: {len(records):3d} objects {dict(sorted(counts.items()))}")
    return {"scene": scene, "sector_id": sid, "objects": len(records), "counts": counts}


def tune_legacy() -> None:
    """Give the pre-existing quest objects (package C) their economy fields."""
    objs = json.loads(WO_JSON.read_text("utf-8"))
    for oid, rec in objs.items():
        if rec.get("name") == "slot_jackpot":
            rec.setdefault("reward", "casino")
            rec.setdefault("stake", 2500)
            rec.setdefault("cooldown_s", 60)
        elif rec.get("name", "").startswith("cam_post"):
            rec.setdefault("reward", "cctv")
            rec.setdefault("cooldown_s", 1800)
    WO_JSON.write_text(json.dumps(dict(sorted(objs.items(), key=lambda kv: int(kv[0]))), indent=1) + "\n", "utf-8")


def add_texts() -> None:
    sm_common.append_text_rows("gameobjectName", [(str(i), "world_objects", e) for i, e, _ in TEXTS])
    sm_common.append_text_rows("gameobjectName", [(str(i), "world_objects", g) for i, _, g in TEXTS], lang="ger")


def report() -> int:
    objs = json.loads(WO_JSON.read_text("utf-8"))
    by: Dict[str, Dict[str, int]] = {}
    sec_names = {}
    for p in SCENES_META_DIR.glob("*.json"):
        try:
            m = json.loads(p.read_text("utf-8"))
            sec_names[int(m["sector_id"])] = m.get("scene_name", p.stem)
        except Exception:
            continue
    for oid, r in objs.items():
        s = sec_names.get(int(r["sector_id"]), str(r["sector_id"]))
        k = r["kind"]
        by.setdefault(s, {})
        by[s][k] = by[s].get(k, 0) + 1
    for s in sorted(by):
        print(f"{s:34s} {by[s]}")
    print("total", len(objs))
    return 0


def main(argv=None) -> int:
    import hub_builder as hb
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["hubs", "interiors", "all", "report"])
    ap.add_argument("scenes", nargs="*")
    a = ap.parse_args(argv)
    if a.what == "report":
        return report()
    add_texts()
    out = []
    if a.what in ("hubs", "all"):
        hubs = a.scenes or hb.ALL_HUBS
        for s in hubs:
            out.append(place_hub(s, hb.ALL_HUBS.index(s) + 1))
    if a.what in ("interiors", "all"):
        plans = [p for p in sorted((EXPANSION_DIR / "interiors").glob("*.json")) if not p.name.endswith(".build.json")]
        for i, p in enumerate(plans, start=1):
            if a.scenes and json.loads(p.read_text("utf-8"))["scene_name"] not in a.scenes:
                continue
            if not any((SCENES_DIR / json.loads(p.read_text("utf-8"))["scene_name"] / "__optimized__").glob("b*.lvl")):
                continue
            out.append(place_interior(p, i))
    tune_legacy()
    (EXPANSION_DIR / "world_objects.build.json").write_text(json.dumps(out, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
