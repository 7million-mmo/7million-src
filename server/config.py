"""Centralised configuration for the local development server.

Mirrors the design pattern used by the client (settings live in a
``Configurable``-style object), but kept dirt-simple here: it's just a
namespace with module-level constants. Override at the command line via
environment variables when needed.
"""

from __future__ import annotations

import os


# --- HTTP cluster-list endpoint --------------------------------------------
HTTP_HOST = os.environ.get("SVR_HTTP_HOST", "127.0.0.1")
HTTP_PORT = int(os.environ.get("SVR_HTTP_PORT", "8080"))

# --- Master (login) TCP server ---------------------------------------------
MASTER_HOST = os.environ.get("SVR_MASTER_HOST", "127.0.0.1")
MASTER_PORT = int(os.environ.get("SVR_MASTER_PORT", "8181"))

# --- Game TCP server -------------------------------------------------------
GAME_HOST = os.environ.get("SVR_GAME_HOST", "127.0.0.1")
GAME_PORT = int(os.environ.get("SVR_GAME_PORT", "8282"))

# --- Cluster (advertised in XML) -------------------------------------------
CLUSTER_NAME = os.environ.get("SVR_CLUSTER_NAME", "Localhost")
CLUSTER_LANG = os.environ.get("SVR_CLUSTER_LANG", "en")

# --- Socket options ---------------------------------------------------------
# Explicitly enable address reuse to reduce bind errors during rapid restarts
# on macOS/Linux dev loops.
SERVER_REUSE_ADDRESS = os.environ.get("SVR_REUSE_ADDRESS", "1") not in ("0", "false", "False")
SERVER_REUSE_PORT = os.environ.get("SVR_REUSE_PORT", "0") in ("1", "true", "True")

# --- Start-location override (testing the map-conformant hubs) --------------
# Defaults are unchanged (faction start sectors in server/world.py).  Set
#   SVR_START_SECTOR=100131                 new avatars start in that sector
#   SVR_START_POS="150,-1437,0"             optional; default = the hub spawn
#                                           from data/expansion/hub_spawns.json
#   SVR_START_H=90                          optional heading
#   SVR_FORCE_START=1                       also move EXISTING avatars there
#                                           on every login
START_SECTOR = int(os.environ.get("SVR_START_SECTOR", "0") or 0)
START_POS = os.environ.get("SVR_START_POS", "").strip()
START_HEADING = os.environ.get("SVR_START_H", "").strip()
FORCE_START = os.environ.get("SVR_FORCE_START", "0") in ("1", "true", "True")
