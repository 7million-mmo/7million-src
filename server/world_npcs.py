"""Server-side NPC + portal definitions.

NPCs come in three roles:

* ``quest_giver`` — offers / accepts quest_ids from data/quests.json
* ``vendor``      — sets ``NC_VendorBit`` so the client renders the
                    vendor cursor / overhead icon
* ``trainer``     — sets ``NC_TrainerBit``

Each NPC's display name comes from the on-disk text catalog
``data/texts/eng_name.csv``; the ``stable_id`` field is the row ID, so
the client renders the name with no need for a server-side string.

Appearance IDs are validated against ``data/config/clothes.ini`` —
unregistered IDs make the client's ``Customizable.dressSet`` log
"no clothing info available" and the NPC stays invisible. The presets
below pair body_type with slot IDs from a single gender, otherwise the
mesh + clothing don't fit together and dressSet rejects the outfit.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Dict


_SECTOR_CURAM   = 100105
_SECTOR_LAWFORD = 100124
_SECTOR_STIMATO = 100229


# ---------------------------------------------------------------------------
# Appearance presets (body_type + matching face / skin / hair / outfit).
# All IDs come from ``data/config/clothes.ini``.
# ---------------------------------------------------------------------------

# BT_male_normal = 0  ->  pirate male outfit
_MALE_LOOK = dict(
    body_type=0,                # BT_male_normal
    face=955, skin=807, hair=434,            # FaceMale01_01, SkinMale01, HairBlackMale_01
    beard=0, sideburns=0,
    head_id=0,
    shirt_id=2488,              # shirt_pirate_male_level14_r4
    pullover_id=0, jacket_id=0, hands_id=0,
    legs_id=2367,               # pr2_trousers_male01
    socks_id=0,
    shoes_id=2479,              # boots_pirate_male_black_level14_r3
    acc1_id=0, acc2_id=0,
)
# Male variant B — different shirt/legs/shoes for visual variety.
_MALE_LOOK_B = dict(_MALE_LOOK,
    face=956, hair=451,         # FaceMale01_02, HairBlackMale_02
    shirt_id=2475, legs_id=2387, shoes_id=2469,
)
# BT_female_normal = 3  ->  pirate female outfit
_FEMALE_LOOK = dict(
    body_type=3,                # BT_female_normal
    face=762, skin=751, hair=468,            # FaceFemale01_01, SkinFemale01, HairBlackFemale_01
    beard=0, sideburns=0,
    head_id=0,
    shirt_id=2493,              # shirt_pirate01_female_level17_r5
    pullover_id=0, jacket_id=0, hands_id=0,
    legs_id=2368,               # pr2_skirt_female01
    socks_id=0,
    shoes_id=2371,              # pr4_shoes_female01
    acc1_id=0, acc2_id=0,
)
_FEMALE_LOOK_B = dict(_FEMALE_LOOK,
    face=845, hair=469,         # FaceFemale01_02, HairBlackFemale_02
    shirt_id=2464, legs_id=2383, shoes_id=2484,
)


@dataclass
class NpcDef:
    oid: int
    sector_id: int
    name: str
    stable_id: int          # eng_name.csv row id (also the StringID for stats)
    role: str = "quest_giver"   # "quest_giver" | "vendor" | "trainer"
    title_stable_id: int = 0    # eng_npcTitle.csv id (1=Bag Vendor … 4=Trainer …)
    quest_ids: List[int] = field(default_factory=list)
    body_type: int = 0
    face: int = 955
    skin: int = 807
    hair: int = 434
    beard: int = 0
    sideburns: int = 0
    head_id: int = 0
    shirt_id: int = 2488
    pullover_id: int = 0
    jacket_id: int = 0
    hands_id: int = 0
    legs_id: int = 2367
    socks_id: int = 0
    shoes_id: int = 2479
    acc1_id: int = 0
    acc2_id: int = 0
    pos_x: float = 5.0
    pos_y: float = 5.0
    pos_z: float = 0.0
    heading: float = 180.0


def _npc(oid, sector, name, stable_id, *, role="quest_giver",
         title=0, quest_ids=None, look=_MALE_LOOK,
         x=0.0, y=0.0, h=180.0) -> NpcDef:
    return NpcDef(
        oid=oid, sector_id=sector, name=name, stable_id=stable_id,
        role=role, title_stable_id=title,
        quest_ids=list(quest_ids or []),
        pos_x=x, pos_y=y, pos_z=0.0, heading=h, **look,
    )


# eng_npcTitle.csv stable IDs:
T_BAG_VENDOR      = 1
T_CLOTH_VENDOR    = 2
T_PLAN_VENDOR     = 3
T_TRAINER         = 4
T_TOOL_VENDOR     = 5
T_BARKEEPER       = 6
T_GENERAL_VENDOR  = 7
T_GEN_TOOL_VENDOR = 8
T_SPECIALS        = 9


# ---------------------------------------------------------------------------
# Roster — three starter sectors with quest-givers, vendors, trainers.
# Looks are pinned per-NPC by gender so the female cast (Lilly, Britney,
# Emily, Gilda, Natalie, Lauren, Oma) actually renders as women.
# Spawn ring is 3-8m around the origin so every NPC is in eyeshot.
# ---------------------------------------------------------------------------
NPCS: List[NpcDef] = [
    # ===== CURAM (sector 100105) =====
    _npc(50_000_101, _SECTOR_CURAM, "Mr. Smith",                    1312,
         look=_MALE_LOOK,   quest_ids=[101, 102, 901],         x= 3.0, y= 3.0, h=225.0),
    _npc(50_000_102, _SECTOR_CURAM, "Lilly Felon",                  1313,
         look=_FEMALE_LOOK, quest_ids=[103, 104],              x=-3.0, y= 3.0, h=135.0),
    _npc(50_000_103, _SECTOR_CURAM, "Barton Pink",                  1314,
         look=_MALE_LOOK_B, quest_ids=[105, 106],              x= 0.0, y= 5.0, h=180.0),
    _npc(50_000_104, _SECTOR_CURAM, "Peter 'Junior' McClusky",      1316,
         look=_MALE_LOOK,   quest_ids=[107, 108, 902],         x= 5.0, y= 0.0, h=270.0),
    _npc(50_000_111, _SECTOR_CURAM, "Bag Vendor",                     12,
         look=_MALE_LOOK_B, role="vendor",  title=T_BAG_VENDOR,   x= 6.0, y=-3.0, h=315.0),
    _npc(50_000_112, _SECTOR_CURAM, "Clothes Vendor",                  6,
         look=_FEMALE_LOOK_B, role="vendor",  title=T_CLOTH_VENDOR, x=-6.0, y=-3.0, h= 45.0),
    _npc(50_000_113, _SECTOR_CURAM, "Tools Vendor",                   15,
         look=_MALE_LOOK,   role="vendor",  title=T_TOOL_VENDOR,  x=-6.0, y= 0.0, h= 90.0),
    _npc(50_000_114, _SECTOR_CURAM, "Emily 'Einstein' DeChapelle", 1317,
         look=_FEMALE_LOOK, role="trainer", title=T_TRAINER,      x= 6.0, y= 3.0, h=270.0),

    # ===== LAWFORD (sector 100124) =====
    _npc(50_000_201, _SECTOR_LAWFORD, "Archibald Loach",            1318,
         look=_MALE_LOOK,   quest_ids=[201, 202, 901],         x= 3.0, y= 3.0, h=225.0),
    _npc(50_000_202, _SECTOR_LAWFORD, "Dave 'Pics' Koslowski",      1319,
         look=_MALE_LOOK_B, quest_ids=[203, 204],              x=-3.0, y= 3.0, h=135.0),
    _npc(50_000_203, _SECTOR_LAWFORD, "Britney Smears",             1320,
         look=_FEMALE_LOOK, quest_ids=[205, 206],              x= 0.0, y= 5.0, h=180.0),
    _npc(50_000_204, _SECTOR_LAWFORD, "Joey 'Fingers' Arakas",      1321,
         look=_MALE_LOOK,   quest_ids=[207, 902, 904],         x= 5.0, y= 0.0, h=270.0),
    _npc(50_000_211, _SECTOR_LAWFORD, "Bag Vendor",                   12,
         look=_MALE_LOOK_B, role="vendor",  title=T_BAG_VENDOR,   x= 6.0, y=-3.0, h=315.0),
    _npc(50_000_212, _SECTOR_LAWFORD, "Clothes Vendor",                6,
         look=_FEMALE_LOOK_B, role="vendor",  title=T_CLOTH_VENDOR, x=-6.0, y=-3.0, h= 45.0),
    _npc(50_000_213, _SECTOR_LAWFORD, "Tools Vendor",                 15,
         look=_MALE_LOOK,   role="vendor",  title=T_TOOL_VENDOR,  x=-6.0, y= 0.0, h= 90.0),
    _npc(50_000_214, _SECTOR_LAWFORD, "Gilda Vamp",                 1322,
         look=_FEMALE_LOOK_B, role="trainer", title=T_TRAINER,    x= 6.0, y= 3.0, h=270.0),

    # ===== STIMATO (sector 100229) =====
    _npc(50_000_301, _SECTOR_STIMATO, "Stinger Bell",               1323,
         look=_MALE_LOOK,   quest_ids=[301, 302, 901],         x= 3.0, y= 3.0, h=225.0),
    _npc(50_000_302, _SECTOR_STIMATO, "Natalie 'Sugar' Coleman",    1324,
         look=_FEMALE_LOOK, quest_ids=[303, 304],              x=-3.0, y= 3.0, h=135.0),
    _npc(50_000_303, _SECTOR_STIMATO, "Lauren Ralph",               1325,
         look=_FEMALE_LOOK_B, quest_ids=[305, 306],            x= 0.0, y= 5.0, h=180.0),
    _npc(50_000_304, _SECTOR_STIMATO, "Oma 'Magpie' Little",        1326,
         look=_FEMALE_LOOK, quest_ids=[307, 903, 904],         x= 5.0, y= 0.0, h=270.0),
    _npc(50_000_311, _SECTOR_STIMATO, "Bag Vendor",                   12,
         look=_MALE_LOOK_B, role="vendor",  title=T_BAG_VENDOR,   x= 6.0, y=-3.0, h=315.0),
    _npc(50_000_312, _SECTOR_STIMATO, "Clothes Vendor",                6,
         look=_FEMALE_LOOK_B, role="vendor",  title=T_CLOTH_VENDOR, x=-6.0, y=-3.0, h= 45.0),
    _npc(50_000_313, _SECTOR_STIMATO, "Tools Vendor",                 15,
         look=_MALE_LOOK,   role="vendor",  title=T_TOOL_VENDOR,  x=-6.0, y= 0.0, h= 90.0),
    _npc(50_000_314, _SECTOR_STIMATO, "Frank 'Craps' Castle",       1329,
         look=_MALE_LOOK_B, role="trainer", title=T_TRAINER,      x= 6.0, y= 3.0, h=270.0),
]


_BY_OID: Dict[int, NpcDef] = {n.oid: n for n in NPCS}


# ---------------------------------------------------------------------------
# Generated scene metadata loader.  ``data/scenes_meta/*.json`` is produced
# by ``tools/gen_scene_data.py`` from the canonical scenes.inc dump, with one
# JSON record per playable sector. We append every NPC into the global NPCS
# list so the existing _BY_OID lookup, sector-spawning, etc. all continue to
# work unchanged for both hand-crafted and generated NPCs.
# ---------------------------------------------------------------------------

_GEN_LOOKS = {
    ("M", 0): _MALE_LOOK,   ("M", 1): _MALE_LOOK_B,
    ("F", 0): _FEMALE_LOOK, ("F", 1): _FEMALE_LOOK_B,
}


def _look_for(gender: str, slot: int) -> dict:
    g = "F" if gender == "F" else "M"
    return _GEN_LOOKS[(g, slot % 2)]


def load_scene_metadata() -> int:
    """Load every scene-meta JSON into the live NPC roster.

    Each NPC may carry an ``appearance`` dict (body_type/face/skin/hair/
    shirt_id/legs_id/shoes_id) generated by ``tools/gen_scene_data.py``;
    when present those override the default look so every NPC is unique.

    Returns the number of new NPCs added. Idempotent: NPCs whose oid is
    already present are skipped, so the hand-crafted starter cast (oids
    in 50_000_xxx) always wins over the generated overlay.
    """
    import logging, glob, json
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    meta_dir = os.path.join(here, "data", "scenes_meta")
    if not os.path.isdir(meta_dir):
        logging.warning("[npcs] no scenes_meta/ directory at %s", meta_dir)
        return 0
    added = 0
    for path in sorted(glob.glob(os.path.join(meta_dir, "*.json"))):
        if path.endswith("_index.json"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                rec = json.load(fh)
        except (OSError, ValueError):
            logging.exception("[npcs] failed to load %s", path)
            continue
        sector_id = int(rec["sector_id"])
        for slot, n in enumerate(rec.get("npcs", [])):
            oid = int(n["oid"])
            if oid in _BY_OID:
                continue
            # Start from the gendered fallback look so every clothing
            # slot has a valid id, then overlay the generated per-NPC
            # appearance (face/skin/hair/shirt/legs/shoes/body_type).
            look = dict(_look_for(n.get("gender", "M"), slot))
            ap = n.get("appearance") or {}
            for k in ("body_type", "face", "skin", "hair",
                      "shirt_id", "legs_id", "shoes_id"):
                if k in ap:
                    look[k] = int(ap[k])
            npc = NpcDef(
                oid=oid, sector_id=sector_id,
                name=str(n.get("name", "Stranger")),
                stable_id=int(n.get("stable_id", 0)),
                role=str(n.get("role", "quest_giver")),
                title_stable_id=int(n.get("title_stable_id", 0)),
                quest_ids=list(int(q) for q in n.get("quest_ids", [])),
                pos_x=float(n.get("x", 0.0)),
                pos_y=float(n.get("y", 0.0)),
                pos_z=0.0,
                heading=float(n.get("h", 180.0)),
                **look,
            )
            NPCS.append(npc)
            _BY_OID[oid] = npc
            added += 1
    logging.info("[npcs] loaded %d generated NPCs across %d scene metas",
                 added, len(glob.glob(os.path.join(meta_dir, "*.json"))) - 1)
    return added


def npcs_in_sector(sector_id: int) -> List[NpcDef]:
    return [n for n in NPCS if n.sector_id == int(sector_id)]


def get(oid: int) -> NpcDef | None:
    return _BY_OID.get(int(oid))


def is_npc_oid(oid: int) -> bool:
    return int(oid) in _BY_OID


# ---------------------------------------------------------------------------
# Portal / door mapping
# ---------------------------------------------------------------------------

PORTAL_TO_SECTOR: Dict[int, int] = {}

# portal_oid -> {"dest_sector", "pos": [x, y, z], "h"} from
# data/expansion/portal_spawns.json (written by tools/expansion/*).  Portals
# without an entry spawn the player at the destination sector origin.
PORTAL_SPAWNS: Dict[int, dict] = {}

KNOWN_SECTORS = {_SECTOR_CURAM, _SECTOR_LAWFORD, _SECTOR_STIMATO}


def load_portals() -> None:
    import os, logging, json
    from configparser import RawConfigParser
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ini_path = os.path.join(here, "data", "config", "portalToSector.ini")
    inc_path = os.path.join(here, "data", "config", "portalToSector.inc")
    count = 0
    # The client prefers the text .ini over the pickled .inc, so mirror that
    # precedence: the .ini (materialised by tools/expansion) is a superset.
    if os.path.exists(ini_path):
        cp = RawConfigParser()
        cp.optionxform = str
        cp.read(ini_path, encoding="latin-1")
        for section in cp.sections():
            for k, v in cp.items(section):
                try:
                    PORTAL_TO_SECTOR[int(k)] = int(v)
                    count += 1
                except (ValueError, TypeError):
                    continue
    elif os.path.exists(inc_path):
        try:
            from proto.framework._pyconfigshim import loadPy2ConfigPickle
            with open(inc_path, "rb") as fh:
                cp = loadPy2ConfigPickle(fh.read())
        except Exception:
            logging.warning("[npcs] failed to decode portal config", exc_info=True)
            return
        for section in cp.sections():
            for k, v in cp.items(section):
                try:
                    PORTAL_TO_SECTOR[int(k)] = int(v)
                    count += 1
                except (ValueError, TypeError):
                    continue
    else:
        logging.warning("[npcs] no portal config at %s — portals disabled", inc_path)
        return
    logging.info("[npcs] loaded %d portal mappings", count)
    spawn_path = os.path.join(here, "data", "expansion", "portal_spawns.json")
    if os.path.exists(spawn_path):
        try:
            with open(spawn_path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            for k, v in raw.items():
                PORTAL_SPAWNS[int(k)] = v
            logging.info("[npcs] loaded %d portal spawn points", len(PORTAL_SPAWNS))
        except (OSError, ValueError):
            logging.exception("[npcs] failed to load %s", spawn_path)


def portal_destination(portal_oid: int) -> int | None:
    return PORTAL_TO_SECTOR.get(int(portal_oid))


def portal_spawn(portal_oid: int) -> tuple[tuple[float, float, float], float] | None:
    """Spawn position/heading in the destination sector, if authored."""
    rec = PORTAL_SPAWNS.get(int(portal_oid))
    if not rec:
        return None
    pos = rec.get("pos") or [0.0, 0.0, 0.0]
    return (float(pos[0]), float(pos[1]), float(pos[2]) if len(pos) > 2 else 0.0), float(rec.get("h", 0.0))
