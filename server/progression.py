"""Player progression: skill XP/levels, attribute ranks, faction reputation,
per-minigame personal scores, visited districts and achievements.

Everything here speaks the client's native messages
(``updateSkillPointsMsg``/``updateSkillLevelMsg``, ``update<Attr>PointsMsg``/
``update<Attr>RankMsg`` -> ``PlayerProgressLogic`` + ``RankUpEffect``,
``achievementStatesLogMsg``/``updatedAchievementStatesMsg``/
``achievementNotificationMsg`` -> ``AchievementLog``, ``updatePersonalScoreMsg``,
``visitedHubsMsg`` -> city map).

Public event API (for other server modules)
------------------------------------------
::

    from server import progression
    await progression.on_event(avatar, kind, **data)   # avatar = Session or oid
    progression.fire(avatar, kind, **data)             # same, from sync code (schedules a task)

``kind`` values understood here (unknown kinds just bump a counter
``event_<kind>`` and re-check achievements):

======================  ======================================================
minigame_finished       mg_type, result (P.GR_*), score, delta_skill, elapsed,
                        level, duel=False  (wired automatically via minigames)
duel_finished           won (bool), draw (bool), opponent_faction, mg_type
sector_entered          sector_id          (wired automatically: login/portal)
quest_completed         quest_id           (wired automatically: questCompletionMsg)
breakin_completed       sector_id?
loot                    object_oid, items  (wired automatically: takeLootMsg)
purchase                price, stable_id   (wired automatically: buyItemMsg)
trade_completed         partner_oid
group_joined / gang_joined / heart_given / star_given / friend_added
skill_points            amount, by_group=False
reputation              faction, amount
======================  ======================================================

Rank / XP tables are module constants (``RANK_THRESHOLDS``, ``xp_for_level``).
Achievements are parsed from ``data/texts/eng_achievements.csv`` descriptions
(the canonical 7Million achievement list) plus the server-side extras in
``CUSTOM_ACHIEVEMENTS`` (text ids 43001-43099).
"""

from __future__ import annotations

import asyncio
import csv
import datetime as _dt
import logging
import os
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    Boolean as _B, Byte, SignedByte, Short, Int, String, ObjectID, StableID,
    ProgressInt, DisplayOrder, Date, Time,
)

from server import db
from server.handlers import send_packet

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT_DIR = os.path.join(_HERE, "data", "texts")

FT_CURAM, FT_LAWFORD, FT_STIMATO = P.FT_CURAM, P.FT_LAWFORD, P.FT_STIMATO
FACTIONS = (FT_CURAM, FT_LAWFORD, FT_STIMATO)
FACTION_BY_NAME = {"curam": FT_CURAM, "cúram": FT_CURAM, "lawford": FT_LAWFORD,
                   "stimato": FT_STIMATO, "pirates": P.FT_PIRATES}

MINIGAME_TYPES = (P.MC_CodeCracker, P.MC_SecurityHacker, P.MC_LockCracker,
                  P.MC_InterfaceHacker, P.MC_Electricity)
MINIGAME_BY_NAME = {"codecracker": P.MC_CodeCracker, "securityhacker": P.MC_SecurityHacker,
                    "lockcracker": P.MC_LockCracker, "interfacehacker": P.MC_InterfaceHacker,
                    "electricity": P.MC_Electricity}

# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

MAX_SKILL_LEVEL = 30


def xp_for_level(level: int) -> int:
    """Skill points needed to go from ``level`` to ``level + 1``."""
    return 100 * max(1, int(level))


# Points needed for rank 1, 2, ...  (rank 0 = '-' in characterWindow*Rank0).
RANK_THRESHOLDS: Dict[str, List[int]] = {
    # duellist: duels won -> Green, Rookie, Contender, Player, Pro, Master, Grand Master, All Star
    "duellist":   [1, 5, 15, 30, 60, 100, 200, 350],
    # popularity: hearts received -> Single .. Heart of Gold
    "popularity": [1, 5, 15, 30, 60, 100, 200],
    # coolness: stars currently held -> Cool .. Legend
    "coolness":   [1, 3, 6, 10, 20, 35, 50],
    # leadership: crew-leading points -> Rank1 .. Rank6
    "leadership": [10, 50, 150, 400, 1000, 2500],
}
# Reputation ranks: 0 Unfriendly, 1 Neutral, 2 Friendly, 3 Hired, 4 Respected, 5 Honored
REPUTATION_THRESHOLDS = [0, 250, 750, 2000, 5000]
DEFAULT_QUEST_REPUTATION = 50
QUEST_SKILL_POINTS = 25
HEARTS_PER_DAY = 3
ELO_START = 1500
ELO_K = 32

_RANK_MSG = {
    "duellist": (P.updateDuellistPointsMsg, P.updateDuellistRankMsg),
    "popularity": (P.updatePopularityPointsMsg, P.updatePopularityRankMsg),
    "coolness": (P.updateCoolnessPointsMsg, P.updateCoolnessRankMsg),
    "leadership": (P.updateLeadershipPointsMsg, P.updateLeadershipRankMsg),
}

# city-map hub key (data/config/dialogs/cityMap.inc) -> visitedHubsMsg index
HUB_MESSAGE_INDEX = {
    "hubOutskirtsAndMarket": 0, "hubTheSprawlAndTheStrip": 1, "hubBoardwalkAndAllSaints": 2,
    "hubTheBluff": 3, "hubTheBluffIsland": 4, "hubDockside": 5, "hubCasinoRoyale": 6,
    "hubHaven": 7, "hubHareGreenAndPalmView": 8, "hubEastside": 9, "hubWestside": 10,
    "hubCentral": 11,
}
_SECTOR_TO_HUB: Optional[Dict[int, int]] = None


def rank_for(kind: str, points: int) -> int:
    return sum(1 for t in RANK_THRESHOLDS[kind] if points >= t)


def next_threshold(kind: str, points: int) -> int:
    for t in RANK_THRESHOLDS[kind]:
        if points < t:
            return t
    return max(RANK_THRESHOLDS[kind][-1], points)


def reputation_rank(points: int) -> int:
    if points < 0:
        return 0
    return sum(1 for t in REPUTATION_THRESHOLDS if points >= t)


def reputation_next(points: int) -> int:
    for t in REPUTATION_THRESHOLDS:
        if points < t:
            return t
    return max(REPUTATION_THRESHOLDS[-1], points)


# ---------------------------------------------------------------------------
# Schema (owned here; created lazily on first use)
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS progress_counters (
    avatar_oid INTEGER NOT NULL, key TEXT NOT NULL, value INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (avatar_oid, key));
CREATE TABLE IF NOT EXISTS reputation (
    avatar_oid INTEGER NOT NULL, faction INTEGER NOT NULL, points INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (avatar_oid, faction));
CREATE TABLE IF NOT EXISTS mg_scores (
    avatar_oid INTEGER NOT NULL, mg_type INTEGER NOT NULL,
    elo INTEGER NOT NULL DEFAULT 1500, best_time INTEGER NOT NULL DEFAULT 0,
    highest_level INTEGER NOT NULL DEFAULT 0, won INTEGER NOT NULL DEFAULT 0,
    lost INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (avatar_oid, mg_type));
CREATE TABLE IF NOT EXISTS visited_hubs (
    avatar_oid INTEGER NOT NULL, hub_index INTEGER NOT NULL, first_at INTEGER NOT NULL,
    PRIMARY KEY (avatar_oid, hub_index));
CREATE TABLE IF NOT EXISTS stars (
    giver_oid INTEGER NOT NULL, receiver_oid INTEGER NOT NULL, given_at INTEGER NOT NULL,
    PRIMARY KEY (giver_oid, receiver_oid));
"""
_schema_conn = None


def ensure_schema() -> None:
    global _schema_conn
    c = db.conn()
    if _schema_conn is c:
        return
    c.executescript(_SCHEMA)
    _schema_conn = c


def _c():
    ensure_schema()
    return db.conn()


# --- counters ---------------------------------------------------------------

def counter(oid: int, key: str) -> int:
    row = _c().execute("SELECT value FROM progress_counters WHERE avatar_oid=? AND key=?",
                       (int(oid), key)).fetchone()
    return int(row["value"]) if row else 0


def counter_add(oid: int, key: str, delta: int = 1) -> int:
    _c().execute(
        "INSERT INTO progress_counters(avatar_oid, key, value) VALUES (?, ?, ?)"
        " ON CONFLICT(avatar_oid, key) DO UPDATE SET value = value + excluded.value",
        (int(oid), key, int(delta)))
    return counter(oid, key)


def counter_set(oid: int, key: str, value: int) -> None:
    _c().execute(
        "INSERT INTO progress_counters(avatar_oid, key, value) VALUES (?, ?, ?)"
        " ON CONFLICT(avatar_oid, key) DO UPDATE SET value = excluded.value",
        (int(oid), key, int(value)))


# --- reputation ---------------------------------------------------------------

def reputation_points(oid: int, faction: int) -> int:
    row = _c().execute("SELECT points FROM reputation WHERE avatar_oid=? AND faction=?",
                       (int(oid), int(faction))).fetchone()
    return int(row["points"]) if row else 0


def reputation_list(oid: int) -> List[Tuple[int, int, int]]:
    """[(faction, rank, points)] for the three city factions."""
    return [(f, reputation_rank(p), p) for f in FACTIONS for p in (reputation_points(oid, f),)]


# --- stars ----------------------------------------------------------------------

def star_given(giver: int, receiver: int) -> bool:
    return _c().execute("SELECT 1 FROM stars WHERE giver_oid=? AND receiver_oid=?",
                        (int(giver), int(receiver))).fetchone() is not None


def stars_received(oid: int) -> int:
    return int(_c().execute("SELECT COUNT(*) AS n FROM stars WHERE receiver_oid=?",
                            (int(oid),)).fetchone()["n"])


# --- minigame scores ----------------------------------------------------------

def mg_score(oid: int, mg_type: int) -> dict:
    row = _c().execute("SELECT * FROM mg_scores WHERE avatar_oid=? AND mg_type=?",
                       (int(oid), int(mg_type))).fetchone()
    if row is None:
        return {"elo": ELO_START, "best_time": 0, "highest_level": 0, "won": 0, "lost": 0}
    return {k: int(row[k]) for k in ("elo", "best_time", "highest_level", "won", "lost")}


def mg_scores(oid: int) -> Dict[int, dict]:
    return {int(r["mg_type"]): {k: int(r[k]) for k in ("elo", "best_time", "highest_level", "won", "lost")}
            for r in _c().execute("SELECT * FROM mg_scores WHERE avatar_oid=?", (int(oid),)).fetchall()}


def _mg_store(oid: int, mg_type: int, s: dict) -> None:
    _c().execute(
        "INSERT INTO mg_scores(avatar_oid, mg_type, elo, best_time, highest_level, won, lost)"
        " VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(avatar_oid, mg_type) DO UPDATE SET"
        " elo=excluded.elo, best_time=excluded.best_time, highest_level=excluded.highest_level,"
        " won=excluded.won, lost=excluded.lost",
        (int(oid), int(mg_type), int(s["elo"]), int(s["best_time"]), int(s["highest_level"]),
         int(s["won"]), int(s["lost"])))


def elo_expected(a: int, b: int) -> float:
    return 1.0 / (1.0 + 10 ** ((b - a) / 400.0))


def elo_delta(winner_elo: int, loser_elo: int, draw: bool = False) -> int:
    """Points the first player gains (the second loses the same amount)."""
    score = 0.5 if draw else 1.0
    return int(round(ELO_K * (score - elo_expected(winner_elo, loser_elo))))


# --- visited hubs -------------------------------------------------------------

def _sector_hub_map() -> Dict[int, int]:
    global _SECTOR_TO_HUB
    if _SECTOR_TO_HUB is None:
        m: Dict[int, int] = {}
        import json
        path = os.path.join(_HERE, "data", "expansion", "citymap", "citymap_overview.json")
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for hub in json.load(fh).get("hubs", []):
                    idx = HUB_MESSAGE_INDEX.get(hub.get("key"))
                    if idx is not None and hub.get("sector_id"):
                        m[int(hub["sector_id"])] = idx
        except (OSError, ValueError):
            logging.warning("[progress] no citymap overview; visited-hub tracking limited")
        # legacy faction start scenes (server/world.py)
        m.setdefault(100105, HUB_MESSAGE_INDEX["hubOutskirtsAndMarket"])
        m.setdefault(100124, HUB_MESSAGE_INDEX["hubTheSprawlAndTheStrip"])
        m.setdefault(100229, HUB_MESSAGE_INDEX["hubBoardwalkAndAllSaints"])
        _SECTOR_TO_HUB = m
    return _SECTOR_TO_HUB


def hub_index_for_sector(sector_id: int) -> Optional[int]:
    return _sector_hub_map().get(int(sector_id))


def visited_hubs(oid: int) -> set:
    return {int(r["hub_index"]) for r in _c().execute(
        "SELECT hub_index FROM visited_hubs WHERE avatar_oid=?", (int(oid),)).fetchall()}


# ---------------------------------------------------------------------------
# Achievements
# ---------------------------------------------------------------------------

@dataclass
class AchievementDef:
    sid: int
    value: int           # 1 bronze .. 4 diamond
    order: int
    metric: str          # key evaluated by _metric()
    target: int
    first: bool = False  # "First person in the city to ..."
    faction: int = 0     # required own faction (0 = any)
    title: str = ""
    category: str = ""

    @property
    def is_progress(self) -> bool:
        return self.target > 1 and not self.first


# Server-side extras (texts appended to data/texts/*_achievements.csv, ids 43001+)
# sid: (category, value, metric, target, name, description, title)
CUSTOM_ACHIEVEMENTS: Dict[int, tuple] = {
    43001: ("General", 1, "minigames_won", 1, "First Victory", "Win your first mini-game.", ""),
    43002: ("General", 2, "minigames_won", 25, "Mini-Game Enthusiast", "Win 25 mini-games.", ""),
    43003: ("General", 1, "hubs_visited", 3, "Sightseer", "Visit 3 districts of Paradise City.", ""),
    43004: ("General", 3, "hubs_visited", 12, "Tour Guide", "Visit all 12 districts of Paradise City.", "Tour Guide"),
    43005: ("Duelist", 1, "duels_won", 1, "First Blood", "Win your first duel.", ""),
    43006: ("Duelist", 2, "duels_won", 10, "Duel Veteran", "Win 10 duels.", ""),
    43007: ("General", 1, "trades_completed", 1, "Dealmaker", "Complete a trade with another player.", ""),
    43008: ("General", 1, "group_joined", 1, "Crew Member", "Join a crew.", ""),
    43009: ("General", 1, "gang_joined", 1, "Gangster", "Found or join a gang.", "Gangster"),
    43010: ("Popularity", 1, "hearts_given", 10, "Big Heart", "Give 10 Hearts to other players.", ""),
    43011: ("General", 1, "purchases", 10, "Shopper", "Buy 10 items from vendors.", ""),
    43012: ("General", 2, "loot_containers", 25, "Treasure Hunter", "Loot 25 containers.", ""),
    43013: ("General", 1, "friends", 5, "Social Butterfly", "Have 5 friends on your friends list.", ""),
}

_DEFS: Dict[int, AchievementDef] = {}
_TITLES: Dict[int, str] = {}

_FAC_RE = r"(?:the )?(lawford|curam|cúram|stimato)(?: connection| brotherhood)?"
_RANK_NAMES = {
    "popularity": ["single", "sweetie", "peachy", "luv", "adored", "irresistible", "heart of gold"],
    "coolness": ["cool", "coolio", "b-lebrity", "celebrity", "star", "superstar", "legend"],
    "duellist": ["green", "rookie", "contender", "player", "pro", "master", "grand master", "all star"],
}
_REP_NAMES = {"unfriendly": 0, "neutral": 1, "friendly": 2, "hired": 3, "respected": 4, "honored": 5}


def _fac(name: str) -> int:
    return FACTION_BY_NAME.get(name.lower(), 0)


def _tier(metric: str, target: int) -> int:
    """Bronze/Silver/Gold for the canonical series (not in the CSV)."""
    tiers = {
        "quests_completed": (25, 100), "breakins_completed": (10, 250),
        "skill_level": (10, 20), "duels_won_vs": (50, 200), "duels_won_each": (100, 500),
        "elo": (1800, 2400), "elo_all": (1600, 2000), "daily_quests": (25, 200),
    }
    for prefix, (silver, gold) in tiers.items():
        if metric.startswith(prefix):
            return 3 if target >= gold else 2 if target >= silver else 1
    if metric.endswith("_rank"):
        return 3 if target >= 5 else 2 if target >= 3 else 1
    if metric.startswith("rep_rank"):
        return {3: 1, 4: 2, 5: 3}.get(target, 1)
    return 1


def parse_achievement(sid: int, desc: str) -> Optional[Tuple[str, int, bool, int]]:
    """Description -> (metric, target, first, required_faction)."""
    d = desc.strip().rstrip(".").strip()
    first, req_fac = False, 0
    m = re.match(r"first (person|lawford|curam|cúram|stimato) in the city to (.*)$", d, re.I)
    if m:
        first = True
        if m.group(1).lower() != "person":
            req_fac = _fac(m.group(1))
        d = m.group(2)
        d = re.sub(r"^achieve ", "reach ", d, flags=re.I)
    dl = d.lower()
    pats = [
        (rf"^complete (\d+) daily quests for {_FAC_RE}$", lambda g: (f"daily_quests_{_fac(g[1])}", int(g[0]))),
        (rf"^complete (\d+) quests for {_FAC_RE}$", lambda g: (f"quests_completed_{_fac(g[1])}", int(g[0]))),
        (r"^complete (\d+) quests$", lambda g: ("quests_completed", int(g[0]))),
        (r"^complete (\d+) break-ins$", lambda g: ("breakins_completed", int(g[0]))),
        (r"^reach (popularity|coolness|duelist) rank: (.+)$",
         lambda g: (("duellist" if g[0] == "duelist" else g[0]) + "_rank",
                    _RANK_NAMES["duellist" if g[0] == "duelist" else g[0]].index(g[1].strip()) + 1)),
        (rf"^reach (hired|respected|honored) reputation with {_FAC_RE}$",
         lambda g: (f"rep_rank_{_fac(g[1])}", _REP_NAMES[g[0]])),
        (rf"^reach level (\d+) as {_FAC_RE}$", lambda g: (f"skill_level@{_fac(g[1])}", int(g[0]))),
        (r"^reach level (\d+)$", lambda g: ("skill_level", int(g[0]))),
        (rf"^win one duel against a member of {_FAC_RE}$", lambda g: (f"duels_won_vs_{_fac(g[0])}", 1)),
        (rf"^win (\d+) duels against members of {_FAC_RE}$", lambda g: (f"duels_won_vs_{_fac(g[1])}", int(g[0]))),
        (r"^win (\d+) duels against each faction$", lambda g: ("duels_won_each", int(g[0]))),
        (r"^reach (\d+) personal score with (\w+)$",
         lambda g: (f"elo_{MINIGAME_BY_NAME[g[1].lower()]}", int(g[0]))),
        (r"^reach (\d+) with all mini-games$", lambda g: ("elo_all", int(g[0]))),
    ]
    for pat, fn in pats:
        mm = re.match(pat, dl, re.I)
        if mm:
            try:
                metric, target = fn(mm.groups())
            except (KeyError, ValueError):
                return None
            if metric.startswith("skill_level@"):
                metric, req_fac = "skill_level", int(metric.split("@")[1])
            return metric, int(target), first, req_fac
    return None


def _read_csv(path: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for row in csv.reader(fh, delimiter=";", quotechar='"', skipinitialspace=True):
                if len(row) == 3:
                    out[row[1]] = row[2]
    except OSError:
        logging.warning("[progress] cannot read %s", path)
    return out


def load_achievements() -> Dict[int, AchievementDef]:
    global _DEFS, _TITLES
    texts = _read_csv(os.path.join(TEXT_DIR, "eng_achievements.csv"))
    sids = sorted({int(k.split(".")[0]) for k in texts if k.endswith(".name") and k.split(".")[0].isdigit()})
    defs: Dict[int, AchievementDef] = {}
    for order, sid in enumerate(sids):
        if sid in CUSTOM_ACHIEVEMENTS:
            cat, value, metric, target, _n, _d, title = CUSTOM_ACHIEVEMENTS[sid]
            defs[sid] = AchievementDef(sid, value, order, metric, target, title=title, category=cat)
            continue
        parsed = parse_achievement(sid, texts.get(f"{sid}.description", ""))
        if parsed is None:
            logging.info("[progress] achievement %d has no server criteria (%r)", sid,
                         texts.get(f"{sid}.description", ""))
            continue
        metric, target, first, req_fac = parsed
        value = 4 if first else _tier(metric, target)
        defs[sid] = AchievementDef(sid, value, order, metric, target, first=first, faction=req_fac,
                                   title=texts.get(f"{sid}.title", ""),
                                   category=texts.get(f"{sid}.category", ""))
    # custom achievements whose texts were not (yet) appended still work server-side
    for sid, (cat, value, metric, target, _n, _d, title) in CUSTOM_ACHIEVEMENTS.items():
        if sid not in defs:
            defs[sid] = AchievementDef(sid, value, len(defs) + 1000, metric, target, title=title, category=cat)
    _DEFS = defs
    _TITLES = {sid: d.title for sid, d in defs.items() if d.title}
    logging.info("[progress] %d achievements loaded (%d with titles)", len(defs), len(_TITLES))
    return defs


def achievement_defs() -> Dict[int, AchievementDef]:
    if not _DEFS:
        load_achievements()
    return _DEFS


def title_for(sid: int) -> str:
    achievement_defs()
    return _TITLES.get(int(sid), "")


def _metric(oid: int, av, metric: str, cache: dict) -> int:
    if metric in cache:
        return cache[metric]
    if metric == "skill_level":
        v = int(av["skill_level"])
    elif metric.endswith("_rank") and metric.split("_")[0] in RANK_THRESHOLDS:
        kind = metric.split("_")[0]
        v = rank_for(kind, _attr_points(oid, av, kind))
    elif metric.startswith("rep_rank_"):
        v = reputation_rank(reputation_points(oid, int(metric.rsplit("_", 1)[1])))
    elif metric == "duels_won_each":
        v = min(counter(oid, f"duels_won_vs_{f}") for f in FACTIONS)
    elif metric == "elo_all":
        s = mg_scores(oid)
        v = min((s.get(t, {}).get("elo", ELO_START) for t in MINIGAME_TYPES), default=ELO_START)
    elif metric.startswith("elo_"):
        v = mg_score(oid, int(metric[4:]))["elo"]
    elif metric == "hubs_visited":
        v = len(visited_hubs(oid))
    elif metric == "friends":
        v = len(db.friends_of(oid))
    else:
        v = counter(oid, metric)
    cache[metric] = v
    return v


def _first_taken(sid: int, oid: int) -> bool:
    return db.conn().execute(
        "SELECT 1 FROM achievements WHERE achievement_id=? AND completed=1 AND avatar_oid<>?",
        (int(sid), int(oid))).fetchone() is not None


def _achievement_rows(oid: int) -> Dict[int, Any]:
    return {int(r["achievement_id"]): r for r in db.achievements_of(int(oid))}


def _ach_record(d: AchievementDef, progress: int, completed: bool, completed_at: Optional[int]) -> tuple:
    if completed and completed_at:
        t = _dt.datetime.fromtimestamp(int(completed_at))
        date, tm = Date(t.year, t.month, t.day), Time(t.hour, t.minute, t.second)
    else:
        date, tm = Date(0, 0, 0), Time(0, 0, 0)
    if d.is_progress:
        crit = {_B(True): (ProgressInt(min(int(progress), d.target), d.target),)}
    else:
        crit = {_B(False): (_B(bool(completed)),)}
    return (StableID(d.sid), Byte(d.value), DisplayOrder(d.order), _B(bool(completed)), _B(True),
            date, tm, {_B(False): (crit,)})


def achievement_log_records(oid: int) -> List[tuple]:
    rows = _achievement_rows(oid)
    out = []
    for sid, d in sorted(achievement_defs().items()):
        r = rows.get(sid)
        out.append(_ach_record(d, int(r["progress"]) if r else 0, bool(r["completed"]) if r else False,
                               r["completed_at"] if r else None))
    return out


async def check_achievements(avatar: Any, metrics: Optional[Iterable[str]] = None) -> List[int]:
    """Re-evaluate achievements (optionally only those using ``metrics``);
    persist progress, push updates and unlock notifications.  Returns the
    newly completed achievement ids."""
    oid, session = _resolve(avatar)
    if oid is None:
        return []
    av = db.get_avatar(oid)
    if av is None:
        return []
    wanted = set(metrics) if metrics is not None else None
    rows = _achievement_rows(oid)
    cache: dict = {}
    changed: List[tuple] = []
    unlocked: List[int] = []
    for sid, d in achievement_defs().items():
        if wanted is not None and d.metric not in wanted:
            continue
        r = rows.get(sid)
        if r is not None and r["completed"]:
            continue
        cur = _metric(oid, av, d.metric, cache)
        done = cur >= d.target and (not d.faction or int(av["faction"]) == d.faction)
        if done and d.first and _first_taken(sid, oid):
            done = False
        prog = min(cur, d.target)
        old = int(r["progress"]) if r is not None else 0
        if not done and prog == old:
            continue
        if not done and not d.is_progress:
            continue
        db.update_achievement(oid, sid, prog, done)
        changed.append(_ach_record(d, prog, done, int(time.time()) if done else None))
        if done:
            unlocked.append(sid)
    if session is not None and changed:
        await _send(session, P.updatedAchievementStatesMsg, changed)
        for sid in unlocked:
            await _broadcast_sector(session, P.achievementNotificationMsg, ObjectID(oid), StableID(sid))
    if unlocked:
        logging.info("[progress] oid=%d unlocked achievements %s", oid, unlocked)
    return unlocked


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

def _gs():
    from server import game_server
    return game_server


def _resolve(avatar: Any) -> Tuple[Optional[int], Any]:
    if avatar is None:
        return None, None
    if isinstance(avatar, int):
        return int(avatar), _gs().ONLINE.get(int(avatar))
    oid = getattr(avatar, "avatar_oid", None)
    return (int(oid) if oid is not None else None), avatar


async def _send(session, msg, *fields) -> None:
    if session is None:
        return
    try:
        await send_packet(session, msg, *fields)
    except (ConnectionError, OSError, RuntimeError):
        logging.debug("[progress] send %s failed", msg, exc_info=True)


async def _broadcast_sector(session, msg, *fields, include_self: bool = False) -> None:
    gs = _gs()
    for peer in gs._sector_peers(session.sector_id, exclude_oid=None if include_self else session.avatar_oid):
        await _send(peer, msg, *fields)


# ---------------------------------------------------------------------------
# Character statistics (replaces the placeholder in game_server)
# ---------------------------------------------------------------------------

def _attr_points(oid: int, av, kind: str) -> int:
    if kind == "coolness":
        return stars_received(oid)
    if kind == "duellist":
        return counter(oid, "duels_won")
    return int(av[f"{kind}_pts"])


def _attr_progress(oid: int, av, kind: str) -> ProgressInt:
    if kind == "duellist":     # DuelDialog shows progress.current as the duel score
        return ProgressInt(counter(oid, "duels_won"), counter(oid, "duels_total"))
    pts = _attr_points(oid, av, kind)
    return ProgressInt(pts, next_threshold(kind, pts))


def pc_statistics(av, viewer_oid: Optional[int] = None) -> tuple:
    oid = int(av["object_id"])
    reps = [(StableID(f), Byte(r), ProgressInt(max(p, 0), reputation_next(p))) for f, r, p in reputation_list(oid)]
    star = 0
    if viewer_oid is not None and int(viewer_oid) != oid:
        star = 2 if star_given(int(viewer_oid), oid) else 1
    title = int(av["title_id"])
    if title > 0 and not title_for(title):
        title = 0
    fields = [String(av["name"][:16] or "Player"), reps]
    for kind in ("duellist", "popularity", "coolness", "leadership"):
        fields += [Byte(rank_for(kind, _attr_points(oid, av, kind))), _attr_progress(oid, av, kind)]
    fields += [Byte(star), StableID(title)]
    return tuple(fields)


async def send_player_stats(session, av) -> None:
    """``updateCharacterStatisticsMsg`` (+ personal scores) about ``av`` to ``session``."""
    if session is None or av is None:
        return
    await _send(session, P.updateCharacterStatisticsMsg,
                ObjectID(int(av["object_id"])), Byte(int(av["skill_level"])), StableID(int(av["faction"])),
                {_B(True): pc_statistics(av, getattr(session, "avatar_oid", None))})
    scores = mg_scores(int(av["object_id"]))
    if scores:
        await _send(session, P.updatePersonalScoreMsg, ObjectID(int(av["object_id"])),
                    [(Byte(t), Short(min(s["best_time"], 32767)), Byte(min(s["highest_level"], 255)),
                      Short(min(s["elo"], 32767)), Int(s["won"]), Int(s["lost"])) for t, s in sorted(scores.items())])


async def refresh_stats_everywhere(oid: int) -> None:
    """Re-send ``oid``'s statistics to itself and every sector peer."""
    gs = _gs()
    av = db.get_avatar(oid)
    sess = gs.ONLINE.get(int(oid))
    if av is None or sess is None:
        return
    await send_player_stats(sess, av)
    for peer in gs._sector_peers(sess.sector_id, exclude_oid=oid):
        await send_player_stats(peer, av)


def skill_progress(av) -> ProgressInt:
    lvl = int(av["skill_level"])
    return ProgressInt(int(av["skill_points"]), xp_for_level(lvl))


async def send_visited_hubs(session) -> None:
    v = visited_hubs(session.avatar_oid) if session.avatar_oid is not None else set()
    await _send(session, P.visitedHubsMsg, *[_B(i in v) for i in range(12)])


async def send_achievement_log(session) -> None:
    if session.avatar_oid is None:
        return
    await _send(session, P.achievementStatesLogMsg, achievement_log_records(session.avatar_oid))


async def send_login_state(session) -> None:
    """Called after the stock post-login burst: progression state the stub
    server never sent (skill progress, achievement log, visited hubs)."""
    oid = session.avatar_oid
    av = db.get_avatar(oid)
    if av is None:
        return
    await _send(session, P.updateSkillPointsMsg, Int(0), skill_progress(av), _B(False))
    await send_achievement_log(session)
    await send_visited_hubs(session)
    await check_achievements(session)


# ---------------------------------------------------------------------------
# Mutators
# ---------------------------------------------------------------------------

async def add_skill_points(avatar: Any, delta: int, by_group: bool = False) -> int:
    """Grant skill XP; handles level-ups (``updateSkillLevelMsg`` to self +
    sector, RankUpEffect on the client).  Returns the new level."""
    oid, session = _resolve(avatar)
    if oid is None or delta <= 0:
        return 0
    av = db.get_avatar(oid)
    if av is None:
        return 0
    lvl, pts = int(av["skill_level"]), int(av["skill_points"]) + int(delta)
    old_lvl = lvl
    while lvl < MAX_SKILL_LEVEL and pts >= xp_for_level(lvl):
        pts -= xp_for_level(lvl)
        lvl += 1
    if lvl >= MAX_SKILL_LEVEL:
        pts = min(pts, xp_for_level(lvl))
    db.conn().execute("UPDATE avatars SET skill_level=?, skill_points=? WHERE object_id=?", (lvl, pts, oid))
    counter_add(oid, "skill_points_total", int(delta))
    if session is not None:
        await _send(session, P.updateSkillPointsMsg, Int(int(delta)), ProgressInt(pts, xp_for_level(lvl)), _B(bool(by_group)))
    if lvl != old_lvl:
        if session is not None:
            msg = (ObjectID(oid), SignedByte(lvl - old_lvl), Byte(lvl))
            await _send(session, P.updateSkillLevelMsg, *msg)
            await _broadcast_sector(session, P.updateSkillLevelMsg, *msg)
        # hearts regrow on level-up
        from server import social
        await social.refill_hearts(oid, session)
        await check_achievements(oid, ["skill_level"])
    return lvl


async def add_attribute_points(avatar: Any, kind: str, delta: int, giver_oid: Optional[int] = None) -> None:
    """duellist / popularity / leadership (coolness is derived from stars:
    call after changing the stars table with ``delta`` = +-1)."""
    oid, session = _resolve(avatar)
    if oid is None:
        return
    av = db.get_avatar(oid)
    if av is None:
        return
    before = _attr_points(oid, av, kind) - (delta if kind in ("coolness", "duellist") else 0)
    if kind in ("popularity", "leadership"):
        db.conn().execute(f"UPDATE avatars SET {kind}_pts = MAX(0, {kind}_pts + ?) WHERE object_id=?", (int(delta), oid))
        av = db.get_avatar(oid)
    after = _attr_points(oid, av, kind)
    old_rank, new_rank = rank_for(kind, before), rank_for(kind, after)
    db.conn().execute(f"UPDATE avatars SET {kind}_rank=? WHERE object_id=?", (new_rank, oid))
    if kind == "coolness":
        db.conn().execute("UPDATE avatars SET coolness_pts=? WHERE object_id=?", (after, oid))
    if kind == "duellist":
        db.conn().execute("UPDATE avatars SET duellist_pts=? WHERE object_id=?", (after, oid))
    pts_msg, rank_msg = _RANK_MSG[kind]
    if session is not None:
        prog = _attr_progress(oid, av, kind)
        if kind == "coolness":
            await _send(session, pts_msg, Int(int(delta)), prog, ObjectID(int(giver_oid or 0)))
        else:
            await _send(session, pts_msg, Int(int(delta)), prog)
        if new_rank != old_rank:
            msg = (ObjectID(oid), SignedByte(new_rank - old_rank), Byte(new_rank))
            await _send(session, rank_msg, *msg)
            await _broadcast_sector(session, rank_msg, *msg)
    await check_achievements(oid, [f"{kind}_rank"])


async def add_reputation(avatar: Any, faction: int, delta: int) -> None:
    oid, session = _resolve(avatar)
    if oid is None or not delta or int(faction) not in FACTIONS + (P.FT_PIRATES,):
        return
    before = reputation_points(oid, faction)
    after = max(0, before + int(delta))
    _c().execute(
        "INSERT INTO reputation(avatar_oid, faction, points) VALUES (?, ?, ?)"
        " ON CONFLICT(avatar_oid, faction) DO UPDATE SET points=excluded.points",
        (oid, int(faction), after))
    if session is not None:
        await _send(session, P.updateFactionReputationPointsMsg, Int(int(delta)),
                    ProgressInt(after, reputation_next(after)), StableID(int(faction)))
        r0, r1 = reputation_rank(before), reputation_rank(after)
        if r0 != r1:
            msg = (ObjectID(oid), SignedByte(r1 - r0), Byte(r1), StableID(int(faction)))
            await _send(session, P.updateFactionReputationRankMsg, *msg)
            await _broadcast_sector(session, P.updateFactionReputationRankMsg, *msg)
    await check_achievements(oid, [f"rep_rank_{int(faction)}"])


def record_minigame(oid: int, mg_type: int, won: bool, elapsed: int = 0, level: int = 0,
                    elo_change: int = 0, played: bool = True) -> dict:
    s = mg_score(oid, mg_type)
    if played:
        s["won" if won else "lost"] += 1
    if won and elapsed > 0 and (s["best_time"] == 0 or elapsed < s["best_time"]):
        s["best_time"] = int(elapsed)
    s["highest_level"] = max(s["highest_level"], int(level))
    s["elo"] = max(0, s["elo"] + int(elo_change))
    _mg_store(oid, mg_type, s)
    return s


async def visit_sector(avatar: Any, sector_id: int) -> None:
    oid, session = _resolve(avatar)
    idx = hub_index_for_sector(sector_id)
    if oid is None or idx is None:
        return
    cur = _c().execute("INSERT OR IGNORE INTO visited_hubs(avatar_oid, hub_index, first_at) VALUES (?, ?, ?)",
                       (oid, idx, int(time.time())))
    if cur.rowcount and session is not None:
        await send_visited_hubs(session)
        await check_achievements(oid, ["hubs_visited"])


# ---------------------------------------------------------------------------
# Event API
# ---------------------------------------------------------------------------

def _quest_faction(qid: int) -> int:
    from server import quests
    q = quests.get(qid) or {}
    f = q.get("faction")
    if isinstance(f, int) or (isinstance(f, str) and f.isdigit()):
        return int(f)
    return FACTION_BY_NAME.get(str(f or "").lower(), 0)


async def on_event(avatar: Any, kind: str, **data) -> None:
    """Single entry point for progression-relevant events (see module doc)."""
    oid, session = _resolve(avatar)
    if oid is None:
        return
    try:
        await _dispatch(oid, session, kind, data)
    except Exception:
        logging.exception("[progress] on_event %s failed for oid=%s", kind, oid)


def fire(avatar: Any, kind: str, **data) -> None:
    """Fire-and-forget variant of :func:`on_event` for synchronous callers."""
    try:
        asyncio.get_running_loop().create_task(on_event(avatar, kind, **data))
    except RuntimeError:
        logging.debug("[progress] fire(%s) without a running loop", kind)


async def _dispatch(oid: int, session, kind: str, data: dict) -> None:
    if kind == "minigame_finished":
        result = int(data.get("result", P.GR_Defeat))
        mg = int(data.get("mg_type", 0))
        won = result == P.GR_Victory
        counter_add(oid, "minigames_played")
        if won:
            counter_add(oid, "minigames_won")
        if not data.get("duel") and mg and result != P.GR_Cancel:
            record_minigame(oid, mg, won, int(data.get("elapsed", 0)), int(data.get("level", 0)))
            if session is not None:
                av = db.get_avatar(oid)
                if av is not None:
                    await send_player_stats(session, av)
        delta = int(data.get("delta_skill", 0))
        if delta > 0:
            await add_skill_points(oid, delta)
            await _share_with_group(oid, session, delta)
        await check_achievements(oid, ["minigames_won", "minigames_played"])
    elif kind == "duel_finished":
        counter_add(oid, "duels_total")
        if data.get("won"):
            counter_add(oid, "duels_won")
            of = int(data.get("opponent_faction", 0))
            if of:
                counter_add(oid, f"duels_won_vs_{of}")
        await add_attribute_points(oid, "duellist", 1 if data.get("won") else 0)
        await check_achievements(oid, ["duels_won", "duels_won_each"] + [f"duels_won_vs_{f}" for f in FACTIONS]
                                 + [f"elo_{t}" for t in MINIGAME_TYPES] + ["elo_all"])
    elif kind == "sector_entered":
        await visit_sector(oid, int(data.get("sector_id", 0)))
    elif kind == "quest_completed":
        await _on_quest_completed(oid, int(data.get("quest_id", 0)))
    elif kind == "breakin_completed":
        counter_add(oid, "breakins_completed")
        await check_achievements(oid, ["breakins_completed"])
    elif kind == "loot":
        counter_add(oid, "loot_containers")
        await check_achievements(oid, ["loot_containers"])
    elif kind == "purchase":
        counter_add(oid, "purchases")
        await check_achievements(oid, ["purchases"])
    elif kind == "skill_points":
        await add_skill_points(oid, int(data.get("amount", 0)), bool(data.get("by_group", False)))
    elif kind == "reputation":
        await add_reputation(oid, int(data.get("faction", 0)), int(data.get("amount", 0)))
    elif kind in ("trade_completed", "group_joined", "gang_joined", "hearts_given", "heart_given",
                  "star_given", "friend_added"):
        key = {"heart_given": "hearts_given", "trade_completed": "trades_completed"}.get(kind, kind)
        if key not in ("friend_added",):
            counter_add(oid, key)
        await check_achievements(oid, [key, "friends"])
    else:
        counter_add(oid, f"event_{kind}")
        await check_achievements(oid)


async def _on_quest_completed(oid: int, qid: int) -> None:
    from server import quests
    q = quests.get(qid) or {}
    counter_add(oid, "quests_completed")
    fac = _quest_faction(qid)
    if fac:
        counter_add(oid, f"quests_completed_{fac}")
        if q.get("is_daily"):
            counter_add(oid, f"daily_quests_{fac}")
    # reputation: explicit quest rewards, else a default bump for the quest's faction
    reps = []
    try:
        reps = list(quests.reputation_rewards(qid))
    except Exception:
        reps = [(int(f), int(a)) for f, a in q.get("reputation_rewards", [])]
    if not reps and fac in FACTIONS:
        reps = [(fac, DEFAULT_QUEST_REPUTATION)]
    for f, a in reps:
        await add_reputation(oid, f, a)
    sp = 0
    try:
        sp = int(quests.skill_points_reward(qid))
    except Exception:
        sp = int(q.get("skill_points_reward", 0) or 0)
    await add_skill_points(oid, sp or QUEST_SKILL_POINTS * max(1, int(q.get("skill_required", 1) or 1)))
    await check_achievements(oid, ["quests_completed", f"quests_completed_{fac}", f"daily_quests_{fac}"])


async def _share_with_group(oid: int, session, delta: int) -> None:
    """Crew members in the same sector get half the skill points
    (``byGroupMember``); the crew leader earns leadership."""
    from server import social
    grp = social.group_of(oid)
    if grp is None or session is None:
        return
    share = max(1, delta // 2)
    for m in grp.members:
        if m == oid:
            continue
        ms = _gs().ONLINE.get(m)
        if ms is not None and ms.sector_id == session.sector_id:
            await add_skill_points(m, share, by_group=True)
    if grp.leader != oid:
        await add_attribute_points(grp.leader, "leadership", 1)


def init() -> None:
    ensure_schema()
    load_achievements()
