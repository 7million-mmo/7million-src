#!/usr/bin/env python3
"""One-shot rebuild of every expansion artefact, in dependency order:

1. derived textures      (texture_variants.py)
2. modular kits          (kit_builder.py)           needs 1
3. districts             (world_expander district)  needs 2 (portal/dressing models)
4. interiors             (interior_builder.py)      needs 2 + 3 (exterior door sidecars)
5. validation            (validate.py)

Usage::

    python3 tools/expansion/build_all.py            # everything
    python3 tools/expansion/build_all.py --skip textures,kits
"""

from __future__ import annotations

import argparse
import glob
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sm_common  # noqa: E402

PY = sys.executable


def run(*args: str) -> None:
    print("$", " ".join(args))
    r = subprocess.run([PY, *args], cwd=sm_common.REPO_ROOT)
    if r.returncode:
        raise SystemExit(f"step failed: {' '.join(args)}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip", default="", help="comma list of: textures,kits,districts,interiors,validate")
    a = ap.parse_args(argv)
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    if "textures" not in skip:
        run(str(HERE / "texture_variants.py"))
    if "kits" not in skip:
        run(str(HERE / "kit_builder.py"))
    if "districts" not in skip:
        for plan in sorted(glob.glob(str(sm_common.EXPANSION_DIR / "districts" / "*.json"))):
            if Path(plan).name.startswith("_") or plan.endswith(".build.json"):
                continue
            run(str(HERE / "world_expander.py"), "district", plan)
    if "interiors" not in skip:
        # interiors whose outer sector is a district must come after districts
        plans = [p for p in sorted(glob.glob(str(sm_common.EXPANSION_DIR / "interiors" / "*.json"))) if not p.endswith(".build.json")]
        plans.sort(key=lambda p: json.loads(Path(p).read_text("utf-8"))["outer"]["scene_name"].startswith("hub_"))
        for plan in plans:
            run(str(HERE / "interior_builder.py"), plan)
    if "validate" not in skip:
        run(str(HERE / "validate.py"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
