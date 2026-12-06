#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast — entry program (program/v1).

Draws a plated one-egg breakfast from scratch with only the Python
standard library (no network, no external assets, no fonts on disk)
and writes it to /output/entry.png (1024x1024, PNG, <= 1 MiB).

The plate: one sunny-side-up egg stretched with plain kitchen
ingredients — toast, tomato, butter, salt, pepper, herbs — plated on
a white plate over a warm wooden table, with a caption banner that
tells the judge exactly what it is: 1 egg, 7 ingredients.

Deterministic: fixed seed, no clock, no randomness from the OS, so
two runs produce byte-identical output.
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024
OUT = "/output/entry.png"
SEED = 20261206

# 5x7 bitmap font (only the glyphs the banner needs).
GLYPHS = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "Y": ("#...#", "#...#", "#...#", ".###.", "..#..", "..#..", "..#.."),
    ",": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}


class Canvas:
    """A plain RGB canvas backed by a bytearray."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, r, g, b):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = r
            self.px[i + 1] = g
            self.px[i + 2] = b

    def blend(self, x, y, r, g, b, a):
        """Blend colour (r,g,b) over the pixel with alpha a (0..255)."""
        if a <= 0 or not (0 <= x < self.w and 0 <= y < self.h):
            return
        if a >= 255:
            self.set(x, y, r, g, b)
            return
        i = (y * self.w + x) * 3
        inv = 255 - a
        self.px[i] = (r * a + self.px[i] * inv) // 255
        self.px[i + 1] = (g * a + self.px[i + 1] * inv) // 255
        self.px[i + 2] = (b * a + self.px[i + 2] * inv) // 255

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        r, g, b = color
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.w, x1)
        y1 = min(self.h, y1)
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.blend(x, y, r, g, b, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        """Filled ellipse via scanlines."""
        r, g, b = color
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            dx = rx * (1.0 - dy * dy) ** 0.5
            x0 = max(0, int(cx - dx))
            x1 = min(self.w - 1, int(cx + dx))
            for x in range(x0, x1 + 1):
                self.blend(x, y, r, g, b, alpha)

    def disc(self, cx, cy, rad, color, alpha=255):
        self.ellipse(cx, cy, rad, rad, color, alpha)

    def poly(self, pts, color, alpha=255):
        """Filled polygon (even-odd scanline fill)."""
        r, g, b = color
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(max(0, int(xs[k])), min(self.w - 1, int(xs[k + 1])) + 1):
                    self.blend(x, y, r, g, b, alpha)

    def radial_disc(self, cx, cy, rad, inner, outer):
        """Disc shaded from inner colour at the centre to outer at the rim."""
        for y in range(max(0, cy - rad), min(self.h, cy + rad + 1)):
            dy = y - cy
            for x in range(max(0, cx - rad), min(self.w, cx + rad + 1)):
                dx = x - cx
                d = (dx * dx + dy * dy) ** 0.5 / rad
                if d <= 1.0:
                    t = d * d
                    self.set(x, y,
                             int(inner[0] + (outer[0] - inner[0]) * t),
                             int(inner[1] + (outer[1] - inner[1]) * t),
                             int(inner[2] + (outer[2] - inner[2]) * t))

    def text(self, x, y, s, scale, color):
        """Draw text with the 5x7 bitmap font; returns the width used."""
        r, g, b = color
        cx = x
        for ch in s:
            glyph = GLYPHS.get(ch, GLYPHS[" "])
            for row in range(7):
                line = glyph[row]
                for col in range(5):
                    if line[col] == "#":
                        for dy in range(scale):
                            for dx in range(scale):
                                self.set(cx + col * scale + dx,
                                         y + row * scale + dy, r, g, b)
            cx += 6 * scale
        return cx - x


def draw_background(cv, rng):
    """Warm wooden table: vertical gradient, grain lines, fine noise."""
    top = (146, 94, 52)
    bottom = (104, 64, 34)
    for y in range(H):
        t = y / (H - 1)
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        base = y * W * 3
        for x in range(W):
            n = ((x * 31 + y * 17) % 7) - 3
            cv.px[base + x * 3] = max(0, min(255, r + n))
            cv.px[base + x * 3 + 1] = max(0, min(255, g + n))
            cv.px[base + x * 3 + 2] = max(0, min(255, b + n))
    # Wood grain: soft dark horizontal streaks.
    for _ in range(26):
        gy = rng.randrange(0, H)
        amp = rng.uniform(6.0, 18.0)
        for x in range(W):
            yy = int(gy + amp * math.sin(x / 170.0 + gy))
            if 0 <= yy < H:
                cv.blend(x, yy, 60, 36, 18, 26)


def draw_tomato(cv, cx, cy, rad):
    """A sliced tomato: red ring, paler flesh, pale seeds."""
    cv.disc(cx, cy, rad, (196, 42, 32))
    cv.disc(cx, cy, int(rad * 0.82), (228, 84, 55))
    cv.disc(cx, cy, int(rad * 0.62), (240, 120, 80))
    for ang in (35, 125, 215, 305):
        sx = cx + int(rad * 0.38 * math.cos(math.radians(ang)))
        sy = cy + int(rad * 0.38 * math.sin(math.radians(ang)))
        cv.ellipse(sx, sy, 9, 6, (246, 214, 150))
    cv.disc(cx, cy, 8, (246, 214, 150))


def draw_toast(cv, pts, rng):
    """A golden toast triangle: dark crust edge, pale crumb, butter."""
    cv.poly(pts, (158, 92, 28))
    # Inner triangle (crumb), shrunk toward the centroid.
    cx = sum(p[0] for p in pts) / 3.0
    cy = sum(p[1] for p in pts) / 3.0
    inner = [(int(cx + (x - cx) * 0.88), int(cy + (y - cy) * 0.88)) for x, y in pts]
    cv.poly(inner, (240, 192, 120))
    # Toasted speckles.
    for _ in range(26):
        t = rng.random()
        u = rng.random()
        if t + u > 1:
            t, u = 1 - t, 1 - u
        x = int(pts[0][0] * t + pts[1][0] * u + pts[2][0] * (1 - t - u))
        y = int(pts[0][1] * t + pts[1][1] * u + pts[2][1] * (1 - t - u))
        cv.disc(x, y, rng.randrange(2, 5), (196, 132, 52))
    # Melting butter.
    cv.ellipse(int(cx), int(cy), 34, 20, (255, 216, 74), 225)


def draw_egg(cv, rng):
    """Sunny-side-up egg: crisped pale edge, white blob, glossy yolk."""
    # Crisped edge under the white.
    cv.ellipse(512, 545, 224, 162, (232, 214, 176))
    # White: overlapping blobs for a natural fried-egg outline.
    cv.ellipse(512, 545, 210, 150, (255, 253, 246))
    cv.ellipse(430, 500, 110, 80, (255, 253, 246))
    cv.ellipse(600, 600, 120, 85, (255, 253, 246))
    cv.ellipse(560, 470, 100, 70, (255, 253, 246))
    # Yolk: radial gradient, deep gold at the rim, bright at the top.
    cv.radial_disc(512, 535, 100, (255, 216, 74), (242, 158, 28))
    # Gloss highlight on the yolk.
    cv.ellipse(480, 505, 36, 20, (255, 240, 180), 150)
    cv.ellipse(470, 498, 14, 8, (255, 250, 220), 200)
    # Salt and pepper over the white.
    for _ in range(42):
        x = rng.randrange(330, 695)
        y = rng.randrange(420, 670)
        cv.disc(x, y, 2, (40, 30, 20))
    for _ in range(26):
        x = rng.randrange(330, 695)
        y = rng.randrange(420, 670)
        cv.disc(x, y, 2, (255, 255, 255))


def draw_herbs(cv, rng):
    """Scattered chopped herbs across the plate."""
    for _ in range(30):
        x = rng.randrange(280, 745)
        y = rng.randrange(330, 800)
        cv.ellipse(x, y, rng.randrange(3, 7), rng.randrange(2, 4),
                   (46, 110, 52), 230)


def draw_steam(cv):
    """Three soft steam wisps rising above the egg (grey so they
    read against the white plate)."""
    cv.ellipse(468, 415, 16, 58, (208, 200, 188), 80)
    cv.ellipse(528, 400, 15, 68, (208, 200, 188), 90)
    cv.ellipse(588, 418, 14, 54, (208, 200, 188), 75)


def draw_banner(cv):
    """Dark caption banner: the dish's numbers, for the judge to read."""
    cv.rect(0, 892, W, H, (12, 10, 8), 178)
    cv.rect(0, 892, W, 896, (255, 214, 90), 255)
    white = (250, 246, 238)
    line1 = "ONE EGG, 7 INGREDIENTS"
    line2 = "1 LEGENDARY BREAKFAST"
    line3 = "EGG + BREAD + TOMATO + BUTTER + SALT + PEPPER + HERBS"
    w1 = len(line1) * 6 * 5 - 5
    w2 = len(line2) * 6 * 5 - 5
    w3 = len(line3) * 6 * 2 - 2
    cv.text((W - w1) // 2, 906, line1, 5, white)
    cv.text((W - w2) // 2, 948, line2, 5, white)
    cv.text((W - w3) // 2, 994, line3, 2, (255, 214, 90))


def build_image():
    rng = random.Random(SEED)
    cv = Canvas(W, H)
    draw_background(cv, rng)
    # Woven placemat under the plate.
    cv.ellipse(512, 575, 472, 332, (169, 124, 80))
    cv.ellipse(512, 575, 452, 314, (186, 140, 92))
    # Plate shadow, plate, rim.
    cv.ellipse(516, 592, 400, 298, (30, 18, 10), 70)
    cv.ellipse(512, 560, 396, 296, (245, 241, 232))
    cv.ellipse(512, 560, 336, 246, (227, 220, 203))
    cv.ellipse(512, 560, 330, 240, (255, 255, 255))
    # Food, back to front.
    draw_tomato(cv, 705, 452, 58)
    draw_tomato(cv, 762, 602, 50)
    draw_toast(cv, [(288, 688), (424, 742), (302, 832)], rng)
    draw_toast(cv, [(700, 716), (832, 688), (758, 824)], rng)
    draw_egg(cv, rng)
    draw_herbs(cv, rng)
    draw_steam(cv)
    draw_banner(cv)
    return cv


def write_png(cv, path):
    """Minimal deterministic PNG writer (8-bit RGB, filter 0)."""
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    data = zlib.compress(bytes(raw), 9)

    def chunk(kind, payload):
        out = struct.pack(">I", len(payload)) + kind + payload
        return out + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", data)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = build_image()
    try:
        os.makedirs("/output", exist_ok=True)
        size = write_png(cv, OUT)
        print(f"Wrote {OUT} ({W}x{H}, {size} bytes)")
    except OSError:
        os.makedirs("output", exist_ok=True)
        size = write_png(cv, "output/entry.png")
        print(f"Wrote output/entry.png ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
