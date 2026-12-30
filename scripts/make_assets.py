#!/usr/bin/env python3
"""Generate assets/icon.png (256x256 RGBA) from simple shapes. Stdlib only.

The artwork is the same original design as assets/logo-dark.svg (a broom over a
drive with steam vents, plus sparkles) rasterised with 3x3 supersampling.
Output is deterministic. Usage: python3 scripts/make_assets.py [--out PATH]
"""

import argparse
import math
import os
import struct
import sys
import zlib

SIZE = 256
SS = 3  # supersampling per axis

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "assets", "icon.png")

# same palette as gui.py
BG = (0x0b, 0x12, 0x20)
SURFACE_HI = (0x17, 0x23, 0x3d)
BORDER = (0x1f, 0x2d, 0x4a)
BLUE = (0x1a, 0x9f, 0xff)
TEAL = (0x19, 0xf0, 0xc3)
AMBER = (0xff, 0xb5, 0x47)
SLOT = (0x2b, 0x40, 0x68)


def rrect(x0, y0, x1, y1, r):
    """Hit-test for a rounded rectangle."""
    def hit(x, y):
        if x < x0 or x > x1 or y < y0 or y > y1:
            return False
        cx = min(max(x, x0 + r), x1 - r)
        cy = min(max(y, y0 + r), y1 - r)
        return (x - cx) ** 2 + (y - cy) ** 2 <= r * r
    return hit


def circle(cx, cy, r):
    return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def polygon(pts):
    def hit(x, y):
        inside = False
        j = len(pts) - 1
        for i in range(len(pts)):
            xi, yi = pts[i]
            xj, yj = pts[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
        return inside
    return hit


def capsule(x0, y0, x1, y1, w):
    """Thick line with round caps."""
    dx, dy = x1 - x0, y1 - y0
    ln = float(dx * dx + dy * dy) or 1.0
    r = w / 2.0

    def hit(x, y):
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / ln))
        return (x - x0 - t * dx) ** 2 + (y - y0 - t * dy) ** 2 <= r * r
    return hit


def either(*tests):
    return lambda x, y: any(t(x, y) for t in tests)


def not_inside(outer, inner):
    return lambda x, y: outer(x, y) and not inner(x, y)


def sparkle(cx, cy, k):
    s = 0.3
    return polygon([(cx, cy - k), (cx + k * s, cy - k * s), (cx + k, cy), (cx + k * s, cy + k * s),
                    (cx, cy + k), (cx - k * s, cy + k * s), (cx - k, cy), (cx - k * s, cy - k * s)])


def xform(tests_fn, tx, ty, deg):
    """Hit-test in a frame translated to (tx, ty) and rotated clockwise by ``deg``."""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)

    def hit(x, y):
        dx, dy = x - tx, y - ty
        return tests_fn(dx * ca + dy * sa, -dx * sa + dy * ca)
    return hit


def build_layers():
    """Painter's-order list of (hit_test, (r, g, b, alpha))."""
    L = []
    tile = rrect(8, 8, 248, 248, 56)
    L.append((tile, BG + (255,)))
    L.append((not_inside(tile, rrect(12, 12, 244, 244, 52)), BORDER + (255,)))
    # steam wisps
    for pts in ([(76, 112), (70, 98), (80, 86), (76, 74), (80, 56)],
                [(118, 112), (112, 98), (122, 86), (118, 74)]):
        for a, b in zip(pts, pts[1:]):
            L.append((capsule(a[0], a[1], b[0], b[1], 7), BLUE + (190,)))
    # drive body
    drive = rrect(36, 118, 220, 204, 22)
    L.append((drive, BLUE + (255,)))
    L.append((rrect(39, 121, 217, 201, 19), SURFACE_HI + (255,)))
    L.append((capsule(60, 182, 112, 182, 7), SLOT + (255,)))
    L.append((capsule(60, 164, 96, 164, 7), SLOT + (255,)))
    L.append((circle(198, 186, 7), TEAL + (255,)))
    # broom, drawn upright in its own frame then rotated 34 degrees
    handle = rrect(-5, -84, 5, 0, 5)
    ferrule = rrect(-17, -4, 17, 14, 6)
    bristles = polygon([(-17, 14), (17, 14), (30, 62), (-30, 62)])
    lines = either(capsule(-8, 20, -13, 56, 3), capsule(0, 20, 0, 56, 3), capsule(8, 20, 13, 56, 3))
    L.append((xform(either(handle, ferrule), 150, 104, 34), TEAL + (255,)))
    L.append((xform(bristles, 150, 104, 34), AMBER + (255,)))
    L.append((xform(lines, 150, 104, 34), BG + (150,)))
    # sparkles
    L.append((sparkle(196, 69, 25), TEAL + (255,)))
    L.append((sparkle(104, 51, 15), AMBER + (255,)))
    L.append((sparkle(226, 114, 10), AMBER + (255,)))
    return L


def render(size=SIZE, ss=SS):
    layers = build_layers()
    scale = size / float(SIZE)
    rows = []
    n = ss * ss
    for py in range(size):
        row = bytearray()
        for px in range(size):
            acc = [0.0, 0.0, 0.0, 0.0]
            for sy in range(ss):
                for sx in range(ss):
                    x = (px + (sx + 0.5) / ss) / scale
                    y = (py + (sy + 0.5) / ss) / scale
                    r = g = b = a = 0.0  # premultiplied accumulation
                    for test, (cr, cg, cb, ca) in layers:
                        if test(x, y):
                            al = ca / 255.0
                            r = cr * al + r * (1 - al)
                            g = cg * al + g * (1 - al)
                            b = cb * al + b * (1 - al)
                            a = al + a * (1 - al)
                    acc[0] += r
                    acc[1] += g
                    acc[2] += b
                    acc[3] += a
            alpha = acc[3] / n
            if alpha <= 0:
                row += b"\x00\x00\x00\x00"
            else:
                inv = 1.0 / (acc[3])  # un-premultiply the summed colour
                row += bytes((int(round(acc[0] * inv)), int(round(acc[1] * inv)),
                              int(round(acc[2] * inv)), int(round(alpha * 255))))
        rows.append(bytes(row))
    return rows


def png_bytes(rows, width, height):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xffffffff)
    raw = b"".join(b"\x00" + r for r in rows)  # filter type 0 per scanline
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def make_icon(path=DEFAULT_OUT):
    data = png_bytes(render(), SIZE, SIZE)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_OUT, help="output PNG path (default: assets/icon.png)")
    args = ap.parse_args(argv)
    data = make_icon(args.out)
    print("wrote %s (%d bytes, %dx%d RGBA)" % (args.out, len(data), SIZE, SIZE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
