"""Interactive world objects, loot, inventory and shop flows.

Registry
--------
``data/expansion/world_objects.json`` (written by
``tools/expansion/place_world_objects.py`` and the interior/district tools)
maps object oids to records::

    {"sector_id", "kind", "name", "text_id", "pos", "h", "piece", ...}

kinds and their extra fields:

* ``minigame``  — ``MiniGameTrigger`` entity.  ``minigame_type`` (1..5),
  ``skill`` (requiredSkillLevel), ``reward`` (name in :data:`REWARD_TABLES`),
  ``cooldown_s`` (0 = solve once), ``stake`` (casino: cents paid to play,
  winnings scale with the score), optional ``duration_s``/``num_types``/
  ``width``/``height`` passed to :func:`server.minigames.start`.
* ``container`` — ``Container`` entity.  ``loot_table`` (name in
  :data:`LOOT_TABLES`) + ``respawn_s``; or a fixed ``loot`` item list (quest
  props, looted once).  ``open_time`` = client progress bar seconds.
* ``sign`` / ``mailbox`` / ``advert`` — tooltip-only entities (the client
  sends nothing for them); registered so tools / quests can reference them.

State
-----
Per avatar, persisted in the ``world_object_state`` table (created here):
``state`` = ``open`` (container generated, leftovers in ``contents_json``) |
``emptied`` | ``solved``; ``last_at`` drives respawn / cooldown.  Minigame
triggers are additionally *globally* locked while someone plays them
(``MG_PLAYED_BY`` + the player's oid for everyone else in the sector).

Every state change re-sends ``worldObjectsNotificationMsg`` to everybody in
the sector (each from their own perspective) and a 20 s ticker pushes
respawns / cooldown expiries.

Economy
-------
Money is in cents.  The client's money display is only ever set by
``chequeNotificationMsg(Serial, Price=<total>)`` (``accountStateMsg`` sets
*coins*), so :func:`send_money` is used after every cash change and at
login.  Cash drops in containers are real ``IT_CHEQUE`` loot items.

Quest hooks (``server/objectives.py``): ``on_loot`` / ``on_minigame_solved``
/ ``on_minigame_won`` / ``on_use`` / ``on_item_acquired`` — all guarded with
``hasattr`` so this module works with older objective modules.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    Byte as _Byte, Short as _Short, Price as _Price, BagID, SlotID,
    StableID as _SID, ObjectID as _OID, CoinPrice as _CoinPrice, RequiredSkill as _ReqSkill,
    Stacking as _Stack, Rarity as _Rarity, IsQuestRelevant as _IsQR, Binding as _Binding,
    IsBound as _IsBound, IsLocked as _IsLocked, IsPlaceHolder as _IsPH, IsNew as _IsNew,
    IconID as _IconID,
)

from server import db, minigames, objectives, vendor_catalog
from server import itemwire
from server.handlers import send_packet, send_ack, send_reject
from server.protocol import Serial

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD_OBJECTS_PATH = os.path.join(_HERE, "data", "expansion", "world_objects.json")

MG_NOT_PLAYED, MG_PLAYED_BY, MG_SOLVED_BY = 0, 1, 2
LOOT_LOCKED, LOOT_OPEN, LOOT_INACTIVE = 0, 1, 2

MAIN_BAG_SLOTS = 24
MAIN_BAG_STABLE_ID = 29          # "Main Bag"
MAIN_BAG_ICON = 103834           # Bag_Main.png
BAG_SLOTS = {P.SI_MainBag: P.BI_MainBag, P.SI_SecondaryBag: P.BI_SecondaryBag,
             P.SI_TertiaryBag: P.BI_TertiaryBag}
DEFAULT_MG_COOLDOWN = 30 * 60
TICK_S = 20.0

OBJECTS: Dict[int, dict] = {}
BUSY: Dict[int, int] = {}        # trigger oid -> avatar oid playing it

# injected by game_server.start(): chat(session, text), sector_sessions(sector_id), online()
_IO: Dict[str, Callable[..., Any]] = {}


def bind(**io: Callable[..., Any]) -> None:
    _IO.update(io)


# ---------------------------------------------------------------------------
# loot / reward tables (stable ids are rows of data/expansion/item_catalog.json)
# ---------------------------------------------------------------------------

JUNK_COMMON = [1824, 1825, 1826, 54693, 55186, 55189, 55190]
JUNK_GOOD = [1827, 1828, 54690, 54691, 54692]
DRINKS = [22654, 22656, 22657, 22658, 22659, 22660, 22661, 22662, 22663, 54694]
COLLECTIBLES = [55184, 55185, 55187]

# table: rolls=(min,max) item draws; pool=[(stable id | "cloth" | "bag", weight)];
#        cash=(probability, min cents, max cents)
LOOT_TABLES: Dict[str, dict] = {
    "trash":    {"rolls": (0, 2), "pool": [(s, 5) for s in JUNK_COMMON] + [(s, 1) for s in JUNK_GOOD],
                 "cash": (0.5, 5, 120)},
    "dumpster": {"rolls": (1, 3), "pool": [(s, 4) for s in JUNK_COMMON] + [(s, 2) for s in JUNK_GOOD]
                 + [(s, 1) for s in DRINKS[:4]] + [("cloth", 3)], "cash": (0.5, 20, 400)},
    "crates":   {"rolls": (1, 3), "pool": [(s, 4) for s in DRINKS] + [(s, 2) for s in JUNK_GOOD]
                 + [(s, 0.3) for s in COLLECTIBLES], "cash": (0.2, 50, 300)},
    "barrels":  {"rolls": (0, 2), "pool": [(s, 3) for s in JUNK_COMMON] + [(54694, 2), (22661, 1)],
                 "cash": (0.3, 20, 200)},
    "newsbox":  {"rolls": (0, 1), "pool": [(1827, 2), (1828, 2), (54691, 1), (1825, 2)], "cash": (0.9, 25, 250)},
    "lockers":  {"rolls": (1, 3), "pool": [("cloth", 6)] + [(s, 2) for s in JUNK_GOOD] + [(s, 1) for s in DRINKS[:5]]
                 + [("bag", 0.6)], "cash": (0.6, 100, 1500)},
    "wardrobe": {"rolls": (1, 2), "pool": [("cloth", 8)] + [(s, 1) for s in JUNK_COMMON[:3]], "cash": (0.3, 50, 600)},
    "fridge":   {"rolls": (1, 3), "pool": [(s, 3) for s in DRINKS], "cash": (0.0, 0, 0)},
    "filing":   {"rolls": (1, 2), "pool": [(1824, 4), (1825, 4), (54691, 2), (54692, 1)], "cash": (0.4, 50, 800)},
    "luggage":  {"rolls": (1, 3), "pool": [("cloth", 5)] + [(s, 2) for s in JUNK_GOOD] + [(s, 1) for s in DRINKS]
                 + [("bag", 0.5)] + [(s, 0.1) for s in COLLECTIBLES], "cash": (0.5, 100, 2000)},
    "cashbox":  {"rolls": (0, 1), "pool": [(1827, 2), (55185, 1)], "cash": (1.0, 500, 3000)},
}

# minigame victory rewards: cash=(min,max) scaled by skill; items=(prob, pool)
REWARD_TABLES: Dict[str, dict] = {
    "atm":      {"cash": (800, 4000), "items": (0.0, [])},
    "terminal": {"cash": (400, 2000), "items": (0.4, [(s, 1) for s in JUNK_GOOD])},
    "cctv":     {"cash": (300, 1500), "items": (0.3, [(s, 1) for s in JUNK_GOOD])},
    "power":    {"cash": (300, 1500), "items": (0.2, [(54693, 1), (1826, 1)])},
    "safe":     {"cash": (2500, 12000), "items": (0.6, [(s, 2) for s in COLLECTIBLES] + [(22656, 1), (54694, 1)])},
    "vending":  {"cash": (50, 300), "items": (1.0, [(s, 1) for s in DRINKS])},
    "jukebox":  {"cash": (100, 600), "items": (0.5, [(1828, 3), (1827, 1)])},
    "register": {"cash": (500, 3000), "items": (0.2, [(1827, 1)])},
    "computer": {"cash": (300, 1800), "items": (0.4, [(1828, 2), (54692, 1)])},
    "casino":   {"cash": (0, 0), "items": (0.15, [(22656, 2), (1827, 2), (55185, 1)])},
    "none":     {"cash": (0, 0), "items": (0.0, [])},
}


# ---------------------------------------------------------------------------
# registry / schema
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS world_object_state (
    avatar_oid      INTEGER NOT NULL,
    object_oid      INTEGER NOT NULL,
    state           TEXT NOT NULL,
    uses            INTEGER NOT NULL DEFAULT 0,
    last_at         INTEGER NOT NULL,
    contents_json   TEXT,
    PRIMARY KEY (avatar_oid, object_oid)
);
"""


def ensure_schema() -> None:
    db.conn().executescript(_SCHEMA)


def load(path: str = WORLD_OBJECTS_PATH) -> int:
    OBJECTS.clear()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError):
        logging.exception("[wo] cannot read %s", path)
        raw = {}
    for k, v in raw.items():
        try:
            OBJECTS[int(k)] = v
        except (TypeError, ValueError):
            continue
    vendor_catalog.catalog()
    kinds: Dict[str, int] = {}
    for o in OBJECTS.values():
        kinds[o.get("kind", "?")] = kinds.get(o.get("kind", "?"), 0) + 1
    logging.info("[wo] %d world objects %s", len(OBJECTS), kinds)
    return len(OBJECTS)


def get(oid: int) -> Optional[dict]:
    if not OBJECTS:
        load()
    return OBJECTS.get(int(oid))


def in_sector(sector_id: int) -> List[Tuple[int, dict]]:
    if not OBJECTS:
        load()
    return [(oid, o) for oid, o in OBJECTS.items() if int(o.get("sector_id", -1)) == int(sector_id)]


def _now() -> int:
    return int(time.time())


def _row(avatar_oid: int, oid: int):
    return db.conn().execute("SELECT * FROM world_object_state WHERE avatar_oid=? AND object_oid=?",
                             (int(avatar_oid), int(oid))).fetchone()


def _rows(avatar_oid: int) -> Dict[int, Any]:
    return {int(r["object_oid"]): r for r in db.conn().execute(
        "SELECT * FROM world_object_state WHERE avatar_oid=?", (int(avatar_oid),)).fetchall()}


def _set_state(avatar_oid: int, oid: int, state: str, contents: Optional[list] = None, bump: bool = False) -> None:
    db.conn().execute(
        "INSERT INTO world_object_state(avatar_oid, object_oid, state, uses, last_at, contents_json)"
        " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(avatar_oid, object_oid) DO UPDATE SET"
        " state=excluded.state, last_at=excluded.last_at, contents_json=excluded.contents_json,"
        " uses=world_object_state.uses + ?",
        (int(avatar_oid), int(oid), state, 1 if bump else 0, _now(),
         json.dumps(contents) if contents is not None else None, 1 if bump else 0))


def _clear_state(avatar_oid: int, oid: int) -> None:
    db.conn().execute("DELETE FROM world_object_state WHERE avatar_oid=? AND object_oid=?",
                      (int(avatar_oid), int(oid)))


def _relevance(avatar_oid: int, oid: int) -> int:
    try:
        return int(objectives.relevance_for(int(avatar_oid), int(oid)) or 0)
    except Exception:  # never break notifications on quest content
        logging.exception("[wo] relevance_for failed")
        return 0


# --- availability ----------------------------------------------------------

def container_status(avatar_oid: int, oid: int, obj: dict, row=None, now: Optional[int] = None) -> int:
    now = _now() if now is None else now
    if row is None:
        row = _row(avatar_oid, oid)
    if row is None:
        # legacy fixed-loot containers were tracked in db.looted
        if not obj.get("loot_table") and db.has_looted(avatar_oid, oid):
            return LOOT_INACTIVE
        return LOOT_LOCKED
    if row["state"] == "open":
        return LOOT_OPEN
    if row["state"] == "emptied":
        respawn = int(obj.get("respawn_s", 0) or 0)
        if respawn > 0 and now - int(row["last_at"]) >= respawn:
            return LOOT_LOCKED
        return LOOT_INACTIVE
    return LOOT_LOCKED


def trigger_available(avatar_oid: int, oid: int, obj: dict, row=None, now: Optional[int] = None) -> bool:
    """True when this avatar may (re)play the trigger."""
    now = _now() if now is None else now
    if row is None:
        row = _row(avatar_oid, oid)
    if row is None or row["state"] != "solved":
        return True
    if _relevance(avatar_oid, oid):
        return True          # a pending quest step always gets another go
    cd = int(obj.get("cooldown_s", DEFAULT_MG_COOLDOWN) or 0)
    return cd > 0 and now - int(row["last_at"]) >= cd


def _busy_holder(oid: int) -> Optional[int]:
    holder = BUSY.get(int(oid))
    if holder is None:
        return None
    if minigames.get_active(holder) is None:      # aborted / disconnected
        BUSY.pop(int(oid), None)
        return None
    return holder


# ---------------------------------------------------------------------------
# notifications
# ---------------------------------------------------------------------------

def notification_fields(session) -> Optional[tuple]:
    """``worldObjectsNotificationMsg`` body for ``session`` or None."""
    if session.avatar_oid is None:
        return None
    objs = in_sector(session.sector_id)
    if not objs:
        return None
    av = int(session.avatar_oid)
    rows = _rows(av)
    now = _now()
    mg, loot = [], []
    for oid, o in objs:
        kind = o.get("kind")
        if kind == "minigame":
            holder = _busy_holder(oid)
            if holder is not None:
                status, players = MG_PLAYED_BY, [_OID(holder)]
            elif not trigger_available(av, oid, o, rows.get(oid), now):
                status, players = MG_SOLVED_BY, [_OID(av)]
            else:
                status, players = MG_NOT_PLAYED, []
            mg.append((_OID(oid), _Byte(status), _SID(_relevance(av, oid)), players, [], []))
        elif kind == "container":
            status = container_status(av, oid, o, rows.get(oid), now)
            loot.append((_OID(oid), _Byte(status), _SID(_relevance(av, oid)), [], []))
    if not mg and not loot:
        return None
    return (mg, loot, [], [])


def _signature(fields: tuple) -> tuple:
    mg, loot = fields[0], fields[1]
    return (tuple((int(r[0]), int(r[1]), int(r[2]), tuple(int(p) for p in r[3])) for r in mg),
            tuple((int(r[0]), int(r[1]), int(r[2])) for r in loot))


async def send_notifications(session, force: bool = True) -> None:
    fields = notification_fields(session)
    if fields is None:
        return
    sig = _signature(fields)
    if not force and session.extra.get("wo_sig") == (session.sector_id, sig):
        return
    session.extra["wo_sig"] = (session.sector_id, sig)
    try:
        await send_packet(session, P.worldObjectsNotificationMsg, *fields)
    except Exception:
        logging.debug("[wo] notify failed for %s", session.avatar_oid, exc_info=True)


async def notify_sector(sector_id: int) -> None:
    peers = _IO.get("sector_sessions")
    for s in list(peers(sector_id) if peers else []):
        await send_notifications(s, force=False)


async def ticker() -> None:
    """Push respawns / cooldown expiries to everyone online."""
    while True:
        await asyncio.sleep(TICK_S)
        online = _IO.get("online")
        for s in list(online() if online else []):
            try:
                await send_notifications(s, force=False)
            except Exception:
                logging.exception("[wo] ticker")


# ---------------------------------------------------------------------------
# items, bags and money
# ---------------------------------------------------------------------------

def item_row(it: dict, *, is_new: bool = True, price: Optional[int] = None) -> dict:
    """Catalog / plan item dict -> ``db.items``-shaped mapping (for itemwire)."""
    t = int(it.get("item_type", P.IT_VALUABLE))
    ex: Dict[str, Any] = {}
    if t == P.IT_CLOTH:
        ex = {"resource_id": int(it.get("resource_id", 0)), "slots": 1 << int(it.get("slot_index", 1)),
              "condition": 1.0, "condition_decrease": 0.0}
    elif t == P.IT_BAG:
        ex = {"slots": int(it.get("slots", 8))}
    return {"item_type": t, "stable_id": int(it.get("stable_id", 0)), "icon_id": int(it.get("icon_id", 0)),
            "rarity": int(it.get("rarity", 3)), "price": int(it.get("price", 0) if price is None else price),
            "coin_price": 0, "required_skill": 1, "stacking": 1,
            "quest_relevant": bool(it.get("quest_relevant", False)), "binding": 0, "is_bound": False,
            "is_locked": False, "is_placeholder": False, "is_new": bool(is_new),
            "extra_json": json.dumps(ex) if ex else None}


def cheque_row(cents: int) -> dict:
    return {"item_type": P.IT_CHEQUE, "stable_id": 0, "icon_id": 102359, "rarity": 1, "price": int(cents),
            "is_new": True, "extra_json": None}


def item_choice(row: dict) -> dict:
    """One ``itemChoice`` tagged-union value (vendor racks)."""
    msg, fields = itemwire.place_msg(row)
    return {_Byte(int(row.get("item_type", P.IT_VALUABLE))): fields}


def cash_of(avatar_oid: int) -> int:
    return int(db.adjust_cash(int(avatar_oid), 0))


async def send_money(session, serial: int = 0, as_answer: bool = False) -> int:
    """Mirror the DB cash to the client's money display (chequeNotificationMsg)."""
    cash = cash_of(session.avatar_oid)
    await send_packet(session, P.chequeNotificationMsg, Serial(serial if as_answer else 0), _Price(cash))
    return cash


def _bag_capacity(avatar_oid: int) -> List[Tuple[int, int]]:
    """[(bag_id, slots)] of the bags the avatar carries (main bag always)."""
    caps = [(P.BI_MainBag, MAIN_BAG_SLOTS)]
    for r in db.conn().execute("SELECT slot_id, extra_json FROM items WHERE owner_oid=? AND bag_id=? AND item_type=?",
                               (int(avatar_oid), P.BI_Player, P.IT_BAG)).fetchall():
        sid = int(r["slot_id"])
        if sid in (P.SI_SecondaryBag, P.SI_TertiaryBag):
            caps.append((BAG_SLOTS[sid], int(itemwire.extra(r).get("slots", 8))))
    return caps


def free_slot(avatar_oid: int) -> Optional[Tuple[int, int]]:
    for bag, n in _bag_capacity(avatar_oid):
        s = db.first_empty_slot(int(avatar_oid), bag, max_slots=n)
        if s is not None:
            return bag, s
    return None


def store_item(avatar_oid: int, row: dict) -> Optional[Tuple[int, int]]:
    spot = free_slot(avatar_oid)
    if spot is None:
        return None
    bag, slot = spot
    kw = {k: row[k] for k in ("item_type", "stable_id", "icon_id", "rarity", "price", "quest_relevant", "is_new",
                              "extra_json") if k in row}
    db.add_item(int(avatar_oid), bag_id=bag, slot_id=slot, **kw)
    return bag, slot


async def give_item(session, it: dict, serial: int = 0, *, price: Optional[int] = None) -> Optional[Tuple[int, int]]:
    """Persist + place one catalog item into the first free bag slot.  With
    ``serial`` the placement doubles as the answer to that question."""
    row = item_row(it, price=price)
    spot = store_item(session.avatar_oid, row)
    if spot is None:
        return None
    msg, args = itemwire.place_args(row, spot[0], spot[1], serial)
    await send_packet(session, msg, *args)
    return spot


def ensure_main_bag(avatar_oid: int) -> None:
    r = db.item_at(int(avatar_oid), P.BI_Player, P.SI_MainBag)
    if r is None:
        db.add_item(int(avatar_oid), bag_id=P.BI_Player, slot_id=P.SI_MainBag, item_type=P.IT_BAG,
                    stable_id=MAIN_BAG_STABLE_ID, icon_id=MAIN_BAG_ICON, rarity=1, price=0,
                    extra_json=json.dumps({"slots": MAIN_BAG_SLOTS}))
    # legacy placeholder starter items (stable 1/2 with a non-existent icon) -> real junk
    for sid, new in ((1, 1824), (2, 1825)):
        it = vendor_catalog.item(new)
        if it:
            db.conn().execute("UPDATE items SET stable_id=?, icon_id=?, price=?, rarity=? WHERE owner_oid=? AND"
                              " stable_id=? AND icon_id=1 AND item_type=?",
                              (new, int(it["icon_id"]), int(it["price"]), int(it["rarity"]), int(avatar_oid), sid,
                               P.IT_VALUABLE))


async def send_inventory(session) -> None:
    """Login: equipped bags + clothes, every bag's contents, then the money."""
    av = int(session.avatar_oid)
    ensure_main_bag(av)
    rows = db.items_for(av)
    player = [r for r in rows if int(r["bag_id"]) == P.BI_Player]
    player.sort(key=lambda r: (0 if int(r["item_type"]) == P.IT_BAG else 1, int(r["slot_id"])))
    bags_present = {P.BI_MainBag} | {BAG_SLOTS[int(r["slot_id"])] for r in player
                                     if int(r["item_type"]) == P.IT_BAG and int(r["slot_id"]) in BAG_SLOTS}
    for r in player:
        d = dict(r)
        d["is_new"] = False
        msg, args = itemwire.place_args(d, P.BI_Player, int(r["slot_id"]))
        await send_packet(session, msg, *args)
    for r in rows:
        b = int(r["bag_id"])
        if b in bags_present:
            d = dict(r)
            d["is_new"] = False
            msg, args = itemwire.place_args(d, b, int(r["slot_id"]))
            await send_packet(session, msg, *args)
    db.conn().execute("UPDATE items SET is_new=0 WHERE owner_oid=?", (av,))
    await send_money(session)


# ---------------------------------------------------------------------------
# loot generation
# ---------------------------------------------------------------------------

def _rng_for(avatar_oid: int, oid: int) -> random.Random:
    return random.Random(f"{avatar_oid}:{oid}:{time.time_ns()}")


def _draw(rng: random.Random, pool: List[Tuple[Any, float]]) -> Optional[dict]:
    if not pool:
        return None
    tot = sum(w for _, w in pool)
    v = rng.random() * tot
    pick = pool[-1][0]
    for key, w in pool:
        v -= w
        if v <= 0:
            pick = key
            break
    if pick in ("cloth", "bag"):
        cands = vendor_catalog.by_category(pick)
        if pick == "bag":
            cands = [c for c in cands if c.get("slots", 0) <= 12]
        return dict(rng.choice(cands)) if cands else None
    return vendor_catalog.item(int(pick))


def generate_loot(table: str, rng: random.Random, scale: float = 1.0) -> List[dict]:
    """List of loot entries: catalog item dicts and ``{"cheque": cents}``."""
    t = LOOT_TABLES.get(table) or LOOT_TABLES["trash"]
    out: List[dict] = []
    p, lo, hi = t["cash"]
    if p > 0 and rng.random() < p:
        out.append({"cheque": int(rng.randint(lo, hi) * scale)})
    lo_r, hi_r = t["rolls"]
    for _ in range(rng.randint(lo_r, hi_r)):
        it = _draw(rng, t["pool"])
        if it:
            out.append(it)
    if not out:          # never hand out an empty container
        it = _draw(rng, t["pool"])
        out.append(it if it else {"cheque": max(1, lo)})
    return out[:8]


def _contents_for(avatar_oid: int, oid: int, obj: dict) -> List[dict]:
    if obj.get("loot") and not obj.get("loot_table"):
        return [dict(it) for it in obj["loot"]]
    return generate_loot(str(obj.get("loot_table", "trash")), _rng_for(avatar_oid, oid),
                         float(obj.get("cash_scale", 1.0)))


# ---------------------------------------------------------------------------
# containers
# ---------------------------------------------------------------------------

async def open_container(session, serial: int, oid: int, obj: dict) -> None:
    """Client ``LootContainerLogic``: progress bar for ``open_time`` s, then
    ack + ``openLootContainerMsg(n)`` + one placement per slot."""
    av = int(session.avatar_oid)
    if session.extra.get("loot"):
        await send_reject(session, serial, 0, "another container is open")
        return
    row = _row(av, oid)
    status = container_status(av, oid, obj, row)
    if status == LOOT_INACTIVE:
        await send_reject(session, serial, 0, "It's empty. Come back later.")
        return
    if status == LOOT_OPEN and row is not None and row["contents_json"]:
        contents = json.loads(row["contents_json"])
    else:
        contents = _contents_for(av, oid, obj)
        _set_state(av, oid, "open", contents)
    session.extra["loot"] = {"oid": int(oid), "slots": {}, "pending": True}

    async def _deliver() -> None:
        await asyncio.sleep(float(obj.get("open_time", 2.0)))
        cur = session.extra.get("loot") or {}
        if session.avatar_oid is None or cur.get("oid") != int(oid):
            return
        session.extra["loot"] = {"oid": int(oid), "slots": {i: it for i, it in enumerate(contents)}, "taken": []}
        await send_ack(session, serial)
        await send_packet(session, P.openLootContainerMsg, _Byte(len(contents)))
        for i, it in enumerate(contents):
            row_ = cheque_row(it["cheque"]) if "cheque" in it else item_row(it)
            msg, args = itemwire.place_args(row_, P.BI_LootBag, i)
            await send_packet(session, msg, *args)
        await notify_sector(session.sector_id)

    asyncio.create_task(_deliver())


async def take_loot(session, serial: int, slot: int) -> None:
    loot = session.extra.get("loot")
    if not loot or loot.get("pending") or slot not in loot["slots"] or session.avatar_oid is None:
        await send_reject(session, serial, 0, "nothing there")
        return
    it = loot["slots"][slot]
    if "cheque" in it:
        loot["slots"].pop(slot)
        db.adjust_cash(session.avatar_oid, int(it["cheque"]))
        await send_money(session, serial, as_answer=True)
    else:
        spot = await give_item(session, it, serial)
        if spot is None:
            await send_reject(session, serial, 0, "Your bags are full.")
            return
        loot["slots"].pop(slot)
        loot.setdefault("taken", []).append(int(it.get("stable_id", 0)))
    _set_state(session.avatar_oid, loot["oid"], "open", list(loot["slots"].values()))
    if not loot["slots"]:
        await finish_loot(session)


async def finish_loot(session) -> None:
    """Window closed / last slot taken."""
    loot = session.extra.pop("loot", None)
    if not loot or loot.get("pending") or session.avatar_oid is None:
        return
    oid = int(loot["oid"])
    obj = get(oid) or {}
    if loot["slots"]:
        _set_state(session.avatar_oid, oid, "open", list(loot["slots"].values()))
    else:
        _set_state(session.avatar_oid, oid, "emptied", [], bump=True)
        if not obj.get("loot_table"):
            db.mark_looted(session.avatar_oid, oid)
        if hasattr(objectives, "on_loot"):
            await objectives.on_loot(session, oid, item_ids=tuple(loot.get("taken", ())))
    await notify_sector(session.sector_id)


# ---------------------------------------------------------------------------
# minigame triggers
# ---------------------------------------------------------------------------

async def start_trigger(session, serial: int, oid: int, obj: dict) -> None:
    av = int(session.avatar_oid)
    chat = _IO.get("chat")
    need = int(obj.get("skill", 1) or 1)
    avatar = db.get_avatar(av)
    have = int(avatar["skill_level"]) if avatar is not None else 1
    if have < need:
        await send_reject(session, serial, 0, f"Requires skill level {need}.")
        return
    if minigames.get_active(av) is not None:
        await send_reject(session, serial, 0, "minigame already running")
        return
    holder = _busy_holder(oid)
    if holder is not None and holder != av:
        await send_reject(session, serial, 0, "Someone is already working on that.")
        return
    if not trigger_available(av, oid, obj):
        await send_reject(session, serial, 0, "Already cracked. Come back later.")
        return
    stake = int(obj.get("stake", 0) or 0)
    if stake:
        if cash_of(av) < stake:
            await send_reject(session, serial, 0, "You can't afford the stake.")
            if chat:
                await chat(session, f"This game costs ${stake / 100:.2f} to play.")
            return
        db.adjust_cash(av, -stake)
    mg_type = int(obj.get("minigame_type", P.MC_CodeCracker))
    kwargs = {k: obj[k] for k in ("duration_s", "num_types", "width", "height") if k in obj}
    await send_ack(session, serial)
    g = await minigames.start(send_packet, session, mg_type, **kwargs)
    if g is None:
        if stake:
            db.adjust_cash(av, stake)
        if chat:
            await chat(session, "Could not start the minigame.")
        return
    if stake:
        await send_money(session)
    BUSY[int(oid)] = av
    session.extra["active_trigger"] = int(oid)
    await notify_sector(session.sector_id)


def _payout(obj: dict, game, skill: int, rng: random.Random) -> Tuple[int, List[dict]]:
    reward = REWARD_TABLES.get(str(obj.get("reward", "none")), REWARD_TABLES["none"])
    score = int(getattr(game, "score", 0) or 0)
    stake = int(obj.get("stake", 0) or 0)
    if stake:
        mult = min(10, 2 + score // 600)
        cash = stake * mult
    else:
        lo, hi = reward["cash"]
        cash = int(rng.randint(lo, hi) * (1.0 + 0.25 * (max(1, skill) - 1))) if hi > 0 else 0
    items: List[dict] = []
    p, pool = reward["items"]
    if pool and rng.random() < p:
        it = _draw(rng, pool)
        if it:
            items.append(it)
    return cash, items


async def on_minigame_finished(session, game, result: int) -> Optional[int]:
    """Called from game_server's minigames.on_finished hook.  Returns the
    trigger oid that was played (or None for minigames without a trigger)."""
    oid = session.extra.pop("active_trigger", None)
    if oid is None:
        return None
    oid = int(oid)
    if BUSY.get(oid) == session.avatar_oid:
        BUSY.pop(oid, None)
    obj = get(oid) or {}
    if result == P.GR_Victory and session.avatar_oid is not None:
        av = int(session.avatar_oid)
        _set_state(av, oid, "solved", None, bump=True)
        cash, items = _payout(obj, game, int(obj.get("skill", 1) or 1), _rng_for(av, oid))
        chat = _IO.get("chat")
        got = []
        if cash:
            db.adjust_cash(av, cash)
            await send_money(session)
            got.append(f"${cash / 100:.2f}")
        for it in items:
            if await give_item(session, it):
                got.append(it.get("name", "an item"))
                if hasattr(objectives, "on_item_acquired"):
                    await objectives.on_item_acquired(session, int(it["stable_id"]), 1, source_oid=oid)
        if chat and got:
            verb = "won" if obj.get("stake") else "found"
            await chat(session, f"You {verb} " + ", ".join(got) + ".")
        if int(obj.get("minigame_type", 0)) == P.MC_LockCracker:
            # safes / strongboxes / doors cracked -> progression break-in counter
            try:
                from server import progression
                await progression.on_event(session, "breakin_completed", sector_id=int(session.sector_id),
                                           object_oid=oid)
            except Exception:
                logging.exception("[wo] progression breakin_completed failed")
    await notify_sector(session.sector_id)
    return oid


async def release_session(session) -> None:
    """Logout / disconnect: free any trigger lock and drop an open loot window."""
    oid = session.extra.pop("active_trigger", None)
    if oid is not None and BUSY.get(int(oid)) == session.avatar_oid:
        BUSY.pop(int(oid), None)
    session.extra.pop("loot", None)


# ---------------------------------------------------------------------------
# object action dispatch
# ---------------------------------------------------------------------------

async def object_action(session, serial: int, oid: int, action: int) -> bool:
    """``executeObjectActionMsg`` on a registered object.  Returns False when
    ``oid`` is not a world object (caller falls back)."""
    obj = get(oid)
    if obj is None:
        return False
    kind = obj.get("kind")
    if kind == "minigame" and action == P.AC_StartMiniGame:
        await start_trigger(session, serial, oid, obj)
    elif kind == "container" and action == P.AC_OpenLootContainer:
        await open_container(session, serial, oid, obj)
    else:
        await send_ack(session, serial)
        if hasattr(objectives, "on_use"):
            await objectives.on_use(session, oid)
    return True


# ---------------------------------------------------------------------------
# vendors
# ---------------------------------------------------------------------------

def _vendor_bag_common(label: int) -> tuple:
    return (_SID(int(label)), _Price(0), _CoinPrice(0), _ReqSkill(1), _Stack(1), _Rarity(3), _IsQR(False),
            _Binding(0), _IsBound(False), _IsLocked(False), _IsPH(False), _IsNew(False), _IconID(0), [])


async def _send_rack(session, serial: int, shop: str, stock: List[dict], label: int) -> None:
    session.extra["vendor"] = {"shop": shop, "stock": stock}
    items = [item_choice(item_row(it, is_new=False)) for it in stock]
    await send_packet(session, P.placeBagItemWithItemListMsg, Serial(serial), BagID(P.BI_Player),
                      SlotID(P.SISpecial_VendorBag), *_vendor_bag_common(label), items)
    buy, sell = vendor_catalog.rates(shop)
    await send_packet(session, P.vendorDiscountMsg, _Short(buy), _Short(sell))
    await send_money(session)


async def open_vendor(session, serial: int, npc) -> None:
    shop, stock = vendor_catalog.stock_for_npc(npc)
    session.last_vendor_title = int(getattr(npc, "title_stable_id", 0) or 0)
    label = int(getattr(npc, "title_stable_id", 0) or 0) or vendor_catalog.VENDOR_BAG_LABEL_STABLE_ID
    await _send_rack(session, serial, shop, stock, label)


async def open_easy_buy(session, serial: int) -> None:
    stock = vendor_catalog.stock_for(vendor_catalog.EASY_BUY, 0)
    await _send_rack(session, serial, vendor_catalog.EASY_BUY, stock, vendor_catalog.VENDOR_BAG_LABEL_STABLE_ID)


async def buy(session, serial: int, slot: int) -> None:
    chat = _IO.get("chat")
    v = session.extra.get("vendor")
    if not v:
        # legacy path: a vendor opened before this module (title only)
        title = int(getattr(session, "last_vendor_title", 0) or 0)
        stock = vendor_catalog.get_inventory(title)
        v = {"shop": "general", "stock": stock}
    if not (0 <= slot < len(v["stock"])):
        await send_reject(session, serial, 0, "no such item")
        return
    it = v["stock"][slot]
    price = vendor_catalog.buy_price(it, v["shop"])
    if cash_of(session.avatar_oid) < price:
        await send_reject(session, serial, 0, "You can't afford that.")
        return
    if free_slot(session.avatar_oid) is None:
        await send_reject(session, serial, 0, "Your bags are full.")
        return
    db.adjust_cash(session.avatar_oid, -price)
    spot = await give_item(session, it, serial)
    if spot is None:          # raced to full
        db.adjust_cash(session.avatar_oid, price)
        await send_reject(session, serial, 0, "Your bags are full.")
        return
    await send_money(session)
    if hasattr(objectives, "on_item_acquired"):
        await objectives.on_item_acquired(session, int(it["stable_id"]), 1, source_oid=0)
    logging.info("[econ] oid=%s bought %s for %d (%s)", session.avatar_oid, it.get("stable_id"), price, v["shop"])


async def sell(session, bag: int, slot: int) -> None:
    chat = _IO.get("chat")
    row = db.item_at(session.avatar_oid, bag, slot)
    if row is None:
        return
    if bool(row["quest_relevant"]):
        if chat:
            await chat(session, "You can't sell quest items.")
        msg, args = itemwire.place_args(dict(row), bag, slot)
        await send_packet(session, msg, *args)          # undo the client's optimistic removal
        return
    if bag == P.BI_Player and int(row["item_type"]) == P.IT_BAG:
        inner = BAG_SLOTS.get(slot)
        if slot == P.SI_MainBag or (inner is not None and db.conn().execute(
                "SELECT 1 FROM items WHERE owner_oid=? AND bag_id=? LIMIT 1", (session.avatar_oid, inner)).fetchone()):
            if chat:
                await chat(session, "Empty that bag before selling it.")
            msg, args = itemwire.place_args(dict(row), bag, slot)
            await send_packet(session, msg, *args)
            return
    shop = (session.extra.get("vendor") or {}).get("shop", "general")
    pay = vendor_catalog.sell_price(int(row["price"]) or 1, shop)
    db.remove_item(session.avatar_oid, bag, slot)
    db.adjust_cash(session.avatar_oid, pay)
    await send_packet(session, P.placeNoneItemMsg, Serial(0), BagID(bag), SlotID(slot))
    await send_money(session)
    logging.info("[econ] oid=%s sold %s for %d (%s)", session.avatar_oid, row["stable_id"], pay, shop)


def close_vendor(session) -> None:
    session.extra.pop("vendor", None)
