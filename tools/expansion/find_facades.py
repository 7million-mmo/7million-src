"""List long vertical collision facades (door candidates) in a sector.

Usage: python3 tools/expansion/find_facades.py <scene_name> <x> <y> <radius> [min_len]"""
import os, sys, glob, math
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[2])
from panda3d.core import loadPrcFileData, CollisionPolygon
loadPrcFileData("", "model-path .\nwindow-type none\naudio-library-name null\nnotify-level-pnmimage error")
from direct.showbase.ShowBase import ShowBase
base = ShowBase(windowType="none")
sector = sys.argv[1]; px, py, rad = float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
minlen = float(sys.argv[5]) if len(sys.argv) > 5 else 6
rows = []
for f in glob.glob(f"data/scenes/{sector}/__optimized__/collision_*.bam*"):
    np = loader.loadModel(f)
    for c in np.findAllMatches("**/+CollisionNode"):
        mat = c.getNetTransform().getMat()
        node = c.node()
        for i in range(node.getNumSolids()):
            s = node.getSolid(i)
            if not isinstance(s, CollisionPolygon):
                continue
            pts = [mat.xformPoint(s.getPoint(k)) for k in range(s.getNumPoints())]
            zs = [p.z for p in pts]
            h = max(zs) - min(zs)
            if h < 4.5 or min(zs) > 0.5:
                continue
            xs = [p.x for p in pts]; ys = [p.y for p in pts]
            length = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
            if math.hypot(cx - px, cy - py) > rad or length < minlen:
                continue
            n = mat.xformVec(s.getNormal())
            rows.append((round(math.hypot(cx - px, cy - py), 1), round(cx, 1), round(cy, 1), round(min(zs), 1), round(h, 1), round(length, 1), round(n.x, 2), round(n.y, 2), os.path.basename(f)))
rows.sort()
for r in rows[:40]:
    print("dist=%5.1f center=(%6.1f,%6.1f) z0=%4.1f h=%4.1f len=%5.1f normal=(%5.2f,%5.2f) %s" % r)
