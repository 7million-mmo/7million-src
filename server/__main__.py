"""Run the local 7Million server stack (HTTP + master + game).

Usage:
    python -m server                # bind to 127.0.0.1
    SVR_HTTP_PORT=8090 python -m server   # override via env vars

The package depends on the client's protocol modules being importable, so
we put ``gameclient/`` on ``sys.path`` and install the same Py2-stdlib
shims that ``main.py`` does.
"""

from __future__ import annotations

import asyncio
import logging
import os
import tempfile
import sys
import types

try:
    import fcntl  # POSIX (macOS/Linux)
except Exception:  # pragma: no cover
    fcntl = None


# --- bootstrap: same shims as the client -----------------------------------
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_HERE, "gameclient"))
sys.path.insert(0, _HERE)

if "dircache" not in sys.modules:
    _dc = types.ModuleType("dircache")
    _dc.listdir = os.listdir
    _dc.opendir = os.listdir
    _dc.annotate = lambda head, lst: None
    sys.modules["dircache"] = _dc

import builtins as _builtins
for _name, _val in (("unicode", str), ("basestring", str), ("long", int), ("xrange", range)):
    if not hasattr(_builtins, _name):
        setattr(_builtins, _name, _val)

# Alias the Win32 SWIG module name to our pure-Python impl.
if "_ActivatorMmo" not in sys.modules:
    from proto.libs.activator import _activator_impl  # noqa: F401
    sys.modules["_ActivatorMmo"] = _activator_impl


async def _amain():
    from server import clusterlist_server, master_server, game_server, db

    http_srv = await clusterlist_server.start()
    master_srv = await master_server.start()
    game_srv = await game_server.start()
    db.init_db()

    logging.info("server stack ready — Ctrl-C to stop")
    try:
        await asyncio.gather(
            http_srv.serve_forever(),
            master_srv.serve_forever(),
            game_srv.serve_forever(),
        )
    except asyncio.CancelledError:
        pass
    finally:
        for srv in (http_srv, master_srv, game_srv):
            srv.close()
            await srv.wait_closed()


def _acquire_single_instance_lock() -> object | None:
    """Acquire a process lock so duplicate launches exit cleanly.

    Returns a file handle that must stay alive for the process lifetime.
    If another instance already holds the lock, returns ``None``.
    """
    if fcntl is None:
        # Best-effort on non-POSIX platforms; continue with normal startup.
        return object()

    # SVR_LOCK_FILE lets a test server on other ports run beside the main one.
    lock_path = os.environ.get("SVR_LOCK_FILE") or os.path.join(tempfile.gettempdir(), "7million-local-server.lock")
    fh = open(lock_path, "a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None

    fh.seek(0)
    fh.truncate(0)
    fh.write(str(os.getpid()))
    fh.flush()
    return fh


def main():
    logging.basicConfig(
        level=os.environ.get("SVR_LOG", "INFO"),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    verbose_already_running = os.environ.get("SVR_VERBOSE_ALREADY_RUNNING", "0") in ("1", "true", "True")

    lock_handle = _acquire_single_instance_lock()
    if lock_handle is None:
        if verbose_already_running:
            logging.info("another server instance is already running; exiting without error")
        return

    try:
        asyncio.run(_amain())
    except OSError as exc:
        if getattr(exc, "errno", None) == 48:
            if verbose_already_running:
                logging.info("server ports already in use; another instance is likely running (HTTP %s, MASTER %s, GAME %s)", os.environ.get("SVR_HTTP_PORT", "8080"), os.environ.get("SVR_MASTER_PORT", "8181"), os.environ.get("SVR_GAME_PORT", "8282"))
            return
        raise
    except KeyboardInterrupt:
        logging.info("interrupted; shutting down")
    finally:
        # Keep until process shutdown, then release cleanly.
        if fcntl is not None and hasattr(lock_handle, "fileno"):
            try:
                fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
            except Exception:
                pass
        if hasattr(lock_handle, "close"):
            try:
                lock_handle.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
