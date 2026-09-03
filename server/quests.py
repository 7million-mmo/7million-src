"""Quest data + wire-format helpers for the dev game server.

The on-disk file ``data/quests.json`` defines the master data, merged with the
per-sector ``data/scenes_meta/*.json`` quests.  Quests may carry
``objectives`` (see ``server/objectives.py``); quests without objectives keep
the legacy behaviour of becoming ``QS_ReadyForCompletion`` on accept.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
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
)


# ---------------------------------------------------------------------------
# Master data loader
# ---------------------------------------------------------------------------

_QUEST_DEFS: Dict[int, Dict[str, Any]] = {}


def _quest_data_path() -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "data", "quests.json")


def load_quests() -> None:
    """Re-read ``data/quests.json`` plus every ``data/scenes_meta/*.json``.

    The hand-crafted master file ``data/quests.json`` defines the chained
    storyline quests (101-307, 901-904). Per-scene JSONs add a single
    flavour quest per quest-giver across the rest of the world. Quest
    ids do not collide because the scene generator uses the 2_000_000+
    range.
    """
    import glob
    global _QUEST_DEFS
    path = _quest_data_path()
    defs: Dict[int, Dict[str, Any]] = {}
    if not os.path.exists(path):
        logging.warning("[quests] no quest data at %s — quest log will be empty", path)
    else:
        with open(path, "r", encoding="utf-8") as fh:
            blob = json.load(fh)
        for q in blob.get("quests", []):
            defs[int(q["quest_id"])] = q

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    meta_dir = os.path.join(here, "data", "scenes_meta")
    if os.path.isdir(meta_dir):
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
                qid = int(q["quest_id"])
                if qid not in defs:        # hand-crafted always wins
                    defs[qid] = q

    _QUEST_DEFS = defs
    logging.info("[quests] loaded %d quest definitions", len(_QUEST_DEFS))


def all_quest_ids() -> List[int]:
    return sorted(_QUEST_DEFS.keys())


def get(quest_id: int) -> Dict[str, Any] | None:
    return _QUEST_DEFS.get(int(quest_id))


# ---------------------------------------------------------------------------
# Wire-format helpers
# ---------------------------------------------------------------------------

def _item_choice(item: Dict[str, Any]) -> Dict[Any, list]:
    """Build one ``itemChoice`` tagged-union value (defaults to IT_VALUABLE).

    The ``_itemCommonPart`` field order is::

        StableID, Price, CoinPrice, RequiredSkill, Stacking, Rarity,
        IsQuestRelevant, Binding, IsBound, IsLocked, IsPlaceHolder,
        IsNew, IconID, [ItemConditions]

    ``ItemConditions`` is a list of tagged-union entries; we send an empty
    list which the client treats as "no purchase prerequisites".
    """
    common = (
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
        [],  # empty ItemConditions list (VL-prefixed, list is correct here)
    )
    item_type = int(item.get("item_type", P.IT_VALUABLE))
    return {_Byte(item_type): common}


def build_description(quest_id: int, state: int, objective_flags: list | None = None) -> tuple | None:
    """Build the 15-element ``questDescription`` tuple for a quest at ``state``.

    ``objective_flags`` is ``[(StableID, ProgressInt)]`` from
    ``server.objectives.wire_flags`` (per-avatar progress); omitted for the
    legacy objective-less quests.
    """
    qd = _QUEST_DEFS.get(int(quest_id))
    if qd is None:
        return None
    quest_items: List[dict] = []
    objective_items: List[tuple] = []
    objective_flags = list(objective_flags or [])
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
        objective_items,
        objective_flags,
        reward_items,
        choice_rewards,
        rep_rewards,
        Price(int(qd.get("cash_reward", 0))),
        _Byte(int(state)),
        _B(bool(qd.get("is_daily", False))),
        _B(bool(qd.get("is_social", False))),
        _Byte(int(qd.get("suggested_players", 1))),
        _B(bool(qd.get("is_repeatable", False))),
        _Byte(int(qd.get("skill_required", 1))),
    )


def reward_items(quest_id: int) -> List[Dict[str, Any]]:
    qd = _QUEST_DEFS.get(int(quest_id))
    return [] if qd is None else list(qd.get("reward_items", []))


def choice_rewards(quest_id: int) -> List[Dict[str, Any]]:
    qd = _QUEST_DEFS.get(int(quest_id))
    return [] if qd is None else list(qd.get("choice_rewards", []))


def cash_reward(quest_id: int) -> int:
    qd = _QUEST_DEFS.get(int(quest_id))
    return 0 if qd is None else int(qd.get("cash_reward", 0))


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
            if str(qd.get("faction", "")).lower() in (f, "shared")]


def quest_chain_starts(faction: str) -> List[int]:
    """Quest ids that start a chain (no other quest references them as next_quest_id)."""
    f = (faction or "").lower()
    chained = {int(qd["next_quest_id"]) for qd in _QUEST_DEFS.values()
               if qd.get("next_quest_id")}
    return [qid for qid, qd in _QUEST_DEFS.items()
            if str(qd.get("faction", "")).lower() == f and qid not in chained]

