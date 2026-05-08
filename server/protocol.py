"""Server-side mirror of the client's network protocol.

We piggy-back on the client's own ``Protocol.py`` and ``ProtocolDatatypes``
modules so message IDs and field layouts can never drift. Importing them
requires ``gameclient/`` to be on ``sys.path`` (the package's
``__main__.py`` arranges this).

This module provides:

* :func:`build_packet` — construct a length-prefixed frame containing a
  full ``[MessageID, Serial, ...body]`` message that the client's
  ``parsePacket`` will accept.
* :func:`parse_header` — peel the (MessageID, Serial) header off an inbound
  ``ByteBufferReader`` so handlers can dispatch on message ID.
"""

from __future__ import annotations

import itertools
import logging
from typing import Any, Tuple

from proto.libs.activator._activator_impl import (
    ByteBufferWriter,
    ByteBufferReader,
    encode_frame,
)

# Pull in every message-ID + descriptor dictionary the client uses.
from client.libs.network import Protocol  # noqa: F401  (re-exported below)
from client.libs.network.ProtocolDatatypes import (  # noqa: F401
    MessageID,
    Serial,
    Int,
    Long,
    Short,
    Byte,
    String,
    ObjectID,
    StableID,
    StringID,
    VariableLength,
    Boolean,
    Bitfield,
    ProgressInt,
)


# Re-export commonly used message IDs.
loginMsg = Protocol.loginMsg
leaseLoginMsg = Protocol.leaseLoginMsg
clientVersionMsg = Protocol.clientVersionMsg
logoutMsg = Protocol.logoutMsg
selectAvatarMsg = Protocol.selectAvatarMsg
createNewCharacterMsg = Protocol.createNewCharacterMsg

acknowledgedMsg = Protocol.acknowledgedMsg
rejectedMsg = Protocol.rejectedMsg
switchToServerMsg = Protocol.switchToServerMsg
availableAvatarsMsg = Protocol.availableAvatarsMsg
playerIdMsg = Protocol.playerIdMsg
characterSetupMsg = Protocol.characterSetupMsg
equipmentMsg = Protocol.equipmentMsg
accountStateMsg = Protocol.accountStateMsg
tutorialModeMsg = Protocol.tutorialModeMsg
enterSectorMsg = Protocol.enterSectorMsg
updateCharacterStatisticsMsg = Protocol.updateCharacterStatisticsMsg
queryDynamicObjectPropertiesMsg = Protocol.queryDynamicObjectPropertiesMsg
updatePlayerMovementMsg = Protocol.updatePlayerMovementMsg
getAccountStateMsg = Protocol.getAccountStateMsg
lookingForPlayersMsg = Protocol.lookingForPlayersMsg


_serial = itertools.count(1)


def next_serial() -> int:
    return next(_serial)


def parse_header(reader: ByteBufferReader) -> Tuple[int, int]:
    """Read the wire header off ``reader``. Returns ``(msgID, serial)``."""
    msg_id = reader.readShort()
    serial = reader.readInt()
    return msg_id, serial


def build_packet(msgID: int, *fields: Any) -> bytes:
    """Build a single full message frame (length-prefix + header + body).

    ``msgID`` is a plain int (positive for server→client messages). Each
    field must be either:
      * an already-constructed ``ProtocolBase`` value (e.g. ``Int(1)``,
        ``String("hi")``); ``toDatagram`` is used to serialize.
      * a Python ``list`` — encoded as ``VariableLength(len)`` followed by
        each element. Elements may themselves be ``ProtocolBase`` values or
        Python tuples (each item of a tuple is serialized in order, which
        matches the descriptor convention for nested record types like the
        avatar entries inside ``availableAvatarsMsg``).
    """
    bw = ByteBufferWriter()
    # Header: MessageID (short, 2 bytes) + Serial (int, 4 bytes)
    bw.writeShort(int(msgID))
    bw.writeInt(next_serial())
    _write_fields(bw, fields)
    payload = bw.getBytes()
    logging.debug("build_packet(%s) %d-byte payload", msgID, len(payload))
    return encode_frame(payload)


def _write_fields(bw: ByteBufferWriter, fields):
    for f in fields:
        # ProtocolBase first: Array/ArrayVL/String etc. subclass list/str,
        # but their own ``toDatagram`` does the correct framing — falling
        # through to the generic list/str branches would mis-encode them.
        if hasattr(f, "toDatagram"):
            f.toDatagram(bw)
        elif isinstance(f, list):
            VariableLength(len(f)).toDatagram(bw)
            for elem in f:
                if hasattr(elem, "toDatagram"):
                    elem.toDatagram(bw)
                elif isinstance(elem, tuple):
                    _write_fields(bw, elem)
                elif isinstance(elem, list):
                    VariableLength(len(elem)).toDatagram(bw)
                    _write_fields(bw, elem)
                elif isinstance(elem, dict):
                    _write_fields(bw, (elem,))
                else:
                    raise TypeError(f"_write_fields: list element {elem!r} has no toDatagram()")
        elif isinstance(f, dict):
            # Tagged-union: {key: (val_field, val_field, ...)} where ``key`` is
            # a ProtocolBase whose wire-encoding selects the value descriptor.
            if len(f) != 1:
                raise TypeError(f"_write_fields: dict field must have exactly one entry, got {f!r}")
            (key, value), = f.items()
            if not hasattr(key, "toDatagram"):
                raise TypeError(f"_write_fields: dict key {key!r} has no toDatagram()")
            key.toDatagram(bw)
            if hasattr(value, "toDatagram"):
                value.toDatagram(bw)
            elif isinstance(value, list):
                VariableLength(len(value)).toDatagram(bw)
                for elem in value:
                    _write_fields(bw, (elem,))
            elif isinstance(value, tuple):
                _write_fields(bw, value)
            else:
                raise TypeError(f"_write_fields: dict value {value!r} has no toDatagram()")
        else:
            raise TypeError(f"build_packet: field {f!r} has no toDatagram()")
