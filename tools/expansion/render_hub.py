"""Offscreen renders of a hub sector (verification aid for hub_builder.py).

    python3 tools/expansion/render_hub.py <scene> <out_prefix> [--top] [name:x,y,z:lx,ly,lz ...]

``--top`` writes <out_prefix>_top.png (orthographic, whole hub, map
aspect) and <out_prefix>_compare.png (render beside the city-map image).
Each view writes <out_prefix>_<name>.png.  Loads every static shard plus
every entity (b*.lvl and p*.lvl sidecars) like the client does.
"""
import glob
import json
import math
import os
import re
import sys
from configparser import RawConfigParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
from panda3d.core import Filename, OrthographicLens, PerspectiveLens, loadPrcFileData  # noqa: E402

loadPrcFileData("", "model-path .\nwindow-type offscreen\naudio-library-name null\nnotify-level-pnmimage error\n"
                    "notify-level-egg2pg error\nwin-size 1600 1000\nframebuffer-multisample 1\nmultisamples 4")
from direct.showbase.ShowBase import ShowBase  # noqa: E402

scene, prefix = sys.argv[1], sys.argv[2]
args = sys.argv[3:]
base = ShowBase()
root = base.render.attachNewNode("s")
od = f"data/scenes/{scene}/__optimized__"
for f in sorted(glob.glob(f"{od}/static_*.bam")):
    base.loader.loadModel(f).reparentTo(root)
ENT = re.compile(r"^(Portal|Entity|MiniGameTrigger|Sign|Container|Obstacle)\s+<\w+>\s+'([^']*)'\s+'[^']*'\s+"
                 r"(StaticModel|AnimatedModel)\s+'([^']*)'\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)")
for lvl in glob.glob(f"{od}/*.lvl"):
    for line in open(lvl, encoding="latin-1"):
        m = ENT.match(line)
        if not m or "/static_" in m.group(4) or "/collision_" in m.group(4):
            continue
        cp = RawConfigParser(); cp.optionxform = str; cp.read(m.group(4), encoding="latin-1")
        if not cp.has_section("Model"):
            continue
        for stem in cp.options("Model"):
            for ext in (".bam", ".bam.pz", ".egg"):
                if os.path.exists(stem + ext):
                    np_ = base.loader.loadModel(stem + ext)
                    np_.reparentTo(root)
                    np_.setPos(float(m.group(5)), float(m.group(6)), float(m.group(7)))
                    np_.setH(float(m.group(8)))
                    break
base.setBackgroundColor(0.05, 0.05, 0.08, 1)


def shot(path):
    base.graphicsEngine.renderFrame(); base.graphicsEngine.renderFrame()
    base.win.saveScreenshot(Filename(path))


if "--top" in args:
    bp = json.load(open(f"data/expansion/citymap/{scene}.blueprint.json"))
    wb = bp["hub"]["world_bounds"]
    x0, x1, y0, y1 = wb["left"], wb["right"], wb["bottom"], wb["top"]
    W, H = x1 - x0, y1 - y0
    win_w, win_h = 1600, 1000
    s = max(W / win_w, H / win_h)
    lens = OrthographicLens(); lens.setFilmSize(win_w * s, win_h * s); lens.setNearFar(1, 3000)
    base.cam.node().setLens(lens)
    base.camera.setPos((x0 + x1) / 2, (y0 + y1) / 2, 1500); base.camera.lookAt((x0 + x1) / 2, (y0 + y1) / 2, 0)
    shot(f"{prefix}_top.png")
    from PIL import Image
    im = Image.open(f"{prefix}_top.png").convert("RGB")
    # crop to the map rectangle
    cw, ch = W / s, H / s
    left = (win_w - cw) / 2; top = (win_h - ch) / 2
    im = im.crop((int(left), int(top), int(left + cw), int(top + ch))).resize((994, 700))
    mp = Image.open(bp["hub"]["explored_png"]).convert("RGB")
    out = Image.new("RGB", (994 * 2 + 10, 700), (20, 20, 20))
    out.paste(mp, (0, 0)); out.paste(im, (1004, 0))
    out.save(f"{prefix}_compare.png")
    im.save(f"{prefix}_top.png")
    args = [a for a in args if a != "--top"]

plens = PerspectiveLens(); plens.setFov(75, 50); plens.setNearFar(0.5, 900)
base.cam.node().setLens(plens)
for a in args:
    name, pos, look = a.split(":")
    pos = [float(v) for v in pos.split(",")]; look = [float(v) for v in look.split(",")]
    base.camera.setPos(*pos); base.camera.lookAt(*look)
    shot(f"{prefix}_{name}.png")
print("ok")
