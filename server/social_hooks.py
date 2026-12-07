"""Wire the social / PvP / progression modules into the game server.

``install()`` is called once from ``game_server.start()`` (and from tests).
It

* registers the protocol handlers owned by :mod:`server.social` and
  :mod:`server.agreements` (later registration replaces the stubs);
* wraps a few shared handlers *without editing them* to observe events:
  login / logout / portal (sector entry) / quest completion / loot / buy /
  moveItem (agreement bags) / chooseCash & chooseMinigame (agreements first);
* chains the minigame result hooks (progression + duels);
* adds the ``/gang``, ``/progress`` and ``/newspaper`` chat commands.

Handlers owned here (client -> server):
  invitePlayerToGroupMsg leaveGroupMsg kickPlayerFromGroupMsg groupChatMsg
  createGangMsg invitePlayerToGangMsg leaveGangMsg kickPlayerFromGangMsg gangChatMsg
  addToFriendsListMsg removeFromFriendsListMsg whisperChatMsg
  lookingForPlayersMsg whoIsLookingMsg giveStarMsg revokeStarMsg giveHeartMsg
  chooseTitleMsg initiateTradeMsg challengeMsg acceptAgreementMsg cancelAgreementMsg
  playerBusyMsg answerQueryMsg  (+ wrapped chooseCashRequestMsg chooseMinigameRequestMsg moveItemMsg)
"""

from __future__ import annotations

import logging
import time

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    String as _S, ObjectID as _O, StableID as _SID, Byte as _Byte, Int as _Int, BagID, SlotID, QuestID,
)

from server import db, minigames, progression, social, agreements
from server.handlers import GAME_HANDLERS, send_packet

_installed = False


def _reg(msg, fn) -> None:
    GAME_HANDLERS[int(msg)] = fn


def _wrap(msg, make):
    prev = GAME_HANDLERS.get(int(msg))
    GAME_HANDLERS[int(msg)] = make(prev)


async def _call(prev, session, reader, serial):
    if prev is not None:
        await prev(session, reader, serial)


def _oid(reader) -> int:
    return int(_O.fromDatagram(reader))


# ---------------------------------------------------------------------------
# Plain handlers
# ---------------------------------------------------------------------------

def _need_avatar(fn):
    async def h(session, reader, serial):
        if session.avatar_oid is None:
            return
        await fn(session, reader, serial)
    h.__name__ = fn.__name__
    return h


@_need_avatar
async def _h_invite_group(s, r, serial): await social.invite_to_group(s, serial, _oid(r))
@_need_avatar
async def _h_leave_group(s, r, serial): await social.leave_group(s, serial)
@_need_avatar
async def _h_kick_group(s, r, serial): await social.kick_from_group(s, serial, _oid(r))
@_need_avatar
async def _h_group_chat(s, r, serial): await social.group_chat(s, _S.fromDatagram(r).value, serial)
@_need_avatar
async def _h_create_gang(s, r, serial): await social.create_gang(s, serial, _S.fromDatagram(r).value)
@_need_avatar
async def _h_invite_gang(s, r, serial): await social.invite_to_gang(s, serial, _oid(r))
@_need_avatar
async def _h_leave_gang(s, r, serial): await social.leave_gang(s, serial)
@_need_avatar
async def _h_kick_gang(s, r, serial): await social.kick_from_gang(s, serial, _oid(r))
@_need_avatar
async def _h_gang_chat(s, r, serial): await social.gang_chat(s, _S.fromDatagram(r).value, serial)
@_need_avatar
async def _h_add_friend(s, r, serial): await social.add_friend(s, serial, _S.fromDatagram(r).value)
@_need_avatar
async def _h_remove_friend(s, r, serial): await social.remove_friend(s, serial, _oid(r))


@_need_avatar
async def _h_whisper(s, r, serial):
    oid = _oid(r)
    name = _S.fromDatagram(r).value
    text = _S.fromDatagram(r).value
    await social.whisper(s, serial, oid, name, text)


@_need_avatar
async def _h_lfp(s, r, serial):
    cat = int(_Byte.fromDatagram(r)); sid = int(_SID.fromDatagram(r)); cmt = _S.fromDatagram(r).value
    await social.looking_for_players(s, serial, cat, sid, cmt)


@_need_avatar
async def _h_who_looking(s, r, serial): await social.who_is_looking(s, serial, int(_Byte.fromDatagram(r)))
@_need_avatar
async def _h_give_star(s, r, serial): await social.give_star(s, serial, _oid(r))
@_need_avatar
async def _h_revoke_star(s, r, serial): await social.revoke_star(s, serial, _oid(r))
@_need_avatar
async def _h_give_heart(s, r, serial): await social.give_heart(s, serial, _oid(r))
@_need_avatar
async def _h_choose_title(s, r, serial): await social.choose_title(s, int(_SID.fromDatagram(r)))
@_need_avatar
async def _h_trade(s, r, serial): await agreements.initiate(s, serial, _oid(r), "trade")
@_need_avatar
async def _h_challenge(s, r, serial): await agreements.initiate(s, serial, _oid(r), "duel")
@_need_avatar
async def _h_accept(s, r, serial): await agreements.accept(s)
@_need_avatar
async def _h_cancel(s, r, serial): await agreements.cancel(s)
@_need_avatar
async def _h_busy(s, r, serial): await agreements.busy(s)
@_need_avatar
async def _h_answer_query(s, r, serial): await social.on_answer_query(s, int(_Int.fromDatagram(r)))


# ---------------------------------------------------------------------------
# Wrappers around shared handlers
# ---------------------------------------------------------------------------

def _wrap_choose_cash(prev):
    async def h(session, reader, serial):
        pos = reader._pos
        cents = int(_Int.fromDatagram(reader))
        if session.avatar_oid is not None and await agreements.choose_cash(session, serial, cents):
            return
        reader._pos = pos
        await _call(prev, session, reader, serial)
    return h


def _wrap_choose_minigame(prev):
    async def h(session, reader, serial):
        pos = reader._pos
        mg = int(_Byte.fromDatagram(reader))
        if session.avatar_oid is not None and await agreements.choose_minigame(session, serial, mg):
            return
        reader._pos = pos
        await _call(prev, session, reader, serial)
    return h


def _wrap_move_item(prev):
    async def h(session, reader, serial):
        pos = reader._pos
        src_bag = int(BagID.fromDatagram(reader)); src_slot = int(SlotID.fromDatagram(reader))
        _Byte.fromDatagram(reader)
        dst_bag = int(BagID.fromDatagram(reader)); dst_slot = int(SlotID.fromDatagram(reader))
        if session.avatar_oid is not None and agreements.is_agreement_move(src_bag, dst_bag):
            await agreements.move_item(session, serial, src_bag, src_slot, dst_bag, dst_slot)
            return
        reader._pos = pos
        await _call(prev, session, reader, serial)
    return h


def _wrap_login(prev):
    async def h(session, reader, serial):
        await _call(prev, session, reader, serial)
        if session.avatar_oid is None:
            return
        try:
            n = agreements.restore_stranded_items(session.avatar_oid)
            if n:
                logging.info("[social] restored %d stranded trade/duel items for oid=%d", n, session.avatar_oid)
            await social.on_login(session)
            await progression.send_login_state(session)
            await progression.on_event(session, "sector_entered", sector_id=session.sector_id)
            from server import newspaper
            await newspaper.on_login(session)
        except Exception:
            logging.exception("[social] post-login hooks failed")
    return h


async def on_disconnect(session) -> None:
    """Logout / dropped connection: release agreements, invites, crew, LFP."""
    if session.avatar_oid is None or session.extra.get("_social_left"):
        return
    session.extra["_social_left"] = True
    for fn in (agreements.on_logout, social.on_logout):
        try:
            await fn(session)
        except Exception:
            logging.exception("[social] %s failed", fn.__name__)


def _wrap_logout(prev):
    async def h(session, reader, serial):
        await on_disconnect(session)
        await _call(prev, session, reader, serial)
    return h


def _wrap_portal(prev):
    async def h(session, reader, serial):
        before = session.sector_id
        ag = agreements.agreement_of(session.avatar_oid)
        if ag is not None and ag.state == "open":
            await agreements.cancel(session)
        await _call(prev, session, reader, serial)
        if session.avatar_oid is not None and session.sector_id != before:
            await progression.on_event(session, "sector_entered", sector_id=session.sector_id)
    return h


def _wrap_quest_complete(prev):
    async def h(session, reader, serial):
        pos = reader._pos
        qid = int(QuestID.fromDatagram(reader))
        reader._pos = pos
        gs = social._gs()
        ready = False
        cash0 = 0
        if session.avatar_oid is not None:
            try:
                ready = gs._quest_state_map(session.avatar_oid).get(qid) == P.QS_ReadyForCompletion
                cash0 = db.adjust_cash(session.avatar_oid, 0)
            except Exception:
                ready = False
        await _call(prev, session, reader, serial)
        if ready and session.avatar_oid is not None:
            after = gs._quest_state_map(session.avatar_oid).get(qid)
            if after != P.QS_ReadyForCompletion or db.adjust_cash(session.avatar_oid, 0) != cash0:
                await progression.on_event(session, "quest_completed", quest_id=qid)
    return h


def _wrap_loot(prev):
    async def h(session, reader, serial):
        loot = session.extra.get("loot") or {}
        coid = loot.get("oid")
        was = coid is not None and session.avatar_oid is not None and db.has_looted(session.avatar_oid, coid)
        await _call(prev, session, reader, serial)
        if coid is not None and not was and session.avatar_oid is not None and db.has_looted(session.avatar_oid, coid):
            await progression.on_event(session, "loot", object_oid=coid)
    return h


def _wrap_buy(prev):
    async def h(session, reader, serial):
        cash0 = db.adjust_cash(session.avatar_oid, 0) if session.avatar_oid is not None else 0
        await _call(prev, session, reader, serial)
        if session.avatar_oid is not None:
            cash1 = db.adjust_cash(session.avatar_oid, 0)
            if cash1 < cash0:
                await progression.on_event(session, "purchase", price=cash0 - cash1)
    return h


# ---------------------------------------------------------------------------
# Minigame hooks
# ---------------------------------------------------------------------------

def _progress_result_hook(g, result: int, fields: dict) -> int:
    if getattr(g, "duel", None) is None:
        s = progression.mg_score(g.avatar_oid, g.game_type)
        fields["best_time"] = s["best_time"]
        fields["best_level"] = s["highest_level"]
    return result


async def _progress_finished_hook(send_packet_fn, session, g, result: int) -> None:
    await progression.on_event(session, "minigame_finished", mg_type=g.game_type, result=result,
                               score=g.score, delta_skill=int(getattr(g, "delta_skill", 0)),
                               elapsed=int(time.time() - g.started_at), level=g.tuning.skill,
                               duel=getattr(g, "duel", None) is not None)


# ---------------------------------------------------------------------------
# Chat commands
# ---------------------------------------------------------------------------

async def _cmd_gang(session, args):
    if not args:
        await social.open_gang_creation(session)
        return
    sub, rest = args[0].lower(), " ".join(args[1:])
    if sub == "create" and rest:
        await social.create_gang(session, 0, rest)
    elif sub in ("promote", "demote") and rest:
        await social.system_chat(session, await social.set_gang_role(session, rest, 1 if sub == "promote" else -1))
    elif sub == "leave":
        await social.leave_gang(session, 0)
    elif sub == "info":
        g = social.gang_row(session.avatar_oid)
        if g is None:
            await social.system_chat(session, "You are not in a gang.")
        else:
            names = ", ".join(f"{social.name_of(o)}({['initiate', 'member', 'officer', 'leader'][r]})"
                              for o, r in social.gang_roster(int(g["gang_id"])))
            await social.system_chat(session, f"Gang '{g['name']}': {names}")
    else:
        await social.system_chat(session, "/gang | /gang create <name> | /gang promote|demote <player> | /gang info | /gang leave")


async def _cmd_progress(session, args):
    oid = session.avatar_oid
    av = db.get_avatar(oid)
    reps = ", ".join(f"{f}:{r}({p})" for f, r, p in progression.reputation_list(oid))
    ach = sum(1 for r in db.achievements_of(oid) if r["completed"])
    await social.system_chat(session,
        f"Level {av['skill_level']} ({av['skill_points']}/{progression.xp_for_level(int(av['skill_level']))} xp); "
        f"duels {progression.counter(oid, 'duels_won')}/{progression.counter(oid, 'duels_total')}; "
        f"stars {progression.stars_received(oid)}; hearts recv {av['popularity_pts']}; "
        f"leadership {av['leadership_pts']}; rep {reps}; achievements {ach}; "
        f"districts {len(progression.visited_hubs(oid))}/12")


async def _cmd_newspaper(session, args):
    from server import newspaper
    await newspaper.publish(force=True)
    await social.system_chat(session, "[server] newspaper re-published")


# ---------------------------------------------------------------------------

def install() -> None:
    global _installed
    if _installed:
        return
    _installed = True
    progression.init()
    for msg, fn in (
        (P.invitePlayerToGroupMsg, _h_invite_group), (P.leaveGroupMsg, _h_leave_group),
        (P.kickPlayerFromGroupMsg, _h_kick_group), (P.groupChatMsg, _h_group_chat),
        (P.createGangMsg, _h_create_gang), (P.invitePlayerToGangMsg, _h_invite_gang),
        (P.leaveGangMsg, _h_leave_gang), (P.kickPlayerFromGangMsg, _h_kick_gang),
        (P.gangChatMsg, _h_gang_chat), (P.addToFriendsListMsg, _h_add_friend),
        (P.removeFromFriendsListMsg, _h_remove_friend), (P.whisperChatMsg, _h_whisper),
        (P.lookingForPlayersMsg, _h_lfp), (P.whoIsLookingMsg, _h_who_looking),
        (P.giveStarMsg, _h_give_star), (P.revokeStarMsg, _h_revoke_star), (P.giveHeartMsg, _h_give_heart),
        (P.chooseTitleMsg, _h_choose_title), (P.initiateTradeMsg, _h_trade), (P.challengeMsg, _h_challenge),
        (P.acceptAgreementMsg, _h_accept), (P.cancelAgreementMsg, _h_cancel), (P.playerBusyMsg, _h_busy),
        (P.answerQueryMsg, _h_answer_query),
    ):
        _reg(msg, fn)
    _wrap(P.chooseCashRequestMsg, _wrap_choose_cash)
    _wrap(P.chooseMinigameRequestMsg, _wrap_choose_minigame)
    _wrap(P.moveItemMsg, _wrap_move_item)
    _wrap(P.leaseLoginMsg, _wrap_login)
    _wrap(P.logoutMsg, _wrap_logout)
    _wrap(P.activatePortalMsg, _wrap_portal)
    _wrap(P.questCompletionMsg, _wrap_quest_complete)
    _wrap(P.takeLootMsg, _wrap_loot)
    _wrap(P.closeLootWindowMsg, _wrap_loot)
    _wrap(P.buyItemMsg, _wrap_buy)
    if _progress_result_hook not in minigames.result_hooks:
        minigames.result_hooks.append(_progress_result_hook)
    if _progress_finished_hook not in minigames.finished_hooks:
        minigames.finished_hooks.append(_progress_finished_hook)
    agreements.install_minigame_hooks()
    gs = social._gs()
    gs.SLASH_COMMANDS.setdefault("gang", _cmd_gang)
    gs.SLASH_COMMANDS.setdefault("progress", _cmd_progress)
    gs.SLASH_COMMANDS.setdefault("newspaper", _cmd_newspaper)
    logging.info("[social] social/PvP/progression handlers installed")
