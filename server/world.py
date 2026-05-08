"""Minimal server-side world model.

The client owns all the actual scene/level data — it loads ``.lvl`` files
from ``data/main.mf`` based on a sector ID. The server only needs to
tell the client *which* sector to enter and where to spawn.

Sector IDs are the integer keys from ``data/scenes/scenes.inc``.
Locally available scenes: 100105 = cc_scene_curam, 100124 = cc_scene_lawford2,
100229 = cc_scene_stimato.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple


# Faction StableID constants (mirror of Protocol.py FT_* values).
FT_CURAM   = 977
FT_LAWFORD = 978
FT_STIMATO = 979

# Starting sector for each faction's main city area.
FACTION_START_SECTOR: dict = {
    FT_CURAM:   100105,  # cc_scene_curam
    FT_LAWFORD: 100124,  # cc_scene_lawford2
    FT_STIMATO: 100229,  # cc_scene_stimato
}

# Fallback for unknown/unset factions.
DEFAULT_SECTOR_ID = FACTION_START_SECTOR[FT_LAWFORD]
DEFAULT_SPAWN_POSITION: Tuple[float, float, float] = (0.0, 0.0, 0.0)
DEFAULT_SPAWN_HEADING = 0.0


@dataclass
class PlayerState:
    object_id: int
    username: str
    sector_id: int = DEFAULT_SECTOR_ID
    position: Tuple[float, float, float] = DEFAULT_SPAWN_POSITION
    heading: float = DEFAULT_SPAWN_HEADING
    body_type: int = 0          # 0 = male_normal (matches CharacterType enum on client)
    face: int = 0
    skin: int = 0
    hair: int = 0
    beard: int = 0
    sideburns: int = 0
    cash: int = 1000
    skill_level: int = 1
    faction: int = 978          # FT_LAWFORD by default

    def equipment(self):
        # Each *Equip slot is an ObjectResourcePair (ObjectID + ResourceID),
        # zero means "nothing equipped". Ten slots total in equipmentMsg:
        # head, shirt, pullover, jacket, hands, legs, socks, shoes, acc1, acc2.
        return [(0, 0)] * 10
