"""NPC life: ambient pedestrians, idlers, groups, workers, idle emotes, barks.

Data: ``data/expansion/npcs/<scene>.json`` (NPC records, loaded into
:mod:`server.world_npcs`) and ``data/expansion/npcs/<scene>.paths.json``
(pedestrian walk graph + points of interest), both written by
``tools/npc_population.py``.

How it reaches the client
-------------------------
* NPCs are ``OC_NPC`` dynamic objects.  Interactive NPCs (quest givers,
  vendors, trainers) are still spawned for everyone on sector enter by
  ``game_server._spawn_npcs_for_sector``; **ambient** NPCs are streamed by
  this module per player by distance (``addDynamicObjectMsg`` /
  ``destroyDynamicObjectMsg``, at most :data:`MAX_VISIBLE` per player,
  spawn inside :data:`SPAWN_R`, despawn beyond :data:`DESPAWN_R`).
* Walking uses the same ``updateMovementMsg`` the client receives for other
  players: ``NonPlayerCharacter`` inherits ``PlayerCharacter.updateMovement``
  -> ``CharacterMovementMessageHandler``: the node is snapped to (x, y, h)
  and, for a positive speed below the run threshold (NPC controller
  defaults: walk 5, run 10 -> threshold 7.5), the controller is put in
  ``walk forward`` state, so the client plays the ``walk`` animation and
  dead-reckons the NPC along its heading (front = local -Y) until the next
  update.  Speed 0 stops it (idle animation).  We send one update per path
  corner (paths are simplified to long straight legs), a keep-alive every
  :data:`KEEPALIVE` s while walking, never more than one per
  :data:`MIN_GAP` s per NPC.
* Emotes and barks are ``chatNotificationMsg`` from the NPC: the client's
  ``EmoteSystem`` plays ``/talk`` ``/detectsYou`` (point) ``/gainRank``
  (win) ``/loot`` silently (animation only, no chat line); ``/wave Hi!``
  waves and shows "Hi!" (NPCs may append text to an emote); a plain line
  shows a bubble and plays talk/proclaim/ask by its punctuation.  Barks go
  only to players within :data:`HEAR_R`.

CPU: only sectors with players are ticked (:data:`TICK` s); NPCs farther
than :data:`SIM_R` from every player are frozen (their clock stops), so an
empty hub costs nothing and a busy one costs a few distance checks per NPC.
Every NPC has its own ``random.Random(seed)``; with the same tick sequence
the simulation is fully deterministic.
"""

from __future__ import annotations

import asyncio
import heapq
import json
import logging
import math
import os
import random
import time
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    Float as _F, Boolean as _B, Position, Heading, HPR, Transform,
)
from server import world_npcs
from server.protocol import build_packet, Byte, String, ObjectID

TICK = 0.2              # s
SIM_R = 150.0           # NPCs within this of any player are simulated
SPAWN_R = 85.0          # ambient NPCs stream in ...
DESPAWN_R = 110.0       # ... and out (hysteresis)
MAX_VISIBLE = 28        # ambient NPCs per player at once
EMOTE_R = 45.0          # players that see an emote
HEAR_R = 22.0           # players that receive a bark
NOTICE_R = 9.0          # a player this close may trigger a bark / greeting
KEEPALIVE = 2.5         # s between repeats of a walking NPC's movement
MIN_GAP = 0.25          # s minimum between two movement updates of one NPC
SPAWN_DELAY = 1.5       # s after a sector enter before ambient NPCs stream in
MAX_WRITE_BUFFER = 256 * 1024

SILENT_EMOTES = ("/talk", "/detectsYou", "/gainRank", "/loot")

DATA_DIR = world_npcs.NPC_DATA_DIR


def heading_to(dx: float, dy: float) -> float:
    """Panda H that turns a character's front (local -Y) toward (dx, dy)."""
    return math.degrees(math.atan2(dx, -dy)) % 360.0


# ==========================================================================
# walk graph
# ==========================================================================

class WalkGraph:
    CELL = 12.0

    def __init__(self, rec: dict):
        self.scene = rec.get("scene", "")
        self.nodes: List[Tuple[float, float]] = [(float(n[0]), float(n[1])) for n in rec.get("nodes", [])]
        self.adj: List[List[int]] = [[] for _ in self.nodes]
        self.cross = set()
        for a, b, f in rec.get("edges", []):
            self.adj[a].append(b)
            self.adj[b].append(a)
            if f:
                self.cross.add((min(a, b), max(a, b)))
        self.pois: List[dict] = rec.get("pois", [])
        self.grid: Dict[Tuple[int, int], List[int]] = {}
        for i, (x, y) in enumerate(self.nodes):
            self.grid.setdefault((int(x // self.CELL), int(y // self.CELL)), []).append(i)
        # connected components
        self.comp = [-1] * len(self.nodes)
        c = 0
        for s in range(len(self.nodes)):
            if self.comp[s] >= 0:
                continue
            stack = [s]
            self.comp[s] = c
            while stack:
                u = stack.pop()
                for v in self.adj[u]:
                    if self.comp[v] < 0:
                        self.comp[v] = c
                        stack.append(v)
            c += 1

    @classmethod
    def load(cls, scene: str, data_dir: str = None) -> Optional["WalkGraph"]:
        path = os.path.join(data_dir or DATA_DIR, f"{scene}.paths.json")
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return cls(json.load(fh))
        except (OSError, ValueError):
            logging.exception("[npc-life] bad walk graph %s", path)
            return None

    def nearest(self, x: float, y: float, rmax: float = 30.0) -> Optional[int]:
        cx, cy = int(x // self.CELL), int(y // self.CELL)
        best, bd = None, rmax * rmax
        r = int(math.ceil(rmax / self.CELL))
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                for i in self.grid.get((cx + dx, cy + dy), ()):
                    nx, ny = self.nodes[i]
                    d = (nx - x) ** 2 + (ny - y) ** 2
                    if d < bd:
                        best, bd = i, d
        return best

    def within(self, x: float, y: float, r: float, comp: Optional[int] = None) -> List[int]:
        cx, cy = int(x // self.CELL), int(y // self.CELL)
        k = int(math.ceil(r / self.CELL))
        out = []
        for dy in range(-k, k + 1):
            for dx in range(-k, k + 1):
                for i in self.grid.get((cx + dx, cy + dy), ()):
                    nx, ny = self.nodes[i]
                    if (nx - x) ** 2 + (ny - y) ** 2 <= r * r and (comp is None or self.comp[i] == comp):
                        out.append(i)
        return out

    def astar(self, a: int, b: int, max_expand: int = 5000) -> Optional[List[int]]:
        if a == b:
            return [a]
        if self.comp[a] != self.comp[b]:
            return None
        N = self.nodes
        bx, by = N[b]
        openq = [(0.0, 0.0, a)]
        came = {a: -1}
        g = {a: 0.0}
        n = 0
        while openq:
            _, gc, u = heapq.heappop(openq)
            if u == b:
                path = [u]
                while came[path[-1]] >= 0:
                    path.append(came[path[-1]])
                return path[::-1]
            if gc > g.get(u, 1e18):
                continue
            n += 1
            if n > max_expand:
                return None
            ux, uy = N[u]
            for v in self.adj[u]:
                vx, vy = N[v]
                ng = gc + math.hypot(vx - ux, vy - uy)
                if ng < g.get(v, 1e18):
                    g[v] = ng
                    came[v] = u
                    heapq.heappush(openq, (ng + math.hypot(bx - vx, by - vy), ng, v))
        return None

    def simplify(self, pts: List[Tuple[float, float]], max_turn: float = 14.0, max_leg: float = 45.0
                 ) -> List[Tuple[float, float]]:
        """Drop waypoints where the heading changes by less than ``max_turn``
        degrees (keeps legs long: one movement update per leg)."""
        if len(pts) <= 2:
            return list(pts)
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            ax, ay = out[-1]
            bx, by = pts[i]
            cx, cy = pts[i + 1]
            h1 = math.atan2(bx - ax, by - ay)
            h2 = math.atan2(cx - bx, cy - by)
            turn = abs((math.degrees(h2 - h1) + 180) % 360 - 180)
            if turn >= max_turn or math.hypot(bx - ax, by - ay) >= max_leg:
                out.append(pts[i])
        out.append(pts[-1])
        return out


# ==========================================================================
# one NPC
# ==========================================================================

class Actor:
    """Runtime state of one simulated NPC (times are the NPC's own clock)."""

    def __init__(self, npc: world_npcs.NpcDef, graph: Optional[WalkGraph]):
        self.npc = npc
        self.oid = int(npc.oid)
        self.b = dict(npc.behavior or {})
        self.kind = self.b.get("type") or ("stationary" if not npc.is_ambient else "idler")
        # ambient NPCs are streamed by distance; keep doing so even if a quest
        # promotes the NPC to quest_giver later (players already have it)
        self.streamed = npc.is_ambient
        if not npc.is_ambient and self.kind in ("walker", "worker"):
            self.kind = "stationary"          # quest givers stay findable
        self.escort = None                     # session being followed
        self.escort_end = -1.0
        self.rng = random.Random(int(self.b.get("seed", npc.oid)))
        self.graph = graph
        self.x, self.y, self.h = float(npc.pos_x), float(npc.pos_y), float(npc.heading) % 360.0
        self.home = tuple(self.b.get("home") or (self.x, self.y))
        self.rest_h = self.h
        self.offset = 0.0              # frozen time
        self.path: List[Tuple[float, float]] = []
        self.leg = 0
        self.leg_t0 = 0.0
        self.speed = 0.0
        self.walking = False
        self.next_t = self.rng.uniform(1.0, 8.0)
        self.next_emote = self.rng.uniform(6.0, 25.0)
        self.next_bark = self.rng.uniform(10.0, 30.0)
        self.hold_until = -1.0
        self.last_sent = -1e9
        self.dirty = False             # movement changed since last send
        self.after_path = None         # callable when a path ends
        self.spot = 0                  # worker spot index
        self.heard: Dict[int, float] = {}     # player oid -> t of last bark/greet
        self.cand: Optional[List[int]] = None
        self.poi_cand: Optional[List[int]] = None
        self.walk_speed = float(self.b.get("speed") or self.rng.uniform(3.3, 4.3))
        self.base_speed = self.walk_speed
        self.barks: List[str] = list(self.b.get("barks") or [])
        self.greet: List[str] = list(self.b.get("greet") or [])
        self.resume = None             # (rest of path, callback) after a pause
        self.cur_poi: Optional[str] = None

    # ------------------------------------------------------------ geometry
    def now(self, t: float) -> float:
        return t - self.offset

    def pos(self) -> Tuple[float, float]:
        return self.x, self.y

    def advance(self, nt: float) -> None:
        """Move along the current path to NPC time ``nt``."""
        while self.walking:
            ax, ay = self.path[self.leg]
            bx, by = self.path[self.leg + 1]
            L = math.hypot(bx - ax, by - ay)
            dur = L / self.speed if self.speed > 0 else 0.0
            if nt - self.leg_t0 < dur:
                f = (nt - self.leg_t0) / dur if dur > 0 else 1.0
                self.x, self.y = ax + (bx - ax) * f, ay + (by - ay) * f
                return
            self.leg_t0 += dur
            self.leg += 1
            self.x, self.y = bx, by
            if self.leg >= len(self.path) - 1:
                self.walking = False
                self.speed = 0.0
                self.dirty = True
                cb, self.after_path = self.after_path, None
                if cb:
                    cb(nt)
                return
            nx, ny = self.path[self.leg + 1]
            self.h = heading_to(nx - bx, ny - by)
            self.dirty = True

    def start_path(self, pts: List[Tuple[float, float]], nt: float, then=None) -> bool:
        pts = [p for i, p in enumerate(pts) if i == 0 or math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 0.3]
        if len(pts) < 2:
            if then:
                then(nt)
            return False
        self.path = pts
        self.leg = 0
        self.leg_t0 = nt
        self.speed = self.walk_speed
        self.walking = True
        self.after_path = then
        self.h = heading_to(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
        self.dirty = True
        return True

    def stop(self, h: Optional[float] = None) -> None:
        self.walking = False
        self.speed = 0.0
        self.path = []
        self.after_path = None
        if h is not None:
            self.h = h % 360.0
        self.dirty = True

    def route(self, tx: float, ty: float) -> Optional[List[Tuple[float, float]]]:
        g = self.graph
        if g is None or not g.nodes:
            return None
        a = g.nearest(self.x, self.y, 20.0)
        b = g.nearest(tx, ty, 20.0)
        if a is None or b is None:
            return None
        ids = g.astar(a, b)
        if not ids:
            return None
        pts = [(self.x, self.y)] + [g.nodes[i] for i in ids] + [(tx, ty)]
        return g.simplify(pts)


# ==========================================================================
# behaviours
# ==========================================================================

class Brain:
    """Decides what an Actor does next; returns events for the sector."""

    def __init__(self, life: "SectorLife"):
        self.life = life

    # --- helpers ----------------------------------------------------------
    @staticmethod
    def _emote(a: Actor, kind: str) -> str:
        if kind == "group":
            return a.rng.choice(("/talk", "/talk", "/talk", "/detectsYou", "/gainRank"))
        if kind == "worker":
            return "/loot"
        if kind == "window":
            return a.rng.choice(("/detectsYou", "/talk"))
        return a.rng.choice(("/talk", "/detectsYou", "/talk"))

    def _walker_cands(self, a: Actor) -> List[int]:
        if a.cand is None:
            g = a.graph
            start = g.nearest(a.home[0], a.home[1], 25.0)
            comp = g.comp[start] if start is not None else None
            a.cand = g.within(a.home[0], a.home[1], float(a.b.get("leash", 80.0)), comp) if comp is not None else []
            a.poi_cand = [i for i, p in enumerate(g.pois) if p.get("t") in ("bench", "fountain", "window", "door", "water")
                          and g.comp[p["n"]] == comp
                          and math.hypot(p["x"] - a.home[0], p["y"] - a.home[1]) <= float(a.b.get("leash", 80.0))]
        return a.cand

    def _go_somewhere(self, a: Actor, nt: float) -> None:
        g = a.graph
        cands = self._walker_cands(a) if g else []
        if not cands:
            a.next_t = nt + a.rng.uniform(10, 30)
            return
        for _ in range(6):
            if a.poi_cand and a.rng.random() < 0.45:
                p = g.pois[a.rng.choice(a.poi_cand)]
                tx, ty, poi = p["x"], p["y"], p
            else:
                n = a.rng.choice(cands)
                (tx, ty), poi = g.nodes[n], None
            if math.hypot(tx - a.x, ty - a.y) < 12.0:
                continue
            pts = a.route(tx, ty)
            if pts and len(pts) >= 2:
                def arrive(t, poi=poi):
                    if poi is not None:
                        a.h = float(poi.get("h", a.h))
                        a.dirty = True
                        a.next_t = t + a.rng.uniform(8.0, 26.0)
                        a.next_emote = t + a.rng.uniform(2.0, 6.0)
                        a.cur_poi = poi.get("t")
                    else:
                        a.next_t = t + a.rng.uniform(0.0, 3.0)
                        a.cur_poi = None
                a.start_path(pts, nt, arrive)
                return
        a.next_t = nt + a.rng.uniform(3, 8)

    # --- per kind ---------------------------------------------------------
    def decide(self, a: Actor, nt: float, near_players: List[Tuple[object, float, float, float]]) -> List[tuple]:
        """Return a list of events: ("say", actor, text, radius)."""
        ev: List[tuple] = []
        if nt < a.hold_until:
            return ev
        if a.kind in ("walker", "worker", "idler") and not a.npc.is_ambient and a.resume is None:
            # promoted to quest giver at runtime: go back to the home spot, stay
            a.kind = "stationary"
            if not a.walking:
                pts = a.route(*a.home)
                if pts:
                    a.start_path(pts, nt)
            else:
                a.after_path = None
            return ev
        kind = a.kind
        # notice a nearby player: greet / bark (not while walking a leg for idlers)
        close = [p for p in near_players if p[3] <= NOTICE_R]
        if close and (a.barks or a.greet):
            sess, px, py, d = min(close, key=lambda p: p[3])
            pid = int(getattr(sess, "avatar_oid", 0) or 0)
            last = a.heard.get(pid, -1e9)
            lines = a.greet if (kind == "stationary" and a.greet) else a.barks
            cooldown = 600.0 if kind == "stationary" else 150.0
            if nt - last >= cooldown and nt >= a.next_bark and lines:
                a.heard[pid] = nt
                a.next_bark = nt + a.rng.uniform(40.0, 90.0)
                text = a.rng.choice(lines)
                if kind == "stationary" and not text.startswith("/"):
                    text = "/wave " + text
                if a.walking:            # stop, turn to the player, talk, walk on
                    rest = a.path[a.leg + 1:]
                    cb = a.after_path
                    a.stop(heading_to(px - a.x, py - a.y))
                    a.hold_until = nt + 4.0
                    a.resume = (rest, cb)
                elif kind in ("idler", "walker", "worker"):
                    a.h = heading_to(px - a.x, py - a.y)
                    a.dirty = True
                ev.append(("say", a, text, HEAR_R))
                return ev
        # resume a walk interrupted by a bark / a click
        res = a.resume
        if res is not None:
            a.resume = None
            rest, cb = res
            if rest:
                a.start_path([(a.x, a.y)] + list(rest), nt, cb)
                return ev
            if cb:
                cb(nt)
        if a.walking:
            return ev
        if kind == "walker":
            if nt >= a.next_t:
                self._go_somewhere(a, nt)
            elif a.cur_poi and nt >= a.next_emote and near_players:
                a.next_emote = nt + a.rng.uniform(12.0, 30.0)
                ev.append(("say", a, self._emote(a, a.cur_poi), EMOTE_R))
        elif kind == "idler":
            if nt >= a.next_emote and near_players:
                a.next_emote = nt + a.rng.uniform(14.0, 40.0)
                poi = self._poi(a)
                ev.append(("say", a, self._emote(a, poi.get("t") if poi else "idle"), EMOTE_R))
            elif nt >= a.next_t:
                a.next_t = nt + a.rng.uniform(30.0, 90.0)
                roam = float(a.b.get("roam", 0.0))
                if a.graph and a.rng.random() < roam:
                    self._idler_move(a, nt)
        elif kind == "group":
            if nt >= a.next_emote and near_players:
                a.next_emote = nt + a.rng.uniform(5.0, 14.0)
                ev.append(("say", a, self._emote(a, "group"), EMOTE_R))
        elif kind == "worker":
            if nt >= a.next_t:
                self._worker_next(a, nt)
        else:   # stationary: canonical quest givers / vendors / trainers
            if nt >= a.next_emote and near_players:
                a.next_emote = nt + a.rng.uniform(20.0, 45.0)
                ev.append(("say", a, a.rng.choice(("/talk", "/detectsYou", "/talk")), EMOTE_R))
        return ev

    def _poi(self, a: Actor) -> Optional[dict]:
        g = a.graph
        i = a.b.get("poi")
        if g is None or i is None or not (0 <= int(i) < len(g.pois)):
            return None
        return g.pois[int(i)]

    def _idler_move(self, a: Actor, nt: float) -> None:
        g = a.graph
        here = g.nearest(a.x, a.y, 20.0)
        if here is None:
            return
        opts = [i for i, p in enumerate(g.pois)
                if p.get("t") in ("bench", "fountain", "window", "door", "water", "corner")
                and 6.0 < math.hypot(p["x"] - a.home[0], p["y"] - a.home[1]) < 45.0
                and g.comp[p["n"]] == g.comp[here]]
        if not opts:
            return
        i = a.rng.choice(opts)
        p = g.pois[i]
        pts = a.route(p["x"], p["y"])
        if pts:
            def arrive(t, p=p, i=i):
                a.h = float(p.get("h", a.h))
                a.b["poi"] = i
                a.dirty = True
                a.next_emote = t + a.rng.uniform(3.0, 10.0)
            a.start_path(pts, nt, arrive)

    def _worker_next(self, a: Actor, nt: float) -> None:
        g = a.graph
        spots = [int(s) for s in a.b.get("spots", []) if g and 0 <= int(s) < len(g.pois)]
        if len(spots) < 2:
            a.next_t = nt + a.rng.uniform(10, 20)
            return
        a.spot = (a.spot + 1) % len(spots)
        p = g.pois[spots[a.spot]]
        pts = a.route(p["x"], p["y"])
        if not pts:
            a.next_t = nt + a.rng.uniform(5, 15)
            return

        def arrive(t, p=p):
            a.h = float(p.get("h", a.h))
            a.dirty = True
            a.next_t = t + a.rng.uniform(10.0, 22.0)
            self.life.pending.append(("say", a, "/loot", EMOTE_R))
        a.start_path(pts, nt, arrive)


# ==========================================================================
# a sector
# ==========================================================================

class SectorLife:
    def __init__(self, sector_id: int, data_dir: Optional[str] = None):
        self.sector_id = int(sector_id)
        npcs = world_npcs.all_in_sector(sector_id)
        scene = world_npcs.SCENE_OF_SECTOR.get(self.sector_id)
        self.graph = WalkGraph.load(scene, data_dir) if scene else None
        self.actors: Dict[int, Actor] = {}
        for n in npcs:
            if n.is_ambient or n.behavior:
                self.actors[int(n.oid)] = Actor(n, self.graph)
        self.brain = Brain(self)
        self.pending: List[tuple] = []
        # session -> {oid: spawn time}
        self.visible: Dict[object, Dict[int, float]] = {}
        self.entered: Dict[object, float] = {}
        self.stats = {"moves": 0, "emotes": 0, "barks": 0, "spawns": 0, "despawns": 0, "ticks": 0, "sim": 0}

    # ------------------------------------------------------------ tick
    def tick(self, t: float, dt: float, sessions: Iterable[object]) -> List[Tuple[object, int, tuple]]:
        """Advance one step.  Returns [(session, msgID, fields)] to send."""
        self.stats["ticks"] += 1
        players = []
        for s in sessions:
            if getattr(s, "avatar_oid", None) is None or getattr(s, "sector_id", None) != self.sector_id:
                continue
            p = getattr(s, "position", (0.0, 0.0, 0.0))
            players.append((s, float(p[0]), float(p[1])))
            if s not in self.entered:
                self.entered[s] = t
                self.visible[s] = {}
        live = {s for s, _, _ in players}
        for s in list(self.visible):
            if s not in live:
                self.visible.pop(s, None)
                self.entered.pop(s, None)
        out: List[Tuple[object, int, tuple]] = []
        events: List[tuple] = []
        self._update_escorts(t, players)
        for a in self.actors.values():
            if a.escort is not None:
                self._follow(a, t)
                continue
            near = []
            dmin = 1e18
            for s, px, py in players:
                d = math.hypot(px - a.x, py - a.y)
                dmin = min(dmin, d)
                if d <= EMOTE_R:
                    near.append((s, px, py, d))
            if dmin > SIM_R:
                a.offset += dt            # frozen: its clock stops
                continue
            self.stats["sim"] += 1
            nt = a.now(t)
            a.advance(nt)
            events += self.brain.decide(a, nt, near)
        events += self.pending
        self.pending = []
        # --- interest management (ambient only) ----------------------------
        for s, px, py in players:
            vis = self.visible[s]
            if t - self.entered[s] < SPAWN_DELAY:
                continue
            ranked = sorted(((math.hypot(a.x - px, a.y - py), a) for a in self.actors.values() if a.streamed),
                            key=lambda e: e[0])
            want = {}
            for d, a in ranked:
                if len(want) >= MAX_VISIBLE:
                    break
                if d <= SPAWN_R or (a.oid in vis and d <= DESPAWN_R):
                    want[a.oid] = a
            for oid in list(vis):
                if oid not in want:
                    del vis[oid]
                    out.append((s, P.destroyDynamicObjectMsg, (ObjectID(oid), _B(False))))
                    self.stats["despawns"] += 1
            for oid, a in want.items():
                if oid not in vis:
                    vis[oid] = t
                    out.append((s, P.addDynamicObjectMsg, (
                        ObjectID(oid), Byte(P.OC_NPC),
                        Transform(Position(a.x, a.y, float(a.npc.pos_z)), HPR(a.h, 0.0, 0.0)), _B(False))))
                    self.stats["spawns"] += 1
                    if a.walking:
                        out.append((s, P.updateMovementMsg, self._move_fields(a)))
        # --- movement ------------------------------------------------------
        for a in self.actors.values():
            nt = a.now(t)
            due = a.dirty or (a.walking and nt - a.last_sent >= KEEPALIVE)
            # late re-send for freshly spawned avatars (the client drops a
            # movement state that arrives before the avatar finished loading)
            if not due:
                for s, vis in self.visible.items():
                    st = vis.get(a.oid)
                    if st is not None and 1.4 <= t - st < 1.4 + TICK + 1e-6:
                        out.append((s, P.updateMovementMsg, self._move_fields(a)))
                continue
            if nt - a.last_sent < MIN_GAP:
                continue
            a.dirty = False
            a.last_sent = nt
            fields = self._move_fields(a)
            for s in self._viewers(a, players):
                out.append((s, P.updateMovementMsg, fields))
                self.stats["moves"] += 1
        # --- emotes / barks --------------------------------------------------
        for ev in events:
            if ev[0] != "say":
                continue
            _, a, text, radius = ev
            silent = text in SILENT_EMOTES
            for s in self._viewers(a, players, radius):
                out.append((s, P.chatNotificationMsg, (ObjectID(a.oid), Byte(P.CC_SAY[0]), String(text))))
                self.stats["emotes" if silent else "barks"] += 1
        return out

    # ------------------------------------------------------------ escorts
    ESCORT_POLL = 1.0

    def _update_escorts(self, t: float, players) -> None:
        """Quest escort steps (server/objectives.escorts_for): the escorted
        NPC follows its player; when the step ends or the player leaves the
        sector it stops and later walks back to its spot."""
        if t - getattr(self, "_escort_polled", -1e9) < self.ESCORT_POLL:
            return
        self._escort_polled = t
        want: Dict[int, object] = {}
        fn = _escorts_fn()
        if fn is not None:
            for s, _, _ in players:
                try:
                    for oid in fn(int(s.avatar_oid)) or ():
                        want.setdefault(int(oid), s)
                except Exception:
                    logging.debug("[npc-life] escorts_for failed", exc_info=True)
        for oid, s in want.items():
            a = self.actors.get(oid)
            if a is None:
                npc = world_npcs.get(oid)
                if npc is None or int(npc.sector_id) != self.sector_id:
                    continue
                a = self.actors[oid] = Actor(npc, self.graph)
            if a.escort is not s:
                a.escort = s
                a.resume = None
                a.hold_until = -1.0
        for a in self.actors.values():
            if a.escort is not None and a.oid not in want:
                a.escort = None
                a.walk_speed = a.base_speed
                nt = a.now(t)
                a.advance(nt)
                a.stop()
                a.hold_until = nt + 5.0          # catch breath, then walk home
                home = (float(a.npc.pos_x), float(a.npc.pos_y))
                pts = a.route(*home) or [(a.x, a.y), home]

                def back(tt, a=a):
                    a.h = float(a.npc.heading)
                    a.dirty = True
                a.resume = (pts[1:], back)

    def _follow(self, a: Actor, t: float) -> None:
        nt = a.now(t)
        a.advance(nt)
        p = getattr(a.escort, "position", None)
        if p is None:
            return
        px, py = float(p[0]), float(p[1])
        d = math.hypot(px - a.x, py - a.y)
        if d <= 3.0:
            if a.walking:
                a.stop(heading_to(px - a.x, py - a.y))
            return
        # a point 2.5 u short of the player, on the line from the NPC
        tx, ty = px + (a.x - px) / d * 2.5, py + (a.y - py) / d * 2.5
        if a.walking and a.path and math.hypot(a.path[-1][0] - tx, a.path[-1][1] - ty) < 1.5:
            return
        a.walk_speed = 8.0 if d > 14.0 else 4.6          # run to catch up, else walk
        a.start_path([(a.x, a.y), (tx, ty)], nt)

    def _viewers(self, a: Actor, players, radius: Optional[float] = None):
        for s, px, py in players:
            if a.streamed and a.oid not in self.visible.get(s, {}):
                continue
            if radius is not None and math.hypot(px - a.x, py - a.y) > radius:
                continue
            yield s

    @staticmethod
    def _move_fields(a: Actor) -> tuple:
        return (ObjectID(a.oid), _F(a.speed if a.walking else 0.0), _F(0.0), _F(a.x), _F(a.y), Heading(a.h))

    # ------------------------------------------------------------ interaction
    def activate(self, session, oid: int, t: float) -> Optional[str]:
        """A player clicked an ambient NPC: stop, face them, say a line."""
        a = self.actors.get(int(oid))
        if a is None:
            return None
        p = getattr(session, "position", (a.x, a.y, 0.0))
        nt = a.now(t)
        a.advance(nt)
        if a.walking:
            rest, cb = a.path[a.leg + 1:], a.after_path
            a.resume = (rest, cb)
        a.stop(heading_to(p[0] - a.x, p[1] - a.y))
        a.hold_until = nt + 8.0
        lines = a.barks or [
            "Can't stop, busy busy!", "Lovely day, isn't it?", "Do I know you?", "Sorry, I'm in a hurry.",
            "Nice to meet you!", "Paradise City never sleeps.", "Hm? Oh - hello there.",
        ]
        return a.rng.choice(lines)


# ==========================================================================
# service
# ==========================================================================

class NpcLife:
    def __init__(self, sectors_getter: Callable[[], Dict[int, set]], send: Optional[Callable] = None,
                 data_dir: Optional[str] = None):
        self.sectors_getter = sectors_getter
        self.data_dir = data_dir
        self.lives: Dict[int, Optional[SectorLife]] = {}
        self.send = send or _write_packet
        self.task: Optional[asyncio.Task] = None
        self.last = None
        self.cpu = 0.0
        self.ticks = 0

    def life(self, sector_id: int) -> Optional[SectorLife]:
        sid = int(sector_id)
        if sid not in self.lives:
            if sid in world_npcs.SECTORS_WITH_LIFE or any(n.behavior for n in world_npcs.all_in_sector(sid)):
                sl = SectorLife(sid, self.data_dir)
                self.lives[sid] = sl if sl.actors else None
                if sl.actors:
                    logging.info("[npc-life] sector %d: %d actors (%d ambient), walk graph %s", sid, len(sl.actors),
                                 sum(1 for a in sl.actors.values() if a.npc.is_ambient),
                                 f"{len(sl.graph.nodes)} nodes" if sl.graph else "none")
            else:
                self.lives[sid] = None
        return self.lives[sid]

    def step(self, t: float, dt: float) -> int:
        c0 = time.perf_counter()
        sent = 0
        for sid, sessions in list(self.sectors_getter().items()):
            if not sessions:
                continue
            sl = self.life(sid)
            if sl is None:
                continue
            for s, msg, fields in sl.tick(t, dt, list(sessions)):
                if self.send(s, msg, fields):
                    sent += 1
        self.cpu += time.perf_counter() - c0
        self.ticks += 1
        return sent

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        last = loop.time()
        while True:
            await asyncio.sleep(TICK)
            now = loop.time()
            try:
                self.step(now, min(1.0, now - last))
            except Exception:
                logging.exception("[npc-life] tick failed")
            last = now
            if self.ticks % 1500 == 0:
                logging.info("[npc-life] %d ticks, avg %.2f ms/tick", self.ticks, 1000 * self.cpu / max(1, self.ticks))

    def activate(self, session, npc) -> Optional[str]:
        sl = self.life(int(npc.sector_id))
        if sl is None:
            return None
        loop_t = asyncio.get_event_loop().time() if self.task else time.monotonic()
        return sl.activate(session, int(npc.oid), loop_t)


def _write_packet(session, msg, fields) -> bool:
    """Queue a packet without awaiting drain; skip congested peers."""
    w = getattr(session, "writer", None)
    if w is None:
        return False
    try:
        tr = w.transport
        if tr is None or tr.is_closing() or tr.get_write_buffer_size() > MAX_WRITE_BUFFER:
            return False
        w.write(build_packet(int(msg), *fields))
        return True
    except Exception:
        logging.debug("[npc-life] write failed", exc_info=True)
        return False


SERVICE: Optional[NpcLife] = None
_ESCORTS = []


def _escorts_fn():
    """server.objectives.escorts_for(avatar_oid) -> [npc oid], if available."""
    if not _ESCORTS:
        try:
            from server import objectives
            _ESCORTS.append(getattr(objectives, "escorts_for", None))
        except Exception:
            _ESCORTS.append(None)
    return _ESCORTS[0]


def start(sectors_getter: Callable[[], Dict[int, set]]) -> NpcLife:
    """Start the background tick (called from game_server.start)."""
    global SERVICE
    SERVICE = NpcLife(sectors_getter)
    SERVICE.task = asyncio.get_running_loop().create_task(SERVICE.run())
    logging.info("[npc-life] started (tick %.2fs, spawn %.0f/%.0f u, max %d visible, %d sectors with life)",
                 TICK, SPAWN_R, DESPAWN_R, MAX_VISIBLE, len(world_npcs.SECTORS_WITH_LIFE))
    return SERVICE


async def on_activate(session, npc) -> None:
    """``executeObjectActionMsg`` on an ambient NPC (game_server hook)."""
    if SERVICE is None:
        return
    line = SERVICE.activate(session, npc)
    if line:
        sl = SERVICE.life(int(npc.sector_id))
        a = sl.actors.get(int(npc.oid)) if sl else None
        if a is not None:
            SERVICE.send(session, P.updateMovementMsg, SectorLife._move_fields(a))
        SERVICE.send(session, P.chatNotificationMsg, (ObjectID(int(npc.oid)), Byte(P.CC_SAY[0]), String(line)))
