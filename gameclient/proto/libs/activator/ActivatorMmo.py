"""Pure-Python asyncio replacement for the original Win32 SWIG-bound
``proto.libs.activator.ActivatorMmo`` module. All public names exported by
the original SWIG wrapper are re-exported from ``_activator_impl``.

The historical module also exposed a sub-name ``ActivatorMmo`` that callers
imported via ``from proto.libs.activator.ActivatorMmo import ActivatorMmo``;
that pattern still works because we expose ``ActivatorMmo`` at module level.
"""

from proto.libs.activator._activator_impl import (  # noqa: F401
    # Error code constants
    AEC_BYTEBUFFERUNDERFLOW,
    AEC_MESAGEQUEUE,
    AEC_DNSERROR,
    AEC_P2PEXCEPTION,
    AEC_NOTIMPLEMENTEDEXCEPTION,
    AEC_SENDEXCEPTION,
    AEC_INVALIDARGUMENT,
    AEC_STATE,
    AEC_ENCRYPTION,
    AEC_INVALIDCALL,
    # Log levels
    LOGLEVEL_TRACE,
    LOGLEVEL_DEBUG,
    LOGLEVEL_INFO,
    LOGLEVEL_WARNING,
    LOGLEVEL_ERROR,
    LOGLEVEL_FATAL_ERROR,
    LOGLEVEL_DISABLED,
    # Basic events
    BASICEVENT_CONNECT,
    BASICEVENT_LOGINACCEPTED,
    BASICEVENT_LOGINDENIED,
    BASICEVENT_DISCONNECT,
    BASICEVENT_RECEIVE,
    # Game events
    GAMEEVENT_CONNECT,
    GAMEEVENT_LOGINACCEPTED,
    GAMEEVENT_LOGINDENIED,
    GAMEEVENT_DISCONNECT,
    GAMEEVENT_ACTORENTERVISION,
    GAMEEVENT_ACTORLEAVEVISION,
    GAMEEVENT_CHANGEINSTANCE,
    GAMEEVENT_CLIENTRECEIVE,
    GAMEEVENT_SERVERRECEIVE,
    # Exceptions
    ActivatorException,
    ByteBufferUnderflowException,
    MessageQueueException,
    DnsResolveException,
    P2PException,
    SendException,
    NotImplementedException,
    InvalidArgumentException,
    StateException,
    EncryptionException,
    InvalidCallException,
    # Buffers
    ByteBufferReader,
    ByteBufferWriter,
    # Events / listeners
    ActivatorEvent,
    IActivatorBasicListener,
    IActivatorGameListener,
    # Clients
    ActivatorBasicClient,
    ActivatorGameClient,
    # Static namespace
    ActivatorMmo,
)
