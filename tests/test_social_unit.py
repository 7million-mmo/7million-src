#!/usr/bin/env python3
"""Fake-session unit tests for server/social.py, agreements.py, progression.py.

Runs against a throw-away SQLite file; no sockets.  ::

    python3 tests/test_social_unit.py -v
"""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
_TMP = tempfile.mkdtemp(prefix="7m_social_test_")
os.environ["SVR_DB_PATH"] = os.path.join(_TMP, "t.db")
os.environ.setdefault("SVR_NEWSPAPER_DIR", os.path.join(_TMP, "news"))

from server import quests  # noqa: E402,F401  (bootstraps the client import path)
from server import db  # noqa: E402
db.init_db(os.environ["SVR_DB_PATH"])
from server import game_server as gs, minigames, progression, social, agreements, social_hooks  # noqa: E402
from server.handlers import Session  # noqa: E402
from client.libs.network import Protocol as P  # noqa: E402
from client.libs.network.Packet import parsePacket  # noqa: E402
from proto.libs.activator._activator_impl import ByteBufferReader  # noqa: E402

social_hooks.install()


class FakeWriter:
    def __init__(self):
        self.frames = []

    def write(self, data: bytes):
        self.frames.append(data)

    async def drain(self):
        pass

    def msgs(self):
        out = []
        for fr in self.frames:
            payload = fr[2:]
            if payload and payload[0] >= 0xF0:
                continue
            mid, serial, data = parsePacket(ByteBufferReader(payload), P.serverToClient)
            out.append((P.messageIdToString[mid], data))
        return out

    def names(self):
        return [n for n, _ in self.msgs()]

    def last(self, name):
        got = [d for n, d in self.msgs() if n == name]
        return got[-1] if got else None


_n = [0]


def make_player(name=None, faction=P.FT_LAWFORD, sector=100124, cash=1000):
    _n[0] += 1
    name = name or f"P{_n[0]}x"
    db.create_account(name.lower(), "pw")
    oid = db.create_avatar(name.lower(), name, faction=faction, sector_id=sector)
    db.conn().execute("UPDATE avatars SET cash=? WHERE object_id=?", (cash, oid))
    s = Session(writer=FakeWriter())
    s.username, s.avatar_oid, s.sector_id = name.lower(), oid, sector
    gs.ONLINE[oid] = s
    gs._sector_set(sector).add(s)
    return s


def run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


class Base(unittest.TestCase):
    def tearDown(self):
        for s in list(gs.ONLINE.values()):
            run(social_hooks.on_disconnect(s))
        gs.ONLINE.clear()
        gs.SECTORS.clear()
        minigames.ACTIVE_GAMES.clear()
        agreements.AGREEMENTS.clear()


class TestProgressionTables(Base):
    def test_all_canonical_achievements_parse(self):
        defs = progression.load_achievements()
        texts = progression._read_csv(os.path.join(progression.TEXT_DIR, "eng_achievements.csv"))
        sids = {int(k.split(".")[0]) for k in texts if k.endswith(".name")}
        self.assertEqual(sids - set(defs), set())
        self.assertEqual(defs[22080].metric, "quests_completed")
        self.assertTrue(defs[22080].first)
        self.assertEqual((defs[31307].metric, defs[31307].target, defs[31307].faction), ("skill_level", 15, P.FT_LAWFORD))
        self.assertEqual((defs[22129].metric, defs[22129].target), ("popularity_rank", 7))
        self.assertEqual(defs[31327].metric, f"elo_{P.MC_LockCracker}")
        self.assertEqual(defs[43005].metric, "duels_won")

    def test_ranks(self):
        self.assertEqual(progression.rank_for("duellist", 0), 0)
        self.assertEqual(progression.rank_for("duellist", 1), 1)
        self.assertEqual(progression.rank_for("duellist", 350), 8)
        self.assertEqual(progression.next_threshold("coolness", 1), 3)
        self.assertEqual(progression.reputation_rank(0), 1)
        self.assertEqual(progression.reputation_rank(5000), 5)
        self.assertGreater(progression.elo_delta(1500, 1500), 0)

    def test_skill_levels_and_achievement(self):
        a = make_player()
        run(progression.add_skill_points(a, 450))          # 100 + 200 -> level 3, 150 left
        av = db.get_avatar(a.avatar_oid)
        self.assertEqual((av["skill_level"], av["skill_points"]), (3, 150))
        lv = [d for n, d in a.writer.msgs() if n == "updateSkillLevelMsg"]
        self.assertEqual(int(lv[-1][2]), 3)
        self.assertIn("heartsAvailableMsg", a.writer.names())  # refill on level-up

    def test_minigame_finished_and_hubs(self):
        a = make_player()
        run(progression.on_event(a, "minigame_finished", mg_type=P.MC_CodeCracker, result=P.GR_Victory,
                                 score=1000, delta_skill=10, elapsed=40, level=1))
        self.assertEqual(progression.counter(a.avatar_oid, "minigames_won"), 1)
        done = {int(r["achievement_id"]) for r in db.achievements_of(a.avatar_oid) if r["completed"]}
        self.assertIn(43001, done)
        run(progression.on_event(a, "sector_entered", sector_id=100131))
        self.assertIn(1, progression.visited_hubs(a.avatar_oid))
        self.assertEqual(progression.mg_score(a.avatar_oid, P.MC_CodeCracker)["won"], 1)


class TestTrade(Base):
    def _item(self, s, slot, sid=1824):
        db.add_item(s.avatar_oid, P.BI_MainBag, slot, item_type=P.IT_VALUABLE, stable_id=sid, price=5)

    def test_atomic_swap(self):
        a, b = make_player(), make_player()
        for r in db.items_for(a.avatar_oid) + db.items_for(b.avatar_oid):
            db.conn().execute("DELETE FROM items WHERE item_id=?", (r["item_id"],))
        self._item(a, 3, 777)
        run(agreements.initiate(a, 11, b.avatar_oid, "trade"))
        self.assertEqual(a.writer.last("startTradeMsg")[0], 11)
        run(agreements.move_item(a, 12, P.BI_MainBag, 3, P.BI_OwnTradeBag, 0))
        self.assertIsNotNone(a.writer.last("exchangeBagItemsMsg"))
        self.assertEqual(int(b.writer.last("placeValuableItemMsg")[1]), P.BI_OtherTradeBag)
        run(agreements.choose_cash(b, 13, 250))
        run(agreements.accept(a))
        run(agreements.accept(b))
        self.assertIn("closeTradeNotificationMsg", a.writer.names())
        rows = db.items_for(b.avatar_oid)
        self.assertEqual([(int(r["stable_id"]), int(r["bag_id"])) for r in rows], [(777, P.BI_MainBag)])
        self.assertEqual(db.items_for(a.avatar_oid), [])
        self.assertEqual(db.adjust_cash(a.avatar_oid, 0), 1250)
        self.assertEqual(db.adjust_cash(b.avatar_oid, 0), 750)
        self.assertIsNone(agreements.agreement_of(a.avatar_oid))
        self.assertEqual(progression.counter(a.avatar_oid, "trades_completed"), 1)

    def test_no_space_and_cancel_returns_items(self):
        a, b = make_player(), make_player()
        self._item(a, 5, 778)
        for i in range(24):
            if db.item_at(b.avatar_oid, P.BI_MainBag, i) is None:
                self._item(b, i, 1)
        run(agreements.initiate(a, 1, b.avatar_oid, "trade"))
        run(agreements.move_item(a, 2, P.BI_MainBag, 5, P.BI_OwnTradeBag, 0))
        self.assertIsNotNone(db.item_at(a.avatar_oid, P.BI_OwnTradeBag, 0))
        run(agreements.accept(a)); run(agreements.accept(b))
        rej = b.writer.last("rejectedMsg")
        self.assertEqual(int(rej[1]), agreements.R_NO_SPACE_TRADE)
        self.assertIsNotNone(agreements.agreement_of(a.avatar_oid))
        run(agreements.cancel(b))
        self.assertIn("cancelAgreementNotificationMsg", a.writer.names())
        self.assertIsNotNone(db.item_at(a.avatar_oid, P.BI_MainBag, 5))

    def test_stranded_item_recovery(self):
        a = make_player()
        db.add_item(a.avatar_oid, P.BI_OwnTradeBag, 2, item_type=P.IT_VALUABLE, stable_id=9)
        self.assertEqual(agreements.restore_stranded_items(a.avatar_oid), 1)
        self.assertFalse(any(int(r["bag_id"]) == P.BI_OwnTradeBag for r in db.items_for(a.avatar_oid)))


class TestDuel(Base):
    def test_timeout_higher_score_wins_and_pot(self):
        a, b = make_player(faction=P.FT_CURAM), make_player(faction=P.FT_STIMATO)
        run(agreements.initiate(a, 1, b.avatar_oid, "duel"))
        run(agreements.choose_minigame(a, 2, P.MC_CodeCracker))
        run(agreements.choose_cash(a, 3, 100)); run(agreements.choose_cash(b, 4, 100))
        run(agreements.accept(a)); run(agreements.accept(b))
        ga, gb = minigames.get_active(a.avatar_oid), minigames.get_active(b.avatar_oid)
        self.assertEqual((ga.match_type, gb.match_type), (P.MT_Duel, P.MT_Duel))
        self.assertEqual(db.adjust_cash(a.avatar_oid, 0), 900)
        ga.score, gb.score = 400, 300
        run(minigames.finish(gs.send_packet, a, P.GR_Defeat))     # a's timer ran out first
        ra, rb = a.writer.last("miniGameResultMsg"), b.writer.last("miniGameResultMsg")
        self.assertEqual((int(ra[0]), int(rb[0])), (P.GR_Victory, P.GR_Defeat))
        self.assertGreater(int(ra[4]), 0)
        self.assertLess(int(rb[4]), 0)
        self.assertEqual(db.adjust_cash(a.avatar_oid, 0), 1100)
        self.assertEqual(db.adjust_cash(b.avatar_oid, 0), 900)
        self.assertEqual(progression.counter(a.avatar_oid, f"duels_won_vs_{P.FT_STIMATO}"), 1)
        self.assertEqual(progression.counter(b.avatar_oid, "duels_total"), 1)
        self.assertGreater(progression.mg_score(a.avatar_oid, P.MC_CodeCracker)["elo"], progression.ELO_START)
        self.assertIsNone(agreements.agreement_of(a.avatar_oid))
        done = {int(r["achievement_id"]) for r in db.achievements_of(a.avatar_oid) if r["completed"]}
        self.assertTrue({43005, 31288} <= done, done)

    def test_draw_refunds(self):
        a, b = make_player(), make_player()
        run(agreements.initiate(a, 1, b.avatar_oid, "duel"))
        run(agreements.choose_cash(a, 3, 50))
        run(agreements.accept(a)); run(agreements.accept(b))
        g = agreements.agreement_of(a.avatar_oid)
        run(minigames.finish(gs.send_packet, b, P.GR_Defeat))     # 0:0 -> draw
        self.assertEqual(int(a.writer.last("miniGameResultMsg")[0]), P.GR_Draw)
        self.assertTrue(g.draw)
        self.assertEqual(db.adjust_cash(a.avatar_oid, 0), 1000)

    def test_busy_target(self):
        a, b, c = make_player(), make_player(), make_player()
        run(agreements.initiate(a, 1, b.avatar_oid, "trade"))
        run(agreements.initiate(c, 2, b.avatar_oid, "duel"))
        self.assertEqual(int(c.writer.last("rejectedMsg")[1]), agreements.R_DUEL_OTHER_BUSY)
        run(agreements.busy(b))
        self.assertIn("playerBusyNotificationMsg", a.writer.names())


class TestSocial(Base):
    def test_gang_roles_and_succession(self):
        a, b, c = make_player(), make_player(), make_player()
        run(social.create_gang(a, 1, f"G{a.avatar_oid}"))
        b.extra.clear(); c.extra.clear()
        for t in (b, c):
            run(social.invite_to_gang(a, 2, t.avatar_oid))
            run(social.on_answer_query(t, social.A_YES))
        gid = int(social.gang_row(a.avatar_oid)["gang_id"])
        self.assertEqual([o for o, _ in social.gang_roster(gid)], [a.avatar_oid, b.avatar_oid, c.avatar_oid])
        msg = run(social.set_gang_role(a, db.get_avatar(c.avatar_oid)["name"], +1))
        self.assertIn("officer", msg)
        self.assertEqual(social.gang_roster(gid)[1][0], c.avatar_oid)     # officers before members
        run(social.leave_gang(a, 3))                                       # leader leaves -> officer inherits
        self.assertEqual(social.gang_role(c.avatar_oid), social.GANG_LEADER)

    def test_crew_limits(self):
        ps = [make_player() for _ in range(social.GROUP_MAX + 1)]
        lead = ps[0]
        for p in ps[1:social.GROUP_MAX]:
            run(social.invite_to_group(lead, 5, p.avatar_oid))
            run(social.on_answer_query(p, social.A_YES))
        self.assertEqual(len(social.group_of(lead.avatar_oid).members), social.GROUP_MAX)
        run(social.invite_to_group(lead, 6, ps[-1].avatar_oid))
        self.assertEqual(int(lead.writer.last("rejectedMsg")[1]), social.R_GROUP_FULL)
        run(social.invite_to_group(ps[1], 7, ps[-1].avatar_oid))
        self.assertEqual(int(ps[1].writer.last("rejectedMsg")[1]), social.R_NOT_GROUP_LEADER)
        # leader logs out -> next member leads
        run(social_hooks.on_disconnect(lead))
        self.assertEqual(social.group_of(ps[1].avatar_oid).leader, ps[1].avatar_oid)

    def test_hearts_daily_budget(self):
        a, b = make_player(), make_player()
        for _ in range(3):
            run(social.give_heart(a, 1, b.avatar_oid))
        run(social.give_heart(a, 2, b.avatar_oid))
        self.assertEqual(int(a.writer.last("rejectedMsg")[1]), social.R_NO_HEARTS)
        self.assertEqual(db.get_avatar(b.avatar_oid)["popularity_pts"], 3)
        hearts = [r for r in db.items_for(b.avatar_oid) if int(r["item_type"]) == P.IT_HEART]
        self.assertEqual(len(hearts), 3)

    def test_stats_star_status_per_viewer(self):
        a, b = make_player(), make_player()
        run(social.give_star(a, 1, b.avatar_oid))
        fields = progression.pc_statistics(db.get_avatar(b.avatar_oid), viewer_oid=a.avatar_oid)
        self.assertEqual(int(fields[10]), 2)
        fields = progression.pc_statistics(db.get_avatar(b.avatar_oid), viewer_oid=b.avatar_oid)
        self.assertEqual(int(fields[10]), 0)
        self.assertEqual(int(fields[6]), 1)          # coolness rank 1


if __name__ == "__main__":
    asyncio.set_event_loop(asyncio.new_event_loop())
    unittest.main()
