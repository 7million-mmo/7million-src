"""Quest objective tracking, hooks API and interactive world objects.

Objectives use the client's native mechanisms (no client changes):

* **flags** — ``"objectives": [{"flag": <flag sid>, "ordered": bool, "steps": [...]}]``;
  a flag is a bitfield (``ProgressInt(bits, (1 << n) - 1)``), each step one
  bit.  The client renders ``<quest_sid>.<flag>`` / ``.<bit>`` rows from
  ``data/texts/<lang>_flag.csv`` and announces newly set bits itself
  (``questObjectiveFlagProgressMsg``).
* **collect rows** — ``"collect": [{"item", "count", "objects"?, "sector"?, "take"?}]``
  → ``objectiveItems`` of ``questDescription`` (itemChoice + ProgressByte),
  rendered as "<item> x/N", progress via ``questObjectiveItemProgressMsg``.

The full content format is documented in ``docs/expansion/07_quests.md``.

Step types::

    talk           {npc}                          talk to an NPC
    enter_sector   {sector}                       enter a sector (portal/login/teleport)
    enter_interior {sector}                       alias of enter_sector
    visit          {sector, x, y, radius=6}       come within radius of a point
    solve          {object}                       win the minigame of a trigger oid
    win_minigame   {minigame?, count=1, sector?}  win N minigames (of a type) anywhere
    use            {object}                       click a world object
    loot           {object}                       open a specific container
    loot_any       {count=1, sector?, objects?}   open N containers
    deliver        {item, npc, from_npc?}         bring an item to an NPC (item is taken)
    escort         {npc, sector, x, y, radius=8}  talk to NPC (it follows), reach the point
    event          {event, target?, count=1}      generic hook fired by other subsystems

Hooks API (all ``async``, no-ops when no quest waits for them; they push the
native progress / finished messages themselves)::

    await objectives.on_npc_talk(session, npc_oid)
    await objectives.on_enter_sector(session, sector_id)
    await objectives.on_position(session, sector_id, x, y)       # every movement msg; cheap
    await objectives.on_minigame_solved(session, trigger_oid, minigame_type=None)
    await objectives.on_minigame_won(session, minigame_type)     # won without a trigger
    await objectives.on_use(session, object_oid)
    await objectives.on_loot(session, container_oid, item_ids=())  # item_ids also count for collect
    await objectives.on_item_acquired(session, item_stable_id, count=1, source_oid=0)
    await objectives.on_item_delivered(session, npc_oid, item_stable_id)
    await objectives.on_event(session, name, target=0)            # e.g. "duel_won", "gang_joined"
    objectives.escorts_for(avatar_oid) -> [npc_oid]               # NPCs following the player
    objectives.relevance_for(avatar_oid, object_oid) -> quest sid  # quest sparkle on objects

Do not call ``on_item_acquired`` for items already passed to ``on_loot``.

Interactive world objects (``MiniGameTrigger`` / containers …) are declared
in ``data/expansion/world_objects.json`` so the server knows what an
``executeObjectActionMsg`` target is.
"""

from __future__ import annotations

import json
import logging
import math
import os
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Optional, Tuple

from server import quests  # noqa: E402  (bootstraps the client import path)
from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import ProgressInt, ProgressByte, StableID

from server import db

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD_OBJECTS_PATH = os.path.join(_HERE, "data", "expansion", "world_objects.json")

# oid -> {"sector_id", "kind", "minigame_type", "name", ...}
WORLD_OBJECTS: Dict[int, dict] = {}

# Minigame trigger status bytes (client MiniGameTrigger.GS_*)
MG_NOT_PLAYED, MG_PLAYED_BY, MG_SOLVED_BY = 0, 1, 2
# Loot container status bytes (client Container.GS_*)
LOOT_LOCKED, LOOT_OPEN, LOOT_INACTIVE = 0, 1, 2

MINIGAME_NAMES = {"codecracker": 1, "securityhacker": 2, "lockcracker": 3,
                  "interfacehacker": 4, "electricity": 5}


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
    return list(qd.get("objectives", []) or []) if qd else []


def collects_of(quest_id: int) -> List[dict]:
    qd = quests.get(quest_id)
    return list(qd.get("collect", []) or []) if qd else []


def has_objectives(quest_id: int) -> bool:
    return bool(flags_of(quest_id) or collects_of(quest_id))


def _maximum(flag: dict) -> int:
    return (1 << len(flag.get("steps", []))) - 1


def _mg_code(v: Any) -> Optional[int]:
    if v is None or v == "" or v == "any":
        return None
    s = str(v).lower()
    if s in MINIGAME_NAMES:
        return MINIGAME_NAMES[s]
    try:
        return int(v)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# per-avatar progress state (quests.progress_json)
#
#   {"<flag>": bits, ..., "_c": {"<flag>.<bit>": n}, "_i": {"<item sid>": n},
#    "_e": [escorting npc oids], "_g": ["<flag>.<bit>" items handed out]}
# Old files only contain the "<flag>": bits part — fully compatible.
# ---------------------------------------------------------------------------

class QState:
    __slots__ = ("bits", "counts", "items", "escorts", "given")

    def __init__(self) -> None:
        self.bits: Dict[int, int] = {}
        self.counts: Dict[str, int] = {}
        self.items: Dict[int, int] = {}
        self.escorts: List[int] = []
        self.given: List[str] = []

    @classmethod
    def load(cls, progress_json: Optional[str]) -> "QState":
        st = cls()
        if not progress_json:
            return st
        try:
            raw = json.loads(progress_json)
        except ValueError:
            return st
        if not isinstance(raw, dict):
            return st
        for k, v in raw.items():
            if k == "_c":
                st.counts = {str(a): int(b) for a, b in (v or {}).items()}
            elif k == "_i":
                st.items = {int(a): int(b) for a, b in (v or {}).items()}
            elif k == "_e":
                st.escorts = [int(x) for x in (v or [])]
            elif k == "_g":
                st.given = [str(x) for x in (v or [])]
            else:
                try:
                    st.bits[int(k)] = int(v)
                except (ValueError, TypeError):
                    pass
        return st

    def dump(self) -> str:
        out: Dict[str, Any] = {str(k): v for k, v in self.bits.items()}
        if self.counts:
            out["_c"] = self.counts
        if self.items:
            out["_i"] = {str(k): v for k, v in self.items.items()}
        if self.escorts:
            out["_e"] = self.escorts
        if self.given:
            out["_g"] = self.given
        return json.dumps(out)


def parse_progress(progress_json: Optional[str]) -> Dict[int, int]:
    """Flag bits only (``{flag: bits}``) — backwards-compatible view."""
    return QState.load(progress_json).bits


def _states(avatar_oid: int) -> Dict[int, QState]:
    return {int(r["quest_id"]): QState.load(r["progress_json"]) for r in db.quests_of(int(avatar_oid))}


def player_quests(avatar_oid: int) -> Dict[int, Dict[int, int]]:
    """``{quest_id: {flag: bits}}`` for every accepted quest of the avatar."""
    return {qid: st.bits for qid, st in _states(avatar_oid).items()}


def player_states(avatar_oid: int) -> Dict[int, QState]:
    return _states(avatar_oid)


def _flags_complete(quest_id: int, bits: Dict[int, int]) -> bool:
    for flag in flags_of(quest_id):
        fid = int(flag["flag"])
        mx = _maximum(flag)
        if bits.get(fid, 0) & mx != mx:
            return False
    return True


def _collect_complete(quest_id: int, items: Dict[int, int]) -> bool:
    for c in collects_of(quest_id):
        if items.get(int(c["item"]), 0) < int(c.get("count", 1)):
            return False
    return True


def is_complete(quest_id: int, progress: Any) -> bool:
    """``progress`` is a QState or a legacy ``{flag: bits}`` dict."""
    if isinstance(progress, QState):
        return _flags_complete(quest_id, progress.bits) and _collect_complete(quest_id, progress.items)
    return _flags_complete(quest_id, progress or {}) and not collects_of(quest_id)


def state_for(quest_id: int, progress: Any) -> int:
    """Legacy quests (no objectives) are immediately returnable."""
    if not has_objectives(quest_id):
        return P.QS_ReadyForCompletion
    return P.QS_ReadyForCompletion if is_complete(quest_id, progress) else P.QS_InProgress


def wire_flags(quest_id: int, progress: Any) -> List[tuple]:
    """``[(StableID flag, ProgressInt(bits, max))]`` for questDescription."""
    bits = progress.bits if isinstance(progress, QState) else (progress or {})
    out = []
    for flag in flags_of(quest_id):
        fid = int(flag["flag"])
        out.append((StableID(fid), ProgressInt(int(bits.get(fid, 0)), _maximum(flag))))
    return out


def wire_items(quest_id: int, progress: Any) -> List[dict]:
    """``[itemChoiceProgress]`` collect rows for questDescription."""
    items = progress.items if isinstance(progress, QState) else {}
    out = []
    for c in collects_of(quest_id):
        need = int(c.get("count", 1))
        item = dict(c.get("item_def") or {"stable_id": int(c["item"]), "item_type": P.IT_VALUABLE,
                                           "quest_relevant": True, "rarity": int(c.get("rarity", 3)),
                                           "icon_id": int(c.get("icon_id", 0))})
        out.append(quests._item_choice_progress(item, min(items.get(int(c["item"]), 0), need), need))
    return out


def relevance_for(avatar_oid: int, object_oid: int) -> int:
    """Quest stable id if ``object_oid`` is a pending step / collect source."""
    object_oid = int(object_oid)
    obj = world_object(object_oid) or {}
    for qid, st in _states(avatar_oid).items():
        qd = quests.get(qid)
        if not qd:
            continue
        for flag in flags_of(qid):
            bits = st.bits.get(int(flag["flag"]), 0)
            for i, step in enumerate(flag.get("steps", [])):
                if bits & (1 << i):
                    continue
                if int(step.get("object", -1)) == object_oid:
                    return int(qd["stable_id"])
                if step.get("type") == "loot_any" and obj.get("kind") == "container":
                    if object_oid in [int(o) for o in step.get("objects", []) or []] or \
                            (not step.get("objects") and int(step.get("sector", obj.get("sector_id", -1)) or -1) == int(obj.get("sector_id", -2))):
                        return int(qd["stable_id"])
        for c in collects_of(qid):
            if st.items.get(int(c["item"]), 0) >= int(c.get("count", 1)):
                continue
            if object_oid in [int(o) for o in c.get("objects", []) or []]:
                return int(qd["stable_id"])
            if not c.get("objects") and obj.get("kind") == "container":
                if any(int(it.get("stable_id", 0)) == int(c["item"]) for it in obj.get("loot", []) or []):
                    return int(qd["stable_id"])
    return 0


def escorts_for(avatar_oid: int) -> List[int]:
    """NPC oids currently escorting (following) the avatar."""
    out: List[int] = []
    for st in _states(avatar_oid).values():
        out.extend(x for x in st.escorts if x not in out)
    return out


def _carries(avatar_oid: int, item_sid: int) -> Optional[Tuple[int, int]]:
    for r in db.items_for(int(avatar_oid)):
        if int(r["stable_id"]) == int(item_sid):
            return int(r["bag_id"]), int(r["slot_id"])
    return None


def bag_count(avatar_oid: int, item_sid: int) -> int:
    return sum(1 for r in db.items_for(int(avatar_oid)) if int(r["stable_id"]) == int(item_sid))


# ---------------------------------------------------------------------------
# event engine (pure, synchronous; persists progress)
# ---------------------------------------------------------------------------

class Advance:
    __slots__ = ("quest_id", "flag", "bits", "maximum", "finished")

    def __init__(self, quest_id: int, flag: int, bits: int, maximum: int, finished: bool):
        self.quest_id, self.flag, self.bits, self.maximum, self.finished = quest_id, flag, bits, maximum, finished

    def __repr__(self) -> str:
        return "Advance(q=%d flag=%d bits=%d/%d%s)" % (self.quest_id, self.flag, self.bits, self.maximum,
                                                        " finished" if self.finished else "")


class Outcome:
    """Everything an event changed, for the async layer to push."""

    def __init__(self) -> None:
        self.advances: List[Advance] = []
        self.item_progress: List[Tuple[int, int, int, int]] = []   # (qid, item sid, have, need)
        self.finished: List[int] = []
        self.give: List[Tuple[int, dict]] = []                     # (qid, item def)
        self.take: List[int] = []                                  # item sids removed from the bag (already in db)
        self.say: List[Tuple[int, str]] = []                       # (npc oid, text)
        self.chat: List[str] = []

    def __bool__(self) -> bool:
        return bool(self.advances or self.item_progress or self.finished or self.give or self.take
                    or self.say or self.chat)


def _step_key(fid: int, i: int) -> str:
    return "%d.%d" % (fid, i)


def _count_step(st: QState, fid: int, i: int, step: dict, inc: int = 1) -> bool:
    need = max(1, int(step.get("count", 1)))
    k = _step_key(fid, i)
    st.counts[k] = min(need, st.counts.get(k, 0) + inc)
    return st.counts[k] >= need


def _within(step: dict, sector_id: int, x: float, y: float, default_r: float) -> bool:
    if int(step.get("sector", -1)) != int(sector_id):
        return False
    r = float(step.get("radius", default_r))
    return math.hypot(float(step.get("x", 0.0)) - x, float(step.get("y", 0.0)) - y) <= r


def _step_fires(avatar_oid: int, qid: int, st: QState, fid: int, i: int, step: dict,
                etype: str, target: int, sector_id: int, kw: dict, out: Outcome) -> bool:
    """True when this event completes the step (side effects on st/out)."""
    t = step.get("type")
    if t == "talk":
        return etype == "talk" and int(step.get("npc", -1)) == int(target)
    if t in ("enter_sector", "enter_interior"):
        return etype == "enter_sector" and int(step.get("sector", -1)) == int(target)
    if t == "visit":
        return etype == "position" and _within(step, sector_id, kw["x"], kw["y"], 6.0)
    if t == "solve":
        return etype == "solve" and int(step.get("object", -1)) == int(target)
    if t == "win_minigame":
        if etype not in ("solve", "minigame_won"):
            return False
        want = _mg_code(step.get("minigame"))
        got = kw.get("minigame_type")
        if want is not None and (got is None or int(got) != want):
            return False
        if step.get("sector") and int(step["sector"]) != int(sector_id):
            return False
        return _count_step(st, fid, i, step)
    if t == "use":
        return etype == "use" and int(step.get("object", -1)) == int(target)
    if t == "loot":
        return etype == "loot" and int(step.get("object", -1)) == int(target)
    if t == "loot_any":
        if etype != "loot":
            return False
        objs = [int(o) for o in step.get("objects", []) or []]
        if objs and int(target) not in objs:
            return False
        if step.get("sector") and int(step["sector"]) != int(sector_id):
            return False
        return _count_step(st, fid, i, step)
    if t == "deliver":
        if etype == "delivered":
            return int(step.get("npc", -1)) == int(target) and int(kw.get("item", -1)) == int(step.get("item", -2))
        if etype != "talk" or int(step.get("npc", -1)) != int(target):
            return False
        where = _carries(avatar_oid, int(step["item"]))
        if where is None:
            return False
        db.remove_item(int(avatar_oid), where[0], where[1])
        out.take.append(int(step["item"]))
        kw.setdefault("_removed", []).append((int(step["item"]), where))
        return True
    if t == "escort":
        npc = int(step.get("npc", -1))
        if etype == "talk" and npc == int(target) and npc not in st.escorts:
            st.escorts.append(npc)
            return False
        if etype == "position" and npc in st.escorts and _within(step, sector_id, kw["x"], kw["y"], 8.0):
            st.escorts.remove(npc)
            return True
        return False
    if t == "event":
        if etype != "event" or str(step.get("event")) != str(kw.get("name")):
            return False
        if step.get("target") not in (None, 0, "") and int(step["target"]) != int(target):
            return False
        return _count_step(st, fid, i, step)
    return False


def _side_talk(avatar_oid: int, qid: int, st: QState, etype: str, target: int, out: Outcome) -> bool:
    """Hand out deliver items (from_npc / lost items re-issued by the giver)."""
    if etype != "talk":
        return False
    changed = False
    qd = quests.get(qid) or {}
    for flag in flags_of(qid):
        fid = int(flag["flag"])
        bits = st.bits.get(fid, 0)
        for i, step in enumerate(flag.get("steps", [])):
            if step.get("type") != "deliver" or bits & (1 << i):
                continue
            sid = int(step["item"])
            src = step.get("from_npc")
            key = _step_key(fid, i)
            reissue = (not src and int(target) == int(qd.get("giver") or -1) and key not in st.given)
            if (src and int(src) == int(target) and key not in st.given) or reissue:
                if _carries(avatar_oid, sid) is None:
                    item = next((dict(it) for it in qd.get("accept_items", []) or []
                                 if int(it.get("stable_id", 0)) == sid),
                                {"stable_id": sid, "item_type": P.IT_VALUABLE, "quest_relevant": True})
                    out.give.append((qid, item))
                if src:
                    st.given.append(key)
                    changed = True
    return changed


def _step_give(qid: int, st: QState, give: Any, out: Outcome) -> None:
    """A completed step hands out item(s) (``"give": item | [item]``); they
    also count for this quest's collect rows."""
    for it in (give if isinstance(give, list) else [give]):
        it = dict(it) if isinstance(it, dict) else {"stable_id": int(it)}
        it.setdefault("item_type", P.IT_VALUABLE)
        it.setdefault("quest_relevant", True)
        out.give.append((qid, it))
        sid = int(it.get("stable_id", 0))
        for c in collects_of(qid):
            if int(c["item"]) == sid and st.items.get(sid, 0) < int(c.get("count", 1)):
                st.items[sid] = st.items.get(sid, 0) + 1
                out.item_progress.append((qid, sid, st.items[sid], int(c.get("count", 1))))


def _collect_event(avatar_oid: int, qid: int, st: QState, etype: str, target: int,
                   sector_id: int, kw: dict, out: Outcome) -> bool:
    if etype not in ("item", "loot"):
        return False
    gained: List[Tuple[int, int, int]] = []   # (sid, count, source)
    if etype == "item":
        gained.append((int(target), int(kw.get("count", 1)), int(kw.get("source", 0))))
    else:
        for sid in kw.get("item_ids", ()) or ():
            gained.append((int(sid), 1, int(target)))
    changed = False
    for c in collects_of(qid):
        sid = int(c["item"])
        need = int(c.get("count", 1))
        have = st.items.get(sid, 0)
        if have >= need:
            continue
        add = 0
        for g_sid, g_n, g_src in gained:
            if g_sid != sid:
                continue
            objs = [int(o) for o in c.get("objects", []) or []]
            if objs and g_src not in objs:
                continue
            if c.get("sector") and int(c["sector"]) != int(sector_id):
                continue
            add += g_n
        if add:
            st.items[sid] = min(need, have + add)
            out.item_progress.append((qid, sid, st.items[sid], need))
            changed = True
    return changed


def process(avatar_oid: int, etype: str, target: int, sector_id: int = 0, **kw: Any) -> Outcome:
    """Apply one event to every accepted quest of the avatar; persist; return
    what changed.  ``etype``: talk / enter_sector / position / solve /
    minigame_won / use / loot / item / delivered / event."""
    out = Outcome()
    avatar_oid = int(avatar_oid)
    for qid, st in _states(avatar_oid).items():
        if quests.get(qid) is None:
            continue
        was_complete = is_complete(qid, st) if has_objectives(qid) else True
        before = st.dump()
        _side_talk(avatar_oid, qid, st, etype, target, out)
        for flag in flags_of(qid):
            fid = int(flag["flag"])
            bits = st.bits.get(fid, 0)
            for i, step in enumerate(flag.get("steps", [])):
                if bits & (1 << i):
                    continue
                # ordered flags require the previous step first
                if flag.get("ordered") and i > 0 and not bits & (1 << (i - 1)):
                    continue
                if _step_fires(avatar_oid, qid, st, fid, i, step, etype, target, sector_id, kw, out):
                    bits |= 1 << i
                    if step.get("say") and step.get("npc"):
                        out.say.append((int(step["npc"]), str(step["say"])))
                    if step.get("give"):
                        _step_give(qid, st, step["give"], out)
                    if flag.get("ordered"):
                        break          # one event advances an ordered flag by one step
            if bits != st.bits.get(fid, 0):
                st.bits[fid] = bits
                out.advances.append(Advance(qid, fid, bits, _maximum(flag), False))
        _collect_event(avatar_oid, qid, st, etype, target, sector_id, kw, out)
        if st.dump() != before:
            db.set_quest_progress(avatar_oid, qid, st.dump())
            if has_objectives(qid) and not was_complete and is_complete(qid, st):
                out.finished.append(qid)
                for a in out.advances:
                    if a.quest_id == qid:
                        a.finished = True
    return out


def apply_event(avatar_oid: int, etype: str, target: int, sector_id: int = 0, **kw: Any) -> List[Advance]:
    """Backwards-compatible wrapper: only the flag advances."""
    return process(avatar_oid, etype, target, sector_id, **kw).advances


def init_quest_state(avatar_oid: int, quest_id: int) -> Outcome:
    """Called right after accept: pre-count collect items already in the bag
    (unrestricted collect rows only) and report accept_items to hand out."""
    out = Outcome()
    st = QState.load(next((r["progress_json"] for r in db.quests_of(int(avatar_oid))
                           if int(r["quest_id"]) == int(quest_id)), None))
    for c in collects_of(quest_id):
        if c.get("objects") or c.get("sector"):
            continue
        n = min(int(c.get("count", 1)), bag_count(avatar_oid, int(c["item"])))
        if n:
            st.items[int(c["item"])] = n
    for it in quests.accept_items(quest_id):
        if _carries(avatar_oid, int(it.get("stable_id", 0))) is None:
            out.give.append((int(quest_id), dict(it)))
    db.set_quest_progress(int(avatar_oid), int(quest_id), st.dump())
    if has_objectives(quest_id) and is_complete(quest_id, st):
        out.finished.append(int(quest_id))
    return out


def take_on_completion(avatar_oid: int, quest_id: int) -> List[Tuple[int, int, int]]:
    """Remove ``collect`` items with ``take: true`` and leftover deliver/accept
    items from the bag; return ``[(sid, bag, slot)]`` removed."""
    removed: List[Tuple[int, int, int]] = []
    want: List[Tuple[int, int]] = []
    for c in collects_of(quest_id):
        if c.get("take"):
            want.append((int(c["item"]), int(c.get("count", 1))))
    for it in quests.accept_items(quest_id):
        want.append((int(it.get("stable_id", 0)), 1))
    for sid, n in want:
        for r in db.items_for(int(avatar_oid)):
            if n <= 0:
                break
            if int(r["stable_id"]) == sid:
                db.remove_item(int(avatar_oid), int(r["bag_id"]), int(r["slot_id"]))
                removed.append((sid, int(r["bag_id"]), int(r["slot_id"])))
                n -= 1
    return removed


# ---------------------------------------------------------------------------
# async layer: bound by game_server at startup (objectives.bind(...))
# ---------------------------------------------------------------------------

_IO: Dict[str, Callable[..., Awaitable[Any]]] = {}


def bind(**io: Callable[..., Awaitable[Any]]) -> None:
    """game_server registers: ``send_packet(session, msg, *fields)``,
    ``npc_say(session, npc_oid, text)``, ``chat(session, text)``,
    ``refresh(session)`` (NPC markers + world-object relevance),
    ``give_item(session, item_def) -> bool``, ``remove_item(session, bag, slot)``."""
    _IO.update(io)


async def push(session: Any, out: Outcome) -> None:
    """Send everything an Outcome produced to the player."""
    if not out or "send_packet" not in _IO:
        return
    from client.libs.network.ProtocolDatatypes import QuestID, Boolean as _B
    send = _IO["send_packet"]
    for qid, item in out.give:
        if "give_item" in _IO:
            await _IO["give_item"](session, item)
    for a in out.advances:
        await send(session, P.questObjectiveFlagProgressMsg,
                   QuestID(a.quest_id), StableID(a.flag), ProgressInt(a.bits, a.maximum))
    for qid, sid, have, need in out.item_progress:
        await send(session, P.questObjectiveItemProgressMsg,
                   QuestID(qid), StableID(sid), ProgressByte(have, need))
    for npc, text in out.say:
        if "npc_say" in _IO:
            await _IO["npc_say"](session, npc, text)
    for text in out.chat:
        if "chat" in _IO:
            await _IO["chat"](session, text)
    for qid in dict.fromkeys(out.finished):
        await send(session, P.questFinishedMsg, QuestID(qid), _B(True))
    if "refresh" in _IO:
        await _IO["refresh"](session)


async def fire(session: Any, etype: str, target: int, sector_id: Optional[int] = None, **kw: Any) -> Outcome:
    if session is None or getattr(session, "avatar_oid", None) is None:
        return Outcome()
    sec = int(getattr(session, "sector_id", 0) or 0) if sector_id is None else int(sector_id)
    kw["_removed"] = []          # shared list: deliver steps record removed bag slots here
    try:
        out = process(int(session.avatar_oid), etype, int(target), sec, **kw)
    except Exception:  # never let a content bug break the caller's handler
        logging.exception("[objectives] event %s/%s failed", etype, target)
        return Outcome()
    for sid, (bag, slot) in kw["_removed"]:
        if "remove_item" in _IO:
            await _IO["remove_item"](session, bag, slot)
    await push(session, out)
    return out


# --- public hooks -----------------------------------------------------------

async def on_npc_talk(session: Any, npc_oid: int) -> Outcome:
    return await fire(session, "talk", int(npc_oid))


async def on_enter_sector(session: Any, sector_id: int) -> Outcome:
    return await fire(session, "enter_sector", int(sector_id), sector_id=int(sector_id))


def _has_position_steps(avatar_oid: int, sector_id: int) -> bool:
    for qid, st in _states(avatar_oid).items():
        for flag in flags_of(qid):
            for step in flag.get("steps", []):
                if step.get("type") in ("visit", "escort") and int(step.get("sector", -1)) == int(sector_id):
                    return True
    return False


async def on_position(session: Any, sector_id: int, x: float, y: float) -> Outcome:
    """Cheap: caches per session whether any accepted quest has a visit/escort
    step in this sector (cache dropped on every quest change)."""
    if session is None or getattr(session, "avatar_oid", None) is None:
        return Outcome()
    extra = getattr(session, "extra", None)
    key = ("quest_pos_watch", int(sector_id))
    if isinstance(extra, dict):
        if extra.get("quest_pos_key") != key:
            extra["quest_pos_key"] = key
            extra["quest_pos_watch"] = _has_position_steps(session.avatar_oid, sector_id)
        if not extra.get("quest_pos_watch"):
            return Outcome()
    return await fire(session, "position", 0, sector_id=int(sector_id), x=float(x), y=float(y))


def invalidate_position_cache(session: Any) -> None:
    extra = getattr(session, "extra", None)
    if isinstance(extra, dict):
        extra.pop("quest_pos_key", None)


async def on_minigame_solved(session: Any, trigger_oid: int, minigame_type: Optional[int] = None) -> Outcome:
    if minigame_type is None:
        minigame_type = (world_object(trigger_oid) or {}).get("minigame_type")
    return await fire(session, "solve", int(trigger_oid), minigame_type=minigame_type)


async def on_minigame_won(session: Any, minigame_type: Optional[int] = None) -> Outcome:
    return await fire(session, "minigame_won", 0, minigame_type=minigame_type)


async def on_use(session: Any, object_oid: int) -> Outcome:
    return await fire(session, "use", int(object_oid))


async def on_loot(session: Any, container_oid: int, item_ids: Iterable[int] = ()) -> Outcome:
    return await fire(session, "loot", int(container_oid), item_ids=[int(i) for i in item_ids or ()])


async def on_item_acquired(session: Any, item_stable_id: int, count: int = 1, source_oid: int = 0) -> Outcome:
    return await fire(session, "item", int(item_stable_id), count=int(count), source=int(source_oid))


async def on_item_delivered(session: Any, npc_oid: int, item_stable_id: int) -> Outcome:
    return await fire(session, "delivered", int(npc_oid), item=int(item_stable_id))


async def on_event(session: Any, name: str, target: int = 0) -> Outcome:
    return await fire(session, "event", int(target or 0), name=str(name))


# --- debug helpers (/quest slash command) -----------------------------------

def force_step(avatar_oid: int, quest_id: int) -> Outcome:
    """Complete the next unfinished step / collect row of an accepted quest."""
    out = Outcome()
    st = _states(avatar_oid).get(int(quest_id))
    if st is None:
        return out
    for flag in flags_of(quest_id):
        fid = int(flag["flag"])
        bits = st.bits.get(fid, 0)
        for i, step in enumerate(flag.get("steps", [])):
            if not bits & (1 << i):
                st.bits[fid] = bits | (1 << i)
                if step.get("give"):
                    _step_give(int(quest_id), st, step["give"], out)
                out.advances.append(Advance(int(quest_id), fid, st.bits[fid], _maximum(flag), False))
                break
        else:
            continue
        break
    else:
        for c in collects_of(quest_id):
            sid, need = int(c["item"]), int(c.get("count", 1))
            if st.items.get(sid, 0) < need:
                st.items[sid] = need
                out.item_progress.append((int(quest_id), sid, need, need))
                break
    db.set_quest_progress(int(avatar_oid), int(quest_id), st.dump())
    if is_complete(quest_id, st):
        out.finished.append(int(quest_id))
    return out


def describe(avatar_oid: int) -> List[str]:
    lines = []
    for qid, st in sorted(_states(avatar_oid).items()):
        qd = quests.get(qid) or {}
        flags = " ".join("%d:%s/%s" % (int(f["flag"]), bin(st.bits.get(int(f["flag"]), 0))[2:], len(f.get("steps", [])))
                         for f in flags_of(qid))
        items = " ".join("%s:%d/%d" % (c["item"], st.items.get(int(c["item"]), 0), int(c.get("count", 1)))
                         for c in collects_of(qid))
        lines.append("%d %s [%s] %s %s" % (qid, qd.get("_title") or qd.get("title") or qd.get("stable_id"),
                                           "ready" if state_for(qid, st) == P.QS_ReadyForCompletion else "open",
                                           flags, items))
    return lines

