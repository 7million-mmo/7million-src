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


def _hub_spawns() -> dict:
    """Spawn points written by tools/expansion/hub_builder.py."""
    import json, os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data", "expansion", "hub_spawns.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def start_location(faction: int) -> Tuple[int, Tuple[float, float, float], float]:
    """(sector_id, position, heading) for a new avatar of ``faction``.

    Default: the faction start sector at the origin (unchanged behaviour).
    ``SVR_START_SECTOR`` (server/config.py) overrides the sector; the
    position comes from ``SVR_START_POS`` or the hub's generated spawn point.
    """
    from server import config
    sector = FACTION_START_SECTOR.get(faction, DEFAULT_SECTOR_ID)
    pos, heading = DEFAULT_SPAWN_POSITION, DEFAULT_SPAWN_HEADING
    if config.START_SECTOR:
        sector = config.START_SECTOR
        sp = _hub_spawns().get(str(sector))
        if sp:
            pos, heading = tuple(float(v) for v in sp["pos"]), float(sp.get("h", 0.0))
        if config.START_POS:
            vals = [float(v) for v in config.START_POS.replace(" ", "").split(",")]
            pos = (vals + [0.0, 0.0, 0.0])[:3]
            pos = (pos[0], pos[1], pos[2])
        if config.START_HEADING:
            heading = float(config.START_HEADING)
    return sector, pos, heading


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
