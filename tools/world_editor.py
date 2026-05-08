#!/usr/bin/env python3
"""7Million world editor utilities.

This tool works with the original client formats:
- sector registry/scenes mappings in ConfigParser .ini/.inc files
- world chunk files in native .lvl text format
- scene descriptors in the existing one-line Scene format

It can:
1) materialize editable registry files from bundled .inc pickles
2) extract reusable prefabs from existing local scene data
3) emit a new level and register it so the client can load it natively
4) generate a starter multi-chunk district blueprint
5) interactively place prefabs with keyboard commands + grid snap
"""

from __future__ import annotations

import argparse
import io
import json
import os
import pickle
import random
import re
import shutil
import subprocess
import sys
from configparser import RawConfigParser
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
CONFIG_DIR = DATA_DIR / "config"
SCENES_DIR = DATA_DIR / "scenes"

_PANDA_BASE = None

DEFAULT_SKYBOX = "data/models/world/outdoor/skyboxes/skybox02.ini"
DEFAULT_CHUNK_CODE = "80008000"
DEFAULT_LAYERS: List[Tuple[str, str]] = [
    ("env", "False"),
    ("env_t", "False"),
    ("collision", "False"),
    ("wos", "False"),
]

ENTITY_RE = re.compile(
    r"^(?P<cls>\S+)\s+<(?P<layer>[^>]+)>\s+'(?P<name>[^']*)'\s+'(?P<config>[^']*)'\s+"
    r"(?P<model_cls>\S+)\s+'(?P<model_config>[^']*)'\s+"
    r"(?P<x>-?\d+(?:\.\d+)?)\s+(?P<y>-?\d+(?:\.\d+)?)\s+(?P<z>-?\d+(?:\.\d+)?)\s+"
    r"(?P<h>-?\d+(?:\.\d+)?)\s+(?P<data>.*)$"
)


class _FakeRCP:
    def __setstate__(self, state):
        self.__dict__.update(state)


class _CompatUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if module in ("ConfigParser", "configparser") and name == "RawConfigParser":
            return _FakeRCP
        if module == "__builtin__":
            module = "builtins"
        return super().find_class(module, name)


def _load_py2_config_pickle(data: bytes) -> Optional[RawConfigParser]:
    try:
        obj = _CompatUnpickler(io.BytesIO(data), encoding="latin-1").load()
    except Exception:
        return None
    sections = getattr(obj, "_sections", None)
    if sections is None:
        return None
    parser = RawConfigParser()
    parser.optionxform = str
    for section_name, options in sections.items():
        if section_name == "DEFAULT":
            continue
        parser.add_section(section_name)
        for key, value in options.items():
            if key == "__name__":
                continue
            parser.set(section_name, key, str(value) if value is not None else "")
    return parser


def _read_config_any(path: Path) -> RawConfigParser:
    parser = RawConfigParser()
    parser.optionxform = str

    if path.exists():
        try:
            parser.read(path, encoding="utf-8")
            if parser.sections():
                return parser
        except Exception:
            pass

        try:
            binary = path.read_bytes()
            parsed = _load_py2_config_pickle(binary)
            if parsed is not None:
                return parsed
        except Exception:
            pass

    if path.suffix != ".inc":
        inc_path = path.with_suffix(".inc")
        if inc_path.exists():
            parsed = _load_py2_config_pickle(inc_path.read_bytes())
            if parsed is not None:
                return parsed

    raise FileNotFoundError(f"Could not parse config: {path}")


def _write_ini(parser: RawConfigParser, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        parser.write(fh)


@dataclass
class EntityRecord:
    cls: str
    layer: str
    name: str
    config: str
    model_cls: str
    model_config: str
    x: float
    y: float
    z: float
    h: float
    data: str

    @staticmethod
    def from_line(line: str) -> Optional["EntityRecord"]:
        m = ENTITY_RE.match(line.strip())
        if not m:
            return None
        gd = m.groupdict()
        return EntityRecord(
            cls=gd["cls"],
            layer=gd["layer"],
            name=gd["name"],
            config=gd["config"],
            model_cls=gd["model_cls"],
            model_config=gd["model_config"],
            x=float(gd["x"]),
            y=float(gd["y"]),
            z=float(gd["z"]),
            h=float(gd["h"]),
            data=gd["data"],
        )

    def to_line(self) -> str:
        return (
            f"{self.cls} <{self.layer}> '{self.name}' '{self.config}' {self.model_cls} "
            f"'{self.model_config}' {self.x:.6f} {self.y:.6f} {self.z:.6f} {self.h:.6f} {self.data}"
        )


@dataclass
class Prefab:
    prefab_id: str
    source_sector_id: str
    source_chunk: str
    entity: EntityRecord


def ensure_editable_registry() -> Tuple[Path, Path]:
    sector_registry_ini = CONFIG_DIR / "sectorRegistry.ini"
    scenes_ini = SCENES_DIR / "scenes.ini"

    if not sector_registry_ini.exists():
        src = CONFIG_DIR / "sectorRegistry.inc"
        parser = _read_config_any(src)
        _write_ini(parser, sector_registry_ini)
        print(f"Wrote {sector_registry_ini}")

    if not scenes_ini.exists():
        src = SCENES_DIR / "scenes.inc"
        parser = _read_config_any(src)
        _write_ini(parser, scenes_ini)
        print(f"Wrote {scenes_ini}")

    # Ensure registry points to local editable scenes map.
    parser = _read_config_any(sector_registry_ini)
    if not parser.has_section("Configuration"):
        parser.add_section("Configuration")
    parser.set("Configuration", "scenes", "data/scenes/scenes.ini")
    _write_ini(parser, sector_registry_ini)

    return sector_registry_ini, scenes_ini


def _iter_local_sector_entries(scenes_ini: Path):
    scenes = _read_config_any(scenes_ini)
    if not scenes.has_section("Sectors"):
        return
    for sector_id, value in scenes.items("Sectors"):
        try:
            pair = eval(value, {"__builtins__": {}}, {})
        except Exception:
            continue
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            continue
        scene_path, level_path = pair
        if not isinstance(scene_path, str) or not isinstance(level_path, str):
            continue
        level_fs = REPO_ROOT / level_path
        optimized = level_fs / "__optimized__"
        if optimized.exists() and optimized.is_dir():
            yield sector_id, scene_path, level_path, optimized


def _parse_chunk(chunk_path: Path) -> Tuple[List[Tuple[str, str]], List[EntityRecord]]:
    layers: List[Tuple[str, str]] = []
    entities: List[EntityRecord] = []

    with chunk_path.open("r", encoding="latin-1") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("Layer "):
                # Format: Layer <env> False
                parts = line.split(" ")
                if len(parts) >= 3:
                    layers.append((parts[1].strip("<>"), parts[2]))
                continue
            entity = EntityRecord.from_line(line)
            if entity:
                entities.append(entity)

    return layers, entities


def build_catalog(out_file: Path) -> None:
    _, scenes_ini = ensure_editable_registry()

    prefabs: Dict[str, Dict] = {}
    model_assets: Dict[str, Dict] = {}

    for sector_id, _scene_path, _level_path, optimized in _iter_local_sector_entries(scenes_ini):
        for chunk in sorted(optimized.glob("b*.lvl")):
            _, entities = _parse_chunk(chunk)
            chunk_name = chunk.stem[1:]
            for i, entity in enumerate(entities):
                source_name = entity.name or f"{entity.cls.lower()}_{i}"
                prefab_id = f"{sector_id}:{chunk_name}:{source_name}".lower()
                if prefab_id in prefabs:
                    prefab_id = f"{prefab_id}_{i}"

                prefabs[prefab_id] = {
                    "sourceSectorId": sector_id,
                    "sourceChunk": chunk_name,
                    "entity": {
                        "cls": entity.cls,
                        "layer": entity.layer,
                        "name": entity.name,
                        "config": entity.config,
                        "modelCls": entity.model_cls,
                        "modelConfig": entity.model_config,
                        "pos": [entity.x, entity.y, entity.z],
                        "heading": entity.h,
                        "data": entity.data,
                    },
                }

                model_cfg_path = REPO_ROOT / entity.model_config
                if not model_cfg_path.exists() and model_cfg_path.suffix == ".ini":
                    alt = model_cfg_path.with_suffix(".inc")
                    if alt.exists():
                        model_cfg_path = alt

                if model_cfg_path.exists() and model_cfg_path.suffix in (".inc", ".ini"):
                    try:
                        model_cfg = _read_config_any(model_cfg_path)
                    except Exception:
                        continue
                    if model_cfg.has_section("Model"):
                        parts = dict(model_cfg.items("Model"))
                        model_assets[entity.model_config] = {
                            "parts": parts,
                            "files": sorted(
                                {
                                    *(f"{k}.bam" for k in parts.keys()),
                                    *(f"{k}.bam.pz" for k in parts.keys()),
                                    *(f"{v}.mb" for v in parts.values()),
                                }
                            ),
                        }

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(
        json.dumps(
            {
                "generatedBy": "tools/world_editor.py",
                "prefabs": prefabs,
                "modelAssets": model_assets,
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    print(f"Wrote prefab catalog: {out_file}")
    print(f"Prefabs: {len(prefabs)} | Model configs: {len(model_assets)}")


def extract_blueprint(sector_id: str, out_file: Path) -> None:
    _, scenes_ini = ensure_editable_registry()
    scenes = _read_config_any(scenes_ini)
    if not scenes.has_section("Sectors") or not scenes.has_option("Sectors", sector_id):
        raise SystemExit(f"Sector {sector_id} not found in {scenes_ini}")

    pair = eval(scenes.get("Sectors", sector_id), {"__builtins__": {}}, {})
    scene_path, level_path = pair
    optimized = REPO_ROOT / level_path / "__optimized__"
    if not optimized.exists():
        raise SystemExit(f"No local optimized level data found: {optimized}")

    chunks = {}
    for chunk in sorted(optimized.glob("b*.lvl")):
        layers, entities = _parse_chunk(chunk)
        chunk_code = chunk.stem[1:]
        chunks[chunk_code] = {
            "layers": [{"id": lid, "hidden": hidden} for lid, hidden in layers],
            "entities": [
                {
                    "cls": e.cls,
                    "layer": e.layer,
                    "name": e.name,
                    "config": e.config,
                    "modelCls": e.model_cls,
                    "modelConfig": e.model_config,
                    "pos": [e.x, e.y, e.z],
                    "heading": e.h,
                    "data": e.data,
                }
                for e in entities
            ],
        }

    scene_file = REPO_ROOT / scene_path
    skybox = DEFAULT_SKYBOX
    if scene_file.exists():
        text = scene_file.read_text(encoding="latin-1", errors="replace").strip()
        m = re.search(r"Skybox\s+\w+\s*:\s*(\S+)", text)
        if m:
            skybox = m.group(1)

    blueprint = {
        "name": f"copy_of_{sector_id}",
        "sectorId": int(sector_id),
        "skybox": skybox,
        "chunks": chunks,
    }
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
    print(f"Wrote blueprint: {out_file}")


def _load_catalog(path: Optional[Path]) -> Dict[str, Dict]:
    if not path:
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("prefabs", {})


def _load_catalog_full(path: Path) -> Dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _candidate_paths(path_arg: str) -> List[Path]:
    """Return likely locations for a user-provided path argument."""
    p = Path(path_arg).expanduser()
    if p.is_absolute():
        return [p]

    candidates = [
        Path.cwd() / p,
        REPO_ROOT / p,
    ]

    # If user passed only a filename, also try the editor workspace folder.
    if len(p.parts) == 1:
        candidates.append(SCENES_DIR / "editor" / p.name)

    # De-duplicate while preserving order.
    unique: List[Path] = []
    seen = set()
    for c in candidates:
        key = str(c)
        if key not in seen:
            seen.add(key)
            unique.append(c)
    return unique


def _resolve_existing_path(path_arg: str, purpose: str) -> Path:
    for candidate in _candidate_paths(path_arg):
        if candidate.exists():
            return candidate

    looked = "\n  ".join(str(c) for c in _candidate_paths(path_arg))
    raise SystemExit(
        f"Could not find {purpose}: '{path_arg}'. Tried:\n  {looked}\n"
        f"Tip: run 'python3 tools/world_editor.py catalog --out data/scenes/editor/catalog.json' "
        f"and then pass '--catalog data/scenes/editor/catalog.json'."
    )


def _resolve_blueprint_path(path_arg: str) -> Path:
    # Prefer existing file if we can find one.
    for candidate in _candidate_paths(path_arg):
        if candidate.exists():
            return candidate

    # If not found and user passed a bare filename, place it in editor workspace.
    p = Path(path_arg).expanduser()
    if not p.is_absolute() and len(p.parts) == 1:
        return SCENES_DIR / "editor" / p.name

    # Otherwise keep existing relative behavior anchored to repo root.
    return p if p.is_absolute() else REPO_ROOT / p


def _init_panda_base():
    global _PANDA_BASE
    if _PANDA_BASE is not None:
        return _PANDA_BASE
    from panda3d.core import loadPrcFileData
    loadPrcFileData("", "window-type none")
    from direct.showbase.ShowBase import ShowBase
    _PANDA_BASE = ShowBase(windowType="none")
    return _PANDA_BASE


def _resolve_part_source_variants(source_model_cfg: str, part_src: str) -> List[str]:
    """Resolve model source into Panda-loadable variants (prefer .bam shards)."""
    src = Path(part_src)
    if not src.is_absolute():
        if src.parts and src.parts[0] == "data":
            src = REPO_ROOT / src
        else:
            src = (REPO_ROOT / source_model_cfg).parent / src

    candidates: List[Path] = []
    if src.suffix.lower() == ".mb":
        bam = src.with_suffix(".bam")
        if bam.exists():
            candidates.append(bam)
        for shard in sorted(src.parent.glob(f"{src.stem}_*.bam")):
            candidates.append(shard)
    elif src.suffix.lower() == ".bam":
        if src.exists():
            candidates.append(src)
    else:
        if src.exists():
            candidates.append(src)

    # Fallback: keep original source if no resolved candidate exists.
    if not candidates:
        candidates.append(src)

    out: List[str] = []
    seen = set()
    for c in candidates:
        if not c.exists():
            continue
        rel = _rel_to_repo(c)
        if rel not in seen:
            seen.add(rel)
            out.append(rel)
    return out


def _model_stem(path_str: str) -> str:
    normalized = path_str.replace(os.sep, "/")
    if normalized.endswith(".bam.pz"):
        return normalized[:-7]
    if normalized.endswith(".bam") or normalized.endswith(".egg") or normalized.endswith(".mb"):
        return normalized.rsplit(".", 1)[0]
    return normalized


def _panda_geom_subnodes(model_rel_path: str) -> List[str]:
    """Load a model in Panda and list distinct geom node names."""
    try:
        base = _init_panda_base()
        model_path = Path(model_rel_path)
        if not model_path.is_absolute():
            model_path = REPO_ROOT / model_path
        np = base.loader.loadModel(str(model_path))
    except Exception:
        return []

    names = set()
    try:
        for g in np.findAllMatches("**/+GeomNode"):
            names.add(g.node().getName())
    except Exception:
        pass
    if not names:
        try:
            names.add(np.node().getName())
        except Exception:
            pass
    return sorted(n for n in names if n)


def _extract_geom_shards(
    model_rel_path: str,
    out_dir: Path,
    prefix: str,
    export_egg: bool = False,
    egg_dir: Optional[Path] = None,
) -> List[Dict]:
    """Extract one .bam shard per Geom from a loaded model.

    Returns records with keys: modelPath, geomNode, geomIndex.
    """
    try:
        from panda3d.core import GeomNode, NodePath
        base = _init_panda_base()
        model_path = Path(model_rel_path)
        if not model_path.is_absolute():
            model_path = REPO_ROOT / model_path
        src_np = base.loader.loadModel(str(model_path))
    except Exception:
        return []

    out_dir.mkdir(parents=True, exist_ok=True)
    if export_egg and egg_dir is not None:
        egg_dir.mkdir(parents=True, exist_ok=True)
    records: List[Dict] = []
    bam2egg = shutil.which("bam2egg") if export_egg else None

    for gnp in src_np.findAllMatches("**/+GeomNode"):
        gnode = gnp.node()
        geom_node_name = gnode.getName() or "geom"
        safe_node = re.sub(r"[^a-zA-Z0-9_\-]", "_", geom_node_name)
        for geom_index in range(gnode.getNumGeoms()):
            shard_name = f"{prefix}__{safe_node}_{geom_index}.bam"
            shard_path = out_dir / shard_name

            # Preserve world-space transform of the source GeomNode.
            root = NodePath("geomShardRoot")
            shard_geom = GeomNode(f"{safe_node}_{geom_index}")
            shard_geom.addGeom(gnode.modifyGeom(geom_index).makeCopy(), gnode.getGeomState(geom_index))
            shard_np = root.attachNewNode(shard_geom)
            shard_np.setMat(gnp.getNetTransform().getMat())
            root.writeBamFile(str(shard_path))

            egg_rel_path = None
            if export_egg and bam2egg and egg_dir is not None:
                egg_path = egg_dir / f"{prefix}__{safe_node}_{geom_index}.egg"
                try:
                    subprocess.run([bam2egg, "-o", str(egg_path), str(shard_path)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    egg_rel_path = _rel_to_repo(egg_path)
                except Exception:
                    egg_rel_path = None

            records.append(
                {
                    "modelPath": _rel_to_repo(shard_path),
                    "eggPath": egg_rel_path,
                    "geomNode": geom_node_name,
                    "geomIndex": geom_index,
                }
            )

    return records


def _rel_to_repo(path: Path) -> str:
    return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace(os.sep, "/")


def generate_piece_configs(
    catalog_path: Path,
    pieces_dir: Path,
    piece_catalog_out: Optional[Path] = None,
    deep_subnodes: bool = True,
    deep_geom_shards: bool = True,
    export_egg_shards: bool = False,
) -> Dict:
    """Explode static model configs into one-config-per-piece reusable parts."""
    catalog = _load_catalog_full(catalog_path)
    model_assets = catalog.get("modelAssets", {})
    pieces_dir.mkdir(parents=True, exist_ok=True)

    piece_entries: List[Dict] = []
    created = 0
    shard_cache: Dict[str, List[Dict]] = {}
    geom_dir = pieces_dir / "geom_bams"
    egg_dir = pieces_dir / "geom_eggs"

    for model_cfg_rel, info in sorted(model_assets.items()):
        parts = info.get("parts", {})
        if not isinstance(parts, dict):
            continue

        src_name = Path(model_cfg_rel).stem
        safe_src = re.sub(r"[^a-zA-Z0-9_\-]", "_", src_name)

        for i, (part_key, part_src) in enumerate(sorted(parts.items())):
            part_safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", part_key)
            source_variants = _resolve_part_source_variants(model_cfg_rel, str(part_src))
            for j, src_variant in enumerate(source_variants):
                shard_records: List[Dict] = []
                if deep_geom_shards:
                    if src_variant not in shard_cache:
                        shard_prefix = re.sub(r"[^a-zA-Z0-9_\-]", "_", f"{safe_src}_{part_safe}_{i}_{j}")
                        shard_cache[src_variant] = _extract_geom_shards(
                            src_variant,
                            geom_dir,
                            shard_prefix,
                            export_egg=export_egg_shards,
                            egg_dir=egg_dir,
                        )
                    shard_records = shard_cache.get(src_variant, [])

                if shard_records:
                    for k, shard in enumerate(shard_records):
                        subnode = str(shard.get("geomNode", part_key))
                        subnode_safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", subnode)
                        out_name = f"{safe_src}__{part_safe}_{i}__{j}__{subnode_safe}_{k}.ini"
                        out_path = pieces_dir / out_name

                        parser = RawConfigParser()
                        parser.optionxform = str
                        parser.add_section("Model")
                        model_key = _model_stem(str(shard["modelPath"]))
                        parser.set("Model", model_key, f"{model_key}.bam")
                        parser.add_section("Configuration")
                        parser.set("Configuration", "skipExport", "True")
                        parser.set("Configuration", "optimizeGeometries", "False")
                        _write_ini(parser, out_path)
                        created += 1

                        piece_entries.append(
                            {
                                "modelConfig": _rel_to_repo(out_path),
                                "sourceModelConfig": model_cfg_rel,
                                "partKey": str(part_key),
                                "subnode": subnode,
                                "geomIndex": int(shard.get("geomIndex", 0)),
                                "partSource": str(src_variant),
                                "geomShard": str(shard["modelPath"]),
                                "eggShard": shard.get("eggPath"),
                            }
                        )
                    continue

                subnodes = _panda_geom_subnodes(src_variant) if deep_subnodes else []
                if not subnodes:
                    subnodes = [str(part_key)]

                for k, subnode in enumerate(subnodes):
                    subnode_safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", subnode)
                    out_name = f"{safe_src}__{part_safe}_{i}__{j}__{subnode_safe}_{k}.ini"
                    out_path = pieces_dir / out_name

                    parser = RawConfigParser()
                    parser.optionxform = str
                    parser.add_section("Model")
                    model_key = _model_stem(str(src_variant))
                    parser.set("Model", model_key, str(src_variant))
                    parser.add_section("Configuration")
                    parser.set("Configuration", "skipExport", "True")
                    parser.set("Configuration", "optimizeGeometries", "False")
                    _write_ini(parser, out_path)
                    created += 1

                    piece_entries.append(
                        {
                            "modelConfig": _rel_to_repo(out_path),
                            "sourceModelConfig": model_cfg_rel,
                            "partKey": str(part_key),
                            "subnode": str(subnode),
                            "partSource": str(src_variant),
                        }
                    )

    payload = {
        "generatedBy": "tools/world_editor.py",
        "sourceCatalog": str(catalog_path),
        "pieces": piece_entries,
    }

    if piece_catalog_out:
        piece_catalog_out.parent.mkdir(parents=True, exist_ok=True)
        piece_catalog_out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        print(f"Wrote piece catalog: {piece_catalog_out}")

    print(f"Generated piece configs: {created} in {pieces_dir}")
    return payload


def make_kitbash_blueprint(
    catalog_path: Path,
    piece_catalog_path: Path,
    out_blueprint: Path,
    sector_id: int,
    name: str,
    radius: int = 6,
    entities_per_chunk: int = 24,
    seed: int = 7,
) -> None:
    """Generate a large stitched blueprint from exploded piece model configs."""
    if radius < 1:
        raise SystemExit("radius must be >= 1")
    if entities_per_chunk < 1:
        raise SystemExit("entities_per_chunk must be >= 1")

    catalog = _load_catalog_full(catalog_path)
    prefabs = catalog.get("prefabs", {})
    piece_catalog = json.loads(piece_catalog_path.read_text(encoding="utf-8"))
    pieces = piece_catalog.get("pieces", [])
    if not pieces:
        raise SystemExit("piece catalog is empty; run generate-pieces first")

    # Base template from any known prefab to keep class/layer conventions.
    template = None
    if prefabs:
        any_prefab = next(iter(prefabs.values()))
        template = any_prefab.get("entity", {})
    if not template:
        template = {
            "cls": "Entity",
            "layer": "env",
            "config": "",
            "data": "{}",
        }

    rng = random.Random(seed)
    chunks: Dict[str, Dict] = {}

    chunk_codes = []
    for dx in range(-radius, radius + 1):
        for dy in range(-radius, radius + 1):
            chunk_codes.append(_encode_chunk_coords(dx, dy))

    for chunk_code in chunk_codes:
        entities = []

        # Drop one full prefab as an anchor so each chunk has known good composition.
        if prefabs:
            anchor_id = sorted(prefabs.keys())[(int(chunk_code, 16) + seed) % len(prefabs)]
            entities.append(
                {
                    "prefab": anchor_id,
                    "name": f"anchor_{chunk_code}",
                    "pos": [0.0, 0.0, 0.0],
                    "heading": 0.0,
                }
            )

        # Scatter exploded static pieces in a local chunk grid.
        for i in range(entities_per_chunk):
            piece = pieces[(i + int(chunk_code, 16) + seed) % len(pieces)]
            x = rng.randint(-120, 120)
            y = rng.randint(-120, 120)
            z = 0.0
            h = float((i * 17 + int(chunk_code[-2:], 16)) % 360)
            entities.append(
                {
                    "cls": template.get("cls", "Entity"),
                    "layer": template.get("layer", "env"),
                    "name": f"piece_{chunk_code}_{i}",
                    "config": template.get("config", ""),
                    "modelCls": "StaticModel",
                    "modelConfig": piece["modelConfig"],
                    "pos": [float(x), float(y), float(z)],
                    "heading": h,
                    "data": template.get("data", "{}"),
                }
            )

        chunks[chunk_code] = {
            "layers": [{"id": lid, "hidden": hidden} for lid, hidden in DEFAULT_LAYERS],
            "entities": entities,
        }

    blueprint = {
        "name": name,
        "sectorId": sector_id,
        "skybox": DEFAULT_SKYBOX,
        "chunks": chunks,
    }
    out_blueprint.parent.mkdir(parents=True, exist_ok=True)
    out_blueprint.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
    print(f"Wrote kitbash blueprint: {out_blueprint}")
    print(f"Chunks: {len(chunks)} | Total entities: {sum(len(c['entities']) for c in chunks.values())}")


def _prefab_index(catalog: Dict) -> Dict[str, Dict[str, Dict[str, str]]]:
    """Index prefabs by sector -> chunk -> variant name."""
    idx: Dict[str, Dict[str, Dict[str, str]]] = {}
    for prefab_id in catalog.get("prefabs", {}).keys():
        parts = prefab_id.split(":", 2)
        if len(parts) != 3:
            continue
        sector, chunk, variant = parts
        idx.setdefault(sector, {}).setdefault(chunk, {})[variant] = prefab_id
    return idx


def _chunks_with_variant(idx: Dict[str, Dict[str, Dict[str, str]]], sector: str, variant: str) -> List[str]:
    result = []
    for chunk, variants in idx.get(sector, {}).items():
        if variant in variants:
            result.append(chunk)
    return sorted(result)


def _pick_prefab_from_chunk(
    idx: Dict[str, Dict[str, Dict[str, str]]],
    sector: str,
    chunk: str,
    variant: str,
) -> Optional[str]:
    return idx.get(sector, {}).get(chunk, {}).get(variant)


def _bundle_entities_for_chunk(
    idx: Dict[str, Dict[str, Dict[str, str]]],
    sector: str,
    source_chunk: str,
    target_chunk: str,
    catalog: Optional[Dict] = None,
    piece_index: Optional[Dict[str, List[Dict]]] = None,
    role_budget: Optional[Dict[str, int]] = None,
) -> List[Dict]:
    # Keep collision out of visual placement, but include mask to avoid gaps.
    order = ["static_noblend", "static_alpha", "static_mask", "static_plant"]
    out: List[Dict] = []
    # 0 means unlimited for this variant (include all matching geom shards).
    per_variant_piece_budget = {"static_noblend": 0, "static_alpha": 0, "static_mask": 0, "static_plant": 0}
    default_role_budget = {
        "road_sidewalk": 5,
        "buildings": 5,
        "windows_doors": 3,
        "trees_shrubs": 2,
        "misc": 1,
    }
    foundation_prefab = _pick_prefab_from_chunk(idx, sector, source_chunk, "static_noblend")
    if foundation_prefab:
        # Foundation anchor keeps chunk floors and borders watertight while
        # decomposed geoms provide fine-grained detail on top.
        out.append(
            {
                "prefab": foundation_prefab,
                "name": f"foundation_{target_chunk}",
                "pos": [0.0, 0.0, 0.0],
                "heading": 0.0,
            }
        )
    for variant in order:
        prefab = _pick_prefab_from_chunk(idx, sector, source_chunk, variant)
        if not prefab:
            continue
        name = variant.replace("collision_", "collision")
        if catalog and piece_index:
            expanded = _expand_prefab_to_piece_entities(
                catalog,
                prefab,
                target_chunk,
                name,
                [0.0, 0.0, 0.0],
                0.0,
                piece_index,
                max_pieces=per_variant_piece_budget.get(variant, 4),
                role_budget=role_budget or default_role_budget,
            )
            if expanded:
                out.extend(expanded)
                continue
        out.append({"prefab": prefab, "name": f"{name}_{target_chunk}", "pos": [0.0, 0.0, 0.0], "heading": 0.0})
    return out


def _load_piece_index(piece_catalog_path: Optional[Path]) -> Dict[str, List[Dict]]:
    if not piece_catalog_path or not piece_catalog_path.exists():
        return {}
    data = json.loads(piece_catalog_path.read_text(encoding="utf-8"))
    idx: Dict[str, List[Dict]] = {}
    for piece in data.get("pieces", []):
        src = piece.get("sourceModelConfig")
        if not src:
            continue
        idx.setdefault(src, []).append(piece)
    return idx


def _is_good_piece(piece: Dict) -> bool:
    token = f"{piece.get('partKey', '')} {piece.get('partSource', '')}".lower()
    bad_markers = ("collision", "occlud", "lod")
    return not any(m in token for m in bad_markers)


def _piece_role(piece: Dict) -> str:
    token = f"{piece.get('partKey', '')} {piece.get('partSource', '')}".lower()
    if "plant" in token:
        return "trees_shrubs"
    if "mask" in token:
        return "road_sidewalk"
    if "shadow" in token:
        return "misc"
    if "alpha" in token:
        return "windows_doors"

    m = re.search(r"_noblend_(\d+)", token)
    if m:
        idx = int(m.group(1))
        if idx == 0:
            return "road_sidewalk"
        return "buildings"
    if "noblend" in token:
        return "buildings"
    return "misc"


def _expand_prefab_to_piece_entities(
    catalog: Dict,
    prefab_id: str,
    target_chunk: str,
    name_prefix: str,
    pos: List[float],
    heading: float,
    piece_index: Dict[str, List[Dict]],
    max_pieces: int = 8,
    role_budget: Optional[Dict[str, int]] = None,
) -> List[Dict]:
    prefabs = catalog.get("prefabs", {})
    prefab = prefabs.get(prefab_id)
    if not prefab:
        return []

    src_entity = prefab.get("entity", {})
    src_model_cfg = src_entity.get("modelConfig")
    if not src_model_cfg:
        return []

    pieces = [p for p in piece_index.get(src_model_cfg, []) if _is_good_piece(p)]
    if not pieces:
        return []

    pieces = sorted(pieces, key=lambda p: p.get("partKey", ""))

    if role_budget:
        by_role: Dict[str, List[Dict]] = {}
        for piece in pieces:
            by_role.setdefault(_piece_role(piece), []).append(piece)

        selected: List[Dict] = []
        for role, budget in role_budget.items():
            if budget <= 0:
                continue
            selected.extend(by_role.get(role, [])[:budget])

        if selected:
            seen = set()
            deduped: List[Dict] = []
            for piece in selected:
                key = piece.get("modelConfig")
                if key in seen:
                    continue
                seen.add(key)
                deduped.append(piece)
            pieces = deduped

    if max_pieces > 0 and len(pieces) > max_pieces:
        pieces = pieces[:max_pieces]

    out: List[Dict] = []
    for i, piece in enumerate(pieces):
        out.append(
            {
                "cls": src_entity.get("cls", "Entity"),
                "layer": src_entity.get("layer", "env"),
                "name": f"{name_prefix}_{target_chunk}_{i}",
                "config": src_entity.get("config", ""),
                "modelCls": "StaticModel",
                "modelConfig": piece["modelConfig"],
                "pos": [float(pos[0]), float(pos[1]), float(pos[2])],
                "heading": float(heading),
                "data": src_entity.get("data", "{}"),
            }
        )
    return out


def _decode_chunk_or_none(chunk: str) -> Optional[Tuple[int, int]]:
    try:
        return _decode_chunk_coords(chunk)
    except Exception:
        return None


def make_metropolis_blueprint(
    catalog_path: Path,
    out_blueprint: Path,
    sector_id: int,
    name: str,
    size: int = 19,
    road_spacing: int = 6,
    seed: int = 23,
    piece_catalog_path: Optional[Path] = None,
) -> None:
    """Create an intentionally structured large city layout.

    Layout rules:
    - global avenue grid every ``road_spacing`` chunks
    - intersections get dedicated intersection chunk bundle
    - non-road cells get district-specific building bundles
    - central 3x3 plaza block with decorative pieces/lightset
    """
    if size < 7 or size % 2 == 0:
        raise SystemExit("size must be odd and >= 7")
    if road_spacing < 3:
        raise SystemExit("road_spacing must be >= 3")

    catalog = _load_catalog_full(catalog_path)
    idx = _prefab_index(catalog)
    if piece_catalog_path is None:
        default_piece_catalog = SCENES_DIR / "editor" / "piece_catalog.json"
        if default_piece_catalog.exists():
            piece_catalog_path = default_piece_catalog
    piece_index = _load_piece_index(piece_catalog_path)
    rng = random.Random(seed)

    lawford = "100124"
    curam = "100105"
    stimato = "100229"

    lawford_blocks = _chunks_with_variant(idx, lawford, "static_noblend")
    stimato_blocks = _chunks_with_variant(idx, stimato, "static_noblend")
    curam_blocks = _chunks_with_variant(idx, curam, "static_noblend")

    if not lawford_blocks:
        raise SystemExit("No Lawford block chunks found in catalog")
    if not stimato_blocks:
        stimato_blocks = lawford_blocks
    if not curam_blocks:
        curam_blocks = lawford_blocks

    # Pick consistent road/intersection templates from Lawford set.
    road_chunk = "7fff8000" if "7fff8000" in lawford_blocks else lawford_blocks[len(lawford_blocks) // 2]
    intersection_chunk = "7fff7fff" if "7fff7fff" in lawford_blocks else lawford_blocks[0]

    # Build deterministic district chunk pools from source coordinates.
    def sorted_by_source_grid(chunks: List[str]) -> List[str]:
        coords = []
        for c in chunks:
            dc = _decode_chunk_or_none(c)
            if dc is not None:
                coords.append((dc[0], dc[1], c))
        if not coords:
            return sorted(chunks)
        coords.sort()
        return [c for _, _, c in coords]

    lawford_pool = sorted_by_source_grid(lawford_blocks)
    stimato_pool = sorted_by_source_grid(stimato_blocks)
    curam_pool = sorted_by_source_grid(curam_blocks)

    half = size // 2
    chunks: Dict[str, Dict] = {}

    lightset_prefab = None
    for variant_name, prefab_id in idx.get(curam, {}).get("lightset", {}).items():
        if variant_name == "characters_lightset":
            lightset_prefab = prefab_id
            break

    plant_prefab = _pick_prefab_from_chunk(idx, curam, curam_pool[0], "static_plant") if curam_pool else None
    alpha_prefab = _pick_prefab_from_chunk(idx, lawford, lawford_pool[0], "static_alpha") if lawford_pool else None
    mask_prefab = _pick_prefab_from_chunk(idx, lawford, lawford_pool[0], "static_mask") if lawford_pool else None
    shadow_prefab = _pick_prefab_from_chunk(idx, lawford, lawford_pool[0], "static_shadow") if lawford_pool else None

    def source_coords(chunk: str) -> Tuple[int, int]:
        decoded = _decode_chunk_or_none(chunk)
        if decoded is None:
            return (9999, 9999)
        return decoded

    # Prefer source chunks nearest canonical axes to keep roads visually continuous.
    ns_road_pool = sorted(lawford_pool, key=lambda c: (abs(source_coords(c)[0]), abs(source_coords(c)[1]), c))
    ew_road_pool = sorted(lawford_pool, key=lambda c: (abs(source_coords(c)[1]), abs(source_coords(c)[0]), c))
    intersection_pool = sorted(lawford_pool, key=lambda c: (abs(source_coords(c)[0]) + abs(source_coords(c)[1]), c))
    if not ns_road_pool:
        ns_road_pool = [road_chunk]
    if not ew_road_pool:
        ew_road_pool = [road_chunk]
    if not intersection_pool:
        intersection_pool = [intersection_chunk]

    def grid_distance(value: int) -> int:
        rem = value % road_spacing
        return min(rem, (road_spacing - rem) % road_spacing)

    for tx in range(-half, half + 1):
        for ty in range(-half, half + 1):
            target_chunk = _encode_chunk_coords(tx, ty)
            entities: List[Dict] = []

            at_center_plaza = abs(tx) <= 1 and abs(ty) <= 1
            on_avenue_x = tx % road_spacing == 0
            on_avenue_y = ty % road_spacing == 0

            if at_center_plaza:
                src = curam_pool[(tx * 13 + ty * 17 + seed) % len(curam_pool)]
                entities.extend(
                    _bundle_entities_for_chunk(
                        idx,
                        curam,
                        src,
                        target_chunk,
                        catalog,
                        piece_index,
                        role_budget={
                            "road_sidewalk": 64,
                            "buildings": 64,
                            "windows_doors": 32,
                            "trees_shrubs": 16,
                            "misc": 16,
                        },
                    )
                )
            elif on_avenue_x and on_avenue_y:
                src = intersection_pool[(abs(tx) * 3 + abs(ty) * 5 + seed) % len(intersection_pool)]
                entities.extend(
                    _bundle_entities_for_chunk(
                        idx,
                        lawford,
                        src,
                        target_chunk,
                        catalog,
                        piece_index,
                        role_budget={
                            "road_sidewalk": 64,
                            "buildings": 64,
                            "windows_doors": 32,
                            "trees_shrubs": 16,
                            "misc": 16,
                        },
                    )
                )
            elif on_avenue_x:
                src = ns_road_pool[(ty + half + seed) % len(ns_road_pool)]
                entities.extend(
                    _bundle_entities_for_chunk(
                        idx,
                        lawford,
                        src,
                        target_chunk,
                        catalog,
                        piece_index,
                        role_budget={
                            "road_sidewalk": 64,
                            "buildings": 64,
                            "windows_doors": 32,
                            "trees_shrubs": 16,
                            "misc": 16,
                        },
                    )
                )
            elif on_avenue_y:
                src = ew_road_pool[(tx + half + seed) % len(ew_road_pool)]
                entities.extend(
                    _bundle_entities_for_chunk(
                        idx,
                        lawford,
                        src,
                        target_chunk,
                        catalog,
                        piece_index,
                        role_budget={
                            "road_sidewalk": 64,
                            "buildings": 64,
                            "windows_doors": 32,
                            "trees_shrubs": 16,
                            "misc": 16,
                        },
                    )
                )
            else:
                # Structured districting by quadrant + checker alternation.
                if tx <= 0 and ty >= 0:
                    pool, sector = lawford_pool, lawford
                elif tx > 0 and ty >= 0:
                    pool, sector = stimato_pool, stimato
                elif tx <= 0 and ty < 0:
                    pool, sector = curam_pool, curam
                else:
                    pool, sector = lawford_pool if (tx + ty) % 2 == 0 else stimato_pool, (lawford if (tx + ty) % 2 == 0 else stimato)

                # Edge cells near avenues are biased to denser source chunks.
                dist_x = grid_distance(tx)
                dist_y = grid_distance(ty)
                if dist_x <= 1 or dist_y <= 1:
                    src = pool[(abs(tx) * 7 + abs(ty) * 11 + seed) % len(pool)]
                else:
                    src = pool[(abs(tx) * 19 + abs(ty) * 23 + seed) % len(pool)]
                entities.extend(
                    _bundle_entities_for_chunk(
                        idx,
                        sector,
                        src,
                        target_chunk,
                        catalog,
                        piece_index,
                        role_budget={
                            "road_sidewalk": 64,
                            "buildings": 64,
                            "windows_doors": 32,
                            "trees_shrubs": 16,
                            "misc": 16,
                        },
                    )
                )

            # Avenue medians and corners: deterministic planting cadence.
            if (on_avenue_x or on_avenue_y) and plant_prefab:
                line = [(-96.0, -20.0), (-96.0, 20.0), (96.0, -20.0), (96.0, 20.0)] if on_avenue_x else [(-20.0, -96.0), (20.0, -96.0), (-20.0, 96.0), (20.0, 96.0)]
                for i, (px, py) in enumerate(line):
                    added = _expand_prefab_to_piece_entities(
                        catalog,
                        plant_prefab,
                        target_chunk,
                        f"avenue_tree_{i}",
                        [px, py, 0.0],
                        float((i * 90 + rng.randint(0, 20)) % 360),
                        piece_index,
                        max_pieces=2,
                        role_budget={"trees_shrubs": 2},
                    )
                    if added:
                        entities.extend(added)
                    else:
                        entities.append(
                            {
                                "prefab": plant_prefab,
                                "name": f"avenue_tree_{target_chunk}_{i}",
                                "pos": [px, py, 0.0],
                                "heading": float((i * 90 + rng.randint(0, 20)) % 360),
                            }
                        )

            # Denser block edges adjacent to avenues to avoid hollow-looking streets.
            if not at_center_plaza and not on_avenue_x and not on_avenue_y:
                dist_x = grid_distance(tx)
                dist_y = grid_distance(ty)
                frontage_prefab = alpha_prefab or mask_prefab or shadow_prefab
                if frontage_prefab and (dist_x <= 1 or dist_y <= 1):
                    frontage: List[Tuple[float, float, float]] = []
                    if dist_x <= 1:
                        frontage.extend([(-108.0, -64.0, 90.0), (-108.0, 64.0, 90.0), (108.0, -64.0, 270.0), (108.0, 64.0, 270.0)])
                    if dist_y <= 1:
                        frontage.extend([(-64.0, -108.0, 0.0), (64.0, -108.0, 0.0), (-64.0, 108.0, 180.0), (64.0, 108.0, 180.0)])
                    for i, (px, py, hdg) in enumerate(frontage):
                        entities.append(
                            {
                                "prefab": frontage_prefab,
                                "name": f"frontage_{target_chunk}_{i}",
                                "pos": [px, py, 0.0],
                                "heading": hdg,
                            }
                        )

            # Central 3x3 plaza is arranged symmetrically with controlled landmarks.
            if at_center_plaza and alpha_prefab:
                if tx == 0 and ty == 0:
                    plaza_layout = [
                        (0.0, -72.0, 0.0),
                        (72.0, 0.0, 90.0),
                        (0.0, 72.0, 180.0),
                        (-72.0, 0.0, 270.0),
                        (52.0, 52.0, 45.0),
                        (-52.0, 52.0, 315.0),
                        (52.0, -52.0, 135.0),
                        (-52.0, -52.0, 225.0),
                    ]
                elif abs(tx) + abs(ty) == 1:
                    plaza_layout = [
                        (0.0, -44.0, 0.0),
                        (44.0, 0.0, 90.0),
                        (0.0, 44.0, 180.0),
                        (-44.0, 0.0, 270.0),
                    ]
                else:
                    plaza_layout = [
                        (0.0, 0.0, 0.0),
                    ]
                for i, (px, py, hdg) in enumerate(plaza_layout):
                    added = _expand_prefab_to_piece_entities(
                        catalog,
                        alpha_prefab,
                        target_chunk,
                        f"plaza_deco_{i}",
                        [px, py, 0.0],
                        hdg,
                        piece_index,
                        max_pieces=2,
                        role_budget={"windows_doors": 2, "misc": 1},
                    )
                    if added:
                        entities.extend(added)
                    else:
                        entities.append(
                            {
                                "prefab": alpha_prefab,
                                "name": f"plaza_deco_{target_chunk}_{i}",
                                "pos": [px, py, 0.0],
                                "heading": hdg,
                            }
                        )
            if at_center_plaza and plant_prefab and (abs(tx) == 1 or abs(ty) == 1):
                for i, (px, py) in enumerate([(-90.0, -90.0), (-90.0, 90.0), (90.0, -90.0), (90.0, 90.0)]):
                    added = _expand_prefab_to_piece_entities(
                        catalog,
                        plant_prefab,
                        target_chunk,
                        f"plaza_plant_{i}",
                        [px, py, 0.0],
                        float((i * 90) % 360),
                        piece_index,
                        max_pieces=2,
                        role_budget={"trees_shrubs": 2},
                    )
                    if added:
                        entities.extend(added)
                    else:
                        entities.append(
                            {
                                "prefab": plant_prefab,
                                "name": f"plaza_plant_{target_chunk}_{i}",
                                "pos": [px, py, 0.0],
                                "heading": float((i * 90) % 360),
                            }
                        )
            if at_center_plaza and tx == 0 and ty == 0 and lightset_prefab:
                entities.append(
                    {
                        "prefab": lightset_prefab,
                        "name": "city_characters_lightset",
                        "pos": [0.0, 0.0, 0.0],
                        "heading": 0.0,
                    }
                )

            chunks[target_chunk] = {
                "layers": [{"id": lid, "hidden": hidden} for lid, hidden in DEFAULT_LAYERS],
                "entities": entities,
            }

    blueprint = {
        "name": name,
        "sectorId": sector_id,
        "skybox": DEFAULT_SKYBOX,
        "chunks": chunks,
    }
    out_blueprint.parent.mkdir(parents=True, exist_ok=True)
    out_blueprint.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
    print(f"Wrote metropolis blueprint: {out_blueprint}")
    print(f"Chunks: {len(chunks)} | Total entities: {sum(len(c['entities']) for c in chunks.values())}")


def _first_prefab_matching(prefabs: Dict[str, Dict], *tokens: str) -> Optional[str]:
    lowered = [t.lower() for t in tokens]
    for prefab_id in sorted(prefabs.keys()):
        candidate = prefab_id.lower()
        if all(token in candidate for token in lowered):
            return prefab_id
    return None


def _coerce_chunk_code(chunk_code: str) -> str:
    value = chunk_code.strip().lower()
    if value.startswith("b"):
        value = value[1:]
    if len(value) != 8:
        raise ValueError("chunk code must be 8 hex chars, e.g. 80008000")
    int(value, 16)
    return value


def _decode_chunk_coords(chunk_code: str) -> Tuple[int, int]:
    code = _coerce_chunk_code(chunk_code)
    x = int(code[:4], 16) - 0x8000
    y = int(code[4:], 16) - 0x8000
    return x, y


def _encode_chunk_coords(x: int, y: int) -> str:
    if not (-0x8000 <= x <= 0x7FFF and -0x8000 <= y <= 0x7FFF):
        raise ValueError("chunk coord out of encodable range")
    return f"{(x + 0x8000):04x}{(y + 0x8000):04x}"


def _default_chunk() -> Dict:
    return {
        "layers": [{"id": lid, "hidden": hidden} for lid, hidden in DEFAULT_LAYERS],
        "entities": [],
    }


def _snap(value: float, step: float) -> float:
    if step <= 0:
        return value
    return round(value / step) * step


def make_starter_blueprint(out_file: Path, sector_id: int, name: str, catalog_path: Path, grid: float = 10.0) -> None:
    prefabs = _load_catalog(catalog_path)
    if not prefabs:
        raise SystemExit(f"Catalog has no prefabs: {catalog_path}")

    picks = {
        "main": _first_prefab_matching(prefabs, "static_noblend"),
        "alpha": _first_prefab_matching(prefabs, "static_alpha"),
        "plant": _first_prefab_matching(prefabs, "static_plant"),
        "mask": _first_prefab_matching(prefabs, "static_mask"),
        "shadow": _first_prefab_matching(prefabs, "static_shadow"),
    }
    if not picks["main"]:
        # Absolute fallback to first available prefab.
        picks["main"] = sorted(prefabs.keys())[0]

    chunks: Dict[str, Dict] = {}
    # 3x3 chunk layout around center (hex world coords around 0x8000,0x8000)
    chunk_codes = [
        "7fff7fff", "80007fff", "80017fff",
        "7fff8000", "80008000", "80018000",
        "7fff8001", "80008001", "80018001",
    ]

    for chunk_code in chunk_codes:
        chunks[chunk_code] = _default_chunk()

        # Main block in every chunk for fast world composition.
        chunks[chunk_code]["entities"].append(
            {
                "prefab": picks["main"],
                "name": f"main_{chunk_code}",
                "pos": [0.0, 0.0, 0.0],
                "heading": 0.0,
            }
        )

    # Enrich center chunk with additional layers/details.
    center = chunks["80008000"]["entities"]
    ring = [
        (grid, 0.0), (0.0, grid), (-grid, 0.0), (0.0, -grid),
        (grid, grid), (-grid, grid), (grid, -grid), (-grid, -grid),
    ]
    decorative_prefabs = [picks["alpha"], picks["plant"], picks["mask"], picks["shadow"]]
    decorative_prefabs = [p for p in decorative_prefabs if p]
    if not decorative_prefabs:
        decorative_prefabs = [picks["main"]]

    for idx, (x, y) in enumerate(ring):
        prefab_id = decorative_prefabs[idx % len(decorative_prefabs)]
        center.append(
            {
                "prefab": prefab_id,
                "name": f"decor_{idx+1}",
                "pos": [x, y, 0.0],
                "heading": float((idx * 45) % 360),
            }
        )

    blueprint = {
        "name": name,
        "sectorId": sector_id,
        "skybox": DEFAULT_SKYBOX,
        "chunks": chunks,
    }
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
    print(f"Wrote starter blueprint: {out_file}")
    print(f"Chunks: {len(chunks)} | Total entities: {sum(len(c['entities']) for c in chunks.values())}")


def interactive_editor(blueprint_path: Path, catalog_path: Path, grid: float = 5.0) -> None:
    if grid <= 0:
        raise SystemExit("grid must be > 0")

    prefabs = _load_catalog(catalog_path)
    if not prefabs:
        raise SystemExit(f"Catalog has no prefabs: {catalog_path}")

    if blueprint_path.exists():
        blueprint = json.loads(blueprint_path.read_text(encoding="utf-8"))
    else:
        blueprint = {
            "name": "interactive_level",
            "sectorId": 199950,
            "skybox": DEFAULT_SKYBOX,
            "chunks": {DEFAULT_CHUNK_CODE: _default_chunk()},
        }

    if "chunks" not in blueprint or not blueprint["chunks"]:
        blueprint["chunks"] = {DEFAULT_CHUNK_CODE: _default_chunk()}

    chunk_code = sorted(blueprint["chunks"].keys())[0]

    def ensure_chunk(code: str) -> None:
        if code not in blueprint["chunks"]:
            blueprint["chunks"][code] = _default_chunk()

    def cmd_help() -> None:
        print("Commands:")
        print("  help")
        print("  chunks")
        print("  chunk <8hex>")
        print("  grid <step>")
        print("  search <term>")
        print("  add <prefab_id> <x> <y> [z] [heading] [name]")
        print("  list")
        print("  move <index> <x> <y> [z] [heading]")
        print("  remove <index>")
        print("  propagate <index> [radius]")
        print("  propagate-offset <index> <chunk_size> [radius]")
        print("  save")
        print("  build [catalog_path]")
        print("  quit")

    print("Interactive world editor")
    print(f"Blueprint: {blueprint_path}")
    print(f"Catalog:   {catalog_path}")
    print(f"Grid snap: {grid}")
    print(f"Active chunk: {chunk_code}")
    print("Type 'help' for commands.")

    while True:
        try:
            raw = input("editor> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting editor.")
            break

        if not raw:
            continue
        parts = raw.split()
        cmd = parts[0].lower()

        if cmd == "help":
            cmd_help()
            continue

        if cmd in ("quit", "exit"):
            break

        if cmd == "chunks":
            for code in sorted(blueprint["chunks"].keys()):
                marker = "*" if code == chunk_code else " "
                count = len(blueprint["chunks"][code].get("entities", []))
                print(f"{marker} {code} ({count} entities)")
            continue

        if cmd == "chunk":
            if len(parts) != 2:
                print("usage: chunk <8hex>")
                continue
            try:
                new_code = _coerce_chunk_code(parts[1])
            except Exception as exc:
                print(exc)
                continue
            ensure_chunk(new_code)
            chunk_code = new_code
            print(f"Active chunk: {chunk_code}")
            continue

        if cmd == "grid":
            if len(parts) != 2:
                print("usage: grid <step>")
                continue
            try:
                grid = float(parts[1])
                if grid <= 0:
                    raise ValueError("grid must be > 0")
            except Exception as exc:
                print(exc)
                continue
            print(f"Grid snap: {grid}")
            continue

        if cmd == "search":
            if len(parts) < 2:
                print("usage: search <term>")
                continue
            term = " ".join(parts[1:]).lower()
            matches = [p for p in sorted(prefabs.keys()) if term in p.lower()]
            for match in matches[:20]:
                print(match)
            print(f"{len(matches)} matches")
            continue

        ensure_chunk(chunk_code)
        entities = blueprint["chunks"][chunk_code].setdefault("entities", [])

        if cmd == "add":
            if len(parts) < 4:
                print("usage: add <prefab_id> <x> <y> [z] [heading] [name]")
                continue
            prefab_id = parts[1]
            if prefab_id not in prefabs:
                print("Unknown prefab id. Use 'search <term>' first.")
                continue
            try:
                x = _snap(float(parts[2]), grid)
                y = _snap(float(parts[3]), grid)
                z = _snap(float(parts[4]), grid) if len(parts) > 4 else 0.0
                heading = float(parts[5]) if len(parts) > 5 else 0.0
                name = parts[6] if len(parts) > 6 else f"obj_{len(entities)+1}"
            except Exception as exc:
                print(exc)
                continue
            entities.append({
                "prefab": prefab_id,
                "name": name,
                "pos": [x, y, z],
                "heading": heading,
            })
            print(f"Added index {len(entities)-1}")
            continue

        if cmd == "list":
            for idx, entity in enumerate(entities):
                prefab = entity.get("prefab", "<custom>")
                pos = entity.get("pos", [0, 0, 0])
                heading = entity.get("heading", 0.0)
                name = entity.get("name", f"obj_{idx}")
                print(f"[{idx}] {name} prefab={prefab} pos={pos} h={heading}")
            print(f"Total: {len(entities)}")
            continue

        if cmd == "move":
            if len(parts) < 4:
                print("usage: move <index> <x> <y> [z] [heading]")
                continue
            try:
                idx = int(parts[1])
                entry = entities[idx]
                x = _snap(float(parts[2]), grid)
                y = _snap(float(parts[3]), grid)
                z = _snap(float(parts[4]), grid) if len(parts) > 4 else float(entry.get("pos", [0, 0, 0])[2])
                heading = float(parts[5]) if len(parts) > 5 else float(entry.get("heading", 0.0))
                entry["pos"] = [x, y, z]
                entry["heading"] = heading
            except Exception as exc:
                print(exc)
                continue
            print(f"Moved {idx}")
            continue

        if cmd == "remove":
            if len(parts) != 2:
                print("usage: remove <index>")
                continue
            try:
                idx = int(parts[1])
                removed = entities.pop(idx)
            except Exception as exc:
                print(exc)
                continue
            print(f"Removed: {removed.get('name', idx)}")
            continue

        if cmd == "propagate":
            if len(parts) not in (2, 3):
                print("usage: propagate <index> [radius]")
                continue
            try:
                idx = int(parts[1])
                radius = int(parts[2]) if len(parts) == 3 else 1
                if radius < 1:
                    raise ValueError("radius must be >= 1")
                base = dict(entities[idx])
            except Exception as exc:
                print(exc)
                continue

            try:
                cx, cy = _decode_chunk_coords(chunk_code)
            except Exception as exc:
                print(exc)
                continue

            created = 0
            placed = 0
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if dx == 0 and dy == 0:
                        continue
                    try:
                        neighbor = _encode_chunk_coords(cx + dx, cy + dy)
                    except Exception:
                        continue
                    if neighbor not in blueprint["chunks"]:
                        blueprint["chunks"][neighbor] = _default_chunk()
                        created += 1

                    target_entities = blueprint["chunks"][neighbor].setdefault("entities", [])
                    clone = dict(base)
                    base_name = clone.get("name", f"obj_{idx}")
                    clone["name"] = f"{base_name}_n{dx}_{dy}"
                    target_entities.append(clone)
                    placed += 1

            print(f"Propagated index {idx} to {placed} neighbor chunks ({created} created)")
            continue

        if cmd == "propagate-offset":
            if len(parts) not in (3, 4):
                print("usage: propagate-offset <index> <chunk_size> [radius]")
                continue
            try:
                idx = int(parts[1])
                chunk_size = float(parts[2])
                radius = int(parts[3]) if len(parts) == 4 else 1
                if radius < 1:
                    raise ValueError("radius must be >= 1")
                if chunk_size <= 0:
                    raise ValueError("chunk_size must be > 0")
                base = dict(entities[idx])
                base_pos = base.get("pos", [0.0, 0.0, 0.0])
                bx = float(base_pos[0])
                by = float(base_pos[1])
                bz = float(base_pos[2])
            except Exception as exc:
                print(exc)
                continue

            try:
                cx, cy = _decode_chunk_coords(chunk_code)
            except Exception as exc:
                print(exc)
                continue

            created = 0
            placed = 0
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if dx == 0 and dy == 0:
                        continue
                    try:
                        neighbor = _encode_chunk_coords(cx + dx, cy + dy)
                    except Exception:
                        continue
                    if neighbor not in blueprint["chunks"]:
                        blueprint["chunks"][neighbor] = _default_chunk()
                        created += 1

                    target_entities = blueprint["chunks"][neighbor].setdefault("entities", [])
                    clone = dict(base)
                    base_name = clone.get("name", f"obj_{idx}")
                    clone["name"] = f"{base_name}_o{dx}_{dy}"
                    clone["pos"] = [
                        _snap(bx + dx * chunk_size, grid),
                        _snap(by + dy * chunk_size, grid),
                        _snap(bz, grid),
                    ]
                    target_entities.append(clone)
                    placed += 1

            print(
                f"Offset-propagated index {idx} to {placed} neighbor chunks "
                f"({created} created), chunk_size={chunk_size}"
            )
            continue

        if cmd == "save":
            blueprint_path.parent.mkdir(parents=True, exist_ok=True)
            blueprint_path.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
            print(f"Saved: {blueprint_path}")
            continue

        if cmd == "build":
            chosen_catalog = catalog_path
            if len(parts) > 1:
                chosen_catalog = REPO_ROOT / parts[1]
            blueprint_path.parent.mkdir(parents=True, exist_ok=True)
            blueprint_path.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
            build_level(blueprint_path, chosen_catalog)
            continue

        print("Unknown command. Type 'help'.")


def build_level(blueprint_path: Path, catalog_path: Optional[Path]) -> None:
    ensure_editable_registry()

    blueprint = json.loads(blueprint_path.read_text(encoding="utf-8"))
    prefabs = _load_catalog(catalog_path)

    name = blueprint["name"]
    sector_id = str(blueprint["sectorId"])
    skybox = blueprint.get("skybox", DEFAULT_SKYBOX)
    chunks = blueprint.get("chunks", {})

    if not chunks:
        chunks = {
            DEFAULT_CHUNK_CODE: {
                "layers": [{"id": lid, "hidden": hidden} for lid, hidden in DEFAULT_LAYERS],
                "entities": [],
            }
        }

    scene_file = SCENES_DIR / f"{name}.ini"
    level_dir_rel = f"data/scenes/{name}"
    level_dir = REPO_ROOT / level_dir_rel
    optimized_dir = level_dir / "__optimized__"
    optimized_dir.mkdir(parents=True, exist_ok=True)

    scene_file.write_text(f"Skybox skybox: {skybox}\n", encoding="latin-1")

    for chunk_code, chunk_data in chunks.items():
        layers = chunk_data.get("layers") or [{"id": lid, "hidden": hidden} for lid, hidden in DEFAULT_LAYERS]
        chunk_entities = []

        for i, entry in enumerate(chunk_data.get("entities", [])):
            if "prefab" in entry:
                prefab = prefabs.get(entry["prefab"])
                if not prefab:
                    raise SystemExit(f"Unknown prefab id: {entry['prefab']}")
                p = prefab["entity"]
                base = EntityRecord(
                    cls=p["cls"],
                    layer=p["layer"],
                    name=p["name"],
                    config=p["config"],
                    model_cls=p["modelCls"],
                    model_config=p["modelConfig"],
                    x=float(p["pos"][0]),
                    y=float(p["pos"][1]),
                    z=float(p["pos"][2]),
                    h=float(p["heading"]),
                    data=str(p.get("data", "{}")),
                )
                if "pos" in entry:
                    base.x, base.y, base.z = [float(v) for v in entry["pos"]]
                if "heading" in entry:
                    base.h = float(entry["heading"])
                if "name" in entry:
                    base.name = str(entry["name"])
                chunk_entities.append(base)
                continue

            model_cls = entry.get("modelCls", "StaticModel")
            chunk_entities.append(
                EntityRecord(
                    cls=entry.get("cls", "Entity"),
                    layer=entry.get("layer", "env"),
                    name=entry.get("name", f"entity_{i}"),
                    config=entry.get("config", ""),
                    model_cls=model_cls,
                    model_config=entry["modelConfig"],
                    x=float(entry.get("pos", [0, 0, 0])[0]),
                    y=float(entry.get("pos", [0, 0, 0])[1]),
                    z=float(entry.get("pos", [0, 0, 0])[2]),
                    h=float(entry.get("heading", 0.0)),
                    data=str(entry.get("data", "{}")),
                )
            )

        chunk_file = optimized_dir / f"b{chunk_code}.lvl"
        with chunk_file.open("w", encoding="latin-1") as fh:
            for layer in layers:
                fh.write(f"Layer <{layer['id']}> {layer.get('hidden', 'False')}\n")
            for entity in chunk_entities:
                fh.write(entity.to_line() + "\n")

    scenes_ini = SCENES_DIR / "scenes.ini"
    scenes = _read_config_any(scenes_ini)
    if not scenes.has_section("Sectors"):
        scenes.add_section("Sectors")
    scenes.set("Sectors", sector_id, str([f"data/scenes/{name}.ini", level_dir_rel]))
    _write_ini(scenes, scenes_ini)

    print(f"Built scene file: {scene_file}")
    print(f"Built level dir:  {optimized_dir}")
    print(f"Registered sector {sector_id} in {scenes_ini}")


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="7Million world editor")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="Create editable sectorRegistry/scenes .ini files")

    p_catalog = sub.add_parser("catalog", help="Scan local scenes and build prefab/model catalog JSON")
    p_catalog.add_argument("--out", default="data/scenes/editor/catalog.json")

    p_extract = sub.add_parser("extract-blueprint", help="Export an existing local sector to blueprint JSON")
    p_extract.add_argument("--sector-id", required=True)
    p_extract.add_argument("--out", required=True)

    p_build = sub.add_parser("build", help="Build and register a new native level from blueprint JSON")
    p_build.add_argument("--blueprint", required=True)
    p_build.add_argument("--catalog", default=None)

    p_starter = sub.add_parser(
        "starter-blueprint",
        help="Generate a starter multi-chunk district blueprint from available prefabs",
    )
    p_starter.add_argument("--catalog", default="data/scenes/editor/catalog.json")
    p_starter.add_argument("--out", default="data/scenes/editor/starter_district.json")
    p_starter.add_argument("--sector-id", type=int, default=199990)
    p_starter.add_argument("--name", default="starter_district")
    p_starter.add_argument("--grid", type=float, default=10.0)

    p_interactive = sub.add_parser(
        "interactive",
        help="Interactive keyboard placement editor with grid snapping",
    )
    p_interactive.add_argument("--blueprint", default="data/scenes/editor/interactive_blueprint.json")
    p_interactive.add_argument("--catalog", default="data/scenes/editor/catalog.json")
    p_interactive.add_argument("--grid", type=float, default=5.0)

    p_pieces = sub.add_parser(
        "generate-pieces",
        help="Explode static model bundles into reusable per-piece model configs",
    )
    p_pieces.add_argument("--catalog", default="data/scenes/editor/catalog.json")
    p_pieces.add_argument("--pieces-dir", default="data/scenes/editor/pieces")
    p_pieces.add_argument("--out", default="data/scenes/editor/piece_catalog.json")
    p_pieces.add_argument("--no-deep-subnodes", action="store_true")
    p_pieces.add_argument("--no-deep-geom-shards", action="store_true")
    p_pieces.add_argument("--export-egg-shards", action="store_true")

    p_kitbash = sub.add_parser(
        "kitbash-blueprint",
        help="Generate a large stitched blueprint from exploded pieces",
    )
    p_kitbash.add_argument("--catalog", default="data/scenes/editor/catalog.json")
    p_kitbash.add_argument("--piece-catalog", default="data/scenes/editor/piece_catalog.json")
    p_kitbash.add_argument("--out", default="data/scenes/editor/kitbash_large.json")
    p_kitbash.add_argument("--sector-id", type=int, default=199998)
    p_kitbash.add_argument("--name", default="kitbash_large_v1")
    p_kitbash.add_argument("--radius", type=int, default=6)
    p_kitbash.add_argument("--entities-per-chunk", type=int, default=24)
    p_kitbash.add_argument("--seed", type=int, default=7)
    p_kitbash.add_argument("--build", action="store_true")

    p_metro = sub.add_parser(
        "metropolis-blueprint",
        help="Generate a structured large city blueprint with avenues, blocks, and plaza",
    )
    p_metro.add_argument("--catalog", default="data/scenes/editor/catalog.json")
    p_metro.add_argument("--out", default="data/scenes/editor/metropolis_v1.json")
    p_metro.add_argument("--sector-id", type=int, default=199997)
    p_metro.add_argument("--name", default="metropolis_v1")
    p_metro.add_argument("--size", type=int, default=19)
    p_metro.add_argument("--road-spacing", type=int, default=6)
    p_metro.add_argument("--seed", type=int, default=23)
    p_metro.add_argument("--piece-catalog", default="data/scenes/editor/piece_catalog.json")
    p_metro.add_argument("--build", action="store_true")

    return parser.parse_args(argv)


def main(argv: List[str]) -> int:
    args = parse_args(argv)

    if args.cmd == "init":
        sector_registry_ini, scenes_ini = ensure_editable_registry()
        print(f"Ready: {sector_registry_ini}")
        print(f"Ready: {scenes_ini}")
        return 0

    if args.cmd == "catalog":
        build_catalog(REPO_ROOT / args.out)
        return 0

    if args.cmd == "extract-blueprint":
        extract_blueprint(args.sector_id, REPO_ROOT / args.out)
        return 0

    if args.cmd == "build":
        catalog_path = _resolve_existing_path(args.catalog, "catalog JSON") if args.catalog else None
        blueprint_path = _resolve_blueprint_path(args.blueprint)
        if not blueprint_path.exists():
            raise SystemExit(f"Blueprint not found: {blueprint_path}")
        build_level(blueprint_path, catalog_path)
        return 0

    if args.cmd == "starter-blueprint":
        catalog_path = _resolve_existing_path(args.catalog, "catalog JSON")
        out_path = _resolve_blueprint_path(args.out)
        make_starter_blueprint(
            out_file=out_path,
            sector_id=args.sector_id,
            name=args.name,
            catalog_path=catalog_path,
            grid=args.grid,
        )
        return 0

    if args.cmd == "interactive":
        catalog_path = _resolve_existing_path(args.catalog, "catalog JSON")
        blueprint_path = _resolve_blueprint_path(args.blueprint)
        interactive_editor(
            blueprint_path=blueprint_path,
            catalog_path=catalog_path,
            grid=args.grid,
        )
        return 0

    if args.cmd == "generate-pieces":
        catalog_path = _resolve_existing_path(args.catalog, "catalog JSON")
        pieces_dir = _resolve_blueprint_path(args.pieces_dir)
        out_path = _resolve_blueprint_path(args.out)
        generate_piece_configs(
            catalog_path=catalog_path,
            pieces_dir=pieces_dir,
            piece_catalog_out=out_path,
            deep_subnodes=not args.no_deep_subnodes,
            deep_geom_shards=not args.no_deep_geom_shards,
            export_egg_shards=args.export_egg_shards,
        )
        return 0

    if args.cmd == "kitbash-blueprint":
        catalog_path = _resolve_existing_path(args.catalog, "catalog JSON")
        piece_catalog_path = _resolve_existing_path(args.piece_catalog, "piece catalog JSON")
        out_path = _resolve_blueprint_path(args.out)
        make_kitbash_blueprint(
            catalog_path=catalog_path,
            piece_catalog_path=piece_catalog_path,
            out_blueprint=out_path,
            sector_id=args.sector_id,
            name=args.name,
            radius=args.radius,
            entities_per_chunk=args.entities_per_chunk,
            seed=args.seed,
        )
        if args.build:
            build_level(out_path, catalog_path)
        return 0

    if args.cmd == "metropolis-blueprint":
        catalog_path = _resolve_existing_path(args.catalog, "catalog JSON")
        out_path = _resolve_blueprint_path(args.out)
        piece_catalog_path: Optional[Path] = None
        if args.piece_catalog:
            for candidate in _candidate_paths(args.piece_catalog):
                if candidate.exists():
                    piece_catalog_path = candidate
                    break
        make_metropolis_blueprint(
            catalog_path=catalog_path,
            out_blueprint=out_path,
            sector_id=args.sector_id,
            name=args.name,
            size=args.size,
            road_spacing=args.road_spacing,
            seed=args.seed,
            piece_catalog_path=piece_catalog_path,
        )
        if args.build:
            build_level(out_path, catalog_path)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
