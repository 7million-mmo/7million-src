#!/usr/bin/env python3
"""Write the modular interior kit as standalone, engine-loadable models.

Output (per kit family, e.g. ``kit_lawford_motel``)::

    data/models/world/indoor/<kit>/<piece>.egg     editable source (canonical vertex layout)
    data/models/world/indoor/<kit>/<piece>.bam     baked binary (what the loader picks first)
    data/models/world/indoor/<kit>/<piece>.ini     StaticModel config ([Model] stem = derivation)
    data/models/world/indoor/<kit>/*.txo           copies of the canonical textures used
    data/expansion/kits/<kit>.json                 manifest: dims, tris, materials, derivation

Usage::

    python3 tools/expansion/kit_builder.py            # all families
    python3 tools/expansion/kit_builder.py --kit kit_lawford_motel --list
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kits  # noqa: E402
from sm_common import (BakeEnv, EggWriter, INDOOR_MODELS_DIR, EXPANSION_DIR, PointLight, bake_vertex,  # noqa: E402
                       copy_txo, egg_to_bam, model_stats, rel, write_model_ini)

# Neutral "showroom" bake for standalone pieces: warm ambient + one lamp above
# and in front.  Sector builds re-bake pieces in situ with the room lights.
SHOWROOM = BakeEnv(ambient=(0.42, 0.37, 0.31), lights=[PointLight((0.0, -4.0, 7.0), intensity=0.9, radius=18.0)])


def write_piece(kit: str, name: str, out_dir: Path) -> dict:
    p = kits.make(name)
    w = EggWriter()
    for q in p.quads:
        cols = [bake_vertex(pt, q.normal_at(i), SHOWROOM) for i, pt in enumerate(q.pts)]
        if q.shade != 1.0:
            cols = [tuple(min(1.0, c * q.shade) for c in col) for col in cols]
        w.add_quad(q, cols)
    for cp in p.collision:
        w.add_collision(cp)
    if p.portal_collision is not None:
        w.add_collision(p.portal_collision)
    egg = out_dir / f"{name}.egg"
    w.write(egg)
    bam = egg_to_bam(egg)
    stem = rel(egg.with_suffix(""))
    write_model_ini(out_dir / f"{name}.ini", [stem], "tools/expansion/kits.py",
                    derivation={"generator": f"kits.{name}", "derived_from": "; ".join(p.derived_from),
                                "tags": ",".join(p.tags)})
    st = model_stats(bam)
    return {
        "name": name, "model": stem, "size": [round(v, 3) for v in p.size], "tags": p.tags,
        "materials": p.materials(), "derived_from": p.derived_from,
        "portal_capable": p.portal_collision is not None, **st,
    }


def build_kit(kit: str, only: list[str] | None = None) -> Path:
    fam = kits.KIT_FAMILIES[kit]
    out_dir = INDOOR_MODELS_DIR.parent / kits.model_subdir(kit) / kit
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"kit": kit, "description": fam["description"], "default_room_style": fam["default_room_style"],
                "materials": {k: {"texture": m.tex, "tile": m.tile, "source": m.source_sector, "note": m.note}
                              for k, m in kits.MATERIALS.items()},
                "pieces": []}
    names = [n for n in fam["pieces"] if not only or n in only]
    # textures must be next to the .egg *before* baking so the .bam keeps a
    # resolvable texture reference (mirrors the per-sector .txo copies).
    used_tex: set[str] = set()
    for name in names:
        used_tex.update(kits.make(name).materials())
    missing = copy_txo(used_tex, out_dir)
    if missing:
        print("  WARN textures not found in canonical sectors:", missing, file=sys.stderr)
    for name in names:
        rec = write_piece(kit, name, out_dir)
        manifest["pieces"].append(rec)
        print(f"  {name:28s} tris={rec['tris']:4d} geoms={rec['geoms']:2d} coll={rec['collision_solids']:2d}  {rec['size']}")
    manifest["textures_copied"] = sorted(used_tex)
    mpath = EXPANSION_DIR / "kits" / f"{kit}.json"
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")
    print(f"wrote {rel(mpath)} ({len(manifest['pieces'])} pieces -> {rel(out_dir)})")
    return mpath


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kit", default=None, help="kit family (default: all)")
    ap.add_argument("--piece", action="append", help="only build these pieces")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    fams = [a.kit] if a.kit else list(kits.KIT_FAMILIES)
    if a.list:
        for k in fams:
            print(k)
            for p in kits.KIT_FAMILIES[k]["pieces"]:
                print("   ", p)
        return 0
    for k in fams:
        print(f"== {k}")
        build_kit(k, a.piece)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
