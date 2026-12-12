"""Build the Archipelago title-screen mod from your own game files (no Nintendo files are shipped).

    python ap_title_mod.py <dump romfs> <Super3D data folder> <Archipelago icon.png>

Writes <data>/mods/Archipelago/romfs/:
  LayoutData/TitleLogo.szs: the logo with the Archipelago emblem in MARIO's O and "ARCHIPELAGO" under it
  LocalizedData/*En/MessageData/LayoutMessage.szs: the top menu says "Super Mario 3D World Archipelago"
Needs oead and Pillow.
"""
import io
import math
import os
import struct
import sys

import oead
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

TITLE = "Super Mario 3D World Archipelago"
LOGO_TEX = (1404, 960)  # the logo texture (SKPTitleLogo), found by its size
O_CENTER, EMBLEM = (1088, 308), 158  # the hole of MARIO's O in the 1404x960 logo texture, emblem size
OUTLINE = (47, 41, 44, 255)  # the logo's own dark outline
SLANT = 9  # degrees: the logo's lines rise to the right (3D WORLD's bottom edge, measured) while its upright
# edges stay vertical (MARIO's I): a vertical shear, not a rotation


def slant(img):
    k = math.tan(math.radians(SLANT))
    lift = math.ceil(k * img.width)
    return img.transform((img.width, img.height + lift), Image.AFFINE, (1, 0, 0, k, 1, -lift), Image.BICUBIC)
# the Archipelago circles, recoloured with the logo's letter colours (sampled from the texture)
AP_COLOURS = {(201, 115, 126): (232, 42, 28), (117, 194, 117): (67, 206, 28), (238, 227, 145): (255, 209, 0),
              (120, 126, 189): (81, 151, 222), (202, 148, 194): (250, 250, 250), (217, 160, 125): (255, 150, 0)}


# --- BNTX texture (BC7, block linear) -----------------------------------------------------------------------------
def gob_addr(x, y, wgobs, bh):  # x, y in 4x4 blocks of 16 bytes
    xb = x * 16
    return ((y // (8 * bh)) * 512 * bh * wgobs + (xb // 64) * 512 * bh + (y % (8 * bh) // 8) * 512
            + ((xb % 64) // 32) * 256 + ((y % 8) // 2) * 64 + ((xb % 32) // 16) * 32 + (y % 2) * 16)


def find_texture(d, name):
    count, infos = struct.unpack_from("<I", d, 0x24)[0], struct.unpack_from("<Q", d, 0x28)[0]
    for k in range(count):
        info = struct.unpack_from("<Q", d, infos + 8 * k)[0]
        w, h = struct.unpack_from("<ii", d, info + 0x24)
        if (w, h) == name:
            bh = 1 << (struct.unpack_from("<I", d, info + 0x34)[0] & 7)
            data = struct.unpack_from("<Q", d, struct.unpack_from("<Q", d, info + 0x70)[0])[0]
            assert struct.unpack_from("<I", d, info + 0x1C)[0] >> 8 == 0x20, "not BC7"
            return w, h, bh, data
    raise KeyError(name)


def find_rgba(d, size):
    count, infos = struct.unpack_from("<I", d, 0x24)[0], struct.unpack_from("<Q", d, 0x28)[0]
    for k in range(count):
        info = struct.unpack_from("<Q", d, infos + 8 * k)[0]
        if struct.unpack_from("<ii", d, info + 0x24) == size:
            assert struct.unpack_from("<I", d, info + 0x1C)[0] >> 8 == 0x0B, "not RGBA8"
            bh = 1 << (struct.unpack_from("<I", d, info + 0x34)[0] & 7)
            return bh, struct.unpack_from("<Q", d, struct.unpack_from("<Q", d, info + 0x70)[0])[0]
    raise KeyError(size)


def decode_bc7(blocks, w, h):
    hdr = struct.pack("<4sIIIIIII44x", b"DDS ", 124, 0x100F, h, w, len(blocks), 0, 1)
    pf = struct.pack("<II4sIIIII", 32, 4, b"DX10", 0, 0, 0, 0, 0)
    tail = struct.pack("<IIIII", 0x1000, 0, 0, 0, 0) + struct.pack("<IIIII", 98, 3, 0, 1, 0)
    im = Image.open(io.BytesIO(hdr + pf + tail + blocks))
    im.load()
    return im.convert("RGBA")


W6 = [0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64]


def encode_bc7_mode6(px):
    """One 4x4 block (16 RGBA tuples) as BC7 mode 6: endpoints on the principal axis, 16 levels."""
    mean = [sum(p[c] for p in px) / 16 for c in range(4)]
    axis = [1.0, 1.0, 1.0, 1.0]
    for _ in range(6):  # power iteration on the covariance
        nxt = [0.0] * 4
        for p in px:
            d = [p[c] - mean[c] for c in range(4)]
            dot = sum(d[c] * axis[c] for c in range(4))
            for c in range(4):
                nxt[c] += d[c] * dot
        n = max(abs(v) for v in nxt) or 1.0
        axis = [v / n for v in nxt]
    ts = [sum((p[c] - mean[c]) * axis[c] for c in range(4)) for p in px]
    lo, hi = min(ts), max(ts)
    norm = sum(a * a for a in axis) or 1.0
    ends = []
    for t in (lo, hi):
        v = [min(255, max(0, round(mean[c] + axis[c] * t / norm))) for c in range(4)]
        best = None
        for pb in (0, 1):
            q = [min(127, max(0, round((x - pb) / 2))) for x in v]
            err = sum(abs(((q[c] << 1) | pb) - v[c]) for c in range(4))
            if best is None or err < best[0]:
                best = (err, q, pb)
        ends.append(best[1:])
    e = [[(q << 1) | pb for q in qs] for qs, pb in ends]
    pal = [[((64 - wt) * e[0][c] + wt * e[1][c] + 32) >> 6 for c in range(4)] for wt in W6]
    idx = [min(range(16), key=lambda i: sum((pal[i][c] - p[c]) ** 2 for c in range(4))) for p in px]
    if idx[0] >= 8:  # the anchor index has an implicit 0 top bit
        ends.reverse()
        idx = [15 - i for i in idx]
    bits, pos = 1 << 6, 7

    def put(v, n):
        nonlocal bits, pos
        bits |= v << pos
        pos += n
    for c in range(4):
        put(ends[0][0][c], 7)
        put(ends[1][0][c], 7)
    put(ends[0][1], 1)
    put(ends[1][1], 1)
    put(idx[0], 3)
    for i in idx[1:]:
        put(i, 4)
    return bits.to_bytes(16, "little")


# --- the art ------------------------------------------------------------------------------------------------------
def emboss(layer, depth=4):
    """Give a flat RGBA piece the logo's look: dark outline, bevel light from the top left, shade underneath."""
    a = layer.getchannel("A")
    out = Image.new("RGBA", layer.size)
    ring = a.filter(ImageFilter.MaxFilter(13))
    shadow = ImageChops.offset(ring, depth, depth + 2)
    out.paste((20, 16, 18, 255), mask=shadow)
    out.paste(OUTLINE, mask=ring)
    body = layer.copy()
    grad = Image.linear_gradient("L").resize(layer.size)  # lighter at the top
    dark = Image.new("RGBA", layer.size, (0, 0, 0, 255))
    body = Image.composite(Image.blend(body, dark, 0.18), body, grad)
    out.alpha_composite(Image.composite(body, Image.new("RGBA", layer.size), a))
    hi = ImageChops.subtract(a, ImageChops.offset(a, 3, 3)).filter(ImageFilter.GaussianBlur(1.2))
    lo = ImageChops.subtract(a, ImageChops.offset(a, -3, -3)).filter(ImageFilter.GaussianBlur(1.2))
    out.paste((255, 255, 255), mask=hi.point(lambda v: v * 0.55))
    out.paste((0, 0, 0), mask=lo.point(lambda v: v * 0.35))
    return out


def ap_emblem(icon):
    s = EMBLEM
    pad = 24
    layer = Image.new("RGBA", (s + 2 * pad, s + 2 * pad))
    icon = icon.resize((s, s), Image.LANCZOS)
    px = icon.load()
    for y in range(s):
        for x in range(s):
            r, g, b, a = px[x, y]
            if a:
                src = min(AP_COLOURS, key=lambda c: (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2)
                px[x, y] = AP_COLOURS[src] + (a,)
    layer.alpha_composite(icon, (pad, pad))
    return slant(emboss(layer, depth=3))


def wordmark(width):
    """ARCHIPELAGO the way the logo's words are made: chunky yellow letters on a thick dark slab with depth."""
    font = ImageFont.truetype(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "LilitaOne-Regular.ttf"), 170)  # OFL
    box = font.getbbox("ARCHIPELAGO")
    pad = 70
    size = (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad)
    a = Image.new("L", size)
    ImageDraw.Draw(a).text((pad - box[0], pad - box[1]), "ARCHIPELAGO", font=font, fill=255)
    slab = a.filter(ImageFilter.MaxFilter(33)).filter(ImageFilter.GaussianBlur(1.5))
    slab = slab.point(lambda v: 255 if v > 100 else v * 2)
    out = Image.new("RGBA", size)
    for k in range(22, 0, -2):  # the slab's depth, darker as it goes back
        shade = 30 + k
        out.paste((shade, shade - 4, shade - 2, 255), mask=ImageChops.offset(slab, k // 3, k))
    out.paste(OUTLINE, mask=slab)
    hi = ImageChops.subtract(slab, ImageChops.offset(slab, 0, 4)).filter(ImageFilter.GaussianBlur(2))
    out.paste((110, 104, 106), mask=hi.point(lambda v: v * 0.8))  # the slab's lit top edge
    # letters: the yellow of 3D WORLD, light at the top, with their own small depth and bevel
    out.paste((200, 120, 0, 255), mask=ImageChops.offset(a, 0, 6))
    grad = Image.linear_gradient("L").resize(size)
    body = Image.composite(Image.new("RGBA", size, (255, 168, 0, 255)), Image.new("RGBA", size, (255, 226, 60, 255)), grad)
    out.paste(body, mask=a)
    top = ImageChops.subtract(a, ImageChops.offset(a, 0, 5)).filter(ImageFilter.GaussianBlur(1.5))
    out.paste((255, 250, 210), mask=top.point(lambda v: v * 0.85))
    bot = ImageChops.subtract(a, ImageChops.offset(a, 0, -5)).filter(ImageFilter.GaussianBlur(1.5))
    out.paste((215, 110, 0), mask=bot.point(lambda v: v * 0.7))
    art = out.resize((width, round(out.height * width / out.width)), Image.LANCZOS)
    return slant(art)


def additions(icon):
    """What the mod adds, on a clear canvas the size of the logo texture."""
    out = Image.new("RGBA", (1404, 960))
    em = ap_emblem(icon)
    out.alpha_composite(em, (O_CENTER[0] - em.width // 2, O_CENTER[1] - em.height // 2))
    wm = wordmark(820)
    out.alpha_composite(wm, (1404 - wm.width - 170, 960 - wm.height))
    return out


def edit_logo(img, icon):
    out = img.copy()
    out.alpha_composite(additions(icon))
    return out


# The top menu (pick 3D World or Bowser's Fury): its background art has the logo painted in, about 38% size.
MENU_SCALE = 0.376  # SUPER's left edge to the O's right edge, measured in both pictures
MENU_TEX, MENU_O = (1920, 1080), (1128, 398)  # the hole of MARIO's O in the art, measured


def patch_menu_bntx(d, icon):
    d = bytearray(d)
    (w, h), (bh, off) = MENU_TEX, find_rgba(d, MENU_TEX)
    wg = (w * 4 + 63) // 64
    addr = lambda x, y: off + gob_addr(x // 4, y, wg, bh)  # 16 bytes = 4 pixels
    buf = bytearray(w * h * 4)
    for y in range(h):
        for x in range(0, w, 4):
            a = addr(x, y)
            buf[(y * w + x) * 4:(y * w + x + 4) * 4] = d[a:a + 16]
    art = Image.frombytes("RGBA", (w, h), bytes(buf))
    s = MENU_SCALE
    add = additions(icon)
    add = add.resize((round(add.width * s), round(add.height * s)), Image.LANCZOS)
    art.alpha_composite(add, (round(MENU_O[0] - O_CENTER[0] * s), round(MENU_O[1] - O_CENTER[1] * s)))
    new = art.tobytes()
    for y in range(h):
        for x in range(0, w, 4):
            o = (y * w + x) * 4
            if new[o:o + 16] != buf[o:o + 16]:
                a = addr(x, y)
                d[a:a + 16] = new[o:o + 16]
    print(f"menu art: scale {s:.3f}")
    return bytes(d), art


# --- files --------------------------------------------------------------------------------------------------------
def patch_bntx(d, icon):
    d = bytearray(d)
    w, h, bh, off = find_texture(d, LOGO_TEX)
    bw, bhh = (w + 3) // 4, (h + 3) // 4
    wg = (bw * 16 + 63) // 64
    lin = bytearray(bw * bhh * 16)
    for y in range(bhh):
        for x in range(bw):
            a = off + gob_addr(x, y, wg, bh)
            lin[(y * bw + x) * 16:(y * bw + x + 1) * 16] = d[a:a + 16]
    old = decode_bc7(bytes(lin), w, h)
    new = edit_logo(old, icon)
    po, pn = old.load(), new.load()
    changed = 0
    for by in range(bhh):
        for bx in range(bw):
            px = [pn[min(w - 1, bx * 4 + i % 4), min(h - 1, by * 4 + i // 4)] for i in range(16)]
            if all(px[i] == po[min(w - 1, bx * 4 + i % 4), min(h - 1, by * 4 + i // 4)] for i in range(16)):
                continue
            a = off + gob_addr(bx, by, wg, bh)
            d[a:a + 16] = encode_bc7_mode6(px)
            changed += 1
    print(f"logo: {changed} blocks re-encoded")
    return bytes(d), new


def msbt_set(d, label, text):
    d = bytearray(d)
    n = struct.unpack_from("<H", d, 0xE)[0]
    o, secs = 0x20, []
    for _ in range(n):
        secs.append((bytes(d[o:o + 4]), o, struct.unpack_from("<I", d, o + 4)[0]))
        o = (o + 16 + secs[-1][2] + 15) & ~15
    idx = None
    for mg, so, sz in secs:
        if mg == b"LBL1":
            p0 = so + 16
            for i in range(struct.unpack_from("<I", d, p0)[0]):
                nl, off = struct.unpack_from("<II", d, p0 + 4 + i * 8)
                p = p0 + off
                for _ in range(nl):
                    ln = d[p]
                    if d[p + 1:p + 1 + ln].decode() == label:
                        idx = struct.unpack_from("<I", d, p + 1 + ln)[0]
                    p += 5 + ln
    assert idx is not None, label
    mg, so, sz = next(s for s in secs if s[0] == b"TXT2")
    p0 = so + 16
    cnt = struct.unpack_from("<I", d, p0)[0]
    offs = [struct.unpack_from("<I", d, p0 + 4 + 4 * i)[0] for i in range(cnt)] + [sz]
    strs = [bytes(d[p0 + offs[i]:p0 + offs[i + 1]]) for i in range(cnt)]
    strs[idx] = (text + "\0").encode("utf-16-le")
    body = struct.pack("<I", cnt)
    pos = 4 + 4 * cnt
    for s in strs:
        body += struct.pack("<I", pos)
        pos += len(s)
    body += b"".join(strs)
    sec = b"TXT2" + struct.pack("<I", len(body)) + b"\0" * 8 + body
    sec += b"\xab" * (-len(sec) % 16)
    end = (so + 16 + sz + 15) & ~15
    out = d[:so] + sec + d[end:]
    struct.pack_into("<I", out, 0x12, len(out))
    return bytes(out)


def resarc(sarc, changes):
    w = oead.SarcWriter.from_sarc(sarc)
    # the GPU textures need their alignment kept: a layout archive at 0x2000, a BNTX at 0x1000 (as Nintendo packs them)
    w.add_alignment_requirement("lyarc", 0x2000)
    w.add_alignment_requirement("bntx", 0x1000)
    for k, v in changes.items():
        w.files[k] = v
    return bytes(w.write()[1])


def main():
    romfs, data_root, icon_path = sys.argv[1:4]
    out = os.path.join(data_root, "mods", "Archipelago", "romfs")
    icon = Image.open(icon_path).convert("RGBA")
    icon = icon.crop(icon.getbbox())
    side = max(icon.size)
    sq = Image.new("RGBA", (side, side))
    sq.alpha_composite(icon, ((side - icon.width) // 2, (side - icon.height) // 2))

    src = os.path.join(romfs, "LayoutData", "TitleLogo.szs")
    outer = oead.Sarc(oead.yaz0.decompress(open(src, "rb").read()))
    lyarc = oead.Sarc(bytes(outer.get_file("layout.lyarc").data))
    bntx, preview = patch_bntx(bytes(lyarc.get_file("timg/__Combined.bntx").data), sq)
    new_lyarc = resarc(lyarc, {"timg/__Combined.bntx": bntx})
    dst = os.path.join(out, "LayoutData", "TitleLogo.szs")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "wb").write(oead.yaz0.compress(resarc(outer, {"layout.lyarc": new_lyarc})))
    preview.save(os.path.join(data_root, "mods", "Archipelago", "logo-preview.png"))

    src = os.path.join(romfs, "LayoutData", "RCS_TopMenu.szs")
    outer = oead.Sarc(oead.yaz0.decompress(open(src, "rb").read()))
    lyarc = oead.Sarc(bytes(outer.get_file("layout.lyarc").data))
    name = next(f.name for f in lyarc.get_files() if f.name.endswith(".bntx"))
    bntx, art = patch_menu_bntx(bytes(lyarc.get_file(name).data), sq)
    dst = os.path.join(out, "LayoutData", "RCS_TopMenu.szs")
    open(dst, "wb").write(oead.yaz0.compress(resarc(outer, {"layout.lyarc": resarc(lyarc, {name: bntx})})))
    art.save(os.path.join(data_root, "mods", "Archipelago", "menu-preview.png"))

    loc = os.path.join(romfs, "LocalizedData")
    for region in sorted(os.listdir(loc)):
        src = os.path.join(loc, region, "MessageData", "LayoutMessage.szs")
        if not region.endswith("En") or not os.path.exists(src):
            continue
        s = oead.Sarc(oead.yaz0.decompress(open(src, "rb").read()))
        msbt = msbt_set(bytes(s.get_file("RCS_TopMenu.msbt").data), "RCS_TopMenu_3DWorldPlay", TITLE)
        dst = os.path.join(out, "LocalizedData", region, "MessageData", "LayoutMessage.szs")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(oead.yaz0.compress(resarc(s, {"RCS_TopMenu.msbt": msbt})))
        print("text:", region)


if __name__ == "__main__":
    main()
