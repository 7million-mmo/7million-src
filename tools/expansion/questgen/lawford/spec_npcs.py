"""NPC roster for the Lawford storyline.

key: (name_sid, gender, hub, anchor[, opts])
anchor: ('door', door_name, out, lat) | ('xy', x, y) | ('int', sector_key, x, y, h)
canonical NPCs: CANON[key] = oid
"""

CANON = {
    'victoria': 60008000,      # Cashville Motel receptionist (target_motel_lc)
    'tinytim': 60006600,       # Coconuts Casino pit boss
    'henchwoman': 60006601,    # Chrissy's Henchwoman, Coconuts bar
    'diolaim': 60005101,       # Sister Diolaim CM (diner)
    'sammy': 60016100,         # Sammy 'Ninja' (Desert Gardens Apt. 2)
    'chrissy': 60022100,       # Christine 'Chrissy' Lawford (Junk Shop back office)
    'belle': 60013100,         # "Belle" (name row 33238) on the Strip plaza
    'danny': 60040000,         # Daniel 'Danny Boy' Gardner (Palmview)
    'tyler': 60040001,         # Tyler Urban (Palmview)
    'cindy3': 60027402,        # Dream Triplet Cindy (Westside)
    'trainer_lf': 60017401,    # Trainer LF, Moviewalk Hotel reception
    'blackbetty': 60031600,    # Benedetta 'Black Betty' D'Alimonte (HQ_lawford) - giver of shared 2100002
    # other owners' quest NPCs (data/expansion/npcs/quests_stimato_haven.json / quests_curam_bluff.json)
    'enrica': 62300050,        # Enrica Baritone, Haven
    'mckensie': 62100402,      # Ian 'The' McKensie, Curam bluff
}

NPCS = {
    # ---------------- The Sprawl & The Strip (100131) ----------------------
    'lilly':      (1313, 'F', 'L', ('xy', 163.0, -1446.0)),
    'barton':     (1314, 'M', 'L', ('door', 'Trailer No. 3', 9, -6)),
    'pics':       (1319, 'M', 'L', ('door', 'Sun Fun Salon', 10, 8)),
    'stalker':    (21409, 'M', 'L', ('door', "Queen's Bar", 8, 10), {'soft': True}),
    'mrsmith':    (1312, 'M', 'L', ('door', 'Trailer No. 7', 10, 6), {'soft': True}),
    'mssmith':    (7351, 'F', 'L', ('door', 'Trailer No. 7', 10, -6), {'soft': True}),
    'gerli':      (14697, 'F', 'L', ('door', 'Moviewalk Hotel', 6, 10)),
    'fingers':    (1321, 'M', 'L', ('door', 'Sun Fun Salon', 10, -6), {'soft': True}),
    'gilda':      (1322, 'F', 'L', ('door', "Hopper's", 8, 6)),
    'lucywoo':    (7333, 'F', 'L', ('door', 'Strip Hotel', 8, -8)),
    'shuffles':   (1328, 'M', 'L', ('door', 'Stakeout Trailer', 12, 0), {'soft': True}),
    'dusty':      (1327, 'F', 'L', ('door', 'Staroil Gas Station', 8, 8), {'soft': True}),
    'craps':      (1329, 'M', 'L', ('door', 'Just Desert Diner', 10, 12)),
    'einstein':   (1317, 'F', 'L', ('door', 'Just Desert Diner', 10, 18)),
    'junior':     (1316, 'M', 'L', ('door', 'The Junk Shop', 8, 8), {'soft': True}),
    'hooker':     (5996, 'M', 'APT2', ('int', 'APT2', 46.0, 28.0, 200.0)),
    'member22':   (11274, 'M', 'L', ('door', "'Big Strike' Bowling Alley", 8, 8)),
    'elvis':      (14693, 'F', 'L', ('door', 'Desert Gardens Apartment No. 7', 8, 8), {'soft': True}),
    'eddie':      (7315, 'M', 'L', ('door', 'Club 7 Penthouse', 8, 8)),
    'eightball':  (1332, 'M', 'L', ('door', 'Zeus Casino', 10, 6)),
    'duellist':   (34607, 'M', 'L', ('door', 'Zeus Casino', 10, -4)),
    'southpaw':   (7365, 'M', 'L', ('door', 'Coconuts Casino', 8, 10), {'soft': True}),
    'cyndy':      (7300, 'F', 'L', ('door', 'Music Palace', 8, 10)),
    'mick':       (9170, 'M', 'L', ('door', 'Music Palace', 8, -10)),
    'missdaisy':  (11348, 'F', 'L', ('door', "'Stars' Movie Multiplex", 10, 8), {'soft': True}),
    'shotgun':    (7374, 'M', 'L', ('door', "'Big Strike' Bowling Alley", 8, -8)),
    'cashg':      (7297, 'M', 'L', ('door', 'Coconuts Casino', 8, -10), {'soft': True}),
    'castro':     (7377, 'M', 'L', ('door', "'Stars' Movie Multiplex", 10, -8), {'soft': True}),
    'mariachi':   (7345, 'M', 'L', ('door', 'Moviewalk Hotel', 6, -10)),
    'cheats':     (7354, 'F', 'L', ('door', 'Coconuts Casino', 10, 0), {'soft': True}),
    'lex':        (7289, 'F', 'L', ('door', 'Strip Hotel', 8, 6)),
    'stinger':    (1323, 'M', 'L', ('door', 'Staroil Gas Station', 8, -8), {'soft': True}),
    'magpie':     (1326, 'F', 'L', ('door', 'Cashville Motel', 8, 8), {'soft': True}),
    'antonio':    (8799, 'M', 'L', ('door', "Hopper's", 8, -6)),
    'maria':      (1330, 'F', 'L', ('door', 'Desert Drive 241', 8, 8)),
    'esmeralda':  (8862, 'F', 'L', ('door', 'Desert Gardens Apartment No. 7', 8, -8), {'soft': True}),
    'janecharity':(7324, 'F', 'L', ("door", "'Empire Of The Sun' Tanning Salon", 8, 8)),
    'rex':        (11275, 'M', 'L', ('door', "Ingot's Casino Penthouse", 8, 8), {'soft': True}),
    'dino':       (11272, 'M', 'L', ('door', 'Zeus Casino', 12, 14)),
    'napstar':    (14698, 'M', 'L', ('door', 'Guitar Rockstar Music Store', 8, 8)),
    'sugar':      (1324, 'F', 'L', ('door', "Duke's Corner Bar", 8, 8)),
    'lauren':     (1325, 'F', 'L', ('door', 'Desert Gardens Apartment No. 4', 10, 8), {'soft': True}),
    'britney':    (1320, 'F', 'L', ("door", "'The Strip' Bar", 8, 8)),
    'cowgirl':    (18485, 'F', 'L', ('xy', 520.0, -2095.0), {'soft': True}),
    'queenie':    (18488, 'F', 'L', ('door', "Paradise Bar", 8, 8), {'soft': True}),
    'sweets':     (18489, 'F', 'L', ('door', "'The Strip' Bar", 8, -8)),
    'doll':       (18494, 'F', 'L', ('door', 'Moviewalk Bar', 8, 8), {'soft': True}),
    'kingfisk':   (18495, 'M', 'L', ('door', 'Paradise Bar', 8, -8), {'soft': True}),
    'ike':        (18499, 'M', 'L', ('door', 'Desert Drive 250', 10, 8), {'soft': True}),
    'walter':     (18518, 'M', 'L', ('door', "Duke's Corner Bar", 8, -8)),
    'labouski':   (18656, 'M', 'L', ('door', 'Bowling Alley', 12, 10), {'soft': True}),
    'johnny':     (7288, 'M', 'L', ('door', "'Empire Of The Sun' Tanning Salon", 8, -8)),
    'bard':       (18513, 'M', 'L', ('door', 'Paradise Bar', 12, 0), {'soft': True}),
    'wave':       (18644, 'M', 'L', ('door', 'Zeus Casino', 14, -12)),
    'wavedriver': (18647, 'M', 'L', ('door', "'Stars' Movie Multiplex", 14, 0), {'soft': True}),
    'vandriver':  (27014, 'M', 'L', ('door', 'Coconuts Casino', 14, 4), {'soft': True}),
    'plazaman':   (18543, 'M', 'L', ('door', 'Music Palace', 14, 0)),
    'cathy':      (55007, 'F', 'L', ('door', 'Cashville Motel', 10, -8), {'soft': True}),
    # ---------------- Hare Green & Palm View (100208) ----------------------
    'sugarij':    (30220, 'F', 'IJ', ("door", "The Silver Palms' Bar", 8, 6), {'soft': True}),
    'drpills':    (29198, 'M', 'IJ', ("door", "'The March Hares' Club", 8, 8), {'soft': True}),
    'billjobs':   (29197, 'M', 'IJ', ('door', 'Cool Chemicals', 10, 8), {'soft': True}),
    'drscott':    (30540, 'M', 'IJ', ('door', 'Cool Chemicals', 10, -8), {'soft': True}),
    'nellie':     (30323, 'F', 'IJ', ('door', 'The Dog & Hare Pub', 8, 8), {'soft': True}),
    # ---------------- Westside (100274) ------------------------------------
    'angel':      (7330, 'F', 'HK', ('door', "Shakey's Bar", 8, 6), {'soft': True}),
    'jonny':      (30459, 'M', 'HK', ('door', 'Studio A', 10, 6), {'soft': True}),
    'anna3':      (30460, 'F', 'HK', ('door', 'Hotel Grande', 8, 8), {'soft': True}),
    'bianca3':    (30503, 'F', 'HK', ("door", "'Bel Canto' Wine Bar", 8, 8), {'soft': True}),
    'hunter':     (33134, 'F', 'HK', ('door', 'Hotel Grande', 8, -8), {'soft': True}),
    'foley':      (33133, 'M', 'HK', ('door', 'Studio A', 12, -10), {'soft': True}),
    'arnold':     (33126, 'M', 'HK', ('door', 'Studio A', 16, 0), {'soft': True}),
    'fanboy':     (7383, 'M', 'HK', ("door", "Cupola's Residence", 8, 8), {'soft': True}),
    'elsie':      (30541, 'F', 'HK', ('door', 'Bel Canto Opera House', 8, 8), {'soft': True}),
    'palooka':    (30322, 'M', 'HK', ("door", "'Twin Palms' Residence", 8, 8), {'soft': True}),
    # ---------------- Casino Royale (100093) -------------------------------
    'george':     (7322, 'M', 'Q', ("door", "Chrissy's Headquarters", 8, 6), {'soft': True}),
    'tamara':     (48702, 'F', 'Q', ("door", "Chrissy's Headquarters", 8, -6), {'soft': True}),
    'stone':      (7305, 'M', 'Q', ('door', 'Casino Royale', 10, 10), {'soft': True}),
    'croupier':   (48690, 'M', 'Q', ('door', 'Casino Royale', 14, -12), {'soft': True}),
    'bud':        (33127, 'M', 'Q', ('door', 'Casino Royale', 10, -6), {'soft': True}),
    'frankie':    (48947, 'M', 'Q', ('door', 'Casino Royale', 18, 6), {'soft': True}),
    'deanbarton': (48949, 'M', 'Q', ('door', 'Casino Royale', 18, 0), {'soft': True}),
    'sonny':      (48961, 'M', 'Q', ('door', 'Casino Royale', 18, -6), {'soft': True}),
}
