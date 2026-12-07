#!/usr/bin/env python3
"""Showcase / test harness for the procedural building generator.

Builds every style on sample footprints and real footprints (with their map
doors) from the city-map blueprints, bakes them with a sunset BakeEnv, writes
.egg/.bam files and renders offscreen contact sheets + street views.

    python3 tools/expansion/facade_preview.py                 # everything
    python3 tools/expansion/facade_preview.py styles          # style sheet only
    python3 tools/expansion/facade_preview.py real Lawford 12 # 12 real Lawford footprints
    python3 tools/expansion/facade_preview.py street Curam    # a block of real Curam footprints
    python3 tools/expansion/facade_preview.py stats           # tri/time stats over all 975 footprints

Outputs: <scratch>/after/facades_*.png ; models in <scratch>/facades/ (or $FACADE_OUT).
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import facades  # noqa: E402
import sm_common  # noqa: E402
from sm_common import EggWriter, bake_vertex, copy_txo  # noqa: E402

SCRATCH = Path(os.environ.get("FACADE_SCRATCH", "/private/tmp/claude-501/s/215481781854/scratchpad"))
OUT_DIR = Path(os.environ.get("FACADE_OUT", SCRATCH / "facades"))
IMG_DIR = SCRATCH / "after"
CITYMAP = sm_common.EXPANSION_DIR / "citymap"


# --------------------------------------------------------------------------
# sample footprints
# --------------------------------------------------------------------------

def rect(cx, cy, w, d, ang=0.0):
    pts = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]


def lshape(cx, cy, w, d, cut_w, cut_d):
    x0, y0 = cx - w / 2, cy - d / 2
    return [(x0, y0), (x0 + w, y0), (x0 + w, y0 + d - cut_d), (x0 + w - cut_w, y0 + d - cut_d),
            (x0 + w - cut_w, y0 + d), (x0, y0 + d)]


def roundish(cx, cy, rx, ry, n=16):
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def front_door(poly, frac=0.5, width=2.4):
    """Door on the first edge (south facade for the sample shapes)."""
    a, b = poly[0], poly[1]
    x, y = a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac
    dx, dy = b[0] - a[0], b[1] - a[1]
    nx, ny = dy, -dx
    h = math.degrees(math.atan2(nx, -ny))   # Panda H whose -Y... facing = (-sin h, cos h)
    # facing = outward normal: H with (-sin h, cos h) = n  ->  h = atan2(-nx, ny)
    h = math.degrees(math.atan2(-nx, ny))
    return [{"x": x, "y": y, "heading": h, "width": width}]


SAMPLES = [
    # (style, poly, height, roof, rgb)
    ("strip_casino_tower", rect(0, 0, 70, 55), 40.0, "flat", (60, 58, 52)),
    ("strip_entertainment", rect(0, 0, 50, 36), 22.0, "flat", (60, 58, 52)),
    ("strip_hotel", rect(0, 0, 44, 20), 30.0, "flat", (60, 58, 52)),
    ("motel", lshape(0, 0, 44, 30, 26, 14), 12.0, "flat", (60, 58, 52)),
    ("desert_house", rect(0, 0, 18, 14), 9.0, "flat", (60, 58, 52)),
    ("desert_house", lshape(0, 0, 20, 16, 8, 7), 9.0, "pitched", (170, 90, 60)),
    ("suburban_house", rect(0, 0, 16, 12), 10.0, "pitched", (70, 60, 55)),
    ("trailer", rect(0, 0, 22, 8), 7.0, "flat", (220, 220, 220)),
    ("gas_station", rect(0, 0, 34, 26), 10.0, "flat", (60, 58, 52)),
    ("shop_row", rect(0, 0, 40, 14), 14.0, "flat", (60, 58, 52)),
    ("city_shop_row", rect(0, 0, 36, 16), 18.0, "flat", (60, 58, 52)),
    ("office_tower", rect(0, 0, 32, 30), 55.0, "flat", (60, 58, 52)),
    ("civic", rect(0, 0, 52, 40), 22.0, "flat", (60, 58, 52)),
    ("warehouse", rect(0, 0, 44, 26), 13.0, "flat", (60, 58, 52)),
    ("factory", rect(0, 0, 40, 28), 15.0, "pitched", (90, 60, 50)),
    ("curam_brick_terrace", rect(0, 0, 36, 12), 18.0, "pitched", (60, 55, 50)),
    ("curam_brick_terrace", lshape(0, 0, 30, 24, 16, 12), 16.0, "flat", (50, 50, 48)),
    ("curam_pub", rect(0, 0, 22, 14), 16.0, "pitched", (80, 60, 45)),
    ("stimato_mediterranean", rect(0, 0, 30, 14), 16.0, "pitched", (180, 100, 60)),
    ("stimato_mediterranean", lshape(0, 0, 26, 22, 12, 10), 14.0, "flat", (60, 58, 52)),
    ("villa", rect(0, 0, 22, 16), 14.0, "pitched", (180, 100, 60)),
    ("stadium", roundish(0, 0, 50, 38, 20), 24.0, "flat", (90, 90, 90)),
    ("church", rect(0, 0, 18, 40, 90), 20.0, "pitched", (70, 70, 70)),
    ("prison", rect(0, 0, 60, 46), 20.0, "flat", (60, 60, 60)),
    ("shed", rect(0, 0, 7, 5), 6.0, "pitched", (100, 70, 50)),
    ("boat", roundish(0, 0, 14, 5, 10), 8.0, "flat", (40, 60, 120)),
]


# --------------------------------------------------------------------------
# real footprints
# --------------------------------------------------------------------------

def load_hub(scene: str):
    bj = json.loads((CITYMAP / f"{scene}.buildings.json").read_text("utf-8"))
    bp = json.loads((CITYMAP / f"{scene}.blueprint.json").read_text("utf-8"))
    doors_by_b: Dict[int, List[dict]] = {}
    for d in bp.get("doors", []):
        if d.get("building_id") is None or not d.get("door_world"):
            continue
        dw = d["door_world"]
        doors_by_b.setdefault(d["building_id"], []).append(
            {"x": dw[0], "y": dw[1], "heading": d.get("heading_deg", 0.0), "width": 2.4, "name": d.get("name")})
    return bj["buildings"], doors_by_b


def build_rec(scene: str, rec: dict, doors_by_b, style: Optional[str] = None):
    st = style or facades.pick_style(scene, rec)
    t0 = time.time()
    m = facades.build_building(rec["polygon"], rec["height"], style=st, roof=rec["roof_type"],
                               roof_rgb=rec["roof_rgb"], seed=rec["id"], doors=doors_by_b.get(rec["id"], []))
    return st, m, time.time() - t0


# --------------------------------------------------------------------------
# bake + write
# --------------------------------------------------------------------------

def bake_to_bam(mesh: facades.BuildingMesh, path: Path, offset=(0.0, 0.0, 0.0), ground: Optional[Sequence] = None,
                subdiv: float = 4.0) -> Path:
    env = facades.sunset_env(mesh.lights)
    ew = EggWriter()
    ox, oy, oz = offset
    quads = list(mesh.quads)
    if ground:
        from geom import poly as gpoly
        x0, y0, x1, y1, z = ground
        quads.append(gpoly([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], "floor_sidewalk03", 3.0, uv_axes="xy"))
        quads[-1].subdiv = 6.0
    for q in quads:
        for sq in q.subdivide(getattr(q, "subdiv", subdiv)):
            cols = [bake_vertex(p, sq.normal_at(i), env) for i, p in enumerate(sq.pts)]
            if ox or oy or oz:
                sq = sm_common.Quad([(p[0] + ox, p[1] + oy, p[2] + oz) for p in sq.pts], sq.uvs, sq.tex, sq.normal,
                                    sq.shade, sq.group, sq.vnormals)
            ew.add_quad(sq, cols)
    for c in mesh.collision:
        ew.add_collision(sm_common.CollisionPoly([(p[0] + ox, p[1] + oy, p[2] + oz) for p in c.pts]))
    path.parent.mkdir(parents=True, exist_ok=True)
    missing = copy_txo({q.tex for q in quads}, path.parent)
    if missing:
        print("  missing textures:", missing)
    egg = path.with_suffix(".egg")
    ew.write(egg)
    return sm_common.egg_to_bam(egg, path)


# --------------------------------------------------------------------------
# offscreen render
# --------------------------------------------------------------------------

_BASE = None


def _base(w=900, h=700):
    global _BASE
    if _BASE is None:
        from panda3d.core import loadPrcFileData
        loadPrcFileData("", f"window-type offscreen\nwin-size {w} {h}\naudio-library-name null\n"
                            f"notify-level-pnmimage error\nnotify-level-egg2pg error\nmodel-path {sm_common.REPO_ROOT}\n"
                            "framebuffer-multisample 1\nmultisamples 4\n")
        from direct.showbase.ShowBase import ShowBase
        _BASE = ShowBase()
        _BASE.setBackgroundColor(0.42, 0.36, 0.46, 1)
        sm_common._PANDA_BASE = _BASE
    return _BASE


def _load(path: Path):
    from panda3d.core import Filename, ModelPool, TransparencyAttrib
    base = _base()
    fn = Filename.fromOsSpecific(str(path))
    ModelPool.releaseModel(fn)
    np = base.loader.loadModel(fn, noCache=True)
    for g in np.findAllMatches("**/geom_*_bright"):
        g.setColor(1, 1, 1, 1, 10)
    for g in np.findAllMatches("**/collision"):
        g.hide()
    return np


def render_views(models: Sequence[Path], views: Sequence[Tuple[Tuple[float, float, float], Tuple[float, float, float]]],
                 out_paths: Sequence[Path], fov=60.0, size=(1280, 800)):
    from panda3d.core import Filename, PerspectiveLens
    base = _base(*size)
    root = base.render.attachNewNode("scene")
    for m in models:
        _load(m).reparentTo(root)
    lens = PerspectiveLens()
    lens.setFov(fov)
    lens.setAspectRatio(size[0] / size[1])
    lens.setNearFar(0.5, 3000)
    base.cam.node().setLens(lens)
    for (pos, look), op in zip(views, out_paths):
        base.camera.setPos(*pos)
        base.camera.lookAt(*look)
        base.graphicsEngine.renderFrame()
        base.graphicsEngine.renderFrame()
        base.win.saveScreenshot(Filename.fromOsSpecific(str(op)))
    root.removeNode()


def render_cell(model: Path, out: Path, heading=35.0, pitch=22.0, size=(560, 440), front=(0.0, -1.0)):
    from panda3d.core import Filename, PerspectiveLens
    base = _base()
    np = _load(model)
    np.reparentTo(base.render)
    mn, mx = np.getTightBounds()
    gnd = _ground_np()
    gnd.reparentTo(base.render)
    gnd.setPos((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2] - 0.02)
    c = (mn + mx) * 0.5
    r = (mx - mn).length() * 0.5
    lens = PerspectiveLens()
    lens.setFov(40)
    lens.setAspectRatio(size[0] / size[1])
    lens.setNearFar(0.5, 4000)
    base.cam.node().setLens(lens)
    fa = math.atan2(front[0], -front[1])  # angle of the front normal
    a = fa + math.radians(heading)
    dist = r / math.tan(math.radians(18)) * 0.95
    cam = (c[0] - math.sin(-a) * 0 + front[0] * 0, 0, 0)
    dx, dy = math.sin(a), -math.cos(a)
    base.camera.setPos(c[0] + dx * dist * math.cos(math.radians(pitch)), c[1] + dy * dist * math.cos(math.radians(pitch)),
                       c[2] + dist * math.sin(math.radians(pitch)))
    base.camera.lookAt(c)
    base.graphicsEngine.renderFrame()
    base.graphicsEngine.renderFrame()
    base.win.saveScreenshot(Filename.fromOsSpecific(str(out)))
    np.removeNode()
    gnd.detachNode()


_GROUND = None


def _ground_np():
    global _GROUND
    if _GROUND is None:
        from facades import BuildingMesh
        p = bake_to_bam(BuildingMesh(), OUT_DIR / "ground_tile.bam", ground=(-150, -150, 150, 150, 0.0))
        _GROUND = _load(p)
    return _GROUND


def contact_sheet(cells: List[Tuple[Path, str]], out: Path, cols=5, cell=(560, 440)):
    from PIL import Image, ImageDraw
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell[0], rows * cell[1]), (30, 30, 36))
    d = ImageDraw.Draw(sheet)
    for k, (p, label) in enumerate(cells):
        try:
            im = Image.open(p).convert("RGB").resize(cell)
        except Exception:
            continue
        x, y = (k % cols) * cell[0], (k // cols) * cell[1]
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + cell[0], y + 18], fill=(0, 0, 0))
        d.text((x + 4, y + 3), label, fill=(255, 230, 120))
    sheet.save(out)
    print("wrote", out)


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------

def cmd_styles(only: Optional[str] = None):
    cells = []
    tmp = OUT_DIR / "cells"
    tmp.mkdir(parents=True, exist_ok=True)
    for k, (st, poly, H, roof, rgb) in enumerate(SAMPLES):
        if only and only not in st:
            continue
        doors = front_door(poly, 0.5, 2.4)
        m = facades.build_building(poly, H, style=st, roof=roof, roof_rgb=rgb, seed=k * 7 + 3, doors=doors)
        bam = bake_to_bam(m, OUT_DIR / f"style_{k:02d}_{st}.bam")
        png = tmp / f"style_{k:02d}.png"
        a, b = poly[0], poly[1]
        n = (b[1] - a[1], -(b[0] - a[0]))
        L = math.hypot(*n)
        render_cell(bam, png, front=(n[0] / L, n[1] / L))
        cells.append((png, f"{st}  {m.tri_count()} tris  {len(m.lights)} lights"))
        print(f"{st:24s} tris={m.tri_count():6d} col={len(m.collision):3d} lights={len(m.lights)} props={len(m.props)}"
              f" style={m.style}")
    contact_sheet(cells, IMG_DIR / f"facades_styles{'_' + only if only else ''}.png")


def cmd_real(scene: str, n: int = 15, ids: Optional[List[int]] = None, tag: str = ""):
    recs, doors = load_hub(scene)
    if ids:
        sel = [r for r in recs if r["id"] in ids]
    else:
        # mix: all with doors first, then the largest
        withd = [r for r in recs if r["id"] in doors]
        rest = sorted([r for r in recs if r["id"] not in doors], key=lambda r: -r["area"])
        sel = (withd + rest)[:n]
    cells = []
    tmp = OUT_DIR / "cells"
    tmp.mkdir(parents=True, exist_ok=True)
    for r in sel:
        st, m, dt = build_rec(scene, r, doors)
        c = r["centroid"]
        bam = bake_to_bam(m, OUT_DIR / f"real_{scene}_{r['id']}.bam", offset=(-c[0], -c[1], 0.0))
        png = tmp / f"real_{scene}_{r['id']}.png"
        front = (0.0, -1.0)
        if m.door_spots:
            h = math.radians(m.door_spots[0]["heading"])
            front = (math.sin(h), -math.cos(h))
        render_cell(bam, png, front=front)
        nm = ",".join(d.get("name", "") or "" for d in doors.get(r["id"], []))[:30]
        cells.append((png, f"#{r['id']} {st} a={r['area']:.0f} {m.tri_count()}t {nm}"))
        print(f"#{r['id']:4d} {st:24s} area={r['area']:7.0f} h={r['height']:5.1f} {r['roof_type']:7s} "
              f"tris={m.tri_count():6d} {dt * 1000:6.0f}ms {nm}")
    contact_sheet(cells, IMG_DIR / f"facades_real_{scene}{tag}.png")


def cmd_street(scene: str, cx: Optional[float] = None, cy: Optional[float] = None, radius: float = 110.0,
               views: Optional[List[str]] = None, tag: str = ""):
    recs, doors = load_hub(scene)
    if cx is None:
        # the densest spot: centroid with most buildings within radius
        best = max(recs, key=lambda r: sum(1 for q in recs if math.hypot(q["centroid"][0] - r["centroid"][0],
                                                                         q["centroid"][1] - r["centroid"][1]) < radius))
        cx, cy = best["centroid"]
    sel = [r for r in recs if math.hypot(r["centroid"][0] - cx, r["centroid"][1] - cy) < radius]
    bams = []
    tris = 0
    for r in sel:
        st, m, dt = build_rec(scene, r, doors)
        tris += m.tri_count()
        bams.append(bake_to_bam(m, OUT_DIR / f"street_{scene}_{r['id']}.bam", offset=(-cx, -cy, 0.0)))
    from facades import BuildingMesh
    g = bake_to_bam(BuildingMesh(), OUT_DIR / f"street_{scene}_ground.bam",
                    ground=(-radius * 1.6, -radius * 1.6, radius * 1.6, radius * 1.6, -0.02))
    bams.append(g)
    print(f"street {scene}: {len(sel)} buildings, {tris} tris")
    vv = []
    outs = []
    if views:
        for k, v in enumerate(views):
            p, l = v.split(":")
            vv.append((tuple(float(x) for x in p.split(",")), tuple(float(x) for x in l.split(","))))
            outs.append(IMG_DIR / f"facades_street_{scene}{tag}_{k}.png")
    else:
        R = radius
        vv = [((0, -R * 1.25, R * 0.75), (0, 0, 0)), ((R * 0.9, R * 0.9, R * 0.5), (0, 0, 5)),
              ((-R * 0.35, -R * 0.2, 4.0), (R * 0.2, R * 0.3, 8.0))]
        outs = [IMG_DIR / f"facades_street_{scene}{tag}_{k}.png" for k in range(len(vv))]
    render_views(bams, vv, outs)
    for o in outs:
        print("wrote", o)


def cmd_stats():
    tot = 0
    by_style: Dict[str, List[int]] = {}
    t0 = time.time()
    fails = 0
    for f in sorted(CITYMAP.glob("*.buildings.json")):
        scene = f.name.split(".")[0]
        recs, doors = load_hub(scene)
        for r in recs:
            st, m, dt = build_rec(scene, r, doors)
            if m.style == "stub":
                fails += 1
            by_style.setdefault(st, []).append(m.tri_count())
            tot += 1
    print(f"{tot} buildings in {time.time() - t0:.1f}s, stub fallbacks: {fails}")
    for st, ts in sorted(by_style.items(), key=lambda kv: -len(kv[1])):
        ts.sort()
        print(f"  {st:24s} n={len(ts):4d} tris min/med/max {ts[0]:6d} {ts[len(ts) // 2]:6d} {ts[-1]:6d}")


def main(argv):
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    if not argv or argv[0] != "stats":
        _base()
    if not argv or argv[0] == "all":
        cmd_styles()
        for sc in ("Lawford", "Curam", "Stimato"):
            cmd_real(sc, 20)
            cmd_street(sc)
        cmd_stats()
        return
    c = argv[0]
    if c == "styles":
        cmd_styles(argv[1] if len(argv) > 1 else None)
    elif c == "real":
        ids = [int(x) for x in argv[3].split(",")] if len(argv) > 3 else None
        cmd_real(argv[1], int(argv[2]) if len(argv) > 2 else 15, ids, tag=("_" + argv[4]) if len(argv) > 4 else "")
    elif c == "street":
        cx = float(argv[2]) if len(argv) > 3 else None
        cy = float(argv[3]) if len(argv) > 3 else None
        cmd_street(argv[1], cx, cy, float(argv[4]) if len(argv) > 4 else 110.0, argv[5:] or None)
    elif c == "stats":
        cmd_stats()


if __name__ == "__main__":
    main(sys.argv[1:])
