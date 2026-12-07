"""Prop geometry library for hub_builder: turns kit pieces into world-space
polygons that are baked straight into the chunk shards.

Two sources:

* ``street:<piece>`` / ``kit:<piece>`` -- generator pieces from kits.py /
  kits_street.py (``kits.make``); their quads carry no colour and are
  re-baked in situ with the hub light environment.
* ``canon:<prop>`` -- the 72 props cut from the canonical shards
  (``data/expansion/kits/kit_canonical.json``).  Their triangles keep the
  original baked vertex colours and per-geom transparency; the texture is
  aliased ``<tex>@<mode>`` so the shard writer can give the same texture
  different alpha modes, and ``shard_kind`` routes it to the matching
  Alpha/Mask/Plant shard.  Their ``collision`` polygons are kept.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import kits
import kits_street  # noqa: F401  (registers the street pieces with kits)
from sm_common import CollisionPoly, EXPANSION_DIR, Quad, REPO_ROOT, init_panda, rot_h, v_add

ALPHA_SUFFIX = {1: "blend", 2: "blend", 3: "blend", 4: "blend", 5: "binary", 6: "dual"}


@dataclass
class PropGeom:
    name: str
    quads: List[Quad]
    colors: Optional[List[List[Tuple[float, float, float]]]]   # None = bake in situ
    collision: List[CollisionPoly]
    size: Tuple[float, float, float]
    tris: int = 0


def heading_front(dx: float, dy: float) -> float:
    """Panda H that turns a model's local -Y (front) toward (dx, dy)."""
    return math.degrees(math.atan2(dx, -dy)) % 360.0


def heading_xaxis(dx: float, dy: float) -> float:
    """Panda H that turns local +X toward (dx, dy)."""
    return math.degrees(math.atan2(dy, dx)) % 360.0


class PropLib:
    def __init__(self):
        self.cache: Dict[str, PropGeom] = {}
        self.canon = {p["name"]: p for p in json.loads((EXPANSION_DIR / "kits" / "kit_canonical.json").read_text("utf-8"))["props"]}

    def get(self, ref: str) -> PropGeom:
        if ref in self.cache:
            return self.cache[ref]
        src, name = ref.split(":", 1)
        if src == "canon":
            g = self._load_canon(name)
        else:
            p = kits.make(name)
            g = PropGeom(name, list(p.quads), None, list(p.collision), tuple(p.size), sum(q.tri_count() for q in p.quads))
        self.cache[ref] = g
        return g

    def _load_canon(self, name: str) -> PropGeom:
        base = init_panda()
        from panda3d.core import Filename, GeomVertexReader, TextureAttrib, TransparencyAttrib, CollisionPolygon
        rec = self.canon[name]
        stem = rec["model_cfg"][:-4]
        np_ = base.loader.loadModel(Filename.fromOsSpecific(str(REPO_ROOT / (stem + ".bam"))), noCache=True)
        quads: List[Quad] = []
        colors = []
        for gnp in np_.findAllMatches("**/+GeomNode"):
            gn = gnp.node()
            mat = gnp.getMat(np_)
            net = gnp.getNetState()
            for gi in range(gn.getNumGeoms()):
                st = net.compose(gn.getGeomState(gi))
                ta = st.getAttrib(TextureAttrib)
                tr = st.getAttrib(TransparencyAttrib)
                tex = ta.getTexture().getName() if (ta and ta.getTexture()) else None
                if tex is None:
                    tex = "metal_black_02"
                mode = tr.getMode() if tr else 0
                alias = f"{tex}@{ALPHA_SUFFIX[mode]}" if mode in ALPHA_SUFFIX else tex
                geom = gn.getGeom(gi)
                vd = geom.getVertexData()
                rv = GeomVertexReader(vd, "vertex")
                rn = GeomVertexReader(vd, "normal")
                rt = GeomVertexReader(vd, "texcoord")
                rc = GeomVertexReader(vd, "color")
                V, N, T, Cc = [], [], [], []
                while not rv.isAtEnd():
                    p = mat.xformPoint(rv.getData3())
                    V.append((p[0], p[1], p[2]))
                    if rn.hasColumn():
                        n = mat.xformVec(rn.getData3()); n.normalize(); N.append((n[0], n[1], n[2]))
                    else:
                        N.append((0.0, 0.0, 1.0))
                    T.append(tuple(rt.getData2()) if rt.hasColumn() else (0.0, 0.0))
                    if rc.hasColumn():
                        c = rc.getData4(); Cc.append((c[0], c[1], c[2]))
                    else:
                        Cc.append((0.6, 0.55, 0.5))
                for pi in range(geom.getNumPrimitives()):
                    prim = geom.getPrimitive(pi).decompose()
                    for k in range(prim.getNumPrimitives()):
                        s = prim.getPrimitiveStart(k)
                        idx = [prim.getVertex(s + j) for j in range(3)]
                        pts = [V[i] for i in idx]
                        # skip degenerate
                        ax, ay, az = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1], pts[1][2] - pts[0][2]
                        bx, by, bz = pts[2][0] - pts[0][0], pts[2][1] - pts[0][1], pts[2][2] - pts[0][2]
                        cx, cy, cz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
                        L = math.sqrt(cx * cx + cy * cy + cz * cz)
                        if L < 1e-9:
                            continue
                        q = Quad(pts, [T[i] for i in idx], alias, (cx / L, cy / L, cz / L), group="canon",
                                 vnormals=[N[i] for i in idx])
                        quads.append(q)
                        colors.append([Cc[i] for i in idx])
        coll: List[CollisionPoly] = []
        for cnp in np_.findAllMatches("**/+CollisionNode"):
            cn = cnp.node()
            mat = cnp.getMat(np_)
            for si in range(cn.getNumSolids()):
                s = cn.getSolid(si)
                if isinstance(s, CollisionPolygon):
                    pts = []
                    for vi in range(s.getNumPoints()):
                        p = mat.xformPoint(s.getPoint(vi))
                        pts.append((p[0], p[1], p[2]))
                    coll.append(CollisionPoly(pts))
        np_.removeNode()
        return PropGeom(name, quads, colors, coll, tuple(rec["size"]), len(quads))


def place(g: PropGeom, x: float, y: float, z: float, h: float, scale: float = 1.0):
    """World-space copies of a prop's polygons / colours / collision."""
    pos = (x, y, z)
    out_q = []
    for q in g.quads:
        pts = [v_add(rot_h((p[0] * scale, p[1] * scale, p[2] * scale), h), pos) for p in q.pts]
        out_q.append(Quad(pts, list(q.uvs), q.tex, rot_h(q.normal, h), q.shade, q.group,
                          [rot_h(n, h) for n in q.vnormals] if q.vnormals else None))
    coll = [CollisionPoly([v_add(rot_h((p[0] * scale, p[1] * scale, p[2] * scale), h), pos) for p in c.pts]) for c in g.collision]
    return out_q, (g.colors if g.colors is not None else None), coll
