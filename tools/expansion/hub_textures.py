#!/usr/bin/env python3
"""Derived ground textures for the map-conformant hubs (hub_builder.py).

The canonical Lawford streets are textured from the sector palette atlas
(``textures_cc_scene_lawford2_palette_3cmlc_1``: a 516x566 px asphalt block,
a desert-rock block, ...), which cannot be tiled with ``repeat`` wrapping.
The recipes below cut those canonical blocks out into standalone tiles and
make them seamless (mirror-free offset cross-fade, so the painterly noise is
preserved), plus a few value/hue variants for large-area variation.  Same
conventions as ``texture_variants.py`` (whose ``_load``/``_apply`` are
reused); output goes to ``data/textures/world/derived/`` with its own
manifest ``data/expansion/hub_textures.json`` (the shared ``textures.json``
is owned by texture_variants.py).

Usage::

    python3 tools/expansion/hub_textures.py          # build all (idempotent, ~5 s)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sm_common  # noqa: E402
import texture_variants as tv  # noqa: E402

MANIFEST = sm_common.EXPANSION_DIR / "hub_textures.json"
ATLAS = "textures_cc_scene_lawford2_palette_3cmlc_1"

# name -> recipe (texture_variants recipe keys + ``seamless`` + ``size``)
RECIPES: Dict[str, dict] = {
    # canonical asphalt block (atlas 0..516 x 0..566), ~8 texel/unit
    "asphalt01":      {"src": ATLAS, "crop": [8, 8, 256, 256], "seamless": True},
    "asphalt02":      {"src": ATLAS, "crop": [250, 300, 256, 256], "seamless": True, "val": 0.88},
    "asphalt03":      {"src": ATLAS, "crop": [600, 10, 256, 256], "seamless": True, "val": 1.06, "sat": 0.8},
    # desert rock block (atlas 0..298 x 568..790)
    "rock_desert01":  {"src": ATLAS, "crop": [10, 572, 200, 200], "seamless": True, "size": 128},
    "rock_desert02":  {"src": "rock_desert01", "hue": -8, "val": 0.82, "sat": 1.1},
    # sand variants (canonical floor_sand01)
    "sand_dune01":    {"src": "floor_sand01", "val": 0.95, "hue": -3, "sat": 1.04},
    "sand_beach01":   {"src": "floor_sand01", "val": 1.14, "sat": 0.7},
    # water (derived pool water -> deep sea)
    "water_sea01":    {"src": "water_pool01", "val": 0.72, "sat": 1.15, "hue": 8},
    # grass variant for verges
    "grass_dry01":    {"src": "floor_grass02", "hue": -28, "sat": 0.75, "val": 0.92},
}


def _seamless(img):
    """Offset cross-fade: blend the tile with itself rolled by half its size,
    weighted by distance to the border, so opposite edges match."""
    from panda3d.core import PNMImage
    w, h = img.getXSize(), img.getYSize()
    out = PNMImage(w, h, 3)
    hx, hy = w // 2, h // 2
    for y in range(h):
        wy = min(y, h - 1 - y) / hy
        for x in range(w):
            wx = min(x, w - 1 - x) / hx
            a = min(1.0, min(wx, wy) * 2.2)        # 0 at the border, 1 inside
            c0 = img.getXel(x, y)
            c1 = img.getXel((x + hx) % w, (y + hy) % h)
            out.setXel(x, y, c0[0] * a + c1[0] * (1 - a), c0[1] * a + c1[1] * (1 - a), c0[2] * a + c1[2] * (1 - a))
    return out


def build(names: Optional[List[str]] = None, force: bool = False) -> dict:
    sm_common.init_panda()
    from panda3d.core import Filename, Texture, PNMImage
    tv.DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text("utf-8")) if MANIFEST.exists() else {}
    for name, r in RECIPES.items():
        if names and name not in names:
            continue
        txo = tv.DERIVED_DIR / f"{name}.txo"
        if txo.exists() and not force and manifest.get(name, {}).get("recipe") == {k: v for k, v in r.items() if k != "src"}:
            continue
        src_tex, img = tv._load(r["src"])
        out = tv._apply(img, {k: v for k, v in r.items() if k not in ("seamless", "size")})
        if r.get("size") and out.getXSize() != r["size"]:
            sm = PNMImage(r["size"], r["size"], out.getNumChannels())
            sm.gaussianFilterFrom(1.0, out)
            out = sm
        if r.get("seamless"):
            out = _seamless(out)
        tex = Texture(name)
        tex.load(out)
        tex.setMinfilter(Texture.FT_linear_mipmap_linear)
        tex.setMagfilter(Texture.FT_linear)
        tex.setWrapU(Texture.WM_repeat)
        tex.setWrapV(Texture.WM_repeat)
        tex.setFilename(Filename.fromOsSpecific(str(txo)))
        tex.setFullpath(Filename.fromOsSpecific(str(txo)))
        tex.write(Filename.fromOsSpecific(str(txo)))
        out.write(Filename.fromOsSpecific(str(txo.with_suffix(".png"))))
        manifest[name] = {"source": r["src"], "recipe": {k: v for k, v in r.items() if k != "src"},
                          "size": [out.getXSize(), out.getYSize()], "file": sm_common.rel(txo)}
        print(f"  {name:20s} <- {r['src']:44s} {out.getXSize()}x{out.getYSize()}")
    MANIFEST.write_text(json.dumps(dict(sorted(manifest.items())), indent=2) + "\n", "utf-8")
    return manifest


if __name__ == "__main__":
    build(sys.argv[1:] or None, force="--force" in sys.argv)
