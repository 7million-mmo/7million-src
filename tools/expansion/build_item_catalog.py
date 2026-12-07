#!/usr/bin/env python3
"""Build ``data/expansion/item_catalog.json`` — the economy's item table.

Every entry is a *real* client item: its stable id is a row of
``data/texts/eng_item.csv`` (so the client shows the canonical name) and its
icon id is a key of ``data/config/iconResourceManager_mapping.inc`` whose
texture in ``data/textures/icons/icons.bam.pz`` depicts the item (matched by
the icon's file name, so no red "?" placeholders).  Clothing additionally
carries its ``clothes.ini`` resource id and body slot so it can be worn.

Used by ``server/vendor_catalog.py`` (shop stock, prices) and
``server/world_objects.py`` (loot tables).  Prices are in cents
(``Money.dollarCentRelation`` = 100).

    python3 tools/expansion/build_item_catalog.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sm_common  # noqa: E402

REPO = sm_common.REPO_ROOT
OUT = REPO / "data" / "expansion" / "item_catalog.json"

IT_CLOTH, IT_BAG, IT_VALUABLE = 1, 3, 5
SLOT_INDEX = {"head": 0, "body": 1, "pullover": 2, "jacket": 3, "hands": 4, "legs": 5, "socks": 6, "shoes": 7,
              "acc1": 8, "acc2": 9}
CLOTH_PRICE = {"head": 2200, "body": 2800, "pullover": 3900, "jacket": 6500, "hands": 1800, "legs": 3600,
               "socks": 700, "shoes": 4200, "acc1": 2500, "acc2": 3000}

# stable id -> (icon file stem, price cents, rarity, category)
VALUABLES = {
    # junk (canonical "j" items and the [J] pirate / haunted-house junk)
    1824: ("paper_clip", 15, 1, "junk"),
    1825: ("ballpoint_pen", 40, 1, "junk"),
    1826: ("bottle_opener", 60, 1, "junk"),
    1827: ("playing_cards", 120, 2, "junk"),
    1828: ("music_cd", 250, 2, "junk"),
    54690: ("3_feathers", 90, 2, "junk"),
    54691: ("book_blue", 180, 2, "junk"),
    54692: ("map_fragment", 300, 3, "junk"),
    54693: ("pipe_tobacco", 70, 1, "junk"),
    55186: ("dead_rat", 5, 1, "junk"),
    55189: ("skeleton", 45, 1, "junk"),
    55190: ("cockroaches", 5, 1, "junk"),
    # drinks ([J] bar items)
    22654: ("wine", 900, 2, "drink"),
    22656: ("cutty_sark_bottle", 2500, 3, "drink"),
    22657: ("wine_rare_01", 650, 2, "drink"),
    22658: ("martini_red", 450, 2, "drink"),
    22659: ("martini_blue", 600, 2, "drink"),
    22660: ("martini_yellow", 350, 2, "drink"),
    22661: ("obreedy_ale", 300, 1, "drink"),
    22662: ("canalside_heavy", 280, 1, "drink"),
    22663: ("beercase", 320, 1, "drink"),
    54694: ("cutty_sark_bottle", 1100, 2, "drink"),
    # collectibles (pawn shop / safes / jackpots)
    55184: ("chalice", 7500, 4, "collectible"),
    55185: ("crystal", 5500, 4, "collectible"),
    55187: ("violin", 4800, 4, "collectible"),
}

# bag stable ids with their slot count ("[Bag_NN]" in eng_item.csv)
BAG_ICON = {6: "Bag_XXSmall_01", 8: "Bag_XSmall_01", 10: "Bag_Small_01", 12: "Bag_Medium_01", 14: "Bag_Normal_01",
            16: "Bag_Large_01", 18: "Bag_XLarge_01", 24: "Bag_XLarge_02"}
BAG_PRICE = {6: 2500, 8: 4000, 10: 6000, 12: 8500, 14: 11000, 16: 15000, 18: 21000, 24: 36000}


def icon_names() -> dict:
    """icon file stem (lower case) -> resource id."""
    sm_common.init_panda()
    base = sm_common._PANDA_BASE
    from panda3d.core import Filename
    m = base.loader.loadModel(Filename.fromOsSpecific(str(REPO / "data/textures/icons/icons.bam.pz")))
    c0 = m.getChild(0)
    by_index = {i: c0.getChild(i).getName() for i in range(c0.getNumChildren())}
    mapping = sm_common.read_config(REPO / "data/config/iconResourceManager_mapping.inc")["ResourceIDs"]
    out = {}
    for rid, idx in sorted(mapping.items(), key=lambda kv: int(kv[0])):
        name = by_index.get(int(idx), "")
        stem = name.rsplit(".", 1)[0].lower()
        if stem and stem != "defaulticon" and int(rid) > 0:
            out.setdefault(stem, int(rid))
    return out


def item_rows() -> dict:
    rows = {}
    for line in (REPO / "data/texts/eng_item.csv").read_text("utf-8").splitlines():
        p = line.split(";", 2)
        if len(p) == 3 and p[0].isdigit():
            rows[int(p[0])] = (p[1], p[2])
    return rows


def clothes() -> dict:
    out, cur = {}, None
    for line in (REPO / "data/config/clothes.ini").read_text("latin-1").splitlines():
        m = re.match(r"Clothing (\S+): (\d+)", line)
        if m:
            cur = m.group(1)
            out[cur] = {"resource_id": int(m.group(2))}
            continue
        m = re.match(r"\s+Slot: (\S+)", line)
        if m and cur:
            out[cur]["slot"] = m.group(1)
    return out


def main() -> int:
    icons = icon_names()
    rows = item_rows()
    items = {}
    for sid, (stem, price, rarity, cat) in VALUABLES.items():
        if sid not in rows or stem.lower() not in icons:
            print("skip valuable", sid, stem)
            continue
        items[str(sid)] = {"name": rows[sid][1], "item_type": IT_VALUABLE, "icon_id": icons[stem.lower()],
                           "price": price, "rarity": rarity, "category": cat}
    for sid, (key, label) in rows.items():
        m = re.match(r"\[Bag_(\d+)\]", key)
        if m and int(m.group(1)) in BAG_ICON and BAG_ICON[int(m.group(1))].lower() in icons:
            n = int(m.group(1))
            items[str(sid)] = {"name": label, "item_type": IT_BAG, "icon_id": icons[BAG_ICON[n].lower()],
                               "price": BAG_PRICE[n], "rarity": 2 if n <= 12 else 3 if n <= 16 else 4,
                               "category": "bag", "slots": n}
    cl = clothes()
    for sid, (key, label) in rows.items():
        c = cl.get(key)
        if not c or c.get("slot") not in SLOT_INDEX:
            continue
        stem = re.sub(r"\d+$", "", re.sub(r"^(u|s|c|l|g)_", "", key.lower()))
        if stem not in icons:
            continue
        faction = {"u": "any", "c": "curam", "l": "lawford", "s": "stimato"}.get(key[0], "any") if key[1:2] == "_" else "any"
        # deterministic +-30 % spread so a rack doesn't show one price
        spread = 0.7 + ((sid * 2654435761) % 61) / 100.0
        items[str(sid)] = {"name": label, "item_type": IT_CLOTH, "icon_id": icons[stem],
                           "price": int(round(CLOTH_PRICE[c["slot"]] * spread / 50.0)) * 50,
                           "rarity": 2 if spread < 1.0 else 3, "category": "cloth", "faction": faction,
                           "slot": c["slot"], "slot_index": SLOT_INDEX[c["slot"]], "resource_id": c["resource_id"]}
    cats = {}
    for it in items.values():
        cats[it["category"]] = cats.get(it["category"], 0) + 1
    doc = {"schema": "7m.item_catalog", "version": 1, "generated_by": "tools/expansion/build_item_catalog.py",
           "price_unit": "cents", "counts": cats, "items": dict(sorted(items.items(), key=lambda kv: int(kv[0])))}
    OUT.write_text(json.dumps(doc, indent=1) + "\n", "utf-8")
    print(f"wrote {sm_common.rel(OUT)}: {len(items)} items {cats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
