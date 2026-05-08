#!/usr/bin/env python3
"""Chunk-tile city kitbasher (Path A).

Treats each source-sector chunk (a `b<code>.lvl` plus its layer `.ini`/`.inc`
files and baked `.bam` shards) as the atomic placement unit. When a chunk is
relocated to a new world cell, its bam vertex data is translated so the
client's streaming loader (which keys on chunk grid coordinates derived from
the file name) finds the geometry where it expects it.

Subcommands:
    catalog   Scan source sectors and emit a JSON catalog of available chunks.
    starter   Emit a simple 3x3 starter layout JSON from one source sector.
    build     Materialize a target sector folder from a layout JSON and
              register it in scenes.ini so the client can load it natively.

Run with `.venv/bin/python tools/chunk_kitbash.py …` so Panda3D is available.
"""

from __future__ import annotations

import argparse
import io
import json
import pickle
import re
import shutil
import sys
from configparser import RawConfigParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple


REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
SCENES_DIR = DATA_DIR / "scenes"
EDITOR_DIR = SCENES_DIR / "editor"
SCENES_INI = SCENES_DIR / "scenes.ini"

# Matches StreamingWorldManager.WORLD_SIZE in the client.
WORLD_SIZE = 80.0

DEFAULT_SOURCE_SECTORS = ["cc_scene_curam", "cc_scene_lawford2", "cc_scene_stimato"]
DEFAULT_SKIP_LAYERS = ["Collision", "Mask", "Shadow"]
DEFAULT_SKYBOX = "data/models/world/outdoor/skyboxes/skybox02.ini"

CHUNK_RE = re.compile(r"^b([0-9a-fA-F]{8})\.lvl$")
ENTITY_RE = re.compile(
    r"^Entity\s+<(?P<layer>[^>]+)>\s+'(?P<name>[^']*)'\s+'(?P<cfg>[^']*)'\s+"
    r"(?P<cls>\S+)\s+'(?P<model_cfg>[^']*)'\s+"
    r"(?P<x>-?\d+(?:\.\d+)?)\s+(?P<y>-?\d+(?:\.\d+)?)\s+(?P<z>-?\d+(?:\.\d+)?)\s+"
    r"(?P<h>-?\d+(?:\.\d+)?)\s+(?P<data>.*)$"
)

_PANDA_BASE = None


# --------------------------------------------------------------------- coords

def encode_coords(cx: int, cy: int) -> str:
    return "%04x%04x" % ((cx + 32768) & 0xFFFF, (cy + 32768) & 0xFFFF)


def decode_coords(code: str) -> Tuple[int, int]:
    return int(code[:4], 16) - 32768, int(code[4:], 16) - 32768


# ----------------------------------------------------------------- panda init

def init_panda():
    global _PANDA_BASE
    if _PANDA_BASE is None:
        from panda3d.core import loadPrcFileData
        loadPrcFileData("", "window-type none")
        loadPrcFileData("", "audio-library-name null")
        from direct.showbase.ShowBase import ShowBase
        _PANDA_BASE = ShowBase(windowType="none")
    return _PANDA_BASE


# -------------------------------------------------------------- inc/ini io

class _FakeRCP:
    def __setstate__(self, state): self.__dict__.update(state)


class _CompatUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if module in ("ConfigParser", "configparser") and name == "RawConfigParser":
            return _FakeRCP
        if module == "__builtin__":
            module = "builtins"
        return super().find_class(module, name)


def read_config(path: Path) -> Dict[str, Dict[str, str]]:
    """Read a .inc pickle or a .ini text file into nested dicts."""
    if not path.exists():
        return {}
    raw = path.read_bytes()
    try:
        obj = _CompatUnpickler(io.BytesIO(raw), encoding="latin-1").load()
        sections = getattr(obj, "_sections", None)
        if sections is not None:
            return {
                sect: {k: v for k, v in opts.items() if k != "__name__"}
                for sect, opts in sections.items()
                if sect != "DEFAULT"
            }
    except Exception:
        pass
    parser = RawConfigParser()
    parser.optionxform = str
    parser.read(path, encoding="latin-1")
    return {s: dict(parser.items(s)) for s in parser.sections()}


def write_ini(path: Path, sections: Dict[str, Dict[str, str]]):
    parser = RawConfigParser()
    parser.optionxform = str
    for s, opts in sections.items():
        parser.add_section(s)
        for k, v in opts.items():
            parser.set(s, k, str(v))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="latin-1") as f:
        parser.write(f)


# -------------------------------------------------------------- chunk discovery

def list_source_chunks(sector: str) -> Dict[str, Dict]:
    """Return {chunk_code: chunk_info} for one source sector."""
    sector_dir = SCENES_DIR / sector / "__optimized__"
    if not sector_dir.is_dir():
        return {}
    chunks: Dict[str, Dict] = {}
    for lvl in sorted(sector_dir.glob("b*.lvl")):
        m = CHUNK_RE.match(lvl.name)
        if not m:
            continue
        code = m.group(1)
        info = {"sector": sector, "code": code, "lvl": str(lvl), "entities": []}
        for line in lvl.read_text(encoding="latin-1").splitlines():
            em = ENTITY_RE.match(line)
            if em:
                info["entities"].append({
                    "layer": em["layer"],
                    "name": em["name"],
                    "cfg": em["cfg"],
                    "cls": em["cls"],
                    "model_cfg": em["model_cfg"],
                    "x": em["x"], "y": em["y"], "z": em["z"], "h": em["h"],
                    "data": em["data"],
                })
        chunks[code] = info
    return chunks


def chunk_summary(chunk_info: Dict) -> Dict:
    cx, cy = decode_coords(chunk_info["code"])
    layers = sorted({e["name"].replace("static_", "") for e in chunk_info["entities"]})
    return {
        "sector": chunk_info["sector"],
        "code": chunk_info["code"],
        "cx": cx, "cy": cy,
        "layers": layers,
        "entity_count": len(chunk_info["entities"]),
    }


# -------------------------------------------------------------- bam relocation

def translate_bam(src_bam: Path, dst_bam: Path, dx: float, dy: float, dz: float = 0.0):
    """Load src bam, translate by (dx,dy,dz), bake into vertices, write dst."""
    base = init_panda()
    from panda3d.core import Filename
    np = base.loader.loadModel(Filename.fromOsSpecific(str(src_bam)))
    if np is None or np.isEmpty():
        raise RuntimeError(f"failed to load {src_bam}")
    np.setPos(dx, dy, dz)
    np.flattenLight()  # bake transform into vertex data
    dst_bam.parent.mkdir(parents=True, exist_ok=True)
    np.writeBamFile(Filename.fromOsSpecific(str(dst_bam)))
    np.removeNode()


def place_bam(src_bam: Path, dst_bam: Path, dx: float, dy: float):
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        shutil.copy2(src_bam, dst_bam)
    else:
        translate_bam(src_bam, dst_bam, dx, dy, 0.0)


# -------------------------------------------------------------- chunk relocate

def relocate_chunk(
    source_sector: str,
    source_code: str,
    target_sector: str,
    target_cx: int,
    target_cy: int,
    target_dir: Path,
    skip_layers: List[str],
) -> Dict:
    """Materialize one source chunk into target sector at (target_cx, target_cy)."""
    src_dir = SCENES_DIR / source_sector / "__optimized__"
    src_lvl = src_dir / f"b{source_code}.lvl"
    if not src_lvl.exists():
        raise FileNotFoundError(src_lvl)

    sx, sy = decode_coords(source_code)
    dx = (target_cx - sx) * WORLD_SIZE
    dy = (target_cy - sy) * WORLD_SIZE
    target_code = encode_coords(target_cx, target_cy)
    target_dir.mkdir(parents=True, exist_ok=True)

    target_rel = f"data/scenes/{target_sector}/__optimized__"
    out_lines = [
        "Layer <env> False",
        "Layer <env_t> False",
        "Layer <collision> False",
        "Layer <wos> False",
    ]
    placed_layers = []

    for raw in src_lvl.read_text(encoding="latin-1").splitlines():
        em = ENTITY_RE.match(raw)
        if not em:
            continue
        ent_name = em["name"]
        # Classify by leading token: "static_NoBlend" -> NoBlend,
        # "collision_7fff8000" -> Collision, "fishtrawler02" -> (named prop).
        lname = ent_name.lower()
        if any(lname.startswith(s.lower()) for s in skip_layers):
            continue
        layer_kind = ent_name.split("_", 1)[1] if "_" in ent_name else ent_name

        # Resolve source layer config (.ini or .inc).
        src_cfg_rel = em["model_cfg"].replace("\\", "/")
        src_cfg_abs = REPO_ROOT / src_cfg_rel
        if not src_cfg_abs.exists():
            inc_alt = src_cfg_abs.with_suffix(".inc")
            if inc_alt.exists():
                src_cfg_abs = inc_alt
            else:
                print(f"  WARN missing layer cfg {src_cfg_rel}", file=sys.stderr)
                continue

        sections = read_config(src_cfg_abs)
        model_keys = list(sections.get("Model", {}).keys())
        if not model_keys:
            continue

        # Relocate each shard bam, retarget keys.
        new_model: Dict[str, str] = {}
        for old_key in model_keys:
            old_key_norm = old_key.replace("\\", "/")
            old_stem = Path(old_key_norm).name
            new_stem = old_stem.replace(source_code, target_code, 1)

            src_bam = REPO_ROOT / (old_key_norm + ".bam")
            if not src_bam.exists():
                pz = REPO_ROOT / (old_key_norm + ".bam.pz")
                if pz.exists():
                    src_bam = pz
                else:
                    print(f"  WARN missing bam {old_key_norm}.bam", file=sys.stderr)
                    continue
            new_bam = target_dir / (new_stem + ".bam")
            try:
                place_bam(src_bam, new_bam, dx, dy)
            except Exception as e:
                print(f"  ERROR translating {src_bam}: {e}", file=sys.stderr)
                continue
            new_key = f"{target_rel}/{new_stem}"
            new_model[new_key] = sections["Model"][old_key]

        if not new_model:
            continue

        new_sections: Dict[str, Dict[str, str]] = {"Model": new_model}
        if "Configuration" in sections:
            new_sections["Configuration"] = dict(sections["Configuration"])

        new_cfg_name = src_cfg_abs.name.replace(source_code, target_code, 1)
        if new_cfg_name.endswith(".inc"):
            new_cfg_name = new_cfg_name[:-4] + ".ini"
        new_cfg_path = target_dir / new_cfg_name
        write_ini(new_cfg_path, new_sections)

        new_cfg_rel = f"{target_rel}/{new_cfg_name}"
        out_lines.append(
            f"Entity <{em['layer']}> '{em['name']}' '{em['cfg']}' "
            f"{em['cls']} '{new_cfg_rel}' "
            f"{em['x']} {em['y']} {em['z']} {em['h']} {em['data']}"
        )
        placed_layers.append(layer_kind)

    target_lvl = target_dir / f"b{target_code}.lvl"
    target_lvl.write_text("\n".join(out_lines) + "\n", encoding="latin-1")
    return {
        "target_code": target_code,
        "dx": dx, "dy": dy,
        "layers": placed_layers,
    }


# -------------------------------------------------------------- support files

def copy_support_files(source_sectors: List[str], target_dir: Path):
    """Copy texture .txo files and a single blightset.lvl into target dir."""
    seen = set()
    for s in source_sectors:
        sd = SCENES_DIR / s / "__optimized__"
        if not sd.is_dir():
            continue
        for txo in sd.glob("*.txo"):
            if txo.name not in seen:
                shutil.copy2(txo, target_dir / txo.name)
                seen.add(txo.name)
    for s in source_sectors:
        bl = SCENES_DIR / s / "__optimized__" / "blightset.lvl"
        if bl.exists():
            shutil.copy2(bl, target_dir / "blightset.lvl")
            return


# -------------------------------------------------------------- registration

def register_sector(sector_id: int, sector_name: str):
    parser = RawConfigParser()
    parser.optionxform = str
    if SCENES_INI.exists():
        parser.read(SCENES_INI, encoding="latin-1")
    if not parser.has_section("Sectors"):
        parser.add_section("Sectors")
    val = f"['data/scenes/{sector_name}.ini', 'data/scenes/{sector_name}']"
    parser.set("Sectors", str(sector_id), val)
    with SCENES_INI.open("w", encoding="latin-1") as f:
        parser.write(f)

    scene_ini = SCENES_DIR / f"{sector_name}.ini"
    scene_ini.write_text(
        f"Skybox skybox: {DEFAULT_SKYBOX}\n",
        encoding="latin-1",
    )


# -------------------------------------------------------------- per-piece decompose

PIECES_DIR = EDITOR_DIR / "pieces"
PIECES_CATALOG = EDITOR_DIR / "pieces_catalog.json"


def _safe_id(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", s)


def decompose_chunk(
    source_sector: str,
    code: str,
    layer_kinds: List[str],
    skip_layers: List[str],
    out_dir: Path,
) -> List[Dict]:
    """Extract every Geom in a chunk's layer bams as a local-origin piece.

    Returns a list of catalog records (one per piece).
    """
    from panda3d.core import GeomNode, NodePath, Filename
    base = init_panda()
    src_lvl = SCENES_DIR / source_sector / "__optimized__" / f"b{code}.lvl"
    if not src_lvl.exists():
        return []

    records: List[Dict] = []
    for raw in src_lvl.read_text(encoding="latin-1").splitlines():
        em = ENTITY_RE.match(raw)
        if not em:
            continue
        ent_name = em["name"]
        lname = ent_name.lower()
        if any(lname.startswith(s.lower()) for s in skip_layers):
            continue
        layer_kind = ent_name.split("_", 1)[1] if "_" in ent_name else ent_name
        if layer_kinds and layer_kind not in layer_kinds:
            continue

        cfg_rel = em["model_cfg"].replace("\\", "/")
        cfg_abs = REPO_ROOT / cfg_rel
        if not cfg_abs.exists():
            inc_alt = cfg_abs.with_suffix(".inc")
            if inc_alt.exists():
                cfg_abs = inc_alt
            else:
                continue
        sections = read_config(cfg_abs)
        for stem_key in sections.get("Model", {}):
            stem = stem_key.replace("\\", "/")
            bam_path = REPO_ROOT / (stem + ".bam")
            if not bam_path.exists():
                pz = REPO_ROOT / (stem + ".bam.pz")
                bam_path = pz if pz.exists() else None
            if bam_path is None:
                continue
            np = base.loader.loadModel(Filename.fromOsSpecific(str(bam_path)))
            if np is None or np.isEmpty():
                continue
            stem_short = Path(stem).name
            for gnp in np.findAllMatches("**/+GeomNode"):
                gnode = gnp.node()
                node_name = _safe_id(gnode.getName() or "g")
                net_mat = gnp.getNetTransform().getMat()
                for gi in range(gnode.getNumGeoms()):
                    geom = gnode.modifyGeom(gi).makeCopy()
                    state = gnode.getGeomState(gi)
                    bounds = geom.getBoundsType()
                    # Get tight bounds in geom-local space
                    bvol = geom.getBounds()
                    try:
                        bmin = bvol.getMin()
                        bmax = bvol.getMax()
                    except Exception:
                        # Fallback: scan vertex data
                        bmin, bmax = _geom_vertex_bounds(geom)
                    cx_l = (bmin[0] + bmax[0]) * 0.5
                    cy_l = (bmin[1] + bmax[1]) * 0.5
                    cz_l = bmin[2]  # use floor z so piece sits on ground
                    # Transform local center to world via NetTransform
                    world_center = net_mat.xformPoint((cx_l, cy_l, cz_l))
                    # Build a tmp scene: GeomNode at NetTransform, then move root to -world_center
                    tmp_root = NodePath("piece")
                    tmp_gn = GeomNode("piece")
                    tmp_gn.addGeom(geom, state)
                    tmp_np = tmp_root.attachNewNode(tmp_gn)
                    tmp_np.setMat(net_mat)
                    tmp_root.setPos(-world_center[0], -world_center[1], -world_center[2])
                    tmp_root.flattenLight()
                    piece_id = (
                        f"{source_sector}__{code}__{layer_kind}__"
                        f"{_safe_id(stem_short)}__{node_name}_{gi}"
                    )
                    piece_bam = out_dir / f"{piece_id}.bam"
                    out_dir.mkdir(parents=True, exist_ok=True)
                    tmp_root.writeBamFile(Filename.fromOsSpecific(str(piece_bam)))
                    tmp_root.removeNode()
                    # bbox in local coords (after recentering)
                    dim_x = bmax[0] - bmin[0]
                    dim_y = bmax[1] - bmin[1]
                    dim_z = bmax[2] - bmin[2]
                    records.append({
                        "id": piece_id,
                        "layer": layer_kind,
                        "source": f"{source_sector}:{code}",
                        "world_x": float(world_center[0]),
                        "world_y": float(world_center[1]),
                        "world_z": float(world_center[2]),
                        "dim_x": float(dim_x),
                        "dim_y": float(dim_y),
                        "dim_z": float(dim_z),
                    })
            np.removeNode()
    return records


def _geom_vertex_bounds(geom):
    from panda3d.core import GeomVertexReader
    vdata = geom.getVertexData()
    reader = GeomVertexReader(vdata, "vertex")
    mn = [float("inf")] * 3
    mx = [float("-inf")] * 3
    while not reader.isAtEnd():
        v = reader.getData3()
        for i in range(3):
            if v[i] < mn[i]: mn[i] = v[i]
            if v[i] > mx[i]: mx[i] = v[i]
    return mn, mx


# -------------------------------------------------------------- per-piece compose

def compose_sector(
    sector_name: str,
    sector_id: int,
    placements: List[Dict],
    catalog: Dict[str, Dict],
    pieces_lib: Path,
    skybox: str = DEFAULT_SKYBOX,
):
    """Build a sector folder from a list of {piece, x, y, z, h} placements."""
    target_sector_dir = SCENES_DIR / sector_name
    target_dir = target_sector_dir / "__optimized__"
    target_dir.mkdir(parents=True, exist_ok=True)
    pieces_out = target_dir
    target_rel = f"data/scenes/{sector_name}/__optimized__"

    # Group placements by chunk cell, copy referenced piece bams + emit per-piece .ini
    by_cell: Dict[Tuple[int, int], List[Tuple[int, Dict, Dict]]] = {}
    copied_pieces = set()
    used_layers_per_cell: Dict[Tuple[int, int], set] = {}

    for idx, pl in enumerate(placements):
        pid = pl["piece"]
        rec = catalog.get(pid)
        if rec is None:
            print(f"  WARN unknown piece {pid}", file=sys.stderr)
            continue
        x = float(pl["x"]); y = float(pl["y"])
        z = float(pl.get("z", 0.0)); h = float(pl.get("h", 0.0))
        cx = int(x // WORLD_SIZE)
        cy = int(y // WORLD_SIZE)
        by_cell.setdefault((cx, cy), []).append((idx, pl, rec))
        used_layers_per_cell.setdefault((cx, cy), set()).add(rec["layer"])

        if pid not in copied_pieces:
            src_bam = pieces_lib / f"{pid}.bam"
            if not src_bam.exists():
                print(f"  WARN missing piece bam {src_bam}", file=sys.stderr)
                continue
            shutil.copy2(src_bam, pieces_out / f"{pid}.bam")
            # Per-piece layer .ini (StaticModel format)
            ini_path = pieces_out / f"{pid}.ini"
            write_ini(ini_path, {
                "Model": {f"{target_rel}/{pid}": f"{pid}.bam"},
                "Configuration": {"skipExport": "True", "optimizeGeometries": "False"},
            })
            copied_pieces.add(pid)

    # Emit one .lvl per cell
    for (cx, cy), entries in by_cell.items():
        code = encode_coords(cx, cy)
        lines = [
            "Layer <env> False",
            "Layer <env_t> False",
            "Layer <collision> False",
            "Layer <wos> False",
        ]
        for idx, pl, rec in entries:
            x = float(pl["x"]); y = float(pl["y"])
            z = float(pl.get("z", 0.0)); h = float(pl.get("h", 0.0))
            ent_layer = "env"  # all pieces go on env layer
            ent_name = f"piece_{idx}"
            cfg_rel = f"{target_rel}/{rec['id']}.ini"
            lines.append(
                f"Entity <{ent_layer}> '{ent_name}' '' StaticModel '{cfg_rel}' "
                f"{x:.6f} {y:.6f} {z:.6f} {h:.6f} {{}}"
            )
        (target_dir / f"b{code}.lvl").write_text("\n".join(lines) + "\n", encoding="latin-1")

    # Copy support files (txo + lights) from any source sector referenced
    used_sources = sorted({catalog[pl["piece"]]["source"].split(":")[0]
                           for pl in placements if pl["piece"] in catalog})
    copy_support_files(used_sources, target_dir)
    register_sector(sector_id, sector_name)
    print(f"\nComposed sector {sector_id} -> data/scenes/{sector_name}")
    print(f"  cells: {len(by_cell)}  pieces placed: {len(placements)}  "
          f"unique pieces: {len(copied_pieces)}")


# -------------------------------------------------------------- subcommands

def cmd_catalog(args):
    sectors = args.sectors or DEFAULT_SOURCE_SECTORS
    out: Dict[str, Dict] = {}
    for sector in sectors:
        chunks = list_source_chunks(sector)
        for code, info in chunks.items():
            entry = chunk_summary(info)
            out[f"{sector}:{code}"] = entry
            print(f"  {sector}:{code} cell=({entry['cx']},{entry['cy']}) "
                  f"layers={entry['layers']}")
    EDITOR_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EDITOR_DIR / args.output
    out_path.write_text(json.dumps(out, indent=2))
    print(f"\nwrote {out_path} ({len(out)} chunks)")


def cmd_starter(args):
    src = args.source_sector
    chunks = list(list_source_chunks(src).keys())
    if not chunks:
        sys.exit(f"no chunks in {src}")
    chunks.sort()
    cols = args.cols or args.size
    rows = args.rows or args.size
    selected = chunks[: cols * rows]
    grid: Dict[str, str] = {}
    half_x = cols // 2
    half_y = rows // 2
    for i, code in enumerate(selected):
        tx = (i % cols) - half_x
        ty = (i // cols) - half_y
        grid[f"{tx},{ty}"] = f"{src}:{code}"
    layout = {
        "sector_name": args.sector_name,
        "sector_id": args.sector_id,
        "grid": grid,
        "skip_layers": DEFAULT_SKIP_LAYERS,
    }
    EDITOR_DIR.mkdir(parents=True, exist_ok=True)
    out = EDITOR_DIR / args.output
    out.write_text(json.dumps(layout, indent=2))
    print(f"wrote starter layout {out} ({len(grid)} cells from {src})")


def cmd_build(args):
    layout = json.loads(Path(args.layout).read_text())
    sector_name = layout["sector_name"]
    sector_id = int(layout["sector_id"])
    grid = layout["grid"]
    skip_layers = layout.get("skip_layers", DEFAULT_SKIP_LAYERS)

    target_sector_dir = SCENES_DIR / sector_name
    target_dir = target_sector_dir / "__optimized__"
    if args.clean and target_sector_dir.exists():
        shutil.rmtree(target_sector_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    used_sources = set()
    placed = []
    for cell, src_spec in grid.items():
        tcx, tcy = (int(x) for x in cell.split(","))
        src_sector, src_code = src_spec.split(":")
        used_sources.add(src_sector)
        print(f"placing {src_sector}:{src_code} -> ({tcx},{tcy})")
        info = relocate_chunk(src_sector, src_code, sector_name,
                              tcx, tcy, target_dir, skip_layers)
        placed.append({"cell": cell, "src": src_spec, **info})

    copy_support_files(sorted(used_sources), target_dir)
    register_sector(sector_id, sector_name)

    print(f"\nBuilt sector {sector_id} -> data/scenes/{sector_name}")
    print(f"  chunks placed: {len(placed)}")
    print(f"  registered in {SCENES_INI}")
    print(f"\nTo enter, set FACTION_START_SECTOR or an avatar's sector_id "
          f"to {sector_id} (spawn 0,0,0).")


def cmd_decompose(args):
    """Extract every chunk geom into a per-piece bam library."""
    sectors = args.sectors or DEFAULT_SOURCE_SECTORS
    layer_kinds = args.layers or []
    skip_layers = args.skip_layers or DEFAULT_SKIP_LAYERS
    PIECES_DIR.mkdir(parents=True, exist_ok=True)
    catalog: Dict[str, Dict] = {}
    if PIECES_CATALOG.exists() and not args.clean:
        catalog = json.loads(PIECES_CATALOG.read_text())
    elif args.clean:
        for f in PIECES_DIR.glob("*.bam"):
            f.unlink()

    for sector in sectors:
        chunks = list_source_chunks(sector)
        for code in sorted(chunks.keys()):
            print(f"  decomposing {sector}:{code} ...", flush=True)
            recs = decompose_chunk(sector, code, layer_kinds, skip_layers, PIECES_DIR)
            for r in recs:
                catalog[r["id"]] = r
            print(f"    extracted {len(recs)} pieces")

    PIECES_CATALOG.write_text(json.dumps(catalog, indent=2))
    print(f"\nwrote {PIECES_CATALOG} ({len(catalog)} pieces)")


def cmd_clone(args):
    """Compose a sector from every piece of a source sector at its original world pos."""
    if not PIECES_CATALOG.exists():
        sys.exit("no pieces_catalog.json — run `decompose` first")
    catalog = json.loads(PIECES_CATALOG.read_text())
    src_prefix = args.source_sector + ":"
    placements = []
    for pid, rec in catalog.items():
        if not rec["source"].startswith(src_prefix):
            continue
        placements.append({
            "piece": pid,
            "x": rec["world_x"],
            "y": rec["world_y"],
            "z": rec["world_z"],
            "h": 0.0,
        })
    if not placements:
        sys.exit(f"no pieces from {args.source_sector} in catalog")
    print(f"cloning {args.source_sector}: {len(placements)} pieces")
    compose_sector(args.sector_name, args.sector_id, placements,
                   catalog, PIECES_DIR)
    print(f"\nTo enter, set an avatar's sector_id to {args.sector_id}.")


def cmd_tile(args):
    """Tile every piece of a source sector in an NxM grid, preserving alignment."""
    if not PIECES_CATALOG.exists():
        sys.exit("no pieces_catalog.json — run `decompose` first")
    catalog = json.loads(PIECES_CATALOG.read_text())
    src_prefix = args.source_sector + ":"
    src_pieces = [(pid, rec) for pid, rec in catalog.items()
                  if rec["source"].startswith(src_prefix)]
    if not src_pieces:
        sys.exit(f"no pieces from {args.source_sector}")

    import math
    xs = [r["world_x"] for _, r in src_pieces]
    ys = [r["world_y"] for _, r in src_pieces]
    cx_min = math.floor(min(xs) / WORLD_SIZE)
    cx_max = math.floor(max(xs) / WORLD_SIZE)
    cy_min = math.floor(min(ys) / WORLD_SIZE)
    cy_max = math.floor(max(ys) / WORLD_SIZE)
    stride_x = (cx_max - cx_min + 1) * WORLD_SIZE
    stride_y = (cy_max - cy_min + 1) * WORLD_SIZE
    print(f"source span: cells x[{cx_min}..{cx_max}] y[{cy_min}..{cy_max}]  "
          f"stride=({stride_x},{stride_y})")

    placements = []
    for tx in range(args.cols):
        for ty in range(args.rows):
            dx = tx * stride_x
            dy = ty * stride_y
            for pid, rec in src_pieces:
                placements.append({
                    "piece": pid,
                    "x": rec["world_x"] + dx,
                    "y": rec["world_y"] + dy,
                    "z": rec["world_z"],
                    "h": 0.0,
                })
    print(f"tiling {args.cols}x{args.rows} -> {len(placements)} placements")
    target_dir = SCENES_DIR / args.sector_name
    if args.clean and target_dir.exists():
        shutil.rmtree(target_dir)
    compose_sector(args.sector_name, args.sector_id, placements,
                   catalog, PIECES_DIR)
    print(f"\nTo enter, set an avatar's sector_id to {args.sector_id} (spawn 0,0,0).")


def cmd_compose(args):
    if not PIECES_CATALOG.exists():
        sys.exit("no pieces_catalog.json — run `decompose` first")
    catalog = json.loads(PIECES_CATALOG.read_text())
    layout = json.loads(Path(args.layout).read_text())
    sector_name = layout["sector_name"]
    sector_id = int(layout["sector_id"])
    placements = layout["placements"]
    target_sector_dir = SCENES_DIR / sector_name
    if args.clean and target_sector_dir.exists():
        shutil.rmtree(target_sector_dir)
    compose_sector(sector_name, sector_id, placements, catalog, PIECES_DIR)
    print(f"\nTo enter, set an avatar's sector_id to {sector_id}.")


# -------------------------------------------------------------- entrypoint

def main():
    ap = argparse.ArgumentParser(description="Chunk-tile city kitbasher")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("catalog", help="Scan source sectors, emit chunk catalog")
    pc.add_argument("--sectors", nargs="*", help="Source sector names")
    pc.add_argument("-o", "--output", default="chunk_catalog.json")
    pc.set_defaults(func=cmd_catalog)

    ps = sub.add_parser("starter", help="Generate a starter layout JSON")
    ps.add_argument("--source-sector", default="cc_scene_curam")
    ps.add_argument("--sector-name", default="kitbash_starter")
    ps.add_argument("--sector-id", type=int, default=199500)
    ps.add_argument("--size", type=int, default=3, help="NxN grid edge (ignored if --cols/--rows given)")
    ps.add_argument("--cols", type=int, help="Grid width in chunks")
    ps.add_argument("--rows", type=int, help="Grid height in chunks")
    ps.add_argument("-o", "--output", default="layout_starter.json")
    ps.set_defaults(func=cmd_starter)

    pb = sub.add_parser("build", help="Build target sector from layout JSON (whole-chunk mode)")
    pb.add_argument("layout", help="Path to layout JSON")
    pb.add_argument("--clean", action="store_true", help="Delete target sector folder first")
    pb.set_defaults(func=cmd_build)

    pd = sub.add_parser("decompose", help="Extract every chunk geom into a per-piece bam library")
    pd.add_argument("--sectors", nargs="*", help="Source sectors (default: all 3 cities)")
    pd.add_argument("--layers", nargs="*",
                    help="Only extract these layer kinds (e.g. NoBlend Alpha Plant)")
    pd.add_argument("--skip-layers", nargs="*",
                    help="Skip layers by name prefix (default: Collision Mask Shadow)")
    pd.add_argument("--clean", action="store_true",
                    help="Wipe pieces dir + catalog before extracting")
    pd.set_defaults(func=cmd_decompose)

    pcl = sub.add_parser("clone", help="Compose a sector from every piece of a source sector "
                                       "at its original world position (round-trip test)")
    pcl.add_argument("--source-sector", default="cc_scene_lawford2")
    pcl.add_argument("--sector-name", default="piece_clone_lawford")
    pcl.add_argument("--sector-id", type=int, default=199600)
    pcl.set_defaults(func=cmd_clone)

    pco = sub.add_parser("compose", help="Build sector from a placement-list JSON")
    pco.add_argument("layout", help="Path to placement layout JSON "
                                    "({sector_name, sector_id, placements:[{piece,x,y,z,h}]})")
    pco.add_argument("--clean", action="store_true")
    pco.set_defaults(func=cmd_compose)

    pt = sub.add_parser("tile", help="Tile a source sector NxM, keeping streets aligned")
    pt.add_argument("--source-sector", default="cc_scene_lawford2")
    pt.add_argument("--sector-name", default="piece_tile_lawford")
    pt.add_argument("--sector-id", type=int, default=199700)
    pt.add_argument("--cols", type=int, default=2)
    pt.add_argument("--rows", type=int, default=2)
    pt.add_argument("--clean", action="store_true")
    pt.set_defaults(func=cmd_tile)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
