#!/usr/bin/env python3
"""Headless 7Million protocol bot (master login -> game server), for testing
server features without the Panda3D client.

It speaks the real wire protocol: frames from ``proto.libs.activator``,
message layouts from ``gameclient/client/libs/network/Protocol.py``
(``clientToServer`` to encode, ``serverToClient`` + ``Packet.parsePacket`` to
decode), so every message it prints is exactly what the client would get.

Library use (asyncio)::

    import asyncio, sys; sys.path.insert(0, "tools")
    from server_bot import Bot, P            # P = client Protocol module

    async def main():
        a = Bot("alice", host="127.0.0.1", master_port=23181, verbose=True)
        await a.login(avatar_name="Alice", faction=978)   # creates the avatar if needed
        print(a.oid, a.sector_id, a.position)
        await a.chat("hello world")                       # globalChatMsg (CT_Say)
        await a.move(10, 5)                               # updatePlayerMovementMsg
        s = await a.interact(npc_oid)                     # executeObjectActionMsg (AC_ActivateNPC)
        ans = await a.answer(s)                           # wait for the answer to serial s
        await a.accept_quest(quest_id)                    # questAcceptedMsg
        s = await a.send(P.initiateTradeMsg, P.ObjectID(bob.oid))   # any client->server message
        msg = await a.wait_for(P.startTradeMsg)           # (name, data) of a server message
        a.dump()                                          # print everything received so far
        await a.close()
    asyncio.run(main())

``send(msgID, *fields)`` takes protocol datatypes in descriptor order (lists for
``[..]`` records, tuples for record items) and returns the serial used, so
``await bot.answer(serial)`` returns the matching answer (anything whose first
field is that ``Serial``).  ``wait_for(msg, pred=None, timeout=5)`` consumes
messages from the inbox in arrival order; ``bot.received`` keeps everything.
The bot answers ``queryUserMsg`` automatically when ``auto_answer`` is set
(``bot.auto_answer = 1003`` accepts crew/gang invitations).

CLI (one bot, prints received messages)::

    python3 tools/server_bot.py --user bot1 --avatar Botty --master-port 23181 \\
        --say "hi" --move 12,4 --interact 5001 --accept-quest 30123 --listen 5

    --host H            server host (default 127.0.0.1)
    --master-port N     master/login port (default $SVR_MASTER_PORT or 8181)
    --user/--password   account (auto-created by the dev server)
    --avatar NAME       avatar to select (created if missing); --faction 977|978|979
    --say TEXT          global chat;   --whisper NAME:TEXT
    --move X,Y[,H]      send a movement update
    --interact OID[:ACTION]   executeObjectActionMsg (default action AC_ActivateNPC=2)
    --accept-quest QID  questAcceptedMsg;  --portal OID  activatePortalMsg
    --slash "/cmd ..."  send a chat slash command
    --listen SECONDS    keep printing messages for that long (default 2)
    -q                  only print a summary

Two-bot end-to-end scenarios built on this library: ``tests/e2e_social.py``.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import types
from typing import Any, Callable, List, Optional, Tuple

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "gameclient"))
sys.path.insert(0, _ROOT)
if "dircache" not in sys.modules:
    _dc = types.ModuleType("dircache")
    _dc.listdir = os.listdir
    _dc.opendir = os.listdir
    _dc.annotate = lambda head, lst: None
    sys.modules["dircache"] = _dc
import builtins as _builtins  # noqa: E402
for _n, _v in (("unicode", str), ("basestring", str), ("long", int), ("xrange", range)):
    if not hasattr(_builtins, _n):
        setattr(_builtins, _n, _v)
if "_ActivatorMmo" not in sys.modules:
    from proto.libs.activator import _activator_impl  # noqa: E402
    sys.modules["_ActivatorMmo"] = _activator_impl

from proto.libs.activator._activator_impl import (  # noqa: E402
    ByteBufferReader, ByteBufferWriter, encode_frame, read_frame,
    _CTL_GAME_LOGIN_ACCEPTED, _CTL_GAME_LOGIN_DENIED, _CTL_LOGINACCEPTED, _CTL_LOGINDENIED,
)
from client.libs.network import Protocol as P  # noqa: E402
from client.libs.network import ProtocolDatatypes as T  # noqa: E402
from client.libs.network.Packet import parsePacket  # noqa: E402

# convenience: P.ObjectID etc.
for _name in dir(T):
    if not _name.startswith("_") and not hasattr(P, _name):
        setattr(P, _name, getattr(T, _name))

_CTL = {_CTL_GAME_LOGIN_ACCEPTED: "CTL_GAME_LOGIN_ACCEPTED", _CTL_GAME_LOGIN_DENIED: "CTL_GAME_LOGIN_DENIED",
        _CTL_LOGINACCEPTED: "CTL_LOGIN_ACCEPTED", _CTL_LOGINDENIED: "CTL_LOGIN_DENIED"}


def _write_fields(bw, fields) -> None:
    from server.protocol import _write_fields as wf
    wf(bw, fields)


def msg_name(msg_id) -> str:
    return P.messageIdToString.get(P.MessageID(int(msg_id)), f"msg{int(msg_id)}")


def fmt(v: Any, depth: int = 0) -> str:
    """Compact human-readable rendering of decoded protocol values."""
    if depth > 6:
        return "…"
    if isinstance(v, T.String):
        return repr(v.value)
    if isinstance(v, T.ProgressInt) or isinstance(v, T.ProgressByte):
        return f"{v.current}/{v.maximum}"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{fmt(k)}: {fmt(x, depth + 1)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        inner = ", ".join(fmt(x, depth + 1) for x in v[:12])
        more = f", …+{len(v) - 12}" if len(v) > 12 else ""
        return ("[" if isinstance(v, list) else "(") + inner + more + ("]" if isinstance(v, list) else ")")
    if isinstance(v, T.MD5):
        return str(v)
    if isinstance(v, int):
        return str(int(v))
    return repr(v)


class _Conn:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer

    async def send_payload(self, payload: bytes) -> None:
        self.writer.write(encode_frame(payload))
        await self.writer.drain()

    async def close(self) -> None:
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass


class Bot:
    def __init__(self, user: str, password: str = "dev", host: str = "127.0.0.1",
                 master_port: Optional[int] = None, verbose: bool = False):
        self.user, self.password, self.host = user, password, host
        self.master_port = int(master_port or os.environ.get("SVR_MASTER_PORT", 8181))
        self.verbose = verbose
        self.serial = 1000
        self.oid: Optional[int] = None
        self.sector_id = 0
        self.position = (0.0, 0.0, 0.0)
        self.heading = 0.0
        self.received: List[Tuple[str, Any]] = []
        self.inbox: "asyncio.Queue[Tuple[str, Any]]" = asyncio.Queue()
        self.auto_answer: Optional[int] = None
        self._conn: Optional[_Conn] = None
        self._task: Optional[asyncio.Task] = None
        self._game_accepted = asyncio.Event()

    # --- low level ---------------------------------------------------------
    def _encode(self, msg_id, fields) -> Tuple[bytes, int]:
        self.serial += 1
        bw = ByteBufferWriter()
        bw.writeShort(int(msg_id))
        bw.writeInt(self.serial)
        _write_fields(bw, fields)
        return bw.getBytes(), self.serial

    async def send(self, msg_id, *fields) -> int:
        payload, serial = self._encode(msg_id, fields)
        if self.verbose:
            print(f"[{self.user}] -> {msg_name(msg_id)} #{serial} {fmt(list(fields))}")
        await self._conn.send_payload(payload)
        return serial

    async def _reader_loop(self, conn: _Conn) -> None:
        try:
            while True:
                payload = await read_frame(conn.reader)
                if payload is None:
                    break
                self._on_payload(payload)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.exception("[%s] reader crashed", self.user)
        await self.inbox.put(("<disconnected>", None))

    def _on_payload(self, payload: bytes) -> None:
        if payload and payload[0] in _CTL:
            name = _CTL[payload[0]]
            if payload[0] == _CTL_GAME_LOGIN_ACCEPTED:
                self._game_accepted.set()
            self._push(name, payload[1:])
            return
        try:
            mid, serial, data = parsePacket(ByteBufferReader(payload), P.serverToClient)
        except Exception as exc:
            self._push("<undecodable>", (payload[:2].hex(), repr(exc)))
            return
        if mid is None:
            self._push("<unknown>", payload[:2].hex())
            return
        name = msg_name(mid)
        self._track(name, data)
        self._push(name, data)

    def _track(self, name: str, data) -> None:
        if name == "playerIdMsg":
            self.oid = int(data[0])
        elif name == "enterSectorMsg":
            self.sector_id = int(data[1])
            pos = data[2]
            self.position = (float(pos.getX()), float(pos.getY()), float(pos.getZ()))
            self.heading = float(data[3])
        elif name == "queryUserMsg" and self.auto_answer is not None:
            asyncio.get_running_loop().create_task(self.send(P.answerQueryMsg, T.Int(self.auto_answer)))

    def _push(self, name: str, data) -> None:
        self.received.append((name, data))
        self.inbox.put_nowait((name, data))
        if self.verbose:
            print(f"[{self.user}] <- {name} {fmt(data) if data is not None else ''}")

    async def wait_for(self, msg, pred: Optional[Callable[[Any], bool]] = None, timeout: float = 5.0):
        """Next inbox message named ``msg`` (str or MessageID) matching ``pred``;
        earlier non-matching messages are dropped from the inbox (they stay in
        ``received``)."""
        want = msg if isinstance(msg, str) else msg_name(msg)
        loop = asyncio.get_running_loop()
        end = loop.time() + timeout
        while True:
            left = end - loop.time()
            if left <= 0:
                raise asyncio.TimeoutError(f"{self.user}: no {want} within {timeout}s")
            name, data = await asyncio.wait_for(self.inbox.get(), left)
            if name == want and (pred is None or pred(data)):
                return name, data
            if name == "<disconnected>":
                raise ConnectionError(f"{self.user}: disconnected while waiting for {want}")

    async def answer(self, serial: int, timeout: float = 5.0):
        """The answer message (any name) whose first field is ``Serial(serial)``."""
        loop = asyncio.get_running_loop()
        end = loop.time() + timeout
        while True:
            left = end - loop.time()
            if left <= 0:
                raise asyncio.TimeoutError(f"{self.user}: no answer to #{serial}")
            name, data = await asyncio.wait_for(self.inbox.get(), left)
            if data and isinstance(data, tuple) and isinstance(data[0], T.Serial) and int(data[0]) == serial:
                return name, data

    async def drain(self, seconds: float = 0.3) -> List[Tuple[str, Any]]:
        """Collect everything arriving within ``seconds``."""
        out = []
        loop = asyncio.get_running_loop()
        end = loop.time() + seconds
        while True:
            left = end - loop.time()
            if left <= 0:
                return out
            try:
                out.append(await asyncio.wait_for(self.inbox.get(), left))
            except asyncio.TimeoutError:
                return out

    def seen(self, msg) -> List[Any]:
        want = msg if isinstance(msg, str) else msg_name(msg)
        return [d for n, d in self.received if n == want]

    def dump(self) -> None:
        for n, d in self.received:
            print(f"[{self.user}] {n} {fmt(d) if d is not None else ''}")

    # --- login ------------------------------------------------------------
    async def login(self, avatar_name: Optional[str] = None, faction: int = P.FT_LAWFORD,
                    body_type: int = 0, timeout: float = 10.0) -> int:
        r, w = await asyncio.open_connection(self.host, self.master_port)
        self._conn = _Conn(r, w)
        self._task = asyncio.get_running_loop().create_task(self._reader_loop(self._conn))
        await self.send(P.clientVersionMsg, T.Int(1), T.Int(0), T.Int(0))
        await self.send(P.loginMsg, T.String(self.user), T.String(self.password))
        _, data = await self.wait_for(P.availableAvatarsMsg, timeout=timeout)
        avatars = data[0]
        want = (avatar_name or self.user).lower()
        pick = next((a for a in avatars if a[2].value.lower() == want), None)
        if pick is None:
            R = T.ResourceID
            await self.send(P.createNewCharacterMsg, T.String(avatar_name or self.user), T.StableID(faction),
                            T.Byte(body_type), T.Boolean(False), R(0), R(0), R(0), R(0), R(0), R(0), R(0), R(0),
                            T.String(""), T.StableID(0), T.Int(0))
        else:
            await self.send(P.selectAvatarMsg, T.ObjectID(int(pick[0])), T.Boolean(False))
        _, sw = await self.wait_for(P.switchToServerMsg, timeout=timeout)
        host, port, token = sw[0].value, int(sw[1]), sw[2].value
        self._task.cancel()
        await self._conn.close()
        r, w = await asyncio.open_connection(host if host else self.host, port)
        self._conn = _Conn(r, w)
        self._task = asyncio.get_running_loop().create_task(self._reader_loop(self._conn))
        await self.send(P.leaseLoginMsg, T.String(token))
        await self.wait_for(P.playerIdMsg, timeout=timeout)
        await self.wait_for(P.enterSectorMsg, timeout=timeout)
        return int(self.oid)

    async def close(self, logout: bool = True) -> None:
        if self._conn is None:
            return
        if logout:
            try:
                await self.send(P.logoutMsg)
                await asyncio.sleep(0.1)
            except Exception:
                pass
        if self._task is not None:
            self._task.cancel()
        await self._conn.close()
        self._conn = None

    # --- actions ------------------------------------------------------------
    async def chat(self, text: str, channel: int = P.CT_Say) -> int:
        return await self.send(P.globalChatMsg, T.Byte(channel), T.String(text))

    async def whisper(self, name: str, text: str, oid: int = 0) -> int:
        return await self.send(P.whisperChatMsg, T.ObjectID(oid), T.String(name), T.String(text))

    async def move(self, x: float, y: float, heading: float = 0.0, vx: float = 0.0, vy: float = 0.0) -> int:
        self.position = (x, y, self.position[2])
        return await self.send(P.updatePlayerMovementMsg, T.Float(vx), T.Float(vy), T.Float(x), T.Float(y),
                               T.Heading(heading))

    async def interact(self, oid: int, action: int = P.AC_ActivateNPC) -> int:
        return await self.send(P.executeObjectActionMsg, T.ObjectID(oid), T.Short(action))

    async def accept_quest(self, quest_id: int) -> int:
        return await self.send(P.questAcceptedMsg, T.QuestID(quest_id))

    async def complete_quest(self, quest_id: int, reward_sid: int = 0, npc_oid: int = 0) -> int:
        return await self.send(P.questCompletionMsg, T.QuestID(quest_id), T.StableID(reward_sid), T.ObjectID(npc_oid))

    async def portal(self, portal_oid: int) -> int:
        return await self.send(P.activatePortalMsg, T.ObjectID(portal_oid))

    async def query(self, oid: int, bits: int = 0b1111) -> int:
        return await self.send(P.queryDynamicObjectPropertiesMsg, T.ObjectID(oid), T.Bitfield(bits))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

async def _cli(args) -> None:
    bot = Bot(args.user, args.password, args.host, args.master_port, verbose=not args.q)
    await bot.login(args.avatar, faction=args.faction)
    print(f"[{bot.user}] logged in: oid={bot.oid} sector={bot.sector_id} pos={bot.position}")
    if args.say:
        await bot.chat(args.say)
    if args.slash:
        await bot.chat(args.slash)
    if args.whisper:
        name, _, text = args.whisper.partition(":")
        await bot.whisper(name, text)
    if args.move:
        parts = [float(v) for v in args.move.split(",")]
        await bot.move(parts[0], parts[1], parts[2] if len(parts) > 2 else 0.0)
    if args.interact:
        oid, _, act = args.interact.partition(":")
        await bot.interact(int(oid), int(act) if act else P.AC_ActivateNPC)
    if args.accept_quest:
        await bot.accept_quest(args.accept_quest)
    if args.portal:
        await bot.portal(args.portal)
    await asyncio.sleep(args.listen)
    if args.q:
        from collections import Counter
        print(Counter(n for n, _ in bot.received).most_common())
    await bot.close()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--master-port", type=int, default=None)
    ap.add_argument("--user", default="bot")
    ap.add_argument("--password", default="dev")
    ap.add_argument("--avatar", default=None)
    ap.add_argument("--faction", type=int, default=P.FT_LAWFORD)
    ap.add_argument("--say")
    ap.add_argument("--slash")
    ap.add_argument("--whisper")
    ap.add_argument("--move")
    ap.add_argument("--interact")
    ap.add_argument("--accept-quest", type=int)
    ap.add_argument("--portal", type=int)
    ap.add_argument("--listen", type=float, default=2.0)
    ap.add_argument("-q", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(_cli(args))


if __name__ == "__main__":
    main()
