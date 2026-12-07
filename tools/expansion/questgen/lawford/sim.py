"""Walk the complete Lawford storyline with the real quest/objective engine
(server.quests + server.objectives) against a scratch DB.

Every objective step is satisfied by the matching engine event (talk / enter /
position / minigame_won / solve / deliver...), quests are turned in only at
their turn-in NPC and only when the engine reports them complete, follow-ups
are taken from next_quest_id (auto) or from can_offer() at givers."""
import os, sys, json, time
os.environ['SVR_DB_PATH'] = '/private/tmp/claude-501/s/215481781854/scratchpad/sim.db'
if os.path.exists(os.environ['SVR_DB_PATH']):
    os.remove(os.environ['SVR_DB_PATH'])
ROOT = '/Users/cmarshall/Desktop/7million-src'
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from server import quests, objectives, db  # noqa
from client.libs.network import Protocol as P  # noqa

db.init_db(os.environ['SVR_DB_PATH'])
quests.load_quests()
objectives.load_world_objects()
db.create_account('simlaw', 'dev')
av = db.create_avatar('simlaw', 'Simlaw', faction=978, sector_id=100131)
MG = {'codecracker': 1, 'securityhacker': 2, 'lockcracker': 3, 'interfacehacker': 4, 'electricity': 5}

mine = {q for q in quests.all_quest_ids() if 2120000 <= q < 2130000}
palm = {2040001, 2040002, 2040000}
log = []
level = [1, 0]


def give(it):
    slot = db.first_empty_slot(av, 0, 200)
    db.add_item(av, 0, slot, item_type=int(it.get('item_type', 5)), stable_id=int(it['stable_id']), quest_relevant=1)


def accept(qid, how):
    db.accept_quest(av, qid)
    out = objectives.init_quest_state(av, qid)
    for _, it in out.give:
        give(it)
    log.append('accept %d (%s) %s' % (qid, how, quests.get(qid).get('_title') or quests.get(qid).get('title')))


def ev(etype, target, sector=0, **kw):
    kw['_removed'] = []
    out = objectives.process(av, etype, target, sector, **kw)
    for _, it in out.give:
        give(it)
    return out


def ready(qid):
    return objectives.state_for(qid, objectives.player_states(av).get(qid, objectives.QState())) == P.QS_ReadyForCompletion


def satisfy(qid):
    q = quests.get(qid)
    for guard in range(40):
        if ready(qid):
            return True
        st = objectives.player_states(av)[qid]
        for fl in q.get('objectives', []):
            fid = int(fl['flag'])
            bits = st.bits.get(fid, 0)
            for i, s in enumerate(fl['steps']):
                if bits & (1 << i):
                    continue
                t = s['type']
                if t == 'talk':
                    ev('talk', s['npc'])
                elif t in ('enter_sector', 'enter_interior'):
                    ev('enter_sector', s['sector'], s['sector'])
                elif t == 'visit':
                    ev('position', 0, s['sector'], x=s['x'] + 0.5, y=s['y'] - 0.5)
                elif t == 'win_minigame':
                    ev('minigame_won', 0, s.get('sector', 0), minigame_type=MG.get(s.get('minigame')))
                elif t == 'solve':
                    ev('solve', s['object'], 0, minigame_type=None)
                elif t == 'loot':
                    ev('loot', s['object'])
                elif t == 'deliver':
                    ev('talk', s['npc'])
                elif t == 'escort':
                    ev('talk', s['npc'])
                    ev('position', 0, s['sector'], x=s['x'], y=s['y'])
                else:
                    raise SystemExit('unhandled step %s in %d' % (t, qid))
                if fl.get('ordered'):
                    break
    return ready(qid)


def complete(qid):
    q = quests.get(qid)
    t = quests.turn_in_of(qid)
    if t is None:            # legacy scenes_meta quests: any NPC listing it
        t = 0
    # the turn-in NPC must list the quest in its dialog
    if t:
        accepted = {qq: (P.QS_ReadyForCompletion if ready(qq) else P.QS_InProgress) for qq in objectives.player_quests(av)}
        shown = dict(quests.npc_dialog_quests(t, [], av, accepted, db.get_avatar(av)))
        if shown.get(qid) != P.QS_ReadyForCompletion:
            raise SystemExit('quest %d not returnable at turn-in %s: %r' % (qid, t, shown.get(qid)))
    objectives.take_on_completion(av, qid)
    db.cancel_quest(av, qid)
    quests.record_completion(av, qid)
    pts = int(q.get('skill_points_reward', 0))
    lvl, cur = level
    cur += pts
    while cur >= 100 * lvl:
        cur -= 100 * lvl
        lvl += 1
    level[:] = [lvl, cur]
    db.conn().execute('UPDATE avatars SET skill_level=? WHERE object_id=?', (lvl, av))
    log.append('  done %d -> level %d' % (qid, lvl))
    nxt = quests.next_quest(qid)
    if nxt:
        accept(nxt, 'next of %d' % qid)


# start: auto-accepted quests of a fresh Lawford avatar
for qid in quests.starter_quests(978):
    if qid in mine:
        accept(qid, 'auto')

done_order = []
for rnd in range(2000):
    acc = [q for q in objectives.player_quests(av) if q in mine | palm]
    if acc:
        qid = sorted(acc)[0]
        if not satisfy(qid):
            raise SystemExit('cannot satisfy %d %s' % (qid, objectives.describe(av)))
        complete(qid)
        done_order.append(qid)
        continue
    # nothing in the log: ask every giver what it offers
    hist = quests.history(av)
    offer = [q for q in sorted(mine) if q not in hist and quests.can_offer(av, q)]
    if not offer:
        break
    accept(offer[0], 'offered by %s' % quests.giver_of(offer[0]))

hist = quests.history(av)
missing = sorted(q for q in mine if q not in hist)
print('\n'.join(log[:12]))
print('...')
print('\n'.join(log[-8:]))
print('completed %d / %d Lawford quests (+%d Palmview); final level %d' % (
    len([q for q in hist if q in mine]), len(mine), len([q for q in hist if q in palm]), level[0]))
print('never reached:', [(q, quests.get(q).get('_title'), quests.get(q).get('prerequisites'), quests.get(q).get('skill_required')) for q in missing])
# main chain order check
main = [q for q in done_order if quests.get(q).get('chain') == 'lawford_main']
print('main chain quests completed:', len(main))
# repeatables / dailies re-offer check
rep = [q for q in mine if quests.get(q).get('is_daily') or quests.get(q).get('is_repeatable')]
print('repeatable re-offered right away:', sorted(q for q in rep if quests.can_offer(av, q)))
print('dailies blocked until reset:', sorted(q for q in rep if quests.get(q).get('is_daily') and not quests.can_offer(av, q)))
json.dump(done_order, open('/private/tmp/claude-501/s/215481781854/scratchpad/sim_order.json', 'w'))
