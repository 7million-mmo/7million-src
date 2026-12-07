#!/usr/bin/env python3
"""NPC population for the generated city-map hubs (offline, deterministic).

    python3 tools/npc_population.py build                 # all 12 hubs + 7 interiors
    python3 tools/npc_population.py build Lawford         # one scene
    python3 tools/npc_population.py render Lawford OUT.png [--trails trails.json]

For every hub built by ``tools/expansion/hub_builder.py`` this

1. derives a pedestrian **walk graph** from the built ground (the
   ``hub_ground`` grid the geometry was made from: sidewalk / plaza / bridge
   / park-edge grass), minus building footprints, the elevated railway and
   every collision polygon of the baked chunks (lamps, benches, bins, kerb
   walls ...) — nodes on a 6-u lattice at the point of maximum clearance,
   16-direction edges with line-of-sight, zebra crossings (``hub_ground.
   road_markings``) as the only road crossings;
2. finds **points of interest**: benches, fountains (re-derived with the
   deterministic ``hub_dress.Dresser`` exactly like ambience_builder, and
   checked against the baked collision), shop windows along facades,
   loiter spots beside doors, waterfront rails, open plaza spots, kerbs at
   crossings;
3. **re-places the canonical NPCs** of ``data/scenes_meta/<scene>.json`` on
   walkable paving beside their related door (name match, else the doors
   nearest the hub spawn), never blocking the door, facing the street;
   interior NPCs are checked against the interior collision and turned to
   face the entrance;
4. generates **ambient townsfolk** (oids 61000000+) with district-weighted
   density, canonical ``eng_name.csv`` rows, appearances validated against
   ``clothes.ini`` (gendered pools, all six body types) and a behaviour.

Outputs: ``data/expansion/npcs/<scene>.paths.json`` (graph + POIs),
``data/expansion/npcs/<scene>.json`` (ambient NPCs + placement overrides for
the canonical ones, so a hub/interior rebuild that rewrites scenes_meta does
not lose them) and the ``x/y/h`` of ``npcs[]`` in ``data/scenes_meta``.
Read-only use of tools/expansion (hub_builder / hub_ground / hub_dress).
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import random
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
EXP_TOOLS = ROOT / "tools" / "expansion"
sys.path.insert(0, str(EXP_TOOLS))

NPC_DIR = ROOT / "data" / "expansion" / "npcs"
META_DIR = ROOT / "data" / "scenes_meta"
SCENES_DIR = ROOT / "data" / "scenes"
INTERIORS_DIR = ROOT / "data" / "expansion" / "interiors"
CLOTHES_INI = ROOT / "data" / "config" / "clothes.ini"
NAMES_CSV = ROOT / "data" / "texts" / "eng_name.csv"

HUBS = ["Lawford", "hub_curam_lawford_ij", "Curam", "Stimato", "hub_curam_p", "hub_curam_q", "hub_dockside",
        "hub_lawford_q", "hub_stimato_p", "hub_curam_stimato_hk", "hub_lawford_hk_stimato_ij",
        "hub_curam_lawford_stimato_lmn"]
INTERIORS = ["target_diner_lc", "target_apartment2_ld", "target_junkshop_ld", "target_motel_lc",
             "target_casino1_lg", "target_penthouse_le", "target_cheaphotel_lg"]
OID_BASE = 61_000_000          # + scene_index * 10000 + i

LATTICE = 6                    # walk-graph lattice (u)
NODE_CLEAR = 1.3               # min clearance of a node (u)
EDGE_CLEAR = 0.9               # min clearance along an edge (u)


def log(*a):
    print(*a, flush=True)


def heading_to(dx: float, dy: float) -> float:
    """Panda H that turns a character's front (local -Y) toward (dx, dy)."""
    return round(math.degrees(math.atan2(dx, -dy)) % 360.0, 1)


# ==========================================================================
# collision
# ==========================================================================

_LOADER = None


def _loader():
    global _LOADER
    if _LOADER is None:
        from panda3d.core import loadPrcFileData, Loader
        loadPrcFileData("", "window-type none\naudio-library-name null\nnotify-level error\n"
                            "load-file-type p3assimp\n")
        _LOADER = Loader.getGlobalPtr()
    return _LOADER


def collision_segments(scene: str, zlo: float = 0.25, zhi: float = 1.8) -> List[Tuple[float, float, float, float]]:
    """Vertical collision polygons of the baked chunks that block a walking
    character (z range overlapping [zlo, zhi]) as xy segments."""
    from panda3d.core import Filename, NodePath
    ld = _loader()
    segs = []
    for f in sorted((SCENES_DIR / scene / "__optimized__").glob("collision_*.bam")):
        node = ld.loadSync(Filename.fromOsSpecific(str(f)))
        if node is None:
            continue
        root = NodePath(node)
        for cnp in root.findAllMatches("**/+CollisionNode"):
            mat = cnp.getNetTransform().getMat()
            cn = cnp.node()
            for i in range(cn.getNumSolids()):
                s = cn.getSolid(i)
                if not hasattr(s, "getNumPoints") or s.getNumPoints() < 3:
                    continue
                pts = [mat.xformPoint(s.getPoint(j)) for j in range(s.getNumPoints())]
                zs = [p[2] for p in pts]
                if max(zs) < zlo or min(zs) > zhi:
                    continue
                nrm = s.getNormal()
                if abs(nrm[2]) > 0.7:
                    continue
                best, pair = -1.0, None
                for a in range(len(pts)):
                    for b in range(a + 1, len(pts)):
                        d = (pts[a][0] - pts[b][0]) ** 2 + (pts[a][1] - pts[b][1]) ** 2
                        if d > best:
                            best, pair = d, (pts[a], pts[b])
                if pair is None:
                    continue
                segs.append((pair[0][0], pair[0][1], pair[1][0], pair[1][1]))
    return segs


def rasterize_segments(segs, x0: float, y0: float, nx: int, ny: int, res: float) -> np.ndarray:
    m = np.zeros((ny, nx), bool)
    for (ax, ay, bx, by) in segs:
        L = math.hypot(bx - ax, by - ay)
        n = max(2, int(L / (res * 0.3)) + 1)
        t = np.linspace(0.0, 1.0, n)
        xs = ((ax + (bx - ax) * t - x0) / res).astype(int)
        ys = ((ay + (by - ay) * t - y0) / res).astype(int)
        ok = (xs >= 0) & (xs < nx) & (ys >= 0) & (ys < ny)
        m[ys[ok], xs[ok]] = True
    return m


# ==========================================================================
# clothes / names
# ==========================================================================

_EXCLUDE_CLOTH = re.compile(r"reputation|^arch_|^II_|pirate|priest|nun_|police|ghost|christmas|cook|swat|^npc_|^cr\d|"
                            r"^dr\d|^pr\d|level|santa|catsuit|camouflage|overall|manga|sevengirl|daredevil|fmmo|"
                            r"like_a_virgin|monroe|elvis|kilt|punk|glitter|snake|zebra|leather|belly", re.I)


def load_clothing() -> Dict[int, dict]:
    """{id: {name, slot, usable}} parsed from clothes.ini (top-level items)."""
    out: Dict[int, dict] = {}
    cur = None
    for line in CLOTHES_INI.read_text("latin-1").splitlines():
        m = re.match(r"^(\s*)Clothing\s+(\S+):\s*(\d+)", line)
        if m:
            cur = {"name": m.group(2), "id": int(m.group(3)), "slot": None, "usable": []}
            out[cur["id"]] = cur
            continue
        if cur is None:
            continue
        m = re.match(r"^\s+Slot:\s*(\S+)", line)
        if m and cur["slot"] is None:
            cur["slot"] = m.group(1)
        m = re.match(r"^\s+UsableFor:\s*\[?([^\]]+)\]?", line)
        if m:
            cur["usable"] += [s.strip() for s in m.group(1).split(",") if s.strip()]
    return out


BODY_TYPES = {0: "male_normal", 1: "male_muscular", 2: "male_small", 3: "female_normal", 4: "female_small",
              5: "female_tall"}


class Wardrobe:
    """Gendered clothing pools. Every id is checked against clothes.ini
    (exists, right slot, usable for the body type)."""

    def __init__(self):
        self.items = load_clothing()
        it = self.items

        def pool(slot, pred):
            return sorted(i for i, c in it.items() if c["slot"] == slot and pred(c["name"].lower())
                          and not _EXCLUDE_CLOTH.search(c["name"]))

        fem_top = lambda n: ("top_" in n or "dress" in n or "female" in n or "blouse" in n) and "male_" not in n.replace("female", "")
        male_top = lambda n: (("shirt" in n) and "slimfit" not in n and "frills" not in n and "female" not in n
                              and "top_" not in n)
        self.pools = {
            "face_M": pool("face", lambda n: n.startswith("facemale")),
            "face_F": pool("face", lambda n: n.startswith("facefemale")),
            "skin_M": pool("skin", lambda n: n.startswith("skinmale")),
            "skin_F": pool("skin", lambda n: n.startswith("skinfemale")),
            "hair_M": pool("hair", lambda n: re.match(r"^hair(black|blond|brown|grey|red)male_\d+$", n) is not None),
            "hair_F": pool("hair", lambda n: re.match(r"^hair(black|blond|brown|grey|red)female_\d+$", n) is not None),
            "shirt_M": pool("body", male_top),
            "shirt_F": pool("body", lambda n: fem_top(n) or ("slimfit" in n and "shirt" in n) or "frills" in n),
            "legs_M": pool("legs", lambda n: "trousers" in n and "skinny" not in n and "female" not in n),
            "legs_F": pool("legs", lambda n: "skirt" in n or ("trousers" in n and ("skinny" in n or "slimfit" in n))),
            "shoes_M": pool("shoes", lambda n: any(k in n for k in ("leather", "moccasin", "classic", "chelsea",
                                                                     "cowboy", "brownmid", "u_boot_black01", "1900"))),
            "shoes_F": pool("shoes", lambda n: any(k in n for k in ("peeptoe", "pump", "ballerina", "ankleboot",
                                                                     "flipflop"))),
            "beard_M": pool("beard", lambda n: True),
        }
        for k, v in self.pools.items():
            assert v, f"empty clothing pool {k}"

    def valid(self, cid: int, slot: str, body_type: int) -> bool:
        if cid == 0:
            return True
        c = self.items.get(int(cid))
        if c is None or c["slot"] != slot:
            return False
        return not c["usable"] or BODY_TYPES[body_type] in c["usable"]

    def check(self, ap: dict) -> List[str]:
        bt = int(ap.get("body_type", 0))
        errs = []
        for key, slot in (("face", "face"), ("skin", "skin"), ("hair", "hair"), ("beard", "beard"),
                          ("shirt_id", "body"), ("legs_id", "legs"), ("shoes_id", "shoes"),
                          ("jacket_id", "jacket")):
            if key in ap and not self.valid(int(ap[key]), slot, bt):
                errs.append(f"{key}={ap[key]} not a {slot} for {BODY_TYPES[bt]}")
        g = "F" if bt >= 3 else "M"
        for key in ("face", "skin"):
            if key in ap and int(ap[key]) not in self.pools[f"{key}_{g}"] and int(ap[key]) != 0:
                nm = self.items.get(int(ap[key]), {}).get("name", "?").lower()
                if ("female" in nm) != (g == "F"):
                    errs.append(f"{key}={ap[key]} ({nm}) wrong gender for {BODY_TYPES[bt]}")
        return errs

    def pick(self, rng: random.Random, gender: str) -> dict:
        g = "F" if gender == "F" else "M"
        bt = rng.choices([3, 4, 5] if g == "F" else [0, 1, 2], weights=[5, 2, 3] if g == "F" else [5, 3, 2])[0]
        ap = {
            "body_type": bt,
            "face": rng.choice(self.pools[f"face_{g}"]),
            "skin": rng.choice(self.pools[f"skin_{g}"]),
            "hair": rng.choice(self.pools[f"hair_{g}"]),
            "beard": rng.choice(self.pools["beard_M"]) if g == "M" and rng.random() < 0.25 else 0,
            "shirt_id": rng.choice(self.pools[f"shirt_{g}"]),
            "legs_id": rng.choice(self.pools[f"legs_{g}"]),
            "shoes_id": rng.choice(self.pools[f"shoes_{g}"]),
        }
        errs = self.check(ap)
        assert not errs, errs
        return ap


def load_names() -> Dict[int, Tuple[str, str]]:
    out = {}
    for line in NAMES_CSV.read_text("utf-8", errors="replace").splitlines():
        parts = line.split(";")
        if len(parts) >= 3 and parts[0].isdigit():
            out[int(parts[0])] = (parts[1], parts[2])
    return out


# canonical eng_name.csv rows used for townsfolk: (row, gender)  * = either
NAME_ROWS = {
    "casino_guest": [(5078, "F"), (5079, "F"), (5080, "F"), (5081, "M"), (5082, "M"), (5083, "M")],
    "guest": [(18060, "M"), (18061, "M"), (18062, "M"), (18063, "F"), (18064, "F"), (18065, "F"),
              (15540, "*"), (15541, "*"), (8872, "*"), (8873, "*")],
    "patron": [(53180, "M"), (53181, "M"), (53183, "F"), (53184, "F"), (53185, "M"), (53191, "F")],
    "pub_guest": [(18658, "M"), (18659, "M"), (18660, "M"), (18661, "M"), (18662, "F"), (18663, "F"),
                  (18664, "F"), (18665, "F")],
    "resident": [(4390, "*"), (5417, "*"), (5418, "*"), (8606, "*"), (8607, "*"), (16589, "*"), (16590, "*"),
                 (23482, "*"), (31766, "*")],
    "market_visitor": [(51148, "*"), (51149, "*"), (51150, "*"), (51151, "*"), (51152, "*")],
    "worker": [(44707, "M"), (44708, "M"), (44709, "M"), (44713, "*"), (44714, "*")],
    "office_worker": [(10892, "*")],
    "architect": [(49068, "*"), (49069, "*")],
    "librarian": [(45809, "*"), (45810, "*")],
    "congregation": [(32815, "*"), (32819, "*"), (32829, "*"), (32835, "*"), (32836, "*"), (32841, "*")],
    "priest": [(25132, "M"), (25133, "M")],
    "cleaner": [(14969, "*"), (15648, "*")],
    "drunkard": [(26345, "M")],
    "staff": [(8857, "*"), (8859, "*")],
    "waiter": [(15646, "*")],
    "prison_guest": [(3274, "*"), (3275, "*"), (3301, "*")],
}

BARKS = {
    "strip": ["Feeling lucky tonight!", "The slots at Coconuts are running hot, I swear.",
              "Lost my shirt at the craps table. Again.", "Who needs sleep on the Strip?",
              "They say the house always wins. Not tonight!", "Have you seen the lights over the Zeus Casino?",
              "One more hand, then I'm going home. Probably.", "This town eats money for breakfast."],
    "desert": ["Hot enough for you?", "Sand in my shoes, sand in my soup...", "Nothing out here but trailers and dust.",
               "Watch your wallet round these parts.", "Heard the diner does a mean milkshake."],
    "market": ["Fresh bread at the Covered Market!", "Mind your pockets in the crowd.",
               "Best prices this side of the canal!", "Have you tried the stall by the pub? Lovely stuff.",
               "Busy day at the market, eh?", "Curam folk don't haggle - we negotiate."],
    "stimato": ["Bella giornata, no?", "The cathedral bells will ring soon.", "Ice cream on the boardwalk, then the arcade!",
                "The Family keeps this piazza safe.", "Smell that sea air!", "Don't bet against Stimato, friend."],
    "downtown": ["Late for a meeting - again!", "City Hall never sleeps.", "Have you seen the new exhibit at the museum?",
                 "Coffee. I need coffee.", "Traffic in Central is murder.", "The library's quieter than a church."],
    "docks": ["Mind the crates!", "Ship's late again.", "Back to work, the foreman's watching.",
              "Smells like fish and diesel. Lovely.", "Another day, another dollar.", "Careful, the pier's slippery."],
    "industry": ["Shift change in ten.", "The tinning plant's hiring, I hear.", "My back's killing me.",
                 "Fish market's got cod on the cheap today."],
    "suburb": ["Lovely day for a stroll.", "Have you seen my cat?", "The dog races are on tonight!",
               "Nice and quiet round here. Just how I like it."],
    "royale": ["Black tie only at the Royale, darling.", "I put it all on red!", "The croupiers here are ruthless.",
               "Pirates on the dance floor again..."],
    "haven": ["Peace be with you.", "The monks brew a fine ale.", "Quiet out here, away from the city.",
              "Tournament's coming up - who are you backing?"],
    "island": ["Visiting hours are nearly over.", "Don't look the guards in the eye.", "I'm just here to see my cousin."],
    "generic": ["Nice weather.", "Paradise City, eh?", "Can't stop, busy busy!", "Have we met?", "Good evening!",
                "What a day..."],
}
GREETS = {
    "quest_giver": ["Hey, you! Got a minute?", "Psst - over here. I could use a hand.", "You look like someone who gets things done."],
    "vendor": ["Take a look at my wares!", "Best prices in town, friend!", "Step right up!"],
    "trainer": ["Want to sharpen your skills?", "Training's open."],
}

# per hub: population, bark theme, name mix, behaviour mix, door-weight boosts
HUB_PLAN = {
    "Lawford": dict(count=64, theme="strip", alt="desert",
                    names={"casino_guest": 4, "guest": 3, "patron": 2, "pub_guest": 2, "resident": 2, "drunkard": 0.3},
                    mix={"walker": 0.5, "idler": 0.3, "group": 0.2}, boost={"casino": 3, "multiplex": 2, "bar": 2}),
    "Curam": dict(count=56, theme="market", names={"market_visitor": 5, "pub_guest": 2, "resident": 2, "worker": 1},
                  mix={"walker": 0.45, "idler": 0.3, "group": 0.25}, boost={"market": 5, "pub": 2, "inn": 2}),
    "Stimato": dict(count=56, theme="stimato", names={"guest": 3, "congregation": 2, "market_visitor": 2,
                                                       "resident": 2, "priest": 0.4},
                    mix={"walker": 0.45, "idler": 0.3, "group": 0.25},
                    boost={"cathedral": 4, "pizza": 2, "ice cream": 2, "arcade": 2, "funwalk": 2}),
    "hub_curam_lawford_stimato_lmn": dict(count=56, theme="downtown",
                                          names={"office_worker": 3, "architect": 1, "librarian": 1, "guest": 2,
                                                 "resident": 2},
                                          mix={"walker": 0.6, "idler": 0.25, "group": 0.15},
                                          boost={"city hall": 4, "museum": 3, "library": 2, "bank": 2, "hotel": 2}),
    "hub_lawford_hk_stimato_ij": dict(count=40, theme="stimato", alt="strip",
                                      names={"guest": 3, "patron": 2, "resident": 2, "pub_guest": 1},
                                      mix={"walker": 0.5, "idler": 0.3, "group": 0.2},
                                      boost={"opera": 4, "hotel": 3, "bar": 2}),
    "hub_curam_stimato_hk": dict(count=40, theme="industry", alt="docks",
                                 names={"worker": 4, "market_visitor": 2, "pub_guest": 1, "resident": 1},
                                 mix={"walker": 0.45, "idler": 0.2, "group": 0.15, "worker": 0.2},
                                 boost={"fish": 4, "factory": 2, "taverna": 2, "pub": 2}),
    "hub_curam_lawford_ij": dict(count=36, theme="suburb", names={"resident": 4, "guest": 2, "pub_guest": 1},
                                 mix={"walker": 0.55, "idler": 0.25, "group": 0.2},
                                 boost={"stadium": 3, "pictures": 3, "pub": 2, "bank": 2}),
    "hub_dockside": dict(count=30, theme="docks", names={"worker": 6, "cleaner": 1, "pub_guest": 1},
                         mix={"walker": 0.25, "idler": 0.15, "group": 0.15, "worker": 0.45}, boost={}),
    "hub_lawford_q": dict(count=24, theme="royale", names={"casino_guest": 3, "patron": 2, "guest": 2},
                          mix={"walker": 0.45, "idler": 0.3, "group": 0.25}, boost={"casino": 6}),
    "hub_stimato_p": dict(count=22, theme="haven", names={"congregation": 3, "resident": 2, "guest": 1},
                          mix={"walker": 0.55, "idler": 0.25, "group": 0.2}, boost={"monastery": 4}),
    "hub_curam_p": dict(count=12, theme="suburb", names={"resident": 3, "guest": 1},
                        mix={"walker": 0.6, "idler": 0.25, "group": 0.15}, boost={}),
    "hub_curam_q": dict(count=8, theme="island", names={"prison_guest": 3, "guest": 1},
                        mix={"walker": 0.5, "idler": 0.5}, boost={"prison": 4}),
}

INTERIOR_PLAN = {
    "target_casino1_lg": dict(count=6, names={"casino_guest": 3, "patron": 2}, theme="strip"),
    "target_diner_lc": dict(count=3, names={"guest": 2, "resident": 1}, theme="desert"),
    "target_motel_lc": dict(count=2, names={"guest": 1}, theme="desert"),
    "target_cheaphotel_lg": dict(count=2, names={"guest": 1}, theme="strip"),
    "target_junkshop_ld": dict(count=1, names={"resident": 1}, theme="desert"),
    "target_penthouse_le": dict(count=3, names={"guest": 2, "patron": 1}, theme="strip"),
    "target_apartment2_ld": dict(count=0, names={"resident": 1}, theme="desert"),
}

DOOR_WEIGHT = [(re.compile(r"casino|hotel|club|multiplex|bowling|palace|cinema|pictures|theatre|opera|stadium|cathedral|"
                           r"market|museum|city hall|bank|arcade|mansion", re.I), 3.0),
               (re.compile(r"pub|bar|inn|tavern|taverna|cafe|diner|pizza|ice cream|parlour|restaurant|salon|"
                           r"store|shop|flowers|records?|bookie|bets|fortuna|slots|scholar|rest", re.I), 2.2),
               (re.compile(r"apartment|residence|house|trailer|condo|drive|headquarters", re.I), 0.5)]


def door_weight(name: str) -> float:
    for rx, w in DOOR_WEIGHT:
        if rx.search(name or ""):
            return w
    return 1.0


def door_class(name: str) -> str:
    n = (name or "").lower()
    if re.search(r"pub|bar|inn|tavern|taverna|brannigan|o'breedy|jug|harp|hopper|scholar|rest|cafe", n):
        return "pub"
    if re.search(r"casino|slots|bets|bookie|fortuna", n):
        return "casino"
    return "other"


# ==========================================================================
# walk graph for a hub
# ==========================================================================

class HubWalk:
    R = 1.0

    def __init__(self, scene: str):
        import hub_builder as hb
        import hub_ground as hg
        self.hb, self.hg = hb, hg
        self.scene = scene
        self.hub = hb.Hub(scene)
        g = self.g = self.hub.grid
        self.sector_id = self.hub.sector_id
        self.report = json.loads((SCENES_DIR / scene / "__optimized__" / "hub.json").read_text("utf-8"))
        F = int(round(hg.G / self.R))
        self.x0, self.y0 = g.x0, g.y0
        K = np.repeat(np.repeat(g.kind, F, 0), F, 1)
        fp = np.repeat(np.repeat(g.footprint, F, 0), F, 1)
        self.ny, self.nx = K.shape
        # elevated railway (class 18 is drawn as plaza paving under the rail)
        bp = self.hub.bp
        hbnd = bp["hub"]["world_bounds"]
        upx, upy = bp["hub"]["units_per_px"]
        cx = self.x0 + (np.arange(self.nx) + 0.5) * self.R
        cy = self.y0 + (np.arange(self.ny) + 0.5) * self.R
        px = np.floor((cx - hbnd["left"]) / upx).astype(int)
        py = np.floor((hbnd["top"] - cy) / upy).astype(int)
        cls = self.hub.cls
        H, W = cls.shape
        raw = cls[np.clip(py, 0, H - 1)][:, np.clip(px, 0, W - 1)]
        rail = raw == 18
        rail[(py < 0) | (py >= H), :] = False
        rail[:, (px < 0) | (px >= W)] = False
        self.K = K
        log(f"   {scene}: loading collision ...")
        self.segs = collision_segments(scene)
        col = rasterize_segments(self.segs, self.x0, self.y0, self.nx, self.ny, self.R)
        self.col = col
        fp_d = ndimage.binary_dilation(fp, iterations=1)
        self.fp = fp
        paved = np.isin(K, [hg.K_SIDEWALK, hg.K_PLAZA, hg.K_BRIDGE])
        # park lawns near paving; small hubs (island, bluff) may use all grass
        near_paved = ndimage.distance_transform_edt(~paved) <= (10 if paved.sum() > 15000 else 60)
        walk = (paved | (np.isin(K, [hg.K_GRASS, hg.K_BEACH]) & near_paved)) & ~fp_d & ~rail
        self.walk = walk
        self.clear = ndimage.distance_transform_edt(walk & ~col) * self.R
        loose = np.isin(K, [hg.K_SIDEWALK, hg.K_PLAZA, hg.K_BRIDGE, hg.K_GRASS, hg.K_BEACH, hg.K_TREES, hg.K_SAND,
                            hg.K_PARKING]) & ~fp_d & ~rail & ~col
        self.lclear = ndimage.distance_transform_edt(loose) * self.R
        crossable = ~(col | fp_d | rail | np.isin(K, list(hg.BLOCKING)))
        self.cclear = ndimage.distance_transform_edt(crossable) * self.R
        water = np.isin(K, [hg.K_WATER, hg.K_SHALLOW])
        self.d_water = ndimage.distance_transform_edt(~water) * self.R
        log(f"   {scene}: {len(self.segs)} collision segs, walkable {int(walk.sum())} u2, "
            f"clear>=1.3 {int((self.clear >= NODE_CLEAR).sum())} u2")

    # ------------------------------------------------------------ queries
    def cell(self, x, y):
        return int((y - self.y0) / self.R), int((x - self.x0) / self.R)

    def inb(self, iy, ix):
        return 0 <= iy < self.ny and 0 <= ix < self.nx

    def clear_at(self, x, y) -> float:
        iy, ix = self.cell(x, y)
        return float(self.clear[iy, ix]) if self.inb(iy, ix) else 0.0

    def kind_at(self, x, y) -> int:
        iy, ix = self.cell(x, y)
        return int(self.K[iy, ix]) if self.inb(iy, ix) else self.hg.K_OUT

    def los(self, a, b, need: float = EDGE_CLEAR, field=None) -> bool:
        field = self.clear if field is None else field
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(2, int(L / 0.5) + 1)
        t = np.linspace(0, 1, n)
        xs = ((a[0] + (b[0] - a[0]) * t - self.x0) / self.R).astype(int)
        ys = ((a[1] + (b[1] - a[1]) * t - self.y0) / self.R).astype(int)
        if (xs < 0).any() or (ys < 0).any() or (xs >= self.nx).any() or (ys >= self.ny).any():
            return False
        return bool((field[ys, xs] >= need).all())

    # ------------------------------------------------------------ graph
    def build_graph(self):
        S = int(LATTICE / self.R)
        nby, nbx = self.ny // S, self.nx // S
        C = self.clear[:nby * S, :nbx * S].reshape(nby, S, nbx, S).transpose(0, 2, 1, 3).reshape(nby, nbx, S * S)
        oy, ox = np.mgrid[0:S, 0:S]
        cdist = np.hypot(oy - (S - 1) / 2, ox - (S - 1) / 2).reshape(-1) * self.R
        score = np.minimum(C, 3.0) - 0.08 * cdist[None, None, :]
        arg = score.argmax(axis=2)
        best = np.take_along_axis(C, arg[..., None], axis=2)[..., 0]
        has = best >= NODE_CLEAR
        node_at = -np.ones((nby, nbx), int)
        nodes = []
        for by, bx in zip(*np.nonzero(has)):
            k = arg[by, bx]
            iy, ix = by * S + k // S, bx * S + k % S
            node_at[by, bx] = len(nodes)
            nodes.append([round(self.x0 + (ix + 0.5) * self.R, 2), round(self.y0 + (iy + 0.5) * self.R, 2)])
        edges = set()
        offs = [(0, 1), (1, 0), (1, 1), (1, -1), (1, 2), (2, 1), (1, -2), (2, -1)]
        for by, bx in zip(*np.nonzero(has)):
            a = node_at[by, bx]
            for dy, dx in offs:
                yy, xx = by + dy, bx + dx
                if 0 <= yy < nby and 0 <= xx < nbx and node_at[yy, xx] >= 0:
                    b = node_at[yy, xx]
                    if self.los(nodes[a], nodes[b]):
                        edges.add((min(a, b), max(a, b), 0))
        self.nodes, self.edges = nodes, edges
        self.add_crosswalks()
        self.prune()
        log(f"   graph: {len(self.nodes)} nodes, {len(self.edges)} edges "
            f"({sum(1 for e in self.edges if e[2])} crosswalk)")

    def _nearest_nodes(self, p, rmax, k=3):
        tree = cKDTree(np.array(self.nodes))
        d, i = tree.query(p, k=k, distance_upper_bound=rmax)
        return [int(j) for dd, j in zip(np.atleast_1d(d), np.atleast_1d(i)) if np.isfinite(dd)]

    def add_crosswalks(self):
        _, crossings = self.hg.road_markings(self.g, self.hub.bp["roads"])
        self.crossings = crossings
        added = 0
        for c in crossings:
            d = c["dir"]
            n = (-d[1], d[0])
            ends = []
            for side in (1, -1):
                hit = None
                t = c["width"] / 2 - 2.0
                while t <= c["width"] / 2 + 8.0:
                    p = (c["x"] + n[0] * side * t, c["y"] + n[1] * side * t)
                    if self.clear_at(*p) >= 1.0:
                        hit = (round(p[0] + n[0] * side * 0.5, 2), round(p[1] + n[1] * side * 0.5, 2))
                        break
                    t += 0.5
                ends.append(hit)
            if None in ends or not self.los(ends[0], ends[1], 0.5, self.cclear):
                continue
            ids = []
            for e in ends:
                nid = len(self.nodes)
                self.nodes.append(list(e))
                ids.append(nid)
                for j in self._nearest_nodes(e, 8.0, 3):
                    if j != nid and j < len(self.nodes) - 1 and self.los(e, self.nodes[j], 0.7):
                        self.edges.add((min(nid, j), max(nid, j), 0))
            self.edges.add((min(ids), max(ids), 1))
            added += 1
        self.n_cross = added

    def prune(self, min_nodes: int = 25):
        n = len(self.nodes)
        min_nodes = min(min_nodes, max(6, n // 20))
        parent = list(range(n))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        for a, b, _ in self.edges:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb
        sizes: Dict[int, int] = {}
        for i in range(n):
            sizes[find(i)] = sizes.get(find(i), 0) + 1
        keep = [i for i in range(n) if sizes[find(i)] >= min_nodes]
        remap = {o: k for k, o in enumerate(keep)}
        self.nodes = [self.nodes[i] for i in keep]
        self.comp = [find(i) for i in keep]
        cm = {c: k for k, c in enumerate(sorted(set(self.comp)))}
        self.comp = [cm[c] for c in self.comp]
        self.edges = {(remap[a], remap[b], f) for a, b, f in self.edges if a in remap and b in remap}
        self.tree = cKDTree(np.array(self.nodes)) if self.nodes else None
        self.adj: Dict[int, List[int]] = {i: [] for i in range(len(self.nodes))}
        for a, b, _ in self.edges:
            self.adj[a].append(b)
            self.adj[b].append(a)

    # ------------------------------------------------------------ POIs
    def attach(self, p, rmax=9.0) -> Optional[int]:
        if self.tree is None:
            return None
        d, idx = self.tree.query(p, k=6, distance_upper_bound=rmax)
        for dd, j in zip(d, idx):
            if np.isfinite(dd) and self.los(p, self.nodes[j], 0.6):
                return int(j)
        return None

    def dress_items(self) -> List[dict]:
        import hub_dress
        from hub_props import PropLib
        hub, g = self.hub, self.g
        pal = hub_dress.DESERT_PALETTE if hub.style_name == "desert" else hub_dress.GREEN_PALETTE
        lib = PropLib()
        sizes = {f"canon:{n}": tuple(r["size"]) for n, r in lib.canon.items()}
        try:
            for pc in json.loads((self.hb.EXPANSION_DIR / "kits" / "kit_lawford_street.json").read_text("utf-8"))["pieces"]:
                if isinstance(pc, dict) and pc.get("size"):
                    sizes[f"street:{pc['name']}"] = tuple(pc["size"])
        except Exception:
            pass
        d = hub_dress.Dresser(g, hub.seed, pal, sizes)
        doors = self.report.get("doors_detail", [])
        keep = [(x["x"] + x["facing"][0] * 3.0, x["y"] + x["facing"][1] * 3.0, 6.0) for x in doors]
        keep += [(x["x"], x["y"], 4.0) for x in doors]
        sp = self.report.get("spawn", {}).get("pos")
        if sp:
            keep.append((sp[0], sp[1], 6.0))
        keep += [(gt["x"], gt["y"], 10.0) for gt in self.report.get("gates", [])]
        d.reserve_points(keep)
        roads = hub.bp["roads"]
        d.fountains()
        d.traffic_lights(roads)
        d.street_lamps(roads)
        d.plazas()
        d.sidewalk_furniture(roads)
        return d.items

    def has_collision_near(self, x, y, r=1.5) -> bool:
        iy, ix = self.cell(x, y)
        n = int(math.ceil(r / self.R))
        sub = self.col[max(0, iy - n):iy + n + 1, max(0, ix - n):ix + n + 1]
        return bool(sub.any())

    def find_pois(self):
        hg = self.hg
        pois: List[dict] = []
        doors = self.report.get("doors_detail", [])
        door_xy = np.array([[d["x"], d["y"]] for d in doors]) if doors else np.zeros((0, 2))

        def near_door(x, y, r):
            return len(door_xy) and (np.hypot(door_xy[:, 0] - x, door_xy[:, 1] - y) < r).any()

        def add(t, x, y, h, **kw):
            if self.clear_at(x, y) < 0.8 or near_door(x, y, 2.6):
                return False
            n = self.attach((x, y))
            if n is None:
                return False
            pois.append(dict(t=t, x=round(x, 2), y=round(y, 2), h=round(h % 360, 1), n=n, **kw))
            return True

        items = self.dress_items()
        nb = nf = 0
        for it in items:
            ref = it["ref"]
            if "park_bench" in ref:
                if not self.has_collision_near(it["x"], it["y"], 1.6):
                    continue
                h = math.radians(it["h"])
                front = (math.sin(h), -math.cos(h))       # model -Y rotated by h
                x, y = it["x"] + front[0] * 1.5, it["y"] + front[1] * 1.5
                nb += add("bench", x, y, heading_to(*front))
            elif "fountain" in ref:
                cx, cy = it["x"], it["y"]
                got = 0
                for k in range(8):
                    a = k * math.pi / 4 + 0.3
                    for r in np.arange(2.0, 16.0, 0.5):
                        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
                        if self.clear_at(x, y) >= 1.0:
                            x, y = cx + math.cos(a) * (r + 0.6), cy + math.sin(a) * (r + 0.6)
                            if k % 2 == 0 and add("fountain", x, y, heading_to(cx - x, cy - y), c=[cx, cy]):
                                got += 1
                            break
                nf += 1 if got else 0
        # shop windows along facades facing pavement
        for b in self.hub.buildings:
            poly = b["polygon"]
            for i in range(len(poly)):
                (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
                L = math.hypot(bx - ax, by - ay)
                if L < 6:
                    continue
                ux, uy = (bx - ax) / L, (by - ay) / L
                ox, oy = uy, -ux                           # outward normal of a CCW polygon
                s = 3.0
                while s < L - 3.0:
                    x, y = ax + ux * s + ox * 1.6, ay + uy * s + oy * 1.6
                    if self.kind_at(x, y) in (hg.K_SIDEWALK, hg.K_PLAZA) and not near_door(x, y, 4.0):
                        add("window", x, y, heading_to(-ox, -oy))
                    s += 9.0
        # loiter spots beside doors
        for d in doors:
            fx, fy = d["facing"]
            lx, ly = -fy, fx
            for side in (1, -1):
                for fwd, lat in ((2.5, 3.0), (3.5, 3.6), (2.0, 4.2)):
                    x, y = d["x"] + fx * fwd + lx * lat * side, d["y"] + fy * fwd + ly * lat * side
                    if self.clear_at(x, y) >= 1.0 and self.kind_at(x, y) != hg.K_ROAD:
                        if add("door", x, y, heading_to(fx, fy), door=d["name"], dw=door_weight(d["name"])):
                            break
        # waterfront rails
        cand = (self.d_water <= 3.0) & (self.clear >= 1.0) & np.isin(self.K, [hg.K_SIDEWALK, hg.K_PLAZA, hg.K_BRIDGE,
                                                                               hg.K_BEACH])
        gy, gx = np.gradient(self.d_water)
        for iy, ix in self._spaced(cand, 14.0):
            x, y = self.x0 + (ix + 0.5) * self.R, self.y0 + (iy + 0.5) * self.R
            add("water", x, y, heading_to(-gx[iy, ix], -gy[iy, ix]))
        # open plaza spots (groups gather here)
        cand = (self.clear >= 4.0) & np.isin(self.K, [hg.K_PLAZA, hg.K_SIDEWALK, hg.K_BRIDGE])
        for iy, ix in self._spaced(cand, 16.0):
            x, y = self.x0 + (ix + 0.5) * self.R, self.y0 + (iy + 0.5) * self.R
            add("plaza", x, y, 0.0)
        # kerbs at zebra crossings
        for i, (a, b, f) in enumerate(sorted(self.edges)):
            if f:
                for p, q in ((a, b), (b, a)):
                    P, Q = self.nodes[p], self.nodes[q]
                    pois.append(dict(t="corner", x=P[0], y=P[1], h=heading_to(Q[0] - P[0], Q[1] - P[1]), n=p))
        self.pois = pois
        cnt: Dict[str, int] = {}
        for p in pois:
            cnt[p["t"]] = cnt.get(p["t"], 0) + 1
        log(f"   POIs: {cnt} (benches {nb}, fountains {nf})")

    def _spaced(self, mask, spacing):
        ys, xs = np.nonzero(mask)
        if not len(ys):
            return []
        rng = np.random.RandomState(len(ys) % 9973)
        order = rng.permutation(len(ys))
        taken = {}
        out = []
        cs = spacing / self.R
        for k in order:
            iy, ix = ys[k], xs[k]
            key = (int(iy // cs), int(ix // cs))
            ok = True
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    for (jy, jx) in taken.get((key[0] + dy, key[1] + dx), ()):
                        if (jy - iy) ** 2 + (jx - ix) ** 2 < cs * cs:
                            ok = False
                            break
            if ok:
                taken.setdefault(key, []).append((iy, ix))
                out.append((iy, ix))
        return out

    # ------------------------------------------------------------ activity
    def node_weights(self, boost: Dict[str, float]) -> np.ndarray:
        hg = self.hg
        P = np.array(self.nodes).reshape(-1, 2)
        w = np.ones(len(P))
        for d in self.report.get("doors_detail", []):
            dw = door_weight(d["name"])
            for key, b in boost.items():
                if key in d["name"].lower():
                    dw *= b
            dist = np.hypot(P[:, 0] - d["x"], P[:, 1] - d["y"])
            w += dw * np.exp(-dist / 35.0)
        sp = self.report.get("spawn", {}).get("pos")
        if sp:
            w += 3.0 * np.exp(-np.hypot(P[:, 0] - sp[0], P[:, 1] - sp[1]) / 70.0)
        kinds = np.array([self.kind_at(x, y) for x, y in P])
        w += 0.6 * (kinds == hg.K_PLAZA)
        w *= np.where(kinds == hg.K_GRASS, 0.5, 1.0)
        # small components are dead ends (medians, courtyards)
        csize = np.bincount(self.comp)
        w *= np.minimum(1.0, csize[self.comp] / 120.0)
        return w

    def to_json(self) -> dict:
        hg = self.hg
        kinds = {hg.K_SIDEWALK: "s", hg.K_PLAZA: "p", hg.K_BRIDGE: "b", hg.K_GRASS: "g", hg.K_BEACH: "e",
                 hg.K_ROAD: "r"}
        return {
            "schema": "7m.npc.paths/1",
            "scene": self.scene, "sector_id": self.sector_id,
            "generator": "tools/npc_population.py",
            "lattice": LATTICE, "node_clearance": NODE_CLEAR, "edge_clearance": EDGE_CLEAR,
            "nodes": [[n[0], n[1], kinds.get(self.kind_at(*n), "?")] for n in self.nodes],
            "edges": sorted([list(e) for e in self.edges]),
            "pois": [dict(id=i, **p) for i, p in enumerate(self.pois)],
            "spawn": self.report.get("spawn"),
            "stats": {"nodes": len(self.nodes), "edges": len(self.edges), "crosswalks": self.n_cross,
                      "components": int(max(self.comp) + 1) if self.comp else 0,
                      "collision_segments": len(self.segs)},
        }


# ==========================================================================
# placement of canonical NPCs
# ==========================================================================

def _tokens(s: str) -> List[str]:
    return [t for t in re.findall(r"[a-z]+", (s or "").lower()) if len(t) >= 4 and t not in
            ("lady", "male", "female", "questgiver", "junior", "master", "health", "safety", "inspector")]


def place_canonical(hw: HubWalk, npcs: List[dict]) -> List[dict]:
    """Return [{oid, x, y, h, door}] — beside a related door, on paving."""
    hg = hw.hg
    doors = [d for d in hw.report.get("doors_detail", [])]
    sp = hw.report.get("spawn", {}).get("pos") or [0, 0, 0]
    taken: List[Tuple[float, float]] = []
    used_doors: Dict[str, int] = {}
    out = []

    def ok(x, y, need=1.0, loose=False):
        if loose:
            iy, ix = hw.cell(x, y)
            if not hw.inb(iy, ix) or hw.lclear[iy, ix] < need:
                return False
        else:
            if hw.clear_at(x, y) < need:
                return False
            if hw.kind_at(x, y) not in (hg.K_SIDEWALK, hg.K_PLAZA, hg.K_BRIDGE, hg.K_GRASS):
                return False
        if any(math.hypot(x - a, y - b) < 2.5 for a, b in taken):
            return False
        if math.hypot(x - sp[0], y - sp[1]) < 3.0:
            return False
        for d in doors:              # never in a door's approach lane
            vx, vy = x - d["x"], y - d["y"]
            fwd = vx * d["facing"][0] + vy * d["facing"][1]
            lat = abs(-vx * d["facing"][1] + vy * d["facing"][0])
            if -0.5 < fwd < 6.0 and lat < 2.4:
                return False
        return loose or hw.tree is None or hw.attach((x, y), 9.0) is not None

    # anchor: the hub spawn, or (spawn inside a footprint / off the paving)
    # the nearest node of a large walk component
    anchor = list(sp[:2])
    iy, ix = hw.cell(*sp[:2])
    if not hw.inb(iy, ix) or hw.lclear[max(0, iy - 8):iy + 9, max(0, ix - 8):ix + 9].max() < 1.0:
        if hw.nodes:
            csize = np.bincount(hw.comp)
            P = np.array(hw.nodes)
            d = np.hypot(P[:, 0] - sp[0], P[:, 1] - sp[1]) + np.where(csize[hw.comp] >= 50, 0, 1e6)
            anchor = [float(v) for v in P[int(d.argmin())]]
            log(f"   spawn {sp[:2]} is off the walkable paving; anchoring canonical NPCs at {anchor}")
    by_dist = sorted(doors, key=lambda d: math.hypot(d["x"] - anchor[0], d["y"] - anchor[1]))
    for n in npcs:
        toks = _tokens(n.get("name", ""))
        door = None
        for d in doors:
            dt = _tokens(d["name"])
            if any(a[:5] == b[:5] for a in toks for b in dt):
                door = d
                break
        if door is None and re.search(r"barkeeper|bartender", n.get("name", ""), re.I):
            pubs = [d for d in by_dist if door_class(d["name"]) == "pub"]
            door = pubs[0] if pubs else None
        if door is None:
            near = [d for d in by_dist if math.hypot(d["x"] - anchor[0], d["y"] - anchor[1]) < 80]
            near.sort(key=lambda d: (used_doors.get(d["name"], 0), math.hypot(d["x"] - anchor[0], d["y"] - anchor[1])))
            door = near[0] if near else None
        spot = None
        if door is not None:
            fx, fy = door["facing"]
            lx, ly = -fy, fx
            k = used_doors.get(door["name"], 0)
            sides = (1, -1) if k % 2 == 0 else (-1, 1)
            for loose in (False, True):
                for fwd in (2.5, 3.5, 4.5, 2.0, 5.5, 7.0):
                    for lat in (3.2, 4.0, 5.0, 6.0, 7.5):
                        for side in sides:
                            x, y = door["x"] + fx * fwd + lx * lat * side, door["y"] + fy * fwd + ly * lat * side
                            if ok(x, y, loose=loose):
                                spot = (x, y, heading_to(fx, fy))
                                break
                        if spot:
                            break
                    if spot:
                        break
                if spot:
                    break
            used_doors[door["name"]] = k + 1
        if spot is None:
            # beside the hub spawn, facing it
            for loose in (False, True):
                radii = ((0.0, 3.0, 5.0, 6.5, 8.0, 10.0, 13.0, 16.0, 20.0, 25.0, 30.0) if anchor != list(sp[:2])
                         else (6.0, 7.5, 9.0, 11.0, 14.0, 17.0, 20.0, 25.0, 30.0))
                for r in radii:
                    for a in range(0, 360, 20):
                        ang = math.radians(a + 13 * len(out))
                        x, y = anchor[0] + math.cos(ang) * r, anchor[1] + math.sin(ang) * r
                        if ok(x, y, loose=loose):
                            if r == 0.0:       # on the anchor: face away from the (blocked) spawn
                                hd = heading_to(x - sp[0], y - sp[1])
                            else:              # around it: face the anchor
                                hd = heading_to(anchor[0] - x, anchor[1] - y)
                            spot = (float(x), float(y), hd)
                            break
                    if spot:
                        break
                if spot:
                    break
        if spot is None:
            log(f"   WARN no spot for canonical {n['oid']} {n.get('name')}")
            continue
        taken.append(spot[:2])
        out.append(dict(oid=int(n["oid"]), x=round(spot[0], 2), y=round(spot[1], 2), h=spot[2],
                        door=door["name"] if door else None))
    return out


# ==========================================================================
# ambient roster
# ==========================================================================

def _pick_name(rng, names_mix):
    keys = list(names_mix)
    key = rng.choices(keys, weights=[names_mix[k] for k in keys])[0]
    row, g = rng.choice(NAME_ROWS[key])
    if g == "*":
        g = "M" if rng.random() < 0.55 else "F"
    if key == "worker" and rng.random() < 0.8:
        g = "M"
    return key, row, g


def _barks(rng, theme, alt=None, n=4) -> List[str]:
    pool = list(BARKS[theme]) + (list(BARKS[alt]) if alt else []) + BARKS["generic"][:2]
    rng.shuffle(pool)
    return pool[:n]


def make_ambient(hw: HubWalk, scene_idx: int, plan: dict, wardrobe: Wardrobe, names: Dict[int, Tuple[str, str]],
                 canon_spots: List[dict]) -> List[dict]:
    rng = random.Random(f"npc:{hw.scene}")
    w = hw.node_weights(plan.get("boost", {}))
    P = np.array(hw.nodes)
    pois = hw.pois
    poi_w = np.array([w[p["n"]] * (p.get("dw", 1.0) if p["t"] == "door" else 1.0) *
                      {"bench": 1.3, "fountain": 1.6, "window": 0.8, "door": 1.0, "water": 1.1, "plaza": 1.0,
                       "corner": 0.4}.get(p["t"], 1.0) for p in pois]) if pois else np.zeros(0)
    taken: List[Tuple[float, float]] = [(c["x"], c["y"]) for c in canon_spots]
    # keep clear of the quest agent's NPCs (data/expansion/npcs/quests_*.json)
    for qf in sorted(NPC_DIR.glob("quests_*.json")):
        try:
            q = json.loads(qf.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        if int(q.get("sector_id", 0)) == hw.sector_id:
            taken += [(float(n["x"]), float(n["y"])) for n in q.get("npcs", []) if "x" in n and "y" in n]
    sp = hw.report.get("spawn", {}).get("pos") or [0, 0, 0]
    out: List[dict] = []
    oid = OID_BASE + scene_idx * 10000

    def free(x, y, r=2.0):
        if math.hypot(x - sp[0], y - sp[1]) < 4.0:
            return False
        return all(math.hypot(x - a, y - b) >= r for a, b in taken)

    def npc(kind, x, y, h, behavior, chatty_p=0.2):
        nonlocal oid
        key, row, g = _pick_name(rng, plan["names"])
        label = names.get(row, ("", "Stranger"))[1]
        ap = wardrobe.pick(rng, g)
        b = dict(behavior)
        b["seed"] = oid
        if rng.random() < chatty_p:
            b["barks"] = _barks(rng, plan["theme"], plan.get("alt"))
        rec = dict(oid=oid, name=label, stable_id=row, role="ambient", gender=g, quest_ids=[],
                   x=round(x, 2), y=round(y, 2), h=round(h % 360, 1), appearance=ap, behavior=b)
        oid += 1
        taken.append((x, y))
        out.append(rec)
        return rec

    total = plan["count"]
    mix = plan["mix"]
    n_group_npcs = int(round(total * mix.get("group", 0)))
    n_worker = int(round(total * mix.get("worker", 0)))
    n_idler = int(round(total * mix.get("idler", 0)))
    n_walker = total - n_group_npcs - n_worker - n_idler

    # --- groups at plaza spots / fountains
    gid = 0
    cands = [i for i, p in enumerate(pois) if p["t"] in ("plaza", "fountain", "bench")]
    placed = 0
    tries = 0
    while placed < n_group_npcs and cands and tries < 200:
        tries += 1
        i = rng.choices(cands, weights=[poi_w[c] for c in cands])[0]
        p = pois[i]
        size = min(n_group_npcs - placed, rng.choice([2, 3, 3, 4]))
        if size < 2:
            break
        if p["t"] == "plaza":
            cx, cy = p["x"], p["y"]
        else:     # step 2 u further out from the feature so the circle stays on paving
            hh = math.radians(p["h"])
            cx, cy = p["x"] - math.sin(hh) * 1.8, p["y"] + math.cos(hh) * 1.8
        if not free(cx, cy, 5.0) or hw.clear_at(cx, cy) < 2.2:
            continue
        r = 1.15 if size <= 3 else 1.35
        a0 = rng.uniform(0, 2 * math.pi)
        spots = []
        for k in range(size):
            a = a0 + 2 * math.pi * k / size + rng.uniform(-0.25, 0.25)
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            if hw.clear_at(x, y) < 0.6:
                break
            spots.append((x, y, heading_to(cx - x, cy - y)))
        if len(spots) < size:
            continue
        gname = f"g{gid}"
        gid += 1
        for x, y, h in spots:
            npc("group", x, y, h, dict(type="group", group=gname, center=[round(cx, 2), round(cy, 2)], poi=i),
                chatty_p=0.35)
        placed += size

    # --- workers (docks): a few work spots near the water / on piers
    work = [i for i, p in enumerate(pois) if p["t"] in ("water", "plaza", "bench", "door")]
    for _ in range(n_worker):
        if not work:
            break
        i = rng.choices(work, weights=[poi_w[c] for c in work])[0]
        p = pois[i]
        near = [j for j in work if j != i and 8 < math.hypot(pois[j]["x"] - p["x"], pois[j]["y"] - p["y"]) < 70
                and hw.comp[pois[j]["n"]] == hw.comp[p["n"]]]
        rng.shuffle(near)
        spots = [i] + near[:2]
        if not free(p["x"], p["y"], 2.5):
            continue
        npc("worker", p["x"], p["y"], p["h"], dict(type="worker", spots=spots, home=[p["x"], p["y"]]),
            chatty_p=0.25)

    # --- idlers at POIs
    idle_c = [i for i, p in enumerate(pois) if p["t"] in ("bench", "fountain", "window", "door", "water", "corner")]
    for _ in range(n_idler):
        for _try in range(30):
            if not idle_c:
                break
            i = rng.choices(idle_c, weights=[poi_w[c] for c in idle_c])[0]
            p = pois[i]
            if free(p["x"], p["y"], 2.5):
                npc("idler", p["x"], p["y"], p["h"], dict(type="idler", poi=i, home=[p["x"], p["y"]],
                                                          roam=round(rng.uniform(0.2, 0.6), 2)), chatty_p=0.25)
                break

    # --- walkers spread over the graph by activity weight
    big = np.array([w[i] for i in range(len(P))])
    for _ in range(n_walker):
        for _try in range(40):
            i = int(rng.choices(range(len(P)), weights=big ** 1.5)[0])
            x, y = P[i]
            if free(x, y, 4.0):
                npc("walker", x, y, rng.uniform(0, 360),
                    dict(type="walker", home=[round(x, 2), round(y, 2)], leash=round(rng.uniform(55, 110), 1),
                         speed=round(rng.uniform(3.2, 4.4), 2), node=i), chatty_p=0.15)
                break
    return out


# ==========================================================================
# interiors
# ==========================================================================

class InteriorWalk:
    R = 0.25

    def __init__(self, scene: str):
        self.scene = scene
        self.plan = json.loads((INTERIORS_DIR / f"{scene}.json").read_text("utf-8"))
        rooms = self.plan["rooms"]
        self.x0 = min(r["x0"] for r in rooms) - 2
        self.y0 = min(r["y0"] for r in rooms) - 2
        x1 = max(r["x1"] for r in rooms) + 2
        y1 = max(r["y1"] for r in rooms) + 2
        self.nx, self.ny = int((x1 - self.x0) / self.R), int((y1 - self.y0) / self.R)
        inside = np.zeros((self.ny, self.nx), bool)
        for r in rooms:
            a, b = self.cell(r["x0"] + 0.3, r["y0"] + 0.3)
            c, d = self.cell(r["x1"] - 0.3, r["y1"] - 0.3)
            inside[a:c + 1, b:d + 1] = True
        self.segs = collision_segments(scene)
        col = rasterize_segments(self.segs, self.x0, self.y0, self.nx, self.ny, self.R)
        self.clear = ndimage.distance_transform_edt(inside & ~col) * self.R
        sp = self.plan.get("entry_spawn", {}).get("pos") or [0, 0, 0]
        self.spawn = sp
        self.sector_id = int(self.plan["sector_id"])
        doors = []
        for p in self.plan.get("portals", []):
            room = next((r for r in rooms if r["id"] == p.get("room")), None)
            if room is None:
                continue
            side, at = p.get("side"), float(p.get("at", 0))
            x = {"S": at, "N": at, "E": room["x1"], "W": room["x0"]}[side]
            y = {"S": room["y0"], "N": room["y1"], "E": at, "W": at}[side]
            doors.append((x, y))
        self.doors = doors

    def cell(self, x, y):
        return int((y - self.y0) / self.R), int((x - self.x0) / self.R)

    def clear_at(self, x, y):
        iy, ix = self.cell(x, y)
        if 0 <= iy < self.ny and 0 <= ix < self.nx:
            return float(self.clear[iy, ix])
        return 0.0

    def fix(self, x, y, need=0.45, taken=()):
        def good(px, py):
            return (self.clear_at(px, py) >= need and all(math.hypot(px - a, py - b) >= 2.0 for a, b in taken)
                    and all(math.hypot(px - a, py - b) >= 2.5 for a, b in self.doors)
                    and math.hypot(px - self.spawn[0], py - self.spawn[1]) >= 2.0)
        if good(x, y):
            return x, y, False
        for r in np.arange(0.25, 4.01, 0.25):
            for a in range(0, 360, 15):
                px, py = x + math.cos(math.radians(a)) * r, y + math.sin(math.radians(a)) * r
                if good(px, py):
                    return round(px, 2), round(py, 2), True
        return x, y, False


# ==========================================================================
# scenes_meta write-back (npcs[] x/y/h only)
# ==========================================================================

def _dump_like(path: Path, data: dict, original: str) -> str:
    for ea in (True, False):
        for nl in ("\n", ""):
            if json.dumps(json.loads(original), indent=2, ensure_ascii=ea) + nl == original:
                return json.dumps(data, indent=2, ensure_ascii=ea) + nl
    return json.dumps(data, indent=2) + "\n"


def write_meta_positions(scene: str, spots: Dict[int, dict]) -> int:
    path = META_DIR / f"{scene}.json"
    if not path.exists():
        return 0
    original = path.read_text("utf-8")          # re-read right before writing
    rec = json.loads(original)
    n = 0
    for npc in rec.get("npcs", []):
        s = spots.get(int(npc["oid"]))
        if s is None:
            continue
        for k in ("x", "y", "h"):
            if npc.get(k) != s[k]:
                npc[k] = s[k]
                n += 1
    if n:
        path.write_text(_dump_like(path, rec, original), "utf-8")
    return n


# ==========================================================================
# drivers
# ==========================================================================

def build_hub(scene: str, wardrobe: Wardrobe, names) -> dict:
    log(f"== {scene}")
    hw = HubWalk(scene)
    hw.build_graph()
    hw.find_pois()
    meta = json.loads((META_DIR / f"{scene}.json").read_text("utf-8"))
    canon = meta.get("npcs", [])
    spots = place_canonical(hw, canon)
    by_oid = {s["oid"]: s for s in spots}
    plan = HUB_PLAN[scene]
    amb = make_ambient(hw, ALL_SCENES.index(scene), plan, wardrobe, names, spots)
    records = []
    for n in canon:
        s = by_oid.get(int(n["oid"]))
        if s is None:
            continue
        role = n.get("role", "quest_giver")
        ap = n.get("appearance") or {}
        errs = wardrobe.check(ap) if ap else []
        if errs:
            log(f"   WARN canonical {n['oid']} appearance: {errs}")
        rng = random.Random(int(n["oid"]))
        records.append(dict(oid=int(n["oid"]), name=n.get("name"), stable_id=n.get("stable_id"), role=role,
                            gender=n.get("gender", "M"), quest_ids=[], x=s["x"], y=s["y"], h=s["h"],
                            canonical=True, near_door=s["door"],
                            behavior=dict(type="stationary", seed=int(n["oid"]),
                                          greet=rng.sample(GREETS.get(role, GREETS["quest_giver"]), 2))))
    NPC_DIR.mkdir(parents=True, exist_ok=True)
    (NPC_DIR / f"{scene}.paths.json").write_text(json.dumps(hw.to_json(), separators=(",", ":")), "utf-8")
    out = {"schema": "7m.npcs/1", "scene": scene, "sector_id": hw.sector_id, "generator": "tools/npc_population.py",
           "npcs": records + amb}
    (NPC_DIR / f"{scene}.json").write_text(json.dumps(out, indent=1), "utf-8")
    changed = write_meta_positions(scene, {s["oid"]: s for s in spots})
    kinds: Dict[str, int] = {}
    for a in amb:
        kinds[a["behavior"]["type"]] = kinds.get(a["behavior"]["type"], 0) + 1
    log(f"   canonical re-placed {len(spots)}/{len(canon)} ({changed} meta fields), ambient {len(amb)} {kinds}")
    for s in spots:
        log(f"     {s['oid']} -> ({s['x']}, {s['y']}) h={s['h']} beside {s['door']!r}")
    return dict(scene=scene, canonical=len(spots), canonical_total=len(canon), ambient=len(amb), kinds=kinds,
                graph=hw.to_json()["stats"], pois=len(hw.pois))


def build_interior(scene: str, wardrobe: Wardrobe, names) -> dict:
    log(f"== {scene}")
    iw = InteriorWalk(scene)
    meta = json.loads((META_DIR / f"{scene}.json").read_text("utf-8"))
    canon = meta.get("npcs", [])
    taken: List[Tuple[float, float]] = []
    spots = {}
    records = []
    for n in canon:
        x, y, moved = iw.fix(float(n["x"]), float(n["y"]), taken=taken)
        h = heading_to(iw.spawn[0] - x, iw.spawn[1] - y)
        spots[int(n["oid"])] = dict(x=round(x, 2), y=round(y, 2), h=h)
        taken.append((x, y))
        if moved:
            log(f"   moved {n['oid']} {n.get('name')} ({n['x']},{n['y']}) -> ({x},{y}) clear={iw.clear_at(x, y):.2f}")
        rng = random.Random(int(n["oid"]))
        role = n.get("role", "quest_giver")
        records.append(dict(oid=int(n["oid"]), name=n.get("name"), stable_id=n.get("stable_id"), role=role,
                            gender=n.get("gender", "M"), quest_ids=[], x=round(x, 2), y=round(y, 2), h=h,
                            canonical=True,
                            behavior=dict(type="stationary", seed=int(n["oid"]),
                                          greet=rng.sample(GREETS.get(role, GREETS["quest_giver"]), 2))))
    plan = INTERIOR_PLAN.get(scene, dict(count=0, names={"guest": 1}, theme="generic"))
    rng = random.Random(f"npc:{scene}")
    oid = OID_BASE + ALL_SCENES.index(scene) * 10000
    amb = []
    props = [p for p in iw.plan.get("props", []) if not str(p.get("piece", "")).startswith(("ceiling", "menu", "sign"))]
    for _ in range(plan["count"]):
        for _try in range(200):
            if not props:
                break
            p = rng.choice(props)
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(1.4, 2.4)
            x, y = p["x"] + math.cos(a) * r, p["y"] + math.sin(a) * r
            if iw.clear_at(x, y) < 0.55 or any(math.hypot(x - u, y - v) < 2.2 for u, v in taken):
                continue
            if any(math.hypot(x - u, y - v) < 3.0 for u, v in iw.doors) or math.hypot(x - iw.spawn[0], y - iw.spawn[1]) < 3.0:
                continue
            key, row, g = _pick_name(rng, plan["names"])
            ap = wardrobe.pick(rng, g)
            b = dict(type="idler", home=[round(x, 2), round(y, 2)], roam=0.0, seed=oid)
            if rng.random() < 0.4:
                b["barks"] = _barks(rng, plan["theme"])
            amb.append(dict(oid=oid, name=names.get(row, ("", "Guest"))[1], stable_id=row, role="ambient", gender=g,
                            quest_ids=[], x=round(x, 2), y=round(y, 2), h=heading_to(p["x"] - x, p["y"] - y),
                            appearance=ap, behavior=b))
            taken.append((x, y))
            oid += 1
            break
    NPC_DIR.mkdir(parents=True, exist_ok=True)
    out = {"schema": "7m.npcs/1", "scene": scene, "sector_id": iw.sector_id, "generator": "tools/npc_population.py",
           "npcs": records + amb}
    (NPC_DIR / f"{scene}.json").write_text(json.dumps(out, indent=1), "utf-8")
    changed = write_meta_positions(scene, spots)
    log(f"   canonical checked {len(canon)} ({changed} meta fields changed), ambient {len(amb)}")
    return dict(scene=scene, canonical=len(canon), canonical_total=len(canon), ambient=len(amb))


ALL_SCENES = HUBS + INTERIORS


def cmd_build(scenes: List[str]) -> int:
    wardrobe = Wardrobe()
    names = load_names()
    log("clothing pools: " + ", ".join(f"{k}={len(v)}" for k, v in wardrobe.pools.items()))
    summary = []
    for s in scenes or ALL_SCENES:
        if s in HUBS:
            summary.append(build_hub(s, wardrobe, names))
        elif s in INTERIORS:
            summary.append(build_interior(s, wardrobe, names))
        else:
            log(f"unknown scene {s}")
    log(json.dumps(summary, indent=1))
    return 0


# ==========================================================================
# render
# ==========================================================================

KIND_RGB = {}


def cmd_render(scene: str, out: str, trails: Optional[str] = None, crop: Optional[str] = None) -> int:
    from PIL import Image, ImageDraw
    import hub_builder as hb
    import hub_ground as hg
    hub = hb.Hub(scene)
    g = hub.grid
    pal = {hg.K_OUT: (20, 20, 24), hg.K_ROAD: (70, 70, 76), hg.K_SIDEWALK: (165, 160, 150), hg.K_PLAZA: (190, 175, 145),
           hg.K_PARKING: (85, 85, 92), hg.K_GRASS: (95, 140, 70), hg.K_TREES: (55, 95, 50), hg.K_SAND: (200, 180, 130),
           hg.K_ROCK: (150, 105, 75), hg.K_WATER: (40, 80, 140), hg.K_SHALLOW: (70, 120, 170), hg.K_BEACH: (220, 205, 160),
           hg.K_POOL: (80, 150, 200), hg.K_BRIDGE: (140, 140, 140), hg.K_RIDGE: (120, 90, 70)}
    S = 2  # px per u
    img = np.zeros((g.ny, g.nx, 3), np.uint8)
    for k, c in pal.items():
        img[g.kind == k] = c
    img[g.footprint] = (45, 40, 55)
    img = np.repeat(np.repeat(img, int(hg.G * S), 0), int(hg.G * S), 1)[::-1]
    im = Image.fromarray(img)
    dr = ImageDraw.Draw(im, "RGBA")
    H = im.size[1]

    def P(x, y):
        return ((x - g.x0) * S, H - (y - g.y0) * S)

    paths = json.loads((NPC_DIR / f"{scene}.paths.json").read_text("utf-8"))
    npcs = json.loads((NPC_DIR / f"{scene}.json").read_text("utf-8"))["npcs"]
    nodes = paths["nodes"]
    for a, b, f in paths["edges"]:
        dr.line([P(*nodes[a][:2]), P(*nodes[b][:2])], fill=(255, 220, 0, 255) if f else (255, 255, 255, 70),
                width=3 if f else 1)
    poi_c = {"bench": (0, 200, 255), "fountain": (0, 120, 255), "window": (255, 150, 0), "door": (255, 80, 80),
             "water": (0, 255, 200), "plaza": (200, 200, 255), "corner": (255, 255, 0)}
    for p in paths["pois"]:
        x, y = P(p["x"], p["y"])
        dr.rectangle([x - 2, y - 2, x + 2, y + 2], outline=poi_c.get(p["t"], (255, 255, 255)) + (200,))
    if trails:
        tr = json.loads(Path(trails).read_text("utf-8"))
        for oid, pts in tr.get("trails", {}).items():
            if len(pts) > 1:
                dr.line([P(x, y) for x, y in pts], fill=(255, 60, 200, 200), width=2)
    bcol = {"walker": (255, 60, 200), "idler": (0, 230, 255), "group": (255, 255, 0), "worker": (255, 140, 0),
            "stationary": (255, 0, 0)}
    for n in npcs:
        x, y = P(n["x"], n["y"])
        c = bcol.get(n["behavior"]["type"], (255, 255, 255))
        r = 6 if n.get("canonical") else 3
        dr.ellipse([x - r, y - r, x + r, y + r], fill=c + (255,), outline=(0, 0, 0, 255))
        hh = math.radians(n["h"])
        dr.line([(x, y), (x + math.sin(hh) * 9, y + math.cos(hh) * 9)], fill=(0, 0, 0, 255), width=2)
        if n.get("canonical"):
            dr.text((x + 8, y - 6), n.get("name", "?"), fill=(255, 255, 255, 255))
    sp = paths.get("spawn") or {}
    if sp.get("pos"):
        x, y = P(*sp["pos"][:2])
        dr.rectangle([x - 6, y - 6, x + 6, y + 6], outline=(0, 255, 0, 255), width=2)
    if crop:
        x0, y0, x1, y1 = [float(v) for v in crop.split(",")]
        a, b = P(x0, y1)
        c, d = P(x1, y0)
        im = im.crop((int(a), int(b), int(c), int(d)))
    im.save(out)
    log(f"wrote {out} {im.size}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("scenes", nargs="*")
    r = sub.add_parser("render")
    r.add_argument("scene")
    r.add_argument("out")
    r.add_argument("--trails")
    r.add_argument("--crop", help="x0,y0,x1,y1 world")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        return cmd_build(a.scenes)
    return cmd_render(a.scene, a.out, a.trails, a.crop)


if __name__ == "__main__":
    sys.exit(main())
