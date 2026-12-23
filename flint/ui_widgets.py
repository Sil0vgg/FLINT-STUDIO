"""Theme + custom Tk widgets for FLINT Studio (thin scrollbars, rounded buttons, window controls)."""
import os
import sys
import tkinter as tk
import tkinter.font as tkfont

BG, SURF, RAISED, BORDER = "#101114", "#17191E", "#1E2128", "#262A31"
FG, DIM, MUTED = "#F1F3F5", "#9298A2", "#5F6673"
ACC, ACC_HI, SEL = "#6B8AB8", "#86A2CB", "#26324A"
ERR, WARN, OK = "#E5848E", "#D9B36C", "#8DB596"
FONTS = {"mono": "Courier", "ui": "Helvetica"}
SCALE = 1.0          # set by Studio from the display DPI


def asset(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, "flint", "assets", name)


def init_fonts(root):
    fams = set(tkfont.families(root))
    pick = lambda names, fb: next((n for n in names if n in fams), fb)
    FONTS["mono"] = pick(["Cascadia Code", "Cascadia Mono", "JetBrains Mono", "Consolas", "DejaVu Sans Mono"], "Courier")
    FONTS["ui"] = pick(["Segoe UI Variable Text", "Segoe UI", "Inter", "DejaVu Sans"], "Helvetica")


def ui(size=10, weight="normal"):
    return (FONTS["ui"], size, weight)


def mono(size=11):
    return (FONTS["mono"], size)


def round_rect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class ThinScroll(tk.Canvas):
    """Slim rounded scrollbar that follows the Tk scrollbar protocol."""

    def __init__(self, master, orient="vertical", command=None, bg=BG, **kw):
        self.vertical = orient == "vertical"
        super().__init__(master, bg=bg, highlightthickness=0, bd=0,
                         **({"width": 11} if self.vertical else {"height": 11}), **kw)
        self.command, self.lo, self.hi, self.grab, self.hover = command, 0.0, 1.0, 0.0, False
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Enter>", lambda e: self._hv(True)); self.bind("<Leave>", lambda e: self._hv(False))
        self.bind("<Button-1>", self._press); self.bind("<B1-Motion>", self._drag)

    def set(self, lo, hi):
        self.lo, self.hi = float(lo), float(hi)
        self.redraw()

    def _hv(self, v):
        self.hover = v
        self.redraw()

    def redraw(self):
        self.delete("all")
        if self.hi - self.lo >= 0.999: return
        length = self.winfo_height() if self.vertical else self.winfo_width()
        a, b = self.lo * length, self.hi * length
        b = max(b, a + 24)
        col = "#4A505C" if self.hover else "#2E333B"
        if self.vertical: self.create_line(5, a + 3, 5, b - 3, width=6, capstyle="round", fill=col)
        else: self.create_line(a + 3, 5, b - 3, 5, width=6, capstyle="round", fill=col)

    def _pos(self, e):
        length = self.winfo_height() if self.vertical else self.winfo_width()
        return (e.y if self.vertical else e.x) / max(1, length)

    def _press(self, e):
        p = self._pos(e)
        if self.lo <= p <= self.hi: self.grab = p - self.lo
        else:
            self.grab = (self.hi - self.lo) / 2
            self.command("moveto", max(0, p - self.grab))

    def _drag(self, e):
        self.command("moveto", max(0.0, min(1.0, self._pos(e) - self.grab)))


class RoundBtn(tk.Canvas):
    def __init__(self, master, text, command, bg=ACC, hover=ACC_HI, fg="#0B0C0E", outer=SURF,
                 width=84, height=28, font=None):
        super().__init__(master, width=width, height=height, bg=outer, highlightthickness=0, cursor="hand2")
        self.cmd, self.bg, self.hv = command, bg, hover
        self.shape = round_rect(self, 1, 1, width - 1, height - 1, 8, fill=bg, outline="")
        self.label = self.create_text(width // 2, height // 2, text=text, fill=fg, font=font or ui(9, "bold"))
        self.bind("<Enter>", lambda e: self.itemconfig(self.shape, fill=self.hv))
        self.bind("<Leave>", lambda e: self.itemconfig(self.shape, fill=self.bg))
        self.bind("<Button-1>", lambda e: self.cmd())

    def retext(self, text):
        self.itemconfig(self.label, text=text)


class IconBtn(tk.Canvas):
    """Window-control / toolbar glyph drawn with lines, so it stays crisp at any DPI."""

    def __init__(self, master, kind, command, bg=SURF, hover=RAISED, size=(46, 38), color=DIM, hover_color=FG):
        super().__init__(master, width=size[0], height=size[1], bg=bg, highlightthickness=0)
        self.kind, self.cmd, self.base, self.hv, self.col, self.hcol = kind, command, bg, hover, color, hover_color
        self.bind("<Enter>", lambda e: self.paint(True)); self.bind("<Leave>", lambda e: self.paint(False))
        self.bind("<Button-1>", lambda e: self.cmd()); self.bind("<Configure>", lambda e: self.paint(False))
        self.paint(False)

    def paint(self, hot):
        self.delete("all")
        bg = ("#C42B1C" if self.kind == "close" else self.hv) if hot else self.base
        self.configure(bg=bg)
        col = "#FFFFFF" if hot and self.kind == "close" else (self.hcol if hot else self.col)
        w, h = int(self["width"]), int(self["height"])
        cx, cy, k = w / 2, h / 2, self.kind
        if k == "min": self.create_line(cx - 5, cy, cx + 5, cy, fill=col)
        elif k == "max": self.create_rectangle(cx - 5, cy - 5, cx + 5, cy + 5, outline=col)
        elif k == "restore":
            self.create_rectangle(cx - 5, cy - 2, cx + 3, cy + 6, outline=col)
            self.create_line(cx - 2, cy - 2, cx - 2, cy - 6, cx + 6, cy - 6, cx + 6, cy + 3, cx + 3, cy + 3, fill=col)
        elif k == "close":
            self.create_line(cx - 5, cy - 5, cx + 5, cy + 5, fill=col); self.create_line(cx - 5, cy + 5, cx + 5, cy - 5, fill=col)
        elif k == "x":
            self.create_line(cx - 3, cy - 3, cx + 3, cy + 3, fill=col); self.create_line(cx - 3, cy + 3, cx + 3, cy - 3, fill=col)
        elif k == "files":
            self.create_rectangle(cx - 8, cy - 9, cx + 3, cy + 6, outline=col, width=2)
            self.create_polygon(cx - 3, cy - 4, cx + 8, cy - 4, cx + 8, cy + 10, cx - 3, cy + 10, outline=col, fill=bg, width=2)
        elif k == "search":
            self.create_oval(cx - 8, cy - 8, cx + 3, cy + 3, outline=col, width=2)
            self.create_line(cx + 2, cy + 2, cx + 9, cy + 9, fill=col, width=2)
        if SCALE != 1.0:
            self.scale("all", cx, cy, SCALE, SCALE)

    def activate(self, on):
        self.col = FG if on else DIM
        self.paint(False)
