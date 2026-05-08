"""
Pure-Python asyncio replacement for the Win32 ``_ActivatorMmo.pyd`` SWIG
binary that originally backed ``proto.libs.activator.ActivatorMmo``.

This module is shared by both the game client and the asyncio-based server
under ``server/`` so the wire format stays in lockstep.

Wire format (we own both sides, so we pick something simple):
    * Multi-byte integers: big-endian
    * Floats / doubles: big-endian IEEE 754 (struct '>f' / '>d')
    * One ByteBufferWriter ``send()`` becomes one frame:
        ``[uint16 BE length][payload bytes]``
    * Strings (encoded by ``client/libs/network/ProtocolDatatypes.String``):
        ``VariableLength`` (1 or 2 bytes) followed by UTF-8 bytes.

Threading model:
    * Each ``ActivatorBasicClient`` / ``ActivatorGameClient`` owns a
      dedicated daemon thread that runs an ``asyncio`` event loop. The
      loop runs the TCP I/O. Inbound packets become ``ActivatorEvent``
      objects pushed onto a ``queue.Queue`` that the main (Panda3D) thread
      drains via ``hasEventsLeft`` / ``getNextEvent`` / ``fireAllEvents``.
"""

from __future__ import annotations

import asyncio
import logging
import queue
import struct
import threading
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Constants (mirror the original SWIG-exported symbols)
# ---------------------------------------------------------------------------

# Error codes
AEC_BYTEBUFFERUNDERFLOW = 1
AEC_MESAGEQUEUE = 2
AEC_DNSERROR = 3
AEC_P2PEXCEPTION = 4
AEC_NOTIMPLEMENTEDEXCEPTION = 5
AEC_SENDEXCEPTION = 6
AEC_INVALIDARGUMENT = 7
AEC_STATE = 8
AEC_ENCRYPTION = 9
AEC_INVALIDCALL = 10

# Log levels
LOGLEVEL_TRACE = 0
LOGLEVEL_DEBUG = 1
LOGLEVEL_INFO = 2
LOGLEVEL_WARNING = 3
LOGLEVEL_ERROR = 4
LOGLEVEL_FATAL_ERROR = 5
LOGLEVEL_DISABLED = 6

# Basic (Master/Login server) events
BASICEVENT_CONNECT = 100
BASICEVENT_LOGINACCEPTED = 101
BASICEVENT_LOGINDENIED = 102
BASICEVENT_DISCONNECT = 103
BASICEVENT_RECEIVE = 104

# Game server events
GAMEEVENT_CONNECT = 200
GAMEEVENT_LOGINACCEPTED = 201
GAMEEVENT_LOGINDENIED = 202
GAMEEVENT_DISCONNECT = 203
GAMEEVENT_ACTORENTERVISION = 204
GAMEEVENT_ACTORLEAVEVISION = 205
GAMEEVENT_CHANGEINSTANCE = 206
GAMEEVENT_CLIENTRECEIVE = 207
GAMEEVENT_SERVERRECEIVE = 208


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class ActivatorException(Exception):
    """Base class for all Activator errors."""

    def __init__(self, code: int = 0, message: str = ""):
        super().__init__(message or self.__class__.__name__)
        self.code = code
        self.message = message


class ByteBufferUnderflowException(ActivatorException):
    def __init__(self, message: str = "buffer underflow"):
        super().__init__(AEC_BYTEBUFFERUNDERFLOW, message)


class MessageQueueException(ActivatorException):
    def __init__(self, message: str = "message queue error"):
        super().__init__(AEC_MESAGEQUEUE, message)


class DnsResolveException(ActivatorException):
    def __init__(self, message: str = "dns resolve error"):
        super().__init__(AEC_DNSERROR, message)


class P2PException(ActivatorException):
    def __init__(self, message: str = "p2p error"):
        super().__init__(AEC_P2PEXCEPTION, message)


class SendException(ActivatorException):
    def __init__(self, message: str = "send error"):
        super().__init__(AEC_SENDEXCEPTION, message)


class NotImplementedException(ActivatorException):
    def __init__(self, message: str = "not implemented"):
        super().__init__(AEC_NOTIMPLEMENTEDEXCEPTION, message)


class InvalidArgumentException(ActivatorException):
    def __init__(self, message: str = "invalid argument"):
        super().__init__(AEC_INVALIDARGUMENT, message)


class StateException(ActivatorException):
    def __init__(self, message: str = "state error"):
        super().__init__(AEC_STATE, message)


class EncryptionException(ActivatorException):
    def __init__(self, message: str = "encryption error"):
        super().__init__(AEC_ENCRYPTION, message)


class InvalidCallException(ActivatorException):
    def __init__(self, message: str = "invalid call"):
        super().__init__(AEC_INVALIDCALL, message)


# ---------------------------------------------------------------------------
# Byte buffer (reader / writer) — wire format primitives
# ---------------------------------------------------------------------------

class ByteBufferWriter:
    """Pack-only buffer of bytes (big-endian)."""

    __slots__ = ("_buf",)

    def __init__(self):
        self._buf = bytearray()

    # --- introspection -----------------------------------------------------
    def usedSize(self) -> int:
        return len(self._buf)

    def size(self) -> int:
        return len(self._buf)

    def getBytes(self) -> bytes:
        return bytes(self._buf)

    # --- 1-byte ------------------------------------------------------------
    def writeChar(self, value):
        if isinstance(value, (bytes, bytearray)):
            if len(value) != 1:
                raise InvalidArgumentException("writeChar expected 1 byte")
            self._buf += bytes(value)
            return
        v = int(value) & 0xFF
        self._buf += bytes((v,))

    def writeUChar(self, value):
        v = int(value) & 0xFF
        self._buf += bytes((v,))

    writeByte = writeChar
    writeUByte = writeUChar

    # --- 2-byte ------------------------------------------------------------
    def writeShort(self, value):
        self._buf += struct.pack(">h", int(value))

    def writeUShort(self, value):
        self._buf += struct.pack(">H", int(value) & 0xFFFF)

    # --- 4-byte ------------------------------------------------------------
    def writeInt(self, value):
        v = int(value)
        # Allow callers to pass through unsigned 32-bit values (e.g. ObjectID).
        if v > 0x7FFFFFFF:
            v -= 0x1_0000_0000
        self._buf += struct.pack(">i", v)

    def writeUInt(self, value):
        self._buf += struct.pack(">I", int(value) & 0xFFFFFFFF)

    # --- 8-byte ------------------------------------------------------------
    def writeInt64(self, value):
        v = int(value)
        if v > 0x7FFFFFFFFFFFFFFF:
            v -= 0x1_0000_0000_0000_0000
        self._buf += struct.pack(">q", v)

    def writeUInt64(self, value):
        self._buf += struct.pack(">Q", int(value) & 0xFFFFFFFFFFFFFFFF)

    # --- floats ------------------------------------------------------------
    def writeFloat(self, value):
        self._buf += struct.pack(">f", float(value))

    def writeDouble(self, value):
        self._buf += struct.pack(">d", float(value))

    # --- string (length-prefixed by uint8) ---------------------------------
    def writeString256(self, value):
        if isinstance(value, str):
            data = value.encode("utf-8")
        else:
            data = bytes(value)
        if len(data) > 255:
            raise InvalidArgumentException("writeString256 exceeds 255 bytes")
        self._buf.append(len(data))
        self._buf += data

    # --- raw bytes ---------------------------------------------------------
    def writeRaw(self, data):
        self._buf += bytes(data)


class ByteBufferReader:
    """Read primitives off an immutable bytes payload (big-endian)."""

    __slots__ = ("_buf", "_pos")

    def __init__(self, data: bytes = b""):
        self._buf = bytes(data)
        self._pos = 0

    # --- introspection -----------------------------------------------------
    def remaining(self) -> int:
        return len(self._buf) - self._pos

    def size(self) -> int:
        return len(self._buf)

    def getBytes(self) -> bytes:
        return self._buf

    def resetPosition(self) -> None:
        self._pos = 0

    # --- helpers -----------------------------------------------------------
    def _take(self, n: int) -> bytes:
        if self.remaining() < n:
            raise ByteBufferUnderflowException(
                f"requested {n} bytes but only {self.remaining()} remaining"
            )
        chunk = self._buf[self._pos : self._pos + n]
        self._pos += n
        return chunk

    # --- 1-byte ------------------------------------------------------------
    def readChar(self) -> int:
        # Returns int (0..255). The legacy SWIG impl returned a single-char
        # str; in Py3 callers want an int they can hand to bytes(...) or
        # accumulate via bytearray.append.
        return self._take(1)[0]

    def readUChar(self) -> int:
        return self._take(1)[0]

    readByte = readChar
    readUByte = readUChar

    # --- 2-byte ------------------------------------------------------------
    def readShort(self) -> int:
        return struct.unpack(">h", self._take(2))[0]

    def readUShort(self) -> int:
        return struct.unpack(">H", self._take(2))[0]

    # --- 4-byte ------------------------------------------------------------
    def readInt(self) -> int:
        return struct.unpack(">i", self._take(4))[0]

    def readUInt(self) -> int:
        return struct.unpack(">I", self._take(4))[0]

    # --- 8-byte ------------------------------------------------------------
    def readInt64(self) -> int:
        return struct.unpack(">q", self._take(8))[0]

    def readUInt64(self) -> int:
        return struct.unpack(">Q", self._take(8))[0]

    # --- floats ------------------------------------------------------------
    def readFloat(self) -> float:
        return struct.unpack(">f", self._take(4))[0]

    def readDouble(self) -> float:
        return struct.unpack(">d", self._take(8))[0]

    # --- length-prefixed string -------------------------------------------
    def readString256(self) -> str:
        length = self._take(1)[0]
        return self._take(length).decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

class ActivatorEvent:
    """Inbound event handed back via ``getNextEvent()``."""

    __slots__ = ("_type", "_actor_id", "_reader")

    def __init__(self, eventType: int, actorId: int = 0, reader: Optional[ByteBufferReader] = None):
        self._type = eventType
        self._actor_id = actorId
        self._reader = reader if reader is not None else ByteBufferReader()

    def getType(self) -> int:
        return self._type

    def getActorId(self) -> int:
        return self._actor_id

    def getReader(self) -> ByteBufferReader:
        return self._reader

    def __repr__(self) -> str:
        return f"ActivatorEvent(type={self._type}, actor={self._actor_id}, payload={self._reader.size()}B)"


# ---------------------------------------------------------------------------
# Listener bases (subclassable; the framework calls these from fireXXXEvents)
# ---------------------------------------------------------------------------

class IActivatorBasicListener:
    def onConnect(self): pass
    def onLoginAccepted(self): pass
    def onLoginDenied(self, reader): pass
    def onDisconnect(self): pass
    def onReceive(self, reader): pass


class IActivatorGameListener:
    def onConnect(self): pass
    def onLoginAccepted(self, reader): pass
    def onLoginDenied(self, reader): pass
    def onDisconnect(self): pass
    def onActorEnterVision(self, actorId, reader, isPlayer): pass
    def onActorLeaveVision(self, actorId, leftGame): pass
    def onChangeInstance(self, instanceId, reader): pass
    def onClientReceive(self, actorId, reader): pass
    def onServerReceive(self, reader): pass


# ---------------------------------------------------------------------------
# Wire framing helpers (shared by client + server)
# ---------------------------------------------------------------------------

FRAME_HEADER = struct.Struct(">H")
MAX_FRAME = 0xFFFE


def encode_frame(payload: bytes) -> bytes:
    if len(payload) > MAX_FRAME:
        raise SendException(f"frame too large: {len(payload)}")
    return FRAME_HEADER.pack(len(payload)) + payload


async def read_frame(reader: asyncio.StreamReader) -> Optional[bytes]:
    header = await reader.readexactly(FRAME_HEADER.size)
    (length,) = FRAME_HEADER.unpack(header)
    if length == 0:
        return b""
    return await reader.readexactly(length)


# ---------------------------------------------------------------------------
# Background loop helper
# ---------------------------------------------------------------------------

class _LoopThread:
    """Runs a single asyncio loop in a daemon thread, shared by all clients
    in this process. Cheap, single-process semantics.
    """

    _instance: Optional["_LoopThread"] = None
    _lock = threading.Lock()

    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._thread = threading.Thread(
            target=self._run, name="ActivatorLoop", daemon=True
        )
        self._thread.start()
        self._ready.wait()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self._ready.set()
        try:
            self.loop.run_forever()
        finally:
            try:
                self.loop.close()
            except Exception:
                pass

    @classmethod
    def get(cls) -> "_LoopThread":
        with cls._lock:
            if cls._instance is None:
                cls._instance = _LoopThread()
            return cls._instance

    def submit(self, coro) -> "asyncio.Future":
        return asyncio.run_coroutine_threadsafe(coro, self.loop)


# ---------------------------------------------------------------------------
# Base client (Master / Chat server connections)
# ---------------------------------------------------------------------------

class _BaseAsyncClient:
    """Implements connect / send / event-pump. Subclasses define which event
    constants to emit for connect/disconnect/login/receive.
    """

    # Subclass overrides:
    EVT_CONNECT: int = BASICEVENT_CONNECT
    EVT_DISCONNECT: int = BASICEVENT_DISCONNECT
    EVT_LOGINACCEPTED: int = BASICEVENT_LOGINACCEPTED
    EVT_LOGINDENIED: int = BASICEVENT_LOGINDENIED
    EVT_RECEIVE: int = BASICEVENT_RECEIVE

    def __init__(self, listener=None, _unused: bool = True):
        self._listener = listener
        self._events: "queue.Queue[ActivatorEvent]" = queue.Queue()
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._connected = False
        self._loop_thread = _LoopThread.get()
        self._read_task_fut: Optional[Any] = None
        self._traffic_in = 0
        self._traffic_out = 0

    # --- public, called from the main thread -------------------------------
    def connect(self, ipAddress: str, port: int):
        if self._connected:
            return
        fut = self._loop_thread.submit(self._async_connect(ipAddress, int(port)))
        try:
            fut.result(timeout=15)
        except Exception as exc:
            raise DnsResolveException(f"connect to {ipAddress}:{port} failed: {exc}")

    def disconnect(self):
        if not self._connected and self._writer is None:
            return
        self._loop_thread.submit(self._async_disconnect()).result(timeout=5)

    def isConnected(self) -> bool:
        return self._connected

    def send(self, writer: ByteBufferWriter):
        if not self._connected or self._writer is None:
            raise SendException("not connected")
        payload = writer.getBytes()
        frame = encode_frame(payload)
        self._traffic_out += len(frame)
        self._loop_thread.submit(self._async_send(frame)).result(timeout=5)

    def hasEventsLeft(self) -> bool:
        return not self._events.empty()

    def getNextEvent(self) -> Optional[ActivatorEvent]:
        try:
            return self._events.get_nowait()
        except queue.Empty:
            return None

    def fireNextEvent(self) -> bool:
        evt = self.getNextEvent()
        if evt is None:
            return False
        self._dispatch(evt)
        return True

    def fireAllEvents(self) -> int:
        count = 0
        while True:
            evt = self.getNextEvent()
            if evt is None:
                return count
            self._dispatch(evt)
            count += 1

    def getTrafficPerSecondIn(self) -> int:
        return 0  # not modelled

    def getTrafficPerSecondOut(self) -> int:
        return 0  # not modelled

    # --- subclass dispatch hook -------------------------------------------
    def _dispatch(self, evt: ActivatorEvent):
        if self._listener is None:
            return
        t = evt.getType()
        try:
            if t == self.EVT_CONNECT:
                self._listener.onConnect()
            elif t == self.EVT_DISCONNECT:
                self._listener.onDisconnect()
            elif t == self.EVT_LOGINACCEPTED:
                self._listener.onLoginAccepted()
            elif t == self.EVT_LOGINDENIED:
                self._listener.onLoginDenied(evt.getReader())
            elif t == self.EVT_RECEIVE:
                self._listener.onReceive(evt.getReader())
        except Exception:
            logging.exception("listener error in %s", self.__class__.__name__)

    # --- coroutines that run on the I/O thread ----------------------------
    async def _async_connect(self, host: str, port: int):
        self._reader, self._writer = await asyncio.open_connection(host, port)
        self._connected = True
        self._events.put(ActivatorEvent(self.EVT_CONNECT))
        self._read_task_fut = asyncio.ensure_future(self._read_loop())

    async def _async_disconnect(self):
        if self._writer is not None:
            try:
                self._writer.close()
                await self._writer.wait_closed()
            except Exception:
                pass
        self._reader = None
        self._writer = None
        if self._connected:
            self._connected = False
            self._events.put(ActivatorEvent(self.EVT_DISCONNECT))

    async def _async_send(self, frame: bytes):
        if self._writer is None:
            return
        self._writer.write(frame)
        await self._writer.drain()

    async def _read_loop(self):
        try:
            while self._connected:
                payload = await read_frame(self._reader)
                if payload is None:
                    break
                self._traffic_in += len(payload) + FRAME_HEADER.size
                self._on_payload(payload)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception:
            logging.exception("read loop error in %s", self.__class__.__name__)
        finally:
            if self._connected:
                self._connected = False
                self._events.put(ActivatorEvent(self.EVT_DISCONNECT))

    def _on_payload(self, payload: bytes):
        """Default classifier: every inbound frame becomes a RECEIVE event.
        The game-server subclass overrides this to recognize special control
        frames (LOGINACCEPTED, ACTORENTERVISION, ...).
        """
        # Single-byte sentinels at the head of a frame are interpreted as
        # control opcodes; any other frame is a normal RECEIVE.
        if len(payload) >= 1 and payload[0] == _CTL_LOGINACCEPTED:
            self._events.put(ActivatorEvent(self.EVT_LOGINACCEPTED))
            return
        if len(payload) >= 1 and payload[0] == _CTL_LOGINDENIED:
            self._events.put(
                ActivatorEvent(self.EVT_LOGINDENIED, reader=ByteBufferReader(payload[1:]))
            )
            return
        self._events.put(ActivatorEvent(self.EVT_RECEIVE, reader=ByteBufferReader(payload)))


# Control-frame opcodes carried in the first byte of an out-of-band payload.
# Normal datagrams begin with a MessageID (signed 16-bit big-endian) so they
# never collide with these single-byte sentinels because a normal frame is
# always >= 2 bytes long AND we deliberately keep these sentinels in the
# 0xF0..0xFF range which never appears as the high byte of a valid MessageID.
_CTL_LOGINACCEPTED = 0xF1
_CTL_LOGINDENIED = 0xF2
_CTL_GAME_LOGIN_ACCEPTED = 0xF3  # carries a payload
_CTL_GAME_LOGIN_DENIED = 0xF4
_CTL_ACTOR_ENTER = 0xF5
_CTL_ACTOR_LEAVE = 0xF6
_CTL_CHANGE_INSTANCE = 0xF7
_CTL_CLIENT_RECV = 0xF8


class ActivatorBasicClient(_BaseAsyncClient):
    EVT_CONNECT = BASICEVENT_CONNECT
    EVT_DISCONNECT = BASICEVENT_DISCONNECT
    EVT_LOGINACCEPTED = BASICEVENT_LOGINACCEPTED
    EVT_LOGINDENIED = BASICEVENT_LOGINDENIED
    EVT_RECEIVE = BASICEVENT_RECEIVE


# ---------------------------------------------------------------------------
# Game client — adds vision/range/actor methods + game-event opcodes
# ---------------------------------------------------------------------------

class ActivatorGameClient(_BaseAsyncClient):
    EVT_CONNECT = GAMEEVENT_CONNECT
    EVT_DISCONNECT = GAMEEVENT_DISCONNECT
    EVT_LOGINACCEPTED = GAMEEVENT_LOGINACCEPTED
    EVT_LOGINDENIED = GAMEEVENT_LOGINDENIED
    EVT_RECEIVE = GAMEEVENT_SERVERRECEIVE  # game server uses SERVERRECEIVE

    def sendToServer(self, writer: ByteBufferWriter):
        # Server-bound packets are plain frames.
        self.send(writer)

    def sendToPlayer(self, actorId: int, writer: ByteBufferWriter):
        # Client→client routing isn't modelled; treat as server send so the
        # server can forward it.
        self.send(writer)

    def sendToRange(self, writer: ByteBufferWriter, *args):
        # No spatial routing in dev server: just forward to the game server.
        self.send(writer)

    def sendToVisionRange(self, writer: ByteBufferWriter, *args):
        # No spatial routing in dev server: just forward to the game server.
        self.send(writer)

    def updateActorPosition(self, *args):
        # Position updates flow over normal frames; nothing extra to do here
        # on the asyncio transport layer.
        pass

    def getPlayerInfoString(self, *args) -> str:
        return ""

    def getServerLatency(self) -> int:
        return 0

    def getSyncedTime(self) -> int:
        return 0

    def getPlayerCountInVision(self) -> int:
        return 0

    def getP2PTrafficPerSecondIn(self) -> int:
        return 0

    def getP2PTrafficPerSecondOut(self) -> int:
        return 0

    def debugDumpState(self, *args) -> str:
        return ""

    def _dispatch(self, evt: ActivatorEvent):
        if self._listener is None:
            return
        t = evt.getType()
        try:
            if t == GAMEEVENT_CONNECT:
                self._listener.onConnect()
            elif t == GAMEEVENT_DISCONNECT:
                self._listener.onDisconnect()
            elif t == GAMEEVENT_LOGINACCEPTED:
                self._listener.onLoginAccepted(evt.getReader())
            elif t == GAMEEVENT_LOGINDENIED:
                self._listener.onLoginDenied(evt.getReader())
            elif t == GAMEEVENT_SERVERRECEIVE:
                self._listener.onServerReceive(evt.getReader())
            elif t == GAMEEVENT_ACTORENTERVISION:
                # Payload layout: [actorId int][isPlayer u8][rest...]
                r = evt.getReader()
                self._listener.onActorEnterVision(evt.getActorId(), r, bool(r.readUChar()) if r.remaining() else False)
            elif t == GAMEEVENT_ACTORLEAVEVISION:
                r = evt.getReader()
                left = bool(r.readUChar()) if r.remaining() else False
                self._listener.onActorLeaveVision(evt.getActorId(), left)
            elif t == GAMEEVENT_CHANGEINSTANCE:
                self._listener.onChangeInstance(evt.getActorId(), evt.getReader())
            elif t == GAMEEVENT_CLIENTRECEIVE:
                self._listener.onClientReceive(evt.getActorId(), evt.getReader())
        except Exception:
            logging.exception("listener error in ActivatorGameClient")

    def _on_payload(self, payload: bytes):
        if not payload:
            return
        op = payload[0]
        rest = payload[1:]
        if op == _CTL_GAME_LOGIN_ACCEPTED:
            self._events.put(ActivatorEvent(GAMEEVENT_LOGINACCEPTED, reader=ByteBufferReader(rest)))
            return
        if op == _CTL_GAME_LOGIN_DENIED:
            self._events.put(ActivatorEvent(GAMEEVENT_LOGINDENIED, reader=ByteBufferReader(rest)))
            return
        if op == _CTL_ACTOR_ENTER:
            actor_id = struct.unpack(">i", rest[:4])[0]
            self._events.put(ActivatorEvent(GAMEEVENT_ACTORENTERVISION, actor_id, ByteBufferReader(rest[4:])))
            return
        if op == _CTL_ACTOR_LEAVE:
            actor_id = struct.unpack(">i", rest[:4])[0]
            self._events.put(ActivatorEvent(GAMEEVENT_ACTORLEAVEVISION, actor_id, ByteBufferReader(rest[4:])))
            return
        if op == _CTL_CHANGE_INSTANCE:
            inst_id = struct.unpack(">i", rest[:4])[0]
            self._events.put(ActivatorEvent(GAMEEVENT_CHANGEINSTANCE, inst_id, ByteBufferReader(rest[4:])))
            return
        if op == _CTL_CLIENT_RECV:
            actor_id = struct.unpack(">i", rest[:4])[0]
            self._events.put(ActivatorEvent(GAMEEVENT_CLIENTRECEIVE, actor_id, ByteBufferReader(rest[4:])))
            return
        # Default: server-bound game traffic.
        self._events.put(ActivatorEvent(GAMEEVENT_SERVERRECEIVE, reader=ByteBufferReader(payload)))


# ---------------------------------------------------------------------------
# Module-level "ActivatorMmo" namespace (mirrors the SWIG class with statics)
# ---------------------------------------------------------------------------

class ActivatorMmo:
    """Static-method namespace that the original library exposed."""

    @staticmethod
    def getVersion() -> str:
        return "asyncio-1.0"

    @staticmethod
    def initLog(path: str = "") -> None:
        # Nothing to do; Python logging is configured elsewhere.
        return None

    @staticmethod
    def setLogLevel(*args, **kwargs) -> None:
        return None

    @staticmethod
    def activateUnhandledExceptionFilter() -> None:
        return None
