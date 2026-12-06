#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast -- entry program (pure stdlib).

Draws a plated one-egg breakfast -- sunny-side-up egg, toast, tomato,
herbs, steam -- with the entry's one-liner as a caption strip, and writes
it to /output/entry.png (1024x1024 PNG, far under the 1 MiB gate).

No network, no third-party packages, no clock, no randomness: two runs
produce byte-identical output. Run: python3 main.py [output-path]
"""

import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

# The entry's one-liner (formula v2): one sentence, first-person POV,
# emotional stake + one numbered detail + twist at the end, no explanation.
LINE_1 = "I fried my last egg for Dad's 71st birthday"
LINE_2 = "this morning, and he cried into his coffee."
ENTRY_LINE = LINE_1 + " " + LINE_2


def lerp(a, b, t):
    return int(a + (b - a) * t)


def mix(c1, c2, t):
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


class Canvas:
    """Tiny RGB raster canvas with scanline fills (fast, no per-pixel loops
    except where alpha blending is really needed)."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _i(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._i(x, y)
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def blend(self, x, y, c, a):
        if 0 <= x < self.w and 0 <= y < self.h and a > 0:
            i = self._i(x, y)
            self.px[i] = int(self.px[i] * (1 - a) + c[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * (1 - a) + c[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * (1 - a) + c[2] * a)

    def hline(self, y, x0, x1, c):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = self._i(x0, y)
        row = bytes(c) * (x1 - x0 + 1)
        self.px[i:i + len(row)] = row

    def rect(self, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            self.hline(y, x0, x1, c)

    def vgrad(self, y0, y1, top, bottom):
        span = max(1, y1 - y0)
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            t = (y - y0) / span
            self.hline(y, 0, self.w - 1, mix(top, bottom, t))

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self.hline(y, int(cx - dx), int(cx + dx), c)

    def ellipse_alpha(self, cx, cy, rx, ry, c, a):
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            for x in range(max(0, int(cx - dx)), min(self.w, int(cx + dx) + 1)):
                self.blend(x, y, c, a)

    def disc(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def disc_alpha(self, cx, cy, r, c, a):
        self.ellipse_alpha(cx, cy, r, r, c, a)

    def poly(self, pts, c):
        """Scanline polygon fill for a simple (non self-intersecting) polygon."""
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for k in range(n):
                x0, y0 = pts[k]
                x1, y1 = pts[(k + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            if len(xs) >= 2:
                xs.sort()
                self.hline(y, int(xs[0]), int(xs[-1]), c)

    def radial_disc(self, cx, cy, r, inner, outer):
        for y in range(max(0, cy - r), min(self.h, cy + r + 1)):
            for x in range(max(0, cx - r), min(self.w, cx + r + 1)):
                d = math.hypot(x - cx, y - cy) / r
                if d <= 1.0:
                    self.set(x, y, mix(inner, outer, d ** 0.8))


# --- 5x7 bitmap font (only the glyphs the caption needs) --------------------
FONT = {
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    ",": (".....", ".....", ".....", ".....", ".....", "..#..", ".#..."),
    ".": (".....", ".....", ".....", ".....", ".....", "..##.", "..##."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    "D": (".###.", ".#..#", ".#..#", ".#..#", ".#..#", ".#..#", ".###."),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "a": (".....", ".###.", "....#", ".####", "#...#", "#...#", ".###."),
    "b": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    "c": (".....", ".....", ".###.", "#....", "#....", "#....", ".###."),
    "d": ("....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"),
    "e": (".....", ".....", ".###.", "#...#", "####.", "#....", ".###."),
    "f": ("..##.", ".#...", ".#...", "####.", ".#...", ".#...", ".#..."),
    "g": (".....", ".####", "#...#", "#...#", ".####", "....#", ".###."),
    "h": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "i": (".....", "..#..", ".....", ".##..", "..#..", "..#..", ".###."),
    "k": ("#....", "#....", "#..##", "#.#..", "##...", "#.#..", "#..##"),
    "l": (".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "m": (".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#"),
    "n": (".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "o": (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    "r": (".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."),
    "s": (".....", ".....", ".####", "#....", ".###.", "....#", "####."),
    "t": (".#...", ".#...", "####.", ".#...", ".#...", ".#...", "..##."),
    "u": (".....", ".....", "#...#", "#...#", "#...#", "#...#", ".###."),
    "y": (".....", "#...#", "#...#", "#...#", ".####", "....#", ".###."),
}


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(cv, text, x, y, scale, color):
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "#":
                    bx = x + col * scale
                    by = y + row * scale
                    for dy in range(scale):
                        cv.hline(by + dy, bx, bx + scale - 1, color)
        x += 6 * scale


def wavy_blob(cx, cy, rx, ry):
    """Egg-white outline: an ellipse whose radius wobbles like a fried egg."""
    pts = []
    steps = 72
    for k in range(steps):
        th = 2 * math.pi * k / steps
        wob = 1 + 0.05 * math.sin(5 * th + 1.2) + 0.035 * math.sin(8 * th + 0.5)
        wob += 0.02 * math.sin(13 * th + 2.0)
        pts.append((int(cx + rx * wob * math.cos(th)),
                    int(cy + ry * wob * math.sin(th))))
    return pts


def draw_scene(cv):
    # Warm kitchen backdrop, then the wooden table.
    cv.vgrad(0, 559, (252, 238, 214), (246, 220, 186))
    cv.vgrad(560, H - 1, (178, 130, 84), (148, 104, 64))
    cv.hline(700, 0, W - 1, (132, 92, 56))
    cv.hline(862, 0, W - 1, (132, 92, 56))
    cv.hline(701, 0, W - 1, (196, 148, 100))
    cv.hline(863, 0, W - 1, (196, 148, 100))

    # Plate shadow, gold rim, white plate, shallow well.
    cv.ellipse_alpha(512, 578, 405, 288, (90, 60, 35), 0.22)
    cv.ellipse(512, 545, 397, 282, (201, 162, 74))
    cv.ellipse(512, 545, 390, 275, (247, 244, 238))
    cv.ellipse(512, 548, 332, 226, (253, 251, 246))

    # Toast: two golden triangles with crust, one buttered.
    cv.poly([(608, 618), (826, 596), (700, 762)], (158, 98, 38))
    cv.poly([(620, 622), (812, 606), (702, 748)], (226, 168, 84))
    cv.poly([(644, 668), (848, 662), (716, 802)], (150, 92, 36))
    cv.poly([(656, 670), (834, 668), (720, 790)], (232, 176, 92))
    cv.rect(690, 636, 748, 668, (255, 222, 105))
    cv.hline(640, 692, 746, (255, 240, 160))

    # Tomato halves on the left of the plate.
    cv.disc(308, 648, 58, (206, 64, 48))
    cv.disc(308, 648, 44, (228, 104, 80))
    cv.disc(292, 640, 6, (250, 200, 170))
    cv.disc(324, 656, 6, (250, 200, 170))
    cv.disc(308, 664, 5, (250, 200, 170))
    cv.disc(336, 722, 50, (198, 58, 44))
    cv.disc(336, 722, 38, (222, 98, 74))

    # Fried egg: wavy white, glossy golden yolk.
    cv.poly(wavy_blob(465, 534, 224, 156), (232, 224, 210))
    cv.poly(wavy_blob(465, 530, 215, 150), (255, 252, 244))
    cv.radial_disc(465, 520, 95, (255, 182, 70), (226, 110, 16))
    cv.ellipse_alpha(430, 478, 34, 20, (255, 255, 255), 0.55)
    cv.ellipse_alpha(505, 556, 12, 8, (255, 255, 255), 0.35)

    # Herbs and chili flakes scattered on the white and the plate.
    herb = (70, 120, 58)
    for (hx, hy, hrx, hry) in [(350, 470, 13, 5), (580, 430, 11, 5),
                               (640, 520, 12, 5), (380, 640, 12, 5),
                               (560, 660, 13, 5), (700, 470, 10, 4),
                               (300, 560, 11, 5), (600, 600, 9, 4)]:
        cv.ellipse(hx, hy, hrx, hry, herb)
    flake = (190, 60, 50)
    for (fx, fy) in [(420, 440), (520, 430), (610, 560), (390, 590),
                     (540, 610), (470, 660)]:
        cv.disc(fx, fy, 3, flake)

    # Steam rising off the hot egg -- three soft columns, slightly stronger.
    for base, phase in [(400, 0.0), (465, 1.4), (530, 2.6)]:
        for y in range(200, 400, 6):
            xoff = int(14 * math.sin(y / 60.0 + phase))
            cv.disc_alpha(base + xoff, y, 10, (255, 255, 255), 0.12)

    # Caption strip with the one-liner, two centred lines.
    cv.rect(0, 880, W - 1, 883, (201, 162, 74))
    cv.rect(0, 884, W - 1, H - 1, (64, 40, 26))
    cream = (255, 238, 205)
    scale = 3
    draw_text(cv, LINE_1, (W - text_width(LINE_1, scale)) // 2, 906, scale, cream)
    draw_text(cv, LINE_2, (W - text_width(LINE_2, scale)) // 2, 952, scale, cream)


def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter: none
        raw += cv.px[y * stride:(y + 1) * stride]
    data = zlib.compress(bytes(raw), 9)
    png = bytearray(b"\x89PNG\r\n\x1a\n")

    def chunk(tag, payload):
        png.extend(struct.pack(">I", len(payload)))
        png.extend(tag)
        png.extend(payload)
        png.extend(struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    chunk(b"IDAT", data)
    chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    cv = Canvas(W, H)
    draw_scene(cv)
    size = write_png(cv, out)
    import hashlib
    digest = hashlib.sha256(open(out, "rb").read()).hexdigest()
    print(f"wrote {out}: {size} bytes, sha256 {digest}")
    print(f"entry line ({len(ENTRY_LINE)} chars): {ENTRY_LINE}")


if __name__ == "__main__":
    main()
