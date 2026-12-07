#!/usr/bin/env python3
"""Two-bot end-to-end test of the social / PvP / progression systems.

Start a throw-away server first (never the default ports / DB)::

    SVR_DB_PATH=/tmp/x/social.db SVR_LOCK_FILE=/tmp/x/social.lock \\
    SVR_HTTP_PORT=23080 SVR_MASTER_PORT=23181 SVR_GAME_PORT=23282 python3 -m server

then::

    python3 tests/e2e_social.py --master-port 23181 [--http-port 23080] [-v]

Each run uses fresh random account names.  Exit status 0 = all scenarios passed.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import random
import sys
import traceback
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from server_bot import Bot, P, T, fmt  # noqa: E402

RESULTS = []


def check(cond, what):
    if not cond:
        raise AssertionError(what)


async def scenario(name, coro):
    try:
        await coro
        RESULTS.append((name, True, ""))
        print(f"PASS  {name}")
    except Exception as exc:
        RESULTS.append((name, False, repr(exc)))
        print(f"FAIL  {name}: {exc!r}")
        traceback.print_exc()


async def friends_whisper(a: Bot, b: Bot):
    await a.send(P.addToFriendsListMsg, T.String(b.name))
    _, fl = await a.wait_for(P.friendsListMsg, lambda d: any(int(f[0]) == b.oid for f in d[1]))
    entry = next(f for f in fl[1] if int(f[0]) == b.oid)
    check(bool(entry[5]), "friend shown online")
    await b.wait_for(P.addedToFriendsListMsg)
    s = await a.send(P.addToFriendsListMsg, T.String(b.name))
    _, rej = await a.wait_for(P.rejectedMsg, lambda d: int(d[0]) == s)
    check(int(rej[1]) == 132, f"duplicate friend -> 132 (got {rej[1]})")
    await a.whisper(b.name, "psst", b.oid)
    _, w = await b.wait_for(P.whisperChatNotifiactionMsg)
    check(w[2].value == "psst", "whisper text")


async def crew(a: Bot, b: Bot):
    b.auto_answer = 1003
    s = await a.send(P.invitePlayerToGroupMsg, T.ObjectID(b.oid))
    _, q = await b.wait_for(P.queryUserMsg)
    check(int(q[2]) == 1001 and int(q[3]) == 1002, "crew query texts 1001/1002")
    name, d = await a.answer(s)
    check(name == "groupDescriptionMsg", f"invite answer {name}")
    check([int(x[0]) for x in d[1]] == [a.oid, b.oid], "leader first")
    await b.wait_for(P.groupDescriptionMsg, lambda d: len(d[1]) == 2)
    await b.send(P.groupChatMsg, T.String("crew chat"))
    _, gc = await a.wait_for(P.groupChatNotificationMsg)
    check(gc[2].value == "crew chat", "group chat delivered")
    s = await a.send(P.kickPlayerFromGroupMsg, T.ObjectID(b.oid))
    name, d = await a.answer(s)
    check(name == "groupDescriptionMsg" and len(d[1]) == 0, "kick dissolves 2-man crew")
    await b.wait_for(P.groupDescriptionMsg, lambda d: len(d[1]) == 0)
    b.auto_answer = 1004
    s = await a.send(P.invitePlayerToGroupMsg, T.ObjectID(b.oid))
    name, d = await a.answer(s)
    check(name == "rejectedMsg" and int(d[1]) == 72, f"declined invite -> 72 ({name} {fmt(d)})")
    b.auto_answer = 1003
    s = await a.send(P.invitePlayerToGroupMsg, T.ObjectID(a.oid))
    name, d = await a.answer(s)
    check(name == "rejectedMsg" and int(d[1]) == 33, "invite self -> 33")


async def gang(a: Bot, b: Bot):
    gname = f"Crooks{random.randint(1000, 9999)}"
    s = await a.send(P.createGangMsg, T.String(gname))
    name, _ = await a.answer(s)
    check(name == "acknowledgedMsg", f"createGang answer {name}")
    _, gd = await a.wait_for(P.gangDescriptionMsg, lambda d: d[1].value == gname)
    check([int(x[0]) for x in gd[2]] == [a.oid], "founder roster")
    b.auto_answer = 1003
    s = await a.send(P.invitePlayerToGangMsg, T.ObjectID(b.oid))
    _, q = await b.wait_for(P.queryUserMsg, lambda d: int(d[2]) == 43100)
    name, d = await a.answer(s)
    check(name == "gangDescriptionMsg" and len(d[2]) == 2, f"gang invite answer {name}")
    await b.wait_for(P.gangDescriptionMsg, lambda d: d[1].value == gname)
    await b.send(P.gangChatMsg, T.String("gang talk"))
    _, gc = await a.wait_for(P.gangChatNotificationMsg)
    check(gc[2].value == "gang talk", "gang chat")
    await a.chat(f"/gang promote {b.name}")
    _, c = await a.wait_for(P.chatNotificationMsg, lambda d: "officer" in d[2].value)
    s = await b.send(P.kickPlayerFromGangMsg, T.ObjectID(a.oid))
    name, d = await b.answer(s)
    check(name == "rejectedMsg" and int(d[1]) == 10, "cannot kick leader")
    s = await b.send(P.leaveGangMsg)
    name, d = await b.answer(s)
    check(name == "gangDescriptionMsg" and len(d[2]) == 0, "leave gang")
    await a.wait_for(P.gangDescriptionMsg, lambda d: len(d[2]) == 1)


async def stars_hearts(a: Bot, b: Bot):
    await a.send(P.giveStarMsg, T.ObjectID(b.oid))
    _, cp = await b.wait_for(P.updateCoolnessPointsMsg)
    check(int(cp[0]) == 1 and int(cp[2]) == a.oid, "coolness +1 from giver")
    await b.wait_for(P.updateCoolnessRankMsg, lambda d: int(d[2]) == 1)
    _, st = await a.wait_for(P.updateCharacterStatisticsMsg, lambda d: int(d[0]) == b.oid)
    pc = list(st[3].values())[0]
    check(int(pc[10]) == 2, f"gotStarStatus=2 for giver (got {pc[10]})")
    s = await a.send(P.giveStarMsg, T.ObjectID(b.oid))
    _, r = await a.wait_for(P.rejectedMsg, lambda d: int(d[0]) == s)
    check(int(r[1]) == 38, "double star -> 38")
    await a.send(P.revokeStarMsg, T.ObjectID(b.oid))
    _, cp = await b.wait_for(P.updateCoolnessPointsMsg)
    check(int(cp[0]) == -1, "revoke -> -1")
    await a.send(P.giveHeartMsg, T.ObjectID(b.oid))
    _, h = await a.wait_for(P.heartsAvailableMsg)
    check(int(h[0]) == 2, f"hearts left 2 (got {h[0]})")
    _, item = await b.wait_for(P.placeHeartItemMsg)
    check(int(item[-1]) == a.oid, "heart item carries giver")
    await b.wait_for(P.updatePopularityPointsMsg, lambda d: int(d[0]) == 1)


async def lfp(a: Bot, b: Bot):
    s = await a.send(P.lookingForPlayersMsg, T.Byte(1), T.StableID(18428), T.String("need a hand"))
    name, d = await a.answer(s)
    check(name == "playersFoundMsg", "lfp answer")
    s = await b.send(P.lookingForPlayersMsg, T.Byte(1), T.StableID(18428), T.String("me too"))
    name, d = await b.answer(s)
    check([int(x[0]) for x in d[1]] == [a.oid], f"bob finds alice ({fmt(d)})")
    s = await a.send(P.whoIsLookingMsg, T.Byte(0))
    name, d = await a.answer(s)
    check(name == "playersLookingMsg" and [int(x[0]) for x in d[1]] == [b.oid], "who is looking")
    await a.send(P.lookingForPlayersMsg, T.Byte(0), T.StableID(0), T.String(""))
    await b.send(P.lookingForPlayersMsg, T.Byte(0), T.StableID(0), T.String(""))


async def _cash(bot: Bot) -> int:
    _, acc = await bot.wait_for(P.accountStateMsg)
    return int(acc[0])


async def trade(a: Bot, b: Bot):
    # find one of alice's main-bag items
    items = [d for n, d in a.received if n.startswith("place") and n.endswith("ItemMsg") and int(d[1]) == P.BI_MainBag]
    check(items, "alice has a main-bag item")
    slot = int(items[0][2])
    sid = int(items[0][3])
    s = await a.send(P.initiateTradeMsg, T.ObjectID(b.oid))
    name, d = await a.answer(s)
    check(name == "startTradeMsg" and int(d[1]) == a.oid and int(d[2]) == b.oid, f"startTrade answer {name}")
    await b.wait_for(P.startTradeMsg)
    s = await a.send(P.moveItemMsg, T.BagID(P.BI_MainBag), T.SlotID(slot), T.Byte(1), T.BagID(P.BI_OwnTradeBag), T.SlotID(0))
    name, d = await a.answer(s)
    check(name == "exchangeBagItemsMsg", f"offer item answer {name} {fmt(d)}")
    _, offered = await b.wait_for(P.placeValuableItemMsg, lambda d: int(d[1]) == P.BI_OtherTradeBag)
    check(int(offered[3]) == sid, "bob sees offered item")
    s = await b.send(P.chooseCashRequestMsg, T.Int(50))
    name, _ = await b.answer(s)
    check(name == "acknowledgedMsg", "cash ack")
    _, cc = await a.wait_for(P.chooseCashNotificationMsg)
    check(int(cc[0]) == 50, "alice sees 50c")
    s = await b.send(P.chooseCashRequestMsg, T.Int(10 ** 8))
    name, d = await b.answer(s)
    check(name == "rejectedMsg" and int(d[1]) == 29, "too much cash -> 29")
    await a.send(P.acceptAgreementMsg)
    _, rs = await b.wait_for(P.offerReadyStateMsg, lambda d: not int(d[0]) and int(d[1]))
    await b.send(P.acceptAgreementMsg)
    await a.wait_for(P.closeTradeNotificationMsg)
    await b.wait_for(P.closeTradeNotificationMsg)
    _, got = await b.wait_for(P.placeValuableItemMsg, lambda d: int(d[1]) == P.BI_MainBag and int(d[3]) == sid)
    # cancel path
    s = await a.send(P.initiateTradeMsg, T.ObjectID(b.oid))
    await a.answer(s)
    await b.wait_for(P.startTradeMsg)
    await b.send(P.cancelAgreementMsg)
    await a.wait_for(P.cancelAgreementNotificationMsg)


async def duel(a: Bot, b: Bot):
    s = await a.send(P.challengeMsg, T.ObjectID(b.oid))
    name, d = await a.answer(s)
    check(name == "startDuelMsg", f"challenge answer {name} {fmt(d)}")
    await b.wait_for(P.startDuelMsg)
    s = await a.send(P.chooseMinigameRequestMsg, T.Byte(P.MC_CodeCracker))
    name, _ = await a.answer(s)
    check(name == "acknowledgedMsg", "choose minigame ack")
    _, cm = await b.wait_for(P.chooseMinigameNotificationMsg)
    check(int(cm[0]) == P.MC_CodeCracker, "bob sees chosen game")
    s = await a.send(P.chooseCashRequestMsg, T.Int(10)); await a.answer(s)
    s = await b.send(P.chooseCashRequestMsg, T.Int(10)); await b.answer(s)
    await a.send(P.acceptAgreementMsg)
    await b.send(P.acceptAgreementMsg)
    _, ia = await a.wait_for(P.codeCrackerInfoScreenMsg)
    _, ib = await b.wait_for(P.codeCrackerInfoScreenMsg)
    check(int(ia[3]) == P.MT_Duel and int(ib[3]) == P.MT_Duel, "info screens flagged MT_Duel")
    await a.send(P.miniGameAbortMsg)          # alice gives up -> bob wins
    _, ra = await a.wait_for(P.miniGameResultMsg)
    _, rb = await b.wait_for(P.miniGameResultMsg)
    check(int(ra[0]) == P.GR_Cancel, f"alice result cancel ({ra[0]})")
    check(int(rb[0]) == P.GR_Victory, f"bob result victory ({rb[0]})")
    check(int(rb[4]) > 0 and int(rb[9]) == 1, f"bob ELO delta>0 and duel rank 1 ({fmt(rb)})")
    _, dp = await b.wait_for(P.updateDuellistPointsMsg)
    check(dp[1].current == 1 and dp[1].maximum == 1, "duellist progress 1/1")
    await b.wait_for(P.updatedAchievementStatesMsg, lambda d: any(int(x[0]) == 43005 and int(x[3]) for x in d[0]))


async def titles(b: Bot):
    await b.send(P.chooseTitleMsg, T.StableID(43009))        # "Gangster" (joined a gang)
    await b.wait_for(P.updateCharacterStatisticsMsg,
                     lambda d: int(d[0]) == b.oid and int(list(d[3].values())[0][11]) == 43009)
    await b.send(P.chooseTitleMsg, T.StableID(22080))        # not earned -> rejected, cleared
    _, r = await b.wait_for(P.rejectedMsg)
    check(int(r[1]) == 10, "unearned title rejected")


async def quest_progress(a: Bot):
    logs = [d for n, d in a.received if n == "questLogMsg"]
    ready = [int(d[0][0][0]) for d in logs if int(d[0][0][9]) == P.QS_ReadyForCompletion]
    check(ready, "alice has a ready quest")
    s = await a.complete_quest(ready[0])
    await a.wait_for(P.questFinishedMsg)
    await a.wait_for(P.updateSkillPointsMsg, lambda d: int(d[0]) > 0)
    await a.wait_for(P.updatedAchievementStatesMsg)


async def logout_dissolves_crew(a: Bot, b: Bot):
    b.auto_answer = 1003
    s = await a.send(P.invitePlayerToGroupMsg, T.ObjectID(b.oid))
    name, d = await a.answer(s)
    check(name == "groupDescriptionMsg" and len(d[1]) == 2, "crew re-formed")
    await b.close()
    await a.wait_for(P.groupDescriptionMsg, lambda d: len(d[1]) == 0)
    await a.wait_for(P.destroyDynamicObjectMsg, lambda d: int(d[0]) == b.oid)


async def newspaper(a: Bot, http_port: int):
    msgs = a.seen(P.newspaperPublishedMsg)
    check(msgs, "newspaperPublishedMsg at login")
    url = msgs[0][1].value
    data = urllib.request.urlopen(url, timeout=5).read()
    check(data[:8] == b"\x89PNG\r\n\x1a\n", "newspaper PNG served")


async def main(args):
    tag = random.randint(10000, 99999)
    a = Bot(f"alice{tag}", master_port=args.master_port, verbose=args.v)
    b = Bot(f"bob{tag}", master_port=args.master_port, verbose=args.v)
    a.name, b.name = f"Al{tag}", f"Bo{tag}"
    await a.login(a.name)
    await b.login(b.name)
    await asyncio.sleep(0.5)
    await scenario("friends + whisper", friends_whisper(a, b))
    await scenario("crew invite/accept/chat/kick/decline", crew(a, b))
    await scenario("gang create/invite/chat/promote/leave", gang(a, b))
    await scenario("stars + hearts", stars_hearts(a, b))
    await scenario("looking for players", lfp(a, b))
    await scenario("trade (item + cash, cancel)", trade(a, b))
    await scenario("duel (abort -> opponent wins)", duel(a, b))
    await scenario("titles", titles(b))
    await scenario("quest completion progression", quest_progress(a))
    await scenario("newspaper", newspaper(a, args.http_port))
    await scenario("logout dissolves crew", logout_dissolves_crew(a, b))
    await a.close()
    bad = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(bad)}/{len(RESULTS)} scenarios passed")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--master-port", type=int, default=int(os.environ.get("SVR_MASTER_PORT", 23181)))
    ap.add_argument("--http-port", type=int, default=0)
    ap.add_argument("-v", action="store_true")
    sys.exit(asyncio.run(main(ap.parse_args())))
