"""Master / login asyncio server.

Speaks the master-server side of the protocol:

* version handshake (``clientVersionMsg``)
* account create / use existing
* avatar list / create / delete / select
* lease handoff to the game server (``switchToServerMsg``)

All persistent state lives in :mod:`server.db`.
"""

from __future__ import annotations

import asyncio
import logging

from proto.libs.activator._activator_impl import (
    ByteBufferReader,
    read_frame,
)

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    String as _S,
    ObjectID as _O,
    Boolean as _B,
    StableID as _SID,
    Byte as _Byte,
    Int as _Int,
    ResourceID as _RID,
)

from server import config, db
from server.handlers import (
    Session,
    MASTER_HANDLERS,
    master,
    dispatch,
    send_packet,
    send_ack,
    send_reject,
)
from server.protocol import (
    Int, Byte, String, ObjectID, StableID,
)


def _encode_avatar_row(av) -> tuple:
    """Encode a DB avatar row into the 22-field tuple availableAvatarsMsg expects.

    The trailing 15 ResourceIDs are consumed by ``Customizable.dressSet`` to
    render the avatar preview on the character-selection screen. Order does
    not actually matter — each ID is looked up in ``ClothingRegistry`` which
    knows its own slot — so we simply pack the 8 IDs we persist (face, skin,
    hair, beard, sideburns, shirt, legs, shoes) plus 7 trailing zeros.
    """
    res_ids = [
        int(av["face"]), int(av["skin"]), int(av["hair"]),
        int(av["beard"]), int(av["sideburns"]),
        int(av["shirt_id"]), int(av["legs_id"]), int(av["shoes_id"]),
    ]
    res_ids += [0] * (15 - len(res_ids))
    resources = [_RID(i) for i in res_ids]
    return (
        ObjectID(int(av["object_id"])),
        Byte(int(av["skill_level"])),
        String(av["name"]),
        StableID(int(av["sector_id"])),
        StableID(int(av["faction"])),
        Byte(int(av["body_type"])),
        Byte(int(av["finished_tutorial"])),
        *resources,
    )


async def _send_avatar_list(session: Session) -> None:
    avatars = [_encode_avatar_row(av) for av in db.list_avatars(session.username)]
    logging.info("[master] -> availableAvatarsMsg (%d avatars) for %r",
                 len(avatars), session.username)
    await send_packet(session, P.availableAvatarsMsg, avatars)


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

@master(P.clientVersionMsg)
async def _on_version(session: Session, reader: ByteBufferReader, serial: int) -> None:
    major = reader.readInt(); minor = reader.readInt(); release = reader.readInt()
    logging.info("[master] client version %d.%d.%d -> ack", major, minor, release)
    await send_ack(session, serial)


@master(P.loginMsg)
async def _on_login(session: Session, reader: ByteBufferReader, serial: int) -> None:
    username = _S.fromDatagram(reader).value
    password = _S.fromDatagram(reader).value
    session.username = username

    if not db.account_exists(username):
        db.create_account(username, password or "dev")
        logging.info("[master] auto-created account %r", username)
    elif password and not db.authenticate(username, password):
        logging.warning("[master] bad password for %r", username)
        await send_reject(session, serial, 0, "invalid credentials")
        return

    db.touch_login(username)
    # Don't auto-create avatars: with no resource IDs picked, the preview
    # would render as a featureless base mesh. Leave the list empty so the
    # user goes through the character-customize screen and we capture proper
    # face/skin/hair/clothing IDs via createNewCharacterMsg.
    await _send_avatar_list(session)


@master(P.useExistingAccountMsg)
async def _on_use_existing(session: Session, reader: ByteBufferReader, serial: int) -> None:
    username = _S.fromDatagram(reader).value
    password = _S.fromDatagram(reader).value
    if not db.account_exists(username) or (password and not db.authenticate(username, password)):
        await send_reject(session, serial, 0, "invalid credentials")
        return
    session.username = username
    db.touch_login(username)
    await send_ack(session, serial)
    await _send_avatar_list(session)


@master(P.createAccountMsg)
async def _on_create_account(session: Session, reader: ByteBufferReader, serial: int) -> None:
    username = _S.fromDatagram(reader).value
    password = _S.fromDatagram(reader).value
    email    = _S.fromDatagram(reader).value
    if not db.create_account(username, password, email):
        await send_reject(session, serial, 0, "username taken")
        return
    session.username = username
    await send_ack(session, serial)
    await _send_avatar_list(session)


@master(P.createNewCharacterMsg)
async def _on_create_avatar(session: Session, reader: ByteBufferReader, serial: int) -> None:
    # Wire layout (matches createNewCharacter() in client/libs/network/LoginLogout.py):
    #   String name, StableID faction, Byte bodytype, Boolean playTutorial,
    #   8 ResourceIDs: face, skin, hair, beard, sideburns, shirt, legs, shoes,
    #   String '', StableID(0), Int(0)   (legacy/unused trailers)
    name      = _S.fromDatagram(reader).value
    faction   = int(_SID.fromDatagram(reader))
    body_type = int(_Byte.fromDatagram(reader))
    play_tut  = bool(int(_B.fromDatagram(reader)))
    face      = int(_RID.fromDatagram(reader))
    skin      = int(_RID.fromDatagram(reader))
    hair      = int(_RID.fromDatagram(reader))
    beard     = int(_RID.fromDatagram(reader))
    sideburns = int(_RID.fromDatagram(reader))
    shirt     = int(_RID.fromDatagram(reader))
    legs      = int(_RID.fromDatagram(reader))
    shoes     = int(_RID.fromDatagram(reader))
    try:
        _S.fromDatagram(reader); _SID.fromDatagram(reader); _Int.fromDatagram(reader)
    except Exception:
        pass

    if not session.username:
        await send_reject(session, serial, 0, "not logged in")
        return

    oid = db.create_avatar(
        session.username, name=name or "Player",
        body_type=body_type, faction=faction or 978, title_id=0,
        face=face, skin=skin, hair=hair, beard=beard, sideburns=sideburns,
        shirt=shirt, legs=legs, shoes=shoes,
    )
    if play_tut:
        # Mark NOT-finished tutorial so the game server's tutorialModeMsg
        # forwards the right flag.
        db.update_finished_tutorial(oid, False)
    token = db.issue_lease(session.username, oid)
    logging.info("[master] avatar created oid=%d for %r -> lease %s",
                 oid, session.username, token)
    await send_packet(
        session, P.switchToServerMsg,
        String(config.GAME_HOST), Int(config.GAME_PORT), String(token),
    )


@master(P.selectAvatarMsg)
async def _on_select_avatar(session: Session, reader: ByteBufferReader, serial: int) -> None:
    avatar_oid = int(_O.fromDatagram(reader).getID())
    play_tutorial = reader.readUChar()
    if not session.username:
        await send_reject(session, serial, 0, "not logged in")
        return
    av = db.get_avatar(avatar_oid)
    if av is None or av["username"] != session.username:
        await send_reject(session, serial, 0, "unknown avatar")
        return
    token = db.issue_lease(session.username, avatar_oid)
    logging.info("[master] selectAvatar user=%r oid=%d tutorial=%s lease=%s",
                 session.username, avatar_oid, play_tutorial, token)
    await send_packet(
        session, P.switchToServerMsg,
        String(config.GAME_HOST), Int(config.GAME_PORT), String(token),
    )


@master(P.deleteAvatarMsg)
async def _on_delete_avatar(session: Session, reader: ByteBufferReader, serial: int) -> None:
    avatar_oid = int(_O.fromDatagram(reader).getID())
    av = db.get_avatar(avatar_oid)
    if av is None or av["username"] != (session.username or ""):
        await send_reject(session, serial, 0, "unknown avatar")
        return
    db.delete_avatar(avatar_oid)
    await send_ack(session, serial)
    await _send_avatar_list(session)


@master(P.logoutMsg)
async def _on_logout(session: Session, reader: ByteBufferReader, serial: int) -> None:
    logging.info("[master] logout %r", session.username)


# ---------------------------------------------------------------------------
# Connection loop
# ---------------------------------------------------------------------------

async def _handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    peer = writer.get_extra_info("peername")
    session = Session(writer=writer, peer=str(peer))
    logging.info("[master] connection from %s", peer)
    try:
        while True:
            try:
                payload = await read_frame(reader)
            except asyncio.IncompleteReadError:
                logging.info("[master] %s disconnected", peer)
                return
            if payload is None:
                return
            keep = await dispatch(session, payload, MASTER_HANDLERS, "master")
            if not keep:
                return
    except ConnectionError as exc:
        logging.info("[master] %s connection error: %s", peer, exc)
    except Exception:
        logging.exception("[master] handler crashed for %s", peer)
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def start() -> asyncio.base_events.Server:
    db.init_db()
    srv = await asyncio.start_server(
        _handle_client,
        config.MASTER_HOST,
        config.MASTER_PORT,
        reuse_address=config.SERVER_REUSE_ADDRESS,
        reuse_port=config.SERVER_REUSE_PORT,
    )
    sockets = ", ".join(str(s.getsockname()) for s in srv.sockets)
    logging.info("[master] master/login server listening on %s", sockets)
    return srv
