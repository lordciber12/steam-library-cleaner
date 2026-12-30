#!/usr/bin/env python3
"""Generate ILLUSTRATIVE SVG mockups of the GUI into docs/images/ (stdlib only).

These are drawings made from invented example data, NOT real screenshots. They
reuse the palette, icon shapes, labels and layout proportions of
``steam_library_cleaner/gui.py`` and the English/Spanish catalogue in ``i18n.py``.
Output is deterministic (no timestamps, no randomness, no external fonts/images).

Usage: python3 scripts/make_mockups.py [--out DIR]
"""

import argparse
import os
import sys
import textwrap
from xml.sax.saxutils import escape, quoteattr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from steam_library_cleaner import i18n  # noqa: E402
from steam_library_cleaner.report import human_size  # noqa: E402

DEFAULT_OUT = os.path.join(ROOT, "docs", "images")

# ---- palette: identical to gui.py ------------------------------------------
BG = "#0b1220"
SURFACE = "#111a2e"
SURFACE_HI = "#17233d"
BORDER = "#1f2d4a"
TEXT = "#e6edf7"
MUTED = "#8a9bb8"
BLUE = "#1a9fff"
TEAL = "#19f0c3"
RED = "#ff4d6a"
AMBER = "#ffb547"
TRACK = "#0d1527"
CONF_COLOR = {"high": TEAL, "medium": BLUE, "low": RED}
KIND_COLOR = {
    "orphan_compatdata": "#8b7bff",
    "orphan_shadercache": "#ffb547",
    "leftover_common": BLUE,
    "orphan_workshop": "#ff7ad9",
    "stale_download": TEAL,
}
FONT = "'Segoe UI', Cantarell, 'DejaVu Sans', Helvetica, Arial, sans-serif"
GB = 1024 ** 3

W, H = 980, 740     # same size as the real window (App.geometry)
TITLEBAR = 32
LANGS = ("en", "es")

LOCAL = {
    "en": {"mock": "ILLUSTRATIVE MOCKUP \u00b7 NOT A REAL SCREENSHOT", "yes": "Yes", "no": "No",
           "alt_main": "Illustrative mockup of the main screen with scan results",
           "alt_dialog": "Illustrative mockup of the quarantine confirmation dialog",
           "alt_restore": "Illustrative mockup of the Restore tab"},
    "es": {"mock": "MOCKUP ILUSTRATIVO \u00b7 NO ES UNA CAPTURA REAL", "yes": "S\u00ed", "no": "No",
           "alt_main": "Mockup ilustrativo de la pantalla principal con resultados del escaneo",
           "alt_dialog": "Mockup ilustrativo del di\u00e1logo de confirmaci\u00f3n de cuarentena",
           "alt_restore": "Mockup ilustrativo de la pesta\u00f1a Restaurar"},
}

# Invented example data (fictional ids and names; nothing here is real).
# (kind, name or None, appid or None, library label, size in GB, confidence, selected)
FINDINGS = [
    ("orphan_compatdata", None, 1000010, None, 18.42, "high", True),
    ("orphan_shadercache", None, 1000020, None, 11.07, "high", True),
    ("leftover_common", "Space Garden Demo", None, "SteamLibrary", 9.35, "medium", True),
    ("orphan_workshop", None, 1000040, None, 6.80, "low", False),
    ("stale_download", None, 1000050, None, 2.16, "medium", True),
]
BATCHES = [("20260114-183022", 4, 41.00), ("20251230-094511", 7, 12.64), ("20251102-215903", 2, 3.18)]
BATCH_PATH = "/home/player/.local/share/Steam/steamapps/.slc-quarantine/"


# ---- helpers ----------------------------------------------------------------
def n(v):
    """Deterministic compact number formatting."""
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def blend(c1, c2, f):
    f = max(0.0, min(1.0, f))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * f)) for x, y in zip(a, b))


def rect(x, y, w, h, r=0, fill="none", stroke=None, sw=1, extra=""):
    s = '<rect x="%s" y="%s" width="%s" height="%s"' % (n(x), n(y), n(w), n(h))
    if r:
        s += ' rx="%s"' % n(r)
    s += ' fill="%s"' % fill
    if stroke:
        s += ' stroke="%s" stroke-width="%s"' % (stroke, n(sw))
    return s + (" " + extra if extra else "") + "/>"


def text(x, y, s, size=13, fill=TEXT, weight=None, anchor=None, extra=""):
    a = ' font-size="%s" fill="%s" dominant-baseline="central"' % (n(size), fill)
    if weight:
        a += ' font-weight="%s"' % weight
    if anchor:
        a += ' text-anchor="%s"' % anchor
    return '<text x="%s" y="%s"%s%s>%s</text>' % (n(x), n(y), a, (" " + extra if extra else ""), escape(s))


def poly(points, fill="none", stroke=None, sw=2):
    pts = " ".join("%s,%s" % (n(x), n(y)) for x, y in points)
    s = '<polygon points="%s" fill="%s"' % (pts, fill)
    if stroke:
        s += ' stroke="%s" stroke-width="%s" stroke-linejoin="round"' % (stroke, n(sw))
    return s + "/>"


def line(x0, y0, x1, y1, stroke, sw=2):
    return '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
        n(x0), n(y0), n(x1), n(y1), stroke, n(sw))


def circle(cx, cy, r, fill="none", stroke=None, sw=1):
    s = '<circle cx="%s" cy="%s" r="%s" fill="%s"' % (n(cx), n(cy), n(r), fill)
    if stroke:
        s += ' stroke="%s" stroke-width="%s"' % (stroke, n(sw))
    return s + "/>"


def tr(lang, key, **kw):
    i18n.set_language(lang)
    return i18n.t(key, **kw)


# ---- drawing blocks (mirror gui.py) ----------------------------------------
def icon(kind, cx, cy, size):
    """Same shapes as gui.draw_icon."""
    col = KIND_COLOR[kind]
    r = size / 2.0
    s = size * 0.26
    o = [circle(cx, cy, r, blend(BG, col, 0.22), blend(BG, col, 0.6))]
    if kind == "orphan_compatdata":      # cube
        o.append(poly([(cx, cy - s), (cx + s, cy - s / 2), (cx + s, cy + s / 2), (cx, cy + s),
                       (cx - s, cy + s / 2), (cx - s, cy - s / 2)], "none", col))
        o.append('<polyline points="%s,%s %s,%s %s,%s" fill="none" stroke="%s" stroke-width="2" '
                 'stroke-linejoin="round"/>' % (n(cx - s), n(cy - s / 2), n(cx), n(cy),
                                                 n(cx + s), n(cy - s / 2), col))
        o.append(line(cx, cy, cx, cy + s, col))
    elif kind == "orphan_shadercache":   # sparkle
        k, q = s * 1.1, 0.3
        o.append(poly([(cx, cy - k), (cx + k * q, cy - k * q), (cx + k, cy), (cx + k * q, cy + k * q),
                       (cx, cy + k), (cx - k * q, cy + k * q), (cx - k, cy), (cx - k * q, cy - k * q)], col))
    elif kind == "leftover_common":      # folder
        o.append(poly([(cx - s, cy - s * 0.6), (cx - s * 0.2, cy - s * 0.6), (cx, cy - s * 0.3),
                       (cx + s, cy - s * 0.3), (cx + s, cy + s * 0.8), (cx - s, cy + s * 0.8)], "none", col))
    elif kind == "orphan_workshop":      # gear-like ring
        o.append(circle(cx, cy, s * 0.5, "none", col, 2))
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            o.append(line(cx + dx * s * 0.5, cy + dy * s * 0.5, cx + dx * s * 1.05, cy + dy * s * 1.05, col, 3))
    else:                                # stale download: arrow with a base
        o.append(line(cx, cy - s, cx, cy + s * 0.4, col, 3))
        o.append(poly([(cx - s * 0.7, cy), (cx + s * 0.7, cy), (cx, cy + s * 0.8)], col))
        o.append(line(cx - s, cy + s, cx + s, cy + s, col, 2))
    return "\n".join(o)


def button(x, y, w, h, label, variant="ghost", size=13, active=False, disabled=False):
    if variant == "primary":
        fg, fill, outline = "#04201a", TEAL, TEAL
    elif variant == "tab":
        fg, fill, outline = (TEXT if active else MUTED), BG, BG
    else:
        fg, fill, outline = TEXT, SURFACE, BORDER
    if disabled:
        fill, outline, fg = blend(BG, SURFACE, 0.6), BORDER, "#4b5a78"
    o = [rect(x + 1, y + 1, w - 2, h - 2, 10, fill, outline),
         text(x + w / 2.0, y + h / 2.0, label, size, fg, "700", "middle")]
    if variant == "tab" and active:
        o.append(rect(x + w * 0.2, y + h - 3, w * 0.6, 2, 0, TEAL))
    return "\n".join(o)


def logo_tile(x, y):
    o = [rect(x + 2, y + 2, 40, 40, 12, SURFACE_HI, BLUE, 1)]
    o.append('<path d="M%s %s A12 12 0 1 1 %s %s" fill="none" stroke="%s" stroke-width="4"/>' % (
        n(x + 29.2), n(y + 13.3), n(x + 12.8), n(y + 13.3), TEAL))
    o.append(poly([(x + 26, y + 12), (x + 34, y + 12), (x + 34, y + 20)], TEAL))
    return "\n".join(o)


def header(lang, active):
    t = lambda k, **kw: tr(lang, k, **kw)
    o = [logo_tile(22, 16),
         text(78, 31, t("gui_title"), 24, TEXT, "700"),
         text(78, 53, t("gui_subtitle"), 12, MUTED)]
    o.append(button(958 - 54, 18, 54, 34, t("gui_lang_button")))
    o.append(button(958 - 54 - 4 - 4 - 120 + 0, 16, 120, 38, t("gui_tab_restore"), "tab",
                    active=(active == "restore")))
    o.append(button(958 - 54 - 8 - 120 - 8 - 120 + 0, 16, 120, 38, t("gui_tab_clean"), "tab",
                    active=(active == "clean")))
    return "\n".join(o)


def row_badges(lang, kind_conf, right, y, h):
    col = CONF_COLOR[kind_conf]
    label = tr(lang, "conf_" + kind_conf).upper()
    tw = len(label) * 7.4 + 16
    return "\n".join([
        rect(right - tw, y + 38, tw, 18, 8, blend(BG, col, 0.2), blend(BG, col, 0.7)),
        text(right - tw / 2.0, y + 47.5, label, 11, col, "700", "middle")])


def main_screen(lang, active="clean"):
    t = lambda k, **kw: tr(lang, k, **kw)
    items = [(k, nm, aid, lib, int(gb * GB), conf, sel) for k, nm, aid, lib, gb, conf, sel in FINDINGS]
    total = sum(i[4] for i in items)
    sel_items = [i for i in items if i[6]]
    sel_bytes = sum(i[4] for i in sel_items)
    biggest = max(i[4] for i in items)
    o = [header(lang, active)]
    # hero card
    hx, hy, hw, hh = 22, 76, 936, 150
    o.append(rect(hx + 2, hy + 2, hw - 4, hh - 4, 18, SURFACE, BORDER))
    o.append(rect(hx + 2, hy + 2, 6, hh - 4, 3, TEAL))
    o.append(text(hx + 32, hy + 30, t("gui_reclaimable"), 12, TEAL, "700"))
    num, unit = human_size(total).split()
    o.append('<text x="%s" y="%s" fill="%s" dominant-baseline="central"><tspan font-size="58" '
             'font-weight="700">%s</tspan><tspan font-size="20" font-weight="700" fill="%s" dx="10" dy="10">%s'
             '</tspan></text>' % (hx + 32, hy + 84, TEXT, num, TEAL, unit))
    o.append(text(hx + hw - 28, hy + 40, t("gui_selected", n=len(sel_items), size=human_size(sel_bytes)),
                  15, TEXT, "700", "end"))
    o.append(text(hx + hw - 28, hy + 66, t("gui_found", n=len(items), libs=2), 13, MUTED, None, "end"))
    o.append(rect(hx + 32, hy + hh - 20, hw - 60, 4, 0, TRACK))
    o.append(rect(hx + 32, hy + hh - 20, hw - 60, 4, 0, BLUE))
    # toolbar
    ty = 236
    o.append(button(22, ty, 120, 30, t("gui_select_default"), size=12))
    o.append(button(148, ty, 70, 30, t("gui_select_all"), size=12))
    o.append(button(224, ty, 80, 30, t("gui_select_none"), size=12))
    o.append(text(318, ty + 15, t("gui_sort"), 12, MUTED))
    for i, key in enumerate(("size", "name", "kind")):
        o.append(button(362 + i * 84, ty, 80, 30, t("gui_sort_" + key), "tab", 12, active=(key == "size")))
    force = t("gui_force")
    o.append(rect(958 - len(force) * 6.4 - 22, ty + 8, 14, 14, 3, TRACK, BORDER))
    o.append(text(958, ty + 15, force, 12, MUTED, None, "end"))
    # rows
    ox, oy, lw, rh = 22, 276, 936, 70
    for i, (kind, name, appid, lib, size, conf, sel) in enumerate(items):
        y = oy + i * rh + 4
        h = rh - 8
        col = CONF_COLOR[conf]
        o.append(rect(ox + 8, y, lw - 16, h, 12, SURFACE,
                      blend(BORDER, TEAL, 0.7) if sel else BORDER))
        cx0, cy0 = ox + 26, y + h / 2.0 - 10
        if sel:
            o.append(rect(cx0, cy0, 20, 20, 6, TEAL, TEAL))
            o.append('<polyline points="%s,%s %s,%s %s,%s" fill="none" stroke="#04201a" stroke-width="3" '
                     'stroke-linecap="round" stroke-linejoin="round"/>' % (
                         n(cx0 + 5), n(cy0 + 10), n(cx0 + 9), n(cy0 + 14), n(cx0 + 15), n(cy0 + 6)))
        else:
            o.append(rect(cx0, cy0, 20, 20, 6, TRACK, BORDER))
        o.append(icon(kind, ox + 70, y + h / 2.0, 38))
        shown = name if name else "AppID %d" % appid
        sub = u"%s \u00b7 AppID %d" % (t("kind_" + kind), appid) if appid is not None else (
            u"%s \u00b7 %s" % (t("kind_" + kind), lib))
        bx0, bx1, right = ox + 100, ox + lw - 230, ox + lw - 28
        o.append(text(bx0, y + 14, shown, 15, TEXT, "700"))
        o.append(text(bx0, y + 33, sub, 12, MUTED))
        o.append(rect(bx0, y + 45, bx1 - bx0, 8, 0, TRACK))
        o.append(rect(bx0, y + 45, (bx1 - bx0) * size / float(biggest), 8, 0, col))
        o.append(text(right, y + 20, human_size(size), 19, TEXT, "700", "end"))
        o.append(row_badges(lang, conf, right, y, h))
    # footer
    o.append(button(958 - 280, 640, 280, 44, t("gui_quarantine"), "primary"))
    o.append(button(958 - 280 - 10 - 150, 640, 150, 44, t("gui_scan")))
    o.append(text(24, 712, t("gui_status_ready"), 12, MUTED))
    return "\n".join(o)


def restore_screen(lang):
    t = lambda k, **kw: tr(lang, k, **kw)
    o = [header(lang, "restore")]
    o.append(button(22, 82, 130, 38, t("gui_refresh")))
    o.append(button(958 - 200, 82, 200, 38, t("gui_restore_batch"), "primary"))
    o.append(rect(22, 130, 936, 520, 0, BORDER))
    o.append(rect(23, 131, 934, 518, 0, SURFACE))
    for i, (bid, items, gb) in enumerate(BATCHES):
        y = 131 + i * 30
        if i == 0:
            o.append(rect(23, y, 934, 30, 0, BLUE))
        o.append(text(32, y + 15, t("gui_batch_row", batch=bid, n=items, size=human_size(int(gb * GB))),
                      15, "#ffffff" if i == 0 else TEXT, "700"))
    o.append(text(22, 672, BATCH_PATH + BATCHES[0][0], 12, MUTED))
    o.append(text(24, 712, t("gui_status_ready"), 12, MUTED))
    return "\n".join(o)


def dim_dialog(lang):
    t = lambda k, **kw: tr(lang, k, **kw)
    items = [f for f in FINDINGS if f[6]]
    size = human_size(int(sum(f[4] for f in items) * GB))
    o = [rect(0, 0, W, H, 0, "#000000", None, 1, 'opacity="0.6"')]
    dw, dh = 500, 232
    dx, dy = (W - dw) // 2, 220
    o.append(rect(dx + 6, dy + 8, dw, dh, 14, "#000000", None, 1, 'opacity="0.35"'))
    o.append(rect(dx, dy, dw, dh, 14, SURFACE_HI, BLUE, 2))
    o.append(text(dx + 28, dy + 34, t("gui_confirm_title"), 19, TEXT, "700"))
    o.append(line(dx + 28, dy + 58, dx + dw - 28, dy + 58, BORDER, 1))
    body = t("gui_confirm_body", n=len(items), size=size).split("\n\n")
    ly = dy + 84
    o.append(text(dx + 28, ly, body[0], 14, TEXT))
    for chunk in textwrap.wrap(body[1], 58):
        ly += 22
        o.append(text(dx + 28, ly + 14, chunk, 13, MUTED))
    o.append(button(dx + dw - 28 - 100 - 10 - 100, dy + dh - 62, 100, 38, LOCAL[lang]["no"]))
    o.append(button(dx + dw - 28 - 100, dy + dh - 62, 100, 38, LOCAL[lang]["yes"], "primary"))
    return "\n".join(o)


def window(lang, body, alt, dialog=""):
    mock = LOCAL[lang]["mock"]
    pill_w = len(mock) * 7.4 + 24
    return u"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %(w)d %(th)d" width="%(w)d" height="%(th)d" role="img" aria-labelledby="t" font-family=%(font)s>
<title id="t">%(alt)s</title>
<rect width="%(w)d" height="%(th)d" rx="12" fill="%(bg)s"/>
<rect x="0.5" y="0.5" width="%(w1)d" height="%(th1)d" rx="12" fill="none" stroke="%(border)s"/>
<rect width="%(w)d" height="%(tb)d" rx="12" fill="%(surface)s"/>
<rect y="20" width="%(w)d" height="12" fill="%(surface)s"/>
<circle cx="20" cy="16" r="6" fill="%(red)s"/><circle cx="40" cy="16" r="6" fill="%(amber)s"/><circle cx="60" cy="16" r="6" fill="%(teal)s"/>
<text x="%(cx)d" y="16" font-size="13" fill="%(muted)s" text-anchor="middle" dominant-baseline="central">%(title)s</text>
<g transform="translate(0 %(tb)d)">
%(body)s
%(dialog)s
</g>
<g>
<rect x="%(px)s" y="%(py)d" width="%(pw)s" height="22" rx="11" fill="#3d2d12" stroke="%(amber)s"/>
<text x="%(pcx)s" y="%(pty)d" font-size="11" font-weight="700" fill="%(amber)s" text-anchor="middle" dominant-baseline="central">%(mock)s</text>
</g>
</svg>
""" % {"w": W, "th": H + TITLEBAR, "w1": W - 1, "th1": H + TITLEBAR - 1, "tb": TITLEBAR,
       "font": quoteattr(FONT), "alt": escape(alt), "bg": BG, "border": BORDER, "surface": SURFACE,
       "red": RED, "amber": AMBER, "teal": TEAL, "muted": MUTED, "cx": W // 2,
       "title": escape(tr(lang, "gui_title")), "body": body, "dialog": dialog,
       "px": n(W - 24 - pill_w), "py": H + TITLEBAR - 34, "pw": n(pill_w),
       "pcx": n(W - 24 - pill_w / 2.0), "pty": H + TITLEBAR - 23, "mock": escape(mock)}


def build_all():
    """Return {filename: svg text} for every mockup (pure function, deterministic)."""
    saved = i18n.get_language()
    out = {}
    try:
        for lang in LANGS:
            loc = LOCAL[lang]
            out["mockup-main-%s.svg" % lang] = window(lang, main_screen(lang), loc["alt_main"])
            out["mockup-quarantine-%s.svg" % lang] = window(
                lang, main_screen(lang), loc["alt_dialog"], dim_dialog(lang))
            out["mockup-restore-%s.svg" % lang] = window(lang, restore_screen(lang), loc["alt_restore"])
    finally:
        i18n.set_language(saved)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_OUT, help="output directory (default: docs/images)")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    for name, svg in sorted(build_all().items()):
        path = os.path.join(args.out, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(svg)
        print("wrote %s (%d bytes)" % (path, len(svg.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
