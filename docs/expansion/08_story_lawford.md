# 7Million Expansion — 08 · The Lawford storyline

Owner: Lawford story agent. Content files (format: [07_quests.md](07_quests.md)):

| file | chapter(s) | quests |
| --- | --- | --- |
| `data/expansion/quests/lawford_sprawl.json` | 1-2 | 25 |
| `data/expansion/quests/lawford_strip.json` | 3-5 | 26 |
| `data/expansion/quests/lawford_hare_green.json` | 6-7 | 13 |
| `data/expansion/quests/lawford_westside.json` | 8 | 13 |
| `data/expansion/quests/lawford_casino_royale.json` | 9 | 17 |
| `data/expansion/quests/lawford_side.json` | side | 38 |

Quest NPCs: `data/expansion/npcs/quests_lawford_{sprawl_strip,apartment2,hare_green,westside,casino_royale}.json`
(81 new NPCs, oids 62200001+, canonical `eng_name.csv` names/stable ids, gender-matched clothes from `clothes.ini`;
positions solved against the citymap class raster: sidewalk / plaza / parking first, grass / sand only for
desert & park NPCs, never inside building footprints, ≥5 units from doors, gates and other NPCs; interior
NPC (Hooker Harris) placed in the Desert Gardens Apt. 2 bedroom).
New text rows: flag rows `<quest sid>.413xx[.bit]` + canonical step rows that were missing (eng+ger),
new quests 41310 / 41320 / 41330 (eng+ger). Flag ids 41300–41309 are reused per quest (the key includes the quest sid).

Quest ids 2120001–2120132 (Lawford range). Validation: `python3 -m server.quests validate` → 0 errors / 0 warnings.

## Storyline overview

**Chapter 1 — Welcome to the Sprawl** (Lawford hub, skill 1–2). A new Lawford avatar spawns on the Strip plaza
with *Welcome To Paradise City* auto-accepted: Lilly Felon sends the newcomer down to the trailer flats, where the
paparazzo Barton Pink teaches planning (*A Solid Plan*), gets his camera back and sends you back to Lilly. Lilly
introduces the mysterious Mr. & Ms. Smith by the limo: the stranger in Trailer No. 7 is the fallen bowling pro
'Hooker' Harris, and the Smiths' anonymous employer wants his lucky bowling shoes back.
Side: Barton's photo business (Pics, Stalkerazzi), Gerli Friday (Moviewalk Hotel — real interior).

**Chapter 2 — Fingers, Gilda & Shuffles** (skill 2–3). The Smiths outsource you to Joey 'Fingers' Arakas (bugging the
Sun Fun Salon), Gilda Vamp (the lawyer's briefcase in the **Cashville Motel**, distracting Victoria Buckingham),
and Eightball's look-out Elliot 'Shuffles' Silva (Desert Drive 250 safe, Dusty Springfield's **Just Desert Diner**
job, the stakeout trailer). Side: Lucy Woo spies on the Smiths for 'Gentleman' George.

**Chapter 3 — Finding Hooker Harris** (skill 3–4). Frank 'Craps' Castle runs Eightball's anti match-fixing crew:
bug Santana's booth in the diner, find Junior McClusky's lost charge, search the **Junk Shop**, Einstein DeChapelle's
gadget/contraption side-plot, and free Hooker from **Desert Gardens Apartment No. 2**.

**Chapter 4 — The Strip** (skill 4). Mia 'Elvis' Vega → Eddie Moran (lucky underpants, lucky suit in the **Club 7
Penthouse**) → Will 'Eightball' Jackson (pink diamonds) → Southpaw Andrews → Cyndy Hugs & Mick Haggard at the Music Palace.

**Chapter 5 — Saul Barnum's avenger** (skill 5). Revenge on Greenback: the croupiers' flat, the Rolling Bones gig,
the Zeus Casino awards, Greenback's penthouse — then *A Duel With Eightball*, whose follow-up is the existing
**Palmview arc** 2040001 → 2040002 → 2040000 (Victoria → Tyler Urban → Danny Boy → Sister Diolaim → Trainspotting),
folded in unchanged via `next_quest_id`.

**Chapter 6 — the Grand Tournament.** The tournament itself is the shared chain (`shared_tournament.json`,
2100002 *Enter The Tournament - Lawford Challenger!* given by Black Betty in Chrissy's HQ). After Trainspotting,
Tyler Urban's new pointer quest *Tyler's Ticket* (41330) sends the player to Black Betty.

**Chapter 7 — Hare Green & Palm View** (skill 6–9). (a) Danny Boy's track war against the Cúram dog trainers:
Dr. 'Pills' Donovan, the masking agent, Bill Jobs and the 'Cool Chemicals' R&D break-ins (Dope & Glory, Project
HEROD), testing the Cúram dog meat. (b) Sugar Coleman's frame-up of the Gardners (new pointer *Sweet Connections*
41310 from the Strip-side Sugar chain): GPS transmitters at the dog stadium, the Gardners' lovenest, framing them
with the Stimato chalice (Saint Peter's Chapel, Eastside) and the Cúram whiskey (Smokey's Distillery), and
destroying their alibi in the Snake Pit (Central).

**Chapter 8 — Movieville** (Westside, skill 8–9). Danny's *Costume Ball* leads to Angel Gardner and Jonny Phoenix
(Studio A, the Dream Triplets escort), then the new pointer *Angel's Tip-Off* (41320) to the private eye
Bud 'Confidential' Ellroy and the Casino Royale schedule. Side: paparazzi daily, studio tour, lost script, Guy Foley,
heart collectors.

**Chapter 9 — Chrissy Lawford vs. the Corporation** (Casino Royale, skill 10–12). 'Gentleman' George at Chrissy's HQ,
the Casino Royale security plan, Chrissy (Junk Shop back office), Art Lawford's paintings (Art Museum, reported to
Ms. Smith), GPS bugs on the Corporation cars, the Rat Pack, *Chrissy's Revenge* (the vault raid, loot dropped with
Chrissy's Henchwoman in the Coconuts Casino) and the finale *Chrissy's Envoy* to Ian 'The' McKensie.
Side: Tamara Crown's surveillance chain → George's envoy to Enrica Baritone → David Stone's challenges;
Sammy 'Ninja' dailies.

## Quest list

Legend: steps are the quest-log rows (flag step texts); **G** giver, **T** turn-in; `→` next_quest_id (auto-accepted),
*pre* = prerequisites; text: C = canonical quest text, N = new text; objectives: CF = canonical flag ids reused,
R = reconstructed objectives.


### lawford_sprawl

| id | sid | quest | G → T | lvl | steps | next / pre | text / obj. | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2120001 | 18427 | Welcome To Paradise City | Lilly Felon → Barton Pink | 1 | Walk down to the trailer flats in the Sprawl.; Speak with Barton Pink. | → 2120002 | C / R |  |
| 2120002 | 21347 | A Solid Plan | Barton Pink | 1 | Go to Queen's Bar and buy the Special Blueprint from Mr. Fixit. | → 2120003 | C / R |  |
| 2120003 | 1697 | Rescue The Camera | Barton Pink | 1 | Sneak up to the door of Trailer No. 3.; Pick the trailer lock (win a Lockcracker game). | → 2120004 | C / R |  |
| 2120004 | 55104 | Hey Lilly | Barton Pink → Lilly Felon | 1 | (talk to the turn-in NPC) | → 2120005 | C / - |  |
| 2120005 | 1695 | The Trailer Flats | Lilly Felon → Mr. Smith | 1 | (talk to the turn-in NPC) | → 2120006 | C / - |  |
| 2120006 | 1698 | Mystery Man | Mr. Smith | 1 | Get to the door of Trailer No. 7.; Pick the lock of Trailer No. 7 (win a Lockcracker game). | → 2120007 | C / R |  |
| 2120007 | 1699 | Meeting Ms. Smith | Mr. Smith → Ms. Smith | 1 | (talk to the turn-in NPC) | → 2120008 | C / - |  |
| 2120008 | 1700 | The Bowling Shoes | Ms. Smith | 2 | Case the Bowling Alley.; Crack the manager's safe (win a Codecracker game). | → 2120014 | C / R |  |
| 2120009 | 2005 | Urgent Delivery | Barton Pink → Dave 'Pics' Koslowski | 1 | Give the Special Camera Film to Dave 'Pics' Koslowski. | → 2120010 pre 2120003 | C / R |  |
| 2120010 | 8282 | Pale As A Ghost | Dave 'Pics' Koslowski | 1 | Slip round to the back of the Sun Fun Salon.; Open the laundry room (win a Lockcracker game). | → 2120011 | C / R |  |
| 2120011 | 21348 | Stalkerazzi | Barton Pink | 2 | ;  |  | C / CF |  |
| 2120012 | 8319 | Barton Pink's Photos | Gerlinde 'Gerli' Friday | 2 | Enter the Moviewalk Hotel.; Get into Room 3.; Crack the room safe (win a Codecracker game). | → 2120013 pre 2120008 | C / R |  |
| 2120013 | 14780 | Itchy Wig | Gerlinde 'Gerli' Friday | 2 | Raid the Sun Fun Salon supply shelf for itching powder.; ;  |  | C / CF |  |
| 2120014 | 13603 | Joey Fingers | Ms. Smith → Joey 'Fingers' Arakas | 2 | (talk to the turn-in NPC) | → 2120015 | C / - |  |
| 2120015 | 8284 | Bug Tanning | Joey 'Fingers' Arakas | 2 | ;  | → 2120016 | C / CF |  |
| 2120016 | 8286 | Gilda Vamp | Joey 'Fingers' Arakas → Gilda Vamp | 2 | (talk to the turn-in NPC) | → 2120017 | C / - |  |
| 2120017 | 8288 | The Lawyer | Gilda Vamp | 2 | Enter the Cashville Motel.; Distract the receptionist, Victoria Buckingham.; Slip into Room 101.; Crack the lawyer's safe (win a Codecracker game). | → 2120018 | C / R |  |
| 2120018 | 13604 | Shuffling Over | Gilda Vamp → Elliot 'Shuffles' Silva | 2 | (talk to the turn-in NPC) | → 2120019 | C / - | giver assumed (Gilda Vamp) |
| 2120019 | 8296 | One Shady Bowler | Elliot 'Shuffles' Silva | 2 | Get to Desert Drive 250.; Crack the hidden safe (win a Codecracker game). | → 2120020 | C / R |  |
| 2120020 | 13605 | Dusty Devotee | Elliot 'Shuffles' Silva → Danielle 'Dusty' Springfield | 2 | (talk to the turn-in NPC) | → 2120021 | C / - |  |
| 2120021 | 8294 | Cleaning Service | Danielle 'Dusty' Springfield | 2 | Enter the Just Desert Diner.; Empty the register behind the counter.; Reach the manager's safe in the store room.; Crack the manager's safe (win a Codecracker game). | → 2120022 | C / R |  |
| 2120022 | 13606 | Shuffling Back | Danielle 'Dusty' Springfield → Elliot 'Shuffles' Silva | 2 | (talk to the turn-in NPC) | → 2120023 | C / - |  |
| 2120023 | 13608 | A Quick Shuffle | Elliot 'Shuffles' Silva | 3 | Sneak up to the stakeout trailer.; Pick the trailer lock (win a Lockcracker game). | → 2120026 | C / R |  |
| 2120024 | 8318 | Watching The Detective | Lucy Woo | 3 | Divert the receptionist at the Strip Hotel.; ; ;  | → 2120025 pre 2120017 | C / CF |  |
| 2120025 | 13620 | Bootlegs | Lucy Woo | 3 | ;  |  | C / CF |  |

### lawford_strip

| id | sid | quest | G → T | lvl | steps | next / pre | text / obj. | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2120026 | 8297 | Frank 'Craps' Castle | Elliot 'Shuffles' Silva → Frank 'Craps' Castle | 3 | (talk to the turn-in NPC) | → 2120027 | C / - |  |
| 2120027 | 8300 | Two Shady Bowlers | Frank 'Craps' Castle | 3 | Enter the Just Desert Diner.; Check the reservations PC (win an Interfacehacker game).;  | → 2120028 | C / CF |  |
| 2120028 | 13607 | Babysitting 'Junior' | Frank 'Craps' Castle → Peter 'Junior' McClusky | 3 | (talk to the turn-in NPC) | → 2120029 | C / - |  |
| 2120029 | 8302 | Where Is Hooker Harris? | Peter 'Junior' McClusky | 3 | Enter the Junk Shop.; Search the luggage by the door (clue 1).; Search the strongbox by the window (clue 2).; Search the shelves at the back (clue 3). | → 2120030 | C / R |  |
| 2120030 | 13609 | Finding Hooker Harris | Peter 'Junior' McClusky → Emily 'Einstein' DeChapelle | 3 | Give the McClusky's Clues to Emily 'Einstein' DeChapelle. | → 2120031 | C / R |  |
| 2120031 | 8303 | The Gadget | Emily 'Einstein' DeChapelle | 3 | Get to the stakeout trailer.; Open the trailer (win a Lockcracker game). | → 2120032 | C / R |  |
| 2120032 | 8309 | The Contraption | Emily 'Einstein' DeChapelle | 3 | Find the gas station's hidden backroom.; Open the PC and pull the motherboard (win an Interfacehacker game). | → 2120033 | C / R |  |
| 2120033 | 13610 | Getting The Hook | Emily 'Einstein' DeChapelle → Frank 'Craps' Castle | 3 | Give the Einsteins Printout to Frank 'Craps' Castle. | → 2120034 | C / R |  |
| 2120034 | 8306 | Rescue Hooker Harris | Frank 'Craps' Castle | 4 | Enter Desert Gardens Apartment No. 2.; Pick the bedroom lock (win a Lockcracker game).;  | → 2120036 | C / CF |  |
| 2120035 | 14779 | Tenpin Machine | Member 22 | 3 | Break into the 'Big Strike' Bowling Alley.; Crack the back office safe (win a Codecracker game). | pre 2120032 | C / R |  |
| 2120036 | 8310 | The Strip | Frank 'Craps' Castle → Mia 'Elvis' Vega | 4 | (talk to the turn-in NPC) | → 2120037 | C / - |  |
| 2120037 | 14773 | Helping Eddie | Mia 'Elvis' Vega → Eddie Moran | 4 | (talk to the turn-in NPC) | → 2120038 | C / - |  |
| 2120038 | 14774 | Lucky Underpants | Eddie Moran | 4 | Search the washing lines at Desert Drive 241.; Check the laundry bins behind the Strip Hotel.; Look under the benches outside Hopper's. | → 2120039 | C / R |  |
| 2120039 | 8330 | Lucky Suit | Eddie Moran | 4 | Enter the Club 7 Penthouse.; Cut the power in the power room (win an Electricity game).; Search the office for the trousers and jacket.; Grab the shirt from the bar storage. | → 2120040 | C / R |  |
| 2120040 | 14777 | Eightball | Eddie Moran → Will 'Eightball' Jackson | 4 | (talk to the turn-in NPC) | → 2120041 | C / - |  |
| 2120041 | 14776 | Eightball's Pinkies | Will 'Eightball' Jackson | 4 | Pink diamond 1: the planters outside the Zeus Casino.; Pink diamond 2: the Coconuts Casino forecourt.; Pink diamond 3: by the Ingot's Casino entrance.; Pink diamond 4: the Music Palace steps.; Pink diamond 5: outside the 'Empire Of The Sun'. | → 2120042 | C / R |  |
| 2120042 | 15031 | Moving Up The Strip | Will 'Eightball' Jackson → Porter 'Southpaw' Andrews | 4 | (talk to the turn-in NPC) | → 2120043 | C / - | giver assumed (Eightball) |
| 2120043 | 8326 | The Autograph | Cyndy Hugs → Mick Haggard | 4 | Get past the guards at the Music Palace stage door.; Beat the backstage security (win a Securityhacker game). | → 2120044 | C / R |  |
| 2120044 | 9997 | Mick Haggard's Shirt | Mick Haggard → Cyndy Hugs | 4 | Give the Autographed T-Shirt to Cyndy Hugs. | → 2120045 | C / R |  |
| 2120045 | 8327 | Song In Progress | Cyndy Hugs | 4 | Reach the Music Palace recording suite (north-east side).; Open the tape safe (win a Codecracker game). | → 2120046 | C / R |  |
| 2120046 | 14775 | Saul Barnum | Will 'Eightball' Jackson → Porter 'Southpaw' Andrews | 5 | (talk to the turn-in NPC) | → 2120047 | C / - |  |
| 2120047 | 8311 | Greenback's Croupiers | Porter 'Southpaw' Andrews | 5 | Get to Desert Gardens No. 4.; Rig the appliances as a diversion (win an Electricity game).;  | → 2120048 | C / CF |  |
| 2120048 | 8325 | Greenback's Rolling Bones | Porter 'Southpaw' Andrews | 5 | ; ;  | → 2120049 | C / CF |  |
| 2120049 | 8313 | Greenback's Casino | Will 'Eightball' Jackson | 5 | Break into the Zeus Casino.; Beat the lobby alarm (win a Securityhacker game).; Open the display case (win a Lockcracker game). | → 2120050 | C / R |  |
| 2120050 | 13613 | Greenback's Ruin | Will 'Eightball' Jackson | 5 | Reach the penthouse lift of Ingot's Casino.; ;  | → 2120051 | C / CF |  |
| 2120051 | 33113 | A Duel With Eightball | Will 'Eightball' Jackson | 5 | ;  | → 2040001 | C / CF |  |

### lawford_hare_green

| id | sid | quest | G → T | lvl | steps | next / pre | text / obj. | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2120052 | 41330 | Tyler's Ticket | Tyler Urban → Benedetta 'Black Betty' D'Alimonte | 5 | (talk to the turn-in NPC) | pre 2040000 | N / - | pointer to the shared tournament 2100002 |
| 2120053 | 29210 | The 'Good' Doctor | Daniel 'Danny Boy' Gardner → Dr. 'Pills' Donovan | 6 | Travel to Hare Green & Palm View.; Speak with Dr. 'Pills' Donovan. | → 2120054 pre 2040000 | C / R | unlocked by Trainspotting 2040000 (prerequisite) |
| 2120054 | 29218 | The 'Good' Doctor's Kitbag | Dr. 'Pills' Donovan | 6 | Get round to the boxing club's back door.; Pick the back door lock (win a Lockcracker game). | → 2120055 | C / R |  |
| 2120055 | 15820 | Masking Agent | Dr. 'Pills' Donovan → Daniel 'Danny Boy' Gardner | 6 | Give the Masking Agent to Daniel 'Danny Boy' Gardner. | → 2120056 | C / R |  |
| 2120056 | 29222 | The Steroids Guy | Daniel 'Danny Boy' Gardner → Bill Jobs | 7 | Give the Masking Agent to Bill Jobs. | → 2120057 | C / R |  |
| 2120057 | 16267 | Dope & Glory | Bill Jobs → Daniel 'Danny Boy' Gardner | 7 | Break in through the delivery entrance.; Forge a facility ID card (win an Interfacehacker game).; Walk in through the main entrance with the fake ID.; Open the lab's sample safe (win a Codecracker game). | → 2120058 | C / R |  |
| 2120058 | 8340 | Project HEROD | Bill Jobs | 7 | Break into the R&D facility.; Open the managers' office (win a Lockcracker game).; ; ; ; ; ;  | → 2120059 | C / CF |  |
| 2120059 | 30556 | Testing The Dogmeat | Daniel 'Danny Boy' Gardner | 7 | Run Tests with the first Box of Dogmeat.; Run Tests with the second Box of Dogmeat. | → 2120065 | C / CF |  |
| 2120060 | 41310 | Sweet Connections | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | 6 | (talk to the turn-in NPC) | → 2120061 pre 2120098,2040000 | N / - |  |
| 2120061 | 15774 | GPS Transmitter | Natalie 'Sugar' Coleman | 6 | Show the Health & Safety pass at the stadium reception.; ;  | → 2120062 | C / CF | canon giver is the Cúram Jimmy Pigeon; Lawford version given by Sugar (IJ) |
| 2120062 | 8363 | The Gardner's Lovenest | Natalie 'Sugar' Coleman | 7 | Get to the Gardners' Residence.; Pick the residence lock (win a Lockcracker game).; Open the wardrobe safe: cufflinks and an earring (win a Codecracker game).;  | → 2120063 | C / CF |  |
| 2120063 | 33266 | Framing The Gardners | Natalie 'Sugar' Coleman | 8 | ; ;  | → 2120064 | C / CF | canon turn-in Belle (Eastside) -> Sugar (IJ) |
| 2120064 | 48762 | Nightclub Alibi | Natalie 'Sugar' Coleman | 9 | Get into the Snake Pit and steal the guestbook.; Swap the Gardner snapshots in the fame galleries (win a Securityhacker game).; ; First CCTV footage wiped.; Second CCTV footage wiped. |  | C / CF | canon turn-in Sweets (Central) -> Sugar (IJ) |

### lawford_westside

| id | sid | quest | G → T | lvl | steps | next / pre | text / obj. | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2120065 | 29224 | Costume Ball | Daniel 'Danny Boy' Gardner → Jolina 'Angel' Gardner | 8 | Break into 'Palmview Pictures'.; Crack the manager's desk safe (win a Codecracker game).; Travel to Westside.; Get onto the Studio A lot with the Studio Pass.; Open the wardrobe trailer (win a Lockcracker game). | → 2120066 | C / R |  |
| 2120066 | 33148 | Charming Jonny Phoenix | Jolina 'Angel' Gardner → Jonny Phoenix | 8 | (talk to the turn-in NPC) | → 2120067 | C / - |  |
| 2120067 | 33163 | Jonny Phoenix's Wishes | Jonny Phoenix | 9 | ; ; ; Plant Jonny's Herbal Medicines in first caches.; Plant Jonny's Herbal Medicines in second caches.; Plant Jonny's Herbal Medicines in third caches. | → 2120068 | C / CF |  |
| 2120068 | 41320 | Angel's Tip-Off | Jolina 'Angel' Gardner → Bud 'Confidential' Ellroy | 9 | (talk to the turn-in NPC) | → 2120069 | N / - |  |
| 2120069 | 33157 | Casino Schedule | Bud 'Confidential' Ellroy | 9 | Break into the event manager's condo at the 'Twin Palms' Residence.; Pick the condo lock (win a Lockcracker game).; Photograph the planner without tripping the alarm (win a Securityhacker game). | → 2120078 | C / R |  |
| 2120070 | 33137 | Playing Paparazzi | Hunter 'Jess' Thomson | 9 | ; ; ; ; ; ;  | pre 2120066 daily | C / CF |  |
| 2120071 | 33138 | Trashy Credentials | Hunter 'Jess' Thomson | 9 | Check the litterbins outside the Hotel Grande.; Check the litterbins by Shakey's Bar.; Pry open the locked litterbin (win a Lockcracker game). | pre 2120066 | C / R |  |
| 2120072 | 33141 | The Bugman's Test | Guy Foley | 9 |  | pre 2120066 | C / CF |  |
| 2120073 | 33142 | The Studio Tour | Arnold Reagan Jr | 8 | Spot the first famous Movie Scene.; Spot the second famous Movie Scene.; Spot the third famous Movie Scene.; Spot the fourth famous Movie Scene.; Spot the fifth famous Movie Scene.; Spot the sixth famous Movie Scene.; Spot the seventh famous Movie Scene.; Spot the eighth famous Movie Scene. | pre 2120065 | C / CF |  |
| 2120074 | 33144 | The Lost Script | Wayne 'Fanboy' Beavis | 8 | Script excerpt 1: the Studio A gate.; Script excerpt 2: outside Cupola's Residence.; Script excerpt 3: the Hotel Grande terrace.; Script excerpt 4: the tables outside Shakey's Bar.; Script excerpt 5: by the 'Bel Canto' Wine Bar. | pre 2120065 | C / R |  |
| 2120075 | 33154 | Vote Me! | Arnold Reagan Jr | 9 | Win 12 duels (every won minigame duel earns you a heart). | pre 2120073 repeatable | C / R |  |
| 2120076 | 30548 | Movie Star | Elsie Boerwinkle | 8 | Win 10 duels (every won minigame duel earns you a heart). | pre 2120065 repeatable | C / R |  |
| 2120077 | 30325 | Paradise City's Next Top Model | Jack 'Showtime' Palooka | 8 | Win 5 duels (every won minigame duel earns you a heart). | pre 2120065 daily | C / R |  |

### lawford_casino_royale

| id | sid | quest | G → T | lvl | steps | next / pre | text / obj. | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2120078 | 53123 | Chrissy's Headquarters | Bud 'Confidential' Ellroy → Gentleman' George Martin | 10 | Travel to Casino Royale.; Speak with Gentleman' George Martin. | → 2120079 | C / R | giver assumed (Bud Ellroy) |
| 2120079 | 48708 | The Casino Royale Plan | Gentleman' George Martin | 10 | Slip into Casino Royale Wing 1.; Crack the Wing 1 bar manager's safe (win a Codecracker game).; Slip into Casino Royale Wing 2.; Crack the Wing 2 bar manager's safe (win a second Codecracker game). | → 2120080 | C / R |  |
| 2120080 | 48711 | Chrissy | Gentleman' George Martin → Christine 'Chrissy' | 10 | Enter the Junk Shop.; Speak with Christine 'Chrissy'. | → 2120081 | C / R |  |
| 2120081 | 48712 | Art Lawford's Paintings | Christine 'Chrissy' → Ms. Smith | 11 | Break into the Art Museum's back depot.; Fake a transit order (win an Interfacehacker game).; First painting taken.; Second painting taken.; Third painting taken.; Fourth painting taken.; Fifth painting taken.; Sixth painting taken. | → 2120082 | C / CF |  |
| 2120082 | 48727 | Spying For Chrissy | Christine 'Chrissy' | 11 | First car bugged.; Second car bugged.; Third car bugged.; Fourth car bugged. | → 2120083 | C / CF |  |
| 2120083 | 48757 | The Rat Pack | Bud 'Confidential' Ellroy | 11 | ; ; ; ; ;  | → 2120084 | C / CF | giver assumed (Bud Ellroy - 'my client' = Chrissy) |
| 2120084 | 48728 | Chrissy's Revenge | Christine 'Chrissy' | 12 | Enter through the Casino Royale back entrance.; Shut down the vault lasers (win a Securityhacker game).; Crack the vault door (win a Codecracker game).;  | → 2120085 | C / CF |  |
| 2120085 | 48729 | Chrissy's Envoy | Christine 'Chrissy' → Ian 'The' McKensie | 12 | Travel to Cúram territory (McKensie's Headquarters).; Give Chrissy's message to Ian 'The' McKensie. |  | C / R | turn-in = Cúram's McKensie 62100402 |
| 2120086 | 48763 | Watching The Lawyers | Tamara Crown | 10 | Footage from first camera downloaded.; Footage from second camera downloaded. | → 2120087 pre 2120078 | C / CF |  |
| 2120087 | 48764 | The Firm | Tamara Crown | 11 | Install Spybot Software on the first lawyers' PCs.; Install Spybot Software on the second lawyers' PCs.; Install Spybot Software on the third lawyers' PCs.; Plant bug in the meeting room.; Plant bug in the manager's office.; Plant bug in the first Comms server.; Plant bug in the second Comms server. | → 2120088 | C / CF |  |
| 2120088 | 48765 | Intercept The Comms | Tamara Crown | 11 | Find the Telecom Box outside Dice Enterprises.;  | → 2120089 | C / CF |  |
| 2120089 | 48766 | A Bounty On George's Head | Tamara Crown | 11 | First poster destroyed.; Second poster destroyed.; Third poster destroyed.; Fourth poster destroyed.; Fifth poster destroyed. | → 2120090 | C / CF |  |
| 2120090 | 48709 | Gentleman George's Envoy | Gentleman' George Martin → Enrica Baritone | 11 | Travel to Haven (Baritone's Headquarters).; Give George's dossier to Enrica Baritone. |  | C / R | turn-in = Stimato's Enrica Baritone 62300050 (Haven) |
| 2120091 | 48732 | Stone Challenges All Warriors | David Stone | 11 | ; ; ; ;  | pre 2120090 | C / CF |  |
| 2120092 | 48733 | Stone Challenges All Goodfellas | David Stone | 11 | ; ; ; ;  | pre 2120091 | C / CF |  |
| 2120093 | 53126 | Get The Passwords | Sammy 'Ninja' | 11 | Slip into Wing 1.;  | pre 2120082 daily | C / CF |  |
| 2120094 | 53127 | Slots Of Kings | Sammy 'Ninja' | 11 | Slip into Wing 2.;  | pre 2120082 daily | C / CF |  |

### lawford_side

| id | sid | quest | G → T | lvl | steps | next / pre | text / obj. | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2120095 | 2990 | Sugarbabe | Natalie 'Sugar' Coleman | 2 | Win 3 duels (every won minigame duel earns you a heart). | → 2120096 pre 2120017 | C / R |  |
| 2120096 | 8289 | Hipsters | Natalie 'Sugar' Coleman → Lauren Ralph | 2 | (talk to the turn-in NPC) | → 2120097 | C / - |  |
| 2120097 | 8290 | Hipsters Return | Lauren Ralph → Natalie 'Sugar' Coleman | 2 | Give the Designer Glasses to Natalie 'Sugar' Coleman. | → 2120098 | C / R |  |
| 2120098 | 10480 | Cherry Pie | Natalie 'Sugar' Coleman | 3 | Enter the Just Desert Diner.; Search the kitchen for Happy's order. |  | C / R |  |
| 2120099 | 8298 | A Lover's Scorn | Maria Lopez | 2 |  | → 2120100 pre 2120008 | C / CF |  |
| 2120100 | 8301 | The Earring | Maria Lopez | 2 | Get to Desert Drive 241.; Open the bedroom (win a Lockcracker game). | → 2120101 | C / R |  |
| 2120101 | 9995 | A Lover's Heart | Maria Lopez → Esmeralda Lopez | 3 | Win 5 duels (every won minigame duel earns you a heart). | → 2120102 | C / R |  |
| 2120102 | 8307 | The Speaking Clock | Esmeralda Lopez | 3 | ; ; ;  |  | C / CF |  |
| 2120103 | 8312 | Bowling Takings | Shotgun Chavez | 3 | Get into the 'Big Strike' Bowling Alley.; Open the front office (win a Lockcracker game).; Open the cash box (win a Codecracker game). | → 2120104 pre 2120023 | C / R |  |
| 2120104 | 8315 | Casino Takings | Cash Guevera | 4 | Enter the Coconuts Casino.; Get into the cashier's cage without being seen.; Cash box 1 (win a Codecracker game).; Cash box 2 (win a second Codecracker game).; Cash box 3 (win a third Codecracker game). | → 2120105 | C / R |  |
| 2120105 | 8324 | Blockbuster Takings | Stick-up Castro | 4 | Break into the multiplex.; Divert the guards (win a Securityhacker game).; Open the cash boxes (win a Codecracker game). | → 2120106 | C / R |  |
| 2120106 | 8317 | Deliver Us From Bandidos | Mel Mariachi | 4 | Enter the Moviewalk Hotel.; Borrow a hotel uniform at the reception.; Get into Room 1.; Crack the room safe (win a Codecracker game). |  | C / R |  |
| 2120107 | 8314 | Rigged Dice | Nicola 'Cheats' Leeson | 5 | ; ;  | pre 2120049 | C / CF |  |
| 2120108 | 8316 | Fake Chips | Alexandria 'Lex' Sharif | 3 | Tell the Strip Hotel receptionist his car is being towed.; Get into Room 4 (win a Lockcracker game). | → 2120109 pre 2120026 | C / R |  |
| 2120109 | 14778 | Full Deck | Alexandria 'Lex' Sharif | 4 | Card deck 1: by the Strip Hotel.; Card deck 2: outside the Paradise Bar.; Card deck 3: by the Guitar Rockstar store.; Card deck 4: at the 'Big Strike' entrance.; Card deck 5: by Ingot's Casino.; Card deck 6: at the Moviewalk Hotel.; Card deck 7: outside the Moviewalk Bar. |  | C / R |  |
| 2120110 | 8291 | Easy Money | Stinger Bell | 2 | Get into the gas station.; Open the 'obese' cash box (win a Codecracker game). | pre 2120017 | C / R |  |
| 2120111 | 8292 | The Stick-Up Crew | Oma 'Magpie' Little | 3 | Enter the Cashville Motel.; Distract Victoria Buckingham at the reception.;  | pre 2120017 | C / CF |  |
| 2120112 | 8328 | Red In The Face | Jane Charity | 4 | ; ; ; ; ;  | pre 2120040 | C / CF |  |
| 2120113 | 14781 | Dusty's Demo | Rex 'Raw' Shank | 4 | Get to the top of Ingot's Casino.; Cut the power to divert the concierge (win an Electricity game).; Crack the concierge's safe (win a Codecracker game). | pre 2120040 | C / R |  |
| 2120114 | 14782 | Open Season | Dino 'Full Dec' Dillo | 5 | ; ; ;  | pre 2120049 | C / CF |  |
| 2120115 | 14783 | Golden Oldies | Edward 'Napstar' Fenning | 4 | Break into the Guitar Rockstar Music Store.; Divert the guards (win a Securityhacker game).; Crack the backroom safe (win a Codecracker game). | pre 2120045 | C / R |  |
| 2120116 | 8283 | Britney's Heartache | Britney Smears | 2 | Win 1 duels (every won minigame duel earns you a heart). | pre 2120008 | C / R |  |
| 2120117 | 30324 | Defending The Turf | Porter 'Southpaw' Andrews | 5 | Win 5 duels (every won minigame duel earns you a heart). | pre 2120046 daily | C / R |  |
| 2120118 | 30547 | A Lover Of Science | Dr. Everett V. Scott | 7 | Win 12 duels (every won minigame duel earns you a heart). | pre 2120057 repeatable | C / R |  |
| 2120119 | 30326 | Heart Of Gold | Nellie Young | 6 | Win 10 duels (every won minigame duel earns you a heart). | pre 2040000 repeatable | C / R |  |
| 2120120 | 21349 | Comb The Desert | Cowgirl | 1 | Dig through the first mound.; Dig through the second mound.; Dig through the third mound. | pre 2120003 | C / R |  |
| 2120121 | 21352 | Repair The Bike | Ike the Bike | 1 |  | pre 2120003 | C / CF |  |
| 2120122 | 22781 | The Ol'Labouski | Walter Sobchak | 2 |  | pre 2120008 | C / CF |  |
| 2120123 | 55010 | Poke a Toy! | Cathy | 5 | Find the coin in the Cashville Motel.; Find the coin in the Just Desert Diner.; Find the coin at the Staroil Gas Station. | pre 2120034 | C / R |  |
| 2120124 | 21350 | Belle's Angels | Belle | 4 | ; ; ; ; ;  | pre 2120036 | C / CF |  |
| 2120125 | 21351 | All Your City Are Belong To Us | Edward 'King' Fisk | 4 | Snapshot 1: by the Paradise Bar.; Snapshot 2: outside Club 7.; Snapshot 3: by 'The Strip' Bar.; Snapshot 4: near the Coconuts Casino. | pre 2120036 | C / R |  |
| 2120126 | 22780 | The Martini Run | Matt 'Bard' Simpson | 4 | Martini 1: 'The Strip' Bar.; Martini 2: Paradise Bar.; Martini 3: Moviewalk Bar. | pre 2120036 daily | C / R | giver assumed (Matt 'Bard' Simpson) |
| 2120127 | 21353 | Have You Learned Your Lessons? | 'Handsome' Johnny Hansen | 5 | ; ; ; ;  | → 2120128 pre 2120040 | C / CF | giver assumed ('Handsome' Johnny Hansen) |
| 2120128 | 22784 | Wave's 13 - Part I | Wave | 5 | Speak with Van Driver.; ; Lift the license (win any minigame). | → 2120129 | C / CF |  |
| 2120129 | 22783 | Wave's 13 - Part II | Wave | 5 | Find the litterbin by the movie statue.; Unlock the litterbin (win a Lockcracker game). | → 2120130 | C / R |  |
| 2120130 | 22782 | Wave's 13 - Part III | Wave | 5 | ; ; ; ;  | → 2120131 | C / CF |  |
| 2120131 | 22785 | Wave's 13 - Part IV | Wave | 5 | ;  | → 2120132 | C / CF |  |
| 2120132 | 22786 | Wave's 13 - Part V | Wave → The Plaza Man | 5 | Give the EMP to The Plaza Man. |  | C / R |  |

Rewards: cash 60+90·skill, reputation `[[978, 10+5·skill]]` (chapter finales 40–80), skill points 40+30·skill
on the main chain (20+20·skill side, 10+10·skill daily/repeatable) — a main-chain-only player reaches skill 15,
and no quest's `skill_required` exceeds the level reachable when it unlocks (checked). Item rewards are the
canonical quest items (e.g. Hooker Harris' Lucky Charm, Pink Diamond, Eightball's Signet Ring, Casino Vault Loot).

## How objectives were modelled

* Interiors with geometry (Cashville Motel, Just Desert Diner, Coconuts Casino, Moviewalk Hotel, Club 7 Penthouse,
  Junk Shop, Desert Gardens Apt. 2): `enter_interior` + `visit` points inside the real rooms (room rects from
  `data/expansion/interiors/*.json`), canonical NPCs used where the text names them (Victoria Buckingham as the
  receptionist to distract, Trainer LF for the hotel uniform, Chrissy's Henchwoman for the vault loot drop).
* Stub interiors (trailers, bowling alleys, Strip Hotel, Music Palace, Zeus/Ingot's casinos, multiplex, R&D facility,
  Casino Royale wings …): `visit` point on walkable ground outside the blueprint door + `win_minigame` of the
  type the text implies (lock → lockcracker, safe → codecracker, alarm/camera → securityhacker, PC → interfacehacker,
  power → electricity). `win_minigame` steps carry no `sector`, so trainers / any trigger count.
* Duels (Stalkerazzi, Eightball's duellist, Rat Pack, Belle's Angels, David Stone) = talk + win any minigame;
  heart collections (Sugarbabe, Defending The Turf, Vote Me! …) = win N minigames. Both should switch to real
  duel events / heart items once duels are enabled (see requests).
* Canonical flag ids are reused wherever the 2008 quest had them (46 quests, e.g. 8284.17362,
  33163.33273–33276, 48712.50413, 50620 …); missing step rows were added.

## Engine / world requests

1. **Duels & hearts**: duels are disabled (`send_reject … "duels disabled"`). When enabled, fire
   `objectives.on_event(session, "duel_won", target=<opponent oid or faction sid>)` and award heart items
   (2149/2198/2200/2204/2205 …) via `on_item_acquired`; the duel/heart quests can then move to `event`/`collect` rows.
2. **Break-in triggers**: MiniGameTrigger objects at the stub-interior doors (or inside the 7 real interiors) so the
   break-in minigames start in-world; quests would switch from `win_minigame` to `solve <oid>`.
3. **HQ_lawford** (100316, giver of the shared 2100002) has no scene geometry under `data/scenes/`; *Tyler's Ticket*
   turns in at Black Betty there.
4. Optional: an `escort` follower behaviour for the Dream Triplets (33163) — the step completes on position anyway.

## Gaps

* Not implemented (belong to the Central LMN hub or other factions): Clamped, The Killer Shot, Lovely Couples,
  Join The Line, Foxy Mind, Stopping Bigmouth (Central nightlife); Casino/Monastery/City Prison Perimeter and
  Snatch The Laptop (Cúram McKensie hunt); the Daring Dan dog-track quests (Cúram side of Hare Green);
  Stimato-voiced Movieville quests (Bugman, Bad Boy Image, Back To Movieville, These Parrots Are Dead …);
  heist-instance tutorial 53551–53839 and *Don't be a tool!* (55026); Pirate recruitment; 1696 *Paparazzo*
  (duplicate text of 18427).
* Locations outside the four Lawford hubs are only visited (Eastside chapel/distillery, Central Snake Pit /
  Art Museum / City Hall / Crane & Gable / Dice Enterprises, Haven and Cúram HQs).
* Gameplay assumptions documented above (assumed givers in the quest table, minigame abstraction).

## Verification

* `python3 -m server.quests validate` → 0 errors, 0 warnings (all 25 files).
* Full storyline walk with the real engine (`server.quests` + `server.objectives`, scratch DB): a fresh Lawford
  avatar completes all 132 quests + the 3 Palmview quests in order, each turned in at its turn-in NPC, follow-ups
  auto-accepted, side quests offered by `can_offer` once their prerequisites are done; dailies blocked until reset,
  repeatables re-offered.
* Live protocol test (`tools/server_bot.py` against a private server on ports 26080/26181/26282,
  `SVR_START_SECTOR=100131`): new avatar spawns on the Strip with *Welcome To Paradise City*; walking to the trailer
  flats and talking to Barton Pink sets the flag (3/3), turn-in is accepted, *A Solid Plan* is auto-accepted and its
  visit step fires `questObjectiveFlagProgressMsg` + `questFinishedMsg`; the Strip quest NPCs (Lilly, Barton, the Smiths …) spawn at their solved positions.

