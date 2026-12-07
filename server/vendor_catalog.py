"""Shops and the item economy.

Every sellable item is a real client item from ``data/expansion/item_catalog.json``
(built by ``tools/expansion/build_item_catalog.py``): an ``eng_item.csv`` stable
id (canonical name) + an icon resource id whose texture depicts it, plus the
``clothes.ini`` resource id / body slot for clothing.  Prices are in **cents**
(the client's ``Money.dollarCentRelation`` is 100).

A vendor NPC's stock is chosen from its *shop type*:

* explicit ``"shop": "<type>"`` on the NPC record in ``data/scenes_meta`` wins;
* else the NPC title (``eng_npcTitle.csv``: Bag / Clothing / Tool Vendor,
  Barkeeper, Specials) picks it;
* else (title 7 "General", the bulk of the generated vendors) the scene the
  vendor stands in does: bars/pubs/clubs -> bar, casinos/betting/arcades ->
  casino cashier, junk/auction/pipe/antiques -> pawn, garment/tanning/
  theatre -> clothing, everything else -> general store.

Stock is deterministic per NPC (seeded by its oid) so a shop shows the same
rack every visit, and clothing racks prefer the faction of the vendor's city.
The client renders sell prices from ``vendorDiscountMsg(buy%, sell%)``; the
server pays exactly ``price * sell% // 100`` so the tooltip never lies.
"""

from __future__ import annotations

import glob
import json
import logging
import os
import random
from typing import Dict, List, Optional, Tuple

from client.libs.network import Protocol as P

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG_PATH = os.path.join(_HERE, "data", "expansion", "item_catalog.json")
META_DIR = os.path.join(_HERE, "data", "scenes_meta")

# Title ids — see data/texts/eng_npcTitle.csv
T_BAG_VENDOR    = 1
T_CLOTH_VENDOR  = 2
T_PLAN_VENDOR   = 3
T_TRAINER       = 4
T_TOOL_VENDOR   = 5
T_BARKEEPER     = 6
T_GENERAL       = 7
T_GEN_TOOL      = 8
T_SPECIALS      = 9

# Vendor bag display label (shown above the wares grid in VendorDialog).
# 51868 is the EasyBuyVendor stable id used by the client.
VENDOR_BAG_LABEL_STABLE_ID = 51868
EASY_BUY = "easybuy"

# shop type -> (buy %, sell %) for vendorDiscountMsg
RATES: Dict[str, Tuple[int, int]] = {
    "general": (100, 40), "bar": (100, 30), "casino": (100, 50), "pawn": (110, 60), "clothing": (100, 40),
    "bags": (100, 40), "hardware": (100, 40), "specials": (120, 55), EASY_BUY: (115, 35),
}

_CATALOG: Dict[int, dict] = {}
_NPC_META: Dict[int, dict] = {}        # npc oid -> {"scene", "shop", "name", "faction"}
_SECTOR_SCENE: Dict[int, str] = {}


# ---------------------------------------------------------------------------
# catalog
# ---------------------------------------------------------------------------

def load_catalog(path: str = CATALOG_PATH) -> int:
    _CATALOG.clear()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)["items"]
    except (OSError, ValueError, KeyError):
        logging.exception("[econ] cannot read %s — shops and loot will be empty", path)
        return 0
    for sid, it in raw.items():
        rec = dict(it)
        rec["stable_id"] = int(sid)
        _CATALOG[int(sid)] = rec
    logging.info("[econ] item catalog: %d items", len(_CATALOG))
    return len(_CATALOG)


def catalog() -> Dict[int, dict]:
    if not _CATALOG:
        load_catalog()
    return _CATALOG


def item(stable_id: int) -> Optional[dict]:
    """Full catalog record (copy) or None."""
    it = catalog().get(int(stable_id))
    return dict(it) if it else None


def by_category(cat: str, faction: Optional[str] = None) -> List[dict]:
    out = [dict(v) for v in catalog().values() if v.get("category") == cat]
    if faction and cat == "cloth":
        pref = [v for v in out if v.get("faction") in (faction, "any")]
        out = pref or out
    return sorted(out, key=lambda v: v["stable_id"])


# ---------------------------------------------------------------------------
# NPC -> shop type
# ---------------------------------------------------------------------------

_SCENE_SHOPS = [
    ("casino", ("casino", "betting", "pennyarcade", "arena", "grandstand", "vipclub", "pub_vip")),
    ("bar", ("pub_", "nightclub", "musicpalace", "penthouse", "restaurant", "diner", "pizzashack", "distillery",
             "offlicense", "icecream", "cruiseship", "sailingdeck", "pirateship", "gunnerdeck")),
    ("pawn", ("junkshop", "auctioneers", "pipeshop", "locksmith", "artmuseum", "coveredmarket", "hauntedhouse",
              "mausoleum", "monastery", "cathedral", "chapel", "recordstore")),
    ("clothing", ("garmentfactory", "tanningsalon", "theatre", "operahouse", "filmstudio", "flowershop")),
    ("hardware", ("machinefactory", "tinningplant", "printworks", "freightbarge", "fishingtrawler", "gasstation",
                  "rnd", "cityprison", "trailer")),
]


def _faction_of_scene(scene: str) -> str:
    s = scene.lower()
    for key, fac in (("curam", "curam"), ("stimato", "stimato"), ("lawford", "lawford")):
        if key in s:
            return fac
    # target_<name>_<district code>: c* = Curam, l* = Lawford, s* = Stimato
    tail = s.rsplit("_", 1)[-1] if "_" in s else ""
    return {"c": "curam", "l": "lawford", "s": "stimato"}.get(tail[:1], "lawford")


def _load_npc_meta() -> None:
    if _NPC_META:
        return
    for path in sorted(glob.glob(os.path.join(META_DIR, "*.json"))):
        if path.endswith("_index.json"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                rec = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        scene = str(rec.get("scene_name") or os.path.basename(path)[:-5])
        try:
            _SECTOR_SCENE.setdefault(int(rec.get("sector_id", 0)), scene)
        except (TypeError, ValueError):
            pass
        for n in rec.get("npcs", []) or []:
            try:
                _NPC_META[int(n["oid"])] = {"scene": scene, "shop": n.get("shop"), "name": n.get("name", ""),
                                            "faction": _faction_of_scene(scene)}
            except (KeyError, TypeError, ValueError):
                continue


def shop_type(npc) -> str:
    """Shop type for a vendor ``NpcDef`` (or any object with oid/title/sector)."""
    _load_npc_meta()
    meta = _NPC_META.get(int(getattr(npc, "oid", 0)), {})
    if meta.get("shop") in RATES:
        return str(meta["shop"])
    title = int(getattr(npc, "title_stable_id", 0) or 0)
    by_title = {T_BAG_VENDOR: "bags", T_CLOTH_VENDOR: "clothing", T_TOOL_VENDOR: "hardware",
                T_GEN_TOOL: "hardware", T_BARKEEPER: "bar", T_SPECIALS: "specials", T_PLAN_VENDOR: "specials"}
    if title in by_title:
        return by_title[title]
    scene = meta.get("scene") or _SECTOR_SCENE.get(int(getattr(npc, "sector_id", 0) or 0), "")
    s = scene.lower()
    for shop, keys in _SCENE_SHOPS:
        if any(k in s for k in keys):
            return shop
    return "general"


def _faction_for(npc) -> str:
    _load_npc_meta()
    meta = _NPC_META.get(int(getattr(npc, "oid", 0)), {})
    if meta.get("faction"):
        return meta["faction"]
    return _faction_of_scene(_SECTOR_SCENE.get(int(getattr(npc, "sector_id", 0) or 0), ""))


# ---------------------------------------------------------------------------
# stock
# ---------------------------------------------------------------------------

def _pick(rng: random.Random, pool: List[dict], n: int) -> List[dict]:
    pool = list(pool)
    rng.shuffle(pool)
    return pool[:max(0, min(n, len(pool)))]


def build_stock(shop: str, seed: int = 0, faction: str = "lawford") -> List[dict]:
    """Deterministic rack for ``shop`` (max 24 items = two vendor columns)."""
    rng = random.Random(f"{shop}:{seed}")
    junk, drinks = by_category("junk"), by_category("drink")
    coll, bags = by_category("collectible"), by_category("bag")
    cloth = by_category("cloth", faction)
    if shop == "bar":
        stock = drinks + _pick(rng, [j for j in junk if j["stable_id"] in (1827, 54693, 1826)], 2)
    elif shop == "casino":
        stock = ([i for i in drinks if i["stable_id"] in (22656, 22658, 22659, 22660, 22654)]
                 + [i for i in junk if i["stable_id"] in (1827, 1828)] + _pick(rng, coll, 1))
    elif shop == "pawn":
        stock = coll + _pick(rng, [j for j in junk if j["price"] >= 40], 7) + _pick(rng, cloth, 4) + _pick(rng, bags, 2)
    elif shop == "clothing":
        by_slot: Dict[str, List[dict]] = {}
        for c in cloth:
            by_slot.setdefault(c["slot"], []).append(c)
        stock = []
        for slot in ("body", "legs", "jacket", "pullover", "head", "hands", "socks", "acc1", "acc2", "shoes"):
            stock += _pick(rng, by_slot.get(slot, []), 4 if slot in ("body", "legs", "jacket") else 2)
        stock = stock[:22]
    elif shop == "bags":
        small = sorted(bags, key=lambda b: (b.get("slots", 0), b["stable_id"]))
        seen, stock = set(), []
        for b in small:
            if b.get("slots") not in seen:
                seen.add(b.get("slots"))
                stock.append(b)
    elif shop == "hardware":
        stock = [j for j in junk if j["stable_id"] in (1824, 1825, 1826, 54693)] + _pick(rng, bags, 3) + \
                _pick(rng, drinks, 2)
    elif shop == "specials":
        stock = coll + [i for i in drinks if i["stable_id"] in (22656, 54694)] + _pick(rng, cloth, 6) + \
                [b for b in bags if b.get("slots", 0) >= 18][:2]
    elif shop == EASY_BUY:
        stock = drinks + [j for j in junk if j["stable_id"] in (1824, 1825, 1826, 1827, 1828)] + \
                sorted(bags, key=lambda b: b.get("slots", 0))[:3]
    else:   # general store
        stock = _pick(rng, drinks, 5) + _pick(rng, [j for j in junk if j["price"] >= 15], 5) + _pick(rng, cloth, 4) + \
                _pick(rng, bags, 2)
    out, seen_ids = [], set()
    for it in stock:
        if it["stable_id"] in seen_ids:
            continue
        seen_ids.add(it["stable_id"])
        out.append(it)
    return out[:24]


_STOCK_CACHE: Dict[Tuple[str, int, str], List[dict]] = {}


def stock_for(shop: str, seed: int = 0, faction: str = "lawford") -> List[dict]:
    key = (shop, int(seed), faction)
    if key not in _STOCK_CACHE:
        _STOCK_CACHE[key] = build_stock(shop, seed, faction)
    return _STOCK_CACHE[key]


def stock_for_npc(npc) -> Tuple[str, List[dict]]:
    shop = shop_type(npc)
    return shop, stock_for(shop, int(getattr(npc, "oid", 0)), _faction_for(npc))


def rates(shop: str) -> Tuple[int, int]:
    return RATES.get(shop, RATES["general"])


def buy_price(it: dict, shop: str) -> int:
    """What the player pays (cents)."""
    return max(1, int(it.get("price", 0)) * rates(shop)[0] // 100)


def sell_price(price: int, shop: str) -> int:
    """What a vendor of type ``shop`` pays for an item worth ``price``."""
    return max(1, int(price) * rates(shop)[1] // 100)


# ---------------------------------------------------------------------------
# legacy API (title-keyed) — kept for callers that only know a title id
# ---------------------------------------------------------------------------

def get_inventory(title_stable_id: int) -> List[dict]:
    """Stock of a generic vendor with this title (no scene context)."""
    from types import SimpleNamespace
    npc = SimpleNamespace(oid=int(title_stable_id), title_stable_id=int(title_stable_id), sector_id=0)
    return stock_for_npc(npc)[1]


def item_at_slot(title_stable_id: int, slot: int) -> Optional[dict]:
    inv = get_inventory(title_stable_id)
    if 0 <= slot < len(inv):
        return inv[slot]
    return None

