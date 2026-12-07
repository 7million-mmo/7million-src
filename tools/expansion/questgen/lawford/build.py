"""Generate the Lawford storyline content files.

python3 build.py [--write]   (without --write: dry run, prints summary)
"""
import json, math, os, sys, glob, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import hub, SECTOR, ROOT, ENG_NAME, GER_NAME, appearance
from spec_npcs import NPCS, CANON
from spec_quests import FILES

WRITE = '--write' in sys.argv
QDIR = ROOT + '/data/expansion/quests'
NDIR = ROOT + '/data/expansion/npcs'

ENG_FLAG = lib.load_csv(ROOT + '/data/texts/eng_flag.csv')
GER_FLAG = lib.load_csv(ROOT + '/data/texts/ger_flag.csv')
ENG_QUEST = lib.load_csv(ROOT + '/data/texts/eng_quest.csv')
ENG_ITEM, GER_ITEM = {}, {}
for lang, dst in (('eng', ENG_ITEM), ('ger', GER_ITEM)):
    with open(ROOT + '/data/texts/%s_item.csv' % lang, encoding='utf-8') as f:
        for row in csv.reader(f, delimiter=';', quotechar='"'):
            if len(row) >= 3 and row[0].isdigit():
                dst[int(row[0])] = row[2]

# --------------------------------------------------------------------------
# occupied positions per sector (canonical NPCs, spawns)
# --------------------------------------------------------------------------
TAKEN = {}
for p in glob.glob(ROOT + '/data/scenes_meta/*.json'):
    if p.endswith('_index.json'):
        continue
    rec = json.load(open(p))
    for n in rec.get('npcs', []):
        TAKEN.setdefault(int(rec.get('sector_id') or 0), []).append((float(n.get('x', 0)), float(n.get('y', 0))))
for sid, sp in json.load(open(ROOT + '/data/expansion/hub_spawns.json')).items():
    TAKEN.setdefault(int(sid), []).append((sp['pos'][0], sp['pos'][1]))
# other agents' quest NPCs (if any exist by now)
for p in glob.glob(NDIR + '/*.json'):
    if os.path.basename(p).startswith('quests_lawford'):
        continue
    try:
        rec = json.load(open(p))
    except ValueError:
        continue
    for n in rec.get('npcs', []):
        if 'x' in n:
            TAKEN.setdefault(int(n.get('sector_id', rec.get('sector_id', 0))), []).append((n['x'], n['y']))

OK_SOFT = {'sidewalk', 'plaza', 'parking', 'grass', 'sand', 'beach'}


def place(hk, ax, ay, soft):
    h = hub(hk)
    taken = TAKEN.setdefault(h.sector, [])
    if not getattr(h, '_doors_taken', False):
        h._doors_taken = True
        for d in h.doors.values():
            taken.append(tuple(d['door_world']))
        try:
            for g in json.load(open(ROOT + '/data/expansion/hubs/%s.build.json' % lib.HUB_NAMES[hk]))['gates']:
                taken.append((g['x'], g['y']))
        except (OSError, KeyError):
            pass
    import geo
    old = geo.OK
    for allowed, maxr in ((geo.OK, 30), (OK_SOFT if soft else geo.OK, 45), (OK_SOFT, 60)):
        geo.OK = allowed
        p = h.find(ax, ay, taken, mind=5.0, maxr=maxr)
        geo.OK = old
        if p:
            return p
    raise SystemExit('no position for anchor %s %.1f %.1f' % (hk, ax, ay))


def walk_point(hk, ax, ay):
    """nearest walkable point (for visit targets) — centre pixel + small neighbourhood."""
    h = hub(hk)
    good = {'sidewalk', 'plaza', 'parking', 'grass', 'sand', 'beach'}
    for r in [0] + [i * 1.5 for i in range(1, 50)]:
        n = max(1, int(2 * math.pi * r / 1.5))
        for k in range(n):
            a = 2 * math.pi * k / n
            x, y = ax + r * math.cos(a), ay + r * math.sin(a)
            if h.cls(x, y) in good and all(h.cls(x + dx, y + dy) in good for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) \
                    and h.bdist(x, y) >= 1.5:
                return round(x, 1), round(y, 1)
    return round(ax, 1), round(ay, 1)


# --------------------------------------------------------------------------
# NPCs
# --------------------------------------------------------------------------
OID = dict(CANON)
NPC_OUT = {}          # sector -> [npc records]
NPC_POS = {}          # key -> (sector, x, y)
for k, (oid_sid, rest) in [(k, (v[0], v)) for k, v in NPCS.items()]:
    pass
next_oid = 62200001
for k, v in NPCS.items():
    sid, gender, hk, anchor = v[:4]
    opts = v[4] if len(v) > 4 else {}
    OID[k] = next_oid
    next_oid += 1
    if anchor[0] == 'int':
        sec = SECTOR[anchor[1]]
        x, y, hd = anchor[2], anchor[3], anchor[4]
    else:
        h = hub(hk)
        sec = h.sector
        if anchor[0] == 'door':
            ax, ay = h.door_anchor(anchor[1], anchor[2], anchor[3])
            fx, fy = h.doors[anchor[1]]['door_world']
        else:
            ax, ay = anchor[1], anchor[2]
            fx, fy = ax, ay + 10
        x, y = place(hk, ax, ay, opts.get('soft'))
        TAKEN.setdefault(sec, []).append((x, y))
        # face the door / anchor (or the plaza centre for xy anchors)
        hd = h.face(x, y, fx, fy) if (abs(fx - x) + abs(fy - y)) > 0.5 else 180.0
    name = ENG_NAME.get(sid, k).strip()
    NPC_POS[k] = (sec, x, y)
    NPC_OUT.setdefault(sec, []).append({
        'oid': OID[k], 'name': name, 'stable_id': sid, 'role': 'quest_giver', 'title_stable_id': 0,
        'gender': gender, 'quest_ids': [], 'x': x, 'y': y, 'h': hd,
        'appearance': appearance(OID[k], gender), 'behavior': 'idle', '_key': k})

# positions of canonical NPCs (escort targets etc.)
for p in glob.glob(ROOT + '/data/scenes_meta/*.json'):
    if p.endswith('_index.json'):
        continue
    rec = json.load(open(p))
    for n in rec.get('npcs', []):
        for k, oid in CANON.items():
            if int(n['oid']) == oid:
                NPC_POS[k] = (int(rec['sector_id']), float(n['x']), float(n['y']))


def npc_name(k):
    oid = OID[k]
    for v in NPC_OUT.values():
        for n in v:
            if n['oid'] == oid:
                return n['name'], GER_NAME.get(n['stable_id'], n['name'])
    # canonical / other owners
    for p in glob.glob(ROOT + '/data/scenes_meta/*.json') + glob.glob(NDIR + '/quests_*.json'):
        if p.endswith('_index.json'):
            continue
        for n in json.load(open(p)).get('npcs', []):
            if int(n['oid']) == oid:
                sid = int(n.get('stable_id', 0))
                return ENG_NAME.get(sid, n['name']), GER_NAME.get(sid, n['name'])
    return k, k


# --------------------------------------------------------------------------
# quests
# --------------------------------------------------------------------------
QID = {}
q_counter = 2120001
for fname, fd in FILES.items():
    for q in fd['quests']:
        QID[q['sid']] = q_counter
        q_counter += 1


def qref(x):
    x = int(x)
    return x if x >= 2000000 else QID[x]


MG_TXT = {
    'lockcracker': ("Pick the lock (win a Lockcracker game).", "Knacke das Schloss (gewinne ein Lockcracker-Spiel)."),
    'codecracker': ("Crack the code (win a Codecracker game).", "Knacke den Code (gewinne ein Codecracker-Spiel)."),
    'securityhacker': ("Beat the security system (win a Securityhacker game).", "Überliste das Sicherheitssystem (gewinne ein Securityhacker-Spiel)."),
    'interfacehacker': ("Hack the computer (win an Interfacehacker game).", "Hacke den Computer (gewinne ein Interfacehacker-Spiel)."),
    'electricity': ("Rewire the power (win an Electricity game).", "Verkable den Strom neu (gewinne ein Electricity-Spiel)."),
    None: ("Win a minigame.", "Gewinne ein Minispiel."),
}

ROWS_FLAG = {'eng': [], 'ger': []}
ROWS_QUEST = {'eng': [], 'ger': []}
DOC = []          # per quest doc rows
OUT_FILES = {}

# special generated points
STATIONS = []
MOUNDS = []


def gen_specials():
    sec, cx, cy = NPC_POS['cowgirl']
    for a in (200, 260, 320):
        MOUNDS.append(walk_point('L', cx + 30 * math.cos(math.radians(a)), cy + 30 * math.sin(math.radians(a))))


gen_specials()

TOTAL_SP = 0


def rewards_for(lvl):
    return 60 + 90 * lvl, 10 + 5 * lvl, 40 + 30 * lvl


def build_step(q, st, idx_special):
    k = st['k']
    sid = q['sid']
    if k == 'talk':
        n_e, n_g = npc_name(st['npc'])
        return {'type': 'talk', 'npc': OID[st['npc']]}, st['eng'] or "Speak with %s." % n_e, st['ger'] or "Sprich mit %s." % n_g
    if k == 'visit_door':
        h = hub(st['hub'])
        ax, ay = h.door_anchor(st['door'], st['out'], st['lat'])
        x, y = walk_point(st['hub'], ax, ay)
        return ({'type': 'visit', 'sector': h.sector, 'x': x, 'y': y, 'radius': st['r'], 'hint': st['door']},
                st['eng'], st['ger'])
    if k == 'visit_xy':
        sec = SECTOR[st['sec']]
        x, y = st['x'], st['y']
        if q.get('stations'):
            x, y = STATIONS[idx_special[0]]; idx_special[0] += 1
        elif q.get('mounds'):
            x, y = MOUNDS[idx_special[0]]; idx_special[0] += 1
        return {'type': 'visit', 'sector': sec, 'x': x, 'y': y, 'radius': st['r']}, st['eng'], st['ger']
    if k == 'enter':
        sec = SECTOR[st['sec']]
        typ = 'enter_sector' if st['sec'] in ('L', 'Q', 'IJ', 'HK', 'C', 'E', 'SP', 'CP', 'PALMVIEW') else 'enter_interior'
        return {'type': typ, 'sector': sec}, st['eng'], st['ger']
    if k == 'mg':
        d = {'type': 'win_minigame', 'count': st['count']}
        if st['mg']:
            d['minigame'] = st['mg']
        e, g = MG_TXT[st['mg']]
        return d, st['eng'] or e, st['ger'] or g
    if k == 'deliver':
        d = {'type': 'deliver', 'item': st['item'], 'npc': OID[st['npc']]}
        if st['from']:
            d['from_npc'] = OID[st['from']]
        n_e, n_g = npc_name(st['npc'])
        ie, ig = ENG_ITEM.get(st['item'], 'item'), GER_ITEM.get(st['item'], ENG_ITEM.get(st['item'], 'Gegenstand'))
        return d, st['eng'] or "Give the %s to %s." % (ie, n_e), st['ger'] or "Gib %s: %s." % (n_g, ig)
    if k == 'escort':
        sec, x, y = NPC_POS[st['to']]
        return {'type': 'escort', 'npc': OID[st['npc']], 'sector': sec, 'x': x, 'y': y, 'radius': 10.0}, st['eng'], st['ger']
    raise ValueError(k)


def add_flag_row(lang, key, text):
    ROWS_FLAG[lang].append(('', key, text))


for fname, fd in FILES.items():
    recs = []
    for q in fd['quests']:
        sid = q['sid']
        qid = QID[sid]
        lvl = q.get('lvl', 1)
        cash, rep, sp = rewards_for(lvl)
        if q.get('daily') or q.get('repeat'):
            sp = 10 + 10 * lvl
        elif q.get('chain') != 'lawford_main':
            sp = 20 + 20 * lvl
        rec = {'quest_id': qid, 'stable_id': sid, '_title': q['title']}
        if q.get('chain'):
            rec['chain'] = q['chain']
        if q.get('hub'):
            rec['hub'] = q['hub']
        rec['giver'] = OID[q['giver']]
        if q.get('turn') and q['turn'] != q['giver']:
            rec['turn_in'] = OID[q['turn']]
        rec['skill_required'] = lvl
        if q.get('auto'):
            rec['auto_accept'] = True
        if q.get('pre'):
            rec['prerequisites'] = [qref(p) for p in q['pre']]
        if q.get('next'):
            rec['next_quest_id'] = qref(q['next'])
        if q.get('daily'):
            rec['is_daily'] = True
        if q.get('repeat'):
            rec['is_repeatable'] = True
        if q.get('social'):
            rec['is_social'] = True
            rec['suggested_players'] = q['social']
        if q.get('accept'):
            rec['accept_items'] = q['accept']
        objs = []
        new_fid = 41300
        idx_special = [0]
        doc_steps = []
        for fl in q.get('flags', []):
            fid = fl['fid']
            canonical = fid is not None
            if not canonical:
                fid = new_fid
                new_fid += 1
            key = '%d.%d' % (sid, fid)
            if canonical and key not in ENG_FLAG:
                raise SystemExit('canonical flag row missing: %s' % key)
            if not canonical:
                add_flag_row('eng', key, fl['eng'])
                add_flag_row('ger', key, fl['ger'])
            elif key not in GER_FLAG:
                add_flag_row('ger', key, fl['ger'] or ENG_FLAG[key])
            steps = []
            for i, st in enumerate(fl['steps']):
                d, e, g = build_step(q, st, idx_special)
                skey = '%s.%d' % (key, i)
                if skey not in ENG_FLAG:
                    e = e or ENG_FLAG.get(key)
                    g = g or GER_FLAG.get(key) or e
                    add_flag_row('eng', skey, e)
                    add_flag_row('ger', skey, g)
                else:
                    e = ENG_FLAG[skey]
                    if skey not in GER_FLAG:
                        add_flag_row('ger', skey, g or e)
                steps.append(d)
                doc_steps.append(e)
            o = {'flag': fid}
            if len(steps) > 1:
                o['ordered'] = bool(fl['ordered'])
            o['steps'] = steps
            objs.append(o)
        if objs:
            rec['objectives'] = objs
        rec['cash_reward'] = cash * (2 if q.get('daily') or q.get('repeat') else 1) // (2 if q.get('daily') or q.get('repeat') else 1)
        if q.get('rewards'):
            rec['reward_items'] = q['rewards']
        if q.get('choice'):
            rec['choice_rewards'] = q['choice']
        rec['reputation_rewards'] = [[978, q.get('rep', rep)]]
        rec['skill_points_reward'] = sp
        recs.append(rec)
        DOC.append((fname, qid, sid, q['title'], q['giver'], q.get('turn') or q['giver'], lvl, rec.get('next_quest_id'),
                    rec.get('prerequisites'), doc_steps, q.get('new'), q.get('chain'),
                    'daily' if q.get('daily') else ('repeatable' if q.get('repeat') else '')))
        # attach to NPCs (informational quest_ids)
        for role in ('giver', 'turn_in'):
            oid = rec.get(role)
            for v in NPC_OUT.values():
                for n in v:
                    if n['oid'] == oid and qid not in n['quest_ids']:
                        n['quest_ids'].append(qid)
    OUT_FILES[fname] = {'_comment': 'Lawford storyline (%s), chapter %s. Generated from the canonical 2008 quest texts; see docs/expansion/08_story_lawford.md.' % (fname, fd['chapter']),
                        'faction': 'lawford', 'hub': fd['hub'], 'quests': recs}

# canonical NPCs that give / take Lawford quests: list {oid, quest_ids}
CANON_ATTACH = {}
for fname, fd in OUT_FILES.items():
    for rec in fd['quests']:
        for role in ('giver', 'turn_in'):
            oid = rec.get(role)
            if oid in CANON.values():
                CANON_ATTACH.setdefault(oid, []).append(rec['quest_id'])

if __name__ == '__main__':
    nq = sum(len(f['quests']) for f in OUT_FILES.values())
    nn = sum(len(v) for v in NPC_OUT.values())
    print('quests', nq, 'npcs', nn, 'flag rows', len(ROWS_FLAG['eng']), len(ROWS_FLAG['ger']))
    print('stations', STATIONS, 'mounds', MOUNDS)
    for sec, v in NPC_OUT.items():
        print(sec, [(n['name'], n['x'], n['y']) for n in v])

NEW_QUEST_TEXTS = {
    41310: {
        'eng': {'title': "Sweet Connections",
                'description': "Honey, a diner cook smugglin' Damiano necklaces out as cherry pie take-out? That's exactly the kind of dirt I collect. And now ya'll went and showed the whole Tournament what a Lawford can do... Time I put you to work on somethin' sweeter. I keep a little place over in Palm View, where I can keep an eye on a certain golden couple. Meet me there - by The Silver Palms' Bar. And don't keep a lady waitin'.",
                'objective': "Meet Natalie 'Sugar' Coleman by The Silver Palms' Bar in Hare Green & Palm View.",
                'completion': "There you are, sugar. Welcome to Palm View: palm trees, pool parties, and Danny Boy and Angel Gardner struttin' about like they own the place. Those two turncoats are crampin' my style - and I mean to do somethin' about it."},
        'ger': {'title': "Süße Verbindungen",
                'description': "Schätzchen, ein Diner-Koch, der Damiano-Colliers als Kirschkuchen zum Mitnehmen hinausschmuggelt? Genau die Sorte Dreck, die ich sammle. Und jetzt hast du dem ganzen Turnier gezeigt, was ein Lawford draufhat... Zeit, dass ich dich auf etwas Süßeres ansetze. Ich habe ein kleines Plätzchen drüben in Palm View, von wo aus ich ein gewisses Traumpaar im Auge behalte. Triff mich dort - bei der Silver Palms' Bar. Und lass eine Dame nicht warten.",
                'objective': "Triff Natalie 'Sugar' Coleman bei der Silver Palms' Bar in Hare Green & Palm View.",
                'completion': "Da bist du ja, Zuckerstück. Willkommen in Palm View: Palmen, Poolpartys und Danny Boy und Angel Gardner, die hier herumstolzieren, als gehöre ihnen der Laden. Die beiden Überläufer stehen mir im Weg - und dagegen werde ich etwas unternehmen."}},
    41320: {
        'eng': {'title': "Angel's Tip-Off",
                'description': "Jonny's happy, Danny's happy, and I'm the hostess with the mostest. You've earned yourself an insider tip, darling. A private eye called Bud 'Confidential' Ellroy has been asking all over Movieville for someone with quick hands and a closed mouth. He works for a very important lady - the kind who signs cheques with a lot of zeroes. You'll find him hanging around outside the Casino Royale.",
                'objective': "Find Bud 'Confidential' Ellroy outside the Casino Royale.",
                'completion': "Angel sent you? Then you come recommended - and in my line of work that's worth more than a licence. Keep your voice down. My client's name starts with a C and ends with a heist, and that's all you get for now."},
        'ger': {'title': "Angels Tipp",
                'description': "Jonny ist glücklich, Danny ist glücklich, und ich bin die Gastgeberin schlechthin. Du hast dir einen Insidertipp verdient, Liebling. Ein Privatdetektiv namens Bud 'Confidential' Ellroy sucht in ganz Movieville nach jemandem mit flinken Fingern und verschlossenem Mund. Er arbeitet für eine sehr wichtige Dame - die Sorte, die Schecks mit vielen Nullen unterschreibt. Du findest ihn vor dem Casino Royale.",
                'objective': "Finde Bud 'Confidential' Ellroy vor dem Casino Royale.",
                'completion': "Angel schickt dich? Dann bist du empfohlen - und in meinem Geschäft ist das mehr wert als eine Lizenz. Sprich leiser. Der Name meiner Klientin beginnt mit einem C und endet mit einem Coup, und mehr erfährst du vorerst nicht."}},
    41330: {
        'eng': {'title': "Tyler's Ticket",
                'description': "You did Danny Boy a favour and Sister Diolaim's camera job without blinking - Eightball sure knows how to pick 'em. Now listen: Lawford challengers don't just stroll into the Grand Tournament, they get entered. Chrissy's people handle the paperwork. Go see Benedetta 'Black Betty' D'Alimonte at Chrissy's Headquarters in Casino Royale and tell her Tyler sent you. She'll put your name down.",
                'objective': "Speak with Benedetta 'Black Betty' D'Alimonte at Chrissy's Headquarters in Casino Royale.",
                'completion': "Tyler's challenger, huh? You've got the Strip on your CV and Palmview dust on your shoes. Fine - you're on the list. Don't make me cross you off again."},
        'ger': {'title': "Tylers Eintrittskarte",
                'description': "Du hast Danny Boy einen Gefallen getan und Schwester Diolaims Kamera-Job ohne mit der Wimper zu zucken erledigt - Eightball weiß wirklich, wen er aussucht. Hör zu: Lawford-Herausforderer spazieren nicht einfach ins Große Turnier, sie werden angemeldet. Chrissys Leute erledigen den Papierkram. Geh zu Benedetta 'Black Betty' D'Alimonte in Chrissys Hauptquartier im Casino Royale und sag ihr, dass Tyler dich schickt. Sie trägt dich ein.",
                'objective': "Sprich mit Benedetta 'Black Betty' D'Alimonte in Chrissys Hauptquartier im Casino Royale.",
                'completion': "Tylers Herausforderer, was? Du hast den Strip im Lebenslauf und Palmview-Staub an den Schuhen. Na gut - du stehst auf der Liste. Sorg dafür, dass ich dich nicht wieder streichen muss."}},
}


def write_all():
    os.makedirs(QDIR, exist_ok=True)
    os.makedirs(NDIR, exist_ok=True)
    for fname, fd in OUT_FILES.items():
        with open(os.path.join(QDIR, fname + '.json'), 'w', encoding='utf-8') as f:
            json.dump(fd, f, indent=1, ensure_ascii=False)
            f.write('\n')
    sec_file = {100131: 'quests_lawford_sprawl_strip', 100161: 'quests_lawford_apartment2', 100208: 'quests_lawford_hare_green',
                100274: 'quests_lawford_westside', 100093: 'quests_lawford_casino_royale'}
    for sec, npcs in NPC_OUT.items():
        recs = []
        for n in npcs:
            n = {k: v for k, v in n.items() if k != '_key'}
            recs.append(n)
        with open(os.path.join(NDIR, sec_file[sec] + '.json'), 'w', encoding='utf-8') as f:
            json.dump({'_comment': 'Lawford storyline quest NPCs (generated; positions validated against the citymap class raster / interior rooms).',
                       'sector_id': sec, 'npcs': recs}, f, indent=1, ensure_ascii=False)
            f.write('\n')
    # canonical NPCs used as givers / turn-ins (informational attach list)
    by_sec = {}
    for p in glob.glob(ROOT + '/data/scenes_meta/*.json'):
        if p.endswith('_index.json'):
            continue
        rec = json.load(open(p))
        for n in rec.get('npcs', []):
            if int(n['oid']) in CANON_ATTACH:
                by_sec.setdefault(int(rec['sector_id']), []).append({'oid': int(n['oid']), 'quest_ids': sorted(set(CANON_ATTACH[int(n['oid'])]))})
    # texts
    sys.path.insert(0, ROOT + '/tools/expansion')
    import sm_common
    for lang in ('eng', 'ger'):
        n1 = sm_common.append_text_rows('flag', ROWS_FLAG[lang], lang)
        rows = []
        for sid, t in NEW_QUEST_TEXTS.items():
            for suf in ('title', 'description', 'objective', 'completion'):
                rows.append(('', '%d.%s' % (sid, suf), t[lang][suf]))
        n2 = sm_common.append_text_rows('quest', rows, lang)
        print(lang, 'flag rows added', n1, 'quest rows added', n2)


if WRITE:
    write_all()
