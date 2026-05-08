<h1 align="center">7Million</h1>

<p align="center">
  <em>A reverse-engineered, fully playable revival of the 2008 MMO <strong>7Million</strong>.</em>
</p>

<p align="center">
  <img src="screenshots/readme-screenshot.jpeg" alt="7Million running natively on macOS — Caleb stands on a Lawford street at sunset across from the Casino." width="900">
</p>

<p align="center">
  <sub>Caleb in Lawford at sunset — the original client running natively on macOS against the new pure-Python server.</sub>
</p>

---

## What is this?

**7Million** was a free-to-play 3D MMO RPG set in a glitzy Las Vegas-style
city, originally released by Acclaim / Deep Silver around 2008 and shut
down a few years later. The official servers are long gone and the
Windows-only client no longer runs on a modern OS out of the box.

This repository contains:

- 🎮 **The decompiled client** ([gameclient/](gameclient/), [main.py](main.py)) — the
  original Panda3D game, ported to **Python 3** and patched to run on
  **macOS / Linux** without the Win32-only `_ActivatorMmo.pyd` extension.
- 🖧 **A from-scratch server stack** ([server/](server/)) — HTTP cluster list,
  master/login server, and game server, all in pure Python with a tiny
  SQLite database for accounts, inventory, quests, and world state.
- 🗺️ **All original game data** ([data/](data/), [modelcache/](modelcache/)) —
  scenes, models, textures, music, particles, quests, NPCs, and localized text.

The end result: clone the repo, run two commands, and walk around Lawford
again.

---

## Features

- ✅ Single-machine offline play — no external services required
- ✅ Account auto-creation on first login (any username/password works)
- ✅ Persistent SQLite world state (inventory, quests, position, faction)
- ✅ Quest scripting, vendors, NPCs, and minigames implemented server-side
- ✅ All the original assets, music, and cinematics
- ✅ Runs natively on Apple Silicon and Intel macOS

---

## Requirements

| | |
|---|---|
| **Python** | 3.10 or newer |
| **Engine** | [Panda3D](https://www.panda3d.org/) — `pip install panda3d` |
| **Graphics** | Any working OpenGL driver (the bootstrap forces `pandagl` on non-Windows) |
| **OS** | macOS or Linux recommended; Windows is untested after the port |

```bash
pip install panda3d
```

---

## Quick start

The game runs as **two processes**: the server stack and the client. Open
two terminals, both at the repository root.

### 1️⃣  Start the server

```bash
python -m server
```

The stack binds to `127.0.0.1` on three ports:

| Service             | Default port | Override env var    |
| ------------------- | :----------: | ------------------- |
| HTTP cluster list   | `8080`       | `SVR_HTTP_PORT`     |
| Master / login TCP  | `8181`       | `SVR_MASTER_PORT`   |
| Game TCP            | `8282`       | `SVR_GAME_PORT`     |

A single-instance lock prevents accidental double-launches. Stop the
server with **`Ctrl-C`**. The SQLite player database is initialised
automatically on first start. All defaults live in
[server/config.py](server/config.py); any value can be overridden via
`SVR_*` environment variables:

```bash
SVR_HTTP_PORT=8090 SVR_GAME_PORT=9000 python -m server
```

### 2️⃣  Start the client

In a second terminal:

```bash
python main.py
```

[main.py](main.py) installs the Python 2 stdlib shims the decompiled code
still relies on, stubs out the Win32-only `_ActivatorMmo.pyd`, loads
[etc/Config.prc](etc/Config.prc), and transparently redirects every
`7million.com` / `deepsilver.com` HTTP fetch to your local server
(default `http://127.0.0.1:8080`).

If you changed the server's HTTP port, point the client at it:

```bash
SEVENMILLION_HTTP=http://127.0.0.1:8090 python main.py
```

### 3️⃣  Log in and play

At the login screen, enter **any username and password**. Accounts are
created on first login by [server/db.py](server/db.py) and persisted in
the local SQLite database, so the same credentials will get you back to
your character next time.

---

## Configuration

| File | Purpose |
| --- | --- |
| [local.settings](local.settings) | Client-side: resolution, fullscreen, audio volumes, language, tutorial. Rewritten by the in-game options menu. |
| [etc/Config.prc](etc/Config.prc) | Panda3D engine configuration. |
| [etc/Confauto.prc](etc/Confauto.prc) | Auto-generated PRC overrides. |
| [server/config.py](server/config.py) | Server hosts, ports, and cluster name (all overridable via `SVR_*` env vars). |

---

## Repository layout

```
.
├── main.py              # Client entry point + Py2/Win32 compatibility bootstrap
├── local.settings       # User-editable client settings
├── etc/                 # Panda3D PRC config files
├── data/                # Original game assets: scenes, models, fonts, music, quests, ...
├── modelcache/          # Pre-cached .bam Panda3D models
├── gameclient/          # Decompiled & Py3-ported client code (Panda3D, Pmw, wx, ...)
│   ├── client/          # Game logic, UI, networking
│   └── proto/           # Network protocol + activator (pure-Python replacement for the .pyd)
├── server/              # Reverse-engineered backend
│   ├── __main__.py      # `python -m server` entry point
│   ├── clusterlist_server.py  # HTTP cluster list (XML)
│   ├── master_server.py # Login/auth TCP server
│   ├── game_server.py   # Main game world TCP server
│   ├── world.py         # Sector / world state
│   ├── world_npcs.py    # NPC definitions
│   ├── quests.py        # Quest scripting
│   ├── vendor_catalog.py
│   ├── minigames.py
│   └── db.py            # SQLite persistence
├── tools/               # Dev utilities
├── screenshots/         # Repo screenshots
└── log/                 # Client log output
```

---

## Troubleshooting

<details>
<summary><strong>ImportError: <code>_ActivatorMmo</code></strong></summary>

Always launch via `python main.py` from the repo root. The bootstrap in
[main.py](main.py) aliases the missing Win32 module to the pure-Python
implementation in
[gameclient/proto/libs/activator/_activator_impl.py](gameclient/proto/libs/activator/_activator_impl.py).
Running individual client modules directly will skip that step.

</details>

<details>
<summary><strong>Client can't reach the server</strong></summary>

Confirm `python -m server` is actually running, and that `SEVENMILLION_HTTP`
(if you set it) matches `SVR_HTTP_PORT`. The client redirects all
`7million.com` / `deepsilver.com` traffic to that URL.

</details>

<details>
<summary><strong><code>Address already in use</code> when starting the server</strong></summary>

Either an old `python -m server` is still alive, or the ports
`8080 / 8181 / 8282` are taken by something else. Kill the stale
process, or pick free ports via `SVR_HTTP_PORT` / `SVR_MASTER_PORT` /
`SVR_GAME_PORT`.

</details>

<details>
<summary><strong>Where are the logs?</strong></summary>

The client writes to [log/](log/). The server logs to stdout — redirect it
to a file if you want to keep history:

```bash
python -m server 2>&1 | tee server.log
```

</details>

---

## Credits & legal

7Million was created by **Acclaim** / **Deep Silver**. All game assets in
this repository are the property of their respective rights holders and
are included here for archival and historical preservation purposes only.

This project is a fan-made, non-commercial revival. See [docs/](docs/) for
upstream third-party licenses (Facebook SDK, Tweepy, etc.) bundled with
the original client.
