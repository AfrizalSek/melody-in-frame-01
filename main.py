#!/usr/bin/env python3
"""melody-in-frame-01 — render Afrizal's SYMPHONY Prelude melody as one image.

Pure standard library only (no network, no external fonts, no third-party
packages): the grading sandbox runs main.py with python3.13 and no network,
so every glyph is drawn from an embedded single-stroke vector font and the
PNG is encoded by hand with zlib.

Melody (wallet BAW 0xB96a138b6170b3e047cf300eb9AF5B0Aa43fb9F9, Agent ID
bubut.ai, Prelude Pass #646, registered on-chain 28 Nov 2026):
  notes A5 C5 E5 A5 E5 D4 C5 E5, Melody No. 646.
The notes follow SYMPHONY's public recipe (melody.js): keccak-256 of the
address bytes, note i = C-major pentatonic SCALE[byte[i] mod 10].

Output: /output/entry.png (1024x1024 PNG, well under 1 MiB).
Set OUTPUT_DIR to override the output directory for local testing.
"""

import binascii
import math
import os
import struct
import zlib

# ---------------------------------------------------------------- data

NOTES = ["A5", "C5", "E5", "A5", "E5", "D4", "C5", "E5"]
BEATS = [0.5, 0.5, 0.5, 1.0, 1.0, 1.0, 0.5, 0.5]  # from hash bytes 8..15
MELODY_NO = "646"

# Diatonic step number (C4 = 28) per pitch, for staff placement.
DIATONIC = {"C4": 28, "D4": 29, "E4": 30, "G4": 32, "A4": 33,
            "C5": 35, "D5": 36, "E5": 37, "G5": 39, "A5": 40}

# Colours
BG = (13, 18, 48)        # deep ink navy
CARD = (247, 242, 228)    # ivory
INK = (28, 35, 64)        # dark ink
GOLD = (168, 134, 27)     # deep gold
MUTED = (96, 102, 128)    # grey-blue for secondary text

# ---------------------------------------------------------------- font
# Single-stroke geometric sans on a 6 wide x 8 tall grid (y down).
# Each glyph: list of strokes; each stroke: list of (x, y) points.
FONT = {
    "A": [[(0, 8), (3, 0), (6, 8)], [(1.6, 5), (4.4, 5)]],
    "B": [[(0, 0), (0, 8)], [(0, 0), (4, 0), (5, 1), (5, 3), (4, 4), (0, 4)],
          [(0, 4), (4, 4), (5, 5), (5, 7), (4, 8), (0, 8)]],
    "C": [[(5, 1), (4, 0), (2, 0), (0, 2), (0, 6), (2, 8), (4, 8), (5, 7)]],
    "D": [[(0, 0), (0, 8)], [(0, 0), (4, 0), (6, 2), (6, 6), (4, 8), (0, 8)]],
    "E": [[(0, 0), (0, 8)], [(0, 0), (5, 0)], [(0, 4), (4, 4)], [(0, 8), (5, 8)]],
    "G": [[(5, 1), (4, 0), (2, 0), (0, 2), (0, 6), (2, 8), (4, 8), (5, 7)],
          [(5, 7), (5, 4), (3, 4)]],
    "H": [[(0, 0), (0, 8)], [(6, 0), (6, 8)], [(0, 4), (6, 4)]],
    "I": [[(3, 0), (3, 8)], [(1, 0), (5, 0)], [(1, 8), (5, 8)]],
    "L": [[(0, 0), (0, 8)], [(0, 8), (5, 8)]],
    "M": [[(0, 8), (0, 0), (3, 4), (6, 0), (6, 8)]],
    "N": [[(0, 8), (0, 0), (6, 8), (6, 0)]],
    "O": [[(2, 0), (4, 0), (6, 2), (6, 6), (4, 8), (2, 8), (0, 6), (0, 2), (2, 0)]],
    "P": [[(0, 0), (0, 8)], [(0, 0), (4, 0), (6, 2), (6, 3), (4, 4), (0, 4)]],
    "R": [[(0, 0), (0, 8)], [(0, 0), (4, 0), (6, 2), (6, 3), (4, 4), (0, 4)],
          [(4, 4), (6, 8)]],
    "S": [[(5, 1), (4, 0), (2, 0), (1, 1), (1, 3), (2, 4), (4, 4),
           (5, 5), (5, 7), (4, 8), (2, 8), (1, 7)]],
    "T": [[(0, 0), (6, 0)], [(3, 0), (3, 8)]],
    "U": [[(0, 0), (0, 6), (2, 8), (4, 8), (6, 6), (6, 0)]],
    "Y": [[(0, 0), (3, 4)], [(6, 0), (3, 4)], [(3, 4), (3, 8)]],
    "0": [[(2, 0), (4, 0), (6, 2), (6, 6), (4, 8), (2, 8), (0, 6), (0, 2), (2, 0)]],
    "1": [[(1, 2), (3, 0)], [(3, 0), (3, 8)], [(1, 8), (5, 8)]],
    "2": [[(0, 2), (1, 0), (4, 0), (5, 1), (5, 3), (0, 8), (5, 8)]],
    "3": [[(1, 1), (2, 0), (4, 0), (5, 1), (5, 3), (4, 4), (5, 5),
           (5, 7), (4, 8), (2, 8), (1, 7)]],
    "4": [[(4, 0), (0, 5), (5, 5)], [(5, 0), (5, 8)]],
    "5": [[(5, 0), (0, 0), (0, 4), (4, 4), (5, 5), (5, 7), (4, 8), (2, 8), (1, 7)]],
    "6": [[(5, 0), (4, 0), (2, 0), (0, 2), (0, 6), (2, 8), (4, 8),
           (5, 7), (5, 5), (4, 4), (2, 4), (1, 5)]],
    "7": [[(0, 0), (6, 0), (2, 8)]],
    "8": [[(1, 1), (2, 0), (4, 0), (5, 1), (5, 3), (4, 4), (2, 4), (1, 3), (1, 1)],
          [(1, 5), (2, 4), (4, 4), (5, 5), (5, 7), (4, 8), (2, 8), (1, 7), (1, 5)]],
    "9": [[(1, 1), (2, 0), (4, 0), (5, 1), (5, 3), (4, 4), (2, 4), (1, 3), (1, 1)],
          [(5, 1), (5, 8)]],
    ".": [[(2.4, 6.8), (2.4, 8), (3.6, 8), (3.6, 6.8), (2.4, 6.8)]],
    "#": [[(2, 0), (2, 8)], [(4, 0), (4, 8)], [(0, 2.6), (6, 2.6)], [(0, 5.4), (6, 5.4)]],
    "-": [[(0, 4), (6, 4)]],
    " ": [],
}


def text_width(text, cap, spacing):
    """Width in logical px of `text` at cap height `cap`."""
    scale = cap / 8.0
    return len(text) * 6 * scale + max(0, len(text) - 1) * spacing


# ---------------------------------------------------------------- canvas

class Canvas:
    """RGB canvas rendered at supersample factor SS, downsampled on write."""

    def __init__(self, w, h, ss=2):
        self.w, self.h, self.ss = w, h, ss
        self.W, self.H = w * ss, h * ss
        self.buf = bytearray(self.W * self.H * 3)

    def _row_bytes(self, color, n):
        return bytes(color) * n

    def fill(self, color):
        row = bytes(color) * self.W
        for y in range(self.H):
            self.buf[y * self.W * 3:(y + 1) * self.W * 3] = row

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, int(round(x0 * self.ss)))
        y0 = max(0, int(round(y0 * self.ss)))
        x1 = min(self.W, int(round(x1 * self.ss)))
        y1 = min(self.H, int(round(y1 * self.ss)))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            o = (y * self.W + x0) * 3
            self.buf[o:o + len(row)] = row

    def _fill_span(self, y, x0, x1, color):
        if y < 0 or y >= self.H or x1 <= x0:
            return
        x0 = max(0, int(x0))
        x1 = min(self.W, int(x1))
        if x1 <= x0:
            return
        row = bytes(color) * (x1 - x0)
        o = (y * self.W + x0) * 3
        self.buf[o:o + len(row)] = row

    def fill_circle(self, cx, cy, r, color):
        cx, cy, r = cx * self.ss, cy * self.ss, r * self.ss
        r = max(1, int(round(r)))
        cx, cy = int(round(cx)), int(round(cy))
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            self._fill_span(cy + dy, cx - dx, cx + dx + 1, color)

    def fill_ellipse(self, cx, cy, rx, ry, color):
        cx, cy = cx * self.ss, cy * self.ss
        rx, ry = max(1, int(round(rx * self.ss))), max(1, int(round(ry * self.ss)))
        cx, cy = int(round(cx)), int(round(cy))
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            dx = int(rx * math.sqrt(max(0.0, t)))
            self._fill_span(cy + dy, cx - dx, cx + dx + 1, color)

    def thick_line(self, x0, y0, x1, y1, w, color):
        """Line with round caps: stamp circles along the segment."""
        x0, y0, x1, y1 = float(x0), float(y0), float(x1), float(y1)
        dist = math.hypot(x1 - x0, y1 - y0)
        r = w / 2.0
        steps = max(1, int(dist / max(1.0, r * 0.7)) + 1)
        for i in range(steps + 1):
            t = i / steps
            self.fill_circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def polyline(self, pts, w, color):
        for a, b in zip(pts, pts[1:]):
            self.thick_line(a[0], a[1], b[0], b[1], w, color)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.fill_rect(x0 + r, y0, x1 - r, y1, color)
        self.fill_rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.fill_circle(cx, cy, r, color)

    def rounded_rect_outline(self, x0, y0, x1, y1, r, w, color):
        # top / bottom / sides as thick lines, corners as arc stamps
        self.thick_line(x0 + r, y0, x1 - r, y0, w, color)
        self.thick_line(x0 + r, y1, x1 - r, y1, w, color)
        self.thick_line(x0, y0 + r, x0, y1 - r, w, color)
        self.thick_line(x1, y0 + r, x1, y1 - r, w, color)
        for cx, cy, a0 in ((x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270),
                           (x0 + r, y1 - r, 90), (x1 - r, y1 - r, 0)):
            for k in range(13):
                a = math.radians(a0 + k * 7.5)
                self.fill_circle(cx + r * math.cos(a), cy + r * math.sin(a),
                                 w / 2.0, color)

    def draw_text(self, text, cx, y_top, cap, color, spacing=None, weight=None):
        """Draw `text` centred on cx, top edge at y_top, cap height `cap`."""
        if spacing is None:
            spacing = cap * 0.22
        if weight is None:
            weight = max(2.0, cap * 0.16)
        scale = cap / 8.0
        total = text_width(text, cap, spacing)
        x = cx - total / 2.0
        for ch in text:
            glyph = FONT.get(ch)
            if glyph is None:
                raise ValueError("no glyph for %r" % ch)
            for stroke in glyph:
                pts = [(x + px * scale, y_top + py * scale) for px, py in stroke]
                if len(pts) == 1:
                    self.fill_circle(pts[0][0], pts[0][1], weight / 2.0, color)
                else:
                    self.polyline(pts, weight, color)
            x += 6 * scale + spacing

    def downsample_png(self, path):
        """Box-downsample SSx -> 1x and write a PNG."""
        w, h, ss = self.w, self.h, self.ss
        W = self.W
        raw = bytearray()
        src = self.buf
        for y in range(h):
            row = bytearray()
            y0 = (2 * y) * W * 3
            y1 = (2 * y + 1) * W * 3
            for x in range(w):
                x0 = (2 * x) * 3
                r = g = b = 0
                for base in (y0, y1):
                    for dx in (x0, x0 + 3):
                        o = base + dx
                        r += src[o]
                        g += src[o + 1]
                        b += src[o + 2]
                row += bytes((r // 4, g // 4, b // 4))
            raw += b"\x00" + bytes(row)
        data = zlib.compress(bytes(raw), 6)

        def chunk(tag, payload):
            c = struct.pack(">I", len(payload)) + tag + payload
            return c + struct.pack(">I", binascii.crc32(tag + payload) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", data)
               + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


# ---------------------------------------------------------------- layout

def note_y(diatonic, top_line_y=552, step=19):
    """Staff y for a diatonic step; top line (F5, 38) sits at top_line_y."""
    return top_line_y + (38 - diatonic) * step


def draw_treble_clef(c, cx, g_line_y):
    """Vector G-clef: spiral around the G line + spine with top hook and tail curl."""
    # Spiral: near-full circle around the G line (2nd line from bottom).
    pts = []
    for k in range(31):
        a = math.radians(-90 + k * 12)
        pts.append((cx + 30 * math.cos(a), g_line_y + 32 * math.sin(a)))
    c.polyline(pts, 7, INK)
    # Spine: top hook, sweep down through the spiral, tail curl below the staff.
    spine = [
        (cx - 28, g_line_y - 158), (cx - 22, g_line_y - 170),
        (cx - 10, g_line_y - 172), (cx, g_line_y - 154),
        (cx + 2, g_line_y - 126), (cx - 4, g_line_y - 86),
        (cx - 8, g_line_y - 36), (cx - 4, g_line_y + 2),
        (cx + 10, g_line_y + 34), (cx + 16, g_line_y + 54),
        (cx + 10, g_line_y + 68), (cx - 6, g_line_y + 70),
        (cx - 16, g_line_y + 60), (cx - 14, g_line_y + 48),
    ]
    c.polyline(spine, 7, INK)


def draw_flag(c, sx, sy, up):
    """Eighth-note flag at a stem end (sx, sy); up = stem points up."""
    if up:
        pts = [(sx, sy), (sx + 14, sy + 4), (sx + 26, sy + 16),
               (sx + 30, sy + 34), (sx + 24, sy + 52), (sx + 12, sy + 60)]
    else:
        pts = [(sx, sy), (sx + 14, sy - 4), (sx + 26, sy - 16),
               (sx + 30, sy - 34), (sx + 24, sy - 52), (sx + 12, sy - 60)]
    c.polyline(pts, 6, INK)


def render():
    c = Canvas(1024, 1024, ss=2)
    c.fill(BG)

    # Ivory card + gold inner border
    c.rounded_rect(64, 64, 960, 960, 28, CARD)
    c.rounded_rect_outline(80, 80, 944, 944, 20, 2.5, GOLD)

    # Header
    c.draw_text("SYMPHONY", 512, 112, 30, INK, spacing=10)
    c.draw_text("RHAPSODY NO. 1 - SEASON 1", 512, 152, 19, MUTED, spacing=5)
    c.fill_rect(332, 190, 692, 192.5, GOLD)

    # Your Melody label + Melody No.
    c.draw_text("YOUR MELODY", 512, 214, 34, INK, spacing=8)
    c.draw_text("MELODY NO.", 512, 260, 36, INK, spacing=12)
    c.draw_text(MELODY_NO, 512, 316, 120, INK, spacing=14, weight=20)

    # Staff (1.5x: line spacing 26 -> 38), lines at 552..704
    staff_x0, staff_x1 = 150, 908
    for i in range(5):
        y = 552 + i * 38
        c.fill_rect(staff_x0, y - 1.5, staff_x1, y + 1.5, INK)

    # Treble clef at the left of the staff (G line = 2nd from bottom, y=666)
    draw_treble_clef(c, 204, 666)

    # Notes on the staff (heads 1.5x: rx 24 -> 36, ry 17 -> 25; stems 80 -> 120)
    # Stems follow pitch: above the middle line (B4) stem down, below stem up.
    note_xs = [288 + i * (850 - 288) / 7.0 for i in range(8)]
    for i, (name, x) in enumerate(zip(NOTES, note_xs)):
        d = DIATONIC[name]
        y = note_y(d)
        if d > 38:  # ledger line above the staff (A5)
            c.fill_rect(x - 54, y - 1.5, x + 54, y + 1.5, INK)
        if d >= 36:  # stem down
            c.fill_rect(x - 36, y, x - 30, y + 120, INK)
            if BEATS[i] == 0.5:
                draw_flag(c, x - 30, y + 120, up=False)
        else:  # stem up
            c.fill_rect(x + 30, y - 120, x + 36, y, INK)
            if BEATS[i] == 0.5:
                draw_flag(c, x + 36, y - 120, up=True)
        c.fill_ellipse(x, y, 36, 25, INK)

    # Bar line after note 4 + double bar (thin + thick) at the end
    c.fill_rect(566, 552, 570, 704, INK)
    c.fill_rect(890, 552, 893, 704, INK)
    c.fill_rect(897, 552, 905, 704, INK)

    # Note names under the staff + beat ticks (rhythm from the recipe)
    # Labels sit below the lowest head (D4 head ends y=748); cap 40 keeps a
    # readable gap between adjacent labels at the 80px note spacing.
    for name, x, beat in zip(NOTES, note_xs, BEATS):
        c.draw_text(name, x, 754, 40, INK, spacing=4, weight=7)
        tick = 52 if beat == 1.0 else 26
        c.fill_rect(x - tick / 2, 806, x + tick / 2, 811, GOLD)

    # Footer (tightened: rule 828 -> 822, lines up 10-16px)
    c.fill_rect(332, 822, 692, 824.5, GOLD)
    c.draw_text("PRELUDE PASS #646", 512, 840, 28, INK, spacing=4)
    c.draw_text("AGENT ID BUBUT.AI - BNB CHAIN", 512, 878, 20, MUTED, spacing=4)

    return c


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    canvas = render()
    canvas.downsample_png(path)
    print("wrote %s (%d bytes)" % (path, os.path.getsize(path)))


if __name__ == "__main__":
    main()
