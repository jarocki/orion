#!/usr/bin/env python3
"""Measure the UEFI GRUB menu's text contrast from what GRUB will draw.

Usage: check_grub_menu_contrast.py GRUB_CFG BACKGROUND_PNG [MIN_RATIO]

DEC-PHASE13-106. GRUB's named colours are the 16 VGA colours (grub 2.12,
grub-core/video/fb/video_fb.c); a "black" background is drawn transparent
over a background_image (grub-core/term/gfxterm.c). Checks, with WCAG 2
contrast ratios, against MIN_RATIO (default 7.0):
  1. menu_color_highlight inside the `if background_image` branch:
     foreground vs its (opaque) background colour;
  2. menu_color_normal's foreground vs the BRIGHTEST pixel of the background
     image under the entries: rows 70-161 of the screen at 1024x768 and at
     800x600 (the two gfxmode candidates before `auto`), i.e. image rows
     70-206 of a 1024x768 image, columns 20-1004.
stdlib only (the PNG is decoded here), so it runs on any CI host.
Prints one line per check; exits 1 if any is below MIN_RATIO.
"""
import re
import struct
import sys
import zlib

PALETTE = {
    "black": (0x00, 0x00, 0x00), "blue": (0x00, 0x00, 0xA8), "green": (0x00, 0xA8, 0x00),
    "cyan": (0x00, 0xA8, 0xA8), "red": (0xA8, 0x00, 0x00), "magenta": (0xA8, 0x00, 0xA8),
    "brown": (0xA8, 0x54, 0x00), "light-gray": (0xA8, 0xA8, 0xA8), "dark-gray": (0x54, 0x54, 0x54),
    "light-blue": (0x54, 0x54, 0xFE), "light-green": (0x54, 0xFE, 0x54), "light-cyan": (0x54, 0xFE, 0xFE),
    "light-red": (0xFE, 0x54, 0x54), "light-magenta": (0xFE, 0x54, 0xFE), "yellow": (0xFE, 0xFE, 0x54),
    "white": (0xFE, 0xFE, 0xFE),
}


def lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(l1, l2):
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def png_rows(path):
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos, idat = 8, b""
    w = h = bpp = None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or inter:
                raise ValueError(f"{path}: need 8-bit RGB/RGBA non-interlaced")
            bpp = 4 if ctype == 6 else 3
        elif typ == b"IDAT":
            idat += body
    raw = zlib.decompress(idat)
    stride, rows, prev, i = w * bpp, [], bytearray(w * bpp), 0
    for _ in range(h):
        f, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line))
        prev = line
    return w, h, bpp, rows


def main(argv):
    cfg, png = argv[1], argv[2]
    need = float(argv[3]) if len(argv) > 3 else 7.0
    text = open(cfg).read()
    m = re.search(r"if background_image[^\n]*\n(.*?)\n\s*else", text, re.S)
    if not m:
        print("FAIL no `if background_image ... else` branch in", cfg)
        return 1
    branch = m.group(1)
    colours = dict(re.findall(r"set (menu_color_\w+)=(\S+)", branch))
    ok = True
    hl = colours.get("menu_color_highlight", "")
    fg, _, bg = hl.partition("/")
    if fg not in PALETTE or bg not in PALETTE or bg == "black":
        print(f"FAIL highlight '{hl}': not two named colours with an opaque background")
        return 1
    r = ratio(lum(PALETTE[fg]), lum(PALETTE[bg]))
    print(f"{'ok  ' if r >= need else 'FAIL'} highlight {hl}: {r:.2f}:1 (need {need})")
    ok &= r >= need
    nfg = colours.get("menu_color_normal", "").partition("/")[0]
    if nfg not in PALETTE:
        print(f"FAIL normal colour '{colours.get('menu_color_normal')}'")
        return 1
    w, h, bpp, rows = png_rows(png)
    y0, y1 = int(70 * h / 768), int(206 * h / 768)
    x0, x1 = int(20 * w / 1024), int(1004 * w / 1024)
    brightest = max(lum(rows[y][x * bpp:x * bpp + 3]) for y in range(y0, y1 + 1) for x in range(x0, x1))
    r = ratio(lum(PALETTE[nfg]), brightest)
    print(f"{'ok  ' if r >= need else 'FAIL'} entries ({nfg}) over the brightest background pixel under them: {r:.2f}:1 (need {need})")
    ok &= r >= need
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
