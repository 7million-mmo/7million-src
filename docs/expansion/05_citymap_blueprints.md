# 05 — City-map blueprints (phase 1 of "world conforms to the city map")

`tools/expansion/citymap.py` turns the 12 in-game hub map images into
blueprints that a geometry builder can consume: a terrain-class raster,
building footprints with roof colour and a height suggestion, a road
centreline graph with widths, and every door icon resolved to a facade, a
heading and a target interior. Everything is derived from shipped client
data. Nothing is hand-placed.

```
python3 tools/expansion/citymap.py list                 # hub table
python3 tools/expansion/citymap.py build [hub ...]      # blueprints + previews (all hubs ~25 s)
python3 tools/expansion/citymap.py overview             # city composite + adjacency (needs build)
```

Outputs:

* `data/expansion/citymap/<scene>.blueprint.json`
* `data/expansion/citymap/<scene>.buildings.json`
* `data/expansion/citymap/<scene>.classes.png`
* `data/expansion/citymap/citymap_overview.json`
* Previews go to the session scratchpad `after/`: `blueprint_<scene>.png`
  (classes blended over the map, footprint outlines, road graph, door icon
  boxes, snapped door points and facing arrows) and `citymap_overview.png`.

## 1. Sources and verified conventions

| What | Source | Verified how |
|---|---|---|
| Hub list, world bounds | `data/config/dialogs/cityMap.inc` (`topLeft`/`bottomRight` = `Vec(x,0,y)`) | 12 hubs plus `[Configuration]` for `overview.png` |
| Hub → scene → sector | map image named in `<X>Explored_Layout.ini` (`mapFrame geom`) → `data/scenes/scenes.ini` | All 12 resolve: Curam 100132, Lawford 100131, Stimato 100133, hub_curam_p 100107, hub_curam_q 100304, hub_dockside 100322, hub_lawford_q 100093, hub_stimato_p 100259, hub_curam_lawford_ij 100208, hub_curam_stimato_hk 100273, hub_lawford_hk_stimato_ij 100274, hub_curam_lawford_stimato_lmn 100287 |
| Image ↔ world | `CityMapDialog.__mapOffset`: `local = (world - topLeft) * 994/W, 700/H` with the y scale negated by `TopLeft4by3` | Each hub image covers its bounds exactly. The scale differs per hub (1.22 to 1.83 units/px, `units_per_px` in the blueprint). Cross-hub check: for 6 neighbouring pairs, the best-correlation world shift between hub A's colour image and hub B's grey copy of the same area is 0 or ±1 unit (r = 0.96 to 0.99). The median correlation over all 28 overlapping pairs is 0.92. |
| Door icon position | `InvisibleClickFrame pos: Vec(px, 0, py)` in the Explored layouts | See §1.1 |
| Door names | `tooltipTextID` → `data/texts/eng_gameobjectName.csv` (`id;key;text`). The key is usually the target scene name; `id+1` is the "Leave X" text. | 132 of 143 exact, 9 fuzzy, 2 unresolved |

### 1.1 Door pixel convention

**Origin is the top-left corner of the 994×700 hub image. +x points right and
+y points down. `pos` is the centre of a 10×10 icon. There is no offset.**

* The layout parents the click frame to `Anchor.TopLeft4by3`. But
  `proto/gui/Frame.reparentTo` reparents every `contents` element into the
  enclosing frame, which is `mapFrame`, and keeps the local transform. So
  `pos` is in `mapFrame` space.
* `mapFrame` space is y-down, because `TopLeft4by3` uses `setScale(s,1,-s)`.
  The overview click rects confirm this: `pos` + `frameSize (0,w,h,0)` lands
  exactly on the dashed hub boxes in `overview.png`.
* `portalOnMap.bam` and `portalToPubOnMap.bam` have bounds -5..5, so the
  icon is centred on `pos`.
* Visual check: icons land on the small features they name. Trailer No. 7
  sits on its white trailer, the Staroil icon on the gas-station canopy, and
  the Strip Hotel and Junk Shop icons on building edges. An offset of
  (15, 42) (window border plus header) or any other shift visibly misses.
* Statistically, icons sit 0–6 px **in front of** the entrance: median 3 px
  from the detected roof edge, on the street side. A grid search over shifts
  of ±16 px finds no consistent offset across hubs; the per-hub optima point
  in different directions. The builder snaps each icon onto the facade
  (`door_world`) and keeps the raw position (`icon_world`).

## 2. Method

1. **Ownership.** `Unknown.png` is the whole map in grey, `U = 0.245·mean(RGB)`.
   This was measured: the median ratio is 0.245 on every hub.
   `Explored.png` blends the full-colour map over the hub's own area with a
   soft feather. From these, per pixel:
   `alpha = box7(mean(E) − U) / box7(U·(1/0.245 − 1))`.
   * Owned = `alpha > 0.5`. Enclosed black holes are filled and labelled `void`.
   * Pixels that are black in both images inherit alpha from the nearest
     defined pixel within 12 px.
   * The full-colour picture inside the feather is recovered as
     `F = (E − (1−a)·U)/a`.
   * Overlap between hubs after rasterising every hub onto one world grid:
     about 76 600 u² (0.6 %), resolved by highest alpha.
2. **Defog.** The world-edge fog is a smooth multiplicative darkening. Within
   30 px of the void, the image is brightened by
   `ref / upper-envelope(L)`.
3. **Per-pixel colour rules** on the 3×3-median image, with local standard
   deviation as a texture cue:
   * neutral grey, split by brightness: dark is a roof, mid is asphalt,
     light is kerb or paving
   * beige → paving
   * warm and smooth → sand; warm and textured → rock
   * terracotta and smooth brown → roof
   * green that is not bluish → grass or trees, by brightness and texture
   * blue → water, shallow water or pool
4. **Spatial cleanup.** Hub-agnostic defaults live in `HubTuning`. The steps
   run in this order:
   * dark-slate ponds surrounded by vegetation become water
   * water splits into deep, shallow and pool
   * smooth, compact grey, white or beige regions whose ring is not mostly
     pavement become roofs (`_roof_regions`, rules A–D)
   * textured terracotta whose ring is mostly urban becomes roof: Stimato and
     Eastside tile roofs are colour-identical to Lawford's desert rock
   * teal blobs with G ≥ B that sit in town become roofs
   * axis-aligned dark strips at least 120 px long and at most 15 px wide
     become `rail` (the elevated railway)
   * building mask: open 3×3, fill courtyards up to 500 px, keep
     components of at least 14 px
   * pond fragments and boats are dropped
   * lane markings become road
   * asphalt narrower than 6 px becomes a footpath (`plaza`)
   * asphalt where a disk of radius 16 u fits (wider than any road or
     junction) becomes `parking`
   * rock pockets enclosed by pavement become plaza
   * majority filter on natural classes; unknown pixels take the nearest class
   * thin paved strips (half-width ≤ 3.5 px) next to roads become
     `sidewalk`; other paving is `plaza`
   * sand within 14 px of water becomes `beach`
   * paving with water within 14 px on both sides becomes `bridge`
5. **Door-guided buildings.** Each door icon marks an entrance. If no roof is
   within 7 px:
   * Grow a region (RGB distance < 30, never into road, parking or rail)
     from seeds 3–21 px behind the icon, away from the nearest road. Accept
     it if it is compact (rectangularity ≥ 0.55, 20–8000 px). This is
     `building_source: recovered`.
   * Otherwise stamp a 12×12 px box behind the icon (`synthesized`).
6. **Footprints.** For each 4-connected building component:
   * trace the exact pixel outline
   * simplify it with RDP at ε = 0.9 px
   * fit the minimum-area oriented rectangle
   * if rectangularity ≥ 0.86, `shape: rect` and `polygon` is the oriented
     rectangle; otherwise `shape: polygon` and `polygon` is the simplified
     outline, which keeps L, U and courtyard shapes
   * `outline` always holds the simplified pixel outline
7. **Doors.** For each door:
   * Take the nearest building within 24 px of the icon.
   * Score every edge of that building's outline:
     `distance(icon, edge) − 3 px if the edge's outward normal reaches
     pavement within 12 px`.
   * Snap the icon to the best edge. The outward normal gives `facing` and
     `heading_deg` (Panda H: 0 = +Y/north, 90 = −X/west).
   * Resolve the target:
     1. text key = scene name (exact)
     2. otherwise a normalised fuzzy match (`office1` = `office01`,
        `_cd`/`_ld` suffix variants, name words), preferring targets the hub
        sector lists in `targetsForSector.ini`
     3. then `portal_oids` (portals in `portalToSector.ini` whose destination
        is the target sector), the target meta's `inbound_portals`, and
        whether it has an interior plan
8. **Roads.**
   * Take the road ∪ parking ∪ road-bridge mask, close it and fill holes,
     then Zhang-Suen thin it to a skeleton.
   * Build the pixel graph. Contract node clusters joined by edges shorter
     than half the road width, prune dead-end spurs shorter than 1.5× the
     width, and merge degree-2 chains.
   * Each polyline point is `[x, y, width]`, with width = 2 × the distance
     transform. The typical two-lane road comes out at 18–21 units (≈ 8.5 m)
     in every hub, a good scale sanity check.
9. **Overview.**
   * Rasterise every hub onto a 4-unit world grid; the primary owner is the
     hub with the highest alpha.
   * Chunk ownership: for each 80×80 chunk, the coverage fraction per hub.
   * Adjacency: shared border length per hub pair. Road cells on both sides
     of the border are clustered into `road_crossings`, the candidate hub
     transitions. `kind: crossing` means width ≤ 60; otherwise the road runs
     along the border.

### Height heuristic

Each building gets `height` in world units, `storeys` (about 7 u per storey)
and `roof_type`.

* Base curve: `h = 4 + 0.3·√area_u²`, clamped to 6–80.

  | Footprint | Example | Height |
  |---|---|---|
  | 100 u² | trailer | 7 |
  | 400 u² | house | 10 |
  | 1500 u² | shop | 15.6 |
  | 4000 u² | block | 23 |
  | 10 000 u² | casino | 34 |
  | 30 000 u² | landmark | 56 |

* Adjustments, recorded per building in `height_rule`:
  * red, terracotta and brown roofs are pitched residential, capped at 16
  * small white roofs are trailers or kiosks, capped at 8
  * flat roofs larger than 2000 u² in the downtown hubs (Central, Westside,
    Eastside) × 1.35

## 3. Schema (version 1)

### `<scene>.blueprint.json` (`schema: "7m.citymap.blueprint"`)

```
hub:              key, scene, sector_id, display_name, world_bounds{left,top,right,bottom},
                  image_size, units_per_px[x,y], explored_png, unknown_png, explored_layout,
                  overview_click_rects_px[[x,y,w,h]]
pixel_convention: origin / px_to_world / door_icon / world / polygons / heading (text)
classes:          png, palette[{id,name,rgb,desc}], pixel_counts{}, area_world{}
ownership:        owned_px, geometry_px (owned minus void), owned_area, bbox_px, bbox_world,
                  chunks[{cx,cy,code,fraction}]
buildings:        file, count, by_roof_class{}, total_footprint
roads:            nodes[{id,x,y,px,degree}],
                  edges[{id,a,b,length,width_median,width_min,width_max,bridge,parking_fraction,
                         points[[x,y,width]]}], total_length, note
doors[]:          id, text_id, name, leave_text_id, icon (portalOnMap|portalToPubOnMap),
                  kind (portal|pub), icon_px, icon_world, pixel_class, inside_owned_area,
                  building_id, building_distance_px, building_source (detected|recovered|synthesized|null),
                  door_world, door_px, facade_side (N/E/S/W), facing[dx,dy], heading_deg,
                  facade_edge_index (into the building's outline), facade_length, faces_pavement,
                  snap_distance_px,
                  target{text_key, scene, sector_id, resolution (exact|fuzzy|none), candidates[],
                         portal_oids[], target_inbound_portals[], listed_in_targetsForSector,
                         has_interior_plan}
stats:            building_count, door_count, doors_with_building, doors_resolved, road_nodes,
                  road_edges, chunk_count
```

### `<scene>.buildings.json` (`schema: "7m.citymap.buildings"`)

`buildings[]` entries have these fields:

* `id`, `shape` (`rect` or `polygon`)
* `polygon`: world coordinates, counter-clockwise, not closed
* `outline`: simplified pixel outline in world coordinates, counter-clockwise
* `obb{cx,cy,w,h,angle_deg}`, `centroid`, `bbox[x0,y0,x1,y1]`
* `area` (u²), `area_px`, `rectangularity`
* `roof_rgb`, `roof_class` (`dark_grey|grey|white|terracotta|red|brown|tan|blue|teal|green|other`)
* `roof_type` (`flat|pitched`), `height`, `storeys`, `height_rule`
* `touches_border`: the footprint is cut by the hub edge or the void
* `doors[]`: door ids
* `source` (`detected|recovered|synthesized`)

### `<scene>.classes.png`

An 8-bit paletted 994×700 image where the pixel value is the class id. It is
in the hub image's pixel space, so use `units_per_px` to convert.
`citymap.load_class_png()` returns the id array.

| id | class | id | class | id | class |
|---|---|---|---|---|---|
| 0 | outside | 7 | grass | 14 | pool |
| 1 | void | 8 | trees | 15 | sports (reserved, not detected) |
| 2 | road | 9 | sand | 16 | bridge (bridge/pier/boardwalk/boats) |
| 3 | sidewalk | 10 | rock | 17 | unknown (always 0 after cleanup) |
| 4 | plaza | 11 | water | 18 | rail (elevated railway) |
| 5 | parking | 12 | shallow_water | | |
| 6 | building | 13 | beach | | |

### `citymap_overview.json` (`schema: "7m.citymap.overview"`)

* `grid`: 4-unit cells from the city top-left
* `hubs[]`: area, `chunks_primary`, `chunks_touched`, buildings, doors,
  road_length, neighbours
* `chunks[]`: `{cx, cy, code, owner, coverage{scene: fraction}}`, 1421 chunks
* `adjacency[]`: `{a, b, border_length, border_bbox, road_crossings[{x,y,width,kind}]}`
* `overlap_area`
* `registration[]`: cross-hub correlation check

## 4. Per-hub stats

| Hub | scene | sector | u/px | chunks primary / touched | buildings | doors | door→building source | doors resolved | road length (u) | dominant classes |
|---|---|---|---|---|---|---|---|---|---|---|
| Outskirts & Market | `Curam` | 100132 | 1.621 | 107 / 118 | 188 | 33 | detected 23, recovered 5, synthesized 5 | 33 | 4357 | trees 24%, building 17%, void 17%, road 11% |
| The Sprawl & The Strip | `Lawford` | 100131 | 1.810 | 148 / 162 | 54 | 31 | detected 26, recovered 2, synthesized 1, none 2 | 30 | 6174 | rock 20%, trees 19%, sand 15%, building 15% |
| Boardwalk & All Saints | `Stimato` | 100133 | 1.825 | 170 / 176 | 134 | 30 | detected 27, synthesized 2, recovered 1 | 30 | 5269 | water 32%, trees 18%, building 16%, road 10% |
| The Bluff | `hub_curam_p` | 100107 | 1.221 | 52 / 53 | 16 | 1 | synthesized 1 | 1 | 102 | trees 48%, water 34%, grass 11% |
| The Bluff: Island | `hub_curam_q` | 100304 | 1.353 | 59 / 70 | 1 | 1 | detected 1 | 1 | 0 | water 73%, trees 14%, building 8% |
| Dockside | `hub_dockside` | 100322 | 1.353 | 79 / 90 | 96 | 0 | – | 0 | 1345 | water 47%, trees 15%, building 10%, void 9% |
| Casino Royale | `hub_lawford_q` | 100093 | 1.353 | 102 / 113 | 49 | 2 | detected 2 | 2 | 1571 | trees 36%, grass 34%, void 13%, building 7% |
| Haven | `hub_stimato_p` | 100259 | 1.524 | 135 / 138 | 80 | 2 | detected 1, recovered 1 | 2 | 2450 | trees 33%, water 28%, grass 19% |
| Hare Green & Palm View | `hub_curam_lawford_ij` | 100208 | 1.513 | 117 / 133 | 72 | 10 | detected 8, recovered 1, synthesized 1 | 9 | 5085 | trees 25%, grass 15%, road 14%, building 10% |
| Eastside | `hub_curam_stimato_hk` | 100273 | 1.313 | 108 / 130 | 121 | 10 | detected 8, recovered 1, synthesized 1 | 10 | 7276 | road 21%, water 20%, trees 19%, building 15% |
| Westside | `hub_lawford_hk_stimato_ij` | 100274 | 1.388 | 178 / 203 | 64 | 8 | detected 6, synthesized 2 | 8 | 8480 | water 25%, trees 14%, building 14%, road 13% |
| Central | `hub_curam_lawford_stimato_lmn` | 100287 | 1.790 | 166 / 185 | 100 | 15 | detected 12, recovered 3 | 15 | 11070 | road 17%, trees 16%, building 15%, parking 12% |

Totals: 1421 chunks (primary), 975 footprints, 143 doors.

Doors resolved to a target: 132 exact and 9 fuzzy. The fuzzy matches are:

* Junk Shop → `_ld`
* Music Palace → `_le`
* Gardners' Residence → `condo1_li`
* the two offices → `office01_lm` / `office02_lm`
* City Prison, Casino Royale, Monastery → the main or core scene
* Hotel Grande → `grandhotel01_si`

Two doors are unresolved because no interior scene exists: Stakeout Trailer
and Cool Chemicals.

### Hub adjacency (shared border, road crossings = transition candidates)

| A | B | border (u) | road crossings (x, y, width) |
|---|---|---|---|
| Lawford | hub_lawford_q | 1672 | (-236, -1510) w20 |
| hub_curam_stimato_hk | hub_curam_lawford_stimato_lmn | 1624 | (904,-22) w12; (932,-22) w20; (1034,-22) w24; (1128,-22) w20; (1156,-70) w12 |
| Lawford | hub_lawford_hk_stimato_ij | 1440 | (464, -1076) w8 |
| hub_curam_p | hub_curam_q | 1184 | – (sea) |
| hub_stimato_p | hub_lawford_hk_stimato_ij | 944 | (1680,-1398) w36; (1680,-1800) w40; (1680,-1852) w40 |
| Stimato | hub_curam_lawford_stimato_lmn | 752 | – |
| hub_curam_lawford_ij | hub_curam_lawford_stimato_lmn | 744 | (328,-256) w36; (328,-354) w20; (328,-502) w20; (328,-670) w20; (328,-706) w20 |
| Curam | hub_dockside | 728 | – (one shared road runs along the border) |
| hub_lawford_hk_stimato_ij | hub_curam_lawford_stimato_lmn | 680 | (984,-930) w20; (494,-1070) w60; (584,-1070) w20; (902,-1070) w24 |
| hub_curam_p | hub_dockside | 644 | – |
| Lawford | hub_curam_lawford_ij | 612 | (-26,-934) w16; (72,-934) w20 |
| hub_curam_p | hub_curam_stimato_hk | 504 | (598, 678) w16 |
| Stimato | hub_curam_stimato_hk | 500 | (1436, -144) w8 |
| Curam | hub_curam_lawford_ij | 480 | – (mostly void) |
| Stimato | hub_lawford_hk_stimato_ij | 340 | – |
| Stimato | hub_stimato_p | 312 | – |
| Lawford | hub_curam_lawford_stimato_lmn | 276 | (408,-1014) w36; (464,-1068) w8 |
| Curam | hub_curam_stimato_hk | 268 | – |

## 5. Known misclassifications and caveats

* **Mid-grey roofs vs asphalt and parking.** These are separated only by
  region shape and ring. Large irregular grey or patterned roofs sitting in
  plazas are missed and are recovered only when a door points at them:
  Central's Science & Technology Museum and City Hall, and part of Lawford's
  Zeus Casino complex. Grey squares in front of buildings become `parking`
  (Stimato piazzas, the Hare Green stadium forecourt).
* **Dense old towns are merged.** Curam Market, Stimato and Eastside
  south-east come out as block-sized footprints, with up to 10 houses in one
  polygon. Courtyards up to 500 px are filled. Subdividing blocks is a
  builder concern. `rectangularity` and `shape: polygon` flag them.
* **Terracotta vs rock** is decided by context: an urban ring ≥ 45 % becomes
  roof. An isolated tile roof in the countryside would stay `rock`, and
  desert rock enclosed by streets becomes `plaza`.
* **Fog halo.** Within about 10 px of `void`, colours are reconstructed and
  noisy. Ragged roof fragments line the void edges in Hare Green, Curam and
  Central, and are flagged with `touches_border: true`. `void` is the black
  "unbuilt" area of the official map. Build nothing there, or blocking
  scenery only.
* **Lawford bottom edge.** The Bowling Alley (11004) and Queen's Bar (11032)
  icons sit at y = 686–692, in the vignette below the owned area. They have
  `inside_owned_area: false` and `building_id: null`, and need hand
  placement or a synthesized building at `icon_world`.
* **Synthesized and recovered door buildings** (13 + 14) are approximate. In
  particular:
  * SS Barbarossa (Westside) is a ship, so its synthesized box sits in water.
  * Seal of the Rose Labyrinth is a hedge maze; its recovered "building" is
    hedge.
  * The Dogs' Stadium door is on the stadium stands.
* **Not detected:** sports fields and tracks (class 15 reserved), road
  markings (folded into road), trees as individual objects (canopy is a
  class area only), and fountains (small pools).
* **`rail`** only finds axis-aligned strips longer than 120 px: the Eastside
  and Central elevated line. Diagonal or short viaduct pieces stay
  `building`.
* **Water.** Deep and shallow are split by hue. Coastal shallows are mostly
  labelled `water`, and `shallow_water` is rare. Boats and pier furniture are
  folded into `bridge`.
* **Building heights are a heuristic**, not measured; see the rule above. No
  height cue exists in the map art beyond roof size, colour and district.
* **Road graph.** It contains short dead-ends at hub borders, fog and
  parking lots (degree-1 nodes). Edges crossing squares have
  `parking_fraction > 0.5`. Footpaths narrower than 6 px are not in the
  graph; they are `plaza` in the raster.
