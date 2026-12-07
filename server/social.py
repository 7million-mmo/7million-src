"""Social systems: crews (groups), gangs, friends, whispers, looking-for-players,
stars / hearts and titles.

Wire behaviour follows the client handlers:

* crews — ``TeamMessageHandler`` / ``PlayerGroupMessageHandler``: the invite
  is a *question*; the invitee gets a ``queryUserMsg`` (script texts
  1001/1002, answers 1003 "Yes" / 1004 "No") and replies ``answerQueryMsg``;
  only then does the inviter get its answer (``groupDescriptionMsg`` or
  ``rejectedMsg`` 72).  Members are sent leader-first; the client derives
  leader / join / leave chat lines from the delta.  Crews live in memory
  (like the original shard) and dissolve when the last-but-one member leaves.
* gangs — same pattern (``gangDescriptionMsg``, query texts 43100/43101), persisted in
  ``gangs`` / ``gang_members`` (``role``: 0 initiate, 1 member, 2 officer,
  3 leader; ``gangs.leader_oid`` is authoritative for the leader).
* stars — coolness; ``gotStarStatus`` in the viewer's copy of the target's
  statistics drives the give/revoke button.
* hearts — ``heartsAvailableMsg`` (3 per day, refilled on level-up); a given
  heart becomes an ``IT_HEART`` item in the receiver's main bag and +1
  popularity.

All rejections use the canonical ``eng_script.csv`` ids so the client prints
the original sentences.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    Boolean as _B, Byte, Int, String, ObjectID, StableID, StringID, Serial, BagID, SlotID,
)

from server import db, progression, itemwire
from server.handlers import send_packet

# --- script text ids (data/texts/eng_script.csv) -----------------------------
R_NOT_GROUP_LEADER = 4
R_ALREADY_INVITED = 5
R_ALREADY_IN_OTHER_GROUP = 6
R_NOT_MEMBER_OF_GROUP = 7
R_GROUP_FULL = 8
R_UNKNOWN_OBJECT = 9
R_INVALID_ACTION = 10
R_CANT_INVITE_SELF = 33
R_STAR_ALREADY = 38
R_STAR_SELF = 39
R_REVOKE_SELF = 41
R_REVOKE_NOT_GIVEN = 42
R_HEART_SELF = 44
R_HEART_NO_SPACE = 45
R_INVITEE_DECLINED = 72
R_NO_HEARTS = 73
R_NOT_MEMBER_OF_YOUR_GROUP = 79
R_CLIENT_IN_QUERY = 91
R_FRIEND_SELF = 130
R_FRIEND_UNKNOWN = 131
R_FRIEND_ALREADY = 132
R_FRIEND_NOT_IN_LIST = 133
R_FRIENDS_FULL = 134
R_INVALID_LFP = 139
R_INVALID_WHO = 140
R_CHAT_OFFLINE = 200
T_GROUP_TITLE, T_GROUP_TEXT, A_YES, A_NO = 1001, 1002, 1003, 1004
R_NAME_IN_USE = 75
R_ILLEGAL_NAME = 76
# Gang query texts are new script rows 43100/43101 (sent as StableID/Int in
# queryUserMsg).  rejectedMsg carries a *Short* StringID, so ids >= 32768
# cannot be used there: gang rejections reuse the closest canonical texts.
T_GANG_TITLE = 43100
T_GANG_TEXT = 43101
R_ALREADY_IN_GANG = R_INVALID_ACTION              # (create while already in a gang)
R_GANG_NAME_TAKEN = R_NAME_IN_USE                # "This name is already in use."
R_GANG_NAME_INVALID = R_ILLEGAL_NAME             # "This name is invalid. Please try another name."
R_NOT_GANG_OFFICER = R_NOT_GROUP_LEADER          # "You are not the leader of this crew!"
R_TARGET_IN_GANG = R_ALREADY_IN_OTHER_GROUP
R_NOT_IN_GANG = R_NOT_MEMBER_OF_GROUP            # "You are not a member of a crew."
R_CANNOT_KICK_LEADER = R_INVALID_ACTION          # "This action cannot be applied to this object."

GROUP_MAX = 4
FRIENDS_MAX = 50
QUERY_TIMEOUT_S = 60.0
GANG_INITIATE, GANG_MEMBER, GANG_OFFICER, GANG_LEADER = 0, 1, 2, 3

# heart item stable ids (eng_item.csv "[H] <Gender>_<Faction>")
_HEART_SID = {(2, P.FT_CURAM): 2163, (1, P.FT_CURAM): 2197, (1, P.FT_LAWFORD): 2198,
              (2, P.FT_LAWFORD): 2199, (2, P.FT_STIMATO): 2201, (1, P.FT_STIMATO): 2202}
_HEART_ANY_SID = {P.FT_CURAM: 2194, P.FT_LAWFORD: 2200, P.FT_STIMATO: 2203}


def _gs():
    from server import game_server
    return game_server


def online(oid: Optional[int]):
    return None if oid is None else _gs().ONLINE.get(int(oid))


async def send(session, msg, *fields) -> None:
    if session is None:
        return
    try:
        await send_packet(session, msg, *fields)
    except (ConnectionError, OSError, RuntimeError):
        logging.debug("[social] send %s to %s failed", msg, getattr(session, "avatar_oid", None), exc_info=True)


async def reject(session, serial: int, text_id: int, text: str = "") -> None:
    await send(session, P.rejectedMsg, Serial(int(serial)), StringID(int(text_id)), String(text or ""))


async def system_chat(session, text: str) -> None:
    if session is not None and session.avatar_oid is not None:
        await send(session, P.chatNotificationMsg, ObjectID(session.avatar_oid), Byte(0), String(text))


def name_of(oid: int) -> str:
    av = db.get_avatar(int(oid))
    return str(av["name"]) if av is not None else ""


async def _objective_event(session, name: str, target: int = 0) -> None:
    """Forward social events to the quest objective system when present."""
    try:
        from server import objectives
        fn = getattr(objectives, "on_event", None)
        if fn is not None and session is not None:
            await fn(session, name, target=int(target))
    except Exception:
        logging.debug("[social] objectives.on_event(%s) failed", name, exc_info=True)


# ---------------------------------------------------------------------------
# User queries (queryUserMsg / answerQueryMsg)
# ---------------------------------------------------------------------------

@dataclass
class PendingQuery:
    kind: str                 # "group" | "gang"
    inviter: int
    serial: int               # inviter's question serial
    answers: tuple
    task: Optional[asyncio.Task] = None


def pending_query(session) -> Optional[PendingQuery]:
    return session.extra.get("query") if session is not None else None


async def _ask(target_session, q: PendingQuery, title: int, text: int) -> None:
    target_session.extra["query"] = q
    await send(target_session, P.queryUserMsg, ObjectID(q.inviter), Int(0), StableID(title), StableID(text),
               [(Int(a),) for a in q.answers], String(name_of(q.inviter)))

    async def _timeout() -> None:
        await asyncio.sleep(QUERY_TIMEOUT_S)
        if target_session.extra.get("query") is q:
            await send(target_session, P.closeQueryUserDialogMsg)
            await on_answer_query(target_session, A_NO)
    try:
        q.task = asyncio.get_running_loop().create_task(_timeout())
    except RuntimeError:
        q.task = None


async def on_answer_query(session, answer: int) -> None:
    q: Optional[PendingQuery] = session.extra.pop("query", None)
    if q is None:
        return
    if q.task is not None and q.task is not asyncio.current_task():
        q.task.cancel()
    inviter = online(q.inviter)
    if int(answer) != A_YES:
        await reject(inviter, q.serial, R_INVITEE_DECLINED, name_of(session.avatar_oid))
        return
    if inviter is None:
        return
    if q.kind == "group":
        await _group_accept(inviter, session, q.serial)
    elif q.kind == "gang":
        await _gang_accept(inviter, session, q.serial)


# ---------------------------------------------------------------------------
# Crews (groups)
# ---------------------------------------------------------------------------

@dataclass
class Group:
    gid: int
    members: List[int] = field(default_factory=list)   # leader first

    @property
    def leader(self) -> int:
        return self.members[0]


GROUPS: Dict[int, Group] = {}
MEMBER_GROUP: Dict[int, int] = {}
_gid = itertools.count(1)


def group_of(oid: Optional[int]) -> Optional[Group]:
    if oid is None:
        return None
    gid = MEMBER_GROUP.get(int(oid))
    return GROUPS.get(gid) if gid is not None else None


def _group_desc(grp: Optional[Group]) -> list:
    return [ObjectID(m) for m in grp.members] if grp else []


async def _group_broadcast(grp: Group, exclude: Optional[int] = None, answer_to: Optional[int] = None,
                           serial: int = 0) -> None:
    for m in list(grp.members):
        if m == exclude:
            continue
        s = online(m)
        await send(s, P.groupDescriptionMsg, Serial(serial if m == answer_to else 0), _group_desc(grp))


async def invite_to_group(session, serial: int, target_oid: int) -> None:
    me = session.avatar_oid
    if me is None:
        return
    if target_oid == me:
        return await reject(session, serial, R_CANT_INVITE_SELF)
    target = online(target_oid)
    if target is None:
        return await reject(session, serial, R_UNKNOWN_OBJECT)
    tname = name_of(target_oid)
    grp = group_of(me)
    if grp is not None:
        if grp.leader != me:
            return await reject(session, serial, R_NOT_GROUP_LEADER)
        if target_oid in grp.members:
            return await reject(session, serial, R_ALREADY_INVITED, tname)
        if len(grp.members) >= GROUP_MAX:
            return await reject(session, serial, R_GROUP_FULL)
    if group_of(target_oid) is not None:
        return await reject(session, serial, R_ALREADY_IN_OTHER_GROUP, tname)
    if pending_query(target) is not None or _busy_agreement(target):
        return await reject(session, serial, R_CLIENT_IN_QUERY, tname)
    await _ask(target, PendingQuery("group", me, serial, (A_YES, A_NO)), T_GROUP_TITLE, T_GROUP_TEXT)


async def _group_accept(inviter, invitee, serial: int) -> None:
    a, b = inviter.avatar_oid, invitee.avatar_oid
    grp = group_of(a)
    if group_of(b) is not None:
        return await reject(inviter, serial, R_ALREADY_IN_OTHER_GROUP, name_of(b))
    if grp is None:
        grp = Group(next(_gid), [a])
        GROUPS[grp.gid] = grp
        MEMBER_GROUP[a] = grp.gid
        await progression.on_event(a, "group_joined")
    elif grp.leader != a:
        return await reject(inviter, serial, R_NOT_GROUP_LEADER)
    elif len(grp.members) >= GROUP_MAX:
        return await reject(inviter, serial, R_GROUP_FULL)
    grp.members.append(b)
    MEMBER_GROUP[b] = grp.gid
    await _group_broadcast(grp, answer_to=a, serial=serial)
    await progression.on_event(b, "group_joined")
    await _objective_event(invitee, "group_joined", a)


async def _remove_from_group(oid: int, answer_session=None, serial: int = 0, kicked_by: Optional[int] = None) -> None:
    grp = group_of(oid)
    if grp is None:
        return
    grp.members.remove(oid)
    MEMBER_GROUP.pop(oid, None)
    leaver = online(oid)
    if kicked_by is None:
        await send(leaver, P.groupDescriptionMsg, Serial(serial), [])
    else:
        await send(leaver, P.groupDescriptionMsg, Serial(0), [])
    if len(grp.members) <= 1:
        for m in grp.members:
            MEMBER_GROUP.pop(m, None)
            s = online(m)
            if m == kicked_by and answer_session is not None:
                await send(s, P.groupDescriptionMsg, Serial(serial), [])
            else:
                await send(s, P.groupDescriptionMsg, Serial(0), [])
        GROUPS.pop(grp.gid, None)
        return
    await _group_broadcast(grp, answer_to=kicked_by, serial=serial)


async def leave_group(session, serial: int) -> None:
    if group_of(session.avatar_oid) is None:
        return await reject(session, serial, R_NOT_MEMBER_OF_GROUP)
    await _remove_from_group(session.avatar_oid, session, serial)


async def kick_from_group(session, serial: int, target_oid: int) -> None:
    grp = group_of(session.avatar_oid)
    if grp is None:
        return await reject(session, serial, R_NOT_MEMBER_OF_GROUP)
    if grp.leader != session.avatar_oid:
        return await reject(session, serial, R_NOT_GROUP_LEADER)
    if target_oid not in grp.members or target_oid == session.avatar_oid:
        return await reject(session, serial, R_NOT_MEMBER_OF_YOUR_GROUP)
    await _remove_from_group(target_oid, session, serial, kicked_by=session.avatar_oid)


async def group_chat(session, text: str, serial: int = 0) -> None:
    grp = group_of(session.avatar_oid)
    if grp is None:
        return await reject(session, serial, R_NOT_MEMBER_OF_GROUP)
    name = name_of(session.avatar_oid)
    db.log_chat(session.avatar_oid, name, 2, text)
    for m in grp.members:
        await send(online(m), P.groupChatNotificationMsg, ObjectID(session.avatar_oid), String(name), String(text))


# ---------------------------------------------------------------------------
# Gangs
# ---------------------------------------------------------------------------

def gang_row(oid: int):
    return db.gang_for(int(oid))


def gang_roster(gang_id: int) -> List[tuple]:
    """[(oid, role)] leader first, then officers, members, initiates."""
    g = db.conn().execute("SELECT leader_oid FROM gangs WHERE gang_id=?", (int(gang_id),)).fetchone()
    leader = int(g["leader_oid"]) if g else 0
    rows = db.conn().execute("SELECT avatar_oid, role, rowid FROM gang_members WHERE gang_id=? ORDER BY rowid",
                             (int(gang_id),)).fetchall()
    out = []
    for r in rows:
        oid = int(r["avatar_oid"])
        role = GANG_LEADER if oid == leader else min(int(r["role"]), GANG_OFFICER)
        out.append((oid, role, int(r["rowid"])))
    out.sort(key=lambda t: (-t[1], t[2]))
    return [(o, r) for o, r, _ in out]


def gang_role(oid: int) -> Optional[int]:
    g = gang_row(oid)
    if g is None:
        return None
    for o, r in gang_roster(int(g["gang_id"])):
        if o == int(oid):
            return r
    return None


async def send_gang_description(session, serial: int = 0) -> None:
    if session is None or session.avatar_oid is None:
        return
    g = gang_row(session.avatar_oid)
    if g is None:
        await send(session, P.gangDescriptionMsg, Serial(serial), String(""), [])
        return
    await send(session, P.gangDescriptionMsg, Serial(serial), String(g["name"]),
               [ObjectID(o) for o, _ in gang_roster(int(g["gang_id"]))])


async def _gang_broadcast(gang_id: int, answer_to: Optional[int] = None, serial: int = 0) -> None:
    for o, _ in gang_roster(gang_id):
        await send_gang_description(online(o), serial if o == answer_to else 0)


def _valid_gang_name(name: str) -> bool:
    n = (name or "").strip()
    return 2 <= len(n) <= 24 and all(ch.isalnum() or ch in " -_'.&" for ch in n)


async def open_gang_creation(session) -> None:
    """Pop the client's CreateGangDialog (for NPC registrars / slash command)."""
    await send(session, P.gangInitiateCreationMsg)


async def create_gang(session, serial: int, name: str) -> None:
    me = session.avatar_oid
    if gang_row(me) is not None:
        return await reject(session, serial, R_ALREADY_IN_GANG)
    if not _valid_gang_name(name):
        return await reject(session, serial, R_GANG_NAME_INVALID)
    gid = db.create_gang(name.strip(), me)
    if gid is None:
        return await reject(session, serial, R_GANG_NAME_TAKEN)
    db.conn().execute("UPDATE gang_members SET role=? WHERE gang_id=? AND avatar_oid=?", (GANG_LEADER, gid, me))
    await send(session, P.acknowledgedMsg, Serial(serial))
    await send_gang_description(session)
    await progression.on_event(me, "gang_joined")
    await _objective_event(session, "gang_created", gid)


async def invite_to_gang(session, serial: int, target_oid: int) -> None:
    me = session.avatar_oid
    g = gang_row(me)
    if g is None:
        return await reject(session, serial, R_NOT_IN_GANG)
    if (gang_role(me) or 0) < GANG_OFFICER:
        return await reject(session, serial, R_NOT_GANG_OFFICER)
    if target_oid == me:
        return await reject(session, serial, R_CANT_INVITE_SELF)
    target = online(target_oid)
    if target is None:
        return await reject(session, serial, R_UNKNOWN_OBJECT)
    if gang_row(target_oid) is not None:
        return await reject(session, serial, R_TARGET_IN_GANG, name_of(target_oid))
    if pending_query(target) is not None or _busy_agreement(target):
        return await reject(session, serial, R_CLIENT_IN_QUERY, name_of(target_oid))
    await _ask(target, PendingQuery("gang", me, serial, (A_YES, A_NO)), T_GANG_TITLE, T_GANG_TEXT)


async def _gang_accept(inviter, invitee, serial: int) -> None:
    g = gang_row(inviter.avatar_oid)
    if g is None:
        return await reject(inviter, serial, R_NOT_IN_GANG)
    if gang_row(invitee.avatar_oid) is not None:
        return await reject(inviter, serial, R_TARGET_IN_GANG, name_of(invitee.avatar_oid))
    db.gang_add(int(g["gang_id"]), invitee.avatar_oid)
    db.conn().execute("UPDATE gang_members SET role=? WHERE gang_id=? AND avatar_oid=?",
                      (GANG_MEMBER, int(g["gang_id"]), invitee.avatar_oid))
    await _gang_broadcast(int(g["gang_id"]), answer_to=inviter.avatar_oid, serial=serial)
    await progression.on_event(invitee.avatar_oid, "gang_joined")
    await _objective_event(invitee, "gang_joined", int(g["gang_id"]))


async def _gang_remove(gang_id: int, oid: int) -> None:
    db.gang_remove(gang_id, oid)
    roster = gang_roster(gang_id)
    if not roster:
        db.conn().execute("DELETE FROM gangs WHERE gang_id=?", (gang_id,))
        return
    g = db.conn().execute("SELECT leader_oid FROM gangs WHERE gang_id=?", (gang_id,)).fetchone()
    if g is not None and int(g["leader_oid"]) == oid:
        heir = roster[0][0]
        db.conn().execute("UPDATE gangs SET leader_oid=? WHERE gang_id=?", (heir, gang_id))
        db.conn().execute("UPDATE gang_members SET role=? WHERE gang_id=? AND avatar_oid=?", (GANG_LEADER, gang_id, heir))


async def leave_gang(session, serial: int) -> None:
    me = session.avatar_oid
    g = gang_row(me)
    if g is None:
        return await reject(session, serial, R_NOT_IN_GANG)
    gid = int(g["gang_id"])
    await _gang_remove(gid, me)
    await send(session, P.gangDescriptionMsg, Serial(serial), String(""), [])
    await _gang_broadcast(gid)


async def kick_from_gang(session, serial: int, target_oid: int) -> None:
    me = session.avatar_oid
    g = gang_row(me)
    if g is None:
        return await reject(session, serial, R_NOT_IN_GANG)
    gid = int(g["gang_id"])
    my_role = gang_role(me) or 0
    tg = gang_row(target_oid)
    if tg is None or int(tg["gang_id"]) != gid:
        return await reject(session, serial, R_NOT_MEMBER_OF_YOUR_GROUP)
    t_role = gang_role(target_oid) or 0
    if t_role == GANG_LEADER:
        return await reject(session, serial, R_CANNOT_KICK_LEADER)
    if my_role < GANG_OFFICER or t_role >= my_role:
        return await reject(session, serial, R_NOT_GANG_OFFICER)
    await _gang_remove(gid, target_oid)
    await send_gang_description(online(target_oid))
    await _gang_broadcast(gid, answer_to=me, serial=serial)


async def set_gang_role(session, target_name: str, delta: int) -> str:
    me = session.avatar_oid
    g = gang_row(me)
    if g is None or gang_role(me) != GANG_LEADER:
        return "Only the gang leader can change ranks."
    t = db.find_avatar_by_name(target_name)
    if t is None:
        return f"Unknown player {target_name!r}."
    toid = int(t["object_id"])
    tg = gang_row(toid)
    if tg is None or int(tg["gang_id"]) != int(g["gang_id"]) or toid == me:
        return f"{t['name']} is not a member of your gang."
    role = max(GANG_INITIATE, min(GANG_OFFICER, (gang_role(toid) or 0) + delta))
    db.conn().execute("UPDATE gang_members SET role=? WHERE gang_id=? AND avatar_oid=?", (role, int(g["gang_id"]), toid))
    await _gang_broadcast(int(g["gang_id"]))
    return f"{t['name']} is now {['an initiate', 'a member', 'an officer'][role]}."


async def gang_chat(session, text: str, serial: int = 0) -> None:
    g = gang_row(session.avatar_oid)
    if g is None:
        return await reject(session, serial, R_NOT_IN_GANG)
    name = name_of(session.avatar_oid)
    db.log_chat(session.avatar_oid, name, 4, text)
    for o, _ in gang_roster(int(g["gang_id"])):
        await send(online(o), P.gangChatNotificationMsg, ObjectID(session.avatar_oid), String(name), String(text))


# ---------------------------------------------------------------------------
# Friends / whisper
# ---------------------------------------------------------------------------

async def add_friend(session, serial: int, name: str) -> None:
    gs = _gs()
    me = session.avatar_oid
    other = db.find_avatar_by_name((name or "").strip())
    if other is None:
        return await reject(session, serial, R_FRIEND_UNKNOWN)
    ooid = int(other["object_id"])
    if ooid == me:
        return await reject(session, serial, R_FRIEND_SELF)
    if db.is_friend(me, ooid):
        return await reject(session, serial, R_FRIEND_ALREADY)
    if len(db.friends_of(me)) >= FRIENDS_MAX:
        return await reject(session, serial, R_FRIENDS_FULL)
    db.add_friend(me, ooid, other["name"], int(other["faction"]))
    av = db.get_avatar(me)
    await gs._send_friends_list(session, av)      # client prints "You have added X"
    target = online(ooid)
    if target is not None:
        await send(target, P.addedToFriendsListMsg, String(av["name"]))
    await progression.on_event(me, "friend_added")


async def remove_friend(session, serial: int, friend_oid: int) -> None:
    gs = _gs()
    me = session.avatar_oid
    if not db.remove_friend(me, friend_oid):
        return await reject(session, serial, R_FRIEND_NOT_IN_LIST)
    await gs._send_friends_list(session, db.get_avatar(me))


async def refresh_friends_of(oid: int) -> None:
    """Re-send the friends list to everyone online who lists ``oid``."""
    gs = _gs()
    rows = db.conn().execute("SELECT avatar_oid FROM friends WHERE friend_oid=?", (int(oid),)).fetchall()
    for r in rows:
        s = online(int(r["avatar_oid"]))
        if s is not None:
            await gs._send_friends_list(s, db.get_avatar(s.avatar_oid))


async def whisper(session, serial: int, target_oid: int, target_name: str, text: str) -> None:
    me = session.avatar_oid
    target = online(target_oid) if target_oid else None
    if target is None and target_name:
        av = db.find_avatar_by_name(target_name)
        if av is not None:
            target = online(int(av["object_id"]))
    if target is None:
        return await reject(session, serial, R_CHAT_OFFLINE)
    name = name_of(me)
    db.log_chat(me, name, 3, text, target=name_of(target.avatar_oid))
    fields = (ObjectID(me), String(name), String(text))
    await send(target, P.whisperChatNotifiactionMsg, *fields)
    if target is not session:
        await send(session, P.whisperChatNotifiactionMsg, *fields)


# ---------------------------------------------------------------------------
# Looking for players
# ---------------------------------------------------------------------------

LOOKING: Dict[int, tuple] = {}    # oid -> (category, stable_id, comment, since)


async def looking_for_players(session, serial: int, category: int, stable_id: int, comment: str) -> None:
    me = session.avatar_oid
    if category not in (0, 1, 2) or (category and not stable_id):
        return await reject(session, serial, R_INVALID_LFP)
    if category == 0:
        LOOKING.pop(me, None)
        return await send(session, P.playersFoundMsg, Serial(serial), [])
    LOOKING[me] = (category, int(stable_id), (comment or "")[:120], time.time())
    found = []
    for oid, (cat, sid, cmt, _t) in sorted(LOOKING.items(), key=lambda kv: kv[1][3]):
        if oid == me or cat != category or sid != int(stable_id) or online(oid) is None:
            continue
        av = db.get_avatar(oid)
        if av is not None:
            found.append((ObjectID(oid), String(av["name"]), Byte(int(av["skill_level"])), String(cmt)))
    await send(session, P.playersFoundMsg, Serial(serial), found)


async def who_is_looking(session, serial: int, filter_mode: int) -> None:
    if filter_mode not in (0, 1, 2):
        return await reject(session, serial, R_INVALID_WHO)
    out = []
    for oid, (cat, sid, cmt, _t) in sorted(LOOKING.items(), key=lambda kv: kv[1][3]):
        if oid == session.avatar_oid or online(oid) is None:
            continue
        if filter_mode and cat != filter_mode:
            continue
        av = db.get_avatar(oid)
        if av is not None:
            out.append((ObjectID(oid), String(av["name"]), Byte(int(av["skill_level"])), StableID(sid), String(cmt)))
    await send(session, P.playersLookingMsg, Serial(serial), out)


# ---------------------------------------------------------------------------
# Stars / hearts / titles
# ---------------------------------------------------------------------------

async def give_star(session, serial: int, target_oid: int) -> None:
    me = session.avatar_oid
    if target_oid == me:
        return await reject(session, serial, R_STAR_SELF)
    if db.get_avatar(target_oid) is None:
        return await reject(session, serial, R_UNKNOWN_OBJECT)
    if progression.star_given(me, target_oid):
        return await reject(session, serial, R_STAR_ALREADY)
    progression._c().execute("INSERT INTO stars(giver_oid, receiver_oid, given_at) VALUES (?, ?, ?)",
                             (me, target_oid, int(time.time())))
    await progression.add_attribute_points(target_oid, "coolness", +1, giver_oid=me)
    await progression.send_player_stats(session, db.get_avatar(target_oid))
    await progression.on_event(me, "star_given")
    await _objective_event(session, "star_given", target_oid)


async def revoke_star(session, serial: int, target_oid: int) -> None:
    me = session.avatar_oid
    if target_oid == me:
        return await reject(session, serial, R_REVOKE_SELF)
    if not progression.star_given(me, target_oid):
        return await reject(session, serial, R_REVOKE_NOT_GIVEN)
    progression._c().execute("DELETE FROM stars WHERE giver_oid=? AND receiver_oid=?", (me, target_oid))
    await progression.add_attribute_points(target_oid, "coolness", -1, giver_oid=me)
    await progression.send_player_stats(session, db.get_avatar(target_oid))


def hearts_available(oid: int) -> int:
    today = int(time.time() // 86400)
    if progression.counter(oid, "hearts_day") != today:
        progression.counter_set(oid, "hearts_day", today)
        cur = progression.counter(oid, "hearts_avail") if progression.counter(oid, "hearts_init") else 0
        progression.counter_set(oid, "hearts_init", 1)
        progression.counter_set(oid, "hearts_avail", max(cur, progression.HEARTS_PER_DAY))
    return progression.counter(oid, "hearts_avail")


async def refill_hearts(oid: int, session=None) -> None:
    hearts_available(oid)
    if progression.counter(oid, "hearts_avail") < progression.HEARTS_PER_DAY:
        progression.counter_set(oid, "hearts_avail", progression.HEARTS_PER_DAY)
    await send(session, P.heartsAvailableMsg, Int(progression.counter(oid, "hearts_avail")))


def _gender(av) -> int:
    return 1 if int(av["body_type"]) >= P.BT_female_normal else 2


async def give_heart(session, serial: int, target_oid: int) -> None:
    me = session.avatar_oid
    if target_oid == me:
        return await reject(session, serial, R_HEART_SELF)
    tav, mav = db.get_avatar(target_oid), db.get_avatar(me)
    if tav is None or mav is None:
        return await reject(session, serial, R_UNKNOWN_OBJECT)
    if hearts_available(me) <= 0:
        return await reject(session, serial, R_NO_HEARTS)
    slot = db.first_empty_slot(target_oid, P.BI_MainBag, itemwire.MAIN_BAG_SLOTS)
    if slot is None:
        return await reject(session, serial, R_HEART_NO_SPACE)
    progression.counter_add(me, "hearts_avail", -1)
    await send(session, P.heartsAvailableMsg, Int(progression.counter(me, "hearts_avail")))
    gender, fac = _gender(mav), int(mav["faction"])
    sid = _HEART_SID.get((gender, fac)) or _HEART_ANY_SID.get(fac, 2149)
    extra = json.dumps({"gender": gender, "faction": fac, "giver": me})
    db.add_item(target_oid, P.BI_MainBag, slot, item_type=P.IT_HEART, stable_id=sid, rarity=P.RC_Special,
                is_new=True, extra_json=extra)
    target = online(target_oid)
    if target is not None:
        row = db.item_at(target_oid, P.BI_MainBag, slot)
        msg, fields = itemwire.place_args(row, P.BI_MainBag, slot)
        await send(target, msg, *fields)
        await send(target, P.receivedNewItemsMsg, [(BagID(P.BI_MainBag), SlotID(slot))])
    await progression.add_attribute_points(target_oid, "popularity", +1)
    await progression.on_event(me, "heart_given")
    await _objective_event(session, "heart_given", target_oid)


async def choose_title(session, title_sid: int) -> None:
    me = session.avatar_oid
    sid = int(title_sid)
    if sid > 0:
        row = next((r for r in db.achievements_of(me) if int(r["achievement_id"]) == sid), None)
        if row is None or not row["completed"] or not progression.title_for(sid):
            await reject(session, 0, R_INVALID_ACTION)
            sid = 0
    else:
        sid = 0
    db.update_title(me, sid)
    await progression.refresh_stats_everywhere(me)


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

def _busy_agreement(session) -> bool:
    from server import agreements
    return agreements.agreement_of(session.avatar_oid) is not None


async def on_login(session) -> None:
    me = session.avatar_oid
    await send(session, P.heartsAvailableMsg, Int(hearts_available(me)))
    if gang_row(me) is not None:
        await send_gang_description(session)
        # let online gang mates' rosters pick the player up (renders unit frames)
    await refresh_friends_of(me)


async def on_logout(session) -> None:
    me = session.avatar_oid
    if me is None:
        return
    q = session.extra.pop("query", None)
    if q is not None:
        if q.task is not None:
            q.task.cancel()
        await reject(online(q.inviter), q.serial, R_INVITEE_DECLINED, name_of(me))
    # cancel invites this player sent that are still waiting
    for s in list(_gs().ONLINE.values()):
        pq = s.extra.get("query") if s is not None else None
        if pq is not None and pq.inviter == me:
            s.extra.pop("query", None)
            if pq.task is not None:
                pq.task.cancel()
            await send(s, P.closeQueryUserDialogMsg)
    LOOKING.pop(me, None)
    if group_of(me) is not None:
        await _remove_from_group(me)
