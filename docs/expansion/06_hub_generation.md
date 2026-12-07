# 06 — Map-conformant hub generation (phase 2 of "world conforms to the city map")

`tools/expansion/hub_builder.py` rebuilds each of the 12 city-map hubs as a
playable exterior sector **at its real world coordinates**, from the
blueprints of [05](05_citymap_blueprints.md) (class raster, building
footprints, road graph, resolved doors).  Nothing is hand-modelled; the
only per-hub hand decisions live in `HUB_CONFIG` (Lawford: spawn point and
the Downtown link).

```bash
python3 tools/expansion/hub_builder.py build Lawford                       # one hub (~40 s)
python3 tools/expansion/hub_builder.py build Lawford hub_curam_lawford_ij  # together -> gates between them
python3 tools/expansion/hub_builder.py build all                           # all 12 hubs (~10 min)
python3 tools/expansion/hub_builder.py build Lawford --chunks 80027fe8 --no-dress --no-register
python3 tools/expansion/render_hub.py Lawford /tmp/law --top strip:150,-1437,5:230,-1430,4
python3 tools/expansion/build_all.py --skip textures,kits,districts,dressing   # 'hubs' step
```

Options: `--no-dress` (ground/buildings only), `--no-register` (geometry
only), `--no-interiors` (re-point interior plans but do not run
`interior_builder.py`), `--jobs N` (emit workers, default cpus-1),
`--chunks a,b` (rewrite only those chunks).

## Modules

| File | Role |
|---|---|
| `hub_builder.py` | CLI, door resolution, buildings via `facades.py`, gates/barriers, bake + parallel shard emission, registration, interior wiring |
| `hub_ground.py` | class raster -> world grid, ground quads, curbs/skirts, rock & ridge heightfields, lane markings, crossings, parking bays, wall collision |
| `hub_dress.py` | rule-based dressing (lamps, traffic lights, vegetation, plazas, sidewalks, parking, fountains, boundary fences) |
| `hub_props.py` | prop geometry library: kit pieces (`kits.make`) and the 72 canonical props (geometry + baked colours + collision read from their `.bam`) |
| `hub_textures.py` | derived ground tiles cut from the canonical palette atlas (asphalt, desert rock) + sand/beach/sea/grass variants; manifest `data/expansion/hub_textures.json` |
| `render_hub.py` | offscreen top-down (with map side-by-side) and street-level renders, loads shards + every entity incl. sidecars |
| `facades.py` | **owned by the facade generator** — `build_building(poly, height, style, roof, roof_rgb, seed, doors)` |

## 1. Ground

* **Grid.** The 994x700 class raster is resampled at cell centres onto a
  world-aligned 2-unit grid (40 cells per 80-unit chunk), bounded by the
  owned area plus a 30-unit margin, snapped to chunk edges.
* **Cleanup** (in order): building-class pixels are filled from the nearest
  real class (ground continues *under* footprints, so no gap can open at a
  facade; the dresser keeps off footprints); 2 passes of 8-neighbour
  despeckle; rock islands < 70 cells -> sand (+ a canonical `rock_mound`);
  rock pockets < 5000 cells whose filled outer ring is >= 40 % town become
  the dominant neighbouring ground (the Strip promenade's terracotta paving
  was classified as rock); small wooded beds ringed by town -> lawn;
  isolated paving specks in the countryside -> sand; water bodies <= 150
  cells -> fountain basins (`pool`); islands < 10 cells, and islands < 60
  cells ringed >= 75 % by one class (or < 180 cells ringed by road/parking),
  are absorbed into their surroundings; rock within 8 u of a footprint,
  road or lot becomes sand.
* **Staircase smoothing.** A cell whose two orthogonal neighbours on one
  side and the diagonal between them belong to another class of the *same
  height* is drawn as two triangles, so lawn/paving/sand edges run at 45
  degrees instead of in 2-unit steps (edges with a height step keep their
  kerb/skirt on the grid).
* **Ridge.** Outside cells within 22 u of the hub become a rock ridge
  (heightfield up to 26 u, grassy `floor_mount01` where it grows from
  woods/grass), flattened to a low apron within 6-30 u of town so road ends
  and gates are not walled in.  The world never ends in the void.
* **Flat classes** are merged into maximal rectangles per chunk and per
  (class, texture variant), then cut on a global 4-unit lattice (8 in
  unlit chunks) so the vertex bake has samples and neighbours share
  vertices.  UVs are world-planar (seamless across quads and chunks).

| class | texture (tile u) | z |
|---|---|---|
| road / parking | `asphalt01` / `asphalt02` (30) — canonical atlas asphalt made tileable | 0 |
| sidewalk | `sidewalk_01` (7.2, canonical measured) | 0.07 |
| plaza | `floor_sidewalk03` (5.7, canonical measured) | 0.07 |
| grass | `floor_grass02` (3) + `grass_dry01` patches (desert hubs) | 0.07 |
| trees (woodland floor) | `floor_mount01` (30, canonical hills) | 0.07 |
| sand | `floor_sand01` (4) + `sand_dune01` noise patches | 0.02 |
| beach | `sand_beach01` | 0 |
| water / shallow / pool | `water_sea01` / `water_pool01` | -0.9 / -0.45 / -0.6 |
| rock, ridge | heightfield, `rock_desert01/02` (14) or `floor_mount01` | 0..26 |
| bridge | `floor_concrete01` | 0.07 |

* **Kerbs/skirts.** Every carriageway edge gets a raised `curb_01` kerb
  (0.55 wide, top 0.14, road face + top + back face).  Any other height step
  between neighbouring cells gets a vertical skirt (shore banks in rock/
  concrete, etc.).  Fountain basins get a 0.9-high `wall_stone14_01` rim.
  All visual: z stays within 0.14 of 0 (the client has no ground collision).
* **Markings** follow the blueprint road graph: dashed `paint_cream01`
  centre line on 2-lane roads (13-27 u), double `paint_yellow01` on wide
  roads, only where the cell below is road and clear of junctions; zebra
  crossings on every approach of every junction of degree >= 3.  Parking
  components get 5.5 x 11 bays (rows along the long axis, 13-u aisles).
* **Rock** is a heightfield over rock/ridge cells (2 tris per cell, smooth
  normals, slope-slid planar UVs so shared vertices share UVs).
* **Collision**: one-sided wall polygons (-1..8 u) facing the walkable side
  along every walkable/blocking cell edge, where blocking = outside, rock,
  ridge, water, shallow water, pools.  This walls off the hub boundary,
  rock outcrops and shorelines; roads are never blocked.

## 2. Buildings and doors

Every footprint of `<scene>.buildings.json` goes through
`facades.build_building(...)` with the doors of that building
(`{x, y, heading, width}`; width 4.0 for casinos/hotels/venues, else 2.4).
Quads (subdivided with `q.subdiv` when the facade sets it — decals/trim
never split — else 8 u), collision, light hints and prop placements
(`mesh.props`: wall lanterns, pub signs, neon pylons...) of the returned
`BuildingMesh` are baked into the chunk shards.  A failing building falls
back to a plain extrusion (reported as `building_fails`).

Doors (`resolve_doors`):

* the facade snaps/slides each door onto a flush wall and reports it in
  `BuildingMesh.door_spots`; the builder moves the door there (matched by
  nearest spot).  Note: `door_spots[].heading` is the door *model* heading
  (front -Y outward) = blueprint facing heading + 180 — the builder accepts
  either reading by choosing the one that matches the blueprint facing;
* reachability: if a wall-collision segment of any building lies < 3 u in
  front of a door (narrow notches), the door is slid up to 4 u along its
  facade to a clear spot; otherwise it is kept and reported (`door_notes` in
  the build report);
* door entity position = spot + 0.25 along the facing; entity
  `h = heading_deg + 180` (kit door fronts face local -Y);
* **target interior has geometry and a plan** (`data/expansion/interiors`):
  the plan's `outer` block is re-pointed at the hub door (scene, sector,
  door piece, sign, two flanking planters, `exit_spawn` 4.5 u in front,
  `dest_sector_id` of the exit portal); the previous temporary hookup is
  kept as `_previous_outer` and its sidecar entities are stripped from
  `cc_scene_lawford2` / `hub_lawford_palmview`; `interior_builder.py` is
  re-run, which writes the hub-side `Portal` (canonical inbound oid + text
  ids) into the hub's `p<code>.lvl` sidecar and registers portal ->
  sector and both spawns.  `targetsForSector`: the hub lists the interior,
  other outer sectors drop it unless canonical;
* **other doors**: door leaf + frame + neon sign are baked, no portal.  A
  portal into a stub sector would drop the player into an empty world with
  no way out (the client only logs "entering empty sector").

Lawford wires 7 interiors: Just Desert Diner, Desert Gardens Apartment No. 2,
The Junk Shop, Cashville Motel, Coconuts Casino, Club 7 Penthouse, Moviewalk
Hotel.

## 3. Dressing (hub_dress.py)

Deterministic (seeded by the scene name).  A reservation grid keeps
footprints, door approaches (6 u), the spawn point, gates and earlier props
clear.

| rule | pieces |
|---|---|
| street lamps every ~30 u, staggered kerbs; double lamps on boulevard medians | `street:street_lamp_single`, `street:street_lamp_double` (+ warm point light 22-24 u) |
| traffic-light masts on 2 approaches of junctions with roads >= 15 u | `street:traffic_light_mast` |
| woods (9 u jittered grid), verges (13 u), lawns, desert (21 u, 50 %), beaches; canopies > 8 u keep 0.6 r from the carriageway and 0.5 r from facades, rock mounds r + 4 u from buildings/roads/lots | desert: canonical palms, `bush_fan`, `bush_dry`, `tree_umbrella_pine`; green: `tree_leafy`, `tree_umbrella_pine`, `tree_poplar`, `cypress`, shrubs |
| plazas >= 1200 u2: fountain at the pole of inaccessibility; 20-u grid of lamps with benches/bins/planters | `canon:fountain_tiered`, `canon:lamppost_globe`, `street:park_bench`, `street:trash_can`, `canon:planter_round_flowers` |
| sidewalks every ~42 u | bins, hydrants, news boxes, mailboxes, phone booths, benches |
| parking: ~50 % of bays + aisle lamp masts | `street:car_*`, `street:pickup_truck_*`, `canon:car_sedan_pink` |
| fountain basins (map water <= 150 cells) | `street:fountain_tiered` (solid stone) / `canon:fountain_tree`, centred and scaled to fit inside the basin |
| urban hub edge | `canon:fence_iron` every 8 u |
| road leaving the hub (no built neighbour) | concrete jersey barriers (generated) |

Everything is **baked into the chunk shards**: kit pieces are re-lit in situ;
canonical props keep their original vertex colours and alpha modes (texture
alias `<tex>@dual|binary|blend` -> Plant/Mask/Alpha shard).  Their collision
polygons are kept.  Only Portals are entities.

## 4. Hub boundary, gates, Downtown link

Road cells touching the outside form "road exits".  An exit within 30 u of
a `citymap_overview.json` road crossing into a hub that is **also built**
(in the same run or with a `hub.json` marker) gets a gate: a generated
`data/models/world/outdoor/hub_gates/gate_road_<w>` (lit pylons, sign band,
`collision` plane across the road) as a `Portal`, oid
`92000000 + (sector % 1000) * 1000 + 10 + i`, text id `40310 + hub index`
("Hare Green & Palm View", ...), spawn 12 u inside the matching road end of
the other hub, facing inward.  All other exits get barriers.

Lawford also gets the **Downtown link** (`HUB_CONFIG.downtown_link`): the
crossing toward Central (408, -1014) becomes a gate to the playable canonical
`cc_scene_lawford2` (oid 92131001, text 40300 "Lawford Downtown", arriving at
the former Junk Shop door slot), and that slot gets a double door back to
the hub (oid 92124001, text 40301 "The Sprawl & The Strip", arriving
inside the gate).  So the default world reaches the hub and all its
interiors without any server change.

## 5. Lighting and output

* Vertex bake (per vertex, in the emit workers) uses `facades.sunset_env()`
  (ambient, sky, far sun + sky-fill lights — the environment the facades
  were tuned with; built-in dusk values are the fallback) + point lights (street lamps, door glow,
  gates, `BuildingMesh.lights`), clamped to the canonical luminance
  envelope.  `_bright` textures are written white (unlit).
* `blightset.lvl` is a copy of `cc_scene_lawford2`'s (canonical LIGHTSET /
  CHARACTERS_LIGHTSET); the skybox comes from the existing stub
  `data/scenes/<scene>.ini`.
* Per chunk: `static_<code>_<Kind>_<n>.bam` (Kind = NoBlend/Alpha/Plant/Mask,
  split at 60k vertices) + one `static_<code>_<Kind>.ini` listing the stems
  (canonical layout), `collision_<code>.bam/.ini`, `b<code>.lvl` (collision +
  shard entities + gate Portals).  Eggs are temporary.  `p<code>.lvl`
  sidecars written by `interior_builder.py` survive rebuilds.
* `hub.json` (full report incl. doors) in the output folder;
  `data/expansion/hubs/<scene>.build.json`; `data/expansion/hub_spawns.json`.

## 6. Server: start-sector override

Defaults are unchanged.  Environment (see `server/config.py`):

```bash
SVR_START_SECTOR=100131 python3 -m server          # new avatars start on the Strip plaza
SVR_START_SECTOR=100131 SVR_FORCE_START=1 ...       # also move existing avatars on login
SVR_START_POS="150,-1437,0" SVR_START_H=90         # optional explicit point (default: hub_spawns.json)
```

`server.world.start_location(faction)` resolves sector/position/heading;
`db.create_avatar` stores the position; `game_server._on_lease` applies
`SVR_FORCE_START`.  Scene-meta NPCs of a built hub are moved onto
walkable paving around the spawn (`Lawford.json`: Belle Stimato HK).

## 7. Stats

From `data/expansion/hubs/*.build.json` (all 12 built together, facades from the facade generator; `build all` ~12 min on 6 cores). Budget target was <= ~25k tris/chunk average.

| hub | scene | chunks | tris/chunk avg | max | buildings | doors | wired | props | gates | barriers | build s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Outskirts & Market | `Curam` | 128 | 5031 | 11235 | 188 | 33 | 0 | 944 | 2 | 23 | 25.0 |
| The Sprawl & The Strip | `Lawford` | 198 | 3958 | 11231 | 54 | 29 | 7 | 1796 | 6 | 18 | 40.9 |
| Boardwalk & All Saints | `Stimato` | 199 | 3386 | 11242 | 134 | 30 | 0 | 1321 | 0 | 6 | 29.7 |
| Hare Green & Palm View | `hub_curam_lawford_ij` | 147 | 4610 | 13833 | 72 | 10 | 0 | 1858 | 8 | 62 | 37.4 |
| Central | `hub_curam_lawford_stimato_lmn` | 217 | 4148 | 10936 | 100 | 15 | 0 | 2019 | 16 | 215 | 38.5 |
| The Bluff | `hub_curam_p` | 67 | 4798 | 11966 | 16 | 1 | 0 | 1141 | 1 | 1 | 12.5 |
| The Bluff: Island | `hub_curam_q` | 99 | 1897 | 11040 | 1 | 1 | 0 | 534 | 0 | 0 | 8.2 |
| Eastside | `hub_curam_stimato_hk` | 139 | 3824 | 11664 | 121 | 10 | 0 | 1022 | 6 | 26 | 22.9 |
| Dockside | `hub_dockside` | 110 | 2093 | 8403 | 96 | 0 | 0 | 365 | 1 | 22 | 11.2 |
| Westside | `hub_lawford_hk_stimato_ij` | 208 | 3520 | 11245 | 64 | 8 | 0 | 1756 | 8 | 32 | 32.9 |
| Casino Royale | `hub_lawford_q` | 122 | 5887 | 11883 | 49 | 2 | 0 | 2609 | 1 | 8 | 24.4 |
| Haven | `hub_stimato_p` | 156 | 4835 | 12283 | 80 | 2 | 0 | 2495 | 4 | 7 | 31.9 |

Verification: `validate.py` OK for the interiors/sidecars (182 entities, 17 portals) and for all 12 hubs (6277 entities, 60 portals, 1811 level files); headless `Sector.enter` through the client classes passes for Lawford (701 entities, 13 portals; streaming around the spawn streams 24 chunks), Hare Green, Central, Stimato, cc_scene_lawford2 and the rewired interiors.

## 8. Known gaps

* Facade changes need a hub rebuild (`hub_builder.py build all`).
* Doors whose target has no interior geometry are decorative (no portal).
* Lawford's Bowling Alley (11004) and Queen's Bar (11032) icons lie outside
  the owned area with no building: not placed.  Stakeout Trailer and Cool
  Chemicals have no target scene.
* Ground resolution is 2 units: equal-height class edges are smoothed to
  45 degrees, but kerbs/skirts (height steps) still follow the 2-unit
  staircase on curved roads.
* Rock heights, ridge and building heights are heuristics.
* Gates only exist where the neighbour hub's raster has a matching road
  end; overlapping hub borders mean the two hubs' geometry is not
  continuous across a gate (they are separate sectors).
* Door in a narrow notch with no clear approach within 4 u (kept, decorative): "'Full Jug' Pub" (door 30, Curam).
* Not yet walked in the live client on this machine (headless
  `Sector.enter` passes for the hubs, cc_scene_lawford2 and the rewired
  interiors).
