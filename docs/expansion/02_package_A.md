# 7Million Expansion — 02 · Package A

Modular interior kit · Cashville Motel interior · world-expansion framework.

```
tools/expansion/
  sm_common.py         shared IO (.inc/.ini, registry materialisation), egg writer, vertex-light bake, bam bake
  kits.py              material table (canonical .txo + measured tile size) and 25 piece generators
  kit_builder.py       -> data/models/world/indoor/<kit>/*.egg|.bam|.ini + data/expansion/kits/<kit>.json
  interior_builder.py  floorplan JSON -> data/scenes/<scene>/__optimized__ + registries + server spawn table
  world_expander.py    p<code>.lvl sidecars, chunk-tile catalog, district plans (validate/build)
  validate.py          parses every new .lvl with the client's own pcast grammar, loads every model, checks registries
data/expansion/
  kits/kit_lawford_motel.json          manifest (dims, tris, materials, derivation per piece)
  interiors/target_motel_lc.json       floorplan (source of truth for the interior)
  interiors/target_motel_lc.build.json build report
  districts/_tile_catalog.json         39 canonical chunk tiles
  districts/hub_lawford_palmview.json  validated sample district plan (NOT built yet)
  portal_spawns.json                   server spawn table (portal oid -> sector, pos, heading)
```

Rebuild everything:

```bash
python3 tools/expansion/kit_builder.py
python3 tools/expansion/interior_builder.py data/expansion/interiors/target_motel_lc.json
python3 tools/expansion/validate.py
```

## A.1 Modular kit `kit_lawford_motel`

**Derivation.** Every material is one canonical `.txo` (copied, never edited)
at the tile size measured from the shipped UVs (audit §2):

| Logical | Texture (source sector) | Units / repeat | Role |
| --- | --- | --- | --- |
| wall_plaster / _b / _c | wall02 / wall03 / wall04 (lawford2) | 1.0 | tan / salmon / pink plaster |
| wall_light, wall_blue, wall_peach | wall08, wall13, wall14 (lawford2) | 2 / 2 / 1 | ceilings, corridor, guest rooms |
| wall_concrete, wall_old_white | wall_concrete05 (lawford2), wall_old_white01 (stimato) | 4 / 2 | office, laundry |
| cornice_white / cornice_vegas | cornice_white02 / cornice_vegas02 | 2 / 4 | 0.5-unit cornice band (all canonical facades cap plaster with a cornice) |
| wall_trim, wood | wall_wood_old (curam) | 3 | 0.4-unit skirting, furniture |
| floor_carpet, floor_tile | floor_carpetred01, floor_sidewalk03 | 1 / 2 | rooms, laundry |
| metal_black | metal_black_02 (curam, 4×4) | 40 | frames, legs (huge tile = flat colour) |
| window_bright, neon_panel, neon_tube | window_04_bright, wall_casino_tower07_bright, lightsnake_01_1_bright | — | emissive (`_bright` → unlit by `fixupRenderState`) |
| lattice_mask | grid_wood_white01_mask (stimato) | 1 | binary-alpha screen → `Mask` shard |
| garden, wall_brick_dark, panel_shop, panel_window | tropic_garden02, wall_brick10, panel_shop01, panel_window01 | 4 / 1 / 4 / 1 | planters, counter, facade |

**Pieces (25).** Origin at floor centre, front = −Y, dims in units, all box
geometry with canonical vertex layout and per-piece side-wall collision:

architecture `wall_4x6 · wall_2x6 · wall_panel_4x6 · pillar_1x1x6 · doorframe_2p4x5 · door_leaf_2p4x5* · door_leaf_double_4x5* · window_panel_4x3 · ceiling_light_2x2 · railing_lattice_4x2 · sign_neon_4x1 · stairs_4w_6h`
furniture `counter_4x1p2 · bed_single_2x4p4 · nightstand_1x1 · wardrobe_2x1x5 · lamp_floor · vending_machine_2x1p2x5 · bench_3x1 · table_2x2 · chair_1x1 · planter_2x2 · ice_machine_2x1x4 · luggage_rack_1x2 · shelf_unit_3x1x5`

`*` portal-capable: carries a `collision` polygon on its face; the client
renames it after the Portal entity and fires `player-into-portal-<name>`.

Budget: 4–54 tris per piece (kit total 612 tris), 1–3 geoms each. Standalone
pieces are baked with a neutral "showroom" light; inside a sector they are
re-baked in situ.

Each `<piece>.ini` is a canonical StaticModel config with an extra
`[Derivation]` section (generator, source textures, tags) that the client
ignores.

## A.2 Interior: Cashville Motel (`target_motel_lc`, sector 100080)

Canonical facts used: sector id 100080 and its stub `.ini` already exist;
`targetsForSector` lists it under Lawford (`[100080, 784]`); door names
`gameobjectName` 11010 "Cashville Motel" / 11011 "Leave Cashville Motel" and
`clientText target_motel_lc` exist; `scenes_meta/target_motel_lc.json`
defines NPCs Victoria Buckingham (quest giver) and Jon Bovi (vendor) and the
inbound portal oid **822828**.

**Floorplan** (`data/expansion/interiors/target_motel_lc.json`): lobby 20×14
(7 high) with reception counter, seating, vending machine; office 7.6×8;
central corridor 5×25.6; four guest rooms 10×10 (bed, nightstand lamp,
wardrobe, table, chair, luggage rack); laundry 12×7.6 (tile floor, ice
machine, shelving, lattice screen). 7 framed openings + 1 exit door portal.

**Generation.** Rooms are inner extents; walls are 0.4 thick, emitted as
inward-facing strips (skirting 0.4 / plaster / cornice 0.5) cut around the
openings with lintels; passages get their own floor/ceiling patches and a
protruding black frame; every wall strip and prop side becomes a
`CollisionPolygon`. Surfaces are subdivided at 3 units and vertex-lit by one
warm lamp per room (chained along corridors) plus two lobby accents, clamped
to the canonical luminance envelope. Emissive textures are not baked.

**Output** (`data/scenes/target_motel_lc/__optimized__/`): 4 chunks
(`b7fff7fff, b7fff8000, b80007fff, b80008000`), `static_<code>_NoBlend` +
one `_Mask` shard, `collision_<code>` (300 polys), `blightset.lvl`
(interior-tuned copy of the Lawford values), `minimap.ini`, 22 `.txo`
copies. **3 954 tris total** (Lawford average per chunk ≈ 2 250).

**Wiring.**
* `data/scenes/scenes.ini` — materialised from `scenes.inc` (all 235 entries byte-identical) — entry 100080 unchanged, folder now exists.
* `data/config/portalToSector.ini` — materialised (512 canonical) + `90100080 = 100124` (exit door). 822828 → 100080 was already canonical.
* `data/config/targetsForSector.ini` — materialised + `100124 = [[100080, 11010]]` so the *playable* Lawford lists the motel.
* `data/scenes/cc_scene_lawford2/__optimized__/p7ffe8000.lvl` — sidecar: `Portal door_target_motel_lc` (oid 822828, textId 11010) + frame + neon sign + two planters on the blank plaster box at x = −135, y 30..46 (facade located from the collision data and confirmed by offscreen render).
* `data/expansion/portal_spawns.json` — 822828 → (0, 2.5, 0) h 0 inside; 90100080 → (−131, 38, 0) h 270 outside.
* `data/scenes_meta/target_motel_lc.json` — NPC positions moved behind the counter / to the lobby west wall.

**Server changes (additive).** `world_npcs.load_portals()` reads
`portalToSector.ini` when present (client precedence) and
`portal_spawns.json`; `game_server._on_portal` now spawns at the authored
point, persists position **and** sector before the handoff (previously it
re-used the source coordinates and never wrote `sector_id`).

## A.3 World-expansion framework

* **Sidecars** (`world_expander.py sidecar`): place Portal/StaticModel entities
  in any canonical sector without touching its files.
* **Tile catalog** (`catalog`): 39 canonical chunks with layers/size.
* **District plans** (`validate` / `district`): lay tiles on a new grid
  (geometry relocated with the existing `chunk_kitbash.relocate_chunk`),
  drop portal/dressing sidecars, register sector + portals + spawns + texts.
  `hub_lawford_palmview.json` (sector 100400, 9 Lawford tiles, two-way doors
  next to the motel) validates and was smoke-built then removed — **not
  deployed pending your feedback**.

## Risks / compatibility notes

* `scenes.ini` / `portalToSector.ini` / `targetsForSector.ini` now shadow the
  pickles. They are complete copies; `validate.py` asserts every canonical
  entry is preserved. Regenerate them (delete + rebuild) if the pickles ever change.
* `tools/gen_scene_data.py` would overwrite the NPC positions patched into
  `scenes_meta/target_motel_lc.json`; the `interior` key marks such files —
  re-run `interior_builder.py` after regenerating metas.
* The portal door polygon is also hit by the pusher, so the avatar is stopped
  at the door while the portal fires — same behaviour as the original doors.
* Streaming: the interior straddles the origin (4 cells) — within radius 2.9,
  so all cells preload. Future interiors should be offset into one cell.
* `Skybox skybox02` stays in the stub `.ini` (canonical); it is never visible
  from inside the enclosed rooms.
* Tested headlessly: kit + interior load through the client's own
  `WorldManager`/`EntityProxy`/`Portal` classes; the exit portal's collision
  node is renamed to `exit_lawford` as expected. Not yet walked in the live
  client on this machine.
