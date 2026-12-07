"""Daily in-game newspaper generated from server state.

Client side (``NewspaperLogic``): ``newspaperPublishedMsg(Int id, String url,
MD5)`` makes the client download a PNG (via its HttpDownloader) when ``id`` is
newer than the last one it has, flash the minimap newspaper button, and show
the image in ``NewspaperDialog`` (1024 px wide, <= 1024 px tall).

We render "The Paradise City Herald" with Pillow from live data (duel
champions, new gangs, recent achievements, skill leaders, faction standings,
who is online) and serve it from the cluster-list HTTP server under
``/newspaper/<id>.png`` (see :func:`http_get`).  One edition per day; the
``/newspaper`` chat command forces a fresh edition and broadcasts it.

Env: ``SVR_NEWSPAPER_DIR`` (default: <tmp>/7m_newspaper_<http port>).
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import logging
import os
import tempfile
import time
from typing import List, Optional, Tuple

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import Int, String, MD5

from server import config, db, progression

NEWS_DIR = os.environ.get("SVR_NEWSPAPER_DIR") or os.path.join(
    tempfile.gettempdir(), f"7m_newspaper_{config.HTTP_PORT}")
REGEN_SECONDS = 600

_current: Optional[Tuple[int, str, bytes, float]] = None     # (id, path, md5 digest, made_at)
_edition = 0

_FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "C:/Windows/Fonts/georgia.ttf",
)
_FACTION_NAMES = {P.FT_CURAM: "Cúram Brotherhood", P.FT_LAWFORD: "Lawford Connection", P.FT_STIMATO: "Stimato"}


def _font(size: int, bold: bool = False):
    from PIL import ImageFont
    cands = list(_FONT_CANDIDATES)
    if bold:
        cands = ["/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
                 "/System/Library/Fonts/Supplemental/Arial Bold.ttf"] + cands
    for path in cands:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------

def _q(sql: str, args=()) -> list:
    try:
        return list(db.conn().execute(sql, args).fetchall())
    except Exception:
        logging.debug("[news] query failed: %s", sql, exc_info=True)
        return []


def headlines() -> List[Tuple[str, List[str]]]:
    """[(headline, [body lines])] from current server state."""
    progression.ensure_schema()
    out: List[Tuple[str, List[str]]] = []
    duel = _q("SELECT a.name, c.value FROM progress_counters c JOIN avatars a ON a.object_id=c.avatar_oid"
              " WHERE c.key='duels_won' AND a.deleted=0 ORDER BY c.value DESC LIMIT 3")
    if duel:
        out.append((f"{duel[0]['name']} RULES THE DUELLING SCENE",
                    [f"{r['name']} — {r['value']} duel{'s' if r['value'] != 1 else ''} won" for r in duel]))
    gangs = _q("SELECT g.name, a.name AS leader, (SELECT COUNT(*) FROM gang_members m WHERE m.gang_id=g.gang_id) AS n"
               " FROM gangs g LEFT JOIN avatars a ON a.object_id=g.leader_oid ORDER BY g.created_at DESC LIMIT 3")
    if gangs:
        out.append((f"NEW GANG IN TOWN: \"{gangs[0]['name']}\"",
                    [f"{r['name']} (boss: {r['leader'] or '?'}, {r['n']} member{'s' if r['n'] != 1 else ''})" for r in gangs]))
    since = int(time.time()) - 86400
    ach = _q("SELECT a.name, x.achievement_id FROM achievements x JOIN avatars a ON a.object_id=x.avatar_oid"
             " WHERE x.completed=1 AND x.completed_at>=? ORDER BY x.completed_at DESC LIMIT 6", (since,))
    if ach:
        names = progression._read_csv(os.path.join(progression.TEXT_DIR, "eng_achievements.csv"))
        out.append(("ACHIEVERS OF THE DAY",
                    [f"{r['name']}: {names.get(str(r['achievement_id']) + '.name', '#' + str(r['achievement_id']))}"
                     for r in ach]))
    top = _q("SELECT name, skill_level, faction FROM avatars WHERE deleted=0 ORDER BY skill_level DESC, skill_points DESC LIMIT 3")
    if top:
        out.append(("THE CITY'S FINEST CROOKS",
                    [f"{r['name']} — skill level {r['skill_level']} ({_FACTION_NAMES.get(int(r['faction']), '?')})" for r in top]))
    pop = _q("SELECT name, popularity_pts FROM avatars WHERE deleted=0 AND popularity_pts>0 ORDER BY popularity_pts DESC LIMIT 3")
    if pop:
        out.append(("HEARTTHROBS", [f"{r['name']} — {r['popularity_pts']} heart{'s' if r['popularity_pts'] != 1 else ''}" for r in pop]))
    fac = _q("SELECT faction, COUNT(*) AS n FROM avatars WHERE deleted=0 GROUP BY faction ORDER BY n DESC")
    if fac:
        out.append(("FACTION WATCH",
                    [f"{_FACTION_NAMES.get(int(r['faction']), 'Unknown')}: {r['n']} members" for r in fac]))
    try:
        from server import game_server
        online = len(game_server.ONLINE)
    except Exception:
        online = 0
    out.append(("CITY LIFE", [f"{online} crooks out on the streets right now.",
                              "Rumour has it the casino vault is still unopened..."]))
    return out


def render(path: str, edition: int) -> None:
    from PIL import Image, ImageDraw
    w, h = 1024, 1000
    img = Image.new("RGB", (w, h), (238, 230, 210))
    d = ImageDraw.Draw(img)
    ink = (30, 25, 20)
    d.text((w // 2, 40), "The Paradise City Herald", font=_font(64, True), fill=ink, anchor="mm")
    today = _dt.date.today().strftime("%A, %d %B %Y")
    d.line((30, 82, w - 30, 82), fill=ink, width=3)
    d.text((40, 98), today, font=_font(20), fill=ink, anchor="lm")
    d.text((w - 40, 98), f"Edition {edition}", font=_font(20), fill=ink, anchor="rm")
    d.line((30, 114, w - 30, 114), fill=ink, width=1)
    items = headlines()
    col_w, x0, y = (w - 90) // 2, [40, 40 + (w - 90) // 2 + 20], [135, 135]
    hf, bf = _font(28, True), _font(20)
    for i, (head, lines) in enumerate(items):
        c = 0 if y[0] <= y[1] else 1
        yy = y[c]
        for part in _wrap(d, head, hf, col_w):
            d.text((x0[c], yy), part, font=hf, fill=ink)
            yy += 34
        for line in lines:
            for part in _wrap(d, "• " + line, bf, col_w):
                d.text((x0[c], yy), part, font=bf, fill=ink)
                yy += 26
        yy += 18
        d.line((x0[c], yy - 9, x0[c] + col_w, yy - 9), fill=(120, 110, 95), width=1)
        y[c] = yy
        if min(y) > h - 60:
            break
    d.line((w // 2, 125, w // 2, max(y) - 10), fill=(120, 110, 95), width=1)
    img.save(path, "PNG")


def _wrap(d, text: str, font, width: int) -> List[str]:
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=font) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------------------
# Publishing
# ---------------------------------------------------------------------------

def _paper_id() -> int:
    return int(time.time() // 86400) * 100 + _edition


async def publish(force: bool = False) -> Optional[Tuple[int, str, bytes]]:
    """(Re)render the current edition; broadcast when forced."""
    global _current, _edition
    if force:
        _edition = min(_edition + 1, 99)
    pid = _paper_id()
    if not force and _current is not None and _current[0] == pid and time.time() - _current[3] < REGEN_SECONDS:
        return _current[:3]
    try:
        os.makedirs(NEWS_DIR, exist_ok=True)
        path = os.path.join(NEWS_DIR, f"{pid}.png")
        render(path, pid % 100 + 1)
        with open(path, "rb") as fh:
            digest = hashlib.md5(fh.read()).digest()
    except Exception:
        logging.exception("[news] rendering failed")
        return None
    _current = (pid, path, digest, time.time())
    logging.info("[news] edition %d rendered (%s)", pid, path)
    if force:
        from server import game_server
        for s in list(game_server.ONLINE.values()):
            await on_login(s, regenerate=False)
    return _current[:3]


def url_for(pid: int) -> str:
    return f"http://{config.HTTP_HOST}:{config.HTTP_PORT}/newspaper/{pid}.png"


async def on_login(session, regenerate: bool = True) -> None:
    cur = await publish() if regenerate else (_current[:3] if _current else None)
    if cur is None or session is None:
        return
    pid, _path, digest = cur
    from server.handlers import send_packet
    try:
        await send_packet(session, P.newspaperPublishedMsg, Int(pid), String(url_for(pid)), MD5.fromMD5(digest))
    except Exception:
        logging.debug("[news] send failed", exc_info=True)


def http_get(path: str) -> Optional[Tuple[bytes, str]]:
    """Body + content type for ``/newspaper/<id>.png`` (None = 404)."""
    name = os.path.basename(path.split("?", 1)[0])
    if not name.endswith(".png") or not name[:-4].isdigit():
        return None
    fp = os.path.join(NEWS_DIR, name)
    if not os.path.exists(fp):
        return None
    with open(fp, "rb") as fh:
        return fh.read(), "image/png"
