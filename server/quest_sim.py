"""Headless quest playthrough: plays every quest chain of the content files
against a throw-away database, synthesizing the event each objective step
waits for, returning the quest at its turn-in NPC and following
``next_quest_id``.  Every server->client packet is decoded with the client's
own parser, so wire-format mistakes surface too.

    python3 -m server.quest_sim                 # all data/expansion/quests/*.json chains
    python3 -m server.quest_sim curam_          # only quests whose source path contains "curam_"
    python3 -m server.quest_sim -v stimato_ch1  # print every failing chain's packets

It never touches ``server.db``: the scratch database lives in a temp dir.
Exit status 1 when any chain fails.
"""

from __future__ import annotations

import asyncio
import os
import struct
import sys
import tempfile

from server import quests  # bootstraps the client import path

from proto.libs.activator._activator_impl import ByteBufferReader, ByteBufferWriter, FRAME_HEADER  # noqa: E402
from client.libs.network import Protocol as P  # noqa: E402
from client.libs.network.Packet import parsePacket  # noqa: E402
from client.libs.network.ProtocolDatatypes import Float, ObjectID, QuestID, Short, StableID  # noqa: E402

FACTION = {"curam": 977, "lawford": 978, "stimato": 979, "shared": 978}
MINIGAME = {"codecracker": 1, "securityhacker": 2, "lockcracker": 3, "interfacehacker": 4, "electricity": 5}
NAMES = {}
for _k, _v in vars(P).items():
    if _k.endswith("Msg"):
        try:
            NAMES[int(_v)] = _k
        except (TypeError, ValueError):
            pass


class FakeWriter:
    """Collects and decodes everything the server sends to one session."""

    def __init__(self) -> None:
        self.msgs = []

    def write(self, data: bytes) -> None:
        while data:
            (n,) = FRAME_HEADER.unpack(data[:FRAME_HEADER.size])
            body = data[FRAME_HEADER.size:FRAME_HEADER.size + n]
            data = data[FRAME_HEADER.size + n:]
            try:
                mid, _serial, payload = parsePacket(ByteBufferReader(body), P.serverToClient)
            except TypeError:          # py2-only Time decoding in the client parser
                mid, payload = struct.unpack(">H", body[:2])[0], None
            if mid is None:
                raise AssertionError("client cannot parse packet %r" % body[:8])
            self.msgs.append((NAMES.get(int(mid), mid), payload))

    async def drain(self) -> None:
        pass

    def take(self):
        m, self.msgs = self.msgs, []
        return m


def _packet(msg, *fields) -> bytes:
    from server.protocol import _write_fields
    bw = ByteBufferWriter()
    bw.writeShort(int(msg))
    bw.writeInt(7)
    _write_fields(bw, fields)
    return bw.getBytes()


async def _send(session, msg, *fields) -> None:
    from server.handlers import dispatch, GAME_HANDLERS
    await dispatch(session, _packet(msg, *fields), GAME_HANDLERS, "sim")


def setup(db_path: str) -> None:
    from server import db, objectives, world_npcs, world_objects
    from server import game_server  # noqa: F401  (registers the game handlers + objectives IO)
    db.init_db(db_path)
    world_npcs.load_portals()
    world_npcs.load_scene_metadata()
    quests.load_quests()
    objectives.load_world_objects()
    world_objects.ensure_schema()
    world_objects.load()


async def _do_step(s, w, st: dict) -> None:
    from server import objectives
    t = st["type"]
    if st.get("sector"):
        s.sector_id = int(st["sector"])
    talk = lambda oid: _send(s, P.executeObjectActionMsg, ObjectID(int(oid)), Short(P.AC_ActivateNPC))  # noqa: E731
    move = lambda x, y: _send(s, P.updatePlayerMovementMsg, Float(0), Float(0), Float(float(x)), Float(float(y)), Float(0))  # noqa: E731
    if t == "talk":
        await talk(st["npc"])
    elif t in ("enter_sector", "enter_interior"):
        await objectives.on_enter_sector(s, int(st["sector"]))
    elif t == "visit":
        await move(st["x"], st["y"])
    elif t == "solve":
        await objectives.on_minigame_solved(s, int(st["object"]))
    elif t == "win_minigame":
        mg = st.get("minigame")
        mg = MINIGAME.get(str(mg).lower(), mg)
        for _ in range(int(st.get("count", 1))):
            await objectives.on_minigame_won(s, int(mg) if mg else 1)
    elif t == "use":
        await objectives.on_use(s, int(st["object"]))
    elif t == "loot":
        await objectives.on_loot(s, int(st["object"]))
    elif t == "loot_any":
        objs = st.get("objects") or [99999990 + k for k in range(int(st.get("count", 1)))]
        for k in range(int(st.get("count", 1))):
            await objectives.on_loot(s, int(objs[k % len(objs)]))
    elif t == "deliver":
        if st.get("from_npc"):
            await talk(st["from_npc"])
        await talk(st["npc"])
    elif t == "escort":
        await talk(st["npc"])
        await move(st["x"], st["y"])
    elif t == "event":
        for _ in range(int(st.get("count", 1))):
            await objectives.on_event(s, st["event"], int(st.get("target") or 0))


async def play_chain(start_qid: int, n_avatar: int, verbose: bool = False):
    """Returns ``(ok, quests_played, message)``."""
    from server import db, objectives
    from server.handlers import Session
    q0 = quests.get(start_qid)
    user = "sim%d" % n_avatar
    db.create_account(user, "x")
    av = db.create_avatar(user, "Sim%d" % n_avatar, faction=FACTION.get(str(q0.get("faction", "shared")), 978),
                          sector_id=100105)
    db.conn().execute("UPDATE avatars SET skill_level=20 WHERE object_id=?", (av,))
    w = FakeWriter()
    s = Session(writer=w, avatar_oid=av, sector_id=100105, username=user)
    cur, n, seen = start_qid, 0, set()
    while cur and cur not in seen:
        seen.add(cur)
        q = quests.get(cur)
        n += 1
        for pre in (q.get("prerequisites") or []) + (q.get("prerequisites_any") or [])[:1]:
            quests.record_completion(av, int(pre[0] if isinstance(pre, list) else pre))
        if cur not in objectives.player_states(av):
            if not quests.can_offer(av, cur):
                return False, n, "%d not offered (can_offer False)" % cur
            await _send(s, P.questAcceptedMsg, QuestID(cur))
            w.take()
        for fl in q.get("objectives", []) or []:
            for st in fl.get("steps", []):
                await _do_step(s, w, st)
                m = w.take()
                if verbose:
                    print("   ", cur, st.get("type"), [x for x in m if x[0].startswith("quest")])
        for c in q.get("collect", []) or []:
            have = objectives.player_states(av)[cur].items.get(int(c["item"]), 0)
            for _ in range(int(c.get("count", 1)) - have):
                await objectives.on_item_acquired(s, int(c["item"]), 1, source_oid=int((c.get("objects") or [0])[0]))
        stt = objectives.player_states(av).get(cur)
        if stt is None or objectives.state_for(cur, stt) != P.QS_ReadyForCompletion:
            return False, n, "%d not complete after all steps: %s" % (cur, stt.dump() if stt else None)
        choice = int((q.get("choice_rewards") or [{}])[0].get("stable_id", 0))
        await _send(s, P.questCompletionMsg, QuestID(cur), StableID(choice), ObjectID(int(quests.turn_in_of(cur) or 0)))
        m = w.take()
        if cur in objectives.player_states(av):
            return False, n, "%d completion rejected: %s" % (cur, [d for nm, d in m if nm == "rejectedMsg"])
        nxt = quests.next_quest(cur)
        if nxt and nxt not in objectives.player_states(av):
            return False, n, "%d: next %s not auto-accepted" % (cur, nxt)
        cur = nxt
    return True, n, "ok"


async def main(argv) -> int:
    verbose = "-v" in argv
    filt = next((a for a in argv if not a.startswith("-")), "")
    tmp = tempfile.mkdtemp(prefix="quest_sim_")
    setup(os.path.join(tmp, "sim.db"))
    chained = {int(q["next_quest_id"]) for q in quests._QUEST_DEFS.values() if q.get("next_quest_id")}
    starts = [qid for qid in quests.all_quest_ids()
              if quests.get(qid).get("_src", "").startswith("data/expansion/quests") and filt in quests.get(qid)["_src"]
              and qid not in chained and not quests.get(qid).get("retired")]
    fails, played = 0, 0
    for i, qid in enumerate(starts):
        try:
            ok, n, msg = await play_chain(qid, i, verbose=False)
        except Exception as e:  # report and continue
            import traceback
            traceback.print_exc()
            ok, n, msg = False, 0, "crash %r" % e
        played += n
        if not ok:
            fails += 1
            print("FAIL chain %d (%s): %s" % (qid, quests.get(qid)["_src"], msg))
            if verbose:
                await play_chain(qid, 10000 + i, verbose=True)
    print("quest_sim: %d chains, %d quests played, %d failed" % (len(starts), played, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=os.environ.get("SVR_LOG", "WARNING"))
    sys.exit(asyncio.run(main(sys.argv[1:])))
