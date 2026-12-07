"""Quest spec for the Lawford storyline.  Keys are stable ids (canonical text
rows) or new ids 413xx.  Order = quest_id assignment order."""

# ---- step helpers -------------------------------------------------------------
def T(npc, eng=None, ger=None):
    return {'k': 'talk', 'npc': npc, 'eng': eng, 'ger': ger}


def V(hubk, door, eng, ger, out=4.0, lat=0.0, r=12.0):
    return {'k': 'visit_door', 'hub': hubk, 'door': door, 'out': out, 'lat': lat, 'r': r, 'eng': eng, 'ger': ger}


def VX(sec, x, y, eng, ger, r=8.0):
    return {'k': 'visit_xy', 'sec': sec, 'x': x, 'y': y, 'r': r, 'eng': eng, 'ger': ger}


def EN(sec, eng, ger):
    return {'k': 'enter', 'sec': sec, 'eng': eng, 'ger': ger}


def MG(mg=None, count=1, eng=None, ger=None):
    return {'k': 'mg', 'mg': mg, 'count': count, 'eng': eng, 'ger': ger}


def DL(item, npc, from_npc=None, eng=None, ger=None):
    return {'k': 'deliver', 'item': item, 'npc': npc, 'from': from_npc, 'eng': eng, 'ger': ger}


def ESC(npc, to_npc, eng, ger):
    return {'k': 'escort', 'npc': npc, 'to': to_npc, 'eng': eng, 'ger': ger}


def SOLVE(oid, eng, ger):
    return {'k': 'solve', 'object': oid, 'eng': eng, 'ger': ger}


def F(fid, eng, ger, steps, ordered=True):
    """fid=None -> new flag id; eng/ger None -> canonical flag row already exists."""
    return {'fid': fid, 'eng': eng, 'ger': ger, 'steps': steps, 'ordered': ordered}


def Q(sid, giver, title, **kw):
    d = dict(sid=sid, giver=giver, title=title)
    d.update(kw)
    return d


IT = lambda sid, rar=3: {"stable_id": sid, "item_type": 5, "price": 0, "rarity": rar, "quest_relevant": True}

HEART_E = "Win {n} duels (every won minigame duel earns you a heart)."
HEART_G = "Gewinne {n} Duelle (jedes gewonnene Minispiel-Duell bringt dir ein Herz)."


def HEARTS(n, eng_flag, ger_flag):
    return [F(None, eng_flag, ger_flag, [MG(None, n, HEART_E.format(n=n), HEART_G.format(n=n))])]


# ==============================================================================
FILES = {}

# ------------------------------------------------------------------------------
# lawford_sprawl.json — Chapter 1 + 2: newcomer in the Sprawl, the Smiths, Fingers
# ------------------------------------------------------------------------------
FILES['lawford_sprawl'] = dict(hub='Lawford', chapter='1-2', quests=[
    # ---- Chapter 1: Welcome to the Sprawl (Lilly Felon / Barton Pink / the Smiths)
    Q(18427, 'lilly', 'Welcome To Paradise City', turn='barton', lvl=1, auto=True, chain='lawford_main', next=21347,
      flags=[F(None, "Find Barton Pink in the trailer flats.", "Finde Barton Pink in der Wohnwagensiedlung.", [
          V('L', 'Trailer No. 3', "Walk down to the trailer flats in the Sprawl.", "Geh hinunter zur Wohnwagensiedlung im Sprawl.", out=8, lat=-6, r=18),
          T('barton')])]),
    Q(21347, 'barton', 'A Solid Plan', lvl=1, chain='lawford_main', next=1697,
      flags=[F(None, "Pick up Barton's Special Blueprint from Mr. Fixit.", "Hol Bartons Spezial-Bauplan bei Mr. Fixit ab.", [
          V('L', "Queen's Bar", "Go to Queen's Bar and buy the Special Blueprint from Mr. Fixit.", "Geh in Queen's Bar und kauf Mr. Fixit den Spezial-Bauplan ab.", out=5)])],
      rewards=[IT(11911, 2)]),
    Q(1697, 'barton', 'Rescue The Camera', lvl=1, chain='lawford_main', next=55104,
      flags=[F(None, "Get Barton's camera out of Trailer No. 3.", "Hol Bartons Kamera aus Wohnwagen Nr. 3.", [
          V('L', 'Trailer No. 3', "Sneak up to the door of Trailer No. 3.", "Schleich dich an die Tür von Wohnwagen Nr. 3.", out=3),
          MG('lockcracker', 1, "Pick the trailer lock (win a Lockcracker game).", "Knacke das Wohnwagenschloss (gewinne ein Lockcracker-Spiel).")])]),
    Q(55104, 'barton', 'Hey Lilly', turn='lilly', lvl=1, chain='lawford_main', next=1695),
    Q(1695, 'lilly', 'The Trailer Flats', turn='mrsmith', lvl=1, chain='lawford_main', next=1698),
    Q(1698, 'mrsmith', 'Mystery Man', lvl=1, chain='lawford_main', next=1699,
      flags=[F(None, "Obtain the stranger's ID card from Trailer No. 7.", "Besorge den Ausweis des Fremden aus Wohnwagen Nr. 7.", [
          V('L', 'Trailer No. 7', "Get to the door of Trailer No. 7.", "Geh zur Tür von Wohnwagen Nr. 7.", out=3),
          MG('lockcracker', 1, "Pick the lock of Trailer No. 7 (win a Lockcracker game).", "Knacke das Schloss von Wohnwagen Nr. 7 (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(1755, 2)]),
    Q(1699, 'mrsmith', 'Meeting Ms. Smith', turn='mssmith', lvl=1, chain='lawford_main', next=1700),
    Q(1700, 'mssmith', 'The Bowling Shoes', lvl=2, chain='lawford_main', next=13603,
      flags=[F(None, "Steal the bowling shoes from the Bowling Alley manager's safe.", "Stiehl die Bowlingschuhe aus dem Safe des Bowlingbahn-Managers.", [
          V('L', 'Bowling Alley', "Case the Bowling Alley.", "Spähe die Bowlingbahn aus.", out=4),
          MG('codecracker', 1, "Crack the manager's safe (win a Codecracker game).", "Knacke den Safe des Managers (gewinne ein Codecracker-Spiel).")])]),
    # side: Barton's photo business
    Q(2005, 'barton', 'Urgent Delivery', turn='pics', lvl=1, chain='lawford_barton', pre=[1697], next=8282,
      accept=[IT(1762, 2)],
      flags=[F(None, "Get Barton's film developed.", "Lass Bartons Film entwickeln.", [DL(1762, 'pics')])]),
    Q(8282, 'pics', 'Pale As A Ghost', lvl=1, chain='lawford_barton', next=21348,
      flags=[F(None, "Fetch Pics' bag from the Sun Fun Salon laundry room.", "Hol Pics' Tasche aus der Wäschekammer des Sun Fun Salon.", [
          V('L', 'Sun Fun Salon', "Slip round to the back of the Sun Fun Salon.", "Schleich dich auf die Rückseite des Sun Fun Salon.", out=4),
          MG('lockcracker', 1, "Open the laundry room (win a Lockcracker game).", "Öffne die Wäschekammer (gewinne ein Lockcracker-Spiel).")])]),
    Q(21348, 'barton', 'Stalkerazzi', lvl=2, chain='lawford_barton',
      flags=[F(21849, None, None, [T('stalker', "Find the Stalkerazzi behind Queen's Bar.", "Finde den Stalkerazzi hinter Queen's Bar."),
                                   MG(None, 1, "Beat him in a contest (win any minigame).", "Schlag ihn in einem Wettstreit (gewinne ein beliebiges Minispiel).")])]),
    Q(8319, 'gerli', "Barton Pink's Photos", lvl=2, chain='lawford_gerli', pre=[1700], next=14780,
      flags=[F(None, "Steal Barton's snapshots from Room 3 of the Moviewalk Hotel.", "Stiehl Bartons Schnappschüsse aus Zimmer 3 des Moviewalk Hotels.", [
          EN('MOVIEWALK', "Enter the Moviewalk Hotel.", "Betritt das Moviewalk Hotel."),
          VX('MOVIEWALK', -6.9, 18.5, "Get into Room 3.", "Komm in Zimmer 3.", r=5),
          MG('codecracker', 1, "Crack the room safe (win a Codecracker game).", "Knacke den Zimmersafe (gewinne ein Codecracker-Spiel).")])]),
    Q(14780, 'gerli', 'Itchy Wig', lvl=2, chain='lawford_gerli',
      flags=[F(None, "Find some itching powder.", "Besorge Juckpulver.", [
          V('L', 'Sun Fun Salon', "Raid the Sun Fun Salon supply shelf for itching powder.", "Plündere das Vorratsregal des Sun Fun Salon nach Juckpulver.", out=4, lat=4)]),
             F(15291, None, None, [
          V('L', "'Empire Of The Sun' Tanning Salon", "Reach J-Blo's locker in the 'Empire Of The Sun' east wing.", "Erreiche J-Blos Spind im Ostflügel des 'Empire Of The Sun'.", out=4),
          MG('lockcracker', 1, "Open J-Blo's locker (win a Lockcracker game).", "Öffne J-Blos Spind (gewinne ein Lockcracker-Spiel).")])]),

    # ---- Chapter 2: Joey 'Fingers', Gilda Vamp, Shuffles & Dusty
    Q(13603, 'mssmith', 'Joey Fingers', turn='fingers', lvl=2, chain='lawford_main', next=8284),
    Q(8284, 'fingers', 'Bug Tanning', lvl=2, chain='lawford_main', next=8286,
      flags=[F(17362, None, None, [V('L', 'Sun Fun Salon', "Plant the bug in the men's changing room (east side of the salon).", "Platziere die Wanze in der Herrenumkleide (Ostseite des Salons).", out=3, lat=6, r=8)]),
             F(17363, None, None, [V('L', 'Sun Fun Salon', "Plant the bug in the women's changing room (west side of the salon).", "Platziere die Wanze in der Damenumkleide (Westseite des Salons).", out=3, lat=-6, r=8)])],
      accept=[IT(1764, 2)]),
    Q(8286, 'fingers', 'Gilda Vamp', turn='gilda', lvl=2, chain='lawford_main', next=8288),
    Q(8288, 'gilda', 'The Lawyer', lvl=2, chain='lawford_main', next=13604,
      flags=[F(None, "Lift the lawyer's briefcase from Room 101 of the Cashville Motel.", "Hol den Aktenkoffer des Anwalts aus Zimmer 101 des Cashville Motels.", [
          EN('MOTEL', "Enter the Cashville Motel.", "Betritt das Cashville Motel."),
          T('victoria', "Distract the receptionist, Victoria Buckingham.", "Lenk die Empfangsdame Victoria Buckingham ab."),
          VX('MOTEL', 7.9, 21.0, "Slip into Room 101.", "Schleich dich in Zimmer 101.", r=5),
          MG('codecracker', 1, "Crack the lawyer's safe (win a Codecracker game).", "Knacke den Safe des Anwalts (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(1767, 3)]),
    Q(13604, 'gilda', 'Shuffling Over', turn='shuffles', lvl=2, chain='lawford_main', next=8296),
    Q(8296, 'shuffles', 'One Shady Bowler', lvl=2, chain='lawford_main', next=13605,
      flags=[F(None, "Clean out the hidden safe at Desert Drive 250.", "Räum den versteckten Safe in der Desert Drive 250 aus.", [
          V('L', 'Desert Drive 250', "Get to Desert Drive 250.", "Geh zur Desert Drive 250.", out=4),
          MG('codecracker', 1, "Crack the hidden safe (win a Codecracker game).", "Knacke den versteckten Safe (gewinne ein Codecracker-Spiel).")])]),
    Q(13605, 'shuffles', 'Dusty Devotee', turn='dusty', lvl=2, chain='lawford_main', next=8294),
    Q(8294, 'dusty', 'Cleaning Service', lvl=2, chain='lawford_main', next=13606, social=2,
      flags=[F(None, "Steal the cash from the Just Desert Diner.", "Stiehl das Bargeld aus dem Just Desert Diner.", [
          EN('DINER', "Enter the Just Desert Diner.", "Betritt das Just Desert Diner."),
          VX('DINER', -4.0, 9.5, "Empty the register behind the counter.", "Leere die Kasse hinter dem Tresen.", r=4),
          VX('DINER', 7.0, 18.0, "Reach the manager's safe in the store room.", "Erreiche den Safe des Managers im Lagerraum.", r=4),
          MG('codecracker', 1, "Crack the manager's safe (win a Codecracker game).", "Knacke den Safe des Managers (gewinne ein Codecracker-Spiel).")])]),
    Q(13606, 'dusty', 'Shuffling Back', turn='shuffles', lvl=2, chain='lawford_main', next=13608),
    Q(13608, 'shuffles', 'A Quick Shuffle', lvl=3, chain='lawford_main', next=8297,
      flags=[F(None, "Get the book from the staked-out trailer's wardrobe.", "Hol das Buch aus dem Schrank des beschatteten Wohnwagens.", [
          V('L', 'Stakeout Trailer', "Sneak up to the stakeout trailer.", "Schleich dich an den beschatteten Wohnwagen.", out=4),
          MG('lockcracker', 1, "Pick the trailer lock (win a Lockcracker game).", "Knacke das Wohnwagenschloss (gewinne ein Lockcracker-Spiel).")])]),
    # side: Lucy Woo (Gentleman George's eyes on the Smiths)
    Q(8318, 'lucywoo', 'Watching The Detective', lvl=3, chain='lawford_lucywoo', pre=[8288], next=13620,
      accept=[IT(8855, 2)],
      flags=[F(None, "Get into Room 3 of the Strip Hotel.", "Komm in Zimmer 3 des Strip Hotels.", [
                 V('L', 'Strip Hotel', "Divert the receptionist at the Strip Hotel.", "Lenk den Empfang des Strip Hotels ab.", out=4)]),
             F(21881, None, None, [MG('securityhacker', 1, "Bug the hallway (win a Securityhacker game).", "Verwanze den Flur (gewinne ein Securityhacker-Spiel).")]),
             F(21882, None, None, [MG('securityhacker', 2, "Bug the bathroom (win a second Securityhacker game).", "Verwanze das Bad (gewinne ein zweites Securityhacker-Spiel).")]),
             F(21883, None, None, [MG('securityhacker', 3, "Bug the bedroom (win a third Securityhacker game).", "Verwanze das Schlafzimmer (gewinne ein drittes Securityhacker-Spiel).")])]),
    Q(13620, 'lucywoo', 'Bootlegs', lvl=3, chain='lawford_lucywoo',
      accept=[IT(14787, 2), IT(14788, 2)],
      flags=[F(15300, None, None, [V('L', 'Guitar Rockstar Music Store', "Install the first device in recording booth 1.", "Installiere das erste Gerät in Aufnahmekabine 1.", out=3, lat=4, r=8)]),
             F(15301, None, None, [V('L', 'Guitar Rockstar Music Store', "Install the second device in recording booth 2.", "Installiere das zweite Gerät in Aufnahmekabine 2.", out=3, lat=-4, r=8)])]),
])

# ------------------------------------------------------------------------------
# lawford_strip.json — Chapter 3-5: Hooker Harris, The Strip, Saul Barnum's avenger
# ------------------------------------------------------------------------------
FILES['lawford_strip'] = dict(hub='Lawford', chapter='3-5', quests=[
    # ---- Chapter 3: Frank 'Craps' Castle & the missing bowler
    Q(8297, 'shuffles', "Frank 'Craps' Castle", turn='craps', lvl=3, chain='lawford_main', next=8300),
    Q(8300, 'craps', 'Two Shady Bowlers', lvl=3, chain='lawford_main', next=13607, social=2,
      accept=[IT(1776, 2)],
      flags=[F(None, "Find out which table 'Strike' Santana reserved.", "Finde heraus, welchen Tisch 'Strike' Santana reserviert hat.", [
                 EN('DINER', "Enter the Just Desert Diner.", "Betritt das Just Desert Diner."),
                 MG('interfacehacker', 1, "Check the reservations PC (win an Interfacehacker game).", "Prüfe den Reservierungs-PC (gewinne ein Interfacehacker-Spiel).")]),
             F(11297, None, None, [VX('DINER', 10.6, 5.5, "Bug Santana's booth by the window.", "Verwanze Santanas Nische am Fenster.", r=4)])]),
    Q(13607, 'craps', "Babysitting 'Junior'", turn='junior', lvl=3, chain='lawford_main', next=8302),
    Q(8302, 'junior', 'Where Is Hooker Harris?', lvl=3, chain='lawford_main', next=13609, social=2,
      flags=[F(None, "Find 3 clues in the Junk Shop.", "Finde 3 Hinweise im Junk Shop.", [
          EN('JUNK', "Enter the Junk Shop.", "Betritt den Junk Shop."),
          VX('JUNK', 34.2, 12.0, "Search the luggage by the door (clue 1).", "Durchsuche das Gepäck an der Tür (Hinweis 1).", r=4),
          VX('JUNK', 45.4, 12.0, "Search the strongbox by the window (clue 2).", "Durchsuche die Kassette am Fenster (Hinweis 2).", r=4),
          VX('JUNK', 44.4, 24.0, "Search the shelves at the back (clue 3).", "Durchsuche die Regale hinten (Hinweis 3).", r=4)], ordered=False)]),
    Q(13609, 'junior', 'Finding Hooker Harris', turn='einstein', lvl=3, chain='lawford_main', next=8303,
      accept=[IT(15353, 2)], flags=[F(None, "Bring the clues to Einstein.", "Bring die Hinweise zu Einstein.", [DL(15353, 'einstein')])]),
    Q(8303, 'einstein', 'The Gadget', lvl=3, chain='lawford_main', next=8309,
      flags=[F(None, "Secure the gadget from the trailer Shuffles is watching.", "Sichere das Gerät aus dem Wohnwagen, den Shuffles beobachtet.", [
          V('L', 'Stakeout Trailer', "Get to the stakeout trailer.", "Geh zum beschatteten Wohnwagen.", out=4),
          MG('lockcracker', 1, "Open the trailer (win a Lockcracker game).", "Öffne den Wohnwagen (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(1760, 3)]),
    Q(8309, 'einstein', 'The Contraption', lvl=3, chain='lawford_main', next=13610,
      flags=[F(None, "Take the security system's motherboard from the Staroil Gas Station.", "Hol das Motherboard der Alarmanlage aus der Staroil-Tankstelle.", [
          V('L', 'Staroil Gas Station', "Find the gas station's hidden backroom.", "Finde das versteckte Hinterzimmer der Tankstelle.", out=4),
          MG('interfacehacker', 1, "Open the PC and pull the motherboard (win an Interfacehacker game).", "Öffne den PC und bau das Motherboard aus (gewinne ein Interfacehacker-Spiel).")])]),
    Q(13610, 'einstein', 'Getting The Hook', turn='craps', lvl=3, chain='lawford_main', next=8306,
      accept=[IT(15463, 2)], flags=[F(None, "Hand Einstein's findings to Craps.", "Übergib Einsteins Ergebnisse an Craps.", [DL(15463, 'craps')])]),
    Q(8306, 'craps', 'Rescue Hooker Harris', lvl=4, chain='lawford_main', next=8310,
      flags=[F(None, "Get into Desert Gardens Apartment No. 2.", "Komm in das Desert Gardens Apartment Nr. 2.", [
                 EN('APT2', "Enter Desert Gardens Apartment No. 2.", "Betritt das Desert Gardens Apartment Nr. 2."),
                 MG('lockcracker', 1, "Pick the bedroom lock (win a Lockcracker game).", "Knacke das Schloss zum Schlafzimmer (gewinne ein Lockcracker-Spiel).")]),
             F(21874, None, None, [T('hooker', "Free Hooker Harris.", "Befreie Hooker Harris.")])],
      rewards=[IT(9965, 4)]),
    Q(14779, 'member22', 'Tenpin Machine', lvl=3, chain='lawford_dechapelle', pre=[8309],
      flags=[F(None, "Steal the tenpin machine manual from the 'Big Strike' back office.", "Stiehl das Handbuch der Pinsetter-Maschine aus dem Büro der 'Big Strike'-Bahn.", [
          V('L', "'Big Strike' Bowling Alley", "Break into the 'Big Strike' Bowling Alley.", "Brich in die 'Big Strike'-Bowlingbahn ein.", out=4),
          MG('codecracker', 1, "Crack the back office safe (win a Codecracker game).", "Knacke den Büro-Safe (gewinne ein Codecracker-Spiel).")])]),

    # ---- Chapter 4: The Strip
    Q(8310, 'craps', 'The Strip', turn='elvis', lvl=4, chain='lawford_main', next=14773),
    Q(14773, 'elvis', 'Helping Eddie', turn='eddie', lvl=4, chain='lawford_main', next=14774),
    Q(14774, 'eddie', 'Lucky Underpants', lvl=4, chain='lawford_main', next=8330,
      flags=[F(None, "Find Eddie's 3 pairs of lucky underpants.", "Finde Eddies 3 Glücksunterhosen.", [
          V('L', 'Desert Drive 241', "Search the washing lines at Desert Drive 241.", "Durchsuche die Wäscheleinen an der Desert Drive 241.", out=5, lat=6, r=10),
          V('L', 'Strip Hotel', "Check the laundry bins behind the Strip Hotel.", "Sieh in den Wäschekörben hinter dem Strip Hotel nach.", out=5, lat=-8, r=10),
          V('L', "Hopper's", "Look under the benches outside Hopper's.", "Schau unter den Bänken vor Hopper's nach.", out=5, lat=-4, r=10)], ordered=False)],
      choice=[IT(15332, 3), IT(8867, 3)]),
    Q(8330, 'eddie', 'Lucky Suit', lvl=4, chain='lawford_main', next=14777,
      flags=[F(None, "Cut the power to divert the concierge.", "Kapp den Strom, um den Concierge abzulenken.", [
                 EN('CLUB7', "Enter the Club 7 Penthouse.", "Betritt das Club 7 Penthouse."),
                 MG('electricity', 1, "Cut the power in the power room (win an Electricity game).", "Kapp den Strom im Stromraum (gewinne ein Electricity-Spiel).")]),
             F(None, "Grab the lucky suit from the leftside penthouse.", "Schnapp dir den Glücksanzug aus dem linken Penthouse.", [
                 VX('CLUB7', 19.0, 32.0, "Search the office for the trousers and jacket.", "Durchsuche das Büro nach Hose und Jackett.", r=6),
                 VX('CLUB7', 40.0, 43.0, "Grab the shirt from the bar storage.", "Schnapp dir das Hemd aus dem Barlager.", r=6)], ordered=False)]),
    Q(14777, 'eddie', 'Eightball', turn='eightball', lvl=4, chain='lawford_main', next=14776),
    Q(14776, 'eightball', "Eightball's Pinkies", lvl=4, chain='lawford_main', next=15031,
      flags=[F(None, "Find all 5 pink diamonds.", "Finde alle 5 rosa Diamanten.", [
          V('L', 'Zeus Casino', "Pink diamond 1: the planters outside the Zeus Casino.", "Rosa Diamant 1: die Pflanzkübel vor dem Zeus Casino.", out=6, lat=-10, r=10),
          V('L', 'Coconuts Casino', "Pink diamond 2: the Coconuts Casino forecourt.", "Rosa Diamant 2: der Vorplatz des Coconuts Casino.", out=6, lat=-4, r=10),
          V('L', "Ingot's Casino Penthouse", "Pink diamond 3: by the Ingot's Casino entrance.", "Rosa Diamant 3: am Eingang des Ingot's Casino.", out=6, lat=-6, r=10),
          V('L', 'Music Palace', "Pink diamond 4: the Music Palace steps.", "Rosa Diamant 4: die Treppe des Music Palace.", out=6, lat=4, r=10),
          V('L', "'Empire Of The Sun' Tanning Salon", "Pink diamond 5: outside the 'Empire Of The Sun'.", "Rosa Diamant 5: vor dem 'Empire Of The Sun'.", out=6, lat=0, r=10)], ordered=False)],
      rewards=[IT(15335, 4)]),
    Q(15031, 'eightball', 'Moving Up The Strip', turn='southpaw', lvl=4, chain='lawford_main', next=8326),
    Q(8326, 'cyndy', 'The Autograph', turn='mick', lvl=4, chain='lawford_main', next=9997, social=3,
      flags=[F(None, "Sneak into the Music Palace changing rooms.", "Schleich dich in die Garderoben des Music Palace.", [
          V('L', 'Music Palace', "Get past the guards at the Music Palace stage door.", "Komm an den Wachen am Bühneneingang des Music Palace vorbei.", out=4, lat=-6, r=10),
          MG('securityhacker', 1, "Beat the backstage security (win a Securityhacker game).", "Überliste die Backstage-Sicherung (gewinne ein Securityhacker-Spiel).")])]),
    Q(9997, 'mick', "Mick Haggard's Shirt", turn='cyndy', lvl=4, chain='lawford_main', next=8327,
      accept=[IT(8858, 3)], flags=[F(None, "Bring the autographed T-shirt to Cyndy Hugs.", "Bring das signierte T-Shirt zu Cyndy Hugs.", [DL(8858, 'cyndy')])]),
    Q(8327, 'cyndy', 'Song In Progress', lvl=4, chain='lawford_main', next=14775, social=3,
      flags=[F(None, "Steal the Rolling Bones' demo recordings.", "Stiehl die Demo-Aufnahmen der Rolling Bones.", [
          V('L', 'Music Palace', "Reach the Music Palace recording suite (north-east side).", "Erreiche das Aufnahmestudio des Music Palace (Nordostseite).", out=4, lat=6, r=10),
          MG('codecracker', 1, "Open the tape safe (win a Codecracker game).", "Öffne den Bandsafe (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(8860, 3)]),

    # ---- Chapter 5: Saul Barnum's avenger
    Q(14775, 'eightball', 'Saul Barnum', turn='southpaw', lvl=5, chain='lawford_main', next=8311),
    Q(8311, 'southpaw', "Greenback's Croupiers", lvl=5, chain='lawford_main', next=8325,
      accept=[IT(8631, 2)],
      flags=[F(None, "Get the croupiers out of their living room.", "Lock die Croupiers aus ihrem Wohnzimmer.", [
                 V('L', 'Desert Gardens Apartment No. 4', "Get to Desert Gardens No. 4.", "Geh zu Desert Gardens Nr. 4.", out=4),
                 MG('electricity', 1, "Rig the appliances as a diversion (win an Electricity game).", "Manipuliere die Haushaltsgeräte als Ablenkung (gewinne ein Electricity-Spiel).")]),
             F(15289, None, None, [MG('lockcracker', 1, "Slip in and plant the evidence (win a Lockcracker game).", "Schleich dich hinein und platziere die Beweise (gewinne ein Lockcracker-Spiel).")])]),
    Q(8325, 'southpaw', "Greenback's Rolling Bones", lvl=5, chain='lawford_main', next=8313, social=3,
      flags=[F(10191, None, None, [V('L', 'Music Palace', "Sabotage the first mixing desk.", "Sabotiere das erste Mischpult.", out=3, lat=-3, r=8)]),
             F(10192, None, None, [V('L', 'Music Palace', "Sabotage the second mixing desk.", "Sabotiere das zweite Mischpult.", out=3, lat=3, r=8)]),
             F(10193, None, None, [MG('electricity', 1, "Fry the third mixing desk (win an Electricity game).", "Grille das dritte Mischpult (gewinne ein Electricity-Spiel).")])]),
    Q(8313, 'eightball', "Greenback's Casino", lvl=5, chain='lawford_main', next=13613, social=2,
      flags=[F(None, "Steal the awards from the Zeus Casino lobby display case.", "Stiehl die Auszeichnungen aus der Vitrine in der Lobby des Zeus Casino.", [
          V('L', 'Zeus Casino', "Break into the Zeus Casino.", "Brich ins Zeus Casino ein.", out=3),
          MG('securityhacker', 1, "Beat the lobby alarm (win a Securityhacker game).", "Überliste den Lobby-Alarm (gewinne ein Securityhacker-Spiel).")\
          , MG('lockcracker', 1, "Open the display case (win a Lockcracker game).", "Öffne die Vitrine (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(12078, 3)]),
    Q(13613, 'eightball', "Greenback's Ruin", lvl=5, chain='lawford_main', next=33113,
      accept=[IT(12084, 3), IT(12085, 3)],
      flags=[F(None, "Get into Greenback's penthouse on top of Ingot's Casino.", "Komm in Greenbacks Penthouse auf dem Ingot's Casino.", [
                 V('L', "Ingot's Casino Penthouse", "Reach the penthouse lift of Ingot's Casino.", "Erreiche den Penthouse-Aufzug des Ingot's Casino.", out=3)]),
             F(15298, None, None, [MG('codecracker', 1, "Crack the first safe (win a Codecracker game).", "Knacke den ersten Safe (gewinne ein Codecracker-Spiel).")]),
             F(15299, None, None, [MG('codecracker', 2, "Crack the second safe (win a second Codecracker game).", "Knacke den zweiten Safe (gewinne ein zweites Codecracker-Spiel).")])]),
    Q(33113, 'eightball', 'A Duel With Eightball', lvl=5, chain='lawford_main', next=2040001,
      flags=[F(34919, None, None, [T('duellist', "Challenge Eightball's duellist.", "Fordere Eightballs Duellanten heraus."),
                                   MG(None, 1, "Win the duel (win any minigame).", "Gewinne das Duell (gewinne ein beliebiges Minispiel).")])],
      rewards=[IT(11306, 5)], rep=40),
    # Palmview (2040001 -> 2040002 -> 2040000) is defined in scenes_meta/hub_lawford_palmview.json
])

# ------------------------------------------------------------------------------
# lawford_hare_green.json — Chapter 6-7: Grand Tournament, Danny Boy's track war,
# Sugar's frame-up of the Gardners (Hare Green & Palm View, Eastside, Central)
# ------------------------------------------------------------------------------
FILES['lawford_hare_green'] = dict(hub='hub_curam_lawford_ij', chapter='6-7', quests=[
    # ---- Chapter 6: the Grand Tournament is the shared chain (shared_tournament.json, 2100002 ...);
    #      Tyler Urban points the Lawford challenger at Chrissy's HQ (Black Betty gives 2100002).
    Q(41330, 'tyler', "Tyler's Ticket", turn='blackbetty', lvl=5, chain='lawford_tournament', pre=[2040000], new=True),

    # ---- Chapter 7a: Danny Boy's track war (Palmview -> Hare Green)
    Q(29210, 'danny', "The 'Good' Doctor", turn='drpills', lvl=6, chain='lawford_main', pre=[2040000], next=29218,
      flags=[F(None, "Find Dr. 'Pills' Donovan by the boxing club in Hare Green.", "Finde Dr. 'Pills' Donovan beim Boxclub in Hare Green.", [
          EN('IJ', "Travel to Hare Green & Palm View.", "Reise nach Hare Green & Palm View."),
          T('drpills')])]),
    Q(29218, 'drpills', "The 'Good' Doctor's Kitbag", lvl=6, chain='lawford_main', next=15820,
      flags=[F(None, "Get Dr. Pills' kitbag out of the 'March Hares' Boxing Club.", "Hol Dr. Pills' Arzttasche aus dem Boxclub 'The March Hares'.", [
          V('IJ', "'The March Hares' Club", "Get round to the boxing club's back door.", "Geh zur Hintertür des Boxclubs.", out=4, lat=-6, r=10),
          MG('lockcracker', 1, "Pick the back door lock (win a Lockcracker game).", "Knacke das Schloss der Hintertür (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(15822, 3)]),
    Q(15820, 'drpills', 'Masking Agent', turn='danny', lvl=6, chain='lawford_main', next=29222,
      accept=[IT(15827, 3)], flags=[F(None, "Deliver the masking agent to Danny Boy in Palmview.", "Bring das Maskierungsmittel zu Danny Boy nach Palmview.", [DL(15827, 'danny')])]),
    Q(29222, 'danny', 'The Steroids Guy', turn='billjobs', lvl=7, chain='lawford_main', next=16267,
      accept=[IT(15829, 3)], flags=[F(None, "Hand the masking agent to Bill Jobs near 'Cool Chemicals'.", "Übergib Bill Jobs bei 'Cool Chemicals' das Maskierungsmittel.", [DL(15829, 'billjobs')])]),
    Q(16267, 'billjobs', 'Dope & Glory', turn='danny', lvl=7, chain='lawford_main', next=8340, social=2,
      flags=[F(None, "Fake your way into the 'Cool Chemicals' R&D facility.", "Verschaff dir mit gefälschtem Ausweis Zutritt zur Forschungsanlage 'Cool Chemicals'.", [
                 V('IJ', 'Cool Chemicals', "Break in through the delivery entrance.", "Brich durch den Lieferanteneingang ein.", out=4, lat=8, r=10),
                 MG('interfacehacker', 1, "Forge a facility ID card (win an Interfacehacker game).", "Fälsche einen Anlagenausweis (gewinne ein Interfacehacker-Spiel)."),
                 V('IJ', 'Cool Chemicals', "Walk in through the main entrance with the fake ID.", "Spaziere mit dem falschen Ausweis durch den Haupteingang.", out=3, r=8)]),
             F(None, "Mask the prototype steroids in the steroid lab.", "Maskiere die Prototyp-Steroide im Steroidlabor.", [
                 MG('codecracker', 1, "Open the lab's sample safe (win a Codecracker game).", "Öffne den Probensafe des Labors (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(16207, 4)]),
    Q(8340, 'billjobs', 'Project HEROD', lvl=7, chain='lawford_main', next=30556,
      flags=[F(None, "Find the USB dongle in the managers' office of the R&D facility.", "Finde den USB-Dongle im Managerbüro der Forschungsanlage.", [
                 V('IJ', 'Cool Chemicals', "Break into the R&D facility.", "Brich in die Forschungsanlage ein.", out=4, lat=-8, r=10),
                 MG('lockcracker', 1, "Open the managers' office (win a Lockcracker game).", "Öffne das Managerbüro (gewinne ein Lockcracker-Spiel).")])] +
            [F(31483 + i, None, None, [MG('interfacehacker', i + 1, "Download the data from Main Server 0%d (Interfacehacker win #%d)." % (i + 1, i + 1),
                                          "Lade die Daten von Hauptserver 0%d herunter (Interfacehacker-Sieg Nr. %d)." % (i + 1, i + 1))]) for i in range(6)],
      rewards=[IT(31489, 4)]),
    Q(30556, 'danny', 'Testing The Dogmeat', lvl=7, chain='lawford_main', next=29224,
      flags=[F(33944, None, None, [
          V('IJ', "The Dogs' Stadium", None, None, out=6, lat=-8, r=10),
          V('IJ', "The Dogs' Stadium", None, None, out=6, lat=8, r=10)], ordered=False)]),

    # ---- Chapter 7b: Sugar's frame-up of the Gardners
    Q(41310, 'sugar', 'Sweet Connections', turn='sugarij', lvl=6, chain='lawford_sugar', pre=[10480, 2040000], next=15774, new=True),
    Q(15774, 'sugarij', 'GPS Transmitter', lvl=6, chain='lawford_sugar', next=8363,
      accept=[IT(15768, 2), IT(15770, 3)],
      flags=[F(None, "Get into The Dogs' Stadium posing as Health & Safety.", "Komm als Gesundheitsinspektor in das Hundestadion.", [
                 V('IJ', "The Dogs' Stadium", "Show the Health & Safety pass at the stadium reception.", "Zeig am Empfang des Stadions den Gesundheitsausweis vor.", out=4, r=10)]),
             F(15776, None, None, [MG('securityhacker', 1, "Trigger the transmission jammer (win a Securityhacker game).", "Löse den Störsender aus (gewinne ein Securityhacker-Spiel).")]),
             F(15775, None, None, [MG('lockcracker', 1, "Fit the GPS transmitters to the diamond collars (win a Lockcracker game).", "Befestige die GPS-Sender an den Diamanthalsbändern (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(15777, 3)]),
    Q(8363, 'sugarij', "The Gardner's Lovenest", lvl=7, chain='lawford_sugar', next=33266,
      flags=[F(None, "Break into the Gardners' Residence.", "Brich in die Residenz der Gardners ein.", [
                 V('IJ', "Gardners' Residence", "Get to the Gardners' Residence.", "Geh zur Residenz der Gardners.", out=4),
                 MG('lockcracker', 1, "Pick the residence lock (win a Lockcracker game).", "Knacke das Schloss der Residenz (gewinne ein Lockcracker-Spiel)."),
                 MG('codecracker', 1, "Open the wardrobe safe: cufflinks and an earring (win a Codecracker game).", "Öffne den Schranksafe: Manschettenknöpfe und ein Ohrring (gewinne ein Codecracker-Spiel).")]),
             F(16630, None, None, [MG('interfacehacker', 1, "Read Angel's diary on her laptop (win an Interfacehacker game).", "Lies Angels Tagebuch auf ihrem Laptop (gewinne ein Interfacehacker-Spiel).")])],
      rewards=[IT(16596, 3), IT(16595, 3)]),
    Q(33266, 'sugarij', 'Framing The Gardners', lvl=8, chain='lawford_sugar', next=48762, social=2,
      accept=[IT(16595, 3), IT(16596, 3)],
      flags=[F(33715, None, None, [V('E', "Saint Peter's Chapel", "Trigger the organ diversion in Saint Peter's Chapel (Eastside).", "Löse in der Saint Peter's Chapel (Eastside) das Orgel-Ablenkungsmanöver aus.", out=4, r=10)]),
             F(33716, None, None, [MG('lockcracker', 1, "Take the chalice from the altar and leave Angel's earring (win a Lockcracker game).", "Nimm den Kelch vom Altar und lass Angels Ohrring liegen (gewinne ein Lockcracker-Spiel).")]),
             F(33753, None, None, [V('E', "Smokey's Whiskey Distillery", "Steal the Last Bottle Of Original Smokey and leave Danny Boy's cufflink in the locker.", "Stiehl die letzte Flasche Original Smokey und lass Danny Boys Manschettenknopf im Spind.", out=4, r=10)])]),
    Q(48762, 'sugarij', 'Nightclub Alibi', lvl=9, chain='lawford_sugar', social=2,
      flags=[F(None, "Break into the Snake Pit nightclub (Central).", "Brich in den Nachtclub Snake Pit (Central) ein.", [
                 V('C', 'Snake Pit', "Get into the Snake Pit and steal the guestbook.", "Geh in den Snake Pit und stiehl das Gästebuch.", out=4, r=10),
                 MG('securityhacker', 1, "Swap the Gardner snapshots in the fame galleries (win a Securityhacker game).", "Tausche in den Ruhmesgalerien die Gardner-Fotos aus (gewinne ein Securityhacker-Spiel).")]),
             F(50439, None, None, [MG('electricity', 1, "Burn Danny Boy's bar tab (win an Electricity game).", "Verbrenne Danny Boys Deckel (gewinne ein Electricity-Spiel).")]),
             F(50441, None, None, [MG('interfacehacker', 1, None, None), MG('interfacehacker', 2, None, None)])],
      rewards=[IT(23119, 3)], rep=40),
])

# ------------------------------------------------------------------------------
# lawford_westside.json — Chapter 8: Movieville (Westside)
# ------------------------------------------------------------------------------
FILES['lawford_westside'] = dict(hub='hub_lawford_hk_stimato_ij', chapter='8', quests=[
    Q(29224, 'danny', 'Costume Ball', turn='angel', lvl=8, chain='lawford_main', next=33148,
      flags=[F(None, "Get the manager's Studio Pass from the 'Palmview Pictures' Multiplex.", "Besorge den Studioausweis des Managers aus dem Multiplex 'Palmview Pictures'.", [
                 V('IJ', 'Palmview Pictures', "Break into 'Palmview Pictures'.", "Brich ins 'Palmview Pictures' ein.", out=4, r=10),
                 MG('codecracker', 1, "Crack the manager's desk safe (win a Codecracker game).", "Knacke den Schreibtischsafe des Managers (gewinne ein Codecracker-Spiel).")]),
             F(None, "Collect the Sheriff and Gunslinger costumes from Studio A.", "Hol die Sheriff- und Revolverheld-Kostüme aus Studio A.", [
                 EN('HK', "Travel to Westside.", "Reise nach Westside."),
                 V('HK', 'Studio A', "Get onto the Studio A lot with the Studio Pass.", "Komm mit dem Studioausweis auf das Gelände von Studio A.", out=4, r=10),
                 MG('lockcracker', 1, "Open the wardrobe trailer (win a Lockcracker game).", "Öffne den Garderobenwagen (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(28873, 2)]),
    Q(33148, 'angel', 'Charming Jonny Phoenix', turn='jonny', lvl=8, chain='lawford_main', next=33163),
    Q(33163, 'jonny', "Jonny Phoenix's Wishes", lvl=9, chain='lawford_main', next=41320,
      flags=[F(33273, None, None, [ESC('anna3', 'jonny', "Talk to Anna and bring her to Jonny Phoenix.", "Sprich Anna an und bring sie zu Jonny Phoenix.")]),
             F(33274, None, None, [ESC('bianca3', 'jonny', "Talk to Bianca and bring her to Jonny Phoenix.", "Sprich Bianca an und bring sie zu Jonny Phoenix.")]),
             F(33275, None, None, [ESC('cindy3', 'jonny', "Talk to Cindy and bring her to Jonny Phoenix.", "Sprich Cindy an und bring sie zu Jonny Phoenix.")]),
             F(33276, None, None, [V('HK', 'Studio A', None, None, out=6, lat=-12, r=10),
                                   V('HK', 'Hotel Grande', None, None, out=6, lat=12, r=10),
                                   V('HK', 'Bel Canto Opera House', None, None, out=6, lat=-10, r=10)], ordered=False)],
      accept=[IT(30389, 3)]),
    Q(41320, 'angel', "Angel's Tip-Off", turn='bud', lvl=9, chain='lawford_main', next=33157, new=True),
    Q(33157, 'bud', 'Casino Schedule', lvl=9, chain='lawford_main', next=53123,
      flags=[F(None, "Photograph the event manager's year planner.", "Fotografiere den Jahresplaner der Event-Managerin.", [
          V('HK', "'Twin Palms' Residence", "Break into the event manager's condo at the 'Twin Palms' Residence.", "Brich in die Wohnung der Event-Managerin in der 'Twin Palms' Residence ein.", out=4, r=10),
          MG('lockcracker', 1, "Pick the condo lock (win a Lockcracker game).", "Knacke das Wohnungsschloss (gewinne ein Lockcracker-Spiel)."),
          MG('securityhacker', 1, "Photograph the planner without tripping the alarm (win a Securityhacker game).", "Fotografiere den Planer, ohne den Alarm auszulösen (gewinne ein Securityhacker-Spiel).")])],
      rewards=[IT(31773, 3)]),
    # Westside side quests
    Q(33137, 'hunter', 'Playing Paparazzi', lvl=9, chain='lawford_westside_daily', pre=[33148], daily=True,
      flags=[F(34160 + i, None, None, [V('HK', d, None, None, out=o, lat=l, r=10)])
             for i, (d, o, l) in enumerate([('Hotel Grande', 6, 6), ('Studio A', 6, 8), ('Bel Canto Opera House', 6, 6),
                                             ("Cupola's Residence", 6, 0), ("'Twin Palms' Residence", 6, 0),
                                             ("Shakey's Bar", 6, -6), ("'Bel Canto' Wine Bar", 6, -6)])]),
    Q(33138, 'hunter', 'Trashy Credentials', lvl=9, chain='lawford_westside', pre=[33148],
      flags=[F(None, "Search the litterbins of Movieville for Hunter's press pass.", "Durchsuche die Mülleimer von Movieville nach Hunters Presseausweis.", [
          V('HK', 'Hotel Grande', "Check the litterbins outside the Hotel Grande.", "Durchsuche die Mülleimer vor dem Hotel Grande.", out=6, lat=-12, r=10),
          V('HK', "Shakey's Bar", "Check the litterbins by Shakey's Bar.", "Durchsuche die Mülleimer bei Shakey's Bar.", out=6, lat=10, r=10),
          MG('lockcracker', 1, "Pry open the locked litterbin (win a Lockcracker game).", "Brich den verschlossenen Mülleimer auf (gewinne ein Lockcracker-Spiel).")])]),
    Q(33141, 'foley', "The Bugman's Test", lvl=9, chain='lawford_westside', pre=[33148],
      flags=[F(34173, None, None, [MG('securityhacker', 1, "Beat Guy Foley's security system (win a Securityhacker game).", "Überliste Guy Foleys Sicherheitssystem (gewinne ein Securityhacker-Spiel).")])]),
    Q(33142, 'arnold', 'The Studio Tour', lvl=8, chain='lawford_westside', pre=[29224],
      flags=[F(34174, "Spot all 8 famous movie scenes on the studio lot.", "Entdecke alle 8 berühmten Filmszenen auf dem Studiogelände.",
               [V('HK', d, None, None, out=o, lat=l, r=10) for d, o, l in [
                   ('Studio A', 8, 14), ('Studio A', 14, -6), ("Cupola's Residence", 8, -8), ("'Twin Palms' Residence", 8, -8),
                   ('Hotel Grande', 10, 0), ('Bel Canto Opera House', 8, 0), ("Shakey's Bar", 10, 0), ('SS Barbarossa', 8, 0)]], ordered=False)]),
    Q(33144, 'fanboy', 'The Lost Script', lvl=8, chain='lawford_westside', pre=[29224],
      flags=[F(None, "Find 5 script excerpts around Movieville.", "Finde 5 Drehbuchauszüge in Movieville.", [
          V('HK', 'Studio A', "Script excerpt 1: the Studio A gate.", "Drehbuchauszug 1: das Tor von Studio A.", out=8, lat=8, r=10),
          V('HK', "Cupola's Residence", "Script excerpt 2: outside Cupola's Residence.", "Drehbuchauszug 2: vor Cupola's Residence.", out=6, lat=6, r=10),
          V('HK', 'Hotel Grande', "Script excerpt 3: the Hotel Grande terrace.", "Drehbuchauszug 3: die Terrasse des Hotel Grande.", out=6, lat=-6, r=10),
          V('HK', "Shakey's Bar", "Script excerpt 4: the tables outside Shakey's Bar.", "Drehbuchauszug 4: die Tische vor Shakey's Bar.", out=6, lat=0, r=10),
          V('HK', "'Bel Canto' Wine Bar", "Script excerpt 5: by the 'Bel Canto' Wine Bar.", "Drehbuchauszug 5: bei der Weinbar 'Bel Canto'.", out=6, lat=0, r=10)], ordered=False)],
      rewards=[IT(30349, 3)]),
    Q(33154, 'arnold', 'Vote Me!', lvl=9, chain='lawford_westside_hearts', pre=[33142], repeat=True,
      flags=HEARTS(12, "Collect 12 female hearts for Arnold Reagan Jr.", "Sammle 12 weibliche Herzen für Arnold Reagan Jr.")),
    Q(30548, 'elsie', 'Movie Star', lvl=8, chain='lawford_westside_hearts', pre=[29224], repeat=True,
      flags=HEARTS(10, "Collect 10 female hearts for Elsie.", "Sammle 10 weibliche Herzen für Elsie.")),
    Q(30325, 'palooka', "Paradise City's Next Top Model", lvl=8, chain='lawford_westside_hearts', pre=[29224], daily=True,
      flags=HEARTS(5, "Collect 5 female Lawford hearts for Jack 'Showtime' Palooka.", "Sammle 5 weibliche Lawford-Herzen für Jack 'Showtime' Palooka.")),
])

# ------------------------------------------------------------------------------
# lawford_casino_royale.json — Chapter 9: Chrissy Lawford vs. the Corporation
# ------------------------------------------------------------------------------
FILES['lawford_casino_royale'] = dict(hub='hub_lawford_q', chapter='9', quests=[
    Q(53123, 'bud', "Chrissy's Headquarters", turn='george', lvl=10, chain='lawford_main', next=48708,
      flags=[F(None, "Meet 'Gentleman' George at Chrissy's Headquarters.", "Triff 'Gentleman' George in Chrissys Hauptquartier.", [
          EN('Q', "Travel to Casino Royale.", "Reise zum Casino Royale."),
          T('george')])]),
    Q(48708, 'george', 'The Casino Royale Plan', lvl=10, chain='lawford_main', next=48711, social=2,
      flags=[F(None, "Collect the security plan parts 1-3 from the Wing 1 bar manager's safe.", "Hol die Sicherheitsplan-Teile 1-3 aus dem Safe des Barmanagers in Flügel 1.", [
                 V('Q', 'Casino Royale', "Slip into Casino Royale Wing 1.", "Schleich dich in Flügel 1 des Casino Royale.", out=4, lat=-8, r=10),
                 MG('codecracker', 1, "Crack the Wing 1 bar manager's safe (win a Codecracker game).", "Knacke den Safe des Barmanagers in Flügel 1 (gewinne ein Codecracker-Spiel).")]),
             F(None, "Collect the security plan parts 4-5 from the Wing 2 bar manager's safe.", "Hol die Sicherheitsplan-Teile 4-5 aus dem Safe des Barmanagers in Flügel 2.", [
                 V('Q', 'Casino Royale', "Slip into Casino Royale Wing 2.", "Schleich dich in Flügel 2 des Casino Royale.", out=4, lat=8, r=10),
                 MG('codecracker', 2, "Crack the Wing 2 bar manager's safe (win a second Codecracker game).", "Knacke den Safe des Barmanagers in Flügel 2 (gewinne ein zweites Codecracker-Spiel).")])]),
    Q(48711, 'george', 'Chrissy', turn='chrissy', lvl=10, chain='lawford_main', next=48712,
      flags=[F(None, "Bring the vault security plan to Chrissy at the Junk Shop on the Strip.", "Bring den Tresor-Sicherheitsplan zu Chrissy in den Junk Shop am Strip.", [
          EN('JUNK', "Enter the Junk Shop.", "Betritt den Junk Shop."), T('chrissy')])]),
    Q(48712, 'chrissy', "Art Lawford's Paintings", turn='mssmith', lvl=11, chain='lawford_main', next=48727, social=2,
      flags=[F(None, "Set yourself up as a curator at the Art Museum (Central).", "Gib dich im Kunstmuseum (Central) als Kurator aus.", [
                 V('C', 'Art Museum', "Break into the Art Museum's back depot.", "Brich in das Hinterlager des Kunstmuseums ein.", out=4, r=10),
                 MG('interfacehacker', 1, "Fake a transit order (win an Interfacehacker game).", "Fälsche einen Transportauftrag (gewinne ein Interfacehacker-Spiel).")]),
             F(50413, None, None, [MG(None, i + 1, None, None) for i in range(6)])]),
    Q(48727, 'chrissy', 'Spying For Chrissy', lvl=11, chain='lawford_main', next=48757,
      flags=[F(50620, None, None, [V('C', d, None, None, out=o, lat=l, r=10) for d, o, l in [
          ('City Hall', 8, 10), ('City Hall', 8, -10), ('Royal Hotel', 6, 0), ('City Bank', 6, 0)]], ordered=False)]),
    Q(48757, 'bud', 'The Rat Pack', lvl=11, chain='lawford_main', next=48728,
      flags=[F(50711, None, None, [T('frankie', "Challenge Frankie Sylvester.", "Fordere Frankie Sylvester heraus."), MG(None, 1, "Beat Frankie in a duel (win any minigame).", "Schlag Frankie im Duell (gewinne ein beliebiges Minispiel).")]),
             F(50712, None, None, [T('deanbarton', "Challenge Dean Barton.", "Fordere Dean Barton heraus."), MG(None, 2, "Beat Dean in a duel (win a second minigame).", "Schlag Dean im Duell (gewinne ein zweites Minispiel).")]),
             F(50713, None, None, [T('sonny', "Challenge Sonny Prince Jr.", "Fordere Sonny Prince Jr. heraus."), MG(None, 3, "Beat Sonny in a duel (win a third minigame).", "Schlag Sonny im Duell (gewinne ein drittes Minispiel).")])]),
    Q(48728, 'chrissy', "Chrissy's Revenge", lvl=12, chain='lawford_main', next=48729, social=3,
      flags=[F(None, "Raid the Casino Royale vault as the 'Red Daredevils'.", "Plündere als 'Red Daredevils' den Tresor des Casino Royale.", [
                 V('Q', 'Casino Royale', "Enter through the Casino Royale back entrance.", "Geh durch den Hintereingang des Casino Royale.", out=4, lat=12, r=10),
                 MG('securityhacker', 1, "Shut down the vault lasers (win a Securityhacker game).", "Schalte die Tresorlaser ab (gewinne ein Securityhacker-Spiel)."),
                 MG('codecracker', 1, "Crack the vault door (win a Codecracker game).", "Knacke die Tresortür (gewinne ein Codecracker-Spiel).")]),
             F(52985, None, None, [T('henchwoman', "Drop the loot with Chrissy's Henchwoman at the Coconuts Casino bar.", "Gib die Beute bei Chrissys Handlangerin an der Bar des Coconuts Casino ab.")])],
      rewards=[IT(12399, 5)], rep=60),
    Q(48729, 'chrissy', "Chrissy's Envoy", turn='mckensie', lvl=12, chain='lawford_main',
      flags=[F(None, "Deliver Chrissy's message to Ian 'The' McKensie.", "Überbringe Ian 'The' McKensie Chrissys Botschaft.", [
          EN('CP', "Travel to Cúram territory (McKensie's Headquarters).", "Reise ins Cúram-Gebiet (McKensies Hauptquartier)."),
          T('mckensie', "Give Chrissy's message to Ian 'The' McKensie.", "Übergib Ian 'The' McKensie Chrissys Botschaft.")])],
      rep=80),
    # side: Tamara Crown / Gentleman George surveillance
    Q(48763, 'tamara', 'Watching The Lawyers', lvl=10, chain='lawford_george', pre=[53123], next=48764,
      flags=[F(50572, None, None, [V('C', 'Crane & Gable Offices', None, None, out=6, lat=8, r=10),
                                   V('C', 'Crane & Gable Offices', None, None, out=6, lat=-8, r=10)], ordered=False)]),
    Q(48764, 'tamara', 'The Firm', lvl=11, chain='lawford_george', next=48765, social=2,
      flags=[F(50152, None, None, [MG('interfacehacker', i + 1, None, None) for i in range(3)]),
             F(50153, None, None, [V('C', 'Crane & Gable Offices', None, None, out=3, lat=l, r=8) for l in (-6, -2, 2, 6)], ordered=False)]),
    Q(48765, 'tamara', 'Intercept The Comms', lvl=11, chain='lawford_george', next=48766,
      flags=[F(None, "Get to the Telecom Box servicing Dice Enterprises.", "Geh zum Telefonverteiler von Dice Enterprises.", [
                 V('C', 'Dice Enterprises Offices', "Find the Telecom Box outside Dice Enterprises.", "Finde den Telefonverteiler vor Dice Enterprises.", out=5, lat=6, r=10)]),
             F(50575, None, None, [MG('electricity', 1, "Bug the Telecom Box (win an Electricity game).", "Verwanze den Telefonverteiler (gewinne ein Electricity-Spiel).")])]),
    Q(48766, 'tamara', "A Bounty On George's Head", lvl=11, chain='lawford_george', next=48709,
      flags=[F(50603, None, None, [V(h, d, None, None, out=6, lat=l, r=10) for h, d, l in [
          ('Q', 'Casino Royale', -14), ('Q', "Chrissy's Headquarters", 14), ('C', 'City Hall', 0), ('C', 'Snake Pit', 6), ('L', 'Zeus Casino', -16)]], ordered=False)]),
    Q(48709, 'george', "Gentleman George's Envoy", turn='enrica', lvl=11, chain='lawford_george',
      flags=[F(None, "Deliver George's dossier to Enrica Baritone.", "Überbringe Enrica Baritone Georges Dossier.", [
          EN('SP', "Travel to Haven (Baritone's Headquarters).", "Reise nach Haven (Baritones Hauptquartier)."),
          T('enrica', "Give George's dossier to Enrica Baritone.", "Übergib Enrica Baritone Georges Dossier.")])], rep=40),
    Q(48732, 'stone', 'Stone Challenges All Warriors', lvl=11, chain='lawford_stone', pre=[48709],
      flags=[F(f, None, None, [MG(None, i + 1, "Beat Cúram warrior #%d (win %d duel(s))." % (i + 1, i + 1), "Schlag Cúram-Krieger Nr. %d (gewinne %d Duell(e))." % (i + 1, i + 1))])
             for i, f in enumerate([51737, 51738, 51739, 51740, 51742])]),
    Q(48733, 'stone', 'Stone Challenges All Goodfellas', lvl=11, chain='lawford_stone', pre=[48732],
      flags=[F(f, None, None, [MG(None, i + 1, "Beat Stimato goodfella #%d (win %d duel(s))." % (i + 1, i + 1), "Schlag Stimato-Goodfella Nr. %d (gewinne %d Duell(e))." % (i + 1, i + 1))])
             for i, f in enumerate([51717, 51718, 51719, 51720, 51721])]),
    # dailies: rattling Casino Royale (Sammy 'Ninja', Desert Gardens Apt. 2)
    Q(53126, 'sammy', 'Get The Passwords', lvl=11, chain='lawford_casino_daily', pre=[48727], daily=True, social=2,
      flags=[F(None, "Get into Casino Royale Wing 1.", "Komm in Flügel 1 des Casino Royale.", [
                 V('Q', 'Casino Royale', "Slip into Wing 1.", "Schleich dich in Flügel 1.", out=4, lat=-8, r=10)]),
             F(53270, None, None, [MG('interfacehacker', 1, "Hack the manager's PC (win an Interfacehacker game).", "Hacke den PC des Managers (gewinne ein Interfacehacker-Spiel).")])]),
    Q(53127, 'sammy', 'Slots Of Kings', lvl=11, chain='lawford_casino_daily', pre=[48727], daily=True, social=2,
      flags=[F(None, "Get into the closed Wing 2 of Casino Royale.", "Komm in den geschlossenen Flügel 2 des Casino Royale.", [
                 V('Q', 'Casino Royale', "Slip into Wing 2.", "Schleich dich in Flügel 2.", out=4, lat=8, r=10)]),
             F(53272, None, None, [MG('codecracker', 1, "Hit the jackpot on the Kings' Slots (win a Codecracker game).", "Knack den Jackpot am Königs-Automaten (gewinne ein Codecracker-Spiel).")])]),
])

# ------------------------------------------------------------------------------
# lawford_side.json — odd jobs, side chains, repeatables & dailies
# ------------------------------------------------------------------------------
FILES['lawford_side'] = dict(hub='Lawford', chapter='side', quests=[
    # Sugar Coleman's sweet tooth (-> Sweet Connections -> Hare Green)
    Q(2990, 'sugar', 'Sugarbabe', lvl=2, chain='lawford_sugar', pre=[8288], next=8289,
      flags=HEARTS(3, "Bring 3 Lawford hearts to Natalie 'Sugar' Coleman.", "Bring Natalie 'Sugar' Coleman 3 Lawford-Herzen.")),
    Q(8289, 'sugar', 'Hipsters', turn='lauren', lvl=2, chain='lawford_sugar', next=8290),
    Q(8290, 'lauren', 'Hipsters Return', turn='sugar', lvl=2, chain='lawford_sugar', next=10480,
      accept=[IT(5284, 3)], flags=[F(None, "Bring the designer glasses to Sugar.", "Bring Sugar die Designerbrille.", [DL(5284, 'sugar')])]),
    Q(10480, 'sugar', 'Cherry Pie', lvl=3, chain='lawford_sugar',
      flags=[F(None, "Find Happy's take-out order in the Just Desert Diner.", "Finde Happys Bestellung zum Mitnehmen im Just Desert Diner.", [
          EN('DINER', "Enter the Just Desert Diner.", "Betritt das Just Desert Diner."),
          VX('DINER', -5.0, 15.5, "Search the kitchen for Happy's order.", "Durchsuche die Küche nach Happys Bestellung.", r=4)])],
      rewards=[IT(17842, 3)]),
    # Maria & Esmeralda Lopez vs. Antonio
    Q(8298, 'maria', "A Lover's Scorn", lvl=2, chain='lawford_lopez', pre=[1700], next=8301,
      flags=[F(24017, None, None, [T('antonio', "Talk to Antonio Bandolero in front of Hopper's Bar.", "Sprich mit Antonio Bandolero vor Hopper's Bar.")])]),
    Q(8301, 'maria', 'The Earring', lvl=2, chain='lawford_lopez', next=9995,
      flags=[F(None, "Find Daisy's earring at Desert Drive 241 without being spotted.", "Finde Daisys Ohrring in der Desert Drive 241, ohne gesehen zu werden.", [
          V('L', 'Desert Drive 241', "Get to Desert Drive 241.", "Geh zur Desert Drive 241.", out=4),
          MG('lockcracker', 1, "Open the bedroom (win a Lockcracker game).", "Öffne das Schlafzimmer (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(1777, 2)]),
    Q(9995, 'maria', "A Lover's Heart", turn='esmeralda', lvl=3, chain='lawford_lopez', next=8307,
      flags=HEARTS(5, "Bring 5 Lawford hearts to Esmeralda Lopez.", "Bring Esmeralda Lopez 5 Lawford-Herzen.")),
    Q(8307, 'esmeralda', 'The Speaking Clock', lvl=3, chain='lawford_lopez',
      accept=[IT(17352, 2), IT(17353, 2), IT(17354, 2)],
      flags=[F(21401, None, None, [V('L', 'Desert Gardens Apartment No. 7', "Lipstick on the shirt: get into Apartment No. 7.", "Lippenstift aufs Hemd: komm in Apartment Nr. 7.", out=4, r=10)]),
             F(21402, None, None, [MG('lockcracker', 1, "Get into the living room (win a Lockcracker game).", "Komm ins Wohnzimmer (gewinne ein Lockcracker-Spiel).")]),
             F(21403, None, None, [MG('lockcracker', 2, "Get into the bedroom (win a second Lockcracker game).", "Komm ins Schlafzimmer (gewinne ein zweites Lockcracker-Spiel).")]),
             F(11295, None, None, [MG('interfacehacker', 1, "Unlock the phone and dial New Zealand (win an Interfacehacker game).", "Entsperre das Telefon und wähle Neuseeland (gewinne ein Interfacehacker-Spiel).")])]),
    # The 'Red Menace' crew
    Q(8312, 'shotgun', 'Bowling Takings', lvl=3, chain='lawford_reds', pre=[13608], next=8315,
      flags=[F(None, "Snatch the cash box from the 'Big Strike' front office.", "Schnapp dir die Geldkassette aus dem Büro der 'Big Strike'-Bahn.", [
          V('L', "'Big Strike' Bowling Alley", "Get into the 'Big Strike' Bowling Alley.", "Komm in die 'Big Strike'-Bowlingbahn.", out=4, lat=-4),
          MG('lockcracker', 1, "Open the front office (win a Lockcracker game).", "Öffne das Büro (gewinne ein Lockcracker-Spiel)."),
          MG('codecracker', 1, "Open the cash box (win a Codecracker game).", "Öffne die Geldkassette (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(8552, 2)]),
    Q(8315, 'cashg', 'Casino Takings', lvl=4, chain='lawford_reds', next=8324,
      flags=[F(None, "Empty all 3 cash boxes in the Coconuts Casino vault.", "Leere alle 3 Geldkassetten im Tresor des Coconuts Casino.", [
          EN('CASINO', "Enter the Coconuts Casino.", "Betritt das Coconuts Casino."),
          VX('CASINO', -21.0, 8.0, "Get into the cashier's cage without being seen.", "Komm ungesehen in den Kassenkäfig.", r=4),
          MG('codecracker', 1, "Cash box 1 (win a Codecracker game).", "Geldkassette 1 (gewinne ein Codecracker-Spiel)."),
          MG('codecracker', 2, "Cash box 2 (win a second Codecracker game).", "Geldkassette 2 (gewinne ein zweites Codecracker-Spiel)."),
          MG('codecracker', 3, "Cash box 3 (win a third Codecracker game).", "Geldkassette 3 (gewinne ein drittes Codecracker-Spiel).")])],
      rewards=[IT(8844, 3)]),
    Q(8324, 'castro', 'Blockbuster Takings', lvl=4, chain='lawford_reds', next=8317,
      flags=[F(None, "Nab both cash boxes from the 'Stars' Movie Multiplex office.", "Schnapp dir beide Geldkassetten aus dem Büro des 'Stars'-Multiplex.", [
          V('L', "'Stars' Movie Multiplex", "Break into the multiplex.", "Brich ins Multiplex ein.", out=4),
          MG('securityhacker', 1, "Divert the guards (win a Securityhacker game).", "Lenk die Wachen ab (gewinne ein Securityhacker-Spiel)."),
          MG('codecracker', 1, "Open the cash boxes (win a Codecracker game).", "Öffne die Geldkassetten (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(8866, 3)]),
    Q(8317, 'mariachi', 'Deliver Us From Bandidos', lvl=4, chain='lawford_reds',
      flags=[F(None, "Nab the Three Bandidos' stash from Room 1 of the Moviewalk Hotel.", "Hol das Versteck der Drei Bandidos aus Zimmer 1 des Moviewalk Hotels.", [
          EN('MOVIEWALK', "Enter the Moviewalk Hotel.", "Betritt das Moviewalk Hotel."),
          T('trainer_lf', "Borrow a hotel uniform at the reception.", "Leih dir am Empfang eine Hoteluniform."),
          VX('MOVIEWALK', 6.9, 18.5, "Get into Room 1.", "Komm in Zimmer 1.", r=5),
          MG('codecracker', 1, "Crack the room safe (win a Codecracker game).", "Knacke den Zimmersafe (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(6019, 3)]),
    # Strip hustlers
    Q(8314, 'cheats', 'Rigged Dice', lvl=5, chain='lawford_strip_jobs', pre=[8313],
      accept=[IT(8846, 2)],
      flags=[F(17796, None, None, [EN('CASINO', "Enter the Coconuts Casino and reach the VIP area (first table).", "Betritt das Coconuts Casino und geh in den VIP-Bereich (erster Tisch).")]),
             F(17797, None, None, [VX('CASINO', -21.0, 18.0, "Plant the dice at the second VIP table.", "Platziere die Würfel am zweiten VIP-Tisch.", r=4)]),
             F(17798, None, None, [VX('CASINO', -21.0, 23.0, "Plant the dice at the far VIP table.", "Platziere die Würfel am hintersten VIP-Tisch.", r=4)])]),
    Q(8316, 'lex', 'Fake Chips', lvl=3, chain='lawford_lex', pre=[8297], next=14778,
      flags=[F(None, "Find the fake chips cache in Room 4 of the Strip Hotel.", "Finde das Versteck mit den falschen Chips in Zimmer 4 des Strip Hotels.", [
          V('L', 'Strip Hotel', "Tell the Strip Hotel receptionist his car is being towed.", "Erzähl dem Empfang des Strip Hotels, sein Auto werde abgeschleppt.", out=4),
          MG('lockcracker', 1, "Get into Room 4 (win a Lockcracker game).", "Komm in Zimmer 4 (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(6018, 2)]),
    Q(14778, 'lex', 'Full Deck', lvl=4, chain='lawford_lex',
      flags=[F(None, "Find all 7 'Lex' card decks on the Strip.", "Finde alle 7 'Lex'-Kartenspiele am Strip.",
               [V('L', d, "Card deck %d: %s." % (i + 1, w), "Kartenspiel %d: %s." % (i + 1, g), out=6, lat=l, r=10)
                for i, (d, l, w, g) in enumerate([
                    ('Strip Hotel', 10, "by the Strip Hotel", "beim Strip Hotel"),
                    ('Paradise Bar', 6, "outside the Paradise Bar", "vor der Paradise Bar"),
                    ('Guitar Rockstar Music Store', -8, "by the Guitar Rockstar store", "beim Guitar-Rockstar-Laden"),
                    ("'Big Strike' Bowling Alley", 10, "at the 'Big Strike' entrance", "am Eingang der 'Big Strike'-Bahn"),
                    ("Ingot's Casino Penthouse", -10, "by Ingot's Casino", "beim Ingot's Casino"),
                    ('Moviewalk Hotel', 14, "at the Moviewalk Hotel", "am Moviewalk Hotel"),
                    ('Moviewalk Bar', -6, "outside the Moviewalk Bar", "vor der Moviewalk Bar")])], ordered=False)]),
    Q(8291, 'stinger', 'Easy Money', lvl=2, chain='lawford_strip_jobs', pre=[8288],
      flags=[F(None, "Hit the Staroil Gas Station for its cash box.", "Überfall die Staroil-Tankstelle und hol ihre Geldkassette.", [
          V('L', 'Staroil Gas Station', "Get into the gas station.", "Komm in die Tankstelle.", out=4),
          MG('codecracker', 1, "Open the 'obese' cash box (win a Codecracker game).", "Öffne die 'fette' Geldkassette (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(1769, 2)]),
    Q(8292, 'magpie', 'The Stick-Up Crew', lvl=3, chain='lawford_strip_jobs', pre=[8288],
      accept=[IT(1770, 2)],
      flags=[F(None, "Get past the Cashville Motel reception.", "Komm am Empfang des Cashville Motels vorbei.", [
                 EN('MOTEL', "Enter the Cashville Motel.", "Betritt das Cashville Motel."),
                 T('victoria', "Distract Victoria Buckingham at the reception.", "Lenk Victoria Buckingham am Empfang ab.")]),
             F(11298, None, None, [VX('MOTEL', 7.9, 33.0, "Install the camera in the bathroom of Room 102.", "Installiere die Kamera im Bad von Zimmer 102.", r=5)])]),
    Q(8328, 'janecharity', 'Red In The Face', lvl=4, chain='lawford_strip_jobs', pre=[14777],
      flags=[F(21887, None, None, [V('L', "'Empire Of The Sun' Tanning Salon", "Find a way into the 'Empire Of The Sun'.", "Finde einen Weg ins 'Empire Of The Sun'.", out=4)])] +
            [F(21888 + i, None, None, [MG('electricity', i + 1, "Overload tanning bed %d (Electricity win #%d)." % (i + 2, i + 1), "Überlaste Sonnenbank %d (Electricity-Sieg Nr. %d)." % (i + 2, i + 1))]) for i in range(5)]),
    Q(14781, 'rex', "Dusty's Demo", lvl=4, chain='lawford_strip_jobs', pre=[14777],
      flags=[F(None, "Steal Dusty's demo tapes from the concierge's safe atop Ingot's Casino.", "Stiehl Dustys Demobänder aus dem Safe des Concierge oben im Ingot's Casino.", [
          V('L', "Ingot's Casino Penthouse", "Get to the top of Ingot's Casino.", "Geh hinauf ins Ingot's Casino.", out=4),
          MG('electricity', 1, "Cut the power to divert the concierge (win an Electricity game).", "Kapp den Strom, um den Concierge abzulenken (gewinne ein Electricity-Spiel)."),
          MG('codecracker', 1, "Crack the concierge's safe (win a Codecracker game).", "Knacke den Safe des Concierge (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(12083, 3)]),
    Q(14782, 'dino', 'Open Season', lvl=5, chain='lawford_strip_jobs', pre=[8313], social=2,
      accept=[IT(8845, 3)],
      flags=[F(15293, None, None, [V('L', 'Zeus Casino', "Slip into the Zeus Casino slot hall.", "Schleich dich in die Automatenhalle des Zeus Casino.", out=3)]),
             F(15294, None, None, [MG('electricity', 1, "Fit an EMP to a north slot bank (Electricity win #1).", "Bau einen EMP in eine nördliche Automatenreihe ein (Electricity-Sieg Nr. 1).")]),
             F(15297, None, None, [MG('electricity', 2, "Fit an EMP to a south-east slot bank (Electricity win #2).", "Bau einen EMP in eine südöstliche Automatenreihe ein (Electricity-Sieg Nr. 2).")]),
             F(15296, None, None, [MG('electricity', 3, "Fit the last EMP (Electricity win #3).", "Bau den letzten EMP ein (Electricity-Sieg Nr. 3).")])]),
    Q(14783, 'napstar', 'Golden Oldies', lvl=4, chain='lawford_strip_jobs', pre=[8327],
      flags=[F(None, "Find the Recording Session Tape in the Guitar Rockstar Music Store.", "Finde das Aufnahmeband im Guitar Rockstar Music Store.", [
          V('L', 'Guitar Rockstar Music Store', "Break into the Guitar Rockstar Music Store.", "Brich in den Guitar Rockstar Music Store ein.", out=4),
          MG('securityhacker', 1, "Divert the guards (win a Securityhacker game).", "Lenk die Wachen ab (gewinne ein Securityhacker-Spiel)."),
          MG('codecracker', 1, "Crack the backroom safe (win a Codecracker game).", "Knacke den Safe im Hinterzimmer (gewinne ein Codecracker-Spiel).")])],
      rewards=[IT(14710, 3)]),
    Q(8283, 'britney', "Britney's Heartache", lvl=2, chain='lawford_hearts', pre=[1700],
      flags=HEARTS(1, "Bring 1 Lawford heart to Britney Smears.", "Bring Britney Smears 1 Lawford-Herz.")),
    Q(30324, 'southpaw', 'Defending The Turf', lvl=5, chain='lawford_hearts', pre=[14775], daily=True,
      flags=HEARTS(5, "Bring 5 Lawford hearts to Porter 'Southpaw' Andrews.", "Bring Porter 'Southpaw' Andrews 5 Lawford-Herzen.")),
    Q(30547, 'drscott', 'A Lover Of Science', lvl=7, chain='lawford_hearts', pre=[16267], repeat=True, hub='hub_curam_lawford_ij',
      flags=HEARTS(12, "Bring 12 hearts of any kind to Dr. Scott.", "Bring Dr. Scott 12 Herzen beliebiger Art.")),
    Q(30326, 'nellie', 'Heart Of Gold', lvl=6, chain='lawford_hearts', pre=[2040000], repeat=True, hub='hub_curam_lawford_ij',
      flags=HEARTS(10, "Bring 10 Lawford hearts to Nellie Young.", "Bring Nellie Young 10 Lawford-Herzen.")),
    # Sprawl characters
    Q(21349, 'cowgirl', 'Comb The Desert', lvl=1, chain='lawford_sprawl_jobs', pre=[1697],
      flags=[F(None, "Search the desert mounds for Cowgirl's memento.", "Durchsuche die Wüstenhügel nach Cowgirls Andenken.", [
          VX('L', 0, 0, "Dig through the first mound.", "Grab den ersten Hügel um.", r=8),
          VX('L', 0, 0, "Dig through the second mound.", "Grab den zweiten Hügel um.", r=8),
          VX('L', 0, 0, "Dig through the third mound.", "Grab den dritten Hügel um.", r=8)], ordered=False)],
      mounds=True, rewards=[IT(21414, 2)]),
    Q(21352, 'ike', 'Repair The Bike', lvl=1, chain='lawford_sprawl_jobs', pre=[1697],
      flags=[F(21853, None, None, [MG('electricity', 1, "Fix the chopper's wiring (win an Electricity game).", "Repariere die Verkabelung des Choppers (gewinne ein Electricity-Spiel).")])]),
    Q(22781, 'walter', "The Ol'Labouski", turn='walter', lvl=2, chain='lawford_sprawl_jobs', pre=[1700],
      flags=[F(26363, None, None, [T('labouski', "Find The Ol'Labouski out by the old Bowling Alley.", "Finde den Ol'Labouski draußen bei der alten Bowlingbahn.")])]),
    Q(55010, 'cathy', 'Poke a Toy!', lvl=5, chain='lawford_sprawl_jobs', pre=[8306],
      flags=[F(None, "Collect 3 Antique Lawford Silver Coins.", "Sammle 3 antike Lawford-Silbermünzen.", [
          EN('MOTEL', "Find the coin in the Cashville Motel.", "Finde die Münze im Cashville Motel."),
          EN('DINER', "Find the coin in the Just Desert Diner.", "Finde die Münze im Just Desert Diner."),
          V('L', 'Staroil Gas Station', "Find the coin at the Staroil Gas Station.", "Finde die Münze an der Staroil-Tankstelle.", out=4, r=10)], ordered=False)],
      rewards=[IT(55013, 3)]),
    # Strip characters
    Q(21350, 'belle', "Belle's Angels", lvl=4, chain='lawford_strip_jobs', pre=[8310],
      flags=[F(fid, None, None, [T(npc, "Find %s." % nm, "Finde %s." % nm), MG(None, i + 1, "Win %s over in a duel (win %d minigame(s))." % (nm, i + 1), "Überzeuge %s im Duell (gewinne %d Minispiel(e))." % (nm, i + 1))])
             for i, (fid, npc, nm) in enumerate([(21854, 'queenie', 'Queenie'), (21855, 'sweets', 'Sweets'), (21856, 'doll', 'Doll')])]),
    Q(21351, 'kingfisk', 'All Your City Are Belong To Us', lvl=4, chain='lawford_strip_jobs', pre=[8310],
      flags=[F(None, "Fetch the four lost snapshots of 'King' Fisk.", "Hol die vier verlorenen Schnappschüsse von 'King' Fisk.",
               [V('L', d, "Snapshot %d: %s." % (i + 1, w), "Schnappschuss %d: %s." % (i + 1, g), out=6, lat=l, r=10)
                for i, (d, l, w, g) in enumerate([
                    ('Paradise Bar', -12, "by the Paradise Bar", "bei der Paradise Bar"),
                    ('Club 7 Penthouse', -8, "outside Club 7", "vor dem Club 7"),
                    ("'The Strip' Bar", 12, "by 'The Strip' Bar", "bei 'The Strip' Bar"),
                    ('Coconuts Casino', 16, "near the Coconuts Casino", "beim Coconuts Casino")])], ordered=False)],
      rewards=[IT(21563, 2)]),
    Q(22780, 'bard', 'The Martini Run', lvl=4, chain='lawford_strip_jobs', pre=[8310], daily=True,
      flags=[F(None, "Buy 3 different martinis from 3 bars on the Strip.", "Kauf 3 verschiedene Martinis in 3 Bars am Strip.", [
          V('L', "'The Strip' Bar", "Martini 1: 'The Strip' Bar.", "Martini 1: 'The Strip' Bar.", out=4),
          V('L', 'Paradise Bar', "Martini 2: Paradise Bar.", "Martini 2: Paradise Bar.", out=4),
          V('L', 'Moviewalk Bar', "Martini 3: Moviewalk Bar.", "Martini 3: Moviewalk Bar.", out=4)], ordered=False)]),
    # Wave's 13 (the big job on the Strip)
    Q(21353, 'johnny', 'Have You Learned Your Lessons?', lvl=5, chain='lawford_wave', pre=[14777], next=22784,
      flags=[F(fid, None, None, [V('L', d, "Disable the security system %s." % w, "Schalte das Sicherheitssystem %s aus." % g, out=3, lat=l, r=8)])
             for fid, d, l, w, g in [(21867, 'Strip Hotel', -4, "at the Strip Hotel", "am Strip Hotel"),
                                     (21869, 'Paradise Bar', 4, "at the Paradise Bar", "an der Paradise Bar"),
                                     (21870, 'Music Palace', 0, "at the Music Palace", "am Music Palace"),
                                     (21871, 'Moviewalk Hotel', -4, "at the Moviewalk Hotel", "am Moviewalk Hotel"),
                                     (21872, "'Stars' Movie Multiplex", 0, "at the multiplex", "am Multiplex")]]),
    Q(22784, 'wave', "Wave's 13 - Part I", lvl=5, chain='lawford_wave', next=22783,
      accept=[IT(26993, 2)],
      flags=[F(None, "Find out the armoured van driver's favourite drink.", "Finde das Lieblingsgetränk des Geldtransporter-Fahrers heraus.", [T('vandriver')]),
             F(26998, None, None, [DL(26993, 'vandriver', eng="Give him the drugged drink.", ger="Gib ihm den präparierten Drink.")]),
             F(None, "Pickpocket his driver's license.", "Zieh ihm den Führerschein aus der Tasche.", [MG(None, 1, "Lift the license (win any minigame).", "Klau den Führerschein (gewinne ein beliebiges Minispiel).")])],
      rewards=[IT(26356, 2)]),
    Q(22783, 'wave', "Wave's 13 - Part II", lvl=5, chain='lawford_wave', next=22782,
      flags=[F(None, "Unlock the litterbin near the movie statue.", "Öffne den Mülleimer bei der Filmstatue.", [
          V('L', "'Stars' Movie Multiplex", "Find the litterbin by the movie statue.", "Finde den Mülleimer bei der Filmstatue.", out=10, lat=-12, r=10),
          MG('lockcracker', 1, "Unlock the litterbin (win a Lockcracker game).", "Öffne den Mülleimer (gewinne ein Lockcracker-Spiel).")])],
      rewards=[IT(26352, 2)]),
    Q(22782, 'wave', "Wave's 13 - Part III", lvl=5, chain='lawford_wave', next=22785,
      accept=[IT(26396, 3)],
      flags=[F(fid, None, None, [V('L', d, None, None, out=3, lat=l, r=8)]) for fid, d, l in [
          (26364, 'Zeus Casino', -6), (26365, 'Coconuts Casino', -6), (26366, "Ingot's Casino Penthouse", 4),
          (26367, 'Club 7 Penthouse', 4), (26368, 'Moviewalk Hotel', 4)]]),
    Q(22785, 'wave', "Wave's 13 - Part IV", lvl=5, chain='lawford_wave', next=22786,
      flags=[F(27015, None, None, [T('wavedriver', "Find Wave's driver.", "Finde Waves Fahrer."),
                                   MG('lockcracker', 1, "Get the keys out of the locked van (win a Lockcracker game).", "Hol die Schlüssel aus dem verschlossenen Transporter (gewinne ein Lockcracker-Spiel).")])]),
    Q(22786, 'wave', "Wave's 13 - Part V", turn='plazaman', lvl=5, chain='lawford_wave',
      accept=[IT(26357, 3)], flags=[F(None, "Bring Wave's EMP device to the Plaza Man.", "Bring Waves EMP-Gerät zum Plaza Man.", [DL(26357, 'plazaman')])]),
])
