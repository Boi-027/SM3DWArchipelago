"""Address cross-references in main.bin (flat image): which code builds an address with ADRP + ADD/LDR.

    python tools/ap_xref.py <main.bin> index            # writes <main.bin>.xref (once, ~1 min)
    python tools/ap_xref.py <main.bin> str <text>       # where a C string is, and the code that uses it
    python tools/ap_xref.py <main.bin> calls <offset>   # BL call sites of a function
    python tools/ap_xref.py <main.bin> dis <offset> [n] # disassemble n instructions
    python tools/ap_xref.py <main.bin> func <offset>    # the start of the function holding an offset (after a ret)
"""
import pickle
import struct
import sys

TEXT_END = 0x009C4A90  # main's text size (exefs/main NSO header); ro starts at 0x9c5000


def words(img):
    n = min(len(img), TEXT_END) // 4
    return struct.unpack_from(f"<{n}I", img, 0)


def build_index(img):
    w = words(img)
    refs, calls = {}, {}
    for i, ins in enumerate(w):
        if ins & 0x9F000000 == 0x90000000:  # ADRP
            rd = ins & 31
            imm = ((ins >> 29) & 3) | (((ins >> 5) & 0x7FFFF) << 2)
            if imm & (1 << 20):
                imm -= 1 << 21
            page = ((i * 4) & ~0xFFF) + (imm << 12)
            for j in range(i + 1, min(i + 6, len(w))):
                nxt = w[j]
                if nxt & 0xFFC00000 == 0x91000000 and (nxt >> 5) & 31 == rd:  # ADD Xd, Xn, #imm
                    refs.setdefault(page + ((nxt >> 10) & 0xFFF), []).append(i * 4)
                    break
                if nxt & 0x3B000000 == 0x39000000 and (nxt >> 5) & 31 == rd:  # LDR/STR (unsigned offset)
                    size = nxt >> 30
                    refs.setdefault(page + (((nxt >> 10) & 0xFFF) << size), []).append(i * 4)
                    break
        elif ins & 0xFC000000 == 0x94000000:  # BL
            imm = ins & 0x3FFFFFF
            if imm & (1 << 25):
                imm -= 1 << 26
            calls.setdefault(i * 4 + imm * 4, []).append(i * 4)
    return refs, calls


def load(path):
    with open(path + ".xref", "rb") as f:
        return pickle.load(f)


def dis(img, off, n=40):
    from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for ins in md.disasm(img[off:off + n * 4], off):
        print(f"  {ins.address:08x}: {ins.mnemonic:8} {ins.op_str}")


def func_start(img, off):
    w = words(img)
    i = off // 4
    while i > 0 and w[i - 1] != 0xD65F03C0:  # ret
        i -= 1
    return i * 4


def main():
    path, cmd = sys.argv[1], sys.argv[2]
    img = open(path, "rb").read()
    if cmd == "index":
        with open(path + ".xref", "wb") as f:
            pickle.dump(build_index(img), f)
        return
    if cmd == "dis":
        dis(img, int(sys.argv[3], 16), int(sys.argv[4]) if len(sys.argv) > 4 else 40)
        return
    if cmd == "func":
        print(hex(func_start(img, int(sys.argv[3], 16))))
        return
    refs, calls = load(path)
    if cmd == "str":
        needle = sys.argv[3].encode() + b"\0"
        at = img.find(needle)
        while at >= 0:
            if img[at - 1] == 0:  # the whole string, not a tail of another
                users = refs.get(at, [])
                print(f"string at {at:#x}: {len(users)} refs " + " ".join(
                    f"{u:#x}(fn {func_start(img, u):#x})" for u in users[:20]))
            at = img.find(needle, at + 1)
    elif cmd == "calls":
        target = int(sys.argv[3], 16)
        sites = calls.get(target, [])
        print(f"{len(sites)} calls: " + " ".join(f"{s:#x}(fn {func_start(img, s):#x})" for s in sites[:40]))
    elif cmd == "refs":
        target = int(sys.argv[3], 16)
        print(" ".join(f"{s:#x}(fn {func_start(img, s):#x})" for s in refs.get(target, [])[:40]))


if __name__ == "__main__":
    assert struct.pack("<I", 0xD65F03C0) == b"\xc0\x03\x5f\xd6"
    main()
