#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A deterministic, offline, standard-library-only program that draws one
1024x1024 PNG: a dramatically guilty orange cat sitting beside a freshly
knocked-over mug of coffee, whistling and pretending it was never there.

The picture is rendered with a tiny hand-written vector rasterizer
(scanline polygon/ellipse fills, thick strokes, gradients) at twice the
final resolution and box-downsampled for anti-aliasing.  The PNG file is
encoded directly with zlib/struct.  No image assets are used.
"""

import math
import os
import struct
import zlib

OUT_W = 1024
OUT_H = 1024
SS = 2  # supersampling factor


def hx(code):
    """'#rrggbb' -> (r, g, b)."""
    return (int(code[1:3], 16), int(code[3:5], 16), int(code[5:7], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- palette
INK = hx("#4a2c1a")        # warm dark-brown outline
INK_SOFT = hx("#6b4226")
WALL_TOP = hx("#ffe9c4")
WALL_BOT = hx("#ffd9a0")
TABLE_TOP = hx("#b97a45")
TABLE_BOT = hx("#8a5527")
TABLE_EDGE = hx("#6e3f1c")
CAT = hx("#f59a3c")
CAT_LIGHT = hx("#ffb45e")
CAT_DARK = hx("#dd7a24")
CAT_STRIPE = hx("#c2611a")
CREAM = hx("#fff1d6")
PINK = hx("#f28ba0")
PINK_DEEP = hx("#e05d7d")
MUG = hx("#d63a2f")
MUG_DARK = hx("#a8231c")
MUG_LIGHT = hx("#ef6a55")
COFFEE = hx("#5a3418")
COFFEE_DARK = hx("#3c2110")
COFFEE_LIGHT = hx("#8a5a2e")
SWEAT = hx("#7ec8e8")
WHITE = (255, 255, 255)
BLACK = hx("#2b1a10")


class Canvas:
    """RGB framebuffer with scanline fills, in final-image coordinates."""

    def __init__(self, w, h, ss=SS):
        self.ss = ss
        self.w = w * ss
        self.h = h * ss
        self.buf = bytearray(self.w * self.h * 3)

    # -- low level -----------------------------------------------------
    def _span(self, y, x0, x1, color, alpha=255):
        """Fill horizontal span [x0, x1] on device row y."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            inv = 255 - alpha
            buf = self.buf
            r, g, b = color
            for i in range(base, base + n * 3, 3):
                buf[i] = (r * alpha + buf[i] * inv) // 255
                buf[i + 1] = (g * alpha + buf[i + 1] * inv) // 255
                buf[i + 2] = (b * alpha + buf[i + 2] * inv) // 255

    def _px(self, x, y):
        return round(x * self.ss), round(y * self.ss)

    # -- shapes --------------------------------------------------------
    def rect(self, x, y, w, h, color, alpha=255):
        x0, y0 = self._px(x, y)
        x1, y1 = self._px(x + w, y + h)
        for row in range(y0, y1):
            self._span(row, x0, x1 - 1, color, alpha)

    def vgrad(self, x, y, w, h, top, bottom):
        x0, y0 = self._px(x, y)
        x1, y1 = self._px(x + w, y + h)
        span = max(1, y1 - y0 - 1)
        for row in range(y0, y1):
            self._span(row, x0, x1 - 1, mix(top, bottom, (row - y0) / span))

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cxd, cyd = cx * self.ss, cy * self.ss
        rxd, ryd = max(1.0, rx * self.ss), max(1.0, ry * self.ss)
        y0 = int(cyd - ryd)
        y1 = int(cyd + ryd)
        for row in range(y0, y1 + 1):
            t = (row + 0.5 - cyd) / ryd
            if abs(t) >= 1.0:
                continue
            half = rxd * math.sqrt(1.0 - t * t)
            self._span(row, round(cxd - half), round(cxd + half), color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=255):
        dev = [(x * self.ss, y * self.ss) for x, y in pts]
        ys = [p[1] for p in dev]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(dev)
        for row in range(y0, y1 + 1):
            yc = row + 0.5
            nodes = []
            for i in range(n):
                x1, yy1 = dev[i]
                x2, yy2 = dev[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    nodes.append(x1 + (yc - yy1) / (yy2 - yy1) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(row, round(nodes[i]), round(nodes[i + 1]), color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=255):
        """Thick round-capped segment, stamped along its length."""
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color, alpha)

    def polyline(self, pts, width, color, alpha=255, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], width, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=255):
        prev = p0
        steps = 42
        for i in range(1, steps + 1):
            t = i / steps
            u = 1.0 - t
            x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
                 + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
            y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
                 + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
            self.line(prev[0], prev[1], x, y, width, color, alpha)
            prev = (x, y)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        """Elliptical arc; angles in degrees, 0 = east, growing clockwise."""
        steps = max(8, int(abs(a1 - a0) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], pt[0], pt[1], width, color, alpha)
            prev = pt

    def ellipse_outline(self, cx, cy, rx, ry, width, color, alpha=255):
        self.arc(cx, cy, rx, ry, 0, 360, width, color, alpha)

    def rounded_rect(self, x, y, w, h, r, color, alpha=255):
        self.rect(x + r, y, w - 2 * r, h, color, alpha)
        self.rect(x, y + r, w, h - 2 * r, color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color, alpha)

    def blob(self, cx, cy, rx, ry, wobble, color, alpha=255, seed=0.0):
        """Irregular puddle-like blob."""
        pts = []
        for i in range(48):
            a = 2 * math.pi * i / 48
            k = 1.0 + wobble * math.sin(3 * a + seed) \
                + wobble * 0.6 * math.sin(5 * a + seed * 2.0)
            pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
        self.polygon(pts, color, alpha)
        return pts

    # -- output --------------------------------------------------------
    def downsampled_rows(self):
        """Box-downsample by SS and yield PNG scanlines (filter byte 0)."""
        ss, w, buf = self.ss, self.w, self.buf
        out_w = w // ss
        area = ss * ss
        rows = []
        for oy in range(self.h // ss):
            row = bytearray(1 + out_w * 3)
            for ox in range(out_w):
                r = g = b = 0
                for dy in range(ss):
                    base = ((oy * ss + dy) * w + ox * ss) * 3
                    for dx in range(ss):
                        i = base + dx * 3
                        r += buf[i]
                        g += buf[i + 1]
                        b += buf[i + 2]
                o = 1 + ox * 3
                row[o] = r // area
                row[o + 1] = g // area
                row[o + 2] = b // area
            rows.append(bytes(row))
        return rows


def write_png(canvas, path):
    raw = b"".join(canvas.downsampled_rows())

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", OUT_W, OUT_H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ------------------------------------------------------------- tiny font
# Chunky stroke glyphs on a 4x6 grid (y grows downward).  Each glyph is a
# list of polylines; drawn with round caps at a heavy weight they read as
# bold display lettering.
GLYPHS = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.9, 4), (3.1, 4)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)], [(0.6, 0), (3.4, 0)], [(0.6, 6), (3.4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3.2), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(2, 0), (3.6, 0.8), (4, 3), (3.6, 5.2), (2, 6),
           (0.4, 5.2), (0, 3), (0.4, 0.8), (2, 0)]],
    "R": [[(0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2.6), (2.8, 3.6), (0, 3.6)],
          [(2.4, 3.6), (4, 6)]],
    "S": [[(4, 1.1), (3, 0), (1.1, 0), (0, 1.1), (0, 2.4), (1.1, 3.4),
           (3, 3.6), (4, 4.6), (4, 5.4), (3, 6), (1, 6), (0, 4.9)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (0.9, 6), (2, 2.2), (3.1, 6), (4, 0)]],
    "?": [[(0.4, 1.4), (1.2, 0.2), (3, 0), (4, 1.2), (3.6, 2.6), (2, 3.6),
           (2, 4.4)]],
    "'": [[(2.4, 0), (1.8, 1.6)]],
}


def draw_text(cv, text, cx, cy, size, color, weight=None, tracking=0.32):
    """Centered stroke text; size = cap height in pixels."""
    unit = size / 6.0
    weight = weight or size * 0.21
    widths = []
    for ch in text:
        widths.append(3.0 * unit if ch == " " else 4 * unit)
    total = sum(widths) + tracking * unit * (len(text) - 1)
    x = cx - total / 2.0
    top = cy - size / 2.0
    for ch, w in zip(text, widths):
        if ch in ".,":
            cv.circle(x + 2 * unit, top + 5.7 * unit, weight * 0.62, color)
            if ch == ",":
                cv.line(x + 2 * unit, top + 5.7 * unit,
                        x + 1.4 * unit, top + 6.7 * unit, weight * 0.8, color)
        elif ch == "?":
            for stroke in GLYPHS[ch]:
                cv.polyline([(x + gx * unit, top + gy * unit)
                             for gx, gy in stroke], weight, color)
            cv.circle(x + 2 * unit, top + 5.7 * unit, weight * 0.62, color)
        elif ch in GLYPHS:
            for stroke in GLYPHS[ch]:
                cv.polyline([(x + gx * unit, top + gy * unit)
                             for gx, gy in stroke], weight, color)
        x += w + tracking * unit
    return total


# ------------------------------------------------------------------ scene
def draw_background(cv):
    # warm kitchen wall
    cv.vgrad(0, 0, OUT_W, 712, WALL_TOP, WALL_BOT)
    # soft window light, upper left
    cv.rounded_rect(56, 52, 300, 330, 26, hx("#fff6dc"))
    cv.rounded_rect(56, 52, 300, 330, 26, hx("#f7cf8e"), alpha=0)
    for x in (56, 198, 342):
        cv.rect(x, 52, 14, 330, hx("#c98d4e"))
    cv.rect(56, 206, 300, 14, hx("#c98d4e"))
    cv.rect(42, 378, 328, 20, hx("#b97a45"))
    # sun disc + hills through the window (clipped to the panes)
    cv.circle(140, 140, 42, hx("#ffd23e"))
    for cx, cy, rx, ry, col in ((130, 396, 150, 58, hx("#a8d08d")),
                                (316, 404, 130, 64, hx("#8fbf74"))):
        pts = []
        for i in range(33):
            a = math.pi + math.pi * i / 32
            pts.append((min(356, max(56, cx + rx * math.cos(a))),
                        cy + ry * math.sin(a)))
        cv.polygon(pts + [(356, 382), (56, 382)], col)
    for x in (56, 198, 342):
        cv.rect(x, 52, 14, 330, hx("#c98d4e"))
    cv.rect(56, 52, 300, 14, hx("#c98d4e"))
    cv.rect(56, 206, 300, 14, hx("#c98d4e"))
    cv.rect(56, 368, 300, 14, hx("#c98d4e"))
    # light rays slanting across the wall
    for i, a in enumerate((46, 34, 24)):
        cv.polygon([(370, 90 + i * 90), (1024, 300 + i * 120),
                    (1024, 380 + i * 120), (370, 190 + i * 90)],
                   hx("#fff3cf"), alpha=a)
    # hanging picture frame, upper right: a fish, naturally
    cv.rounded_rect(806, 66, 168, 140, 10, hx("#8a5527"))
    cv.rounded_rect(820, 80, 140, 112, 6, hx("#fdf3dd"))
    cv.ellipse(878, 136, 42, 22, hx("#7ec8e8"))
    cv.polygon([(912, 136), (946, 114), (946, 158)], hx("#5aa7cc"))
    cv.circle(858, 130, 5, INK)
    # wall clock, stopped at the moment of the crime
    cv.circle(668, 140, 56, WHITE)
    cv.ellipse_outline(668, 140, 56, 56, 10, hx("#8a5527"))
    cv.line(668, 140, 668, 102, 8, INK)
    cv.line(668, 140, 696, 156, 8, INK)
    cv.circle(668, 140, 7, MUG)
    # table
    cv.vgrad(0, 712, OUT_W, 220, TABLE_TOP, TABLE_BOT)
    cv.rect(0, 712, OUT_W, 10, hx("#d09a5f"))
    for i, y in enumerate((762, 818, 876)):
        cv.line(0, y, OUT_W, y - 6, 4, TABLE_EDGE, alpha=110)
    for x, y, ln in ((90, 742, 210), (560, 796, 260), (150, 852, 300),
                     (700, 742, 190)):
        cv.line(x, y, x + ln, y - 3, 3, hx("#9c6535"), alpha=130)


def draw_shadow(cv, cx, cy, rx, ry, alpha=70):
    cv.ellipse(cx, cy, rx, ry, hx("#4a2a12"), alpha=alpha)


def paw_print(cv, cx, cy, scale, angle_deg, color, alpha=255):
    """One little coffee paw print, rotated by angle_deg."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def place(dx, dy, rx, ry):
        x = cx + (dx * ca - dy * sa) * scale
        y = cy + (dx * sa + dy * ca) * scale
        # rotated ellipse approximated by a polygon
        pts = []
        for i in range(20):
            t = 2 * math.pi * i / 20
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((x + (ex * ca - ey * sa) * scale,
                        y + (ex * sa + ey * ca) * scale))
        cv.polygon(pts, color, alpha)

    place(0, 6, 13, 10)                       # main pad
    for dx, dy in ((-15, -6), (-5, -12), (6, -12), (15, -6)):
        place(dx, dy, 5.5, 7.5)               # toes


def draw_cat(cv):
    # ---- tail, curling round the left side with a guilty twitch
    tail = [(228, 806), (128, 838), (84, 764), (118, 690)]
    cv.bezier(tail[0], tail[1], tail[2], tail[3], 66, INK)
    cv.bezier(tail[0], tail[1], tail[2], tail[3], 50, CAT)
    for x, y, dx, dy in ((112, 812, 26, -14), (92, 748, 30, -6),
                         (106, 700, 28, 8)):
        cv.line(x, y, x + dx, y + dy, 13, CAT_STRIPE)
    # tail tip flick marks
    for dx, dy in ((-34, -26), (-44, 2), (-30, 30)):
        cv.line(118 + dx, 690 + dy, 96 + dx, 690 + dy, 7, INK_SOFT, alpha=170)

    # ---- body: a plump pear sitting upright
    cv.ellipse(372, 668, 192, 208, INK)
    cv.ellipse(372, 664, 182, 198, CAT)
    cv.ellipse(320, 600, 130, 150, CAT_LIGHT, alpha=90)   # soft light
    cv.ellipse(372, 716, 116, 142, CREAM)                 # belly
    cv.ellipse_outline(372, 716, 116, 142, 5, hx("#e8cf9f"))
    # flank stripes
    for cy in (586, 646, 706):
        cv.arc(226, cy, 62, 34, -52, 52, 14, CAT_STRIPE)
        cv.arc(518, cy, 62, 34, 128, 232, 14, CAT_STRIPE)

    # ---- right foreleg: still raised, caught mid-push toward the mug
    cv.line(512, 612, 648, 528, 96, INK)
    cv.line(512, 612, 648, 528, 76, CAT)
    cv.line(560, 584, 592, 548, 14, CAT_STRIPE)
    cv.line(600, 558, 630, 524, 14, CAT_STRIPE)
    # the incriminating paw, toe beans to camera
    cv.ellipse(682, 508, 60, 52, INK)
    cv.ellipse(682, 508, 52, 44, CAT_LIGHT)
    cv.ellipse(682, 522, 24, 18, PINK)                    # main pad
    for dx, dy in ((-34, -16), (-12, -26), (12, -26), (34, -16)):
        cv.ellipse(682 + dx, 508 + dy, 10, 13, PINK)
    # a drip of coffee falling from that paw: case closed
    cv.circle(702, 592, 12, COFFEE)
    cv.circle(698, 588, 4, COFFEE_LIGHT)
    cv.line(702, 556, 702, 580, 6, COFFEE)
    cv.circle(726, 636, 8, COFFEE)

    # ---- left foreleg pressed to the chest: "who, me?"
    cv.line(252, 620, 338, 682, 92, INK)
    cv.line(252, 620, 338, 682, 72, CAT)
    cv.ellipse(356, 690, 54, 44, INK)
    cv.ellipse(356, 690, 46, 37, CAT_LIGHT)
    for dx in (-24, 0, 24):
        cv.line(356 + dx, 664, 356 + dx, 684, 6, INK_SOFT)

    # ---- hind paws planted wide; the right one is coffee-stained
    for cx in (232, 512):
        cv.ellipse(cx, 866, 96, 44, INK)
        cv.ellipse(cx, 862, 88, 38, CAT_LIGHT)
        for dx in (-38, 0, 38):
            cv.line(cx + dx, 838, cx + dx, 862, 6, INK_SOFT)
    cv.ellipse(548, 868, 46, 26, COFFEE, alpha=200)
    cv.ellipse(530, 858, 20, 12, COFFEE_LIGHT, alpha=200)

    # ---- ears flattened sideways in pure guilt
    for pts, inner in (
            ([(238, 238), (84, 336), (196, 398)], [(214, 276), (128, 332),
                                                    (196, 362)]),
            ([(506, 238), (660, 336), (548, 398)], [(530, 276), (616, 332),
                                                    (548, 362)])):
        cv.polygon(pts, INK)
        cx = sum(p[0] for p in pts) / 3
        cy = sum(p[1] for p in pts) / 3
        shrunk = [(cx + (x - cx) * 0.88, cy + (y - cy) * 0.88) for x, y in pts]
        cv.polygon(shrunk, CAT)
        cv.polygon(inner, PINK)

    # ---- head: big, round, impossible to miss
    cv.ellipse(372, 356, 212, 192, INK)
    cv.ellipse(372, 352, 202, 182, CAT)
    cv.ellipse(300, 286, 128, 104, CAT_LIGHT, alpha=80)
    # forehead stripes
    for dx, ln in ((-58, 46), (0, 56), (58, 46)):
        cv.line(372 + dx, 182, 372 + dx * 1.15, 182 + ln, 15, CAT_STRIPE)
    # cheek stripes
    for cy in (392, 436):
        cv.line(178, cy, 238, cy + 10, 13, CAT_STRIPE)
        cv.line(566, cy, 506, cy + 10, 13, CAT_STRIPE)
    # cream muzzle and chin
    cv.ellipse(372, 452, 122, 82, CREAM)
    cv.ellipse(372, 512, 58, 34, CREAM)
    # blush
    cv.ellipse(224, 452, 40, 24, PINK, alpha=110)
    cv.ellipse(520, 452, 40, 24, PINK, alpha=110)

    # ---- the eyes: huge, and darting sideways at the mug
    for cx in (290, 454):
        cv.ellipse(cx, 350, 56, 66, INK)
        cv.ellipse(cx, 350, 50, 60, WHITE)
        # iris + pupil shoved hard toward the crime scene (right, down)
        cv.circle(cx + 27, 366, 30, hx("#7fae3f"))
        cv.circle(cx + 27, 366, 30, hx("#5d8a2a"), alpha=0)
        cv.ellipse(cx + 30, 368, 15, 22, BLACK)
        cv.circle(cx + 20, 352, 8, WHITE)
        cv.circle(cx + 38, 382, 4, WHITE)
        # heavy guilty eyelid
        cv.ellipse(cx, 296, 54, 30, CAT)
        cv.arc(cx, 350, 52, 62, 196, 344, 9, INK)
    # worried brows, inner ends hoisted high
    cv.line(232, 272, 334, 240, 16, INK)
    cv.line(512, 272, 410, 240, 16, INK)

    # ---- nose and the little whistling mouth of innocence
    cv.polygon([(348, 424), (396, 424), (372, 450)], PINK_DEEP)
    cv.ellipse(372, 426, 25, 13, PINK)
    cv.line(372, 448, 372, 462, 6, INK_SOFT)
    # puckered "o", off to one side, whistling at the ceiling
    cv.circle(322, 492, 21, INK)
    cv.circle(322, 492, 16, hx("#8a4a3a"))
    cv.circle(322, 492, 8, hx("#5e2f24"))
    cv.arc(322, 492, 21, 21, 200, 320, 6, PINK_DEEP)
    # a smug little cheek crease on the other side
    cv.arc(420, 470, 34, 26, 20, 110, 7, INK_SOFT)

    # whiskers, bristling
    for x1, y1, x2, y2 in ((268, 440, 140, 416), (266, 462, 146, 466),
                           (272, 484, 168, 516), (476, 440, 604, 416),
                           (478, 462, 598, 466), (472, 484, 576, 516)):
        cv.line(x1, y1, x2, y2, 6, hx("#fff8ea"))
        cv.line(x1, y1, x2, y2, 2, INK_SOFT, alpha=120)

    # musical notes drifting from the whistle
    for nx, ny, s in ((128, 548, 1.0), (92, 472, 0.8), (152, 436, 0.62)):
        cv.ellipse(nx, ny, 17 * s, 12 * s, INK)
        cv.line(nx + 15 * s, ny - 4 * s, nx + 15 * s, ny - 52 * s,
                7 * s, INK)
        cv.polygon([(nx + 15 * s, ny - 52 * s), (nx + 42 * s, ny - 40 * s),
                    (nx + 15 * s, ny - 26 * s)], INK)

    # sweat drops flying off
    for sx, sy, s in ((606, 238, 1.0), (652, 318, 0.78), (138, 238, 0.85)):
        cv.polygon([(sx, sy - 34 * s), (sx - 17 * s, sy + 12 * s),
                    (sx + 17 * s, sy + 12 * s)], SWEAT)
        cv.circle(sx, sy + 12 * s, 18 * s, SWEAT)
        cv.circle(sx - 6 * s, sy + 6 * s, 5 * s, WHITE)


def draw_spill(cv):
    """The coffee puddle and the paw-print trail that convicts the cat."""
    draw_shadow(cv, 724, 872, 292, 58, alpha=60)
    cv.blob(724, 856, 278, 64, 0.10, COFFEE_DARK, seed=1.3)
    cv.blob(724, 852, 266, 58, 0.10, COFFEE, seed=1.3)
    cv.blob(700, 846, 210, 42, 0.12, COFFEE_LIGHT, alpha=110, seed=2.6)
    # glossy highlights
    cv.arc(660, 838, 120, 26, 168, 262, 9, WHITE, alpha=120)
    cv.arc(820, 868, 90, 20, 20, 120, 8, WHITE, alpha=90)
    cv.ellipse(560, 828, 34, 9, WHITE, alpha=110)
    # splashes around the puddle edge
    for x, y, r in ((452, 822, 13), (486, 884, 10), (612, 916, 12),
                    (876, 902, 11), (962, 838, 14), (930, 796, 9),
                    (520, 796, 8)):
        cv.circle(x, y, r, COFFEE)
        cv.circle(x - r * 0.3, y - r * 0.3, r * 0.32, COFFEE_LIGHT)
    # paw prints marching from the puddle straight to the suspect
    paw_print(cv, 648, 878, 1.05, -24, hx("#a9743f"), alpha=240)
    paw_print(cv, 560, 902, 0.95, -14, COFFEE_DARK, alpha=230)
    paw_print(cv, 468, 874, 0.88, -30, COFFEE_DARK, alpha=215)


def draw_mug(cv):
    """The victim: a red mug on its side, still pouring."""
    # handle sticking up in the air
    cv.arc(776, 676, 82, 58, 176, 364, 34, INK)
    cv.arc(776, 676, 82, 58, 176, 364, 22, MUG_DARK)
    # body, tilted, mouth toward the cat
    body = [(648, 700), (848, 662), (876, 824), (656, 872)]
    cv.polygon(body, INK)
    cx = sum(p[0] for p in body) / 4
    cy = sum(p[1] for p in body) / 4
    cv.polygon([(cx + (x - cx) * 0.965, cy + (y - cy) * 0.95)
                for x, y in body], MUG)
    # white band + paw logo
    cv.polygon([(724, 686), (762, 680), (782, 842), (742, 850)], WHITE)
    paw_print(cv, 818, 752, 1.5, 12, WHITE)
    # shading and shine
    cv.polygon([(656, 872), (876, 824), (868, 788), (660, 832)],
               MUG_DARK, alpha=120)
    cv.line(676, 716, 852, 682, 12, MUG_LIGHT, alpha=200)
    # base of the mug (right end)
    cv.ellipse(862, 744, 36, 84, INK)
    cv.ellipse(862, 744, 29, 77, MUG_DARK)
    cv.ellipse(862, 744, 18, 58, MUG)
    # open mouth (left end) with the last of the coffee inside
    cv.ellipse(650, 786, 46, 90, INK)
    cv.ellipse(650, 786, 40, 84, MUG_LIGHT)
    cv.ellipse(646, 786, 31, 72, COFFEE_DARK)
    cv.ellipse(640, 760, 18, 40, COFFEE, alpha=220)
    cv.arc(646, 786, 31, 72, 120, 250, 7, COFFEE_LIGHT)
    # coffee still streaming out onto the table
    cv.polygon([(624, 824), (652, 838), (620, 892), (584, 886)], COFFEE)
    cv.polygon([(628, 830), (640, 838), (616, 884), (600, 880)],
               COFFEE_LIGHT, alpha=160)
    # droplets frozen mid-air: it JUST happened
    for x, y, r in ((596, 742, 12), (566, 700, 9), (622, 676, 8),
                    (540, 756, 7), (660, 640, 7)):
        cv.circle(x, y, r, COFFEE)
        cv.circle(x - r * 0.3, y - r * 0.3, r * 0.35, WHITE, alpha=200)
    # impact starburst lines
    for x1, y1, x2, y2 in ((902, 640, 934, 606), (928, 716, 970, 706),
                           (596, 624, 576, 586)):
        cv.line(x1, y1, x2, y2, 9, INK_SOFT, alpha=190)
    # the fallen spoon, another casualty
    cv.line(430, 918, 560, 896, 13, hx("#c9ccd4"))
    cv.line(430, 918, 560, 896, 5, hx("#eef0f4"))
    cv.ellipse(586, 892, 34, 17, hx("#c9ccd4"))
    cv.ellipse(586, 890, 25, 11, hx("#eef0f4"))
    cv.ellipse(580, 888, 12, 6, COFFEE, alpha=200)
    # one last wisp of steam rising off the spill, left of the mug
    cv.bezier((600, 812), (578, 772), (622, 744), (600, 702),
              9, WHITE, alpha=100)


def draw_caption(cv):
    cv.rect(0, 932, OUT_W, 92, INK)
    cv.rect(0, 932, OUT_W, 6, MUG)
    draw_text(cv, "I WAS NEVER HERE.", 512, 980, 54, CREAM, tracking=0.5)
    paw_print(cv, 66, 980, 0.9, -18, MUG_LIGHT, alpha=230)
    paw_print(cv, 958, 980, 0.9, 18, MUG_LIGHT, alpha=230)


def render():
    cv = Canvas(OUT_W, OUT_H)
    draw_background(cv)
    draw_shadow(cv, 372, 884, 250, 46, alpha=75)
    draw_spill(cv)
    draw_cat(cv)
    draw_mug(cv)
    draw_caption(cv)
    return cv


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    folder = os.path.dirname(out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    write_png(render(), out)


if __name__ == "__main__":
    main()
