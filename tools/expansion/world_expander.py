#!/usr/bin/env python3
"""World-expansion framework: portal/prop sidecars and new districts.

Two additive mechanisms, both leaving canonical chunk files untouched:

1. **Sidecars** — ``p<code>.lvl`` files dropped next to the canonical
   ``b<code>.lvl``.  ``WorldManager`` keys worlds by ``basename[1:-4]`` so a
   sidecar merges into the same 80x80 chunk and streams in/out with it.
   Used for exterior doors (``Portal`` entities), signs and facade dressing.

2. **Districts** — a district plan JSON lays canonical chunk *tiles* (from the
   three shipped sectors) on a new grid, relocates their baked geometry
   (re-using ``tools/chunk_kitbash.relocate_chunk``) and registers a new sector
   id.  Portals in the plan link the district to existing sectors.

Subcommands::

    python3 tools/expansion/world_expander.py sidecar  <placements.json>
    python3 tools/expansion/world_expander.py district <district_plan.json> [--no-register]
    python3 tools/expansion/world_expander.py catalog                      # chunk tiles available
    python3 tools/expansion/world_expander.py validate <district_plan.json>
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tools/ for chunk_kitbash

import kits  # noqa: E402
import sm_common  # noqa: E402
from sm_common import (CANONICAL_SECTORS, DEFAULT_SKYBOX, SCENES_DIR, WORLD_SIZE, chunk_of, decode_coords,  # noqa: E402
                       encode_coords, entity_line, init_panda, read_config, register_portal,
                       register_portal_spawn, register_sector, rel, write_lvl)

PORTAL_CFG = "data/gameobjects/Portal.ini"
_ENTITY_NAME_RE = re.compile(r"^\S+\s+<[^>]+>\s+'([^']*)'")


# --------------------------------------------------------------------------
# sidecars
# --------------------------------------------------------------------------

def portal_entry(name: str, oid: int, text_id: int, model_cfg: str, x: float, y: float, z: float, h: float) -> dict:
    return {"kind": "portal", "name": name, "oid": int(oid), "text_id": int(text_id), "model_cfg": model_cfg,
            "x": float(x), "y": float(y), "z": float(z), "h": float(h)}


def static_entry(name: str, model_cfg: str, x: float, y: float, z: float, h: float) -> dict:
    return {"kind": "static", "name": name, "model_cfg": model_cfg, "x": float(x), "y": float(y), "z": float(z), "h": float(h)}


MINIGAME_CFG = "data/gameobjects/MiniGameTrigger.ini"
CONTAINER_CFG = "data/gameobjects/Container.ini"


def minigame_entry(name: str, oid: int, text_id: int, model_cfg: str, x: float, y: float, z: float, h: float,
                   minigame: str = "securityhacker", skill: int = 1) -> dict:
    return {"kind": "minigame", "name": name, "oid": int(oid), "text_id": int(text_id), "model_cfg": model_cfg,
            "x": float(x), "y": float(y), "z": float(z), "h": float(h),
            "minigame_type": sm_common.MINIGAME_TYPES[minigame], "skill": int(skill)}


def object_entries(plan_objects: List[dict], sector_id: int, default_kit: str) -> List[dict]:
    """Plan ``objects`` -> sidecar entries + server registry rows."""
    out = []
    for o in plan_objects:
        model_cfg = o.get("model_cfg") or kits.model_cfg(o.get('kit', default_kit), o['piece'])
        if o.get("kind", "minigame") == "minigame":
            e = minigame_entry(o["name"], o["oid"], o.get("text_id", 0), model_cfg, o["x"], o["y"], o.get("z", 0), o.get("h", 0),
                               o.get("minigame", "securityhacker"), o.get("skill", 1))
            sm_common.register_world_object(o["oid"], sector_id, "minigame", o["name"],
                                            minigame_type=e["minigame_type"], text_id=e["text_id"],
                                            duration_s=o.get("duration_s"), pos=[e["x"], e["y"], e["z"]])
            out.append(e)
        elif o["kind"] == "container":
            e = {"kind": "container", "name": o["name"], "oid": int(o["oid"]), "text_id": int(o.get("text_id", 0)),
                 "model_cfg": model_cfg, "x": float(o["x"]), "y": float(o["y"]), "z": float(o.get("z", 0)), "h": float(o.get("h", 0)),
                 "open_time": float(o.get("open_time", 2.5))}
            sm_common.register_world_object(o["oid"], sector_id, "container", o["name"], text_id=e["text_id"],
                                            open_time=e["open_time"], loot=list(o.get("loot", [])), pos=[e["x"], e["y"], e["z"]])
            out.append(e)
        else:
            raise ValueError(f"unsupported object kind {o.get('kind')}")
    return out


def _entry_line(e: dict) -> str:
    if e["kind"] == "portal":
        return entity_line("Portal", "wos", e["name"], PORTAL_CFG, "StaticModel", e["model_cfg"],
                           e["x"], e["y"], e["z"], e["h"],
                           {"objectID": int(e["oid"]), "textId": int(e["text_id"]), "destinationPortal": 0,
                            "spawnPos": [0.0, 0.0, 0.0], "spawnH": 0.0})
    if e["kind"] == "minigame":
        return entity_line("MiniGameTrigger", "wos", e["name"], MINIGAME_CFG, "StaticModel", e["model_cfg"],
                           e["x"], e["y"], e["z"], e["h"],
                           {"objectID": int(e["oid"]), "textId": int(e["text_id"]), "miniGameType": int(e["minigame_type"]),
                            "skillLevel": int(e["skill"]), "requiredSkillLevel": int(e["skill"]), "itemsAllowed": True})
    if e["kind"] == "container":
        return entity_line("Container", "wos", e["name"], CONTAINER_CFG, "StaticModel", e["model_cfg"],
                           e["x"], e["y"], e["z"], e["h"],
                           {"objectID": int(e["oid"]), "textId": int(e["text_id"]), "openTime": float(e["open_time"]),
                            "minMoney": 0, "maxMoney": 0})
    return entity_line("Entity", "env", e["name"], "", "StaticModel", e["model_cfg"], e["x"], e["y"], e["z"], e["h"], {})


def write_sidecar(sector_name: str, entries: List[dict]) -> List[Path]:
    """Merge ``entries`` into ``p<code>.lvl`` sidecars of ``sector_name`` (one per
    chunk).  Entities with the same name are replaced, everything else kept."""
    out_dir = SCENES_DIR / sector_name / "__optimized__"
    if not out_dir.is_dir():
        raise FileNotFoundError(f"{out_dir} — sector has no geometry folder")
    by_code: Dict[str, List[dict]] = {}
    for e in entries:
        cx, cy = chunk_of(e["x"], e["y"])
        by_code.setdefault(encode_coords(cx, cy), []).append(e)
    written = []
    for code, ents in by_code.items():
        path = out_dir / f"p{code}.lvl"
        existing: Dict[str, str] = {}
        if path.exists():
            for line in path.read_text("latin-1").splitlines():
                if line.startswith("Layer"):
                    continue
                m = _ENTITY_NAME_RE.match(line)
                if m:
                    existing[m.group(1)] = line
        for e in ents:
            existing[e["name"]] = _entry_line(e)
        # no comment lines: World.query treats every non-Layer line as an entity
        write_lvl(path, list(existing.values()))
        written.append(path)
        print(f"  sidecar {rel(path)}: {len(existing)} entities")
    return written


def cmd_sidecar(args) -> int:
    spec = json.loads(Path(args.placements).read_text("utf-8"))
    entries = []
    for e in spec["entries"]:
        if e.get("kind", "static") == "portal":
            entries.append(portal_entry(e["name"], e["oid"], e["text_id"], e["model_cfg"], e["x"], e["y"], e.get("z", 0), e.get("h", 0)))
            if "dest_sector_id" in e:
                register_portal(int(e["oid"]), int(e["dest_sector_id"]))
            if "spawn" in e:
                register_portal_spawn(int(e["oid"]), int(e["dest_sector_id"]), e["spawn"]["pos"], e["spawn"]["h"], e.get("note", ""))
        else:
            entries.append(static_entry(e["name"], e["model_cfg"], e["x"], e["y"], e.get("z", 0), e.get("h", 0)))
    write_sidecar(spec["sector"], entries)
    return 0


# --------------------------------------------------------------------------
# chunk-tile catalog + districts
# --------------------------------------------------------------------------

def tile_catalog() -> Dict[str, dict]:
    """Every canonical chunk as a placeable tile with a light-weight summary."""
    cat: Dict[str, dict] = {}
    for sector in CANONICAL_SECTORS:
        opt = SCENES_DIR / sector / "__optimized__"
        for lvl in sorted(opt.glob("b*.lvl")):
            code = lvl.stem[1:]
            try:
                cx, cy = decode_coords(code)
            except ValueError:
                continue
            kinds = []
            size = 0
            for line in lvl.read_text("latin-1").splitlines():
                m = re.match(r"^Entity\s+<\w+>\s+'(\w+)'.*?'([^']*)'\s+-?\d", line)
                if m:
                    kinds.append(m.group(1))
            for shard in opt.glob(f"static_{code}_*.bam.pz"):
                size += shard.stat().st_size
            for shard in opt.glob(f"collision_{code}.bam.pz"):
                size += shard.stat().st_size
            cat[f"{sector}:{code}"] = {"sector": sector, "code": code, "cx": cx, "cy": cy,
                                       "layers": sorted(set(kinds)), "bytes": size,
                                       "has_collision": any(k.startswith("collision") for k in kinds)}
    return cat


def cmd_catalog(args) -> int:
    cat = tile_catalog()
    out = sm_common.EXPANSION_DIR / "districts" / "_tile_catalog.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cat, indent=1) + "\n", "utf-8")
    for k, v in cat.items():
        print(f"{k:32s} cell=({v['cx']:3d},{v['cy']:3d}) {v['bytes']/1024:7.0f} KB layers={','.join(v['layers'])}")
    print(f"{len(cat)} tiles -> {rel(out)}")
    return 0


def validate_plan(plan: dict) -> List[str]:
    errs = []
    cat = tile_catalog()
    registered = sm_common.all_sector_ids()
    sid = int(plan["sector_id"])
    if sid in registered and registered[sid] != plan["scene_name"] and plan.get("_allow_overwrite") is not True:
        errs.append(f"sector_id {sid} already registered as {registered[sid]}")
    cells = set()
    for t in plan["tiles"]:
        key = f"{t['source_sector']}:{t['source_code']}"
        if key not in cat:
            errs.append(f"unknown tile {key}")
        cell = (int(t["cx"]), int(t["cy"]))
        if cell in cells:
            errs.append(f"duplicate target cell {cell}")
        cells.add(cell)
        if int(t.get("rot", 0)) % 90:
            errs.append(f"tile {key}: rot must be a multiple of 90")
    idx = sm_common.txo_index()
    for src, dst in plan.get("texture_overrides", {}).items():
        if dst not in idx:
            errs.append(f"texture override target {dst} not found (canonical or derived)")
        for suf in ("_bright", "_mask", "_plant", "_shadow"):
            if src.endswith(suf) != dst.endswith(suf):
                errs.append(f"texture override {src}->{dst} changes the render-state suffix {suf}")
    for p in plan.get("portals", []):
        cell = chunk_of(p["x"], p["y"])
        if cell not in cells:
            errs.append(f"portal {p['name']} at {cell} is outside every placed tile")
    return errs


_ENTITY_RE = re.compile(
    r"^(?P<cls>\S+)\s+<(?P<layer>[^>]+)>\s+'(?P<name>[^']*)'\s+'(?P<cfg>[^']*)'\s+"
    r"(?P<mcls>\S+)\s+'(?P<mcfg>[^']*)'\s+(?P<x>-?[\d.]+)\s+(?P<y>-?[\d.]+)\s+(?P<z>-?[\d.]+)\s+(?P<h>-?[\d.]+)\s+(?P<data>.*)$")


def _rot_xy(x: float, y: float, rot: int):
    import math
    r = math.radians(rot)
    c, s = math.cos(r), math.sin(r)
    return x * c - y * s, x * s + y * c


def _retexture(np, target_dir: Path, overrides: Dict[str, str], used: set):
    """Point every texture at a copy inside ``target_dir`` (bam stores basenames
    relative to itself) and apply ``overrides`` (canonical name -> derived name)."""
    from panda3d.core import TextureAttrib, TexturePool, Filename
    idx = sm_common.txo_index()
    for gnp in np.findAllMatches("**/+GeomNode"):
        gn = gnp.node()
        for i in range(gn.getNumGeoms()):
            st = gn.getGeomState(i)
            ta = st.getAttrib(TextureAttrib)
            if ta is None or ta.getTexture() is None:
                continue
            name = ta.getTexture().getName()
            new_name = overrides.get(name, name)
            src = idx.get(new_name)
            if src is None:
                continue
            dst = target_dir / src.name
            if not dst.exists():
                shutil.copy2(src, dst)
            used.add(new_name)
            tex = TexturePool.loadTexture(Filename.fromOsSpecific(str(dst)))
            tex.setName(new_name)
            new_ta = ta
            for s in range(ta.getNumOnStages()):
                stage = ta.getOnStage(s)
                if ta.getOnTexture(stage).getName() == name:
                    new_ta = new_ta.addOnStage(stage, tex)
            gn.setGeomState(i, st.setAttrib(new_ta))


def relocate_tile(source_sector: str, source_code: str, target_sector: str, tcx: int, tcy: int, rot: int,
                  target_dir: Path, skip_layers: List[str], overrides: Dict[str, str], used_tex: set) -> dict:
    """Copy one canonical chunk to cell (tcx, tcy), rotated ``rot`` degrees about
    its centre.  World-space shards (entity at origin) are baked; placed
    entities (AnimatedModel props) keep their bam and get a new transform."""
    from panda3d.core import Filename, NodePath
    base = init_panda()
    src_dir = SCENES_DIR / source_sector / "__optimized__"
    scx, scy = decode_coords(source_code)
    tcode = encode_coords(tcx, tcy)
    s_ctr = ((scx + 0.5) * WORLD_SIZE, (scy + 0.5) * WORLD_SIZE)
    t_ctr = ((tcx + 0.5) * WORLD_SIZE, (tcy + 0.5) * WORLD_SIZE)
    rel_dir = f"data/scenes/{target_sector}/__optimized__"
    lines: List[str] = []
    layers: List[str] = []
    for raw in (src_dir / f"b{source_code}.lvl").read_text("latin-1").splitlines():
        m = _ENTITY_RE.match(raw)
        if not m:
            continue
        name = m["name"]
        if any(name.lower().startswith(s.lower()) for s in skip_layers):
            continue
        cfg_path = sm_common.REPO_ROOT / m["mcfg"]
        if not cfg_path.exists():
            cfg_path = cfg_path.with_suffix(".inc")
        sections = read_config(cfg_path)
        stems = list(sections.get("Model", {}).keys())
        if not stems:
            continue
        ex, ey, ez, eh = float(m["x"]), float(m["y"]), float(m["z"]), float(m["h"])
        bake = (abs(ex) < 1e-6 and abs(ey) < 1e-6 and abs(eh) < 1e-6)
        new_stems = []
        for stem in stems:
            stem = stem.replace("\\", "/")
            src_bam = next((sm_common.REPO_ROOT / (stem + ext) for ext in (".bam.pz", ".bam", ".egg")
                            if (sm_common.REPO_ROOT / (stem + ext)).exists()), None)
            if src_bam is None:
                continue
            new_stem_name = Path(stem).name.replace(source_code, tcode, 1)
            dst_bam = target_dir / f"{new_stem_name}.bam"
            np = base.loader.loadModel(Filename.fromOsSpecific(str(src_bam)), noCache=True)
            if bake:
                c = NodePath("c"); a = c.attachNewNode("a"); b = a.attachNewNode("b")
                np.reparentTo(b)
                b.setPos(-s_ctr[0], -s_ctr[1], 0); a.setH(rot); c.setPos(t_ctr[0], t_ctr[1], 0)
                c.flattenLight()
                out = c
            else:
                out = np
            _retexture(out, target_dir, overrides, used_tex)
            out.writeBamFile(Filename.fromOsSpecific(str(dst_bam)))
            out.removeNode()
            new_stems.append(f"{rel_dir}/{new_stem_name}")
        if not new_stems:
            continue
        cfg_name = cfg_path.name.replace(source_code, tcode, 1)
        if cfg_name.endswith(".inc"):
            cfg_name = cfg_name[:-4] + ".ini"
        sm_common.write_model_ini(target_dir / cfg_name, new_stems, "tools/expansion/world_expander.py",
                                  {"source": f"{source_sector}:{source_code}", "rot": str(rot),
                                   "texture_overrides": ",".join(f"{k}>{v}" for k, v in overrides.items())})
        if bake:
            nx, ny, nh = 0.0, 0.0, 0.0
        else:
            rx, ry = _rot_xy(ex - s_ctr[0], ey - s_ctr[1], rot)
            nx, ny, nh = rx + t_ctr[0], ry + t_ctr[1], (eh + rot) % 360
        lines.append(f"{m['cls']} <{m['layer']}> '{name}' '{m['cfg']}' {m['mcls']} '{rel_dir}/{cfg_name}' "
                     f"{nx:.6f} {ny:.6f} {ez:.6f} {nh:.6f} {m['data']}")
        layers.append(name)
    write_lvl(target_dir / f"b{tcode}.lvl", lines)
    return {"target_code": tcode, "rot": rot, "layers": layers}


def build_district(plan: dict, register: bool = True) -> dict:
    name = plan["scene_name"]
    sid = int(plan["sector_id"])
    target_dir = SCENES_DIR / name / "__optimized__"
    target_dir.mkdir(parents=True, exist_ok=True)
    overrides = dict(plan.get("texture_overrides", {}))
    used_tex: set = set()
    placed = []
    for t in plan["tiles"]:
        info = relocate_tile(t["source_sector"], t["source_code"], name, int(t["cx"]), int(t["cy"]),
                             int(t.get("rot", 0)) % 360, target_dir, plan.get("skip_layers", []), overrides, used_tex)
        placed.append({"src": f"{t['source_sector']}:{t['source_code']}", "cx": t["cx"], "cy": t["cy"], **info})
        print(f"  tile {t['source_sector']}:{t['source_code']} -> ({t['cx']},{t['cy']}) rot={info['rot']} layers={len(info['layers'])}")
    # light set: first source sector's, unless the plan carries its own
    src0 = SCENES_DIR / plan["tiles"][0]["source_sector"] / "__optimized__" / "blightset.lvl"
    if src0.exists():
        shutil.copy2(src0, target_dir / "blightset.lvl")
    sm_common.write_ini(target_dir / "minimap.ini", {"Maps": {}, "Configuration": {"pixelsPerUnit": "1.600000"}})
    entries = []
    for p in plan.get("portals", []):
        entries.append(portal_entry(p["name"], p["oid"], p["text_id"], p["model_cfg"], p["x"], p["y"], p.get("z", 0), p.get("h", 0)))
    for d in plan.get("dressing", []):
        entries.append(static_entry(d["name"], d["model_cfg"], d["x"], d["y"], d.get("z", 0), d.get("h", 0)))
    entries += object_entries(plan.get("objects", []), sid, plan.get("kit", "kit_lawford_diner"))
    if entries:
        write_sidecar(name, entries)
    if register:
        register_sector(sid, name, plan.get("skybox", DEFAULT_SKYBOX))
        for p in plan.get("portals", []):
            register_portal(int(p["oid"]), int(p["dest_sector_id"]))
            if "spawn" in p:
                register_portal_spawn(int(p["oid"]), int(p["dest_sector_id"]), p["spawn"]["pos"], p["spawn"]["h"],
                                      note=f"{name}:{p['name']}")
        for lk in plan.get("inbound_links", []):
            # a door somewhere else that leads *into* this district
            register_portal(int(lk["oid"]), sid)
            register_portal_spawn(int(lk["oid"]), sid, lk["spawn"]["pos"], lk["spawn"]["h"], note=f"-> {name}")
            if "sidecar" in lk:
                sc = lk["sidecar"]
                write_sidecar(sc["sector"], [portal_entry(sc["name"], int(lk["oid"]), int(sc["text_id"]),
                                                          sc["model_cfg"], sc["x"], sc["y"], sc.get("z", 0), sc.get("h", 0))])
        if plan.get("display_name"):
            sm_common.append_text_rows("clientText", [("", name, plan["display_name"])])
            sm_common.append_text_rows("clientText", [("", name, plan["display_name"])], lang="ger")
        for t in plan.get("texts", []):
            sm_common.append_text_rows(t["topic"], [(str(t["id"]), t.get("key", name), t["eng"])])
            if t.get("ger"):
                sm_common.append_text_rows(t["topic"], [(str(t["id"]), t.get("key", name), t["ger"])], lang="ger")
    report = {"scene": name, "sector_id": sid, "tiles": placed, "textures": sorted(used_tex),
              "texture_overrides": overrides}
    if register and plan.get("scene_meta"):
        meta = dict(plan["scene_meta"])
        meta.update({"sector_id": sid, "scene_name": name, "category": "hub",
                     "display_name": plan.get("display_name", name),
                     "inbound_portals": [int(lk["oid"]) for lk in plan.get("inbound_links", [])],
                     "district": {"built_by": "tools/expansion/world_expander.py",
                                  "plan": f"data/expansion/districts/{name}.json"}})
        (sm_common.SCENES_META_DIR / f"{name}.json").write_text(json.dumps(meta, indent=2) + "\n", "utf-8")
    (sm_common.EXPANSION_DIR / "districts" / f"{name}.build.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    return report


def cmd_district(args) -> int:
    plan = json.loads(Path(args.plan).read_text("utf-8"))
    errs = validate_plan(plan)
    if errs and not args.force:
        for e in errs:
            print("ERROR", e, file=sys.stderr)
        return 2
    rep = build_district(plan, register=not args.no_register)
    print(f"district {rep['scene']} (sector {rep['sector_id']}): {len(rep['tiles'])} tiles")
    return 0


def cmd_validate(args) -> int:
    plan = json.loads(Path(args.plan).read_text("utf-8"))
    errs = validate_plan(plan)
    for e in errs:
        print("ERROR", e)
    print("OK" if not errs else f"{len(errs)} problem(s)")
    return 0 if not errs else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sidecar"); s.add_argument("placements"); s.set_defaults(fn=cmd_sidecar)
    d = sub.add_parser("district"); d.add_argument("plan"); d.add_argument("--no-register", action="store_true")
    d.add_argument("--force", action="store_true"); d.set_defaults(fn=cmd_district)
    c = sub.add_parser("catalog"); c.set_defaults(fn=cmd_catalog)
    v = sub.add_parser("validate"); v.add_argument("plan"); v.set_defaults(fn=cmd_validate)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
