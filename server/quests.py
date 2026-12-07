"""Quest data, chain/gating logic and wire-format helpers.

Sources (first definition of a quest id wins):

1. ``data/quests.json``                 — the legacy hand-written starter chains
2. ``data/expansion/quests/*.json``     — storyline content (see
   ``docs/expansion/07_quests.md`` for the file format; ``_example.json`` is
   documentation only and is skipped)
3. ``quests[]`` of ``data/scenes_meta/*.json`` — per-scene quests.  The
   generated "Run an errand" placeholders (stable id 33113, no objectives) are
   marked ``_placeholder`` and never offered unless ``SVR_QUEST_PLACEHOLDERS=1``.

Quests may carry ``objectives`` / ``collect`` (see ``server/objectives.py``);
quests without them keep the legacy behaviour of becoming
``QS_ReadyForCompletion`` on accept.

CLI::

    python3 -m server.quests validate [files...]
    python3 -m server.quests list
    python3 -m server.quests chains      # markdown chain tables for the docs
"""

from __future__ import annotations

import glob
import json
import logging
import os
import sys
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _bootstrap_client_path() -> None:
    """Make ``client.libs.network`` importable when run as a CLI
    (``python3 -m server.quests``) — mirrors ``server/__main__.py``."""
    try:
        import client  # noqa: F401
        return
    except ImportError:
        pass
    import builtins as _b
    import types
    sys.path.insert(0, os.path.join(_HERE, "gameclient"))
    if "dircache" not in sys.modules:
        dc = types.ModuleType("dircache")
        dc.listdir = os.listdir
        dc.opendir = os.listdir
        dc.annotate = lambda head, lst: None
        sys.modules["dircache"] = dc
    for name, val in (("unicode", str), ("basestring", str), ("long", int), ("xrange", range)):
        if not hasattr(_b, name):
            setattr(_b, name, val)
    if "_ActivatorMmo" not in sys.modules:
        from proto.libs.activator import _activator_impl  # noqa: F401
        sys.modules["_ActivatorMmo"] = _activator_impl


_bootstrap_client_path()

from client.libs.network import Protocol as P  # noqa: E402
from client.libs.network.ProtocolDatatypes import (  # noqa: E402
    Boolean as _B,
    Byte as _Byte,
    Int as _Int,
    QuestID,
    StableID,
    Price,
    CoinPrice,
    RequiredSkill,
    Stacking,
    Rarity,
    IsQuestRelevant,
    IsBound,
    IsLocked,
    IsPlaceHolder,
    IsNew,
    Binding,
    IconID,
    ProgressByte,
)


# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

FACTION_SIDS = {"curam": 977, "lawford": 978, "stimato": 979, "pirates": 54329}
SID_FACTION = {v: k for k, v in FACTION_SIDS.items()}

EXPANSION_DIR = os.path.join(_HERE, "data", "expansion", "quests")
PLACEHOLDER_STABLE_ID = 33113
DAILY_RESET_HOUR = 4          # local time

# ---------------------------------------------------------------------------
# Master data loader
# ---------------------------------------------------------------------------

_QUEST_DEFS: Dict[int, Dict[str, Any]] = {}
_GIVERS: Dict[int, List[int]] = {}       # npc oid -> quest ids it offers
_TURN_INS: Dict[int, List[int]] = {}     # npc oid -> quest ids returned there
_PREV: Dict[int, int] = {}               # quest id -> quest whose next_quest_id it is


def _quest_data_path() -> str:
    return os.path.join(_HERE, "data", "quests.json")


def _show_placeholders() -> bool:
    return os.environ.get("SVR_QUEST_PLACEHOLDERS", "0") in ("1", "true", "True")


def _is_placeholder(q: dict) -> bool:
    qid = int(q.get("quest_id", 0))
    return (int(q.get("stable_id", 0)) == PLACEHOLDER_STABLE_ID
            and (qid >= 2000000 or qid < 0)
            and not q.get("objectives") and not q.get("collect"))


def expansion_files(include_example: bool = False) -> List[str]:
    out = []
    for p in sorted(glob.glob(os.path.join(EXPANSION_DIR, "*.json"))):
        if os.path.basename(p) == "_example.json" and not include_example:
            continue
        out.append(p)
    return out


def _read_file_quests(path: str) -> List[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        blob = json.load(fh)
    if isinstance(blob, list):
        blob = {"quests": blob}
    fac = blob.get("faction")
    hub = blob.get("hub")
    out = []
    for q in blob.get("quests", []):
        q = dict(q)
        if fac and "faction" not in q:
            q["faction"] = fac
        if hub and "hub" not in q:
            q["hub"] = hub
        q["_src"] = os.path.relpath(path, _HERE)
        out.append(q)
    return out


def load_quests() -> None:
    """(Re-)read every quest source and rebuild the NPC indices."""
    global _QUEST_DEFS
    defs: Dict[int, Dict[str, Any]] = {}

    def _add(q: dict, src: str) -> None:
        qid = int(q["quest_id"])
        if qid in defs:
            if defs[qid].get("_src") != src:
                logging.debug("[quests] %d from %s shadowed by %s", qid, src, defs[qid].get("_src"))
            return
        q.setdefault("_src", src)
        defs[qid] = q

    path = _quest_data_path()
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            for q in json.load(fh).get("quests", []):
                _add(dict(q), "data/quests.json")
    else:
        logging.warning("[quests] no quest data at %s", path)

    for p in expansion_files():
        try:
            for q in _read_file_quests(p):
                _add(q, q["_src"])
        except (OSError, ValueError, KeyError):
            logging.exception("[quests] failed to load %s", p)

    meta_dir = os.path.join(_HERE, "data", "scenes_meta")
    for mpath in sorted(glob.glob(os.path.join(meta_dir, "*.json"))):
        if mpath.endswith("_index.json"):
            continue
        try:
            with open(mpath, "r", encoding="utf-8") as fh:
                rec = json.load(fh)
        except (OSError, ValueError):
            logging.exception("[quests] failed to load scene meta %s", mpath)
            continue
        for q in rec.get("quests", []):
            q = dict(q)
            if _is_placeholder(q):
                q["_placeholder"] = True
            q.setdefault("sector_id", rec.get("sector_id"))
            _add(q, os.path.relpath(mpath, _HERE))

    _QUEST_DEFS = defs
    _rebuild_indices()
    n_ph = sum(1 for q in defs.values() if q.get("_placeholder"))
    logging.info("[quests] loaded %d quest definitions (%d placeholders %s)",
                 len(defs), n_ph, "shown" if _show_placeholders() else "hidden")


def _rebuild_indices() -> None:
    _GIVERS.clear()
    _TURN_INS.clear()
    _PREV.clear()
    for qid, q in _QUEST_DEFS.items():
        g = q.get("giver")
        if g:
            _GIVERS.setdefault(int(g), []).append(qid)
        t = q.get("turn_in") or g
        if t:
            _TURN_INS.setdefault(int(t), []).append(qid)
        if q.get("next_quest_id"):
            _PREV[int(q["next_quest_id"])] = qid
    # ambient townsfolk named as giver / turn-in become interactive quest NPCs
    # (spawned per sector with "?"/"!" markers instead of distance-streamed)
    try:
        from server import world_npcs
        for oid in set(_GIVERS) | set(_TURN_INS):
            npc = world_npcs.get(oid)
            if npc is not None and getattr(npc, "role", "") == "ambient":
                npc.role = "quest_giver"
    except Exception:
        logging.debug("[quests] NPC role promotion skipped", exc_info=True)


def all_quest_ids() -> List[int]:
    return sorted(_QUEST_DEFS.keys())


def get(quest_id: int) -> Dict[str, Any] | None:
    return _QUEST_DEFS.get(int(quest_id))


def is_placeholder(quest_id: int) -> bool:
    q = get(quest_id)
    return bool(q and q.get("_placeholder")) and not _show_placeholders()


def giver_of(quest_id: int) -> Optional[int]:
    q = get(quest_id)
    return int(q["giver"]) if q and q.get("giver") else None


def turn_in_of(quest_id: int) -> Optional[int]:
    q = get(quest_id)
    if not q:
        return None
    t = q.get("turn_in") or q.get("giver")
    return int(t) if t else None


def npc_quest_ids(npc_oid: int, base_ids: Iterable[int] = ()) -> List[int]:
    """Every quest an NPC is involved in: its own ``quest_ids`` (from the NPC
    definition) plus quests naming it as ``giver`` / ``turn_in``; placeholders
    dropped."""
    seen: List[int] = []
    for qid in list(base_ids) + _GIVERS.get(int(npc_oid), []) + _TURN_INS.get(int(npc_oid), []):
        qid = int(qid)
        if qid in seen or get(qid) is None or is_placeholder(qid):
            continue
        seen.append(qid)
    return seen


def npc_dialog_quests(npc_oid: int, base_ids: Iterable[int], avatar_oid: int,
                      accepted: Dict[int, int], avatar: Any = None) -> List[Tuple[int, Optional[int]]]:
    """``[(quest_id, state or None)]`` this NPC shows to the avatar right now.

    * accepted quests: shown at the turn-in NPC (and at the giver when the
      giver is also the turn-in, or the quest has no explicit turn-in);
    * unaccepted quests: shown at the giver when ``can_offer``.
    """
    npc_oid = int(npc_oid)
    out: List[Tuple[int, Optional[int]]] = []
    for qid in npc_quest_ids(npc_oid, base_ids):
        if qid in accepted:
            t = turn_in_of(qid)
            g = giver_of(qid)
            if t is None or t == npc_oid or (g == npc_oid and t is None):
                out.append((qid, accepted[qid]))
            elif g == npc_oid:
                # giver of an accepted quest that is returned elsewhere: show
                # it in progress so the player can re-read the text
                out.append((qid, P.QS_InProgress if accepted[qid] != P.QS_ReadyForCompletion else accepted[qid]))
            continue
        g = giver_of(qid)
        if g is not None and g != npc_oid:
            continue           # only the turn-in lists it; offered elsewhere
        if can_offer(avatar_oid, qid, avatar):
            out.append((qid, None))
    return out


# ---------------------------------------------------------------------------
# completion history (own table, created lazily on the shared connection)
# ---------------------------------------------------------------------------

_HISTORY_READY = False


def _hconn():
    global _HISTORY_READY
    from server import db
    c = db.conn()
    if not _HISTORY_READY:
        c.execute(
            "CREATE TABLE IF NOT EXISTS quest_history ("
            " avatar_oid INTEGER NOT NULL, quest_id INTEGER NOT NULL,"
            " completions INTEGER NOT NULL DEFAULT 0, last_completed_at INTEGER NOT NULL DEFAULT 0,"
            " PRIMARY KEY (avatar_oid, quest_id))")
        _HISTORY_READY = True
    return c


def record_completion(avatar_oid: int, quest_id: int, when: Optional[int] = None) -> None:
    when = int(when or time.time())
    _hconn().execute(
        "INSERT INTO quest_history(avatar_oid, quest_id, completions, last_completed_at) VALUES (?,?,1,?)"
        " ON CONFLICT(avatar_oid, quest_id) DO UPDATE SET completions=completions+1, last_completed_at=excluded.last_completed_at",
        (int(avatar_oid), int(quest_id), when))


def history(avatar_oid: int) -> Dict[int, Tuple[int, int]]:
    """``{quest_id: (completions, last_completed_at)}``."""
    rows = _hconn().execute(
        "SELECT quest_id, completions, last_completed_at FROM quest_history WHERE avatar_oid=?",
        (int(avatar_oid),)).fetchall()
    return {int(r[0]): (int(r[1]), int(r[2])) for r in rows}


def completed_ids(avatar_oid: int) -> set:
    return set(history(avatar_oid).keys())


def last_daily_reset(now: Optional[float] = None) -> int:
    now = time.time() if now is None else now
    lt = time.localtime(now)
    reset = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, DAILY_RESET_HOUR, 0, 0, 0, 0, -1))
    if now < reset:
        reset -= 86400
    return int(reset)


def _avatar_row(avatar_oid: int, avatar: Any = None):
    if avatar is not None:
        return avatar
    from server import db
    return db.get_avatar(int(avatar_oid))


def _row_get(row: Any, key: str, default: Any = None) -> Any:
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return default


def can_offer(avatar_oid: int, quest_id: int, avatar: Any = None,
              hist: Optional[Dict[int, Tuple[int, int]]] = None, now: Optional[float] = None) -> bool:
    """Whether the quest may be offered to the avatar (not accepted yet)."""
    q = get(quest_id)
    if q is None or is_placeholder(quest_id) or q.get("retired"):
        return False
    hist = history(avatar_oid) if hist is None else hist
    av = _avatar_row(avatar_oid, avatar)
    # skill gate
    skill = int(_row_get(av, "skill_level", 1) or 1) if av is not None else 1
    if skill < int(q.get("skill_required", 1) or 1):
        return False
    # faction gate
    fac = str(q.get("faction", "shared")).lower()
    faction_only = q.get("faction_only", fac in ("curam", "lawford", "stimato"))
    if faction_only and fac in FACTION_SIDS and av is not None:
        if int(_row_get(av, "faction", 0) or 0) != FACTION_SIDS[fac]:
            return False
    # prerequisites
    for pre in q.get("prerequisites", []) or []:
        # an inner list means "any of these" (e.g. a contest that exists as a
        # shared and as a faction-chain variant)
        if isinstance(pre, list):
            if not any(int(x) in hist for x in pre):
                return False
        elif int(pre) not in hist:
            return False
    anyof = [int(x) for x in q.get("prerequisites_any", []) or []]
    if anyof and not any(x in hist for x in anyof):
        return False
    excl = [int(x) for x in q.get("exclude_if_done", []) or []]
    if excl:
        from server import db
        taken = {int(r["quest_id"]) for r in db.quests_of(int(avatar_oid))}
        if any(x in hist or x in taken for x in excl):
            return False
    # repeat rules
    if int(quest_id) in hist:
        if q.get("is_daily"):
            return hist[int(quest_id)][1] < last_daily_reset(now)
        if q.get("is_repeatable"):
            return True
        return False
    # a chained follow-up is only offered by its giver once the previous
    # quest is done (normally it was auto-accepted already)
    prev = _PREV.get(int(quest_id))
    if prev is not None and get(prev) is not None and prev not in hist:
        return False
    return True


def starter_quests(faction_sid: int) -> List[int]:
    """Quests put into a new avatar's log on first login: legacy chain starts
    of every faction (unchanged behaviour) + quests marked ``auto_accept``."""
    out = set()
    for fac in ("curam", "lawford", "stimato"):
        out.update(q for q in quest_chain_starts(fac)
                   if str(get(q).get("_src", "")) == "data/quests.json")
    for qid, q in _QUEST_DEFS.items():
        if not q.get("auto_accept"):
            continue
        fac = str(q.get("faction", "shared")).lower()
        if fac in FACTION_SIDS and FACTION_SIDS[fac] != int(faction_sid or 0):
            continue
        out.add(qid)
    return sorted(q for q in out if int(get(q).get("skill_required", 1) or 1) <= 1
                  and not get(q).get("retired"))


# ---------------------------------------------------------------------------
# Wire-format helpers
# ---------------------------------------------------------------------------

def _item_common(item: Dict[str, Any]) -> tuple:
    return (
        StableID(int(item.get("stable_id", 0))),
        Price(int(item.get("price", 0))),
        CoinPrice(int(item.get("coin_price", 0))),
        RequiredSkill(int(item.get("required_skill", 1))),
        Stacking(int(item.get("stacking", 1))),
        Rarity(int(item.get("rarity", 3))),
        IsQuestRelevant(bool(item.get("quest_relevant", False))),
        Binding(int(item.get("binding", 0))),
        IsBound(bool(item.get("is_bound", False))),
        IsLocked(bool(item.get("is_locked", False))),
        IsPlaceHolder(bool(item.get("is_placeholder", False))),
        IsNew(bool(item.get("is_new", True))),
        IconID(int(item.get("icon_id", 0))),
        [],
    )


def _item_choice(item: Dict[str, Any]) -> Dict[Any, list]:
    """Build one ``itemChoice`` tagged-union value (defaults to IT_VALUABLE).

    The ``_itemCommonPart`` field order is::

        StableID, Price, CoinPrice, RequiredSkill, Stacking, Rarity,
        IsQuestRelevant, Binding, IsBound, IsLocked, IsPlaceHolder,
        IsNew, IconID, [ItemConditions]
    """
    item_type = int(item.get("item_type", P.IT_VALUABLE))
    return {_Byte(item_type): _item_common(item)}


def _item_choice_progress(item: Dict[str, Any], have: int, need: int) -> Dict[Any, list]:
    """``itemChoiceProgress`` (itemChoice + ProgressByte) for collect rows."""
    item_type = int(item.get("item_type", P.IT_VALUABLE))
    return {_Byte(item_type): _item_common(item) + (ProgressByte(int(have), int(need)),)}


def build_description(quest_id: int, state: int, objective_flags: list | None = None,
                      objective_items: list | None = None) -> tuple | None:
    """Build the 15-element ``questDescription`` tuple for a quest at ``state``.

    ``objective_flags`` is ``[(StableID, ProgressInt)]`` and
    ``objective_items`` ``[itemChoiceProgress]`` from ``server.objectives``
    (per-avatar progress); both omitted for objective-less quests.
    """
    qd = _QUEST_DEFS.get(int(quest_id))
    if qd is None:
        return None
    quest_items = [_item_choice(it) for it in qd.get("accept_items", [])]
    reward_items = [_item_choice(it) for it in qd.get("reward_items", [])]
    choice_rewards = [_item_choice(it) for it in qd.get("choice_rewards", [])]
    rep_rewards = [
        (StableID(int(faction)), _Int(int(amount)))
        for faction, amount in qd.get("reputation_rewards", [])
    ]
    return (
        QuestID(int(quest_id)),
        StableID(int(qd["stable_id"])),
        quest_items,
        list(objective_items or []),
        list(objective_flags or []),
        reward_items,
        choice_rewards,
        rep_rewards,
        Price(int(qd.get("cash_reward", 0))),
        _Byte(int(state)),
        _B(bool(qd.get("is_daily", False))),
        _B(bool(qd.get("is_social", False))),
        _Byte(int(qd.get("suggested_players", 1))),
        _B(bool(qd.get("is_repeatable", False) or qd.get("is_daily", False))),
        _Byte(int(qd.get("skill_required", 1))),
    )


def reward_items(quest_id: int) -> List[Dict[str, Any]]:
    qd = _QUEST_DEFS.get(int(quest_id))
    return [] if qd is None else list(qd.get("reward_items", []))


def choice_rewards(quest_id: int) -> List[Dict[str, Any]]:
    qd = _QUEST_DEFS.get(int(quest_id))
    return [] if qd is None else list(qd.get("choice_rewards", []))


def accept_items(quest_id: int) -> List[Dict[str, Any]]:
    qd = _QUEST_DEFS.get(int(quest_id))
    return [] if qd is None else list(qd.get("accept_items", []))


def cash_reward(quest_id: int) -> int:
    qd = _QUEST_DEFS.get(int(quest_id))
    return 0 if qd is None else int(qd.get("cash_reward", 0))


def skill_points_reward(quest_id: int) -> int:
    qd = _QUEST_DEFS.get(int(quest_id))
    return 0 if qd is None else int(qd.get("skill_points_reward", 0))


def reputation_rewards(quest_id: int) -> List[Tuple[int, int]]:
    qd = _QUEST_DEFS.get(int(quest_id))
    return [] if qd is None else [(int(f), int(a)) for f, a in qd.get("reputation_rewards", [])]


def say(quest_id: int, key: str, lang: str = "eng") -> Optional[str]:
    qd = _QUEST_DEFS.get(int(quest_id))
    if not qd:
        return None
    if lang == "ger" and (qd.get("say_ger") or {}).get(key):
        return qd["say_ger"][key]
    return (qd.get("say") or {}).get(key)


def next_quest(quest_id: int) -> int | None:
    """Return the follow-up quest_id chained from ``quest_id``, if any."""
    qd = _QUEST_DEFS.get(int(quest_id))
    if qd is None:
        return None
    nxt = qd.get("next_quest_id")
    return int(nxt) if nxt else None


def quests_for_faction(faction: str) -> List[int]:
    """All quest_ids tagged with the given faction (curam/lawford/stimato/shared)."""
    f = (faction or "").lower()
    return [qid for qid, qd in _QUEST_DEFS.items()
            if str(qd.get("faction", "")).lower() in (f, "shared") and not is_placeholder(qid)]


def quest_chain_starts(faction: str) -> List[int]:
    """Quest ids that start a chain (no other quest references them as next_quest_id)."""
    f = (faction or "").lower()
    chained = {int(qd["next_quest_id"]) for qd in _QUEST_DEFS.values()
               if qd.get("next_quest_id")}
    return [qid for qid, qd in _QUEST_DEFS.items()
            if str(qd.get("faction", "")).lower() == f and qid not in chained
            and not is_placeholder(qid)]


# ---------------------------------------------------------------------------
# Validator (python3 -m server.quests validate)
# ---------------------------------------------------------------------------

RANGES = {
    "shared":  ((2100000, 2109999), (41900, 41999), (62000000, 62099999)),
    "curam":   ((2110000, 2119999), (41000, 41299), (62100000, 62199999)),
    "lawford": ((2120000, 2129999), (41300, 41599), (62200000, 62299999)),
    "stimato": ((2130000, 2139999), (41600, 41899), (62300000, 62399999)),
}

STEP_PARAMS = {
    "talk": ("npc",),
    "enter_sector": ("sector",),
    "enter_interior": ("sector",),
    "visit": ("sector", "x", "y"),
    "solve": ("object",),
    "win_minigame": (),
    "use": ("object",),
    "loot": ("object",),
    "loot_any": (),
    "deliver": ("item", "npc"),
    "escort": ("npc", "sector", "x", "y"),
    "event": ("event",),
}
MINIGAME_NAMES = {"codecracker": 1, "securityhacker": 2, "lockcracker": 3,
                  "interfacehacker": 4, "electricity": 5}


def _read_csv_keys(path: str, keyed_col: int = 1) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not os.path.exists(path):
        return out
    import csv
    with open(path, "r", encoding="utf-8") as fh:
        for row in csv.reader(fh, delimiter=";", quotechar='"'):
            if len(row) > keyed_col:
                key = row[keyed_col] if keyed_col == 1 else row[0]
                out[key] = row[keyed_col + 1] if len(row) > keyed_col + 1 else ""
    return out


def _known_npcs() -> Dict[int, int]:
    """oid -> sector id, from scenes_meta npcs[] and data/expansion/npcs/*.json."""
    out: Dict[int, int] = {}
    for p in glob.glob(os.path.join(_HERE, "data", "scenes_meta", "*.json")):
        if p.endswith("_index.json"):
            continue
        try:
            rec = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for n in rec.get("npcs", []):
            if "oid" in n:
                out[int(n["oid"])] = int(rec.get("sector_id") or 0)
    for p in glob.glob(os.path.join(_HERE, "data", "expansion", "npcs", "*.json")):
        try:
            rec = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        recs = rec if isinstance(rec, list) else [rec]
        for r in recs:
            for n in r.get("npcs", []):
                if "oid" in n:
                    out.setdefault(int(n["oid"]), int(n.get("sector_id", r.get("sector_id", 0)) or 0))
    return out


def _known_sectors() -> set:
    out = set()
    for p in glob.glob(os.path.join(_HERE, "data", "scenes_meta", "*.json")):
        try:
            sid = json.load(open(p, encoding="utf-8")).get("sector_id")
        except (OSError, ValueError, AttributeError):
            continue
        if sid:
            out.add(int(sid))
    ini = os.path.join(_HERE, "data", "config", "portalToSector.ini")
    if os.path.exists(ini):
        import re
        for m in re.finditer(r"\b(1\d{5})\b", open(ini, encoding="utf-8", errors="replace").read()):
            out.add(int(m.group(1)))
    return out


def _known_objects() -> Dict[int, dict]:
    p = os.path.join(_HERE, "data", "expansion", "world_objects.json")
    out: Dict[int, dict] = {}
    if os.path.exists(p):
        try:
            for k, v in json.load(open(p, encoding="utf-8")).items():
                try:
                    out[int(k)] = v
                except ValueError:
                    pass
        except (OSError, ValueError):
            pass
    return out


_CLASS_MAPS: Dict[int, Any] = {}


def _ground_class(sector: int, x: float, y: float) -> Optional[str]:
    """Citymap ground class (road/sidewalk/water/building/...) at a hub world
    point, or None when the sector has no blueprint (interiors) / no PIL."""
    if sector not in _CLASS_MAPS:
        _CLASS_MAPS[sector] = None
        try:
            from PIL import Image
        except ImportError:
            return None
        for bp in glob.glob(os.path.join(_HERE, "data", "expansion", "citymap", "*.blueprint.json")):
            try:
                b = json.load(open(bp, encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if int((b.get("hub") or {}).get("sector_id") or 0) != int(sector):
                continue
            png = bp.replace(".blueprint.json", ".classes.png")
            if os.path.exists(png):
                pal = {tuple(c["rgb"]): c["name"] for c in b["classes"]["palette"]}
                _CLASS_MAPS[sector] = (b["hub"], Image.open(png).convert("RGB"), pal)
            break
    m = _CLASS_MAPS.get(sector)
    if not m:
        return None
    hub, im, pal = m
    wb, u = hub["world_bounds"], hub["units_per_px"]
    px, py = int((x - wb["left"]) / u[0]), int((wb["top"] - y) / u[1])
    if not (0 <= px < im.size[0] and 0 <= py < im.size[1]):
        return "outside"
    return pal.get(im.getpixel((px, py)), "unknown")


_UNWALKABLE = {"outside", "void", "building", "water", "rock", "pool"}


def validate(paths: Optional[List[str]] = None) -> Tuple[List[str], List[str]]:
    """Return ``(errors, warnings)`` for the given content files (default:
    every expansion quest file incl. ``_example.json``) checked against the
    whole loaded quest set and the text catalogs."""
    errors: List[str] = []
    warns: List[str] = []
    tdir = os.path.join(_HERE, "data", "texts")
    eng_q = _read_csv_keys(os.path.join(tdir, "eng_quest.csv"))
    ger_q = _read_csv_keys(os.path.join(tdir, "ger_quest.csv"))
    eng_f = _read_csv_keys(os.path.join(tdir, "eng_flag.csv"))
    ger_f = _read_csv_keys(os.path.join(tdir, "ger_flag.csv"))
    items = _read_csv_keys(os.path.join(tdir, "eng_item.csv"), keyed_col=0)
    npcs = _known_npcs()
    sectors = _known_sectors()
    objects = _known_objects()

    files = paths or expansion_files(include_example=True)
    # every quest from every source (for duplicate / reference checks)
    load_quests()
    all_ids = set(_QUEST_DEFS)
    seen_ids: Dict[int, str] = {}
    seen_sids: Dict[int, str] = {}
    for qid, q in _QUEST_DEFS.items():
        if not q.get("_placeholder") and q.get("_src", "").startswith("data/expansion"):
            seen_sids.setdefault(int(q["stable_id"]), "%s:%d" % (q["_src"], qid))
    file_quests: List[dict] = []
    for p in files:
        try:
            qs = _read_file_quests(p)
        except (OSError, ValueError) as e:
            errors.append("%s: cannot parse: %s" % (p, e))
            continue
        for q in qs:
            file_quests.append(q)
            all_ids.add(int(q.get("quest_id", 0)))

    for q in file_quests:
        where = "%s:%s" % (q.get("_src"), q.get("quest_id"))
        E = lambda m: errors.append("%s: %s" % (where, m))   # noqa: E731
        W = lambda m: warns.append("%s: %s" % (where, m))    # noqa: E731
        try:
            qid = int(q["quest_id"]); sid = int(q["stable_id"])
        except (KeyError, ValueError, TypeError):
            E("quest_id and stable_id are required ints"); continue
        if qid in seen_ids:
            E("duplicate quest_id (also in %s)" % seen_ids[qid])
        seen_ids[qid] = q["_src"]
        other = seen_sids.get(sid)
        if other and not other.endswith(":%d" % qid) and not q["_src"].endswith("_example.json"):
            W("stable_id %d also used by %s" % (sid, other))
        fac = str(q.get("faction", "shared")).lower()
        if fac not in RANGES:
            E("faction %r must be curam/lawford/stimato/shared" % fac)
            fac = "shared"
        owner = next((o for o, r in RANGES.items() if r[0][0] <= qid <= r[0][1]), None)
        if owner is None or (owner != fac and owner != "shared"):
            lo, hi = RANGES[fac][0]
            E("quest_id outside the %s range %d-%d" % (fac, lo, hi))
            owner = fac
        (qlo, qhi), (tlo, thi), (nlo, nhi) = RANGES[owner]
        is_canon_sid = not (40000 <= sid <= 41999)     # expansion text ids live in 40000-41999
        if not is_canon_sid and not (tlo <= sid <= thi):
            W("new stable_id %d outside the %s text range %d-%d" % (sid, fac, tlo, thi))
        for suf in ("title", "description", "objective", "completion"):
            if "%d.%s" % (sid, suf) not in eng_q:
                E("missing eng_quest.csv row %d.%s" % (sid, suf))
            if "%d.%s" % (sid, suf) not in ger_q:
                W("missing ger_quest.csv row %d.%s" % (sid, suf))
        # NPC linkage
        if not q.get("giver") and not q.get("turn_in"):
            E("needs a giver or turn_in NPC (the client returns quests in an NPC dialog)")
        elif not q.get("giver") and not q.get("auto_accept") and qid not in {
                int(x.get("next_quest_id") or 0) for x in file_quests + list(_QUEST_DEFS.values())}:
            E("without a giver the quest must be auto_accept or someone's next_quest_id")
        for key in ("giver", "turn_in"):
            if q.get(key) and int(q[key]) not in npcs:
                E("%s %s is not a known NPC (scenes_meta npcs[] / data/expansion/npcs/*.json)" % (key, q[key]))
        nxt = q.get("next_quest_id")
        if nxt and int(nxt) not in all_ids:
            E("next_quest_id %s does not exist" % nxt)
        for pre in ((q.get("prerequisites", []) or []) + (q.get("prerequisites_any", []) or [])
                    + (q.get("exclude_if_done", []) or [])):
            for x in (pre if isinstance(pre, list) else [pre]):
                if int(x) not in all_ids:
                    E("prerequisite / exclude_if_done %s does not exist" % x)
        if q.get("is_daily") and nxt:
            W("daily quest with next_quest_id (the follow-up is accepted every day)")
        # rewards
        for key in ("reward_items", "choice_rewards", "accept_items"):
            for it in q.get(key, []) or []:
                if not isinstance(it, dict) or "stable_id" not in it:
                    E("%s entries need a stable_id" % key); continue
                if str(int(it["stable_id"])) not in items and int(it.get("item_type", 5)) == 5:
                    W("%s item %s not in eng_item.csv" % (key, it["stable_id"]))
        for rep in q.get("reputation_rewards", []) or []:
            if not (isinstance(rep, (list, tuple)) and len(rep) == 2 and int(rep[0]) in SID_FACTION):
                E("reputation_rewards entries are [faction_sid(977/978/979/54329), amount]")
        # objectives
        flag_ids = set()
        deliver_items = {int(it.get("stable_id", 0)) for it in q.get("accept_items", []) or []}
        for fl in q.get("objectives", []) or []:
            for st in fl.get("steps", []) or []:
                g = st.get("give")
                for it in (g if isinstance(g, list) else [g] if g else []):
                    deliver_items.add(int(it.get("stable_id", 0)) if isinstance(it, dict) else int(it))
        for fl in q.get("objectives", []) or []:
            try:
                fid = int(fl["flag"])
            except (KeyError, ValueError, TypeError):
                E("objective without int 'flag'"); continue
            if fid in flag_ids:
                E("flag %d used twice in this quest" % fid)
            flag_ids.add(fid)
            steps = fl.get("steps", [])
            if not steps or len(steps) > 8:
                E("flag %d must have 1..8 steps" % fid)
            if "%d.%d" % (sid, fid) not in eng_f:
                E("missing eng_flag.csv row %d.%d" % (sid, fid))
            if "%d.%d" % (sid, fid) not in ger_f:
                W("missing ger_flag.csv row %d.%d" % (sid, fid))
            for i, st in enumerate(steps):
                t = st.get("type")
                if t not in STEP_PARAMS:
                    E("flag %d step %d: unknown type %r" % (fid, i, t)); continue
                for prm in STEP_PARAMS[t]:
                    if prm not in st:
                        E("flag %d step %d (%s): missing %r" % (fid, i, t, prm))
                if "%d.%d.%d" % (sid, fid, i) not in eng_f:
                    W("missing eng_flag.csv row %d.%d.%d (step announcement)" % (sid, fid, i))
                if st.get("npc") and int(st["npc"]) not in npcs:
                    E("flag %d step %d: npc %s unknown" % (fid, i, st["npc"]))
                if st.get("from_npc") and int(st["from_npc"]) not in npcs:
                    E("flag %d step %d: from_npc %s unknown" % (fid, i, st["from_npc"]))
                if st.get("sector") and int(st["sector"]) not in sectors:
                    W("flag %d step %d: sector %s not found in scenes_meta/portalToSector.ini" % (fid, i, st["sector"]))
                if t in ("solve", "use", "loot") and st.get("object"):
                    o = objects.get(int(st["object"]))
                    if o is None:
                        W("flag %d step %d: object %s not in world_objects.json (yet)" % (fid, i, st["object"]))
                    elif t == "solve" and o.get("kind") != "minigame":
                        E("flag %d step %d: object %s is not a minigame trigger" % (fid, i, st["object"]))
                    elif t == "loot" and o.get("kind") != "container":
                        E("flag %d step %d: object %s is not a container" % (fid, i, st["object"]))
                if t in ("visit", "escort") and st.get("sector") and "x" in st and "y" in st:
                    gc = _ground_class(int(st["sector"]), float(st["x"]), float(st["y"]))
                    if gc in _UNWALKABLE:
                        W("flag %d step %d: visit point (%s, %s) lies on '%s' in the citymap of sector %s"
                          % (fid, i, st["x"], st["y"], gc, st["sector"]))
                if t in ("loot_any", "win_minigame") and st.get("sector") and not st.get("objects"):
                    kind = "container" if t == "loot_any" else "minigame"
                    if not any(o.get("kind") == kind and int(o.get("sector_id", -1)) == int(st["sector"])
                               for o in objects.values()):
                        W("flag %d step %d: no %s objects in sector %s (world_objects.json) - step not doable yet"
                          % (fid, i, kind, st["sector"]))
                if t == "win_minigame" and st.get("minigame") is not None:
                    mg = st["minigame"]
                    if not (str(mg).lower() in MINIGAME_NAMES or (str(mg).isdigit() and 1 <= int(mg) <= 5)):
                        E("flag %d step %d: unknown minigame %r" % (fid, i, mg))
                if t == "deliver":
                    if not st.get("from_npc") and int(st.get("item", 0)) not in deliver_items:
                        E("flag %d step %d: deliver item %s must come from accept_items, from_npc or an earlier step's give" % (fid, i, st.get("item")))
                    if str(int(st.get("item", 0))) not in items:
                        W("flag %d step %d: item %s not in eng_item.csv" % (fid, i, st.get("item")))
        for c in q.get("collect", []) or []:
            if "item" not in c:
                E("collect rows need 'item'"); continue
            if str(int(c["item"])) not in items:
                W("collect item %s not in eng_item.csv" % c["item"])
            if not 1 <= int(c.get("count", 1)) <= 255:
                E("collect count must be 1..255")
    return errors, warns


def _npc_names() -> Dict[int, str]:
    out: Dict[int, str] = {}
    for p in glob.glob(os.path.join(_HERE, "data", "scenes_meta", "*.json")) + \
            glob.glob(os.path.join(_HERE, "data", "expansion", "npcs", "*.json")):
        try:
            rec = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in (rec if isinstance(rec, list) else [rec]):
            for n in (r.get("npcs", []) if isinstance(r, dict) else []):
                if "oid" in n and n.get("name"):
                    out[int(n["oid"])] = str(n["name"])
    return out


def _step_summary(st: dict, names: Dict[int, str]) -> str:
    t = st.get("type")
    nm = lambda oid: names.get(int(oid), str(oid))   # noqa: E731
    if t == "talk":
        return "talk %s" % nm(st["npc"])
    if t in ("enter_sector", "enter_interior"):
        return "enter %s" % st["sector"]
    if t == "visit":
        return "visit %s(%.0f,%.0f)" % (st["sector"], float(st["x"]), float(st["y"]))
    if t == "deliver":
        return "deliver %s to %s" % (st["item"], nm(st["npc"]))
    if t == "escort":
        return "escort %s" % nm(st["npc"])
    if t == "win_minigame":
        return "win %s x%s" % (st.get("minigame", "any"), st.get("count", 1))
    if t == "loot_any":
        return "loot x%s" % st.get("count", 1)
    if t == "event":
        return "event %s" % st.get("event")
    return "%s %s" % (t, st.get("object", ""))


def chains_markdown() -> str:
    """Markdown chain list (docs/expansion/07_quests.md section 3)."""
    load_quests()
    names = _npc_names()
    groups: Dict[Tuple[str, str, str], List[dict]] = {}
    for qid in all_quest_ids():
        q = get(qid)
        if not q.get("_src", "").startswith("data/expansion/quests") or q.get("retired"):
            continue
        key = (str(q.get("faction", "shared")), str(q.get("hub", "")), str(q.get("chain") or ("daily" if q.get("is_daily") else "side")))
        groups.setdefault(key, []).append(q)
    lines = []
    for (fac, hub, chain), qs in sorted(groups.items()):
        qs.sort(key=lambda q: (int(q.get("chain_step", 0) or 0), int(q["quest_id"])))
        lines.append("\n#### %s · %s · %s\n" % (fac, hub, chain))
        lines.append("| quest | title | giver → turn-in | steps | rewards |")
        lines.append("| --- | --- | --- | --- | --- |")
        for q in qs:
            steps = "; ".join(_step_summary(st, names) for fl in q.get("objectives", []) or [] for st in fl.get("steps", []))
            steps += "".join("; collect %s x%s" % (c["item"], c.get("count", 1)) for c in q.get("collect", []) or [])
            rw = []
            if q.get("cash_reward"):
                rw.append("$%.2f" % (int(q["cash_reward"]) / 100.0))
            if q.get("skill_points_reward"):
                rw.append("%s SP" % q["skill_points_reward"])
            rw += ["rep %s %+d" % (SID_FACTION.get(int(f), f), int(a)) for f, a in q.get("reputation_rewards", []) or []]
            rw += ["item %s" % it.get("stable_id") for it in (q.get("reward_items", []) or [])]
            if q.get("choice_rewards"):
                rw.append("choice of %d" % len(q["choice_rewards"]))
            g = q.get("giver"); t = q.get("turn_in") or g
            lines.append("| %d%s | %s | %s → %s | %s | %s |" % (
                int(q["quest_id"]), " (daily)" if q.get("is_daily") else "",
                (q.get("_title") or q.get("title") or str(q["stable_id"])).replace("|", "/"),
                names.get(int(g), g) if g else "auto", names.get(int(t), t) if t else "-",
                steps.replace("|", "/") or "-", ", ".join(rw) or "-"))
    return "\n".join(lines) + "\n"


def _cli(argv: List[str]) -> int:
    logging.basicConfig(level=logging.WARNING)
    cmd = argv[0] if argv else "validate"
    if cmd == "validate":
        errs, warns = validate(argv[1:] or None)
        for w in warns:
            print("WARN ", w)
        for e in errs:
            print("ERROR", e)
        n = len(expansion_files(include_example=True)) if len(argv) < 2 else len(argv) - 1
        print("%d file(s): %d error(s), %d warning(s)" % (n, len(errs), len(warns)))
        return 1 if errs else 0
    if cmd == "list":
        load_quests()
        for qid in all_quest_ids():
            q = get(qid)
            if q.get("_placeholder"):
                continue
            print("%8d sid=%-6s %-8s %-28s giver=%-9s next=%-8s %s%s" % (
                qid, q.get("stable_id"), q.get("faction", ""), (q.get("chain") or q.get("hub") or "")[:28],
                q.get("giver", ""), q.get("next_quest_id", ""), q.get("_title") or q.get("title") or "",
                " [daily]" if q.get("is_daily") else ""))
        return 0
    if cmd == "chains":
        sys.stdout.write(chains_markdown())
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
