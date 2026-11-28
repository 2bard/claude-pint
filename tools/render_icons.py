#!/usr/bin/env python3
"""Render the pint-glass menu bar icons, one per percent, for light and dark
menu bars. Standard library only (no Pillow needed).

    python3 tools/render_icons.py [OUT_DIR]          # writes OUT_DIR/{dark,light}/pint-NNN.png
    python3 tools/render_icons.py --preview FILE.png # contact sheet for eyeballing changes
"""
import os
import struct
import sys
import zlib

# Canvas is @2x: 24x36 px => 12x18 pt in the menu bar.
W, H = 24, 36
SS = 5  # supersamples per axis, for anti-aliasing

CX = 12.0
Y_TOP, Y_BOT = 1.5, 34.5   # glass rim and base (outer)
WALL = 1.5                 # side wall thickness
BASE = 2.4                 # thick pint-glass base
CORNER = 1.6               # rounded bottom corners
Y_FULL = 4.2               # top of the head when the pint is full
Y_INNER_BOT = Y_BOT - BASE

# Nonic pint profile: (y, half-width). Straight lip, the bulge, then a taper.
PROFILE = [(Y_TOP, 9.0), (4.2, 9.0), (7.4, 10.4), (10.6, 9.3), (Y_BOT, 7.0)]

BEER_TOP = (0.93, 0.62, 0.18)   # amber bitter
BEER_BOT = (0.66, 0.34, 0.06)
FOAM = (1.00, 0.97, 0.88)
BUBBLE = (1.00, 0.84, 0.50)
BUBBLES = [(10.0, 30.5, 0.55), (14.2, 26.0, 0.5), (11.6, 20.5, 0.45), (13.4, 15.5, 0.45)]
LACE_MARKS = (0.8, 0.6, 0.4, 0.2)  # rings of foam left behind as it's drunk

THEMES = {
    "dark": dict(glass=(1, 1, 1, 0.88), empty=(1, 1, 1, 0.10),
                 shine=(1, 1, 1, 0.40), lace=(1.0, 0.97, 0.90, 0.45)),
    "light": dict(glass=(0, 0, 0, 0.72), empty=(0, 0, 0, 0.05),
                  shine=(1, 1, 1, 0.55), lace=(0.45, 0.40, 0.30, 0.45)),
}


def smooth(t):
    return t * t * (3 - 2 * t)


def half_width(y):
    if y <= PROFILE[0][0]:
        return PROFILE[0][1]
    for (y0, w0), (y1, w1) in zip(PROFILE, PROFILE[1:]):
        if y <= y1:
            t = (y - y0) / (y1 - y0)
            # Ease only the bulge; keep the long taper straight.
            return w0 + (w1 - w0) * (smooth(t) if y1 <= 10.6 else t)
    return PROFILE[-1][1]


def inside_outer(x, y):
    if y < Y_TOP or y > Y_BOT:
        return False
    hw = half_width(y)
    dx = abs(x - CX)
    if dx > hw:
        return False
    if y > Y_BOT - CORNER and dx > hw - CORNER:
        cx, cy = hw - CORNER, Y_BOT - CORNER
        return (dx - cx) ** 2 + (y - cy) ** 2 <= CORNER ** 2
    return True


def inside_inner(x, y):
    # Open at the top, so no rim wall.
    return Y_TOP - 1 <= y <= Y_INNER_BOT and abs(x - CX) <= half_width(y) - WALL


def level_y(level):
    return Y_INNER_BOT - level * (Y_INNER_BOT - Y_FULL)


def over(dst, rgb, a):
    r, g, b = rgb
    dr, dg, db, da = dst
    return (r * a + dr * (1 - a), g * a + dg * (1 - a), b * a + db * (1 - a), a + da * (1 - a))


def mix(c0, c1, t):
    return tuple(a + (b - a) * t for a, b in zip(c0, c1))


def sample(x, y, level, theme):
    """Premultiplied RGBA of one subsample."""
    th = THEMES[theme]
    px = (0.0, 0.0, 0.0, 0.0)
    inner = inside_inner(x, y)

    if inner:
        px = over(px, th["empty"][:3], th["empty"][3])

        yl = level_y(level)
        liquid_h = Y_INNER_BOT - yl
        foam_h = 0.0 if level <= 0 else min(1.2 + 2.6 * level, max(liquid_h * 0.6, 0.6))

        # Lacing: thin dotted foam rings where the level used to be.
        for mark in LACE_MARKS:
            if level < mark - 0.04:
                ym = level_y(mark)
                if abs(y - ym) < 0.35 and int((x + mark * 7) * 1.4) % 3:
                    px = over(px, th["lace"][:3], th["lace"][3])

        if level > 0 and y >= yl:
            if y < yl + foam_h:
                px = over(px, FOAM, 1.0)
            else:
                t = (y - (yl + foam_h)) / max(Y_INNER_BOT - (yl + foam_h), 0.01)
                beer = mix(BEER_TOP, BEER_BOT, t)
                for bx, by, br in BUBBLES:
                    if by > yl + foam_h + br and (x - bx) ** 2 + (y - by) ** 2 <= br * br:
                        beer = BUBBLE
                px = over(px, beer, 1.0)

        # Highlight down the left of the glass.
        sx = CX - half_width(y) + WALL + 1.3
        if Y_TOP + 3 < y < Y_INNER_BOT - 2 and abs(x - sx) < 0.45:
            px = over(px, th["shine"][:3], th["shine"][3])
    elif inside_outer(x, y):
        px = over(px, th["glass"][:3], th["glass"][3])
    return px


def render(level, theme):
    """Rows of straight-alpha RGBA bytes."""
    rows = []
    n = SS * SS
    for j in range(H):
        row = bytearray()
        for i in range(W):
            r = g = b = a = 0.0
            for sj in range(SS):
                y = j + (sj + 0.5) / SS
                for si in range(SS):
                    pr, pg, pb, pa = sample(i + (si + 0.5) / SS, y, level, theme)
                    r += pr; g += pg; b += pb; a += pa
            r, g, b, a = r / n, g / n, b / n, a / n
            if a > 0:
                r, g, b = r / a, g / a, b / a
            row += bytes(int(max(0, min(1, v)) * 255 + 0.5) for v in (r, g, b, a))
        rows.append(bytes(row))
    return rows


def write_png(path, rows, w, h, dpi=144):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ppm = int(round(dpi / 0.0254))  # pHYs marks it @2x so AppKit sizes it in points
    raw = b"".join(b"\x00" + r for r in rows)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


def preview(path, scale=4):
    levels = [100, 85, 70, 55, 40, 25, 10, 3, 0]
    bgs = {"dark": (40, 40, 42), "light": (236, 236, 236)}
    pad = 8
    cw, ch = W * scale + pad, H * scale + pad
    sheet_w, sheet_h = cw * len(levels) + pad, ch * 2 + pad
    px = [[(0, 0, 0)] * sheet_w for _ in range(sheet_h)]
    for ti, (theme, bg) in enumerate(bgs.items()):
        for y in range(ti * ch, ti * ch + ch + pad):
            if y < sheet_h:
                px[y] = [bg] * sheet_w
        for li, lv in enumerate(levels):
            rows = render(lv / 100, theme)
            ox, oy = pad + li * cw, pad + ti * ch
            for j in range(H):
                for i in range(W):
                    r, g, b, a = rows[j][i * 4:i * 4 + 4]
                    a /= 255
                    c = tuple(int(cv * a + bv * (1 - a)) for cv, bv in zip((r, g, b), bg))
                    for dy in range(scale):
                        line = px[oy + j * scale + dy]
                        for dx in range(scale):
                            line[ox + i * scale + dx] = c
    rows = [bytes(v for c in line for v in (*c, 255)) for line in px]
    write_png(path, rows, sheet_w, sheet_h, dpi=72)


def main(argv):
    if len(argv) >= 2 and argv[0] == "--preview":
        preview(argv[1])
        print(f"preview written to {argv[1]}")
        return
    out = argv[0] if argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "icons")
    for theme in THEMES:
        d = os.path.join(out, theme)
        os.makedirs(d, exist_ok=True)
        for pct in range(101):
            write_png(os.path.join(d, f"pint-{pct:03d}.png"), render(pct / 100, theme), W, H)
    print(f"rendered 202 icons into {os.path.abspath(out)}")


if __name__ == "__main__":
    main(sys.argv[1:])
