#!/usr/bin/env python3
"""Derive new world textures from the canonical ``.txo`` set.

The originals are tiny (4x4 … 128x128) hand-painted tiles with no source PNGs.
Every derived texture below is produced *from* one or two canonical tiles by
operations that preserve their character (resolution, tiling, painterly noise,
palette warmth):

* ``hue``      rotate hue (degrees) — same texture, different colour family
* ``sat``/``val`` multiply saturation / value
* ``wear``     multiply by a low-frequency darkening field *sampled from another
               canonical tile's luminance* (so the grime pattern is native)
* ``checker``  2x2 composite of a tile and a darkened copy (diner floors)
* ``bright``   keep the ``_bright`` suffix so ``fixupRenderState`` stays unlit

Output: ``data/textures/world/derived/<name>.txo`` (+ ``.png`` preview) and a
manifest ``data/expansion/textures.json``.  Sector/kit builders copy the
``.txo`` next to their models exactly like the canonical pipeline does.

Usage::

    python3 tools/expansion/texture_variants.py          # build all recipes
    python3 tools/expansion/texture_variants.py --list
"""

from __future__ import annotations

import argparse
import colorsys
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sm_common  # noqa: E402

DERIVED_DIR = sm_common.DATA_DIR / "textures" / "world" / "derived"
MANIFEST = sm_common.EXPANSION_DIR / "textures.json"

# name -> recipe.  Names follow the canonical vocabulary (family_variantNN, and
# the render-state suffixes _bright/_mask/_plant are preserved from the source).
RECIPES: Dict[str, dict] = {
    # Palmview "sun-bleached" plaster: same tiles, +12% value, -25% saturation
    "wall02_bleached":        {"src": "wall02", "sat": 0.75, "val": 1.12},
    "wall03_bleached":        {"src": "wall03", "sat": 0.75, "val": 1.12},
    "wall04_bleached":        {"src": "wall04", "sat": 0.75, "val": 1.12},
    "wall08_bleached":        {"src": "wall08", "sat": 0.80, "val": 1.08},
    # Diner palette
    "floor_carpetblue01":     {"src": "floor_carpetred01", "hue": 215, "sat": 0.9, "val": 0.95},
    "floor_carpetgreen01":    {"src": "floor_carpetred01", "hue": 130, "sat": 0.7, "val": 0.9},
    "floor_checker01":        {"src": "wall_stone14_01", "checker": 0.35},
    "wall_panel_red02":       {"src": "wall_panel_blue02", "hue": 150, "sat": 1.1, "val": 1.1},
    "wall_panel_cream02":     {"src": "wall_panel_blue02", "sat": 0.15, "val": 1.9},
    "cornice_chrome01":       {"src": "cornice_grey01", "sat": 0.2, "val": 1.25},
    # worn variants (grime field sampled from wall_concrete05)
    "panel_shop01_worn":      {"src": "panel_shop01", "wear": 0.35, "wear_src": "wall_concrete05"},
    "wall_old_white01_worn":  {"src": "wall_old_white01", "wear": 0.30, "wear_src": "wall_concrete05"},
    "floor_concrete01_worn":  {"src": "floor_concrete01", "wear": 0.40, "wear_src": "floor_soil_02"},
    # emissive recolours (suffix kept => unlit)
    "lightsnake_01_1_red_bright":  {"src": "lightsnake_01_1_bright", "hue": 180},
    "lightsnake_01_1_pink_bright": {"src": "lightsnake_01_1_bright", "hue": 130},
    "window_04_cool_bright":       {"src": "window_04_bright", "hue": 170, "sat": 0.6},
}


def _load(name: str):
    from panda3d.core import PNMImage, TexturePool, Filename
    idx = sm_common.txo_index()
    if name in idx:
        path = idx[name]
    elif (DERIVED_DIR / f"{name}.txo").exists():
        path = DERIVED_DIR / f"{name}.txo"
    else:
        raise KeyError(f"no canonical or derived texture named {name}")
    tex = TexturePool.loadTexture(Filename.fromOsSpecific(str(path)))
    img = PNMImage()
    tex.store(img)
    return tex, img


def _apply(img, r: dict):
    from panda3d.core import PNMImage
    w, h = img.getXSize(), img.getYSize()
    hue = math.fmod(float(r.get("hue", 0.0)), 360.0) / 360.0
    sat = float(r.get("sat", 1.0))
    val = float(r.get("val", 1.0))
    out = PNMImage(img)
    if hue or sat != 1.0 or val != 1.0:
        for y in range(h):
            for x in range(w):
                c = img.getXel(x, y)
                hh, ss, vv = colorsys.rgb_to_hsv(c[0], c[1], c[2])
                hh = (hh + hue) % 1.0
                ss = min(1.0, ss * sat)
                vv = min(1.0, vv * val)
                out.setXel(x, y, *colorsys.hsv_to_rgb(hh, ss, vv))
    if r.get("wear"):
        _, grime = _load(r.get("wear_src", "wall_concrete05"))
        amt = float(r["wear"])
        gw, gh = grime.getXSize(), grime.getYSize()
        for y in range(h):
            for x in range(w):
                # sample the grime tile at a coarser frequency so it reads as
                # streaks/patches rather than per-texel noise
                g = grime.getXel((x * 2) % gw, (y * 2) % gh)
                lum = 0.299 * g[0] + 0.587 * g[1] + 0.114 * g[2]
                k = 1.0 - amt * (1.0 - lum)
                c = out.getXel(x, y)
                out.setXel(x, y, c[0] * k, c[1] * k, c[2] * k)
    if r.get("checker"):
        dark = float(r["checker"])
        res = PNMImage(w * 2, h * 2, img.getNumChannels())
        for y in range(h * 2):
            for x in range(w * 2):
                c = out.getXel(x % w, y % h)
                if ((x // w) + (y // h)) % 2:
                    c = (c[0] * (1 - dark), c[1] * (1 - dark), c[2] * (1 - dark))
                res.setXel(x, y, *c)
        out = res
    return out


def build(names: Optional[List[str]] = None) -> dict:
    sm_common.init_panda()
    from panda3d.core import Filename, Texture
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text("utf-8")) if MANIFEST.exists() else {}
    for name, r in RECIPES.items():
        if names and name not in names:
            continue
        src_tex, img = _load(r["src"])
        out = _apply(img, r)
        tex = Texture(name)
        tex.load(out)
        # keep the canonical sampler settings so the tile filters identically
        tex.setMinfilter(src_tex.getMinfilter()); tex.setMagfilter(src_tex.getMagfilter())
        tex.setWrapU(src_tex.getWrapU()); tex.setWrapV(src_tex.getWrapV())
        tex.setAnisotropicDegree(src_tex.getAnisotropicDegree())
        txo = DERIVED_DIR / f"{name}.txo"
        png = DERIVED_DIR / f"{name}.png"
        tex.setFilename(Filename.fromOsSpecific(str(txo)))
        tex.setFullpath(Filename.fromOsSpecific(str(txo)))
        tex.write(Filename.fromOsSpecific(str(txo)))
        out.write(Filename.fromOsSpecific(str(png)))
        manifest[name] = {"source": r["src"], "recipe": {k: v for k, v in r.items() if k != "src"},
                          "size": [out.getXSize(), out.getYSize()], "file": sm_common.rel(txo)}
        print(f"  {name:32s} <- {r['src']:28s} {out.getXSize()}x{out.getYSize()}")
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(dict(sorted(manifest.items())), indent=2) + "\n", "utf-8")
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("names", nargs="*")
    a = ap.parse_args(argv)
    if a.list:
        for k, v in RECIPES.items():
            print(f"{k:32s} <- {v}")
        return 0
    build(a.names or None)
    print(f"manifest -> {sm_common.rel(MANIFEST)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
