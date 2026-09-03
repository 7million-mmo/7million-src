# 7Million Expansion — 04 · Package C (gameplay layer)

Quest objectives · interactive world objects · the Palmview quest arc.

## C.1 Objective system (server, additive)

[server/objectives.py](../../server/objectives.py) implements quest objectives
on the client's **native flag protocol** — no client changes:

* a quest may declare `"objectives": [{"flag": <flag_stable_id>, "ordered": bool, "steps": [...]}]`;
  each flag is a bitfield sent as `(StableID, ProgressInt(bits, 2^n-1))` inside
  `questDescription`, and progress is pushed with `questObjectiveFlagProgressMsg`
  / `questFinishedMsg` exactly as the 2008 server did. The client renders
  `<quest_stable>.<flag>` and `.<bit>` rows from `data/texts/*_flag.csv` and
  announces newly set bits itself (`Quest.questObjectiveFlagProgressMsgHandler`).
* step types: `talk` (NPC oid), `enter_sector` (sector id), `solve` (win the
  minigame of a trigger oid), `use` (click any other registered object).
* progress persists in the existing `quests.progress_json` column.
* quests **without** objectives keep the legacy "ready on accept" behaviour, so
  all 26 hand-written + ~200 generated quests are unchanged.
* [game_server.py](../../server/game_server.py): `_quest_state_map` derives
  `QS_InProgress`/`QS_ReadyForCompletion` from progress; descriptions carry
  per-avatar flags; `questCompletionMsg` is rejected until objectives are done;
  events fire on NPC interaction, sector entry (portal/login) and minigame
  victory; NPC "?/!" bits refresh automatically.

## C.2 Interactive world objects

`data/expansion/world_objects.json` (written by the tools from plan `objects`)
tells the server what a clicked oid is. Kind `minigame` → a `MiniGameTrigger`
entity in the level (`{'objectID', 'textId', 'miniGameType', 'skillLevel',
'requiredSkillLevel', 'itemsAllowed'}`); clicking it starts the configured
minigame through the existing `minigames.start`, and a new
`minigames.on_finished` hook turns `GR_Victory` into a `solve` event.
`worldObjectsNotificationMsg` (minigame-trigger records: status
not-played/played-by/solved-by + quest relevance) is sent on sector entry and
after every change, so the client shows the trigger particles, cursor and
minimap icon.

## C.3 The Palmview arc (data only, canonical text wherever it exists)

| Quest | Giver / turn-in | Objectives | Text source |
| --- | --- | --- | --- |
| 2040001 *Go To The Tournament – Lawford Challenger!* | Victoria Buckingham (Cashville Motel) → Tyler Urban | enter Palmview → talk to Tyler Urban (ordered) | canonical quest 33122; new flag 40010 |
| 2040002 *Table For Two* | Danny Boy (Palmview plaza) | enter Just Desert Diner → talk to Sister Diolaim at the counter | new quest text 40100 (eng+ger); new flag 40011 |
| 2040000 *Trainspotting* | Sister Diolaim CM (diner) | hack camera post 1 and 2 (SecurityHacker minigame) | canonical quest 29220 **and its canonical flag 34505** ("first Camera" / "second Camera") |

Chained with `next_quest_id`; rewards: cash + one canonical valuable. Camera
posts are `kit_lawford_diner/lamppost_camera_6` (8.5 high like the canonical
posts) placed at a parking-bay end and a sidewalk corner (both render-verified);
`camera_mount` is an extra piece for dressing existing canonical posts.

## C.4 Plan schema additions

```json
"objects": [{"name", "oid", "kind": "minigame", "minigame": "securityhacker|codecracker|lockcracker|interfacehacker|electricity",
             "text_id", "kit", "piece", "x", "y", "z", "h", "skill", "duration_s"}]
"texts":   [{"topic": "quest|flag|gameobjectName|clientText", "id": "", "key": "40100.title", "eng": "...", "ger": "..."}]
"npcs":    [{"oid", "x", "y", "h", "quest_ids": [...], "role"}]      // interior plans patch scenes_meta
"quests":  [{..., "next_quest_id", "objectives": [...]}]              // district scene_meta
```

`validate.py` now also checks every `MiniGameTrigger` is registered with a
valid minigame type. Free id ranges used: gameobjectName 40001+, quest/flag
stable ids 40010+/40100+, object oids 70040001+.

## Verified
* Simulated the whole arc against a scratch DB: ordered steps block
  out-of-order talk, progress bits/maximum, `finished`, relevance, wire
  encoding of `questLogMsg` with flags and `worldObjectsNotificationMsg`.
* `build_all.py` + `validate.py`: 41 entities / 6 portals OK.
* Not yet exercised in the live client on this machine.
