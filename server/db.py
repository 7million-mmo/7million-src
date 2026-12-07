"""SQLite-backed persistence for the local 7Million server.

Tables
------
accounts        — login credentials (salted SHA-256 password hash).
avatars         — one row per playable character. Owns appearance,
                  faction, sector, last position, cash, and skill_level.
items           — bag/slot inventory rows for each avatar.
friends         — bidirectional friendship pairs (one row per direction).
gangs           — gang records (name + leader).
gang_members    — gang membership rows (avatar_id -> gang_id).
quests          — accepted/completed quest log per avatar.
achievements    — achievement progress per avatar.
lease_tokens    — single-use master->game handoff tokens.
chat_log        — recent chat lines (for /history later).

The schema is intentionally simple — one connection, autocommit semantics
via ``isolation_level=None``, ``WAL`` journal for concurrent reads.

All entry points are synchronous and safe to call from async handlers
(SQLite is fast enough at dev-server scale that wrapping in
``run_in_executor`` would add more latency than it saves).
"""

from __future__ import annotations

import hashlib
import logging
import os
import secrets
import sqlite3
import threading
import time
from itertools import count
from typing import Any, Dict, Iterable, List, Optional, Tuple

from server.world import FACTION_START_SECTOR, DEFAULT_SECTOR_ID as _DEFAULT_SECTOR_ID, start_location

DEFAULT_DB_PATH = os.environ.get(
    "SVR_DB_PATH",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server.db"),
)


_lock = threading.RLock()
_conn: Optional[sqlite3.Connection] = None
_object_id = count(2000)


# ---------------------------------------------------------------------------
# Connection / schema management
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    username        TEXT PRIMARY KEY,
    pw_hash         TEXT NOT NULL,
    pw_salt         TEXT NOT NULL,
    created_at      INTEGER NOT NULL,
    last_login_at   INTEGER,
    flags           INTEGER NOT NULL DEFAULT 0,
    subscription    INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS avatars (
    object_id       INTEGER PRIMARY KEY,
    username        TEXT NOT NULL REFERENCES accounts(username) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    body_type       INTEGER NOT NULL DEFAULT 0,
    face            INTEGER NOT NULL DEFAULT 0,
    skin            INTEGER NOT NULL DEFAULT 0,
    hair            INTEGER NOT NULL DEFAULT 0,
    beard           INTEGER NOT NULL DEFAULT 0,
    sideburns       INTEGER NOT NULL DEFAULT 0,
    faction         INTEGER NOT NULL DEFAULT 978,
    title_id        INTEGER NOT NULL DEFAULT 0,
    skill_level     INTEGER NOT NULL DEFAULT 1,
    skill_points    INTEGER NOT NULL DEFAULT 0,
    duellist_rank   INTEGER NOT NULL DEFAULT 1,
    duellist_pts    INTEGER NOT NULL DEFAULT 0,
    popularity_rank INTEGER NOT NULL DEFAULT 1,
    popularity_pts  INTEGER NOT NULL DEFAULT 0,
    coolness_rank   INTEGER NOT NULL DEFAULT 1,
    coolness_pts    INTEGER NOT NULL DEFAULT 0,
    leadership_rank INTEGER NOT NULL DEFAULT 1,
    leadership_pts  INTEGER NOT NULL DEFAULT 0,
    cash            INTEGER NOT NULL DEFAULT 1000,
    sector_id       INTEGER NOT NULL DEFAULT 100124,
    pos_x           REAL NOT NULL DEFAULT 0,
    pos_y           REAL NOT NULL DEFAULT 0,
    pos_z           REAL NOT NULL DEFAULT 0,
    heading         REAL NOT NULL DEFAULT 0,
    finished_tutorial INTEGER NOT NULL DEFAULT 0,
    auto_track_quests INTEGER NOT NULL DEFAULT 1,
    shirt_id        INTEGER NOT NULL DEFAULT 0,
    legs_id         INTEGER NOT NULL DEFAULT 0,
    shoes_id        INTEGER NOT NULL DEFAULT 0,
    created_at      INTEGER NOT NULL,
    deleted         INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_avatars_username ON avatars(username);

CREATE TABLE IF NOT EXISTS items (
    item_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_oid       INTEGER NOT NULL REFERENCES avatars(object_id) ON DELETE CASCADE,
    bag_id          INTEGER NOT NULL,
    slot_id         INTEGER NOT NULL,
    item_type       INTEGER NOT NULL,
    stable_id       INTEGER NOT NULL,
    icon_id         INTEGER NOT NULL DEFAULT 0,
    rarity          INTEGER NOT NULL DEFAULT 3,
    binding         INTEGER NOT NULL DEFAULT 0,
    is_bound        INTEGER NOT NULL DEFAULT 0,
    price           INTEGER NOT NULL DEFAULT 0,
    coin_price      INTEGER NOT NULL DEFAULT 0,
    required_skill  INTEGER NOT NULL DEFAULT 1,
    stacking        INTEGER NOT NULL DEFAULT 1,
    quest_relevant  INTEGER NOT NULL DEFAULT 0,
    is_locked       INTEGER NOT NULL DEFAULT 0,
    is_placeholder  INTEGER NOT NULL DEFAULT 0,
    is_new          INTEGER NOT NULL DEFAULT 0,
    extra_json      TEXT
);
CREATE INDEX IF NOT EXISTS idx_items_owner ON items(owner_oid, bag_id, slot_id);

CREATE TABLE IF NOT EXISTS friends (
    avatar_oid      INTEGER NOT NULL,
    friend_oid      INTEGER NOT NULL,
    friend_name     TEXT NOT NULL,
    faction         INTEGER NOT NULL DEFAULT 978,
    online          INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (avatar_oid, friend_oid)
);

CREATE TABLE IF NOT EXISTS gangs (
    gang_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT UNIQUE NOT NULL,
    leader_oid      INTEGER NOT NULL,
    created_at      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS gang_members (
    gang_id         INTEGER NOT NULL REFERENCES gangs(gang_id) ON DELETE CASCADE,
    avatar_oid      INTEGER NOT NULL,
    role            INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (gang_id, avatar_oid)
);

CREATE TABLE IF NOT EXISTS quests (
    avatar_oid      INTEGER NOT NULL,
    quest_id        INTEGER NOT NULL,
    state           INTEGER NOT NULL DEFAULT 1,
    accepted_at     INTEGER NOT NULL,
    progress_json   TEXT,
    PRIMARY KEY (avatar_oid, quest_id)
);

CREATE TABLE IF NOT EXISTS achievements (
    avatar_oid      INTEGER NOT NULL,
    achievement_id  INTEGER NOT NULL,
    progress        INTEGER NOT NULL DEFAULT 0,
    completed       INTEGER NOT NULL DEFAULT 0,
    completed_at    INTEGER,
    PRIMARY KEY (avatar_oid, achievement_id)
);

CREATE TABLE IF NOT EXISTS looted (
    avatar_oid      INTEGER NOT NULL,
    object_oid      INTEGER NOT NULL,
    looted_at       INTEGER NOT NULL,
    PRIMARY KEY (avatar_oid, object_oid)
);

CREATE TABLE IF NOT EXISTS lease_tokens (
    token           TEXT PRIMARY KEY,
    username        TEXT NOT NULL,
    avatar_oid      INTEGER,
    issued_at       INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_log (
    log_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_oid      INTEGER NOT NULL,
    sender_name     TEXT NOT NULL,
    channel         INTEGER NOT NULL,
    target          TEXT,
    message         TEXT NOT NULL,
    sent_at         INTEGER NOT NULL
);
"""


def init_db(path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open the database, applying the schema on first run."""
    global _conn
    with _lock:
        if _conn is not None:
            return _conn
        logging.info("[db] opening sqlite database at %s", path)
        conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.executescript("PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;")
        conn.executescript(_SCHEMA)
        _conn = conn
        # Reseed the in-memory ObjectID counter past the highest-ever avatar.
        row = conn.execute("SELECT COALESCE(MAX(object_id), 1999) AS m FROM avatars").fetchone()
        global _object_id
        _object_id = count(int(row["m"]) + 1)
        return conn


def conn() -> sqlite3.Connection:
    if _conn is None:
        return init_db()
    return _conn


def next_object_id() -> int:
    with _lock:
        return next(_object_id)


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------

def _hash_pw(password: str, salt: str) -> str:
    h = hashlib.sha256()
    h.update(salt.encode("utf-8"))
    h.update(b":")
    h.update(password.encode("utf-8"))
    return h.hexdigest()


def create_account(username: str, password: str, email: str = "") -> bool:
    """Create a brand-new account. Returns False if the username is taken."""
    salt = secrets.token_hex(8)
    try:
        conn().execute(
            "INSERT INTO accounts(username, pw_hash, pw_salt, created_at)"
            " VALUES (?, ?, ?, ?)",
            (username, _hash_pw(password, salt), salt, int(time.time())),
        )
        logging.info("[db] created account %r", username)
        return True
    except sqlite3.IntegrityError:
        return False


def authenticate(username: str, password: str) -> bool:
    row = conn().execute(
        "SELECT pw_hash, pw_salt FROM accounts WHERE username=?", (username,)
    ).fetchone()
    if row is None:
        return False
    return _hash_pw(password, row["pw_salt"]) == row["pw_hash"]


def account_exists(username: str) -> bool:
    return conn().execute(
        "SELECT 1 FROM accounts WHERE username=?", (username,)
    ).fetchone() is not None


def touch_login(username: str) -> None:
    conn().execute(
        "UPDATE accounts SET last_login_at=? WHERE username=?",
        (int(time.time()), username),
    )


def account_subscription(username: str) -> int:
    row = conn().execute(
        "SELECT subscription FROM accounts WHERE username=?", (username,)
    ).fetchone()
    return int(row["subscription"]) if row else 1


# ---------------------------------------------------------------------------
# Avatars
# ---------------------------------------------------------------------------

_AVATAR_COLS = (
    "object_id, username, name, body_type, face, skin, hair, beard, sideburns, "
    "faction, title_id, skill_level, skill_points, duellist_rank, duellist_pts, "
    "popularity_rank, popularity_pts, coolness_rank, coolness_pts, "
    "leadership_rank, leadership_pts, cash, sector_id, pos_x, pos_y, pos_z, "
    "heading, finished_tutorial, auto_track_quests, shirt_id, legs_id, shoes_id"
)


def list_avatars(username: str) -> List[sqlite3.Row]:
    return list(conn().execute(
        f"SELECT {_AVATAR_COLS} FROM avatars"
        " WHERE username=? AND deleted=0 ORDER BY object_id",
        (username,),
    ).fetchall())


def get_avatar(object_id: int) -> Optional[sqlite3.Row]:
    return conn().execute(
        f"SELECT {_AVATAR_COLS} FROM avatars WHERE object_id=? AND deleted=0",
        (object_id,),
    ).fetchone()


def create_avatar(
    username: str, name: str,
    body_type: int = 0, faction: int = 978, title_id: int = 0,
    face: int = 0, skin: int = 0, hair: int = 0, beard: int = 0, sideburns: int = 0,
    shirt: int = 0, legs: int = 0, shoes: int = 0,
    sector_id: Optional[int] = None,
) -> int:
    pos, heading = (0.0, 0.0, 0.0), 0.0
    if sector_id is None:
        # faction start sector, or the SVR_START_SECTOR override + its spawn
        sector_id, pos, heading = start_location(faction)
    oid = next_object_id()
    conn().execute(
        "INSERT INTO avatars(object_id, username, name, body_type, face, skin,"
        " hair, beard, sideburns, faction, title_id, sector_id,"
        " shirt_id, legs_id, shoes_id, created_at, pos_x, pos_y, pos_z, heading)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (oid, username, name, body_type, face, skin, hair, beard, sideburns,
         faction, title_id, sector_id, shirt, legs, shoes, int(time.time()),
         float(pos[0]), float(pos[1]), float(pos[2]), float(heading)),
    )
    logging.info("[db] created avatar oid=%d name=%r for %r", oid, name, username)
    # Seed a tiny starter inventory so the bag UI has something to show.
    seed_starter_inventory(oid)
    return oid


def delete_avatar(object_id: int) -> bool:
    cur = conn().execute(
        "UPDATE avatars SET deleted=1 WHERE object_id=? AND deleted=0",
        (object_id,),
    )
    return cur.rowcount > 0


def update_position(object_id: int, x: float, y: float, z: float, heading: float) -> None:
    conn().execute(
        "UPDATE avatars SET pos_x=?, pos_y=?, pos_z=?, heading=? WHERE object_id=?",
        (x, y, z, heading, object_id),
    )


def update_sector(object_id: int, sector_id: int) -> None:
    conn().execute(
        "UPDATE avatars SET sector_id=? WHERE object_id=?",
        (sector_id, object_id),
    )


def update_finished_tutorial(object_id: int, finished: bool) -> None:
    conn().execute(
        "UPDATE avatars SET finished_tutorial=? WHERE object_id=?",
        (1 if finished else 0, object_id),
    )


def update_auto_track_quests(object_id: int, on: bool) -> None:
    conn().execute(
        "UPDATE avatars SET auto_track_quests=? WHERE object_id=?",
        (1 if on else 0, object_id),
    )


def update_title(object_id: int, title_id: int) -> None:
    conn().execute(
        "UPDATE avatars SET title_id=? WHERE object_id=?",
        (title_id, object_id),
    )


def adjust_cash(object_id: int, delta: int) -> int:
    conn().execute(
        "UPDATE avatars SET cash = MAX(0, cash + ?) WHERE object_id=?",
        (delta, object_id),
    )
    row = conn().execute(
        "SELECT cash FROM avatars WHERE object_id=?", (object_id,)
    ).fetchone()
    return int(row["cash"]) if row else 0


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------

def add_item(owner_oid: int, bag_id: int, slot_id: int, **kw) -> int:
    cur = conn().execute(
        "INSERT INTO items(owner_oid, bag_id, slot_id, item_type, stable_id,"
        " icon_id, rarity, binding, is_bound, price, coin_price,"
        " required_skill, stacking, quest_relevant, is_locked,"
        " is_placeholder, is_new, extra_json)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            owner_oid, bag_id, slot_id,
            kw.get("item_type", 0),
            kw.get("stable_id", 0),
            kw.get("icon_id", 0),
            kw.get("rarity", 3),
            kw.get("binding", 0),
            int(bool(kw.get("is_bound", False))),
            kw.get("price", 0),
            kw.get("coin_price", 0),
            kw.get("required_skill", 1),
            kw.get("stacking", 1),
            int(bool(kw.get("quest_relevant", False))),
            int(bool(kw.get("is_locked", False))),
            int(bool(kw.get("is_placeholder", False))),
            int(bool(kw.get("is_new", False))),
            kw.get("extra_json"),
        ),
    )
    return int(cur.lastrowid)


def items_for(owner_oid: int) -> List[sqlite3.Row]:
    return list(conn().execute(
        "SELECT * FROM items WHERE owner_oid=? ORDER BY bag_id, slot_id",
        (owner_oid,),
    ).fetchall())


def move_item(owner_oid: int, src_bag: int, src_slot: int, dst_bag: int, dst_slot: int) -> bool:
    """Atomic-ish move; if dst is empty just relocate, otherwise swap."""
    cur = conn()
    src = cur.execute(
        "SELECT item_id FROM items WHERE owner_oid=? AND bag_id=? AND slot_id=?",
        (owner_oid, src_bag, src_slot),
    ).fetchone()
    if src is None:
        return False
    dst = cur.execute(
        "SELECT item_id FROM items WHERE owner_oid=? AND bag_id=? AND slot_id=?",
        (owner_oid, dst_bag, dst_slot),
    ).fetchone()
    if dst is None:
        cur.execute("UPDATE items SET bag_id=?, slot_id=? WHERE item_id=?",
                    (dst_bag, dst_slot, src["item_id"]))
    else:
        # Swap by parking src in a sentinel slot first.
        cur.execute("UPDATE items SET bag_id=99, slot_id=99 WHERE item_id=?", (src["item_id"],))
        cur.execute("UPDATE items SET bag_id=?, slot_id=? WHERE item_id=?",
                    (src_bag, src_slot, dst["item_id"]))
        cur.execute("UPDATE items SET bag_id=?, slot_id=? WHERE item_id=?",
                    (dst_bag, dst_slot, src["item_id"]))
    return True


def remove_item(owner_oid: int, bag_id: int, slot_id: int) -> bool:
    cur = conn().execute(
        "DELETE FROM items WHERE owner_oid=? AND bag_id=? AND slot_id=?",
        (owner_oid, bag_id, slot_id),
    )
    return cur.rowcount > 0


def item_at(owner_oid: int, bag_id: int, slot_id: int) -> Optional[sqlite3.Row]:
    return conn().execute(
        "SELECT * FROM items WHERE owner_oid=? AND bag_id=? AND slot_id=?",
        (owner_oid, bag_id, slot_id),
    ).fetchone()


def first_empty_slot(owner_oid: int, bag_id: int, max_slots: int = 24) -> Optional[int]:
    used = {int(r["slot_id"]) for r in conn().execute(
        "SELECT slot_id FROM items WHERE owner_oid=? AND bag_id=?",
        (owner_oid, bag_id),
    ).fetchall()}
    for i in range(max_slots):
        if i not in used:
            return i
    return None


def seed_starter_inventory(owner_oid: int) -> None:
    """Give a fresh avatar a couple of placeholder items so the UI isn't empty."""
    # BI_MainBag = 1; just put a couple of cheap valuables in the first slots.
    add_item(owner_oid, bag_id=1, slot_id=0,
             item_type=5, stable_id=1, icon_id=1, rarity=3, price=10)
    add_item(owner_oid, bag_id=1, slot_id=1,
             item_type=5, stable_id=2, icon_id=1, rarity=3, price=10)


# ---------------------------------------------------------------------------
# Friends
# ---------------------------------------------------------------------------

def add_friend(avatar_oid: int, friend_oid: int, friend_name: str, faction: int = 978) -> None:
    conn().execute(
        "INSERT OR REPLACE INTO friends(avatar_oid, friend_oid, friend_name, faction)"
        " VALUES (?, ?, ?, ?)",
        (avatar_oid, friend_oid, friend_name, faction),
    )


def remove_friend(avatar_oid: int, friend_oid: int) -> bool:
    cur = conn().execute(
        "DELETE FROM friends WHERE avatar_oid=? AND friend_oid=?",
        (avatar_oid, friend_oid),
    )
    return cur.rowcount > 0


def friends_of(avatar_oid: int) -> List[sqlite3.Row]:
    return list(conn().execute(
        "SELECT f.friend_oid, f.friend_name, f.faction, f.online,"
        " COALESCE(a.skill_level, 1) AS skill_level,"
        " COALESCE(a.sector_id, 0) AS sector_id"
        " FROM friends f LEFT JOIN avatars a"
        " ON a.object_id = f.friend_oid AND a.deleted = 0"
        " WHERE f.avatar_oid=?",
        (avatar_oid,),
    ).fetchall())


def find_avatar_by_name(name: str) -> Optional[sqlite3.Row]:
    return conn().execute(
        f"SELECT {_AVATAR_COLS} FROM avatars WHERE lower(name)=lower(?) AND deleted=0",
        (name,),
    ).fetchone()


def is_friend(avatar_oid: int, friend_oid: int) -> bool:
    row = conn().execute(
        "SELECT 1 FROM friends WHERE avatar_oid=? AND friend_oid=?",
        (avatar_oid, friend_oid),
    ).fetchone()
    return row is not None


def set_friend_online(avatar_oid: int, online: bool) -> None:
    conn().execute(
        "UPDATE friends SET online=? WHERE friend_oid=?",
        (1 if online else 0, avatar_oid),
    )


# ---------------------------------------------------------------------------
# Gangs
# ---------------------------------------------------------------------------

def create_gang(name: str, leader_oid: int) -> Optional[int]:
    try:
        cur = conn().execute(
            "INSERT INTO gangs(name, leader_oid, created_at) VALUES (?, ?, ?)",
            (name, leader_oid, int(time.time())),
        )
        gang_id = int(cur.lastrowid)
        conn().execute(
            "INSERT INTO gang_members(gang_id, avatar_oid, role) VALUES (?, ?, 1)",
            (gang_id, leader_oid),
        )
        return gang_id
    except sqlite3.IntegrityError:
        return None


def gang_for(avatar_oid: int) -> Optional[sqlite3.Row]:
    return conn().execute(
        "SELECT g.gang_id, g.name, g.leader_oid FROM gangs g"
        " JOIN gang_members m ON m.gang_id = g.gang_id"
        " WHERE m.avatar_oid=?",
        (avatar_oid,),
    ).fetchone()


def gang_members(gang_id: int) -> List[int]:
    return [int(r["avatar_oid"]) for r in conn().execute(
        "SELECT avatar_oid FROM gang_members WHERE gang_id=?", (gang_id,),
    ).fetchall()]


def gang_add(gang_id: int, avatar_oid: int) -> None:
    conn().execute(
        "INSERT OR IGNORE INTO gang_members(gang_id, avatar_oid) VALUES (?, ?)",
        (gang_id, avatar_oid),
    )


def gang_remove(gang_id: int, avatar_oid: int) -> None:
    conn().execute(
        "DELETE FROM gang_members WHERE gang_id=? AND avatar_oid=?",
        (gang_id, avatar_oid),
    )


# ---------------------------------------------------------------------------
# Quests / achievements
# ---------------------------------------------------------------------------

def accept_quest(avatar_oid: int, quest_id: int) -> None:
    conn().execute(
        "INSERT OR IGNORE INTO quests(avatar_oid, quest_id, state, accepted_at)"
        " VALUES (?, ?, 1, ?)",
        (avatar_oid, quest_id, int(time.time())),
    )


def cancel_quest(avatar_oid: int, quest_id: int) -> bool:
    cur = conn().execute(
        "DELETE FROM quests WHERE avatar_oid=? AND quest_id=?",
        (avatar_oid, quest_id),
    )
    return cur.rowcount > 0


def quests_of(avatar_oid: int) -> List[sqlite3.Row]:
    return list(conn().execute(
        "SELECT quest_id, state, progress_json FROM quests WHERE avatar_oid=?",
        (avatar_oid,),
    ).fetchall())


def set_quest_progress(avatar_oid: int, quest_id: int, progress_json: str) -> None:
    conn().execute(
        "UPDATE quests SET progress_json=? WHERE avatar_oid=? AND quest_id=?",
        (progress_json, avatar_oid, quest_id),
    )


def has_looted(avatar_oid: int, object_oid: int) -> bool:
    row = conn().execute(
        "SELECT 1 FROM looted WHERE avatar_oid=? AND object_oid=?", (avatar_oid, object_oid)
    ).fetchone()
    return row is not None


def mark_looted(avatar_oid: int, object_oid: int) -> None:
    conn().execute(
        "INSERT OR IGNORE INTO looted(avatar_oid, object_oid, looted_at) VALUES (?, ?, ?)",
        (avatar_oid, object_oid, int(time.time())),
    )


def looted_set(avatar_oid: int) -> set:
    return {int(r["object_oid"]) for r in conn().execute(
        "SELECT object_oid FROM looted WHERE avatar_oid=?", (avatar_oid,)).fetchall()}


def update_achievement(avatar_oid: int, achievement_id: int,
                       progress: int, completed: bool) -> None:
    conn().execute(
        "INSERT INTO achievements(avatar_oid, achievement_id, progress, completed,"
        " completed_at) VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT(avatar_oid, achievement_id) DO UPDATE SET"
        " progress=excluded.progress, completed=excluded.completed,"
        " completed_at=excluded.completed_at",
        (avatar_oid, achievement_id, progress, int(bool(completed)),
         int(time.time()) if completed else None),
    )


def achievements_of(avatar_oid: int) -> List[sqlite3.Row]:
    return list(conn().execute(
        "SELECT achievement_id, progress, completed, completed_at"
        " FROM achievements WHERE avatar_oid=?",
        (avatar_oid,),
    ).fetchall())


# ---------------------------------------------------------------------------
# Lease tokens (master -> game handoff)
# ---------------------------------------------------------------------------

def issue_lease(username: str, avatar_oid: Optional[int] = None) -> str:
    token = secrets.token_hex(8)
    conn().execute(
        "INSERT INTO lease_tokens(token, username, avatar_oid, issued_at)"
        " VALUES (?, ?, ?, ?)",
        (token, username, avatar_oid, int(time.time())),
    )
    return token


def consume_lease(token: str) -> Optional[Tuple[str, Optional[int]]]:
    row = conn().execute(
        "SELECT username, avatar_oid FROM lease_tokens WHERE token=?", (token,),
    ).fetchone()
    if row is None:
        return None
    conn().execute("DELETE FROM lease_tokens WHERE token=?", (token,))
    return row["username"], row["avatar_oid"]


# ---------------------------------------------------------------------------
# Chat log
# ---------------------------------------------------------------------------

def log_chat(sender_oid: int, sender_name: str, channel: int,
             message: str, target: Optional[str] = None) -> None:
    conn().execute(
        "INSERT INTO chat_log(sender_oid, sender_name, channel, target, message, sent_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (sender_oid, sender_name, channel, target, message, int(time.time())),
    )
