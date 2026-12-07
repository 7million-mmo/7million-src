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
* ``crop``     cut one painted element out of a canonical palette atlas
               (``[x, y, w, h]`` in image pixels, top-left origin) — the street
               kit's cars, palm fronds, traffic-light lens and signs are all
               canonical atlas art re-cut into standalone tiles
* ``tint``     colourise: keep the source's luminance detail, re-colour it to
               an rgb target (car/bench/hydrant paint from a canonical metal)
* ``stripes``  alternate bands of the tile tinted toward a colour (awnings)
* ``alpha_lum`` derive an alpha channel from luminance (``[lo, hi]`` ramp);
               used with the ``_plant`` suffix (dual alpha) for foliage
* ``flatten``  composite an alpha atlas cut-out over a solid rgb background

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
    # ---- kit_lawford_street (tools/expansion/kits_street.py) -------------
    # canonical vehicle sheets (the parked cars baked into the Lawford shards)
    "car_wagon_tan01":        {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [338, 852, 256, 128]},
    "car_wagon_teal01":       {"src": "car_wagon_tan01", "hue": 150, "sat": 0.9},
    "car_wagon_red01":        {"src": "car_wagon_tan01", "hue": -35, "sat": 1.5, "val": 0.95},
    "car_suv_silver01":       {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [598, 852, 256, 128]},
    "car_suv_black01":        {"src": "car_suv_silver01", "val": 0.42},
    "car_truck_red01":        {"src": "textures_cc_scene_lawford2_palette_3cmlc_2", "crop": [0, 0, 256, 128]},
    "car_truck_blue01":       {"src": "car_truck_red01", "hue": 220, "sat": 0.8},
    # palm frond: the bright canonical frond tile, alpha from its luminance
    "palm_frond01_plant":     {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [750, 363, 32, 64],
                               "alpha_lum": [0.04, 0.12], "alpha_shape": "frond"},
    "palm_bark02":            {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [814, 362, 32, 64]},
    # emissive lens / globe from the canonical traffic-light lamp
    "lamp_lens01_bright":     {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [518, 460, 64, 64]},
    "lamp_lens01_red_bright": {"src": "lamp_lens01_bright", "hue": -45, "sat": 2.5},
    "lamp_lens01_green_bright": {"src": "lamp_lens01_bright", "hue": 75, "sat": 2.5},
    # signs (canonical atlas art)
    "sign_parking01":         {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [936, 522, 64, 64]},
    "sign_poker01":           {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [196, 985, 128, 32]},
    "sign_nevada01":          {"src": "textures_cc_scene_lawford2_palette_3cmlc_1", "crop": [848, 362, 128, 128]},
    "billboard_palmview01":   {"src": "textures_cc_scene_lawford2_palette_4amlc_1", "crop": [224, 0, 256, 64],
                               "flatten": [0.96, 0.93, 0.84]},
    # paints (colourised canonical metal) + awning fabric + tinted glass
    "paint_red01":            {"src": "ship_metal_hull01", "tint": [0.72, 0.12, 0.10]},
    "paint_blue01":           {"src": "ship_metal_hull01", "tint": [0.16, 0.30, 0.62]},
    "paint_green01":          {"src": "ship_metal_hull01", "tint": [0.13, 0.30, 0.20]},
    "paint_yellow01":         {"src": "ship_metal_hull01", "tint": [0.90, 0.70, 0.16]},
    "paint_cream01":          {"src": "ship_metal_hull01", "tint": [0.90, 0.85, 0.72]},
    "awning_stripe_red01":    {"src": "wall_old_white01", "stripes": {"period": 8, "tint": [0.78, 0.10, 0.12]}},
    "awning_stripe_green01":  {"src": "wall_old_white01", "stripes": {"period": 8, "tint": [0.10, 0.45, 0.30]}},
    "awning_stripe_blue01":   {"src": "wall_old_white01", "stripes": {"period": 8, "tint": [0.15, 0.35, 0.70]}},
    "water_pool01":           {"src": "textures_cc_scene_lawford2_palette_3cmlc_2", "crop": [782, 2, 128, 128]},
    "glass_tint01":           {"src": "panel_window01", "hue": 200, "sat": 0.4, "val": 0.42, "tint": [0.30, 0.38, 0.44]},
}

# ---- procedural building facades (tools/expansion/facades.py) ------------
# Windows, doors, shopfronts and cladding re-cut from the canonical sector
# atlases (the art the original baked facades use), plus plaster tints and
# roof variants.  Build only these with:
#   python3 tools/expansion/texture_variants.py --facades
_CUR = "textures_cc_scene_curam_palette_3cmlc_1"
_ST1 = "textures_cc_scene_stimato_palette_3cmlc_1"
_ST2 = "textures_cc_scene_stimato_palette_3cmlc_2"
_ST3 = "textures_cc_scene_stimato_palette_3cmlc_3"
_LW1 = "textures_cc_scene_lawford2_palette_3cmlc_1"
_LW2 = "textures_cc_scene_lawford2_palette_3cmlc_2"
FACADE_RECIPES: Dict[str, dict] = {
    # Curam (brick/timber market town)
    "fac_win_sash_bright":     {"src": _CUR, "crop": [586, 64, 76, 128]},     # lit sash window, dark timber surround
    "fac_win_sash":            {"src": _CUR, "crop": [586, 64, 76, 128], "val": 0.45, "sat": 0.6},
    "fac_shop_pub_bright":     {"src": _CUR, "crop": [2, 778, 126, 124]},     # pub bay window, warm interior
    "fac_brick_red":           {"src": _CUR, "crop": [802, 2, 128, 128]},
    "fac_brick_grey":          {"src": _CUR, "crop": [0, 908, 256, 96]},
    "fac_corr_blue":           {"src": _CUR, "crop": [666, 2, 64, 248]},
    "fac_corr_white":          {"src": _CUR, "crop": [736, 2, 62, 248]},
    "fac_corr_teal":           {"src": _CUR, "crop": [934, 2, 60, 146]},
    "fac_door_maroon":         {"src": _CUR, "crop": [518, 692, 128, 126]},
    "fac_door_shop":           {"src": _CUR, "crop": [782, 692, 128, 126]},
    "fac_door_red":            {"src": _CUR, "crop": [914, 692, 64, 126]},
    "fac_door_wood":           {"src": _CUR, "crop": [650, 824, 64, 126]},
    "fac_door_stained":        {"src": _CUR, "crop": [852, 824, 64, 126]},
    "fac_win_curtain_bright":  {"src": _CUR, "crop": [720, 824, 62, 126], "val": 1.1},
    "fac_panel_teal":          {"src": _CUR, "crop": [518, 954, 256, 56]},
    "fac_win_grid":            {"src": _CUR, "crop": [778, 954, 62, 64]},
    # Stimato (Mediterranean): 32x64 window / shutter tiles, 64x128 bays
    "fac_shutter_green":       {"src": _ST3, "crop": [238, 602, 32, 64]},
    "fac_win_white":           {"src": _ST3, "crop": [336, 602, 32, 64]},
    "fac_win_lit_bright":      {"src": _ST3, "crop": [372, 602, 32, 64]},
    "fac_shutter_teal":        {"src": _ST3, "crop": [408, 602, 32, 64]},
    "fac_shutter_brown":       {"src": _ST3, "crop": [444, 602, 32, 64]},
    "fac_win_curtain":         {"src": _ST3, "crop": [516, 602, 32, 64]},
    "fac_win_grey":            {"src": _ST3, "crop": [552, 602, 32, 64]},
    "fac_win_blue":            {"src": _ST3, "crop": [588, 602, 32, 64]},
    "fac_win_blind_bright":    {"src": _ST3, "crop": [660, 602, 32, 64]},
    "fac_shutter_red":         {"src": _ST3, "crop": [696, 602, 32, 64]},
    "fac_shutter_blue":        {"src": _ST3, "crop": [732, 602, 32, 64]},
    "fac_arch_orange":         {"src": _ST3, "crop": [210, 2, 64, 128]},
    "fac_door_green_arch":     {"src": _ST3, "crop": [147, 135, 126, 126]},
    "fac_door_green_panel":    {"src": _ST3, "crop": [280, 135, 126, 126]},
    "fac_win_arch_dark":       {"src": _ST3, "crop": [2, 266, 126, 128]},
    "fac_win_arch_white":      {"src": _ST3, "crop": [134, 266, 126, 128]},
    "fac_door_arch_wood":      {"src": _ST3, "crop": [662, 266, 62, 128]},
    "fac_win_louvre":          {"src": _ST3, "crop": [730, 266, 64, 128]},
    "fac_win_tall_bright":     {"src": _ST3, "crop": [798, 266, 64, 128]},
    "fac_win_green_frame":     {"src": _ST3, "crop": [866, 266, 64, 128]},
    "fac_win_ornate":          {"src": _ST3, "crop": [934, 266, 64, 128]},
    "fac_win_blue_frame":      {"src": _ST3, "crop": [940, 134, 62, 126]},
    "fac_shop_yellow_bright":  {"src": _ST1, "crop": [2, 896, 128, 110]},
    "fac_shop_black":          {"src": _ST2, "crop": [648, 528, 128, 124]},
    "fac_door_barn":           {"src": _ST2, "crop": [522, 790, 128, 126]},
    "fac_win_dark_strip":      {"src": _ST2, "crop": [406, 920, 136, 76]},
    "fac_metal_rivet":         {"src": _ST2, "crop": [832, 922, 140, 72]},
    # Lawford (Strip / desert)
    "fac_glass_blue":          {"src": _LW1, "crop": [300, 568, 224, 128]},
    "fac_arcade_classic":      {"src": _LW1, "crop": [534, 623, 230, 80]},
    "fac_casino_panels":       {"src": _LW1, "crop": [300, 722, 256, 124]},
    "fac_win_grid_lit_bright": {"src": _LW1, "crop": [824, 600, 190, 122]},
    "fac_roller_door":         {"src": _LW1, "crop": [862, 732, 124, 124]},
    "fac_ac_grille":           {"src": _LW1, "crop": [534, 562, 48, 30]},
    "fac_glass_green_bright":  {"src": _LW1, "crop": [4, 854, 64, 122]},
    "fac_motel_window":        {"src": _LW2, "crop": [70, 134, 62, 118]},
    "fac_win_amber_bright":    {"src": _LW2, "crop": [4, 136, 62, 120]},
    "fac_stripes_red":         {"src": _LW2, "crop": [264, 134, 112, 50]},
    "fac_panel_blue":          {"src": _LW2, "crop": [380, 134, 256, 48]},
    "fac_win_orange_bright":   {"src": _LW2, "crop": [546, 278, 126, 62]},
    "fac_glass_dark":          {"src": _LW2, "crop": [678, 278, 100, 62]},
    "fac_siding_white":        {"src": _LW2, "crop": [783, 278, 64, 62]},
    "fac_motel_doors":         {"src": _LW2, "crop": [0, 277, 256, 50]},
    "fac_bulbs_bright":        {"src": _LW2, "crop": [646, 344, 256, 16]},
    # plaster tints (keep the canonical plaster grain) and roof variants
    "fac_plaster_ochre":       {"src": "wall_old_white01", "tint": [0.86, 0.66, 0.36]},
    "fac_plaster_sage":        {"src": "wall_old_white01", "tint": [0.62, 0.70, 0.52]},
    "fac_plaster_rose":        {"src": "wall_old_white01", "tint": [0.88, 0.62, 0.58]},
    "fac_plaster_cream":       {"src": "wall_old_white01", "tint": [0.92, 0.86, 0.70]},
    "fac_plaster_sky":         {"src": "wall_old_white01", "tint": [0.62, 0.74, 0.82]},
    "fac_plaster_terra":       {"src": "wall_old_white01", "tint": [0.80, 0.46, 0.30]},
    "fac_roof_slate":          {"src": "roof06", "sat": 0.12, "val": 0.62, "tint": [0.36, 0.38, 0.42]},
    "fac_roof_brown":          {"src": "roof06", "tint": [0.46, 0.30, 0.20]},
    "fac_roof_flat":           {"src": "floor_concrete01", "val": 0.85, "wear": 0.35, "wear_src": "floor_soil_02"},
    "fac_neon_gold_bright":    {"src": "lightband_2_bright", "hue": 230, "sat": 0.9},
    "fac_neon_blue_bright":    {"src": "lightband_2_bright", "hue": 100},
    "fac_neon_pink_bright":    {"src": "lightband_2_bright", "hue": 200},
}
RECIPES.update(FACADE_RECIPES)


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
    if r.get("crop"):
        cx, cy, cw, ch = (int(v) for v in r["crop"])
        sub = PNMImage(cw, ch, img.getNumChannels())
        sub.copySubImage(img, 0, 0, cx, cy, cw, ch)
        img = sub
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
    if r.get("tint"):
        tr, tg, tb = (float(v) for v in r["tint"])
        lums = [0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
                for c in (out.getXel(x, y) for y in range(h) for x in range(w))]
        mean = max(1e-3, sum(lums) / len(lums))
        for y in range(h):
            for x in range(w):
                k = lums[y * w + x] / mean
                out.setXel(x, y, min(1.0, tr * k), min(1.0, tg * k), min(1.0, tb * k))
    if r.get("stripes"):
        st = r["stripes"]
        per = int(st.get("period", 8))
        tr, tg, tb = (float(v) for v in st["tint"])
        for y in range(h):
            for x in range(w):
                if (x // per) % 2 == 0:
                    c = out.getXel(x, y)
                    lum = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
                    out.setXel(x, y, min(1.0, tr * lum * 1.15), min(1.0, tg * lum * 1.15), min(1.0, tb * lum * 1.15))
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
    if r.get("alpha_lum"):
        lo, hi = (float(v) for v in r["alpha_lum"])
        res = PNMImage(w, h, 4)
        for y in range(h):
            for x in range(w):
                c = out.getXel(x, y)
                lum = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
                a = min(1.0, max(0.0, (lum - lo) / max(1e-4, hi - lo)))
                if r.get("alpha_shape") == "frond":
                    a *= _frond_mask(x, y, w, h)
                res.setXel(x, y, *c)
                res.setAlpha(x, y, a)
        out = res
    if r.get("flatten"):
        br, bg, bb = (float(v) for v in r["flatten"])
        res = PNMImage(w, h, 3)
        for y in range(h):
            for x in range(w):
                c = out.getXel(x, y)
                a = out.getAlpha(x, y) if out.hasAlpha() else 1.0
                res.setXel(x, y, c[0] * a + br * (1 - a), c[1] * a + bg * (1 - a), c[2] * a + bb * (1 - a))
        out = res
    return out


def _frond_mask(x: int, y: int, w: int, h: int) -> float:
    """Pinnate palm-frond silhouette (tip at the top of the tile, stem at the
    bottom): a lens-shaped outline cut into ~11 swept-back leaflets each side,
    so the canonical frond tile reads as separate leaflets under dual alpha."""
    u = (x + 0.5) / w * 2.0 - 1.0          # -1..1 across
    v = 1.0 - (y + 0.5) / h                # 0 = stem end, 1 = tip
    hw = 0.98 * math.sin(math.pi * min(1.0, 0.08 + 0.92 * v) ** 0.85)
    au = abs(u)
    if au > hw:
        return 0.0
    if au < 0.10:                           # rachis (spine)
        return 1.0
    phase = (v * 11.0 - au * 1.6) % 1.0     # leaflets sweep toward the tip
    return 1.0 if phase < 0.62 else 0.0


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
    ap.add_argument("--facades", action="store_true", help="build only the facade recipes (FACADE_RECIPES)")
    ap.add_argument("names", nargs="*")
    a = ap.parse_args(argv)
    if a.facades:
        a.names = list(FACADE_RECIPES)
    if a.list:
        for k, v in RECIPES.items():
            print(f"{k:32s} <- {v}")
        return 0
    build(a.names or None)
    print(f"manifest -> {sm_common.rel(MANIFEST)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
