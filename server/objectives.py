"""Quest objective tracking + interactive world objects.

Objectives use the client's native *flag* mechanism: every quest may carry
``"objectives": [{"flag": <flag_stable_id>, "steps": [step, ...]}]`` where a
flag is a bitfield (``ProgressInt(bits, (1 << n) - 1)``) and each step is one
bit.  The client renders ``<quest_stable>.<flag>`` / ``.<bit>`` rows from
``data/texts/<lang>_flag.csv`` and announces newly set bits itself
(``Quest.questObjectiveFlagProgressMsgHandler``).

Step types::

    {"type": "talk",         "npc": <npc oid>}         executeObjectActionMsg on an NPC
    {"type": "enter_sector", "sector": <sector id>}    portal / login into a sector
    {"type": "solve",        "object": <object oid>}   win the minigame of a trigger
    {"type": "use",          "object": <object oid>}   click any other world object

Interactive world objects (``MiniGameTrigger`` etc.) are declared in
``data/expansion/world_objects.json`` (written by the expansion tools from the
same plan that places the entity in the level) so the server knows what an
``executeObjectActionMsg`` target is.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, Iterable, List, Optional, Tuple

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import ProgressInt, StableID

from server import db, quests

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD_OBJECTS_PATH = os.path.join(_HERE, "data", "expansion", "world_objects.json")

# oid -> {"sector_id", "kind", "minigame_type", "name", ...}
WORLD_OBJECTS: Dict[int, dict] = {}

# Minigame trigger status bytes (client MiniGameTrigger.GS_*)
MG_NOT_PLAYED, MG_PLAYED_BY, MG_SOLVED_BY = 0, 1, 2
# Loot container status bytes (client Container.GS_*)
LOOT_LOCKED, LOOT_OPEN, LOOT_INACTIVE = 0, 1, 2


def load_world_objects() -> int:
    WORLD_OBJECTS.clear()
    if not os.path.exists(WORLD_OBJECTS_PATH):
        logging.info("[objectives] no world_objects.json — no interactive objects")
        return 0
    try:
        with open(WORLD_OBJECTS_PATH, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError):
        logging.exception("[objectives] failed to load %s", WORLD_OBJECTS_PATH)
        return 0
    for k, v in raw.items():
        try:
            WORLD_OBJECTS[int(k)] = v
        except ValueError:
            continue
    logging.info("[objectives] loaded %d world objects", len(WORLD_OBJECTS))
    return len(WORLD_OBJECTS)


def world_object(oid: int) -> Optional[dict]:
    return WORLD_OBJECTS.get(int(oid))


def objects_in_sector(sector_id: int) -> List[Tuple[int, dict]]:
    return [(oid, o) for oid, o in WORLD_OBJECTS.items() if int(o.get("sector_id", -1)) == int(sector_id)]


# ---------------------------------------------------------------------------
# quest-definition helpers
# ---------------------------------------------------------------------------

def flags_of(quest_id: int) -> List[dict]:
    qd = quests.get(quest_id)
    return list(qd.get("objectives", [])) if qd else []


def has_objectives(quest_id: int) -> bool:
    return bool(flags_of(quest_id))


def _maximum(flag: dict) -> int:
    return (1 << len(flag.get("steps", []))) - 1


def parse_progress(progress_json: Optional[str]) -> Dict[int, int]:
    if not progress_json:
        return {}
    try:
        return {int(k): int(v) for k, v in json.loads(progress_json).items()}
    except (ValueError, AttributeError):
        return {}


def is_complete(quest_id: int, progress: Dict[int, int]) -> bool:
    for flag in flags_of(quest_id):
        fid = int(flag["flag"])
        mx = _maximum(flag)
        if progress.get(fid, 0) & mx != mx:
            return False
    return True


def state_for(quest_id: int, progress: Dict[int, int]) -> int:
    """Legacy quests (no objectives) are immediately returnable."""
    if not has_objectives(quest_id):
        return P.QS_ReadyForCompletion
    return P.QS_ReadyForCompletion if is_complete(quest_id, progress) else P.QS_InProgress


def wire_flags(quest_id: int, progress: Dict[int, int]) -> List[tuple]:
    """``[(StableID flag, ProgressInt(bits, max))]`` for questDescription."""
    out = []
    for flag in flags_of(quest_id):
        fid = int(flag["flag"])
        out.append((StableID(fid), ProgressInt(int(progress.get(fid, 0)), _maximum(flag))))
    return out


def player_quests(avatar_oid: int) -> Dict[int, Dict[int, int]]:
    """``{quest_id: progress}`` for every accepted quest of the avatar."""
    return {int(r["quest_id"]): parse_progress(r["progress_json"]) for r in db.quests_of(int(avatar_oid))}


def relevance_for(avatar_oid: int, object_oid: int) -> int:
    """Quest stable id if ``object_oid`` is a pending step of an accepted quest."""
    for qid, prog in player_quests(avatar_oid).items():
        for flag in flags_of(qid):
            fid = int(flag["flag"])
            bits = prog.get(fid, 0)
            for i, step in enumerate(flag.get("steps", [])):
                if int(step.get("object", -1)) == int(object_oid) and not bits & (1 << i):
                    qd = quests.get(qid)
                    return int(qd["stable_id"]) if qd else 0
    return 0


# ---------------------------------------------------------------------------
# event dispatch
# ---------------------------------------------------------------------------

def _step_matches(step: dict, etype: str, target: int, sector_id: int) -> bool:
    if step.get("type") != etype:
        return False
    if etype == "talk":
        return int(step.get("npc", -1)) == int(target)
    if etype == "enter_sector":
        return int(step.get("sector", -1)) == int(target)
    if etype in ("solve", "use", "loot"):
        return int(step.get("object", -1)) == int(target)
    return False


class Advance:
    __slots__ = ("quest_id", "flag", "bits", "maximum", "finished")

    def __init__(self, quest_id: int, flag: int, bits: int, maximum: int, finished: bool):
        self.quest_id, self.flag, self.bits, self.maximum, self.finished = quest_id, flag, bits, maximum, finished


def apply_event(avatar_oid: int, etype: str, target: int, sector_id: int = 0) -> List[Advance]:
    """Set every matching step bit on the avatar's accepted quests; persist and
    return the advances so the caller can push progress/finished messages."""
    advances: List[Advance] = []
    for qid, prog in player_quests(avatar_oid).items():
        changed = False
        for flag in flags_of(qid):
            fid = int(flag["flag"])
            bits = prog.get(fid, 0)
            for i, step in enumerate(flag.get("steps", [])):
                if bits & (1 << i) or not _step_matches(step, etype, target, sector_id):
                    continue
                # ordered flags require the previous step first
                if flag.get("ordered") and i > 0 and not bits & (1 << (i - 1)):
                    continue
                bits |= 1 << i
            if bits != prog.get(fid, 0):
                prog[fid] = bits
                changed = True
                advances.append(Advance(qid, fid, bits, _maximum(flag), False))
        if changed:
            db.set_quest_progress(avatar_oid, qid, json.dumps({str(k): v for k, v in prog.items()}))
            if is_complete(qid, prog):
                for a in advances:
                    if a.quest_id == qid:
                        a.finished = True
    return advances
