# 7Million Expansion — 03 · Package B

Client fix · derived textures · Palmview district · Just Desert Diner · pipeline.

Rebuild everything in dependency order:

```bash
python3 tools/expansion/build_all.py      # textures -> kits -> districts -> interiors -> validate
```

## B.0 Client crash fix (the reported traceback)

[gameclient/client/libs/Sector.py](../../gameclient/client/libs/Sector.py) had two
decompiler artefacts that were latent because no canonical sector contained a
`GameObject`:

* `__cacheObjects` built `dict([obj, …])` — dropped the `(objectID, obj)`
  pairing → `TypeError: object is not iterable` as soon as the first Portal
  existed. Fixed to `{obj.getObjectID(): obj}`.
* The `CHARACTERS_LIGHTSET` activation was nested under `if hasattr(entity,
  'getObjectID')`, so it never ran (LightSets carry no object id) and every
  GameObject logged *"second character light set found?!"*. Restructured like
  `BgViewerScreen.setBgScene`. **Side effect: avatars are now lit by the
  sector's character light set, as in the original game.** Revert that block if
  you prefer the previous flat look.

`neighbors.ini` warnings are pre-existing (streaming manager probes an
optional file) and harmless; `leaderLabelRank`/`LookingForPlayersDialog`
warnings are unrelated GUI-config gaps.

## B.1 Derived textures (`tools/expansion/texture_variants.py`)

16 new `.txo` files in `data/textures/world/derived/` (+ `.png` previews, manifest
[data/expansion/textures.json](../../data/expansion/textures.json)). Each is a
canonical tile transformed by hue/sat/value, a grime multiply sampled from
another canonical tile, or a 2×2 composite — same resolution, same sampler
settings, painterly noise preserved, `_bright` suffix kept for emissives:

| Derived | From | Recipe | Used for |
| --- | --- | --- | --- |
| wall02/03/04/08_bleached | wall02/03/04/08 | sat ×0.75–0.8, val ×1.08–1.12 | Palmview plaster (district override) |
| floor_checker01 (128²) | wall_stone14_01 | 2×2 checker, dark ×0.65 | diner floor |
| floor_carpetblue01 / green01 | floor_carpetred01 | hue +215° / +130° | future hotel/condo kits |
| wall_panel_red02 / cream02 | wall_panel_blue02 | hue +150° / desat + val ×1.9 | booth vinyl / diner walls |
| cornice_chrome01 | cornice_grey01 | desat, val ×1.25 | chrome trim |
| panel_shop01_worn, wall_old_white01_worn, floor_concrete01_worn | … | grime from wall_concrete05 / floor_soil_02 | counter, kitchen |
| lightsnake_01_1_red/pink_bright, window_04_cool_bright | … | hue shift | jukebox, menu board, camera LED |

## B.2 Kit `kit_lawford_diner` (18 pieces)

New generators in [kits.py](../../tools/expansion/kits.py): `booth_4x2p4`,
`bar_counter_8x1p2`, `stool_0p8`, `jukebox_1p6x1x4`, `menu_board_4x1p2`,
`kitchen_range_4x1x3`, `fridge_2x1x5`, `lamppost_camera_6` (the surveillance
lamppost that canonical quest 29220 *Trainspotting* sends players to), plus
shared doors/lights/tables from the motel kit. Same conventions as Package A.

## B.3 District `hub_lawford_palmview` (sector 100400)

Palmview is named throughout canonical quest text as the Lawford suburb of
Danny Boy, Tyler Urban and Fredo 'Lounger' DiNero. Plan:
[data/expansion/districts/hub_lawford_palmview.json](../../data/expansion/districts/hub_lawford_palmview.json).

* **Geometry**: the densest 3×3 block of `cc_scene_lawford2` (source cells
  x −3..−1, y 1..3) rotated 180° *as a block* (streets stay continuous, the
  skyline reads differently against the fixed skybox). `world_expander.py` now
  performs its own relocation: shards are re-baked about the cell centre with
  rotation; placed entities get a rotated transform.
* **Palette**: `texture_overrides` swap the four tiled plaster walls for their
  bleached variants; palette atlases untouched. Textures are re-pointed to
  copies in the district folder (bams store basenames).
* **Links**: double-door gate on the casino-lot box (found with
  `find_facades.py`) ↔ double door on the Lawford plaster box 4 units north of
  the motel door; three camera lampposts; neon gate sign. Text ids 40001/40002
  (first free `gameobjectName` range; 11020/11021 were "NOT USED ANYMORE" rows).
* **Population** (`scenes_meta/hub_lawford_palmview.json`, written from the
  plan): Danny Boy (7302), Tyler Urban (7379), Fredo DiNero (29199) with quests
  reusing canonical Palmview quest text 29220 and 33122.

## B.4 Interior: Just Desert Diner (`target_diner_lc`, sector 100051)

Plan: [data/expansion/interiors/target_diner_lc.json](../../data/expansion/interiors/target_diner_lc.json).
Dining room 24×12 (checker floor, cream panel walls, chrome cornice, six red
booths, counter with stools, jukebox, menu board), kitchen (worn white walls,
two ranges, fridges), restroom hall, store. 2 710 tris, 190 collision polys.
Door on the north face of the box building at the Palmview casino lot; canonical
inbound portal 775783 and door names 11014/11015 reused. NPCs Sister Diolaim
CL/CM repositioned.

## B.5 Pipeline

* `build_all.py` — dependency-ordered rebuild.
* `render_sector.py`, `find_facades.py` — verification/authoring aids.
* `validate.py` now covers 15 level files / 41 entities / 6 portals: OK.
* `append_text_rows` dedupes numeric rows by id (several ids share one key).

## Registry deltas (all additive, canonical rows byte-identical)

`scenes.ini` +1 (100400) · `portalToSector.ini` +4 (90100080, 90100051,
90100400, 90100401) · `targetsForSector.ini` +2 (100124→[100080], 100400→[100051])
· `portal_spawns.json` 6 entries · texts +6 rows (eng+ger).

## Open risks
* Not yet walked in the live client on this machine (headless `Sector.enter`
  of all four sectors passes; server loaders pass).
* Palmview is a recombination of Lawford blocks — landmarks repeat. Layer C
  will mix Curam/Stimato tiles and per-tile rotations for more variety.
