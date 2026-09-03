"""Game asyncio server.

Handles every ``client -> game-server`` message defined in the protocol.
Persistence lives in :mod:`server.db`. Per-connection mutable state
lives in :class:`server.handlers.Session`.

Login flow:
1. Client connects and sends ``leaseLoginMsg(token)``. We consume the
   token from the lease_tokens table to identify the user / avatar.
2. We emit ``_CTL_GAME_LOGIN_ACCEPTED`` then ``playerIdMsg(ObjectID)``
   (the synchronous answer ``Networking.login`` is blocking on).
3. We stream the post-login burst:
     characterSetupMsg, equipmentMsg, accountStateMsg, tutorialModeMsg,
     updateCharacterStatisticsMsg, friendsListMsg, achievementStatesLogMsg,
     visitedHubsMsg, serverTimeMsg, enterSectorMsg.
"""

from __future__ import annotations

import asyncio
import logging
import time

from proto.libs.activator._activator_impl import (
    ByteBufferReader,
    read_frame,
    _CTL_GAME_LOGIN_ACCEPTED,
    _CTL_GAME_LOGIN_DENIED,
)

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    String as _S,
    ObjectID as _O,
    StableID as _SID,
    Byte as _Byte,
    SignedByte as _SByte,
    Int as _Int,
    Short as _Short,
    Float as _F,
    Bitfield as _BF,
    Boolean as _B,
    Position, Heading, HPR, Transform,
    HeadEquip, ShirtEquip, PulloverEquip, JacketEquip,
    HandsEquip, LegsEquip, SocksEquip, ShoesEquip,
    Accessory1Equip, Accessory2Equip,
    FaceID, SkinID, HairID, BeardID, SideburnsID,
    CharacterType, ResourceID, BagID, SlotID, QuestID,
    Long, ProgressInt, ProgressByte, Vector2,
    Array,
)

from server import config, db, quests, minigames, world_npcs, vendor_catalog, objectives
from server.handlers import (
    Session,
    GAME_HANDLERS,
    game,
    dispatch,
    send_packet,
    send_ctl,
    send_ack,
    send_reject,
)
from server.protocol import (
    Int, Byte, String, Serial, ObjectID, StableID, StringID,
)


# ---------------------------------------------------------------------------
# Online presence registry (in-memory; cleared on server restart)
# ---------------------------------------------------------------------------

ONLINE: dict[int, Session] = {}   # avatar_oid -> Session

# sector_id -> set of sessions currently in that sector. Players in the
# same sector see / hear each other. This is the "vision" partition the
# Activator framework would normally maintain on a real shard.
SECTORS: dict[int, set[Session]] = {}


def _player_in_session(session: Session) -> bool:
    return session.avatar_oid is not None and session.avatar_oid in ONLINE


# ---------------------------------------------------------------------------
# Multiplayer presence / broadcast helpers
# ---------------------------------------------------------------------------

def _sector_set(sector_id: int) -> set[Session]:
    s = SECTORS.get(sector_id)
    if s is None:
        s = SECTORS[sector_id] = set()
    return s


def _sector_peers(sector_id: int, exclude_oid: int | None = None) -> list[Session]:
    return [
        s for s in _sector_set(sector_id)
        if s.avatar_oid is not None and s.avatar_oid != exclude_oid
    ]


async def _send_safe(session: Session, msgID, *fields) -> None:
    try:
        await send_packet(session, msgID, *fields)
    except Exception:
        logging.debug("[game] send to oid=%s failed (peer gone?)",
                      session.avatar_oid, exc_info=True)


async def _broadcast_sector(sector_id: int, exclude_oid: int | None,
                             msgID, *fields) -> None:
    """Fan ``msgID`` out to every session sharing ``sector_id`` (minus self)."""
    for peer in _sector_peers(sector_id, exclude_oid=exclude_oid):
        await _send_safe(peer, msgID, *fields)


async def _broadcast_global(exclude_oid: int | None, msgID, *fields) -> None:
    for oid, peer in list(ONLINE.items()):
        if oid == exclude_oid:
            continue
        await _send_safe(peer, msgID, *fields)


def _avatar_transform(av) -> Transform:
    return Transform(
        Position(float(av["pos_x"]), float(av["pos_y"]), float(av["pos_z"])),
        HPR(float(av["heading"]), 0.0, 0.0),
    )


async def _send_spawn(
    target: Session,
    av,
    *,
    is_new_login: bool,
    position: tuple | None = None,
    heading: float | None = None,
) -> None:
    """Tell ``target`` that the avatar described by ``av`` exists in-world.

    Pass ``position``/``heading`` to override the (potentially stale) DB
    values with the peer's live in-memory coordinates.

    The client's ``addPlayerCharacter`` handler will, in turn, fire a
    ``queryDynamicObjectPropertiesMsg`` for that ObjectID, which we answer
    in :func:`_on_query_props` to stream appearance/equipment/stats.
    """
    if position is not None:
        transform = Transform(
            Position(float(position[0]), float(position[1]), float(position[2])),
            HPR(float(heading or 0.0), 0.0, 0.0),
        )
    else:
        transform = _avatar_transform(av)
    await _send_safe(
        target, P.addDynamicObjectMsg,
        ObjectID(int(av["object_id"])),
        Byte(P.OC_Player),
        transform,
        _B(bool(is_new_login)),
    )


async def _spawn_existing_peers_for(session: Session) -> None:
    """When ``session`` enters a sector, stream every other player already
    there as ``addDynamicObjectMsg`` so the client can render them."""
    if session.avatar_oid is None:
        return
    for peer in _sector_peers(session.sector_id, exclude_oid=session.avatar_oid):
        peer_av = db.get_avatar(peer.avatar_oid)
        if peer_av is None:
            continue
        # Use live in-memory position so the spawned model appears at the
        # peer's actual current location, not the last DB-persisted value.
        await _send_spawn(
            session, peer_av, is_new_login=False,
            position=peer.position, heading=peer.heading,
        )


async def _announce_join(session: Session, av) -> None:
    """Announce ``session``'s avatar to everyone else in the sector."""
    if session.avatar_oid is None:
        return
    for peer in _sector_peers(session.sector_id, exclude_oid=session.avatar_oid):
        await _send_spawn(
            peer, av, is_new_login=True,
            position=session.position, heading=session.heading,
        )


async def _announce_leave(session: Session, *, has_logged_out: bool) -> None:
    """Tell sector peers ``session``'s avatar is gone."""
    if session.avatar_oid is None:
        return
    await _broadcast_sector(
        session.sector_id, session.avatar_oid,
        P.destroyDynamicObjectMsg,
        ObjectID(int(session.avatar_oid)),
        _B(bool(has_logged_out)),
    )


async def _move_to_sector(session: Session, new_sector_id: int) -> None:
    """Sector handoff helper used on portal/teleport/unstuck/etc."""
    if session.avatar_oid is None:
        return
    if session.sector_id == new_sector_id:
        return
    await _announce_leave(session, has_logged_out=False)
    _sector_set(session.sector_id).discard(session)
    session.sector_id = new_sector_id
    _sector_set(new_sector_id).add(session)
    av = db.get_avatar(session.avatar_oid)
    if av is not None:
        await _announce_join(session, av)
        await _spawn_existing_peers_for(session)
        await _spawn_npcs_for_sector(session)


# ---------------------------------------------------------------------------
# NPC presence helpers
# ---------------------------------------------------------------------------

def _quest_state_map(avatar_oid: int) -> dict[int, int]:
    """Map ``quest_id -> raw state byte`` for one avatar.

    Quests with ``objectives`` are ``QS_InProgress`` until every flag bit is
    set; objective-less quests are ``QS_ReadyForCompletion`` right away.
    Quests not in the DB are absent (= "offered, not yet accepted").
    """
    return {
        qid: objectives.state_for(qid, prog)
        for qid, prog in objectives.player_quests(int(avatar_oid)).items()
    }


def _quest_desc(avatar_oid: int, quest_id: int, state: int | None = None):
    """questDescription tuple with this avatar's objective progress."""
    prog = objectives.player_quests(avatar_oid).get(int(quest_id), {})
    if state is None:
        state = objectives.state_for(quest_id, prog)
    return quests.build_description(int(quest_id), int(state), objectives.wire_flags(quest_id, prog))


async def _fire_objective_event(session: Session, etype: str, target: int) -> None:
    """Advance every accepted quest that waits for ``etype``/``target`` and
    push the native progress / finished messages."""
    if session.avatar_oid is None:
        return
    advances = objectives.apply_event(session.avatar_oid, etype, int(target), session.sector_id)
    if not advances:
        return
    finished: set[int] = set()
    for a in advances:
        await send_packet(session, P.questObjectiveFlagProgressMsg,
                          QuestID(a.quest_id), _SID(a.flag), ProgressInt(a.bits, a.maximum))
        if a.finished:
            finished.add(a.quest_id)
    for qid in finished:
        await send_packet(session, P.questFinishedMsg, QuestID(qid), _B(True))
    await _refresh_npc_categories(session)
    await _send_world_objects(session)


def _npc_category_bits(npc: world_npcs.NpcDef, qstate: dict[int, int]) -> int:
    """Compose the ``npcCategoryNotificationMsg`` bitfield for one NPC.

    Looks at every quest the NPC offers and sets one of:

      * ``NC_OffersQuestValue`` — at least one quest is unaccepted.
      * ``NC_QuestCanBeReturnedValue`` — at least one accepted quest is
        ready for completion.
      * ``NC_OffersRepeatableQuestValue`` — same as offers but the quest
        is flagged ``is_repeatable``.
      * ``NC_OffersDailyQuestValue`` — repeatable+is_daily.

    All NPCs additionally get ``NC_QuestGiverValue`` so the talk cursor
    and overhead "?"/"!" indicator render.
    """
    bits = 0
    role = getattr(npc, "role", "quest_giver")
    if role == "quest_giver" or npc.quest_ids:
        bits |= P.NC_QuestGiverValue
    if role == "vendor":
        bits |= P.NC_VendorValue
    if role == "trainer":
        bits |= P.NC_TrainerValue
    for qid in npc.quest_ids:
        qd = quests.get(qid)
        if qd is None:
            continue
        is_daily = bool(qd.get("is_daily", False))
        is_repeat = bool(qd.get("is_repeatable", False))
        st = qstate.get(int(qid))
        if st is None:
            # Unaccepted -> offered.
            if is_daily:
                bits |= P.NC_OffersDailyQuestValue
            elif is_repeat:
                bits |= P.NC_OffersRepeatableQuestValue
            else:
                bits |= P.NC_OffersQuestValue
        elif st == P.QS_ReadyForCompletion:
            if is_daily:
                bits |= P.NC_DailyQuestCanBeReturnedValue
            elif is_repeat:
                bits |= P.NC_RepeatableQuestCanBeReturnedValue
            else:
                bits |= P.NC_QuestCanBeReturnedValue
        else:  # QS_InProgress
            bits |= P.NC_QuestCannotYetBeReturnedValue
    return bits


async def _send_npc_categories(session: Session, npc: world_npcs.NpcDef) -> None:
    if session.avatar_oid is None:
        return
    qstate = _quest_state_map(session.avatar_oid)
    bits = _npc_category_bits(npc, qstate)
    await _send_safe(
        session, P.npcCategoryNotificationMsg,
        ObjectID(int(npc.oid)), _BF(int(bits)),
    )


async def _spawn_one_npc(session: Session, npc: world_npcs.NpcDef) -> None:
    """Stream a single NPC to ``session`` and mark its quest categories."""
    transform = Transform(
        Position(float(npc.pos_x), float(npc.pos_y), float(npc.pos_z)),
        HPR(float(npc.heading), 0.0, 0.0),
    )
    logging.info("[npc] spawning %s (oid=%d) at sector=%d pos=(%.1f,%.1f,%.1f) for player=%s",
                 npc.name, npc.oid, npc.sector_id, npc.pos_x, npc.pos_y, npc.pos_z,
                 session.avatar_oid)
    await _send_safe(
        session, P.addDynamicObjectMsg,
        ObjectID(int(npc.oid)),
        Byte(P.OC_NPC),
        transform,
        _B(False),
    )
    await _send_npc_categories(session, npc)


async def _spawn_npcs_for_sector(session: Session) -> None:
    """After a sector enter, stream every NPC defined in that sector."""
    if session.avatar_oid is None:
        return
    for npc in world_npcs.npcs_in_sector(session.sector_id):
        await _spawn_one_npc(session, npc)
    await _send_world_objects(session)
    await _fire_objective_event(session, "enter_sector", session.sector_id)


def _mg_trigger_status(session: Session, oid: int, obj: dict) -> tuple:
    """One ``worldObjectsNotificationMsg`` minigame-trigger record."""
    active = session.extra.get("active_trigger")
    solved = oid in session.extra.get("solved_triggers", set())
    if active == oid:
        status, players = objectives.MG_PLAYED_BY, [ObjectID(int(session.avatar_oid))]
    elif solved:
        status, players = objectives.MG_SOLVED_BY, [ObjectID(int(session.avatar_oid))]
    else:
        status, players = objectives.MG_NOT_PLAYED, []
    return (ObjectID(int(oid)), Byte(status),
            _SID(objectives.relevance_for(session.avatar_oid, oid)), players, [], [])


async def _send_world_objects(session: Session) -> None:
    """Status + quest relevance of every interactive object in the sector
    (drives the client's trigger particles / cursors / minimap icons)."""
    if session.avatar_oid is None:
        return
    objs = objectives.objects_in_sector(session.sector_id)
    if not objs:
        return
    mg = [_mg_trigger_status(session, oid, o) for oid, o in objs if o.get("kind") == "minigame"]
    looted = db.looted_set(session.avatar_oid)
    loot = []
    for oid, o in objs:
        if o.get("kind") != "container":
            continue
        status = objectives.LOOT_INACTIVE if oid in looted else objectives.LOOT_LOCKED
        # lootTriggerStati record: [ObjectID, Byte, StableID, [ObjectID], [StableID]]
        loot.append((ObjectID(int(oid)), Byte(status), _SID(objectives.relevance_for(session.avatar_oid, oid)), [], []))
    await _send_safe(session, P.worldObjectsNotificationMsg, mg, loot, [], [])


def _valuable_fields(item: dict) -> tuple:
    """``_itemCommonPart`` for an IT_VALUABLE entry (dict from plans/catalog)."""
    from client.libs.network.ProtocolDatatypes import (
        Price as _Price, CoinPrice as _CoinPrice,
        RequiredSkill as _ReqSkill, Stacking as _Stack, Rarity as _Rarity,
        IsQuestRelevant as _IsQR, Binding as _Binding,
        IsBound as _IsBound, IsLocked as _IsLocked,
        IsPlaceHolder as _IsPH, IsNew as _IsNew, IconID as _IconID,
    )
    return (
        _SID(int(item.get("stable_id", 0))),
        _Price(int(item.get("price", 0))), _CoinPrice(0), _ReqSkill(1), _Stack(1),
        _Rarity(int(item.get("rarity", 3))),
        _IsQR(bool(item.get("quest_relevant", False))), _Binding(0), _IsBound(False), _IsLocked(False),
        _IsPH(False), _IsNew(True), _IconID(int(item.get("icon_id", 0))),
        [],
    )


async def _refresh_npc_categories(session: Session) -> None:
    """Re-send category bits for every NPC in the player's sector.

    Called after quest accept/cancel/complete so the "?"/"!" markers and
    cursor type update without requiring a re-spawn.
    """
    if session.avatar_oid is None:
        return
    for npc in world_npcs.npcs_in_sector(session.sector_id):
        await _send_npc_categories(session, npc)


def _send_npc_setup_pack(session: Session, npc: world_npcs.NpcDef):
    """Pre-built reply sequence for ``queryDynamicObjectPropertiesMsg``."""
    return [
        (P.characterSetupMsg, (
            ObjectID(int(npc.oid)),
            CharacterType(int(npc.body_type)),
            FaceID(int(npc.face)), SkinID(int(npc.skin)),
            HairID(int(npc.hair)), BeardID(int(npc.beard)),
            SideburnsID(int(npc.sideburns)),
        )),
        (P.equipmentMsg, (
            ObjectID(int(npc.oid)),
            HeadEquip(0, int(npc.head_id)),
            ShirtEquip(0, int(npc.shirt_id)),
            PulloverEquip(0, int(npc.pullover_id)),
            JacketEquip(0, int(npc.jacket_id)),
            HandsEquip(0, int(npc.hands_id)),
            LegsEquip(0, int(npc.legs_id)),
            SocksEquip(0, int(npc.socks_id)),
            ShoesEquip(0, int(npc.shoes_id)),
            Accessory1Equip(0, int(npc.acc1_id)),
            Accessory2Equip(0, int(npc.acc2_id)),
        )),
        (P.updateCharacterStatisticsMsg, (
            ObjectID(int(npc.oid)),
            Byte(1),                       # skill level
            StableID(0),                   # faction
            # Tagged-union: False branch picks ``npcStatistics = [StableID, StringID]``.
            # First field = NPC name (eng_name.csv id), second = NPC title /
            # role label (eng_npcTitle.csv id) shown beneath the name.
            {_B(False): (StableID(int(npc.stable_id)),
                         StringID(int(getattr(npc, "title_stable_id", 0) or npc.stable_id)))},
        )),
    ]



# ---------------------------------------------------------------------------
# Post-login state stream
# ---------------------------------------------------------------------------

async def _send_player_stats(session: Session, av) -> None:
    """updateCharacterStatisticsMsg, PC variant."""
    pc_fields = (
        String(av["name"][:16] or "Player"),
        [],  # reputation list (empty for now)
        Byte(int(av["duellist_rank"])),  ProgressInt(int(av["duellist_pts"]),  100),
        Byte(int(av["popularity_rank"])),ProgressInt(int(av["popularity_pts"]),100),
        Byte(int(av["coolness_rank"])),  ProgressInt(int(av["coolness_pts"]),  100),
        Byte(int(av["leadership_rank"])),ProgressInt(int(av["leadership_pts"]),100),
        Byte(0),                          # gotStarStatus
        StableID(int(av["title_id"])),
    )
    await send_packet(
        session, P.updateCharacterStatisticsMsg,
        ObjectID(int(av["object_id"])),
        Byte(int(av["skill_level"])),
        StableID(int(av["faction"])),
        {_B(True): pc_fields},
    )


async def _send_equipment(session: Session, av) -> None:
    """equipmentMsg: 10 ObjectResourcePair slots populated from DB.

    The client feeds these straight into ``Customizable.dressSet``, which
    only reads ``.resourceID`` from each pair, so the inventory ObjectID
    can stay zero for now.
    """
    shirt_rid = int(av["shirt_id"])
    legs_rid  = int(av["legs_id"])
    shoes_rid = int(av["shoes_id"])
    await send_packet(
        session, P.equipmentMsg,
        ObjectID(int(av["object_id"])),
        HeadEquip(0, 0),
        ShirtEquip(0, shirt_rid),
        PulloverEquip(0, 0),
        JacketEquip(0, 0),
        HandsEquip(0, 0),
        LegsEquip(0, legs_rid),
        SocksEquip(0, 0),
        ShoesEquip(0, shoes_rid),
        Accessory1Equip(0, 0),
        Accessory2Equip(0, 0),
    )


async def _send_friends_list(session: Session, av) -> None:
    rows = db.friends_of(int(av["object_id"]))
    avatars = []
    for r in rows:
        foid = int(r["friend_oid"])
        peer_session = ONLINE.get(foid)
        is_online = peer_session is not None
        sector = peer_session.sector_id if is_online else 0
        avatars.append((
            ObjectID(foid),
            String(r["friend_name"]),
            StableID(int(r["faction"])),
            Byte(int(r["skill_level"])),
            ObjectID(sector),
            _B(is_online),
        ))
    await send_packet(session, P.friendsListMsg, Serial(0), avatars)


async def _send_achievement_log(session: Session, av) -> None:
    rows = db.achievements_of(int(av["object_id"]))
    # achievementStatesLogMsg expects an ``achievement`` record. We have no
    # data yet, so emit a single empty placeholder if there are no rows
    # would still need a valid record. Skip altogether — the descriptor is
    # not a list, so we just don't send the message.
    if not rows:
        return
    # NB: descriptor is a single record, not a list — only send first row.
    r = rows[0]
    await send_packet(
        session, P.achievementStatesLogMsg,
        StableID(int(r["achievement_id"])),
        Byte(0),
        Int(0),                                  # display order
        _B(bool(r["completed"])),
        _B(False),
        Int(0), Int(0),                          # date / time placeholders
        {_B(False): ({_B(False): []},)},  # outer→criteria; inner False→empty [Boolean] list
    )


async def _send_visited_hubs(session: Session) -> None:
    # 12 booleans (one per major hub). Default everyone has visited the
    # spawn city only.
    bools = [_B(i == 0) for i in range(12)]
    await send_packet(session, P.visitedHubsMsg, *bools)


async def _send_enter_sector(session: Session, av) -> None:
    await send_packet(
        session, P.enterSectorMsg,
        Serial(0),
        ObjectID(int(av["sector_id"])),
        Position(float(av["pos_x"]), float(av["pos_y"]), float(av["pos_z"])),
        Heading(float(av["heading"])),
        Byte(0),  # isInstance
        [],       # ObjectID mapping
        [],       # waypoint coordinates
        [],       # waypoint connections
        Byte(0),  # ghostStatus
    )


async def _stream_post_login(session: Session, av) -> None:
    oid = ObjectID(int(av["object_id"]))

    # Appearance.
    await send_packet(
        session, P.characterSetupMsg, oid,
        CharacterType(int(av["body_type"])),
        FaceID(int(av["face"])), SkinID(int(av["skin"])),
        HairID(int(av["hair"])), BeardID(int(av["beard"])),
        SideburnsID(int(av["sideburns"])),
    )
    await _send_equipment(session, av)

    # Account flags.
    sub = db.account_subscription(av["username"])
    await send_packet(
        session, P.accountStateMsg,
        Long(0), Byte(int(sub)), Byte(0), Byte(0),
    )
    await send_packet(session, P.tutorialModeMsg,
                      Byte(int(av["finished_tutorial"])))

    await _send_player_stats(session, av)

    # Server time (Byte hour, Byte minute).
    lt = time.localtime()
    await send_packet(session, P.serverTimeMsg, Byte(lt.tm_hour), Byte(lt.tm_min))

    # Friends / hubs / achievements / hearts available.
    await _send_friends_list(session, av)
    await _send_visited_hubs(session)
    await send_packet(session, P.heartsAvailableMsg, Int(0))

    # Finally hand the player the world.
    await _send_enter_sector(session, av)
    await _send_quest_log(session, av)
    logging.info("[game] streamed post-login state for oid=%d sector=%d",
                 int(av["object_id"]), int(av["sector_id"]))


async def _send_quest_log(session: Session, av) -> None:
    """Send each accepted quest as a ``questLogMsg``; auto-accept a starter
    quest the first time a player logs in so the quest UI has content."""
    rows = db.quests_of(int(av["object_id"]))
    if not rows:
        # First login: auto-accept chain-starting quests for every faction
        # plus the daily/repeatable shared quests, so new players have a
        # full starting log ready to turn in.
        starters: set[int] = set()
        for fac in ("curam", "lawford", "stimato"):
            starters.update(quests.quest_chain_starts(fac))
        for qid in quests.all_quest_ids():
            q = quests.get(qid)
            if q is None:
                continue
            if int(q.get("skill_required", 1)) > 1:
                continue
            if qid in starters or q.get("is_repeatable") or q.get("is_daily"):
                db.accept_quest(int(av["object_id"]), qid)
        rows = db.quests_of(int(av["object_id"]))
    for row in rows:
        qid = int(row["quest_id"])
        desc = _quest_desc(int(av["object_id"]), qid)
        if desc is None:
            logging.warning("[quests] orphan quest_id=%d in player log", qid)
            continue
        # questLogMsg descriptor is [questDescription] — a VL-prefixed list.
        # Send as a list containing one tuple of the 15 description fields.
        await send_packet(session, P.questLogMsg, [desc])


# ---------------------------------------------------------------------------
# Auth handler — leaseLoginMsg
# ---------------------------------------------------------------------------

@game(P.leaseLoginMsg)
async def _on_lease(session: Session, reader: ByteBufferReader, serial: int) -> None:
    token = _S.fromDatagram(reader).value
    consumed = db.consume_lease(token)
    if consumed is None:
        logging.warning("[game] unknown lease token %r -> deny", token)
        await send_ctl(session, _CTL_GAME_LOGIN_DENIED)
        return
    username, avatar_oid = consumed

    if avatar_oid is None:
        # Lease wasn't pinned to a specific avatar (legacy path); pick first.
        avatars = db.list_avatars(username)
        if not avatars:
            avatar_oid = db.create_avatar(username, name=username[:16] or "Player")
        else:
            avatar_oid = int(avatars[0]["object_id"])

    av = db.get_avatar(int(avatar_oid))
    if av is None:
        await send_ctl(session, _CTL_GAME_LOGIN_DENIED)
        return

    session.username = username
    session.avatar_oid = int(av["object_id"])
    session.sector_id = int(av["sector_id"])
    session.position = (float(av["pos_x"]), float(av["pos_y"]), float(av["pos_z"]))
    session.heading = float(av["heading"])
    ONLINE[session.avatar_oid] = session
    _sector_set(session.sector_id).add(session)
    db.set_friend_online(session.avatar_oid, True)

    logging.info("[game] lease login OK user=%r oid=%d sector=%d",
                 username, session.avatar_oid, session.sector_id)
    await send_ctl(session, _CTL_GAME_LOGIN_ACCEPTED)
    await send_packet(session, P.playerIdMsg, ObjectID(session.avatar_oid))
    await _stream_post_login(session, av)

    # Multiplayer: tell sector peers about us, and stream them to us.
    await _announce_join(session, av)
    await _spawn_existing_peers_for(session)
    await _spawn_npcs_for_sector(session)
    # Refresh the friends list of anyone who has us as a friend so their
    # online indicator updates without requiring a relog.
    for peer in list(ONLINE.values()):
        if peer is session or peer.avatar_oid is None:
            continue
        peer_av = db.get_avatar(peer.avatar_oid)
        if peer_av is not None and any(
            int(r["friend_oid"]) == session.avatar_oid
            for r in db.friends_of(peer.avatar_oid)
        ):
            await _send_friends_list(peer, peer_av)


# ---------------------------------------------------------------------------
# Movement / world
# ---------------------------------------------------------------------------

@game(P.updatePlayerMovementMsg)
async def _on_movement(session: Session, reader: ByteBufferReader, serial: int) -> None:
    vx = float(_F.fromDatagram(reader)); vy = float(_F.fromDatagram(reader))
    x  = float(_F.fromDatagram(reader)); y  = float(_F.fromDatagram(reader))
    h  = float(_F.fromDatagram(reader))
    if session.avatar_oid is None:
        return
    z = session.position[2] if len(session.position) > 2 else 0.0
    session.position = (x, y, z)
    session.heading = h
    db.update_position(session.avatar_oid, x, y, z, h)
    # Replicate to every other player sharing this sector.
    await _broadcast_sector(
        session.sector_id, session.avatar_oid,
        P.updateMovementMsg,
        ObjectID(int(session.avatar_oid)),
        _F(vx), _F(vy), _F(x), _F(y), Heading(h),
    )


@game(P.updatePlayerJumpVelocityMsg)
async def _on_jump(session: Session, reader: ByteBufferReader, serial: int) -> None:
    vz = float(_F.fromDatagram(reader))
    pos = Position.fromDatagram(reader)
    hd  = Heading.fromDatagram(reader)
    if session.avatar_oid is None:
        return
    px, py, pz = float(pos.getX()), float(pos.getY()), float(pos.getZ())
    hv = float(hd)
    db.update_position(session.avatar_oid, px, py, pz, hv)
    session.position = (px, py, pz)
    session.heading = hv
    await _broadcast_sector(
        session.sector_id, session.avatar_oid,
        P.updateJumpVelocityMsg,
        ObjectID(int(session.avatar_oid)),
        _F(vz), Position(px, py, pz), Heading(hv),
    )


@game(P.unstuckMsg)
async def _on_unstuck(session: Session, reader: ByteBufferReader, serial: int) -> None:
    if session.avatar_oid is None:
        await send_reject(session, serial, 0, "no avatar"); return
    db.update_position(session.avatar_oid, 0.0, 0.0, 0.0, 0.0)
    session.position = (0.0, 0.0, 0.0)
    session.heading = 0.0
    av = db.get_avatar(session.avatar_oid)
    await _send_enter_sector(session, av)
    # Inform peers our avatar warped to origin.
    await _broadcast_sector(
        session.sector_id, session.avatar_oid,
        P.updateMovementMsg,
        ObjectID(int(session.avatar_oid)),
        _F(0.0), _F(0.0), _F(0.0), _F(0.0), Heading(0.0),
    )


@game(P.activatePortalMsg)
async def _on_portal(session: Session, reader: ByteBufferReader, serial: int) -> None:
    portal_oid = int(_O.fromDatagram(reader).getID())
    dest_sector = world_npcs.portal_destination(portal_oid)
    if dest_sector is None or session.avatar_oid is None:
        await send_reject(session, serial, 0, "unknown portal")
        return
    # Authored spawn point (data/expansion/portal_spawns.json); otherwise the
    # destination origin.  Never reuse the *source* sector coordinates — the
    # interiors built by tools/expansion live in their own coordinate space.
    authored = world_npcs.portal_spawn(portal_oid)
    if authored is not None:
        spawn, heading = authored
    else:
        spawn, heading = (0.0, 0.0, 0.0), 0.0
    # Persist before the handoff so peers in the destination see us at the
    # spawn point, not at our old exterior coordinates.
    db.update_position(session.avatar_oid, spawn[0], spawn[1], spawn[2], heading)
    db.update_sector(session.avatar_oid, int(dest_sector))
    session.position = spawn
    session.heading = heading
    # Honour the portal even if the destination sector has no local
    # scene file — the client falls back to a black background but the
    # server-side sector tracking and NPC spawning stay consistent.
    await _move_to_sector(session, dest_sector)
    # PortalSystem matches the answer back to the request via the body
    # ``Serial`` field of ``enterSectorMsg`` (must equal ``serial`` of the
    # incoming ``activatePortalMsg``).
    await send_packet(
        session, P.enterSectorMsg,
        Serial(serial),
        ObjectID(int(dest_sector)),
        Position(*spawn),
        Heading(heading),
        Byte(0),  # isInstance
        [], [], [],
        Byte(0),  # ghostStatus
    )


@game(P.executeObjectActionMsg)
async def _on_obj_action(session: Session, reader: ByteBufferReader, serial: int) -> None:
    target_oid = int(_O.fromDatagram(reader))
    action = int(_Short.fromDatagram(reader))
    logging.info("[npc] obj-action oid=%d action=%d player=%s",
                 target_oid, action, session.avatar_oid)

    if session.avatar_oid is None:
        await send_ack(session, serial)
        return
    npc = world_npcs.get(target_oid)
    if npc is None:
        await _on_world_object_action(session, serial, target_oid, action)
        return
    role = getattr(npc, "role", "quest_giver")
    await _fire_objective_event(session, "talk", target_oid)

    # Vendor: open the in-game vendor dialog by streaming the wares as a
    # ``placeBagItemWithItemListMsg`` answer. The client's
    # ``VendorMessageHandler.objectActionAnswerHandler`` matches by the
    # body's leading Serial against the original executeObjectActionMsg
    # serial; once it sees ``SlotID == SISpecial_VendorBag`` it pops the
    # ``VendorDialog`` for the NPC.
    if role == "vendor":
        title = int(getattr(npc, "title_stable_id", 0) or 0)
        wares = vendor_catalog.get_inventory(title)
        # Remember which vendor is open so subsequent buyItemMsg packets
        # can resolve the catalog slot back to a concrete item entry.
        session.last_vendor_title = title
        # Bag-item commonPart: the wares grid label + a couple of
        # placeholder fields. Stable id falls back to the EasyBuyVendor
        # name so the UI always renders something.
        bag_label = title or vendor_catalog.VENDOR_BAG_LABEL_STABLE_ID
        from client.libs.network.ProtocolDatatypes import (
            Price as _Price, CoinPrice as _CoinPrice,
            RequiredSkill as _ReqSkill, Stacking as _Stack, Rarity as _Rarity,
            IsQuestRelevant as _IsQR, Binding as _Binding,
            IsBound as _IsBound, IsLocked as _IsLocked,
            IsPlaceHolder as _IsPH, IsNew as _IsNew, IconID as _IconID,
        )
        bag_common = (
            _SID(int(bag_label)),
            _Price(0), _CoinPrice(0), _ReqSkill(1), _Stack(1), _Rarity(3),
            _IsQR(False), _Binding(0), _IsBound(False), _IsLocked(False),
            _IsPH(False), _IsNew(False), _IconID(0),
            [],  # empty ItemConditions
        )
        items = [quests._item_choice(it) for it in wares]
        await send_packet(
            session, P.placeBagItemWithItemListMsg,
            Serial(serial), BagID(P.BI_Player), SlotID(P.SISpecial_VendorBag),
            *bag_common,
            items,
        )
        return
    if role == "trainer":
        await send_ack(session, serial)
        await _npc_say(session, npc,
            "Come back when I've finished setting up the gym.")
        return

    # Quest-giver: stream every offered/in-progress quest as a description.
    if action != P.AC_ActivateNPC:
        await send_ack(session, serial)
        return
    qstate = _quest_state_map(session.avatar_oid)
    descs: list = []
    for qid in npc.quest_ids:
        st = qstate.get(int(qid), P.QS_Offered)
        d = _quest_desc(session.avatar_oid, int(qid), int(st))
        if d is not None:
            descs.append(d)
    if not descs:
        await send_ack(session, serial)
        await _npc_say(session, npc,
            "I don't have any work for you right now.")
        return
    # questDescriptionMsg is NOT in executeObjectActionMsg's allowedAnswers,
    # so we ack the question first (popping it from the AnswerDispatcher
    # registry) and then stream the descriptions as regular messages —
    # the QuestLog handler is registered with usesSerial=True and reads
    # the serial from the wire-header.
    await send_ack(session, serial)
    await send_packet(
        session, P.questDescriptionMsg,
        ObjectID(int(npc.oid)), descs,
    )


# ---------------------------------------------------------------------------
# Interactive world objects (MiniGameTrigger etc. placed by tools/expansion)
# ---------------------------------------------------------------------------

async def _on_world_object_action(session: Session, serial: int, oid: int, action: int) -> None:
    obj = objectives.world_object(oid)
    if obj is None:
        await send_ack(session, serial)
        return
    kind = obj.get("kind")
    if kind == "minigame" and action == P.AC_StartMiniGame:
        if oid in session.extra.get("solved_triggers", set()):
            await send_reject(session, serial, 0, "already solved")
            return
        mg_type = int(obj.get("minigame_type", P.MC_CodeCracker))
        kwargs = {k: obj[k] for k in ("duration_s", "num_types", "width", "height") if k in obj}
        if minigames.get_active(session.avatar_oid) is not None:
            await send_reject(session, serial, 0, "minigame already running")
            return
        # answer the question first; the info-screen message that start()
        # emits is not in executeObjectActionMsg's allowedAnswers.
        await send_ack(session, serial)
        g = await minigames.start(send_packet, session, mg_type, **kwargs)
        if g is None:
            await _system_chat(session, "Could not start the minigame.")
            return
        session.extra["active_trigger"] = int(oid)
        await _send_world_objects(session)
        return
    if kind == "container" and action == P.AC_OpenLootContainer:
        await _open_loot_container(session, serial, oid, obj)
        return
    # signs / props: a plain click counts as "use" for objectives
    await send_ack(session, serial)
    await _fire_objective_event(session, "use", oid)


async def _open_loot_container(session: Session, serial: int, oid: int, obj: dict) -> None:
    """Container flow (client ``LootContainerLogic``): the client shows a
    progress dialog on click; after ``open_time`` we ack, send
    ``openLootContainerMsg(numSlots)`` (creates BI_LootBag, fades the dialog)
    and place one item per slot.  The window shows once every slot is filled."""
    if db.has_looted(session.avatar_oid, oid):
        await send_reject(session, serial, 0, "already emptied")
        return
    if session.extra.get("loot"):
        await send_reject(session, serial, 0, "another container is open")
        return
    items = list(obj.get("loot", []))
    if not items:
        await send_reject(session, serial, 0, "empty")
        return
    session.extra["loot"] = {"oid": int(oid), "slots": {}, "pending": True}

    async def _deliver() -> None:
        # don't block this connection's dispatcher while the client's
        # progress bar runs
        await asyncio.sleep(float(obj.get("open_time", 2.5)))
        if session.avatar_oid is None or session.extra.get("loot", {}).get("oid") != int(oid):
            return
        session.extra["loot"] = {"oid": int(oid), "slots": {i: it for i, it in enumerate(items)}}
        await send_ack(session, serial)
        await send_packet(session, P.openLootContainerMsg, Byte(len(items)))
        for i, it in enumerate(items):
            await send_packet(session, P.placeValuableItemMsg, Serial(0), BagID(P.BI_LootBag), SlotID(i), *_valuable_fields(it))

    asyncio.create_task(_deliver())


async def _finish_loot(session: Session) -> None:
    loot = session.extra.pop("loot", None)
    if not loot or loot.get("pending"):
        return
    if not loot["slots"]:
        db.mark_looted(session.avatar_oid, loot["oid"])
        await _fire_objective_event(session, "loot", loot["oid"])
        await _send_world_objects(session)


async def _on_minigame_finished(_send_packet, session: Session, game, result: int) -> None:
    oid = session.extra.pop("active_trigger", None)
    if oid is None:
        return
    if result == P.GR_Victory:
        session.extra.setdefault("solved_triggers", set()).add(int(oid))
        await _fire_objective_event(session, "solve", int(oid))
    await _send_world_objects(session)


# ---------------------------------------------------------------------------
# Property queries
# ---------------------------------------------------------------------------

@game(P.queryDynamicObjectPropertiesMsg)
async def _on_query_props(session: Session, reader: ByteBufferReader, serial: int) -> None:
    oid = int(_O.fromDatagram(reader))
    bits = _BF.fromDatagram(reader).value

    if session.avatar_oid is None:
        return

    # NPC properties: stream a fixed appearance/equipment/stats reply.
    npc = world_npcs.get(oid)
    if npc is not None:
        logging.info("[npc] query for npc oid=%d (%s) bits=0x%x", oid, npc.name, bits)
        for msg, body in _send_npc_setup_pack(session, npc):
            await send_packet(session, msg, *body)
        return

    # Answer queries for any avatar (self or any peer the client has been
    # spawned). NPCs aren't modelled yet so unknown oids fall through.
    av = db.get_avatar(oid)
    if av is None:
        return

    if bits & P.dynamicObjectProperties_characterTypeVal:
        await send_packet(
            session, P.characterSetupMsg,
            ObjectID(oid), CharacterType(int(av["body_type"])),
            FaceID(int(av["face"])), SkinID(int(av["skin"])),
            HairID(int(av["hair"])), BeardID(int(av["beard"])),
            SideburnsID(int(av["sideburns"])),
        )
    if bits & P.dynamicObjectProperties_characterStatsVal:
        await _send_player_stats(session, av)
    if bits & P.dynamicObjectProperties_characterEquipmentVal:
        await _send_equipment(session, av)

    # If querying a live peer (not self), send a position correction so the
    # requester starts with the peer at their actual current location before
    # the next movement update arrives. Skip self — OwnPlayerCharacter has no
    # updateMovement handler and the client drives its own position locally.
    peer_session = ONLINE.get(oid)
    if peer_session is not None and oid != session.avatar_oid:
        px, py, pz = peer_session.position
        await send_packet(
            session, P.updateMovementMsg,
            ObjectID(oid),
            _F(0.0), _F(0.0), _F(px), _F(py), Heading(peer_session.heading),
        )


# ---------------------------------------------------------------------------
# Account state poll
# ---------------------------------------------------------------------------

@game(P.getAccountStateMsg)
async def _on_account_state(session: Session, reader: ByteBufferReader, serial: int) -> None:
    sub = db.account_subscription(session.username) if session.username else 1
    await send_packet(session, P.accountStateMsg,
                      Long(0), Byte(int(sub)), Byte(0), Byte(0))


@game(P.getAccountingUrlMsg)
async def _on_accounting_url(session: Session, reader: ByteBufferReader, serial: int) -> None:
    await send_packet(session, P.accountingUrlMsg,
                      Serial(serial), String("http://127.0.0.1:8080/accounting"))


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

@game(P.globalChatMsg)
async def _on_global_chat(session: Session, reader: ByteBufferReader, serial: int) -> None:
    channel = int(_Byte.fromDatagram(reader))
    text = _S.fromDatagram(reader).value
    if session.avatar_oid is None:
        return
    # Slash-command interception: messages starting with "/" are handled
    # locally by the server and never broadcast to other players.
    if text.startswith("/"):
        await _dispatch_slash_command(session, text)
        return
    av = db.get_avatar(session.avatar_oid)
    db.log_chat(session.avatar_oid, av["name"], channel, text)
    # Fan out to every connected player (sender included so their UI
    # renders the bubble identically to every observer).
    fields = (ObjectID(session.avatar_oid), Byte(channel), String(text))
    await send_packet(session, P.chatNotificationMsg, *fields)
    await _broadcast_global(session.avatar_oid, P.chatNotificationMsg, *fields)


# ---------------------------------------------------------------------------
# Slash-command dispatcher (in-chat admin/debug commands).
# ---------------------------------------------------------------------------

async def _system_chat(session: Session, message: str) -> None:
    """Echo a system reply back to the issuing player only."""
    if session.avatar_oid is None:
        return
    await send_packet(
        session, P.chatNotificationMsg,
        ObjectID(session.avatar_oid), Byte(0), String(message),
    )


async def _npc_say(session: Session, npc, message: str) -> None:
    """Make ``npc`` speak ``message`` so the bubble appears over them.

    Sent to the issuing player and fanned out to everyone else in the
    same sector so observers see the same speech bubble.
    """
    fields = (ObjectID(int(npc.oid)), Byte(P.CC_SAY[0]), String(message))
    await send_packet(session, P.chatNotificationMsg, *fields)
    await _broadcast_sector(int(npc.sector_id), session.avatar_oid,
                             P.chatNotificationMsg, *fields)


SLASH_COMMANDS: dict[str, "callable"] = {}


def slash_command(name: str):
    """Decorator: register an async function as a `/<name>` chat command.

    The handler is called as ``await fn(session, args)`` where ``args`` is the
    list of whitespace-separated tokens following the command word.
    """
    def _register(fn):
        SLASH_COMMANDS[name] = fn
        return fn
    return _register


_MINIGAME_NAMES = {
    "codecracker":     P.MC_CodeCracker,
    "lockcracker":     P.MC_LockCracker,
    "securityhacker":  P.MC_SecurityHacker,
    "interfacehacker": P.MC_InterfaceHacker,
    "electricity":     P.MC_Electricity,
}


@slash_command("minigame")
async def _slash_command_example(session: Session, args: list[str]) -> None:
    """`/minigame [game] [duration_s] [num_types] [WxH]`

    Enables a minigame on the server for the issuing player.
    ``game`` may be one of: codecracker, lockcracker, securityhacker,
    interfacehacker, electricity (default: codecracker). All other args
    are optional and override the per-game defaults.
    """
    game_name = "codecracker"
    rest = list(args)
    if rest and not rest[0].isdigit() and "x" not in rest[0].lower():
        game_name = rest.pop(0).lower()
    mg_type = _MINIGAME_NAMES.get(game_name)
    if mg_type is None:
        await _system_chat(
            session, "[server] unknown minigame '%s'. Try: %s"
            % (game_name, ", ".join(sorted(_MINIGAME_NAMES))))
        return
    kwargs = {}
    if len(rest) >= 1 and rest[0].isdigit():
        kwargs["duration_s"] = int(rest[0])
    if len(rest) >= 2 and rest[1].isdigit():
        kwargs["num_types"] = int(rest[1])
    if len(rest) >= 3 and "x" in rest[2].lower():
        try:
            w, h = rest[2].lower().split("x", 1)
            kwargs["width"], kwargs["height"] = int(w), int(h)
        except ValueError:
            pass
    g = await minigames.start(send_packet, session, mg_type, **kwargs)
    if g is None:
        await _system_chat(session, "[server] could not start %s (already running?)" % game_name)
        return
    await _system_chat(
        session,
        "[server] minigame enabled: %s (duration=%ds, stoneTypes=%d, board=%dx%d, victory=%d)"
        % (game_name, g.duration_s, g.tuning.num_types,
           g.tuning.width, g.tuning.height, g.tuning.victory_score),
    )


async def _dispatch_slash_command(session: Session, text: str) -> None:
    parts = text[1:].split()
    if not parts:
        return
    cmd, *args = parts
    handler = SLASH_COMMANDS.get(cmd)
    if handler is None:
        await _system_chat(session, "[server] unknown command: /%s" % cmd)
        return
    try:
        await handler(session, args)
    except Exception as exc:
        logging.exception("Slash command /%s failed", cmd)
        await _system_chat(session, "[server] /%s failed: %s" % (cmd, exc))


@game(P.groupChatMsg)
async def _on_group_chat(session: Session, reader: ByteBufferReader, serial: int) -> None:
    text = _S.fromDatagram(reader).value
    if session.avatar_oid is None:
        return
    av = db.get_avatar(session.avatar_oid)
    db.log_chat(session.avatar_oid, av["name"], 2, text)
    await send_packet(
        session, P.groupChatNotificationMsg,
        ObjectID(session.avatar_oid), String(av["name"]), String(text),
    )


@game(P.whisperChatMsg)
async def _on_whisper(session: Session, reader: ByteBufferReader, serial: int) -> None:
    target_oid = int(_O.fromDatagram(reader).getID())
    target_name = _S.fromDatagram(reader).value
    text = _S.fromDatagram(reader).value
    if session.avatar_oid is None:
        return
    av = db.get_avatar(session.avatar_oid)
    db.log_chat(session.avatar_oid, av["name"], 3, text, target=target_name)
    # Echo to sender so it shows up in their own chat window.
    await send_packet(
        session, P.whisperChatNotifiactionMsg,
        ObjectID(session.avatar_oid), String(av["name"]), String(text),
    )
    # Forward to recipient if online.
    other = ONLINE.get(target_oid)
    if other is not None:
        await send_packet(
            other, P.whisperChatNotifiactionMsg,
            ObjectID(session.avatar_oid), String(av["name"]), String(text),
        )


@game(P.gangChatMsg)
async def _on_gang_chat(session: Session, reader: ByteBufferReader, serial: int) -> None:
    text = _S.fromDatagram(reader).value
    if session.avatar_oid is None:
        return
    av = db.get_avatar(session.avatar_oid)
    db.log_chat(session.avatar_oid, av["name"], 4, text)
    fields = (ObjectID(session.avatar_oid), String(av["name"]), String(text))
    await send_packet(session, P.gangChatNotificationMsg, *fields)
    g = db.gang_for(session.avatar_oid)
    if g is None:
        return
    for member_oid in db.gang_members(int(g["gang_id"])):
        if member_oid == session.avatar_oid:
            continue
        peer = ONLINE.get(member_oid)
        if peer is not None:
            await _send_safe(peer, P.gangChatNotificationMsg, *fields)


# ---------------------------------------------------------------------------
# Friends
# ---------------------------------------------------------------------------

@game(P.addToFriendsListMsg)
async def _on_add_friend(session: Session, reader: ByteBufferReader, serial: int) -> None:
    name = _S.fromDatagram(reader).value
    if session.avatar_oid is None:
        await send_reject(session, serial, 0, "no avatar"); return
    other = db.find_avatar_by_name(name)
    if other is None:
        await send_reject(session, serial, 0, f"unknown player {name!r}"); return
    other_oid = int(other["object_id"])
    if other_oid == session.avatar_oid:
        await send_reject(session, serial, 0, "cannot add yourself"); return
    if db.is_friend(session.avatar_oid, other_oid):
        await send_reject(session, serial, 0, f"{other['name']!r} is already on your friends list"); return
    av = db.get_avatar(session.avatar_oid)
    db.add_friend(session.avatar_oid, other_oid, other["name"], int(other["faction"]))
    # Tell the adder: confirmation chat line ("You added X to your friends list").
    await send_packet(session, P.addedToFriendsListMsg, String(av["name"]))
    # Send the adder a fresh friends list so the new entry appears immediately.
    await _send_friends_list(session, av)
    # Tell the target if they're online: "$name has added you to his friends list".
    other_session = ONLINE.get(other_oid)
    if other_session is not None:
        await _send_safe(other_session, P.addedToFriendsListMsg, String(av["name"]))
        # If the target already has the adder on their list, refresh it so the
        # adder's online status and location update immediately.
        if db.is_friend(other_oid, session.avatar_oid):
            other_av = db.get_avatar(other_oid)
            if other_av is not None:
                await _send_friends_list(other_session, other_av)


@game(P.removeFromFriendsListMsg)
async def _on_remove_friend(session: Session, reader: ByteBufferReader, serial: int) -> None:
    friend_oid = int(_O.fromDatagram(reader).getID())
    if session.avatar_oid is None:
        return
    db.remove_friend(session.avatar_oid, friend_oid)
    av = db.get_avatar(session.avatar_oid)
    await _send_friends_list(session, av)
    # If the removed friend has us on their list, refresh theirs too so our
    # online status clears from their view immediately.
    other_session = ONLINE.get(friend_oid)
    if other_session is not None and db.is_friend(friend_oid, session.avatar_oid):
        other_av = db.get_avatar(friend_oid)
        if other_av is not None:
            await _send_friends_list(other_session, other_av)


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------

@game(P.invitePlayerToGroupMsg)
async def _on_invite_group(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _O.fromDatagram(reader)
    # Without group state we just confirm a one-person group.
    if session.avatar_oid is not None:
        await send_packet(session, P.groupDescriptionMsg,
                          Serial(serial), [ObjectID(session.avatar_oid)])


@game(P.leaveGroupMsg)
async def _on_leave_group(session: Session, reader: ByteBufferReader, serial: int) -> None:
    await send_packet(session, P.groupDescriptionMsg, Serial(serial), [])


@game(P.kickPlayerFromGroupMsg)
async def _on_kick_group(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _O.fromDatagram(reader)
    await send_packet(session, P.groupDescriptionMsg,
                      Serial(serial),
                      [ObjectID(session.avatar_oid)] if session.avatar_oid else [])


# ---------------------------------------------------------------------------
# Gangs
# ---------------------------------------------------------------------------

@game(P.createGangMsg)
async def _on_create_gang(session: Session, reader: ByteBufferReader, serial: int) -> None:
    name = _S.fromDatagram(reader).value
    if session.avatar_oid is None:
        await send_reject(session, serial, 0, "no avatar"); return
    gang_id = db.create_gang(name, session.avatar_oid)
    if gang_id is None:
        await send_reject(session, serial, 0, "gang name taken"); return
    await send_ack(session, serial)
    members = [ObjectID(o) for o in db.gang_members(gang_id)]
    await send_packet(session, P.gangDescriptionMsg, Serial(serial), String(name), members)


@game(P.invitePlayerToGangMsg)
async def _on_invite_gang(session: Session, reader: ByteBufferReader, serial: int) -> None:
    other_oid = int(_O.fromDatagram(reader).getID())
    if session.avatar_oid is None:
        return
    g = db.gang_for(session.avatar_oid)
    if g is None:
        await send_reject(session, serial, 0, "no gang"); return
    db.gang_add(int(g["gang_id"]), other_oid)
    members = [ObjectID(o) for o in db.gang_members(int(g["gang_id"]))]
    await send_packet(session, P.gangDescriptionMsg,
                      Serial(serial), String(g["name"]), members)


@game(P.leaveGangMsg)
async def _on_leave_gang(session: Session, reader: ByteBufferReader, serial: int) -> None:
    if session.avatar_oid is None:
        return
    g = db.gang_for(session.avatar_oid)
    if g is not None:
        db.gang_remove(int(g["gang_id"]), session.avatar_oid)
    await send_packet(session, P.gangDescriptionMsg, Serial(serial), String(""), [])


@game(P.kickPlayerFromGangMsg)
async def _on_kick_gang(session: Session, reader: ByteBufferReader, serial: int) -> None:
    other_oid = int(_O.fromDatagram(reader).getID())
    if session.avatar_oid is None:
        return
    g = db.gang_for(session.avatar_oid)
    if g is None:
        return
    db.gang_remove(int(g["gang_id"]), other_oid)
    members = [ObjectID(o) for o in db.gang_members(int(g["gang_id"]))]
    await send_packet(session, P.gangDescriptionMsg,
                      Serial(serial), String(g["name"]), members)


# ---------------------------------------------------------------------------
# Inventory / vendor
# ---------------------------------------------------------------------------

@game(P.moveItemMsg)
async def _on_move_item(session: Session, reader: ByteBufferReader, serial: int) -> None:
    src_bag  = int(BagID.fromDatagram(reader));  src_slot = int(SlotID.fromDatagram(reader))
    _Byte.fromDatagram(reader)  # quantity / flags
    dst_bag  = int(BagID.fromDatagram(reader));  dst_slot = int(SlotID.fromDatagram(reader))
    if session.avatar_oid is None:
        await send_reject(session, serial, 0, "no avatar"); return
    if dst_bag == 99:  # BISpecial_Delete
        if not db.remove_item(session.avatar_oid, src_bag, src_slot):
            await send_reject(session, serial, 0, "no source item"); return
        await send_packet(session, P.placeNoneItemMsg,
                          Serial(serial), BagID(src_bag), SlotID(src_slot))
        return
    if not db.move_item(session.avatar_oid, src_bag, src_slot, dst_bag, dst_slot):
        await send_reject(session, serial, 0, "move failed"); return
    await send_packet(session, P.exchangeBagItemsMsg,
                      Serial(serial), BagID(src_bag), SlotID(src_slot),
                      BagID(dst_bag), SlotID(dst_slot))


@game(P.takeLootMsg)
async def _on_take_loot(session: Session, reader: ByteBufferReader, serial: int) -> None:
    slot = int(SlotID.fromDatagram(reader))
    loot = session.extra.get("loot")
    if not loot or loot.get("pending") or slot not in loot["slots"] or session.avatar_oid is None:
        await send_reject(session, serial, 0, "nothing there")
        return
    free_slot = db.first_empty_slot(session.avatar_oid, bag_id=P.BI_MainBag)
    if free_slot is None:
        await send_reject(session, serial, 0, "bag full")
        await _system_chat(session, "Your bag is full.")
        return
    it = loot["slots"].pop(slot)
    db.add_item(session.avatar_oid, bag_id=P.BI_MainBag, slot_id=free_slot,
                item_type=int(it.get("item_type", P.IT_VALUABLE)), stable_id=int(it.get("stable_id", 0)),
                icon_id=int(it.get("icon_id", 0)), rarity=int(it.get("rarity", 3)),
                price=int(it.get("price", 0)), is_new=True)
    # the answer itself places the item; the client removes the loot slot
    # (ItemFactory.handleTakeLootAnswers) and re-dispatches the placement.
    await send_packet(session, P.placeValuableItemMsg, Serial(serial), BagID(P.BI_MainBag), SlotID(free_slot),
                      *_valuable_fields(it))
    if not loot["slots"]:
        await _finish_loot(session)


@game(P.closeLootWindowMsg)
async def _on_close_loot(session: Session, reader: ByteBufferReader, serial: int) -> None:
    await send_packet(session, P.abortLootMsg)
    await _finish_loot(session)


@game(P.buyItemMsg)
async def _on_buy(session: Session, reader: ByteBufferReader, serial: int) -> None:
    """Buy a single item from the currently open vendor bag.

    Wire format: ``buyItemMsg`` body = ``[SlotID]`` — the slot inside the
    vendor bag that the player clicked. We resolve it back to the catalog
    entry by remembering which NPC opened the dialog (the most recent
    vendor click goes through ``_on_obj_action`` above and stashes the
    title on ``session.last_vendor_title``).

    On success: deduct the price, append the item to the player's first
    free slot in BI_MainBag, send ``placeValuableItemMsg`` so the bag UI
    updates, then ``accountStateMsg`` so the cash counter ticks down.
    """
    slot = int(SlotID.fromDatagram(reader))
    if session.avatar_oid is None:
        await send_reject(session, serial, 0, "no avatar"); return
    title = int(getattr(session, "last_vendor_title", 0) or 0)
    item = vendor_catalog.item_at_slot(title, slot)
    if item is None:
        await send_reject(session, serial, 0, "no such item")
        return
    price = int(item.get("price", 0))
    cash = db.adjust_cash(session.avatar_oid, 0)
    if cash < price:
        await send_reject(session, serial, 0, "not enough cash")
        await _system_chat(session, "You can't afford that.")
        return
    free_slot = db.first_empty_slot(session.avatar_oid, P.BI_MainBag)
    if free_slot is None:
        await send_reject(session, serial, 0, "bag full")
        await _system_chat(session, "Your bag is full.")
        return
    new_cash = db.adjust_cash(session.avatar_oid, -price)
    db.add_item(
        session.avatar_oid,
        bag_id=P.BI_MainBag, slot_id=free_slot,
        item_type=int(item.get("item_type", P.IT_VALUABLE)),
        stable_id=int(item.get("stable_id", 0)),
        icon_id=int(item.get("icon_id", 0)),
        rarity=int(item.get("rarity", 3)),
        price=price,
        is_new=True,
    )
    # Mirror the new item to the client. placeValuableItemMsg body =
    # ``_placeItemHeader + _itemCommonPart`` (no specific suffix for
    # IT_VALUABLE).
    from client.libs.network.ProtocolDatatypes import (
        Price as _Price, CoinPrice as _CoinPrice,
        RequiredSkill as _ReqSkill, Stacking as _Stack, Rarity as _Rarity,
        IsQuestRelevant as _IsQR, Binding as _Binding,
        IsBound as _IsBound, IsLocked as _IsLocked,
        IsPlaceHolder as _IsPH, IsNew as _IsNew, IconID as _IconID,
    )
    await send_packet(
        session, P.placeValuableItemMsg,
        Serial(serial), BagID(P.BI_MainBag), SlotID(free_slot),
        _SID(int(item.get("stable_id", 0))),
        _Price(price), _CoinPrice(0), _ReqSkill(1), _Stack(1),
        _Rarity(int(item.get("rarity", 3))),
        _IsQR(False), _Binding(0), _IsBound(False), _IsLocked(False),
        _IsPH(False), _IsNew(True), _IconID(int(item.get("icon_id", 0))),
        [],
    )
    sub = db.account_subscription(session.username or "")
    await send_packet(session, P.accountStateMsg,
                      Long(int(new_cash)), Byte(int(sub)), Byte(0), Byte(0))


@game(P.sellItemMsg)
async def _on_sell(session: Session, reader: ByteBufferReader, serial: int) -> None:
    bag = int(BagID.fromDatagram(reader))
    slot = int(SlotID.fromDatagram(reader))
    if session.avatar_oid is None:
        await send_reject(session, serial, 0, "no avatar"); return
    row = db.item_at(session.avatar_oid, bag, slot)
    if row is None:
        await send_reject(session, serial, 0, "no item"); return
    price = int(row["price"]) or 1
    db.remove_item(session.avatar_oid, bag, slot)
    new_cash = db.adjust_cash(session.avatar_oid, price)
    # Slot is now empty.
    await send_packet(session, P.placeNoneItemMsg,
                      Serial(serial), BagID(bag), SlotID(slot))
    sub = db.account_subscription(session.username or "")
    await send_packet(session, P.accountStateMsg,
                      Long(int(new_cash)), Byte(int(sub)), Byte(0), Byte(0))


@game(P.closeVendorMsg)
async def _on_close_vendor(session: Session, reader: ByteBufferReader, serial: int) -> None:
    await send_packet(session, P.abortVendorMsg, Serial(serial))


@game(P.initiateTradeMsg)
async def _on_initiate_trade(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _O.fromDatagram(reader)
    await _system_chat(session, "Player-to-player trading isn't open yet.")


@game(P.beginEasyBuyMsg)
async def _on_easy_buy(session: Session, reader: ByteBufferReader, serial: int) -> None:
    await send_packet(session, P.abortVendorMsg, Serial(serial))
    await _system_chat(session, "Easy-buy vendor isn't stocked yet.")


@game(P.useToolbagItemMsg)
async def _on_use_tool(session: Session, reader: ByteBufferReader, serial: int) -> None:
    tool_byte = int(_Byte.fromDatagram(reader))
    _Int.fromDatagram(reader)  # tool param / inventory ref
    if await minigames.use_tool(send_packet, session, serial, tool_byte):
        return
    await send_reject(session, serial, 0, "no active minigame")


# ---------------------------------------------------------------------------
# Quests
# ---------------------------------------------------------------------------

@game(P.questAcceptedMsg)
async def _on_quest_accepted(session: Session, reader: ByteBufferReader, serial: int) -> None:
    qid = int(QuestID.fromDatagram(reader))
    if session.avatar_oid is None or quests.get(qid) is None:
        await send_reject(session, serial, 0, "unknown quest"); return
    db.accept_quest(session.avatar_oid, qid)
    await send_ack(session, serial)
    # Objective-less quests advance straight to ReadyForCompletion; quests
    # with objectives start InProgress and are driven by _fire_objective_event.
    desc = _quest_desc(session.avatar_oid, qid)
    await send_packet(session, P.questLogMsg, [desc])
    await _refresh_npc_categories(session)
    await _send_world_objects(session)
    # a step may already be satisfied (e.g. accepted inside the target sector)
    await _fire_objective_event(session, "enter_sector", session.sector_id)


@game(P.cancelQuestMsg)
async def _on_quest_cancel(session: Session, reader: ByteBufferReader, serial: int) -> None:
    qid = int(QuestID.fromDatagram(reader))
    if session.avatar_oid is not None:
        db.cancel_quest(session.avatar_oid, qid)
    await send_ack(session, serial)
    await send_packet(session, P.questFinishedMsg, QuestID(qid), _B(False))
    await _refresh_npc_categories(session)


@game(P.questCompletionMsg)
async def _on_quest_complete(session: Session, reader: ByteBufferReader, serial: int) -> None:
    qid = int(QuestID.fromDatagram(reader))
    chosen_reward_sid = int(_SID.fromDatagram(reader))
    _O.fromDatagram(reader)  # NPC oid
    qd = quests.get(qid)
    if session.avatar_oid is None or qd is None:
        await send_reject(session, serial, 0, "unknown quest"); return
    if _quest_state_map(session.avatar_oid).get(qid) != P.QS_ReadyForCompletion:
        await send_reject(session, serial, 0, "quest objectives not finished"); return

    # Cash reward.
    cash_delta = quests.cash_reward(qid)
    new_cash = db.adjust_cash(session.avatar_oid, cash_delta) if cash_delta else 0

    # Fixed reward items.
    for it in quests.reward_items(qid):
        slot = db.first_empty_slot(session.avatar_oid, bag_id=1)
        if slot is None:
            break
        db.add_item(session.avatar_oid, bag_id=1, slot_id=slot,
                    item_type=int(it.get("item_type", 5)),
                    stable_id=int(it.get("stable_id", 0)),
                    icon_id=int(it.get("icon_id", 0)),
                    rarity=int(it.get("rarity", 3)),
                    price=int(it.get("price", 0)),
                    is_new=True)

    # One-of choice reward.
    for it in quests.choice_rewards(qid):
        if int(it.get("stable_id", 0)) != chosen_reward_sid:
            continue
        slot = db.first_empty_slot(session.avatar_oid, bag_id=1)
        if slot is not None:
            db.add_item(session.avatar_oid, bag_id=1, slot_id=slot,
                        item_type=int(it.get("item_type", 5)),
                        stable_id=int(it.get("stable_id", 0)),
                        icon_id=int(it.get("icon_id", 0)),
                        rarity=int(it.get("rarity", 3)),
                        price=int(it.get("price", 0)),
                        is_new=True)
        break

    db.cancel_quest(session.avatar_oid, qid)
    await send_ack(session, serial)
    await send_packet(session, P.questFinishedMsg, QuestID(qid), _B(True))
    # Auto-accept the chained follow-up quest, if any.
    nxt = quests.next_quest(qid)
    if nxt is not None and quests.get(nxt) is not None:
        db.accept_quest(session.avatar_oid, nxt)
        ndesc = _quest_desc(session.avatar_oid, nxt)
        if ndesc is not None:
            await send_packet(session, P.questLogMsg, [ndesc])
    await _refresh_npc_categories(session)
    if cash_delta:
        sub = db.account_subscription(session.username or "")
        await send_packet(session, P.accountStateMsg,
                          Long(int(new_cash)), Byte(int(sub)), Byte(0), Byte(0))


@game(P.requestTrackedQuestMsg)
async def _on_track_quest(session: Session, reader: ByteBufferReader, serial: int) -> None:
    qid = int(QuestID.fromDatagram(reader))
    await send_packet(session, P.ackTrackedQuestMsg, QuestID(qid))


@game(P.tellIfClientAutoTracksQuestsMsg)
async def _on_auto_track(session: Session, reader: ByteBufferReader, serial: int) -> None:
    on = bool(_B.fromDatagram(reader).value)
    if session.avatar_oid is not None:
        db.update_auto_track_quests(session.avatar_oid, on)


@game(P.rejectOpenDialogMsg)
async def _on_reject_dialog(session: Session, reader: ByteBufferReader, serial: int) -> None:
    Serial.fromDatagram(reader)


# ---------------------------------------------------------------------------
# Title / tutorial / personal misc
# ---------------------------------------------------------------------------

@game(P.chooseTitleMsg)
async def _on_choose_title(session: Session, reader: ByteBufferReader, serial: int) -> None:
    title_id = int(_SID.fromDatagram(reader))
    if session.avatar_oid is not None:
        db.update_title(session.avatar_oid, title_id)
        # Re-stream stats to every peer in the sector so the new title
        # shows up over their head.
        av = db.get_avatar(session.avatar_oid)
        if av is not None:
            for peer in _sector_peers(session.sector_id, exclude_oid=session.avatar_oid):
                await _send_player_stats(peer, av)
    await send_ack(session, serial)


@game(P.clientFinishedTutorialMsg)
async def _on_finished_tutorial(session: Session, reader: ByteBufferReader, serial: int) -> None:
    if session.avatar_oid is not None:
        db.update_finished_tutorial(session.avatar_oid, True)
    await send_ack(session, serial)


# ---------------------------------------------------------------------------
# Stars / hearts / challenges
# ---------------------------------------------------------------------------

@game(P.giveStarMsg)
async def _on_give_star(session: Session, reader: ByteBufferReader, serial: int) -> None:
    target_oid = int(_O.fromDatagram(reader).getID())
    target = ONLINE.get(target_oid)
    if target is not None:
        await send_packet(
            target, P.updateCoolnessPointsMsg,
            Int(1), ProgressInt(0, 100),
            ObjectID(session.avatar_oid or 0),
        )
    # Acknowledge to sender so the local UI can dismiss its waiting state.
    await send_ack(session, serial)


@game(P.revokeStarMsg)
async def _on_revoke_star(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _O.fromDatagram(reader)
    await send_ack(session, serial)


@game(P.giveHeartMsg)
async def _on_give_heart(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _O.fromDatagram(reader)
    await send_ack(session, serial)


@game(P.challengeMsg)
async def _on_challenge(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _O.fromDatagram(reader)
    await send_reject(session, serial, 0, "duels disabled")


@game(P.cancelAgreementMsg)
async def _on_cancel_agreement(session: Session, reader: ByteBufferReader, serial: int) -> None:
    await send_packet(session, P.cancelAgreementNotificationMsg)


@game(P.acceptAgreementMsg)
async def _on_accept_agreement(session: Session, reader: ByteBufferReader, serial: int) -> None:
    await send_ack(session, serial)


# ---------------------------------------------------------------------------
# Looking for players
# ---------------------------------------------------------------------------

@game(P.lookingForPlayersMsg)
async def _on_lfp(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _Byte.fromDatagram(reader); _SID.fromDatagram(reader); _S.fromDatagram(reader)
    # Reply with currently-online players (excluding self).
    players = []
    for oid, sess in ONLINE.items():
        if oid == session.avatar_oid:
            continue
        av = db.get_avatar(oid)
        if av is None:
            continue
        players.append((
            ObjectID(oid), String(av["name"]), Byte(int(av["skill_level"])),
            String(""),
        ))
    await send_packet(session, P.playersFoundMsg, Serial(serial), players)


@game(P.whoIsLookingMsg)
async def _on_who_looking(session: Session, reader: ByteBufferReader, serial: int) -> None:
    _Byte.fromDatagram(reader)
    players = []
    for oid, sess in ONLINE.items():
        if oid == session.avatar_oid:
            continue
        av = db.get_avatar(oid)
        if av is None:
            continue
        players.append((
            ObjectID(oid), String(av["name"]),
            Byte(int(av["skill_level"])),
            StableID(int(av["faction"])),
            String(""),
        ))
    await send_packet(session, P.playersLookingMsg, Serial(serial), players)


# ---------------------------------------------------------------------------
# Misc small handlers
# ---------------------------------------------------------------------------

@game(P.miniGameAbortMsg)
async def _on_mg_abort(session, reader, serial):
    await minigames.abort(send_packet, session)

@game(P.miniGameInitAckMsg)
async def _on_mg_init_ack(session, reader, serial):
    g = minigames.get_active(session.avatar_oid)
    if g is None:
        return
    g.init_acked = True
    await minigames.start_timer(send_packet, session)
    await send_packet(session, P.miniGameScoreMsg, Int(0))
    await send_packet(session, P.miniGameTimeLeftMsg, _Short(g.duration_s))
    # Kick off Electricity's initial flow animation now that the client
    # has its board ready.
    if g.game_type == P.MC_Electricity:
        await minigames.electricity_start_flow(send_packet, session)

@game(P.miniGameInfoScreenAckMsg)
async def _on_mg_info_ack(session, reader, serial):
    g = minigames.get_active(session.avatar_oid)
    if g is None:
        return
    g.info_acked = True
    await minigames.send_init(send_packet, session)

@game(P.miniGameStageAckMsg)
async def _on_mg_stage_ack(session, reader, serial):
    # Client cleared its board after a stage-complete; regenerate and
    # re-send *InitMsg* for the next stage (or finish if it was the last).
    await minigames.next_stage(send_packet, session)

@game(P.chooseMinigameRequestMsg)
async def _on_choose_mg(session, reader, serial):
    mg_type = int(_Byte.fromDatagram(reader))
    await send_ack(session, serial)
    if mg_type == 0:
        mg_type = P.MC_CodeCracker
    await minigames.start(send_packet, session, mg_type)

@game(P.chooseCashRequestMsg)
async def _on_choose_cash(session, reader, serial):
    _Int.fromDatagram(reader); await send_ack(session, serial)

@game(P.answerQueryMsg)
async def _on_answer_query(session, reader, serial):
    _Int.fromDatagram(reader); await send_ack(session, serial)

@game(P.playerBusyMsg)
async def _on_player_busy(session, reader, serial): pass


# Minigame input messages — without a running minigame state machine we
# just silently absorb them so the client doesn't see protocol errors.
@game(P.codeCrackerSwapRequestMsg)
async def _on_cc_swap(session, reader, serial):
    # codeCrackerSwapRequestMsg = [Byte idx_a, Byte idx_b, MD5 boardHash]
    idx_a = int(_Byte.fromDatagram(reader))
    idx_b = int(_Byte.fromDatagram(reader))
    try:
        from client.libs.network.ProtocolDatatypes import MD5 as _MD5
        _MD5.fromDatagram(reader)
    except Exception:
        pass
    await minigames.codecracker_swap(send_packet, session, idx_a, idx_b)

@game(P.codeCrackerRequestHintMsg)
async def _on_cc_hint(session, reader, serial):
    # Reply with an empty hint effect ack so the client unblocks the UI.
    await send_packet(session, P.codeCrackerHintEffectAckMsg,
                      Serial(serial), Array([]))

@game(P.lockCrackerClickMsg)
async def _on_lc_click(session, reader, serial):
    # lockCrackerClickMsg = [Byte clickIndex, MD5]
    click_index = int(_Byte.fromDatagram(reader))
    try:
        from client.libs.network.ProtocolDatatypes import MD5 as _MD5
        _MD5.fromDatagram(reader)
    except Exception:
        pass
    await minigames.lockcracker_click(send_packet, session, click_index)

@game(P.lockCrackerMoveColumnMsg)
async def _on_lc_move(session, reader, serial):
    # lockCrackerMoveColumnMsg = [Byte startColumn, Byte endColumn,
    #                             SignedByte yOffset, MD5]
    start_col = int(_Byte.fromDatagram(reader))
    end_col   = int(_Byte.fromDatagram(reader))
    y_offset  = int(_SByte.fromDatagram(reader))
    try:
        from client.libs.network.ProtocolDatatypes import MD5 as _MD5
        _MD5.fromDatagram(reader)
    except Exception:
        pass
    await minigames.lockcracker_move_column(send_packet, session,
                                            start_col, end_col, y_offset)

@game(P.securityHackerPlaceStoneMsg)
async def _on_sh_place(session, reader, serial):
    # securityHackerPlaceStoneMsg = [Byte cellIndex, Byte stoneType]
    cell_idx = int(_Byte.fromDatagram(reader))
    stone_type = int(_Byte.fromDatagram(reader))
    await minigames.securityhacker_place(send_packet, session, cell_idx, stone_type)

@game(P.interfaceHackerPlaceStoneMsg)
async def _on_ih_place(session, reader, serial):
    # interfaceHackerPlaceStoneMsg = [Byte placeIndex, Byte numRightRotations, MD5]
    place_idx = int(_Byte.fromDatagram(reader))
    rotations = int(_Byte.fromDatagram(reader))
    try:
        from client.libs.network.ProtocolDatatypes import MD5 as _MD5
        _MD5.fromDatagram(reader)
    except Exception:
        pass
    await minigames.interfacehacker_place(send_packet, session, place_idx, rotations)

@game(P.electricityMoveChipMsg)
async def _on_el_move(session, reader, serial):
    # electricityMoveChipMsg = [Byte fromCellIdx, Byte toCellIdx]
    src = int(_Byte.fromDatagram(reader))
    dst = int(_Byte.fromDatagram(reader))
    await minigames.electricity_move_chip(send_packet, session, src, dst)


@game(P.logoutMsg)
async def _on_logout(session: Session, reader: ByteBufferReader, serial: int) -> None:
    if session.avatar_oid is not None:
        await minigames.abort(send_packet, session)
        # Tell sector peers we're gone before we forget where we were.
        await _announce_leave(session, has_logged_out=True)
        _sector_set(session.sector_id).discard(session)
        ONLINE.pop(session.avatar_oid, None)
        db.set_friend_online(session.avatar_oid, False)
        # Refresh friends-of-this-player so their online indicator clears.
        for peer in list(ONLINE.values()):
            if peer.avatar_oid is None:
                continue
            peer_av = db.get_avatar(peer.avatar_oid)
            if peer_av is not None and any(
                int(r["friend_oid"]) == session.avatar_oid
                for r in db.friends_of(peer.avatar_oid)
            ):
                await _send_friends_list(peer, peer_av)
    logging.info("[game] logout user=%r oid=%s",
                 session.username, session.avatar_oid)


# ---------------------------------------------------------------------------
# Connection loop
# ---------------------------------------------------------------------------

async def _handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    peer = writer.get_extra_info("peername")
    session = Session(writer=writer, peer=str(peer))
    logging.info("[game] connection from %s", peer)
    try:
        while True:
            try:
                payload = await read_frame(reader)
            except asyncio.IncompleteReadError:
                logging.info("[game] %s disconnected", peer)
                return
            if payload is None:
                return
            keep = await dispatch(session, payload, GAME_HANDLERS, "game")
            if not keep:
                return
    except ConnectionError as exc:
        logging.info("[game] %s connection error: %s", peer, exc)
    except Exception:
        logging.exception("[game] handler crashed for %s", peer)
    finally:
        if session.avatar_oid is not None:
            g = minigames.ACTIVE_GAMES.pop(session.avatar_oid, None)
            if g is not None and g.timer_task is not None:
                g.timer_task.cancel()
            # Best-effort despawn for peers if the client dropped without
            # sending logoutMsg.
            try:
                await _announce_leave(session, has_logged_out=True)
            except Exception:
                logging.debug("[game] disconnect-despawn failed", exc_info=True)
            _sector_set(session.sector_id).discard(session)
            ONLINE.pop(session.avatar_oid, None)
            try:
                db.set_friend_online(session.avatar_oid, False)
                for peer in list(ONLINE.values()):
                    if peer.avatar_oid is None:
                        continue
                    peer_av = db.get_avatar(peer.avatar_oid)
                    if peer_av is not None and any(
                        int(r["friend_oid"]) == session.avatar_oid
                        for r in db.friends_of(peer.avatar_oid)
                    ):
                        await _send_friends_list(peer, peer_av)
            except Exception:
                pass
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def start() -> asyncio.base_events.Server:
    db.init_db()
    world_npcs.load_portals()
    world_npcs.load_scene_metadata()
    quests.load_quests()
    objectives.load_world_objects()
    minigames.on_finished = _on_minigame_finished
    srv = await asyncio.start_server(
        _handle_client,
        config.GAME_HOST,
        config.GAME_PORT,
        reuse_address=config.SERVER_REUSE_ADDRESS,
        reuse_port=config.SERVER_REUSE_PORT,
    )
    sockets = ", ".join(str(s.getsockname()) for s in srv.sockets)
    logging.info("[game] game server listening on %s", sockets)
    return srv
