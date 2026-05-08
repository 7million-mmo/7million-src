"""
asyncio-based 7Million server.

This package mirrors the client's three-tier protocol:

* ``clusterlist`` — HTTP server that returns the XML server-list the client
  fetches from ``http://127.0.0.1:8080/clusterlist`` on boot.
* ``master``      — TCP server that the client connects to first; handles
  ``clientVersionMsg`` and ``loginMsg`` and redirects to the game server
  via ``switchToServerMsg``.
* ``game``        — TCP server the client connects to second; handles
  ``leaseLoginMsg`` and replies with ``playerIdMsg``.

Wire format and frame-level transport reuse the client's
``proto.libs.activator._activator_impl`` module so client and server are
guaranteed to be in lockstep.
"""
