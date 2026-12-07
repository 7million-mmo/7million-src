#!/usr/bin/env python3
"""Extract reusable props from the canonical baked exterior shards.

All shipped exterior geometry lives in per-chunk shards
``data/scenes/<sector>/__optimized__/static_<code>_<Kind>_N.bam.pz`` (Kinds
NoBlend / Alpha / Mask / Plant / Shadow).  There are no standalone props, so
this tool recovers them:

1. **load** every shard of a sector into flat numpy arrays (positions,
   normals, colours, uvs, triangles) while remembering the source Geom's
   vertex format and ``RenderState`` (texture + transparency attribs),
2. **connected components**: vertices are welded by quantised position
   (1 cm) across *all* shards/kinds, so a palm trunk (NoBlend) and its fronds
   (Plant) stay separate components but share a cluster below,
3. **clusters**: "small" components (footprint < ``SMALL_XY``) whose 3-D
   bounding boxes touch are merged; big components (terrain, buildings)
   never merge,
4. **export** a chosen cluster as a standalone ``.bam``: re-centred to
   origin-at-floor-centre, optionally rotated so its front faces -Y, original
   vertex format / colours / normals / uvs and the *original* GeomState kept
   (so Alpha/Mask/Plant/Shadow transparency and the texture basename that
   ``Model.fixupRenderState`` keys on are identical), textures copied next to
   it, plus a StaticModel ``.ini`` and a manifest entry.

Subcommands::

    python3 tools/expansion/extract_canonical.py analyze <sector> [--sheet OUT.png] [--json OUT.json]
    python3 tools/expansion/extract_canonical.py extract           # PROPS table -> kit_canonical
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sm_common  # noqa: E402
from sm_common import REPO_ROOT, SCENES_DIR, rel  # noqa: E402

OUT_DIR = REPO_ROOT / "data" / "models" / "world" / "outdoor" / "kit_canonical"
MANIFEST = REPO_ROOT / "data" / "expansion" / "kits" / "kit_canonical.json"
KIT_NAME = "kit_canonical"

WELD_Q = 0.01          # vertex weld quantum (units)
SMALL_XY = 14.0        # components with a larger footprint are "structure", never merged
TOUCH_EPS = 0.12       # bbox gap still counted as touching when clustering
MERGE_FRAC = 0.35      # footprint overlap (of the smaller box) needed to merge two components
_SHARD_RE = re.compile(r"static_([0-9a-f]{8})_(NoBlend|Alpha|Mask|Plant|Shadow)(?:_(\d+))?\.bam")


# --------------------------------------------------------------------------
# loading
# --------------------------------------------------------------------------

@dataclass
class GeomRec:
    shard: str           # repo-relative shard path
    kind: str
    code: str
    node: str
    gi: int
    state: object        # panda RenderState
    fmt: object          # panda GeomVertexFormat
    vdata_key: int       # index into Scene.vdatas
    tris: np.ndarray     # (M,3) row indices into the vdata


@dataclass
class VData:
    cols: Dict[str, np.ndarray]   # column name -> (N,k) float array
    fmt: object


class Scene:
    def __init__(self, sector: str):
        self.sector = sector
        self.geoms: List[GeomRec] = []
        self.vdatas: List[VData] = []


def _read_vdata(vdata) -> VData:
    from panda3d.core import GeomVertexReader
    fmt = vdata.getFormat()
    n = vdata.getNumRows()
    cols = {}
    for ai in range(fmt.getNumArrays()):
        af = fmt.getArray(ai)
        for ci in range(af.getNumColumns()):
            col = af.getColumn(ci)
            name = col.getName().getName()
            k = col.getNumComponents()
            r = GeomVertexReader(vdata, name)
            arr = np.empty((n, 4), dtype=np.float64)
            for i in range(n):
                v = r.getData4f()
                arr[i] = (v[0], v[1], v[2], v[3])
            cols[name] = arr[:, :max(k, 1)] if name != "color" else arr
    return VData(cols, fmt)


def shard_files(sector: str) -> List[Path]:
    d = SCENES_DIR / sector / "__optimized__"
    out = []
    for p in sorted(d.glob("static_*.bam*")):
        if p.name.endswith(".bam") and (d / (p.name + ".pz")).exists():
            continue
        if _SHARD_RE.match(p.name):
            out.append(p)
    return out


def load_scene(sector: str) -> Scene:
    base = sm_common.init_panda()
    from panda3d.core import Filename
    sc = Scene(sector)
    for f in shard_files(sector):
        m = _SHARD_RE.match(f.name)
        code, kind = m.group(1), m.group(2)
        np_ = base.loader.loadModel(Filename.fromOsSpecific(str(f)), noCache=True)
        for gnp in np_.findAllMatches("**/+GeomNode"):
            mat = gnp.getMat(np_)
            if not mat.almostEqual(mat.identMat()):
                raise RuntimeError(f"{f}: non-identity transform on {gnp}")
            node = gnp.node()
            vkeys: Dict[int, int] = {}
            for gi in range(node.getNumGeoms()):
                g = node.getGeom(gi)
                vd = g.getVertexData()
                key = vd.this  # C++ pointer: geoms of one node share their vdata
                if key not in vkeys:
                    vkeys[key] = len(sc.vdatas)
                    sc.vdatas.append(_read_vdata(vd))
                tris = []
                for pi in range(g.getNumPrimitives()):
                    prim = g.getPrimitive(pi).decompose()
                    for t in range(prim.getNumPrimitives()):
                        s = prim.getPrimitiveStart(t)
                        tris.append((prim.getVertex(s), prim.getVertex(s + 1), prim.getVertex(s + 2)))
                if not tris:
                    continue
                sc.geoms.append(GeomRec(rel(f), kind, code, node.getName(), gi, node.getGeomState(gi),
                                        vd.getFormat(), vkeys[key], np.asarray(tris, dtype=np.int64)))
        np_.removeNode()
    return sc


# --------------------------------------------------------------------------
# components + clusters
# --------------------------------------------------------------------------

def components(sc: Scene):
    """Return (tri_table, comp_of_tri, comps).  tri_table rows are
    (geom_index, tri_index); comps is a list of dict stats."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    # global vertex ids per vdata
    offs = []
    allpos = []
    o = 0
    for vd in sc.vdatas:
        offs.append(o)
        p = vd.cols["vertex"][:, :3]
        allpos.append(p)
        o += len(p)
    allpos = np.concatenate(allpos)
    q = np.round(allpos / WELD_Q).astype(np.int64)
    _, weld = np.unique(q, axis=0, return_inverse=True)
    weld = weld.ravel()
    tri_g, tri_i, tv = [], [], []
    for gidx, g in enumerate(sc.geoms):
        t = g.tris + offs[g.vdata_key]
        tv.append(weld[t])
        tri_g.append(np.full(len(t), gidx))
        tri_i.append(np.arange(len(t)))
    tv = np.concatenate(tv)
    tri_g = np.concatenate(tri_g)
    tri_i = np.concatenate(tri_i)
    nv = weld.max() + 1
    rows = np.concatenate([tv[:, 0], tv[:, 1]])
    cols = np.concatenate([tv[:, 1], tv[:, 2]])
    adj = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(nv, nv))
    ncomp, lab = connected_components(adj, directed=False)
    comp_of_tri = lab[tv[:, 0]]
    # stats
    tri_pos = np.empty((len(tv), 3, 3))
    for gidx, g in enumerate(sc.geoms):
        sel = tri_g == gidx
        p = sc.vdatas[g.vdata_key].cols["vertex"][:, :3]
        tri_pos[sel] = p[g.tris[tri_i[sel]]]
    used = np.unique(comp_of_tri)
    remap = -np.ones(ncomp, dtype=np.int64)
    remap[used] = np.arange(len(used))
    comp_of_tri = remap[comp_of_tri]
    flat = tri_pos.reshape(-1, 3)
    cid = np.repeat(comp_of_tri, 3)
    mn = np.full((len(used), 3), np.inf)
    mx = np.full((len(used), 3), -np.inf)
    np.minimum.at(mn, cid, flat)
    np.maximum.at(mx, cid, flat)
    ntri = np.bincount(comp_of_tri, minlength=len(used))
    return (tri_g, tri_i, tri_pos), comp_of_tri, mn, mx, ntri


def clusters(sc: Scene):
    (tri_g, tri_i, tri_pos), cot, mn, mx, ntri = components(sc)
    ext = mx - mn
    small = np.maximum(ext[:, 0], ext[:, 1]) < SMALL_XY
    idx = np.nonzero(small)[0]
    # union small comps whose boxes touch
    parent = {int(i): int(i) for i in idx}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    order = idx[np.argsort(mn[idx, 0])]
    active: List[int] = []
    for i in order:
        i = int(i)
        active = [j for j in active if mx[j, 0] + TOUCH_EPS >= mn[i, 0]]
        for j in active:
            if _should_merge(mn[i], mx[i], mn[j], mx[j]):
                ra, rb = find(i), find(j)
                if ra != rb:
                    parent[ra] = rb
        active.append(i)
    groups: Dict[int, List[int]] = {}
    for i in idx:
        groups.setdefault(find(int(i)), []).append(int(i))
    out = []
    for root, comps in groups.items():
        cmn = mn[comps].min(axis=0)
        cmx = mx[comps].max(axis=0)
        sel = np.isin(cot, comps)
        kinds = sorted({sc.geoms[g].kind for g in np.unique(tri_g[sel])})
        texs = sorted({_tex_name(sc.geoms[g].state) or "-" for g in np.unique(tri_g[sel])})
        codes = sorted({sc.geoms[g].code for g in np.unique(tri_g[sel])})
        out.append({"comps": comps, "min": cmn.tolist(), "max": cmx.tolist(), "tris": int(sel.sum()),
                    "kinds": kinds, "textures": texs, "codes": codes})
    return out, (tri_g, tri_i, cot)


def _should_merge(amn, amx, bmn, bmx) -> bool:
    """Two small components belong to one prop when their XY footprints
    overlap by >= MERGE_FRAC of the smaller footprint (trunk inside canopy,
    sign on its post) and they touch in Z.  Mere side-by-side contact (a
    fountain next to a flower bed) does not merge."""
    if amn[2] > bmx[2] + TOUCH_EPS or bmn[2] > amx[2] + TOUCH_EPS:
        return False
    ox = min(amx[0], bmx[0]) - max(amn[0], bmn[0]) + TOUCH_EPS
    oy = min(amx[1], bmx[1]) - max(amn[1], bmn[1]) + TOUCH_EPS
    if ox <= 0 or oy <= 0:
        return False
    a = max(amx[0] - amn[0], 0.2) * max(amx[1] - amn[1], 0.2)
    b = max(bmx[0] - bmn[0], 0.2) * max(bmx[1] - bmn[1], 0.2)
    return ox * oy >= MERGE_FRAC * min(a, b)


def _tex_name(state) -> Optional[str]:
    from panda3d.core import TextureAttrib
    ta = state.getAttrib(TextureAttrib)
    if ta and ta.getTexture():
        return ta.getTexture().getFilename().getBasenameWoExtension()
    return None


def _tex_path(state) -> Optional[Path]:
    from panda3d.core import TextureAttrib
    ta = state.getAttrib(TextureAttrib)
    if ta and ta.getTexture():
        return Path(ta.getTexture().getFullpath().toOsSpecific())
    return None


# --------------------------------------------------------------------------
# building a standalone model from a cluster
# --------------------------------------------------------------------------

def build_node(sc: Scene, tri_g, tri_i, tri_sel: np.ndarray, origin=(0.0, 0.0, 0.0), heading: float = 0.0,
               neutralize: float = 0.0, name: str = "prop", drop_kinds: Sequence[str] = ()):
    """GeomNode holding the selected triangles (boolean mask over the global
    tri table), translated by -origin then rotated by ``heading`` degrees
    about Z.  ``neutralize`` in [0,1] flattens baked light/shadow: colours are
    pulled toward the cluster's mean luminance (direction-dependent shading
    such as a dark shadow side is reduced) while hue is preserved."""
    from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexWriter)
    c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
    org = np.asarray(origin, dtype=np.float64)
    gn = GeomNode(name)
    gsel = np.unique(tri_g[tri_sel])
    # mean luminance over the cluster (for neutralize)
    lum_all = []
    for gidx in gsel:
        g = sc.geoms[gidx]
        vd = sc.vdatas[g.vdata_key]
        if "color" in vd.cols:
            rows = np.unique(g.tris[tri_i[tri_sel & (tri_g == gidx)]])
            col = vd.cols["color"][rows, :3]
            lum_all.append((col * np.array([0.299, 0.587, 0.114])).sum(axis=1))
    with np.errstate(all="ignore"):   # Accelerate BLAS emits spurious FP warnings
        mean_lum = float(np.nanmedian(np.concatenate(lum_all))) if lum_all else 0.5
    for gidx in gsel:
        g = sc.geoms[gidx]
        if g.kind in drop_kinds:
            continue
        vd = sc.vdatas[g.vdata_key]
        tris = g.tris[tri_i[tri_sel & (tri_g == gidx)]]
        rows, inv = np.unique(tris, return_inverse=True)
        inv = inv.reshape(-1, 3)
        out = GeomVertexData(name, g.fmt, Geom.UHStatic)
        out.setNumRows(len(rows))
        for cname, arr in vd.cols.items():
            a = arr[rows].copy()
            if cname == "vertex":
                p = a[:, :3] - org
                a[:, 0], a[:, 1], a[:, 2] = c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1], p[:, 2]
            elif cname == "normal":
                n = a[:, :3].copy()
                a[:, 0], a[:, 1] = c * n[:, 0] - s * n[:, 1], s * n[:, 0] + c * n[:, 1]
            elif cname == "color" and neutralize > 0:
                lum = np.maximum((a[:, :3] * np.array([0.299, 0.587, 0.114])).sum(axis=1), 1e-3)
                f = (mean_lum / lum) ** neutralize
                a[:, :3] = np.clip(a[:, :3] * f[:, None], 0, 1)
            w = GeomVertexWriter(out, cname)
            k = a.shape[1]
            for r in a:
                if k >= 4:
                    w.addData4f(r[0], r[1], r[2], r[3])
                elif k == 3:
                    w.addData3f(r[0], r[1], r[2])
                elif k == 2:
                    w.addData2f(r[0], r[1])
                else:
                    w.addData1f(r[0])
        prim = GeomTriangles(Geom.UHStatic)
        for t in inv:
            prim.addVertices(int(t[0]), int(t[1]), int(t[2]))
        geom = Geom(out)
        geom.addPrimitive(prim)
        gn.addGeom(geom, g.state)
    return gn


# --------------------------------------------------------------------------
# prop table (bounding boxes found with ``analyze`` + visual review of the
# candidate contact sheets; see docs in the module header)
# --------------------------------------------------------------------------

PLACEMENTS = ("sidewalk", "plaza", "park", "parking", "roadside", "desert", "waterfront", "shopfront", "building")
SECTORS = {"lawford2": "cc_scene_lawford2", "curam": "cc_scene_curam", "stimato": "cc_scene_stimato"}


@dataclass
class P:
    name: str
    sector: str                      # key of SECTORS
    box: List[float]                 # world bbox (min xyz, max xyz) of the source cluster
    placement: str                   # comma list of PLACEMENTS
    coll: str = "none"               # none | box | trunk (thin post at origin)
    align: str = "auto"              # auto | none | x | y   (long axis; front faces -Y)
    heading: float = 0.0             # extra rotation after alignment
    neutralize: float = 0.35         # baked-light flattening, see build_node
    drop_flat: bool = False          # drop ground-hugging decals (parking lines)
    min_tris: int = 0                # drop stray components smaller than this
    category: str = ""               # filled from the name when empty


PROPS: List[P] = [
    P("palm_tall", "lawford2", [-135.0, 221.93, -0.05, -128.23, 229.55, 15.17], "park,sidewalk,roadside", coll="trunk"),  # 228 tris
    P("palm_slim", "lawford2", [-275.37, 13.3, -0.09, -263.27, 24.73, 31.86], "park,sidewalk,roadside", coll="trunk"),  # 209 tris
    P("palm_double", "lawford2", [-174.6, 251.85, -0.2, -161.58, 274.88, 23.43], "park,plaza", coll="trunk"),  # 484 tris
    P("palm_curved", "lawford2", [-174.42, 297.08, -0.2, -161.84, 309.82, 23.43], "park,plaza", coll="trunk"),  # 242 tris
    P("palm_grass_bed", "lawford2", [-76.98, 49.93, -1.11, -60.93, 66.05, 15.17], "park,plaza", coll="box"),  # 1263 tris
    P("palm_with_shrub", "lawford2", [-5.07, 145.23, -0.05, 4.34, 152.0, 15.17], "park,sidewalk", coll="trunk"),  # 416 tris
    P("bush_fan", "lawford2", [-86.14, 177.58, -1.11, -76.42, 187.3, 4.11], "park,plaza,shopfront", coll="none"),  # 207 tris
    P("bush_dry", "lawford2", [-177.98, 268.93, -0.05, -172.95, 273.68, 2.09], "desert,park", coll="none"),  # 212 tris
    P("plant_bigleaf", "lawford2", [-122.15, 262.59, 8.96, -118.86, 266.38, 13.06], "park,shopfront", coll="none"),  # 54 tris
    P("bush_blueflower", "lawford2", [-0.34, 125.54, -0.05, 4.56, 130.44, 2.47], "park,plaza", coll="none"),  # 188 tris
    P("flowerbed_red", "lawford2", [-75.08, 36.99, 0.0, -68.92, 39.04, 0.67], "park,plaza,shopfront", coll="none"),  # 100 tris
    P("hedge_block", "lawford2", [-189.0, -16.0, 0.0, -185.68, -8.0, 6.3], "park,plaza,sidewalk", coll="box"),  # 10 tris
    P("planter_round_flowers", "lawford2", [-141.0, 156.01, -0.0, -138.03, 158.98, 2.27], "plaza,sidewalk,shopfront", coll="box"),  # 125 tris
    P("streetlamp_curved", "lawford2", [-138.24, 115.38, 0.0, -136.76, 120.22, 13.39], "roadside,sidewalk,parking", coll="trunk"),  # 102 tris
    P("lamppost_globe", "lawford2", [-125.61, 255.4, 0.0, -124.39, 256.61, 8.02], "sidewalk,plaza,park", coll="trunk"),  # 138 tris
    P("fountain_tiered", "lawford2", [-75.75, 11.23, 0.17, -62.25, 24.73, 9.06], "plaza,park", coll="box"),  # 1896 tris
    P("fence_iron", "lawford2", [-256.02, 27.37, 2.0, -247.98, 27.61, 7.19], "park,sidewalk,parking", coll="box"),  # 24 tris
    P("stanchion_rope", "lawford2", [-2.85, 11.16, 0.0, 1.85, 11.84, 2.27], "shopfront,plaza", coll="none"),  # 80 tris
    P("bollard_yellow", "lawford2", [5.92, 226.67, -0.24, 6.46, 227.18, 2.0], "sidewalk,parking,plaza", coll="box"),  # 25 tris
    P("car_suv_red", "lawford2", [-114.67, 229.97, -0.08, -108.0, 242.31, 4.02], "parking,roadside", coll="box", drop_flat=True),  # 425 tris
    P("car_sedan_pink", "lawford2", [-108.17, 230.74, -0.07, -103.44, 241.63, 2.86], "parking,roadside", coll="box", drop_flat=True),  # 376 tris
    P("car_sedan_dark", "lawford2", [-90.54, 231.77, -0.05, -85.81, 242.52, 2.86], "parking,roadside", coll="box", drop_flat=True),  # 568 tris
    P("car_sedan_silver", "lawford2", [-28.67, 230.08, -0.05, -23.34, 241.23, 2.86], "parking,roadside", coll="box", drop_flat=True),  # 578 tris
    P("sign_club7_neon", "lawford2", [-142.51, 62.0, 44.0, -136.0, 63.0, 68.0], "shopfront,building", coll="none"),  # 28 tris
    P("sign_nevada_cactus_neon", "lawford2", [-113.02, 345.43, 6.67, -101.21, 346.07, 17.05], "roadside,shopfront", coll="box"),  # 136 tris
    P("sign_parking_pylon", "lawford2", [-86.0, 221.31, -0.0, -80.0, 230.86, 21.21], "parking,roadside", coll="trunk"),  # 414 tris
    P("dice_giant", "lawford2", [-137.01, 194.87, 36.06, -122.73, 203.57, 49.4], "plaza,shopfront", coll="box"),  # 132 tris
    P("star_sculpture", "lawford2", [-83.74, 113.92, 0.37, -77.68, 119.84, 4.0], "plaza", coll="box"),  # 40 tris
    P("kiosk_booth", "lawford2", [12.98, 226.47, -0.24, 14.26, 227.64, 2.05], "sidewalk,plaza", coll="box"),  # 80 tris
    P("marquee_banner", "lawford2", [-75.17, 267.46, 5.35, -62.9, 268.0, 7.02], "shopfront,building", coll="none"),  # 16 tris
    P("sign_starburst_neon", "lawford2", [0.96, 29.98, 53.3, 13.74, 31.55, 66.15], "shopfront,building", coll="none"),  # 76 tris
    P("spotlight_star", "lawford2", [-75.53, 124.13, 3.68, -62.47, 135.87, 137.67], "plaza,shopfront", coll="none"),  # 128 tris
    P("obelisk_lamp", "lawford2", [-139.0, 338.0, 173.0, -135.0, 341.5, 180.0], "plaza,shopfront", coll="box"),  # 16 tris
    P("shopfront_window_canopy", "lawford2", [7.04, 132.24, -0.02, 10.4, 143.85, 7.07], "sidewalk,plaza", coll="none"),  # 68 tris
    P("cypress", "stimato", [2256.64, -637.58, 9.25, 2257.95, -636.33, 14.62], "park,roadside,waterfront", coll="trunk"),  # 48 tris
    P("tree_poplar", "stimato", [2172.58, -669.72, 53.0, 2184.0, -658.24, 84.45], "park,plaza", coll="trunk"),  # 435 tris
    P("tree_umbrella_pine", "stimato", [2175.4, -657.58, 38.97, 2192.07, -639.5, 55.07], "park,plaza,waterfront", coll="trunk"),  # 167 tris
    P("tree_leafy", "stimato", [2210.54, -692.04, -0.0, 2226.76, -667.84, 31.48], "park", coll="trunk"),  # 273 tris
    P("potted_shrub_flowers", "stimato", [2184.19, -626.95, 24.0, 2187.79, -623.07, 29.62], "shopfront,plaza,sidewalk", coll="box"),  # 135 tris
    P("potted_plant", "stimato", [2256.93, -585.54, 10.0, 2258.48, -584.23, 10.96], "shopfront,sidewalk", coll="box"),  # 109 tris
    P("potted_plant_pair", "stimato", [2205.14, -652.68, 31.0, 2207.7, -650.95, 32.14], "shopfront,sidewalk", coll="box"),  # 218 tris
    P("rock_mound", "stimato", [2250.22, -679.34, -5.59, 2259.5, -670.6, -0.79], "desert,park,waterfront", coll="box"),  # 42 tris
    P("lamppost_lantern", "stimato", [2267.67, -688.33, 0.0, 2269.17, -686.97, 7.95], "sidewalk,plaza,waterfront", coll="trunk"),  # 99 tris
    P("wall_lantern", "stimato", [2262.5, -605.99, 4.36, 2264.12, -604.71, 7.95], "building,shopfront", coll="none"),  # 90 tris
    P("scooter_red", "stimato", [2263.21, -607.7, 0.0, 2265.15, -604.14, 2.11], "parking,sidewalk", coll="box"),  # 300 tris
    P("cafe_chair", "stimato", [2265.18, -595.63, 0.0, 2266.61, -594.25, 2.02], "plaza,shopfront,waterfront", coll="none"),  # 72 tris
    P("cafe_table", "stimato", [2266.0, -597.0, 0.0, 2268.0, -595.0, 1.66], "plaza,shopfront,waterfront", coll="box", min_tris=8),  # 50 tris
    P("crate_wood", "stimato", [2276.0, -606.23, 0.0, 2278.23, -604.0, 2.23], "waterfront,parking,shopfront", coll="box"),  # 10 tris
    P("crate_stack_mixed", "stimato", [2276.36, -609.91, -0.06, 2277.64, -607.09, 0.88], "waterfront,shopfront", coll="box"),  # 160 tris
    P("crate_stack_red", "stimato", [2276.89, -611.64, 0.01, 2278.17, -610.36, 1.73], "waterfront,shopfront", coll="box"),  # 80 tris
    P("crate_pair_red", "stimato", [2279.36, -611.96, 0.01, 2280.64, -610.94, 0.88], "waterfront,shopfront", coll="box"),  # 40 tris
    P("crate_pile", "stimato", [2287.83, -604.64, -0.06, 2291.91, -603.36, 1.73], "waterfront,shopfront", coll="box"),  # 360 tris
    P("lattice_fence", "stimato", [2278.0, -582.94, 0.0, 2281.0, -582.06, 3.0], "park,plaza,shopfront", coll="box"),  # 46 tris
    P("lattice_fence_double", "stimato", [2281.06, -596.0, 0.0, 2281.94, -592.0, 3.0], "park,plaza,shopfront", coll="box"),  # 92 tris
    P("mooring_bollard", "stimato", [2279.19, -664.5, -0.0, 2280.85, -663.5, 0.94], "waterfront", coll="box"),  # 38 tris
    P("pergola", "stimato", [2179.83, -616.8, 23.36, 2188.2, -609.22, 29.53], "plaza,park,waterfront", coll="none"),  # 95 tris
    P("awning_white", "stimato", [2188.0, -620.61, 5.36, 2190.02, -609.36, 7.12], "shopfront,building", coll="none"),  # 18 tris
    P("balcony_iron", "stimato", [2223.2, -667.33, 8.73, 2226.45, -666.0, 12.77], "building", coll="none"),  # 82 tris
    P("stairs_stone", "stimato", [2258.0, -587.5, 0.0, 2261.51, -584.99, 2.02], "building,plaza", coll="box"),  # 18 tris
    P("fence_wood_rail", "curam", [-26.93, 20.61, -0.0, -23.37, 22.6, 2.3], "park,roadside,parking", coll="box"),  # 44 tris
    P("fence_wood_rail_long", "curam", [-22.54, 22.99, -0.0, -15.45, 26.9, 2.3], "park,roadside,parking", coll="box"),  # 88 tris
    P("fountain_tree", "curam", [-9.54, 18.8, -0.24, -2.47, 25.92, 7.42], "plaza,park", coll="box"),  # 484 tris
    P("building_levellers_pub", "curam", [-20.93, 43.05, -0.0, -9.17, 51.01, 26.18], "building", coll="box"),  # 590 tris
    P("building_rowhouses", "curam", [-37.93, 20.5, -0.0, -14.43, 37.97, 34.17], "building", coll="box"),  # 789 tris
    P("sign_pub_hanging", "curam", [6.09, 34.3, 7.82, 9.18, 36.07, 11.01], "shopfront,building", coll="none"),  # 36 tris
    P("door_double_green", "curam", [9.26, 21.14, -0.0, 11.77, 25.59, 5.19], "shopfront,building", coll="none"),  # 82 tris
    P("sign_hanging_shield", "curam", [15.93, 18.26, 7.94, 19.05, 20.09, 10.07], "shopfront,building", coll="none"),  # 45 tris
    P("shrub_flowering_ball", "stimato", [2201.85, -659.14, 30.5, 2206.08, -654.58, 36.4], "park,plaza,shopfront", coll="none"),  # 108 tris
    P("hedge_flowering", "stimato", [2273.94, -646.86, -0.14, 2279.94, -629.7, 0.94], "park,plaza,sidewalk", coll="none"),  # 228 tris
    P("potted_plant_tall", "stimato", [2264.34, -638.94, 6.0, 2265.1, -638.06, 7.4], "shopfront,sidewalk", coll="box"),  # 60 tris
    P("entrance_red_carpet", "lawford2", [-74.06, 263.37, -0.0, -69.44, 268.2, 5.02], "shopfront,building", coll="none"),  # 80 tris
    P("door_double_service", "lawford2", [-9.01, 289.8, 0.0, -8.71, 294.2, 5.02], "shopfront,building", coll="none"),  # 50 tris
]

_CATEGORY_RULES = [
    ("palm", "tree"), ("tree", "tree"), ("cypress", "tree"), ("bush", "plant"), ("plant", "plant"),
    ("hedge", "plant"), ("flowerbed", "plant"), ("potted", "planter"), ("planter", "planter"),
    ("lamp", "lamp"), ("lantern", "lamp"), ("fountain", "fountain"), ("fence", "fence"), ("stanchion", "fence"),
    ("bollard", "bollard"), ("car_", "vehicle"), ("scooter", "vehicle"), ("sign", "sign"), ("marquee", "sign"),
    ("crate", "crate"), ("rock", "rock"), ("chair", "furniture"), ("table", "furniture"), ("pergola", "structure"),
    ("shelter", "structure"), ("kiosk", "structure"), ("awning", "awning"), ("balcony", "facade"),
    ("stairs", "structure"), ("building", "building"), ("dice", "decor"), ("star", "decor"), ("spotlight", "decor"),
    ("obelisk", "decor"),
]


# hung on a facade: origin = lowest point of the prop, place at its source
# height above the street (manifest source.origin[2] for lawford/curam)
WALL_MOUNTED = {"wall_lantern", "sign_club7_neon", "sign_starburst_neon", "marquee_banner", "awning_white",
                "balcony_iron", "sign_pub_hanging", "sign_hanging_shield"}


def category_of(p: P) -> str:
    if p.category:
        return p.category
    for key, cat in _CATEGORY_RULES:
        if key in p.name:
            return cat
    return "decor"


def _best_heading(xy: np.ndarray) -> float:
    """Angle (deg) that turns the minimum-area XY bounding rectangle so its
    long side lies along X."""
    best = (1e18, 0.0)
    for a in np.arange(0.0, 180.0, 1.0):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        x = c * xy[:, 0] - s * xy[:, 1]
        y = s * xy[:, 0] + c * xy[:, 1]
        w, d = np.ptp(x), np.ptp(y)
        area = w * d
        if area < best[0] - 1e-6:
            best = (area, a if w >= d else a + 90.0)
    return best[1]


class Extractor:
    def __init__(self):
        self.scenes: Dict[str, Tuple[Scene, tuple]] = {}

    def scene(self, key: str):
        if key not in self.scenes:
            sc = load_scene(SECTORS[key])
            (tri_g, tri_i, tri_pos), cot, mn, mx, ntri = components(sc)
            self.scenes[key] = (sc, (tri_g, tri_i, tri_pos, cot, mn, mx))
        return self.scenes[key]

    def select(self, p: P):
        sc, (tri_g, tri_i, tri_pos, cot, mn, mx) = self.scene(p.sector)
        bmin = np.asarray(p.box[:3]) - 0.06
        bmax = np.asarray(p.box[3:]) + 0.06
        inside = np.all(mn >= bmin, axis=1) & np.all(mx <= bmax, axis=1)
        ext = mx - mn
        inside &= np.maximum(ext[:, 0], ext[:, 1]) < SMALL_XY + 12
        if p.drop_flat:
            inside &= ~((ext[:, 2] < 0.08) & (mn[:, 2] < bmin[2] + 0.3))
        if p.min_tris:
            inside &= np.bincount(cot, minlength=len(mn)) >= p.min_tris
        comps = np.nonzero(inside)[0]
        sel = np.isin(cot, comps)
        return sc, tri_g, tri_i, tri_pos, sel

    def frame(self, p: P, tri_pos: np.ndarray, sel: np.ndarray, sc: Scene, tri_g: np.ndarray):
        """origin (floor centre) + heading so the prop's front faces -Y."""
        pts = tri_pos[sel].reshape(-1, 3)
        mn, mx = pts.min(axis=0), pts.max(axis=0)
        heading = 0.0
        if p.align in ("auto", "x", "y"):
            heading = _best_heading(pts[:, :2])
            if p.align == "y":
                heading += 90.0
            if p.align == "auto":
                # round props (trees, lamps, fountains) keep their source heading
                w = np.ptp(pts[:, 0]), np.ptp(pts[:, 1])
                c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
                x = c * pts[:, 0] - s * pts[:, 1]
                y = s * pts[:, 0] + c * pts[:, 1]
                if np.ptp(x) < 1.35 * np.ptp(y):
                    heading = 0.0
            if heading:
                # front = side the area-weighted face normals point to
                t = tri_pos[sel]
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
                ny = (s * n[:, 0] + c * n[:, 1])
                big = np.abs(ny) > 0.5 * np.linalg.norm(n, axis=1)
                if ny[big].sum() > 0:
                    heading += 180.0
        heading = (heading + p.heading) % 360.0
        # floor centre in the rotated frame == bbox centre after rotation
        c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
        x = c * pts[:, 0] - s * pts[:, 1]
        y = s * pts[:, 0] + c * pts[:, 1]
        cx, cy = (x.min() + x.max()) / 2, (y.min() + y.max()) / 2
        # back-rotate the rotated-frame centre into world coordinates
        wx, wy = c * cx + s * cy, -s * cx + c * cy
        return (wx, wy, float(mn[2])), heading


def _collision_node(kind: str, mn, mx):
    from panda3d.core import CollisionNode, CollisionPolygon, Point3
    if kind == "none":
        return None
    if kind == "trunk":
        r = 0.35
        x0, y0, x1, y1 = -r, -r, r, r
    else:
        inset = 0.1
        x0, y0, x1, y1 = mn[0] + inset, mn[1] + inset, mx[0] - inset, mx[1] - inset
    z0, z1 = 0.0, max(min(mx[2], 6.0), 1.0)
    cn = CollisionNode("collision")
    for poly in sm_common.box_collision(x0, y0, z0, x1, y1, z1):
        cn.addSolid(CollisionPolygon(*[Point3(*v) for v in poly.pts]))
    return cn


def _retexture(gn, out_dir: Path, used: Dict[str, str]):
    """Point every texture at a copy next to the model (basename unchanged,
    so Model.fixupRenderState keys on the same suffix)."""
    from panda3d.core import TextureAttrib, TexturePool, Filename
    for i in range(gn.getNumGeoms()):
        st = gn.getGeomState(i)
        ta = st.getAttrib(TextureAttrib)
        if not ta:
            continue
        for k in range(ta.getNumOnStages()):
            stage = ta.getOnStage(k)
            tex = ta.getOnTexture(stage)
            src = Path(tex.getFullpath().toOsSpecific())
            dst = out_dir / src.name
            if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                shutil.copy2(src, dst)
            used[src.name] = rel(src)
            new = TexturePool.loadTexture(Filename.fromOsSpecific(str(dst)))
            ta = ta.addOnStage(stage, new)
        gn.setGeomState(i, st.setAttrib(ta))


def extract_all(names: Optional[Sequence[str]] = None) -> List[dict]:
    from panda3d.core import NodePath, Filename, ModelPool
    ex = Extractor()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    for p in PROPS:
        if names and p.name not in names:
            continue
        for pl in p.placement.split(","):
            assert pl in PLACEMENTS, (p.name, pl)
        sc, tri_g, tri_i, tri_pos, sel = ex.select(p)
        if not sel.any():
            raise RuntimeError(f"{p.name}: nothing selected")
        origin, heading = ex.frame(p, tri_pos, sel, sc, tri_g)
        gn = build_node(sc, tri_g, tri_i, sel, origin=origin, heading=heading, neutralize=p.neutralize, name=p.name)
        used: Dict[str, str] = {}
        _retexture(gn, OUT_DIR, used)
        root = NodePath(p.name)
        gnp = root.attachNewNode(gn)
        mn, mx = gnp.getTightBounds()
        cn = _collision_node(p.coll, mn, mx)
        if cn is not None:
            root.attachNewNode(cn)
        bam = OUT_DIR / f"{p.name}.bam"
        ModelPool.releaseModel(Filename.fromOsSpecific(str(bam)))
        root.writeBamFile(Filename.fromOsSpecific(str(bam)))
        stem = rel(OUT_DIR / p.name)
        geo_sel = np.unique(tri_g[sel])
        shards = sorted({sc.geoms[g].shard for g in geo_sel})
        kinds = sorted({sc.geoms[g].kind for g in geo_sel})
        sm_common.write_model_ini(OUT_DIR / f"{p.name}.ini", [stem], "tools/expansion/extract_canonical.py",
                                  {"generator": f"extract_canonical.{p.name}",
                                   "source": f"{SECTORS[p.sector]} " + " ".join(Path(s).name for s in shards),
                                   "source_bounds": " ".join(f"{v:.2f}" for v in p.box),
                                   "tags": f"{category_of(p)},{p.placement}"})
        size = [round(float(mx[0] - mn[0]), 2), round(float(mx[1] - mn[1]), 2), round(float(mx[2] - mn[2]), 2)]
        rec = {
            "name": p.name, "category": category_of(p), "placement": p.placement.split(","),
            "model_cfg": rel(OUT_DIR / f"{p.name}.ini"), "model": rel(bam),
            "footprint": size[:2], "height": size[2], "size": size,
            "footprint_radius": round(float(math.hypot(max(abs(mn[0]), abs(mx[0])), max(abs(mn[1]), abs(mx[1])))), 2),
            "mount": "wall" if p.name in WALL_MOUNTED else "ground",
            "tris": int(sel.sum()), "kinds": kinds, "collision": p.coll,
            "source": {"sector": SECTORS[p.sector], "shards": shards, "bounds": p.box,
                       "origin": [round(float(v), 3) for v in origin], "heading_applied": round(heading, 1)},
            "textures": sorted(used), "neutralize": p.neutralize,
        }
        manifest.append(rec)
        print(f"  {p.name:28s} tris={rec['tris']:5d} size={size} kinds={','.join(kinds)} h={heading:.0f}")
    if not names:
        # full rebuild: drop outputs of props that left the table
        keep = {f"{r['name']}{ext}" for r in manifest for ext in (".bam", ".ini")}
        keep |= {Path(t).name for r in manifest for t in r["textures"]}
        for f in OUT_DIR.iterdir():
            if f.suffix in (".bam", ".ini", ".txo") and f.name not in keep:
                f.unlink()
                print(f"  removed stale {rel(f)}")
    return manifest


def write_manifest(recs: List[dict]) -> None:
    old = {}
    if MANIFEST.exists():
        old = {r["name"]: r for r in json.loads(MANIFEST.read_text("utf-8")).get("props", [])}
    for r in recs:
        old[r["name"]] = r
    order = [p.name for p in PROPS]
    props = [old[n] for n in order if n in old]
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({
        "kit": KIT_NAME,
        "generator": "tools/expansion/extract_canonical.py",
        "description": "Props cut out of the canonical baked exterior shards (vertex-lit, original textures). "
                       "Origin = floor centre, front faces -Y. 'placement' = terrain classes an automated "
                       "placer may use; 'footprint' = [x, y] extent in units (1 unit ~ 0.45 m).",
        "placements": list(PLACEMENTS),
        "props": props,
    }, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {rel(MANIFEST)} ({len(props)} props)")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def cmd_analyze(a) -> int:
    sc = load_scene(a.sector)
    cl, _ = clusters(sc)
    rows = []
    for k, c in enumerate(cl):
        e = np.asarray(c["max"]) - np.asarray(c["min"])
        if e[2] < 0.3 or c["tris"] < 6:
            continue
        rows.append({"id": k, **{x: c[x] for x in ("min", "max", "tris", "kinds", "textures", "codes")}})
        print(f"{k:4d} tris={c['tris']:5d} ext={e.round(1).tolist()} min={np.round(c['min'], 1).tolist()} {c['kinds']}")
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1))
    return 0


def cmd_extract(a) -> int:
    recs = extract_all(a.names or None)
    write_manifest(recs)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("analyze")
    s.add_argument("sector")
    s.add_argument("--json")
    s.set_defaults(fn=cmd_analyze)
    s = sub.add_parser("extract")
    s.add_argument("names", nargs="*")
    s.set_defaults(fn=cmd_extract)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
