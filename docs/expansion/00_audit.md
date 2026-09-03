# 7Million Expansion — 00 · Asset & Systems Audit

Every statement below was verified against the files in this repository
(Panda3D 1.11 headless scripts, decompiled client sources, server sources).
Nothing is inferred from the original 2008 game.

## 1. What actually exists

| Domain | Present | Notes |
| --- | --- | --- |
| **Playable exterior sectors** | 3 | `cc_scene_lawford2` (100124, 29 chunks, 65 353 tris, 44 textures), `cc_scene_curam` (100105, 4 chunks, 7 335 tris), `cc_scene_stimato` (100229, 10 chunks, 25 488 tris) |
| **Registered sectors** | 235 | `data/scenes/scenes.inc` (ids 1,2,5,8, 100002–100347). 232 have **no geometry**: 38 are one-line skybox stubs (`*.ini`), the rest have only a `scenes_meta` JSON |
| **Interiors (`target_*`)** | 0 with geometry | 150 `target_*` sectors registered; all stubs |
| **World textures** | 69 unique `.txo` | 4×4 … 128×128 tiles + 3 sector palettes (1024×1024 / 1024×512 / 512×256). No PNG source for world textures |
| **World models** | 0 standalone | All exterior geometry is baked into per-chunk shards `static_<code>_<Kind>_N.bam.pz`; the only standalone world model is `skybox02` |
| **Characters** | 6 rigs | male normal/small/muscular, female normal/small/tall; 34 anims each; ~2 787 clothing PNGs; `clothes.ini` ≈1 000 items |
| **Gameobject classes (client)** | 12 | Portal, Sign, Container, MiniGameTrigger, Obstacle, Advertisment, Camera, LightPoint, Mailbox, SpawnPoint, WayPoint, TutorialObject — **none placed in any chunk** (histogram: 153 StaticModel, 1 AnimatedModel, 2 LightSet) |
| **Portal data** | 512 mappings | `portalToSector.inc` portal-oid → sector. No portal geometry exists, so nothing was enterable |
| **Server content** | 26 hand quests + 1 flavour quest/NPC across 202 scene metas | No in-world objectives, no crafting, no loot, trading/duel stubs |

## 2. Verified technical conventions (the "style bible")

### Geometry
* Z-up, 1 unit ≈ 0.45 m; avatar 4.0 units tall; player collision sphere r 0.63; door ≈ 2.4 × 5.0.
* Chunk = 80 × 80 units (`StreamingWorldManager.WORLD_SIZE`), file `b<xxxx><yyyy>.lvl`, hex = coord + 32768.
* Poly budget: ~2 250 tris / chunk average (Lawford), 65 k tris for the densest sector.
* Vertex format `vertex / normal / color / texcoord`; **lighting is baked into vertex colours** (56 k samples: luminance p10 0.29 / median 0.51 / p90 0.95; mean rgb 0.61/0.54/0.47 — warm sunset). No realtime lights on static geometry; `CHARACTERS_LIGHTSET` (ambient + 3 directionals) lights avatars only.
* Collision = separate `collision_<code>.bam.pz` with `CollisionNode "collision"` + `CollisionPolygon`s, default masks, walls only. **Client ground collision is disabled** (`JumpController.setupGroundCollision` returns immediately) → everything walks on z = 0.

### Textures
* Tiny tiled `.txo`, mostly 64×64; measured texel density: 64×64 wall/carpet tiles = **64 texel/unit** (1 repeat per unit), concrete/grass 32/unit, palettes 17–25/unit.
* Filename suffix drives render state (`Model.fixupRenderState`): `_bright` → unlit (ColorAttrib off), `_mask` → binary alpha, `_plant` → dual alpha, `_shadow` → alpha + no depth write.
* Every sector folder carries its own copy of the `.txo`s it uses.

### Data formats
* `Configurable` reads `<name>.ini` (text) **first**, `.inc` (py2 pickle) only as fallback → any materialised `.ini` must contain the full canonical content.
* Model config: `[Model] <stem> = <source>` (`ExportProperty` grammar: value must be one token) + `[Configuration] skipExport=True optimizeGeometries=False`. Loader resolves `<stem>.bam.pz → .bam → .egg`.
* `.lvl` line: `Cls <layer> 'name' 'cfg' ModelCls 'model_cfg' x y z h {data}` with data in `pcast` grammar (`Vec(..)`, dict, list). Layers `env / env_t / collision / wos`.
* `WorldManager` keys worlds by `basename[1:-4]` → a `p<code>.lvl` **sidecar merges into the canonical chunk** without editing it.
* Portal entity: `{'objectID', 'textId', 'destinationPortal', 'spawnPos', 'spawnH'}`; model needs a `**/collision` node; `main.py` adds the player sphere to the `portals` traverser, so walking into that polygon fires `activatePortalMsg`.
* Texts: `data/texts/<lang>_<topic>.csv` rows `id;key;text`; sector display name = `clientText` key == folder name (`target_motel_lc` → "Cashville Motel"; door names `gameobjectName` 11010/11011 already exist).

## 3. Gaps ranked by impact

1. **No interiors at all** (150 stubs) and **no way to enter anything** (no portal geometry) — the world is 3 disconnected exteriors.
2. Server portal handler reused the *source* coordinates as spawn → teleport into the wrong place.
3. Only 43 of 80 chunk cells in Lawford's bounding grid exist; Curam/Stimato are 4 and 10 chunks — world is small and unconnected.
4. Quests have no objectives/triggers; no loot containers, no obstacles, no minigame triggers placed.
5. No LOD/collision variants exist for any world piece (the original pipeline never used LODs — flat baked shards).

## 4. What we deliberately do **not** do
* Invent textures. All new surfaces use canonical `.txo` files at measured tile sizes.
* Touch canonical `b*.lvl`, `.bam.pz`, `.inc`.
* Add realtime lights or shaders. New geometry is vertex-lit like the originals.
