#!/usr/bin/env python3
"""Offscreen contact sheet of models (verification aid for kit pieces).

Usage::

    python3 tools/expansion/render_models.py OUT.png <model.bam|.egg|kit_dir> [...] [--cols 5] [--cell 360]

Each model gets its own 3/4-view cell (camera auto-framed to the model's
bounds), labelled with its name.  Vertex colours are what the game shows for
static geometry (baked lighting, no realtime lights), so this is a faithful
preview of the in-game look.
"""
import argparse
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("models", nargs="+")
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--cell", type=int, default=360)
    ap.add_argument("--heading", type=float, default=35.0, help="camera azimuth (deg) from the front (-Y)")
    a = ap.parse_args(argv)

    files = []
    for m in a.models:
        p = Path(m)
        if p.is_dir():
            files += sorted(x for x in p.glob("*.bam"))
        else:
            files.append(p)
    if not files:
        sys.exit("no models")
    cols = min(a.cols, len(files))
    rows = (len(files) + cols - 1) // cols
    W, H = cols * a.cell, rows * a.cell

    from panda3d.core import (loadPrcFileData, Filename, PerspectiveLens, PNMImage, TextNode, NodePath,
                              GraphicsOutput, Texture)
    loadPrcFileData("", f"window-type offscreen\naudio-library-name null\nnotify-level-pnmimage error\n"
                        f"win-size {a.cell} {a.cell}\nmodel-path {REPO.as_posix()}\nframebuffer-multisample 1\nmultisamples 4")
    from direct.showbase.ShowBase import ShowBase
    base = ShowBase()
    base.setBackgroundColor(0.16, 0.17, 0.2, 1)
    lens = PerspectiveLens()
    lens.setFov(40)
    lens.setNearFar(0.05, 1000)
    base.cam.node().setLens(lens)
    sheet = PNMImage(W, H)
    import math
    for i, f in enumerate(files):
        np = base.loader.loadModel(Filename.fromOsSpecific(str(f.resolve())), noCache=True)
        np.reparentTo(base.render)
        mn, mx = np.getTightBounds()
        c = (mn + mx) * 0.5
        r = max((mx - mn).length() * 0.5, 0.3)
        d = r / math.tan(math.radians(20)) * 1.05
        h = math.radians(a.heading)
        base.camera.setPos(c[0] + d * math.sin(h) * 0.94, c[1] - d * math.cos(h) * 0.94, c[2] + d * 0.34)
        base.camera.lookAt(c)
        label = TextNode("l")
        label.setText(f"{f.stem}")
        label.setTextColor(1, 1, 1, 1)
        tn = base.aspect2d.attachNewNode(label)
        tn.setScale(0.07)
        tn.setPos(-0.95, 0, -0.93)
        base.graphicsEngine.renderFrame()
        base.graphicsEngine.renderFrame()
        img = PNMImage()
        base.win.getScreenshot(img)
        sheet.copySubImage(img, (i % cols) * a.cell, (i // cols) * a.cell)
        tn.removeNode()
        np.removeNode()
    sheet.write(Filename.fromOsSpecific(os.path.abspath(a.out)))
    print("wrote", a.out, f"({len(files)} models)")


if __name__ == "__main__":
    main()
