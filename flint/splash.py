"""Animated intro and outro screens for FLINT Studio. `draw(t)` is a pure function of time, so it is easy to test."""
import math
import random
import time
import tkinter as tk

from . import sounds
from .ui_widgets import ACC, ACC_HI, BG, BORDER, DIM, FG, FONTS

SPARK = "#E8D8A8"
DURATION = {"intro": 2.6, "outro": 2.0}
TAGLINE = {"intro": "Simple to learn. Built to be fast.", "outro": "See you next time."}


def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    pa, pb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def span(t, a, b):
    return ease((t - a) / (b - a))


class Splash:
    W, H = 600, 340

    def __init__(self, root, mode="intro", on_done=None, scale=1.0, play_sound=True, duration=None):
        self.root, self.mode, self.on_done = root, mode, on_done
        self.scale = scale
        self.dur = duration or DURATION[mode]
        rnd = random.Random(11 if mode == "intro" else 5)
        self.sparks = [(rnd.uniform(0, math.tau), rnd.uniform(70, 190), rnd.uniform(0.6, 1.0)) for _ in range(16)]
        w, h = int(self.W * scale), int(self.H * scale)
        self.top = tk.Toplevel(root)
        self.top.overrideredirect(True)
        self.top.configure(bg=BORDER)
        try: self.top.attributes("-topmost", True)
        except tk.TclError: pass
        self.c = tk.Canvas(self.top, width=w - 2, height=h - 2, bg=BG, highlightthickness=0)
        self.c.pack(padx=1, pady=1)
        sw, sh = self.top.winfo_screenwidth(), self.top.winfo_screenheight()
        self.top.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2 - int(40 * scale)}")
        self.top.update()
        self.t0, self.done = time.perf_counter(), False
        if play_sound: sounds.play("intro.wav" if mode == "intro" else "outro.wav")
        self.tick()

    def tick(self):
        if self.done: return
        t = time.perf_counter() - self.t0
        if t >= self.dur:
            self.finish(); return
        self.draw(t)
        self.top.after(16, self.tick)

    def finish(self):
        self.done = True
        try: self.top.destroy()
        except tk.TclError: pass
        if self.on_done: self.on_done()

    # ------------------------------------------------------------------ drawing
    def mark(self, cx, cy, size, color, hi):
        u = size / 100.0
        P = lambda *pts: [v for a, b in zip(pts[0::2], pts[1::2]) for v in (cx + (a - 50) * u, cy + (b - 50) * u)]
        self.c.create_polygon(P(22, 14, 74, 14, 82, 24, 82, 32, 40, 32, 40, 46, 70, 46, 70, 58, 40, 58, 40, 86, 22, 86), fill=color, outline="")
        self.c.create_polygon(P(40, 32, 82, 32, 76, 40, 40, 40), fill=hi, outline="")

    def star(self, x, y, r, color):
        k = 0.42
        self.c.create_polygon(x, y - r, x + r * k, y - r * k, x + r, y, x + r * k, y + r * k, x, y + r, x - r * k, y + r * k, x - r, y, x - r * k, y - r * k, fill=color, outline="")

    def draw(self, t):
        c, s = self.c, self.scale
        c.delete("all")
        w, h = int(c["width"]), int(c["height"])
        cx, cy = w / 2, h * 0.40
        fade_out = 1 - span(t, self.dur - 0.45, self.dur)                 # everything dissolves into the background at the end
        col = lambda a, k=1.0: lerp(BG, a, k * fade_out)
        if self.mode == "intro":
            build = span(t, 0.12, 0.85)
            size = (96 + 24 * (1 - build)) * s
            self.mark(cx, cy, size, col(ACC, build), col(ACC_HI, build))
            sx, sy = cx + 30 * size / 100, cy - 36 * size / 100            # where the flint strikes
            self.burst(sx, sy, t - 0.10, fade_out, s)
            self.wordmark(cx, h * 0.72, t, 0.75, "FLINT", "STUDIO", fade_out)
            tag = span(t, 1.45, 1.95)
        else:
            shrink = 1 - span(t, 0.9, 1.7)
            size = (96 * (0.55 + 0.45 * shrink)) * s
            self.mark(cx, cy, size, col(ACC, shrink), col(ACC_HI, shrink))
            ex, ey = cx + 30 * size / 100, cy - 36 * size / 100
            self.star(ex, ey, 9 * s * (0.4 + 0.6 * shrink), col(SPARK, shrink))
            for ang, spd, life in self.sparks:                             # embers drifting off
                age = t - 0.7
                if age > 0:
                    x, y = ex + math.cos(ang) * spd * age * 0.45 * s, ey + (math.sin(ang) * spd * age * 0.45 + 60 * age * age) * s
                    c.create_oval(x - 2 * s, y - 2 * s, x + 2 * s, y + 2 * s, fill=lerp(BG, SPARK, max(0.0, 1 - age / (1.1 * life)) * fade_out), outline="")
            self.wordmark(cx, h * 0.72, t, 0.0, "FLINT", "STUDIO", fade_out * (1 - span(t, 1.1, 1.6) * 0.0))
            tag = span(t, 0.35, 0.8)
        c.create_text(cx, h * 0.905, text=TAGLINE[self.mode], fill=lerp(BG, DIM, tag * fade_out), font=(FONTS["ui"], int(11 * s)))
        pct = min(1.0, t / self.dur)
        c.create_rectangle(0, h - 3 * s, w * pct, h, fill=lerp(BG, ACC, fade_out), outline="")

    def burst(self, x, y, age, fade_out, s):
        if age < 0 or age > 1.0: return
        flash = max(0.0, 1 - age / 0.35)
        if flash > 0:
            r = (10 + 90 * ease(age / 0.35)) * s
            self.c.create_oval(x - r, y - r, x + r, y + r, outline=lerp(BG, SPARK, flash * 0.8), width=2)
        self.star(x, y, (16 * (1 - ease(age / 1.0) * 0.5)) * s, lerp(BG, SPARK, max(0.0, 1 - age / 0.9) * fade_out))
        for ang, spd, life in self.sparks:
            d = spd * ease(age / (0.6 * life)) * s
            a1, a2 = d * 0.55, d
            fade = max(0.0, 1 - age / (0.8 * life))
            self.c.create_line(x + math.cos(ang) * a1, y + math.sin(ang) * a1, x + math.cos(ang) * a2, y + math.sin(ang) * a2,
                               fill=lerp(BG, SPARK, fade), width=max(1, int(2 * s)), capstyle="round")

    def wordmark(self, cx, y, t, start, big, small, fade_out):
        s = self.scale
        f_big, f_small = (FONTS["ui"], int(30 * s), "bold"), (FONTS["ui"], int(11 * s), "bold")
        total = len(big)
        spacing = 30 * s
        x0 = cx - (total - 1) * spacing / 2
        for i, ch in enumerate(big):
            k = span(t, start + i * 0.09, start + i * 0.09 + 0.35)
            self.c.create_text(x0 + i * spacing, y + (1 - k) * 14 * s, text=ch, fill=lerp(BG, FG, k * fade_out), font=f_big)
        k = span(t, start + 0.6, start + 1.0)
        self.c.create_text(cx, y + 34 * s, text="   ".join(small), fill=lerp(BG, DIM, k * fade_out), font=f_small)
