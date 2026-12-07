"""Precompute client-side world ambience for the generated city-map hubs.

    python3 tools/expansion/ambience_builder.py build Lawford            # one hub
    python3 tools/expansion/ambience_builder.py build all                # every built hub
    python3 tools/expansion/ambience_builder.py sounds                   # (re)synthesize data/sounds/ambience/*.wav
    python3 tools/expansion/ambience_builder.py textures                 # (re)draw data/particles/ambience/*.png

Writes ``data/expansion/ambience/<scene>.json`` which the client module
``gameclient/client/libs/WorldAmbience.py`` loads on ``Sector.enter`` (a
sector without such a file gets no ambience).  Purely cosmetic data:

* ``lanes``    right-hand traffic lanes derived from the blueprint road graph
               (centrelines + widths), snapped to the generated road raster
               (``hub_ground`` grid): per edge and direction the carriageway
               band right of the centreline is measured on the grid and
               split into 1..3 lanes; lanes stop at the junction stop line
               (just before the zebra crossings of ``hub_ground``) and are
               joined across junctions by Bezier connectors (right turns
               from the kerb lane, left turns from the inner lane);
* ``junctions`` signal phases (two axis groups, timed cycle) where the
               dresser put ``traffic_light_mast`` props, give-way to the
               widest road elsewhere;
* ``masts``    the mast placements (re-derived by re-running the
               deterministic ``hub_dress.Dresser`` on the same grid) with
               the approach group they control -> the client tints lenses;
* ``fountains``, ``plazas``, ``signs`` (door neon signs), ``searchlights``
               (roofs of casinos/hotels/venues), ``manholes``, ``water``
               (shore points for harbour audio / gulls) and ``audio`` emitters.

Nothing in the hub geometry is changed; read-only use of hub_builder/hub_dress.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

REPO = HERE.parents[1]
OUT_DIR = REPO / "data" / "expansion" / "ambience"
SOUND_DIR = REPO / "data" / "sounds" / "ambience"
TEX_DIR = REPO / "data" / "particles" / "ambience"
SCENES = REPO / "data" / "scenes"

# per-hub traffic density (cars per 100 u of lane inside the active radius)
# and a theme used for audio / effects
HUB_THEME = {
    "Lawford": dict(density=0.55, strip=True),
    "hub_lawford_q": dict(density=0.55, strip=True),
    "hub_curam_lawford_stimato_lmn": dict(density=0.55, strip=False),
    "Stimato": dict(density=0.45, strip=False),
    "Curam": dict(density=0.40, strip=False),
    "hub_curam_stimato_hk": dict(density=0.40, strip=False),
    "hub_lawford_hk_stimato_ij": dict(density=0.40, strip=False),
    "hub_curam_lawford_ij": dict(density=0.35, strip=False),
    "hub_stimato_p": dict(density=0.40, strip=True),
    "hub_dockside": dict(density=0.30, strip=False, harbour=True),
    "hub_curam_p": dict(density=0.20, strip=False),
    "hub_curam_q": dict(density=0.15, strip=False),
}
HARBOUR_HUBS = {"hub_dockside", "Stimato", "hub_stimato_p"}

SIGNAL_CYCLE = (13.0, 3.0, 2.0, 10.0, 3.0, 2.0)        # A green, A amber, all red, B green, B amber, all red


def log(*a):
    print(*a, flush=True)


# --------------------------------------------------------------------------
# polyline helpers
# --------------------------------------------------------------------------

def chaikin(pts: List[Tuple[float, float]], it: int = 2) -> List[Tuple[float, float]]:
    for _ in range(it):
        if len(pts) < 3:
            return pts
        out = [pts[0]]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            out.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
            out.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        out.append(pts[-1])
        pts = out
    return pts


def resample(pts: List[Tuple[float, float]], step: float) -> List[Tuple[float, float]]:
    if len(pts) < 2:
        return list(pts)
    out = [pts[0]]
    carry = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-9:
            continue
        t = step - carry
        while t < L:
            out.append((x0 + (x1 - x0) * t / L, y0 + (y1 - y0) * t / L))
            t += step
        carry = L - (t - step)
    if math.hypot(out[-1][0] - pts[-1][0], out[-1][1] - pts[-1][1]) > step * 0.3:
        out.append(pts[-1])
    else:
        out[-1] = pts[-1]
    return out


def plen(pts) -> float:
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def offset(pts: List[Tuple[float, float]], off: float) -> List[Tuple[float, float]]:
    """Offset to the right (positive) of the travel direction."""
    out = []
    n = len(pts)
    for i in range(n):
        a = pts[max(0, i - 1)]
        b = pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        rx, ry = dy / L, -dx / L
        out.append((pts[i][0] + rx * off, pts[i][1] + ry * off))
    return out


def untangle(lp, ref):
    """Drop offset points that run backwards (inner side of sharp corners)."""
    out = [lp[0]]
    n = len(ref)
    for i in range(1, len(lp)):
        a = ref[max(0, i - 1)]
        b = ref[min(n - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        q = out[-1]
        dx, dy = lp[i][0] - q[0], lp[i][1] - q[1]
        if dx * tx + dy * ty > 0.05 * (math.hypot(tx, ty) * math.hypot(dx, dy) + 1e-9) or i == len(lp) - 1:
            if i == len(lp) - 1 and dx * tx + dy * ty <= 0 and len(out) > 1:
                out[-1] = lp[i]
            else:
                out.append(lp[i])
    return chaikin(out, 1) if len(out) > 2 else out


def trim(pts, s0: float, s1: float):
    """Sub-polyline between arc lengths s0 and (length - s1)."""
    L = plen(pts)
    a, b = s0, L - s1
    if b - a < 2.0:
        return None
    out = []
    acc = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        l = math.hypot(x1 - x0, y1 - y0)
        if l < 1e-9:
            continue
        if not out and acc + l >= a:
            t = (a - acc) / l
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
        if out and acc + l >= b:
            t = (b - acc) / l
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            return out
        if out and acc + l > a:
            out.append((x1, y1))
        acc += l
    return out if len(out) >= 2 else None


def end_dir(pts, at_end: bool):
    if at_end:
        a, b = pts[-2], pts[-1]
        k = 2
        while math.hypot(b[0] - a[0], b[1] - a[1]) < 1.5 and k < len(pts):
            k += 1
            a = pts[-k]
    else:
        a, b = pts[0], pts[1]
        k = 1
        while math.hypot(b[0] - a[0], b[1] - a[1]) < 1.5 and k + 1 < len(pts):
            k += 1
            b = pts[k]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    return dx / L, dy / L


def bezier(p0, t0, p1, t1, step=1.5):
    d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    k = d * 0.42
    c0 = (p0[0] + t0[0] * k, p0[1] + t0[1] * k)
    c1 = (p1[0] - t1[0] * k, p1[1] - t1[1] * k)
    n = max(3, int(d * 1.3 / step) + 2)
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u * u * u * p0[0] + 3 * u * u * t * c0[0] + 3 * u * t * t * c1[0] + t * t * t * p1[0],
                    u * u * u * p0[1] + 3 * u * u * t * c0[1] + 3 * u * t * t * c1[1] + t * t * t * p1[1]))
    return pts


def ang(dx, dy):
    return math.atan2(dy, dx)


def angdiff(a, b):
    d = (a - b + math.pi) % (2 * math.pi) - math.pi
    return d


def R2(p):
    return [round(p[0], 2), round(p[1], 2)]


# --------------------------------------------------------------------------
# hub analysis
# --------------------------------------------------------------------------

class AmbienceBuilder:
    def __init__(self, scene: str):
        import hub_builder as hb
        import hub_ground as hg
        self.hb, self.hg = hb, hg
        self.scene = scene
        self.hub = hb.Hub(scene)
        self.g = self.hub.grid
        self.rng = random.Random(hash(scene) & 0xFFFF)
        self.rng.seed(sum(ord(c) for c in scene) * 131)
        hub_json = SCENES / scene / "__optimized__" / "hub.json"
        self.report = json.loads(hub_json.read_text("utf-8")) if hub_json.exists() else {}
        self.theme = HUB_THEME.get(scene, dict(density=0.35, strip=False))
        K = self.g.kind
        from scipy import ndimage
        self.d_out = ndimage.distance_transform_edt(K != hg.K_OUT) * hg.G

    # ---------------------------------------------------------- grid queries
    def kind(self, x, y):
        return self.g.kind_at(x, y)

    def is_road(self, x, y):
        return self.kind(x, y) in (self.hg.K_ROAD, self.hg.K_BRIDGE)

    def dist_out(self, x, y):
        iy, ix = self.g.cell_of(x, y)
        if 0 <= iy < self.g.ny and 0 <= ix < self.g.nx:
            return float(self.d_out[iy, ix])
        return 0.0

    # ---------------------------------------------------------- road graph
    def clean_graph(self):
        roads = self.hub.bp["roads"]
        nodes = {n["id"]: dict(n) for n in roads["nodes"]}
        edges = [e for e in roads["edges"]
                 if e.get("parking_fraction", 0) <= 0.5 and e["width_median"] >= 8 and e["a"] != e["b"]]
        # prune short skeleton spurs (dead end inside the hub, < 30 u)
        changed = True
        while changed:
            changed = False
            deg = {}
            for e in edges:
                deg[e["a"]] = deg.get(e["a"], 0) + 1
                deg[e["b"]] = deg.get(e["b"], 0) + 1
            keep = []
            for e in edges:
                spur = None
                for end, other in ((e["a"], e["b"]), (e["b"], e["a"])):
                    if deg[end] == 1 and deg[other] >= 3:
                        spur = end
                n = nodes[spur] if spur is not None else None
                if n is not None and e["length"] < 30 and self.dist_out(n["x"], n["y"]) > 12:
                    changed = True
                    continue
                keep.append(e)
            edges = keep
        deg = {}
        for e in edges:
            deg[e["a"]] = deg.get(e["a"], 0) + 1
            deg[e["b"]] = deg.get(e["b"], 0) + 1
        for nid, n in nodes.items():
            n["deg"] = deg.get(nid, 0)
        # junction radius as in hub_ground.road_markings (on the full graph)
        jr = {}
        for e in roads["edges"]:
            for nid in (e["a"], e["b"]):
                jr[nid] = max(jr.get(nid, 0.0), e["width_median"] / 2 + 3.0)
        self.nodes, self.edges, self.jr = nodes, edges, jr

    def lane_band(self, cl: List[Tuple[float, float]], w: float) -> Tuple[float, float]:
        """(inner, outer) offset of the carriageway right of the centreline,
        measured on the road raster (median of samples)."""
        inner, outer = [], []
        pts = resample(cl, 5.0)
        L = len(pts)
        for i in range(2, L - 2):
            a, b = pts[i - 1], pts[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            l = math.hypot(dx, dy) or 1
            rx, ry = dy / l, -dx / l
            first = last = None
            o = 0.0
            gap = 0
            while o < w / 2 + 6:
                x, y = pts[i][0] + rx * o, pts[i][1] + ry * o
                if self.is_road(x, y):
                    if first is None:
                        first = o
                    last = o
                    gap = 0
                elif first is not None:
                    gap += 1
                    if gap > 2:
                        break
                o += 0.5
            if first is not None and last - first > 2.5:
                inner.append(first)
                outer.append(last + 0.5)
        if len(inner) < 2:
            return 0.0, w / 2
        a, b = float(np.median(inner)), float(np.median(outer))
        if a < 1.6:
            a = 0.0
        return a, min(b, w / 2 + 2.0)

    def build_lanes(self):
        nodes = self.nodes
        lanes: List[dict] = []
        ends: Dict[int, List[int]] = {}      # node -> lanes ending there
        starts: Dict[int, List[int]] = {}    # node -> lanes starting there
        self.edge_dir: Dict[int, Dict[int, Tuple[float, float]]] = {}
        for e in self.edges:
            cl = chaikin([(p[0], p[1]) for p in e["points"]], 2)
            # pin the ends to the nodes so lanes of one junction share a centre
            na, nb = nodes[e["a"]], nodes[e["b"]]
            cl[0] = (na["x"], na["y"])
            cl[-1] = (nb["x"], nb["y"])
            cl = resample(cl, 2.0)
            if len(cl) < 3:
                continue
            w = e["width_median"]
            for direction in (1, -1):
                pts = cl if direction == 1 else cl[::-1]
                a_id, b_id = (e["a"], e["b"]) if direction == 1 else (e["b"], e["a"])
                inner, outer = self.lane_band(pts, w)
                band = outer - inner
                if band < 2.5:
                    continue
                n = max(1, min(3, int(round(band / 7.0))))
                width = band / n
                for li in range(n):
                    off = inner + (li + 0.5) * width
                    lp = untangle(offset(pts, off), pts)
                    s0 = self.stop_dist(a_id)
                    s1 = self.stop_dist(b_id)
                    lp = trim(lp, s0, s1)
                    if lp is None:
                        continue
                    lp = resample(lp, 2.0)
                    lane = {"id": len(lanes), "kind": "road", "edge": e["id"], "from": a_id, "to": b_id,
                            "idx": li, "n": n, "w": w, "pts": lp,
                            "speed": round(17.0 + min(6.0, max(0.0, (w - 16) * 0.4)) - (2.0 if n == 1 else 0.0), 1)}
                    lanes.append(lane)
                    ends.setdefault(b_id, []).append(lane["id"])
                    starts.setdefault(a_id, []).append(lane["id"])
        self.lanes, self.ends, self.starts = lanes, ends, starts

    def stop_dist(self, nid: int) -> float:
        n = self.nodes[nid]
        if n["deg"] >= 3:
            return self.jr.get(nid, 8.0) + 5.5
        if n["deg"] == 1:
            return 14.0 if self.dist_out(n["x"], n["y"]) < 25 else 4.0
        return 4.0

    def connect(self):
        lanes = self.lanes
        conns = []
        self.junctions = {}
        for nid, ins in self.ends.items():
            n = self.nodes[nid]
            outs = self.starts.get(nid, [])
            boundary = n["deg"] == 1 and self.dist_out(n["x"], n["y"]) < 25
            if boundary:
                for li in ins:
                    lanes[li]["exit"] = True
                for lo in outs:
                    lanes[lo]["entry"] = True
                continue
            # approach groups for signals / priority: widest edge axis = A
            inc_edges = {}
            for li in ins:
                L = lanes[li]
                d = end_dir(L["pts"], True)
                inc_edges.setdefault(L["edge"], (ang(-d[0], -d[1]), L["w"]))   # direction from node to the approach
            groups = {}
            if n["deg"] >= 3 and inc_edges:
                main = max(inc_edges, key=lambda k: inc_edges[k][1])
                am = inc_edges[main][0]
                for eid, (a, w) in inc_edges.items():
                    dd = abs(angdiff(a, am))
                    groups[eid] = "A" if (eid == main or dd > math.radians(140)) else "B"
            for li in ins:
                Lin = lanes[li]
                p0 = Lin["pts"][-1]
                t0 = end_dir(Lin["pts"], True)
                a_in = ang(*t0)
                cands = []
                for lo in outs:
                    Lout = lanes[lo]
                    if Lout["edge"] == Lin["edge"] and n["deg"] != 1:
                        continue          # no U-turns at junctions
                    t1 = end_dir(Lout["pts"], False)
                    turn = angdiff(ang(*t1), a_in)       # >0 left, <0 right
                    cands.append((lo, turn))
                if not cands:
                    continue
                sel = []
                for lo, turn in cands:
                    Lout = lanes[lo]
                    if n["deg"] == 1:
                        ok = Lout["idx"] == min(Lin["idx"], Lout["n"] - 1) or Lout["n"] == 1
                        kind = "uturn"
                    elif abs(turn) < math.radians(35):
                        ok = Lout["idx"] == min(Lin["idx"], Lout["n"] - 1)
                        kind = "straight"
                    elif turn < 0:
                        ok = Lin["idx"] == Lin["n"] - 1 and Lout["idx"] == Lout["n"] - 1
                        kind = "right"
                    else:
                        ok = Lin["idx"] == 0 and Lout["idx"] == 0
                        kind = "left"
                    if n["deg"] == 2:
                        ok = Lout["idx"] == min(Lin["idx"], Lout["n"] - 1)
                        kind = "straight"
                    if ok:
                        sel.append((lo, kind))
                if not sel:      # relax: nearest lane index of any target
                    lo, turn = min(cands, key=lambda c: abs(lanes[c[0]]["idx"] - Lin["idx"]))
                    sel = [(lo, "straight" if abs(turn) < math.radians(35) else ("right" if turn < 0 else "left"))]
                for lo, kind in sel:
                    Lout = lanes[lo]
                    p1 = Lout["pts"][0]
                    t1 = end_dir(Lout["pts"], False)
                    if kind == "uturn":
                        # semicircle-ish loop
                        pts = bezier(p0, t0, p1, t1)
                        mid = ((p0[0] + p1[0]) / 2 + t0[0] * 8, (p0[1] + p1[1]) / 2 + t0[1] * 8)
                        pts = resample(chaikin([p0, (p0[0] + t0[0] * 6, p0[1] + t0[1] * 6), mid,
                                                (p1[0] - t1[0] * 6, p1[1] - t1[1] * 6), p1], 3), 1.5)
                    else:
                        pts = resample(bezier(p0, t0, p1, t1), 1.5)
                    c = {"id": len(lanes) + len(conns), "kind": "conn", "turn": kind, "node": nid, "from_lane": li,
                         "to_lane": lo, "pts": pts,
                         "speed": {"straight": 15.0 if n["deg"] >= 3 else Lin["speed"], "right": 8.5, "left": 10.0,
                                   "uturn": 6.0}[kind]}
                    conns.append(c)
                    Lin.setdefault("next", []).append(c["id"])
                    c["next"] = [lo]
            if n["deg"] >= 3:
                self.junctions[nid] = {"id": nid, "x": round(n["x"], 2), "y": round(n["y"], 2),
                                       "r": round(self.jr.get(nid, 8.0) + 5.5, 1), "signal": False,
                                       "groups": {str(k): v for k, v in groups.items()}}
                for li in ins:
                    lanes[li]["junction"] = nid
                    lanes[li]["group"] = groups.get(lanes[li]["edge"], "B")
        self.lanes = lanes + conns
        # drop lanes that can never be left (no next and not an exit): keep, cars despawn there
        log(f"   lanes: {sum(1 for l in self.lanes if l['kind'] == 'road')} road, {len(conns)} connectors, "
            f"{len(self.junctions)} junctions, length {sum(plen(l['pts']) for l in self.lanes):.0f} u")

    # ---------------------------------------------------------- dresser rerun
    def dress_items(self) -> List[dict]:
        hb, hg = self.hb, self.hg
        import hub_dress
        from hub_props import PropLib
        hub, g = self.hub, self.g
        pal = hub_dress.DESERT_PALETTE if hub.style_name == "desert" else hub_dress.GREEN_PALETTE
        lib = PropLib()
        sizes = {f"canon:{n}": tuple(r["size"]) for n, r in lib.canon.items()}
        try:
            for pc in json.loads((hb.EXPANSION_DIR / "kits" / "kit_lawford_street.json").read_text("utf-8"))["pieces"]:
                if isinstance(pc, dict) and pc.get("size"):
                    sizes[f"street:{pc['name']}"] = tuple(pc["size"])
        except Exception:
            pass
        self.sizes = sizes
        d = hub_dress.Dresser(g, hub.seed, pal, sizes)
        doors = self.report.get("doors_detail", [])
        keep = [(x["x"] + x["facing"][0] * 3.0, x["y"] + x["facing"][1] * 3.0, 6.0) for x in doors]
        keep += [(x["x"], x["y"], 4.0) for x in doors]
        sp = self.report.get("spawn", {}).get("pos")
        if sp:
            keep.append((sp[0], sp[1], 6.0))
        d.reserve_points(keep)
        roads = hub.bp["roads"]
        d.fountains()
        d.traffic_lights(roads)
        d.street_lamps(roads)
        d.plazas()
        return d.items

    # ---------------------------------------------------------- features
    def features(self, items: List[dict]) -> dict:
        hg = self.hg
        out = {}
        # traffic-light masts -> junction approach group
        masts = []
        for it in items:
            if it["ref"] != "street:traffic_light_mast":
                continue
            best = None
            for nid, J in self.junctions.items():
                dd = math.hypot(J["x"] - it["x"], J["y"] - it["y"])
                if dd < 60 and (best is None or dd < best[0]):
                    best = (dd, nid)
            if best is None:
                continue
            J = self.junctions[best[1]]
            J["signal"] = True
            a = ang(it["x"] - J["x"], it["y"] - J["y"])
            grp = "A"
            bestd = 9.0
            for L in self.lanes:
                if L.get("junction") == J["id"] and L["kind"] == "road":
                    p = L["pts"][-1]
                    dd = abs(angdiff(ang(p[0] - J["x"], p[1] - J["y"]), a))
                    if dd < bestd:
                        bestd, grp = dd, L["group"]
            masts.append({"x": it["x"], "y": it["y"], "h": it["h"], "node": J["id"], "group": grp})
        out["masts"] = masts
        for J in self.junctions.values():
            if J["signal"]:
                J["cycle"] = list(SIGNAL_CYCLE)
                J["offset"] = round(self.rng.uniform(0, sum(SIGNAL_CYCLE)), 1)
        # fountains (street fountain_tiered: 10.6 high, canon fountain_tree / fountain_tiered)
        fountains = []
        for it in items:
            if "fountain" not in it["ref"]:
                continue
            s = it.get("s", 1.0)
            size = self.sizes.get(it["ref"], (10.7, 10.7, 10.6))
            fountains.append({"x": it["x"], "y": it["y"], "s": s, "ref": it["ref"],
                              "top": round(size[2] * s, 2), "r": round(size[0] / 2 * s, 2)})
        out["fountains"] = fountains
        # plazas: large plaza components -> pigeons + crowd murmur
        from scipy import ndimage
        g = self.g
        lab, n = ndimage.label(g.kind == hg.K_PLAZA)
        plazas = []
        if n:
            edt = ndimage.distance_transform_edt(lab > 0) * hg.G
            for i in range(1, n + 1):
                m = lab == i
                area = float(m.sum()) * hg.G * hg.G
                if area < 900:
                    continue
                sub = np.where(m, edt, 0)
                iy, ix = np.unravel_index(np.argmax(sub), sub.shape)
                x, y = g.center(iy, ix)
                # pigeon spots: a few open cells away from the centre (fountain)
                ys, xs = np.nonzero(m & (edt > 4.0))
                spots = []
                for _ in range(min(3, 1 + int(area // 2500))):
                    if not len(ys):
                        break
                    k = self.rng.randrange(len(ys))
                    px, py = g.center(int(ys[k]), int(xs[k]))
                    if all(math.hypot(px - f["x"], py - f["y"]) > f["r"] + 4 for f in fountains):
                        spots.append(R2((px, py)))
                # crowd murmur points spread over the plaza (45-u lattice)
                crowd = []
                ys2, xs2 = np.nonzero(m)
                for k in self.rng.sample(range(len(ys2)), min(len(ys2), 400)):
                    cx_, cy_ = g.center(int(ys2[k]), int(xs2[k]))
                    if all(math.hypot(cx_ - a, cy_ - b) > 45 for a, b in crowd):
                        crowd.append(R2((cx_, cy_)))
                plazas.append({"crowd": crowd, "x": round(x, 2), "y": round(y, 2), "area": round(area),
                               "r": round(min(60.0, math.sqrt(area / math.pi) + 10), 1), "pigeons": spots})
        out["plazas"] = plazas
        # door neon signs (kit:sign_neon_4x1 at door + 0.35 facing, z 5.6, face 0.45 out)
        signs = []
        neon = [(1.0, 0.25, 0.65), (0.2, 0.85, 1.0), (1.0, 0.55, 0.15), (0.55, 1.0, 0.3), (0.85, 0.35, 1.0),
                (1.0, 0.9, 0.3)]
        venue = ("casino", "hotel", "multiplex", "bar", "club", "palace", "bowling", "motel", "diner", "salon")
        for dd in self.report.get("doors_detail", []):
            fx, fy = dd["facing"]
            name = (dd.get("name") or "").lower()
            casino = "casino" in name or "palace" in name
            mode = "chase" if casino else ("flicker" if self.rng.random() < 0.3 else "pulse")
            if not any(v in name for v in venue) and mode == "pulse" and self.rng.random() < 0.5:
                mode = "steady"
            signs.append({"x": round(dd["x"] + fx * 0.47, 3), "y": round(dd["y"] + fy * 0.47, 3), "z": 6.1,
                          "h": round((dd["heading"] + 180.0) % 360.0, 2), "w": 3.9, "hgt": 0.85,
                          "color": list(neon[self.rng.randrange(len(neon))]), "mode": mode,
                          "casino": casino, "name": dd.get("name")})
        out["signs"] = signs
        # searchlights on the roofs of casinos / hotels / big venues (strip hubs: more)
        blds = {b["id"]: b for b in self.hub.buildings}
        lights = []
        used = set()
        for dd in self.report.get("doors_detail", []):
            name = (dd.get("name") or "").lower()
            if not any(v in name for v in ("casino", "hotel", "multiplex", "palace", "club")):
                continue
            b = blds.get(dd.get("building_id"))
            if b is None or b["id"] in used:
                continue
            used.add(b["id"])
            poly = b["polygon"]
            cx, cy = b["centroid"]
            if not point_in_poly(cx, cy, poly):
                cx, cy = poly[0]
            # two lights inset toward the door side
            fx, fy = dd["facing"]
            tx, ty = -fy, fx
            pair = []
            for k in (-1, 1):
                px = cx + tx * k * min(10.0, b["obb"]["w"] * 0.2) + fx * 4
                py = cy + ty * k * min(10.0, b["obb"]["w"] * 0.2) + fy * 4
                if not point_in_poly(px, py, poly):
                    px, py = cx, cy
                pair.append((px, py))
            for i, (px, py) in enumerate(pair):
                lights.append({"x": round(px, 2), "y": round(py, 2), "z": round(float(b["height"]) + 0.3, 2),
                               "h0": round(math.degrees(math.atan2(-fx, fy)) + (35 if i else -35), 1),
                               "sweep": 55.0, "period": round(self.rng.uniform(7.0, 11.0), 1),
                               "phase": round(self.rng.uniform(0, 1), 2), "name": dd.get("name")})
            if len(lights) >= (12 if self.theme.get("strip") else 6):
                break
        if self.theme.get("strip") and len(lights) < 6:
            # strip hubs: also the tallest towers get a beam
            for b in sorted(self.hub.buildings, key=lambda b: -float(b.get("height", 0))):
                if len(lights) >= 8:
                    break
                if b["id"] in used or float(b.get("height", 0)) < 30 or b["area"] < 900:
                    continue
                used.add(b["id"])
                cx, cy = b["centroid"]
                if not point_in_poly(cx, cy, b["polygon"]):
                    continue
                lights.append({"x": round(cx, 2), "y": round(cy, 2), "z": round(float(b["height"]) + 0.3, 2),
                               "h0": round(self.rng.uniform(0, 360), 1), "sweep": 70.0,
                               "period": round(self.rng.uniform(8.0, 12.0), 1),
                               "phase": round(self.rng.uniform(0, 1), 2), "name": "tower %d" % b["id"]})
        out["searchlights"] = lights
        # manholes on lane centres (urban roads), spaced
        manholes = []
        cand = [L for L in self.lanes if L["kind"] == "road" and plen(L["pts"]) > 40]
        self.rng.shuffle(cand)
        target = max(2, min(12, int(sum(plen(L["pts"]) for L in cand) / 600)))
        for L in cand:
            if len(manholes) >= target:
                break
            pts = L["pts"]
            p = pts[len(pts) // 2]
            if all(math.hypot(p[0] - m["x"], p[1] - m["y"]) > 90 for m in manholes):
                manholes.append({"x": round(p[0], 2), "y": round(p[1], 2)})
        out["manholes"] = manholes
        # water edge (sea/shallow next to walkable ground) -> harbour audio + gulls
        water = []
        K = g.kind
        wm = np.isin(K, [hg.K_WATER, hg.K_SHALLOW])
        if wm.sum() > 400:
            walk = np.isin(K, list(hg.WALKABLE))
            edge = wm & ndimage.binary_dilation(walk, iterations=2)
            ys, xs = np.nonzero(edge)
            if len(ys):
                pts = [g.center(int(a), int(b)) for a, b in zip(ys, xs)]
                self.rng.shuffle(pts)
                for p in pts:
                    if all(math.hypot(p[0] - q[0], p[1] - q[1]) > 70 for q in water):
                        water.append(R2(p))
                    if len(water) >= 24:
                        break
        out["water"] = water
        return out

    def audio(self, f: dict) -> List[dict]:
        em = []
        for L in self.lanes:
            if L["kind"] != "road":
                continue
            pts = L["pts"]
            if L["idx"] != 0:
                continue
            for p in resample(pts, 45.0)[::1]:
                em.append({"kind": "traffic", "x": round(p[0], 1), "y": round(p[1], 1), "r": 45.0})
        # thin out traffic emitters
        thin = []
        for e in em:
            if all(math.hypot(e["x"] - t["x"], e["y"] - t["y"]) > 35 for t in thin):
                thin.append(e)
        em = thin
        for fo in f["fountains"]:
            em.append({"kind": "fountain", "x": fo["x"], "y": fo["y"], "r": 30.0 + fo["r"]})
        for s in f["signs"]:
            if s["casino"]:
                em.append({"kind": "casino", "x": s["x"], "y": s["y"], "r": 28.0})
        for p in f["plazas"]:
            for q in p.get("crowd", [[p["x"], p["y"]]]):
                em.append({"kind": "crowd", "x": q[0], "y": q[1], "r": 38.0})
        if self.scene in HARBOUR_HUBS or self.theme.get("harbour"):
            for w in f["water"]:
                em.append({"kind": "harbour", "x": w[0], "y": w[1], "r": 110.0})
        return em

    def build(self) -> dict:
        t0 = time.time()
        self.clean_graph()
        self.build_lanes()
        self.connect()
        items = self.dress_items()
        f = self.features(items)
        lanes_out = []
        for L in self.lanes:
            rec = {"id": L["id"], "k": "r" if L["kind"] == "road" else "c", "pts": [R2(p) for p in L["pts"]],
                   "v": L["speed"], "next": L.get("next", [])}
            if L["kind"] == "road":
                rec.update({"edge": L["edge"], "idx": L["idx"], "n": L["n"], "w": L["w"]})
                if L.get("exit"):
                    rec["exit"] = 1
                if L.get("entry"):
                    rec["entry"] = 1
                if "junction" in L:
                    rec["j"] = L["junction"]
                    rec["g"] = L["group"]
            else:
                rec.update({"turn": L["turn"], "node": L["node"], "from": L["from_lane"], "to": L["to_lane"]})
            lanes_out.append(rec)
        data = {
            "schema": "7m.ambience", "version": 1, "generated_by": "tools/expansion/ambience_builder.py",
            "scene": self.scene, "sector_id": self.hub.sector_id, "style": self.hub.style_name,
            "density": self.theme["density"], "strip": bool(self.theme.get("strip")),
            "harbour": self.scene in HARBOUR_HUBS or bool(self.theme.get("harbour")),
            "lanes": lanes_out,
            "junctions": list(self.junctions.values()),
            **f,
        }
        data["audio"] = self.audio(f)
        data["stats"] = {
            "road_lanes": sum(1 for l in lanes_out if l["k"] == "r"),
            "connectors": sum(1 for l in lanes_out if l["k"] == "c"),
            "lane_length": round(sum(plen(l["pts"]) for l in lanes_out)),
            "junctions": len(self.junctions), "signals": sum(1 for j in self.junctions.values() if j["signal"]),
            "masts": len(f["masts"]), "fountains": len(f["fountains"]), "plazas": len(f["plazas"]),
            "signs": len(f["signs"]), "searchlights": len(f["searchlights"]), "manholes": len(f["manholes"]),
            "water_points": len(f["water"]), "audio_emitters": len(data["audio"]),
            "build_seconds": round(time.time() - t0, 1),
        }
        return data


def point_in_poly(x, y, poly) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xi = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xi > x:
                inside = not inside
    return inside


# --------------------------------------------------------------------------
# synthesized assets (no suitable ambience sounds ship with the game)
# --------------------------------------------------------------------------

SR = 22050


def _write_wav(path: Path, sig: np.ndarray):
    sig = np.clip(sig, -1, 1)
    data = (sig * 32000).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def _loopable(sig: np.ndarray, fade: float = 0.6) -> np.ndarray:
    """Crossfade the tail into the head so the loop is seamless."""
    n = int(fade * SR)
    head, tail = sig[:n].copy(), sig[-n:].copy()
    t = np.linspace(0, 1, n)
    out = sig[:-n].copy()
    out[:n] = head * np.sqrt(t) + tail * np.sqrt(1 - t)
    return out


def _lp(x, a):
    """One-pole low-pass (a = 0..1 smoothing)."""
    from scipy.signal import lfilter
    return lfilter([1 - a], [1, -a], x)


def _bp(x, lo, hi, order=2):
    from scipy.signal import butter, sosfilt
    sos = butter(order, [lo / (SR / 2), hi / (SR / 2)], btype="band", output="sos")
    return sosfilt(sos, x)


def _norm(x, peak=0.8):
    m = np.max(np.abs(x)) or 1
    return x / m * peak


def synth_sounds():
    rng = np.random.default_rng(7)
    T = 14.0
    n = int(T * SR)
    t = np.arange(n) / SR
    out = {}
    # traffic hum: brown-ish rumble + passing tyres swells
    rumble = _lp(rng.standard_normal(n), 0.995)
    hiss = _bp(rng.standard_normal(n), 300, 2500)
    env = np.zeros(n)
    for _ in range(9):
        c = rng.uniform(0.5, T - 0.5)
        wdt = rng.uniform(0.8, 2.2)
        env += np.exp(-((t - c) / wdt) ** 2) * rng.uniform(0.4, 1.0)
    engine = np.sin(2 * np.pi * (48 + 6 * np.sin(2 * np.pi * 0.1 * t)) * t) * 0.15
    sig = _norm(rumble) * 0.55 + _norm(hiss) * (0.12 + 0.4 * env / env.max()) + engine * (0.4 + 0.6 * env / env.max())
    out["traffic"] = _norm(_loopable(sig), 0.7)
    # fountain: bright filtered noise with bubbling modulation
    wn = rng.standard_normal(n)
    splash = _bp(wn, 600, 6000)
    bub = np.zeros(n)
    for _ in range(900):
        c = int(rng.uniform(0, n - 600))
        f = rng.uniform(500, 2200)
        L = int(rng.uniform(150, 500))
        tt = np.arange(L) / SR
        bub[c:c + L] += np.sin(2 * np.pi * f * tt * (1 + 3 * tt)) * np.exp(-tt * 60) * rng.uniform(0.2, 0.6)
    mod = 0.8 + 0.2 * _lp(rng.standard_normal(n), 0.9995) * 20
    sig = _norm(splash) * mod * 0.7 + _norm(bub) * 0.35 + _norm(_lp(wn, 0.98)) * 0.25
    out["fountain"] = _norm(_loopable(sig), 0.65)
    # crowd murmur: babble of formant-filtered pulse trains
    babble = np.zeros(n)
    for v in range(14):
        f0 = rng.uniform(95, 230)
        ph = np.cumsum(2 * np.pi * (f0 * (1 + 0.08 * np.sin(2 * np.pi * rng.uniform(2, 5) * t + rng.uniform(0, 6)))) / SR)
        src = np.sign(np.sin(ph)) * 0.5 + rng.standard_normal(n) * 0.1
        # syllable envelope with pauses
        syl = (np.sin(2 * np.pi * rng.uniform(3, 5.5) * t + rng.uniform(0, 6)) > -0.2).astype(float)
        phrase = (_lp(rng.standard_normal(n), 0.9999) * 60 > -0.3).astype(float)
        e = _lp(syl * phrase, 0.995)
        f1 = rng.uniform(450, 800)
        f2 = rng.uniform(1100, 2000)
        voice = _bp(src, f1 * 0.8, f1 * 1.2) + 0.6 * _bp(src, f2 * 0.85, f2 * 1.15)
        babble += voice * e * rng.uniform(0.4, 1.0)
    sig = _bp(babble, 150, 3500) + _norm(_lp(rng.standard_normal(n), 0.99)) * 0.05
    out["crowd"] = _norm(_loopable(sig), 0.55)
    # casino: slot machine chimes + coin jingles over murmur
    sig = np.zeros(n)
    notes = [523.25, 659.25, 783.99, 1046.5, 1318.5, 1567.98]
    k = 0.0
    while k < T - 1.5:
        start = int(k * SR)
        kind = rng.random()
        if kind < 0.55:          # arpeggio
            for j in range(int(rng.integers(3, 7))):
                f = notes[int(rng.integers(0, len(notes)))]
                s0 = start + int(j * 0.09 * SR)
                L = int(0.35 * SR)
                if s0 + L >= n:
                    break
                tt = np.arange(L) / SR
                sig[s0:s0 + L] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 9) * 0.35
        else:                    # coin drop
            for j in range(int(rng.integers(6, 16))):
                s0 = start + int(rng.uniform(0, 0.9) * SR)
                L = int(0.12 * SR)
                if s0 + L >= n:
                    break
                tt = np.arange(L) / SR
                f = rng.uniform(3000, 5200)
                sig[s0:s0 + L] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 45) * 0.25
        k += rng.uniform(0.6, 1.6)
    sig = sig + np.pad(out["crowd"], (0, n - len(out["crowd"]))) * 0.35
    out["casino"] = _norm(_loopable(sig), 0.7)
    # harbour: waves + gull cries
    waves = _lp(rng.standard_normal(n), 0.97)
    swell = 0.5 + 0.5 * np.sin(2 * np.pi * t / 7.0) ** 2
    sig = _norm(waves) * swell * 0.6 + _norm(_bp(rng.standard_normal(n), 200, 1200)) * swell * 0.15
    for _ in range(5):
        c = int(rng.uniform(0.5, T - 2) * SR)
        for j in range(int(rng.integers(2, 4))):
            s0 = c + int(j * rng.uniform(0.25, 0.4) * SR)
            L = int(rng.uniform(0.25, 0.45) * SR)
            if s0 + L >= n:
                break
            tt = np.arange(L) / SR
            f = 1500 + 900 * np.sin(np.pi * tt / tt[-1]) - 600 * tt / tt[-1]
            ph = np.cumsum(2 * np.pi * f / SR)
            cry = (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)) * np.abs(np.sin(np.pi * tt / tt[-1])) ** 0.5
            sig[s0:s0 + L] += cry * 0.22
    out["harbour"] = _norm(_loopable(sig), 0.7)
    for k, v in out.items():
        _write_wav(SOUND_DIR / f"amb_{k}.wav", v.astype(np.float32))
        log(f"   wrote {SOUND_DIR / f'amb_{k}.wav'} ({len(v) / SR:.1f}s)")


def draw_textures():
    """Small procedural sprites for the client effects (RGBA PNG, *_bright = unlit)."""
    from PIL import Image
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    def save(name, arr):
        Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), "RGBA").save(TEX_DIR / name)
        log(f"   wrote {TEX_DIR / name}")

    S = 64
    yy, xx = np.mgrid[0:S, 0:S] / (S - 1) * 2 - 1
    r = np.sqrt(xx ** 2 + yy ** 2)
    # soft glow
    a = np.clip(1 - r, 0, 1) ** 2
    save("glow_bright.png", np.dstack([np.ones_like(a)] * 3 + [a]))
    # steam / mist puff (noisy soft disc)
    rng = np.random.default_rng(3)
    noise = rng.random((8, 8))
    from scipy.ndimage import zoom
    nz = zoom(noise, S / 8, order=3)[:S, :S]
    a = np.clip(1 - r, 0, 1) ** 1.5 * (0.6 + 0.4 * nz)
    save("puff.png", np.dstack([np.full_like(a, 0.92), np.full_like(a, 0.93), np.full_like(a, 0.95), a * 0.8]))
    # water droplet sprite
    a = np.clip(1 - r * 1.2, 0, 1) ** 1.2
    save("droplet_bright.png", np.dstack([0.75 + 0.25 * a, 0.88 + 0.12 * a, np.ones_like(a), a * 0.9]))
    # water streak sheet (tileable in V): vertical streaks
    W, H = 64, 128
    v = np.zeros((H, W))
    for _ in range(40):
        x = rng.integers(0, W)
        y0 = rng.integers(0, H)
        L = rng.integers(10, 50)
        for k in range(L):
            v[(y0 + k) % H, x] += 0.6 * (1 - k / L)
            v[(y0 + k) % H, (x + 1) % W] += 0.3 * (1 - k / L)
    v = np.clip(v + 0.25, 0, 1)
    save("water_streak_bright.png", np.dstack([0.7 + 0.3 * v, 0.85 + 0.15 * v, np.ones_like(v), v * 0.75]))
    # ripple ring (tileable radially via texture offset on U)
    rr = np.clip(r, 0, 1)
    ring = (0.5 + 0.5 * np.sin(rr * 26)) * np.clip(1 - rr, 0, 1) * (rr > 0.15)
    save("ripple_bright.png", np.dstack([0.8 + 0.2 * ring, 0.9 + 0.1 * ring, np.ones_like(ring), ring * 0.55]))
    # chase bulbs: 1 lit of 4 along U (tiles)
    W, H = 64, 16
    yy2, xx2 = np.mgrid[0:H, 0:W]
    a = np.zeros((H, W))
    for i in range(4):
        cx = 8 + i * 16
        d = np.sqrt(((xx2 - cx) / 5.0) ** 2 + ((yy2 - 7.5) / 5.0) ** 2)
        a = np.maximum(a, np.clip(1 - d, 0, 1) * (1.0 if i == 0 else 0.18))
    save("chase_bright.png", np.dstack([np.ones_like(a), np.ones_like(a) * 0.95, np.ones_like(a) * 0.8, a]))
    # bird (2 frames side by side: wings up / wings down), dark silhouette
    W, H = 64, 32
    img = np.zeros((H, W, 4))
    from PIL import ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    col = (70, 72, 80, 255)
    for f, up in ((0, True), (1, False)):
        ox = f * 32
        dr.ellipse((ox + 11, 13, ox + 21, 19), fill=col)            # body
        dr.ellipse((ox + 19, 11, ox + 24, 16), fill=col)            # head
        if up:
            dr.polygon([(ox + 13, 15), (ox + 4, 3), (ox + 17, 14)], fill=col)
            dr.polygon([(ox + 15, 15), (ox + 24, 4), (ox + 19, 15)], fill=col)
        else:
            dr.polygon([(ox + 13, 16), (ox + 3, 26), (ox + 17, 17)], fill=col)
            dr.polygon([(ox + 15, 16), (ox + 25, 27), (ox + 19, 16)], fill=col)
        dr.polygon([(ox + 11, 15), (ox + 6, 13), (ox + 6, 18)], fill=col)   # tail
    im.save(TEX_DIR / "bird.png")
    log(f"   wrote {TEX_DIR / 'bird.png'}")
    # standing pigeon (frame 0) / pecking pigeon (frame 1), side view, facing +x
    im = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    body, dark, neck, leg = (118, 122, 135, 255), (78, 82, 95, 255), (96, 125, 110, 255), (190, 110, 110, 255)
    for f in (0, 1):
        ox = f * 32
        dr.ellipse((ox + 8, 13, ox + 22, 23), fill=body)                       # body
        dr.polygon([(ox + 9, 16), (ox + 2, 20), (ox + 9, 21)], fill=dark)       # tail
        dr.ellipse((ox + 10, 15, ox + 19, 20), fill=(105, 108, 122, 255))      # wing
        dr.line([(ox + 14, 23), (ox + 14, 28)], fill=leg, width=1)
        dr.line([(ox + 17, 23), (ox + 17, 28)], fill=leg, width=1)
        if f == 0:
            dr.ellipse((ox + 17, 9, ox + 23, 17), fill=neck)                   # neck
            dr.ellipse((ox + 19, 6, ox + 25, 12), fill=dark)                   # head
            dr.polygon([(ox + 25, 9), (ox + 28, 10), (ox + 25, 11)], fill=(60, 50, 50, 255))
        else:
            dr.ellipse((ox + 19, 17, ox + 25, 24), fill=neck)
            dr.ellipse((ox + 22, 22, ox + 28, 28), fill=dark)
            dr.polygon([(ox + 27, 26), (ox + 29, 29), (ox + 26, 28)], fill=(60, 50, 50, 255))
    im.save(TEX_DIR / "pigeon.png")
    log(f"   wrote {TEX_DIR / 'pigeon.png'}")
    # manhole cover
    S2 = 64
    yy, xx = np.mgrid[0:S2, 0:S2] / (S2 - 1) * 2 - 1
    r = np.sqrt(xx ** 2 + yy ** 2)
    base_ = 0.16 + 0.06 * ((np.sin(xx * 40) > 0.6) | (np.sin(yy * 40) > 0.6)) * (r < 0.8)
    rim = (r > 0.82) & (r < 0.97)
    c = np.where(rim, 0.28, base_)
    a = (r < 0.97).astype(float)
    save("manhole.png", np.dstack([c, c * 0.98, c * 0.95, a]))
    # searchlight beam (U across, V along: bright core fading to the tip)
    W, H = 32, 128
    u = np.linspace(-1, 1, W)[None, :]
    v = np.linspace(0, 1, H)[:, None]
    a = np.clip(1 - np.abs(u) ** 1.6, 0, 1) * (1 - v) ** 1.3 * 0.55
    save("beam_bright.png", np.dstack([np.ones_like(a), np.ones_like(a) * 0.97, np.ones_like(a) * 0.88, a]))


# --------------------------------------------------------------------------

def built_scenes() -> List[str]:
    out = []
    for bp in sorted((REPO / "data" / "expansion" / "citymap").glob("*.blueprint.json")):
        scene = bp.name[:-len(".blueprint.json")]
        if (SCENES / scene / "__optimized__" / "hub.json").exists():
            out.append(scene)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("scenes", nargs="+")
    sub.add_parser("sounds")
    sub.add_parser("textures")
    a = ap.parse_args(argv)
    if a.cmd == "sounds":
        synth_sounds()
        return 0
    if a.cmd == "textures":
        draw_textures()
        return 0
    scenes = built_scenes() if a.scenes == ["all"] else a.scenes
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = {}
    for s in scenes:
        log(f"== {s}")
        data = AmbienceBuilder(s).build()
        (OUT_DIR / f"{s}.json").write_text(json.dumps(data, separators=(",", ":")), "utf-8")
        summary[s] = data["stats"]
        log("   " + json.dumps(data["stats"]))
    if len(scenes) > 1:
        (OUT_DIR / "_summary.json").write_text(json.dumps(summary, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
