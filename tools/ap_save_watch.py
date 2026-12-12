"""Watches GameData.bin and logs what changes each time the game saves (for mapping AP checks).

    python tools/ap_save_watch.py <path to GameData.bin> <log file>

Every write: the time, then one line per changed byte (offset, old -> new, which bits turned on / off).
Ctrl+C to stop. Each version is also kept next to the log (save-NNN.bin) to compare again later.
"""
import os
import shutil
import sys
import time


def diff(old: bytes, new: bytes) -> list[str]:
    out = []
    for i in range(min(len(old), len(new))):
        if old[i] != new[i]:
            on, off = new[i] & ~old[i], old[i] & ~new[i]
            out.append(f"  0x{i:05x}: {old[i]:02x} -> {new[i]:02x}  on={on:08b} off={off:08b}")
    return out


def main() -> None:
    path, log = sys.argv[1], sys.argv[2]
    folder = os.path.dirname(os.path.abspath(log))
    prev = open(path, "rb").read()
    prev_mtime = os.path.getmtime(path)
    n = 0
    shutil.copy(path, os.path.join(folder, f"save-{n:03d}.bin"))
    print(f"watching {path}", flush=True)
    while True:
        time.sleep(0.5)
        try:
            mtime = os.path.getmtime(path)
            if mtime == prev_mtime:
                continue
            time.sleep(0.3)  # let the write finish
            cur = open(path, "rb").read()
        except OSError:
            continue
        prev_mtime = mtime
        lines = diff(prev, cur)
        if not lines:
            continue
        n += 1
        shutil.copy(path, os.path.join(folder, f"save-{n:03d}.bin"))
        with open(log, "a") as f:
            f.write(f"== save {n} at {time.strftime('%H:%M:%S')}: {len(lines)} bytes changed\n" + "\n".join(lines) + "\n")
        print(f"save {n}: {len(lines)} bytes changed", flush=True)
        prev = cur


if __name__ == "__main__":
    assert diff(b"\x00\x01", b"\x01\x01") == ["  0x00000: 00 -> 01  on=00000001 off=00000000"]
    main()
