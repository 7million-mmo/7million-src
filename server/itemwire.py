"""Item-row -> wire helpers shared by the social / trade / duel modules.

``db.items`` rows carry the ``_itemCommonPart`` columns directly; the
type-specific suffix (cloth condition, tool charges, heart giver ...) lives
in ``extra_json``.  :func:`place_msg` turns a row into the matching
``place<Type>ItemMsg`` id plus the field tuple that follows the
``[Serial, BagID, SlotID]`` header, so callers can do::

    msg, fields = itemwire.place_msg(row)
    await send_packet(session, msg, Serial(0), BagID(bag), SlotID(slot), *fields)
"""

from __future__ import annotations

import json
from typing import Any, Mapping, Tuple

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    StableID, Price, CoinPrice, RequiredSkill, Stacking, Rarity,
    IsQuestRelevant, Binding, IsBound, IsLocked, IsPlaceHolder, IsNew, IconID,
    Byte, Int, ObjectID, Short, Float, Bitfield, ResourceID,
    Condition, ConditionDecrease, Charges, Cooldown, Serial, BagID, SlotID,
)

TRADE_BAGS = (P.BI_OwnTradeBag, P.BI_OtherTradeBag)
DUEL_BAGS = (P.BI_OwnDuelBag, P.BI_OtherDuelBag)
MAIN_BAG_SLOTS = 24


def _get(row: Any, key: str, default: Any = 0) -> Any:
    try:
        v = row[key]
    except (KeyError, IndexError, TypeError):
        return default
    return default if v is None else v


def extra(row: Any) -> dict:
    raw = _get(row, "extra_json", None)
    if not raw:
        return {}
    try:
        d = json.loads(raw)
        return d if isinstance(d, dict) else {}
    except (TypeError, ValueError):
        return {}


def common_part(row: Mapping) -> tuple:
    return (
        StableID(int(_get(row, "stable_id"))),
        Price(int(_get(row, "price"))),
        CoinPrice(int(_get(row, "coin_price"))),
        RequiredSkill(int(_get(row, "required_skill", 1))),
        Stacking(int(_get(row, "stacking", 1))),
        Rarity(int(_get(row, "rarity", 3))),
        IsQuestRelevant(bool(_get(row, "quest_relevant"))),
        Binding(int(_get(row, "binding"))),
        IsBound(bool(_get(row, "is_bound"))),
        IsLocked(bool(_get(row, "is_locked"))),
        IsPlaceHolder(bool(_get(row, "is_placeholder"))),
        IsNew(bool(_get(row, "is_new"))),
        IconID(int(_get(row, "icon_id"))),
        [],
    )


def place_msg(row: Mapping) -> Tuple[Any, tuple]:
    """``(placeXItemMsg, fields-after-header)`` for one item row."""
    it = int(_get(row, "item_type", P.IT_VALUABLE))
    ex = extra(row)
    common = common_part(row)
    if it == P.IT_HEART:
        return P.placeHeartItemMsg, common + (
            Byte(int(ex.get("gender", 0))), Int(int(ex.get("faction", 0))),
            ObjectID(int(ex.get("giver", 0))))
    if it == P.IT_CLOTH:
        return P.placeClothItemMsg, common + (
            Condition(float(ex.get("condition", 1.0))),
            ConditionDecrease(float(ex.get("condition_decrease", 0.0))),
            ResourceID(int(ex.get("resource_id", 0))),
            Bitfield(int(ex.get("slots", 0))),
            [(Byte(int(a)), Int(int(b))) for a, b in ex.get("ratings", [])])
    if it == P.IT_TOOL:
        return P.placeToolItemMsg, common + (
            Charges(int(ex.get("charges", 1))), Cooldown(int(ex.get("cooldown", 0))),
            Cooldown(int(ex.get("cooldown_left", 0))), [])
    if it == P.IT_BAG:
        return P.placeBagItemMsg, common + (Byte(int(ex.get("slots", 8))),)
    if it == P.IT_PLAN:
        return P.placePlanItemMsg, common + (
            ObjectID(int(ex.get("target", 0))), Short(int(ex.get("time", 0))),
            Byte(int(ex.get("status", 0))), Byte(int(ex.get("crew", 1))))
    if it == P.IT_CHEQUE:
        return P.placeChequeItemMsg, common
    if it == P.IT_TICKET:
        return P.placeTicketItemMsg, common
    return P.placeValuableItemMsg, common


def place_args(row: Mapping, bag: int, slot: int, serial: int = 0) -> Tuple[Any, tuple]:
    msg, fields = place_msg(row)
    return msg, (Serial(serial), BagID(bag), SlotID(slot)) + fields


def none_args(bag: int, slot: int, serial: int = 0) -> tuple:
    return (Serial(serial), BagID(bag), SlotID(slot))
