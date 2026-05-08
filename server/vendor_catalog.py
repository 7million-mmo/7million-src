"""Per-vendor inventories.

Each vendor NPC has a ``title_stable_id`` (eng_npcTitle.csv id) describing
its trade — Bag Vendor, Clothing Vendor, Tool Vendor, Barkeeper, etc. We
key the inventory by that title id so every Bag Vendor in every sector
sells the same starter wares.

An "item" entry is a dict consumed by ``server.quests._item_choice`` —
the same helper that builds quest reward descriptors. Each item must
specify at minimum ``stable_id`` (for the in-game label), ``price`` and
``item_type`` (one of the Protocol ``IT_*`` constants). Optional fields
fall back to sane defaults inside ``_item_choice``.
"""

from __future__ import annotations

from typing import Dict, List

from client.libs.network import Protocol as P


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


# Item factory shorthands ---------------------------------------------------

# Real icon-resource IDs from data/config/iconResourceManager_mapping.inc.
# The client's IconResourceManager.getIcon(resourceID) only returns a real
# icon node when the ID is registered there; sending icon_id=0 produces the
# "Icon Resource ID unknown: 0" warning and a red ? placeholder. Each
# inventory entry below is paired with a known-good resource ID.

# Picked from the mapping keys — a small varied sampler.
_GENERIC_ICONS = [
    101593, 101594, 101597, 101598, 101607, 101615, 101646, 101652,
    101658, 101659, 101660, 101661, 101662, 101663, 101672, 101673,
    101674, 101678, 101683, 101748, 101822, 102312, 102313, 102314,
    102315, 102316, 102317, 102318, 102319, 102321, 102322, 102323,
]


def _val(stable_id: int, price: int, *, rarity: int = 3,
         icon_id: int | None = None) -> dict:
    """Generic IT_VALUABLE item (no slot, no body-type restriction)."""
    if icon_id is None:
        # Cycle through the generic icon pool by stable_id so each item
        # gets a stable, distinct picture.
        icon_id = _GENERIC_ICONS[stable_id % len(_GENERIC_ICONS)]
    return {
        "stable_id": stable_id,
        "price": price,
        "item_type": P.IT_VALUABLE,
        "rarity": rarity,
        "icon_id": icon_id,
    }


# Vendor bag display label (shown above the wares grid in VendorDialog).
# 51868 is the EasyBuyVendor stable id used by the client; reuse it as a
# safe fallback name.
VENDOR_BAG_LABEL_STABLE_ID = 51868


# Per-title inventories. Stable ids are pulled from data/texts/eng_item.csv
# so the client can render real names; if the id is unknown the client
# falls back to the numeric id which is good enough for now.
INVENTORIES: Dict[int, List[dict]] = {
    T_BAG_VENDOR: [
        # Real bag stable ids from data/texts/eng_item.csv.
        _val(101,   75),   # Tiny Bag
        _val(102,  120),   # Medium Bag
        _val(103,  240, rarity=4),   # Very Large Bag
        _val(104,  500, rarity=5),   # King-Size Bag
        _val( 29,   45),   # Main Bag
        _val(168,  180),   # Tool Bag
    ],
    T_CLOTH_VENDOR: [
        _val(1035,  60),   # Redwhite Plaid Short Shirt
        _val(1038,  60),   # White Top
        _val(1041, 150),   # Black Dress Top
        _val(1042, 150),   # Black Dress Skirt
        _val(1044, 220),   # Black Suit Jacket
        _val(1212,  90),   # Blue Woolen Top
        _val(1216,  55),   # Red T-Shirt Labeled
        _val(1219, 110),   # Black Strapless Top
    ],
    T_PLAN_VENDOR: [
        _val(  61, 300),   # Plan: The Covered Market
        _val(  85, 450),   # Plan: Minimarket
        _val( 116, 600),   # Plan: Warehouse
        _val(1982, 900, rarity=4),   # Plan: Pavillion
        _val(1983, 750),   # Plan: Green Man Florists
    ],
    T_TOOL_VENDOR: [
        _val( 168, 180),   # Tool Bag
        _val(1034,  45),   # Brown Cowboy Hat (placeholder accessory)
        _val(1040,  85),   # Black Pumps
        _val(1045, 110),   # Black Leather Shoes
    ],
    T_BARKEEPER: [
        # Heart consumables make a good "barkeeper" stand-in until real
        # drink items are wired up.
        _val(2149,  12),   # Heart (any)
        _val(2204,  25),   # Male Heart
        _val(2205,  25),   # Female Heart
        _val(2200,  60),   # Lawford Heart
        _val(2203,  60),   # Stimato Heart
    ],
    T_GENERAL: [
        _val(1036,  20),   # Low Bluedark Jeans
        _val(1039,  55),   # Black Sport's Trousers Bootcut
        _val(1043, 110),   # Black Suit Trousers
        _val(1050, 240, rarity=4),   # White Dicky Shirt
        _val(1058, 475, rarity=5),   # Black Sport's Trousers
    ],
    T_GEN_TOOL: [
        _val( 168,  30),   # Tool Bag
        _val(1208,  70),   # Brown Leather Shoes
        _val(1214, 155),   # Brown Pumps
        _val(1215, 300, rarity=4),   # Silver Heeled Peeptoes
    ],
    T_SPECIALS: [
        _val(2873, 900, rarity=5),   # Plan: Elysium Fields Retirement Home
        _val(2885, 1800, rarity=5),  # Plan: Cam's Cornershop
        _val(2889, 3500, rarity=6),  # Plan: 'Fine Tuned' Music Workshop
    ],
}


# Default fallback for vendors with an unknown title.
_DEFAULT_INVENTORY: List[dict] = INVENTORIES[T_GENERAL]


def get_inventory(title_stable_id: int) -> List[dict]:
    """Return the (read-only) wares list for the given vendor title."""
    return INVENTORIES.get(int(title_stable_id), _DEFAULT_INVENTORY)


def item_at_slot(title_stable_id: int, slot: int) -> dict | None:
    """Return the inventory entry shown at the given vendor-bag slot."""
    inv = get_inventory(title_stable_id)
    if 0 <= slot < len(inv):
        return inv[slot]
    return None
