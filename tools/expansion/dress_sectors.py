#!/usr/bin/env python3
"""Dress the canonical exterior sectors with reusable props.

Reads ``data/expansion/dressing/<sector>.json``::

    {"sector": "cc_scene_lawford2",
     "props": [{"name": "parking_suv", "model": "kit_canonical/car_suv_red",
                "x": -121, "y": 236.5, "h": 90, "z": null, "note": "..."}]}

``model`` is a path below ``data/models/world/outdoor`` or
``data/models/world/indoor`` (``.ini`` implied; ``indoor/`` / ``outdoor/``
prefixes are optional).  ``z`` omitted/null = snapped to the walkable surface
under the prop (ray cast against the sector's baked shards, highest hit below
``z_max`` = 3 units, because the client walks everything at z = 0).

Every prop is checked before anything is written:

* at least ``PORTAL_CLEARANCE`` (6) units plus its footprint radius from every
  ``Portal`` entity in the sector (canonical b*.lvl and p*.lvl sidecars),
* at least ``NPC_CLEARANCE`` (2.5) units plus footprint radius from every NPC
  spot in ``data/scenes_meta/<sector>.json``,
* inside a chunk that exists in the sector (a ``b<code>.lvl`` is present).

Entities are written with ``world_expander.write_sidecar`` named
``dress_canon_<name>``; stale ``dress_canon_*`` entities (removed from the
plan) are dropped from the sidecars first, every other entity is kept.

Usage::

    python3 tools/expansion/dress_sectors.py                 # all plans
    python3 tools/expansion/dress_sectors.py cc_scene_curam  # one sector
    python3 tools/expansion/dress_sectors.py --check         # validate only
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from configparser import RawConfigParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sm_common  # noqa: E402
from sm_common import REPO_ROOT, SCENES_DIR, chunk_of, encode_coords, rel  # noqa: E402

DRESSING_DIR = sm_common.EXPANSION_DIR / "dressing"
MODELS_DIR = sm_common.DATA_DIR / "models" / "world"
PREFIX = "dress_canon_"
PORTAL_CLEARANCE = 6.0
NPC_CLEARANCE = 2.5
Z_MAX = 3.0
_PORTAL_RE = re.compile(r"^Portal\s+<\w+>\s+'([^']*)'\s+'[^']*'\s+\S+\s+'[^']*'\s+(\S+)\s+(\S+)\s+(\S+)")
_NAME_RE = re.compile(r"^\S+\s+<[^>]+>\s+'([^']*)'")


def model_cfg(model: str) -> Path:
    m = model[:-4] if model.endswith(".ini") else model
    cands = [MODELS_DIR / f"{m}.ini"] if m.split("/")[0] in ("indoor", "outdoor") else \
        [MODELS_DIR / "outdoor" / f"{m}.ini", MODELS_DIR / "indoor" / f"{m}.ini"]
    for c in cands:
        if c.exists():
            return c
    raise FileNotFoundError(f"model config not found for {model!r}")


def model_radius(cfg: Path) -> float:
    """Footprint radius from the model bounds (origin = floor centre)."""
    base = sm_common.init_panda()
    from panda3d.core import Filename
    cp = RawConfigParser()
    cp.optionxform = str
    cp.read(cfg, encoding="latin-1")
    r = 0.0
    for stem in cp.options("Model"):
        for ext in (".bam.pz", ".bam", ".egg"):
            p = REPO_ROOT / (stem + ext)
            if p.exists():
                np_ = base.loader.loadModel(Filename.fromOsSpecific(str(p)))
                b = np_.getTightBounds()
                if b:
                    mn, mx = b
                    r = max(r, math.hypot(max(abs(mn[0]), abs(mx[0])), max(abs(mn[1]), abs(mx[1]))))
                np_.removeNode()
                break
    return r


def portals(sector: str) -> List[Tuple[str, float, float]]:
    out = []
    for lvl in sorted((SCENES_DIR / sector / "__optimized__").glob("*.lvl")):
        for line in lvl.read_text("latin-1").splitlines():
            m = _PORTAL_RE.match(line)
            if m:
                out.append((m.group(1), float(m.group(2)), float(m.group(3))))
    return out


def npcs(sector: str) -> List[Tuple[str, float, float]]:
    p = sm_common.SCENES_META_DIR / f"{sector}.json"
    if not p.exists():
        return []
    meta = json.loads(p.read_text("utf-8"))
    return [(n.get("name", "npc"), float(n["x"]), float(n["y"])) for n in meta.get("npcs", [])]


class GroundProbe:
    """Ray casts against the sector's visible baked geometry."""

    def __init__(self, sector: str):
        base = sm_common.init_panda()
        from panda3d.core import Filename, NodePath, GeomNode
        self.root = NodePath("probe_" + sector)
        for f in sorted((SCENES_DIR / sector / "__optimized__").glob("static_*.bam.pz")):
            if "_Shadow" in f.name:
                continue
            base.loader.loadModel(Filename.fromOsSpecific(str(f))).reparentTo(self.root)
        for gnp in self.root.findAllMatches("**/+GeomNode"):
            gnp.node().setIntoCollideMask(GeomNode.getDefaultCollideMask())

    def _cast(self, x: float, y: float, z_max: float) -> Optional[float]:
        from panda3d.core import (CollisionHandlerQueue, CollisionNode, CollisionRay, CollisionTraverser,
                                  GeomNode)
        cn = CollisionNode("ray")
        cn.addSolid(CollisionRay(x, y, z_max, 0, 0, -1))
        cn.setFromCollideMask(GeomNode.getDefaultCollideMask())
        cn.setIntoCollideMask(0)
        rnp = self.root.attachNewNode(cn)
        q = CollisionHandlerQueue()
        t = CollisionTraverser()
        t.addCollider(rnp, q)
        t.traverse(self.root)
        q.sortEntries()
        z = None
        for e in q.getEntries():
            if e.getSurfaceNormal(self.root).z > 0.6:
                z = e.getSurfacePoint(self.root).z
                break
        rnp.removeNode()
        return z

    def ground_z(self, x: float, y: float, z_max: float = Z_MAX) -> Optional[float]:
        """Highest up-facing surface below ``z_max``; a few jittered rays so a
        ray landing exactly on a shared triangle edge cannot slip through."""
        hits = [z for dx, dy in ((0, 0), (0.07, 0.03), (-0.05, 0.06), (0.04, -0.07), (-0.06, -0.04))
                if (z := self._cast(x + dx, y + dy, z_max)) is not None]
        return max(hits) if hits else None


def plan_entries(plan: dict, probe: Optional[GroundProbe]) -> Tuple[List[dict], List[str], List[dict]]:
    sector = plan["sector"]
    errors: List[str] = []
    entries: List[dict] = []
    report: List[dict] = []
    pts = portals(sector)
    npc = npcs(sector)
    chunk_dir = SCENES_DIR / sector / "__optimized__"
    seen = set()
    for p in plan["props"]:
        name = PREFIX + p["name"]
        if name in seen:
            errors.append(f"{sector}: duplicate prop name {p['name']}")
        seen.add(name)
        try:
            cfg = model_cfg(p["model"])
        except FileNotFoundError as e:
            errors.append(f"{sector}:{p['name']}: {e}")
            continue
        x, y, h = float(p["x"]), float(p["y"]), float(p.get("h", 0.0))
        r = model_radius(cfg)
        for pn, px, py in pts:
            d = math.hypot(x - px, y - py)
            if d < PORTAL_CLEARANCE + r * 0.5:
                errors.append(f"{sector}:{p['name']}: {d:.1f} units from portal {pn} (needs {PORTAL_CLEARANCE + r * 0.5:.1f})")
        for nn, nx, ny in npc:
            d = math.hypot(x - nx, y - ny)
            if d < NPC_CLEARANCE + r * 0.5:
                errors.append(f"{sector}:{p['name']}: {d:.1f} units from NPC spot {nn!r}")
        code = encode_coords(*chunk_of(x, y))
        if not (chunk_dir / f"b{code}.lvl").exists():
            errors.append(f"{sector}:{p['name']}: chunk {code} does not exist in this sector")
        z = p.get("z")
        if z is None:
            z = probe.ground_z(x, y) if probe else 0.0
            if z is None:
                errors.append(f"{sector}:{p['name']}: no walkable surface under ({x:.1f}, {y:.1f})")
                z = 0.0
        entries.append({"kind": "static", "name": name, "model_cfg": rel(cfg), "x": x, "y": y, "z": round(float(z), 3), "h": h})
        report.append({"name": name, "model": rel(cfg), "pos": [x, y, round(float(z), 2)], "h": h, "radius": round(r, 2)})
    return entries, errors, report


def strip_stale(sector: str, keep: set) -> None:
    """Drop our own ``dress_canon_*`` entities no longer in the plan."""
    for lvl in sorted((SCENES_DIR / sector / "__optimized__").glob("p*.lvl")):
        lines = lvl.read_text("latin-1").splitlines()
        out = []
        dropped = 0
        for line in lines:
            m = _NAME_RE.match(line)
            if m and m.group(1).startswith(PREFIX) and m.group(1) not in keep:
                dropped += 1
                continue
            out.append(line)
        if dropped:
            lvl.write_text("\n".join(out) + "\n", encoding="latin-1")
            print(f"  {rel(lvl)}: removed {dropped} stale {PREFIX}* entities")


def run(sectors: List[str], check_only: bool = False) -> int:
    plans = sorted(DRESSING_DIR.glob("*.json"))
    if sectors:
        plans = [p for p in plans if p.stem in sectors]
    all_errors: List[str] = []
    total = 0
    for plan_path in plans:
        plan = json.loads(plan_path.read_text("utf-8"))
        sector = plan["sector"]
        probe = GroundProbe(sector)
        entries, errors, report = plan_entries(plan, probe)
        all_errors += errors
        if errors or check_only:
            print(f"{sector}: {len(entries)} props, {len(errors)} problems")
            continue
        strip_stale(sector, {e["name"] for e in entries})
        import world_expander  # lazy: pulls in kits.py
        world_expander.write_sidecar(sector, entries)
        total += len(entries)
        print(f"{sector}: {len(entries)} props dressed")
    for e in all_errors:
        print("  ERROR", e)
    if not check_only and not all_errors:
        print(f"dressed {total} props")
    return 1 if all_errors else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sectors", nargs="*")
    ap.add_argument("--check", action="store_true", help="validate the plans only, write nothing")
    a = ap.parse_args(argv)
    return run(a.sectors, a.check)


if __name__ == "__main__":
    raise SystemExit(main())
