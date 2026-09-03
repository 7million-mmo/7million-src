# 7Million Expansion — 01 · Prioritised Plan

Layers are additive; each is independently shippable and validated by
`python3 tools/expansion/validate.py`.

| # | Layer | Deliverable | Status |
| --- | --- | --- | --- |
| **A** | **Structural framework + modular kit + first interior** | `tools/expansion/*`, `kit_lawford_motel` (25 pieces), `target_motel_lc` interior wired both ways into Lawford, server spawn table, sample district plan | **done — this package** |
| B | Interior roll-out | Floorplan JSONs for the 30 Lawford `target_*` stubs referenced by `targetsForSector` (cheap hotels, diner, casinos, condos …) built with kit A; two more kit families derived from Curam (`wall_brick*/wall_wood_old/roof06`) and Stimato (`wall_stimato*/wall_old_white01/ship_metal_hull01`) | next |
| C | Exterior districts | Build `hub_lawford_palmview` from the validated plan; add Curam/Stimato hubs by tiling their chunks; connect with double-door portals; minimap `.txo` per district | after B feedback |
| D | Gameplay population | Place `Container`, `Obstacle`, `MiniGameTrigger`, `Sign` entities via sidecars; server objective triggers (enter-sector, talk-to-NPC, loot-container) so `quests.json` chains become real; vendor stock per interior | after C |
| E | Quest lines | Three faction arcs (Curam / Lawford / Stimato) + shared "Palmview" side arc using existing `eng_quest.csv` ids where present, new ids ≥ 40000 otherwise | after D |
| F | Polish | Per-district `blightset` tuning, ambient sound hooks (`data/sounds`), achievements for exploration, German text parity | last |

## Why this order
* A unblocks everything: without portal geometry nothing is reachable, and
  without a kit nothing can be built in-style.
* B is data-only once A exists (one JSON per interior).
* C reuses the same sidecar/registry mechanics proven in A.
* D/E need places to put things (B, C).

## Budget guard-rails (from the audit)
* ≤ 4 000 tris per interior chunk, ≤ 25 textures per sector folder.
* Interiors stay within one 80-unit cell where possible (the motel spans 4
  cells only because it straddles the origin — streaming radius 2.9 covers it).
* No new texture files; only `.txo` copies.
