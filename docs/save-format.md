# GameData.bin map (from save-mapping/changes.log)

Four save files (File 1-4), 0x1694 bytes apart; the last one played is the u32 at 0x20 (0 = File 1).

Course record: `0x12d9 + file * 0x1694 + (course_id - 1) * 0x20` (course ids from StageList.byml; Super Bell Hill = 1).

| offset | what | seen |
|---|---|---|
| +0x00 | state bits: 0 open, 1 cleared, 3-7 seem to be the character who cleared it (0x0b = cleared as Mario) | SBH 00->0b on first clear; Koopa Cave 00->01 (opened) then 0b |
| +0x02 | stamp collected | Mount Beanpole stamp-only run: 01 |
| +0x08 | float, best goal pole height (1.0 = top) | 0.228 low grab, then 1.0 |
| +0x0c | best time / score (u32?) | changes each better run |
| +0x14 | green stars, bit n = star n+1 | 01, 03, 07 |
| +0x18 | all green stars collected (likely) | not set on the stamp-only run |

Blockades use the same record (Chargin' Chuck = course 11: 0x1419). Checkpoint flags are not saved (none seen).
Header 0x00-0x03 is a checksum (changes every save). 0x4c/0x60/0xe0.. are play counters.

Checksum: u32 LE at 0x00 = CRC32 of bytes 0x04..end. Editing works when the game is closed.
