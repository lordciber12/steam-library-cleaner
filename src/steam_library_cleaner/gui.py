"""Graphical interface (tkinter + ttk only, no image files, no network).

Run with ``steam-library-cleaner --gui``, ``slc-gui`` or
``python -m steam_library_cleaner.gui``. All logic lives in ``gui_model``;
this module only draws and forwards clicks. Same safety rules as the CLI:
quarantine only (reversible), nothing is ever deleted, refuses while Steam is
running unless "Force" is ticked.
"""

import argparse
import os
import queue
import sys
import time

from . import __version__, i18n, report
from .gui_model import (GuiModel, SteamRunningError, count_up_value,
                        display_name, ease_out_cubic, size_parts)

try:  # guarded: tkinter is optional (missing on some Linux installs)
    import tkinter as tk
    from tkinter import ttk, messagebox
    from tkinter import font as tkfont
except ImportError:  # simulated in tests
    tk = ttk = messagebox = tkfont = None

# ------------------------------------------------------------------ theme
BG = "#0b1220"          # near-black navy
SURFACE = "#111a2e"
SURFACE_HI = "#17233d"
BORDER = "#1f2d4a"
TEXT = "#e6edf7"
MUTED = "#8a9bb8"
BLUE = "#1a9fff"        # Steam-like blue
TEAL = "#19f0c3"        # neon teal accent
RED = "#ff4d6a"         # risky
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
FONT_FAMILIES = ("Segoe UI", "Cantarell", "DejaVu Sans", "Helvetica", "Arial")
FRAME_MS = 16
ICON_NAME = "icon.png"


def find_icon(search_dirs=None):
    """Path of ``assets/icon.png`` if it exists (source checkout), else None."""
    here = os.path.dirname(os.path.abspath(__file__))
    dirs = search_dirs if search_dirs is not None else (
        os.path.join(here, "..", "..", "assets"), os.path.join(here, "assets"))
    for d in dirs:
        path = os.path.normpath(os.path.join(d, ICON_NAME))
        if os.path.isfile(path):
            return path
    return None


def apply_window_icon(root, search_dirs=None):
    """Use the project icon for the window when available; never fail without it."""
    path = find_icon(search_dirs)
    if not path:
        return False
    try:
        img = tk.PhotoImage(master=root, file=path)
        root.iconphoto(True, img)
        root._slc_icon = img  # keep a reference so it is not garbage collected
        return True
    except Exception:  # missing/unsupported image or window manager: keep the default
        return False


def animations_disabled(flag=False, environ=None):
    env = (environ if environ is not None else os.environ).get("SLC_NO_ANIMATIONS", "")
    return bool(flag) or env.strip().lower() in ("1", "true", "yes", "on")


def blend(c1, c2, f):
    """Linear mix of two '#rrggbb' colours (f=0 -> c1, f=1 -> c2)."""
    f = max(0.0, min(1.0, f))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * f)) for x, y in zip(a, b))


def rounded_points(x0, y0, x1, y1, r):
    r = max(0, min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
    return [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
            x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]


def round_rect(canvas, x0, y0, x1, y1, r=10, **kw):
    return canvas.create_polygon(rounded_points(x0, y0, x1, y1, r), smooth=True, **kw)


def pick_font_family(root):
    try:
        have = set(tkfont.families(root))
    except Exception:
        have = set()
    for fam in FONT_FAMILIES:
        if fam in have:
            return fam
    return "TkDefaultFont"


# --------------------------------------------------------------- animator
class Animator(object):
    """after()-based animations, cancellable, optionally disabled."""

    def __init__(self, root, enabled=True):
        self.root = root
        self.enabled = enabled
        self._jobs = {}
        self._next = 1

    def run(self, duration_ms, step, done=None):
        """Call ``step(p)`` with p in [0, 1] (linear) for ``duration_ms``."""
        if not self.enabled or duration_ms <= 0:
            step(1.0)
            if done:
                done()
            return 0
        handle = self._next
        self._next += 1
        start = time.monotonic()

        def tick():
            if handle not in self._jobs:
                return
            p = min(1.0, (time.monotonic() - start) * 1000.0 / duration_ms)
            try:
                step(p)
            except tk.TclError:
                self._jobs.pop(handle, None)
                return
            if p >= 1.0:
                self._jobs.pop(handle, None)
                if done:
                    done()
            else:
                self._jobs[handle] = self.root.after(FRAME_MS, tick)

        self._jobs[handle] = self.root.after(0, tick)
        return handle

    def loop(self, step):
        """Call ``step(seconds)`` every frame until cancelled."""
        if not self.enabled:
            return 0
        handle = self._next
        self._next += 1
        start = time.monotonic()

        def tick():
            if handle not in self._jobs:
                return
            try:
                step(time.monotonic() - start)
            except tk.TclError:
                self._jobs.pop(handle, None)
                return
            self._jobs[handle] = self.root.after(FRAME_MS, tick)

        self._jobs[handle] = self.root.after(0, tick)
        return handle

    def cancel(self, handle):
        job = self._jobs.pop(handle, None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass

    def cancel_all(self):
        for handle in list(self._jobs):
            self.cancel(handle)

    @property
    def active(self):
        return len(self._jobs)


# ------------------------------------------------------------ icon drawing
def draw_icon(c, kind, cx, cy, size, tag):
    """Coloured badge with a small shape per kind, using Canvas primitives only."""
    col = KIND_COLOR.get(kind, BLUE)
    r = size / 2.0
    c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=blend(BG, col, 0.22),
                  outline=blend(BG, col, 0.6), tags=tag)
    s = size * 0.26
    w = dict(fill="", outline=col, width=2, tags=tag)
    if kind == "orphan_compatdata":      # cube
        c.create_polygon(cx, cy - s, cx + s, cy - s / 2, cx + s, cy + s / 2, cx, cy + s,
                         cx - s, cy + s / 2, cx - s, cy - s / 2, **w)
        c.create_line(cx - s, cy - s / 2, cx, cy, cx + s, cy - s / 2, fill=col, width=2, tags=tag)
        c.create_line(cx, cy, cx, cy + s, fill=col, width=2, tags=tag)
    elif kind == "orphan_shadercache":   # sparkle
        k = s * 1.1
        c.create_polygon(cx, cy - k, cx + k * 0.3, cy - k * 0.3, cx + k, cy, cx + k * 0.3,
                         cy + k * 0.3, cx, cy + k, cx - k * 0.3, cy + k * 0.3, cx - k, cy,
                         cx - k * 0.3, cy - k * 0.3, fill=col, outline="", tags=tag)
    elif kind == "leftover_common":      # folder
        c.create_polygon(cx - s, cy - s * 0.6, cx - s * 0.2, cy - s * 0.6, cx, cy - s * 0.3,
                         cx + s, cy - s * 0.3, cx + s, cy + s * 0.8, cx - s, cy + s * 0.8, **w)
    elif kind == "orphan_workshop":      # gear-like ring
        c.create_oval(cx - s * 0.5, cy - s * 0.5, cx + s * 0.5, cy + s * 0.5, **w)
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            c.create_line(cx + dx * s * 0.5, cy + dy * s * 0.5, cx + dx * s * 1.05,
                          cy + dy * s * 1.05, fill=col, width=3, tags=tag)
    else:                                # stale download: arrow with a base
        c.create_line(cx, cy - s, cx, cy + s * 0.4, fill=col, width=3, tags=tag)
        c.create_polygon(cx - s * 0.7, cy, cx + s * 0.7, cy, cx, cy + s * 0.8,
                         fill=col, outline="", tags=tag)
        c.create_line(cx - s, cy + s, cx + s, cy + s, fill=col, width=2, tags=tag)


# ------------------------------------------------------------------ widgets
class CanvasButton(tk.Canvas if tk else object):
    """Rounded custom button with animated hover."""

    def __init__(self, master, anim, font, text, command, variant="ghost",
                 width=150, height=38, **kw):
        tk.Canvas.__init__(self, master, width=width, height=height, bg=master["bg"],
                           highlightthickness=0, bd=0, cursor="hand2", **kw)
        self.anim, self.font, self.command, self.variant = anim, font, command, variant
        self.text, self.enabled, self.active = text, True, False
        self._hover, self._press, self._job = 0.0, False, 0
        self.bind("<Enter>", lambda e: self._set_hover(1.0))
        self.bind("<Leave>", lambda e: (self._set_hover(0.0), self._set_press(False)))
        self.bind("<ButtonPress-1>", lambda e: self._set_press(True))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def _set_press(self, v):
        self._press = v
        self._draw()

    def _release(self, e):
        was = self._press
        self._press = False
        self._draw()
        inside = 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()
        if was and inside and self.enabled and self.command:
            self.command()

    def _set_hover(self, target):
        self.anim.cancel(self._job)
        start = self._hover

        def step(p):
            self._hover = start + (target - start) * ease_out_cubic(p)
            self._draw()
        self._job = self.anim.run(140, step)

    def set_text(self, text):
        self.text = text
        self._draw()

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw()

    def set_active(self, active):
        self.active = bool(active)
        self._draw()

    def _draw(self):
        self.delete("all")
        w = max(self.winfo_width(), int(self["width"]))
        h = max(self.winfo_height(), int(self["height"]))
        hv = self._hover
        if self.variant == "primary":
            fg = "#04201a"
            fill = blend(TEAL, "#ffffff", 0.18 * hv)
            outline = fill
        elif self.variant == "tab":
            fg = TEXT if self.active else MUTED
            fill = blend(BG, SURFACE_HI, hv * 0.8)
            outline = fill
        else:
            fg = TEXT
            fill = blend(SURFACE, SURFACE_HI, hv)
            outline = blend(BORDER, BLUE, hv)
        if not self.enabled:
            fill, outline, fg = blend(BG, SURFACE, 0.6), BORDER, "#4b5a78"
        if self._press and self.enabled:
            fill = blend(fill, "#000000", 0.2)
        round_rect(self, 1, 1, w - 1, h - 1, 10, fill=fill, outline=outline)
        self.create_text(w / 2, h / 2, text=self.text, fill=fg, font=self.font)
        if self.variant == "tab" and self.active:
            self.create_rectangle(w * 0.2, h - 3, w * 0.8, h - 1, fill=TEAL, outline="")


class HeroCard(tk.Canvas if tk else object):
    """Big reclaimable total with animated count-up and a scanning sweep."""

    def __init__(self, master, app):
        tk.Canvas.__init__(self, master, height=150, bg=BG, highlightthickness=0, bd=0)
        self.app = app
        self.shown = 0.0       # bytes currently displayed
        self.target = 0.0
        self.scanning = False
        self.sweep = 0.0
        self._count_job = self._sweep_job = 0
        self.bind("<Configure>", lambda e: self.redraw())

    def set_target(self, nbytes):
        self.target = float(nbytes)
        self.app.anim.cancel(self._count_job)
        start = self.shown

        def step(p):
            self.shown = count_up_value(start, self.target, p, 1.0)
            self.redraw()
        self._count_job = self.app.anim.run(900, step)

    def set_scanning(self, on):
        self.scanning = on
        self.app.anim.cancel(self._sweep_job)
        if on:
            def step(sec):
                self.sweep = (sec * 0.9) % 1.0
                self.redraw()
            self._sweep_job = self.app.anim.loop(step)
        self.redraw()

    def redraw(self):
        c, a, m = self, self.app, self.app.model
        c.delete("all")
        w = max(self.winfo_width(), 300)
        h = 150
        round_rect(c, 2, 2, w - 2, h - 2, 18, fill=SURFACE, outline=BORDER)
        round_rect(c, 2, 2, 8, h - 2, 3, fill=TEAL, outline="")
        c.create_text(32, 30, anchor="w", text=m.t("gui_reclaimable"), fill=TEAL,
                      font=a.fonts["small_b"])
        num, unit = size_parts(self.shown)
        nid = c.create_text(32, 84, anchor="w", text=num, fill=TEXT, font=a.fonts["hero"])
        box = c.bbox(nid)
        x1 = box[2] if box else 200
        c.create_text(x1 + 10, 96, anchor="w", text=unit, fill=TEAL, font=a.fonts["h2"])
        sel = m.t("gui_selected", n=len(m.selection), size=report.human_size(m.selected_bytes))
        found = m.t("gui_found", n=len(m.findings), libs=len(m.libraries))
        c.create_text(w - 28, 40, anchor="e", text=sel, fill=TEXT, font=a.fonts["h3"])
        c.create_text(w - 28, 66, anchor="e", text=found, fill=MUTED, font=a.fonts["body"])
        if m.warnings:
            c.create_text(w - 28, 90, anchor="e", text=m.t("gui_warnings", n=len(m.warnings)),
                          fill=AMBER, font=a.fonts["body"])
        tx0, tx1, ty = 32, w - 28, h - 20
        c.create_rectangle(tx0, ty, tx1, ty + 4, fill=TRACK, outline="")
        if self.scanning:
            seg = (tx1 - tx0) * 0.25
            x = tx0 + (tx1 - tx0 + seg) * self.sweep - seg
            c.create_rectangle(max(tx0, x), ty, min(tx1, x + seg), ty + 4, fill=TEAL, outline="")
            c.create_text(tx0, ty - 12, anchor="w", text=m.t("gui_scanning"), fill=MUTED,
                          font=a.fonts["small"])
        elif m.findings and m.total_bytes:
            frac = min(1.0, self.target / float(m.total_bytes))
            c.create_rectangle(tx0, ty, tx0 + (tx1 - tx0) * frac, ty + 4, fill=BLUE, outline="")


class FindingList(tk.Frame if tk else object):
    """Scrollable Canvas with one drawn row per finding."""

    ROW_H = 70

    def __init__(self, master, app):
        tk.Frame.__init__(self, master, bg=BG)
        self.app = app
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, bd=0)
        self.scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                    style="Dark.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.bar_progress = 1.0
        self.hover = -1
        self.rows = {}  # index -> dict of canvas item ids
        self._bar_job = 0
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<Motion>", self._motion)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(-1))
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"))

    def _index_at(self, y):
        i = int(self.canvas.canvasy(y) // self.ROW_H)
        return i if 0 <= i < len(self.app.model.findings) else -1

    def _wheel(self, e):
        self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _motion(self, e):
        self._set_hover(self._index_at(e.y))

    def _set_hover(self, i):
        if i == self.hover:
            return
        old, self.hover = self.hover, i
        for idx in (old, i):
            self._paint_row_bg(idx)

    def _click(self, e):
        i = self._index_at(e.y)
        if i >= 0:
            self.app.on_toggle(self.app.model.findings[i])
            self.refresh_row(i)

    def _paint_row_bg(self, i):
        row = self.rows.get(i)
        if not row:
            return
        f = self.app.model.findings[i]
        sel = self.app.model.is_selected(f)
        fill = SURFACE_HI if i == self.hover else SURFACE
        outline = blend(BORDER, TEAL, 0.7) if sel else (BLUE if i == self.hover else BORDER)
        self.canvas.itemconfigure(row["bg"], fill=fill, outline=outline)

    def refresh_row(self, i):
        if i in self.rows:
            for item in self.rows[i]["all"]:
                self.canvas.delete(item)
            del self.rows[i]
        self._draw_row(i)

    def redraw(self):
        c, m, a = self.canvas, self.app.model, self.app
        c.delete("all")
        self.rows = {}
        self.hover = -1
        w = max(c.winfo_width(), 400)
        n = len(m.findings)
        c.configure(scrollregion=(0, 0, w, max(n * self.ROW_H + 6, c.winfo_height())))
        if not n:
            msg = m.t("gui_scanning") if m.scanning else (
                m.t("gui_nothing_found") if a.scanned_once else m.t("gui_empty"))
            c.create_text(w / 2, 80, text=msg, fill=MUTED, font=a.fonts["h3"])
            return
        for i in range(n):
            self._draw_row(i)

    def _draw_row(self, i):
        c, a, m = self.canvas, self.app, self.app.model
        f = m.findings[i]
        w = max(c.winfo_width(), 400)
        y = i * self.ROW_H + 4
        h = self.ROW_H - 8
        sel = m.is_selected(f)
        selectable = m.is_selectable(f, a.force.get())
        row = {}
        ids = [round_rect(c, 8, y, w - 8, y + h, 12, fill=SURFACE, outline=BORDER)]
        row["bg"] = ids[0]
        cx0, cy0 = 26, y + h / 2 - 10
        ids.append(round_rect(c, cx0, cy0, cx0 + 20, cy0 + 20, 6,
                              fill=TEAL if sel else TRACK,
                              outline=TEAL if sel else (BORDER if selectable else RED)))
        if sel:
            ids.append(c.create_line(cx0 + 5, cy0 + 10, cx0 + 9, cy0 + 14, cx0 + 15, cy0 + 6,
                                     fill="#04201a", width=3))
        elif not selectable:
            ids.append(c.create_line(cx0 + 6, cy0 + 6, cx0 + 14, cy0 + 14, fill=RED, width=2))
            ids.append(c.create_line(cx0 + 14, cy0 + 6, cx0 + 6, cy0 + 14, fill=RED, width=2))
        tag = "icon%d" % i
        draw_icon(c, f.kind, 70, y + h / 2, 38, tag)
        ids.append(tag)
        bx0, bx1 = 100, max(160, w - 230)
        right = w - 28
        col = CONF_COLOR.get(f.confidence, BLUE)
        kind = m.t("kind_" + f.kind)
        sub = u"%s \u00b7 AppID %d" % (kind, f.appid) if f.appid is not None else (
            u"%s \u00b7 %s" % (kind, os.path.basename(f.library.rstrip("/\\")) or f.library))
        ids.append(c.create_text(bx0, y + 14, anchor="w",
                                 text=self._fit(display_name(f), a.fonts["h3"], bx1 - bx0 + 80),
                                 fill=TEXT, font=a.fonts["h3"]))
        ids.append(c.create_text(bx0, y + 33, anchor="w",
                                 text=self._fit(sub, a.fonts["small"], bx1 - bx0 + 80),
                                 fill=MUTED, font=a.fonts["small"]))
        ids.append(c.create_rectangle(bx0, y + 45, bx1, y + 53, fill=TRACK, outline=""))
        row["bar"] = c.create_rectangle(bx0, y + 45, bx0, y + 53, fill=col, outline="")
        ids.append(row["bar"])
        row["bar_geom"] = (bx0, bx1, y + 45, y + 53, m.bar_fraction(f))
        self._set_bar(row)
        ids.append(c.create_text(right, y + 20, anchor="e", text=report.human_size(f.size_bytes),
                                 fill=TEXT, font=a.fonts["h2"]))
        bx = right
        badges = [(m.t("conf_" + f.confidence).upper(), col)]
        if f.requires_force:
            badges.append((m.t("flag_force").upper(), RED))
        if f.non_steam:
            badges.append((m.t("flag_nonsteam").upper(), RED))
        for text, bcol in badges:
            tw = a.fonts["badge"].measure(text) + 16
            ids.append(round_rect(c, bx - tw, y + 38, bx, y + 56, 8,
                                  fill=blend(BG, bcol, 0.2), outline=blend(BG, bcol, 0.7)))
            ids.append(c.create_text(bx - tw / 2, y + 47, text=text, fill=bcol,
                                     font=a.fonts["badge"]))
            bx -= tw + 6
        row["all"] = ids
        self.rows[i] = row
        self._paint_row_bg(i)

    @staticmethod
    def _fit(text, font, maxw):
        if font.measure(text) <= maxw:
            return text
        while text and font.measure(text + u"\u2026") > maxw:
            text = text[:-1]
        return text + u"\u2026"

    def _set_bar(self, row):
        x0, x1, y0, y1, frac = row["bar_geom"]
        self.canvas.coords(row["bar"], x0, y0, x0 + (x1 - x0) * frac * self.bar_progress, y1)

    def animate_bars(self):
        """Ease-out fill of every GB bar from empty."""
        self.app.anim.cancel(self._bar_job)
        self.bar_progress = 0.0 if self.app.anim.enabled else 1.0
        for row in list(self.rows.values()):
            self._set_bar(row)

        def step(p):
            self.bar_progress = ease_out_cubic(p)
            for row in list(self.rows.values()):
                self._set_bar(row)
        self._bar_job = self.app.anim.run(700, step)


# ---------------------------------------------------------------------- app
class App(object):
    def __init__(self, root, model, animations=True):
        self.root = root
        self.model = model
        self.anim = Animator(root, animations)
        self.queue = queue.Queue()
        self.scanned_once = False
        self.force = tk.BooleanVar(master=root, value=False)
        self.batch_rows = []
        self._poll_job = None
        root.title("Steam Library Cleaner")
        apply_window_icon(root)
        root.configure(bg=BG)
        root.geometry("980x740")
        root.minsize(780, 560)
        self._make_fonts()
        self._make_style()
        self._build()
        root.bind("<Destroy>", self._on_destroy, add="+")
        self.apply_language()
        self._poll()

    # dialogs (overridden in tests) ---------------------------------
    def ask_yes_no(self, title, text):
        return messagebox.askyesno(title, text, parent=self.root)

    def show_info(self, title, text):
        messagebox.showinfo(title, text, parent=self.root)

    def show_error(self, title, text):
        messagebox.showerror(title, text, parent=self.root)

    # setup ----------------------------------------------------------
    def _make_fonts(self):
        fam = pick_font_family(self.root)

        def F(size, weight="normal"):
            return tkfont.Font(root=self.root, family=fam, size=size, weight=weight)
        self.fonts = {"hero": F(44, "bold"), "h2": F(14, "bold"), "h3": F(11, "bold"),
                      "body": F(10), "small": F(9), "small_b": F(9, "bold"),
                      "badge": F(8, "bold"), "btn": F(10, "bold"), "title": F(18, "bold")}
        self.font_family = fam

    def _make_style(self):
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("Dark.Vertical.TScrollbar", background=BORDER, troughcolor=BG,
                     bordercolor=BG, arrowcolor=MUTED, lightcolor=BORDER, darkcolor=BORDER,
                     gripcount=0)
        st.map("Dark.Vertical.TScrollbar", background=[("active", BLUE)])

    def _btn(self, parent, command, **kw):
        font = kw.pop("font", self.fonts["btn"])
        return CanvasButton(parent, self.anim, font, "", command, **kw)

    def _build(self):
        r = self.root
        header = tk.Frame(r, bg=BG)
        header.pack(fill="x", padx=22, pady=(16, 8))
        logo = tk.Canvas(header, width=44, height=44, bg=BG, highlightthickness=0)
        logo.pack(side="left")
        round_rect(logo, 2, 2, 42, 42, 12, fill=SURFACE_HI, outline=BLUE)
        logo.create_arc(10, 10, 34, 34, start=40, extent=280, style="arc", outline=TEAL, width=4)
        logo.create_polygon(26, 12, 34, 12, 34, 20, fill=TEAL, outline="")
        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left", padx=12)
        self.title_lbl = tk.Label(titles, bg=BG, fg=TEXT, font=self.fonts["title"], anchor="w")
        self.title_lbl.pack(anchor="w")
        self.sub_lbl = tk.Label(titles, bg=BG, fg=MUTED, font=self.fonts["small"], anchor="w")
        self.sub_lbl.pack(anchor="w")
        self.lang_btn = self._btn(header, self.on_toggle_language, width=54, height=34)
        self.lang_btn.pack(side="right")
        self.tab_restore = self._btn(header, lambda: self.show_tab("restore"),
                                     variant="tab", width=120, height=38)
        self.tab_restore.pack(side="right", padx=4)
        self.tab_clean = self._btn(header, lambda: self.show_tab("clean"),
                                   variant="tab", width=120, height=38)
        self.tab_clean.pack(side="right", padx=4)
        self.body = tk.Frame(r, bg=BG)
        self.body.pack(fill="both", expand=True, padx=22, pady=(0, 6))
        self.page_clean = tk.Frame(self.body, bg=BG)
        self.page_restore = tk.Frame(self.body, bg=BG)
        self._build_clean(self.page_clean)
        self._build_restore(self.page_restore)
        self.status = tk.Label(r, bg=BG, fg=MUTED, font=self.fonts["small"], anchor="w")
        self.status.pack(fill="x", padx=24, pady=(0, 10))
        self.show_tab("clean")

    def _build_clean(self, page):
        self.hero = HeroCard(page, self)
        self.hero.pack(fill="x", pady=(4, 10))
        bar = tk.Frame(page, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        small = self.fonts["small_b"]
        self.btn_rec = self._btn(bar, self.on_select_default, font=small, width=120, height=30)
        self.btn_all = self._btn(bar, self.on_select_all, font=small, width=70, height=30)
        self.btn_none = self._btn(bar, self.on_select_none, font=small, width=80, height=30)
        for b in (self.btn_rec, self.btn_all, self.btn_none):
            b.pack(side="left", padx=(0, 6))
        self.sort_lbl = tk.Label(bar, bg=BG, fg=MUTED, font=self.fonts["small"])
        self.sort_lbl.pack(side="left", padx=(14, 6))
        self.sort_btns = {}
        for key in ("size", "name", "kind"):
            b = self._btn(bar, lambda k=key: self.on_sort(k), font=small, variant="tab",
                          width=80, height=30)
            b.pack(side="left", padx=2)
            self.sort_btns[key] = b
        self.force_chk = tk.Checkbutton(bar, variable=self.force, command=self.on_force,
                                        bg=BG, fg=MUTED, selectcolor=SURFACE,
                                        activebackground=BG, activeforeground=TEXT,
                                        highlightthickness=0, bd=0, font=self.fonts["small"])
        self.force_chk.pack(side="right")
        self.list = FindingList(page, self)
        self.list.pack(fill="both", expand=True)
        foot = tk.Frame(page, bg=BG)
        foot.pack(fill="x", pady=(10, 4))
        self.btn_quar = self._btn(foot, self.on_quarantine, variant="primary", width=280, height=44)
        self.btn_quar.pack(side="right")
        self.btn_scan = self._btn(foot, self.on_scan, width=150, height=44)
        self.btn_scan.pack(side="right", padx=10)

    def _build_restore(self, page):
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", pady=(8, 8))
        self.btn_refresh = self._btn(top, self.refresh_batches, width=130, height=38)
        self.btn_refresh.pack(side="left")
        self.btn_restore = self._btn(top, self.on_restore, variant="primary", width=200, height=38)
        self.btn_restore.pack(side="right")
        frame = tk.Frame(page, bg=BORDER)
        frame.pack(fill="both", expand=True)
        self.batch_list = tk.Listbox(frame, bg=SURFACE, fg=TEXT, selectbackground=BLUE,
                                     selectforeground="#ffffff", highlightthickness=0, bd=0,
                                     activestyle="none", font=self.fonts["h3"],
                                     exportselection=False)
        self.batch_list.pack(fill="both", expand=True, padx=1, pady=1)
        self.batch_detail = tk.Label(page, bg=BG, fg=MUTED, font=self.fonts["small"],
                                     anchor="w", justify="left", wraplength=860)
        self.batch_detail.pack(fill="x", pady=(8, 0))
        self.batch_list.bind("<<ListboxSelect>>", self._on_batch_select)

    # language -------------------------------------------------------
    def apply_language(self):
        t = self.model.t
        self.title_lbl.configure(text=t("gui_title"))
        self.sub_lbl.configure(text=t("gui_subtitle"))
        self.lang_btn.set_text(t("gui_lang_button"))
        self.tab_clean.set_text(t("gui_tab_clean"))
        self.tab_restore.set_text(t("gui_tab_restore"))
        self.btn_scan.set_text(t("gui_scan"))
        self.btn_quar.set_text(t("gui_quarantine"))
        self.btn_rec.set_text(t("gui_select_default"))
        self.btn_all.set_text(t("gui_select_all"))
        self.btn_none.set_text(t("gui_select_none"))
        self.sort_lbl.configure(text=t("gui_sort"))
        for key, b in self.sort_btns.items():
            b.set_text(t("gui_sort_" + key))
            b.set_active(self.model.sort_key == key)
        self.force_chk.configure(text=t("gui_force"))
        self.btn_refresh.set_text(t("gui_refresh"))
        self.btn_restore.set_text(t("gui_restore_batch"))
        self.root.title(t("gui_title"))
        if not self.model.scanning:
            self.set_status(t("gui_status_ready"))
        self.hero.redraw()
        self.list.redraw()
        self.refresh_batches()
        self._update_buttons()

    def on_toggle_language(self):
        self.model.toggle_language()
        self.apply_language()

    # tabs -----------------------------------------------------------
    def show_tab(self, name):
        self.current_tab = name
        self.page_clean.pack_forget()
        self.page_restore.pack_forget()
        (self.page_clean if name == "clean" else self.page_restore).pack(fill="both", expand=True)
        self.tab_clean.set_active(name == "clean")
        self.tab_restore.set_active(name == "restore")
        if name == "restore":
            self.refresh_batches()

    def set_status(self, text):
        self.status.configure(text=text)

    def _update_buttons(self):
        self.btn_scan.set_enabled(not self.model.scanning)
        self.btn_quar.set_enabled(not self.model.scanning and bool(self.model.selection))

    # clean tab ------------------------------------------------------
    def on_scan(self):
        if self.model.scanning:
            return
        self.model.findings = []
        self.model.selection = set()
        self.hero.shown = self.hero.target = 0.0
        self.hero.set_scanning(True)
        self.set_status(self.model.t("gui_scanning"))
        self.model.scan_async(lambda r: self.queue.put(("done", r)),
                              lambda e: self.queue.put(("error", e)))
        self.list.redraw()
        self._update_buttons()

    def _poll(self):
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "done":
                    self._scan_done()
                else:
                    self._scan_failed(payload)
        except queue.Empty:
            pass
        try:
            self._poll_job = self.root.after(50, self._poll)
        except tk.TclError:
            pass

    def _scan_done(self):
        self.scanned_once = True
        self.hero.set_scanning(False)
        self.hero.set_target(self.model.reclaimable_bytes)
        self.list.redraw()
        self.list.animate_bars()
        self.set_status(self.model.t("gui_found", n=len(self.model.findings),
                                     libs=len(self.model.libraries)))
        self._update_buttons()

    def _scan_failed(self, err):
        self.scanned_once = True
        self.hero.set_scanning(False)
        self.list.redraw()
        self.set_status(self.model.t("gui_status_scan_failed", err=err))
        self._update_buttons()

    def on_toggle(self, finding):
        self.model.toggle(finding, self.force.get())
        self._selection_changed()

    def _selection_changed(self):
        self.hero.redraw()
        self._update_buttons()

    def _after_bulk(self):
        self.list.redraw()
        self._selection_changed()

    def on_select_default(self):
        self.model.select_default()
        self._after_bulk()

    def on_select_all(self):
        self.model.select_all(self.force.get())
        self._after_bulk()

    def on_select_none(self):
        self.model.select_none()
        self._after_bulk()

    def on_sort(self, key):
        self.model.sort(key)
        for k, b in self.sort_btns.items():
            b.set_active(k == key)
        self.list.redraw()
        self.list.animate_bars()

    def on_force(self):
        self.model.drop_unselectable(self.force.get())
        self._after_bulk()

    def on_quarantine(self):
        m, t = self.model, self.model.t
        force = self.force.get()
        plan = m.plan(force)
        if not plan.items:
            self.show_info(t("gui_refused_title"), t("gui_nothing_selected"))
            return
        if m.steam_state() and not force:
            self.show_error(t("gui_refused_title"), t("refuse_steam_running"))
            return
        body = t("gui_confirm_body", n=len(plan.items), size=report.human_size(plan.total_bytes))
        if not self.ask_yes_no(t("gui_confirm_title"), body):
            self.set_status(t("aborted"))
            return
        try:
            res = m.execute(force)
        except SteamRunningError as exc:
            self.show_error(t("gui_refused_title"), str(exc))
            return
        except Exception as exc:
            self.show_error(t("gui_error_title"), str(exc))
            return
        lines = [t("done_quarantine", ok=len(res.moved), fail=len(res.errors), batch=res.batch_id)]
        lines += [t("batch_location", path=p) for p in res.locations]
        lines += [t("move_failed", path=p, err=e) for p, e in res.errors[:5]]
        if res.moved:
            lines.append(t("restore_hint", batch=res.batch_id))
        self.show_info(t("gui_done_title"), "\n".join(lines))
        self.hero.set_target(m.reclaimable_bytes)
        self.list.redraw()
        self._selection_changed()
        self.set_status(lines[0])

    # restore tab ----------------------------------------------------
    def refresh_batches(self):
        t = self.model.t
        try:
            self.batch_rows = self.model.batches()
        except Exception:
            self.batch_rows = []
        self.batch_list.delete(0, "end")
        if not self.batch_rows:
            self.batch_list.insert("end", "  " + t("gui_no_batches"))
        for b in self.batch_rows:
            self.batch_list.insert("end", "  " + t("gui_batch_row", batch=b["id"], n=b["pending"],
                                                   size=report.human_size(b["bytes"])))
        self.batch_detail.configure(text="")
        self.btn_restore.set_enabled(False)

    def _on_batch_select(self, _e=None):
        sel = self.batch_list.curselection()
        ok = bool(sel) and sel[0] < len(self.batch_rows)
        self.btn_restore.set_enabled(ok)
        self.batch_detail.configure(text=self.batch_rows[sel[0]]["path"] if ok else "")

    def on_restore(self):
        t = self.model.t
        sel = self.batch_list.curselection()
        if not sel or sel[0] >= len(self.batch_rows):
            return
        row = self.batch_rows[sel[0]]
        if not self.ask_yes_no(t("gui_restore_batch"), t("gui_restore_confirm", batch=row["id"])):
            return
        try:
            restored, errors = self.model.restore_batch(row["batch"], self.force.get())
        except SteamRunningError as exc:
            self.show_error(t("gui_refused_title"), str(exc))
            return
        lines = [t("restored", path=p) for p in restored[:8]]
        lines += [t("restore_refused", path=p, err=e) for p, e in errors[:8]]
        lines.append(t("done_restore", ok=len(restored), fail=len(errors)))
        self.show_info(t("gui_done_title"), "\n".join(lines))
        self.refresh_batches()
        self.set_status(lines[-1])

    # teardown -------------------------------------------------------
    def _on_destroy(self, event):
        if event.widget is self.root:
            self.anim.cancel_all()
            if self._poll_job is not None:
                try:
                    self.root.after_cancel(self._poll_job)
                except Exception:
                    pass
                self._poll_job = None


# --------------------------------------------------------------- entry point
def build_parser():
    p = argparse.ArgumentParser(
        prog="slc-gui", description="Steam Library Cleaner GUI "
        "(quarantine only; nothing is ever deleted).")
    p.add_argument("--gui", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--library", action="append", default=[], metavar="PATH")
    p.add_argument("--steam-root", metavar="PATH")
    p.add_argument("--quarantine-dir", metavar="DIR")
    p.add_argument("--lang", choices=("en", "es"))
    p.add_argument("--no-animations", action="store_true",
                   help="disable animations (also: SLC_NO_ANIMATIONS=1)")
    p.add_argument("--version", action="version",
                   version="steam-library-cleaner " + __version__)
    return p


def create_app(root, args=None):
    """Build the window on an existing Tk root (used by main() and the tests)."""
    args = args or build_parser().parse_args([])
    model = GuiModel(args.steam_root, args.library, args.quarantine_dir)
    return App(root, model, animations=not animations_disabled(args.no_animations))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    i18n.set_language(args.lang or i18n.detect_language())
    if tk is None:
        print(i18n.t("gui_no_tk"), file=sys.stderr)
        return 1
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(i18n.t("gui_no_display", err=exc), file=sys.stderr)
        return 1
    create_app(root, args)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
