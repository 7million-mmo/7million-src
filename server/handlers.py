"""Per-message handler registry and dispatch.

Two registries:
  * ``MASTER_HANDLERS`` — handlers usable from the master/login server.
  * ``GAME_HANDLERS``   — handlers usable from the game server.

Each registry maps an int ``msgID`` to an ``async def handler(session, reader, serial)``
function. ``Session`` is the per-connection mutable state container.

The :func:`dispatch` coroutine looks up the handler, falling back to a
generic "ack / silently ignore / reject" policy driven by the client's
``Protocol.allowedAnswersToQuestions`` table when no explicit handler is
registered. That way every msgID in the protocol gets *some* response.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, Optional

from proto.libs.activator._activator_impl import (
    ByteBufferReader,
    encode_frame,
)

from client.libs.network import Protocol as P

from server.protocol import (
    build_packet,
    parse_header,
    Serial,
    StringID,
    String,
    acknowledgedMsg,
)


HandlerFn = Callable[["Session", ByteBufferReader, int], Awaitable[None]]
MASTER_HANDLERS: Dict[int, HandlerFn] = {}
GAME_HANDLERS: Dict[int, HandlerFn] = {}


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

@dataclass(eq=False)
class Session:
    writer: asyncio.StreamWriter
    peer: str = ""
    username: Optional[str] = None
    avatar_oid: Optional[int] = None
    sector_id: int = 0
    position: tuple = (0.0, 0.0, 0.0)
    heading: float = 0.0
    extra: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Registration decorators
# ---------------------------------------------------------------------------

def master(msg) -> Callable[[HandlerFn], HandlerFn]:
    def deco(fn: HandlerFn) -> HandlerFn:
        MASTER_HANDLERS[int(msg)] = fn
        return fn
    return deco


def game(msg) -> Callable[[HandlerFn], HandlerFn]:
    def deco(fn: HandlerFn) -> HandlerFn:
        GAME_HANDLERS[int(msg)] = fn
        return fn
    return deco


# ---------------------------------------------------------------------------
# Wire helpers
# ---------------------------------------------------------------------------

async def send_frame(session: Session, payload: bytes) -> None:
    session.writer.write(encode_frame(payload))
    await session.writer.drain()


async def send_packet(session: Session, msgID, *fields) -> None:
    session.writer.write(build_packet(int(msgID), *fields))
    await session.writer.drain()


async def send_ctl(session: Session, opcode: int, body: bytes = b"") -> None:
    await send_frame(session, bytes((opcode,)) + body)


async def send_ack(session: Session, serial: int) -> None:
    await send_packet(session, P.acknowledgedMsg, Serial(serial))


async def send_reject(session: Session, serial: int,
                      reason_id: int = 0, reason_text: str = "") -> None:
    await send_packet(
        session, P.rejectedMsg,
        Serial(serial), StringID(reason_id), String(reason_text),
    )


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

# Set of messages the protocol explicitly allows to be answered with
# ``acknowledgedMsg``. Anything in this set we'll silently ack when no
# explicit handler is registered. Anything else we'll silently log + ignore
# (or send a generic rejectedMsg if it's listed as needing a reply).
_ACK_FALLBACK = {
    int(req) for req, allowed in P.allowedAnswersToQuestions.items()
    if P.acknowledgedMsg in allowed
}
_REJECT_FALLBACK = {
    int(req) for req, allowed in P.allowedAnswersToQuestions.items()
    if int(req) not in _ACK_FALLBACK and P.rejectedMsg in allowed
}


async def dispatch(session: Session, payload: bytes,
                   handlers: Dict[int, HandlerFn], tag: str) -> bool:
    """Decode one frame and dispatch it. Returns False to drop the connection."""
    if not payload:
        return True
    reader = ByteBufferReader(payload)
    msg_id, serial = parse_header(reader)
    name = P.messageIdToString.get(P.MessageID(msg_id), f"msg{msg_id}")
    logging.info("[%s] recv %s (id=%d serial=%d, %d body bytes)",
                 tag, name, msg_id, serial, reader.remaining())

    handler = handlers.get(msg_id)
    if handler is not None:
        try:
            await handler(session, reader, serial)
        except Exception:
            logging.exception("[%s] handler for %s crashed", tag, name)
        return True

    # No explicit handler. Use the protocol's allowed-answers table to
    # decide a sensible default reply.
    if msg_id in _ACK_FALLBACK:
        await send_ack(session, serial)
    elif msg_id in _REJECT_FALLBACK:
        await send_reject(session, serial, 0, "not implemented")
    else:
        logging.debug("[%s] no handler / no default reply for %s (ignored)", tag, name)
    return True
