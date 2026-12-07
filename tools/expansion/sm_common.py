"""Shared helpers for the 7Million expansion toolchain.

Everything here is derived from *verified* behaviour of the shipped client
(see ``docs/expansion/00_audit.md``):

* ``Configurable`` reads ``<name>.ini`` (text) first and only falls back to the
  Py2-pickled ``<name>.inc``.  Therefore any ``.ini`` we materialise **must**
  contain the complete canonical content plus our additions
  (``materialize_ini``).
* World chunks are ``b<xxxx><yyyy>.lvl`` (hex of coord+32768), 80 units wide.
  ``WorldManager`` keys worlds by ``basename[1:-4]`` so an extra ``p<code>.lvl``
  sidecar merges into the same chunk without touching canonical files.
* ``StaticModel`` model configs are ``[Model] <stem> = <source>`` and the
  loader resolves ``<stem>.bam.pz`` -> ``.bam`` -> ``.egg``.
* Canonical vertex format is vertex/normal/color/texcoord with lighting baked
  into the vertex colours; textures are tiny tiled ``.txo`` files copied into
  each sector folder.  Texture-name suffixes drive the render state
  (``_bright`` unlit, ``_mask`` binary alpha, ``_plant`` dual alpha,
  ``_shadow`` no depth write).
"""

from __future__ import annotations

import io
import json
import math
import os
import pickle
import shutil
from configparser import RawConfigParser
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
SCENES_DIR = DATA_DIR / "scenes"
CONFIG_DIR = DATA_DIR / "config"
TEXTS_DIR = DATA_DIR / "texts"
EXPANSION_DIR = DATA_DIR / "expansion"
INDOOR_MODELS_DIR = DATA_DIR / "models" / "world" / "indoor"
SCENES_META_DIR = DATA_DIR / "scenes_meta"

SCENES_INC = SCENES_DIR / "scenes.inc"
SCENES_INI = SCENES_DIR / "scenes.ini"
PORTAL_INC = CONFIG_DIR / "portalToSector.inc"
PORTAL_INI = CONFIG_DIR / "portalToSector.ini"
TARGETS_INC = CONFIG_DIR / "targetsForSector.inc"
TARGETS_INI = CONFIG_DIR / "targetsForSector.ini"
PORTAL_SPAWNS_JSON = EXPANSION_DIR / "portal_spawns.json"
WORLD_OBJECTS_JSON = EXPANSION_DIR / "world_objects.json"

MINIGAME_TYPES = {"codecracker": 1, "securityhacker": 2, "lockcracker": 3, "interfacehacker": 4, "electricity": 5}

WORLD_SIZE = 80.0                      # StreamingWorldManager.WORLD_SIZE
DEFAULT_SKYBOX = "data/models/world/outdoor/skyboxes/skybox02.ini"
CANONICAL_SECTORS = ("cc_scene_lawford2", "cc_scene_curam", "cc_scene_stimato")

# Canonical baked-lighting envelope measured over 56k vertices of the three
# shipped sectors (luminance p10 / median / p90).  New geometry is clamped to it.
BAKE_LUM_MIN = 0.09
BAKE_LUM_MAX = 1.0
BAKE_WARM_TINT = (1.0, 0.895, 0.77)     # mean rgb .606/.542/.466 normalised

_PANDA_BASE = None


# --------------------------------------------------------------------------
# coords
# --------------------------------------------------------------------------

def encode_coords(cx: int, cy: int) -> str:
    return "%04x%04x" % ((cx + 32768) & 0xFFFF, (cy + 32768) & 0xFFFF)


def decode_coords(code: str) -> Tuple[int, int]:
    return int(code[:4], 16) - 32768, int(code[4:], 16) - 32768


def chunk_of(x: float, y: float) -> Tuple[int, int]:
    return int(math.floor(x / WORLD_SIZE)), int(math.floor(y / WORLD_SIZE))


# --------------------------------------------------------------------------
# .inc / .ini IO
# --------------------------------------------------------------------------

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


def read_config(path: Path) -> Dict[str, Dict[str, str]]:
    """Read a Py2-pickled ``.inc`` or a text ``.ini`` into ``{section: {k: v}}``."""
    path = Path(path)
    if not path.exists():
        return {}
    raw = path.read_bytes()
    if path.suffix == ".inc":
        try:
            obj = _CompatUnpickler(io.BytesIO(raw), encoding="latin-1").load()
            sections = getattr(obj, "_sections", None)
            if sections is not None:
                return {
                    sect: {k: v for k, v in opts.items() if k != "__name__"}
                    for sect, opts in sections.items() if sect != "DEFAULT"
                }
        except Exception:
            pass
    parser = RawConfigParser()
    parser.optionxform = str
    parser.read_string(raw.decode("latin-1"))
    return {s: dict(parser.items(s)) for s in parser.sections()}


def write_ini(path: Path, sections: Dict[str, Dict[str, str]], header: Optional[str] = None) -> None:
    parser = RawConfigParser()
    parser.optionxform = str
    for sect, opts in sections.items():
        parser.add_section(sect)
        for k, v in opts.items():
            parser.set(sect, k, str(v))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="latin-1") as fh:
        if header:
            for line in header.splitlines():
                fh.write(f"# {line}\n")
        parser.write(fh)


def materialize_ini(inc_path: Path, ini_path: Path) -> Dict[str, Dict[str, str]]:
    """Return the editable ``.ini`` content, creating it as a full copy of the
    canonical ``.inc`` on first use (the client ignores the .inc once an .ini
    exists, so partial files would silently drop canonical entries)."""
    if ini_path.exists():
        return read_config(ini_path)
    sections = read_config(inc_path)
    write_ini(ini_path, sections,
              header=f"Materialised from {inc_path.name} by tools/expansion; "
                     "canonical entries preserved verbatim, additions appended.")
    return sections


def register_sector(sector_id: int, sector_name: str, skybox: str = DEFAULT_SKYBOX) -> None:
    sections = materialize_ini(SCENES_INC, SCENES_INI)
    sectors = sections.setdefault("Sectors", {})
    sectors[str(sector_id)] = f"['data/scenes/{sector_name}.ini', 'data/scenes/{sector_name}']"
    write_ini(SCENES_INI, sections)
    scene_ini = SCENES_DIR / f"{sector_name}.ini"
    if not scene_ini.exists():
        scene_ini.write_text(f"Skybox skybox: {skybox}\n", encoding="latin-1")


def register_portal(portal_oid: int, dest_sector: int) -> None:
    sections = materialize_ini(PORTAL_INC, PORTAL_INI)
    sections.setdefault("PortalToDestinationSector", {})[str(portal_oid)] = str(dest_sector)
    write_ini(PORTAL_INI, sections)


def register_target(outer_sector: int, target_sector: int, name_text_id: int) -> None:
    """Append ``target_sector`` to ``targetsForSector`` (minimap target list)."""
    sections = materialize_ini(TARGETS_INC, TARGETS_INI)
    outer = sections.setdefault("OuterSectorToTargets", {})
    cur = eval(outer.get(str(outer_sector), "[]"), {}, {})
    if not any(int(t[0]) == int(target_sector) for t in cur):
        cur.append([int(target_sector), int(name_text_id)])
    outer[str(outer_sector)] = repr(cur)
    sections.setdefault("SectorToOuterSector", {})[str(target_sector)] = str(outer_sector)
    write_ini(TARGETS_INI, sections)


def load_portal_spawns() -> Dict[str, dict]:
    if PORTAL_SPAWNS_JSON.exists():
        return json.loads(PORTAL_SPAWNS_JSON.read_text("utf-8"))
    return {}


def register_portal_spawn(portal_oid: int, dest_sector: int, pos: Sequence[float], heading: float,
                          note: str = "") -> None:
    """Server-side spawn table consumed by ``server/game_server._on_portal``."""
    spawns = load_portal_spawns()
    spawns[str(int(portal_oid))] = {
        "dest_sector": int(dest_sector),
        "pos": [round(float(v), 3) for v in pos],
        "h": round(float(heading), 2),
        "note": note,
    }
    PORTAL_SPAWNS_JSON.parent.mkdir(parents=True, exist_ok=True)
    PORTAL_SPAWNS_JSON.write_text(json.dumps(dict(sorted(spawns.items())), indent=2) + "\n", "utf-8")


def register_world_object(oid: int, sector_id: int, kind: str, name: str, **extra) -> None:
    """Server-side registry of interactive objects (server/objectives.py)."""
    objs = json.loads(WORLD_OBJECTS_JSON.read_text("utf-8")) if WORLD_OBJECTS_JSON.exists() else {}
    rec = {"sector_id": int(sector_id), "kind": kind, "name": name}
    rec.update({k: v for k, v in extra.items() if v is not None})
    objs[str(int(oid))] = rec
    WORLD_OBJECTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    WORLD_OBJECTS_JSON.write_text(json.dumps(dict(sorted(objs.items())), indent=2) + "\n", "utf-8")


def all_sector_ids() -> Dict[int, str]:
    sections = read_config(SCENES_INI) if SCENES_INI.exists() else read_config(SCENES_INC)
    out = {}
    for k, v in sections.get("Sectors", {}).items():
        try:
            out[int(k)] = Path(eval(v, {}, {})[0]).stem
        except Exception:
            continue
    return out


# --------------------------------------------------------------------------
# text catalog (append-only)
# --------------------------------------------------------------------------

def append_text_rows(topic: str, rows: Iterable[Tuple[str, str, str]], lang: str = "eng") -> int:
    """Append ``id;key;text`` rows to ``data/texts/<lang>_<topic>.csv`` unless the
    id/key already exists.  Returns number of rows added."""
    path = TEXTS_DIR / f"{lang}_{topic}.csv"
    existing = path.read_text("utf-8") if path.exists() else ""
    have_ids = set()
    have_keys = set()
    for line in existing.splitlines():
        parts = line.split(";", 2)
        if len(parts) == 3:
            if parts[0]:
                have_ids.add(parts[0])
            if parts[1]:
                have_keys.add(parts[1])
    added = []
    for tid, key, text in rows:
        # numeric rows are unique by id (several ids may share a key, e.g. the
        # enter/leave pair of a door); key-only rows are unique by key.
        if (tid and tid in have_ids) or (not tid and key and key in have_keys):
            continue
        txt = text.replace('"', "'")
        added.append(f'{tid};{key};"{txt}"' if (";" in txt or "\n" in txt) else f"{tid};{key};{txt}")
    if added:
        with path.open("a", encoding="utf-8") as fh:
            if existing and not existing.endswith("\n"):
                fh.write("\n")
            fh.write("\n".join(added) + "\n")
    return len(added)


# --------------------------------------------------------------------------
# canonical texture index
# --------------------------------------------------------------------------

DERIVED_TEX_DIR = DATA_DIR / "textures" / "world" / "derived"


def txo_index() -> Dict[str, Path]:
    """``{texture_name: path}`` over every .txo shipped in the canonical sectors
    plus the derived variants written by ``texture_variants.py``."""
    idx: Dict[str, Path] = {}
    for sector in CANONICAL_SECTORS:
        for p in sorted((SCENES_DIR / sector / "__optimized__").glob("*.txo")):
            idx.setdefault(p.stem, p)
    if DERIVED_TEX_DIR.is_dir():
        for p in sorted(DERIVED_TEX_DIR.glob("*.txo")):
            idx.setdefault(p.stem, p)
    return idx


def copy_txo(names: Iterable[str], dst_dir: Path) -> List[str]:
    idx = txo_index()
    missing = []
    dst_dir.mkdir(parents=True, exist_ok=True)
    for n in sorted(set(names)):
        src = idx.get(n)
        if src is None:
            missing.append(n)
            continue
        dst = dst_dir / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
    return missing


# --------------------------------------------------------------------------
# geometry primitives
# --------------------------------------------------------------------------

Vec = Tuple[float, float, float]


def v_add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_scale(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_len(a: Vec) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def v_norm(a: Vec) -> Vec:
    l = v_len(a) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


def v_cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def v_dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def rot_h(p: Vec, h_deg: float) -> Vec:
    """Panda heading: positive H rotates counter-clockwise seen from +Z."""
    r = math.radians(h_deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


@dataclass
class Quad:
    """One textured polygon (historically always a quad; 3..N vertices are
    allowed, convex, counter-clockwise seen from the front).

    ``vnormals`` (optional) gives one normal per vertex for smooth shading
    (cylinders, lathes); when absent the face normal is used everywhere
    (flat shading, the canonical look for boxy architecture)."""
    pts: List[Vec]
    uvs: List[Tuple[float, float]]
    tex: str
    normal: Optional[Vec] = None
    shade: float = 1.0          # multiplier applied on top of baked lighting
    group: str = "geom"
    vnormals: Optional[List[Vec]] = None

    def __post_init__(self):
        if self.normal is None:
            # Newell's method: robust for any planar polygon (and for
            # quads whose first three points happen to be collinear).
            nx = ny = nz = 0.0
            n = len(self.pts)
            for i in range(n):
                a, b = self.pts[i], self.pts[(i + 1) % n]
                nx += (a[1] - b[1]) * (a[2] + b[2])
                ny += (a[2] - b[2]) * (a[0] + b[0])
                nz += (a[0] - b[0]) * (a[1] + b[1])
            self.normal = v_norm((nx, ny, nz)) if (nx or ny or nz) else (0.0, 0.0, 1.0)

    def normal_at(self, i: int) -> Vec:
        return self.vnormals[i] if self.vnormals else self.normal

    def tri_count(self) -> int:
        return max(0, len(self.pts) - 2)

    def transformed(self, pos: Vec, h: float) -> "Quad":
        return Quad([v_add(rot_h(p, h), pos) for p in self.pts], list(self.uvs), self.tex,
                    rot_h(self.normal, h), self.shade, self.group,
                    [rot_h(n, h) for n in self.vnormals] if self.vnormals else None)

    def subdivide(self, max_size: float) -> List["Quad"]:
        """Split into a grid so baked vertex lighting has enough samples.
        Only 4-vertex polygons are split; triangles / n-gons pass through
        (they come from small detailed props)."""
        if len(self.pts) != 4:
            return [self]
        a, b, c, d = self.pts
        ua, ub, uc, ud = self.uvs
        nu = max(1, int(math.ceil(v_len(v_sub(b, a)) / max_size)))
        nv = max(1, int(math.ceil(v_len(v_sub(d, a)) / max_size)))
        if nu == 1 and nv == 1:
            return [self]
        out = []
        vn = self.vnormals

        def lerp3(p, q, t):
            return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] + (q[2] - p[2]) * t)

        def lerp2(p, q, t):
            return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)

        for i in range(nu):
            for j in range(nv):
                s0, s1 = i / nu, (i + 1) / nu
                t0, t1 = j / nv, (j + 1) / nv

                def P(s, t):
                    return lerp3(lerp3(a, b, s), lerp3(d, c, s), t)

                def U(s, t):
                    return lerp2(lerp2(ua, ub, s), lerp2(ud, uc, s), t)

                def N(s, t):
                    return v_norm(lerp3(lerp3(vn[0], vn[1], s), lerp3(vn[3], vn[2], s), t))

                out.append(Quad([P(s0, t0), P(s1, t0), P(s1, t1), P(s0, t1)],
                                [U(s0, t0), U(s1, t0), U(s1, t1), U(s0, t1)],
                                self.tex, self.normal, self.shade, self.group,
                                [N(s0, t0), N(s1, t0), N(s1, t1), N(s0, t1)] if vn else None))
        return out


@dataclass
class CollisionPoly:
    pts: List[Vec]

    def transformed(self, pos: Vec, h: float) -> "CollisionPoly":
        return CollisionPoly([v_add(rot_h(p, h), pos) for p in self.pts])


def quad_wall(p0: Vec, p1: Vec, z0: float, z1: float, tex: str, tile: float, shade: float = 1.0,
              u_offset: float = 0.0, group: str = "geom") -> Quad:
    """Vertical quad from ``p0`` to ``p1`` (xy), facing left of travel direction
    (i.e. the front normal is ``(dy, -dx)`` rotated: build walls walking
    counter-clockwise around a room so fronts face inward)."""
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    a = (p0[0], p0[1], z0)
    b = (p1[0], p1[1], z0)
    c = (p1[0], p1[1], z1)
    d = (p0[0], p0[1], z1)
    u0 = u_offset / tile
    u1 = (u_offset + length) / tile
    return Quad([a, b, c, d], [(u0, z0 / tile), (u1, z0 / tile), (u1, z1 / tile), (u0, z1 / tile)],
                tex, shade=shade, group=group)


def quad_floor(x0: float, y0: float, x1: float, y1: float, z: float, tex: str, tile: float,
               up: bool = True, shade: float = 1.0, group: str = "geom") -> Quad:
    pts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    uvs = [(x0 / tile, y0 / tile), (x1 / tile, y0 / tile), (x1 / tile, y1 / tile), (x0 / tile, y1 / tile)]
    if not up:  # ceiling: reverse winding so it faces down
        pts = [pts[0], pts[3], pts[2], pts[1]]
        uvs = [uvs[0], uvs[3], uvs[2], uvs[1]]
    return Quad(pts, uvs, tex, shade=shade, group=group)


def box(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, tex: str, tile: float,
        top_tex: Optional[str] = None, faces: str = "nsewtb", shade: float = 1.0,
        group: str = "geom") -> List[Quad]:
    """Axis-aligned textured box. ``faces`` selects which sides to emit."""
    out: List[Quad] = []
    tt = top_tex or tex
    if "s" in faces:  # -Y face, normal -Y
        out.append(Quad([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
                        [(x0 / tile, z0 / tile), (x1 / tile, z0 / tile), (x1 / tile, z1 / tile), (x0 / tile, z1 / tile)], tex, shade=shade, group=group))
    if "n" in faces:  # +Y
        out.append(Quad([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
                        [(x1 / tile, z0 / tile), (x0 / tile, z0 / tile), (x0 / tile, z1 / tile), (x1 / tile, z1 / tile)], tex, shade=shade, group=group))
    if "w" in faces:  # -X
        out.append(Quad([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
                        [(y1 / tile, z0 / tile), (y0 / tile, z0 / tile), (y0 / tile, z1 / tile), (y1 / tile, z1 / tile)], tex, shade=shade, group=group))
    if "e" in faces:  # +X
        out.append(Quad([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
                        [(y0 / tile, z0 / tile), (y1 / tile, z0 / tile), (y1 / tile, z1 / tile), (y0 / tile, z1 / tile)], tex, shade=shade, group=group))
    if "t" in faces:
        out.append(quad_floor(x0, y0, x1, y1, z1, tt, tile, True, shade, group))
    if "b" in faces:
        out.append(quad_floor(x0, y0, x1, y1, z0, tt, tile, False, shade, group))
    return out


def box_collision(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> List[CollisionPoly]:
    """Four outward-facing side polygons (canonical collision is walls only —
    the client has no ground collision, everything walks on z=0)."""
    return [
        CollisionPoly([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
        CollisionPoly([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)]),
        CollisionPoly([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)]),
        CollisionPoly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
    ]


# --------------------------------------------------------------------------
# lighting bake (canonical look = per-vertex colours, no realtime lights on
# static geometry)
# --------------------------------------------------------------------------

@dataclass
class PointLight:
    pos: Vec
    color: Tuple[float, float, float] = (1.0, 0.9, 0.72)
    intensity: float = 1.0
    radius: float = 14.0


@dataclass
class BakeEnv:
    ambient: Tuple[float, float, float] = (0.30, 0.26, 0.22)
    lights: List[PointLight] = field(default_factory=list)
    sky: Tuple[float, float, float] = (0.0, 0.0, 0.0)   # extra term for up-facing normals


def bake_vertex(p: Vec, n: Vec, env: BakeEnv) -> Tuple[float, float, float]:
    r, g, b = env.ambient
    if n[2] > 0:
        r += env.sky[0] * n[2]; g += env.sky[1] * n[2]; b += env.sky[2] * n[2]
    for L in env.lights:
        d = v_sub(L.pos, p)
        dist = v_len(d)
        if dist >= L.radius or dist < 1e-4:
            continue
        ndl = v_dot(n, v_scale(d, 1.0 / dist))
        # walls lit from lamps above: allow a little wrap so faces parallel to the
        # light direction don't go black (canonical shading is very soft).
        ndl = max(0.0, ndl * 0.75 + 0.25)
        att = (1.0 - dist / L.radius) ** 1.5
        k = L.intensity * ndl * att
        r += L.color[0] * k; g += L.color[1] * k; b += L.color[2] * k
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if lum > BAKE_LUM_MAX:
        s = BAKE_LUM_MAX / lum
        r, g, b = r * s, g * s, b * s
    if lum < BAKE_LUM_MIN and lum > 0:
        s = BAKE_LUM_MIN / lum
        r, g, b = r * s, g * s, b * s
    return (min(1.0, r), min(1.0, g), min(1.0, b))


# --------------------------------------------------------------------------
# egg writer
# --------------------------------------------------------------------------

def tex_alpha_mode(name: str) -> Optional[str]:
    if name.endswith("_mask"):
        return "binary"
    if name.endswith("_plant"):
        return "dual"
    if name.endswith("_shadow"):
        return "blend"
    return None


class EggWriter:
    """Minimal .egg emitter producing the canonical vertex layout."""

    def __init__(self, coordsys: str = "Z-Up"):
        self.coordsys = coordsys
        self.textures: Dict[str, str] = {}      # name -> relative file
        self.quads: List[Tuple[Quad, List[Tuple[float, float, float]]]] = []
        self.collision: List[CollisionPoly] = []
        self.collision_group_name = "collision"

    def add_quad(self, q: Quad, colors: List[Tuple[float, float, float]], tex_file: Optional[str] = None):
        self.textures.setdefault(q.tex, tex_file or f"{q.tex}.txo")
        self.quads.append((q, colors))

    def add_collision(self, poly: CollisionPoly):
        self.collision.append(poly)

    def tri_count(self) -> int:
        return sum(q.tri_count() for q, _ in self.quads)

    def write(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        out: List[str] = [f"<CoordinateSystem> {{ {self.coordsys} }}", ""]
        for name, fn in sorted(self.textures.items()):
            out.append(f"<Texture> {name} {{")
            out.append(f'  "{fn}"')
            out.append("  <Scalar> wrap { repeat }")
            out.append("  <Scalar> minfilter { linear_mipmap_linear }")
            out.append("  <Scalar> magfilter { linear }")
            am = tex_alpha_mode(name)
            if am:
                out.append(f"  <Scalar> alpha {{ {am} }}")
            out.append("}")
        out.append("")
        # one vertex pool + one polygon group per texture keeps the geom count
        # close to the canonical "one geom per material" shards.
        by_tex: Dict[str, List[Tuple[Quad, List[Tuple[float, float, float]]]]] = {}
        for q, cols in self.quads:
            by_tex.setdefault(q.tex, []).append((q, cols))
        for tex, items in sorted(by_tex.items()):
            grp = f"geom_{tex}"
            out.append(f"<Group> {grp} {{")
            out.append(f"  <VertexPool> vp_{tex} {{")
            vi = 0
            polys = []
            for q, cols in items:
                idxs = []
                for k, (p, uv, c) in enumerate(zip(q.pts, q.uvs, cols)):
                    n = q.normal_at(k)
                    out.append(
                        f"    <Vertex> {vi} {{ {p[0]:.4f} {p[1]:.4f} {p[2]:.4f} "
                        f"<UV> {{ {uv[0]:.4f} {uv[1]:.4f} }} "
                        f"<Normal> {{ {n[0]:.4f} {n[1]:.4f} {n[2]:.4f} }} "
                        f"<RGBA> {{ {c[0]:.3f} {c[1]:.3f} {c[2]:.3f} 1 }} }}")
                    idxs.append(vi)
                    vi += 1
                polys.append(idxs)
            out.append("  }")
            for idxs in polys:
                out.append(f"  <Polygon> {{ <TRef> {{ {tex} }} <VertexRef> {{ {' '.join(map(str, idxs))} <Ref> {{ vp_{tex} }} }} }}")
            out.append("}")
        if self.collision:
            out.append(f"<Group> {self.collision_group_name} {{")
            out.append("  <Collide> { Polyset descend }")
            out.append("  <VertexPool> vp_collision {")
            vi = 0
            polys = []
            for cp in self.collision:
                idxs = []
                for p in cp.pts:
                    out.append(f"    <Vertex> {vi} {{ {p[0]:.4f} {p[1]:.4f} {p[2]:.4f} }}")
                    idxs.append(vi)
                    vi += 1
                polys.append(idxs)
            out.append("  }")
            for idxs in polys:
                out.append(f"  <Polygon> {{ <VertexRef> {{ {' '.join(map(str, idxs))} <Ref> {{ vp_collision }} }} }}")
            out.append("}")
        path.write_text("\n".join(out) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# Panda3D baking
# --------------------------------------------------------------------------

def init_panda():
    global _PANDA_BASE
    if _PANDA_BASE is None:
        from panda3d.core import loadPrcFileData
        loadPrcFileData("", "window-type none\naudio-library-name null\n"
                            "notify-level-pnmimage error\nnotify-level-egg2pg error\n"
                            f"model-path {REPO_ROOT.as_posix()}")
        from direct.showbase.ShowBase import ShowBase
        _PANDA_BASE = ShowBase(windowType="none")
    return _PANDA_BASE


def egg_to_bam(egg_path: Path, bam_path: Optional[Path] = None) -> Path:
    """Bake ``.egg`` -> ``.bam`` in-process (no external egg2bam binary needed).
    The egg stays next to it as the editable source."""
    base = init_panda()
    from panda3d.core import Filename, ModelPool
    egg_path = Path(egg_path)
    bam_path = Path(bam_path) if bam_path else egg_path.with_suffix(".bam")
    fn = Filename.fromOsSpecific(str(egg_path))
    ModelPool.releaseModel(fn)
    np = base.loader.loadModel(fn, noCache=True)
    if np is None or np.isEmpty():
        raise RuntimeError(f"failed to load {egg_path}")
    np.writeBamFile(Filename.fromOsSpecific(str(bam_path)))
    np.removeNode()
    return bam_path


def model_stats(model_path: Path) -> Dict[str, int]:
    base = init_panda()
    from panda3d.core import Filename
    np = base.loader.loadModel(Filename.fromOsSpecific(str(model_path)), noCache=True)
    tris = verts = geoms = 0
    for gn in np.findAllMatches("**/+GeomNode"):
        node = gn.node()
        for i in range(node.getNumGeoms()):
            g = node.getGeom(i)
            geoms += 1
            verts += g.getVertexData().getNumRows()
            for p in range(g.getNumPrimitives()):
                tris += g.getPrimitive(p).decompose().getNumFaces()
    solids = sum(c.node().getNumSolids() for c in np.findAllMatches("**/+CollisionNode"))
    np.removeNode()
    return {"geoms": geoms, "verts": verts, "tris": tris, "collision_solids": solids}


# --------------------------------------------------------------------------
# level (.lvl) / model config emitters
# --------------------------------------------------------------------------

LAYER_HEADER = ["Layer <env> False", "Layer <env_t> False", "Layer <collision> False", "Layer <wos> False"]


def serialize_data(data: dict) -> str:
    """Serialise an entity data dict in the client's ``pcast`` grammar."""
    def ser(v):
        if isinstance(v, bool):
            return "True" if v else "False"
        if isinstance(v, (int, float)):
            return repr(v)
        if isinstance(v, str):
            return repr(v)
        if isinstance(v, (list, tuple)) and len(v) in (2, 3, 4) and all(isinstance(x, (int, float)) for x in v):
            return "Vec(" + ", ".join(repr(float(x)) if isinstance(x, float) else repr(x) for x in v) + ")"
        if isinstance(v, (list, tuple)):
            return "[" + ", ".join(ser(x) for x in v) + "]"
        if isinstance(v, dict):
            return "{" + ", ".join(f"{ser(k)}: {ser(x)}" for k, x in v.items()) + "}"
        raise TypeError(type(v))
    return ser(data)


def entity_line(cls: str, layer: str, name: str, cfg: str, model_cls: str, model_cfg: str,
                x: float, y: float, z: float, h: float, data: Optional[dict] = None) -> str:
    return (f"{cls} <{layer}> '{name}' '{cfg}' {model_cls} '{model_cfg}' "
            f"{x:.6f} {y:.6f} {z:.6f} {h:.6f} {serialize_data(data or {})}")


def static_entity(layer: str, name: str, model_cfg: str) -> str:
    return entity_line("Entity", layer, name, "", "StaticModel", model_cfg, 0, 0, 0, 0, {})


def write_model_ini(path: Path, stems: Sequence[str], source_label: str, derivation: Optional[Dict[str, str]] = None) -> None:
    """Canonical StaticModel config: ``[Model] <stem> = <authoring source>``.

    The value is parsed by ``ExportProperty`` as ``<file> [opt(val) ...]`` so it
    must be a single token; free-text provenance goes into ``[Derivation]``,
    which ``Configurable`` routes to the no-op ``loadData``."""
    src = source_label.split()[0]
    sections = {
        "Model": {s: src for s in stems},
        "Configuration": {"skipExport": "True", "optimizeGeometries": "False"},
    }
    if derivation:
        sections["Derivation"] = {k: str(v).replace("\n", " ") for k, v in derivation.items()}
    write_ini(path, sections)


def lightset_line(name: str, ambient: Sequence[float], dirs: Sequence[Tuple[Sequence[float], Sequence[float]]]) -> str:
    data = {"ambientColor": [round(float(c), 6) for c in ambient] + [1]}
    for i, (color, hpr) in enumerate(dirs, start=1):
        data[f"directionalColor{i}"] = [round(float(c), 6) for c in color] + [1]
        data[f"directionalHpr{i}"] = [round(float(c), 6) for c in hpr]
    return entity_line("LightSet", "env", name, "", "None", "", 0, 0, 0, 0, data)


def write_lvl(path: Path, lines: Sequence[str]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(list(LAYER_HEADER) + list(lines)) + "\n", encoding="latin-1")


def rel(path: Path) -> str:
    return Path(path).resolve().relative_to(REPO_ROOT).as_posix()
