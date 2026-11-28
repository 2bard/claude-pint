#!/usr/bin/env python3
"""Render the tray icons for every style, one per percent, for dark and light
menu bars and taskbars. Standard library only (no Pillow needed).

    python3 tools/render_icons.py [OUT_DIR]
        writes OUT_DIR/<style>/<theme>/NNN.png (default OUT_DIR: icons/),
        which the Go app embeds
    python3 tools/render_icons.py --preview FILE.png [STYLE ...]
        contact sheet for eyeballing design changes

How drawing works: each style is a class whose sample(x, y, level, theme)
returns the colour at one point of a @2x canvas (W x H pixels). render()
averages SS x SS samples per pixel for anti-aliasing. Glasses subclass Glass
and smokes subclass Cig, mostly by overriding shape and colour attributes.
render_set() centres each icon on a canvas of its style's ASPECT (width/height):
square for the glasses, a little wider for the cig and herb.
"""
import math
import os
import struct
import sys
import zlib
from functools import cached_property
from multiprocessing import Pool

SS = 5  # supersamples per axis, for anti-aliasing
CLEAR = (0.0, 0.0, 0.0, 0.0)

THEME = {
    "dark": dict(outline=(1, 1, 1, 0.88), empty=(1, 1, 1, 0.10), shine=(1, 1, 1, 0.40),
                 lace=(1.0, 0.97, 0.90, 0.45), steam=(1, 1, 1, 0.55),
                 smoke=(0.88, 0.88, 0.88, 0.70), edge=(1, 1, 1, 0.30)),
    "light": dict(outline=(0, 0, 0, 0.72), empty=(0, 0, 0, 0.05), shine=(1, 1, 1, 0.55),
                  lace=(0.45, 0.40, 0.30, 0.45), steam=(0, 0, 0, 0.35),
                  smoke=(0.30, 0.30, 0.30, 0.60), edge=(0, 0, 0, 0.60)),
}


# ---------------------------------------------------------------- helpers

def over(px, rgb, a):
    """Composite a straight colour over a premultiplied pixel."""
    if a <= 0:
        return px
    r, g, b = rgb
    dr, dg, db, da = px
    return (r * a + dr * (1 - a), g * a + dg * (1 - a), b * a + db * (1 - a), a + da * (1 - a))


def over_rgba(px, rgba):
    return over(px, rgba[:3], rgba[3])


def mix(c0, c1, t):
    t = max(0.0, min(1.0, t))
    return tuple(a + (b - a) * t for a, b in zip(c0, c1))


def shade(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


def smooth(t):
    return t * t * (3 - 2 * t)


def speck(x, y, scale, seed, density):
    """Deterministic pseudo-random dots."""
    i, j = int(x * scale), int(y * scale)
    h = ((i * 73856093) ^ (j * 19349663) ^ (seed * 83492791)) & 0xFFFFFF
    h = (h * 2654435761) & 0xFFFFFF
    return h / 0xFFFFFF < density


def rounded_box(px, py, cx, cy, hw, hh, r, angle=0.0):
    """Signed distance to a rounded rectangle (negative inside)."""
    dx, dy = px - cx, py - cy
    if angle:
        c, s = math.cos(angle), math.sin(angle)
        dx, dy = c * dx + s * dy, -s * dx + c * dy
    qx, qy = abs(dx) - hw + r, abs(dy) - hh + r
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r


def hermite(points, y):
    """Smooth curve through (y, value) points."""
    n = len(points)
    if y <= points[0][0]:
        return points[0][1]
    if y >= points[-1][0]:
        return points[-1][1]

    def slope(k):
        a, b = (max(k - 1, 0), min(k + 1, n - 1))
        return (points[b][1] - points[a][1]) / (points[b][0] - points[a][0])

    for k in range(n - 1):
        (y0, w0), (y1, w1) = points[k], points[k + 1]
        if y <= y1:
            h = y1 - y0
            t = (y - y0) / h
            t2, t3 = t * t, t * t * t
            return ((2 * t3 - 3 * t2 + 1) * w0 + (t3 - 2 * t2 + t) * h * slope(k)
                    + (-2 * t3 + 3 * t2) * w1 + (t3 - t2) * h * slope(k + 1))
    return points[-1][1]


# ---------------------------------------------------------------- glasses

LACE_MARKS = (0.8, 0.6, 0.4, 0.2)  # levels where foam rings are left behind
LACE_SLIDE = 0.35  # rings slide down at this fraction of the speed the beer drops

class Glass:
    """A side-on glass or mug that empties from the top down."""
    W, H = 24, 36            # pixels, @2x
    ASPECT = 1.0             # icon canvas width / height
    cx = 12.0
    y_top, y_bot = 1.5, 34.5  # rim and base (outer)
    wall, base, corner = 1.5, 2.4, 1.6
    profile = [(1.5, 9.0), (34.5, 7.0)]  # (y, half-width)
    spline = False           # smooth curve through the profile, else straight segments
    eased = ()               # straight-segment indices to ease
    y_full = 4.2             # top of the drink when full
    liquid_top = (0.93, 0.62, 0.18)
    liquid_bot = (0.66, 0.34, 0.06)
    liquid_alpha = {"dark": 1.0, "light": 1.0}
    head = None              # foam colour
    head_min, head_gain = 1.2, 2.6
    surface = None           # {theme: rgba} thin line on top of the drink
    lace = False             # foam rings left on the glass
    bubbles = ()
    bubble = (1.0, 0.84, 0.50)
    shine = True
    shine_from = None        # y where the highlight starts (default: just below the rim)
    handle = None            # (cx, cy, r_out, r_in)
    by_volume = False        # level tracks volume rather than height

    @property
    def y_inner_bot(self):
        return self.y_bot - self.base

    def half_width(self, y):
        if self.spline:
            return hermite(self.profile, y)
        p = self.profile
        if y <= p[0][0]:
            return p[0][1]
        for k, ((y0, w0), (y1, w1)) in enumerate(zip(p, p[1:])):
            if y <= y1:
                t = (y - y0) / (y1 - y0)
                if k in self.eased:
                    t = smooth(t)
                return w0 + (w1 - w0) * t
        return p[-1][1]

    def inside_outer(self, x, y):
        if y < self.y_top or y > self.y_bot:
            return False
        hw = self.half_width(y)
        dx = abs(x - self.cx)
        if dx > hw:
            return False
        c = self.corner
        if y > self.y_bot - c and dx > hw - c:
            return (dx - (hw - c)) ** 2 + (y - (self.y_bot - c)) ** 2 <= c * c
        return True

    def inside_inner(self, x, y):
        # Open at the top, so no rim wall.
        return self.y_top <= y <= self.y_inner_bot and abs(x - self.cx) <= self.half_width(y) - self.wall

    def in_handle(self, x, y):
        if not self.handle:
            return False
        hx, hy, ro, ri = self.handle
        d = math.hypot(x - hx, y - hy)
        return ri <= d <= ro and x > self.cx + self.half_width(y) - 0.5

    def level_y(self, level):
        """The y of the drink's surface at a fill level from 0 to 1."""
        if not self.by_volume:
            return self.y_inner_bot - level * (self.y_inner_bot - self.y_full)
        if level <= 0:
            return self.y_inner_bot
        for y, fraction in self._volume_table:
            if fraction >= level:
                return y
        return self.y_full

    @cached_property
    def _volume_table(self):
        """(y, fraction of total volume below y) going up from the bottom,
        treating the vessel as round so volume grows with width squared."""
        step, y, total, rows = 0.05, self.y_inner_bot, 0.0, []
        while y > self.y_full:
            total += max(self.half_width(y) - self.wall, 0) ** 2 * step
            y -= step
            rows.append((y, total))
        return [(y, v / total) for y, v in rows]

    def head_height(self, level):
        """Thickness of the foam head, which shrinks as the drink goes down."""
        if not self.head or level <= 0:
            return 0.0
        liquid_h = self.y_inner_bot - self.level_y(level)
        return min(self.head_min + self.head_gain * level, max(liquid_h * 0.6, 0.6))

    def liquid_colour(self, t, theme):
        """Colour of the drink, t going from 0 at the top to 1 at the bottom."""
        return mix(self.liquid_top, self.liquid_bot, t)

    def back(self, px, x, y, level, theme):
        """Hook for things drawn behind the glass, such as steam."""
        return px

    def front(self, px, x, y, level, theme):
        """Hook for things drawn over the glass, such as a label."""
        return px

    def sample(self, x, y, level, theme):
        px = self.back(CLEAR, x, y, level, theme)
        if self.inside_inner(x, y):
            px = self.draw_inside(px, x, y, level, theme)
        elif self.inside_outer(x, y) or self.in_handle(x, y):
            px = over_rgba(px, THEME[theme]["outline"])
        return self.front(px, x, y, level, theme)

    def draw_inside(self, px, x, y, level, theme):
        th = THEME[theme]
        px = over_rgba(px, th["empty"])
        if self.lace:
            px = self.draw_lacing(px, x, y, level, th)
        if level > 0 and y >= self.level_y(level):
            px = self.draw_drink(px, x, y, level, theme)
        if self.shine:
            px = self.draw_shine(px, x, y, th)
        return px

    def draw_lacing(self, px, x, y, level, th):
        """Dotted rings of foam left on the glass at each fifth drunk. As the
        beer keeps going down, each ring slides slowly down the glass after
        it, thinning out and leaving short drip trails."""
        surface = self.level_y(level)
        rgb, alpha = th["lace"][:3], th["lace"][3]
        for mark in LACE_MARKS:
            if level >= mark - 0.04:
                continue  # not drunk down this far yet
            left_at = self.level_y(mark)
            ring_y = left_at + LACE_SLIDE * (surface - left_at)
            fade = 1 - 0.5 * (mark - level) / mark
            if not int((x + mark * 7) * 1.4) % 3:
                continue  # gaps between the dots
            if abs(y - ring_y) < 0.35:
                px = over(px, rgb, alpha * fade)
            elif self.is_drip(x, mark) and ring_y - self.drip_length(ring_y - left_at) < y < ring_y:
                px = over(px, rgb, alpha * fade * 0.45 * (y - ring_y + 2) / 2)  # fainter higher up
        return px

    @staticmethod
    def is_drip(x, mark):
        """Whether a dot in this column trails a drip (about one in four)."""
        return int((x + mark * 11) * 0.7) % 4 == 0

    @staticmethod
    def drip_length(slid):
        """Drips grow as the suds slide, up to 2 px."""
        return min(2.0, slid * 0.4)

    def draw_drink(self, px, x, y, level, theme):
        surface_y = self.level_y(level)
        head_bottom = surface_y + self.head_height(level)
        if y < head_bottom:
            return over(px, self.head, 1.0)

        t = (y - head_bottom) / max(self.y_inner_bot - head_bottom, 0.01)
        colour = self.liquid_colour(t, theme)
        for bx, by, br in self.bubbles:
            if by > head_bottom + br and (x - bx) ** 2 + (y - by) ** 2 <= br * br:
                colour = self.bubble
        px = over(px, colour, self.liquid_alpha[theme])
        if self.surface and y < surface_y + 0.9:
            px = over_rgba(px, self.surface[theme])
        return px

    def draw_shine(self, px, x, y, th):
        """A highlight running down the left of the glass."""
        start = self.shine_from if self.shine_from is not None else self.y_top + 3
        shine_x = self.cx - self.half_width(y) + self.wall + 1.3
        if start < y < self.y_inner_bot - 2 and abs(x - shine_x) < 0.45:
            px = over_rgba(px, th["shine"])
        return px


class Pint(Glass):
    """Nonic pint of bitter: the bulge near the top, amber with a cream head."""
    profile = [(1.5, 9.0), (4.2, 9.0), (7.4, 10.4), (10.6, 9.3), (34.5, 7.0)]
    eased = (0, 1, 2)
    head = (1.00, 0.97, 0.88)
    lace = True
    bubbles = ((10.0, 30.5, 0.55), (14.2, 26.0, 0.5), (11.6, 20.5, 0.45), (13.4, 15.5, 0.45))


class Stout(Glass):
    """Tulip pint of stout: near-black with a ruby glow and a thick creamy head."""
    profile = [(1.5, 8.9), (9.0, 10.1), (20.0, 8.6), (34.5, 7.0)]
    spline = True
    y_full = 4.0
    liquid_top = (0.12, 0.06, 0.04)
    liquid_bot = (0.34, 0.10, 0.05)
    head = (0.98, 0.93, 0.80)
    head_min, head_gain = 2.0, 3.0
    lace = True


class Spirit(Glass):
    """A bottle of whisky: amber spirit, a dark stopper, and a label on the
    right half (its left edge on the centre line) that hides that side of the
    level as it passes behind."""
    y_top, y_bot = 4.0, 34.5
    profile = [(4.0, 2.6), (9.5, 2.6), (14.0, 7.8), (34.5, 7.8)]
    eased = (1,)
    wall, base, corner = 1.2, 2.2, 1.8
    y_full = 7.0
    by_volume = True  # the neck holds little, so it empties first
    liquid_top = (0.90, 0.58, 0.20)
    liquid_bot = (0.68, 0.36, 0.10)
    liquid_alpha = {"dark": 0.90, "light": 0.90}
    surface = {"dark": (1.0, 0.82, 0.48, 1.0), "light": (0.98, 0.76, 0.40, 1.0)}
    shine_from = 15.5
    stopper = (0.30, 0.19, 0.11)
    label_top, label_bot = 19.0, 29.0
    label = (0.94, 0.89, 0.76)       # parchment
    label_band = (0.14, 0.11, 0.09)
    label_gold = (0.80, 0.62, 0.26)
    label_text = (0.30, 0.25, 0.20)

    def front(self, px, x, y, level, theme):
        # Wooden-topped stopper over the neck.
        if rounded_box(x, y, self.cx, 3.0, 3.1, 2.3, 0.9) < 0:
            c = shade(self.stopper, 1.35 if y < 1.9 else 1.0)
            px = over(px, c, 1.0)
        # Label: from the centre line to just inside the right wall.
        x0 = self.cx
        x1 = self.cx + self.half_width(y) - self.wall - 0.6
        if self.label_top <= y <= self.label_bot and x0 <= x <= x1:
            u = x - x0
            if y < self.label_top + 1.4:
                c = self.label_band
            elif y > self.label_bot - 0.9:
                c = self.label_gold
            elif (22.4 <= y <= 23.1 and 1.0 <= u <= 4.8) or (24.6 <= y <= 25.2 and 1.0 <= u <= 3.4):
                c = self.label_text
            else:
                c = self.label
            px = over(px, shade(c, 1.0 - 0.15 * u / 6.0), 1.0)  # curves away to the right
        return px


class Coffee(Glass):
    """Black coffee in a clear glass cup with a handle, steaming."""
    W = 30
    cx = 12.5
    y_top, y_bot = 10.0, 34.5
    profile = [(10.0, 8.4), (34.5, 7.4)]
    wall, base, corner = 1.4, 2.6, 1.6
    y_full = 12.6
    liquid_top = (0.30, 0.17, 0.08)
    liquid_bot = (0.10, 0.05, 0.02)
    surface = {"dark": (0.70, 0.46, 0.24, 1.0), "light": (0.62, 0.40, 0.20, 1.0)}
    handle = (21.2, 21.5, 5.6, 3.4)

    def back(self, px, x, y, level, theme):
        if level <= 0 or not (1.0 < y < self.y_top - 1.4):
            return px
        steam = THEME[theme]["steam"]
        strength = min(1.0, 0.35 + level)
        for x0, phase in ((self.cx - 3.0, 0.0), (self.cx + 1.6, 0.7)):
            if abs(x - (x0 + 1.1 * math.sin(y * 0.8 + phase))) < 0.45:
                fade = (y - 1.0) / (self.y_top - 2.4)  # fainter as it rises
                px = over(px, steam[:3], steam[3] * fade * strength)
        return px


class Tea(Glass):
    """A mug of builder's tea."""
    W = 28
    cx = 11.5
    y_top, y_bot = 7.0, 34.5
    profile = [(7.0, 8.2), (34.5, 8.2)]
    wall, base, corner = 2.0, 2.4, 2.4
    y_full = 10.0
    liquid_top = (0.86, 0.60, 0.34)
    liquid_bot = (0.74, 0.47, 0.23)
    surface = {"dark": (0.94, 0.78, 0.56, 1.0), "light": (0.90, 0.72, 0.50, 1.0)}
    shine = False
    handle = (20.4, 20.0, 5.8, 3.4)


# ---------------------------------------------------------------- smokes

ASH, ASH_DARK = (0.62, 0.60, 0.58), (0.42, 0.40, 0.38)
EMBER_EDGE, EMBER_CORE = (0.98, 0.80, 0.35), (0.92, 0.22, 0.06)
STUBBED = (0.18, 0.14, 0.12)


class Cig:
    """A cigarette lying flat that burns down from the right."""
    W, H = 60, 28
    ASPECT = 1.25  # a bit wider than square, so it reads at menu bar size
    cy = 19.0
    x0 = 2.0          # mouth end
    x_end = 55.5      # end of the paper when full, before the ash
    tip_len = 13.0    # filter
    ash_len = 2.6
    stub = 1.6        # paper left once it's burnt out
    seed = 1

    def radius(self, x):
        return 3.2

    def burn_x(self, level):
        a = self.x0 + self.tip_len + self.stub
        return a + level * (self.x_end - a)

    def end_x(self, level):
        return self.burn_x(level) + (self.ash_len if level > 0 else 0.0)

    def inside(self, x, y, level, grow=0.0):
        xa, xe = self.x0 - grow, self.end_x(level) + grow
        if x < xa or x > xe:
            return False
        r = self.radius(min(max(x, self.x0), xe)) + grow
        dy = abs(y - self.cy)
        if dy > r:
            return False
        rc = 1.0 + grow
        if x < xa + rc and dy > r - rc:
            return (x - (xa + rc)) ** 2 + (dy - (r - rc)) ** 2 <= rc * rc
        re = min(r * 0.85 if level > 0 else 1.0 + grow, r)
        if x > xe - re and dy > r - re:
            return (x - (xe - re)) ** 2 + (dy - (r - re)) ** 2 <= re * re
        return True

    def tip_colour(self, x, y):
        if x > self.x0 + self.tip_len - 0.9:
            return (0.95, 0.85, 0.55)  # gold band
        return (0.72, 0.42, 0.16) if speck(x, y, 1.3, self.seed, 0.3) else (0.86, 0.55, 0.25)

    def paper_colour(self, x, y):
        return (0.97, 0.97, 0.95)

    def smoke(self, px, x, y, level, th):
        xs = self.end_x(level) - 1.0
        ys = self.cy - self.radius(xs) - 0.5
        if 1.0 < y < ys:
            h = ys - y
            if abs(x - (xs + 1.6 * math.sin(h * 0.55) - h * 0.18)) < 0.5:
                fade = 1 - 0.75 * h / (ys - 1.0)
                px = over(px, th["smoke"][:3], th["smoke"][3] * fade)
        return px

    def sample(self, x, y, level, theme):
        th = THEME[theme]
        px = (0.0, 0.0, 0.0, 0.0)
        if level > 0:
            px = self.smoke(px, x, y, level, th)
        if self.inside(x, y, level, grow=0.8):
            px = over_rgba(px, th["edge"])
        if self.inside(x, y, level):
            # Lit from above: darker along the underside, a touch lighter on top.
            k = (y - self.cy) / self.radius(x)
            colour = shade(self.body_colour(x, y, level), 1.0 - 0.22 * max(0.0, k) + 0.06 * max(0.0, -k))
            px = over(px, colour, 1.0)
        return px

    def body_colour(self, x, y, level):
        """Colour along the body, from the tip at the left to the ash at the right."""
        burn = self.burn_x(level)
        if x < self.x0 + self.tip_len:
            return self.tip_colour(x, y)
        if level <= 0:
            return STUBBED if x > burn - 1.0 else self.paper_colour(x, y)
        if x > burn + 0.3:
            return ASH_DARK if speck(x, y, 1.6, 7, 0.35) else ASH
        if x > burn - 1.2:
            return mix(EMBER_EDGE, EMBER_CORE, (x - (burn - 1.2)) / 1.5)
        return self.paper_colour(x, y)


class Herb(Cig):
    """A cone-shaped herb with a card roach, burning down from the wide end."""
    tip_len = 8.0
    ash_len = 2.4
    seed = 3

    def radius(self, x):
        t = (x - self.x0) / (self.x_end - self.x0)
        return 1.9 + 2.5 * max(0.0, min(1.0, t))

    def tip_colour(self, x, y):
        stripe = math.floor(x * 0.8 + (y - self.cy) * 0.9) % 3 == 0
        return (0.74, 0.66, 0.50) if stripe else (0.84, 0.76, 0.60)

    def paper_colour(self, x, y):
        if speck(x, y, 1.4, 5, 0.10):
            return (0.46, 0.62, 0.30)
        if speck(x, y, 1.4, 9, 0.05):
            return (0.55, 0.45, 0.30)
        return (0.97, 0.95, 0.88)


STYLES = {
    "pint": Pint(),
    "stout": Stout(),
    "spirit": Spirit(),
    "coffee": Coffee(),
    "tea": Tea(),
    "cig": Cig(),
    "herb": Herb(),
}


# ---------------------------------------------------------------- output

def render(style, level, theme, scale=1):
    """Rows of straight-alpha RGBA bytes, (W x H) * scale pixels. The shapes
    are maths rather than pixels, so a bigger scale is sharper, not blockier."""
    s = STYLES[style]
    rows = []
    n = SS * SS
    for j in range(s.H * scale):
        row = bytearray()
        for i in range(s.W * scale):
            r = g = b = a = 0.0
            for sj in range(SS):
                y = (j + (sj + 0.5) / SS) / scale
                for si in range(SS):
                    pr, pg, pb, pa = s.sample((i + (si + 0.5) / SS) / scale, y, level, theme)
                    r += pr
                    g += pg
                    b += pb
                    a += pa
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


def pad_to_aspect(rows, w, h, aspect):
    """Centre an icon on the smallest transparent canvas with the given
    width/height ratio. Returns (rows, width, height)."""
    width = max(w, math.ceil(h * aspect))
    height = max(h, round(width / aspect))
    left, top = (width - w) // 2, (height - h) // 2
    blank = bytes(width * 4)
    sides = bytes(left * 4), bytes((width - w - left) * 4)
    middle = [sides[0] + row + sides[1] for row in rows]
    return [blank] * top + middle + [blank] * (height - h - top), width, height


def render_set(job):
    """Render all 101 levels of one style for one theme."""
    style, theme, out = job
    s = STYLES[style]
    d = os.path.join(out, style, theme)
    os.makedirs(d, exist_ok=True)
    for pct in range(101):
        rows, w, h = pad_to_aspect(render(style, pct / 100, theme), s.W, s.H, s.ASPECT)
        write_png(os.path.join(d, f"{pct:03d}.png"), rows, w, h)


PREVIEW_BACKGROUNDS = {"dark": (40, 40, 42), "light": (236, 236, 236)}


def preview(path, styles, themes=("dark", "light"), levels=(100, 75, 50, 25, 10, 0), scale=3):
    """Write a contact sheet: one row per style and theme, one icon per level,
    enlarged `scale` times on a menu-bar-coloured background."""
    pad = 8
    rows_spec = [(st, th) for st in styles for th in themes]
    sheet_w = pad + max(len(levels) * (STYLES[st].W * scale + pad) for st in styles)
    jobs = [(st, lv / 100, th) for st, th in rows_spec for lv in levels]
    with Pool() as pool:
        icons = iter(pool.starmap(render, jobs))

    sheet = []
    for st, th in rows_spec:
        s, bg = STYLES[st], PREVIEW_BACKGROUNDS[th]
        band = [[bg] * sheet_w for _ in range(s.H * scale + pad)]
        for li in range(len(levels)):
            icon = next(icons)
            ox = pad + li * (s.W * scale + pad)
            for j in range(s.H):
                for i in range(s.W):
                    r, g, b, a = icon[j][i * 4:i * 4 + 4]
                    a /= 255
                    c = tuple(int(cv * a + bv * (1 - a)) for cv, bv in zip((r, g, b), bg))
                    for dy in range(scale):
                        line = band[pad // 2 + j * scale + dy]
                        for dx in range(scale):
                            line[ox + i * scale + dx] = c
        sheet.extend(band)
    write_png(path, [bytes(v for c in line for v in (*c, 255)) for line in sheet], sheet_w, len(sheet), dpi=72)


DEFAULT_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "icons")


def main(argv):
    if argv and argv[0] == "--preview":
        styles = argv[2:] or list(STYLES)
        preview(argv[1], styles)
        print(f"preview of {', '.join(styles)} written to {argv[1]}")
        return
    out = argv[0] if argv else DEFAULT_OUT
    jobs = [(st, th, out) for st in STYLES for th in THEME]
    with Pool() as pool:
        pool.map(render_set, jobs)
    print(f"rendered {len(STYLES)} styles x {len(THEME)} themes x 101 levels into {os.path.abspath(out)}")


if __name__ == "__main__":
    main(sys.argv[1:])
