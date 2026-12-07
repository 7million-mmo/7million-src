#!/usr/bin/env python3
"""Fake-session tests for NPC population + life (server/world_npcs.py,
server/npc_life.py, data/expansion/npcs/).  No sockets, no database. ::

    python3 tests/test_npc_life.py -v
"""

from __future__ import annotations

import collections
import glob
import json
import math
import os
import re
import sys
import tempfile
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
import server.__main__  # noqa: E402,F401  (client import path + py2 shims)
from server import world_npcs, npc_life  # noqa: E402
from server.protocol import build_packet  # noqa: E402
from client.libs.network import Protocol as P  # noqa: E402
from client.libs.network.Packet import parsePacket  # noqa: E402
from proto.libs.activator._activator_impl import ByteBufferReader  # noqa: E402

NPC_DIR = os.path.join(_ROOT, "data", "expansion", "npcs")
LAWFORD = 100131
LAWFORD_SPAWN = (150.0, -1437.0, 0.0)
HUBS = ["Lawford", "hub_curam_lawford_ij", "Curam", "Stimato", "hub_curam_p", "hub_curam_q", "hub_dockside",
        "hub_lawford_q", "hub_stimato_p", "hub_curam_stimato_hk", "hub_lawford_hk_stimato_ij",
        "hub_curam_lawford_stimato_lmn"]

world_npcs.load_scene_metadata()


class FakeSession:
    def __init__(self, oid, sector, pos):
        self.avatar_oid = oid
        self.sector_id = sector
        self.position = pos
        self.writer = None

    def __repr__(self):
        return f"<S {self.avatar_oid}>"


def run(sessions_by_sector, seconds, move=None, data_dir=None):
    """Drive NpcLife with a fake clock; returns (life, [(t, session, msg, fields)])."""
    out = []
    clock = [0.0]
    life = npc_life.NpcLife(lambda: sessions_by_sector,
                            send=lambda s, m, f: out.append((clock[0], s, int(m), f)) or True, data_dir=data_dir)
    n = int(seconds / npc_life.TICK)
    for i in range(n):
        clock[0] += npc_life.TICK
        if move:
            move(clock[0])
        life.step(clock[0], npc_life.TICK)
    return life, out


def decode(msg, fields):
    """Serialize exactly like the server and parse like the client."""
    frame = build_packet(int(msg), *fields)
    mid, serial, data = parsePacket(ByteBufferReader(frame[2:]), P.serverToClient)
    return P.messageIdToString[mid], data


def clothing():
    out, cur = {}, None
    with open(os.path.join(_ROOT, "data", "config", "clothes.ini"), encoding="latin-1") as fh:
        for line in fh:
            m = re.match(r"^\s*Clothing\s+(\S+):\s*(\d+)", line)
            if m:
                cur = int(m.group(2))
                out[cur] = [m.group(1).lower(), None]
                continue
            m = re.match(r"^\s+Slot:\s*(\S+)", line)
            if m and cur is not None and out[cur][1] is None:
                out[cur][1] = m.group(1)
    return out


class Population(unittest.TestCase):
    def test_files_and_oids(self):
        oids = set()
        per_hub = {}
        for path in sorted(glob.glob(os.path.join(NPC_DIR, "*.json"))):
            name = os.path.basename(path)
            if name.endswith(".paths.json") or name.startswith("quests_"):
                continue
            rec = json.load(open(path))
            amb = [n for n in rec["npcs"] if n["role"] == "ambient"]
            for n in amb:
                self.assertTrue(61_000_000 <= n["oid"] <= 61_999_999, n["oid"])
                self.assertNotIn(n["oid"], oids)
                oids.add(n["oid"])
                self.assertIn(n["behavior"]["type"], ("walker", "idler", "group", "worker"))
            per_hub[name[:-5]] = len(amb)
        for h in HUBS:
            self.assertGreater(per_hub.get(h, 0), 0, h)
        self.assertGreaterEqual(per_hub["Lawford"], 50)

    def test_appearance_valid(self):
        cl = clothing()
        slot_of = {"face": "face", "skin": "skin", "hair": "hair", "beard": "beard", "shirt_id": "body",
                   "legs_id": "legs", "shoes_id": "shoes"}
        bodies = collections.Counter()
        for n in world_npcs.NPCS:
            if n.role != "ambient":
                continue
            female = n.body_type >= 3
            self.assertEqual(n.gender == "F", female, n.oid)
            bodies[n.body_type] += 1
            for attr, slot in slot_of.items():
                v = getattr(n, attr)
                if v == 0:
                    continue
                self.assertIn(v, cl, (n.oid, attr, v))
                self.assertEqual(cl[v][1], slot, (n.oid, attr, v, cl[v]))
            for attr in ("face", "skin", "hair"):
                nm = cl[getattr(n, attr)][0]
                self.assertEqual("female" in nm, female, (n.oid, attr, nm))
            self.assertNotIn("hairhat", cl[n.hair][0])
        self.assertEqual(sorted(bodies), [0, 1, 2, 3, 4, 5], bodies)

    def test_ambient_not_spawned_on_enter(self):
        amb = world_npcs.ambient_in_sector(LAWFORD)
        self.assertGreater(len(amb), 40)
        self.assertTrue(all(n.role != "ambient" for n in world_npcs.npcs_in_sector(LAWFORD)))

    def test_positions_on_walk_graph(self):
        """Every hub NPC of the population files stands near the walk graph
        (which only covers paving clear of footprints/props/collision)."""
        for h in HUBS:
            g = npc_life.WalkGraph.load(h)
            self.assertIsNotNone(g, h)
            rec = json.loads(open(os.path.join(NPC_DIR, f"{h}.json")).read())
            for n in rec["npcs"]:
                near = g.nearest(n["x"], n["y"], 12.0)
                if h == "hub_curam_q" and n.get("canonical"):
                    continue        # island: beside the prison door on open ground
                self.assertIsNotNone(near, (h, n["oid"], n["name"], n["x"], n["y"]))

    def test_canonical_placed(self):
        for h in HUBS:
            meta = json.loads(open(os.path.join(_ROOT, "data", "scenes_meta", f"{h}.json")).read())
            pop = {n["oid"]: n for n in json.loads(open(os.path.join(NPC_DIR, f"{h}.json")).read())["npcs"]}
            for n in meta["npcs"]:
                self.assertIn(n["oid"], pop, (h, n["oid"]))
                live = world_npcs.get(n["oid"])
                self.assertAlmostEqual(live.pos_x, pop[n["oid"]]["x"], 2)
                self.assertAlmostEqual(live.pos_y, pop[n["oid"]]["y"], 2)

    def test_loader_merge(self):
        with tempfile.TemporaryDirectory() as d:
            json.dump({"sector_id": 777, "scene": "x", "npcs": [
                {"oid": 61990001, "name": "Guest", "stable_id": 18060, "role": "ambient", "gender": "F",
                 "x": 1, "y": 2, "h": 3, "appearance": {"body_type": 4, "shirt_id": 999999, "face": 845},
                 "behavior": {"type": "idler"}}]}, open(os.path.join(d, "x.json"), "w"))
            json.dump({"sector_id": 777, "npcs": [
                {"oid": 61990001, "role": "quest_giver", "quest_ids": [42], "x": 50, "y": 50},
                {"oid": 62990001, "name": "Q", "stable_id": 1, "role": "quest_giver", "quest_ids": [7],
                 "x": 5, "y": 6, "h": 0, "behavior": "idle"}]}, open(os.path.join(d, "quests_x.json"), "w"))
            json.dump({"nodes": []}, open(os.path.join(d, "x.paths.json"), "w"))
            world_npcs.load_expansion_npcs(d)
            a = world_npcs.get(61990001)
            self.assertEqual(a.quest_ids, [42])
            self.assertEqual(a.role, "quest_giver")        # promoted by the quest file
            self.assertEqual((a.pos_x, a.pos_y), (1.0, 2.0))  # quest files do not move it
            self.assertEqual(a.body_type, 4)
            self.assertEqual(a.face, 845)
            self.assertNotEqual(a.shirt_id, 999999)        # unknown clothing id rejected
            q = world_npcs.get(62990001)
            self.assertEqual(q.behavior, {"type": "stationary"})
            for oid in (61990001, 62990001):
                world_npcs.NPCS.remove(world_npcs.get(oid))
                world_npcs._BY_OID.pop(oid)


class Life(unittest.TestCase):
    def test_lawford_walk_and_stream(self):
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        life, out = run({LAWFORD: {s}}, 180)
        names = collections.Counter(m for _, _, m, _ in out)
        self.assertGreater(names[int(P.addDynamicObjectMsg)], 10)
        self.assertGreater(names[int(P.updateMovementMsg)], 50)
        self.assertGreater(names[int(P.chatNotificationMsg)], 5)
        # never more than MAX_VISIBLE ambient NPCs streamed to one player
        vis = set()
        peak = 0
        for t, _, m, f in out:
            if m == int(P.addDynamicObjectMsg):
                vis.add(int(f[0]))
            elif m == int(P.destroyDynamicObjectMsg):
                vis.discard(int(f[0]))
            peak = max(peak, len(vis))
        self.assertLessEqual(peak, npc_life.MAX_VISIBLE)
        # walk speeds stay below the client's run threshold (NPC controller walk 5 / run 10)
        speeds = [float(f[1]) for _, _, m, f in out if m == int(P.updateMovementMsg) and float(f[1]) > 0]
        self.assertTrue(speeds)
        self.assertTrue(all(2.5 < v < 7.5 for v in speeds), (min(speeds), max(speeds)))
        # every movement update is for an NPC the player has been sent
        spawned = set()
        for t, _, m, f in out:
            if m == int(P.addDynamicObjectMsg):
                spawned.add(int(f[0]))
            if m == int(P.updateMovementMsg) and int(f[0]) >= 61_000_000:
                self.assertIn(int(f[0]), spawned)

    def test_rate_limit(self):
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        life, out = run({LAWFORD: {s}}, 120)
        per = collections.defaultdict(list)
        for t, _, m, f in out:
            if m == int(P.updateMovementMsg):
                per[int(f[0])].append(t)
        worst = 0
        for oid, ts in per.items():
            for i in range(len(ts)):
                j = i
                while j < len(ts) and ts[j] - ts[i] < 1.0:
                    j += 1
                worst = max(worst, j - i)
        self.assertLessEqual(worst, 4 + 1)    # <= 4 Hz (+1 for the post-spawn refresh)
        total = sum(len(v) for v in per.values())
        self.assertLess(total / 120.0, 2.0 * npc_life.MAX_VISIBLE)

    def test_client_dead_reckoning(self):
        """Replay movement like CharacterMovementMessageHandler + MovementController:
        snap to (x, y, h), then move speed*dt along the front (-Y rotated by h).
        The extrapolated position must match the next update closely."""
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        life, out = run({LAWFORD: {s}}, 150)
        last = {}
        errs = []
        for t, _, m, f in out:
            if m != int(P.updateMovementMsg):
                continue
            oid, v, x, y, h = int(f[0]), float(f[1]), float(f[3]), float(f[4]), float(f[5])
            if oid in last:
                t0, v0, x0, y0, h0 = last[oid]
                dt = t - t0
                hr = math.radians(h0)
                px, py = x0 + math.sin(hr) * v0 * dt, y0 - math.cos(hr) * v0 * dt
                errs.append(math.hypot(px - x, py - y))
            last[oid] = (t, v, x, y, h)
        self.assertTrue(errs)
        errs.sort()
        self.assertLess(errs[len(errs) // 2], 0.5)                       # median
        self.assertLess(errs[int(len(errs) * 0.95)], v_max_corner())     # corner cut <= one tick

    def test_walkers_stay_on_graph(self):
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        life, out = run({LAWFORD: {s}}, 120)
        g = life.lives[LAWFORD].graph
        for a in life.lives[LAWFORD].actors.values():
            if a.kind == "walker":
                self.assertIsNotNone(g.nearest(a.x, a.y, 10.0), (a.oid, a.x, a.y))

    def test_interest_despawn_and_frozen(self):
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        pos = [LAWFORD_SPAWN]

        def move(t):
            s.position = pos[0] if t < 30 else (400.0, -2050.0, 0.0)
        life, out = run({LAWFORD: {s}}, 60, move=move)
        early = {int(f[0]) for t, _, m, f in out if m == int(P.addDynamicObjectMsg) and t < 30}
        gone = {int(f[0]) for t, _, m, f in out if m == int(P.destroyDynamicObjectMsg) and t >= 30}
        self.assertTrue(early)
        self.assertTrue(early <= gone | {int(f[0]) for t, _, m, f in out if m == int(P.destroyDynamicObjectMsg)})
        sl = life.lives[LAWFORD]
        frozen = [a for a in sl.actors.values() if a.offset > 0]
        self.assertTrue(frozen)

    def test_no_players_no_work_and_default_world(self):
        life, out = run({LAWFORD: set()}, 10)
        self.assertEqual(out, [])
        self.assertNotIn(LAWFORD, life.lives)
        # default world sectors (cc_scene_*) have no population: nothing happens
        meta = json.loads(open(os.path.join(_ROOT, "data", "scenes_meta", "cc_scene_lawford2.json")).read())
        s = FakeSession(2, int(meta["sector_id"]), (0.0, 0.0, 0.0))
        life, out = run({int(meta["sector_id"]): {s}}, 10)
        self.assertEqual(out, [])

    def test_deterministic(self):
        def once():
            s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
            for a in world_npcs.ambient_in_sector(LAWFORD):
                pass
            _, out = run({LAWFORD: {s}}, 60)
            return [(round(t, 2), m, tuple(repr(x) for x in f)) for t, _, m, f in out]
        self.assertEqual(once(), once())

    def test_packets_decode_like_client(self):
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        life, out = run({LAWFORD: {s}}, 40)
        seen = set()
        for t, _, m, f in out:
            if m in seen:
                continue
            seen.add(m)
            name, data = decode(m, f)
            self.assertIn(name, ("addDynamicObjectMsg", "updateMovementMsg", "chatNotificationMsg",
                                 "destroyDynamicObjectMsg"))
        self.assertIn(int(P.updateMovementMsg), seen)

    def test_chat_emotes_are_client_emotes(self):
        """Silent emotes must exist in emoteSystem (no chat text) and map to an
        animation every rig has."""
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        life, out = run({LAWFORD: {s}}, 120)
        texts = [f[2].value for _, _, m, f in out if m == int(P.chatNotificationMsg)]
        anims = {"/talk": "talk", "/detectsYou": "point", "/gainRank": "win", "/loot": "loot", "/wave": "wave"}
        for t in texts:
            if t.startswith("/"):
                self.assertIn(t.split(" ")[0], anims, t)

    def test_activate_stops_and_talks(self):
        s = FakeSession(1, LAWFORD, LAWFORD_SPAWN)
        life, out = run({LAWFORD: {s}}, 30)
        sl = life.lives[LAWFORD]
        walker = next(a for a in sl.actors.values() if a.kind == "walker" and a.walking)
        line = sl.activate(s, walker.oid, 30.0)
        self.assertTrue(line)
        self.assertFalse(walker.walking)
        self.assertTrue(walker.dirty)


def v_max_corner():
    return 4.5 * npc_life.TICK * 2 + 0.3


if __name__ == "__main__":
    unittest.main()
