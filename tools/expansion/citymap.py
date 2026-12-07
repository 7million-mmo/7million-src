"""City-map blueprints: turn the in-game city map images into machine-readable
hub blueprints (terrain classes, building footprints, road graph, doors).

Phase 1 of "make the 3D world conform to the city map".  See
``docs/expansion/05_citymap_blueprints.md`` for method, schema and caveats.

Sources (all shipped client data, nothing invented):

* ``data/config/dialogs/cityMap.inc``      12 hubs: world bounds, layouts.
* ``data/textures/gui/CityMap/<H>_Explored.png`` / ``_Unknown.png`` (994x700).
  ``Unknown`` is the whole map converted to grey and dimmed (U = 0.245 *
  mean(RGB)); ``Explored`` blends the full-colour map back in over the hub's
  own area with a soft feather.  ``alpha = (mean(E) - U) / (U/0.245 - U)``
  is therefore the ownership weight and ``F = (E - (1-a) U) / a`` recovers the
  full-colour pixel inside the feather.
* ``data/config/dialogs/hubs/<H>Explored_Layout.ini``  door icons.

Coordinate conventions (verified, see doc):

* Hub image pixel space: origin = top-left corner of the image, +x right,
  +y DOWN, continuous coordinates (pixel *i* covers [i, i+1), centre i+0.5).
  ``world_x = left + px * (right-left)/994``,
  ``world_y = top  - py * (top-bottom)/700``   (exactly what
  ``CityMapDialog.__mapOffset`` does for the player arrow).
* Door ``pos: Vec(px, 0, py)`` is the *centre* of a 10x10 icon
  (``portalOnMap.bam`` bounds are -5..5) in that same pixel space.
* World is Z-up, x east, y north; 1 unit ~ 0.45 m; chunks are 80x80 units.

CLI::

    python3 tools/expansion/citymap.py build [hub ...]      # blueprints + previews
    python3 tools/expansion/citymap.py overview              # city composite + summary
    python3 tools/expansion/citymap.py list
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sm_common import (CONFIG_DIR, DATA_DIR, REPO_ROOT, SCENES_INI,  # noqa: E402
                       SCENES_META_DIR, TEXTS_DIR, WORLD_SIZE, encode_coords,
                       read_config)

SCHEMA_VERSION = 1
CITYMAP_INC = CONFIG_DIR / "dialogs" / "cityMap.inc"
CITYMAP_LAYOUT = CONFIG_DIR / "dialogs" / "cityMap_Layout.ini"
MAP_DIR = DATA_DIR / "textures" / "gui" / "CityMap"
OUT_DIR = DATA_DIR / "expansion" / "citymap"
PREVIEW_DIR = Path("/private/tmp/claude-501/s/215481781854/scratchpad/after")
IMG_W, IMG_H = 994, 700
ICON_SIZE_PX = 10                     # portalOnMap / portalToPubOnMap bounds -5..5
UNKNOWN_DIM = 0.245                   # U = UNKNOWN_DIM * mean(E_full)

# --------------------------------------------------------------------------
# terrain classes (fixed ids + palette; the palette PNG is the storage format)
# --------------------------------------------------------------------------

CLASSES: List[Tuple[str, Tuple[int, int, int], str]] = [
    ("outside",       (0, 0, 0),       "not owned by this hub (neighbour / off-map)"),
    ("void",          (40, 0, 40),     "owned but black fog: beyond the world edge, no geometry"),
    ("road",          (90, 90, 96),    "asphalt carriageway (markings folded in)"),
    ("sidewalk",      (190, 186, 170), "paved pedestrian strip / kerb next to roads"),
    ("plaza",         (226, 196, 140), "larger paved pedestrian area, courtyard, tiled square"),
    ("parking",       (130, 130, 160), "parking lot / paved yard (grey, striped)"),
    ("building",      (200, 40, 40),   "roof = building footprint (see buildings[] for roof colour)"),
    ("grass",         (90, 200, 60),   "lawn / park grass"),
    ("trees",         (20, 110, 30),   "dense vegetation, tree canopy, hedges, jungle"),
    ("sand",          (230, 170, 90),  "desert sand / dirt"),
    ("rock",          (140, 80, 50),   "rock, cliff, rough desert scrub"),
    ("water",         (20, 50, 160),   "deep water (river, sea, canal)"),
    ("shallow_water", (60, 170, 200),  "shallow / coastal water"),
    ("beach",         (250, 230, 160), "beach sand next to water"),
    ("pool",          (0, 230, 255),   "swimming pool / fountain basin"),
    ("sports",        (240, 120, 200), "sports field / track / court"),
    ("bridge",        (255, 255, 0),   "bridge / pier / boardwalk over water"),
    ("unknown",       (255, 0, 255),   "unclassified"),
    ("rail",          (255, 90, 0),    "elevated rail / viaduct (long straight dark strip)"),
]
CLASS_ID = {n: i for i, (n, _, _) in enumerate(CLASSES)}
PALETTE = np.array([c for _, c, _ in CLASSES], np.uint8)
C = CLASS_ID

PAVED = (C["road"], C["sidewalk"], C["plaza"], C["parking"])


# --------------------------------------------------------------------------
# hub table
# --------------------------------------------------------------------------

def _vec(s: str) -> Tuple[float, float, float]:
    v = [float(t) for t in re.findall(r"-?\d+(?:\.\d+)?", s)]
    return v[0], v[1], v[2]


def _scenes_by_name() -> Dict[str, int]:
    out = {}
    for sect in read_config(SCENES_INI).values():
        for k, v in sect.items():
            m = re.search(r"data/scenes/([^'\"]+)\.ini", v)
            if m and k.isdigit():
                out[m.group(1)] = int(k)
    return out


_TEXT_CACHE: Dict[str, Dict[str, Tuple[str, str]]] = {}


def texts(topic: str) -> Dict[str, Tuple[str, str]]:
    """id -> (key, text) for data/texts/eng_<topic>.csv."""
    if topic not in _TEXT_CACHE:
        rows: Dict[str, Tuple[str, str]] = {}
        p = TEXTS_DIR / f"eng_{topic}.csv"
        with p.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                parts = line.rstrip("\r\n").split(";", 2)
                if len(parts) == 3:
                    rows[parts[0]] = (parts[1], parts[2])
        _TEXT_CACHE[topic] = rows
    return _TEXT_CACHE[topic]


def hub_display_name(key: str) -> str:
    for p in sorted(TEXTS_DIR.glob("eng_*.csv")):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split(";", 2)
            if len(parts) == 3 and parts[1] == key:
                return parts[2]
    return key


@dataclass
class Box:
    """Axis-aligned world rectangle mapped onto an image of w x h pixels."""
    left: float
    top: float
    right: float
    bottom: float
    w: int = IMG_W
    h: int = IMG_H

    @property
    def sx(self) -> float:          # world units per pixel, x
        return (self.right - self.left) / self.w

    @property
    def sy(self) -> float:          # world units per pixel, y (positive)
        return (self.top - self.bottom) / self.h

    def px_to_world(self, px, py):
        """Continuous pixel coords (origin top-left corner, y down) -> world x,y."""
        return self.left + np.asarray(px) * self.sx, self.top - np.asarray(py) * self.sy

    def world_to_px(self, x, y):
        return (np.asarray(x) - self.left) / self.sx, (self.top - np.asarray(y)) / self.sy


@dataclass
class Hub:
    key: str                  # cityMap section, e.g. hubTheSprawlAndTheStrip
    scene: str                # scene name, e.g. Lawford
    sector_id: Optional[int]
    hub_name_key: str
    display_name: str
    box: Box
    explored_png: Path
    unknown_png: Path
    explored_layout: Path
    unknown_layout: Path
    overview_rects: List[Tuple[int, int, int, int]] = field(default_factory=list)

    def to_json(self) -> dict:
        b = self.box
        return {
            "key": self.key, "scene": self.scene, "sector_id": self.sector_id,
            "hub_name_key": self.hub_name_key, "display_name": self.display_name,
            "world_bounds": {"left": b.left, "top": b.top, "right": b.right, "bottom": b.bottom},
            "image_size": [b.w, b.h],
            "units_per_px": [round(b.sx, 6), round(b.sy, 6)],
            "explored_png": _rel(self.explored_png), "unknown_png": _rel(self.unknown_png),
            "explored_layout": _rel(self.explored_layout),
            "overview_click_rects_px": self.overview_rects,
        }


def _rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def overview_box() -> Box:
    cfg = read_config(CITYMAP_INC)["Configuration"]
    tl, br = _vec(cfg["topLeft"]), _vec(cfg["bottomRight"])
    return Box(tl[0], tl[2], br[0], br[2])


def _overview_rects() -> Dict[str, List[Tuple[int, int, int, int]]]:
    """hub key -> [(x, y, w, h)] click rects in overview.png pixel space (y down)."""
    out: Dict[str, List[Tuple[int, int, int, int]]] = {}
    for line in CITYMAP_LAYOUT.read_text(encoding="latin-1").splitlines():
        m = re.search(r"pos: Vec\((\d+),\s*0,\s*(\d+)\),\s*frameSize: \(0,(\d+),(\d+),0\), extraArg: (\w+)", line)
        if m:
            x, y, w, h, k = m.groups()
            out.setdefault(k, []).append((int(x), int(y), int(w), int(h)))
    return out


_HUBS: Optional[List[Hub]] = None


def load_hubs() -> List[Hub]:
    global _HUBS
    if _HUBS is not None:
        return _HUBS
    cfg = read_config(CITYMAP_INC)
    scenes = _scenes_by_name()
    rects = _overview_rects()
    hubs = []
    for key, sect in cfg.items():
        if key == "Configuration":
            continue
        layout = REPO_ROOT / sect["exploredLayout"]
        geom = re.search(r'name: mapFrame, geom: "([^"]+)\.ini"', layout.read_text(encoding="latin-1")).group(1)
        stem = Path(geom).name                                # e.g. Lawford_Explored
        scene = stem[: -len("_Explored")]
        tl, br = _vec(sect["topLeft"]), _vec(sect["bottomRight"])
        hubs.append(Hub(
            key=key, scene=scene, sector_id=scenes.get(scene), hub_name_key=sect["hubName"],
            display_name=hub_display_name(sect["hubName"]),
            box=Box(tl[0], tl[2], br[0], br[2]),
            explored_png=MAP_DIR / f"{scene}_Explored.png", unknown_png=MAP_DIR / f"{scene}_Unknown.png",
            explored_layout=layout, unknown_layout=REPO_ROOT / sect["unknownLayout"],
            overview_rects=rects.get(key, []),
        ))
    hubs.sort(key=lambda h: int(cfg[h.key].get("messageIndex", 99)))
    _HUBS = hubs
    return hubs


def get_hub(name: str) -> Hub:
    for h in load_hubs():
        if name in (h.key, h.scene, str(h.sector_id)):
            return h
    raise KeyError(name)


# --------------------------------------------------------------------------
# image analysis
# --------------------------------------------------------------------------

def load_rgb(p: Path) -> np.ndarray:
    return np.asarray(Image.open(p).convert("RGB")).astype(np.float32)


def ownership(hub: Hub) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (alpha, owned_mask, full_colour_rgb) for the hub image."""
    E = load_rgb(hub.explored_png)
    U = load_rgb(hub.unknown_png)[..., 0]
    mE = E.mean(2)
    num = ndi.uniform_filter(mE - U, 7)
    den = ndi.uniform_filter(U * (1.0 / UNKNOWN_DIM - 1.0), 7)
    alpha = np.clip(num / np.maximum(den, 1e-3), 0, 1)
    # where the map is (near) black in both images alpha is undefined: inherit
    # it from the nearest defined pixel, so fogged edges of the hub stay owned
    undefined = den < 2.0
    if undefined.any() and (~undefined).any():
        dd, (iy, ix) = ndi.distance_transform_edt(undefined, return_indices=True)
        alpha = np.where(dd <= 12, alpha[iy, ix], 0.0)
    # pixels that differ at all are certainly owned (catches dark owned pixels)
    diff = np.abs(E - U[..., None]).sum(2) > 6
    core = (alpha > 0.5) | (diff & (alpha > 0.3))
    core = ndi.binary_opening(core, iterations=1)
    # enclosed black fog holes are part of the hub (rendered as 'void')
    owned = ndi.binary_fill_holes(core)
    lab, n = ndi.label(owned)
    if n > 1:
        sizes = ndi.sum(owned, lab, range(1, n + 1))
        keep = np.zeros(n + 1, bool)
        keep[1:] = sizes >= max(200, 0.002 * sizes.max())
        owned = keep[lab]
    a = np.maximum(alpha, 0.35)[..., None]
    F = np.clip((E - (1 - a) * U[..., None]) / a, 0, 255)
    F[alpha < 0.05] = E[alpha < 0.05]
    return alpha, owned, F


def features(F: np.ndarray) -> Dict[str, np.ndarray]:
    med = np.stack([ndi.median_filter(F[..., i], size=3) for i in range(3)], -1)
    L = F.mean(2)
    m5 = ndi.uniform_filter(L, 5)
    std5 = np.sqrt(np.maximum(ndi.uniform_filter(L * L, 5) - m5 * m5, 0))
    m3 = ndi.uniform_filter(L, 3)
    std3 = np.sqrt(np.maximum(ndi.uniform_filter(L * L, 3) - m3 * m3, 0))
    R, G, B = med[..., 0], med[..., 1], med[..., 2]
    Lm = med.mean(2)
    return {"F": F, "med": med, "R": R, "G": G, "B": B, "L": Lm, "Lraw": L,
            "chroma": med.max(2) - med.min(2), "std5": std5, "std3": std3}


def defog(F: np.ndarray, owned: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Detect the black world-edge fog and brighten its soft halo.

    Returns (F_normalised, void_mask).  The fog is a smooth multiplicative
    darkening; the local upper envelope of luminance estimates it."""
    L = ndi.gaussian_filter(F.mean(2), 1.5)
    void = owned & (ndi.gaussian_filter(L, 2.0) < 16)
    void = ndi.binary_opening(void, iterations=2)
    env = ndi.gaussian_filter(ndi.maximum_filter(L, 21), 5)
    ref = np.median(env[owned & ~void]) if (owned & ~void).any() else 120.0
    gain = np.clip(ref / np.maximum(env, 1.0), 1.0, 4.0)
    gain[env >= 0.75 * ref] = 1.0
    # only the fog halo (a band around the void) is darkened; elsewhere a dark
    # envelope just means a large dark roof / pond, which must stay dark.
    if void.any():
        dv = ndi.distance_transform_edt(~void)
        gain = np.where(dv < 30, gain, 1.0)
    else:
        gain[:] = 1.0
    return np.clip(F * gain[..., None], 0, 255), void


def classify_pixels(f: Dict[str, np.ndarray], owned: np.ndarray) -> np.ndarray:
    """First-pass per-pixel classification (no spatial reasoning)."""
    R, G, B, L, ch, s5, s3 = f["R"], f["G"], f["B"], f["L"], f["chroma"], f["std5"], f["std3"]
    cls = np.full(L.shape, C["unknown"], np.uint8)
    rb, gr, gb, br = R - B, G - R, G - B, B - R
    neutral = (ch < 22) | ((L < 60) & (ch < 14))
    # order: later assignments win
    cls[neutral & (L >= 60)] = C["road"]
    cls[neutral & (L >= 125)] = C["sidewalk"]
    cls[neutral & (L < 60)] = C["building"]
    beige = (rb >= 14) & (R - G < 45) & ~neutral
    cls[beige & (L >= 70)] = C["plaza"]
    warm = (rb > 45) & (R - G > 22)
    cls[warm & (s5 < 6) & (L > 85)] = C["sand"]
    cls[warm & ((s5 >= 6) | (L <= 85))] = C["rock"]
    terracotta = (R - G > 62) & (G - B < 45) & (L > 85) & (s3 < 6)
    cls[terracotta] = C["building"]
    brown_roof = (rb >= 17) & (rb <= 40) & (G - B >= 5) & (R - G <= 22) & (L >= 40) & (L < 85) & (s3 < 3.0)
    cls[brown_roof] = C["building"]
    veg = (gr > 2) & (gb > 8) & (br < 12)
    cls[veg & ((L < 58) | (s5 > 16))] = C["trees"]
    cls[veg & (L >= 58) & (s5 <= 16)] = C["grass"]
    cls[veg & (L >= 45) & (s5 <= 6) & (gb > 25)] = C["grass"]
    scrub = (rb > 12) & (R - G < 16) & (gb > 6) & (L < 75) & (s5 > 4)
    canopy = (L < 45) & (R >= G) & (G >= B) & (rb >= 8) & (rb < 35) & (s5 > 2.5)
    cls[scrub | canopy] = C["trees"]
    water = (br > 15) & (B >= G - 12)
    cls[water] = C["water"]
    cls[water & (gr > 25) & (L > 85)] = C["shallow_water"]
    cls[(B > 170) & (G > 150) & (R < 150) & (br > 40)] = C["pool"]
    cls[~owned] = C["outside"]
    return cls


def render_classes(cls: np.ndarray) -> Image.Image:
    return Image.fromarray(PALETTE[cls])


# --------------------------------------------------------------------------
# spatial cleanup
# --------------------------------------------------------------------------

def _disk(r: int) -> np.ndarray:
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return (x * x + y * y) <= r * r + 0.5


def _fill_from_neighbours(cls: np.ndarray, holes: np.ndarray) -> np.ndarray:
    """Replace ``holes`` pixels by the class of the nearest non-hole pixel."""
    if not holes.any():
        return cls
    _, (iy, ix) = ndi.distance_transform_edt(holes, return_indices=True)
    out = cls.copy()
    out[holes] = cls[iy[holes], ix[holes]]
    return out


def _mode_filter(cls: np.ndarray, classes: Sequence[int], size: int, where: np.ndarray) -> np.ndarray:
    """Majority vote among ``classes`` in a size x size window, applied at ``where``."""
    best = np.zeros(cls.shape, np.float32)
    arg = cls.copy()
    for c in classes:
        cnt = ndi.uniform_filter((cls == c).astype(np.float32), size)
        upd = cnt > best
        best[upd] = cnt[upd]
        arg[upd] = c
    out = cls.copy()
    out[where] = arg[where]
    return out


def _remove_small(mask: np.ndarray, min_px: int, structure=None) -> np.ndarray:
    lab, n = ndi.label(mask, structure=structure)
    if n == 0:
        return mask
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool)
    keep[1:] = sizes >= min_px
    return keep[lab]


def _fill_small_holes(mask: np.ndarray, max_px: int) -> np.ndarray:
    holes = ndi.binary_fill_holes(mask) & ~mask
    small = holes & ~_remove_small(holes, max_px + 1)
    return mask | small


def _directional_reach(mask: np.ndarray, dist: int) -> Dict[str, np.ndarray]:
    """For each pixel: is there a ``mask`` pixel within ``dist`` px to the N/S/E/W?"""
    out = {}
    for name, (dy, dx) in {"n": (-1, 0), "s": (1, 0), "w": (0, -1), "e": (0, 1)}.items():
        acc = np.zeros_like(mask)
        H, W = mask.shape
        for k in range(1, dist + 1):
            sy, sx = dy * k, dx * k           # look k px towards (dy, dx), no wrap-around
            acc[max(-sy, 0):H - max(sy, 0), max(-sx, 0):W - max(sx, 0)] |= \
                mask[max(sy, 0):H - max(-sy, 0), max(sx, 0):W - max(-sx, 0)]
        out[name] = acc
    return out


@dataclass
class HubTuning:
    """Per-hub knobs (defaults work for most hubs)."""
    min_building_px: int = 14          # ~45 world units^2 at 1.8 u/px
    pool_max_px: int = 450
    beach_reach_px: int = 14
    sidewalk_max_halfwidth_px: float = 3.5
    plaza_is_sidewalk_near_road_px: int = 4
    min_road_halfwidth_px: float = 3.0
    parking_min_radius_u: float = 16.0
    rail_min_len_px: int = 120
    rail_max_width_px: int = 15
    tile_roof_max_px: int = 5000
    tile_roof_min_urban_ring: float = 0.45
    courtyard_max_px: int = 500
    roof_edge_grad: float = 60.0
    roof_min_px: int = 12
    roof_max_px: int = 6000
    roof_min_rect: float = 0.72
    roof_max_aspect: float = 5.0
    roof_max_std: float = 4.5
    roof_max_paved_ring: float = 0.45


TUNING: Dict[str, HubTuning] = {}


def _roof_regions(cls: np.ndarray, f: Dict[str, np.ndarray], owned: np.ndarray, tune: "HubTuning") -> np.ndarray:
    """Promote smooth, compact grey/white/beige regions to ``building``.

    Mid-grey roofs have the same colour as asphalt and white roofs the same
    colour as kerbs, so colour alone cannot separate them.  A region is a roof
    when it is smooth inside, compact (rectangular-ish, not elongated) and its
    surrounding ring is *not* mostly pavement (roads are bordered by
    sidewalks/markings; roofs by a coloured rim, lawn, sand or other roofs)."""
    L = f["Lraw"]
    gx = ndi.sobel(L, 1)
    gy = ndi.sobel(L, 0)
    grad = np.hypot(gx, gy)
    edge = grad > tune.roof_edge_grad
    out = cls.copy()
    paved_like = np.isin(cls, (C["road"], C["sidewalk"], C["plaza"]))
    for src in (C["road"], C["sidewalk"], C["plaza"]):
        m = (cls == src) & owned
        if src == C["road"]:          # grey roofs touch asphalt: cut along edges
            m = ndi.binary_opening(m & ~edge, iterations=1)
        lab, n = ndi.label(m)
        if not n:
            continue
        for i, sl in enumerate(ndi.find_objects(lab), 1):
            area = int((lab[sl] == i).sum())
            if area < tune.roof_min_px or area > tune.roof_max_px:
                continue
            pad = tuple(slice(max(s_.start - 4, 0), s_.stop + 4) for s_ in sl)
            comp = lab[pad] == i
            ys, xs = np.nonzero(comp)
            pts = np.stack([xs, ys], 1).astype(float)
            cx, cy, w, h, ang = min_area_rect(np.vstack([pts, pts + [1, 0], pts + [0, 1], pts + [1, 1]]))
            rectness = area / max(w * h, 1)
            aspect = w / max(h, 1)
            if aspect > tune.roof_max_aspect or h < 2.5:
                continue
            ring = ndi.binary_dilation(comp, iterations=3) & ~ndi.binary_dilation(comp, iterations=1)
            ring &= owned[pad]
            if ring.sum() == 0:
                continue
            paved_frac = np.isin(cls[pad][ring], (C["road"], C["sidewalk"], C["plaza"])).mean()
            Lc = f["L"][pad][comp]
            wstd = float(Lc.std())
            s3 = float(np.median(f["std3"][pad][comp]))
            rule = None
            water_frac = np.isin(cls[pad][ring], (C["water"], C["shallow_water"], C["pool"])).mean()
            if water_frac > 0.25:
                continue            # quay posts, boats, pier furniture
            if area < 120 and Lc.mean() >= 140 and rectness >= 0.78 and paved_frac <= 0.35:
                rule = "A"          # small bright roof: trailer / kiosk / white house
            elif s3 <= tune.roof_max_std and rectness >= tune.roof_min_rect and paved_frac <= tune.roof_max_paved_ring:
                rule = "B"
            elif wstd <= 3.0 and rectness >= 0.88 and paved_frac <= 0.75:
                rule = "C"          # perfectly flat rectangle, even beside parking
            elif area >= 300 and s3 <= 3.0 and rectness >= 0.5 and paved_frac <= 0.4:
                rule = "D"          # smooth complex roof
            if rule is None:
                continue
            grown = ndi.binary_dilation(comp, iterations=1) & paved_like[pad] & (cls[pad] == src)
            out[pad][comp | grown] = C["building"]
    return out


def classify(hub: Hub) -> Dict[str, np.ndarray]:
    """Full classification with spatial cleanup.

    Returns dict(classes, owned, alpha, F (defogged rgb), void, features)."""
    tune = TUNING.get(hub.scene, HubTuning())
    alpha, owned, F0 = ownership(hub)
    F, void = defog(F0, owned)
    f = features(F)
    cls = classify_pixels(f, owned)
    R, G, B, L, s5, s3 = f["R"], f["G"], f["B"], f["L"], f["std5"], f["std3"]

    # --- void: fog core plus the dark rim around it
    near_void = ndi.binary_dilation(void, _disk(6)) & (ndi.gaussian_filter(f["Lraw"], 1) < 50)
    void = (void | near_void) & owned

    # --- ponds: very smooth, dark, slightly blue regions mostly surrounded by vegetation
    pondish = owned & (B - R >= 3) & (L < 75) & (s5 < 3.5) & (f["chroma"] < 30)
    pondish = ndi.binary_opening(pondish, iterations=1)
    lab, n = ndi.label(pondish)
    if n:
        ring_src = (cls == C["grass"]) | (cls == C["trees"]) | (cls == C["water"])
        for i, sl in enumerate(ndi.find_objects(lab), 1):
            comp = lab[sl] == i
            if comp.sum() < 25:
                continue
            pad = tuple(slice(max(s.start - 8, 0), s.stop + 8) for s in sl)
            compp = lab[pad] == i
            ring = ndi.binary_dilation(compp, iterations=6) & ~ndi.binary_dilation(compp, iterations=2)
            informative = ring & (cls[pad] != C["building"]) & (cls[pad] != C["unknown"])
            if informative.sum() > 0.3 * ring.sum() and ring_src[pad][informative].mean() > 0.6:
                grown = ndi.binary_dilation(compp, iterations=2) & (cls[pad] == C["building"])
                cls[pad][compp | grown] = C["water"]

    # --- water family: smooth deep/shallow split, pools
    wat = np.isin(cls, (C["water"], C["shallow_water"], C["pool"]))
    wat = ndi.binary_closing(wat, iterations=1) & owned & ~np.isin(cls, (C["building"],))
    wat = _remove_small(wat, 6)
    gr_s = ndi.gaussian_filter(np.where(wat, G - R, 0), 3) / np.maximum(ndi.gaussian_filter(wat.astype(float), 3), 1e-3)
    L_s = ndi.gaussian_filter(np.where(wat, L, 0), 3) / np.maximum(ndi.gaussian_filter(wat.astype(float), 3), 1e-3)
    gb_s = ndi.gaussian_filter(np.where(wat, G - B, 0), 3) / np.maximum(ndi.gaussian_filter(wat.astype(float), 3), 1e-3)
    shallow = wat & (gr_s > 22) & (L_s > 80) & (gb_s > -45)
    cls[wat] = C["water"]
    cls[shallow] = C["shallow_water"]
    lab, n = ndi.label(wat)
    if n:
        sizes = ndi.sum(wat, lab, range(1, n + 1))
        bright = ndi.mean(((B > 150) & (G > 130)).astype(float), lab, range(1, n + 1))
        edge_ids = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        for i in range(1, n + 1):
            if i in edge_ids:
                continue
            if bright[i - 1] > 0.5 or (sizes[i - 1] <= tune.pool_max_px and bright[i - 1] > 0.2):
                cls[lab == i] = C["pool"]

    # --- grey / white / beige roofs: smooth compact regions not embedded in pavement
    cls = _roof_regions(cls, f, owned & ~void, tune)

    # --- textured terracotta tile roofs look exactly like desert rock per pixel;
    #     in town (ring mostly pavement / other roofs) they are roofs
    rock = cls == C["rock"]
    lab, n = ndi.label(rock)
    if n:
        urban = np.isin(cls, PAVED + (C["building"],))
        rg = R - G
        for i, sl in enumerate(ndi.find_objects(lab), 1):
            pad = tuple(slice(max(s_.start - 3, 0), s_.stop + 3) for s_ in sl)
            comp = lab[pad] == i
            a = comp.sum()
            if a < 10 or a > tune.tile_roof_max_px:
                continue
            ring = ndi.binary_dilation(comp, iterations=2) & ~comp & (cls[pad] != C["unknown"])
            if ring.sum() < 4:
                continue
            if urban[pad][ring].mean() >= tune.tile_roof_min_urban_ring and rg[pad][comp].mean() >= 45:
                cls[pad][comp] = C["building"]

    # --- buildings: compact smooth roof regions
    bld = (cls == C["building"]) & owned & ~void
    bld = ndi.binary_opening(bld, structure=np.ones((3, 3), bool))
    bld = _fill_small_holes(bld, tune.courtyard_max_px)
    bld = _remove_small(bld, tune.min_building_px)
    # thin dark lines (kerbs, shadows, rails) are not buildings: need a 3x3 core
    core = ndi.binary_erosion(bld, structure=np.ones((3, 3), bool))
    lab, n = ndi.label(bld)
    if n:
        has_core = ndi.maximum(core, lab, range(1, n + 1)).astype(bool)
        keep = np.zeros(n + 1, bool)
        keep[1:] = has_core
        bld = keep[lab]
    # elevated rail: long, straight, narrow dark strips (axis aligned)
    rail = np.zeros_like(bld)
    for line in (np.ones((tune.rail_min_len_px, 1), bool), np.ones((1, tune.rail_min_len_px), bool)):
        runs = ndi.binary_opening(bld, structure=line)
        across = np.ones((1, tune.rail_max_width_px + 1), bool) if line.shape[1] == 1 else np.ones((tune.rail_max_width_px + 1, 1), bool)
        too_wide = ndi.binary_opening(runs, structure=across)
        cand = runs & ~ndi.binary_dilation(too_wide, structure=across)
        cand = ndi.binary_opening(cand, structure=line)
        rail |= cand
    if rail.any():
        rail = ndi.binary_dilation(rail, iterations=1) & bld
        cls[rail] = C["rail"]
        bld &= ~rail
        bld = _remove_small(bld, tune.min_building_px)

    # teal / turquoise roofs were taken for pools or shallow water: a "water"
    # blob embedded in town (ring = roofs / pavement) with G >= B is a roof
    wat_like = np.isin(cls, (C["pool"], C["shallow_water"], C["water"]))
    lab, n = ndi.label(wat_like)
    if n:
        urb = np.isin(cls, PAVED) | bld
        for i, sl in enumerate(ndi.find_objects(lab), 1):
            pad = tuple(slice(max(s_.start - 3, 0), s_.stop + 3) for s_ in sl)
            comp = lab[pad] == i
            if comp.sum() > 3000 or comp.sum() < 6:
                continue
            ring = ndi.binary_dilation(comp, iterations=2) & ~comp
            if not ring.sum():
                continue
            g_b = (G - B)[pad][comp].mean()
            big_water = (lab[pad] != i) & wat_like[pad] & ring
            if big_water.mean() > 0.3:
                continue
            if g_b >= 4 or (urb[pad][ring].mean() >= 0.6 and g_b >= -8 and bld[pad][ring].mean() >= 0.2):
                bld[pad] |= comp
                cls[pad][comp] = C["building"]

    # dark pond fragments (connectors between pond basins) next to water
    water_any0 = np.isin(cls, (C["water"], C["shallow_water"]))
    lab, n = ndi.label(bld)
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        pad = tuple(slice(max(s_.start - 3, 0), s_.stop + 3) for s_ in sl)
        comp = lab[pad] == i
        if comp.sum() > 400:
            continue
        ring = ndi.binary_dilation(comp, iterations=2) & ~comp
        if not ring.sum():
            continue
        wf = water_any0[pad][ring].mean()
        ys_, xs_ = np.nonzero(comp)
        pts_ = np.stack([xs_, ys_], 1).astype(float)
        _, _, w_, h_, _ = min_area_rect(np.vstack([pts_, pts_ + [1, 1]]))
        rectness_ = comp.sum() / max(w_ * h_, 1)
        bluish = (B - R)[pad][comp].mean() >= 1.5
        natural_ring = np.isin(cls[pad][ring], (C["trees"], C["grass"], C["water"], C["shallow_water"])).mean()
        pondlike = (B - R)[pad][comp].mean() >= 3 and L[pad][comp].mean() < 62 and comp.sum() < 300 and natural_ring > 0.8
        if (wf > 0.3 and bluish) or (wf > 0.12 and rectness_ < 0.5 and bluish) or pondlike:
            bld[pad][comp] = False
            cls[pad][comp] = C["water"]
        elif wf > 0.5:                      # boats / pier furniture floating in water
            bld[pad][comp] = False
            cls[pad][comp] = C["bridge"]
    cls[(cls == C["building"]) & ~bld] = C["unknown"]
    cls[bld] = C["building"]

    # --- paved: lane markings / zebra inside roads -> road
    road = cls == C["road"]
    pedish = np.isin(cls, (C["sidewalk"], C["plaza"], C["unknown"]))
    closed = ndi.binary_closing(road, structure=_disk(2))
    small_ped = pedish & ~_remove_small(pedish, 30)
    cls[small_ped & closed] = C["road"]
    road = cls == C["road"]
    road = _fill_small_holes(road, 12)
    cls[road & (cls != C["building"])] = C["road"]

    # --- footpaths: grey strips too narrow for a carriageway are pedestrian
    road = cls == C["road"]
    rdt = ndi.distance_transform_edt(road)
    road_thick = ndi.maximum_filter(rdt, size=7)
    cls[road & (road_thick < tune.min_road_halfwidth_px)] = C["plaza"]

    # --- parking lots / paved yards: grey areas wider than any carriageway
    #     (a 2-lane road is ~19 units wide everywhere; a disk of radius
    #     ``parking_min_radius_u`` does not fit in a road or a junction)
    upp = 0.5 * (hub.box.sx + hub.box.sy)
    r_px = max(int(round(tune.parking_min_radius_u / upp)), 4)
    road = cls == C["road"]
    wide = ndi.binary_opening(road, structure=_disk(r_px))
    cls[wide] = C["parking"]

    # --- textured warm pockets enclosed by pavement are tiled plazas, not rock
    rock = cls == C["rock"]
    lab, n = ndi.label(rock)
    if n:
        pav = np.isin(cls, PAVED)
        for i, sl in enumerate(ndi.find_objects(lab), 1):
            pad = tuple(slice(max(s_.start - 3, 0), s_.stop + 3) for s_ in sl)
            comp = lab[pad] == i
            if comp.sum() > 6000:
                continue
            ring = ndi.binary_dilation(comp, iterations=2) & ~comp
            if ring.sum() and pav[pad][ring].mean() > 0.6:
                cls[pad][comp] = C["plaza"]

    # --- unknown / speckle cleanup for natural ground classes
    natural = (C["grass"], C["trees"], C["sand"], C["rock"])
    nat_mask = np.isin(cls, natural)
    cls = _mode_filter(cls, natural, 5, nat_mask)
    unk = (cls == C["unknown"]) & owned
    cls = _fill_from_neighbours(cls, unk | ~owned & False)

    # --- sidewalk vs plaza
    ped = np.isin(cls, (C["sidewalk"], C["plaza"]))
    dt = ndi.distance_transform_edt(ped)
    thick = ndi.maximum_filter(dt, size=7) * ped
    near_road = ndi.binary_dilation(cls == C["road"], iterations=tune.plaza_is_sidewalk_near_road_px)
    side = ped & (thick <= tune.sidewalk_max_halfwidth_px) & near_road
    cls[ped] = C["plaza"]
    cls[side] = C["sidewalk"]

    # --- beach: sand near water
    water_any = np.isin(cls, (C["water"], C["shallow_water"]))
    near_water = ndi.binary_dilation(water_any, iterations=tune.beach_reach_px)
    cls[(cls == C["sand"]) & near_water] = C["beach"]

    # --- bridges / piers: paved strip with water on both sides
    reach = _directional_reach(water_any, 14)
    paved = np.isin(cls, PAVED)
    span = (reach["n"] & reach["s"]) | (reach["e"] & reach["w"])
    bridge = paved & span
    bridge = _remove_small(bridge, 20)
    cls[bridge] = C["bridge"]

    cls[void] = C["void"]
    cls[~owned] = C["outside"]
    return {"classes": cls, "owned": owned, "alpha": alpha, "F": F, "void": void, "features": f}


# --------------------------------------------------------------------------
# polygon helpers (pixel-corner coordinates, y down)
# --------------------------------------------------------------------------

def trace_outline(mask: np.ndarray) -> List[Tuple[int, int]]:
    """Outer boundary of a (4-connected, hole-free) mask as a closed list of
    pixel-corner vertices, clockwise on screen (interior on the right, y down).
    Returns the longest loop."""
    m = np.pad(mask.astype(bool), 1)
    nxt: Dict[Tuple[int, int], List[Tuple[int, int]]] = {}

    def add(a, b):
        nxt.setdefault(a, []).append(b)

    ys, xs = np.nonzero(m & ~np.roll(m, 1, 0))          # outside above -> top edge
    for y, x in zip(ys, xs):
        add((x, y), (x + 1, y))
    ys, xs = np.nonzero(m & ~np.roll(m, -1, 0))         # outside below -> bottom edge
    for y, x in zip(ys, xs):
        add((x + 1, y + 1), (x, y + 1))
    ys, xs = np.nonzero(m & ~np.roll(m, 1, 1))          # outside left
    for y, x in zip(ys, xs):
        add((x, y + 1), (x, y))
    ys, xs = np.nonzero(m & ~np.roll(m, -1, 1))         # outside right
    for y, x in zip(ys, xs):
        add((x + 1, y), (x + 1, y + 1))

    loops = []
    while nxt:
        start = next(iter(nxt))
        loop = [start]
        cur, prev_dir = start, None
        while True:
            outs = nxt.get(cur)
            if not outs:
                break
            if len(outs) == 1 or prev_dir is None:
                b = outs.pop(0)
            else:   # pinch vertex: take the right-most turn (screen coords, y down)
                def turn(c):
                    d = (c[0] - cur[0], c[1] - cur[1])
                    return prev_dir[0] * d[1] - prev_dir[1] * d[0]
                outs.sort(key=turn, reverse=True)
                b = outs.pop(0)
            if not outs:
                del nxt[cur]
            prev_dir = (b[0] - cur[0], b[1] - cur[1])
            cur = b
            if cur == start:
                break
            loop.append(cur)
        loops.append(loop)
    best = max(loops, key=lambda lp: abs(poly_area(lp)))
    return [(x - 1, y - 1) for x, y in best]


def poly_area(pts: Sequence[Tuple[float, float]]) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return 0.5 * a


def _drop_collinear(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        cr = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
        if abs(cr) > 1e-9:
            out.append(p1)
    return out


def _rdp(pts: np.ndarray, eps: float) -> np.ndarray:
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    ab = b - a
    nrm = math.hypot(*ab)
    if nrm < 1e-9:
        d = np.hypot(*(pts - a).T)
    else:
        d = np.abs(ab[0] * (pts[:, 1] - a[1]) - ab[1] * (pts[:, 0] - a[0])) / nrm
    i = int(np.argmax(d))
    if d[i] > eps:
        left = _rdp(pts[: i + 1], eps)
        right = _rdp(pts[i:], eps)
        return np.vstack([left[:-1], right])
    return np.vstack([a, b])


def simplify_ring(pts: List[Tuple[float, float]], eps: float) -> List[Tuple[float, float]]:
    pts = _drop_collinear(list(pts))
    if len(pts) <= 4:
        return pts
    arr = np.array(pts, float)
    # split the ring at the two mutually farthest-ish vertices for stable RDP
    i0 = 0
    i1 = int(np.argmax(np.hypot(*(arr - arr[0]).T)))
    a = _rdp(np.vstack([arr[i0:i1 + 1]]), eps)
    b = _rdp(np.vstack([arr[i1:], arr[:1]]), eps)
    ring = np.vstack([a[:-1], b[:-1]])
    out = [tuple(p) for p in ring]
    out = _drop_collinear(out) if len(out) > 3 else out
    return out


def convex_hull(pts: np.ndarray) -> np.ndarray:
    P = sorted(set(map(tuple, pts)))
    if len(P) <= 2:
        return np.array(P, float)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return np.array(lo[:-1] + hi[:-1], float)


def min_area_rect(pts: np.ndarray) -> Tuple[float, float, float, float, float]:
    """(cx, cy, w, h, angle_rad) of the minimum-area enclosing rectangle;
    ``w`` is along ``angle`` and w >= h."""
    hull = convex_hull(pts)
    if len(hull) < 3:
        x0, y0 = pts.min(0)
        x1, y1 = pts.max(0)
        return (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0.0
    best = None
    for i in range(len(hull)):
        e = hull[(i + 1) % len(hull)] - hull[i]
        ang = math.atan2(e[1], e[0])
        c, s = math.cos(ang), math.sin(ang)
        rot = hull @ np.array([[c, -s], [s, c]])
        mn, mx = rot.min(0), rot.max(0)
        area = (mx[0] - mn[0]) * (mx[1] - mn[1])
        if best is None or area < best[0] - 1e-9:
            best = (area, ang, mn, mx)
    _, ang, mn, mx = best
    c, s = math.cos(ang), math.sin(ang)
    ctr = np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2]) @ np.array([[c, s], [-s, c]])
    w, h = mx[0] - mn[0], mx[1] - mn[1]
    if h > w:
        w, h, ang = h, w, ang + math.pi / 2
    ang = (ang + math.pi / 2) % math.pi - math.pi / 2       # (-90, 90]
    return float(ctr[0]), float(ctr[1]), float(w), float(h), float(ang)


def rect_corners(cx, cy, w, h, ang) -> List[Tuple[float, float]]:
    c, s = math.cos(ang), math.sin(ang)
    ux, uy = c * w / 2, s * w / 2
    vx, vy = -s * h / 2, c * h / 2
    return [(cx - ux - vx, cy - uy - vy), (cx + ux - vx, cy + uy - vy),
            (cx + ux + vx, cy + uy + vy), (cx - ux + vx, cy - uy + vy)]


# --------------------------------------------------------------------------
# skeleton / road graph
# --------------------------------------------------------------------------

def _nbrs(img: np.ndarray):
    p = np.pad(img, 1)
    return [p[0:-2, 1:-1], p[0:-2, 2:], p[1:-1, 2:], p[2:, 2:],     # N NE E SE
            p[2:, 1:-1], p[2:, 0:-2], p[1:-1, 0:-2], p[0:-2, 0:-2]]  # S SW W NW


def thin(mask: np.ndarray) -> np.ndarray:
    """Zhang-Suen thinning (8-connected 1-px skeleton)."""
    img = mask.astype(np.uint8).copy()
    while True:
        changed = False
        for step in (0, 1):
            n = _nbrs(img)
            Bn = sum(n)
            seq = n + [n[0]]
            A = sum(((seq[k] == 0) & (seq[k + 1] == 1)).astype(np.uint8) for k in range(8))
            p2, p4, p6, p8 = n[0], n[2], n[4], n[6]
            if step == 0:
                c = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                c = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            rm = (img == 1) & (Bn >= 2) & (Bn <= 6) & (A == 1) & c
            if rm.any():
                img[rm] = 0
                changed = True
        if not changed:
            return img.astype(bool)


_OFFS = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]


def skeleton_graph(skel: np.ndarray):
    """Return (nodes{id: [(y,x)...]}, edges[(a, b, [(y,x)...])]) from a skeleton."""
    H, W = skel.shape
    deg = sum(n.astype(np.uint8) for n in _nbrs(skel.astype(np.uint8))) * skel
    nodemask = skel & ((deg == 1) | (deg >= 3))
    nlab, nn = ndi.label(nodemask, structure=np.ones((3, 3)))
    nodes = {i: [tuple(p) for p in np.argwhere(nlab == i)] for i in range(1, nn + 1)}
    visited = np.zeros_like(skel, bool)
    edges = []

    def walk(start_node, y, x, py, px):
        path = [(py, px), (y, x)]
        while True:
            if nlab[y, x]:
                return nlab[y, x], path
            visited[y, x] = True
            nxt = None
            for dy, dx in _OFFS:
                yy, xx = y + dy, x + dx
                if 0 <= yy < H and 0 <= xx < W and skel[yy, xx] and (yy, xx) != (py, px) and (yy, xx) not in path[-3:]:
                    if nlab[yy, xx] and nlab[yy, xx] != 0:
                        nxt = (yy, xx)
                        break
                    if not visited[yy, xx]:
                        nxt = (yy, xx) if nxt is None else nxt
            if nxt is None:
                return None, path
            py, px, y, x = y, x, nxt[0], nxt[1]
            path.append((y, x))

    for nid, pix in nodes.items():
        pset = set(pix)
        for (y, x) in pix:
            for dy, dx in _OFFS:
                yy, xx = y + dy, x + dx
                if 0 <= yy < H and 0 <= xx < W and skel[yy, xx] and (yy, xx) not in pset:
                    if nlab[yy, xx]:
                        if nlab[yy, xx] != nid and nid < nlab[yy, xx]:
                            edges.append((nid, int(nlab[yy, xx]), [(y, x), (yy, xx)]))
                        continue
                    if visited[yy, xx]:
                        continue
                    end, path = walk(nid, yy, xx, y, x)
                    if end is None:
                        end = nid if len(path) > 4 else None
                    if end is not None:
                        edges.append((nid, int(end), path))
    # isolated loops (no node pixels)
    rest = skel & ~visited & ~nodemask
    lab, n = ndi.label(rest, structure=np.ones((3, 3)))
    for i in range(1, n + 1):
        pts = [tuple(p) for p in np.argwhere(lab == i)]
        if len(pts) < 8:
            continue
        nid = max(nodes) + 1 if nodes else 1
        nodes[nid] = [pts[0]]
        # order by walking
        order = [pts[0]]
        seen = {pts[0]}
        cur = pts[0]
        sp = set(pts)
        while True:
            nx = None
            for dy, dx in _OFFS:
                c = (cur[0] + dy, cur[1] + dx)
                if c in sp and c not in seen:
                    nx = c
                    break
            if nx is None:
                break
            order.append(nx)
            seen.add(nx)
            cur = nx
        order.append(pts[0])
        edges.append((nid, nid, order))
    return nodes, edges


def _merge_graph(nodes, edges, widths_fn, spur_factor=1.5, min_spur_px=6.0):
    """Prune short dead-end spurs and merge degree-2 chains."""
    nodes = {k: list(v) for k, v in nodes.items()}
    E = [list(e) for e in edges]
    # contract tiny edges between two node clusters (one wide junction)
    changed = True
    while changed:
        changed = False
        for idx, (a, b, p) in enumerate(E):
            if a != b and len(p) <= max(3, 0.5 * widths_fn(nodes[a])):
                nodes[a].extend(nodes.pop(b))
                del E[idx]
                for e in E:
                    if e[0] == b:
                        e[0] = a
                    if e[1] == b:
                        e[1] = a
                changed = True
                break
    E = [e for e in E if not (e[0] == e[1] and len(e[2]) < 2 * widths_fn(nodes[e[0]]))]
    for _ in range(3):
        deg: Dict[int, int] = {}
        for a, b, _p in E:
            deg[a] = deg.get(a, 0) + 1
            deg[b] = deg.get(b, 0) + 1
        keep = []
        removed = False
        for a, b, p in E:
            ln = len(p)
            if a != b and (deg[a] == 1) != (deg[b] == 1):
                hub_node = b if deg[a] == 1 else a
                w = widths_fn(nodes[hub_node])
                if deg[hub_node] >= 3 and ln < max(min_spur_px, spur_factor * w):
                    removed = True
                    continue
            if a != b and deg[a] == 1 and deg[b] == 1 and ln < min_spur_px:
                removed = True
                continue
            keep.append([a, b, p])
        E = keep
        # merge degree-2 nodes
        while True:
            deg = {}
            inc: Dict[int, List[int]] = {}
            for i, (a, b, _p) in enumerate(E):
                for n in (a, b):
                    deg[n] = deg.get(n, 0) + 1
                    inc.setdefault(n, []).append(i)
            cand = [n for n, d in deg.items() if d == 2 and len(set(inc[n])) == 2]
            if not cand:
                break
            n = cand[0]
            i, j = inc[n]
            a1, b1, p1 = E[i]
            a2, b2, p2 = E[j]
            if b1 != n:
                a1, b1, p1 = b1, a1, p1[::-1]
            if a2 != n:
                a2, b2, p2 = b2, a2, p2[::-1]
            E[i] = [a1, b2, p1 + p2[1:]]
            del E[j]
        if not removed:
            break
    used = {a for a, _, _ in E} | {b for _, b, _ in E}
    return {k: v for k, v in nodes.items() if k in used}, E


def road_network(hub: Hub, cls: np.ndarray) -> dict:
    road = np.isin(cls, (C["road"], C["parking"]))     # squares/lots keep the network connected
    park = cls == C["parking"]
    br = cls == C["bridge"]
    blab, nb = ndi.label(br, structure=np.ones((3, 3)))                # road bridges: whole
    if nb:                                                             # spans touching a road
        touch = np.unique(blab[ndi.binary_dilation(road, iterations=2) & br])
        road |= np.isin(blab, touch[touch > 0])
    road = ndi.binary_closing(road, structure=_disk(1))
    road = _fill_small_holes(road, 40)
    road = _remove_small(road, 60)
    road = ndi.gaussian_filter(road.astype(float), 1.0) > 0.5
    dist = ndi.distance_transform_edt(road)
    skel = thin(road)
    nodes, edges = skeleton_graph(skel)

    def wfn(pix):
        return 2.0 * max(dist[y, x] for y, x in pix)

    nodes, edges = _merge_graph(nodes, edges, wfn)
    upp = 0.5 * (hub.box.sx + hub.box.sy)
    ids = {k: i for i, k in enumerate(sorted(nodes))}
    deg: Dict[int, int] = {}
    for a, b, _ in edges:
        deg[a] = deg.get(a, 0) + 1
        deg[b] = deg.get(b, 0) + 1
    out_nodes = []
    for k in sorted(nodes):
        yx = np.mean(nodes[k], 0)
        wx, wy = hub.box.px_to_world(yx[1] + 0.5, yx[0] + 0.5)
        out_nodes.append({"id": ids[k], "x": round(float(wx), 2), "y": round(float(wy), 2),
                          "px": [round(float(yx[1] + 0.5), 1), round(float(yx[0] + 0.5), 1)],
                          "degree": deg.get(k, 0)})
    out_edges = []
    total_len = 0.0
    for a, b, path in edges:
        arr = np.array([(x + 0.5, y + 0.5) for y, x in path], float)
        simp = _rdp(arr, 1.0) if len(arr) > 2 else arr
        pts = []
        for x, y in simp:
            w_px = 2.0 * dist[min(int(y), dist.shape[0] - 1), min(int(x), dist.shape[1] - 1)]
            wx, wy = hub.box.px_to_world(x, y)
            pts.append([round(float(wx), 2), round(float(wy), 2), round(float(w_px * upp), 2)])
        ws = np.array([2.0 * dist[y, x] for y, x in path]) * upp
        seg = np.diff(np.array([[p[0], p[1]] for p in pts]), axis=0)
        length = float(np.hypot(*seg.T).sum()) if len(seg) else 0.0
        total_len += length
        out_edges.append({"id": len(out_edges), "a": ids[a], "b": ids[b],
                          "length": round(length, 2),
                          "width_median": round(float(np.median(ws)), 2),
                          "width_min": round(float(ws.min()), 2), "width_max": round(float(ws.max()), 2),
                          "bridge": bool(br[tuple(np.array(path).T)].mean() > 0.3),
                          "parking_fraction": round(float(park[tuple(np.array(path).T)].mean()), 2),
                          "points": pts})
    return {"mask": road, "skeleton": skel, "nodes": out_nodes, "edges": out_edges,
            "total_length": round(total_len, 1)}


# --------------------------------------------------------------------------
# buildings
# --------------------------------------------------------------------------

DOWNTOWN_HUBS = {"hubCentral", "hubWestside", "hubEastside"}


def roof_class(rgb: Sequence[float]) -> str:
    r, g, b = rgb
    L = (r + g + b) / 3
    ch = max(rgb) - min(rgb)
    if b > r + 15 and g > r + 15 and abs(g - b) < 40:
        return "teal"
    if b > r + 12:
        return "blue"
    if r > g + 45 and r > b + 55:
        return "red" if (r > 150 and g < 90) else "terracotta"
    if g > r + 8 and g > b + 4:
        return "green"
    if ch < 22:
        if L < 70:
            return "dark_grey"
        if L < 150:
            return "grey"
        return "white"
    if r > b + 22:
        return "tan" if L >= 110 else "brown"
    return "other"


def height_suggestion(area_u2: float, rc: str, hub_key: str, rect: Tuple[float, float]) -> Tuple[float, str, str]:
    """(height_units, roof_type, rationale).

    1 unit ~ 0.45 m, avatar 4 units, a storey ~7 units (3.2 m).  Base curve
    ``h = 4 + 0.3*sqrt(area)``: 100 u2 trailer -> 7, 400 u2 house -> 10,
    1500 u2 shop -> 15.6, 4000 u2 block -> 23, 10000 u2 casino -> 34,
    30000 u2 landmark -> 56; clamped to 6..80.  Pitched (red/terracotta/brown)
    roofs are residential: capped at 16.  Very thin/small white roofs are
    trailers/kiosks (6-8).  Downtown hubs (Central/Westside/Eastside) scale
    large flat roofs x1.35 (office towers)."""
    h = 4.0 + 0.3 * math.sqrt(max(area_u2, 1.0))
    why = "base 4+0.3*sqrt(area)"
    roof = "flat"
    if rc in ("red", "terracotta", "brown"):
        roof = "pitched"
        h = min(h, 16.0)
        why += "; pitched residential cap 16"
    elif rc == "white" and area_u2 < 400:
        h = min(h, 8.0)
        why += "; small white roof = trailer/kiosk cap 8"
    elif hub_key in DOWNTOWN_HUBS and area_u2 > 2000 and rc in ("dark_grey", "grey", "blue", "teal", "other"):
        h *= 1.35
        why += "; downtown x1.35"
    h = float(min(max(h, 6.0), 80.0))
    return round(h, 1), roof, why


def extract_buildings(hub: Hub, res: dict) -> Tuple[List[dict], np.ndarray]:
    cls, owned, F = res["classes"], res["owned"], res["F"]
    bmask = cls == C["building"]
    lab, n = ndi.label(bmask)                         # 4-connected
    border_zone = ndi.binary_dilation(~owned | res["void"], iterations=2)
    border_zone[:2, :] = border_zone[-2:, :] = True
    border_zone[:, :2] = border_zone[:, -2:] = True
    box = hub.box
    upp2 = box.sx * box.sy
    blds = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        comp = lab[sl] == i
        area_px = int(comp.sum())
        y0, x0 = sl[0].start, sl[1].start
        ring_px = trace_outline(comp)
        ring_px = [(x + x0, y + y0) for x, y in ring_px]
        simp = simplify_ring(ring_px, 0.9)
        if len(simp) < 3:
            simp = ring_px
        cx, cy, w, h, ang = min_area_rect(np.array(ring_px, float))
        rect_area = max(w * h, 1e-6)
        rectangularity = area_px / rect_area
        if rectangularity >= 0.86 or len(simp) <= 4:
            shape = "rect"
            poly = rect_corners(cx, cy, w, h, ang)
            if poly_area(poly) < 0:
                poly = poly[::-1]
        else:
            shape = "polygon"
            poly = simp
        er = ndi.binary_erosion(comp, iterations=1)
        sel = er if er.sum() >= 4 else comp
        rgb = F[sl][sel].mean(0)
        rc = roof_class(rgb)
        area_u2 = area_px * upp2
        hgt, roof, why = height_suggestion(area_u2, rc, hub.key, (w, h))
        wpoly = [[round(float(v), 2) for v in box.px_to_world(x, y)] for x, y in poly]
        wring = [[round(float(v), 2) for v in box.px_to_world(x, y)] for x, y in simp]
        crow, ccol = ndi.center_of_mass(comp)
        wc = box.px_to_world(ccol + x0 + 0.5, crow + y0 + 0.5)
        bx0, by0 = box.px_to_world(x0, sl[0].stop)
        bx1, by1 = box.px_to_world(sl[1].stop, y0)
        # OBB in world: y flips, so the angle negates
        wcx, wcy = box.px_to_world(cx, cy)
        blds.append({
            "id": len(blds),
            "shape": shape,
            "polygon": wpoly[::-1],          # world CCW (y up)
            "outline": wring[::-1],          # simplified pixel outline (always kept), world CCW
            "obb": {"cx": round(float(wcx), 2), "cy": round(float(wcy), 2),
                    "w": round(w * box.sx, 2), "h": round(h * box.sy, 2),
                    "angle_deg": round(-math.degrees(ang), 2)},
            "centroid": [round(float(wc[0]), 2), round(float(wc[1]), 2)],
            "bbox": [round(float(bx0), 2), round(float(by0), 2), round(float(bx1), 2), round(float(by1), 2)],
            "area": round(area_u2, 1),
            "area_px": area_px,
            "rectangularity": round(rectangularity, 3),
            "roof_rgb": [int(round(v)) for v in rgb],
            "roof_class": rc,
            "roof_type": roof,
            "height": hgt,
            "storeys": max(1, int(round(hgt / 7.0))),
            "height_rule": why,
            "touches_border": bool(border_zone[sl][comp].any()),
            "doors": [],
            "_px_ring": simp,
        })
    return blds, lab


# --------------------------------------------------------------------------
# doors
# --------------------------------------------------------------------------

def door_guided_buildings(hub: Hub, res: dict, max_gap_px: float = 7.0, synth_px: int = 12) -> Dict[int, str]:
    """Every door icon marks a building entrance.  Where no building was
    detected within ``max_gap_px`` of the icon, recover one by region growing
    from seeds behind the icon (away from the nearest road); failing that,
    synthesise a ``synth_px`` square footprint behind the icon.

    Mutates ``res['classes']`` and returns {text_id: 'recovered'|'synthesized'}."""
    cls = res["classes"]
    med = res["features"]["med"]
    H, W = cls.shape
    out: Dict[int, str] = {}
    road = np.isin(cls, (C["road"], C["parking"], C["bridge"], C["rail"]))
    for d in parse_doors(hub.explored_layout):
        bmask = cls == C["building"]
        dist_b = ndi.distance_transform_edt(~bmask)
        cx, cy = int(min(max(d["px"], 0), W - 1)), int(min(max(d["py"], 0), H - 1))
        if dist_b[cy, cx] <= max_gap_px or not res["owned"][cy, cx]:
            continue
        # direction from the nearest road towards the icon = into the building
        r = 30
        y0, y1, x0, x1 = max(cy - r, 0), min(cy + r + 1, H), max(cx - r, 0), min(cx + r + 1, W)
        sub = road[y0:y1, x0:x1]
        if sub.any():
            _, (iy, ix) = ndi.distance_transform_edt(~sub, return_indices=True)
            ry, rx = iy[cy - y0, cx - x0] + y0, ix[cy - y0, cx - x0] + x0
            vx, vy = cx - rx, cy - ry
        else:
            vx, vy = 0, -1
        n = math.hypot(vx, vy) or 1.0
        ux, uy = vx / n, vy / n
        best = None
        for k in range(3, 22, 2):
            sx, sy = int(round(cx + ux * k)), int(round(cy + uy * k))
            if not (0 <= sx < W and 0 <= sy < H) or road[sy, sx] or not res["owned"][sy, sx]:
                continue
            seed = med[max(sy - 1, 0):sy + 2, max(sx - 1, 0):sx + 2].reshape(-1, 3).mean(0)
            yy0, yy1, xx0, xx1 = max(sy - 60, 0), min(sy + 61, H), max(sx - 60, 0), min(sx + 61, W)
            sim = np.sqrt(((med[yy0:yy1, xx0:xx1] - seed) ** 2).sum(-1)) < 30
            sim &= ~road[yy0:yy1, xx0:xx1]
            lab, _ = ndi.label(sim)
            li = lab[sy - yy0, sx - xx0]
            if not li:
                continue
            comp = lab == li
            if comp[0].any() or comp[-1].any() or comp[:, 0].any() or comp[:, -1].any():
                continue                     # leaked into the open
            comp = ndi.binary_fill_holes(ndi.binary_closing(comp, iterations=1))
            area = int(comp.sum())
            if area < 20 or area > 8000:
                continue
            ys, xs = np.nonzero(comp)
            pts = np.stack([xs, ys], 1).astype(float)
            _, _, w, h, _ = min_area_rect(np.vstack([pts, pts + [1, 1]]))
            rectness = area / max(w * h, 1)
            if rectness < 0.55 or w / max(h, 1) > 6:
                continue
            score = math.sqrt(area) * rectness / (1 + 0.15 * k)
            if best is None or score > best[0]:
                full = np.zeros_like(bmask)
                full[yy0:yy1, xx0:xx1] = comp
                best = (score, full)
        if best is not None:
            cls[best[1] & res["owned"]] = C["building"]
            out[d["text_id"]] = "recovered"
            continue
        # synthesise a footprint behind the icon
        half = synth_px / 2.0
        ccx, ccy = cx + ux * (half + 2), cy + uy * (half + 2)
        ang = math.atan2(uy, ux)
        corners = rect_corners(ccx, ccy, synth_px, synth_px, ang)
        im = Image.new("L", (W, H), 0)
        ImageDraw.Draw(im).polygon([tuple(c) for c in corners], fill=1)
        m = np.asarray(im).astype(bool) & res["owned"] & ~road
        if m.sum() >= 20:
            cls[m] = C["building"]
            out[d["text_id"]] = "synthesized"
    return out


_DOOR_RE = re.compile(r"InvisibleClickFrame: \{pos: Vec\(\s*(-?\d+(?:\.\d+)?),\s*0,\s*(-?\d+(?:\.\d+)?)\),\s*"
                      r"geom: '([^']+)',\s*tooltipTextID: (\d+)")


def parse_doors(layout: Path) -> List[dict]:
    out = []
    for m in _DOOR_RE.finditer(layout.read_text(encoding="latin-1")):
        px, py, geom, tid = m.groups()
        out.append({"px": float(px), "py": float(py), "icon": Path(geom).stem, "text_id": int(tid)})
    return out


_PORTALS: Optional[Dict[int, int]] = None
_TARGETS: Optional[Dict[int, List[Tuple[int, int]]]] = None


def _portal_table() -> Dict[int, int]:
    global _PORTALS
    if _PORTALS is None:
        sect = read_config(CONFIG_DIR / "portalToSector.ini").get("PortalToDestinationSector", {})
        _PORTALS = {int(k): int(v) for k, v in sect.items() if k.isdigit() and v.strip().lstrip("-").isdigit()}
    return _PORTALS


def _targets_table() -> Dict[int, List[Tuple[int, int]]]:
    global _TARGETS
    if _TARGETS is None:
        sect = read_config(CONFIG_DIR / "targetsForSector.ini").get("OuterSectorToTargets", {})
        _TARGETS = {}
        for k, v in sect.items():
            try:
                _TARGETS[int(k)] = [tuple(p) for p in json.loads(v)]
            except Exception:
                pass
    return _TARGETS


def _scene_meta(scene: str) -> dict:
    p = SCENES_META_DIR / f"{scene}.json"
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:
            return {}
    return {}


def resolve_target(text_id: int, hub: Hub) -> dict:
    """Map a door tooltip text id to the interior scene/sector it leads to."""
    key, name = texts("gameobjectName").get(str(text_id), ("", ""))
    scenes = _scenes_by_name()
    res = {"text_key": key, "scene": None, "sector_id": None, "resolution": "none", "candidates": []}
    if key and key in scenes:
        res.update(scene=key, sector_id=scenes[key], resolution="exact")
    else:
        def norm(s):
            s = s.lower().replace("target_", "")
            s = re.sub(r"_[a-z]{2}$", "", s)
            s = re.sub(r"0+(\d)", r"\1", s)               # office01 == office1
            return re.sub(r"[^a-z0-9]", "", s)
        want = norm(key) if key else re.sub(r"[^a-z]", "", name.lower())
        words = [w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 2]
        cands = []
        for sc, sid in scenes.items():
            if not sc.startswith("target_"):
                continue
            n = norm(sc)
            score = 0
            if want and n == want:
                score = 3
            elif want and (n.startswith(want) or want.startswith(n)) and min(len(n), len(want)) >= 5:
                score = 2
            elif words and all(w[:5] in sc.lower() for w in words):
                score = 1
            elif words and len(words) >= 2 and "".join(sorted(words)) in "".join(sorted(re.findall(r"[a-z]+", n))):
                score = 1
            if score:
                cands.append((score, sc, sid))
        # prefer targets that the hub sector already lists / that look like the main wing
        listed = {t for t, _ in _targets_table().get(hub.sector_id or -1, [])}
        cands.sort(key=lambda c: (-c[0], c[2] not in listed, "core" not in c[1], "wing" in c[1], c[1]))
        res["candidates"] = [c[1] for c in cands[:6]]
        if cands:
            res.update(scene=cands[0][1], sector_id=cands[0][2], resolution="fuzzy")
    sid = res["sector_id"]
    if sid:
        res["portal_oids"] = sorted(o for o, d in _portal_table().items() if d == sid)
        meta = _scene_meta(res["scene"])
        res["target_inbound_portals"] = meta.get("inbound_portals", [])
        res["listed_in_targetsForSector"] = any(t == sid for t, _ in _targets_table().get(hub.sector_id or -1, []))
        res["has_interior_plan"] = bool(meta.get("interior"))
    return res


def locate_doors(hub: Hub, res: dict, blds: List[dict], lab: np.ndarray) -> List[dict]:
    cls = res["classes"]
    box = hub.box
    H, W = cls.shape
    bmask = lab > 0
    dist_b, (iy, ix) = ndi.distance_transform_edt(~bmask, return_indices=True)
    paved = np.isin(cls, PAVED + (C["bridge"],))
    names = texts("gameobjectName")
    doors = []
    for d in parse_doors(hub.explored_layout):
        px, py = d["px"], d["py"]
        cx, cy = min(max(int(px), 0), W - 1), min(max(int(py), 0), H - 1)
        name = names.get(str(d["text_id"]), ("", str(d["text_id"])))[1]
        leave = names.get(str(d["text_id"] + 1), ("", ""))[1]
        wx, wy = box.px_to_world(px, py)
        rec = {"id": len(doors), "text_id": d["text_id"], "name": name,
               "leave_text_id": d["text_id"] + 1 if leave.lower().startswith("leave") else None,
               "icon": d["icon"], "kind": "pub" if "Pub" in d["icon"] else "portal",
               "icon_px": [px, py], "icon_world": [round(float(wx), 2), round(float(wy), 2)],
               "pixel_class": CLASSES[cls[cy, cx]][0],
               "inside_owned_area": bool(res["owned"][cy, cx])}
        # nearest building (search the icon footprint, prefer one under the icon)
        r = ICON_SIZE_PX
        y0, y1, x0, x1 = max(cy - r, 0), min(cy + r + 1, H), max(cx - r, 0), min(cx + r + 1, W)
        bid = None
        if dist_b[cy, cx] <= 24:
            by, bx = iy[cy, cx], ix[cy, cx]
            bid = int(lab[by, bx]) - 1
        rec["building_id"] = bid
        rec["building_distance_px"] = round(float(dist_b[cy, cx]), 2)
        if bid is not None:
            b = blds[bid]
            ring = b["_px_ring"]
            best = None
            for k in range(len(ring)):
                ax, ay = ring[k]
                bx_, by_ = ring[(k + 1) % len(ring)]
                ex, ey = bx_ - ax, by_ - ay
                L2 = ex * ex + ey * ey
                if L2 < 1e-9:
                    continue
                t = min(max(((px - ax) * ex + (py - ay) * ey) / L2, 0.0), 1.0)
                qx, qy = ax + t * ex, ay + t * ey
                dd = math.hypot(px - qx, py - qy)
                ln = math.sqrt(L2)
                nx, ny = ey / ln, -ex / ln                      # outward (screen, y down)
                # does the outward side reach pavement?
                hit = 0
                for step in range(1, 13):
                    sx_, sy_ = int(qx + nx * step), int(qy + ny * step)
                    if 0 <= sx_ < W and 0 <= sy_ < H:
                        if bmask[sy_, sx_] and step > 2:
                            break
                        if paved[sy_, sx_]:
                            hit = 1
                            break
                score = dd - (3.0 if hit else 0.0) + (0.0 if ln >= 3 else 2.0)
                if best is None or score < best[0]:
                    best = (score, qx, qy, nx, ny, hit, dd, k, ln)
            _, qx, qy, nx, ny, hit, dd, k, ln = best
            dwx, dwy = box.px_to_world(qx, qy)
            fx, fy = nx, -ny                                   # world facing (y up)
            heading = math.degrees(math.atan2(-fx, fy)) % 360.0   # Panda H: 0 = +Y, 90 = -X
            side = ["N", "W", "S", "E"][int(((heading + 45) % 360) // 90)]
            rec.update({
                "door_world": [round(float(dwx), 2), round(float(dwy), 2)],
                "door_px": [round(qx, 2), round(qy, 2)],
                "facade_side": side,
                "facing": [round(fx, 4), round(fy, 4)],
                "heading_deg": round(heading, 1),
                "facade_edge_index": k,
                "facade_length": round(ln * 0.5 * (box.sx + box.sy), 2),
                "faces_pavement": bool(hit),
                "snap_distance_px": round(dd, 2),
            })
            b["doors"].append(rec["id"])
        else:
            # no building nearby: face the nearest pavement
            dp, (py_i, px_i) = ndi.distance_transform_edt(~paved[y0:y1, x0:x1], return_indices=True)
            ly, lx = cy - y0, cx - x0
            ty, tx = py_i[ly, lx] + y0, px_i[ly, lx] + x0
            vx, vy = tx + 0.5 - px, ty + 0.5 - py
            n = math.hypot(vx, vy)
            if n > 1e-6:
                fx, fy = vx / n, -vy / n
                heading = math.degrees(math.atan2(-fx, fy)) % 360.0
                rec.update({"door_world": rec["icon_world"], "door_px": [px, py],
                            "facing": [round(fx, 4), round(fy, 4)], "heading_deg": round(heading, 1),
                            "facade_side": None, "faces_pavement": True})
            else:
                rec.update({"door_world": rec["icon_world"], "door_px": [px, py], "facing": None,
                            "heading_deg": None, "facade_side": None, "faces_pavement": bool(paved[cy, cx])})
        rec["target"] = resolve_target(d["text_id"], hub)
        doors.append(rec)
    return doors


# --------------------------------------------------------------------------
# preview
# --------------------------------------------------------------------------

def render_preview(hub: Hub, res: dict, blds: List[dict], roads: dict, doors: List[dict],
                   scale: int = 2, blend: float = 0.45) -> Image.Image:
    F = res["F"].astype(np.float32)
    cls = res["classes"]
    col = PALETTE[cls].astype(np.float32)
    img = F * (1 - blend) + col * blend
    img[cls == C["outside"]] = F[cls == C["outside"]] * 0.35
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((IMG_W * scale, IMG_H * scale), Image.NEAREST)
    dr = ImageDraw.Draw(im)
    box = hub.box

    def P(wx, wy):
        px, py = box.world_to_px(wx, wy)
        return float(px) * scale, float(py) * scale

    for e in roads["edges"]:
        pts = [P(p[0], p[1]) for p in e["points"]]
        dr.line(pts, fill=(255, 230, 0) if not e["bridge"] else (255, 120, 0), width=2)
    for n in roads["nodes"]:
        x, y = P(n["x"], n["y"])
        c = (255, 255, 255) if n["degree"] >= 3 else (255, 150, 0)
        dr.ellipse([x - 3, y - 3, x + 3, y + 3], outline=c)
    for b in blds:
        pts = [P(*p) for p in b["polygon"]]
        dr.line(pts + [pts[0]], fill=(255, 255, 255) if not b["touches_border"] else (255, 160, 160), width=2)
        cx, cy = P(*b["centroid"])
        if b["area_px"] >= 60:
            dr.text((cx - 6, cy - 5), "%d" % b["id"], fill=(255, 255, 255))
    for d in doors:
        ix, iy = d["icon_px"][0] * scale, d["icon_px"][1] * scale
        h = ICON_SIZE_PX * scale / 2
        dr.rectangle([ix - h, iy - h, ix + h, iy + h], outline=(255, 0, 255))
        if d.get("door_px"):
            x, y = d["door_px"][0] * scale, d["door_px"][1] * scale
            dr.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(0, 255, 255) if d["kind"] == "portal" else (255, 128, 0))
            if d.get("facing"):
                fx, fy = d["facing"]
                dr.line([x, y, x + fx * 18, y - fy * 18], fill=(0, 255, 255), width=3)
        dr.text((ix + h + 2, iy - 6), "%d %s" % (d["text_id"], d["name"][:22]), fill=(255, 255, 0))
    # legend
    y = 4
    for i, (n, c, _) in enumerate(CLASSES):
        if i == 0:
            continue
        dr.rectangle([4, y, 16, y + 10], fill=tuple(int(v) for v in c), outline=(0, 0, 0))
        dr.text((20, y - 1), n, fill=(255, 255, 255))
        y += 13
    dr.text((4, y + 4), "%s (%s) %d bld %d doors" % (hub.display_name, hub.scene, len(blds), len(doors)), fill=(255, 255, 255))
    return im


# --------------------------------------------------------------------------
# blueprint assembly / IO
# --------------------------------------------------------------------------

def chunk_coverage(hub: Hub, mask: np.ndarray) -> List[dict]:
    """World chunks (80x80) touched by ``mask`` with the covered fraction."""
    box = hub.box
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return []
    wx, wy = box.px_to_world(xs + 0.5, ys + 0.5)
    cx = np.floor(wx / WORLD_SIZE).astype(int)
    cy = np.floor(wy / WORLD_SIZE).astype(int)
    px_area = box.sx * box.sy
    keys, counts = np.unique(np.stack([cx, cy], 1), axis=0, return_counts=True)
    out = []
    for (a, b), n in zip(keys, counts):
        out.append({"cx": int(a), "cy": int(b), "code": encode_coords(int(a), int(b)),
                    "fraction": round(float(n * px_area / (WORLD_SIZE * WORLD_SIZE)), 3)})
    out.sort(key=lambda c: (c["cy"], c["cx"]))
    return out


def save_class_png(cls: np.ndarray, path: Path) -> None:
    im = Image.frombytes("P", (cls.shape[1], cls.shape[0]), np.ascontiguousarray(cls, np.uint8).tobytes())
    pal = list(PALETTE.reshape(-1)) + [0] * (768 - PALETTE.size)
    im.putpalette(pal)
    im.save(path, optimize=True)


def load_class_png(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path))


def build_hub(hub: Hub, out_dir: Path = OUT_DIR, preview_dir: Optional[Path] = PREVIEW_DIR) -> dict:
    res = classify(hub)
    door_fix = door_guided_buildings(hub, res)
    cls = res["classes"]
    blds, lab = extract_buildings(hub, res)
    doors = locate_doors(hub, res, blds, lab)
    for d in doors:
        how = door_fix.get(d["text_id"])
        d["building_source"] = how or ("detected" if d["building_id"] is not None else None)
        if how and d["building_id"] is not None:
            blds[d["building_id"]]["source"] = how
    for b in blds:
        b.setdefault("source", "detected")
    roads = road_network(hub, cls)
    box = hub.box
    px_area = box.sx * box.sy
    out_dir.mkdir(parents=True, exist_ok=True)
    cls_png = out_dir / f"{hub.scene}.classes.png"
    save_class_png(cls, cls_png)
    owned_geo = res["owned"] & ~res["void"]
    counts = np.bincount(cls.reshape(-1), minlength=len(CLASSES))
    ys, xs = np.nonzero(res["owned"])
    bpx = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
    w0 = box.px_to_world(bpx[0], bpx[3])
    w1 = box.px_to_world(bpx[2], bpx[1])
    for b in blds:
        b.pop("_px_ring", None)
    bfile = out_dir / f"{hub.scene}.buildings.json"
    bjson = {"schema": "7m.citymap.buildings", "version": SCHEMA_VERSION, "scene": hub.scene,
             "sector_id": hub.sector_id, "count": len(blds), "buildings": blds}
    bfile.write_text(json.dumps(bjson, separators=(",", ":")))
    # border segments of the owned area (for hub-to-hub transitions: see overview)
    bp = {
        "schema": "7m.citymap.blueprint",
        "version": SCHEMA_VERSION,
        "generated_by": "tools/expansion/citymap.py",
        "hub": hub.to_json(),
        "pixel_convention": {
            "origin": "top-left corner of the 994x700 hub image; +x right, +y down; pixel i spans [i,i+1)",
            "px_to_world": "x = left + px*units_per_px[0]; y = top - py*units_per_px[1]",
            "door_icon": "layout pos Vec(px,0,py) is the CENTRE of a 10x10 px icon in the same space",
            "world": "Z-up, x east, y north, 1 unit ~ 0.45 m, chunks 80x80 (sm_common.encode_coords)",
            "polygons": "world coords, counter-clockwise (y up), not closed (first != last)",
            "heading": "Panda3D H in degrees: 0 faces +Y (north), 90 faces -X (west); facing = (-sin H, cos H)",
        },
        "classes": {
            "png": cls_png.name,
            "palette": [{"id": i, "name": n, "rgb": list(c), "desc": d} for i, (n, c, d) in enumerate(CLASSES)],
            "pixel_counts": {CLASSES[i][0]: int(counts[i]) for i in range(len(CLASSES))},
            "area_world": {CLASSES[i][0]: round(float(counts[i] * px_area), 1) for i in range(len(CLASSES)) if i},
        },
        "ownership": {
            "owned_px": int(res["owned"].sum()),
            "geometry_px": int(owned_geo.sum()),
            "owned_area": round(float(res["owned"].sum() * px_area), 1),
            "bbox_px": bpx,
            "bbox_world": [round(float(w0[0]), 2), round(float(w0[1]), 2), round(float(w1[0]), 2), round(float(w1[1]), 2)],
            "chunks": chunk_coverage(hub, owned_geo),
        },
        "buildings": {"file": bfile.name, "count": len(blds),
                      "by_roof_class": _count([b["roof_class"] for b in blds]),
                      "total_footprint": round(sum(b["area"] for b in blds), 1)},
        "roads": {"nodes": roads["nodes"], "edges": roads["edges"], "total_length": roads["total_length"],
                  "note": "centrelines of the road raster (classes 'road' + 'parking' + road bridges; "
                          "parking_fraction>0.5 means the edge crosses a square/lot); "
                          "points are [x, y, width] in world units; sidewalks are class 'sidewalk' in the raster"},
        "doors": doors,
        "stats": {
            "building_count": len(blds), "door_count": len(doors),
            "doors_with_building": sum(1 for d in doors if d["building_id"] is not None),
            "doors_resolved": sum(1 for d in doors if d["target"]["sector_id"]),
            "road_nodes": len(roads["nodes"]), "road_edges": len(roads["edges"]),
            "chunk_count": len(chunk_coverage(hub, owned_geo)),
        },
    }
    (out_dir / f"{hub.scene}.blueprint.json").write_text(json.dumps(bp, indent=1))
    if preview_dir is not None:
        preview_dir.mkdir(parents=True, exist_ok=True)
        render_preview(hub, res, blds, roads, doors).save(preview_dir / f"blueprint_{hub.scene}.png")
    return bp


def _count(items) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for it in items:
        out[it] = out.get(it, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


# --------------------------------------------------------------------------
# city-wide composite
# --------------------------------------------------------------------------

HUB_COLOURS = [(230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200), (245, 130, 48), (145, 30, 180),
               (70, 240, 240), (240, 50, 230), (210, 245, 60), (250, 190, 212), (0, 128, 128), (170, 110, 40)]


def build_overview(out_dir: Path = OUT_DIR, preview_dir: Path = PREVIEW_DIR, cell: float = 4.0) -> dict:
    """Rasterise every hub's ownership + classes onto one world grid.

    Produces ``citymap_overview.json`` (per-hub chunk lists, primary owner of
    every chunk, hub adjacency with shared border length and road crossings =
    candidate hub-to-hub transitions, cross-hub registration check) and the
    composite PNG in overview.png pixel space."""
    hubs = load_hubs()
    ob = overview_box()
    nx = int(math.ceil((ob.right - ob.left) / cell))
    ny = int(math.ceil((ob.top - ob.bottom) / cell))
    gx = ob.left + (np.arange(nx) + 0.5) * cell
    gy = ob.top - (np.arange(ny) + 0.5) * cell
    WX, WY = np.meshgrid(gx, gy)
    owner = np.full((ny, nx), -1, np.int16)
    best_alpha = np.zeros((ny, nx), np.float32)
    claims = np.zeros((ny, nx), np.uint8)
    gcls = np.zeros((ny, nx), np.uint8)
    per_hub_cls = []
    grey_full = []
    for hi, h in enumerate(hubs):
        res = classify(h)
        cls = load_class_png(out_dir / f"{h.scene}.classes.png") if (out_dir / f"{h.scene}.classes.png").exists() else res["classes"]
        px, py = h.box.world_to_px(WX, WY)
        inside = (px >= 0) & (px < IMG_W) & (py >= 0) & (py < IMG_H)
        ix = np.clip(px.astype(int), 0, IMG_W - 1)
        iy = np.clip(py.astype(int), 0, IMG_H - 1)
        own = inside & res["owned"][iy, ix] & (cls[iy, ix] != C["void"])
        a = np.where(own, res["alpha"][iy, ix], 0)
        claims += own.astype(np.uint8)
        take = own & (a > best_alpha)
        owner[take] = hi
        best_alpha[take] = a[take]
        gcls[take] = cls[iy, ix][take]
        per_hub_cls.append(np.where(inside, cls[iy, ix], 255))
        U = load_rgb(h.unknown_png)[..., 0] / UNKNOWN_DIM
        g = np.where(inside, U[iy, ix], np.nan)
        grey_full.append((own, g, res["F"].mean(2)[iy, ix]))

    # registration check: where hub A owns a cell, hub B's grey map must show
    # the same picture (each hub image contains its neighbours, dimmed)
    reg = []
    for i, (own_i, _g_i, f_i) in enumerate(grey_full):
        for j, (_own_j, g_j, _f_j) in enumerate(grey_full):
            if i == j:
                continue
            m = own_i & np.isfinite(g_j) & (g_j > 4)
            if m.sum() < 2000:
                continue
            a_, b_ = f_i[m], g_j[m]
            r = float(np.corrcoef(a_, b_)[0, 1])
            reg.append({"owner": hubs[i].scene, "viewer": hubs[j].scene, "cells": int(m.sum()), "corr": round(r, 3)})

    # chunks
    cx = np.floor(WX / WORLD_SIZE).astype(int)
    cy = np.floor(WY / WORLD_SIZE).astype(int)
    cell_frac = cell * cell / (WORLD_SIZE * WORLD_SIZE)
    chunk_owner: Dict[Tuple[int, int], Dict[int, float]] = {}
    for hi in range(len(hubs)):
        m = owner == hi
        keys, cnt = np.unique(np.stack([cx[m], cy[m]], 1), axis=0, return_counts=True)
        for (a, b), n in zip(keys, cnt):
            chunk_owner.setdefault((int(a), int(b)), {})[hi] = n * cell_frac
    chunks = []
    for (a, b), d in sorted(chunk_owner.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        prim = max(d, key=d.get)
        chunks.append({"cx": a, "cy": b, "code": encode_coords(a, b), "owner": hubs[prim].scene,
                       "coverage": {hubs[k].scene: round(v, 3) for k, v in sorted(d.items(), key=lambda kv: -kv[1])}})

    # adjacency + border road crossings
    pairs: Dict[Tuple[int, int], dict] = {}
    roadish = np.isin(gcls, (C["road"], C["bridge"], C["parking"]))
    for dy, dx in ((0, 1), (1, 0)):
        a = owner[: ny - dy, : nx - dx]
        b = owner[dy:, dx:]
        diff = (a >= 0) & (b >= 0) & (a != b)
        ra = roadish[: ny - dy, : nx - dx]
        rb = roadish[dy:, dx:]
        for i_, j_ in set(zip(a[diff].tolist(), b[diff].tolist())):
            key = (min(i_, j_), max(i_, j_))
            sel = diff & (((a == i_) & (b == j_)) | ((a == j_) & (b == i_)))
            rec = pairs.setdefault(key, {"len": 0.0, "road": np.zeros((ny, nx), bool), "cells": np.zeros((ny, nx), bool)})
            rec["len"] += float(sel.sum()) * cell
            rs = sel & ra & rb
            rec["road"][: ny - dy, : nx - dx] |= rs
            rec["cells"][: ny - dy, : nx - dx] |= sel
    adj = []
    for (i_, j_), rec in sorted(pairs.items(), key=lambda kv: -kv[1]["len"]):
        lab, n = ndi.label(ndi.binary_dilation(rec["road"], iterations=1))
        crossings = []
        for k in range(1, n + 1):
            yy, xx = np.nonzero((lab == k) & rec["road"])
            if len(xx) < 2:
                continue
            wdt = float(max(np.ptp(gx[xx]), np.ptp(gy[yy])) + cell)
            crossings.append({"x": round(float(gx[xx].mean()), 1), "y": round(float(gy[yy].mean()), 1),
                              "width": round(wdt, 1),
                              "kind": "crossing" if wdt <= 60 else "shared_road_along_border"})
        yy, xx = np.nonzero(rec["cells"])
        adj.append({"a": hubs[i_].scene, "b": hubs[j_].scene, "border_length": round(rec["len"], 1),
                    "border_bbox": [round(float(gx[xx].min()), 1), round(float(gy[yy].min()), 1),
                                    round(float(gx[xx].max()), 1), round(float(gy[yy].max()), 1)],
                    "road_crossings": crossings})
    # per-hub summary
    hub_rows = []
    for hi, h in enumerate(hubs):
        bp_path = out_dir / f"{h.scene}.blueprint.json"
        bp = json.loads(bp_path.read_text()) if bp_path.exists() else {}
        st = bp.get("stats", {})
        prim = [c for c in chunks if c["owner"] == h.scene]
        hub_rows.append({
            "scene": h.scene, "key": h.key, "display_name": h.display_name, "sector_id": h.sector_id,
            "area_cells_world": round(float((owner == hi).sum() * cell * cell), 1),
            "chunks_primary": len(prim),
            "chunks_touched": sum(1 for c in chunks if h.scene in c["coverage"]),
            "buildings": st.get("building_count"), "doors": st.get("door_count"),
            "road_length": bp.get("roads", {}).get("total_length"),
            "neighbours": sorted({a["b"] if a["a"] == h.scene else a["a"] for a in adj if h.scene in (a["a"], a["b"])}),
        })
    overlap_cells = int((claims > 1).sum())
    summary = {
        "schema": "7m.citymap.overview", "version": SCHEMA_VERSION,
        "grid": {"cell": cell, "origin_top_left": [ob.left, ob.top], "size": [nx, ny]},
        "city_bounds": {"left": ob.left, "top": ob.top, "right": ob.right, "bottom": ob.bottom},
        "hubs": hub_rows,
        "chunks": chunks,
        "adjacency": adj,
        "overlap_cells": overlap_cells,
        "overlap_area": overlap_cells * cell * cell,
        "registration": sorted(reg, key=lambda r: r["corr"]),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "citymap_overview.json").write_text(json.dumps(summary, indent=1))
    np_owner = owner.copy()
    # composite in overview pixel space
    ov = load_rgb(MAP_DIR / "overview.png")
    img = ov * 0.55
    oy, ox = np.mgrid[0:IMG_H, 0:IMG_W]
    wx, wy = ob.px_to_world(ox + 0.5, oy + 0.5)
    gi = np.clip(((wx - ob.left) / cell).astype(int), 0, nx - 1)
    gj = np.clip(((ob.top - wy) / cell).astype(int), 0, ny - 1)
    o = np_owner[gj, gi]
    cols = np.array(HUB_COLOURS, np.float32)
    for hi in range(len(hubs)):
        m = o == hi
        img[m] = img[m] * 0.45 + cols[hi] * 0.55
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((IMG_W * 2, IMG_H * 2), Image.NEAREST)
    dr = ImageDraw.Draw(im)
    # chunk grid
    k0 = int(math.floor(ob.left / WORLD_SIZE))
    k1 = int(math.ceil(ob.right / WORLD_SIZE))
    for k in range(k0, k1 + 1):
        x = float(ob.world_to_px(k * WORLD_SIZE, 0)[0]) * 2
        dr.line([x, 0, x, IMG_H * 2], fill=(0, 0, 0) if k else (255, 255, 255), width=1)
    k0 = int(math.floor(ob.bottom / WORLD_SIZE))
    k1 = int(math.ceil(ob.top / WORLD_SIZE))
    for k in range(k0, k1 + 1):
        y = float(ob.world_to_px(0, k * WORLD_SIZE)[1]) * 2
        dr.line([0, y, IMG_W * 2, y], fill=(0, 0, 0) if k else (255, 255, 255), width=1)
    for a in adj:
        for c in a["road_crossings"]:
            x, y = ob.world_to_px(c["x"], c["y"])
            dr.ellipse([x * 2 - 5, y * 2 - 5, x * 2 + 5, y * 2 + 5], outline=(255, 255, 255), width=2)
    for hi, (h, row) in enumerate(zip(hubs, hub_rows)):
        m = np_owner == hi
        if not m.any():
            continue
        yy, xx = np.nonzero(m)
        wxm, wym = gx[xx].mean(), gy[yy].mean()
        x, y = ob.world_to_px(wxm, wym)
        txt = "%s\n%s\n%d chunks, %s bld, %s doors" % (h.display_name, h.scene, row["chunks_primary"], row["buildings"], row["doors"])
        dr.multiline_text((float(x) * 2 - 60, float(y) * 2 - 18), txt, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    dr.text((8, 8), "citymap ownership composite: hub colour = primary owner (max alpha); black lines = 80u chunk grid; "
                    "white line = world axis; circles = road crossings between hubs", fill=(255, 255, 255))
    preview_dir.mkdir(parents=True, exist_ok=True)
    im.save(preview_dir / "citymap_overview.png")
    return summary


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build blueprints for hubs (default: all)")
    b.add_argument("hubs", nargs="*")
    b.add_argument("--no-preview", action="store_true")
    sub.add_parser("overview", help="city-wide composite + summary (needs built hubs)")
    sub.add_parser("list", help="list hubs")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        for h in load_hubs():
            print("%-26s %-32s %-7s %-28s %.3f u/px" % (h.key, h.scene, h.sector_id, h.display_name, h.box.sx))
        return 0
    if a.cmd == "build":
        hubs = [get_hub(n) for n in a.hubs] if a.hubs else load_hubs()
        for h in hubs:
            bp = build_hub(h, preview_dir=None if a.no_preview else PREVIEW_DIR)
            print("%-32s %s" % (h.scene, bp["stats"]))
        return 0
    if a.cmd == "overview":
        summary = build_overview()
        print(json.dumps(summary["hubs"], indent=1))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
