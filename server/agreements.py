"""Player-to-player agreements: trades and duels.

Client side: ``AgreementMessageHandler`` + ``TradeDialog`` / ``DuelDialog``
(both ``AgreementDialog``s).  Flow::

    A: initiateTradeMsg(B) | challengeMsg(B)          (question)
    S: A <- startTradeMsg/startDuelMsg(serial, A, B)   (answer)
       B <- startTradeMsg/startDuelMsg(0, A, B)        (opens B's dialog)
    either: moveItemMsg main bag <-> BI_OwnTradeBag / BI_OwnDuelBag
       S: mover <- exchangeBagItemsMsg (answer); other <- place*ItemMsg into
          BI_OtherTradeBag / BI_OtherDuelBag (or placeNoneItemMsg)
    either: chooseCashRequestMsg(cents)  -> ack | rejected 29; other <- chooseCashNotificationMsg
    duel:   chooseMinigameRequestMsg(t)  -> ack;  other <- chooseMinigameNotificationMsg
    either: acceptAgreementMsg            -> both <- offerReadyStateMsg(own, other)
       any change of the offer resets both ready flags.
    both ready:
       trade -> atomic swap (items + cash, one SQLite transaction),
                both <- closeTradeNotificationMsg + bag/cash updates
       duel  -> both play the chosen minigame with ``MT_Duel`` (the dialog
                closes on the minigame's info-screen message); the first
                result decides (victory, or the higher score on timeout,
                equal = draw, abort = loss); the other game is ended
                with the opposite result; winner takes both stakes; ELO,
                duellist points/rank and achievements are updated.
    either: cancelAgreementMsg -> other <- cancelAgreementNotificationMsg
    client: playerBusyMsg (could not open the dialog) -> other <- playerBusyNotificationMsg

Items offered are moved (in the DB) into the trade/duel bag while the
agreement is open, so they cannot be sold or moved twice; they are returned
on cancel/logout and at the next login after a crash.
"""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    Boolean as _B, Byte, Int, Long, String, ObjectID, StringID, Serial, BagID, SlotID, ProgressByte,
)

from server import db, itemwire, minigames, progression
from server.handlers import send_packet

R_INVALID_MOVE = 18
R_UNKNOWN_OBJECT = 9
R_INVALID_ACTION = 10
R_DUEL_SELF_BUSY = 27
R_DUEL_OTHER_BUSY = 28
R_NOT_ENOUGH_CASH = 29
R_DUEL_SELF_LOOTING = 30
R_DUEL_OTHER_LOOTING = 31
R_NOT_TRADEABLE = 37
R_NO_SPACE_TRADE = 82
R_CLIENT_IN_QUERY = 91
R_TRADE_SELF_BUSY = 109
R_TRADE_OTHER_BUSY = 110

DUEL_MINIGAMES = progression.MINIGAME_TYPES
PLAYER_BAGS = (P.BI_MainBag, P.BI_SecondaryBag, P.BI_TertiaryBag)


@dataclass
class Party:
    oid: int
    cash: int = 0
    items: Dict[int, tuple] = field(default_factory=dict)   # own bag slot -> (orig bag, orig slot)
    ready: bool = False


@dataclass
class Agreement:
    kind: str                       # "trade" | "duel"
    a: Party
    b: Party
    minigame: int = 0
    state: str = "open"             # open | playing | done
    started_at: float = field(default_factory=time.time)
    # duel resolution
    winner: Optional[int] = None
    draw: bool = False
    finished: set = field(default_factory=set)
    scores: Dict[int, dict] = field(default_factory=dict)

    @property
    def own_bag(self) -> int:
        return P.BI_OwnTradeBag if self.kind == "trade" else P.BI_OwnDuelBag

    @property
    def other_bag(self) -> int:
        return P.BI_OtherTradeBag if self.kind == "trade" else P.BI_OtherDuelBag

    @property
    def slots(self) -> int:
        return P.BL_OwnTradeBagSlotCount if self.kind == "trade" else P.BL_OwnDuelBagSlotCount

    def party(self, oid: int) -> Party:
        return self.a if self.a.oid == oid else self.b

    def other(self, oid: int) -> Party:
        return self.b if self.a.oid == oid else self.a


AGREEMENTS: Dict[int, Agreement] = {}


def agreement_of(oid: Optional[int]) -> Optional[Agreement]:
    return AGREEMENTS.get(int(oid)) if oid is not None else None


def _gs():
    from server import game_server
    return game_server


def online(oid: int):
    return _gs().ONLINE.get(int(oid))


async def _send(session, msg, *fields) -> None:
    if session is None:
        return
    try:
        await send_packet(session, msg, *fields)
    except (ConnectionError, OSError, RuntimeError):
        logging.debug("[agree] send %s failed", msg, exc_info=True)


async def _safe_send_packet(session, msg, *fields) -> None:
    await _send(session, msg, *fields)


async def _reject(session, serial: int, text_id: int, text: str = "") -> None:
    await _send(session, P.rejectedMsg, Serial(int(serial)), StringID(int(text_id)), String(text))


def _cash(oid: int) -> int:
    return db.adjust_cash(oid, 0)


async def _send_cash(oid: int) -> None:
    s = online(oid)
    if s is None:
        return
    sub = db.account_subscription(s.username or "") if s.username else 1
    await _send(s, P.accountStateMsg, Long(_cash(oid)), Byte(int(sub)), Byte(0), Byte(0))


# ---------------------------------------------------------------------------
# Opening
# ---------------------------------------------------------------------------

async def initiate(session, serial: int, target_oid: int, kind: str) -> None:
    me = session.avatar_oid
    self_busy, other_busy = ((R_TRADE_SELF_BUSY, R_TRADE_OTHER_BUSY) if kind == "trade"
                             else (R_DUEL_SELF_BUSY, R_DUEL_OTHER_BUSY))
    target = online(target_oid)
    if me is None or target_oid == me:
        return await _reject(session, serial, R_INVALID_ACTION)
    if target is None or target.sector_id != session.sector_id:
        return await _reject(session, serial, R_UNKNOWN_OBJECT)
    if agreement_of(me) is not None or minigames.get_active(me) is not None:
        return await _reject(session, serial, self_busy)
    if session.extra.get("loot"):
        return await _reject(session, serial, R_DUEL_SELF_LOOTING)
    if agreement_of(target_oid) is not None or minigames.get_active(target_oid) is not None:
        return await _reject(session, serial, other_busy)
    if target.extra.get("loot"):
        return await _reject(session, serial, R_DUEL_OTHER_LOOTING)
    if target.extra.get("query") is not None:
        return await _reject(session, serial, R_CLIENT_IN_QUERY)
    ag = Agreement(kind, Party(me), Party(target_oid))
    AGREEMENTS[me] = AGREEMENTS[target_oid] = ag
    msg = P.startTradeMsg if kind == "trade" else P.startDuelMsg
    await _send(session, msg, Serial(serial), ObjectID(me), ObjectID(target_oid))
    await _send(target, msg, Serial(0), ObjectID(me), ObjectID(target_oid))
    logging.info("[agree] %s opened %d -> %d", kind, me, target_oid)


# ---------------------------------------------------------------------------
# Offer changes
# ---------------------------------------------------------------------------

async def _send_ready(ag: Agreement) -> None:
    for p in (ag.a, ag.b):
        await _send(online(p.oid), P.offerReadyStateMsg, _B(p.ready), _B(ag.other(p.oid).ready))


async def _reset_ready(ag: Agreement) -> None:
    if ag.a.ready or ag.b.ready:
        ag.a.ready = ag.b.ready = False
        await _send_ready(ag)


def is_agreement_move(src_bag: int, dst_bag: int) -> bool:
    bags = itemwire.TRADE_BAGS + itemwire.DUEL_BAGS
    return int(src_bag) in bags or int(dst_bag) in bags


async def move_item(session, serial: int, src_bag: int, src_slot: int, dst_bag: int, dst_slot: int) -> None:
    me = session.avatar_oid
    ag = agreement_of(me)
    if ag is None or ag.state != "open":
        return await _reject(session, serial, R_INVALID_MOVE)
    p, o = ag.party(me), ag.other(me)
    other = online(o.oid)
    if dst_bag == ag.own_bag and src_bag in PLAYER_BAGS:
        row = db.item_at(me, src_bag, src_slot)
        if row is None:
            return await _reject(session, serial, R_INVALID_MOVE)
        if row["quest_relevant"] or row["is_bound"] or row["is_locked"]:
            return await _reject(session, serial, R_NOT_TRADEABLE)
        slot = dst_slot if 0 <= dst_slot < ag.slots and dst_slot not in p.items else next(
            (i for i in range(ag.slots) if i not in p.items), None)
        if slot is None:
            return await _reject(session, serial, R_INVALID_MOVE)
        db.move_item(me, src_bag, src_slot, ag.own_bag, slot)
        p.items[slot] = (src_bag, src_slot)
        await _send(session, P.exchangeBagItemsMsg, Serial(serial), BagID(src_bag), SlotID(src_slot),
                    BagID(ag.own_bag), SlotID(slot))
        msg, fields = itemwire.place_args(db.item_at(me, ag.own_bag, slot), ag.other_bag, slot)
        await _send(other, msg, *fields)
    elif src_bag == ag.own_bag and dst_bag in PLAYER_BAGS:
        if src_slot not in p.items or db.item_at(me, dst_bag, dst_slot) is not None:
            return await _reject(session, serial, R_INVALID_MOVE)
        db.move_item(me, src_bag, src_slot, dst_bag, dst_slot)
        p.items.pop(src_slot, None)
        await _send(session, P.exchangeBagItemsMsg, Serial(serial), BagID(src_bag), SlotID(src_slot),
                    BagID(dst_bag), SlotID(dst_slot))
        await _send(other, P.placeNoneItemMsg, *itemwire.none_args(ag.other_bag, src_slot))
    else:
        return await _reject(session, serial, R_INVALID_MOVE)
    await _reset_ready(ag)


async def choose_cash(session, serial: int, cents: int) -> bool:
    ag = agreement_of(session.avatar_oid)
    if ag is None or ag.state != "open":
        return False
    p = ag.party(session.avatar_oid)
    if cents < 0 or cents > _cash(p.oid):
        await _reject(session, serial, R_NOT_ENOUGH_CASH)
        return True
    p.cash = int(cents)
    await _send(session, P.acknowledgedMsg, Serial(serial))
    await _send(online(ag.other(p.oid).oid), P.chooseCashNotificationMsg, Int(p.cash))
    await _reset_ready(ag)
    return True


async def choose_minigame(session, serial: int, mg_type: int) -> bool:
    ag = agreement_of(session.avatar_oid)
    if ag is None or ag.kind != "duel" or ag.state != "open":
        return False
    if mg_type not in DUEL_MINIGAMES:
        await _reject(session, serial, R_INVALID_ACTION)
        return True
    ag.minigame = int(mg_type)
    await _send(session, P.acknowledgedMsg, Serial(serial))
    await _send(online(ag.other(session.avatar_oid).oid), P.chooseMinigameNotificationMsg, Byte(mg_type))
    await _reset_ready(ag)
    return True


async def accept(session) -> None:
    ag = agreement_of(session.avatar_oid)
    if ag is None or ag.state != "open":
        return
    ag.party(session.avatar_oid).ready = True
    await _send_ready(ag)
    if ag.a.ready and ag.b.ready:
        if ag.kind == "trade":
            await _execute_trade(ag)
        else:
            await _start_duel(ag)


# ---------------------------------------------------------------------------
# Closing / cancelling
# ---------------------------------------------------------------------------

def _return_items(ag: Agreement, p: Party) -> list:
    """Move a party's offered items back to their original (or a free) slot.
    Returns [(own_bag_slot, bag, slot)] for client updates."""
    moved = []
    for slot, (obag, oslot) in sorted(p.items.items()):
        row = db.item_at(p.oid, ag.own_bag, slot)
        if row is None:
            continue
        if db.item_at(p.oid, obag, oslot) is not None:
            free = db.first_empty_slot(p.oid, P.BI_MainBag, itemwire.MAIN_BAG_SLOTS)
            obag, oslot = (P.BI_MainBag, free) if free is not None else (obag, oslot)
        db.move_item(p.oid, ag.own_bag, slot, obag, oslot)
        moved.append((slot, obag, oslot))
    p.items.clear()
    return moved


async def _close(ag: Agreement, notify_msg=None, initiator: Optional[int] = None) -> None:
    """Release an open agreement, returning offered items."""
    ag.state = "done"
    for p in (ag.a, ag.b):
        AGREEMENTS.pop(p.oid, None)
    for p in (ag.a, ag.b):
        moved = _return_items(ag, p)
        s, os_ = online(p.oid), online(ag.other(p.oid).oid)
        for slot, bag, bslot in moved:
            await _send(s, P.placeNoneItemMsg, *itemwire.none_args(ag.own_bag, slot))
            msg, fields = itemwire.place_args(db.item_at(p.oid, bag, bslot), bag, bslot)
            await _send(s, msg, *fields)
            await _send(os_, P.placeNoneItemMsg, *itemwire.none_args(ag.other_bag, slot))
    if notify_msg is not None:
        for p in (ag.a, ag.b):
            if p.oid != initiator:
                await _send(online(p.oid), notify_msg)


async def cancel(session) -> None:
    ag = agreement_of(session.avatar_oid)
    if ag is None or ag.state != "open":
        return
    await _close(ag, P.cancelAgreementNotificationMsg, initiator=session.avatar_oid)


async def busy(session) -> None:
    """Client could not open the dialog (another dialog is up)."""
    ag = agreement_of(session.avatar_oid)
    if ag is None or ag.state != "open":
        return
    await _close(ag, P.playerBusyNotificationMsg, initiator=session.avatar_oid)


# ---------------------------------------------------------------------------
# Trade
# ---------------------------------------------------------------------------

async def _execute_trade(ag: Agreement) -> None:
    a, b = ag.a, ag.b
    for p in (a, b):
        if p.cash > _cash(p.oid):
            p.cash = 0
            await _reject(online(p.oid), 0, R_NOT_ENOUGH_CASH)
            await _reset_ready(ag)
            return
    # free main-bag slots for incoming items
    plan: Dict[int, list] = {}
    for recv, give in ((a, b), (b, a)):
        used = {int(r["slot_id"]) for r in db.conn().execute(
            "SELECT slot_id FROM items WHERE owner_oid=? AND bag_id=?", (recv.oid, P.BI_MainBag)).fetchall()}
        free = [i for i in range(itemwire.MAIN_BAG_SLOTS) if i not in used]
        if len(free) < len(give.items):
            await _reject(online(recv.oid), 0, R_NO_SPACE_TRADE)
            await _reset_ready(ag)
            return
        plan[recv.oid] = list(zip(sorted(give.items), free))
    c = db.conn()
    placed: Dict[int, list] = {a.oid: [], b.oid: []}
    try:
        c.execute("BEGIN IMMEDIATE")
        for recv, give in ((a, b), (b, a)):
            for slot, dst in plan[recv.oid]:
                row = c.execute("SELECT item_id FROM items WHERE owner_oid=? AND bag_id=? AND slot_id=?",
                                (give.oid, ag.own_bag, slot)).fetchone()
                if row is None:
                    raise RuntimeError(f"offered item vanished ({give.oid} slot {slot})")
                c.execute("UPDATE items SET owner_oid=?, bag_id=?, slot_id=?, is_new=1 WHERE item_id=?",
                          (recv.oid, P.BI_MainBag, dst, int(row["item_id"])))
                placed[recv.oid].append(dst)
        for p, o in ((a, b), (b, a)):
            delta = o.cash - p.cash
            if delta:
                c.execute("UPDATE avatars SET cash = cash + ? WHERE object_id=?", (delta, p.oid))
        bad = c.execute("SELECT 1 FROM avatars WHERE object_id IN (?, ?) AND cash < 0", (a.oid, b.oid)).fetchone()
        if bad is not None:
            raise RuntimeError("negative cash")
        c.execute("COMMIT")
    except Exception:
        logging.exception("[agree] trade %d<->%d failed; rolled back", a.oid, b.oid)
        c.execute("ROLLBACK")
        await _close(ag, P.cancelAgreementNotificationMsg)
        await _send(online(a.oid), P.cancelAgreementNotificationMsg)
        return
    ag.state = "done"
    for p in (a, b):
        AGREEMENTS.pop(p.oid, None)
    logging.info("[agree] trade done %d(%d items, %dc) <-> %d(%d items, %dc)",
                 a.oid, len(a.items), a.cash, b.oid, len(b.items), b.cash)
    for p, o in ((a, b), (b, a)):
        s = online(p.oid)
        await _send(s, P.closeTradeNotificationMsg)
        for slot in p.items:
            await _send(s, P.placeNoneItemMsg, *itemwire.none_args(ag.own_bag, slot))
        for slot in o.items:
            await _send(s, P.placeNoneItemMsg, *itemwire.none_args(ag.other_bag, slot))
        for dst in placed[p.oid]:
            msg, fields = itemwire.place_args(db.item_at(p.oid, P.BI_MainBag, dst), P.BI_MainBag, dst)
            await _send(s, msg, *fields)
        if placed[p.oid]:
            await _send(s, P.receivedNewItemsMsg, [(BagID(P.BI_MainBag), SlotID(d)) for d in placed[p.oid]])
        await _send_cash(p.oid)
    a.items.clear(); b.items.clear()
    from server import social
    for p, o in ((a, b), (b, a)):
        await progression.on_event(p.oid, "trade_completed", partner_oid=o.oid)
        await social._objective_event(online(p.oid), "trade_completed", o.oid)


# ---------------------------------------------------------------------------
# Duel
# ---------------------------------------------------------------------------

async def _start_duel(ag: Agreement) -> None:
    for p in (ag.a, ag.b):
        if p.cash > _cash(p.oid):
            p.cash = 0
            await _reject(online(p.oid), 0, R_NOT_ENOUGH_CASH)
            await _reset_ready(ag)
            return
        if minigames.get_active(p.oid) is not None or online(p.oid) is None:
            await _close(ag, P.cancelAgreementNotificationMsg)
            return
    if not ag.minigame:
        ag.minigame = random.choice(DUEL_MINIGAMES)
    # stakes go into the pot
    for p in (ag.a, ag.b):
        if p.cash:
            db.adjust_cash(p.oid, -p.cash)
            await _send_cash(p.oid)
    ag.state = "playing"
    skill = max(1, min(int(db.get_avatar(ag.a.oid)["skill_level"]), int(db.get_avatar(ag.b.oid)["skill_level"])))
    for p in (ag.a, ag.b):
        s = online(p.oid)
        s.extra["mg_match_type"] = P.MT_Duel
        try:
            g = await minigames.start(send_packet, s, ag.minigame)
        finally:
            s.extra.pop("mg_match_type", None)
        if g is None:
            logging.warning("[agree] duel minigame failed to start for %d", p.oid)
            continue
        g.duel = ag
    logging.info("[agree] duel %d vs %d started: minigame %d skill %d stakes %d/%d",
                 ag.a.oid, ag.b.oid, ag.minigame, skill, ag.a.cash, ag.b.cash)


def _duel_result_hook(g, result: int, fields: dict) -> int:
    """minigames.result_hooks entry: decide the duel when the first game ends
    and shape both players' miniGameResultMsg."""
    ag: Optional[Agreement] = getattr(g, "duel", None)
    if ag is None:
        return result
    me = g.avatar_oid
    opp = ag.other(me).oid
    if ag.winner is None and not ag.draw:
        og = minigames.get_active(opp)
        if result == P.GR_Victory:
            ag.winner = me
        elif result == P.GR_Cancel:
            ag.winner = opp
        elif og is None:            # opponent's game already gone (disconnect)
            ag.winner = me
        elif g.score > og.score:
            ag.winner = me
        elif g.score < og.score:
            ag.winner = opp
        else:
            ag.draw = True
        loser = None if ag.draw else (opp if ag.winner == me else me)
        e_w = progression.mg_score(ag.winner if not ag.draw else me, ag.minigame)["elo"]
        e_l = progression.mg_score(loser if not ag.draw else opp, ag.minigame)["elo"]
        d = progression.elo_delta(e_w, e_l, draw=ag.draw)
        if ag.draw:
            ag.scores = {me: {"delta": d}, opp: {"delta": -d}}
        else:
            ag.scores = {ag.winner: {"delta": d}, loser: {"delta": -d}}
    if ag.draw:
        out = result if result == P.GR_Cancel else P.GR_Draw
    elif ag.winner == me:
        out = P.GR_Victory
    else:
        out = result if result == P.GR_Cancel else P.GR_Defeat
    won = (not ag.draw) and ag.winner == me
    delta = int(ag.scores.get(me, {}).get("delta", 0))
    s = progression.record_minigame(me, ag.minigame, won, int(time.time() - g.started_at), g.tuning.skill,
                                    elo_change=delta)
    wins = progression.counter(me, "duels_won") + (1 if won else 0)
    rank_before = progression.rank_for("duellist", wins - (1 if won else 0))
    fields.update(elo=s["elo"], delta_elo=delta, duel_rank=progression.rank_for("duellist", wins),
                  new_rank=progression.rank_for("duellist", wins) > rank_before)
    og = minigames.get_active(opp)
    fields["opponent_time"] = int(time.time() - og.started_at) if og is not None else 0
    ag.finished.add(me)
    return out


async def _duel_finished_hook(send_packet_fn, session, g, result: int) -> None:
    ag: Optional[Agreement] = getattr(g, "duel", None)
    if ag is None:
        return
    opp = ag.other(g.avatar_oid).oid
    og = minigames.get_active(opp)
    if og is not None and opp not in ag.finished:
        os_ = online(opp)
        if os_ is not None:
            await minigames.finish(_safe_send_packet, os_, P.GR_Defeat)
        else:
            minigames.ACTIVE_GAMES.pop(opp, None)
            ag.finished.add(opp)
    if ag.finished >= {ag.a.oid, ag.b.oid} and ag.state == "playing":
        await _settle_duel(ag)


async def _settle_duel(ag: Agreement) -> None:
    ag.state = "done"
    for p in (ag.a, ag.b):
        AGREEMENTS.pop(p.oid, None)
    pot = ag.a.cash + ag.b.cash
    if ag.draw or ag.winner is None:
        for p in (ag.a, ag.b):
            if p.cash:
                db.adjust_cash(p.oid, p.cash)
        await _close_items_back(ag)
    else:
        win, lose = ag.party(ag.winner), ag.other(ag.winner)
        if pot:
            db.adjust_cash(win.oid, pot)
        # loser's staked item goes to the winner, winner keeps his own
        for slot in list(lose.items):
            row = db.item_at(lose.oid, ag.own_bag, slot)
            free = db.first_empty_slot(win.oid, P.BI_MainBag, itemwire.MAIN_BAG_SLOTS)
            if row is None:
                continue
            if free is None:
                continue        # winner's bags full: item stays with the loser (returned below)
            db.conn().execute("UPDATE items SET owner_oid=?, bag_id=?, slot_id=?, is_new=1 WHERE item_id=?",
                              (win.oid, P.BI_MainBag, free, int(row["item_id"])))
            lose.items.pop(slot)
            s = online(win.oid)
            msg, fields = itemwire.place_args(db.item_at(win.oid, P.BI_MainBag, free), P.BI_MainBag, free)
            await _send(s, P.placeNoneItemMsg, *itemwire.none_args(ag.other_bag, slot))
            await _send(s, msg, *fields)
            await _send(online(lose.oid), P.placeNoneItemMsg, *itemwire.none_args(ag.own_bag, slot))
        await _close_items_back(ag)
    for p in (ag.a, ag.b):
        await _send_cash(p.oid)
    of = {p.oid: int((db.get_avatar(ag.other(p.oid).oid) or {"faction": 0})["faction"]) for p in (ag.a, ag.b)}
    from server import social
    for p in (ag.a, ag.b):
        won = (not ag.draw) and ag.winner == p.oid
        await progression.on_event(p.oid, "duel_finished", won=won, draw=ag.draw,
                                   opponent_faction=of[p.oid], mg_type=ag.minigame)
        if won:
            await social._objective_event(online(p.oid), "duel_won", ag.other(p.oid).oid)
        await progression.refresh_stats_everywhere(p.oid)
    logging.info("[agree] duel settled %d vs %d: winner=%s draw=%s pot=%d",
                 ag.a.oid, ag.b.oid, ag.winner, ag.draw, pot)


async def _close_items_back(ag: Agreement) -> None:
    for p in (ag.a, ag.b):
        moved = _return_items(ag, p)
        s, os_ = online(p.oid), online(ag.other(p.oid).oid)
        for slot, bag, bslot in moved:
            await _send(s, P.placeNoneItemMsg, *itemwire.none_args(ag.own_bag, slot))
            msg, fields = itemwire.place_args(db.item_at(p.oid, bag, bslot), bag, bslot)
            await _send(s, msg, *fields)
            await _send(os_, P.placeNoneItemMsg, *itemwire.none_args(ag.other_bag, slot))


async def _duel_stage_hook(send_packet_fn, session, g) -> None:
    ag: Optional[Agreement] = getattr(g, "duel", None)
    if ag is None:
        return
    total = max(1, int(getattr(g.tuning, "num_stages", 3) or 3))
    if g.game_type == P.MC_CodeCracker:
        total = max(1, int(g.tuning.num_digits))
    await _send(online(ag.other(g.avatar_oid).oid), P.miniGameOpponentProgressMsg, ProgressByte(g.stage, total))


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

async def on_logout(session) -> None:
    me = session.avatar_oid
    ag = agreement_of(me)
    if ag is None:
        return
    if ag.state == "open":
        await _close(ag, P.cancelAgreementNotificationMsg, initiator=me)
    elif ag.state == "playing" and minigames.get_active(me) is not None:
        await minigames.finish(_safe_send_packet, session, P.GR_Cancel)


def restore_stranded_items(oid: int) -> int:
    """Crash recovery: items left in trade/duel bags go back to the main bag."""
    n = 0
    for row in db.items_for(oid):
        if int(row["bag_id"]) in itemwire.TRADE_BAGS + itemwire.DUEL_BAGS:
            free = db.first_empty_slot(oid, P.BI_MainBag, itemwire.MAIN_BAG_SLOTS)
            if free is None:
                break
            db.conn().execute("UPDATE items SET bag_id=?, slot_id=? WHERE item_id=?",
                              (P.BI_MainBag, free, int(row["item_id"])))
            n += 1
    return n


def install_minigame_hooks() -> None:
    if _duel_result_hook not in minigames.result_hooks:
        minigames.result_hooks.append(_duel_result_hook)
    if _duel_finished_hook not in minigames.finished_hooks:
        minigames.finished_hooks.append(_duel_finished_hook)
    if _duel_stage_hook not in minigames.stage_hooks:
        minigames.stage_hooks.append(_duel_stage_hook)
