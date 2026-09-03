"""Offscreen renders of a sector: top-down map + optional street views.

Usage: python3 tools/expansion/render_sector.py <scene_name> [name:x,y,z:lx,ly,lz ...]
Writes /tmp/<scene>_top.png and /tmp/<scene>_<name>.png (verification aid)."""
import os, sys, glob, math, re
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[2])
from panda3d.core import loadPrcFileData, Filename, OrthographicLens, PerspectiveLens
loadPrcFileData("", "model-path .\nwindow-type offscreen\naudio-library-name null\nnotify-level-pnmimage error\nwin-size 1400 1000")
from direct.showbase.ShowBase import ShowBase
base = ShowBase()
sector = sys.argv[1]
root = render.attachNewNode("s")
for f in glob.glob(f"data/scenes/{sector}/__optimized__/static_*.bam*"):
    loader.loadModel(f).reparentTo(root)
for lvl in glob.glob(f"data/scenes/{sector}/__optimized__/*.lvl"):
    for line in open(lvl, encoding="latin-1"):
        m = re.match(r"^(Portal|Entity|MiniGameTrigger|Sign|Container|Obstacle)\s+<\w+>\s+'([^']*)'\s+'[^']*'\s+(StaticModel|AnimatedModel)\s+'([^']*)'\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", line)
        if m and (float(m.group(5)) != 0 or float(m.group(6)) != 0 or "indoor" in m.group(4)):
            ini = m.group(4)
            from configparser import RawConfigParser
            cp = RawConfigParser(); cp.optionxform = str; cp.read(ini, encoding="latin-1")
            for stem in cp.options("Model"):
                for ext in (".bam", ".bam.pz", ".egg"):
                    if os.path.exists(stem + ext):
                        np = loader.loadModel(stem + ext); np.reparentTo(root)
                        np.setPos(float(m.group(5)), float(m.group(6)), float(m.group(7))); np.setH(float(m.group(8))); break
base.setBackgroundColor(0.05, 0.05, 0.08, 1)
b = root.getTightBounds(); mn, mx = b
cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2; size = max(mx[0] - mn[0], mx[1] - mn[1])
lens = OrthographicLens(); lens.setFilmSize(size * 1.05, size * 1.05 * 1000 / 1400); lens.setNearFar(1, 2000)
base.cam.node().setLens(lens); base.camera.setPos(cx, cy, 900); base.camera.lookAt(cx, cy, 0)
base.graphicsEngine.renderFrame(); base.graphicsEngine.renderFrame()
base.win.saveScreenshot(Filename(f"/tmp/{sector}_top.png"))
print("bounds", mn, mx)
plens = PerspectiveLens(); plens.setFov(70); plens.setNearFar(0.5, 400); base.cam.node().setLens(plens)
for a in sys.argv[2:]:
    name, pos, look = a.split(":"); pos = [float(v) for v in pos.split(",")]; look = [float(v) for v in look.split(",")]
    base.camera.setPos(*pos); base.camera.lookAt(*look)
    base.graphicsEngine.renderFrame(); base.graphicsEngine.renderFrame()
    base.win.saveScreenshot(Filename(f"/tmp/{sector}_{name}.png"))
print("ok")
