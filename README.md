<div align="center">

# Super Mario 3D World &times; Archipelago

**A multiworld randomizer for _Super Mario 3D World_, running natively on the
[Super3D](https://github.com/vfjoo888/Super3D) PC recompilation.**

<img src="docs/images/title.jpg" alt="The title screen: the Archipelago emblem in MARIO's O, ARCHIPELAGO under the logo, and Super Mario 3D World Archipelago in the menu" width="720">

![Archipelago 0.6.8+](https://img.shields.io/badge/Archipelago-0.6.8%2B-6d8be8)
![Super3D 0.7.0](https://img.shields.io/badge/Super3D-0.7.0-e4372b)
![Game version 1.2.2](https://img.shields.io/badge/SM3DW-1.2.2-3f8f5f)
![Checks](https://img.shields.io/badge/checks-up%20to%20712-f2b632)
![Status: early](https://img.shields.io/badge/status-early%20alpha-orange)
![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)

</div>

Every green star, stamp, checkpoint flag, goal pole top and course clear is a check. The worlds open one at a
time, the characters have to be found before you can pick them, and the Green Stars that open star gates come from the multiworld. The
whole Archipelago client is built into the game: connect from the **F1** menu, with a chat box right in the game.
*Bowser's Fury* isn't part of it (yet).

---

## Contents
- [Features](#features)
- [What you need](#what-you-need)
- [Install with the launcher](#install-with-the-launcher)
- [Install by hand](#install-by-hand)
- [Play](#play)
- [Options](#options)
- [Building from source](#building-from-source)
- [Notes](#notes)

---

## Features

### Built-in client
Press **F1** and open the **Archipelago** tab (right after Cheats): server, slot name, password, **Connect**. The tab
shows the room's log in colour: your checks, what you get, what your friends find, hints and chat, with a box to
talk to everyone or type `!hint`. With the menu closed, the latest messages fade in at the bottom left while you
play. The server and slot are remembered; the password never is.

### Checks as you play
Course clears, green stars, stamps and goal pole tops are read straight from the game's save as it's written. Every
time you connect, the save file you're playing (File 1 to 4) is checked against the server and whatever it doesn't have is sent; the Archipelago tab
says how many. **Checkpoint flags**, which the game never saves, go out the moment you touch one, or are kept until you
connect. Anything the server doesn't confirm is sent again.

### Its own title screen
The Archipelago emblem sits in MARIO's **O**, in the logo's own colours and slant, with **ARCHIPELAGO** under the
logo in matching lettering, on the game select and the save menu. The game select reads *Super Mario 3D World
Archipelago*. It's built from your own game files
(`tools/ap_title_mod.py`) as a Super3D mod; nothing of the game is shipped here.

### Progressive worlds
World 1 is open; each **Progressive World Unlock** opens the next one. Walk into a course of a world you haven't
unlocked and the game says so, then takes you straight back out through the pause menu: no death, no lost life.

<img src="docs/images/locked-world.jpg" alt="The Leave the course? dialog, picked for you in a locked world" width="720">

### Characters to find
You start as Mario alone. **Luigi**, **Peach**, **Toad** and **Rosalina** are items: until one arrives, the
character wheel doesn't even scroll to them.

### Green Stars from the multiworld
Star gates on the map count the **Green Star** items you've received, not the stars you've collected (those are
checks).

### DeathLink and TrapLink
Lose a life and everyone on DeathLink does too, and the other way round. Traps (**Timer Trap** halves the clock,
**1-Down Trap** takes a life) go out to everyone on TrapLink, and their traps come to you as the nearest one this
game has.

### Filler
**1-Up Mushrooms** add a life the moment they arrive. Coins are in the pool too (see [Notes](#notes)).

---

## What you need

| | |
|---|---|
| **Game** | Your own dump of *Super Mario 3D World + Bowser's Fury*, version **1.2.2**, as extracted `exefs` and `romfs` folders |
| **Super3D** | Nothing to do: the launcher downloads the version this is made for (**0.7.0**; newer ones don't fit yet) |
| **PC** | Windows 10 or 11, and about 10 GB free while it sets up |
| **Archipelago** | **0.6.8** or later, to generate seeds and host |

> [!IMPORTANT]
> This repository contains **no Nintendo files** and no game code. The game code is recompiled on your machine from
> your own dump by Super3D.

---

## Install with the launcher

<img src="docs/images/launcher.png" alt="The launcher, laid out like Super3D's own: folders, the five steps, and Set up" width="720">

1. Download **`SM3DW.AP.Launcher.exe`** from the [latest release](../../releases/latest), put it in a folder of its own
   (one without accented letters in its path: Super3D can't run from those) and start it. (Windows may say it doesn't know the program, as it isn't signed: **More info** &rsaquo; **Run anyway**.)
2. Click **Game dump** and pick the folder that holds your `exefs` and `romfs`.
3. Press **Set up**. The first time takes about 20 minutes. It
   - downloads Super3D 0.7.0 from [its own releases](https://github.com/vfjoo888/Super3D/releases) and checks it against
     its SHA-256,
   - puts the Archipelago build of `Super3D.exe` in (the original is kept as `Super3D.original.exe`),
   - builds the game from your own files, with Super3D's own setup tool,
   - builds the title screen,
   - installs `sm3dw.apworld` into Archipelago, if it's on this PC.
4. On the **Play** page, fill in the server and your slot name and press **Play**.

**Already have Super3D 0.7.0?** Click **Super3D** and pick its folder: your save and game files stay. The launcher turns
Super3D's own update check off there, because an update would replace the Archipelago build. **Options** &rsaquo; **Restore
the original Super3D** undoes all of it.

**Something broken, or did a Super3D update take Archipelago out?** **Options** &rsaquo; **Repair** puts every program file
in again (and 0.7.0 back over a newer version). **Reinstall** also builds the game again from your dump. Both keep your
save and settings.

---

## Install by hand

1. **The apworld.** Copy [`sm3dw.apworld`](sm3dw.apworld) into Archipelago's `custom_worlds` folder (or double-click it).
2. **The game side.** Build `Super3D.exe` with [the patch](#building-from-source) and put it over the one in your
   Super3D 0.7.0 folder (keep the original, say as `Super3D.original.exe`).
3. **The game code.** The patch also changes Super3D's recompiler: copy `recomp/emit.py` over
   `game-build/recomp/emit.py` in your Super3D folder, then set the game up in Super3D's launcher (it rebuilds the game
   code). Without that, everything works except the character locks and checkpoint flags.
4. **The title screen** (optional). With Python 3.12, `pip install oead Pillow`, then
   ```sh
   python tools/ap_title_mod.py "<your dump>/romfs" "<your Super3D folder>/data" "<Archipelago folder>/data/icon.png"
   ```
   It writes the mod to `data/mods/Archipelago`; Super3D loads it on its own.

> [!TIP]
> Back up `data/user/save/GameData.bin` before you start. Use a fresh save for a seed: what's already cleared in your
> save is sent as checks the moment you connect.

---

## Play

1. In the Archipelago Launcher, **Generate Template Options** gives you a YAML for **Super Mario 3D World** (see
   [Options](#options)). Generate a seed with it and host it.
2. Start the game on a **new save file**.
3. Press **F1**, open **Archipelago**, enter the server (`archipelago.gg:38281`), slot name and password, and press
   **Connect**.
4. Play. Checks go out as the game saves (checkpoint flags at once); items arrive right away.

### Keyboard
| Key | Switch |
|---|---|
| WASD | Left stick |
| Space | A (jump) |
| Shift | B (run) |
| Q / E | L / R |
| Enter | + (pause) |
| Arrows | D-pad |
| F1 | Quick Settings (Archipelago tab) |

---

## Options

| Option | Default | Checks it adds | What it does |
|---|:---:|---|---|
| `goal` | bowser | — | `bowser`: clear The Great Tower of Bowser Land; `champions_road`: clear Champion's Road |
| `green_stars_in_pool` | 280 | — | Green Stars shuffled into the pool (240–380); the highest star gate needs 240 |
| `goal_pole_checks` | on | 78 | Touching the top of each goal pole is a check |
| `stamp_checks` | on | 80 | Each stamp is a check |
| `checkpoint_checks` | on | 58 | Touching each checkpoint flag is a check |
| `trap_percentage` | 15 | — | Percent of filler that becomes traps |
| `death_link` | off | — | DeathLink |
| `trap_link` | off | — | TrapLink |

Always checks: **116** course clears and **380** green stars. With every option on, that's **712** checks:

| Check | Count |
|---|---:|
| Green stars | 380 |
| Course clears | 116 |
| Stamps | 80 |
| Goal pole tops | 78 |
| Checkpoint flags | 58 |
| **Total** | **712** |

---

## Building from source

The patch is made against Super3D's `main` at
[`d692d85`](https://github.com/vfjoo888/Super3D/commit/d692d85) (0.7.0):

```sh
git clone https://github.com/vfjoo888/Super3D
cd Super3D
git apply --3way ../super3d-archipelago.patch
```

then build as [Super3D's README](https://github.com/vfjoo888/Super3D#building-from-source) says
(`cmake --build build --target super3d`). The changes:

| File | |
|---|---|
| `runtime/src/archipelago.cpp/.h` | The client: WebSocket (WinHTTP), the Archipelago tab and chat, the save scanner, items, links |
| `games/super3d/game.cpp` | The game hooks: green star count, character wheel, checkpoint flags, world locks, lives, timer, DeathLink |
| `runtime/src/hle_hid.cpp` | The pause-menu presses that take you out of a locked world |
| `runtime/src/overlay/*` | The Archipelago tab and the message feed |
| `recomp/emit.py` | Three functions the hooks replace always go through the call table |

The apworld's source is in [`worlds/sm3dw`](worlds/sm3dw); zip the `sm3dw` folder as `sm3dw.apworld`. The launcher is in
[`launcher/`](launcher): `python launcher/build_launcher.py <Super3D source>` (PyInstaller, Pillow, oead) makes the exe.
How the game side works (addresses, the save format, what was tried) is in [`docs/`](docs/reverse-engineering.md),
and [`tools/`](tools) has the helpers used to find it: `ap_xref.py` (strings, callers, disassembly of the game code),
`ap_save_watch.py` (shows what changes in the save as you play) and `ap_title_mod.py` (the title screen).

---

## Notes

This is an early version. What isn't there yet:

- **Power-up items** are in the pool but don't do anything yet, and logic doesn't yet ask for specific power-ups or
  characters for the stars and stamps that need them.
- Coin filler doesn't add coins yet.
- A locked course still loads before you're taken out (about 10 seconds); stopping it on the map needs more digging.
- *Bowser's Fury* has no checks.

---

<div align="center">

Built on [Super3D](https://github.com/vfjoo888/Super3D) by vfjoo888 and [Archipelago](https://archipelago.gg).<br>
The title uses [Lilita One](https://fonts.google.com/specimen/Lilita+One) by Juan Montoreano (SIL Open Font License, `tools/fonts/OFL.txt`).<br>
*Super Mario 3D World* is © Nintendo; this project is not affiliated with Nintendo.

</div>
