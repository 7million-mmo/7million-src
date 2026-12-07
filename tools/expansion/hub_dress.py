"""Terrain-class driven dressing for hub_builder (deterministic, seeded).

Every placement is a dict ``{ref, x, y, z, h, light?}`` where ``ref`` is a
``hub_props`` reference (``street:<piece>`` from kits_street / kits,
``canon:<prop>`` from kit_canonical).  Pieces are chosen by their
``placement:<class>`` tags; the rules below decide where:

* street lamps every ~30 u along both kerbs of every carriageway
  (staggered), double lamps on boulevard medians, globe lamps on plazas,
  each lamp adds a warm point light to the vertex bake;
* traffic-light masts on two approaches of every major junction;
* trees/palms/bushes: dense jittered grid in ``trees`` areas, rows of palms
  on grass verges and medians, sparse dry bushes / rock mounds / palms on
  sand;
* plazas: fountain at the pole of inaccessibility of large plazas, benches,
  bins, planters around lamps;
* sidewalks: bins, hydrants, newspaper boxes, mailboxes, phone booths at
  intervals along the kerb;
* parking: cars in ~half the painted stalls, lamp masts in the aisles;
* hub boundary: iron fences along urban edges.

A reservation grid keeps door approaches, NPC spots, the spawn point, road
lanes and earlier props clear.
"""

from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy import ndimage

import hub_ground as hg
from hub_props import heading_front, heading_xaxis
from sm_common import PointLight

LAMP_COLOR = (1.0, 0.86, 0.62)


class Dresser:
    def __init__(self, grid: hg.Grid, seed: int, palette: dict, sizes: Optional[Dict[str, Tuple[float, float, float]]] = None):
        self.g = grid
        self.rng = random.Random(seed)
        self.pal = palette
        self.res = np.zeros(grid.kind.shape, bool)          # reserved cells
        if grid.footprint is not None:
            self.res |= ndimage.binary_dilation(grid.footprint, iterations=1)
        self.items: List[dict] = []
        self.lights: List[PointLight] = []
        K = grid.kind
        walk = np.isin(K, list(hg.WALKABLE))
        self.d_nonwalk = ndimage.distance_transform_edt(walk) * hg.G
        self.d_road = ndimage.distance_transform_edt(~np.isin(K, [hg.K_ROAD, hg.K_PARKING])) * hg.G
        fp = grid.footprint if grid.footprint is not None else np.zeros(K.shape, bool)
        self.d_fp = ndimage.distance_transform_edt(~fp) * hg.G
        self.sizes = sizes or {}

    def radius(self, ref: str) -> float:
        sz = self.sizes.get(ref)
        return 0.5 * max(sz[0], sz[1]) if sz else 2.0

    def dfp(self, x, y) -> float:
        iy, ix = self.cell(x, y)
        return float(self.d_fp[iy, ix]) if self._inb(iy, ix) else 99.0

    def clear_of_kerb(self, ref: str, x, y, min_droad: float) -> bool:
        """Big canopies stay off the carriageway and off facades; rock mounds
        keep 4 u from buildings, roads and lots."""
        r = self.radius(ref)
        if "rock_mound" in ref:
            return self.droad(x, y) >= r + 4.0 and self.dfp(x, y) >= r + 4.0
        if r > 4.0:
            return self.droad(x, y) >= max(min_droad, 0.6 * r) and self.dfp(x, y) >= 0.5 * r
        return self.droad(x, y) >= min_droad
    # ------------------------------------------------------------------
    def cell(self, x, y):
        return self.g.cell_of(x, y)

    def kind(self, x, y) -> int:
        return self.g.kind_at(x, y)

    def _inb(self, iy, ix):
        return 0 <= iy < self.g.ny and 0 <= ix < self.g.nx

    def free(self, x, y, r: float) -> bool:
        iy, ix = self.cell(x, y)
        n = int(math.ceil(r / hg.G))
        for dy in range(-n, n + 1):
            for dx in range(-n, n + 1):
                yy, xx = iy + dy, ix + dx
                if self._inb(yy, xx) and self.res[yy, xx] and (dx * dx + dy * dy) * hg.G * hg.G <= (r + hg.G) ** 2:
                    return False
        return True

    def reserve(self, x, y, r: float):
        iy, ix = self.cell(x, y)
        n = int(math.ceil(r / hg.G))
        for dy in range(-n, n + 1):
            for dx in range(-n, n + 1):
                yy, xx = iy + dy, ix + dx
                if self._inb(yy, xx) and (dx * dx + dy * dy) * hg.G * hg.G <= r * r + 1:
                    self.res[yy, xx] = True

    def dnw(self, x, y) -> float:
        iy, ix = self.cell(x, y)
        return float(self.d_nonwalk[iy, ix]) if self._inb(iy, ix) else 0.0

    def droad(self, x, y) -> float:
        iy, ix = self.cell(x, y)
        return float(self.d_road[iy, ix]) if self._inb(iy, ix) else 0.0

    def put(self, ref: str, x, y, h, r: float, z: float = 0.0, light: Optional[PointLight] = None, reserve: bool = True,
            scale: float = 1.0):
        self.items.append({"ref": ref, "x": round(x, 3), "y": round(y, 3), "z": z, "h": round(h % 360.0, 2), "s": scale})
        if light is not None:
            self.lights.append(light)
        if reserve:
            self.reserve(x, y, r)

    def pick(self, key: str) -> str:
        opts = self.pal[key]
        tot = sum(w for _, w in opts)
        v = self.rng.random() * tot
        for ref, w in opts:
            v -= w
            if v <= 0:
                return ref
        return opts[-1][0]

    # ------------------------------------------------------------------
    def reserve_points(self, pts: Sequence[Tuple[float, float, float]]):
        for x, y, r in pts:
            self.reserve(x, y, r)

    def street_lamps(self, roads: dict, spacing: float = 30.0):
        for e in roads["edges"]:
            if e.get("parking_fraction", 0) > 0.5 or e["length"] < 20:
                continue
            w = e["width_median"]
            if w < 11:
                continue
            pts = [tuple(p) for p in e["points"]]
            idx = 0
            for pos, d, wl, s in hg._resample(pts, spacing):
                if s < 8 or s > e["length"] - 8:
                    continue
                nx, ny = -d[1], d[0]
                idx += 1
                # median lamps on boulevards
                if wl >= 30 and self.kind(*pos) in (hg.K_GRASS, hg.K_SIDEWALK, hg.K_PLAZA) and self.free(pos[0], pos[1], 6):
                    self.put("street:street_lamp_double", pos[0], pos[1], heading_xaxis(nx, ny), 1.5,
                             light=PointLight((pos[0], pos[1], 9.2), LAMP_COLOR, 0.8, 24.0))
                for side in ((1,) if idx % 2 else (-1,)) if wl < 30 else (1, -1):
                    for off in (wl / 2 + 1.4, wl / 2 + 2.6, wl / 2 + 4.0):
                        x, y = pos[0] + nx * side * off, pos[1] + ny * side * off
                        k = self.kind(x, y)
                        if k in (hg.K_SIDEWALK, hg.K_PLAZA, hg.K_GRASS) and self.dnw(x, y) >= 1.0 and self.free(x, y, 9.0):
                            fx, fy = -nx * side, -ny * side       # toward the road
                            self.put("street:street_lamp_single", x, y, heading_front(fx, fy), 1.2,
                                     light=PointLight((x + fx * 1.8, y + fy * 1.8, 8.6), LAMP_COLOR, 0.85, 22.0))
                            self.reserve(x, y, 9.0)
                            break

    def traffic_lights(self, roads: dict):
        nodes = {n["id"]: n for n in roads["nodes"]}
        for n in roads["nodes"]:
            if n["degree"] < 3:
                continue
            inc = [e for e in roads["edges"] if n["id"] in (e["a"], e["b"]) and e.get("parking_fraction", 0) < 0.3]
            if not inc or max(e["width_median"] for e in inc) < 15:
                continue
            r = max(e["width_median"] for e in inc) / 2 + 3.0
            placed = 0
            for e in sorted(inc, key=lambda e: -e["width_median"]):
                if placed >= 2:
                    break
                pts = [tuple(p) for p in e["points"]]
                if e["b"] == n["id"]:
                    pts = pts[::-1]
                sel = None
                for pos, d, wl, s in hg._resample(pts, 0.5):
                    if s >= r:
                        sel = (pos, d, wl); break
                if not sel:
                    continue
                (px, py), d, wl = sel
                # right-hand kerb of traffic approaching the junction (heading -d)
                rx, ry = d[1], -d[0]
                for off in (wl / 2 + 1.6, wl / 2 + 3.0):
                    x, y = px - rx * off, py - ry * off
                    if self.kind(x, y) in (hg.K_SIDEWALK, hg.K_PLAZA, hg.K_GRASS) and self.free(x, y, 3.0):
                        # mast arm (+X) reaches over the approach lanes
                        self.put("street:traffic_light_mast", x, y, heading_xaxis(rx, ry), 2.0)
                        placed += 1
                        break

    def vegetation(self):
        g = self.g
        K = g.kind
        # dense woods
        self._scatter(K == hg.K_TREES, 9.0, "woods", min_dnw=1.5, prob=0.9, r=3.5)
        # grass: verges / medians get palm rows, lawns sparse trees + bushes
        grass = K == hg.K_GRASS
        self._scatter(grass, 13.0, "verge", min_dnw=1.2, prob=0.85, r=4.0)
        self._scatter(grass, 9.0, "lawn_bush", min_dnw=3.0, prob=0.35, r=2.5)
        # desert
        self._scatter(K == hg.K_SAND, 21.0, "desert", min_dnw=0.0, prob=0.5, r=3.0, min_droad=5.0)
        for cy, cx in getattr(g, "small_rocks", []):
            x, y = g.center(int(cy), int(cx))
            if self.free(x, y, 3) and self.clear_of_kerb("canon:rock_mound", x, y, 6.0):
                self.put("canon:rock_mound", x, y, self.rng.uniform(0, 360), 4.0)
        # beach palms
        self._scatter(K == hg.K_BEACH, 18.0, "beach", min_dnw=2.0, prob=0.5, r=3.0)

    def fountains(self):
        """A fountain centred in each map basin, scaled to fit inside it
        (basin radius from its area, minus the 0.6-u rim)."""
        for cy, cx, size in getattr(self.g, "basins", []):
            x = self.g.x0 + (cx + 0.5) * hg.G; y = self.g.y0 + (cy + 0.5) * hg.G
            r_basin = math.sqrt(size * hg.G * hg.G / math.pi) - 0.9
            if size < 12 or r_basin < 1.5:
                continue
            # the street-kit fountain is solid stone (the canonical one is a
            # translucent water curtain that reads oversized in small basins)
            ref = "street:fountain_tiered" if size >= 30 else "canon:fountain_tree"
            s_ = min(1.0, r_basin / self.radius(ref))
            if s_ < 0.3:
                continue
            self.put(ref, x, y, 0.0, r_basin, scale=round(s_, 3))

    def _scatter(self, mask: np.ndarray, spacing: float, key: str, min_dnw: float, prob: float, r: float,
                 min_droad: float = 2.0):
        if key not in self.pal or not mask.any():
            return
        g = self.g
        ys, xs = np.nonzero(mask)
        X0, X1 = g.x0 + xs.min() * hg.G, g.x0 + (xs.max() + 1) * hg.G
        Y0, Y1 = g.y0 + ys.min() * hg.G, g.y0 + (ys.max() + 1) * hg.G
        y = Y0 + spacing / 2
        while y < Y1:
            x = X0 + spacing / 2
            while x < X1:
                jx = x + self.rng.uniform(-0.4, 0.4) * spacing
                jy = y + self.rng.uniform(-0.4, 0.4) * spacing
                iy, ix = self.cell(jx, jy)
                if self._inb(iy, ix) and mask[iy, ix] and self.rng.random() < prob:
                    if self.dnw(jx, jy) >= min_dnw and self.droad(jx, jy) >= min_droad and self.free(jx, jy, r):
                        for _try in range(3):
                            ref = self.pick(key)
                            if self.clear_of_kerb(ref, jx, jy, min_droad):
                                self.put(ref, jx, jy, self.rng.uniform(0, 360), r)
                                break
                x += spacing
            y += spacing

    def plazas(self):
        g = self.g
        lab, n = ndimage.label(g.kind == hg.K_PLAZA)
        if not n:
            return
        edt = ndimage.distance_transform_edt(lab > 0) * hg.G
        for i in range(1, n + 1):
            m = lab == i
            area = m.sum() * hg.G * hg.G
            if area < 300:
                continue
            # fountain at the pole of inaccessibility
            sub = np.where(m, edt, 0)
            iy, ix = np.unravel_index(np.argmax(sub), sub.shape)
            x, y = g.center(iy, ix)
            basin_near = any(math.hypot(g.x0 + (bx + 0.5) * hg.G - x, g.y0 + (by + 0.5) * hg.G - y) < 40
                             for by, bx, _ in getattr(g, "basins", []))
            if sub[iy, ix] >= 9.0 and area >= 1200 and "fountain" in self.pal and not basin_near:
                if self.free(x, y, 8):
                    self.put(self.pick("fountain"), x, y, 0.0, 9.0)
            # lamps + furniture on a grid
            ys, xs = np.nonzero(m)
            X0, X1 = g.x0 + xs.min() * hg.G, g.x0 + (xs.max() + 1) * hg.G
            Y0, Y1 = g.y0 + ys.min() * hg.G, g.y0 + (ys.max() + 1) * hg.G
            step = 20.0
            y = Y0 + 6
            while y < Y1:
                x = X0 + 6
                while x < X1:
                    jy, jx = self.cell(x, y)
                    if self._inb(jy, jx) and m[jy, jx] and edt[jy, jx] >= 2.5 and self.free(x, y, 5.0):
                        self.put(self.pick("plaza_lamp"), x, y, 0.0, 3.0,
                                 light=PointLight((x, y, 7.6), LAMP_COLOR, 0.7, 18.0))
                        # furniture around it
                        for k in range(2):
                            a = self.rng.uniform(0, 2 * math.pi)
                            fx, fy = x + math.cos(a) * 3.2, y + math.sin(a) * 3.2
                            fj = self.cell(fx, fy)
                            if self._inb(*fj) and m[fj] and edt[fj] >= 2.0 and self.free(fx, fy, 1.5):
                                self.put(self.pick("plaza_furniture"), fx, fy, heading_front(x - fx, y - fy) + 180, 1.6)
                    x += step
                y += step

    def sidewalk_furniture(self, roads: dict, spacing: float = 42.0):
        for e in roads["edges"]:
            if e.get("parking_fraction", 0) > 0.5 or e["length"] < 30 or e["width_median"] < 11:
                continue
            pts = [tuple(p) for p in e["points"]]
            for pos, d, wl, s in hg._resample(pts, spacing):
                if s < 12 or s > e["length"] - 12:
                    continue
                nx, ny = -d[1], d[0]
                for side in (1, -1):
                    if self.rng.random() > 0.55:
                        continue
                    off = wl / 2 + 1.5
                    x, y = pos[0] + nx * side * off + d[0] * 7, pos[1] + ny * side * off + d[1] * 7
                    if self.kind(x, y) == hg.K_SIDEWALK and self.dnw(x, y) >= 1.0 and self.free(x, y, 2.5):
                        self.put(self.pick("sidewalk"), x, y, heading_front(-nx * side, -ny * side), 2.0)

    def parking(self, stalls: List[dict]):
        lots = {}
        for st in stalls:
            lots.setdefault(st["lot"], []).append(st)
        for lot, sts in lots.items():
            for st in sts:
                if self.rng.random() < 0.5 and self.free(st["x"], st["y"], 2.0):
                    ref = self.pick("car")
                    h = st["h"] + (90.0 if ref.startswith("canon:") else 0.0) + self.rng.choice((0.0, 180.0))
                    self.put(ref, st["x"] + self.rng.uniform(-0.3, 0.3), st["y"] + self.rng.uniform(-0.3, 0.3),
                             h + self.rng.uniform(-3, 3), 2.0)
            # a lamp mast per ~6 stalls along the aisle edge
            for st in sts[::6]:
                x, y = st["x"], st["y"]
                if self.free(x, y, 6.0) and self.kind(x, y) == hg.K_PARKING:
                    self.put("street:street_lamp_double", x, y, st["h"], 1.5,
                             light=PointLight((x, y, 9.2), LAMP_COLOR, 0.8, 22.0))

    def boundary_fences(self):
        """Iron fence along urban walkable cells that touch the outside."""
        g = self.g
        urban = {hg.K_SIDEWALK, hg.K_PLAZA, hg.K_PARKING, hg.K_GRASS}

        def pred(ka, kb, ia, ib):
            return "f" if (ka in urban and kb == hg.K_OUT) else None

        for p0, p1, key, side in hg._edge_runs(g, pred):
            L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            if L < 6:
                continue
            d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
            lx, ly = -d[1], d[0]      # into the walkable cell
            n = max(1, int(L // 8))
            for i in range(n):
                t = (i + 0.5) * L / n
                x = p0[0] + d[0] * t + lx * 0.4
                y = p0[1] + d[1] * t + ly * 0.4
                self.put("canon:fence_iron", x, y, heading_xaxis(*d), 0.5, reserve=False)


# ----------------------------------------------------------------------
# palettes: piece choice per rule, weighted (kit_lawford_street / kit_canonical)
# ----------------------------------------------------------------------

DESERT_PALETTE = {
    "woods": [("canon:palm_tall", 2), ("canon:palm_slim", 2), ("canon:bush_fan", 3), ("canon:bush_dry", 3),
              ("canon:palm_curved", 1), ("canon:plant_bigleaf", 1), ("canon:tree_umbrella_pine", 2)],
    "verge": [("canon:palm_tall", 4), ("canon:palm_slim", 3), ("canon:palm_with_shrub", 1)],
    "lawn_bush": [("canon:bush_fan", 2), ("canon:bush_blueflower", 1), ("canon:shrub_flowering_ball", 1)],
    "desert": [("canon:bush_dry", 8), ("canon:rock_mound", 1), ("canon:palm_slim", 1)],
    "beach": [("canon:palm_curved", 2), ("canon:palm_tall", 1)],
    "fountain": [("street:fountain_tiered", 1)],
    "plaza_lamp": [("canon:lamppost_globe", 1)],
    "plaza_furniture": [("street:park_bench", 3), ("street:trash_can", 2), ("canon:planter_round_flowers", 2),
                        ("street:palm_potted", 1)],
    "sidewalk": [("street:trash_can", 3), ("street:fire_hydrant", 2), ("street:newspaper_boxes_3", 1),
                 ("street:mailbox_blue", 1), ("street:phone_booth", 1), ("street:park_bench", 1)],
    "car": [("street:car_sedan_red", 2), ("street:car_suv_black", 1), ("street:car_suv_silver", 2),
            ("street:car_wagon_tan", 2), ("street:car_wagon_teal", 1), ("street:pickup_truck_blue", 1),
            ("street:pickup_truck_red", 1), ("canon:car_sedan_pink", 1)],
}

GREEN_PALETTE = dict(DESERT_PALETTE)
GREEN_PALETTE.update({
    "woods": [("canon:tree_leafy", 3), ("canon:tree_umbrella_pine", 3), ("canon:tree_poplar", 2),
              ("canon:cypress", 2), ("canon:bush_fan", 2), ("canon:shrub_flowering_ball", 1)],
    "verge": [("canon:cypress", 2), ("canon:tree_poplar", 1), ("canon:palm_tall", 2), ("canon:tree_umbrella_pine", 1)],
    "lawn_bush": [("canon:shrub_flowering_ball", 2), ("canon:bush_blueflower", 2), ("canon:bush_fan", 1)],
    "desert": [("canon:bush_dry", 4), ("canon:palm_slim", 1)],
    "plaza_lamp": [("canon:lamppost_globe", 1), ("canon:lamppost_lantern", 1)],
})
