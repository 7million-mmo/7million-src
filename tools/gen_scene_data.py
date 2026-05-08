"""Generate per-scene JSON metadata under ``data/scenes_meta/``.

Reads the canonical Py2-pickled config files shipped with the game:

* ``data/scenes/scenes.inc``        — sector-id → scene-file mapping
* ``data/config/portalToSector.inc`` — portal-oid → destination sector
* ``data/config/clothes.ini``       — full clothing pool (face/skin/hair/
                                       body/legs/shoes IDs, gendered)

For every interactive scene the generator emits a JSON record listing the
NPCs (with **unique** randomized appearance), starter quests and inbound
portals. NPC outfits/positions are derived from a sector-seeded RNG so
re-running the script is deterministic.

Usage:

    python tools/gen_scene_data.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import random
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "scenes_meta"
NAME_CSV = ROOT / "data" / "texts" / "eng_name.csv"
SCENES_INC = ROOT / "data" / "scenes" / "scenes.inc"
PORTAL_INC = ROOT / "data" / "config" / "portalToSector.inc"
CLOTHES_INI = ROOT / "data" / "config" / "clothes.ini"


# ---------------------------------------------------------------------------
# Pickled config helpers
# ---------------------------------------------------------------------------

def _load_pickle_shim():
    spec = importlib.util.spec_from_file_location(
        "_pcs", ROOT / "gameclient" / "proto" / "framework" / "_pyconfigshim.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _read_sectors() -> Dict[int, str]:
    pcs = _load_pickle_shim()
    cp = pcs.loadPy2ConfigPickle(SCENES_INC.read_bytes())
    out: Dict[int, str] = {}
    for k, v in cp.items("Sectors"):
        try:
            scene_path = eval(v, {}, {})[0]  # ['data/scenes/foo.ini', ...]
            out[int(k)] = Path(scene_path).stem
        except Exception:
            continue
    return out


def _read_portals() -> Dict[int, int]:
    if not PORTAL_INC.exists():
        return {}
    pcs = _load_pickle_shim()
    cp = pcs.loadPy2ConfigPickle(PORTAL_INC.read_bytes())
    out: Dict[int, int] = {}
    for s in cp.sections():
        for k, v in cp.items(s):
            try:
                out[int(k)] = int(v)
            except (ValueError, TypeError):
                continue
    return out


# ---------------------------------------------------------------------------
# Clothing pool — extracted directly from clothes.ini
# ---------------------------------------------------------------------------

def _read_clothing_pool() -> dict[str, list[int]]:
    """Return ``{slot+gender: [resource_ids]}`` enumerating every clothing
    entry shipped in the game. Slots: face/skin/hair/body/legs/shoes.
    Gender suffix ``_m`` / ``_f`` derived from the resource name."""
    out: dict[str, list[int]] = {f"{s}_{g}": []
                                 for s in ("face", "skin", "hair",
                                           "body", "legs", "shoes")
                                 for g in ("m", "f")}
    cur_name = cur_id = cur_slot = None

    def flush():
        if cur_id is None or cur_slot not in {"face", "skin", "hair",
                                              "body", "legs", "shoes"}:
            return
        n = cur_name.lower()
        is_f = "female" in n
        is_m = ("male" in n) and not is_f
        if is_f:
            out[f"{cur_slot}_f"].append(cur_id)
        elif is_m:
            out[f"{cur_slot}_m"].append(cur_id)

    for line in CLOTHES_INI.read_text().splitlines():
        m = re.match(r"^Clothing\s+(\S+):\s*(\d+)", line)
        if m:
            flush()
            cur_name, cur_id, cur_slot = m.group(1), int(m.group(2)), None
            continue
        m = re.match(r"^\s+Slot:\s*(\S+)", line)
        if m:
            cur_slot = m.group(1)
    flush()
    # Drop empties so we don't accidentally pick id 0.
    return {k: v for k, v in out.items() if v}


CLOTHING_POOL = _read_clothing_pool()


def _pick_appearance(rng: random.Random, gender: str) -> dict:
    """Return one fully-random appearance dict for an NPC.

    Resource IDs are chosen from the gender-matching clothing pool so the
    client's ``Customizable.dressSet`` doesn't reject the slot. Body type
    matches gender (BT_male_normal=0 / BT_female_normal=3).
    """
    g = "f" if gender == "F" else "m"
    body_type = 3 if g == "f" else 0
    return {
        "body_type": body_type,
        "face":  rng.choice(CLOTHING_POOL[f"face_{g}"]),
        "skin":  rng.choice(CLOTHING_POOL[f"skin_{g}"]),
        "hair":  rng.choice(CLOTHING_POOL[f"hair_{g}"]),
        "shirt_id": rng.choice(CLOTHING_POOL[f"body_{g}"]),
        "legs_id":  rng.choice(CLOTHING_POOL[f"legs_{g}"]),
        "shoes_id": rng.choice(CLOTHING_POOL[f"shoes_{g}"]),
    }


# ---------------------------------------------------------------------------
# Name-pool curation
# ---------------------------------------------------------------------------

# Strings that mark a row as unsuitable for use as a generic NPC display name.
_NAME_BLACKLIST = (
    "Gang Member", "Cousin", "(Copy)", "Trailer_", "Test", "test_",
    "Screenshot_", "MiniGame", "Bodyguard", "Vendor", "Guard",
    "_Char", "PrisonGuard", "ScriptingTest", "guard",
    "pub_", "_npc", "Officer C", "_m_0", "_f_0", "vis_",
    "Hooker", "_DJ", "Member ",
)


def _looks_like_person(label: str) -> bool:
    if not label:
        return False
    lab = label.strip()
    if any(b in lab for b in _NAME_BLACKLIST):
        return False
    # Strip the [C]/[L]/[S] district tag.
    if lab.startswith("[") and "]" in lab:
        lab = lab.split("]", 1)[1].strip()
    if not lab:
        return False
    # Reject obvious asset-style ids (snake_case, digits-heavy, etc.).
    if "_" in lab or any(ch.isdigit() for ch in lab):
        return False
    if not lab[0].isalpha():
        return False
    # Must contain a space (first + last name) to look human.
    if " " not in lab:
        return False
    return 4 <= len(lab) <= 40


def _gender_of(name: str) -> str:
    """Heuristic: female if the *given* name (first token after tags) is
    on the curated female list."""
    bare = name.split("]", 1)[-1].strip()
    first = bare.split(" ", 1)[0].strip("'\"")
    return "F" if first in _FEMALE_FIRST_NAMES else "M"


# A liberal but safe set of female given names that occur in the cast.
_FEMALE_FIRST_NAMES = {
    "Tamara", "Suzie", "Jenny", "Maria", "Lilly", "Emily", "Britney",
    "Gilda", "Natalie", "Lauren", "Oma", "Danielle", "Jane", "Kim",
    "Rosie", "Mary", "Susie", "Juliet", "Moira", "Daisy", "Shirley",
    "Janie", "Hooker", "Alexandria", "Cyndy", "Donna", "Eva", "Erika",
    "Fiona", "Fran", "Jolina", "Lucy", "Lynda", "Maggie", "Maureen",
    "Megan", "Nicola", "Olive", "Penelope", "Posie", "Sarah", "Sally",
    "Smash", "Vera", "Siobhan", "Esmeralda", "Ms.",
}


def _read_names() -> List[Tuple[int, str, str]]:
    """Return a curated list of ``(stable_id, display, gender)`` rows."""
    rows: List[Tuple[int, str, str]] = []
    with NAME_CSV.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.rstrip("\n").split(";")
            if len(parts) < 2:
                continue
            try:
                sid = int(parts[0])
            except ValueError:
                continue
            label = parts[1]
            if not _looks_like_person(label):
                continue
            rows.append((sid, label, _gender_of(label)))
    # Stable, deterministic ordering.
    rows.sort(key=lambda r: r[0])
    return rows


# ---------------------------------------------------------------------------
# Scene categorization & content rules
# ---------------------------------------------------------------------------

def _category(scene_name: str) -> str | None:
    n = scene_name.lower()
    if n.startswith("template_") or n.startswith("test") or n.startswith("export_"):
        return None
    if n.startswith("intro_") or n in ("video_stage", "trailer_world"):
        return None
    if n.startswith("cc_scene_"):
        return "district"
    if n == "cc_scene":
        return "district"
    if n.startswith("hub_"):
        return "hub"
    if n.startswith("pub_"):
        return "pub"
    if n.startswith("vipclub_"):
        return "vipclub"
    if n.startswith("target_"):
        return "target"
    return "misc"


# How many NPCs (and of which roles) populate each scene category.
# Each entry is (role, title_stable_id) — title 0 means no overhead title.
T_BAG, T_CLOTH, T_PLAN, T_TRAINER, T_TOOL = 1, 2, 3, 4, 5
T_BARKEEPER, T_GENERAL, T_GEN_TOOL, T_SPECIALS = 6, 7, 8, 9

_ROSTER_BY_CATEGORY: Dict[str, List[Tuple[str, int]]] = {
    "district": [
        ("quest_giver", 0), ("quest_giver", 0), ("quest_giver", 0),
        ("vendor", T_BAG), ("vendor", T_CLOTH), ("vendor", T_TOOL),
        ("trainer", T_TRAINER),
    ],
    "hub": [
        ("quest_giver", 0), ("quest_giver", 0),
        ("vendor", T_GENERAL),
    ],
    "pub": [
        ("vendor", T_BARKEEPER),
        ("quest_giver", 0), ("quest_giver", 0),
    ],
    "vipclub": [
        ("quest_giver", 0),
        ("vendor", T_SPECIALS),
        ("trainer", T_TRAINER),
    ],
    "target": [
        ("quest_giver", 0),
        ("vendor", T_GENERAL),
    ],
    "misc": [
        ("quest_giver", 0),
    ],
}


# Friendly display name for a scene (used in chat / minimap).
def _display_name(scene_name: str, category: str) -> str:
    n = scene_name
    for prefix in ("cc_scene_", "hub_", "pub_", "vipclub_", "target_"):
        if n.startswith(prefix):
            n = n[len(prefix):]
            break
    n = n.replace("_", " ").strip()
    return n.title() if n else scene_name


# Faction (used by quest-giver flavour) inferred from scene name suffix.
def _faction(scene_name: str) -> str:
    n = scene_name.lower()
    if "curam" in n or n.endswith(("_cc", "_cd", "_ce", "_cf", "_cg",
                                    "_ch", "_cj", "_ck", "_cl", "_cm",
                                    "_cn", "_ca", "_cb")):
        return "curam"
    if "lawford" in n or n.endswith(("_lc", "_ld", "_le", "_lg", "_lh",
                                      "_li", "_lj", "_lk", "_ll", "_lm")):
        return "lawford"
    if "stimato" in n or n.endswith(("_sb", "_sc", "_sd", "_se", "_sg",
                                      "_sh", "_si", "_sj", "_sk", "_sl",
                                      "_sm", "_sn")):
        return "stimato"
    return "shared"


# ---------------------------------------------------------------------------
# Per-scene placement helpers
# ---------------------------------------------------------------------------

def _ring_positions(n: int, radius: float = 5.0) -> List[Tuple[float, float, float]]:
    """Evenly distribute ``n`` NPCs on a ring around (0,0). Headings face
    inward. Kept for backwards-compat; new code uses _scattered_positions."""
    out: List[Tuple[float, float, float]] = []
    if n <= 0:
        return out
    for i in range(n):
        ang = 2 * math.pi * i / max(n, 1)
        x = radius * math.cos(ang)
        y = radius * math.sin(ang)
        h = (math.degrees(math.atan2(-x, -y)) + 360.0) % 360.0
        out.append((round(x, 2), round(y, 2), round(h, 1)))
    return out


# ---------------------------------------------------------------------------
# Placement: split NPCs across multiple anchor "stations" so they're not
# bunched in the same spot. Each anchor is a (ax, ay) point, and NPCs at
# that anchor are jittered around it within ``cluster_radius`` metres.
# ---------------------------------------------------------------------------

# Anchor presets per scene category. Coordinates are rough plaza-scale
# offsets (metres) from the scene origin (player spawn point). Without
# real geometry from .lvl files, this approximates "NPCs near doors,
# NPCs along the sidewalk, NPCs in the plaza".
_ANCHORS: Dict[str, List[Tuple[float, float, str]]] = {
    "district": [
        (  0.0,  18.0, "north plaza"),
        ( 22.0, -10.0, "east shopfronts"),
        (-22.0, -10.0, "west sidewalk"),
        (  0.0, -22.0, "south crossing"),
    ],
    "hub": [
        ( 12.0,  4.0, "intersection"),
        (-12.0, -4.0, "bus stop"),
    ],
    "pub": [
        ( -3.0,  -3.0, "bar"),
        (  4.0,   2.0, "tables"),
    ],
    "vipclub": [
        (  0.0,   6.0, "stage"),
        ( -6.0,  -3.0, "bar"),
        (  6.0,  -3.0, "lounge"),
    ],
    "target": [
        (  0.0,   8.0, "front door"),
        (  8.0,  -4.0, "back room"),
    ],
    "misc": [
        (  0.0,   4.0, "entrance"),
    ],
}


def _scattered_positions(rng: random.Random, n: int, category: str,
                         cluster_radius: float = 3.5
                         ) -> List[Tuple[float, float, float]]:
    """Distribute ``n`` NPCs across the category's anchor stations.

    NPCs are dealt round-robin to anchors so every cluster has at least
    one occupant. Per-NPC offset within a cluster uses polar jitter so
    they don't overlap. Heading faces back toward the anchor centre, so
    grouped NPCs visually face each other (gives the "chatting" look).
    """
    anchors = _ANCHORS.get(category) or _ANCHORS["misc"]
    out: List[Tuple[float, float, float]] = []
    if n <= 0:
        return out
    for i in range(n):
        ax, ay, _label = anchors[i % len(anchors)]
        # Polar jitter — first NPC at the anchor stands centred.
        same_anchor_idx = i // len(anchors)
        if same_anchor_idx == 0:
            jitter_r, jitter_a = 0.0, 0.0
        else:
            jitter_r = cluster_radius * (0.4 + 0.6 * rng.random())
            jitter_a = rng.uniform(0.0, 2 * math.pi)
        x = ax + jitter_r * math.cos(jitter_a)
        y = ay + jitter_r * math.sin(jitter_a)
        # Heading: face the anchor centre (so cluster looks inward).
        if same_anchor_idx == 0:
            h = rng.uniform(0.0, 360.0)
        else:
            dx, dy = ax - x, ay - y
            h = (math.degrees(math.atan2(-dx, -dy)) + 360.0) % 360.0
        out.append((round(x, 2), round(y, 2), round(h, 1)))
    return out


def _quest_skeleton(quest_id: int, scene_name: str, category: str,
                    npc_name: str, faction: str, idx: int) -> dict:
    """Generate a minimal but coherent quest definition tied to one scene."""
    flavours = {
        "district": (f"{npc_name} needs eyes on the streets",
                     f"Patrol {scene_name} and report any trouble.", 75),
        "hub":      (f"Help {npc_name} clear the corner",
                     f"Run an errand at {scene_name}.", 50),
        "pub":      (f"{npc_name} owes a favour",
                     f"Settle a small debt at the bar.", 40),
        "vipclub":  (f"{npc_name} has a discreet job",
                     f"Handle a private matter for the club.", 120),
        "target":   (f"{npc_name} has a score to settle",
                     f"Hit the target at {scene_name}.", 90),
        "misc":     (f"Lend {npc_name} a hand", f"Help out near {scene_name}.", 25),
    }
    title, desc, cash = flavours.get(category, flavours["misc"])
    # Stable ids for title/desc default to 0 — the client falls back to
    # the offered string from build_description.
    return {
        "quest_id": quest_id,
        "stable_id": 33113,         # generic eng_quest row that exists
        "title": title,
        "description": desc,
        "faction": faction,
        "cash_reward": cash,
        "skill_required": 1,
        "is_repeatable": (category in ("hub", "pub")) and idx == 0,
        "is_daily": False,
        "is_social": False,
        "suggested_players": 1,
        "reward_items": [],
        "choice_rewards": [],
        "reputation_rewards": [],
    }


# ---------------------------------------------------------------------------
# Main generator
# ---------------------------------------------------------------------------

# Reserved oid range — avoids the hand-crafted 50_000_xxx NPCs.
NPC_OID_BASE = 60_000_000
QUEST_ID_BASE = 2_000_000


def main() -> int:
    sectors = _read_sectors()
    portals = _read_portals()
    name_pool = _read_names()
    if not name_pool:
        print("ERROR: no usable names in eng_name.csv", file=sys.stderr)
        return 1

    # Bucket portals by destination so we can attach them to the *source*
    # sector. We don't actually know which portal lives in which scene, so
    # for each portal-oid we just attach it to its destination's record —
    # the server uses portal_oid → dest mapping at runtime.
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Reverse the portal map so each scene knows the portals leading INTO it.
    inbound: Dict[int, List[int]] = {}
    for portal_oid, dest in portals.items():
        inbound.setdefault(dest, []).append(portal_oid)

    written = 0
    for sector_id in sorted(sectors):
        scene_name = sectors[sector_id]
        category = _category(scene_name)
        if category is None:
            continue

        rng = random.Random(sector_id * 9973 + 17)
        roster = _ROSTER_BY_CATEGORY[category]
        # Shuffle role order so spawn positions vary per scene.
        rng.shuffle(roster := list(roster))
        positions = _scattered_positions(rng, len(roster), category)

        # Pick a window of names from the pool, deterministically per sector.
        offset = (sector_id * 31) % max(1, len(name_pool) - len(roster))
        # Walk the pool to fill the roster, preferring fresh names each slot.
        used: set[int] = set()
        scene_npcs = []
        scene_quests = []
        for slot, ((role, title_id), (px, py, ph)) in enumerate(zip(roster, positions)):
            # Find next unused name from the rotating window.
            stable_id, label, gender = name_pool[(offset + slot) % len(name_pool)]
            attempts = 0
            while stable_id in used and attempts < len(name_pool):
                attempts += 1
                stable_id, label, gender = name_pool[
                    (offset + slot + attempts) % len(name_pool)]
            used.add(stable_id)

            oid = NPC_OID_BASE + (sector_id - 100_000) * 100 + slot
            quest_ids: list[int] = []
            if role == "quest_giver":
                qid = QUEST_ID_BASE + (sector_id - 100_000) * 100 + slot
                quest_ids = [qid]
                scene_quests.append(_quest_skeleton(
                    qid, scene_name, category,
                    label.split("]", 1)[-1].strip(),
                    _faction(scene_name), slot,
                ))

            appearance = _pick_appearance(rng, gender)
            scene_npcs.append({
                "oid": oid,
                "name": label.split("]", 1)[-1].strip(),
                "stable_id": stable_id,
                "role": role,
                "title_stable_id": title_id,
                "gender": gender,
                "quest_ids": quest_ids,
                "x": px, "y": py, "h": ph,
                "appearance": appearance,
            })

        record = {
            "sector_id": sector_id,
            "scene_name": scene_name,
            "category": category,
            "display_name": _display_name(scene_name, category),
            "faction": _faction(scene_name),
            "npcs": scene_npcs,
            "quests": scene_quests,
            "inbound_portals": sorted(inbound.get(sector_id, [])),
        }
        out_path = OUT_DIR / f"{scene_name}.json"
        out_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        written += 1

    summary = {
        "total_scenes": len(sectors),
        "scenes_with_meta": written,
        "portal_count": len(portals),
        "name_pool_size": len(name_pool),
    }
    (OUT_DIR / "_index.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
