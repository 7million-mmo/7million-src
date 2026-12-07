#!/usr/bin/env python3
"""Validate expansion output with the client's own parsers.

Checks, for one or more sectors (default: everything under data/expansion):

* every ``.lvl`` line parses with the client's ``pcast`` grammar,
* every referenced model config resolves to a loadable ``.bam.pz``/``.bam``/``.egg``,
* ``Portal`` models carry the ``**/collision`` node the client renames,
* the materialised ``scenes.ini`` / ``portalToSector.ini`` preserve every canonical entry,
* portal ids in sidecars/interiors are registered and have a spawn point.

Usage::

    python3 tools/expansion/validate.py [sector_name ...]
"""

from __future__ import annotations

import glob
import os
import sys
import types
from configparser import RawConfigParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sm_common  # noqa: E402

sys.path.insert(0, str(sm_common.REPO_ROOT / "gameclient"))
os.chdir(sm_common.REPO_ROOT)

# same Py2 shims main.py installs before importing the decompiled client code
if "dircache" not in sys.modules:
    _dc = types.ModuleType("dircache")
    _dc.listdir = os.listdir
    _dc.reset = lambda: None
    sys.modules["dircache"] = _dc
import builtins  # noqa: E402
for _name, _val in (("unicode", str), ("basestring", str), ("long", int), ("xrange", range)):
    if not hasattr(builtins, _name):
        setattr(builtins, _name, _val)


_WOBJS = None


def _world_objects() -> dict:
    global _WOBJS
    if _WOBJS is None:
        import json
        _WOBJS = json.loads(sm_common.WORLD_OBJECTS_JSON.read_text("utf-8")) if sm_common.WORLD_OBJECTS_JSON.exists() else {}
    return _WOBJS


def _check_world_object(lvl: str, oid: int, rec: dict) -> list:
    """world_objects.json economy fields: loot/reward tables exist, loot items
    are real catalog items (eng_item.csv row + mapped icon)."""
    import json
    errs = []
    try:
        sys.path.insert(0, str(sm_common.REPO_ROOT))
        from server import world_objects as wo  # noqa: E402  (pure data tables)
    except Exception as e:  # noqa: BLE001
        return [f"cannot import server.world_objects: {e}"]
    cat_p = sm_common.REPO_ROOT / "data" / "expansion" / "item_catalog.json"
    cat = json.loads(cat_p.read_text("utf-8"))["items"] if cat_p.exists() else {}
    if rec.get("loot_table") and rec["loot_table"] not in wo.LOOT_TABLES:
        errs.append(f"{lvl}: object {oid} unknown loot_table {rec['loot_table']}")
    if rec.get("kind") == "minigame" and rec.get("reward") and rec["reward"] not in wo.REWARD_TABLES:
        errs.append(f"{lvl}: object {oid} unknown reward {rec['reward']}")
    for t in [wo.LOOT_TABLES.get(rec.get("loot_table"), {}).get("pool", []),
              wo.REWARD_TABLES.get(rec.get("reward"), {}).get("items", (0, []))[1]]:
        for key, _w in t:
            if key not in ("cloth", "bag") and str(int(key)) not in cat:
                errs.append(f"{lvl}: object {oid} loot item {key} not in item_catalog.json")
    return errs


def main(argv=None) -> int:
    argv = list(argv or sys.argv[1:])
    sm_common.init_panda()
    from proto.framework.pcast import cast  # noqa: E402  (client grammar)
    base = sm_common._PANDA_BASE

    lvls = []
    if argv:
        for s in argv:
            lvls += glob.glob(f"data/scenes/{s}/__optimized__/*.lvl")
    else:
        for plan in glob.glob("data/expansion/interiors/*.json"):
            if plan.endswith(".build.json"):
                continue
            import json
            p = json.loads(Path(plan).read_text("utf-8"))
            lvls += glob.glob(f"data/scenes/{p['scene_name']}/__optimized__/*.lvl")
            lvls += glob.glob(f"data/scenes/{p['outer']['scene_name']}/__optimized__/p*.lvl")
        for lvl in glob.glob("data/scenes/*/__optimized__/p*.lvl"):
            if lvl not in lvls:
                lvls.append(lvl)

    lvls = sorted(set(lvls))
    portals = sm_common.read_config(sm_common.PORTAL_INI if sm_common.PORTAL_INI.exists() else sm_common.PORTAL_INC)["PortalToDestinationSector"]
    spawns = sm_common.load_portal_spawns()
    errors = []
    n_ent = n_portal = 0
    for lvl in sorted(lvls):
        for raw in open(lvl, encoding="latin-1"):
            line = raw.rstrip("\r\n")
            if not line:
                continue
            el = line.split(" ")
            if el[0] == "Layer":
                if el[2] not in ("True", "False"):
                    errors.append(f"{lvl}: bad layer line {line!r}")
                continue
            if len(el) < 10:
                errors.append(f"{lvl}: short entity line {line!r}"); continue
            cls, cfg, mcls, mcfg = el[0], el[3].strip("'"), el[4], el[5].strip("'")
            try:
                [float(v) for v in el[6:10]]
                data = cast(" ".join(el[10:]))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{lvl}: unparsable entity {line[:80]!r}: {e}"); continue
            if not isinstance(data, dict):
                errors.append(f"{lvl}: data is not a dict: {line[:80]!r}"); continue
            if cfg and not (os.path.exists(cfg) or os.path.exists(cfg[:-4] + ".inc")):
                errors.append(f"{lvl}: entity cfg missing {cfg}")
            if mcls != "None":
                cp = RawConfigParser(); cp.optionxform = str
                if not cp.read(mcfg, encoding="latin-1") and not os.path.exists(mcfg[:-4] + ".inc"):
                    errors.append(f"{lvl}: model cfg missing {mcfg}"); continue
                if cp.has_section("Model"):
                    for stem in cp.options("Model"):
                        found = [p for p in (stem + ".bam.pz", stem + ".bam", stem + ".egg") if os.path.exists(p)]
                        if not found:
                            errors.append(f"{lvl}: model file missing for {stem}"); continue
                        np = base.loader.loadModel(found[0])
                        if np is None or np.isEmpty():
                            errors.append(f"{lvl}: model failed to load {found[0]}"); continue
                        if cls == "Portal" and np.find("**/collision").isEmpty():
                            errors.append(f"{lvl}: portal model {found[0]} has no **/collision node")
                        np.removeNode()
            if cls == "Portal":
                n_portal += 1
                oid = data.get("objectID")
                if oid is None or "textId" not in data:
                    errors.append(f"{lvl}: portal without objectID/textId")
                elif str(int(oid)) not in portals:
                    errors.append(f"{lvl}: portal {oid} not in portalToSector")
                elif str(int(oid)) not in spawns:
                    errors.append(f"{lvl}: portal {oid} has no spawn point (data/expansion/portal_spawns.json)")
            elif cls in ("MiniGameTrigger", "Container", "Sign", "Mailbox", "Advertisment") and \
                    (cls in ("MiniGameTrigger", "Container") or el[2].strip("'").startswith("wo_")):
                oid = data.get("objectID")
                wobjs = _world_objects()
                if oid is None or str(int(oid)) not in wobjs:
                    errors.append(f"{lvl}: {cls} {oid} not registered in world_objects.json")
                elif cls == "MiniGameTrigger" and int(data.get("miniGameType", 0)) not in (1, 2, 3, 4, 5):
                    errors.append(f"{lvl}: MiniGameTrigger {oid} has invalid miniGameType")
                elif cls == "Container" and not (wobjs[str(int(oid))].get("loot") or wobjs[str(int(oid))].get("loot_table")):
                    errors.append(f"{lvl}: Container {oid} has no loot")
                else:
                    errors += _check_world_object(lvl, int(oid), wobjs[str(int(oid))])
            n_ent += 1

    if sm_common.SCENES_INI.exists():
        inc = sm_common.read_config(sm_common.SCENES_INC)["Sectors"]
        ini = sm_common.read_config(sm_common.SCENES_INI)["Sectors"]
        for k, v in inc.items():
            if ini.get(k) != v:
                errors.append(f"scenes.ini: canonical sector {k} altered/missing")
        for k, v in ini.items():
            try:
                scene, folder = eval(v, {}, {})
            except Exception:
                errors.append(f"scenes.ini: bad value for {k}: {v}"); continue
            if k not in inc and not os.path.exists(scene):
                errors.append(f"scenes.ini: new sector {k} has no scene file {scene}")
    if sm_common.PORTAL_INI.exists():
        pinc = sm_common.read_config(sm_common.PORTAL_INC)["PortalToDestinationSector"]
        pini = sm_common.read_config(sm_common.PORTAL_INI)["PortalToDestinationSector"]
        for k, v in pinc.items():
            if pini.get(k) != v:
                errors.append(f"portalToSector.ini: canonical portal {k} altered/missing")

    print(f"validated {n_ent} entities ({n_portal} portals) in {len(lvls)} level files")
    for e in errors:
        print("ERROR", e)
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
