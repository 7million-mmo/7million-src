# 7Million Expansion — 07 · Quests, objectives & storylines

Owner of the engine: `server/quests.py`, `server/objectives.py`, the quest
handlers in `server/game_server.py`.  Content lives in
`data/expansion/quests/*.json` (one file per chain/topic) and quest-giver NPCs
in `data/expansion/npcs/quests_*.json`.

Validate everything with

```sh
python3 -m server.quests validate            # all content files + texts
python3 -m server.quests validate data/expansion/quests/curam_dockside.json
python3 -m server.quests list                # one line per quest / chain
```

The validator exits non-zero on errors; warnings (e.g. missing `ger_*` text
rows, visit points on water/buildings, steps whose world objects don't exist
yet) are printed but do not fail.

Play every chain headlessly (scratch DB in a temp dir, every packet decoded
with the client's parser; exit 1 on failure):

```sh
python3 -m server.quest_sim              # all content chains
python3 -m server.quest_sim lawford_ -v  # one faction, verbose on failures
python3 -m server.quests chains          # markdown chain tables (section 3)
```

---------------------------------------------------------------------------

## 1. Quest file format  (STABLE — additive changes only)

### 1.1 File layout

`data/expansion/quests/<faction>_<topic>.json`

```json
{
  "_comment": "free text",
  "faction": "curam",                 // default for every quest in the file
  "hub": "hub_dockside",              // default scene name (informational, docs/validator)
  "quests": [ { ...quest record... }, ... ]
}
```

Every `*.json` in the folder is loaded (files starting with `_` too, except
`_example.json`, which is documentation only and is skipped by the loader but
checked by the validator).  Load order: `data/quests.json` → expansion files
(sorted by name) → `quests[]` of `data/scenes_meta/*.json`.  The **first**
definition of a quest id wins; the validator reports duplicates as errors.

Id ranges (one per owner, never overlap):

| owner   | quest ids  | text / flag stable ids | quest NPC oids |
| ------- | ---------- | ---------------------- | -------------- |
| engine / shared | 2100000–2109999 | 41900–41999 | 62000000–62099999 |
| Curam   | 2110000–2119999 | 41000–41299 | 62100000–62199999 |
| Lawford | 2120000–2129999 | 41300–41599 | 62200000–62299999 |
| Stimato | 2130000–2139999 | 41600–41899 | 62300000–62399999 |

Canonical stable ids (existing rows in `data/texts/eng_quest.csv` /
`eng_flag.csv`) are always preferred over new ones.  A canonical quest stable
id may be used by **one** quest record only.

### 1.2 Quest record

| field | type | req | meaning |
| --- | --- | --- | --- |
| `quest_id` | int | ✔ | QuestID on the wire, in the owner's range |
| `stable_id` | int | ✔ | text key: `eng_quest.csv` rows `<sid>.title`, `.description`, `.objective`, `.completion` (all four required) |
| `_title` | str | | comment only (the client shows the csv title) |
| `faction` | str | | `curam` / `lawford` / `stimato` / `shared` (default: file's `faction`) |
| `hub` | str | | scene name the quest mostly plays in (default: file's `hub`) |
| `chain` | str | | chain key, e.g. `"curam_dockside_main"`; `chain_step` int = order in the chain |
| `giver` | int | ✔* | NPC oid offering the quest (*not required for `auto_accept` quests) |
| `turn_in` | int | | NPC oid the quest is returned to (default: `giver`) |
| `next_quest_id` | int | | follow-up, **auto-accepted** on completion (shows in the log at once) |
| `prerequisites` | [int] | | quest ids that must be *completed* before the giver offers this one (all of them) |
| `prerequisites_any` | [int] | | at least one of these must be completed (e.g. one per faction entry quest); inside `prerequisites` an inner list `[a, b]` means "a or b" |
| `exclude_if_done` | [int] | | not offered while any of these is accepted or completed (shared variant of a faction-chain quest) |
| `skill_required` | int | | minimum skill level (1–20); giver hides the quest below it (default 1) |
| `faction_only` | bool | | if true only avatars of `faction` are offered the quest (default true for faction quests, false for `shared`) |
| `auto_accept` | bool | | put it into the log of every new avatar (of `faction`) on first login |
| `is_daily` | bool | | can be redone once per server day (resets 04:00 local); client shows the daily marker |
| `is_repeatable` | bool | | can be redone right after completion |
| `is_social` / `suggested_players` | bool / int | | group-quest marker in the UI |
| `cash_reward` | int | | paid on completion, in **cents** (client `Money.calcDollarsCents`): 750 = $7.50; content uses roughly 100-2000 per quest, 5000+ for finales |
| `reward_items` | [item] | | always given |
| `choice_rewards` | [item] | | player picks one (client dialog) |
| `reputation_rewards` | [[faction_sid, amount]] | | e.g. `[[977, 25]]`; faction sids: Curam 977, Lawford 978, Stimato 979, Pirates 54329 — rendered by the client in the reward pane |
| `skill_points_reward` | int | | skill XP added to `avatars.skill_points` |
| `accept_items` | [item] | | items put into the player's bag on accept (letters, packages …); removed again on cancel |
| `retired` | str | | reason; the quest is never offered again (kept so old quest logs still resolve) |
| `objectives` | [flag] | | see 1.4 — a quest without objectives is *returnable immediately* (legacy) |
| `collect` | [collect] | | counted item objectives (native "Item x/N" rows), see 1.5 |
| `say` | {str: str} | | optional chat-bubble lines of the giver/turn-in NPC: `offer`, `accept`, `progress`, `complete` (English; `say_ger` same keys) |

`item` (same shape everywhere — rewards, accept_items, loot):

```json
{"stable_id": 26120, "item_type": 5, "price": 0, "rarity": 3, "icon_id": 0, "quest_relevant": true}
```

`price` is in cents too.  `stable_id` must exist in `data/texts/eng_item.csv` (column 1).  `item_type`:
5 = valuable/quest item (default), other `IT_*` values from
`gameclient/client/libs/network/Protocol.py`; clothes from
`data/config/clothes.ini` use their clothes stable id with the clothes item
type.  `quest_relevant: true` for quest items ([QI]/[CQI] rows).

### 1.3 Giver / turn-in linkage and NPC files

The engine attaches each quest to its `giver` and `turn_in` NPC automatically
(the "?"/"!" markers and the quest dialog come from that), so an NPC file only
has to place the NPC:

`data/expansion/npcs/quests_<faction>_<topic>.json`

```json
{"sector_id": 100105,
 "npcs": [{"oid": 62100001, "name": "Rusty Pike", "stable_id": 41001, "role": "quest_giver",
           "gender": "male", "quest_ids": [2110001, 2110002],
           "x": 12.0, "y": -40.5, "h": 90.0,
           "appearance": {...ids from data/config/clothes.ini...}, "behavior": "idle"}]}
```

* `stable_id` = name text id (`eng_name.csv`, row `<id>;<key>;<Name>`).
* Existing canonical NPCs (`data/scenes_meta/*.json` `npcs[]`) can be used as
  givers directly — just put their oid into `giver`.  Listing them in a
  `quests_*.json` as `{"oid": N, "quest_ids": [...]}` is optional.
* Sector ids: `data/scenes_meta/<scene>.json` → `sector_id` (also `_index.json`).
  Interiors (doors → interiors) have their own sector ids — see
  `data/config/portalToSector.ini` / `data/expansion/portal_spawns.json`.

### 1.4 Objectives = flags (native client protocol)

```json
"objectives": [
  {"flag": 41010, "ordered": true, "steps": [ step, step, ... ]}
]
```

* A **flag** is a bitfield; each step is one bit (max **8 steps per flag**;
  use several flags for more).  `ordered: true` → a step only counts after the
  previous one.  Multiple flags are shown as separate rows.
* Text rows (eng + ger), keyed by the quest's `stable_id`:
  * `<quest_sid>.<flag>` — the flag line in the quest log ("Find Tyler Urban in Palmview.")
  * `<quest_sid>.<flag>.<bit>` — announced when that step completes ("Speak with Tyler Urban.")
  * format `;<key>;<text>` in `data/texts/eng_flag.csv` / `ger_flag.csv`.
* Flag stable ids: canonical flag ids if the canonical quest has them,
  otherwise new ids from your text range.  A flag id may be reused across
  quests (the key includes the quest sid) but keep them unique per quest.

**Step types** (every step may also carry `"say": "..."` — a chat-bubble line
from the step's NPC when the step completes, `"give": item | [item]` — item(s)
put into the bag when the step completes (they count for the quest's
`collect` rows and can be delivered by a later `deliver` step), and `"hint"` —
free text for docs).  In an `ordered` flag one event advances at most one step:

| type | params | completes when |
| --- | --- | --- |
| `talk` | `npc` | player clicks / talks to that NPC |
| `enter_sector` | `sector` | player enters that sector (portal, login, teleport) |
| `enter_interior` | `sector` | alias of `enter_sector` for door interiors |
| `visit` | `sector`, `x`, `y`, `radius` (default 6.0) | player's position is within `radius` m of (x, y) in that sector (movement updates) |
| `solve` | `object` | player wins the minigame of that trigger oid (`world_objects.json`, kind `minigame`) |
| `win_minigame` | `minigame` (`codecracker`/`securityhacker`/`lockcracker`/`interfacehacker`/`electricity` or 1–5; omit = any), `count` (default 1), `sector` (optional) | player wins that many matching minigames anywhere (or in `sector`) |
| `use` | `object` | player clicks that world object (sign, prop, terminal) |
| `loot` | `object` | player opens that container (kind `container`) |
| `loot_any` | `count` (default 1), `sector` (optional), `objects` (optional oid list) | player opens N containers (any / in sector / from list) |
| `deliver` | `item`, `npc`, `from_npc` (optional) | player talks to `npc` carrying `item`; the item is taken. Item is handed out on accept (`accept_items`) or, with `from_npc`, when the player talks to `from_npc` |
| `escort` | `npc`, `sector`, `x`, `y`, `radius` (default 8.0) | player talks to `npc` (it starts following — NPC engine reads `objectives.escorts_for(avatar)`), then reaches (x, y) |
| `event` | `event` (str), `target` (int, optional), `count` (default 1) | another subsystem fires `objectives.on_event(session, name, target)`. Wired today: `duel_won` (target = opponent avatar oid, PvP duels via agreements.py), `trade_completed`, `group_joined`, `gang_created`, `gang_joined`, `star_given`, `heart_given` (social.py), `quest_completed` (target = quest id, engine) |

### 1.5 Collect objectives (native "Item x/N" rows)

```json
"collect": [{"item": 26120, "count": 3, "objects": [70110001, 70110002], "sector": 100105, "take": true}]
```

Shown by the client as `<item name> 2/3` (`questObjectiveItemProgressMsg`), no
flag text needed (uses `eng_item.csv`).  Counts every received item with that
stable id while the quest is active — from containers (`on_loot`), vendors,
trades or NPCs (`on_item_acquired`).  `objects`/`sector` restrict the source
(optional).  `take: true` removes the items from the bag on turn-in.  The quest
is returnable when all flags *and* all collect rows are complete.

### 1.6 Chains, prerequisites, dailies

* Chain = quests linked with `next_quest_id`.  On completion the next quest is
  auto-accepted and appears in the log; its `giver` is where the story
  continues (first step is usually `talk` to the next NPC or a travel step).
* Branching / cross-hub: use `prerequisites` (all must be completed) to unlock
  a quest at a giver elsewhere instead of auto-accepting it.
* Dailies: `"is_daily": true`, no `next_quest_id`; completion history is
  stored per avatar (`quest_history` table) and the giver offers the quest
  again after the daily reset.
* Text for completion: the client shows `<sid>.completion` in the turn-in dialog.

### 1.7 Hooks API (for other subsystems)

All hooks are `async`, take the player's `Session` and are no-ops for quests
that don't wait for them.  They push the native progress messages themselves.

```python
from server import objectives
await objectives.on_npc_talk(session, npc_oid)
await objectives.on_enter_sector(session, sector_id)
await objectives.on_position(session, sector_id, x, y)          # cheap; call on every movement msg
await objectives.on_minigame_solved(session, trigger_oid, minigame_type=None)
await objectives.on_minigame_won(session, minigame_type)        # minigame won anywhere (no trigger)
await objectives.on_use(session, object_oid)
await objectives.on_loot(session, container_oid, item_ids=[stable_id, ...])
await objectives.on_item_acquired(session, item_stable_id, count=1, source_oid=0)
await objectives.on_item_delivered(session, npc_oid, item_stable_id)
await objectives.on_event(session, "duel_won", target=0)
objectives.escorts_for(avatar_oid) -> [npc_oid, ...]           # NPCs currently escorting the player
objectives.relevance_for(avatar_oid, object_oid) -> quest sid  # for quest sparkles on objects
```

### 1.8 Reference material & engine rules

* `docs/expansion/07_canonical_quest_index.json` — all 513 canonical quests
  (`eng_quest.csv`, every stable id outside the expansion range 40000-41999): title, objective line, factions
  mentioned, canonical flags with their bit texts, German parity.  Use it to
  pick canonical stable ids / flag ids (180 quests come with canonical flags).
* The generated scene placeholders ("Run an errand …", all re-using stable id
  33113) are **hidden** by the engine (`SVR_QUEST_PLACEHOLDERS=1` shows them
  again).  NPCs that only had a placeholder now offer nothing until a content
  quest names them as `giver`.
* `npc_dialog_quests` rules: an unaccepted quest is shown only by its `giver`
  and only if `can_offer` (prerequisites, skill, faction, daily/repeat rules,
  previous chain quest done); an accepted quest is shown at its turn-in NPC,
  and the giver shows it "in progress".
* `questCompletionMsg` is rejected unless all flags + collect rows are done
  and the dialog NPC is the quest's `turn_in` (or `giver`).
* On completion: `take: true` collect items and leftover `accept_items`
  leave the bag, cash/items/skill points/reputation are paid, the completion
  is recorded (`quest_history`), the `next_quest_id` is auto-accepted, and
  `objectives.on_event(session, "quest_completed", quest_id)` fires (so an
  `event` step can wait for another quest).
* Items handed out (`accept_items`, `deliver.from_npc`) are re-issued by the
  giver if the player lost a deliver item before handing it over.
* An ambient townsperson (`role: ambient` in `data/expansion/npcs/*.json`)
  named as `giver`/`turn_in` is promoted to `quest_giver` at load, so it is
  spawned with quest markers; a vendor/trainer NPC opens the quest dialog
  instead of its shop while it has quests to offer or take back.
* Debug: `/quest` (log + progress), `/quest step <id>` (complete the next
  step), `/quest accept <id>`, `/quest reset` (clears log + history; relog).

---------------------------------------------------------------------------

See `data/expansion/quests/_example.json` for a complete, validated example
using every step type.

---------------------------------------------------------------------------

## 2. Engine (server side)

| piece | where |
| --- | --- |
| loader (legacy `data/quests.json` → `data/expansion/quests/*.json` → scene metas), giver/turn-in index, gating (`can_offer`), completion history (`quest_history`), validator, `chains` / `list` CLIs | `server/quests.py` |
| step engine (`process`), per-avatar state in `quests.progress_json` (`{"<flag>": bits, "_c": counters, "_i": collect counts, "_e": escorts, "_g": handed-out items}` — old rows stay valid), hooks API, `/quest` helpers | `server/objectives.py` |
| quest handlers: NPC dialog (offer / progress / return lists, vendor override, `say` lines), accept (gate + `accept_items` + collect pre-count), cancel (takes accept items back), completion (turn-in NPC check, item take-back, cash + items via `world_objects.give_item`, skill XP / reputation / achievements via `progression.on_event("quest_completed")`, history, auto-accept of `next_quest_id`), movement → `on_position`, minigame results → `on_minigame_solved` / `on_minigame_won`, `/quest` | `server/game_server.py` (quest section) |
| headless playthrough of every chain | `server/quest_sim.py` |

Client protocol used (no client changes): `questDescriptionMsg`,
`questLogMsg`, `questObjectiveFlagProgressMsg` (flags),
`questObjectiveItemProgressMsg` (collect rows, `itemChoiceProgress`),
`questFinishedMsg`, `npcCategoryNotificationMsg` (offer / daily / repeatable
/ returnable markers), `placeValuableItemMsg` / `placeNoneItemMsg` (quest
items), `chatNotificationMsg` (NPC `say` bubbles).

### 2.1 The Grand Tournament (cross-faction, engine-owned)

`data/expansion/quests/shared_tournament.json` — canonical texts 33114–33117 +
33119, played in Haven (`hub_stimato_p`, 100259) around the Master Of The
Tournament (60025901) and the two referees.

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2100001 | Enter The Tournament – Curam Challenger! (follows Curam story 2110123) | Big Sammy Balboa (HQ_curam) → Master | enter Haven; reach the tournament grounds; talk to the Master | $7.50, 40 SP, Cúram rep +25 |
| 2100010 | The Curam Contest | Master → Master | catch 3 hares in the park (each hands a canonical *Contest Ticket* 33884); collect 3 tickets (taken on return) | $10, 80 SP |
| 2100011 | The Stimato Contest | Master → Stimato Referee | find the car in the parking lot (gives *Briefcase* 33774); deliver it to the Stimato Referee | $10, 80 SP |
| 2100012 | The Lawford Contest | Master → Lawford Referee | disarm the 4 security stations in order (canonical flag 33946) | $10, 80 SP |
| 2100020 | The Tournament Final | Master → Master | open the tournament treasure chest (canonical flag 33945) | $50, 250 SP, *Pocket Dragon* 51078 |

Entry: Curam via 2110123 → 2100001; Lawford via its story quest 2120052,
Stimato via 2130040.  The contests need any one entry quest
(`prerequisites_any`); the Lawford/Stimato story chains have their own contest
variants (2120053 / 2130041), which hide the shared duplicate
(`exclude_if_done`) and are accepted by the final.  The legacy objective-less
tournament quests 106–108 / 207 / 307 in `data/quests.json` are `retired`.

### 2.2 Verification

* `python3 -m server.quests validate` — all content files: 0 errors (the
  remaining warnings are deliberate canonical-text overlaps and minigame
  steps waiting for world objects in Curam 100132).
* `python3 -m server.quest_sim` — 148 chains / 383 quests played end to end
  (accept → every step type → completion at the turn-in → follow-up
  auto-accepted), 0 failures; every packet decoded by the client parser.
* Scratch tests (fake sessions + scratch DB): every step type incl. ordered
  flags (out-of-order step ignored), counters, collect rows + `take`,
  deliver (item removed from the bag), escort, `event`, daily reset, wrong
  turn-in NPC rejected, rewards (cash, item, reputation + skill XP through
  progression), `/quest` command.
* Live test server (`SVR_GAME_PORT=21282`, scratch DB): login over TCP →
  Master offers the 3 contests → accept → 3 movement updates set the flag
  bits and the "Contest Ticket 1/2/3" row → completion acked with item
  take-back, `updateSkillPointsMsg`, achievement update.

## 3. Chains per hub

Generated with `python3 -m server.quests chains` (re-run after content
changes; faction story docs by the content authors carry the narrative).

#### curam · Curam · curam_bigmouth

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110030 | Bigmouth Strikes | Pearse 'Bigmouth' Finegan → Pearse 'Bigmouth' Finegan | visit 100132(-452,618) | $3.50, 45 SP, rep curam +15 |
| 2110138 | Bigmouth Strikes Again | Pearse 'Bigmouth' Finegan → Pearse 'Bigmouth' Finegan | visit 100132(-30,110); visit 100132(-27,117); visit 100132(-29,126) | $5.00, 60 SP, rep curam +20 |

#### curam · Curam · curam_brannigan

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110040 | Brannigan Family Affairs | Boosh's Cousin → Young Brannigan | visit 100132(-906,761); deliver 18478 to Young Brannigan | $1.50, 20 SP, rep curam +10 |
| 2110041 | The Kid | Young Brannigan → Young Brannigan | talk North-Side Gang Member; talk North-Side Gang Member; talk South-Side Gang Member | $2.00, 25 SP, rep curam +10 |

#### curam · Curam · curam_edi

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110134 | Lucky Charm | Elisabeth 'Lucky Edi' Davis → Elisabeth 'Lucky Edi' Davis | visit 100132(203,453); deliver 11232 to Elisabeth 'Lucky Edi' Davis | $3.50, 45 SP, rep curam +15 |
| 2110135 | Fat Cats | Elisabeth 'Lucky Edi' Davis → Elisabeth 'Lucky Edi' Davis | visit 100132(121,562); collect 11235 x1; collect 11236 x1; collect 11237 x1 | $4.50, 55 SP, rep curam +20 |

#### curam · Curam · curam_gray

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110034 | No Nonsense Reggie | Reggie Gray → Reggie Gray | visit 100132(-670,725) | $3.00, 40 SP, rep curam +15 |
| 2110035 | Rich Pickings | Reggie Gray → Ronnie Gray | talk Ronnie Gray | $1.20, 15 SP, rep curam +8 |
| 2110036 | No Nonsense Ronnie | Ronnie Gray → Ronnie Gray | visit 100132(-443,450); visit 100132(-438,448); visit 100132(-433,450) | $3.50, 45 SP, rep curam +15 |

#### curam · Curam · curam_invaders

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110150 | The Invaders - Part I | Anonymous Officer → Anonymous Officer | talk Guard; deliver 16703 to Guard | $3.00, 40 SP, rep curam +15 |
| 2110151 | The Invaders - Part II | Anonymous Officer → Anonymous Officer | visit 100132(-85,532); deliver 26350 to Anonymous Officer | $3.50, 45 SP, rep curam +15 |
| 2110152 | The Invaders - Part III | Anonymous Officer → Anonymous Officer | visit 100132(-241,435); deliver 26351 to Anonymous Officer | $4.00, 50 SP, rep curam +20 |
| 2110153 | The Invaders - Part IV | Anonymous Officer → Anonymous Officer | visit 100132(-140,544); visit 100132(-145,440); visit 100132(-63,534) | $4.50, 55 SP, rep curam +20 |
| 2110154 | The Invaders - Part V | The Plaza Man → Anonymous Officer | talk The Plaza Man; talk Anonymous Officer | $3.00, 40 SP, rep curam +15 |
| 2110155 | The Invaders - Part VI | Anonymous Officer → The Plaza Man | talk The Plaza Man | $5.00, 60 SP, rep curam +30 |

#### curam · Curam · curam_lohan

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110130 | The Bagpipe | Lynda Lohan → Lynda Lohan | visit 100132(-174,387); deliver 8774 to Lynda Lohan | $4.00, 50 SP, rep curam +20 |
| 2110131 | Culloden No More | Lynda Lohan → Lynda Lohan | visit 100132(11,326); deliver 11059 to Lynda Lohan | $4.50, 55 SP, rep curam +20 |

#### curam · Curam · curam_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110001 | Welcome To Paradise City | Seamus 'James' Joyce → Kim 'Pixie' Gallagher | enter 100132; talk Kim 'Pixie' Gallagher | $1.00, 20 SP, rep curam +10 |
| 2110002 | A Solid Plan | Kim 'Pixie' Gallagher → Kim 'Pixie' Gallagher | talk Sister Diolaim; deliver 11911 to Kim 'Pixie' Gallagher | $1.20, 20 SP, rep curam +10 |
| 2110003 | The Package | Kim 'Pixie' Gallagher → Kim 'Pixie' Gallagher | visit 100132(-1039,845); deliver 1782 to Kim 'Pixie' Gallagher | $1.50, 25 SP, rep curam +10 |
| 2110004 | Looking For Wheezer | Seamus 'James' Joyce → Wheezer Quinn | talk Seamus 'James' Joyce; talk Wheezer Quinn | $1.50, 25 SP, rep curam +10 |
| 2110005 | Roses For Rosie | Wheezer Quinn → Rosie 'Tapster' O'Connell | visit 100132(-1101,809); deliver 1785 to Rosie 'Tapster' O'Connell | $1.80, 25 SP, rep curam +12 |
| 2110006 | Scotty's Plates | Kim 'Pixie' Gallagher → Padraig 'Scotty' McDougal | talk Kim 'Pixie' Gallagher; deliver 1783 to Padraig 'Scotty' McDougal | $2.00, 30 SP, rep curam +12 |
| 2110007 | Call To Action | Padraig 'Scotty' McDougal → Padraig 'Scotty' McDougal | visit 100132(-1020,770); deliver 1823 to Padraig 'Scotty' McDougal | $2.50, 35 SP, rep curam +15 |
| 2110008 | The Backwater | Padraig 'Scotty' McDougal → 'Boosh' Brannigan | talk 'Boosh' Brannigan | $1.50, 20 SP, rep curam +10 |
| 2110009 | Out Of Baccy | 'Boosh' Brannigan → 'Boosh' Brannigan | visit 100132(-912,817); deliver 1786 to 'Boosh' Brannigan | $2.50, 35 SP, rep curam +15 |
| 2110010 | Smokin' Hot Diamonds | 'Boosh' Brannigan → 'Boosh' Brannigan | visit 100132(-912,817); deliver 1788 to 'Boosh' Brannigan | $3.00, 40 SP, rep curam +15 |
| 2110011 | Old Sparring Partner | 'Boosh' Brannigan → Barry 'Bruiser' Collins | talk Barry 'Bruiser' Collins | $1.50, 20 SP, rep curam +10 |
| 2110012 | Club In Peril | Barry 'Bruiser' Collins → Barry 'Bruiser' Collins | visit 100132(-793,673); deliver 1792 to Barry 'Bruiser' Collins | $3.50, 50 SP, rep curam +20 |
| 2110013 | The Truth Must Out | Barry 'Bruiser' Collins → Moira 'Blackfingers' Quinn | deliver 5205 to Moira 'Blackfingers' Quinn | $2.00, 25 SP, rep curam +12 |
| 2110014 | Frontpage News | Moira 'Blackfingers' Quinn → Moira 'Blackfingers' Quinn | visit 100132(-538,385) | $3.50, 50 SP, rep curam +20 |
| 2110015 | The Bridge | Moira 'Blackfingers' Quinn → Shane 'No-Tooth' McGowan | talk Shane 'No-Tooth' McGowan | $5.00, 60 SP, rep curam +30 |
| 2110016 | The Market | Shane 'No-Tooth' McGowan → Fran 'Frankie' Skinner | talk Fran 'Frankie' Skinner | $2.00, 25 SP, rep curam +15 |
| 2110101 | Travelling Salesman | Fran 'Frankie' Skinner → Robert 'Wheeler' Harris | visit 100132(-176,385); deliver 8775 to Robert 'Wheeler' Harris | $4.00, 50 SP, rep curam +20 |
| 2110102 | Polishing The Silverware | Robert 'Wheeler' Harris → Robert 'Wheeler' Harris | visit 100132(-118,486); deliver 8777 to Robert 'Wheeler' Harris | $4.50, 55 SP, rep curam +20 |
| 2110103 | Chasing The Acid | Robert 'Wheeler' Harris → Patrick 'Black Paddy' Mulligan | talk Patrick 'Black Paddy' Mulligan | $2.00, 25 SP, rep curam +10 |
| 2110104 | Going To The Movies | Patrick 'Black Paddy' Mulligan → Patrick 'Black Paddy' Mulligan | visit 100132(12,323); deliver 11060 to Patrick 'Black Paddy' Mulligan | $4.50, 55 SP, rep curam +20 |
| 2110105 | Musical Meltdown | Robert 'Wheeler' Harris → Robert 'Wheeler' Harris | talk Robert 'Wheeler' Harris; visit 100132(118,410); deliver 6248 to Robert 'Wheeler' Harris | $5.00, 60 SP, rep curam +25 |
| 2110106 | Property Crash | Robert 'Wheeler' Harris → Mr. Rogers | visit 100132(-226,183); deliver 8773 to Mr. Rogers | $5.00, 60 SP, rep curam +25 |
| 2110107 | Dirty Dan's Done A Runner | Mr. Rogers → Robert 'Wheeler' Harris | talk Robert 'Wheeler' Harris | $4.00, 50 SP, rep curam +30 |
| 2110108 | The Rainbow | Albert 'Bumblebore' → Albert 'Bumblebore' | talk Albert 'Bumblebore'; visit 100132(-538,385) | $5.00, 60 SP, rep curam +30 |
| 2110109 | The Doctor Joins The Hunt | Donald 'Doc' O'Keefe → Donald 'Doc' O'Keefe | talk Donald 'Doc' O'Keefe; visit 100132(-30,118); deliver 8779 to Donald 'Doc' O'Keefe | $5.50, 65 SP, rep curam +30 |
| 2110110 | A Horn To Sound The Hunt | Donald 'Doc' O'Keefe → Donald 'Doc' O'Keefe | visit 100132(121,410); deliver 6247 to Donald 'Doc' O'Keefe | $6.00, 70 SP, rep curam +30 |
| 2110111 | Still The Beating Heart | Donald 'Doc' O'Keefe → Donald 'Doc' O'Keefe | visit 100132(-113,489); deliver 8776 to Donald 'Doc' O'Keefe | $7.00, 80 SP, rep curam +40 |

#### curam · Curam · curam_moonshine

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110120 | The Moonstone Necklace | Rorke O'Hara → Fiona 'Moonshine' McCarthy | visit 100132(-120,484); deliver 8778 to Fiona 'Moonshine' McCarthy | $5.00, 60 SP, rep curam +25 |
| 2110121 | The Boxing Hare | Fiona 'Moonshine' McCarthy → Fiona 'Moonshine' McCarthy | visit 100132(-163,477); visit 100132(-66,288); visit 100132(148,454); collect 8770 x1; collect 8771 x1; collect 8772 x1 | $5.50, 65 SP, rep curam +30 |
| 2110122 | A Duel With Moonshine | Fiona 'Moonshine' McCarthy → Fiona 'Moonshine' McCarthy | talk Moonshine's Duellist; win any x1 | $6.00, 80 SP, rep curam +35 |
| 2110123 | Go To The Tournament - Curam Challenger! | Fiona 'Moonshine' McCarthy → Samuel 'Big Sammy' Balboa | enter 100315; talk Samuel 'Big Sammy' Balboa | $5.00, 60 SP, rep curam +25 |

#### curam · Curam · curam_northside

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110023 | The North Side Gang | Janie 'Rotten' → Janie 'Rotten' | ; collect 2149 x3 | $1.50, 20 SP, rep curam +8 |
| 2110024 | Pistol Beer | Janie 'Rotten' → Janie 'Rotten' | visit 100132(-667,722); deliver 1790 to Janie 'Rotten' | $3.00, 40 SP, rep curam +15 |

#### curam · Curam · curam_red

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110031 | Bleeding Heart | Red O'Dare → Red O'Dare | ; collect 2194 x5 | $2.50, 30 SP, rep curam +20 |
| 2110032 | The Jalapeno Shipment | Red O'Dare → Red O'Dare | visit 100132(-457,558); deliver 1807 to Red O'Dare | $3.00, 40 SP, rep curam +15 |
| 2110033 | Some Like It Hot | Red O'Dare → Red O'Dare | visit 100132(-452,618) | $4.00, 50 SP, rep curam +20 |

#### curam · Curam · curam_romeo

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110025 | Love Song | Romeo Maguire → Juliet Coogan | visit 100132(-959,694); deliver 1794 to Juliet Coogan | $2.50, 35 SP, rep curam +12 |
| 2110026 | Love Hurts | Juliet Coogan → Juliet Coogan | visit 100132(-796,673) | $3.00, 40 SP, rep curam +15 |
| 2110027 | Dinner For Two | Romeo Maguire → Romeo Maguire | visit 100132(-749,563); visit 100132(-754,566) | $2.50, 35 SP, rep curam +12 |
| 2110028 | My Precious | Romeo Maguire → Romeo Maguire | visit 100132(-790,673); deliver 16969 to Romeo Maguire | $3.00, 40 SP, rep curam +15 |

#### curam · Curam · curam_sally

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110132 | The Tourists | Smash & Grab Sally → Smash & Grab Sally | visit 100132(-177,127); collect 8781 x1; collect 8782 x1; collect 8783 x1 | $4.50, 55 SP, rep curam +20 |
| 2110133 | Crime Wave | Smash & Grab Sally → Smash & Grab Sally | visit 100132(-150,228) | $5.00, 60 SP, rep curam +25 |

#### curam · Curam · curam_southside

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110020 | The South Side Gang | Susie 'Vicious' → Mary 'Money' McLaren | talk Mary 'Money' McLaren | $1.20, 15 SP, rep curam +8 |
| 2110021 | Curt's Shirt | Mary 'Money' McLaren → Susie 'Vicious' | deliver 1789 to Susie 'Vicious' | $1.50, 20 SP, rep curam +8 |
| 2110022 | Rare Recordings | Susie 'Vicious' → Susie 'Vicious' | visit 100132(-959,694); deliver 1791 to Susie 'Vicious' | $3.00, 40 SP, rep curam +15 |

#### curam · Curam · curam_truck

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110139 | The Guitar | 'Truck' Morrison → 'Truck' Morrison | visit 100132(115,410); deliver 6246 to 'Truck' Morrison | $4.50, 55 SP, rep curam +20 |
| 2110140 | A Man's World | 'Truck' Morrison → 'Truck' Morrison | ; collect 2163 x5 | $4.00, 40 SP, rep curam +25 |

#### curam · Curam · curam_vinnie

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110136 | Anti-Smoking | Virtuous Vinnie → Virtuous Vinnie | visit 100132(-55,205); deliver 16804 to Virtuous Vinnie | $4.50, 55 SP, rep curam +20 |
| 2110137 | Flavour Country | Virtuous Vinnie → Black Market Billy | visit 100132(-174,127); deliver 11230 to Black Market Billy | $4.00, 50 SP, rep curam +15 |

#### curam · Curam · daily

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110039 (daily) | The Pub Run | Seamus 'James' Joyce → Seamus 'James' Joyce | visit 100132(-955,749); visit 100132(-697,685); visit 100132(-439,404) | $3.00, 30 SP, rep curam +10 |
| 2110158 (daily) | Cat's Paws | Caitleen 'Cat' MacDermott → Caitleen 'Cat' MacDermott | visit 100132(-286,524); visit 100132(-359,564); visit 100132(187,386); visit 100132(-55,69); visit 100132(284,521) | $5.00, 50 SP, rep curam +15 |
| 2110159 (daily) | Crystal Cold | Donald 'Doc' O'Keefe → Donald 'Doc' O'Keefe | visit 100132(-361,224); visit 100132(-286,300); visit 100132(-136,300); visit 100132(90,339); visit 100132(221,424); collect 26918 x5 | $4.00, 40 SP, rep curam +15 |

#### curam · Curam · pirates_dockside

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110301 | Pirate Open-Day (1) | Booty's Outskirts Recruiter → Booty's Outskirts Greeter | enter 100322; talk Booty's Outskirts Greeter | $1.00, 15 SP, rep pirates +10 |
| 2110302 | Pirates Wanted! (2) | Booty's Market Recruiter → Booty's Market Greeter | enter 100322; talk Booty's Market Greeter | $1.00, 15 SP, rep pirates +10 |

#### curam · Curam · side

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110029 | The Return Of The Loot | Lucky Eddie → Lucky Eddie | visit 100132(-505,363); collect 1803 x1; collect 17079 x1; collect 17080 x1 | $3.00, 40 SP, rep curam +15 |
| 2110037 | Moonshine's Artefact | Shirley 'Reborn' McLane → Shirley 'Reborn' McLane | visit 100132(-440,450); visit 100132(-505,365); visit 100132(-457,558) | $3.50, 45 SP, rep curam +20 |
| 2110038 | A Pair Of Brown Eyes | Declan 'Legs' Murphy → Declan 'Legs' Murphy | ; collect 2194 x1 | $1.50, 20 SP, rep curam +10 |
| 2110042 | West Side Story | Maria → Maria | talk Consuela; win any x1; talk Teresita; win any x1; talk Rosalia; win any x1 | $3.00, 40 SP, rep curam +12 |
| 2110043 | Brothers Grim | Benjamin 'Cain' Grim → Benjamin 'Cain' Grim | talk Abel Grim; win any x1 | $2.00, 30 SP, rep curam +10 |
| 2110044 | Repair The Bike | Ike the Bike → Ike the Bike | win electricity x1 | $2.00, 30 SP, rep curam +10 |
| 2110045 | Have You Learned Your Lessons? | Sergeant Walker → Sergeant Walker | win securityhacker x1; win securityhacker x2; win securityhacker x3; win securityhacker x4; win securityhacker x5 | $4.00, 60 SP, rep curam +15 |
| 2110047 | Poke a Toy! | Conor → Conor | visit 100132(-788,673); visit 100132(-745,563); visit 100132(-666,722); collect 55012 x3 | $2.50, 30 SP, rep curam +10 |
| 2110141 | The Wrong Bouquet | Posie' Simmons → Posie' Simmons | visit 100132(81,498); visit 100132(72,499); visit 100132(63,496); collect 17186 x1; collect 17189 x1; collect 17190 x1 | $4.50, 55 SP, rep curam +20 |
| 2110142 | Lock Prototype | Jon 'Saturday Johnny' McLaughlin → Jon 'Saturday Johnny' McLaughlin | visit 100132(189,360); deliver 12086 to Jon 'Saturday Johnny' McLaughlin; visit 100132(194,361); visit 100132(184,361) | $5.00, 60 SP, rep curam +20 |
| 2110143 | A Friend In Need | Fran 'Frankie' Skinner → Fran 'Frankie' Skinner | ; collect 2194 x5 | $3.00, 40 SP, rep curam +25 |
| 2110144 | Nothing But A Heartbreaker | Sammy Davis Senior → Sammy Davis Senior | ; collect 2194 x10 | $5.00, 60 SP, rep curam +30 |
| 2110145 | Three Darts For Fatty | [C] 'Fatty' Manning → [C] 'Fatty' Manning | deliver 26346 to [C] 'Fatty' Manning; deliver 26347 to [C] 'Fatty' Manning; deliver 26348 to [C] 'Fatty' Manning | $3.00, 40 SP, rep curam +15 |
| 2110156 | Where The Streets Have No Name | Bobo's Manager → Bobo's Manager | talk Bobo | $2.50, 30 SP, rep curam +10 |
| 2110157 | A Bounty On Dirty Dan Rogers | Robert 'Wheeler' Harris → Robert 'Wheeler' Harris | talk Dirty Dan; win any x1 | $6.00, 70 SP, rep curam +30 |

#### curam · hub_curam_p · curam_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110201 | McKensie's Headquarters | Donald 'Doc' O'Keefe → Liam 'Chief' Kelly | enter 100107; visit 100107(712,955); talk Liam 'Chief' Kelly | $6.00, 70 SP, rep curam +30 |
| 2110203 | The' McKensie | Liam 'Chief' Kelly → Ian 'The' McKensie | talk Ian 'The' McKensie | $5.00, 60 SP, rep curam +30 |

#### curam · hub_curam_q · curam_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110202 | Chief Kelly's Test | Liam 'Chief' Kelly → Liam 'Chief' Kelly | enter 100304; visit 100304(869,1275); visit 100304(793,1423); visit 100304(800,1142); collect 52072 x1; collect 52074 x1; collect 52075 x1; collect 52076 x1; collect 52077 x1 | $8.00, 90 SP, rep curam +40 |
| 2110207 | The Cauldron | Ian 'The' McKensie → Ian 'The' McKensie | enter 100304; visit 100304(873,1276); visit 100304(880,1235); visit 100304(854,1102); deliver 52978 to Ian 'The' McKensie | $15.00, 200 SP, rep curam +80 |

#### curam · hub_curam_q · side

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110204 | Scare The Snitch | Maureen 'Ice Queen' Maher → Maureen 'Ice Queen' Maher | visit 100304(785,1418) | $6.00, 70 SP, rep curam +30 |
| 2110205 | Shutdown The Power | Maureen 'Ice Queen' Maher → Maureen 'Ice Queen' Maher | visit 100304(722,1173) | $6.50, 75 SP, rep curam +30 |
| 2110206 | City Prison Perimeter | McKenzie's Sacked Locksmith → McKenzie's Sacked Locksmith | visit 100304(706,1435) | $4.00, 50 SP, rep curam +20 |
| 2110208 | Prison Break | Liam 'Chief' Kelly → Liam 'Chief' Kelly | escort Accountant | $9.00, 100 SP, rep curam +40 |

#### curam · hub_dockside · pirates_bob

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110309 | Stuffed Parrots | Bilgepants Bob → Bilgepants Bob | visit 100322(-199,600); visit 100322(-51,619); visit 100322(60,640); visit 100322(300,633); visit 100322(201,687) | $3.00, 35 SP, rep pirates +25 |
| 2110310 | Rat Catcher | Bilgepants Bob → Bilgepants Bob | visit 100322(-270,699); visit 100322(-32,699); visit 100322(128,703); visit 100322(100,760); visit 100322(294,804); collect 54306 x5 | $3.00, 35 SP, rep pirates +25 |

#### curam · hub_dockside · pirates_booty

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110319 | Booty's Black Pearls | Captain Booty → Captain Booty | visit 100322(196,849); visit 100322(225,864); visit 100322(208,900); visit 100322(248,829); visit 100322(160,830); collect 54302 x5 | $7.00, 80 SP, rep pirates +50 |
| 2110320 | Booty's Crystal Skulls | Captain Booty → Captain Booty | visit 100322(-98,596); visit 100322(-230,682); visit 100322(-9,704); visit 100322(97,717); visit 100322(243,780); visit 100322(288,769); visit 100322(206,915); collect 54303 x7 | $9.00, 100 SP, rep pirates +60 |

#### curam · hub_dockside · pirates_dockside

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110303 | Humvees Ahoy! | Booty's Market Greeter → Quartermaster Hornswoggle | talk Quartermaster Hornswoggle | $1.00, 15 SP, rep pirates +15 |
| 2110304 | Speedboats Ahoy! | Booty's Outskirts Greeter → Quartermaster Hornswoggle | talk Quartermaster Hornswoggle | $1.00, 15 SP, rep pirates +15 |
| 2110305 | Walkers Ahoy! | Gateway Lookout → Quartermaster Hornswoggle | talk Quartermaster Hornswoggle | $1.00, 15 SP, rep pirates +15 |
| 2110306 | Pieces-Of-Eight | Quartermaster Hornswoggle → Quartermaster Hornswoggle | visit 100322(-198,696); visit 100322(22,694); visit 100322(166,757); collect 54304 x3 | $2.50, 30 SP, rep pirates +25 |
| 2110315 | Badship Booty Needs New Crew | Quartermaster Hornswoggle → Pirate Pier Lookout | talk Pirate Pier Lookout | $1.50, 20 SP, rep pirates +15 |
| 2110316 | Ahoy Badship Booty! | Pirate Pier Lookout → Captain Booty | talk Captain Booty | $2.00, 25 SP, rep pirates +20 |

#### curam · hub_dockside · pirates_duels

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110312 | Duelling The 'Dockside Dogs' | Dizzie Cutlass → Dizzie Cutlass | talk Moby Pick; win any x1; talk Code Buccaneer; win any x1; talk Lazaretto 'Hax'; win any x1 | $4.00, 50 SP, rep pirates +35 |
| 2110313 | Duelling The 'Bootytown Rats' | Dizzie Cutlass → Dizzie Cutlass | talk Lock Bust-aaar!; win any x1; talk Jack 'Hacker' Tar; win any x1; talk Long Code Silver; win any x1; talk RAM Pirate; win any x1 | $6.00, 70 SP, rep pirates +45 |

#### curam · hub_dockside · pirates_flag

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110307 | X Marks The Spot | Powder Monkey → Powder Monkey | visit 100322(-216,669); visit 100322(21,757); visit 100322(-149,633); collect 54309 x1; collect 54310 x1; collect 54311 x1 | $3.00, 35 SP, rep pirates +25 |
| 2110308 | Hoist The Flag | Powder Monkey → Powder Monkey | visit 100322(175,644) | $3.00, 35 SP, rep pirates +25 |

#### curam · hub_dockside · pirates_puzzle

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110321 | Row Boat Crew | Pirate 'Puzzle' → Pirate 'Puzzle' | ; collect 2149 x2 | $1.50, 20 SP, rep pirates +15 |
| 2110322 | Frigate's Crew | Pirate 'Puzzle' → Pirate 'Puzzle' | ; collect 2149 x12 | $5.00, 60 SP, rep pirates +35 |
| 2110323 | Mixed Blessings | Pirate 'Puzzle' → Pirate 'Puzzle' | ; collect 2194 x5; collect 2203 x5; collect 2200 x5 | $8.00, 90 SP, rep pirates +50 |

#### curam · hub_dockside · side

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2110311 | Grog Tasting | Harry Hogshead → Harry Hogshead | visit 100322(-285,604); deliver 54307 to Harry Hogshead | $1.50, 20 SP, rep pirates +15 |
| 2110314 | Captain's Salute | Master Gibbet → Master Gibbet | visit 100322(151,842); visit 100322(178,848); visit 100322(242,852); visit 100322(256,849); visit 100322(292,840) | $4.00, 50 SP, rep pirates +35 |
| 2110317 | Full Sail | Bos'n Chock → Bos'n Chock | visit 100322(206,905); visit 100322(206,913); visit 100322(196,849); visit 100322(242,932); visit 100322(206,919) | $6.00, 70 SP, rep pirates +45 |
| 2110318 | Sea Battle | Gunner Scuttle → Gunner Scuttle | visit 100322(208,899); visit 100322(208,899); visit 100322(202,910) | $6.00, 70 SP, rep pirates +45 |

#### curam · hub_stimato_p · grand_tournament

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2100001 | Enter The Tournament - Curam Challenger! | Samuel 'Big Sammy' Balboa → Master Of The Tournament | enter 100259; visit 100259(1745,-1537); talk Master Of The Tournament | $7.50, 40 SP, rep curam +25 |

#### lawford · Lawford · lawford_barton

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120009 | Urgent Delivery | Barton Pink → Dave 'Pics' Koslowski | deliver 1762 to Dave 'Pics' Koslowski | $1.50, 70 SP, rep lawford +15 |
| 2120010 | Pale As A Ghost | Dave 'Pics' Koslowski → Dave 'Pics' Koslowski | visit 100131(303,-2086); win lockcracker x1 | $1.50, 70 SP, rep lawford +15 |
| 2120011 | Stalkerazzi | Barton Pink → Barton Pink | talk Sergio 'Stalkerazzi' Pliskin; win any x1 | $2.40, 100 SP, rep lawford +20 |

#### lawford · Lawford · lawford_dechapelle

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120035 | Tenpin Machine | Member 22 → Member 22 | visit 100131(50,-1100); win codecracker x1 | $3.30, 130 SP, rep lawford +25 |

#### lawford · Lawford · lawford_gerli

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120012 | Barton Pink's Photos | Gerlinde 'Gerli' Friday → Gerlinde 'Gerli' Friday | enter 100174; visit 100174(-7,18); win codecracker x1 | $2.40, 100 SP, rep lawford +20 |
| 2120013 | Itchy Wig | Gerlinde 'Gerli' Friday → Gerlinde 'Gerli' Friday | visit 100131(303,-2086); visit 100131(290,-1496); win lockcracker x1 | $2.40, 100 SP, rep lawford +20 |

#### lawford · Lawford · lawford_hearts

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120116 | Britney's Heartache | Britney Smears → Britney Smears | win any x1 | $2.40, 100 SP, rep lawford +20 |
| 2120117 (daily) | Defending The Turf | Porter 'Southpaw' Andrews → Porter 'Southpaw' Andrews | win any x5 | $5.10, 190 SP, rep lawford +35 |

#### lawford · Lawford · lawford_lex

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120108 | Fake Chips | Alexandria 'Lex' Sharif → Alexandria 'Lex' Sharif | visit 100131(-54,-1028); win lockcracker x1 | $3.30, 130 SP, rep lawford +25, item 6018 |
| 2120109 | Full Deck | Alexandria 'Lex' Sharif → Alexandria 'Lex' Sharif | visit 100131(-53,-1022); visit 100131(56,-1236); visit 100131(-42,-1098); visit 100131(60,-1109); visit 100131(-47,-1232); visit 100131(341,-1354); visit 100131(379,-1505) | $4.20, 160 SP, rep lawford +30 |

#### lawford · Lawford · lawford_lopez

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120099 | A Lover's Scorn | Maria Lopez → Maria Lopez | talk Antonio Bandolero | $2.40, 100 SP, rep lawford +20 |
| 2120100 | The Earring | Maria Lopez → Maria Lopez | visit 100131(200,-1783); win lockcracker x1 | $2.40, 100 SP, rep lawford +20, item 1777 |
| 2120101 | A Lover's Heart | Maria Lopez → Esmeralda Lopez | win any x5 | $3.30, 130 SP, rep lawford +25 |
| 2120102 | The Speaking Clock | Esmeralda Lopez → Esmeralda Lopez | visit 100131(104,-1697); win lockcracker x1; win lockcracker x2; win interfacehacker x1 | $3.30, 130 SP, rep lawford +25 |

#### lawford · Lawford · lawford_lucywoo

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120024 | Watching The Detective | Lucy Woo → Lucy Woo | visit 100131(-54,-1028); win securityhacker x1; win securityhacker x2; win securityhacker x3 | $3.30, 130 SP, rep lawford +25 |
| 2120025 | Bootlegs | Lucy Woo → Lucy Woo | visit 100131(-49,-1089); visit 100131(-47,-1094) | $3.30, 130 SP, rep lawford +25 |

#### lawford · Lawford · lawford_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120001 | Welcome To Paradise City | Lilly Felon → Barton Pink | visit 100131(452,-2054); talk Barton Pink | $1.50, 70 SP, rep lawford +15 |
| 2120002 | A Solid Plan | Barton Pink → Barton Pink | visit 100131(487,-2133) | $1.50, 70 SP, rep lawford +15, item 11911 |
| 2120003 | Rescue The Camera | Barton Pink → Barton Pink | visit 100131(453,-2053); win lockcracker x1 | $1.50, 70 SP, rep lawford +15 |
| 2120004 | Hey Lilly | Barton Pink → Lilly Felon | - | $1.50, 70 SP, rep lawford +15 |
| 2120005 | The Trailer Flats | Lilly Felon → Mr. Smith | - | $1.50, 70 SP, rep lawford +15 |
| 2120006 | Mystery Man | Mr. Smith → Mr. Smith | visit 100131(400,-2059); win lockcracker x1 | $1.50, 70 SP, rep lawford +15, item 1755 |
| 2120007 | Meeting Ms. Smith | Mr. Smith → Ms. Smith | - | $1.50, 70 SP, rep lawford +15 |
| 2120008 | The Bowling Shoes | Ms. Smith → Ms. Smith | visit 100131(398,-2141); win codecracker x1 | $2.40, 100 SP, rep lawford +20 |
| 2120014 | Joey Fingers | Ms. Smith → Joey 'Fingers' Arakas | - | $2.40, 100 SP, rep lawford +20 |
| 2120015 | Bug Tanning | Joey 'Fingers' Arakas → Joey 'Fingers' Arakas | visit 100131(270,-2079); visit 100131(303,-2086) | $2.40, 100 SP, rep lawford +20 |
| 2120016 | Gilda Vamp | Joey 'Fingers' Arakas → Gilda Vamp | - | $2.40, 100 SP, rep lawford +20 |
| 2120017 | The Lawyer | Gilda Vamp → Gilda Vamp | enter 100080; talk Victoria Buckingham; visit 100080(8,21); win codecracker x1 | $2.40, 100 SP, rep lawford +20, item 1767 |
| 2120018 | Shuffling Over | Gilda Vamp → Elliot 'Shuffles' Silva | - | $2.40, 100 SP, rep lawford +20 |
| 2120019 | One Shady Bowler | Elliot 'Shuffles' Silva → Elliot 'Shuffles' Silva | visit 100131(240,-1988); win codecracker x1 | $2.40, 100 SP, rep lawford +20 |
| 2120020 | Dusty Devotee | Elliot 'Shuffles' Silva → Danielle 'Dusty' Springfield | - | $2.40, 100 SP, rep lawford +20 |
| 2120021 | Cleaning Service | Danielle 'Dusty' Springfield → Danielle 'Dusty' Springfield | enter 100051; visit 100051(-4,10); visit 100051(7,18); win codecracker x1 | $2.40, 100 SP, rep lawford +20 |
| 2120022 | Shuffling Back | Danielle 'Dusty' Springfield → Elliot 'Shuffles' Silva | - | $2.40, 100 SP, rep lawford +20 |
| 2120023 | A Quick Shuffle | Elliot 'Shuffles' Silva → Elliot 'Shuffles' Silva | visit 100131(192,-2019); win lockcracker x1 | $3.30, 130 SP, rep lawford +25 |
| 2120026 | Frank 'Craps' Castle | Elliot 'Shuffles' Silva → Frank 'Craps' Castle | - | $3.30, 130 SP, rep lawford +25 |
| 2120027 | Two Shady Bowlers | Frank 'Craps' Castle → Frank 'Craps' Castle | enter 100051; win interfacehacker x1; visit 100051(11,6) | $3.30, 130 SP, rep lawford +25 |
| 2120028 | Babysitting 'Junior' | Frank 'Craps' Castle → Peter 'Junior' McClusky | - | $3.30, 130 SP, rep lawford +25 |
| 2120029 | Where Is Hooker Harris? | Peter 'Junior' McClusky → Peter 'Junior' McClusky | enter 100221; visit 100221(34,12); visit 100221(45,12); visit 100221(44,24) | $3.30, 130 SP, rep lawford +25 |
| 2120030 | Finding Hooker Harris | Peter 'Junior' McClusky → Emily 'Einstein' DeChapelle | deliver 15353 to Emily 'Einstein' DeChapelle | $3.30, 130 SP, rep lawford +25 |
| 2120031 | The Gadget | Emily 'Einstein' DeChapelle → Emily 'Einstein' DeChapelle | visit 100131(192,-2019); win lockcracker x1 | $3.30, 130 SP, rep lawford +25, item 1760 |
| 2120032 | The Contraption | Emily 'Einstein' DeChapelle → Emily 'Einstein' DeChapelle | visit 100131(260,-1927); win interfacehacker x1 | $3.30, 130 SP, rep lawford +25 |
| 2120033 | Getting The Hook | Emily 'Einstein' DeChapelle → Frank 'Craps' Castle | deliver 15463 to Frank 'Craps' Castle | $3.30, 130 SP, rep lawford +25 |
| 2120034 | Rescue Hooker Harris | Frank 'Craps' Castle → Frank 'Craps' Castle | enter 100161; win lockcracker x1; talk Hooker Harris | $4.20, 160 SP, rep lawford +30, item 9965 |
| 2120036 | The Strip | Frank 'Craps' Castle → Mia 'Elvis' Vega | - | $4.20, 160 SP, rep lawford +30 |
| 2120037 | Helping Eddie | Mia 'Elvis' Vega → Eddie Moran | - | $4.20, 160 SP, rep lawford +30 |
| 2120038 | Lucky Underpants | Eddie Moran → Eddie Moran | visit 100131(206,-1784); visit 100131(-52,-1033); visit 100131(232,-2082) | $4.20, 160 SP, rep lawford +30, choice of 2 |
| 2120039 | Lucky Suit | Eddie Moran → Eddie Moran | enter 100207; win electricity x1; visit 100207(19,32); visit 100207(40,43) | $4.20, 160 SP, rep lawford +30 |
| 2120040 | Eightball | Eddie Moran → Will 'Eightball' Jackson | - | $4.20, 160 SP, rep lawford +30 |
| 2120041 | Eightball's Pinkies | Will 'Eightball' Jackson → Will 'Eightball' Jackson | visit 100131(102,-1505); visit 100131(104,-1330); visit 100131(-47,-1231); visit 100131(-122,-1542); visit 100131(290,-1494) | $4.20, 160 SP, rep lawford +30, item 15335 |
| 2120042 | Moving Up The Strip | Will 'Eightball' Jackson → Porter 'Southpaw' Andrews | - | $4.20, 160 SP, rep lawford +30 |
| 2120043 | The Autograph | Cyndy Hugs → Mick Haggard | visit 100131(-132,-1542); win securityhacker x1 | $4.20, 160 SP, rep lawford +30 |
| 2120044 | Mick Haggard's Shirt | Mick Haggard → Cyndy Hugs | deliver 8858 to Cyndy Hugs | $4.20, 160 SP, rep lawford +30 |
| 2120045 | Song In Progress | Cyndy Hugs → Cyndy Hugs | visit 100131(-122,-1540); win codecracker x1 | $4.20, 160 SP, rep lawford +30, item 8860 |
| 2120046 | Saul Barnum | Will 'Eightball' Jackson → Porter 'Southpaw' Andrews | - | $5.10, 190 SP, rep lawford +35 |
| 2120047 | Greenback's Croupiers | Porter 'Southpaw' Andrews → Porter 'Southpaw' Andrews | visit 100131(172,-1694); win electricity x1; win lockcracker x1 | $5.10, 190 SP, rep lawford +35 |
| 2120048 | Greenback's Rolling Bones | Porter 'Southpaw' Andrews → Porter 'Southpaw' Andrews | visit 100131(-129,-1540); visit 100131(-123,-1539); win electricity x1 | $5.10, 190 SP, rep lawford +35 |
| 2120049 | Greenback's Casino | Will 'Eightball' Jackson → Will 'Eightball' Jackson | visit 100131(95,-1507); win securityhacker x1; win lockcracker x1 | $5.10, 190 SP, rep lawford +35, item 12078 |
| 2120050 | Greenback's Ruin | Will 'Eightball' Jackson → Will 'Eightball' Jackson | visit 100131(-46,-1230); win codecracker x1; win codecracker x2 | $5.10, 190 SP, rep lawford +35 |
| 2120051 | A Duel With Eightball | Will 'Eightball' Jackson → Will 'Eightball' Jackson | talk Eightball's Duellist; win any x1 | $5.10, 190 SP, rep lawford +40, item 11306 |

#### lawford · Lawford · lawford_reds

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120103 | Bowling Takings | Shotgun Chavez → Shotgun Chavez | visit 100131(60,-1090); win lockcracker x1; win codecracker x1 | $3.30, 130 SP, rep lawford +25, item 8552 |
| 2120104 | Casino Takings | Cash Guevera → Cash Guevera | enter 100066; visit 100066(-21,8); win codecracker x1; win codecracker x2; win codecracker x3 | $4.20, 160 SP, rep lawford +30, item 8844 |
| 2120105 | Blockbuster Takings | Stick-up Castro → Stick-up Castro | visit 100131(394,-1402); win securityhacker x1; win codecracker x1 | $4.20, 160 SP, rep lawford +30, item 8866 |
| 2120106 | Deliver Us From Bandidos | Mel Mariachi → Mel Mariachi | enter 100174; talk Trainer LF; visit 100174(7,18); win codecracker x1 | $4.20, 160 SP, rep lawford +30, item 6019 |

#### lawford · Lawford · lawford_sprawl_jobs

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120120 | Comb The Desert | Cowgirl → Cowgirl | visit 100131(494,-2107); visit 100131(520,-2132); visit 100131(546,-2114) | $1.50, 70 SP, rep lawford +15, item 21414 |
| 2120121 | Repair The Bike | Ike the Bike → Ike the Bike | win electricity x1 | $1.50, 70 SP, rep lawford +15 |
| 2120122 | The Ol'Labouski | Walter Sobchak → Walter Sobchak | talk Ol'Labouski | $2.40, 100 SP, rep lawford +20 |
| 2120123 | Poke a Toy! | Cathy → Cathy | enter 100080; enter 100051; visit 100131(260,-1927) | $5.10, 190 SP, rep lawford +35, item 55013 |

#### lawford · Lawford · lawford_strip_jobs

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120107 | Rigged Dice | Nicola 'Cheats' Leeson → Nicola 'Cheats' Leeson | enter 100066; visit 100066(-21,18); visit 100066(-21,23) | $5.10, 190 SP, rep lawford +35 |
| 2120110 | Easy Money | Stinger Bell → Stinger Bell | visit 100131(260,-1927); win codecracker x1 | $2.40, 100 SP, rep lawford +20, item 1769 |
| 2120111 | The Stick-Up Crew | Oma 'Magpie' Little → Oma 'Magpie' Little | enter 100080; talk Victoria Buckingham; visit 100080(8,33) | $3.30, 130 SP, rep lawford +25 |
| 2120112 | Red In The Face | Jane Charity → Jane Charity | visit 100131(290,-1496); win electricity x1; win electricity x2; win electricity x3; win electricity x4; win electricity x5 | $4.20, 160 SP, rep lawford +30 |
| 2120113 | Dusty's Demo | Rex 'Raw' Shank → Rex 'Raw' Shank | visit 100131(-46,-1229); win electricity x1; win codecracker x1 | $4.20, 160 SP, rep lawford +30, item 12083 |
| 2120114 | Open Season | Dino 'Full Dec' Dillo → Dino 'Full Dec' Dillo | visit 100131(95,-1507); win electricity x1; win electricity x2; win electricity x3 | $5.10, 190 SP, rep lawford +35 |
| 2120115 | Golden Oldies | Edward 'Napstar' Fenning → Edward 'Napstar' Fenning | visit 100131(-48,-1093); win securityhacker x1; win codecracker x1 | $4.20, 160 SP, rep lawford +30, item 14710 |
| 2120124 | Belle's Angels | Belle Stimato HK → Belle Stimato HK | talk Queenie; win any x1; talk Sweets; win any x2; talk Doll; win any x3 | $4.20, 160 SP, rep lawford +30 |
| 2120125 | All Your City Are Belong To Us | Edward 'King' Fisk → Edward 'King' Fisk | visit 100131(58,-1222); visit 100131(-82,-1630); visit 100131(-41,-1745); visit 100131(135,-1338) | $4.20, 160 SP, rep lawford +30, item 21563 |
| 2120126 (daily) | The Martini Run | Matt 'Bard' Simpson → Matt 'Bard' Simpson | visit 100131(-44,-1757); visit 100131(59,-1233); visit 100131(372,-1498) | $4.20, 160 SP, rep lawford +30 |

#### lawford · Lawford · lawford_sugar

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120095 | Sugarbabe | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | win any x3 | $2.40, 100 SP, rep lawford +20 |
| 2120096 | Hipsters | Natalie 'Sugar' Coleman → Lauren Ralph | - | $2.40, 100 SP, rep lawford +20 |
| 2120097 | Hipsters Return | Lauren Ralph → Natalie 'Sugar' Coleman | deliver 5284 to Natalie 'Sugar' Coleman | $2.40, 100 SP, rep lawford +20 |
| 2120098 | Cherry Pie | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | enter 100051; visit 100051(-5,16) | $3.30, 130 SP, rep lawford +25, item 17842 |

#### lawford · Lawford · lawford_wave

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120127 | Have You Learned Your Lessons? | 'Handsome' Johnny Hansen → 'Handsome' Johnny Hansen | visit 100131(-55,-1032); visit 100131(60,-1232); visit 100131(-126,-1540); visit 100131(321,-1363); visit 100131(393,-1401) | $5.10, 190 SP, rep lawford +35 |
| 2120128 | Wave's 13 - Part I | Wave → Wave | talk Van Driver; deliver 26993 to Van Driver; win any x1 | $5.10, 190 SP, rep lawford +35, item 26356 |
| 2120129 | Wave's 13 - Part II | Wave → Wave | visit 100131(422,-1352); win lockcracker x1 | $5.10, 190 SP, rep lawford +35, item 26352 |
| 2120130 | Wave's 13 - Part III | Wave → Wave | visit 100131(101,-1507); visit 100131(103,-1330); visit 100131(-52,-1209); visit 100131(-85,-1621); visit 100131(323,-1362) | $5.10, 190 SP, rep lawford +35 |
| 2120131 | Wave's 13 - Part IV | Wave → Wave | talk Wave's Driver; win lockcracker x1 | $5.10, 190 SP, rep lawford +35 |
| 2120132 | Wave's 13 - Part V | Wave → The Plaza Man | deliver 26357 to The Plaza Man | $5.10, 190 SP, rep lawford +35 |

#### lawford · hub_curam_lawford_ij · lawford_hearts

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120118 | A Lover Of Science | Dr. Everett V. Scott → Dr. Everett V. Scott | win any x12 | $6.90, 250 SP, rep lawford +45 |
| 2120119 | Heart Of Gold | Nellie Young → Nellie Young | win any x10 | $6.00, 220 SP, rep lawford +40 |

#### lawford · hub_curam_lawford_ij · lawford_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120053 | The 'Good' Doctor | Daniel 'Danny Boy' Gardner → Dr. 'Pills' Donovan | enter 100208; talk Dr. 'Pills' Donovan | $6.00, 220 SP, rep lawford +40 |
| 2120054 | The 'Good' Doctor's Kitbag | Dr. 'Pills' Donovan → Dr. 'Pills' Donovan | visit 100208(-75,-51); win lockcracker x1 | $6.00, 220 SP, rep lawford +40, item 15822 |
| 2120055 | Masking Agent | Dr. 'Pills' Donovan → Daniel 'Danny Boy' Gardner | deliver 15827 to Daniel 'Danny Boy' Gardner | $6.00, 220 SP, rep lawford +40 |
| 2120056 | The Steroids Guy | Daniel 'Danny Boy' Gardner → Bill Jobs | deliver 15829 to Bill Jobs | $6.90, 250 SP, rep lawford +45 |
| 2120057 | Dope & Glory | Bill Jobs → Daniel 'Danny Boy' Gardner | visit 100208(-41,-824); win interfacehacker x1; visit 100208(-60,-832); win codecracker x1 | $6.90, 250 SP, rep lawford +45, item 16207 |
| 2120058 | Project HEROD | Bill Jobs → Bill Jobs | visit 100208(-60,-836); win lockcracker x1; win interfacehacker x1; win interfacehacker x2; win interfacehacker x3; win interfacehacker x4; win interfacehacker x5; win interfacehacker x6 | $6.90, 250 SP, rep lawford +45, item 31489 |
| 2120059 | Testing The Dogmeat | Daniel 'Danny Boy' Gardner → Daniel 'Danny Boy' Gardner | visit 100208(99,-167); visit 100208(114,-167) | $6.90, 250 SP, rep lawford +45 |

#### lawford · hub_curam_lawford_ij · lawford_sugar

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120060 | Sweet Connections | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | - | $6.00, 220 SP, rep lawford +40 |
| 2120061 | GPS Transmitter | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | visit 100208(107,-165); win securityhacker x1; win lockcracker x1 | $6.00, 220 SP, rep lawford +40, item 15777 |
| 2120062 | The Gardner's Lovenest | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | visit 100208(252,-614); win lockcracker x1; win codecracker x1; win interfacehacker x1 | $6.90, 250 SP, rep lawford +45, item 16596, item 16595 |
| 2120063 | Framing The Gardners | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | visit 100273(1433,-29); win lockcracker x1; visit 100273(698,242) | $7.80, 280 SP, rep lawford +50 |
| 2120064 | Nightclub Alibi | Natalie 'Sugar' Coleman → Natalie 'Sugar' Coleman | visit 100287(485,-897); win securityhacker x1; win electricity x1; win interfacehacker x1; win interfacehacker x2 | $8.70, 310 SP, rep lawford +40, item 23119 |

#### lawford · hub_curam_lawford_ij · lawford_tournament

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120052 | Tyler's Ticket | Tyler Urban → Benedetta 'Black Betty' D'Alimonte | - | $5.10, 190 SP, rep lawford +35 |

#### lawford · hub_lawford_hk_stimato_ij · lawford_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120065 | Costume Ball | Daniel 'Danny Boy' Gardner → Jolina 'Angel' Gardner | visit 100208(15,-676); win codecracker x1; enter 100274; visit 100274(728,-1403); win lockcracker x1 | $7.80, 280 SP, rep lawford +50, item 28873 |
| 2120066 | Charming Jonny Phoenix | Jolina 'Angel' Gardner → Jonny Phoenix | - | $7.80, 280 SP, rep lawford +50 |
| 2120067 | Jonny Phoenix's Wishes | Jonny Phoenix → Jonny Phoenix | escort Dream Triplet Anna; escort Dream Triplet Bianca; escort Dream Triplet Cindy; visit 100274(723,-1413); visit 100274(1175,-1405); visit 100274(1490,-1079) | $8.70, 310 SP, rep lawford +55 |
| 2120068 | Angel's Tip-Off | Jolina 'Angel' Gardner → Bud 'Confidential' Ellroy | - | $8.70, 310 SP, rep lawford +55 |
| 2120069 | Casino Schedule | Bud 'Confidential' Ellroy → Bud 'Confidential' Ellroy | visit 100274(766,-1729); win lockcracker x1; win securityhacker x1 | $8.70, 310 SP, rep lawford +55, item 31773 |

#### lawford · hub_lawford_hk_stimato_ij · lawford_westside

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120071 | Trashy Credentials | Hunter 'Jess' Thomson → Hunter 'Jess' Thomson | visit 100274(1151,-1405); visit 100274(896,-1784); win lockcracker x1 | $8.70, 310 SP, rep lawford +55 |
| 2120072 | The Bugman's Test | Guy Foley → Guy Foley | win securityhacker x1 | $8.70, 310 SP, rep lawford +55 |
| 2120073 | The Studio Tour | Arnold Reagan Jr → Arnold Reagan Jr | visit 100274(743,-1393); visit 100274(732,-1413); visit 100274(877,-1200); visit 100274(744,-1719); visit 100274(1163,-1409); visit 100274(1473,-1087); visit 100274(894,-1770); visit 100274(1520,-1476) | $7.80, 280 SP, rep lawford +50 |
| 2120074 | The Lost Script | Wayne 'Fanboy' Beavis → Wayne 'Fanboy' Beavis | visit 100274(734,-1401); visit 100274(879,-1166); visit 100274(1157,-1405); visit 100274(898,-1770); visit 100274(1340,-1357) | $7.80, 280 SP, rep lawford +50, item 30349 |

#### lawford · hub_lawford_hk_stimato_ij · lawford_westside_daily

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120070 (daily) | Playing Paparazzi | Hunter 'Jess' Thomson → Hunter 'Jess' Thomson | visit 100274(1169,-1405); visit 100274(732,-1395); visit 100274(1465,-1087); visit 100274(876,-1199); visit 100274(766,-1731); visit 100274(896,-1768); visit 100274(1336,-1357) | $8.70, 310 SP, rep lawford +55 |

#### lawford · hub_lawford_hk_stimato_ij · lawford_westside_hearts

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120075 | Vote Me! | Arnold Reagan Jr → Arnold Reagan Jr | win any x12 | $8.70, 310 SP, rep lawford +55 |
| 2120076 | Movie Star | Elsie Boerwinkle → Elsie Boerwinkle | win any x10 | $7.80, 280 SP, rep lawford +50 |
| 2120077 (daily) | Paradise City's Next Top Model | Jack 'Showtime' Palooka → Jack 'Showtime' Palooka | win any x5 | $7.80, 280 SP, rep lawford +50 |

#### lawford · hub_lawford_q · lawford_casino_daily

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120093 (daily) | Get The Passwords | Sammy 'Ninja' → Sammy 'Ninja' | visit 100093(-791,-1474); win interfacehacker x1 | $10.50, 370 SP, rep lawford +65 |
| 2120094 (daily) | Slots Of Kings | Sammy 'Ninja' → Sammy 'Ninja' | visit 100093(-798,-1471); win codecracker x1 | $10.50, 370 SP, rep lawford +65 |

#### lawford · hub_lawford_q · lawford_george

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120086 | Watching The Lawyers | Tamara Crown → Tamara Crown | visit 100287(669,-930); visit 100287(696,-940) | $9.60, 340 SP, rep lawford +60 |
| 2120087 | The Firm | Tamara Crown → Tamara Crown | win interfacehacker x1; win interfacehacker x2; win interfacehacker x3; visit 100287(669,-930); visit 100287(670,-929); visit 100287(669,-930); visit 100287(670,-930) | $10.50, 370 SP, rep lawford +65 |
| 2120088 | Intercept The Comms | Tamara Crown → Tamara Crown | visit 100287(746,-939); win electricity x1 | $10.50, 370 SP, rep lawford +65 |
| 2120089 | A Bounty On George's Head | Tamara Crown → Tamara Crown | visit 100093(-782,-1485); visit 100093(-417,-1570); visit 100287(1087,-573); visit 100287(485,-897); visit 100131(111,-1503) | $10.50, 370 SP, rep lawford +65 |
| 2120090 | Gentleman George's Envoy | Gentleman' George Martin → Enrica Baritone | enter 100259; talk Enrica Baritone | $10.50, 370 SP, rep lawford +40 |

#### lawford · hub_lawford_q · lawford_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120078 | Chrissy's Headquarters | Bud 'Confidential' Ellroy → Gentleman' George Martin | enter 100093; talk Gentleman' George Martin | $9.60, 340 SP, rep lawford +60 |
| 2120079 | The Casino Royale Plan | Gentleman' George Martin → Gentleman' George Martin | visit 100093(-791,-1474); win codecracker x1; visit 100093(-798,-1471); win codecracker x2 | $9.60, 340 SP, rep lawford +60 |
| 2120080 | Chrissy | Gentleman' George Martin → Christine 'Chrissy' Lawford | enter 100221; talk Christine 'Chrissy' Lawford | $9.60, 340 SP, rep lawford +60 |
| 2120081 | Art Lawford's Paintings | Christine 'Chrissy' Lawford → Ms. Smith | visit 100287(1264,-356); win interfacehacker x1; win any x1; win any x2; win any x3; win any x4; win any x5; win any x6 | $10.50, 370 SP, rep lawford +65 |
| 2120082 | Spying For Chrissy | Christine 'Chrissy' Lawford → Christine 'Chrissy' Lawford | visit 100287(1089,-563); visit 100287(1089,-583); visit 100287(669,-173); visit 100287(1107,-84) | $10.50, 370 SP, rep lawford +65 |
| 2120083 | The Rat Pack | Bud 'Confidential' Ellroy → Bud 'Confidential' Ellroy | talk Frankie Sylvester; win any x1; talk Dean Barton; win any x2; talk Sonny Prince Jr.; win any x3 | $10.50, 370 SP, rep lawford +65 |
| 2120084 | Chrissy's Revenge | Christine 'Chrissy' Lawford → Christine 'Chrissy' Lawford | visit 100093(-802,-1470); win securityhacker x1; win codecracker x1; talk Chrissy's Henchwoman | $11.40, 400 SP, rep lawford +60, item 12399 |
| 2120085 | Chrissy's Envoy | Christine 'Chrissy' Lawford → Ian 'The' McKensie | enter 100107; talk Ian 'The' McKensie | $11.40, 400 SP, rep lawford +80 |

#### lawford · hub_lawford_q · lawford_stone

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2120091 | Stone Challenges All Warriors | David Stone → David Stone | win any x1; win any x2; win any x3; win any x4; win any x5 | $10.50, 370 SP, rep lawford +65 |
| 2120092 | Stone Challenges All Goodfellas | David Stone → David Stone | win any x1; win any x2; win any x3; win any x4; win any x5 | $10.50, 370 SP, rep lawford +65 |

#### shared · hub_stimato_p · grand_tournament

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2100010 | The Curam Contest | Master Of The Tournament → Master Of The Tournament | visit 100259(1763,-1511); visit 100259(1694,-1564); visit 100259(1803,-1568); collect 33884 x3 | $10.00, 80 SP |
| 2100011 | The Stimato Contest | Master Of The Tournament → Stimato Referee | visit 100259(1719,-1410); deliver 33774 to Stimato Referee | $10.00, 80 SP |
| 2100012 | The Lawford Contest | Master Of The Tournament → Lawford Referee | visit 100259(1748,-1516); visit 100259(1707,-1533); visit 100259(1707,-1559); visit 100259(1738,-1576) | $10.00, 80 SP |
| 2100020 | The Tournament Final | Master Of The Tournament → Master Of The Tournament | visit 100259(1841,-1464) | $50.00, 250 SP, item 51078 |

#### stimato · Stimato · side

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131001 | The Duellist | Ernesto 'Guppy' Gallo → Ernesto 'Guppy' Gallo | talk Harlequin; win any x1 | $2.00, 60 SP, rep stimato +11 |
| 2131002 | La Postina | Roxanne 'Letters' Amoretti → Roxanne 'Letters' Amoretti | visit 100133(2270,-534); deliver 26119 to Roxanne 'Letters' Amoretti | $2.00, 60 SP, rep stimato +11 |
| 2131003 | Cross The Water | Roxanne 'Letters' Amoretti → Fabio 'Flatfoot' Fausto | deliver 26120 to Fabio 'Flatfoot' Fausto | $2.00, 60 SP, rep stimato +11 |
| 2131004 | Amore | Roxanne 'Letters' Amoretti → Roxanne 'Letters' Amoretti | ; collect 2203 x1 | $2.00, 60 SP, rep stimato +11 |
| 2131005 | Boardwalk Bullies | Marlon 'One Coin' Fandango → Marlon 'One Coin' Fandango | talk Sore Thumbs; win any x1; talk Trigger Happy; win any x1; talk Button Masher; win any x1 | $3.37, 90 SP, rep stimato +14 |
| 2131006 | The Fortune-Telling Machine | Jimmy 'Tilt' Tycho → Jimmy 'Tilt' Tycho | visit 100133(2200,-149) | $3.37, 90 SP, rep stimato +14 |
| 2131007 | The Widowmaker | 'Black' Sophia Moreno → 'Black' Sophia Moreno | visit 100133(1506,-583) | $9.00, 180 SP, rep stimato +23 |
| 2131008 | Fine Wines | Bepi Bacchus → Bepi Bacchus | visit 100133(2321,-550); visit 100133(2016,-187); visit 100133(1733,-315); collect 26323 x1; collect 26324 x1; collect 26325 x1 | $3.37, 90 SP, rep stimato +14 |
| 2131015 | No Joking Matter | Maurizio 'Jokes' Pacini → Maurizio 'Jokes' Pacini | visit 100133(1950,-154) | $5.00, 120 SP, rep stimato +17 |
| 2131017 | Repair The Bike | Ike the Bike → Ike the Bike | win electricity x1 | $2.00, 60 SP, rep stimato +11 |
| 2131019 | Ice Cream Wars - Part II | Vitto 'Cones' Corlione → Vitto 'Cones' Corlione | visit 100133(2061,-72) | $5.00, 120 SP, rep stimato +17 |
| 2131021 | The Escaplogist's Contraption | Mulan Rouge → Mulan Rouge | visit 100133(1950,-154) | $6.87, 150 SP, rep stimato +20 |
| 2131022 | Have You Learned Your Lessons? | Tito 'Carousel' Grimaldi → Tito 'Carousel' Grimaldi | visit 100133(2091,-99); visit 100133(2169,-140); visit 100133(2041,-163); visit 100133(2007,-112); visit 100133(2100,-260) | $2.00, 60 SP, rep stimato +11 |
| 2131023 | The Beachcomber | Samuel 'Big Sammy' Balboa → Samuel 'Big Sammy' Balboa | visit 100133(2096,-70); collect 23111 x1 | $5.00, 120 SP, rep stimato +17 |
| 2131024 | We're Jamming! | Samuel 'Big Sammy' Balboa → Samuel 'Big Sammy' Balboa | visit 100133(2129,-119); collect 23000 x1; collect 23001 x1; collect 23002 x1; collect 23003 x1 | $5.00, 120 SP, rep stimato +17 |
| 2131025 | Vinnie's Sundae | Maria DeAngelis → Maria DeAngelis | visit 100133(1702,-536); collect 23120 x1 | $6.87, 150 SP, rep stimato +20 |
| 2131026 | Holy Order | Dean Calosso → Dean Calosso | visit 100133(1674,-274) | $6.87, 150 SP, rep stimato +20 |
| 2131028 | The Long Walk | Sister Venus Ciccone → Sister Venus Ciccone | talk Father Virgil | $6.87, 150 SP, rep stimato +20 |
| 2131036 | Wrecking Crew | 'Big' Vito Daniele → 'Big' Vito Daniele | ; collect 2203 x5 | $11.37, 210 SP, rep stimato +26 |
| 2131040 | Fisher Of Men | Sister 'Theresa' Fidanza → Sister 'Theresa' Fidanza | ; collect 2201 x5 | $9.00, 180 SP, rep stimato +23 |
| 2131041 | Matchmaker | Kim 'Pixie' Gallagher → Kim 'Pixie' Gallagher | ; collect 2203 x10 | $6.87, 150 SP, rep stimato +20 |
| 2131049 | Foxy Hunting | Gia 'Foxy' Volpone → Gia 'Foxy' Volpone | talk Pickpocket; win any x1; deliver 50515 to Gia 'Foxy' Volpone | $14.00, 240 SP, rep stimato +29 |
| 2131050 | Foxy Mind | Gia 'Foxy' Volpone → Gia 'Foxy' Volpone | ; collect 2199 x10; collect 2198 x10 | $16.87, 270 SP, rep stimato +32 |

#### stimato · Stimato · stimato_angelo

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131009 | Summoning 'Lil Angelo | Gloria Rocco → Joseph 'Joey' Rocco | - | $1.12, 30 SP, rep stimato +7 |
| 2131010 | Forgotten 'Lil Angelo | Joseph 'Joey' Rocco → Joseph 'Joey' Rocco | visit 100133(2132,-180) | $3.37, 90 SP, rep stimato +14 |
| 2131011 | The King Of Comedy | Joseph 'Joey' Rocco → Maurizio 'Jokes' Pacini | - | $1.12, 30 SP, rep stimato +7 |
| 2131012 | Back To Joey | Maurizio 'Jokes' Pacini → Joseph 'Joey' Rocco | deliver 26122 to Joseph 'Joey' Rocco | $5.00, 120 SP, rep stimato +17 |
| 2131013 | Seeking 'Lil Angelo | Joseph 'Joey' Rocco → Joseph 'Joey' Rocco | visit 100133(2065,-205) | $5.00, 120 SP, rep stimato +17 |
| 2131014 | Rescuing 'Lil Angelo | Joseph 'Joey' Rocco → Joseph 'Joey' Rocco | talk Lil Angelo Rocco | $6.87, 150 SP, rep stimato +20 |

#### stimato · Stimato · stimato_gamona

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131060 | Gamona Quest I | Gamona Man → Gamona Man | visit 100133(2302,-574); deliver 28064 to Gamona Man | $3.37, 90 SP, rep stimato +14 |
| 2131061 | Gamona Quest II | Gamona Man → Gamona Man | visit 100133(1528,-702); deliver 28065 to Gamona Man | $5.00, 120 SP, rep stimato +17 |
| 2131066 | Gamona Quest VII | Gamona Lady → Gamona Lady | visit 100133(1585,218); deliver 28069 to Gamona Lady | $16.87, 270 SP, rep stimato +32 |

#### stimato · Stimato · stimato_jazz

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131037 | Home Advantage | Jacomo 'Jazz' Palumberi → Jacomo 'Jazz' Palumberi | visit 100133(1567,123); visit 100133(1640,151); visit 100133(1735,120) | $9.00, 180 SP, rep stimato +23 |
| 2131038 | Vito's Little Book Of Debtors | Jacomo 'Jazz' Palumberi → Jacomo 'Jazz' Palumberi | visit 100133(1583,-57); collect 23118 x1 | $11.37, 210 SP, rep stimato +26 |

#### stimato · Stimato · stimato_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2130001 | Welcome To Paradise City | Olivia 'Kisses' Fidanza → Marlin 'Old Man' Garupa | - | $0.29, 10 SP, rep stimato +4 |
| 2130002 | A Solid Plan | Marlin 'Old Man' Garupa → Marlin 'Old Man' Garupa | deliver 11911 to Marlin 'Old Man' Garupa | $0.87, 30 SP, rep stimato +8 |
| 2130003 | The Old Man And The Sea | Marlin 'Old Man' Garupa → Marlin 'Old Man' Garupa | visit 100133(2344,-621); deliver 11887 to Marlin 'Old Man' Garupa | $0.87, 30 SP, rep stimato +8 |
| 2130004 | Back to Base | Marlin 'Old Man' Garupa → Olivia 'Kisses' Fidanza | - | $0.29, 10 SP, rep stimato +4 |
| 2130005 | Livia 'Mama' DeAngelis | Olivia 'Kisses' Fidanza → Livia 'Mama' DeAngelis | - | $0.29, 10 SP, rep stimato +4 |
| 2130006 | Vinnie's Chowder | Livia 'Mama' DeAngelis → Livia 'Mama' DeAngelis | visit 100133(2306,-552); deliver 23106 to Livia 'Mama' DeAngelis | $2.00, 60 SP, rep stimato +11 |
| 2130007 | More Kisses | Livia 'Mama' DeAngelis → Olivia 'Kisses' Fidanza | - | $0.66, 20 SP, rep stimato +5 |
| 2130008 | Nosey Ferella | Olivia 'Kisses' Fidanza → Roberto 'Nose' Ferella | - | $0.66, 20 SP, rep stimato +5 |
| 2130009 | The Smuggler | Roberto 'Nose' Ferella → Roberto 'Nose' Ferella | visit 100133(2395,-649); deliver 23104 to Roberto 'Nose' Ferella | $2.00, 60 SP, rep stimato +11 |
| 2130010 | A Message For Paulie | Roberto 'Nose' Ferella → Paolo 'Paulie' DiNero | deliver 26121 to Paolo 'Paulie' DiNero | $2.00, 60 SP, rep stimato +11 |
| 2130011 | Penny Pinching | Paolo 'Paulie' DiNero → Paolo 'Paulie' DiNero | visit 100133(2200,-149) | $3.37, 90 SP, rep stimato +14 |
| 2130012 | Box Office Hit | Jackie 'Moo' LaMotta → Jackie 'Moo' LaMotta | visit 100133(1950,-154) | $3.37, 90 SP, rep stimato +14 |
| 2130013 | The Fence | Uncle Fabrizio → Uncle Fabrizio | visit 100133(2019,-98); collect 23124 x1; collect 23125 x1; collect 23126 x1 | $3.37, 90 SP, rep stimato +14 |
| 2130015 | Pay Your Respects To Pacini | Speakeasy' Mancini → Savio 'Sal' Pacini | - | $1.12, 30 SP, rep stimato +7 |
| 2130016 | Sal Pacini's Test | Savio 'Sal' Pacini → Savio 'Sal' Pacini | visit 100133(1804,-432); deliver 23119 to Savio 'Sal' Pacini; deliver 23136 to Savio 'Sal' Pacini | $5.00, 120 SP, rep stimato +17 |
| 2130017 | Sal's Big Sister | Savio 'Sal' Pacini → Carlita Pacini | - | $1.66, 40 SP, rep stimato +8 |
| 2130018 | Against The Odds | Carlita Pacini → Carlita Pacini | visit 100133(1583,-57); visit 100133(1534,145); visit 100133(1724,-66); collect 23133 x1; collect 23134 x1; collect 23135 x1 | $5.00, 120 SP, rep stimato +17 |
| 2130019 | Back To Sal | Carlita Pacini → Savio 'Sal' Pacini | deliver 26116 to Savio 'Sal' Pacini | $5.00, 120 SP, rep stimato +17 |
| 2130020 | DiNero's Scam | Savio 'Sal' Pacini → Carlita Pacini | deliver 46796 to Carlita Pacini | $5.00, 120 SP, rep stimato +17 |
| 2130021 | Pitch Black | Carlita Pacini → Carlita Pacini | visit 100133(1567,123) | $6.87, 150 SP, rep stimato +20 |
| 2130022 | Scam Foiled | Carlita Pacini → Savio 'Sal' Pacini | - | $2.29, 50 SP, rep stimato +10 |
| 2130023 | Smashing DiNero's Antiques | Savio 'Sal' Pacini → Savio 'Sal' Pacini | visit 100133(1516,-658) | $6.87, 150 SP, rep stimato +20 |
| 2130024 | The Rose Window | Savio 'Sal' Pacini → Savio 'Sal' Pacini | visit 100133(1696,-293); visit 100133(1744,-313); visit 100133(1811,-316); visit 100133(1687,-344); visit 100133(1751,-477); visit 100133(1605,-556) | $6.87, 150 SP, rep stimato +20 |
| 2130025 | The Frame Of The Rose | Savio 'Sal' Pacini → Savio 'Sal' Pacini | visit 100133(1598,-760); deliver 23137 to Restorer | $9.00, 180 SP, rep stimato +23 |
| 2130026 | Helping Out Vito | Savio 'Sal' Pacini → 'Big' Vito Daniele | - | $3.00, 60 SP, rep stimato +11 |
| 2130027 | Big Vito's Thanks To Sal | 'Big' Vito Daniele → Savio 'Sal' Pacini | - | $3.00, 60 SP, rep stimato +11 |
| 2130028 | Sister Fidanza | Savio 'Sal' Pacini → Sister 'Theresa' Fidanza | - | $3.00, 60 SP, rep stimato +11 |
| 2130029 | The Anchovy Connection | Sister 'Theresa' Fidanza → Sister 'Theresa' Fidanza | visit 100133(1804,-432); visit 100133(1795,-355) | $9.00, 180 SP, rep stimato +23 |
| 2130030 | Fidanza's Plea To Sal | Sister 'Theresa' Fidanza → Savio 'Sal' Pacini | deliver 26176 to Savio 'Sal' Pacini | $9.00, 180 SP, rep stimato +23 |
| 2130031 | Offer Help To Forgetful Frank | Savio 'Sal' Pacini → Franco 'Forgetful Frank' Franzetti | - | $3.79, 70 SP, rep stimato +13 |
| 2130032 | Veretti's Ashes | Franco 'Forgetful Frank' Franzetti → Franco 'Forgetful Frank' Franzetti | visit 100133(1674,-274); deliver 23116 to Franco 'Forgetful Frank' Franzetti | $11.37, 210 SP, rep stimato +26 |
| 2130033 | Field Of Dreams | Franco 'Forgetful Frank' Franzetti → Franco 'Forgetful Frank' Franzetti | visit 100133(1567,123); visit 100133(1687,138) | $11.37, 210 SP, rep stimato +26 |
| 2130034 | Flowers For Judy | Franco 'Forgetful Frank' Franzetti → Guiliana 'Judy' Baritone | deliver 26124 to Guiliana 'Judy' Baritone | $11.37, 210 SP, rep stimato +26 |
| 2130035 | Daddy's Little Brat | Guiliana 'Judy' Baritone → Guiliana 'Judy' Baritone | visit 100133(1702,-536); deliver 23141 to Guiliana 'Judy' Baritone | $11.37, 210 SP, rep stimato +26 |
| 2130036 | Daddy's Little Girl | Guiliana 'Judy' Baritone → Guiliana 'Judy' Baritone | visit 100133(1516,-658) | $14.00, 240 SP, rep stimato +29 |
| 2130037 | Daddy's Old Pal | Guiliana 'Judy' Baritone → Savio 'Sal' Pacini | deliver 26125 to Savio 'Sal' Pacini | $14.00, 240 SP, rep stimato +29 |
| 2130038 | A Duel With Sal Pacini | Savio 'Sal' Pacini → Savio 'Sal' Pacini | talk Sal's Duellist; win any x1 | $14.00, 240 SP, rep stimato +29 |
| 2130039 | Go To The Tournament - Stimato Challenger! | Savio 'Sal' Pacini → Fredo 'Lounger' DiNero | talk Sal's Driver | $14.00, 240 SP, rep stimato +29 |

#### stimato · Stimato · stimato_procession

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131027 | Crashing The Procession - Part I | Brutus 'Bambino' Leone → Brutus 'Bambino' Leone | talk Captain McCarthy; visit 100133(1773,-479); visit 100133(1746,-508); visit 100133(1800,-473); talk Captain McCarthy; collect 26878 x1; collect 26879 x1; collect 26880 x1 | $9.00, 180 SP, rep stimato +23 |
| 2131029 | Crashing The Procession - Part II | Brutus 'Bambino' Leone → Brutus 'Bambino' Leone | visit 100133(1605,-556); visit 100133(1625,-605); visit 100133(1559,-561) | $9.00, 180 SP, rep stimato +23 |
| 2131030 | Crashing The Procession - Part III | Brutus 'Bambino' Leone → Brutus 'Bambino' Leone | visit 100133(1647,-592); deliver 26126 to Brutus 'Bambino' Leone | $9.00, 180 SP, rep stimato +23 |
| 2131031 | Crashing The Procession - Part IV | Brutus 'Bambino' Leone → Brutus 'Bambino' Leone | visit 100133(1538,34); visit 100133(1631,-50); visit 100133(1693,-198); visit 100133(1780,-278); visit 100133(1700,-494) | $11.37, 210 SP, rep stimato +26 |

#### stimato · Stimato · stimato_vito

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131033 | The Whole Lot | 'Big' Vito Daniele → Delivery Man | visit 100133(1516,-658) | $11.37, 210 SP, rep stimato +26 |
| 2131034 | Back To Vito | Delivery Man → 'Big' Vito Daniele | - | $3.79, 70 SP, rep stimato +13 |
| 2131035 | The Debt Collector | 'Big' Vito Daniele → 'Big' Vito Daniele | visit 100133(1713,-377) | $11.37, 210 SP, rep stimato +26 |

#### stimato · hub_curam_lawford_stimato_lmn · daily

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131055 (daily) | Fresh Scandals | 'Mudraker' Papini → 'Mudraker' Papini | visit 100287(1060,-599); visit 100287(1110,-540); visit 100287(1050,-529); collect 50793 x3 | $10.00, 150 SP, rep stimato +17 |
| 2131056 (daily) | Man On The Street | 'Mudraker' Papini → 'Mudraker' Papini | ; collect 2203 x9; collect 2194 x9; collect 2200 x9 | $11.68, 165 SP, rep stimato +19 |
| 2131057 (daily) | The Poster Campaign | Tiziano 'Tiny Tim' Mazzanti → Tiziano 'Tiny Tim' Mazzanti | visit 100287(973,-161); visit 100287(944,-85); visit 100287(1019,-229) | $11.68, 165 SP, rep stimato +19 |

#### stimato · hub_curam_lawford_stimato_lmn · side

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131016 | The Exorcist | Father Antonio → Father Antonio | visit 100133(2065,-205); collect 23142 x1; collect 23143 x1 | $5.00, 120 SP, rep stimato +17 |
| 2131018 | Ice Cream Wars - Part I | Frankie 'Scoops' Sarpico → Frankie 'Scoops' Sarpico | visit 100133(2100,-313) | $3.37, 90 SP, rep stimato +14 |
| 2131020 | The Balloonist | Fabulous' Voudini → Fabulous' Voudini | visit 100133(2078,-138) | $5.00, 120 SP, rep stimato +17 |
| 2131042 | The Flock | Father Antonio → Father Antonio | ; collect 2203 x3 | $5.00, 120 SP, rep stimato +17 |
| 2131053 | Vinnie's Relish | Livia 'Mama' DeAngelis → Livia 'Mama' DeAngelis | visit 100287(1252,-590); visit 100287(1250,-791); visit 100287(1275,-295); visit 100287(862,-894); visit 100287(574,-914); collect 50509 x1 | $20.00, 300 SP, rep stimato +35 |
| 2131054 | Vinnie's Friends | Livia 'Mama' DeAngelis → Livia 'Mama' DeAngelis | ; collect 2201 x10; collect 2202 x10 | $20.00, 300 SP, rep stimato +35 |
| 2131058 | Stiletto Challenges All Warriors | Stiletto' Spillane → Stiletto' Spillane | win any x5 | $23.37, 330 SP, rep stimato +38 |
| 2131059 | Stiletto Challenges All Associates | Stiletto' Spillane → Stiletto' Spillane | win any x5 | $23.37, 330 SP, rep stimato +38 |

#### stimato · hub_curam_lawford_stimato_lmn · stimato_dante

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131051 | Heat | Dante Pacini → Dante Pacini | visit 100287(1086,-85); talk Dante's Henchman | $27.00, 360 SP, rep stimato +41 |
| 2131052 | DiNero's Redemption | Dante Pacini → Dante Pacini | visit 100133(1713,-377); win interfacehacker x1; talk Paolo 'Paulie' DiNero | $27.00, 360 SP, rep stimato +41 |

#### stimato · hub_curam_lawford_stimato_lmn · stimato_gamona

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131062 | Gamona Quest III | Gamona Man → Gamona Lady | - | $2.29, 50 SP, rep stimato +10 |
| 2131063 | Gamona Quest IV | Gamona Lady → Gamona Lady | visit 100287(513,-642); deliver 28066 to Gamona Lady | $9.00, 180 SP, rep stimato +23 |

#### stimato · hub_curam_lawford_stimato_lmn · stimato_jazz

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131039 | Berlusconti's Tip-Off | Jacomo 'Jazz' Palumberi → Jacomo 'Jazz' Palumberi | visit 100287(1308,-587); deliver 50536 to Jacomo 'Jazz' Palumberi | $20.00, 300 SP, rep stimato +35 |

#### stimato · hub_curam_lawford_stimato_lmn · stimato_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2130048 | The Don's Wife | Pasquale 'Junior' Verretti → Enrica Baritone | deliver 34920 to Enrica Baritone | $20.00, 300 SP, rep stimato +35 |
| 2130049 | The Property Deal | Tiziano 'Tiny Tim' Mazzanti → Tiziano 'Tiny Tim' Mazzanti | visit 100287(1087,-574); deliver 44075 to Tiziano 'Tiny Tim' Mazzanti | $20.00, 300 SP, rep stimato +35 |
| 2130050 | Quiz The Official | Tiziano 'Tiny Tim' Mazzanti → Tiziano 'Tiny Tim' Mazzanti | talk City Official; win any x1 | $20.00, 300 SP, rep stimato +35 |
| 2130051 | Spying For The Boss | Enrica Baritone → Enrica Baritone | visit 100287(1019,-504); visit 100287(1136,-504); visit 100287(1019,-610); visit 100287(1136,-610) | $23.37, 330 SP, rep stimato +38 |
| 2130052 | Trash The Offices | Tiziano 'Tiny Tim' Mazzanti → Enrica Baritone | visit 100287(677,-929); visit 100287(762,-929) | $23.37, 330 SP, rep stimato +38 |
| 2130053 | Paradise City's Most Wanted | Tiziano 'Tiny Tim' Mazzanti → Tiziano 'Tiny Tim' Mazzanti | visit 100287(1128,-406); visit 100287(1417,-406); visit 100287(1415,-766); visit 100287(1128,-767); visit 100287(1128,-229) | $23.37, 330 SP, rep stimato +38 |

#### stimato · hub_curam_lawford_stimato_lmn · stimato_procession

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131032 | Crashing The Procession - Part V | Brutus 'Bambino' Leone → The Plaza Man | - | $3.79, 70 SP, rep stimato +13 |

#### stimato · hub_curam_stimato_hk · side

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131043 | The Three Widows' Wishes | Widow 'Moe' Pavese → Widow 'Moe' Pavese | visit 100273(1108,242); visit 100273(1083,249); visit 100273(1119,224); visit 100273(1026,86); visit 100273(1058,72); visit 100273(1010,94); visit 100273(1429,-21); visit 100273(1415,-30); visit 100273(1440,1); collect 31989 x3; collect 31992 x3; collect 31995 x3 | $16.87, 270 SP, rep stimato +32 |
| 2131044 | The Clothesline Raider | Bootleg' Lazlo → Bootleg' Lazlo | visit 100273(1132,312); visit 100273(1190,274); visit 100273(1182,174); visit 100273(1335,119); collect 34412 x4 | $16.87, 270 SP, rep stimato +32 |
| 2131045 | The Fountain | Lizzie Creo → Lizzie Creo | visit 100273(998,327); visit 100133(1643,-404); visit 100287(1075,-549); collect 34400 x3 | $16.87, 270 SP, rep stimato +32 |
| 2131046 | The Relic | Father Petrelli → Father Petrelli | visit 100273(1429,-21) | $20.00, 300 SP, rep stimato +35 |
| 2131047 | Just Cause | Benedetta 'Black Betty' D'Alimonte → Benedetta 'Black Betty' D'Alimonte | ; collect 2203 x5 | $14.00, 240 SP, rep stimato +29 |
| 2131048 | Rallying Call | Sacco Franzetti → Sacco Franzetti | ; collect 2203 x10; collect 2194 x10 | $20.00, 300 SP, rep stimato +35 |

#### stimato · hub_curam_stimato_hk · stimato_gamona

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131064 | Gamona Quest V | Gamona Lady → Gamona Lady | visit 100273(1148,414); deliver 28067 to Gamona Lady | $11.37, 210 SP, rep stimato +26 |

#### stimato · hub_curam_stimato_hk · stimato_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2130014 | Requesting An Audience With Sal Pacini | Uncle Fabrizio → Speakeasy' Mancini | - | $1.12, 30 SP, rep stimato +7 |
| 2130042 | Word From Sal | Savio 'Sal' Pacini → 'Umberto 'Stitch' Piro | - | $5.62, 90 SP, rep stimato +16 |
| 2130043 | Brazza | 'Umberto 'Stitch' Piro → Pasquale 'Junior' Verretti | - | $5.62, 90 SP, rep stimato +16 |
| 2130044 | A Vanload Of Fakes | Fiorella 'Fio' Franzetti → Fiorella 'Fio' Franzetti | visit 100273(1295,90) | $16.87, 270 SP, rep stimato +32 |
| 2130045 | Chasing Skirt | Fiorella 'Fio' Franzetti → Widow 'Moe' Pavese | - | $5.62, 90 SP, rep stimato +16 |
| 2130046 | Chasing Skirt Returned | Widow 'Moe' Pavese → Fiorella 'Fio' Franzetti | deliver 34398 to Fiorella 'Fio' Franzetti | $16.87, 270 SP, rep stimato +32 |
| 2130047 | Destroying The Fakes | Pasquale 'Junior' Verretti → Pasquale 'Junior' Verretti | visit 100273(463,515); visit 100273(486,228) | $20.00, 300 SP, rep stimato +35 |

#### stimato · hub_stimato_p · stimato_gamona

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2131065 | Gamona Quest VI | Gamona Lady → Gamona Lady | visit 100259(2153,-945); deliver 28068 to Gamona Lady | $14.00, 240 SP, rep stimato +29 |

#### stimato · hub_stimato_p · stimato_main

| quest | title | giver → turn-in | steps | rewards |
| --- | --- | --- | --- | --- |
| 2130040 | Enter The Tournament - Stimato Challenger! | Fredo 'Lounger' DiNero → Master Of The Tournament | enter 100259; talk Master Of The Tournament | $14.00, 240 SP, rep stimato +29 |
| 2130041 | The Stimato Contest | Stimato Referee → Stimato Referee | visit 100259(1707,-1396); deliver 33774 to Stimato Referee | $16.87, 270 SP, rep stimato +32 |
| 2130054 | Baritone's Headquarters | Enrica Baritone → Enrica Baritone | - | $7.79, 110 SP, rep stimato +19 |
| 2130055 | Get The Emissary's Correspondence | Sly 'Knuckles' Bilboa → Sly 'Knuckles' Bilboa | visit 100259(2278,-1059); visit 100259(2297,-1021); deliver 53274 to Sly 'Knuckles' Bilboa | $27.00, 360 SP, rep stimato +41 |
| 2130056 | Drunk On Duty | Sly 'Knuckles' Bilboa → Sly 'Knuckles' Bilboa | visit 100259(2300,-1100) | $27.00, 360 SP, rep stimato +41 |
| 2130057 | Monastery Perimeter | Ex-Communiated Monk → Ex-Communiated Monk | visit 100259(2258,-1001) | $27.00, 360 SP, rep stimato +41 |
| 2130058 | The Monastery Plan | Enrica Baritone → Enrica Baritone | visit 100259(2297,-1021); visit 100259(2300,-1100); visit 100259(2278,-1059); collect 52699 x1; collect 52700 x1; collect 52701 x1; collect 52702 x1; collect 52703 x1 | $30.87, 390 SP, rep stimato +44 |
| 2130059 | The Boss | Enrica Baritone → Boss Don Antonio 'Tony' Baritone | deliver 53228 to Boss Don Antonio 'Tony' Baritone | $30.87, 390 SP, rep stimato +44 |
| 2130060 | Hunting Down The Imposter | Boss Don Antonio 'Tony' Baritone → Boss Don Antonio 'Tony' Baritone | visit 100259(2278,-1059); visit 100259(2316,-1304) | $105.00, 840 SP, rep stimato +141 |
