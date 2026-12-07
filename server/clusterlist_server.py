"""Tiny asyncio HTTP server that serves the cluster-list XML.

The original client fetched ``http://dm.7million.com/clientinterface/
clusterlist.php`` and parsed an XML document containing one ``<Cluster>``
element per shard with ``Name``, ``Address``, ``Port``, ``Language``,
``Load``, ``IsActive`` attributes.

We hand back a single Cluster pointing at our local master server.
"""

from __future__ import annotations

import asyncio
import logging

from server import config


_HTTP_PROLOGUE_TEMPLATE = (
    "HTTP/1.1 200 OK\r\n"
    "Server: 7million-localhost/1.0\r\n"
    "Content-Type: application/xml; charset=utf-8\r\n"
    "Content-Length: {length}\r\n"
    "Connection: close\r\n"
    "\r\n"
)


def _build_xml() -> bytes:
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Clusters>\n'
        f'  <Cluster Name="{config.CLUSTER_NAME}"'
        f' Language="{config.CLUSTER_LANG}"'
        ' Load="0.1"'
        f' Address="{config.MASTER_HOST}"'
        f' Port="{config.MASTER_PORT}"'
        ' IsActive="true" />\n'
        '</Clusters>\n'
    )
    return body.encode("utf-8")


async def _handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    peer = writer.get_extra_info("peername")
    try:
        # Read the request line + headers (we don't actually need to parse).
        line = await reader.readline()
        if not line:
            return
        request_line = line.decode("latin-1", errors="replace").strip()
        logging.info("[http] %s -> %s", peer, request_line)
        # Drain headers.
        while True:
            hdr = await reader.readline()
            if hdr in (b"\r\n", b"\n", b""):
                break

        parts = request_line.split()
        if len(parts) >= 2 and parts[1].startswith("/newspaper/"):
            # daily newspaper PNG (server/newspaper.py)
            from server import newspaper
            got = newspaper.http_get(parts[1])
            if got is None:
                writer.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            else:
                data, ctype = got
                writer.write((f"HTTP/1.1 200 OK\r\nContent-Type: {ctype}\r\nContent-Length: {len(data)}\r\n"
                              "Connection: close\r\n\r\n").encode("latin-1") + data)
            await writer.drain()
            return
        body = _build_xml()
        prologue = _HTTP_PROLOGUE_TEMPLATE.format(length=len(body)).encode("latin-1")
        writer.write(prologue + body)
        await writer.drain()
    except Exception:
        logging.exception("[http] error handling %s", peer)
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def start() -> asyncio.base_events.Server:
    server = await asyncio.start_server(
        _handle,
        config.HTTP_HOST,
        config.HTTP_PORT,
        reuse_address=config.SERVER_REUSE_ADDRESS,
        reuse_port=config.SERVER_REUSE_PORT,
    )
    sockets = ", ".join(str(s.getsockname()) for s in server.sockets)
    logging.info("[http] cluster-list server listening on %s", sockets)
    return server
