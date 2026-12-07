"""Ground generation for map-conformant hubs (used by hub_builder.py).

Input: a hub blueprint (``citymap.py`` output: class raster in map-pixel
space, building footprints, road graph).  Output: world-space ``Quad``s for
the ground plus wall-only collision, in the canonical style:

* The class raster is resampled onto a world-aligned grid of ``G`` = 2 units
  (40 cells per 80-unit chunk) and cleaned (building-class pixels outside a
  footprint take their neighbours' class, specks are removed, small rock
  islands become sand).
* Flat classes are merged into large rectangles per chunk (greedy, per
  class/texture variant) and cut on a global 4/8-unit lattice so the
  vertex-light bake has samples and neighbouring quads share vertices.
  UVs are world-planar, so textures run seamlessly across quads/chunks.
* Visual-only heights (z stays within a few cm of 0, the client has no
  ground collision): sidewalk/plaza/verges +0.07, raised curb strips +0.13
  along every carriageway edge, water below 0 with shore banks.
* Rock (and a ridge band grown outside the hub's natural edges) is a
  heightfield mesh with smooth normals; it is not walkable.
* Lane markings (dashed centre lines / double yellow on wide roads) follow
  the blueprint road graph; zebra crossings sit on every approach of every
  junction (degree >= 3).
* Collision: one-sided wall polygons (facing the walkable side) along every
  walkable/non-walkable cell edge -- rock, water, pools and the hub boundary.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy import ndimage

from sm_common import CollisionPoly, Quad, v_norm

G = 2.0                     # ground grid cell (units)
CHUNK = 80.0
CPC = int(CHUNK / G)        # cells per chunk side

# ground kinds
K_OUT, K_ROAD, K_SIDEWALK, K_PLAZA, K_PARKING, K_GRASS, K_TREES, K_SAND, K_ROCK, K_WATER, K_SHALLOW, \
    K_BEACH, K_POOL, K_BRIDGE, K_BLDG, K_RIDGE = range(16)
KIND_NAMES = ["out", "road", "sidewalk", "plaza", "parking", "grass", "trees", "sand", "rock", "water", "shallow",
              "beach", "pool", "bridge", "building", "ridge"]

# citymap class id -> ground kind (-1 = fill from neighbours)
CLASS_TO_KIND = {0: K_OUT, 1: K_OUT, 2: K_ROAD, 3: K_SIDEWALK, 4: K_PLAZA, 5: K_PARKING, 6: -1, 7: K_GRASS,
                 8: K_TREES, 9: K_SAND, 10: K_ROCK, 11: K_WATER, 12: K_SHALLOW, 13: K_BEACH, 14: K_POOL,
                 15: K_GRASS, 16: K_BRIDGE, 17: -1, 18: K_PLAZA}

WALKABLE = {K_ROAD, K_SIDEWALK, K_PLAZA, K_PARKING, K_GRASS, K_TREES, K_SAND, K_BEACH, K_BRIDGE}
BLOCKING = {K_OUT, K_ROCK, K_RIDGE, K_WATER, K_SHALLOW, K_POOL}
PAVED_LOW = {K_ROAD, K_PARKING}
RAISED = {K_SIDEWALK, K_PLAZA, K_GRASS, K_TREES, K_BRIDGE}
NATURAL = {K_GRASS, K_TREES, K_SAND, K_ROCK, K_BEACH}

Z = {K_ROAD: 0.0, K_PARKING: 0.0, K_SIDEWALK: 0.07, K_PLAZA: 0.07, K_BRIDGE: 0.07, K_GRASS: 0.07, K_TREES: 0.07,
     K_SAND: 0.02, K_BEACH: 0.0, K_WATER: -0.9, K_SHALLOW: -0.45, K_POOL: -0.6, K_ROCK: 0.0, K_RIDGE: 0.0}
CURB_TOP = 0.14
CURB_W = 0.55


@dataclass
class GroundStyle:
    """Per-hub material table: kind -> list of (texture, tile) variants
    (variant chosen by a low-frequency noise field)."""
    mats: Dict[int, List[Tuple[str, float]]]
    rock_tex: Tuple[Tuple[str, float], Tuple[str, float]] = (("rock_desert01", 14.0), ("rock_desert02", 14.0))
    ridge_green_tex: Tuple[str, float] = ("floor_mount01", 30.0)
    rock_cap: Tuple[float, float] = (5.0, 16.0)       # min/max plateau height of in-hub rock
    ridge_cap: float = 26.0
    ridge_width: float = 22.0
    variant_threshold: float = 0.62


DESERT_STYLE = GroundStyle(mats={
    K_ROAD: [("asphalt01", 30.0)],
    K_PARKING: [("asphalt02", 30.0)],
    K_SIDEWALK: [("sidewalk_01", 7.2)],
    K_PLAZA: [("floor_sidewalk03", 5.7)],
    K_BRIDGE: [("floor_concrete01", 4.0)],
    K_GRASS: [("floor_grass02", 3.0), ("grass_dry01", 3.0)],
    K_TREES: [("floor_mount01", 30.0)],
    K_SAND: [("floor_sand01", 4.0), ("sand_dune01", 4.0)],
    K_BEACH: [("sand_beach01", 4.0)],
    K_WATER: [("water_sea01", 16.0)],
    K_SHALLOW: [("water_pool01", 12.0)],
    K_POOL: [("water_pool01", 8.0)],
})

GREEN_STYLE = GroundStyle(mats={
    K_ROAD: [("asphalt01", 30.0)],
    K_PARKING: [("asphalt02", 30.0)],
    K_SIDEWALK: [("sidewalk_01", 7.2)],
    K_PLAZA: [("floor_sidewalk03", 5.7)],
    K_BRIDGE: [("floor_concrete01", 4.0)],
    K_GRASS: [("floor_grass02", 3.0), ("floor_grass02", 3.0)],
    K_TREES: [("floor_mount01", 30.0)],
    K_SAND: [("floor_sand01", 4.0), ("sand_dune01", 4.0)],
    K_BEACH: [("sand_beach01", 4.0)],
    K_WATER: [("water_sea01", 16.0)],
    K_SHALLOW: [("water_pool01", 12.0)],
    K_POOL: [("water_pool01", 8.0)],
}, rock_cap=(4.0, 12.0), ridge_cap=22.0)


# --------------------------------------------------------------------------
# hub raster -> world grid
# --------------------------------------------------------------------------

@dataclass
class Grid:
    x0: float
    y0: float
    nx: int
    ny: int
    kind: np.ndarray            # (ny, nx) int8, row iy = y0 + iy*G (north-up)
    variant: np.ndarray         # (ny, nx) int8
    noise: np.ndarray           # (ny, nx) float 0..1
    height: Optional[np.ndarray] = None      # corner heights (ny+1, nx+1) for rock
    footprint: Optional[np.ndarray] = None   # bool: inside a building footprint

    def cell_of(self, x: float, y: float) -> Tuple[int, int]:
        return int(math.floor((y - self.y0) / G)), int(math.floor((x - self.x0) / G))

    def kind_at(self, x: float, y: float) -> int:
        iy, ix = self.cell_of(x, y)
        if 0 <= iy < self.ny and 0 <= ix < self.nx:
            return int(self.kind[iy, ix])
        return K_OUT

    def center(self, iy: int, ix: int) -> Tuple[float, float]:
        return self.x0 + (ix + 0.5) * G, self.y0 + (iy + 0.5) * G


def value_noise(ny: int, nx: int, seed: int, scales=((24, 0.65), (8, 0.35))) -> np.ndarray:
    rng = np.random.RandomState(seed)
    out = np.zeros((ny, nx), np.float64)
    for cell, w in scales:
        gy, gx = ny // cell + 3, nx // cell + 3
        base = rng.rand(gy, gx)
        out += w * ndimage.zoom(base, (cell, cell), order=3, mode="nearest")[:ny, :nx]
    out -= out.min()
    out /= max(1e-6, out.max())
    return out


def rasterize_polys(polys: Sequence[Sequence[Tuple[float, float]]], x0: float, y0: float, nx: int, ny: int) -> np.ndarray:
    """Cell-centre point-in-polygon for a list of world polygons."""
    from PIL import Image, ImageDraw
    img = Image.new("L", (nx, ny), 0)
    d = ImageDraw.Draw(img)
    for p in polys:
        pts = [((x - x0) / G - 0.5, (y - y0) / G - 0.5) for x, y in p]
        if len(pts) >= 3:
            d.polygon(pts, fill=1, outline=1)
    return np.asarray(img, dtype=bool)


def build_grid(bp: dict, cls: np.ndarray, buildings: List[dict], seed: int, style: GroundStyle) -> Grid:
    hb = bp["hub"]["world_bounds"]
    left, top = hb["left"], hb["top"]
    upx, upy = bp["hub"]["units_per_px"]
    owned = (cls != 0) & (cls != 1)
    ys, xs = np.nonzero(owned)
    wx0, wx1 = left + xs.min() * upx, left + (xs.max() + 1) * upx
    wy0, wy1 = top - (ys.max() + 1) * upy, top - ys.min() * upy
    margin = style.ridge_width + 8
    x0 = math.floor((wx0 - margin) / CHUNK) * CHUNK
    y0 = math.floor((wy0 - margin) / CHUNK) * CHUNK
    x1 = math.ceil((wx1 + margin) / CHUNK) * CHUNK
    y1 = math.ceil((wy1 + margin) / CHUNK) * CHUNK
    nx, ny = int((x1 - x0) / G), int((y1 - y0) / G)
    cx = x0 + (np.arange(nx) + 0.5) * G
    cy = y0 + (np.arange(ny) + 0.5) * G
    px = np.floor((cx - left) / upx).astype(int)
    py = np.floor((top - cy) / upy).astype(int)
    H, W = cls.shape
    valid_x = (px >= 0) & (px < W)
    valid_y = (py >= 0) & (py < H)
    raw = np.zeros((ny, nx), np.int16)
    sub = cls[np.clip(py, 0, H - 1)][:, np.clip(px, 0, W - 1)]
    raw[:] = sub
    raw[~valid_y, :] = 0
    raw[:, ~valid_x] = 0
    lut = np.zeros(32, np.int16)
    for c, k in CLASS_TO_KIND.items():
        lut[c] = k
    kind = lut[raw]
    # footprints
    fp = rasterize_polys([b["polygon"] for b in buildings], x0, y0, nx, ny)
    fp_core = ndimage.binary_erosion(fp, iterations=1)
    # fill building / unknown cells from nearest real class
    fill = (kind == -1) | fp
    if fill.any():
        good = ~fill & (kind != K_OUT)
        _, (iy, ix) = ndimage.distance_transform_edt(~good, return_indices=True)
        kind = np.where(fill, kind[iy, ix], kind)
    # despeckle: lonely cells take the neighbourhood majority
    kind = _despeckle(kind, passes=2)
    kind = kind.astype(np.int8)
    kind[fp & np.isin(kind, [K_ROCK, K_WATER, K_SHALLOW, K_POOL])] = K_PLAZA
    # ground continues under the buildings (cheap: merged rectangles) so no
    # gap can open between a facade and the pavement; the dresser keeps
    # props off ``footprint`` cells.
    noise = value_noise(ny, nx, seed)
    variant = (noise > style.variant_threshold).astype(np.int8)
    g = Grid(x0, y0, nx, ny, kind, variant, noise, footprint=fp)
    _small_rock_to_sand(g)
    _urban_rock_to_ground(g)
    _small_water_to_pool(g)
    _absorb_islands(g)
    _rock_clearance(g)
    _grow_ridge(g, style)
    g.height = _rock_heights(g, style, seed)
    return g


def _despeckle(kind: np.ndarray, passes: int = 2) -> np.ndarray:
    k = kind.copy()
    for _ in range(passes):
        pad = np.pad(k, 1, mode="edge")
        same = np.zeros(k.shape, np.int8)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                same += (pad[1 + dy:1 + dy + k.shape[0], 1 + dx:1 + dx + k.shape[1]] == k)
        lonely = (same <= 1) & (k != K_OUT)
        if not lonely.any():
            break
        # majority of the 8-neighbourhood
        ys, xs = np.nonzero(lonely)
        for y, x in zip(ys, xs):
            win = pad[y:y + 3, x:x + 3].ravel()
            vals, cnt = np.unique(np.delete(win, 4), return_counts=True)
            k[y, x] = vals[np.argmax(cnt)]
    return k


def _small_rock_to_sand(g: Grid, min_cells: int = 70) -> None:
    lab, n = ndimage.label(g.kind == K_ROCK)
    if not n:
        return
    sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1))
    small = np.isin(lab, np.nonzero(sizes < min_cells)[0] + 1)
    g.kind[small] = K_SAND
    g.small_rocks = [ndimage.center_of_mass(lab == i + 1) for i in np.nonzero((sizes < min_cells) & (sizes >= 8))[0]]


def _urban_rock_to_ground(g: Grid, frac: float = 0.4, max_cells: int = 5000) -> None:
    """Rock pockets mostly ringed by town (decorative paving / flower beds on
    the map, e.g. the Strip promenade) become the dominant neighbouring
    ground instead of hills; small wooded beds in town become lawn."""
    urban = np.isin(g.kind, [K_ROAD, K_SIDEWALK, K_PLAZA, K_PARKING, K_BLDG, K_BRIDGE, K_POOL]) | g.footprint
    lab, n = ndimage.label(g.kind == K_ROCK)
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() > max_cells:
            continue
        f = ndimage.binary_fill_holes(m)
        ring = ndimage.binary_dilation(f, iterations=2) & ~f
        if not ring.any() or urban[ring].mean() < frac:
            continue
        vals, cnt = np.unique(g.kind[ring & (g.kind != K_OUT)], return_counts=True)
        if len(vals):
            k = int(vals[np.argmax(cnt)])
            g.kind[m] = K_PLAZA if k in (K_ROAD, K_PARKING, K_BLDG, K_POOL, K_TREES, K_SAND, K_BEACH) else k
    urban = np.isin(g.kind, [K_ROAD, K_SIDEWALK, K_PLAZA, K_PARKING, K_BLDG, K_BRIDGE, K_POOL]) | g.footprint
    lab, n = ndimage.label(g.kind == K_TREES)
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() > 600:
            continue
        ring = ndimage.binary_dilation(m, iterations=1) & ~m
        if ring.any() and urban[ring].mean() >= 0.6:
            g.kind[m] = K_GRASS
    # isolated footpaths / paving specks in the countryside -> sand tracks
    lab, n = ndimage.label(g.kind == K_PLAZA)
    other_urban = np.isin(g.kind, [K_ROAD, K_SIDEWALK, K_PARKING, K_BLDG, K_BRIDGE, K_POOL]) | g.footprint
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() > 80:
            continue
        ring = ndimage.binary_dilation(m, iterations=2) & ~m
        if ring.any() and not other_urban[ring].any():
            g.kind[m] = K_SAND


def _absorb_islands(g: Grid, tiny: int = 10, small: int = 60, dominance: float = 0.75) -> None:
    """Small patches take the class that surrounds them: anything < ``tiny``
    cells, and patches < ``small`` cells whose ring is >= ``dominance`` one
    class (paving islands in parking lots, lawn specks on plazas ...).
    Water/pools/rock are left alone (they have their own rules)."""
    keep = (K_OUT, K_WATER, K_SHALLOW, K_POOL, K_ROCK, K_RIDGE)
    for _ in range(2):
        changed = False
        for k in (K_SIDEWALK, K_PLAZA, K_PARKING, K_GRASS, K_TREES, K_SAND, K_BEACH, K_BRIDGE, K_ROAD):
            lab, n = ndimage.label(g.kind == k)
            if not n:
                continue
            sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1))
            for i in np.nonzero(sizes < small)[0]:
                m = lab == i + 1
                ring = ndimage.binary_dilation(m) & ~m
                vals, cnt = np.unique(g.kind[ring], return_counts=True)
                if not len(vals):
                    continue
                j = int(np.argmax(cnt)); v = int(vals[j])
                if v in keep:
                    continue
                low = cnt[np.isin(vals, [K_ROAD, K_PARKING])].sum() / cnt.sum()
                if k not in (K_ROAD, K_PARKING) and low >= dominance and sizes[i] < 3 * small:
                    v = int(vals[np.isin(vals, [K_ROAD, K_PARKING])][np.argmax(cnt[np.isin(vals, [K_ROAD, K_PARKING])])])
                    g.kind[m] = v
                    changed = True
                    continue
                if sizes[i] < tiny or cnt[j] / cnt.sum() >= dominance:
                    if k == K_ROAD and sizes[i] >= tiny:
                        continue          # never eat real carriageway
                    g.kind[m] = v
                    changed = True
        if not changed:
            break


def _rock_clearance(g: Grid, clear: float = 8.0) -> None:
    """No rock outcrop within ``clear`` units of a building, road or lot."""
    near = np.isin(g.kind, [K_ROAD, K_PARKING]) | g.footprint
    d = ndimage.distance_transform_edt(~near) * G
    g.kind[(g.kind == K_ROCK) & (d < clear + G * 0.5)] = K_SAND


def _small_water_to_pool(g: Grid, max_cells: int = 150) -> None:
    """Small enclosed water bodies in town are fountains/ponds: basins."""
    lab, n = ndimage.label(np.isin(g.kind, [K_WATER, K_SHALLOW]))
    if not n:
        return
    sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1))
    small = np.isin(lab, np.nonzero(sizes <= max_cells)[0] + 1)
    g.kind[small] = K_POOL
    g.basins = [ndimage.center_of_mass(lab == i + 1) + (float(sizes[i]),) for i in np.nonzero(sizes <= max_cells)[0]]


def _grow_ridge(g: Grid, style: GroundStyle) -> None:
    """Outside cells within ``ridge_width`` of the hub's natural edge become a
    rock ridge, so the desert/woods end in hills rather than at the void."""
    inside = g.kind != K_OUT
    nat = np.isin(g.kind, list(NATURAL | {K_WATER, K_SHALLOW}))
    d_nat = ndimage.distance_transform_edt(~nat) * G
    d_in = ndimage.distance_transform_edt(~inside) * G
    urban = np.isin(g.kind, [K_ROAD, K_SIDEWALK, K_PLAZA, K_PARKING, K_BLDG, K_BRIDGE]) | g.footprint
    d_urb = ndimage.distance_transform_edt(~urban) * G
    ridge = (~inside) & (d_in <= style.ridge_width) & ((d_nat <= style.ridge_width) | (d_urb <= style.ridge_width))
    g.kind[ridge] = K_RIDGE
    # what the ridge grows from decides its texture (rock vs grassy hill)
    green = np.isin(g.kind, [K_TREES, K_GRASS])
    d_green = ndimage.distance_transform_edt(~green) * G
    d_rockish = ndimage.distance_transform_edt(~np.isin(g.kind, [K_SAND, K_ROCK, K_BEACH])) * G
    g.ridge_green = ridge & (d_green < d_rockish)
    g.d_urban = d_urb


def _rock_heights(g: Grid, style: GroundStyle, seed: int) -> np.ndarray:
    rock = np.isin(g.kind, [K_ROCK, K_RIDGE])
    d = ndimage.distance_transform_edt(rock) * G          # distance to nearest non-rock cell
    rng = np.random.RandomState(seed + 99)
    n2 = value_noise(g.ny, g.nx, seed + 5, scales=((12, 0.6), (4, 0.4)))
    cap = np.where(g.kind == K_RIDGE, style.ridge_cap * (0.65 + 0.5 * g.noise),
                   style.rock_cap[0] + (style.rock_cap[1] - style.rock_cap[0]) * g.noise)
    slope = 0.9 + 0.7 * n2
    hc = np.where(rock, np.minimum(np.maximum(d - G * 0.5, 0) * slope, cap), 0.0)
    hc = hc * (0.8 + 0.4 * n2)
    # the boundary ridge stays a low apron where it is close to town
    du = getattr(g, "d_urban", None)
    if du is not None:
        t = np.clip((du - 6.0) / 24.0, 0.0, 1.0)
        hc = np.where(g.kind == K_RIDGE, hc * (t * t * (3 - 2 * t)) + 0.0, hc)
    # corners: mean of the 4 cells, 0 if any neighbour cell is not rock
    pad = np.pad(hc, 1, mode="constant")
    rpad = np.pad(rock, 1, mode="constant")
    a, b, c, e = pad[:-1, :-1], pad[:-1, 1:], pad[1:, :-1], pad[1:, 1:]
    ra, rb, rc, re = rpad[:-1, :-1], rpad[:-1, 1:], rpad[1:, :-1], rpad[1:, 1:]
    allrock = ra & rb & rc & re
    h = np.where(allrock, (a + b + c + e) / 4.0, 0.0)
    jitter = rng.uniform(-0.6, 0.6, h.shape)
    h = np.where(h > 1.0, h + jitter * np.minimum(1.0, h / 4.0), h)
    return h


# --------------------------------------------------------------------------
# geometry
# --------------------------------------------------------------------------

def _rects_in_chunk(lab: np.ndarray) -> List[Tuple[int, int, int, int, int]]:
    """Greedy maximal rectangles over a label array; returns
    (label, iy0, ix0, iy1, ix1) with exclusive ends.  Label < 0 = skip."""
    h, w = lab.shape
    used = np.zeros_like(lab, dtype=bool)
    out = []
    for y in range(h):
        x = 0
        while x < w:
            L = lab[y, x]
            if used[y, x] or L < 0:
                x += 1
                continue
            x1 = x
            while x1 < w and lab[y, x1] == L and not used[y, x1]:
                x1 += 1
            y1 = y + 1
            while y1 < h and np.all(lab[y1, x:x1] == L) and not used[y1, x:x1].any():
                y1 += 1
            used[y:y1, x:x1] = True
            out.append((int(L), y, x, y1, x1))
            x = x1
    return out


def _split(a: float, b: float, step: float) -> List[float]:
    pts = [a]
    k = math.floor(a / step) + 1
    while k * step < b - 1e-6:
        pts.append(k * step)
        k += 1
    pts.append(b)
    return pts


def flat_quad(x0, y0, x1, y1, z, tex, tile, group="ground") -> Quad:
    pts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return Quad(pts, [(p[0] / tile, p[1] / tile) for p in pts], tex, (0.0, 0.0, 1.0), group=group)


def corner_cells(g: Grid, style: GroundStyle):
    """Staircase corners: a cell of class B whose two orthogonal neighbours
    on one side AND the diagonal between them are one other class A of the
    same height, while its two opposite neighbours are B.  Such a cell is
    drawn as two triangles (A over the outer half) so class edges run at
    45 degrees instead of in steps.  Returns {(iy, ix): (kindA, corner)}."""
    K = g.kind
    flat = set(style.mats)
    out = {}
    H, W = K.shape
    pad = np.pad(K, 1, mode="edge")
    n, s_, e, w = pad[2:, 1:-1], pad[:-2, 1:-1], pad[1:-1, 2:], pad[1:-1, :-2]
    ne, nw, se, sw = pad[2:, 2:], pad[2:, :-2], pad[:-2, 2:], pad[:-2, :-2]
    for corner, (a1, a2, ad, b1, b2) in {"ne": (n, e, ne, s_, w), "nw": (n, w, nw, s_, e),
                                          "se": (s_, e, se, n, w), "sw": (s_, w, sw, n, e)}.items():
        m = (a1 == a2) & (a1 == ad) & (a1 != K) & (b1 == K) & (b2 == K)
        ys, xs = np.nonzero(m)
        for y, x in zip(ys, xs):
            ka, kb = int(a1[y, x]), int(K[y, x])
            if ka not in flat or kb not in flat or abs(Z[ka] - Z[kb]) > 1e-6 or (y, x) in out:
                continue
            out[(int(y), int(x))] = (ka, corner)
    return out


def ground_flat(g: Grid, style: GroundStyle, lit_chunks: set) -> List[Quad]:
    """Merged flat ground quads (everything except rock/ridge/building/out)."""
    quads: List[Quad] = []
    flat_kinds = [k for k in style.mats]
    label = np.full(g.kind.shape, -1, np.int32)
    for k in flat_kinds:
        m = g.kind == k
        nv = len(style.mats[k])
        label[m] = k * 4 + np.minimum(g.variant[m], nv - 1)
    corners = corner_cells(g, style)
    for (iy, ix), (ka, corner) in corners.items():
        label[iy, ix] = -1
        kb = int(g.kind[iy, ix])
        x0 = g.x0 + ix * G; y0 = g.y0 + iy * G; x1 = x0 + G; y1 = y0 + G
        z = Z[kb]
        P = {"sw": (x0, y0, z), "se": (x1, y0, z), "ne": (x1, y1, z), "nw": (x0, y1, z)}
        opp = {"ne": "sw", "nw": "se", "se": "nw", "sw": "ne"}[corner]
        ring = ["sw", "se", "ne", "nw"]
        i = ring.index(corner)
        # triangle of A at the corner (corner + its two ring neighbours), B the rest
        ta = [P[ring[(i - 1) % 4]], P[ring[i]], P[ring[(i + 1) % 4]]]
        tb = [P[ring[(i + 1) % 4]], P[opp], P[ring[(i - 1) % 4]]]
        for pts, k in ((ta, ka), (tb, kb)):
            v = min(int(g.variant[iy, ix]), len(style.mats[k]) - 1)
            tex, tile = style.mats[k][v]
            quads.append(Quad(pts, [(p[0] / tile, p[1] / tile) for p in pts], tex, (0.0, 0.0, 1.0), group="ground"))
    for cy0 in range(0, g.ny, CPC):
        for cx0 in range(0, g.nx, CPC):
            sub = label[cy0:cy0 + CPC, cx0:cx0 + CPC]
            if (sub < 0).all():
                continue
            ccx = int(math.floor((g.x0 + cx0 * G) / CHUNK)); ccy = int(math.floor((g.y0 + cy0 * G) / CHUNK))
            step = 4.0 if (ccx, ccy) in lit_chunks else 8.0
            for L, iy0, ix0, iy1, ix1 in _rects_in_chunk(sub):
                k, v = divmod(L, 4)
                tex, tile = style.mats[k][v]
                z = Z[k]
                X0 = g.x0 + (cx0 + ix0) * G; X1 = g.x0 + (cx0 + ix1) * G
                Y0 = g.y0 + (cy0 + iy0) * G; Y1 = g.y0 + (cy0 + iy1) * G
                xs = _split(X0, X1, step); ys = _split(Y0, Y1, step)
                for i in range(len(xs) - 1):
                    for j in range(len(ys) - 1):
                        quads.append(flat_quad(xs[i], ys[j], xs[i + 1], ys[j + 1], z, tex, tile))
    return quads


def _edge_runs(g: Grid, pred) -> List[Tuple[Tuple[float, float], Tuple[float, float], int, int]]:
    """Walk every interior cell edge; ``pred(ka, kb, a_idx, b_idx)`` returns a
    key (hashable, truthy) when an edge item is wanted between cell a and the
    neighbour b.  Consecutive edges with the same key are merged.  Returns
    (p0, p1, key, side) where travelling p0->p1 has cell ``a`` on the LEFT."""
    out = []
    K = g.kind
    # horizontal edges between row iy (a, south) and iy+1 (b, north) and vice versa
    for iy in range(g.ny - 1):
        y = g.y0 + (iy + 1) * G
        for direction in (0, 1):    # 0: a = south cell, 1: a = north cell
            run_key = None; run_x0 = 0
            for ix in range(g.nx + 1):
                key = None
                if ix < g.nx:
                    ia, ib = ((iy, ix), (iy + 1, ix)) if direction == 0 else ((iy + 1, ix), (iy, ix))
                    key = pred(K[ia], K[ib], ia, ib)
                if key != run_key:
                    if run_key:
                        xa, xb = g.x0 + run_x0 * G, g.x0 + ix * G
                        # a on the left: south cell a -> travel west (x decreasing)
                        if direction == 0:
                            out.append(((xb, y), (xa, y), run_key, 0))
                        else:
                            out.append(((xa, y), (xb, y), run_key, 1))
                    run_key = key; run_x0 = ix
    for ix in range(g.nx - 1):
        x = g.x0 + (ix + 1) * G
        for direction in (0, 1):    # 0: a = west cell, 1: a = east cell
            run_key = None; run_y0 = 0
            for iy in range(g.ny + 1):
                key = None
                if iy < g.ny:
                    ia, ib = ((iy, ix), (iy, ix + 1)) if direction == 0 else ((iy, ix + 1), (iy, ix))
                    key = pred(K[ia], K[ib], ia, ib)
                if key != run_key:
                    if run_key:
                        ya, yb = g.y0 + run_y0 * G, g.y0 + iy * G
                        # west cell a on the left -> travel north
                        if direction == 0:
                            out.append(((x, ya), (x, yb), run_key, 2))
                        else:
                            out.append(((x, yb), (x, ya), run_key, 3))
                    run_key = key; run_y0 = iy
    return out


def _cut_long(p0, p1, maxlen: float):
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    n = max(1, int(math.ceil(L / maxlen)))
    for i in range(n):
        a, b = i / n, (i + 1) / n
        yield ((p0[0] + (p1[0] - p0[0]) * a, p0[1] + (p1[1] - p0[1]) * a),
               (p0[0] + (p1[0] - p0[0]) * b, p0[1] + (p1[1] - p0[1]) * b))


def vwall(p0, p1, z0, z1, tex, tile, u_off=0.0, uv=None) -> Quad:
    """Vertical quad p0->p1, front faces the RIGHT of the travel direction."""
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    pts = [(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1)]
    if uv is None:
        uv = [(u_off / tile, z0 / tile), ((u_off + L) / tile, z0 / tile), ((u_off + L) / tile, z1 / tile), (u_off / tile, z1 / tile)]
    d = (p1[0] - p0[0], p1[1] - p0[1])
    n = v_norm((d[1], -d[0], 0.0))
    return Quad(pts, uv, tex, n, group="ground")


def skirts_and_curbs(g: Grid, style: GroundStyle) -> List[Quad]:
    """Vertical faces wherever neighbouring flat cells differ in height, and a
    raised curb strip along every carriageway edge."""
    quads: List[Quad] = []

    def pred(ka, kb, ia, ib):
        # a = the HIGH cell (on the left of travel); faces point toward b (right)
        if ka in (K_OUT, K_BLDG, K_ROCK, K_RIDGE) or kb in (K_OUT, K_BLDG, K_ROCK, K_RIDGE):
            return None
        if ka in RAISED and kb in PAVED_LOW:
            return ("curb", ka)
        if kb == K_POOL and ka in WALKABLE:
            return ("rim", ka)
        za, zb = Z.get(ka, 0), Z.get(kb, 0)
        if za > zb + 1e-3:
            return ("skirt", ka, kb)
        return None

    for p0, p1, key, side in _edge_runs(g, pred):
        # travel p0->p1 has the high cell on the LEFT; vwall faces RIGHT (low side)
        if key[0] == "curb":
            ka = key[1]
            zh = Z[ka]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            L = math.hypot(dx, dy)
            lx, ly = -dy / L, dx / L                  # unit vector to the left (into the high cell)
            for a, b in _cut_long(p0, p1, 16.0):
                l = math.hypot(b[0] - a[0], b[1] - a[1])
                # road-facing curb face (light curb texture: u 0..0.45 of curb_01)
                quads.append(vwall(a, b, 0.0, CURB_TOP, "curb_01", 1.0,
                                   uv=[(0.05, 0), (0.05, l / 3.9), (0.42, l / 3.9), (0.42, 0)]))
                ia = (a[0] + lx * CURB_W, a[1] + ly * CURB_W); ib = (b[0] + lx * CURB_W, b[1] + ly * CURB_W)
                top = [(a[0], a[1], CURB_TOP), (b[0], b[1], CURB_TOP), (ib[0], ib[1], CURB_TOP), (ia[0], ia[1], CURB_TOP)]
                # winding: a->b->ib->ia is CCW from above when left is +90deg
                quads.append(Quad(top, [(0.02, 0), (0.02, l / 3.9), (0.45, l / 3.9), (0.45, 0)], "curb_01", (0, 0, 1), group="ground"))
                # back face down to the sidewalk level (faces the high cell)
                quads.append(vwall(ib, ia, zh, CURB_TOP, "curb_01", 1.0,
                                   uv=[(0.05, 0), (0.05, l / 3.9), (0.2, l / 3.9), (0.2, 0)]))
        elif key[0] == "rim":
            zh = Z[key[1]]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            L = math.hypot(dx, dy)
            rx, ry = dy / L * 0.6, -dx / L * 0.6        # to the right = into the pool
            for a, b in _cut_long(p0, p1, 16.0):
                ia = (a[0] + rx, a[1] + ry); ib = (b[0] + rx, b[1] + ry)
                quads.append(vwall(b, a, zh, 0.9, "wall_stone14_01", 1.5))            # faces the land
                quads.append(Quad([(a[0], a[1], 0.9), (ia[0], ia[1], 0.9), (ib[0], ib[1], 0.9), (b[0], b[1], 0.9)],
                                  [(a[0] / 1.5, a[1] / 1.5), (ia[0] / 1.5, ia[1] / 1.5), (ib[0] / 1.5, ib[1] / 1.5), (b[0] / 1.5, b[1] / 1.5)],
                                  "wall_stone14_01", (0, 0, 1), group="ground"))
                quads.append(vwall(ia, ib, Z[K_POOL], 0.9, "wall_stone14_01", 1.5))   # faces the water
        else:
            _, ka, kb = key
            tex, tile = style.mats.get(ka, [("floor_sand01", 4.0)])[0]
            if ka in (K_SAND, K_BEACH, K_GRASS, K_TREES) and kb in (K_WATER, K_SHALLOW, K_POOL):
                tex, tile = ("rock_desert01", 8.0) if ka != K_BEACH else (tex, tile)
            if ka in (K_SIDEWALK, K_PLAZA, K_BRIDGE) and kb in (K_WATER, K_SHALLOW, K_POOL):
                tex, tile = "wall_concrete05", 4.0
            for a, b in _cut_long(p0, p1, 16.0):
                quads.append(vwall(a, b, Z[kb], Z[ka], tex, tile, u_off=a[0] + a[1]))
    return quads


def collision_walls(g: Grid, z0: float = -1.0, z1: float = 8.0) -> List[CollisionPoly]:
    """Walls between walkable cells and blocking cells (rock, water, the hub
    boundary), facing the walkable side."""
    polys = []

    def pred(ka, kb, ia, ib):
        if ka in WALKABLE and kb in BLOCKING:
            return "w"
        return None

    for p0, p1, key, side in _edge_runs(g, pred):
        # walkable cell is on the LEFT of p0->p1; CollisionPoly normal = right of travel,
        # so reverse to face the walkable side.
        for a, b in _cut_long(p1, p0, 24.0):
            polys.append(CollisionPoly([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]))
    # the outermost grid ring (in case walkable cells touch the grid border)
    return polys


def rock_mesh(g: Grid, style: GroundStyle) -> List[Quad]:
    """Heightfield over rock/ridge cells (2 triangles per cell, smooth
    normals, box-mapped UVs)."""
    H = g.height
    rock = np.isin(g.kind, [K_ROCK, K_RIDGE])
    if not rock.any():
        return []
    # vertex normals from central differences on the corner grid
    gy, gx = np.gradient(H, G)
    nrm = np.dstack([-gx, -gy, np.ones_like(H)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    quads: List[Quad] = []
    green = getattr(g, "ridge_green", np.zeros_like(rock))
    ys, xs = np.nonzero(rock)
    for iy, ix in zip(ys, xs):
        x0 = g.x0 + ix * G; y0 = g.y0 + iy * G
        c = [(x0, y0, H[iy, ix]), (x0 + G, y0, H[iy, ix + 1]), (x0 + G, y0 + G, H[iy + 1, ix + 1]), (x0, y0 + G, H[iy + 1, ix])]
        ns = [tuple(nrm[iy, ix]), tuple(nrm[iy, ix + 1]), tuple(nrm[iy + 1, ix + 1]), tuple(nrm[iy + 1, ix])]
        if max(p[2] for p in c) < 0.05:
            # flat rim cell: a plain quad slightly above the neighbours' level
            c = [(p[0], p[1], 0.03) for p in c]
            ns = [(0.0, 0.0, 1.0)] * 4
        if green[iy, ix]:
            tex, tile = style.ridge_green_tex
        else:
            tex, tile = style.rock_tex[1 if g.noise[iy, ix] > 0.55 else 0]
        # choose the diagonal that follows the terrain
        if abs(c[0][2] - c[2][2]) <= abs(c[1][2] - c[3][2]):
            tris = [(0, 1, 2), (0, 2, 3)]
        else:
            tris = [(0, 1, 3), (1, 2, 3)]
        for t in tris:
            pts = [c[i] for i in t]
            vn = [ns[i] for i in t]
            e1 = np.subtract(pts[1], pts[0]); e2 = np.subtract(pts[2], pts[0])
            fn = np.cross(e1, e2); fn = fn / (np.linalg.norm(fn) or 1)
            # planar xy mapping, slid along the slope direction by the height
            # (per vertex, so shared vertices share UVs: no seams)
            uvs = []
            for p, nn in zip(pts, vn):
                hl = math.hypot(nn[0], nn[1])
                k = min(1.0, hl / 0.5) / (hl or 1.0)
                uvs.append(((p[0] - nn[0] * k * p[2]) / tile, (p[1] - nn[1] * k * p[2]) / tile))
            quads.append(Quad(pts, uvs, tex, tuple(fn), group="rock", vnormals=vn))
    return quads


# --------------------------------------------------------------------------
# road markings
# --------------------------------------------------------------------------

def _strip(a, b, w, z, tex, tile=4.0) -> Quad:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    pts = [(a[0] - nx, a[1] - ny, z), (b[0] - nx, b[1] - ny, z), (b[0] + nx, b[1] + ny, z), (a[0] + nx, a[1] + ny, z)]
    return Quad(pts, [(p[0] / tile, p[1] / tile) for p in pts], tex, (0, 0, 1), group="marking")


def _resample(points: List[Tuple[float, float, float]], step: float):
    """Yield (pos, dir, width, s) every ``step`` along a polyline."""
    s_acc = 0.0
    for (x0, y0, w0), (x1, y1, w1) in zip(points, points[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            continue
        d = ((x1 - x0) / L, (y1 - y0) / L)
        t = 0.0
        while t < L:
            f = t / L
            yield (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f), d, w0 + (w1 - w0) * f, s_acc + t
            t += step
        s_acc += L


def road_markings(g: Grid, roads: dict) -> Tuple[List[Quad], List[dict]]:
    quads: List[Quad] = []
    crossings: List[dict] = []
    nodes = {n["id"]: n for n in roads["nodes"]}
    junction_r = {}
    for e in roads["edges"]:
        for nid in (e["a"], e["b"]):
            junction_r[nid] = max(junction_r.get(nid, 0.0), e["width_median"] / 2 + 3.0)

    def is_road(x, y):
        return g.kind_at(x, y) == K_ROAD

    for e in roads["edges"]:
        if e.get("parking_fraction", 0) > 0.3 or e["length"] < 16:
            continue
        w = e["width_median"]
        if w < 13 or w > 48:
            continue
        pts = [tuple(p) for p in e["points"]]
        a, b = nodes[e["a"]], nodes[e["b"]]
        ra = junction_r.get(e["a"], 0) if a["degree"] >= 3 else 6.0
        rb = junction_r.get(e["b"], 0) if b["degree"] >= 3 else 6.0
        L = e["length"]
        wide = w >= 27
        step = 1.0
        dash, period = 4.0, 9.0
        for pos, d, wl, s in _resample(pts, step):
            if s < ra + 2 or s > L - rb - 2:
                continue
            nx, ny = -d[1], d[0]
            if wide:
                for off in (-0.35, 0.35):
                    p = (pos[0] + nx * off, pos[1] + ny * off)
                    q = (p[0] + d[0] * step, p[1] + d[1] * step)
                    if is_road(*p) and is_road(*q):
                        quads.append(_strip(p, q, 0.3, 0.02, "paint_yellow01"))
            else:
                if (s % period) < dash:
                    q = (pos[0] + d[0] * step, pos[1] + d[1] * step)
                    if is_road(*pos) and is_road(*q):
                        quads.append(_strip(pos, q, 0.32, 0.02, "paint_cream01"))
    # zebra crossings on junction approaches
    for n in roads["nodes"]:
        if n["degree"] < 3:
            continue
        for e in roads["edges"]:
            if n["id"] not in (e["a"], e["b"]) or e.get("parking_fraction", 0) > 0.3:
                continue
            w = e["width_median"]
            if w < 12 or w > 44:
                continue
            pts = [tuple(p) for p in e["points"]]
            if e["b"] == n["id"]:
                pts = pts[::-1]
            r = junction_r[n["id"]]
            # walk r + 2.5 from the node along the edge
            sel = None
            for pos, d, wl, s in _resample(pts, 0.5):
                if s >= r + 2.5:
                    sel = (pos, d, wl)
                    break
            if sel is None:
                continue
            (px, py), d, wl = sel
            nx, ny = -d[1], d[0]
            half = wl / 2 - 0.9
            if not (is_road(px, py) and is_road(px + nx * half * 0.8, py + ny * half * 0.8)
                    and is_road(px - nx * half * 0.8, py - ny * half * 0.8)):
                continue
            k = -half
            while k <= half:
                c = (px + nx * k, py + ny * k)
                if is_road(*c):
                    a = (c[0] - d[0] * 2.2, c[1] - d[1] * 2.2)
                    b = (c[0] + d[0] * 2.2, c[1] + d[1] * 2.2)
                    quads.append(_strip(a, b, 0.75, 0.025, "paint_cream01"))
                k += 1.5
            crossings.append({"x": px, "y": py, "dir": d, "width": wl, "node": n["id"]})
    return quads, crossings


# --------------------------------------------------------------------------
# parking lots
# --------------------------------------------------------------------------

def parking_layout(g: Grid, seed: int) -> Tuple[List[Quad], List[dict]]:
    """Painted bays in every parking component: rows of 5.5 x 11 stalls with
    14-unit aisles along the component's long axis.  Returns line quads and
    stalls [{x, y, h}] (h = car heading) for the dresser."""
    quads: List[Quad] = []
    stalls: List[dict] = []
    lab, n = ndimage.label(g.kind == K_PARKING)
    SW, SD, AISLE = 5.5, 11.0, 13.0
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(ys) < 40:
            continue
        X0, X1 = g.x0 + xs.min() * G, g.x0 + (xs.max() + 1) * G
        Y0, Y1 = g.y0 + ys.min() * G, g.y0 + (ys.max() + 1) * G
        horiz = (X1 - X0) >= (Y1 - Y0)       # rows run along x
        span_a = (X0, X1) if horiz else (Y0, Y1)
        span_b = (Y0, Y1) if horiz else (X0, X1)
        # bands across b: [stall SD][aisle][stall SD] [stall SD][aisle][stall SD] ...
        b = span_b[0] + 1.0
        rows = []
        flip = False
        while b + SD <= span_b[1] - 1.0:
            rows.append((b, b + SD, flip))
            if not flip:
                b += SD + AISLE
            else:
                b += SD + 1.0
            flip = not flip
        for (b0, b1, fl) in rows:
            a = span_a[0] + 1.0
            while a + SW <= span_a[1] - 1.0:
                if horiz:
                    cx, cy = a + SW / 2, (b0 + b1) / 2
                    corners = [(a + 0.3, b0 + 0.3), (a + SW - 0.3, b1 - 0.3)]
                else:
                    cx, cy = (b0 + b1) / 2, a + SW / 2
                    corners = [(b0 + 0.3, a + 0.3), (b1 - 0.3, a + SW - 0.3)]
                ok = all(g.kind_at(px, py) == K_PARKING for px in (corners[0][0], corners[1][0]) for py in (corners[0][1], corners[1][1]))
                if ok:
                    # nose toward the aisle
                    if horiz:
                        h = 0.0 if not fl else 180.0
                    else:
                        h = 270.0 if not fl else 90.0
                    stalls.append({"x": cx, "y": cy, "h": h, "lot": i})
                    # divider line on the stall's 'a0' side + end line
                    if horiz:
                        quads.append(_strip((a, b0), (a, b1), 0.22, 0.02, "paint_cream01"))
                        quads.append(_strip((a + SW, b0), (a + SW, b1), 0.22, 0.02, "paint_cream01"))
                    else:
                        quads.append(_strip((b0, a), (b1, a), 0.22, 0.02, "paint_cream01"))
                        quads.append(_strip((b0, a + SW), (b1, a + SW), 0.22, 0.02, "paint_cream01"))
                a += SW
    return quads, stalls
