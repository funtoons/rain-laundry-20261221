#!/usr/bin/env python3
"""One image: rain starts the second the laundry goes out.

Pure standard library. Draws a single 1024x1024 scene at 2x supersampling
and box-downsamples it, then encodes a PNG with struct + zlib.
Deterministic: fixed geometry, fixed pseudo-random seed, no clock, no I/O
besides the output file.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

# palette
INK = (34, 48, 74)
SKY_TOP = (110, 190, 240)
SKY_BOT = (205, 240, 252)
SUN = (255, 205, 60)
SUN_DARK = (245, 165, 35)
CLOUD = (58, 71, 99)
CLOUD_LIGHT = (88, 104, 135)
CLOUD_DARK = (42, 52, 76)
RAIN = (35, 140, 225)
RAIN_LIGHT = (120, 200, 250)
WOOD = (146, 102, 62)
WOOD_DARK = (110, 74, 42)
FENCE = (196, 160, 110)
GRASS_TOP = (110, 200, 95)
GRASS_BOT = (70, 165, 70)
BUSH = (55, 150, 75)
SKIN = (255, 205, 165)
SKIN_SHADE = (240, 180, 135)
HAIR = (70, 45, 35)
WHITE = (255, 255, 255)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.px[base:base + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self.span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, points, color):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= yy < y2p) or (y2p <= yy < y1p):
                    nodes.append(x1 + (yy - y1p) * (x2 - x1) / (y2p - y1p))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def line(self, x1, y1, x2, y2, width, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist * SS / max(1.0, width * SS * 0.4)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)

    def poly_outline(self, points, width, color):
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            self.line(x1, y1, x2, y2, width, color)

    def ellipse_outline(self, cx, cy, rx, ry, width, color,
                        a0=0.0, a1=2 * math.pi):
        steps = max(24, int((a1 - a0) * max(rx, ry) * SS / 3))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + rx * math.cos(a), cy + ry * math.sin(a),
                        width / 2, color)

    def rounded_rect(self, x, y, w, h, r, color):
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color)


def line_y(x):
    """Sagging clothesline height at x (ends high, middle low)."""
    t = (x - 512) / 450.0
    return 348 + 58 * max(0.0, 1 - t * t)


def draw_background(c):
    for y in range(SIZE):
        t = y / SIZE
        if y < 862:
            c.rect(0, y, SIZE, 1, lerp(SKY_TOP, SKY_BOT, min(1, y / 700)))
        else:
            c.rect(0, y, SIZE, 1, lerp(GRASS_TOP, GRASS_BOT, (y - 862) / 162))
    # fence
    for i in range(14):
        x = i * 76 - 10
        c.rect(x, 782, 62, 92, FENCE)
        c.poly([(x, 782), (x + 31, 758), (x + 62, 782)], FENCE)
        c.line(x, 782, x, 874, 3, (170, 135, 88))
    c.rect(0, 806, SIZE, 10, (178, 142, 94))
    c.rect(0, 846, SIZE, 10, (178, 142, 94))
    # bushes + flowers
    for cx, cy, r in ((60, 866, 62), (150, 884, 48), (880, 880, 56),
                      (968, 862, 64), (760, 892, 40)):
        c.circle(cx, cy, r, BUSH)
        c.circle(cx - r * 0.4, cy - r * 0.35, r * 0.55, (72, 170, 88))
    rng = random.Random(11)
    for _ in range(46):
        x = rng.uniform(14, 1010)
        y = rng.uniform(888, 1006)
        col = rng.choice([(255, 120, 150), (255, 220, 90), (255, 255, 255),
                          (190, 140, 255)])
        c.circle(x, y, 5, col)
        c.circle(x, y, 2, (255, 170, 40))
    for _ in range(70):
        x = rng.uniform(6, 1018)
        y = rng.uniform(876, 1014)
        c.line(x, y, x - 4, y - 13, 3, (52, 140, 62))
        c.line(x, y, x + 5, y - 11, 3, (62, 155, 70))


def draw_sun(c):
    cx, cy, r = 118, 118, 76
    for i in range(12):
        a = i * math.pi / 6 + 0.2
        x1, y1 = cx + (r + 8) * math.cos(a), cy + (r + 8) * math.sin(a)
        x2, y2 = cx + (r + 38) * math.cos(a), cy + (r + 38) * math.sin(a)
        c.line(x1, y1, x2, y2, 11, SUN_DARK)
    c.circle(cx, cy, r, SUN)
    c.ellipse_outline(cx, cy, r, r, 5, SUN_DARK)
    # smug half-lidded eyes looking right, toward the cloud
    for ex in (cx - 30, cx + 26):
        c.ellipse(ex, cy - 12, 15, 13, WHITE)
        c.circle(ex + 7, cy - 8, 6, INK)
        c.rect(ex - 16, cy - 30, 32, 13, SUN)
        c.line(ex - 15, cy - 18, ex + 15, cy - 21, 5, INK)
    # raised brow + smirk: the sky absolutely waited for this
    c.line(cx + 8, cy - 44, cx + 44, cy - 50, 6, INK)
    c.ellipse_outline(cx + 6, cy + 16, 30, 20, 6, INK, 0.25, 1.9)


def draw_cloud(c):
    blobs = [(300, 205, 130, 82), (430, 158, 155, 98), (580, 145, 165, 104),
             (730, 165, 150, 94), (845, 212, 118, 76), (512, 215, 230, 84)]
    for cx, cy, rx, ry in blobs:
        c.ellipse(cx, cy, rx, ry, CLOUD)
    for cx, cy, rx, ry in [(360, 252, 120, 46), (560, 264, 160, 50),
                           (770, 250, 120, 44)]:
        c.ellipse(cx, cy, rx, ry, CLOUD_LIGHT)
    for cx, cy, rx, ry in [(430, 128, 110, 52), (620, 112, 120, 56)]:
        c.ellipse(cx, cy, rx, ry, (76, 92, 122))
    # sly face looking down at the laundry
    for ex in (512, 592):
        c.ellipse(ex, 196, 27, 21, WHITE)
        c.circle(ex, 207, 10, INK)
        c.circle(ex + 3, 203, 3, WHITE)
        c.rect(ex - 28, 172, 56, 14, CLOUD)
        c.line(ex - 26, 186, ex + 26, 182, 6, CLOUD_DARK)
    c.ellipse_outline(552, 228, 42, 26, 7, CLOUD_DARK, 0.3, 2.2)
    c.circle(468, 232, 15, (120, 130, 160))
    c.circle(640, 232, 15, (120, 130, 160))


def draw_bird(c):
    # a bird that read the sky correctly, fleeing with its own umbrella
    bx, by = 884, 268
    c.line(bx - 70, by + 6, bx - 118, by + 2, 5, RAIN_LIGHT)
    c.line(bx - 66, by + 26, bx - 106, by + 26, 5, RAIN_LIGHT)
    c.ellipse(bx, by, 44, 30, (90, 170, 235))
    c.circle(bx + 38, by - 18, 24, (90, 170, 235))
    c.poly([(bx + 58, by - 22), (bx + 86, by - 13), (bx + 57, by - 6)],
           (255, 170, 40))
    c.circle(bx + 44, by - 24, 6, INK)
    c.circle(bx + 46, by - 26, 2, WHITE)
    c.ellipse(bx - 4, by - 2, 30, 16, (55, 130, 205))
    c.poly([(bx - 40, by), (bx - 78, by - 18), (bx - 72, by + 12)],
           (55, 130, 205))
    # umbrella: tall dome with scalloped rim
    dome = []
    for i in range(25):
        a = math.pi + i / 24 * math.pi
        dome.append((bx + 6 + 74 * math.cos(a), by - 52 + 52 * math.sin(a)))
    dome += [(bx + 80, by - 52), (bx - 68, by - 52)]
    c.poly(dome, (235, 80, 95))
    for dx in (-56, -28, 0, 28, 56):
        c.circle(bx + 6 + dx, by - 50, 13, (235, 80, 95))
    for dx in (-42, -14, 14, 42):
        c.line(bx + 6, by - 102, bx + 6 + dx, by - 52, 4, (200, 55, 72))
    c.line(bx + 6, by - 116, bx + 6, by - 100, 6, INK)
    c.line(bx + 6, by - 54, bx + 6, by - 24, 5, INK)
    c.ellipse_outline(bx - 2, by - 22, 9, 9, 5, INK, 0, math.pi)


def clothespin(c, x, y):
    c.rounded_rect(x - 7, y - 16, 14, 34, 5, (240, 200, 130))
    c.line(x - 7, y + 2, x + 7, y + 2, 3, WOOD_DARK)
    c.circle(x, y - 8, 3, WOOD_DARK)


def draw_laundry(c):
    # poles
    for x in (64, 952):
        c.rect(x - 11, 300, 22, 580, WOOD)
        c.rect(x - 11, 300, 7, 580, WOOD_DARK)
        c.rect(x - 46, 322, 92, 16, WOOD)
        c.circle(x, 296, 14, WOOD_DARK)
    # line (behind clothes tops, redrawn over pins later)
    pts = [(x, line_y(x)) for x in range(64, 953, 16)]
    for i in range(len(pts) - 1):
        c.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 5, INK)

    # 1. white sheet with teal stripes, wavy hem
    sheet = [(112, line_y(112)), (262, line_y(262)), (258, 548),
             (222, 528), (186, 552), (148, 530), (114, 550)]
    c.poly(sheet, (252, 252, 248))
    c.poly([(116, 492), (259, 492), (258, 522), (116, 522)], (45, 180, 190))
    c.poly([(116, 462), (259, 462), (259, 476), (116, 476)], (45, 180, 190))
    c.poly_outline(sheet, 6, INK)
    c.line(150, 400, 148, 500, 4, (215, 225, 230))
    c.line(222, 400, 224, 500, 4, (215, 225, 230))

    # 2. big orange shirt
    ty = line_y(370)
    shirt = [(318, ty - 6), (352, ty - 22), (392, ty - 22), (428, ty - 4),
             (472, ty + 58), (424, ty + 88), (424, ty + 196),
             (322, ty + 196), (322, ty + 88), (276, ty + 56)]
    c.poly(shirt, (250, 122, 45))
    c.poly([(322, ty + 160), (424, ty + 160), (424, ty + 196),
            (322, ty + 196)], (225, 95, 32))
    c.ellipse(372, ty - 20, 22, 13, (225, 95, 32))
    c.ellipse_outline(372, ty - 20, 22, 13, 5, INK, 0, math.pi)
    c.circle(372, ty + 78, 30, (255, 205, 60))
    c.circle(372, ty + 78, 30, (255, 205, 60))
    c.ellipse_outline(372, ty + 78, 30, 30, 4, (225, 95, 32))
    c.poly_outline(shirt, 6, INK)

    # 3. blue trousers
    ty = line_y(545)
    pants = [(492, ty - 8), (600, ty - 8), (608, ty + 196), (560, ty + 196),
             (546, ty + 66), (534, ty + 196), (486, ty + 196)]
    c.poly(pants, (55, 105, 205))
    c.rect(492, ty - 8, 108, 26, (40, 82, 170))
    c.line(492, ty + 18, 600, ty + 18, 4, INK)
    for bx in (512, 546, 580):
        c.line(bx, ty - 8, bx, ty + 16, 7, (40, 82, 170))
    c.poly([(487, ty + 168), (533, ty + 168), (534, ty + 196),
            (486, ty + 196)], (40, 82, 170))
    c.poly([(561, ty + 168), (607, ty + 168), (608, ty + 196),
            (560, ty + 196)], (40, 82, 170))
    c.poly_outline(pants, 6, INK)

    # 4. pink dress
    ty = line_y(700)
    c.line(678, ty - 2, 682, ty + 30, 10, (245, 110, 165))
    c.line(726, ty - 2, 722, ty + 30, 10, (245, 110, 165))
    dress = [(664, ty + 22), (740, ty + 22), (724, ty + 62),
             (776, ty + 198), (736, ty + 182), (702, ty + 202),
             (668, ty + 182), (628, ty + 198), (680, ty + 62)]
    c.poly(dress, (245, 110, 165))
    c.poly([(680, ty + 62), (724, ty + 62), (736, ty + 96),
            (668, ty + 96)], (225, 80, 140))
    for dx, dy in ((672, 130), (706, 152), (738, 128), (690, 176),
                   (724, 178)):
        c.circle(dx, ty + dy, 9, (255, 215, 235))
    c.ellipse(702, ty + 24, 24, 12, (225, 80, 140))
    c.poly_outline(dress, 6, INK)

    # 5. yellow towel + socks
    ty = line_y(862)
    towel = [(800, ty - 4), (884, ty - 4), (882, ty + 150),
             (842, ty + 134), (802, ty + 150)]
    c.poly(towel, (255, 214, 64))
    c.poly([(801, ty + 104), (883, ty + 104), (882, ty + 128),
            (802, ty + 128)], (250, 150, 50))
    c.poly_outline(towel, 6, INK)
    for sx, col in ((902, (90, 200, 130)), (936, (170, 120, 240))):
        sy = line_y(sx)
        sock = [(sx - 15, sy), (sx + 15, sy), (sx + 15, sy + 62),
                (sx + 34, sy + 84), (sx + 30, sy + 108), (sx - 6, sy + 104),
                (sx - 15, sy + 82)]
        c.poly(sock, col)
        c.rect(sx - 15, sy, 30, 14, WHITE)
        c.poly_outline(sock, 5, INK)

    for x in (128, 246, 330, 416, 504, 588, 678, 728, 814, 870, 902, 936):
        clothespin(c, x, line_y(x))


def splash(c, x, y, s=1.0):
    for dx, dy in ((-16, -12), (-7, -20), (3, -23), (13, -16), (19, -7)):
        c.line(x, y, x + dx * s, y + dy * s, 5, RAIN)
        c.circle(x + dx * s, y + dy * s, 4.5 * s, RAIN_LIGHT)
    c.ellipse(x, y, 13 * s, 5 * s, RAIN_LIGHT)


def teardrop(c, x, y, s, color=RAIN):
    pts = []
    for i in range(25):
        a = i / 24 * 2 * math.pi
        # teardrop: narrow top (tip up-right, falling slant), fat bottom
        rx = 11 * s * (0.55 + 0.45 * (math.sin(a) * 0.5 + 0.5))
        px = x + rx * math.cos(a) + 7 * s * max(0.0, -math.sin(a))
        py = y + 17 * s * math.sin(a)
        pts.append((px, py))
    c.poly(pts, color)
    c.circle(x - 4 * s, y + 7 * s, 3.2 * s, WHITE)


def draw_rain(c):
    rng = random.Random(7)
    # pale streaks inside the shaft under the cloud only
    for _ in range(52):
        x = rng.uniform(190, 900)
        y = rng.uniform(292, 700)
        c.line(x + 12, y - 34, x, y, 4, (165, 220, 250))
    # fat first drops
    for _ in range(36):
        x = rng.uniform(200, 900)
        y = rng.uniform(300, 625)
        if 405 < x < 625 and y > 545:
            continue  # keep the owner's face clear
        teardrop(c, x, y, rng.uniform(0.7, 1.25))
    # hero drops hitting the laundry, with splashes + wet spots
    hits = [(185, 420), (342, 528), (515, 498), (700, 500), (842, 470)]
    for x, y in hits:
        splash(c, x, y, 0.92)
    # drips off hems
    for x, y in ((186, 566), (372, 596), (510, 612), (584, 612),
                 (702, 616), (842, 540), (930, 512)):
        teardrop(c, x, y, 0.8)


def draw_wet_spots(c):
    spots = [(185, 428, (188, 220, 232)), (342, 536, (215, 82, 28)),
              (515, 506, (38, 78, 165)), (700, 508, (215, 72, 130)),
              (842, 478, (238, 188, 45))]
    for x, y, col in spots:
        c.ellipse(x, y, 27, 17, col)
        c.ellipse(x - 15, y + 10, 15, 10, col)
        c.ellipse(x + 17, y + 9, 13, 9, col)


def draw_owner(c):
    cx = 512
    # body: teal top + apron
    c.rect(cx - 26, 764, 52, 44, SKIN_SHADE)
    body = [(420, 796), (604, 796), (632, 960), (392, 960)]
    c.poly(body, (35, 165, 160))
    c.ellipse(cx, 798, 34, 16, SKIN)
    apron = [(460, 824), (564, 824), (586, 960), (438, 960)]
    c.poly(apron, (255, 240, 215))
    c.line(468, 824, 488, 796, 8, (255, 240, 215))
    c.line(556, 824, 536, 796, 8, (255, 240, 215))
    c.line(460, 824, 564, 824, 5, (210, 185, 150))
    c.ellipse(532, 862, 24, 15, (238, 222, 192))
    c.rect(478, 886, 68, 48, (245, 225, 190))
    c.poly_outline([(478, 886), (546, 886), (546, 934), (478, 934)], 4,
                   (210, 185, 150))
    c.poly_outline(body, 6, INK)
    # arms thrown up, hands pressed to cheeks
    c.line(440, 822, 402, 742, 44, (35, 165, 160))
    c.line(584, 822, 622, 742, 44, (35, 165, 160))
    c.line(402, 742, 428, 706, 34, SKIN)
    c.line(622, 742, 596, 706, 34, SKIN)
    # head
    c.circle(cx, 692, 96, SKIN)
    c.ellipse_outline(cx, 692, 96, 96, 6, INK)
    # hair: cap + bun
    c.circle(cx + 62, 600, 36, HAIR)
    c.ellipse_outline(cx + 62, 600, 36, 36, 5, (45, 28, 22))
    hair = []
    for i in range(21):
        a = math.pi + i / 20 * math.pi
        hair.append((cx + 97 * math.cos(a), 692 + 97 * math.sin(a)))
    hair += [(cx + 88, 650), (cx + 40, 622), (cx - 30, 640), (cx - 88, 648)]
    c.poly(hair, HAIR)
    # hands on cheeks (over face edges)
    c.ellipse(424, 716, 26, 34, SKIN)
    c.ellipse_outline(424, 716, 26, 34, 5, SKIN_SHADE)
    c.ellipse(600, 716, 26, 34, SKIN)
    c.ellipse_outline(600, 716, 26, 34, 5, SKIN_SHADE)
    for fx in (414, 426, 438):
        c.line(fx, 694, fx - 2, 720, 4, SKIN_SHADE)
    for fx in (588, 600, 612):
        c.line(fx, 694, fx + 2, 720, 4, SKIN_SHADE)
    # wide eyes staring up at the rain
    for ex in (cx - 38, cx + 38):
        c.ellipse(ex, 682, 24, 28, WHITE)
        c.ellipse_outline(ex, 682, 24, 28, 4, INK)
        c.circle(ex, 664, 10, INK)
        c.circle(ex + 3, 660, 3.5, WHITE)
    # raised brows
    c.ellipse_outline(cx - 38, 648, 26, 14, 7, HAIR, math.pi * 1.08,
                      math.pi * 1.92)
    c.ellipse_outline(cx + 38, 648, 26, 14, 7, HAIR, math.pi * 1.08,
                      math.pi * 1.92)
    # nose + O mouth of realization
    c.line(cx + 2, 696, cx - 4, 712, 5, SKIN_SHADE)
    c.ellipse(cx, 742, 20, 26, (140, 45, 55))
    c.ellipse_outline(cx, 742, 20, 26, 5, INK)
    c.ellipse(cx, 756, 12, 9, (235, 120, 130))
    c.circle(cx - 66, 724, 15, (255, 165, 150))
    c.circle(cx + 66, 724, 15, (255, 165, 150))
    # a fat drop about to land right on the forehead
    teardrop(c, cx - 34, 556, 1.05)
    teardrop(c, cx + 96, 586, 0.85)


def draw_foreground(c):
    # tipped empty laundry basket, one sock escaped into the puddle
    basket = [(238, 884), (372, 884), (352, 972), (258, 972)]
    c.poly(basket, (245, 245, 250))
    for i in range(5):
        x = 262 + i * 24
        c.line(x, 892, x - 6, 964, 7, (190, 200, 215))
    c.rect(230, 872, 150, 20, (90, 170, 235))
    c.ellipse_outline(305, 872, 62, 26, 7, (90, 170, 235), math.pi,
                      2 * math.pi)
    c.poly_outline(basket, 6, INK)
    # puddle with ripples
    c.ellipse(540, 982, 210, 34, (110, 195, 245))
    c.ellipse(540, 978, 210, 32, (140, 212, 252))
    for rx, ry in ((70, 13), (128, 21), (182, 28)):
        c.ellipse_outline(505, 980, rx, ry, 4, WHITE)
    for x, y in ((420, 968), (640, 990), (700, 968)):
        splash(c, x, y, 0.55)
    # escaped sock floating in the puddle
    sock = [(592, 976), (640, 970), (664, 982), (660, 998), (618, 1000),
            (596, 992)]
    c.poly(sock, (90, 200, 130))
    c.poly([(592, 976), (608, 974), (610, 996), (596, 992)], WHITE)
    c.poly_outline(sock, 4, INK)
    # cat sheltering at the right, unimpressed
    kx, ky = 828, 930
    c.ellipse(kx, ky + 22, 52, 34, (250, 160, 70))
    c.circle(kx - 34, ky - 12, 32, (250, 160, 70))
    c.poly([(kx - 60, ky - 34), (kx - 52, ky - 66), (kx - 34, ky - 40)],
           (250, 160, 70))
    c.poly([(kx - 24, ky - 42), (kx - 8, ky - 68), (kx - 2, ky - 36)],
           (250, 160, 70))
    c.line(kx + 48, ky + 34, kx + 92, ky - 6, 13, (250, 160, 70))
    c.line(kx + 84, ky + 4, kx + 92, ky - 6, 13, (225, 130, 50))
    for ex in (kx - 46, kx - 24):
        c.line(ex - 7, ky - 16, ex + 7, ky - 16, 5, INK)
    c.poly([(kx - 38, ky - 4), (kx - 30, ky - 4), (kx - 34, ky + 3)],
           (235, 110, 130))
    for dx in (-16, 4, 24):
        c.line(kx + dx, ky + 2, kx + dx, ky + 34, 7, (225, 130, 50))


def render():
    c = Canvas()
    draw_background(c)
    draw_sun(c)
    draw_cloud(c)
    draw_bird(c)
    draw_laundry(c)
    draw_wet_spots(c)
    draw_rain(c)
    draw_owner(c)
    draw_foreground(c)
    return c


def downsample(c):
    src = c.px
    out = bytearray(SIZE * SIZE * 3)
    row = W * 3
    for y in range(SIZE):
        s0 = (2 * y) * row
        s1 = s0 + row
        d = y * SIZE * 3
        for x in range(SIZE):
            i = x * 6
            j = d + x * 3
            out[j] = (src[s0 + i] + src[s0 + i + 3] + src[s1 + i] +
                      src[s1 + i + 3]) >> 2
            out[j + 1] = (src[s0 + i + 1] + src[s0 + i + 4] +
                          src[s1 + i + 1] + src[s1 + i + 4]) >> 2
            out[j + 2] = (src[s0 + i + 2] + src[s0 + i + 5] +
                          src[s1 + i + 2] + src[s1 + i + 5]) >> 2
    return bytes(out)


def encode_png(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    png = encode_png(downsample(render()))
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as f:
            f.write(png)
    except OSError:
        os.makedirs("output", exist_ok=True)
        with open(os.path.join("output", "entry.png"), "wb") as f:
            f.write(png)


if __name__ == "__main__":
    main()
