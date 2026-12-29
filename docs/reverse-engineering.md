# Archipelago: how the game side works

Game code 1.2.2 (`data/game/build-id.txt`). Offsets are main-module relative; `tools/ap_xref.py` finds more
(strings, callers, disassembly) in `data/analysis/main.bin`.

## Files
- `runtime/src/archipelago.cpp`: client (WinHTTP WebSocket, JSON, tab, feed), save scanner, item state.
- `games/super3d/game.cpp`: hooks (search "Archipelago").
- `worlds/sm3dw`: the APWorld; `data.py` is generated from StageList.byml / StageName.msbt / stage maps.
- `recomp/emit.py` (the install runs its own copy, `game-build/recomp/emit.py`): `HOOKABLE` lists functions whose
  direct calls go through `nx::call`, so a table hook replaces them. Changing it needs the game code built again
  (`gamebuild.py build --force`, ~4 min).
- Save layout: [`save-format.md`](save-format.md).
- Title screen: `tools/ap_title_mod.py` (TitleLogo.szs, RCS_TopMenu.szs and RCS_TopMenu.msbt, into `data/mods/Archipelago`).

## Checks (from the save, `../save-mapping/MAP.md`)
Four save files, 0x1694 apart. Played one: save manager (game data +8) +0x20, in its array at +0x18; only valid once playing
(File 1 at the title), so it is read from the lives counter hook. Course record `0x12d9 + file * 0x1694 + (id - 1) * 0x20`: +0 state (bit 0 open, bit 1 cleared, bits 3-7 seem to be the character who cleared it), +2 stamp, +8 best pole height (float, 1 = top),
+0x14 green star bits. CRC32 of bytes 4.. at offset 0. Checkpoint flags are not saved: 3D World's flag (receiveMsg 0x1f4910) calls 0x443750 from 0x1f4c84 only on
a touch (in HOOKABLE, hooked for that caller), sending course * stride + 3. Tested on Super Bell Hill.
(0x2b73e0 / 0x41eeb0 is Bowser's Fury's flag, not called in 3D World courses.)

## Items
- Green Stars: `calc_total_green_star_num` (vtable target) returns the Green Star items received.
- Worlds: game data (x0 of calc_total) +0x9c = current course id (the last course played: on the map it does not
  follow the node Mario stands on). In a course of a world not unlocked, the runtime presses Pause, Down, Down, A, A,
  Right, A, A for the player (archipelago.cpp kExitCourse, through hle_hid.cpp read()): the menu drops the first A
  after its cursor moves. Retried only while the course clock runs (the timer hook also runs while paused).
  Tried and not working: StageInfo GreenStarLock (+0x10) is only checked by star-gate blocks on the map; clearing a
  live record's "open" bit ([game data +0xc0]+8, 0x1c per course, bit 0) doesn't stop entry either.
- Stage list: game data +8 -> holder (+0x38) -> manager (+0) -> StageList: +0x10 count, +0x18 StageInfo[0x40]
  (+0 world counted from 1, +8 CourseId, +0xc GreenStarNum, +0x10 GreenStarLock).
- Characters (0 Mario, 1 Luigi, 2 Peach, 3 Toad, 4 Rosalina): `0x417b00` wheel count (4 + Rosalina flag) -> 5 while
  playing a seed; `0x4260b0(x0, chara, x2)` "who has this character" -> answers taken (3) for characters not received,
  when called from the wheel code (0x182000-0x18c000). Both are in HOOKABLE.
- 1-Up, traps, DeathLink: lives at PlayerData +0x80 (`player_data_get/add_life` hooks), timer at +0x38 of the
  course timer (`timer_nrv_countdown` hook).
